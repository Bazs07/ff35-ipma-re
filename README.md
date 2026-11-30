# IPMA — Image Processing Module A (Ford Focus Mk3.5, Continental `CSF2F0`)

Reverse engineering, M32R emulation, calibration/EXE patch builders, and verified VBF deliverables for the Ford Focus Mk3.5 forward-facing camera module (**IPMA**, diagnostic address `0x706` on HS-CAN, SW release `4.93.06` / DSP `4.90.03`).

The IPMA is a **dual-processor** Continental A.D.C. `CSF2F0` camera mounted behind the windshield, handling Lane Keeping Aid / Lane Centering Aid (**LKA/LCA**), Automatic High-Beam Control (**AHB**), Traffic Sign Recognition (**TSR**), and Forward Collision Warning / Autonomous Emergency Braking (**FCW/AEB**).

---

## 1. Verified Hardware & Firmware Architecture

All architectural facts below are proven from direct disassembly, live M32R emulation (`tools/m32r_emu`), and byte-exact CRC verification. See [`docs/IPMA_CSF2F0_VERIFIKALT_ARCHITEKTURA.md`](docs/IPMA_CSF2F0_VERIFIKALT_ARCHITEKTURA.md) and [`docs/IPMA_DSP_TELJES_ARCHITEKTURA.md`](docs/IPMA_DSP_TELJES_ARCHITEKTURA.md) for the full technical maps.

| Component | Hardware | Stock VBF | Load / Format | Role |
|---|---|---|---|---|
| **Host MCU** | **Renesas M32R (`M32192`)**, big-endian | `F1FT-14F397-AG.VBF` (938 KB) | `0x00010000..0x000F4E37` (plaintext M32R EXE) | HS-CAN / Vector COM, UDS (`0x706`), Imager Control (`IC`), Vehicle Dynamics (`VDY`), **complete AHB light-source detector, tracker & state machine** (DRI → `0x8050A0` → `HS 0x298`), LKA/LCA/TSR output filtering, DSP boot + HPI bridge (`0x00100000`) |
| **Vision DSP** | **TI TMS320DM6437Q** (DaVinci C64x+, little-endian, 600 MHz, 128 KB L2 + 32 MB DDR2) | `F1FT-14F397-BE.VBF` (1.54 MB) | `0x00200000`, 32 B wrapper + **zlib (`wbits=11`)** stream → 2 245 760 B `hex6x` boot table (entry `0x80000000`) | **Not encrypted.** Runs alongside `AG`. VPFE/CCDC capture (7× `752×480` 10-bit frames @ `0x80000E00`), Lane Detection (`LaneDetectionAlgo*`, `Canny`, `FDLAlgo`, `Blockage`), Sign Recognition (`SR*` 7-bank `17×17` PCA+QDA). Recompressing with mandatory `wbits=11, level=9` frees **74 560 B (~74.5 KB)** compressed flash. |
| **Calibration** | M32R flash partition | `F1FT-14F398-AG.VBF` (26.7 KB) | `0x00902000`, `0x640D` B (30 indexed records) | LKA/LCA records (`Rec 2–12, 19`, stride `0x624`), `0x298 b5` lane bits (`Rec 14–16`, stride `0x3F8`), **AHB records (`Rec 27–29`, `0xC8` B @ `0x9081B4 / 0x90827C / 0x908344`)** |
| **SBL** | Secondary Bootloader | `F1FT-14F399-AD.VBF` (6.0 KB) | Disassembled in `extracted_SBL/` | UDS flashing bootloader |
| **CMOS Sensor** | **Aptina `MT9V024`** (`752×480`, 12→10 bit HDR, ~33.2 fps) | Shadow-init in `AG` (`0x81100–0x81590`) | Parallel bus to DM6437 VPFE/CCDC & M32192 DRI | Shared raw video feed; host-controlled 3-state exposure loop (analog gain `R0x35` fixed at `1.125×` stock) |

