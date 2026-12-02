# TI TMS320DM6437Q DSP (`F1FT-14F397-BE`) — Deep Closure of Lane Detection, `FDLAlgo` / `clothoidtracker`, `LDObstacleTracker`, `AutoCalibrate`, `Blockage` & ROM Calibration Banks

> **Workstream:** W1-DSP-LANE-CAL  
> **Target:** Ford Focus Mk3.5 IPMA (Continental CSF2F0, TI TMS320DM6437Q C64x+ Vision DSP, `F1FT-14F397-BE`)  
> **Primary Evidence:** `tools/dsp/dsp_full.dis`, `tools/dsp/refs.tsv`, `tools/dsp/strings.tsv`, `firmware/stock/extracted/F1FT-14F397-BE.dsp_inflated.bin`  
> **Builds Upon (zero duplication):** `docs/architecture/dsp_dm6437_architecture.md`, `docs/dsp/WS6_deep_closure.md`, `docs/dsp/WS7_DEEP_PIPELINE_AND_HPI_MAP.md`  
> **Evidence Tags:** `[VERIFIED]` = directly proven from C64x+ disassembly and/or `.cinit`/`.const` bytes; `[HYPOTHESIS]` = engineering inference from surrounding verified structure/units.

---

## Executive Summary & Corrections to Earlier Notes

1. **Unified U-D-U^T Software-Float Kalman Architecture (`[VERIFIED]`):** All 6 trackers in the Continental LD kernel (`LDBoundaryTracker`, `LDObstacleTracker`, `LDDashedSegmentTracker`, `LDLaneTracker`, `LDYawRateEstimator`, `ClothoidTracker`) inherit from **`LDUDUtKalman`** (`0x811BBF0C..0x811BDB14`), running a Bierman–Thornton U-D-U^T factorized Kalman filter over a **custom 64-bit software floating-point representation** `{int32_t mantissa_q30, int32_t exp_biased_0x380}` (`LDUDUtMatrix.cpp`, `0x8117C7A8..0x81181A20`) to bypass fixed-point C64x+ IEEE-754 overhead.
2. **`FDLAlgo` & `clothoidtracker` (`[VERIFIED]`):** `FDLAlgo` (`ctx+0xE8C58`) is a **Far-Distance Lane** clothoid refiner gated by `ctx+0x894` (`=1` stock). It owns **two 2-state** `ClothoidTracker` Kalman instances (`fdl+0x0400` Left, `fdl+0x0E10` Right; size `0xA10` each) estimating `[C0, C1]` with `Q_C0 = 4e-5`, `Q_C1 = 3e-6`, `0.05` residual gate, `3.0` outlier gate, `0.75/0.25` adaptive measurement variance IIR, `1.2` inflation, and `0.01` variance floor.
   - **WS6 Offset Correction (`[VERIFIED]`):** The FDL output clothoid slots written by `0x8116F040` and shifted by camera lateral offset (`ctx+0x758`) at `0x8114F920..FA0C` are at **`ctx+0xE8C38..0xE8C54`** (NOT `ctx+0xD8C20..0xD8C4C` as mistyped in WS6).
3. **`MarkerType` (`0x8112F12C` & `0x8112F608`) & `LDObstacleTracker` (`0x811161A4`) (`[VERIFIED]`):**
   - `0x8112F12C` iterates `7 × 0x36D0`-byte boundary track records (`ctx+0x4B178`), classifies candidate `{0=DASHED, 1=SOLID, 2=UNKNOWN}` via `track+0x1CB0` and `track+0x1DD4 > 0.70f`, integrates `v * dt` (`ctx+0xA84 * ctx+0xA88`), and switches confirmed `track+0x1810` at **`25.0 m`** — with **three fast-switch paths** (immediate switch on `SOLID`, short-range `<3.0 m` dash/gap check, and high-confidence `>0.90f` dashed check).
   - `0x8112F608` (called from `0x8115CA10`, `LaneDetectionAlgoFeatures.cpp`) groups **44-byte** collinear segment/Botts-dot records (`ctx+0xE6E80`, count `ctx+0xE7A88`, min `5` segments, `0.1 m / 0.3 m / 0.6 m` spacing gates) into up to **7 × 52-byte** derived records at **`ctx+0x48DBC..0x48F27`** (count at `ctx+0x48F28`).
   - `LDObstacleTracker` instantiates **7 × 4-state U-D-U^T Kalman filters** (`ctx+0x7C4C0`, stride `0xAB8 = 2744 B`, one per lane boundary track) tracking obstacle edges along each lane boundary corridor (`track+0x3F4`, `track+0x1074`) to clamp occlusion/view-range (`track+0x1774 = ctx+0x4C8EC`, `ctx+0x80FC8`, default `400`). Zero fields export to `0x80A52610`.
4. **`AutoCalibrate` (`0x8114B430`) & `ApplyTrackedPitch` (`0x8114D084/DA14`) (`[VERIFIED]`):** Online pitch/yaw self-calibration uses **two 256-bin histograms (`LDHistogram` at `ctx+0x4A140` and `ctx+0x4A95C`)** spanning `±3.0°` / `±4.0°`, gated by straight-road curvature `<0.003 1/m` (`R > 333 m`), `±15%` (`[0.85, 1.15]`) scale plausibility, `0.10°` convergence deadband, `(0.3°)^2 = 2.74156e-5 rad²` variance threshold, and hard clamps of `±4.0°` (online step) and `±5.0°` (calibrated output). The **`[-20.0°, +5.0°]`** camera pitch validity check resides in `0x811E2CEC` (`0x811E2F74`) and `LaneDetectionAlgoInit` (`0x81155C14..44`), while `±20.0°` (`±0.349066 rad`) is the Signal Monitor display/check range (`0x811052E4..53DC`). Output writes to `0x80A526A0` (`0x2010 +0x400`) and `0x80A526B4` (`0x2010 +0x414` → DID `41BB`) via `0x811E5514` → `0x811E8F54/8F20`.
5. **`Blockage` (`0x811B8560..0x811B98B0`) (`[VERIFIED]`):** Runs on a `384`-tile (`16×24`, `116 B/tile` at `ctx+0xF1A50`) grid with intensity variance threshold `35.0f`, per-tile counters (`>1000` blocked, `>10` degraded, cap `16000`), **a vehicle speed gate `v_ego > 15.0 m/s` (`54.0 km/h`) at `0x811B8EAC`** (correcting WS6, which mistook `15.0f` for a tile threshold!), dual multiplicative IIR accumulators (`1.01/0.90` fast, `1.006/0.97` slow, clamped `[0.01, 1.0]`), and a 3-state hysteretic FSM (`0=clear, 1=partial, 2=blocked`) packed as a 2-bit bitmask `{0,1,2,3}` into `0x80A52610[31]` (`+0x7C` → M32R DTC `1E1E`).
6. **ROM Calibration Banks `0x80A4DCC8` & `0x80A4E388` (`[VERIFIED]`):** Completely decoded via `0x811D7604`, `0x811D8040..8408`, `0x811E2CEC`, `0x811BF3C0..580`, and `0x811F19A4`. `0x80A4DCC8` holds **6 Ford vehicle platform records** (`6 × 0xC0 B`: Focus C346, Focus ST, Kuga C520, C-Max C344, Focus alt, Transit Connect V408), while the 235-word `.cinit` record `0x80A4E388..0x80A4E730` comprises **3 contiguous tables**: (a) 6 VDY/camera floats (`0x80A4E388..9F`), (b) **7 × `0x58`-byte chassis/wheelbase/camera geometry sub-records** (`0x80A4E3A4..E60B`, including Transit Connect SWB `2.662 m` and LWB `3.062 m`), and (c) **73 words (`292 B`) of TSR ROM defaults** (`0x80A4E60C..E72F`, copied to `0x80A52EFC` by `0x811F19A4`).

---

## 1. Translation Unit Map & `LaneContext` (`A11 = 0x8081F298`) Complete Struct Map

### 1.1 Exact `.cpp` Translation Unit Address Ranges (`[VERIFIED]`)

Derived from assert-string cross-references in `refs.tsv` + `strings.tsv`:

| Code Range | Assert Refs | Continental Source File | Role in Pipeline |
|---|---:|---|---|
| `0x81110618..0x81131154` | 33 | `src\kernel\LaneDetectionAlgoTLB.cpp` | `TrackObstacles` (`811161A4`), `TrackMarkerHeights` (`81117ED4`), `TrackLB` (`81122878`), `NewLBTracks` (`81128BE0`), `MarkerType` (`8112F12C`/`F608`), `MarkerConf` (`8113004C`) |
| `0x81131F9C..0x811502E0` | 27 | `src\kernel\LaneDetectionAlgo.cpp` | `YawRate` (`81131C04`), `LaneTracker` (`8113A298`), `UpdateLane` (`8113D240`), `Ambiguous` (`811456D8`), `ConfCalc` (`8114708C`), `AutoCalibrate` (`8114B430`/`CEF4`), `ApplyTrackedPitch` (`8114D084`/`DA14`), `Step` (`8114DED0`) |
| `0x811554CC..0x811598CC` | 5 | `src\kernel\LaneDetectionAlgoInit.cpp` | `Init` (`811554CC`/`81158000`), `Reset` (`81158EB0`), `Deinit` (`81159450`), `Construct` (`811596E0`) |
| `0x8115A860..0x81162258` | 13 | `src\kernel\LaneDetectionAlgoFeatures.cpp` | `FindLaneBounds` (`8115C224`/`B770`), `Group` (`8115BA90`), `Extract` (`8115FB24`/`FE24`), `Threshold` (`81160D00`), `Canny` (`81161F80`) |
| `0x811633D8..0x8116A8B4` | 8 | `src\kernel\LDLaneSensor.cpp` | Measurement model / Jacobian sensor for `LDLaneTracker` |
| `0x8116A8B4..0x81170860` | 8 | `src\kernel\FDLAlgo.cpp` | Far-Distance Lane refiner (`Step` `8116F040`, `Init` `811704D8`, `Reset` `811706A8`, `Deinit` `81170744`, `Ctor` `811707E0`) |
| `0x81176F54..0x8117C698` | 14 | `src\kernel\LDObstacleTracker.cpp` | 4-state U-D-U^T Kalman obstacle tracker per boundary track |
| `0x8117C7A8..0x81181A20` | 12 | `src\kernel\LDUDUtMatrix.cpp` | Custom 64-bit `(Q30 mantissa, exp_0x380)` software-float matrix math |
| `0x81181D00..0x81185E90` | 12 | `src\kernel\LDLaneTracker.cpp` | Coupled ego-lane U-D-U^T Kalman tracker |
| `0x81186C48..0x8118AA6C` | 11 | `src\kernel\LDBoundaryTracker.cpp` | 4-state U-D-U^T Kalman lane boundary clothoid tracker |
| `0x811A6D28..0x811A9304` | 28 | `src\kernel\LDYawRateEstimator.cpp` | U-D-U^T Kalman yaw-rate / bias estimator |
| `0x811B8560..0x811B98B0` | 1 | `src\kernel\LaneDetectionAlgoBlockage.cpp` | 384-tile camera blockage / low-visibility FSM |
| `0x811BA078..0x811BB990` | 12 | `src\kernel\LDDashedSegmentTracker.cpp` | Per-track dashed segment height/period Kalman tracker |
| `0x811BBF0C..0x811BDB14` | 21 | `src\kernel\LDUDUtKalman.cpp` | Shared Bierman–Thornton U-D-U^T Kalman filter core |
| `0x811C5024..0x811C6420` | 7 | `src\kernel\clothoidtracker.cpp` | 2-state `[C0, C1]` U-D-U^T Kalman clothoid refiner (owned by `FDLAlgo`) |
| `0x811D6B04..0x811D7458` | 20 | `src\kernel\Lane.cpp` | Output lane container getters/setters (`0x8081EC88..ED94`) |

