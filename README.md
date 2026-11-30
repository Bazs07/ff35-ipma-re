# IPMA — Image Processing Module A (Ford Focus Mk3.5, Continental `CSF2F0`)

Reverse engineering, M32R emulation, calibration/EXE/DSP patch builders, and verified VBF deliverables for the Ford Focus Mk3.5 forward-facing camera module (**IPMA**, diagnostic address `0x706` on HS-CAN, SW release `4.93.06` / DSP `4.90.03`).

The IPMA is a **dual-processor** Continental A.D.C. `CSF2F0` camera mounted behind the windshield, handling Lane Keeping Aid / Lane Centering Aid (**LKA/LCA**), Automatic High-Beam Control (**AHB**), Traffic Sign Recognition (**TSR**), and Forward Collision Warning / Autonomous Emergency Braking (**FCW/AEB**).

---

## 1. Verified Hardware & Firmware Architecture

All architectural facts below are proven from direct disassembly, live M32R emulation (`tools/m32r_emu`), and byte-exact CRC verification. See [`docs/IPMA_CSF2F0_VERIFIKALT_ARCHITEKTURA.md`](docs/IPMA_CSF2F0_VERIFIKALT_ARCHITEKTURA.md) and [`docs/IPMA_DSP_TELJES_ARCHITEKTURA.md`](docs/IPMA_DSP_TELJES_ARCHITEKTURA.md) for the full technical maps.

| Component | Hardware | Stock VBF | Load / Format | Role |
|---|---|---|---|---|
| **Host MCU** | **Renesas M32R (`M32192`)**, big-endian | `F1FT-14F397-AG.VBF` (938 KB) | `0x00010000..0x000F4E37` (plaintext M32R EXE) | HS-CAN / Vector COM, UDS (`0x706`), Imager Control (`IC`), Vehicle Dynamics (`VDY`), **complete AHB light-source detector, tracker & state machine** (DRI → `0x8050A0` → `HS 0x298`), LKA/LCA/TSR output filtering, DSP boot + HPI bridge (`0x00100000`) |
| **Vision DSP** | **TI TMS320DM6437Q** (DaVinci C64x+, little-endian, 600 MHz, 128 KB L2 + 32 MB DDR2) | `F1FT-14F397-BE.VBF` (1.54 MB) | `0x00200000`, 32 B wrapper + **zlib (`wbits=11`)** stream → 2 245 760 B `hex6x` boot table (entry `0x80000000`) | **Not encrypted.** Runs alongside `AG`. VPFE/CCDC capture (7× `752×480` 10-bit frames @ `0x80000E00`), Lane Detection (`LaneDetectionAlgo*`, `Canny`, `FDLAlgo`, `Blockage`), Sign Recognition (`SR*` 7-bank `17×17` PCA+QDA). Recompressing with mandatory `wbits=11, level=9` frees **74 560 B (~74.5 KB)** compressed flash. |
| **Calibration** | M32R flash partition | `F1FT-14F398-AG.VBF` (26.7 KB) | `0x00902000`, `0x640D` B (30 indexed records) | LKA/LCA records (`Rec 2–12, 19`, stride `0x624`), `0x298 b5` lane bits (`Rec 14–16`, stride `0x3F8`), **AHB records (`Rec 27–29`, `0xC8` B @ `0x9081B4 / 0x90827C / 0x908344`, 200/200 B mapped)** |
| **SBL** | Secondary Bootloader | `F1FT-14F399-AD.VBF` (6.0 KB) | Disassembled in `extracted_SBL/` | UDS flashing bootloader |
| **CMOS Sensor** | **Aptina `MT9V024`** (`752×480`, 12→10 bit HDR, ~33.2 fps) | Shadow-init in `AG` (`0x81100–0x81590`) | Parallel bus to DM6437 VPFE/CCDC & M32192 DRI | Shared raw video feed; host-controlled 3-state exposure loop (analog gain `R0x35` fixed at `1.125×` stock; dynamic State 2 `1.5×`/`2.0×` boost available) |