### Key Verified Runtime Details
- **Active calibration records (Focus Mk3.5 EU As-Built `DE00 = 06 01 01 02 01 12`, `DE02[13] = 0`):**
  - **LKA / LCA:** **`Rec 5`** (`cal+0x2090`, flash `0x00904090`, `0x624` B) — proven via `0xB5AD8` / `0xAD1B4`.
  - **AHB:** **`Rec 27`** (`cal+0x61B4`, flash `0x009081B4`, `0xC8` B) — `V_ON = 40 km/h`, `V_OFF = 31 km/h`, Profile 1 (`P1`) dark-confirm re-activation timer = `4.0 s` (`+0x74/+0x78/+0x80/+0x88`).
- **PSCM low-speed gate (~40 km/h):** Live CAN logs confirm that the PSCM (`LaActAvail_D_Actl`, `HS 0x140 b7[3:2]`) gates **re-arming** of LKA/LCA at **~40 km/h**, while holding an already active LCA session below 40 km/h (measured down to 23.4 km/h) until IPMA exits. See [`docs/LCA_ALSO_SEBESSEGHATAR_2026-11-30.md`](docs/LCA_ALSO_SEBESSEGHATAR_2026-11-30.md).
- **LKA lane-angle reference ceiling:** `LaRefAng` (`HS 0x0A5`, 12-bit signed centered at 2048) scales at `0.05 mrad/bit` (±102.4 mrad ≈ **±5.87°**).

---

## 2. Four-Layer Integrity Architecture (100% Reproduced)

Both calibration and executable VBFs enforce **4 integrity layers**. Any modification that omits any layer is rejected by the module (`U2101-00` / `DTC 0x0E08` for CAL, or ~2 s watchdog shutdown for EXE).

### Calibration (`F1FT-14F398-AG.VBF`)
1. **L1 — Per-record `JAMCRC-32`** (`cal+0x74 + r*12 + 8`, all 30 records): `~zlib.crc32(record) & 0xFFFFFFFF`. Checked at runtime by `0x000AD1B4`.
2. **L2 — `BootNfo +0x1C` metadata `JAMCRC-32`** (`0xBFEB7F98` stock): `~zlib.crc32(cal[0x00:0x10] + cal[0x28:0x1DC]) & 0xFFFFFFFF`. Checked by `0x000AD8E4–0x000AD910`.
3. **L3 — VBF block `CRC16-CCITT`** (`0xC572` stock).
4. **L4 — VBF header `file_checksum` (`CRC32`)** (`0x0676391F` stock).

### Host Executable (`F1FT-14F397-AG.VBF`)
0. **L0 — Runtime `~CRC-32C` tail** (`flash 0x000F4E30`, `0x46C3AE4E` stock, between `0xB0F0FFFF` sentinels): bitwise-NOT Castagnoli CRC-32C (`0x82F63B78`) over `[0x10000..0x10224) + [0x10228..0xF4E30)`. Checked at runtime by `0x840A4–0x840B4`.
1. **L1 — `BootNfo` IEEE `CRC-32`** (`flash 0x00010224`, `0x0CBC60C1` stock): `zlib.crc32` over the `0xE4E38`-byte payload excluding those 4 bytes (covers L0).
2. **L2 — VBF block `CRC16-CCITT`** (`0x564A` stock).
3. **L3 — VBF header `file_checksum` (`CRC32`)** (`0xA07D1048` stock).

---

## 3. Verified Patch Set (`patches/`)

Only **7 clean, 100% verified VBFs** (4 CAL + 3 EXE) are kept in `patches/`. Every CAL passes **39/39** on live M32R `0x000AD1B4` emulation (`verify-matrix`), and every EXE passes **4/4** on `verify-exe`. See [`patches/00_FLASH_GUIDE.md`](patches/00_FLASH_GUIDE.md) for full flashing instructions, checksums, and safety rules.

### Calibration VBFs (`F1FT-14F398-AG` — flash ONE at a time)