### 1.2 Complete `LaneContext` (`A11 = 0x8081F298`, size `~0xFC850` ≈ 1.03 MB) Struct Map (`[VERIFIED]`)

Every offset below is verified against `LaneDetectionAlgoInit.cpp` (`0x81158000..0x811598CC`), `LaneDetectionAlgo.cpp`, `LaneDetectionAlgoTLB.cpp`, `FDLAlgo.cpp`, and `LaneDetectionAlgoBlockage.cpp`:

| `ctx` Offset | Absolute DDR2 | Size / Stride | Type / Sub-Object | Verified Role & Consumers |
|---|---:|---:|---|---|
| `+0x06CC..0x06E8` | `0x8081F964` | 8 × `u32` | Adaptive edge thresholds | 4 active Canny threshold slots (`+0x6DC..6E8`, `0x81160D00` → `0x81161F80`) |
| `+0x06F4` | `0x8081F98C` | `int32` | `min_edge_thresh` | ROM init `18` (`0x81156E68`), halved to `9` when `ctx+0x70C != 0` (`0x81161234`) |
| `+0x06F8` | `0x8081F990` | `int32` | `max_edge_thresh` | ROM init `500` (`0x81156FA0`) |
| `+0x070C` | `0x8081F9A4` | `u32` | `low_contrast_flag` | Set `1` (`0x8114DD8C`) / cleared `0` (`0x8114DE94`) from `ApplyTrackedPitch_2` (`0x8114DA14`); halves min edge threshold `18 → 9` |
| `+0x071C..0x0734` | `0x8081F9B4` | floats | Online cal angles & deltas | `AutoCalibrate` (`0x8114BF88..C240`): pitch/yaw calibration accumulators & offsets (`+0x71C`, `+0x720`, `+0x730`, `+0x734`) |
| `+0x0744..0x0748` | `0x8081F9DC` | floats | Nominal pitch / height | Camera pitch validated `[-20°, +5.05°]` (`0x81155C00..44`) |
| `+0x0758` | `0x8081F9F0` | `float` | `cam_lat_offset` (m) | Subtracted from Left/Right clothoid `y0` after `FDLAlgo` (`0x8114F924..FA0C`) |
| `+0x0770..0x0774` | `0x8081FA08` | 2 × `u32` | `img_width`, `img_height` | Checked in `Blockage` (`<= 768`, `<= 512`, `0x811B8574..EC`) |
| `+0x0784` | `0x8081FA1C` | `float` | `near_lookahead_m` | Near ROI distance (default `7.5 m`), used in `MarkerType` span `far - near` (`0x8112F370`) |
| `+0x07DC..0x07F0` | `0x8081FA74` | params | Camera focal/ROI geometry | Passed to `FDLAlgo::Init` (`0x81158808`), `Blockage` (`0x811B8580..D8`) |
| `+0x0840` | `0x8081FAD8` | `float` | `far_lookahead_m` | Far ROI distance (default `60.0 m`), passed to `LDObstacleTracker::Init` (`0x81158430`) & `MarkerType` (`0x8112F374`) |
| `+0x0844..0x084C` | `0x8081FADC` | floats | ROI / focal geometry | Passed to `LDObstacleTracker::Init` (`0x81158434`) and `FDLAlgo::Init` (`0x81158800..36`) |
| `+0x085C..0x0868` | `0x8081FAF4` | 2×f32, 2×Q10 | Marker width gates | `0.07f / 0.60f` m (`+0x85C/+0x860`) and Q10 `71 / 614` (`+0x864/+0x868`) |
| `+0x087C..0x08A4` | `0x8081FB14` | 11 × `u32` | **Pipeline Feature Gates** | Hardcoded in `0x811E32C4..F2` & `0x811E5D28..A0`: `+87C=1`, `+880=1 (AutoCal)`, `+884=1 (AutoCal/Finish)`, `+888=0 (alt Preproc)`, `+88C=1`, `+890=1 (Preproc/Extract2)`, **`+894=1 (FDLAlgo)`**, **`+898=1 (Blockage)`**, **`+89C=1 (TrackMarkerHeights)`**, `+8A0=2`, `+8A4=0` |
| `+0x08C4..0x0930` | `0x8081FB5C` | floats | Lookahead / track limits | `100.0f` (`+0x8C4`), `LDObstacleTracker` param (`+0x8D4`), `LDBoundaryTracker` param (`+0x8FC`), `25.0f` (`+0x930`) |
| `+0x0A24..0x0A28` | `0x8081FCBC` | 2 × `float` | Pitch/cal bounds | Validated against `[-20°, +5.05°]` in `LaneDetectionAlgoInit` (`0x81155C50..74`) |
| `+0x0A84` | `0x8081FD1C` | `float` | `dt_sec` | Frame delta time (s); `v * dt = ctx+0xA88 * ctx+0xA84` (`0x8112F274..AC`) |
| `+0x0A88` | `0x8081FD20` | `float` | `v_ego_mps` | Ego vehicle speed (m/s); gated `> 15.0 m/s` (`54 km/h`) in `Blockage` (`0x811B8EA0..EC`) |
| **`+0x0AA8`** | `0x8081FD40` | `LDYawRateEstimator` | **Yaw-Rate Kalman** | Init `0x811A834C` (`0x81158954..68`), Reset `0x811A8AC8`, Step `0x81131C04` |
| `+0x123CC..0x12583` | `0x80831664` | flags/state | Frame kinematics & flags | Used by `YawRate` (`+0x123CC`), `AutoCalibrate` (`+0x123D1`, `+0x12569`, `+0x12583`), `Init` (`+0x12570..7E`) |
| `+0x33200` | `0x80852498` | edge list | Extracted Canny/edge table | Consumed by `TrackLB` (`0x811229E4`), `TrackObstacles` (`0x81116F84`), `MarkerConf` (`0x8113004C`), `Blockage` (`0x811B890C`) |
| `+0x3F1F8..0x3F207` | `0x8085E490` | flags | Feature/image validity | Checked by `Blockage` (`+0x3F1FD` @ `0x811B85B4`, `8F28`, `9444`) |
| `+0x458D0` | `0x80864B68` | table | Grouped feature segments | Consumed by `TrackLB` (`0x81124CD0..5664`) |
| `+0x47AA8` | `0x80866D40` | array | Track association / scratch | Reset `0x81158F20`, Finish `0x8114FB8C` |
| **`+0x48DBC..0x48F27`** | `0x80868054` | **7 × `52 B`** | **Derived Botts/Segment Tracks** | Written by `0x8112F608` (`0x8112FE12..FEAC`), count (`0..7`) at **`+0x48F28`** (`0x8112F788`, `FE34`) |
| `+0x48F38..0x48FCC` | `0x808681D0` | scalars | Pitch/yaw/lane offsets | `+0x48F38/3C` (`YawRate`), `+0x48F44` (`ApplyTrackedPitch`), `+0x48F98/A8` (fallback lane offset when `FDLAlgo` off, `0x8114F968`), `+0x48FC8/CC` (`UpdateLane`) |
| `+0x49590..0x495F8` | `0x80868828` | counters/cal | Edge count & AutoCal state | `+0x49590` (feature count checked vs `16` in `Blockage`, `0x811B8EC0`), `+0x4959C` (`AutoCalibrate_alt`), `+0x495DC/F8` (`AutoCalibrate`) |
| **`+0x4A140`** | `0x808693D8` | `0x81C` B | **`LDHistogram[0]` (Pitch)** | 256-bin histogram for online pitch calibration (`0x811EBBC8`, `0x8114B430`) |
| **`+0x4A95C`** | `0x80869BF4` | `0x81C` B | **`LDHistogram[1]` (Yaw)** | 256-bin histogram for online yaw calibration (`0x811EBBC8`, `0x8114B430`) |
| **`+0x4B178..0x63127`** | `0x8086A410` | **7 × `0x36D0 B`** | **Boundary Track Records[7]** | `14032 B/track` (`7 × 14032 = 0x17FB0 B`). Key per-track offsets in §2.1 below |
| **`+0x63190..0x66AD0`** | `0x80882428` | `LDLaneTracker` | **Ego-Lane Kalman Tracker** | Object base `+0x631A8` (`0x81184858`/`4EF0`/`5D80`), matrices `+0x63190`, `+0x66AA8`, `+0x66ABC`, `+0x66AD0` |
| `+0x6DD38..0x6DE88` | `0x8088CFD0` | lane state | Tracking state & matrices | `+0x6DD38` (passed to `FDLAlgo` `0x8114F7C4`), `+0x6DD48` (`lane_state` `{0..4}`), `+0x6DD4C`, `+0x6DD5C`, matrices `+0x6DE60/74/88` |
| `+0x6E4E4..0x6E528` | `0x8088D77C` | indices | Active Left/Right Track IDs | `+0x6E4E4` (neighbor/matched IDs in `MarkerConf`), **`+0x6E4F0`** = `left_track_idx` (`-1` if none), **`+0x6E4F4`** = `right_track_idx` (`-1` if none) |
| **`+0x6E530..0x74227`** | `0x8088D7C8` | **7 × `0xD48 B`** | **`LDBoundaryTracker[7]`** | `3400 B/inst` (`0x8115849C`), 4-state U-D-U^T Kalman per track (`0x81189538`) |
| **`+0x74258..0x78C7F`** | `0x808934F0` | **7 × `0xA98 B`** | **`LDDashedSegmentTracker[7]`** | `2712 B/inst` (`0x81158474`), dashed segment height/period tracker (`0x811BAAF4`) |
| `+0x78C80..0x7C4BF` | `0x80897F18` | `0x3840 B` | Boundary/dash work area | Used by `TrackLB` (`0x8112488C`) |
| **`+0x7C4C0..0x80FC7`** | `0x8089B758` | **7 × `0xAB8 B`** | **`LDObstacleTracker[7]`** | `2744 B/inst` (`0x81158488`), 4-state U-D-U^T Kalman per track (`0x8117756C`) |
| **`+0x80FC8`** | `0x808A0260` | table | **Obstacle Occlusion Cutoff** | Shared between `TrackObstacles` (`0x811167F0..6CCC`) and `NewLBTracks` (`0x81128EF8`, `9194`) |
| `+0xE6E78..0xE7A8B` | `0x80906110` | `N × 44 B` | **Raw Segment/Botts Buffer** | 44-byte records at `+0xE6E80`, count at `+0xE7A88` (`0x8112F610..30`, max ~70 records) |
| `+0xE8A54..0xE8C37` | `0x80907CEC` | cal/lane | Pre-FDL cal & lane staging | `+0xE8A54` (`AutoCalibrate_alt`), `+0xE8A58` (init `0x81158924`) |
| **`+0xE8C38..0xE8C57`** | `0x80907ED0` | **8 × `float`** | **FDL Output Clothoids (L & R)** | **`+0xE8C38..44`**: Left `(y0, psi, C0, C1)`; **`+0xE8C48..54`**: Right `(y0, psi, C0, C1)` (`0x8114F734..FA0C`; corrects WS6 `0xD8C20` typo) |
| **`+0xE8C58..0xF16AF`** | `0x80907EF0` | `~0x8A58 B` | **`FDLAlgo` Instance** | Owns Left `ClothoidTracker` at `fdl+0x0400` (`ctx+0xE9058`) and Right at `fdl+0x0E10` (`ctx+0xE9A68`), state flags at `fdl+0x03F8`, `+0x8A3C..8A50` |
| `+0xF16B0..0xF19D8` | `0x80910948` | profiler | Profiler & timing ring | `PROFILE_STOP` stage ring (`+0xF19D4` index, max `0x28 = 40` stages @ `0x8114F9F8..FA30`) |
| **`+0xF1A44..0xFC850`** | `0x80910CDC` | `0xAE0C B` | **`Blockage` Grid & FSM** | Headers `+0xF1A44/48`, **384 tiles × 116 B** at **`+0xF1A50`**, summary/FSM at `+0xFC7E0..FC830` |