### Key Verified Runtime Details
- **Active calibration records (Focus Mk3.5 EU As-Built `DE00 = 06 01 01 02 01 12`, `DE02[13] = 0`):**
  - **LKA / LCA:** **`Rec 5`** (`cal+0x2090`, flash `0x00904090`, `0x624` B) — proven via `0xB5AD8` / `0xAD1B4`.
  - **AHB:** **`Rec 27`** (`cal+0x61B4`, flash `0x009081B4`, `0xC8` B) — `V_ON = 40 km/h`, `V_OFF = 31 km/h`, Profile 1 (`P1`) dark-confirm re-activation timer = `4.0 s` (`+0x74/+0x78/+0x80/+0x88`); complete 200/200 B field map including roadside sign filter (`+0x5C/+0x5F/+0x60/+0x64`), upper height limit (`+0x6C`), saturation offset (`+0x4E`), and luma thresholds (`+0x44/+0x4D/+0x50`) documented in [`docs/AHB_ROAD_SIGN_FALSE_DIP_RE.md`](docs/AHB_ROAD_SIGN_FALSE_DIP_RE.md).
- **PSCM low-speed gate (~40 km/h):** Live CAN logs confirm that the PSCM (`LaActAvail_D_Actl`, `HS 0x140 b7[3:2]`) gates **re-arming** of LKA/LCA at **~40 km/h**, while holding an already active LCA session below 40 km/h (measured down to 23.4 km/h) until IPMA exits. See [`docs/LCA_ALSO_SEBESSEGHATAR_2026-11-30.md`](docs/LCA_ALSO_SEBESSEGHATAR_2026-11-30.md).
- **LKA lane-angle reference ceiling:** `LaRefAng` (`HS 0x0A5`, 12-bit signed centered at 2048) scales at `0.05 mrad/bit` (±102.4 mrad ≈ **±5.87°**).

---

## 2. Integrity Architecture (100% Reproduced)

Every M32R calibration/EXE VBF enforces **4 integrity layers**, and every DM6437 DSP VBF enforces **6 integrity layers** plus exact Stage-1 boot-table framing (`wbits=11`, terminator at `uncomp_len - 4`). Any omitted layer is rejected by the module (`U2101-00` / `DTC 0x0E08` for CAL, ~2 s watchdog shutdown for EXE, or DSP boot failure for BE).

### Calibration (`F1FT-14F398-AG.VBF`) — 4 layers
1. **L1 — Per-record `JAMCRC-32`** (`cal+0x74 + r*12 + 8`, all 30 records): `~zlib.crc32(record) & 0xFFFFFFFF`. Checked at runtime by `0x000AD1B4`.
2. **L2 — `BootNfo +0x1C` metadata `JAMCRC-32`** (`0xBFEB7F98` stock): `~zlib.crc32(cal[0x00:0x10] + cal[0x28:0x1DC]) & 0xFFFFFFFF`. Checked by `0x000AD8E4–0x000AD910`.
3. **L3 — VBF block `CRC16-CCITT`** (`0xC572` stock).
4. **L4 — VBF header `file_checksum` (`CRC32`)** (`0x0676391F` stock).

### Host Executable (`F1FT-14F397-AG.VBF`) — 4 layers
0. **L0 — Runtime `~CRC-32C` tail** (`flash 0x000F4E30`, `0x46C3AE4E` stock, between `0xB0F0FFFF` sentinels): bitwise-NOT Castagnoli CRC-32C (`0x82F63B78`) over `[0x10000..0x10224) + [0x10228..0xF4E30)`. Checked at runtime by `0x840A4–0x840B4`.
1. **L1 — `BootNfo` IEEE `CRC-32`** (`flash 0x00010224`, `0x0CBC60C1` stock): `zlib.crc32` over the `0xE4E38`-byte payload excluding those 4 bytes (covers L0).
2. **L2 — VBF block `CRC16-CCITT`** (`0x564A` stock).
3. **L3 — VBF header `file_checksum` (`CRC32`)** (`0xA07D1048` stock).

