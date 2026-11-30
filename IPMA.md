# IPMA — Forward-facing camera (`0x706`, HS-CAN)

Platform: **Continental A.D.C. `CSF2F0`** (Focus Mk3.5, SW `4.93.06` / DSP `4.90.03`).  
Dual-processor architecture:
- **Host MCU:** **Renesas M32R (`M32192`)**, big-endian — `F1FT-14F397-AG.VBF` (0.94 MB, plaintext @ `0x00010000..0x000F4E37`)
- **Vision DSP:** **TI TMS320DM6437Q** (DaVinci C64x+, little-endian, 600 MHz, 128 KB L2 + 32 MB DDR2) — `F1FT-14F397-BE.VBF` (1.54 MB @ `0x00200000`, **NOT encrypted**: 32 B wrapper + **zlib `wbits=11`** compressed 2 245 760 B `hex6x` boot table running concurrently alongside `AG`)
- **Calibration:** `F1FT-14F398-AG.VBF` (`0x00902000`, `0x640D` B, 30 indexed records)
- **SBL:** `F1FT-14F399-AD.VBF` (6.0 KB)
- **CMOS sensor:** Aptina `MT9V024` (`752×480` 12→10 bit HDR, shared parallel bus to DM6437 VPFE/CCDC and M32192 DRI)

See [`README.md`](README.md) and [`docs/IPMA_CSF2F0_VERIFIKALT_ARCHITEKTURA.md`](docs/IPMA_CSF2F0_VERIFIKALT_ARCHITEKTURA.md) for the complete verified reference.

## 1. Role & Bus Outputs
- **LDW / LKA / LCA:** `Lane_Assist_Data*` (`HS 0x0A5`, `LaRefAng` ±5.87° nudge @ `0.05 mrad/bit`, `LkaActvStats_D_Req`), `HS 0x298 b5` (`Rec 14–16`)
- **AHB (auto high-beam):** runs natively on the **M32R host** (DRI pixel pipeline → `0x8050A0` tracker → `0x6C754` state machine → `HS 0x298 b4[4:3]`, `b6` class/state, `b7` range @ `2.5 m/LSB`; `b0..b2` unused stock and leveraged by the Tier 0 HCM hook)
- **TSR (traffic sign recognition):** DSP `SR*` (7-bank `17×17` `Q14` PCA+QDA in `Sec 15`) → HPI `0x2010` → `HS 0x1B5`
- **AEB / FCW:** `CmbbBrkDecel` / `Fcw*`

## 2. Verified Integrity & Calibration Architecture
- **Calibration (`F1FT-14F398-AG`) — 4 integrity layers [PROVEN]:**
  1. Per-record `JAMCRC-32` (`cal+0x74 + r*12 + 8`, all 30 records) — checked at runtime by `0x000AD1B4`.
  2. `BootNfo +0x1C` metadata `JAMCRC-32` (`0xBFEB7F98` stock) over `cal[0x00:0x10] + cal[0x28:0x1DC]` — checked at `0x000AD8E4–0x000AD910`. Omitting either L1 or L2 triggers `U2101-00` / `DTC 0x0E08`.
  3. VBF block `CRC16-CCITT` (`0xC572` stock).
  4. VBF header `file_checksum` `CRC32` (`0x0676391F` stock).
- **Active calibration records for Focus Mk3.5 EU (`DE00 = 06 01 01 02 01 12`, `DE02[13] = 0`) [PROVEN]:**
  - **LKA / LCA:** **`Rec 5`** (`cal+0x2090`, flash `0x00904090`, `0x624` B) — LKA arm `+0x080/+0x334`, LKA hold `+0x4AC`, LCA arm `+0x598`, `T_LA +0x5FC`, `L_max +0x600`, `K_head0 +0x614` (`K_head1 +0x618` is dead/unread).
  - **AHB:** **`Rec 27`** (`cal+0x61B4`, flash `0x009081B4`, `0xC8` B, family `Rec 27–29`) — `V_ON` `+0x00`, `V_OFF` `+0x04`, brightness thresholds `+0x10/+0x14`, P1 dark-confirm timers `+0x74/+0x78/+0x80/+0x88` (`4.0 s` stock). *(Block B `Rec 14–16` is NOT AHB — it feeds `HS 0x298 b5` lane signals.)*
- **Host EXE (`F1FT-14F397-AG`) — 4 integrity layers [PROVEN]:**
  0. Runtime `~CRC-32C` tail at `0x000F4E30` (`0x46C3AE4E` stock, checked at `0x840A4–0x840B4`; mismatch causes ~2 s shutdown).
  1. `BootNfo` IEEE `CRC32` at `0x00010224` (`0x0CBC60C1` stock).
  2. VBF block `CRC16-CCITT` (`0x564A` stock).
  3. VBF header `file_checksum` `CRC32` (`0xA07D1048` stock).
- **DSP (`F1FT-14F397-BE`) — zlib `wbits=11` [PROVEN]:**
  - Recompression requires **`windowBits = 11`** (the M32R bootloader rejects `wbits=15`). `level=9` with `wbits=11` frees **74 560 B (~74.5 KB)** of compressed flash inside `0x200000..0x376FFC`.

## 3. Verified Modifications & Limits
- **4 verified CAL VBFs** (AHB tuning, combined LKA35/LCA35/HOLD12/AHB30/25/1.5s, LCA Balanced on `Rec 5`, and full combined) — all pass **39/39** on `m32r_emu verify-matrix`.
- **3 verified EXE VBFs** (Tier 0 `0x298` HCM dynamic aiming hook, UDS `0x35/0x36/0x37` Raw Frame Grabber, and combined Tier 0 + Frame Grabber) — all pass **4/4** on `m32r_emu verify-exe`.
- **PSCM ~40 km/h entry gate [PROVEN]:** On this vehicle the PSCM (`HS 0x140 b7[3:2]`) blocks LKA/LCA *arming* below ~40 km/h, though an already active LCA session stays engaged below 40 km/h (measured down to 23.4 km/h) until IPMA exits. See [`docs/LCA_ALSO_SEBESSEGHATAR_2026-11-30.md`](docs/LCA_ALSO_SEBESSEGHATAR_2026-11-30.md).
- **LKA angle saturation [PROVEN]:** `LaRefAng` is 12-bit centered at `2048` (`0.05 mrad/bit`, ±102.4 mrad ≈ **±5.87°**); raising IPMA scale alone is also clamped by PSCM.