---

## 2. `TrackLB`, `MarkerType`, `MarkerConf`, and `LDObstacleTracker`

### 2.1 Boundary Track Record Layout (`7 × 0x36D0` = `14,032 B` at `ctx+0x4B178`) (`[VERIFIED]`)

Every active lane boundary hypothesis (`i ∈ {0..6}`) occupies `track_base = ctx + 0x4B178 + i * 0x36D0`:

| Track Offset | `ctx` Offset (`i=0`) | Type | Verified Meaning & Consumers |
|---|---:|---|---|
| `+0x0008 / +0x000C` | `+0x4B180 / +0x4B184` | scalars | Lateral position / geometry fields (`UpdateLane`, `MarkerConf` `0x811307B0/8B8`) |
| `+0x0014 / +0x001C` | `+0x4B18C / +0x4B194` | scalars | Track metadata (`TrackLB` `0x811252BC/350`) |
| **`+0x0024`** | **`+0x4B19C`** | `u32` | **`track_active`** (`0` = empty slot, `!= 0` = active track; checked by `TrackLB`, `TrackObstacles`, `MarkerType`, `ApplyTrackedPitch`, `Finish`) |
| `+0x0210` | `+0x4B388` | array | Boundary feature / measurement buffer (`TrackLB` `0x81122BE4`, `TrackObstacles`) |
| `+0x03F4` | `+0x4B56C` | array | Obstacle-corridor feature array A (`TrackObstacles` `0x811163E4`, `0x81116704`) |
| `+0x1074` | `+0x4C1EC` | array | Obstacle-corridor feature array B (`TrackObstacles` `0x811163C8`, `0x8111681C`, `0x811169F4`) |
| `+0x174C` | `+0x4C8C4` | scalar | Obstacle candidate count/flag (`TrackObstacles` `0x811166F4`) |
| **`+0x1774`** | **`+0x4C8EC`** | `int32` | **`obstacle_cutoff_row`** (init `0x0190 = 400` @ `0x81116230`; updated by `TrackObstacles` to mask occluded rows) |
| `+0x17FC` | `+0x4C974` | `float` | **Track age / driven distance (m)** (compared vs `300.0f` in `Blockage` `0x811B9024..58`, `TrackLB` `0x811240B4`) |
| `+0x180C` | `+0x4C984` | `u32` | **Track validity / sub-state** (`0` = normal, `1`/`2` = degraded/uninitialized; forces `MarkerType` candidate to `2=UNKNOWN`, `0x8112F158..F228`) |
| **`+0x1810`** | **`+0x4C988`** | `u32` | **`confirmed_marker_type`** (`0=DASHED, 1=SOLID, 2=UNKNOWN`; written by `MarkerTypeDetermination` `0x8112F2B8..F550`, read by `UpdateLane`) |
| `+0x1814` | `+0x4C98C` | `u32` | **Track confidence state (`0..4`)** (indexes ROM LUT `0x81110040 = {0.0, 0.1, 0.6, 0.6, 1.0}` in `ConfCalc`; checked `==4` in `MarkerConf` `0x81130774`) |
| `+0x1824 / +0x1828` | `+0x4C99C / +0x4C9A0` | `int32` | **Neighbor / paired track link IDs** (`-1` if unlinked; verified symmetric link check in `UpdateLane` `0x8113D328..88`!) |
| `+0x1834` | `+0x4C9AC` | `int32` | **Tracked marking contrast** (`floor = (3 * contrast) >> 3` in adaptive `Threshold` `0x81161340..58`) |
| `+0x1AE8..0x1AFC` | `+0x4CC60..+0x4CC7C` | floats | Track longitudinal/lateral metrics (`UpdateLane`, `AutoCalibrate` `0x81149868`, `MarkerConf` `0x8113071C`) |
| `+0x1C9C / +0x1CA0` | `+0x4CE14 / +0x4CE18` | scalars | Obstacle occlusion flags (`TrackObstacles` `0x81117088`, `7260`) |
| **`+0x1CB0`** | **`+0x4CE28`** | `u32` | **`solid_continuous_flag`** (`!= 0` forces `SOLID` candidate in `MarkerType` `0x8112F198..C2`) |
| **`+0x1D08 / +0x1DB4`** | `+0x4CE80 / +0x4CF2C` | Q10 `int32` | **Dash / gap lengths (Q10 m)** (compared `< 0x0C00` = `3.0 m` in `MarkerType` `0x8112F3A8..F3F0`) |
| `+0x1DB8` | `+0x4CF30` | `int32` | Track feature count / validity (`TrackLB` `0x81122C78`, `FDLAlgo` wrapper `0x8114F6C4/758`) |
| **`+0x1DD4`** | **`+0x4CF4C`** | `float` | **`dashed_ratio`** (`> 0.70f` → `DASHED`, `> 0.90f` → fast-switch `DASHED`, `0x8112F1B4..FC`, `F410..1C`) |
| **`+0x1DD8`** | `+0x4CF50` | `u32` | **`prev_candidate_type`** (`0/1/2`) |
| **`+0x1DDC`** | `+0x4CF54` | `float` | **`candidate_dist_m`** (integrates `v * dt` while `candidate == prev_candidate`; switch threshold `25.0 m`) |
| **`+0x1DE0`** | `+0x4CF58` | `float` | **`mismatch_dist_m`** (integrates `v * dt` when candidate disagrees with confirmed type; timeout to `UNKNOWN` at `25.0 m`) |
| **`+0x1DE4`** | `+0x4CF5C` | `float` | **`confirmed_type_dist_m`** (integrates `v * dt` since last type transition) |

### 2.2 `TrackLB` (`0x81122878..0x81128BE0`) & `LDBoundaryTracker` (`0x81186C48..0x8118AA6C`) (`[VERIFIED]`)

- **State Model (`LDBoundaryTracker`, `0x81189538` Init, `0x81189DF8` GetState):**
  Each of the 7 `LDBoundaryTracker` instances (`ctx+0x6E530`, stride `0xD48 = 3400 B`) wraps a **4-state U-D-U^T Kalman filter** (`LDUDUtKalman::Init` `0x811BC1F0` + internal matrices: `4×4` at `+0xCB4`, three `4×1` vectors at `+0xCC8/CDC/CF0/D04`, and two `1×1` scalars at `+0xD18/D2C`). `GetState` (`0x81189DF8`) unpacks the 4 custom-float state components `[y0, psi, C0, C1]` into IEEE-754 `float32` via `exp - 0x380` bit-packing.