### Vision DSP (`F1FT-14F397-BE.VBF`) — 6 layers
- VBF `file_checksum` (`0x1EF92C70` stock), Block 0/1/2 `CRC16-CCITT` (`0xC873` / `0xDB8E` / `0xDB8E`), wrapper `crc_comp` (`0xA6A09E1D`, directly reported as UDS `22 FD 22` word 2), wrapper `crc_uncomp` (`0x27261A63`), `BootNfo+0x24` `CRC32` (`0xE5905286`), and exact Stage-1 boot-table walk (`wbits=11`, terminator at `uncomp_len - 4`).

---

## 3. Verified Deliverables (17 Clean VBFs: 7 CAL + 6 M32R EXE + 4 DM6437 DSP)

Every M32R CAL passes **39/39** on live `0x000AD1B4` emulation (`verify-matrix`), every M32R EXE passes **4/4** on `verify-exe` (`cargo test` **30/30 PASS**), and every DM6437 DSP VBF passes **6/6** on `build_dsp_vbf.py verify` + `dis6x` readback. See [`patches/00_FLASH_GUIDE.md`](patches/00_FLASH_GUIDE.md) for full flashing instructions and safety rules.

### 3.1 M32R Calibration VBFs (`patches/F1FT-14F398-AG_*.VBF` — flash ONE at a time)

| File | Scope | Changes vs. Stock | `BootNfo+0x1C` / `CRC16` / `FileCRC32` | Verification |
|---|---|---|---|---|
| [`F1FT-14F398-AG_AHB_35_25_2s.VBF`](patches/README_AHB_35_25_2s.md) | AHB only (`Rec 27–29`) | `V_ON` 40→**35 km/h**, `V_OFF` 31→**25 km/h**, P1 dark-confirm 4.0→**2.0 s** (LKA/LCA/AEB stock) | `0x3D2B7DA3` / `0x0A2D` / `0xE84B8AD8` | ✅ 4/4 CRC · 39/39 `0xAD1B4` (+18.9% HB time) |
| `F1FT-14F398-AG_AHB_35_25_2s_SIGNFIX.VBF` | AHB `35/25/2s` + Option A2 Sign-Fix (`Rec 27–29`) | `AHB_35_25_2s` + road-sign false-dip suppression (`+0x5C=-100`, `+0x5F=0`, `+0x60=35.0`, `+0x6C=4.5`, `+0x4E=10`, `+0x44=-0.5`, `+0x4D=32`, `+0x50=140`) | `0xE414DC5E` / `0x3351` / `0x8B98760A` | ✅ 4/4 CRC · 39/39 `0xAD1B4` · `sim-ahb` PASS |
| `F1FT-14F398-AG_LKA35_LCA35_HOLD12_AHB30_25_1p5s.VBF` | LKA/LCA (`Rec 2–12, 19`) + AHB (`Rec 27–29`) | LKA arm → **35 km/h**, LKA hold 6→**12 s**, LCA arm 80→**35 km/h**; AHB `V_ON/V_OFF` → **30/25 km/h**, P1 → **1.5 s** | `0xF289E516` / `0x7A06` / `0x7B58B0F5` | ✅ 4/4 CRC · 39/39 `0xAD1B4` |
| `F1FT-14F398-AG_LCA_BALANCED_REC5.VBF` | LCA tuning (`Rec 5` only) | `T_LA` (`+0x5FC`) 0.5→**0.8 s**, `L_max` (`+0x600`) 60→**95 m**, `K_head0` (`+0x614`) 0.4→**0.675** | `0x75BA07ED` / `0x9D0F` / `0x62180895` | ✅ 4/4 CRC · 39/39 `0xAD1B4` |
| `F1FT-14F398-AG_LKA35_LCA35_HOLD12_AHB30_25_1p5s_LCA_BALANCED_REC5.VBF` | Combined LKA/LCA + AHB + LCA Balanced | Combines `LKA35_LCA35_HOLD12_AHB30_25_1p5s` with `LCA_BALANCED_REC5` | `0x38D89D63` / `0x227B` / `0x1F36817F` | ✅ 4/4 CRC · 39/39 `0xAD1B4` |
| `F1FT-14F398-AG_LKA35_LCA35_HOLD12_AHB30_25_1p5s_LCA_BALANCED_REC5_SIGNFIX.VBF` | Combined + Option A2 Sign-Fix (`Rec 27–29`) | Full combined CAL + Option A2 road-sign filter (`+0x4E=10`, `+0x50=140`) for stock `R0x35` (`1.125×`) gain | `0xE1E73C9E` / `0x1B07` / `0x7CE57DAD` | ✅ 4/4 CRC · 39/39 `0xAD1B4` · `sim-ahb` PASS |
| `F1FT-14F398-AG_LKA35_LCA35_HOLD12_AHB30_25_1p5s_LCA_BALANCED_REC5_SIGNFIX_NV.VBF` | Combined + Option A2-NV (`Rec 27–29`) | Full combined CAL + Option A2 road-sign filter tuned for **Night Vision `R0x35 1.5×`** (**`+0x4E=14`**, **`+0x50=155`**) | `0xE597E0B0` / `0xE98E` / `0x032B060F` | ✅ 4/4 CRC · 39/39 `0xAD1B4` · `sim-ahb` PASS |