| File | Scope | Changes vs. Stock | Verification |
|---|---|---|---|
| [`F1FT-14F398-AG_AHB_35_25_2s.VBF`](patches/README_AHB_35_25_2s.md) | AHB only (`Rec 27–29`) | `V_ON` 40→**35 km/h**, `V_OFF` 31→**25 km/h**, P1 dark-confirm 4.0→**2.0 s** (LKA/LCA/AEB stock) | ✅ 4/4 CRC · 39/39 `0xAD1B4` · 12-log batch replay (+18.9% high-beam time) |
| `F1FT-14F398-AG_LKA35_LCA35_HOLD12_AHB30_25_1p5s.VBF` | LKA/LCA (`Rec 2–12, 19`) + AHB (`Rec 27–29`) | LKA arm → **35 km/h**, LKA hold 6→**12 s**, LCA arm 80→**35 km/h**; AHB `V_ON/V_OFF` → **30/25 km/h**, P1 → **1.5 s** | ✅ 4/4 CRC · 39/39 `0xAD1B4` |
| `F1FT-14F398-AG_LCA_BALANCED_REC5.VBF` | LCA tuning (`Rec 5` only) | `T_LA` (`+0x5FC`) 0.5→**0.8 s**, `L_max` (`+0x600`) 60→**95 m**, `K_head0` (`+0x614`) 0.4→**0.675** | ✅ 4/4 CRC · 39/39 `0xAD1B4` |
| `F1FT-14F398-AG_LKA35_LCA35_HOLD12_AHB30_25_1p5s_LCA_BALANCED_REC5.VBF` | Combined LKA/LCA + AHB + LCA Balanced | Combines `LKA35_LCA35_HOLD12_AHB30_25_1p5s` with `LCA_BALANCED_REC5` (`T_LA=0.8 s`, `L_max=95 m`, `K_head0=0.675` on `Rec 5`) | ✅ 4/4 CRC · 39/39 `0xAD1B4` |

### Executable VBFs (`F1FT-14F397-AG` — flash ONE at a time)

| File | Patch spec | What it adds | Verification |
|---|---|---|---|
| `F1FT-14F397-AG_298HOOK_TIER0.VBF` | `patches/exe_298_hook_tier0.patch` | `0x2548C` → `0x1013C` Tier 0 `HS 0x298` hook: exports vertical target elevation angle `q` on free `b0[1:0]:b1` (10-bit) + saturated camera brightness on `b2[5:0]` for HCM dynamic Bi-Xenon aiming | ✅ 4/4 `verify-exe` · M32R `cargo test` 26/26 PASS |
| `F1FT-14F397-AG_FRAMEGRABBER.VBF` | `patches/exe_raw_frame_grabber.patch` | UDS `0x35/0x36/0x37` Raw Frame Grabber (HPI `0x4F3EC` + DRI, 156 B/block, `0x032E40` + `0x08BFF8`) for reading full `752×480` 10-bit DSP CCDC frames over OBD-II | ✅ 4/4 `verify-exe` · full-frame 721 920 B emulation PASS |
| `F1FT-14F397-AG_TIER0_FRAMEGRABBER.VBF` | `patches/exe_tier0_plus_framegrabber.patch` | Combined Tier 0 `0x298` hook + UDS `0x35/0x36/0x37` Raw Frame Grabber (zero flash/RAM overlap) | ✅ 4/4 `verify-exe` · `sim-uds-upload --full-frame` PASS |

---

## 4. Tooling (`tools/`)

- **`tools/m32r_emu/`** (Rust M32R `M32192` + FPU + HPI emulator & VBF resealer, `cargo test` 26/26 PASS):
  - `verify-exe --vbf <VBF>` — 4-layer M32R EXE integrity check (`~CRC-32C`, `BootNfo`, `CRC16`, `CRC32`)
  - `reseal-exe --vbf <ORIG> --patch <PATCH> --out <OUT>` — apply patch file and reseal all 4 EXE layers
  - `verify-matrix --cal <CAL.VBF>` — execute live M32R `0x000AD1B4` across all `13 LKA × 3 AHB = 39` record combinations
  - `patch-cal`, `fix-crc`, `replay-log`, `batch-replay`, `sim-uds-upload --full-frame`