- **Per-Frame Execution (`0x81122878`):**
  1. Allocates scratch `LDMatrix` objects (`0x809F08B8`, `0x809F0938`), computes ego kinematics (`0.31831 = 1/π` at `0x81122950`, `0x81122AAC` `v * dt` / yaw-rate motion).
  2. Loops over the 7 boundary tracks (`ctx+0x4B178`, `ctx+0x6E530`): predicts each active `LDBoundaryTracker` via `0x811878AC` (state transition `F`) → `LDUDUtKalman::Predict` (`0x811BBF2C`) → `0x81189F88`.
  3. Associates extracted edge features (`ctx+0x33200`) and grouped segments (`ctx+0x458D0`) to each track's predicted clothoid corridor using scratch tables (`0x809F0138..0x809F0B70`), then runs scalar sequential U-D-U^T Kalman measurement updates (`LDUDUtKalman::Update` `0x811BC0E0`/`0x811BC1EC`).

### 2.3 `MarkerType` (`0x8112F12C`) & Collinear Segment Grouping (`0x8112F608`) (`[VERIFIED]`)

**A. `MarkerTypeDetermination` (`0x8112F12C..0x8112F604`) — Exact Decision & Hysteresis Logic:**
For each active track `i = 0..6` (`track+0x24 != 0`):
1. **Instantaneous candidate (`A3 ∈ {0=DASHED, 1=SOLID, 2=UNKNOWN}`):**
   - If `track+0x180C != 0`: assert `track+0x180C ∈ {1, 2}` (else `assert("LaneDetectionAlgoTLB.cpp", 211)` @ `0x8112F220..38`), set `candidate = 2 (UNKNOWN)`.
   - Else if `track+0x1CB0 != 0` (continuous solid marker detected): `candidate = 1 (SOLID)` (`0x8112F1C0..C2`).
   - Else if `track+0x1DD4 > 0.70f` (`0x3F333333` @ `0x8112F1C4..FC`): `candidate = 0 (DASHED)`, else `candidate = 2 (UNKNOWN)`.
2. **Candidate distance integrator (`ds = v_ego * dt = *(ctx+0xA88) * *(ctx+0xA84)`):**
   - If `candidate == track+0x1DD8`: `track+0x1DDC += ds`.
   - Else: `track+0x1DD8 = candidate`; `track+0x1DDC = 0.0f`.
3. **Confirmed type (`track+0x1810`) transition rules:**
   - If `candidate == track+0x1810`: clear mismatch counter `track+0x1DE0 = 0.0f`; `track+0x1DE4 += ds`.
   - Else (disagreement with confirmed type), confirm switch `track+0x1810 = candidate` (and clear `track+0x1DE0 = track+0x1DE4 = 0`) if **ANY** of 4 paths triggers:
     1. **Primary distance hysteresis (`0x8112F314..30`):** `track+0x1DDC > 25.0f` (`0x41C80000`) m.
     2. **Immediate safety switch to SOLID (`0x8112F334..6C`):** `candidate == 1 (SOLID)` → switches **immediately** (0 m delay) so LDW/LKA never misses a newly encountered solid line!
     3. **Short-dash/gap lookahead-span switch (`0x8112F370..FC`):** `track+0x1DDC > (ctx+0x840 - ctx+0x784)` (driven distance exceeds full lookahead span) **AND** both `track+0x1D08 < 3.0 m` (`0x0C00` Q10) **AND** `track+0x1DB4 < 3.0 m` (`0x0C00` Q10).
     4. **High-ratio DASHED fast switch (`0x8112F408..74`):** `candidate == 0 (DASHED)` **AND** `track+0x1DD4 > 0.90f` (`0x3F666666`) **AND** `track+0x1DDC > (ctx+0x840 - ctx+0x784)`.
   - **Timeout fallback to UNKNOWN (`0x8112F478..F534`):** If none of the 4 switch conditions fire, compare `track+0x1DE0 > 25.0f`: if true, revert `track+0x1810 = 2 (UNKNOWN)` and reset `track+0x1DE0 = track+0x1DE4 = 0`; otherwise accumulate `track+0x1DE0 += ds` and `track+0x1DE4 += ds`.

**B. Collinear Short-Segment / Botts-Dot Grouper (`0x8112F608..0x8113004B`) — Verified Lead:**
- Called exclusively from `LaneDetectionAlgoFeatures.cpp` (`0x8115CA10`), NOT directly from `MarkerTypeDetermination`.
- Iterates `*(ctx+0xE7A88)` **44-byte** segment records at `ctx+0xE6E80` (`ADDK 44, A12` @ `0x8112F6C0`, `F74C`), projects valid segments via `0x8115AB20`, collects pointers in scratch `0x809F94B8`, and sorts them via `0x81131AF4`.
- Requires at least **`5` valid segments** (`CMPGT 5, A10` @ `0x8112F778`) and `*(ctx+0x48F28) <= 6` (`CMPLT 6, count` @ `0x8112F7A0`, max `7` output groups).
- Clusters consecutive segments using lateral/longitudinal spacing thresholds **`0.10 m`** (`0x3DCCCCCD` @ `0x8112FB44`, `FD50`), **`0.60 m`** (`0x3F19999A` @ `0x8112FCA4`), and **`0.30 m`** (`0x3E99999A` @ `0x8112FDC8`), computes cluster angle via `0x811F8A60` (`atan`), and emits up to **7 × 52-byte derived records** (`MPYLI 52` @ `0x8112FE20`, `CMPGT 7` @ `0x8112FE18`) at **`ctx+0x48DBC..0x48F27`** (with count at `ctx+0x48F28`).

### 2.4 `MarkerConf` (`0x8113004C..0x81131200`) (`[VERIFIED]`)

- Runs per-track feature/geometry consistency checks via helpers `0x8112D330`, `0x8112E464`, `0x8112C160`.
- Evaluates paired track lateral spacing against ego lane width (`ctx+0x6E4E4` neighbor indices, stride `0x36D0` @ `0x8113079C/8A4`), checks track state `track+0x1814 == 4` (`0x81130774`), and compares residual errors against camera/geometry tolerances (`ctx+0x0984`, `10000.0f`, `0x81130270..0FD4`) to update each track's marker confidence score consumed downstream by `ConfCalc` (`0x8114708C`) and `UpdateLane`.

### 2.5 `LDObstacleTracker` (`0x811161A4` → `0x81176F54..0x8117C698`) (`[VERIFIED]`)

- **What it tracks:** **Not** a general radar-style vehicle tracker for ACC/FCW — it is a **per-lane-boundary occlusion & false-edge tracker** (`7` instances at `ctx+0x7C4C0`, stride `0xAB8 = 2744 B`, matching the 7 boundary tracks `ctx+0x4B178` 1-to-1).
- **State vector & Kalman filter:** 4-state U-D-U^T Kalman filter (`LDUDUtKalman::Init` `0x811BC1F0`, `4×1` state + `4×4` covariance at `0x81177BAE..BC4`, `4×4` transition matrix at `this+0xA50`, `2×1` at `+0xA64`, `2×2` at `+0xA78`, static 200-float scratch arrays at `0x80A4EBB0`, `0x80A4EED0`, `0x80A4F1F0`). `GetState` (`0x81177F68`) returns 4 `float32` obstacle/occlusion edge parameters (`*B4, *A6, *B6, *A8`).
- **Feature inputs (`TrackObstacles` `0x811161A4..0x8111754C`):**
  1. For each active boundary track (`track+0x24`), reads its predicted clothoid via `LDBoundaryTracker::GetState` (`0x81189DF8` @ `0x811163B8`).
  2. Extracts non-lane / vertical-obstacle edge segments along the boundary track corridor via `0x81113C34` into `track+0x3F4` (`ctx+0x4B56C`) and `track+0x1074` (`ctx+0x4C1EC`) (`[VERIFIED]`; exact gradient/shadow vs edge-pair criterion inside `0x81113C34` `[HYPOTHESIS]` vertical/horizontal edge density along the lane corridor).
  3. Runs `0x81114960` and `0x81114F58` → `0x811155AC` (`LDObstacleTracker::0x81177B28` init + `0x81178E50` measurement fit + `0x81176F74` Kalman update, using scratch `0x809F83A0` and `0x809F1958`).
- **How it suppresses false lane hypotheses & feeds view-range (`[VERIFIED]`):**
  1. Smooths tracked obstacle distance/row with an exponential IIR filter **`0.9f * old + 0.1f * new`** (`0x81116D8C..EA4`).
  2. Writes the resulting occlusion boundary row into **`track+0x1774` (`ctx+0x4C8EC`, initialized to `400 = 0x0190`)** and updates the shared occlusion table **`ctx+0x80FC8`** (`0x811167F0..6CCC`).
  3. Downstream, **`NewLBTracks` (`0x81128EF8`, `0x81129194`)** reads `ctx+0x80FC8` to **suppress spawning new lane boundary tracks on vehicle/guardrail edges**, while `TrackObstacles` (`0x8111704C..7260`) updates `track+0x180C` / `track+0x1CB0` / `track+0x1CA0` to clip lane features beyond the occluding obstacle — directly reducing effective `view_range` and preventing vehicles from corrupting lane curvature/type.
  4. **Export verdict (`[VERIFIED]`):** Zero fields of `LDObstacleTracker` are copied into `0x8081EC88..ED94` or `0x80A52610` (`0x2010`).

---

## 3. `FDLAlgo`, `clothoidtracker`, and `UpdateLane` Merge Rules (Steps 13–25)

### 3.1 `LaneDetectionAlgo` Steps 13–25 Dataflow (`[VERIFIED]`)