### 3.2 M32R Executable VBFs (`patches/F1FT-14F397-AG_*.VBF` — flash ONE at a time)

| File | Patch spec | What it adds | `L0 ~CRC32C` / `L1 BootNfo` / `L2 CRC16` / `L3 FileCRC32` | Verification |
|---|---|---|---|---|
| `F1FT-14F397-AG_298HOOK_TIER0.VBF` | `patches/exe_298_hook_tier0.patch` | `0x2548C` → `0x1013C` Tier 0 `HS 0x298` hook: exports vertical target elevation angle `q` on free `b0[1:0]:b1` (10-bit) + saturated camera brightness on `b2[5:0]` for HCM dynamic Bi-Xenon aiming | `0x19F6336E` / `0x62F23865` / `0x5DC1` / `0x5FE55C2B` | ✅ 4/4 `verify-exe` · `cargo test` 30/30 |
| `F1FT-14F397-AG_FRAMEGRABBER.VBF` | `patches/exe_raw_frame_grabber.patch` | UDS `0x35/0x36/0x37` Raw Frame Grabber (HPI `0x4F3EC` + DRI, 156 B/block, `0x032E40` + `0x08BFF8`) for reading full `752×480` 10-bit DSP CCDC frames over OBD-II | `0x2E3B32C4` / `0x4606AF0F` / `0xEA68` / `0xCF50C9D9` | ✅ 4/4 `verify-exe` · 721 920 B emulation PASS |
| `F1FT-14F397-AG_TIER0_FRAMEGRABBER.VBF` | `patches/exe_tier0_plus_framegrabber.patch` | Combined Tier 0 `0x298` hook + UDS `0x35/0x36/0x37` Raw Frame Grabber (zero flash/RAM overlap) | `0x710EAFE4` / `0x2848F7AB` / `0xE1E3` / `0x30C885BA` | ✅ 4/4 `verify-exe` · `sim-uds-upload` PASS |
| `F1FT-14F397-AG_NIGHTVISION_1p5x.VBF` | `patches/exe_night_vision_1p5x.patch` | State 2 dynamic `MT9V024 R0x35` analog gain boost (`1.125× → 1.50×`, `#31→#41` hysteresis + exact `3/4` `ambient_lux` compensation; pair with `*_SIGNFIX_NV.VBF`) | `0xA9E9326E` / `0x714394C0` / `0xBDCB` / `0x4A5FAA47` | ✅ 4/4 `verify-exe` · `night_vision` 4/4 PASS |
| `F1FT-14F397-AG_NIGHTVISION_2p0x.VBF` | `patches/exe_night_vision_2p0x.patch` | Stronger State 2 `MT9V024 R0x35` boost (`1.125× → 2.00×`, `#31→#55` hysteresis + exact `9/16` `ambient_lux` compensation) | `0xA6178867` / `0xB6952B2D` / `0x12E1` / `0x32688778` | ✅ 4/4 `verify-exe` · `night_vision` 4/4 PASS |
| `F1FT-14F397-AG_TIER0_FG_NV1p5x.VBF` | `patches/exe_tier0_fg_nv1p5x.patch` | **All-in-one M32R EXE:** Tier 0 `0x298` hook + Raw Frame Grabber + Night Vision `1.5×` (840 B total, 0 overlap; pair with `*_SIGNFIX_NV.VBF`) | `0x9E2433C4` / `0x55B703AA` / `0x0A62` / `0xDAEA3FB5` | ✅ 4/4 `verify-exe` · `sim-uds-upload --full-frame` PASS |