- **`tools/build_tier0_298_patch.py`** — builds, disassembles, and reseals `F1FT-14F397-AG_298HOOK_TIER0.VBF` and `exe_298_hook_tier0.patch`.
- **`tools/build_framegrabber_patch.py`** — builds and reseals `F1FT-14F397-AG_FRAMEGRABBER.VBF` and the combined `F1FT-14F397-AG_TIER0_FRAMEGRABBER.VBF`.
- **`tools/build_lca_cal.py`** — parameterized, 4-layer-verified single-record LCA calibration builder (`T_LA`, `L_max`, `K_head0`).
- **`tools/ipma_frame_grabber.py`** — PC OBD-II / ISO-TP (`0x706`/`0x70E`) client for dumping `752×480` 10-bit/8-bit PGM frames (`--self-test` supported).

---

## 5. Key Documentation

- [`patches/00_FLASH_GUIDE.md`](patches/00_FLASH_GUIDE.md) — flashing guide, exact checksums, verification commands, and removed-patch warnings
- [`docs/IPMA_CSF2F0_VERIFIKALT_ARCHITEKTURA.md`](docs/IPMA_CSF2F0_VERIFIKALT_ARCHITEKTURA.md) — verified dual-CPU architecture, CRC layers, CAN/HPI interfaces, AHB/LKA/TSR map
- [`docs/IPMA_DSP_TELJES_ARCHITEKTURA.md`](docs/IPMA_DSP_TELJES_ARCHITEKTURA.md) — TI DM6437 DSP (`F1FT-14F397-BE`) complete memory map, `wbits=11` recompression, Lane/TSR pipeline
- [`docs/HOOK_0x2548C_TRACE.md`](docs/HOOK_0x2548C_TRACE.md) — verified disassembly trace of `HS 0x298` TX chain and Tier 0 `0x2548C` hook
- [`docs/HCM_0x298_IMPLEMENTATION_PLAN.md`](docs/HCM_0x298_IMPLEMENTATION_PLAN.md) — IPMA → HCM Tier 0 `0x298` protocol & V850E integration spec
- [`docs/RAW_FRAME_GRABBER_PLAN.md`](docs/RAW_FRAME_GRABBER_PLAN.md) — UDS `0x35/0x36/0x37` Raw Frame Grabber architecture & HPI transfer spec
- [`docs/CALIBRATION_RECORD_SELECTION.md`](docs/CALIBRATION_RECORD_SELECTION.md) — calibration container, 4-layer `JAMCRC`, active record selection (`Rec 5` / `Rec 27`), and Kuga Mk2.5 comparison
- [`docs/LCA_ALSO_SEBESSEGHATAR_2026-11-30.md`](docs/LCA_ALSO_SEBESSEGHATAR_2026-11-30.md) — live CAN log analysis of PSCM 40 km/h entry gate vs. IPMA LCA hold
- [`docs/AHB_FINOMITAS_ELEMZES.md`](docs/AHB_FINOMITAS_ELEMZES.md) — 23-log AHB measurement & M32R emulator batch-replay validation
- [`docs/IPMA_FEJLESZTESI_OTLETBANK.md`](docs/IPMA_FEJLESZTESI_OTLETBANK.md) — prioritized roadmap (Tier 0–3 features)

---

## Safety Notice

Modifying ADAS calibration or executable firmware changes steering, braking, and lighting behavior outside factory-validated envelopes. Always back up the stock `F1FT-14F398-AG` calibration and `F1FT-14F397-AG` executable via UDS before flashing, verify every VBF with `m32r_emu`, and test strictly in a safe, closed environment with live CAN monitoring. Road use has type-approval and legal implications.