| Step | Function | Key `ctx` Inputs / Outputs | Verified Behavior |
|---:|---|---|---|
| 13 | `FindLaneBounds` (`0x8115C224` + `B770`) | `ctx+0x33200` → `ctx+0x458D0` | Pairs positive/negative edges within `0.07..0.60 m` (`3/4..5/4` tolerance) |
| 14 | `LaneTracker` (`0x8113A298` → `LDLaneTracker` `0x81181D90/20CC`) | `ctx+0x631A8` (`LDLaneTracker`), `ctx+0x6E4F0/F4` | Coupled ego-lane U-D-U^T Kalman filter fusing left/right boundaries + ego speed/yaw (`LDLaneSensor` `0x811633C0..6344`) |
| 15 | `TrackMarkerHeights` (`0x81117ED4`, gate `ctx+0x89C=1`) | `ctx+0x74258` (`7×LDDashedSegmentTracker`) | Tracks dash lengths/heights along each active boundary |
| 16 | `YawRateEstimation` (`0x81131C04`) | `ctx+0x0AA8` (`LDYawRateEstimator`) | Fuses lane heading/curvature + CAN/VDY yaw rate (§4.1) |
| 17 | `Ambiguous` (`0x811456D8`) | `ctx+0x4B178`, `ctx+0x6DD48` | Detects construction zones / split-merge / conflicting multi-boundary hypotheses → sets ambiguity bit (`flags & 1` → `0x80A52610[30] = 2`) |
| 18 | `ConfCalc` (`0x8114708C`) | `track+0x1814` → LUT `0x81110040` | Computes `[0..100]` per-side confidence: `LUT[state] * clamp(0.60 + 0.40*(d/10.0), 0.59, 1.0)` |
| 19 | `AutoCalibrate` (`0x8114B430` / alt `CEF4`, gate `ctx+0x880=1`) | `ctx+0x4A140/4A95C` histograms | Online pitch & yaw auto-alignment (§4.2) |
| 20 | `Blockage` (`0x811B8560`, gate `ctx+0x898=1`) | `ctx+0xF1A50..FC850` | 384-tile camera blockage FSM (§5) |
| 21 | `NewLBTracks` (`0x81128BE0`) | `ctx+0x4B178`, `ctx+0x80FC8` | Spawns new boundary tracks from unassociated features, masked by `LDObstacleTracker` (`ctx+0x80FC8`) |
| 22 | `ApplyTrackedPitch` (`0x8114D084` + `DA14`) | `ctx+0x6E530`, `ctx+0x70C` | Reprojects active boundary tracks by tracked pitch delta; updates low-contrast flag `ctx+0x70C` (§4.3) |
| 23 | **`FDLAlgo`** (`0x8114F684..FA34` → `0x8116F040`, gate `ctx+0x894=1`) | `ctx+0xE8C58` → **`ctx+0xE8C38..54`** | Far-distance clothoid refinement + camera lateral offset (`ctx+0x758`) subtraction (§3.2–3.4) |
| 24 | **`UpdateLane`** (`0x8113D240`) | `ctx+0x6E4F0/F4`, `ctx+0xE8C38..54` → `Lane` (`0x811D6460`) | Validates lane width (`1.80..5.50 m`), pairs neighbor tracks (`+0x4C99C`), builds `Lane` struct (§3.4) |
| 25 | `Finish` (`0x8114FB10..FF88` → `0x811EC160`) | `Lane` → `0x8081EBD8..ED94` | Copies final lane, cal, blockage outputs into `LD_Step` output block → `0x811E5514` → `0x80A52610` |

### 3.2 `FDLAlgo` (`0x8116F040..0x81170860`) Activation Gates & Internal Pipeline (`[VERIFIED]`)

- **Top-level activation gate:** `*(uint32_t*)(ctx + 0x894)` (`0x8114F7CC`, hardcoded `1` at `0x811E5D58`).
- **Object layout (`ctx + 0xE8C58`, initialized by `0x811704D8`):**
  - `fdl + 0x0000`: init state (`2` = initialized, checked `CMPEQ 2, A4` at `0x8116F09C`, else abort to `0x81170490`).
  - `fdl + 0x03F8`: runtime tracking state flag.
  - **`fdl + 0x0400`** (`ctx + 0xE9058`): **Left `ClothoidTracker`** (size `0x0A10 = 2576 B`).
  - **`fdl + 0x0E10`** (`ctx + 0xE9A68`): **Right `ClothoidTracker`** (size `0x0A10 = 2576 B`).
  - `fdl + 0x8A3C..0x8A50`: FDL mode, validity, and status flags.
  - Static scratch arrays in DDR2: 6 × 200-float buffers (`0x809A47A0`, `0x809A4AC0`, `0x809A4DE0`, `0x809A5100`, `0x809A5420`, `0x809A5740`, stride `0x320 = 800 B`), plus far-field image/ROI scratch (`0x80977888..0x809867F4`; buffer size check `0x25800 = 153,600 B` and `0x5000 = 20,480 B` at `0x81170500..18`).
- **Internal execution sequence in `FDLAlgo::Step` (`0x8116F040`):**
  1. Validates init state (`== 2`), image/ROI bounds (`0x8116F09C..F528`), and checks whether near-field tracks (`track+0x180C`) are valid.
  2. Extracts far-distance road/marking features via `0x8116C3C0`, `0x8116D02C`, and per-side boundary scan **`0x8116C7A0`** (called twice at `0x8116F594` and `0x8116F5AC`; checks special marker type `== 6` [Botts-dot/curb] at `0x8116C8CC`).
  3. Transforms far-field points into ego-vehicle clothoid coordinates via `0x8116E3C4` (calling `sin`/`cos` `0x811F1E88`/`0x811F1FC0`).
  4. Resets/initializes Left & Right `ClothoidTracker` when newly acquired (`0x811C5E98` @ `0x8116F96C`, `FA08`, `FF80`), then executes **`ClothoidTracker::Step`** (`0x811C5024` @ `0x8116FA34`, `FAA0`, `FFA4`) on the 200-point arrays (`0x809A47A0`, `0x809A4AC0`, `0x809A5420`).
  5. Evaluates final far-field curve quality / range merge via **`0x8116AA00`** (`0.4f`, `0.3f` weighting + `sqrt` `0x811F3F20` @ `0x8116AB98`, called at `0x8116FD0C`, `FD84`, `01CC`, `0244`) and negates sign conventions via `0x81200A00` (`float_neg`).

### 3.3 `clothoidtracker.cpp` (`0x811C5024..0x811C6420`) — Exact Kalman Model & Outlier Rejection (`[VERIFIED]`)

Unlike the 4-state `LDBoundaryTracker`, `ClothoidTracker` is a **2-state U-D-U^T Kalman filter** refining the higher-order clothoid curvature terms `[C0, C1]` (while near-field `(y0, psi)` come from `LDLaneTracker` / `FDLAlgo` coupling `[HYPOTHESIS]` based on the 2×2 matrix size and curvature-scaled `Q` constants):

- **Dimensions (`0x811C5C90` Init & `0x811C5E98` ResetState):**
  - State vector `x`: **`2 × 1`** (`this+0x9D4`, `B4=2, A6=1` @ `0x811C5CB4..C4`, `0x811C5F10..12`).
  - Covariance / transition `P, F`: **`2 × 2`** (`this+0x9C0`, `B4=2, A6=2` @ `0x811C5CA2..A8`, `0x811C5EF4..F08`).
  - Scalar measurement `R`: **`1 × 1`** (`this+0x9E8`, `B4=1, A6=1` @ `0x811C5CCC..E0`).
  - Initial variance/gate parameter `this+0xA08` = **`0.05f`** (`0x3D4CCCCD` @ `0x811C5CE8..D14`).
- **Prediction Step (`0x811C5024..0x811C5198`):**
  - Process noise variance constants injected into `Q`:
    - State 0 (`C0`, curvature): **`4.0e-5`** (`0x3827C5AC` @ `0x811C50BC`) scaled by ego displacement.
    - State 1 (`C1`, curvature rate): **`3.0e-6`** (`0x3649539C` @ `0x811C512C`) scaled by ego displacement.
  - Calls `LDUDUtKalman::Predict` (`0x811BBF2C` @ `0x811C5198`).
- **Sequential Measurement Update & Outlier Rejection (`0x811C5238..0x811C5780`):**
  1. Initial measurement update (`0x811BC56C` + `0x811BC1EC` @ `0x811C5304..10`) with base variance floor **`0.01f`** (`0x3C23D70A` @ `0x811C5238`).
  2. Loops over far-field point observations (`0x811C5340..55AC`):
     - Evaluates Jacobian & innovation via `0x811C4FA0`.
     - Compares innovation magnitude against **`0.05f`** (`0x3D4CCCCD` @ `0x811C5498`), computes innovation variance `S = H P H^T + R` via `LDUDUtKalman::InnovationVariance` (`0x811BD634` @ `0x811C5504`), and updates via `LDUDUtKalman::ScalarUpdate` (`0x811BC1EC` @ `0x811C5548`).
  3. **Outlier / Adaptive Measurement Variance (`0x811C55D0..5728`):**
     - Applies **`3.0f`** (`0x40400000` @ `0x811C55D0`) residual/sigma gate.
     - Smooths measurement variance via IIR: **`R_new = 0.75f * R_old + 0.25f * R_meas`** (`0x3F400000` @ `0x811C5688`, `0x3E800000` @ `0x811C5698`).
     - On high residual / mismatch branch, inflates variance by **`1.20f`** (`0x3F99999A` @ `0x811C5700`), clamped below at **`0.01f`** (`0x3C23D70A` @ `0x811C5634`, `5708`, `5724`).

### 3.4 Exact Merge Rules into `UpdateLane` (`0x8113D240`) & `0x80A52610` (`[VERIFIED]`)

1. **FDL vs Bypass Merge (`0x8114F7AC..0x8114FA0C`):**
   - **When `ctx+0x894 == 1` (stock):** `FDLAlgo::Step` writes refined Left clothoid `(y0, psi, C0, C1)` to **`ctx+0xE8C38..0xE8C44`** and Right clothoid `(y0, psi, C0, C1)` to **`ctx+0xE8C48..0xE8C54`**.
   - **When `ctx+0x894 == 0` (bypass path `0x8114F94C..9BC`):** Copies `LDLaneTracker` lateral offsets + `*(ctx+0x48F98)` into `ctx+0xE8C38`/`0xE8C48` and **zeroes `C1 = 0.0f`** (`B12 = 0` @ `0x8114F980..9AC`).
   - **Both paths (`0x8114F924..FA0C`):** Subtract camera lateral mounting offset **`*(ctx+0x758)`** from both `ctx+0xE8C38` (`y0_L`) and `ctx+0xE8C48` (`y0_R`).