### 3.3 TI DM6437 DSP VBFs (`dsp_re/builds/F1FT-14F397-BE_*.VBF` — flash ONE at a time)

| File (`dsp_re/builds/`) | Scope | What it adds | `FileCRC32` / Blk0 `CRC16` / `crc_comp` (`FD22` w2) / `BootNfo` | Verification |
|---|---|---|---|---|
| `F1FT-14F397-BE_T30_SMOKE.VBF` | `T3.0` Smoke-Test | `0x811E5EB8 → 0x81221200` (352 B, 22 sec): writes 64 B telemetry @ `0x80A70000` (`"T30!"`, `frame_cnt`, `raw_img_ptr`, `lane_flags`, `BCACHE_wbInv`) | `0x8A442301` / `0x9913` / **`0x488E9D58`** / `0xEC376A51` | ✅ 6/6 `build_dsp_vbf.py verify` · `dis6x` OK |
| `F1FT-14F397-BE_T32_CANNY_2p5.VBF` | `T3.2` Faded-Lane Canny | `0x81160D54` `MVKH.S2` `3.0f → 2.5f` (-16.7% adaptive edge threshold, 21 sec) | `0x1EFF2F11` / `0xB247` / **`0x2659F3FB`** / `0x3EEAA76D` | ✅ 6/6 `build_dsp_vbf.py verify` · `dis6x` OK |
| `F1FT-14F397-BE_T30_T32_CANNY_2p5.VBF` | `T3.0` + `T3.2` Combined | `T3.0` `0x80A70000` smoke telemetry + `T3.2` Canny `2.5f` (22 sec) | `0x93C966A8` / `0x2293` / **`0xD1B404CE`** / `0xEF6B2E7B` | ✅ 6/6 `build_dsp_vbf.py verify` · `dis6x` OK |
| `F1FT-14F397-BE_T33_ROADEDGE_PROTO.VBF` | `T3.3` Road-Edge Fallback | 9 376 B fixed-point asphalt/shoulder edge fallback (24 sec, `type=7`, `conf=60.0f`, `0x80A70000` `"T33!"` telemetry; never overwrites active painted lanes) | `0xB5706E76` / `0x5911` / **`0xC9BCA3CD`** / `0x374173D4` | ✅ 6/6 `build_dsp_vbf.py verify` · Host C 9/9 PASS |

---

## 4. Tooling (`tools/` & `dsp_re/tools/`)