2. **`UpdateLane` (`0x8113D240..0x8113E700`):**
   - Loads `left_track_idx = *(ctx+0x6E4F0)` and `right_track_idx = *(ctx+0x6E4F4)` (`-1` if absent).
   - Verifies bidirectional neighbor track linking via `track+0x1824` (`ctx+0x4C99C`, `0x8113D328..88`).
   - Enforces ego lane width bounds **`[1.80 m, 5.50 m]`** (`0x8113E5B4`), applies sign negations (`0x81200A00`), scales confidence `[0..100]` (`0x8113DD..DF`), and writes the `Lane` object (`0x811D6460`, `0x811D6B38`, `0x811D7444`).
   - **Virtual / single-side / construction-zone handling (`0x811E5514` packer, `0x811E5980..B8C`):**
     - Single-sided tracking synthesizes the missing boundary at `lane_width = 3.50 m` and sets its `MarkerType` output (`0x80A52610[28]/[29]`) to **`9` (virtual)**.
     - Construction-zone / ambiguous situation bit (`flags & 1` from Step 17 `Ambiguous`) outputs **`2`** in `0x80A52610[30]` (`+0x78`).
     - Road-edge / Botts-dot internal enum `6` maps to output **`7`** (`0x811E59A4/A44`), though `MarkerTypeDetermination` (`0x8112F12C`) only outputs `{0, 1, 2}` (only `FDLAlgo` `0x8116C8CC` / `UpdateLane` `0x8113DAA8` inspect `6`).

---

## 4. `LDYawRateEstimator`, `AutoCalibrate`, and `ApplyTrackedPitch`

### 4.1 `LDYawRateEstimator` (`0x81131C04` + `0x811A6D28..0x811A9304`) (`[VERIFIED]`)

- **Instance location:** `ctx + 0x0AA8` (`0x81158954..68`).
- **Estimator:** U-D-U^T Kalman filter (`LDUDUtKalman`) estimating vehicle yaw rate and yaw-rate offset/bias from lane geometry (`LDLaneTracker` `ctx+0x631A8`) and vehicle CAN/VDY yaw rate.
- **Verified Gating & Noise Constants:**
  - **Yaw-rate gates (`0x81131C04`):** `0.0349066 rad/s` (**`2.0°/s`** @ `0x81131C38`, `F28`) and `0.0436332 rad/s` (**`2.5°/s`** @ `0x81131D04`).
  - **Curvature gate (`0x81131CD8`):** `0.004 1/m` (**`R = 250 m`**).
  - **Kalman process/measurement noise (`LDYawRateEstimator.cpp`):**
    - `7.61544e-5 rad²` = **`(0.5°)^2`** (`0x811A7408`)
    - `2.74156e-5 rad²` = **`(0.3°)^2`** (`0x811A7CD4`, `CF0`, `8B30`, `8E7C`)
    - `3.04617e-6 rad²` = **`(0.1°)^2`** (`0x811A75D0`, `8AE4`)
    - `9.8696` = **`π²`** (`0x811A8E60`), `0.44721 = 1/√5` (`0x811A7E78`), `1e-5` (`0x811A7E94`), `0.9f / 0.1f` IIR (`0x811A7C60/6C`).
  - **Speed/quality LUT breakpoints (`0x81132BF0..2F74`):** `0.10, 0.15, 0.25, 0.35, 0.65, 1.25, 1.90, 2.25, 4.30`.

### 4.2 `AutoCalibrate` (`0x8114B430` / alt `0x8114CEF4`) — Online Pitch/Yaw Alignment (`[VERIFIED]`)

- **Gate:** `ctx+0x880` (`=1` stock, `0x811E32D2`). When `1`, runs `0x8114B430` (full histogram auto-calibration); when `0`, falls back to `0x8114CEF4` (basic `4.0°` / `3.5°` limit monitor).
- **Mathematical Method (Histogram Mode / Vanishing-Point Convergence Estimator):**
  1. **Sample Generation & Straight-Road Gating (`0x811496E4`):**
     - Requires valid ego-lane tracking (`ctx+0x6E4F0`, `ctx+0x631A8`) and straight road with curvature **`|C0| < 0.003 1/m`** (`R > 333 m`, `0x81149700`) plus sufficient tracked lookahead/feature count (`> 14` points @ `0x81149788/94`).
     - Computes instantaneous camera **pitch** (from parallel lane convergence / width-vs-distance vanishing row) and **yaw** (from lane heading offset relative to ego travel direction) `[HYPOTHESIS: exact algebraic vanishing-point formula inside 0x81149740..9B80; inputs are verified as left/right boundary states & lane width]`.
     - **Note on Roll:** `AutoCalibrate` only maintains **2 histograms** (`ctx+0x4A140` pitch and `ctx+0x4A95C` yaw); **roll is NOT online-estimated by `AutoCalibrate`** — it passes through the EOL/static roll angle (`0x2010 +0x408`).
  2. **256-Bin Dual Histograms (`LDHistogram::AddValue` `0x811EBDA8` @ `0x8114BA60`, `BBF0`):**
     - `ctx+0x4A140` (Pitch) & `ctx+0x4A95C` (Yaw): **256 bins** (`255.0f` / `256.0f` / `1/256 = 0.00390625` in peak finder `0x81149B80`, `0x81149C6C..FF0`).
     - Histogram angular spans: **`±3.0°`** (`0.0523599 rad` @ `0x8114B604`) and **`±4.0°`** (`0.0698132 rad` @ `0x8114B624`).
     - Bin/window tolerances: `0.25°` (`0x8114BCF8`), `0.50°` (`0x8114BB54`, `AED0`, `B06C`), `1.00°` (`0x8114BB60`, `BC40`).
  3. **Convergence, Plausibility & Clamping (`0x8114A0E0` & `0x8114BE80..C560`):**
     - Minimum sample weights: **`128.0f`** and **`500.0f`** (`0x8114AD58/64`).
     - Scale / width plausibility ratio: **`[0.85, 1.15]`** (`±15%` @ `0x8114C0F4..C110`).
     - Convergence deadband: **`0.10°`** (`0.00174533 rad` double `0x3F5C9871_...` @ `0x8114BFAC`, `C04C`, and `±0.10°` step @ `0x8114A780/8C`).
     - Maximum allowed angular variance for convergence: **`0.30°`** (`0.00523599 rad` @ `0x8114C264`) → **`2.74156e-5 rad² = (0.3°)^2`** (`0x8114C31C`) and **`2.5e-5`** (`0x8114C2F0`), plus `0.02` (`0x8114C26C/C8`).
     - **Angle Clamps (`[VERIFIED]`):**
       - Online histogram update clamp (`0x8114A0E0`, `0x8114B110..8C`): **`±4.0°`** (`±0.0698132 rad`).
       - Final calibrated pitch/yaw clamp (`0x8114C448..A8`): **`±5.0°`** (`±0.0872665 rad`).
       - `AutoCalibrate_alt` (`0x8114CEF4`, when `ctx+0x880 == 0`): checks **`4.0°`** (`0x8114CFC0`) and **`3.5°`** (`0x8114D030`).
       - Static/mounting pitch input validation (`0x811E2F74` in `0x811E2CEC` & `0x81155C14..44` in `LaneDetectionAlgoInit`): **`[-20.0°, +5.0°]`** (`-0.34906585 rad = 0xBFD65718_4AE74487` double / `0xBEB2B8C2` float; upper `+5.05° = 0x3FB69049_2CEEB34B`).
       - Signal Monitor diagnostic display range (`0x811052E4..53DC`): **`±20.0°`** (`±0.34906585 rad`, `0xBEB2B8C2 / 0x3EB2B8C2`) for `CALI cam pitch`, `LR pitch angle`, `LR cali pitch/roll/yaw`.
     - When calibration converges/updates, re-initializes `LDLaneTracker` (`0x81185D80` @ `0x8114CB04`) and updates covariance via `LDUDUtKalman` (`0x811BCFE0`, `0x811BC9A0` @ `0x8114CA90`, `CDC0`) using static scratch `0x80A50458` / `0x80A50530`.
  4. **Storage Back to `0x2010 +0x400 / +0x414` (DID `41BB`) (`[VERIFIED]`):**
     - `0x811E5514` (`0x811E5B98..C4C`) packs the alignment outputs into two caller structs:
       - `cal_out` (`B12`, copied to **`0x80A526A0`** = `0x2010 +0x400` by `0x811E8F54` @ `0x811E2C5C`): `[0] = odometer`, `[1] = -pitch` (`0x81200A00`), `[2] = roll`, `[3] = -yaw` (`0x81200A00`).
       - `extra_out` (`A14`, copied to **`0x80A526B4`** = `0x2010 +0x414` by `0x811E8F20` @ `0x811E2C64` → M32R `0x82D0E4` → **DID `41BB`**): `[0] = cal_valid (0/1)`, `[1] = cal_status`.

### 4.3 `ApplyTrackedPitch` (`0x8114D084` & `0x8114DA14`) (`[VERIFIED]`)

- **Part 1 (`0x8114D084..0x8114DA13` — Dynamic Pitch Reprojection):**
  - Computes pitch change from `ctx+0x48F44` (scaled by `1/3.0` @ `0x8114D0B8..C0`).
  - Iterates active boundary tracks (`ctx+0x4B19C`, `ctx+0x6E530`): extracts clothoid state via `LDBoundaryTracker::GetState` (`0x81189DF8`), evaluates image↔ground reprojection (`0x8115A6B0`, `0x8115AB20`, `sin`/`cos` `0x811F1E88`/`0x811F1FC0`, `sqrt` `0x811F3F20`, `0x8113EAAC`), and rotates/shifts the Kalman state & covariance in-place via `LDBoundaryTracker::0x811879C0` and `0x81187690` (`0x8114D904..48`) so vertical vehicle pitch (bumps, braking, hills) does not create false lane-width or curvature jumps.
- **Part 2 (`0x8114DA14..0x8114DD80` — Low-Light / Dynamic Contrast Monitor):**
  - Smooths tracked feature/image intensity metrics with slow IIR **`0.99f * old + 0.01f * new`** (`0x8114DB8C/AC`), compares against `0.15f` (`0x8114DA30`) and `2.50f` (`0x8114DD50`), and calls `0x8114DDC0` — which sets (`0x8114DD8C`) or clears (`0x8114DE94`) **`ctx+0x70C`**, the flag that halves the adaptive Canny minimum edge threshold from `18` to `9` in low-light/low-contrast scenes!

---

## 5. `Blockage` (`0x811B8560..0x811B98B0`) — Metrics, Speed Gate & FSM (`[VERIFIED]`)

### 5.1 Spatial Grid & Per-Tile Metrics (`0x811B8560..0x811B8E98`)

- **Entry Guard (`0x811B8574..8614`):** Verifies `ctx+0x770 (width) <= 768` (`0x300`) and `ctx+0x774 (height) <= 512` (`0x200`); aborts otherwise.
- **Tile Grid:** **`384` tiles (`0x0180`, `16 × 24`)** at **`ctx + 0xF1A50`**, **`116` bytes (`29 × u32`) per tile** (`*++A4[29]` @ `0x811B8C58`, `8E98`; total `0xAE00 B` through `ctx+0xFC850`).
- **Per-Tile Computation (`0x811B8686..8C50`):**
  - Downsamples pixels (`SHR 5` = `/32` @ `0x811B896E`, helper `0x811B7C60` @ `0x811B8AE8`), accumulates per-tile pixel sum and sum-of-squares, and computes **tile mean** (`sum / N`) and **tile intensity variance** (`sum_sq / N - mean²` @ `0x811B8BF8..8C28`), plus edge presence from `ctx+0x33200`.
- **Per-Tile State Classifier (`0x811B8C50..8E98`):**
  - Only processes active tiles (`tile_active == 1`; inactive tiles marked `3`).
  - **Low-contrast variance threshold:** **`35.0f`** (`0x420C0000` @ `0x811B8C84`, `8CEC`):
    - If `variance < 35.0f`: increments tile low-contrast counter, saturating at **`16000` (`0x3E80`)** (`0x811B8CA8/D8`).
    - If `variance > 35.0f`: tests relative variance stability (`0.75` double `0x3FE80000_00000000` @ `0x811B8DA8`) to decay or reset the counter.
  - Assigns per-tile blockage code:
    - `low_contrast_cnt > 1000` (`0x03E8` @ `0x811B8DE8..E02`) → **`2` (tile blocked)**
    - Else if secondary degradation counter `> 10` (`0x811B8E18`) → **`1` (tile degraded/partial)**
    - Else → **`0` (tile clear)**

### 5.2 Speed Gate & Dual Multiplicative IIR Temporal Filters (`0x811B8EA0..0x811B94D0`)

- **Vehicle Speed Gate (`0x811B8EA0..8EE0`, NEW `[VERIFIED]` correction to WS6!):**
  - Loads **`v_ego = *(float*)(ctx + 0xA88)`** and compares against **`15.0f m/s` (`54.0 km/h`)** (`0x41700000` @ `0x811B8EAC`).
  - **If `v_ego <= 15.0 m/s`, the entire temporal IIR update is bypassed (`B 0x811B94D0`)** so stationary or slow city traffic (e.g. parked facing a wall/garage) cannot trigger false blockage DTCs!
- **Feature / Lane-Health Check (`0x811B8EF0..92D0`):**
  - Checks total extracted edge count `*(ctx+0x49590) < 16` (`0x811B8EF4`), image feature flag `*(ctx+0x3F1FD)`, active left/right lane indices (`ctx+0x6E4F0`), tracked distance `track+0x17FC` vs **`300.0f`** (`0x43960000` @ `0x811B9058`, `92C8`), and clothoid view-range (`ctx+0xE8C38`/`0xE8C48`) vs **`12.0f m`** (`0x41400000` @ `0x811B90F4`, `9174`, `9290`).
  - Scales contrast/feature ratio via `0x811E68A0` (`exp`/`pow`, `10.0f` @ `0x811B8FA8`), clamped to `[0.01f, 1.0f]`.
- **Two Multiplicative IIR Accumulators (clamped `[0.01f, 1.0f]`):**
  - **Fast accumulator (`0x811B90C8..9144`, `92EC..9374`):** grows by **`× 1.01f`** (`0x3F8147AE`) when blocked/blind, decays by **`× 0.90f`** (`0x3F666666`) when clear.
  - **Slow accumulator (`0x811B9194..9250`, `93C8..9420`):** grows by **`× 1.006f`** (`0x3F80C49C`) when degraded, decays by **`× 0.97f`** (`0x3F7851EC`) when clear.

### 5.3 Hysteretic 3-State FSM & `0x80A52610[31]` Encoding (`0x811B94D0..0x811B9896`, `0x811E5B30..8C`) (`[VERIFIED]`)

- Computes active-tile spatial fractions (`0x811B94D0..9510`):
  - `frac_blocked = cnt_tile_2 / cnt_active_tiles`
  - `frac_partial = cnt_tile_1 / cnt_active_tiles`
- **FSM Transitions (stored as `{0=CLEAR, 1=PARTIAL, 2=BLOCKED}` at `0x811B97C4..9880`):**

| Current State | Transition Condition | Next State | Disassembly Evidence |
|---|---|---|---|
| `0 (CLEAR)` | `frac_blocked > 0.65f` **AND** `iir_fast > 0.90f` (or combined trigger `B12 > 0`) | **`2 (BLOCKED)`** | `0x811B9514` (`0.65f`), `0x811B9528` (`0.90f`), `0x811B9868..78` |
| `0 (CLEAR)` | `frac_blocked > 0.33f` / `0.40f` (or `frac_partial` + IIR `> 0.20f`/`0.10f`) | **`1 (PARTIAL)`** | `0x811B9574` (`0.33f`), `0x811B9640..68` (`0.20f`/`0.40f`/`0.10f`), `0x811B9864..70` |
| `1 (PARTIAL)` | Full-block condition met (`B12 > 0`) | **`2 (BLOCKED)`** | `0x811B97E0..834` |
| `1 (PARTIAL)` | Clear hysteresis met (`< 0.20f` and `< 0.10f`, `A3 > 0`) | **`0 (CLEAR)`** | `0x811B9734..38` (`0.10f`, `0.20f`), `0x811B97EC..840` |
| `2 (BLOCKED)` | Recovery hysteresis met (`A13 > 0`, ratios below `<0.20f`/`<0.10f`) | **`0 (CLEAR)`** | `0x811B97F4..810` |

- **Output Packing into `0x80A52610[31]` (`+0x7C`, `0x811E5B30..8C`):** Combines the two `LaneDetectionOutput` flags `partial_flag (*B15[34])` and `blocked_flag (*B15[35])` into a 2-bit bitmask:
  - `0` = clear (`partial=0, blocked=0`), `1` = partial (`partial=1, blocked=0`), `2` = blocked (`partial=0, blocked=1` → M32R `0x44388` → `0xACACC` → **DTC `1E1E`**), `3` = both (`partial=1, blocked=1`).

---

## 6. Complete Decode of `.cinit` ROM Parameter Banks (`0x80A4DCC8` & `0x80A4E388`)

### 6.1 Initialization & Consumer Architecture (`[VERIFIED]`)

- **`0x811D7604`** (called at boot by `0x81200CB0`) initializes the live DSP Vehicle & Camera Parameter struct **`0x80A53820..0x80A53B6C`** from two `.cinit` ROM banks (`0x80A4DCC8` and `0x80A4E388`) plus hardcoded camera lens/imager constants:
  - **Focal length:** `0x3BE56042 = 0.007000 m` (**`7.0 mm`**) → `0x80A538D4` (`B13[0]`, getter **`0x811D83F0`** → `0x811E3148` divides by `6.0e-6` → `1166.7 px`, clamped `[750, 1500]`).
  - **Lens radial distortion `k1`:** `0xB447B74A = -1.86e-7` → `0x80A538DC` (`B13[2]`, getter **`0x811D83A8`** → `0x811E31EC`).
  - **MT9V024 pixel pitch:** `0x36C9539C = 6.0e-6 m` (**`6.0 µm`**) → `0x80A538B4/B8` (getter **`0x811D82A4`** = Signal Monitor `CALI pixel size`).
  - **Optical center / sensor resolution:** `376, 240` / `480` → `0x80A538A8/C8` (getter **`0x811D8274`** = Signal Monitor `CALI prin ax X/Y`, `0x811E3258`).
  - Each runtime field in `0x80A53910..0x80A53948` has a matching validity/status word `+0x114` bytes higher (`0x80A53A24..0x80A53A60`), read by getters `0x811D8040..0x811D826C` (e.g. `0x811D80F0` = `VEH wheelbase` `0x80A53918`/`3A2C`, `0x811D8120` = vehicle width `0x80A53944`/`3A5C`) and overwritten at runtime by M32R `0x2008` via `0x811D7A74` / `0x811D7E40`.
- **`0x811F19A4`** copies the tail **`0x80A4E60C..0x80A4E72F`** (`292 B = 73 words`) into **`0x80A52EFC..0x80A5301F`** as **TSR (Traffic Sign Recognition) ROM defaults** (5 sub-structs at `0x80A52EFC`, `2F44`, `2F80`, `2FA8`, `2FE4`, verified by getters `0x811F1948..1AF8`).

### 6.2 Bank A: `0x80A4DCC8..0x80A4E147` (`1152 B` = **6 Ford Vehicle Variant Records × `0xC0` B**) (`[VERIFIED]`)

Stored at `DP[989]` (`0x80A57934`) by `0x811D76CC`. Default boot record is Variant `0` (`0x80A4DCC8`):