- **`tools/m32r_emu/`** (Rust M32R `M32192` + FPU + HPI emulator & VBF resealer, **`cargo test` 30/30 PASS**):
  - `verify-exe --vbf <VBF>` — 4-layer M32R EXE integrity check (`~CRC-32C`, `BootNfo`, `CRC16`, `CRC32`)
  - `reseal-exe --vbf <ORIG> --patch <PATCH> --out <OUT>` — apply patch file and reseal all 4 EXE layers
  - `verify-matrix --cal <CAL.VBF>` — execute live M32R `0x000AD1B4` across all `13 LKA × 3 AHB = 39` record combinations
  - `load-ahb-cal`, `sim-ahb`, `sim-vision`, `patch-cal`, `fix-crc`, `replay-log`, `batch-replay`, `sim-uds-upload --full-frame`
- **`tools/build_ahb_signfix_cal.py`** — 4-layer-verified AHB road-sign false-dip (`SIGNFIX` / `SIGNFIX_NV`, Option A2) `Rec 27–29` calibration builder.
- **`tools/build_lca_cal.py`** — parameterized, 4-layer-verified single-record LCA calibration builder (`T_LA`, `L_max`, `K_head0`).
- **`tools/build_tier0_298_patch.py`** — builds, disassembles, and reseals `F1FT-14F397-AG_298HOOK_TIER0.VBF` and `exe_298_hook_tier0.patch`.
- **`tools/build_framegrabber_patch.py`** — builds and reseals `F1FT-14F397-AG_FRAMEGRABBER.VBF` and `F1FT-14F397-AG_TIER0_FRAMEGRABBER.VBF`.
- **`tools/build_night_vision_patch.py`** — builds and reseals `NIGHTVISION_1p5x`, `NIGHTVISION_2p0x`, and `TIER0_FG_NV1p5x` M32R EXE VBFs.
- **`tools/ipma_frame_grabber.py`** — Tore-Free Frame Grabber v2 OBD-II / ISO-TP (`0x706`/`0x70E`) client: dumps `752×480` 10-bit/8-bit PGM frames with **`--auto-fifo`** (7-buffer CCDC ring + 4-entry pinned FIFO resolution), **`--read-t30-smoke`** (64 B `0x80A70000` telemetry decode), and **`--self-test`**.
- **`dsp_re/tools/build_dsp_vbf.py`** — TI DM6437 DSP (`F1FT-14F397-BE`) `wbits=11` VBF builder, 6-layer verifier (`verify`), and round-trip self-test (`selftest`).

---

## 5. Key Documentation

- [`patches/00_FLASH_GUIDE.md`](patches/00_FLASH_GUIDE.md) — complete flashing guide for all 17 VBFs (7 CAL + 6 EXE + 4 DSP), exact checksums, verification commands, and removed-patch warnings
- [`docs/AHB_ROAD_SIGN_FALSE_DIP_RE.md`](docs/AHB_ROAD_SIGN_FALSE_DIP_RE.md) — 200/200 B `Rec 27–29` map, AHB road-sign false-dip static RE, 31-log night CAN analysis, Option A2 / A2-NV calibration & Option B EXE specs
- [`docs/NIGHT_VISION_R0x35_GUIDE.md`](docs/NIGHT_VISION_R0x35_GUIDE.md) — `MT9V024 R0x35` State 2 analog gain boost (`1.5×`/`2.0×`), anti-oscillation hysteresis, exact `ambient_lux` compensation, and `SIGNFIX_NV` pairing
- [`dsp_re/findings/WS8_DSP_PATCHES_T30_T32_T33.md`](dsp_re/findings/WS8_DSP_PATCHES_T30_T32_T33.md) — DM6437 DSP `T3.0` smoke-test, `T3.2` Canny `2.5f`, and `T3.3` road-edge fallback builds & verification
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

Modifying ADAS calibration or executable/DSP firmware changes steering, braking, and lighting behavior outside factory-validated envelopes. Always back up the stock `F1FT-14F398-AG` calibration, `F1FT-14F397-AG` M32R executable, and `F1FT-14F397-BE` DSP firmware via UDS before flashing, verify every VBF with `m32r_emu` / `build_dsp_vbf.py`, and test strictly in a safe, closed environment with live CAN monitoring. Road use has type-approval and legal implications.