| Offset | Word | Var 0 (Focus C346) | Var 1 (Focus ST) | Var 2 (Kuga C520) | Var 3 (C-Max C344) | Var 4 (Focus Alt) | Var 5 (Transit Connect V408) | Decoded Meaning & Tag |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| `+0x00` | `w0` | `0` | `1` | `2` | `3` | `4` | `5` | Vehicle variant ID `[VERIFIED]` |
| `+0x04` | `w1` | `0x80A4E388` | `0x80A4E388` | `0x80A4E388` | `0x80A4E388` | `0x80A4E388` | `0x80A4E388` | Pointer to shared 6-float VDY header `[VERIFIED]` |
| `+0x08` | `w2` | `1` | `1` | `1` | `1` | `1` | `2` | Number of wheelbase sub-records (`2` = SWB + LWB!) `[VERIFIED]` |
| `+0x0C` | `w3` | `0x80A4E3A4` | `0x80A4E3FC` | `0x80A4E454` | `0x80A4E4AC` | `0x80A4E504` | `0x80A4E55C` | Pointer to `0x58`-B chassis/camera sub-record(s) `[VERIFIED]` |
| `+0x10` | `w4` | `2` | `2` | `2` | `2` | `2` | `2` | Sub-config mode/count `[VERIFIED]` |
| `+0x14` | `w5` | `14.8` | `13.5` | `15.8` | `14.7` | `14.8` | `15.4` | **Steering ratio** (copied to `0x80A53910` `B12[11]` @ `0x811D7748`) `[VERIFIED]` |
| `+0x18..20` | `w6..8` | `0.87266, 17.6, 1.7453` | same | same | same | same | same | Steering angle LUT / gain (`50° = 0.8727 rad`, `17.6`, `100° = 1.7453 rad`) `[HYPOTHESIS]` |
| `+0x24, 30` | `w9, 12` | `12.5, 100.0` | same | same | same | same | same | Speed / scaling bounds (`12.5 m/s`, `100.0`) `[HYPOTHESIS]` |
| `+0x38` | `w14` | `1.551` | `1.551` | `1.571` | `1.554` | `1.551` | `1.820` | **Front track width (m)** (`B12[14]` @ `0x811D7768`) `[VERIFIED]` |
| `+0x3C` | `w15` | `1.531` | `1.531` | `1.581` | `1.560` | `1.531` | `1.820` | **Rear track width (m)** (`B12[15]` @ `0x811D776C`) `[VERIFIED]` |
| `+0x40` | `w16` | `1.80` | `1.80` | `1.80` | `1.80` | `1.80` | `1.80` | **Vehicle body width (m)** (`A11[0] = 0x80A53924` @ `0x811D7770`) `[VERIFIED]` |
| `+0x44` | `w17` | `0.570` | `0.570` | `0.655` | `0.608` | `0.570` | `0.570` | **COG height (m)** (`A11[3] = 0x80A53930` @ `0x811D7790`) `[HYPOTHESIS]` |
| `+0x48` | `w18` | `2.092` | `2.092` | `2.092` | `2.092` | `2.092` | `2.092` | Wheel circumference / pulse factor (`A11[4] = 0x80A53934`) `[HYPOTHESIS]` |
| `+0x4C` | `w19` | `44` | `44` | `44` | `44` | `44` | `44` | **ABS wheel speed encoder ticks/rev** (`A11[5] = 0x80A53938`) `[HYPOTHESIS]` |
| `+0x50..64` | `w20..25` | `±0.061087` (3×+, 3×-) | same | same | same | same | same | **EOL/online cal angle limits `±3.50°`** (`±0.0610865 rad`, pitch/roll/yaw max & min) `[VERIFIED]` |
| `+0x68` | `w26` | `0.021817` (`1.25°`) | `0.021817` | `0.038135` (`2.185°`) | `0.016301` (`0.934°`) | `0.021817` | `0.021817` | **Nominal camera pitch angle (rad)** (`0x80A53830` @ `0x811D7874/8F8`) `[VERIFIED]` |
| `+0x78..A4` | `w30..41` | `(0.894, ±0.5/0, 1.275, 1)` | same | `(0.932, ±0.5/0, 1.275, 1)` | `(0.900, ±0.5/0, 1.275, 1)` | `(0.894, ...)` | `(0.872, ...)` | **3 × EOL calibration target coordinates `(X, Y, Z, valid)` (m)** `[VERIFIED]` |
| `+0xA8, B8` | `w42, 46` | `1.77, 1.77` | `1.77, 1.77` | `1.819, 1.819` | `1.79, 1.79` | `1.77, 1.77` | `1.77, 1.82` | Calibration board / vehicle width ref (m) `[HYPOTHESIS]` |
| `+0xAC, B0` | `w43, 44` | `514.42, 550.77` | same | `625.38, 635.64` | `564.51, 609.97` | `514.42, 550.77` | `514.42, 550.77` | Front/rear wheel-arch reference heights (mm) `[HYPOTHESIS]` |
| `+0xBC` | `w47` | `0.313` | `0.313` | `0.332` | `0.306` | `0.313` | `0.311` | **Dynamic rolling tire radius (m)** (`0x80A539E4` @ `0x811D77C4`) `[VERIFIED]` |

### 6.3 Bank B: `0x80A4E388..0x80A4E72F` (`936 B` = 234 words + `0x80A4E730` start of `0x3010` mirror) (`[VERIFIED]`)

**Part 1 — Shared 6-Float VDY / Camera Header (`0x80A4E388..0x80A4E39F`, copied by `0x811D7870..7A58` into `0x80A5388C..0x80A538A0`):**
- `[0]` `0x80A4E388` → `0x80A5388C` (`0x811D8310`): **`0.315`** (`0x3EA147AE`)
- `[1]` `0x80A4E38C` → `0x80A53890`: **`0.200`** (`0x3E4CCCCD`)
- `[2]` `0x80A4E390` → `0x80A53894`: **`0.240`** (`0x3E75C28F`)
- `[3]` `0x80A4E394` → `0x80A53898`: **`0.120`** (`0x3DF5C28F`)
- `[4]` `0x80A4E398` → `0x80A5389C`: **`0.045`** (`0x3D3851EC`)
- `[5]` `0x80A4E39C` → `0x80A538A0`: **`0.015`** (`0x3C75C28F`)
  *(VDY/imager calibration/uncertainty coefficients `[HYPOTHESIS]`; destination addresses `0x80A5388C..A0` `[VERIFIED]`.)*

**Part 2 — 7 × `0x58`-Byte (`22`-Word) Chassis & Camera Mounting Sub-Records (`0x80A4E3A4..0x80A4E60B`) (`[VERIFIED]`):**

| Sub-Rec | Addr | Platform | `+0x08` Self-Steer Grad (`rad/(m/s²)`) | `+0x0C` **Wheelbase (m)** | `+0x10` **Mass (kg)** | `+0x18..20` **Cam Pos (mm)** `(X, Y, Z)` | `+0x3C..44` **Rear-Axle Ref (mm)** | `+0x50` **Axle Load Distr (`l_r/L`)** |
|---:|---|---|---:|---:|---:|---|---|---:|
| 0 | `0x80A4E3A4` | Focus Mk3/3.5 (C346) | `0.0038397` | **`2.648`** | **`1302`** | `(958.51, 4.41, -814.87)` | `(897.50, 350.84, -2646.9)` | **`0.530`** |
| 1 | `0x80A4E3FC` | Focus ST (C346) | `0.0038397` | **`2.648`** | **`1302`** | `(958.51, 4.41, -814.87)` | `(897.50, 350.84, -2646.9)` | **`0.530`** |
| 2 | `0x80A4E454` | Kuga Mk2 / Escape (C520) | `0.0037350` | **`2.688`** | **`1851`** | `(1100.25, 4.80, -778.28)` | `(913.76, 413.17, -2690.2)` | **`0.565`** |
| 3 | `0x80A4E4AC` | C-Max (C344) | `0.0041015` | **`2.648`** | **`1597`** | `(1060.50, 7.00, -733.05)` | `(897.52, 352.96, -2646.8)` | **`0.580`** |
| 4 | `0x80A4E504` | Focus Alt (C346) | `0.0038397` | **`2.648`** | **`1302`** | `(958.51, 4.41, -814.87)` | `(897.50, 350.84, -2646.9)` | **`0.530`** |
| 5 | `0x80A4E55C` | Transit Connect SWB (V408) | `0.0038397` | **`2.662`** | **`2000`** | `(1126.60, -77.0, -593.0)` | `(907.99, 378.00, -2662.0)` | **`0.530`** |
| 6 | `0x80A4E5B4` | Transit Connect LWB (V408) | `0.0038397` | **`3.062`** | **`2000`** | `(1126.60, -77.0, -593.0)` | `(907.99, 378.00, -3062.0)` | **`0.530`** |

*(Verified consumers in `0x811D774C..7828`: `+0x08` → `0x80A53914` [`B12[12]`], `+0x0C` wheelbase → `0x80A53918` [`B12[13]`, getter `0x811D80F0`], `+0x10` mass → `0x80A53928` [`A11[1]`, getter `0x811D8148`], `+0x18..20` camera/axle vector → `0x80A53A0C` [`B7`], `+0x50` axle load ratio → `0x80A5392C` [`A11[2]`]. Note how `-2646.9 / -2690.2 / -2662.0 / -3062.0` mm matches `-wheelbase` to the millimeter!)*

**Part 3 — TSR (Traffic Sign Recognition) ROM Default Bank (`0x80A4E60C..0x80A4E72F`, `292 B` = 73 words → `0x80A52EFC..0x80A5301F` via `0x811F19A4`) (`[VERIFIED]`):**
- `0x80A4E60C..53` → `0x80A52EFC` (`72 B`, getter `0x811F1A50`): `[0]=8000, [1]=200, [2]=0.1f, [3]=0.25f, [4]=80.0f, [5]=40.0f, [7]=30.0f, [8]=0.5f, [9]=0.00349066f (0.2°)`.
- `0x80A4E654..8F` → `0x80A52F44` (`60 B`, getter `0x811F1AA8`): `[0]=24, [1]=40, [2]=60, [3]=3, [4]=16, [5]=0.6f, [6]=15, [7]=1, [8]=1, [9]=0.25f, [13]=1`.
- `0x80A4E690..B7` → `0x80A52F80` (`40 B`, getter `0x811F1ACC`): `[0]=0.6f, [1]=15, [2]=1, [3]=1, [4]=0.2f, [7]=1`.
- `0x80A4E6B8..F3` → `0x80A52FA8` (`60 B`, getter `0x811F1980`): `[0]=2, [1]=5, [2]=1, [3]=2, [4]=3.0f, [5]=20, [6]=20, [7]=16, [8]=16, [9]=10.0f, [10]=100.0f, [11]=0.4f, [12]=7.0f, [13]=7.0f, [14]=1`.
- `0x80A4E6F4..E72F` → `0x80A52FE4` (`60 B`, getter `0x811F1948`): `[0]=0.3f, [1]=1.1f, [2]=0.6f, [3]=0.9f, [4]=1, [5]=10, [6]=1, [7]=1, [9]=-1, [10]=-1`.
- **Verdict (`[VERIFIED]`):** Neither `0x80A4DCC8` nor `0x80A4E388` contains hidden lane-detection contrast/Canny/confidence tuning parameters — they are **multi-platform Ford vehicle/camera geometry tables** (`0x80A4DCC8..E60B`) followed by **TSR ROI/classifier defaults** (`0x80A4E60C..E72F`), immediately preceding the `0x3010` ROM mirror at `0x80A4E730`.
