# M32R Host Reverse Engineering: LKA / LCA / LDW Control Stack, Block B (DAS), and Vehicle Dynamics (VDY)

**Target Firmware:** Ford Focus Mk3.5 IPMA (Continental `CSF2F0`, Renesas M32192 big-endian host MCU + M32R-FPU)  
**Binaries Analyzed (read-only):**
- Host EXE: `firmware/stock/extracted/F1FT-14F397-AG.block00.0x00010000.bin` (`0x00010000..0x000F4E37`)
- Host Disassembly: `tools/dsp_work/WS5/host.lst` (with M32192 `0xD...` FPU opcodes decoded per `emulator/m32r_emu/src/fpu.rs`)
- Calibration: `firmware/stock/extracted/F1FT-14F398-AG.block00.0x00902000.bin` (`0x00902000..0x0090840C`, 30 records)

**Epistemic Tags:** Every technical claim is tagged `[VERIFIED]` (directly proven from M32R disassembly, raw binary bytes, or IEEE-754 constants) or `[HYPOTHESIS]` (inferred semantic naming or unexecuted edge behavior).

---

## Executive Summary & Major Architectural Findings

1. **Complete Calibration Record Map (`F1FT-14F398-AG`, 30 records, `0x000AD1B4`) `[VERIFIED]`:**
   - **Rec 0–12 (`0x0624` B each, active Focus Mk3.5 EU = `Rec 5` @ `cal+0x2090`):** LKA / LCA / LDW parameters (4 sub-blocks unpacked by `0x00042544` into `0x804708..0x804A32`).
   - **Rec 13 (`0x035C` B → `0x82C240`):** Traffic Sign Recognition (`TSR`) host fusion parameters (`0x935B0`, `0x9A5CC`).
   - **Rec 14–16 (`0x03F8` B, "Block B" → `0x8041BC` via `0x00039CC8`):** **Driver Alert System (`DAS`)** core drowsiness/lane-sway scoring parameters.
   - **Rec 17–25 (`0x0010` B → `0x8041BC+0x490..0x4A0` via `0x0003A81C`):** **DAS speed-gate thresholds** in `m/s` (`Rec 21–25`: `15.56 / 16.95 m/s` = `56.0 / 61.0 km/h`, `68.0 / 70.0 m/s` = `244.8 / 252.0 km/h`).
   - **Rec 26 (`0x0030` B → `0x82C59C`):** Camera / blockage / alignment thresholds (`0x7B04C`, `0x85184`).
   - **Rec 27–29 (`0x00C8` B → `0x82C5CC`):** Auto High Beam (`AHB`) parameters (`Rec 27` active).

2. **Four Major Corrections to Prior Repository Notes `[VERIFIED]`:**
   - **Block B (`Rec 14–16`) + `0x3A018 → 0x3C0B0 → 0x82C6A4 → HS 0x298 b5` is Ford's Driver Alert System (`DAS`), NOT LKA/LDW:** It runs at `dt = 0.1 s` (10 Hz), evaluates lane-position/yaw swaying, and outputs `DasAlrtLvl` (`0..5`, default `5`), `DasStats` (`0..3`), `DasOn` (`0/1`), and `DasWarn` (`0=None, 1=Amber/120 s, 2=Red/300 s`) to `HS 0x298` byte 5 (COM signals 78–81).
   - **The `[25.0, 27.8, 31.3, 36.1, 41.7, 70]` / `[1.0 .. 0.278]` curve is inside Block B (`Rec 14–16`, `+0x208`) for DAS, NOT LKA:** The actual LKA lookup table in `Rec 5` (`rec+0x4DC..0x528`, read by `0x49310 → 0x4B4BC`) is a 5-point **lane-width → target lateral margin** LUT (`[2.6, 2.8, 3.0, 3.2, 3.4] m → [0.25, 0.30, 0.40, 0.48, 0.55] m`).
   - **`37.04` / `110.0` / `50.0` in `Rec 5` are MPH speed gates:** `0x468FC` checks display units (`0x8099B6`: `0 = km/h`, `!= 0 = mph`) and switches between `(61 / 172 / 5 / 3 km/h)` and `(37.04 / 110 / 5 / 3 mph)` for LKA/LDW (and `80/180 km/h` vs `50/110 mph` for LCA).
   - **Steering Wheel Angle (`HS 0x010 sig45`) IS received on M32R and transmitted over HPI `0x2008`:** Parsed at `0x0235F4 → 0xAE188 → 0x82C718` (`rad`), consumed by VDY (`vdy_sye` `0xC1F8C`), and packed into `0x2008 + 0x28` (`0xB0D68 → 0xAE214`).

3. **FCW / AEB Audit `[VERIFIED]`:** **Completely absent** from `F1FT-14F397-AG` (only 3 application CAN TX IDs exist in CanIf `0xD4D26`: `0x0A5`, `0x1B5`, `0x298`) and from `F1FT-14F397-BE`. **DAS is fully present and active** (Block B).

---

## 1. DSP Lane Input Consumption on M32R (`0x82D040`)

The TI DM6437 DSP sends the 35-word (`0x8C` B) lane output block over HPI message `0x2010` (`+0x000`). M32R `0x000B0E74 → 0x000B1920` copies it into `0x82D040..0x82D0CB` with validity word at `0x82D0CC` (`1 = valid`). All functional consumers read it atomically via **`0x000B195C(dst, &valid)`** under critical section #21 (`0x0008B9EC(21)` / `0x0008BA0C(21)`) `[VERIFIED]`.

### 1.1 Exhaustive Consumer Inventory `[VERIFIED]`

| # | Consumer Function | Local Copy | Subsystem | Destination RAM / Downstream Workers |
|---:|---|---|---|---|
| 1 | **`0x0003A948`** (`0x3A970`) | `sp+0x24` (`valid` @ `sp+0x20`) | **DAS (Driver Alert / Block B)** | `0x8098C4..0x8098E4` → `0x0003AC7C → 0x0003C0B0` → `0x8098E8[0..3]` → `0x0003AD44 → 0x000ADB20 → 0x82C6A4` → `HS 0x298 b5` |
| 2 | **`0x00044388`** (`0x443A0`) | `sp+0x134` (`valid` @ `sp+0x130`) | **LKA / LCA / LDW + Blockage DTC** | `0x80997C..0x8099D3` → `0x00045238 → 0x0004ACB4` (12-stage stack) → `0x00045268 → 0x000B13D4 → 0x82CF50` → `HS 0x0A5`; blockage pair `0x82C124/125` (`0xACACC`) → DTC `0x1E1E` (`0x12898 → 0x2CD04`) |
| 3 | **`0x000A5B94`** (`0xA5BA8`) | `sp+0x0C` (`valid` @ `sp+0x08`) | **TSR (Traffic Sign Recognition) Road/Lane Context** | `0x82A464` (called from `0x00099DC0` at `0x99E18`) → `0x00096310` (TSR fusion using TSR table `0x82B888` via `0xA40DC`, lane width, adjacent lanes, marker types, roadwork flag) and `0x0009A280` (MEAS freeze `0x20041500` via `0x83088`) |
| 4 | **`0x000B1C7C`** (`0xAF310`) | Direct `0x82D040` (`0xB0` B) | **MEAS Capture** | `0x00083088 → 0x000828D4` (descriptor `0xE87F4`, class `0x800A`, captures `0x82D040..0x82D0EF` incl. pitch, blockage, validity, alignment) |

### 1.2 Field-Level Transformations by Each Consumer `[VERIFIED]`

#### A. Consumer 1 — DAS Adapter (`0x0003A948`, `0x3AA5C..0x3AC58`)
Reads only 5 words from `0x82D040`: `+0x00` (`lat_offset`), `+0x2C` (`lane_width`), `+0x3C` (`conf_L`), `+0x40` (`conf_R`), `+0x48` (`lane_valid`), plus `valid` (`sp+0x20`):
- **Confidence quantization (`0x3AA9C..0x3AB74`):** Maps `conf_L` → `f32 @ 0x8098D8` and `conf_R` → `f32 @ 0x8098DC` using IEEE-754 thresholds `15.0f` (`0x41700000`), `60.0f` (`0x42700000`), `90.0f` (`0x42B40000`):
  - `< 15.0` → `0.0f`; `[15.0, 60.0)` → `1.0f`; `[60.0, 90.0)` → `2.0f`; `>= 90.0` → `3.0f`.
- **Single-side virtual width compensation (`0x3AB78..0x3AC54`):** Let `W_def = *(f32*)0x8041B0` (`3.5f` m from Block B `rec+0x3F4`):
  - Both sides `> 0`: `0x8098D4 = lane_width`, `0x8098E0 = lat_offset`.
  - Only right side `> 0` (`conf_L_q == 0`): `0x8098D4 = W_def`, `0x8098E0 = lat_offset + (W_def - lane_width) / 2.0f` (`0x3ABD8..0x3ABEC`).
  - Only left side `> 0` (`conf_R_q == 0`): `0x8098D4 = W_def`, `0x8098E0 = lat_offset - (W_def - lane_width) / 2.0f` (`0x3AC00..0x3AC18`).
  - Both sides `== 0` or invalid: `0x8098D4 = W_def`, `0x8098E0 = 0.0f`, `0x8098D8 = 0x8098DC = 0.0f`.

#### B. Consumer 2 — LKA / LCA / LDW Fixed-Point Input Adapter (`0x00044388`, `0x443A0..0x4466C`)
Converts IEEE-754 floats from `0x82D040` into scaled fixed-point fields inside the LKA input struct **`0x80997C`** (`r6` of `0x4ACB4`):

| DSP Offset | Signal | Scale Constant (`host.lst`) | Destination RAM (`0x80997C + off`) | Type / Units | Invalid Fallback (`0x44608`) |
|---|---|---|---|---|---|
| `+0x00` | `lat_offset` (m) | `* 100.0f` (`0x42C80000` @ `443CC`) | **`0x8099A4`** (`+0x28`) | `s16` (`cm`) | `0` |
| `+0x04` | `heading` (rad) | `* 10000.0f` (`0x461C4000` @ `443B0`) | **`0x809994`** (`+0x18`) | `s32` (`0.1 mrad`) | `0` |
| `+0x10` | `LR pitch` (rad) | `* 10000.0f` (`0x461C4000` @ `44434`) | **`0x80999C`** (`+0x20`) | `s32` (`0.1 mrad`) | unchanged |
| `+0x14` | `C0` curvature (1/m) | `* 100000.0f` (`0x47C35000` @ `443FC`) | **`0x809982`** (`+0x06`) | `s16` (`1e-5 1/m`) | `0` |
| `+0x20` | `C1` curv. rate (1/m²) | `* 100000.0f` (`0x47C35000` @ `44418`) | **`0x809984`** (`+0x08`) | `s16` (`1e-5 1/m²`) | `0` |
| `+0x2C` | `lane_width` (m) | `* 100.0f` (`0x42C80000` @ `443E4`) | **`0x809980`** (`+0x04`) | `s16` (`cm`) | `0x0118` (`280 cm = 2.80 m`) |
| `+0x3C` | `conf_L` (0..100) | `0xD28D0` (f32→u32 @ `44454`) | **`0x809986`** (`+0x0A`) | `u8` (`0..100`) | `0` |
| `+0x40` | `conf_R` (0..100) | `0xD28D0` (f32→u32 @ `44464`) | **`0x809987`** (`+0x0B`) | `u8` (`0..100`) | `0` |
| `+0x48` | `lane_valid` (0/1) | `bset/bclr #0` (`0x80` mask, M32R BE) | **`0x8099AC`** (`+0x30`, bit `#0`) | bitfield | `0` |
| `+0x4C` | `lane_crossing` (0/1/2) | `1 → bset #1`, `2 → bset #2` | **`0x8099AC`** (`+0x30`, bits `#1,#2`) | bitfield | `0` |
| `+0x70`/`+0x74` | `type_L` / `type_R` | `{1,5,6}→2` (dashed), `{2,3,4,7}→1` (solid/edge), `{9}→3` (virtual), else `0` | **`0x80998C` / `0x80998D`** (`+0x10/+0x11`) | `u8` (`0..3`) | `0` |
| `+0x78` | `construction/ambig` | `!= 0 → bset #5` (`0x04` mask) | **`0x8099AC`** (`+0x30`, bit `#5`) | bitfield | `0` |
| `+0x7C` | `blockage_state` (0..3) | bits `#3,#4` + `0xACACC` → `0x82C124/25` | **`0x8099AC`** (`+0x30`, bits `#3,#4`) | bitfield + DTC | `0` |

> **Note on M32R bit numbering `[VERIFIED]`:** Per `emulator/m32r_emu/src/cpu.rs:560,712`, M32R `bset #n`, `bclr #n`, and `btst #n` use big-endian bit numbering within a byte: `#0 = 0x80` (MSB) down to `#7 = 0x01` (LSB).

#### C. Consumer 3 — TSR Lane-Model Input Adapter (`0x000A5B94 → 0x82A464`)
Called from the TSR host task `0x00099DC0` at `0x99E18` (alongside DSP TSR table reader `0xA40DC → 0xB28E0`, `0x36C` B at `0x82B888`). Copies/sanitizes 18 fields from `0x82D040` into `0x82A464..0x82A4AB` (`0x48` B):
- `+0x00`: `lat_offset`, `+0x04`: `lane_width`, `+0x08/+0x0C`: `view_range_L/R`, `+0x10`: `lane_valid`, `+0x14`: `lane_crossing` (`0..2`), `+0x18/+0x1C`: `adj_L/R_valid`, `+0x20/+0x24`: `adj_L/R_width`, `+0x28/+0x2C`: `color_L/R` (`0..3`), `+0x30/+0x34`: `left/right_valid` (`0/1`), `+0x38/+0x3C`: `type_L/R` (`{0..7,9}`), `+0x40`: `construction` (`0..2`), `+0x44`: `word 34` (`+0x88`, unused padding).
- When `valid != 1` (`0xA5DBC`), zeroes validity flags (`+0x10, +0x18, +0x1C, +0x30, +0x34, +0x40, +0x44`).
- Consumed by `0x00096310` (TSR motorway/overtaking context fusion) and `0x0009A280` (MEAS freeze `0x20041500`).

---

## 2. Block B (`Rec 14–16`, `0x3F8` B) & `0x3A018 → 0x3C0B0 → 0x82C6A4 → HS 0x298 b5` (Driver Alert System — DAS)

### 2.1 End-to-End Architecture `[VERIFIED]`

Block B (`Rec 14–16`, all 3 identical with `JAMCRC = 0x55904165`, `0x3F8 = 1016` B) together with **`Rec 17–25`** (`0x10 = 16` B, speed gates in `m/s`) configures Ford's **Driver Alert System (`DAS`)** — a 10 Hz (`dt = 0.1 s`) camera-lane-swaying drowsiness monitor running on M32R:

```
Cal Rec 14..16 (0x3F8 B, idx=14+arg0[+3]) --[0xAD408]--> 0x81983C --[0x39CC8]--> 0x8041BC (+ 0x8041B0=3.5f)
Cal Rec 17..25 (0x010 B, idx=17+arg0[+4]) --[0xAD4FC]--> 0x81983C --[0x3A81C]--> 0x8041BC+0x490/494/49C/4A0

Periodic DAS Task (0x3AE20):
  1. 0x3A854 -> 0x41E00 : One-time init (clears 0x8098C4, 0x8098E8, 0x80991C, Simulink state 0x808FF8/0x809460)
  2. 0x3A948            : Input prep -> 0x8098C4..0x8098E5
       - 0xADBEC -> 0x8098C4 (ignition/reset or gear/reverse flag: 0 if valid==1 && val==0, else 1)
       - 0xADC50 -> 0x8098D0 (DAS user switch on/off from CAN 0x0C8 sig12 via 0xADC80)
       - 0xB195C -> 0x8098D4/D8/DC/E0 (lane_width, conf_L_q, conf_R_q, lat_offset)
       - 0xAE760 -> 0x8098C5 (turn indicators from CAN 0x260: 1=Left, 3=Right, 0=Off)
       - 0xAE5C8 -> 0x8098C8 (VDY vehicle velocity, m/s)
       - 0xAEB08 -> 0x8098CC (VDY compensated yaw rate, rad/s)
  3. 0x3AC7C -> 0x3C0B0 : 23.8 KB Simulink/TargetLink DAS core step (0x3C0B0..0x41DFC, dt = 0.1 s)
       - Inputs from 0x8098C4; states in 0x808FF8 / 0x809460 / 0x809910; outputs -> 0x8098E8[0..3] & 0x8098EC
  4. 0x3B184            : NVM persistence & trip/speed-reset supervision (0x8904C/0x8A1DC)
  5. 0x3AD44 -> 0xADB20 : Publishes 28-byte struct to 0x82C6A4 (valid=1 once cycle count *(u32*)0x8041B4 >= 6)
  6. 0x250D0 -> 0xADAF8 : Packs 0x82C6A4 into HS 0x298 byte 5 (COM signals 78, 79, 80, 81)
```

> **Clarification on `0x3A018` `[VERIFIED]`:** `0x0003A018` is not a separate function entry point; it lies inside the single monolithic Block B unpacker **`0x00039CC8..0x0003A818`** (which unpacks 150 scalar/array fields from `*(u32*)0x82C210` into `0x8041BC..0x804680` and `0x8041B0`).

### 2.2 Complete `HS 0x298` Byte 5 Signal & State Mapping (`0x251D8..0x25344`, `0xD521A`) `[VERIFIED]`

| COM Sig ID | `0xD521A` Row (`len, pos, pdu`) | `HS 0x298` Bit Field | `0x8098E8` / `0x82C6A4` Source | `0x3C0B0` Internal Source | Meaning & Exact States |
|---:|---|---|---|---|---|
| **81** | `02 2E 00 00` | **`b5[7:6]`** (2 bits) | `0x8098E8[+3]` → `0x82C6A4+0` | `state+0x281` (`0x41D58`) | **`DasWarn_D_Dsply` `[HYPOTHESIS name]`**: `0` = No warning, `1` = Level 1 (Amber / "Rest Suggested"), `2` = Level 2 (Red / "Rest Now"). Default `0` if invalid (`0x25334`). |
| **78** | `03 2B 00 00` | **`b5[5:3]`** (3 bits) | `0x8098E8[+0]` → `0x82C6A4+1` | `state+0x282` (`0x41D34`) | **`DasAlrtLvl_D_Dsply` `[HYPOTHESIS name]`**: Driver alertness bar level **`0..5`** (`5` = fully alert, `rec+0x3A8=5`). Default **`5`** if invalid (`0x2530C`). |
| **79** | `02 29 00 00` | **`b5[2:1]`** (2 bits) | `0x8098E8[+1]` → `0x82C6A4+2` | `sp+0xB7` (`0x41D40`) | **`DasStats_D_Dsply` `[HYPOTHESIS name]`**: DAS tracking/availability status **`0..3`** (`0` = Off/Inactive, `1`/`2` = Standby/Hold previous bar, `3` = Active tracking). |
| **80** | `01 28 00 00` | **`b5[0]`** (1 bit) | `0x8098E8[+2]` → `0x82C6A4+3` | `sp+0xB3` (`0x41D4C`) | **`DasOn_B_Stat` `[HYPOTHESIS name]`**: DAS enabled indicator **`0/1`**. Falls back to `0xB4F80` DID feature bit + `0xADC50` switch when `0x82C6A4` invalid (`0x25210..0x25264`). |

### 2.3 Key Block B (`Rec 14–16`) & `Rec 17–25` Calibration Parameters (`0x39CC8`, `0x3A81C`, `0x3C0B0`) `[VERIFIED]`

| Source Offset | RAM Address | Stock Value | Code Consumer & Exact Function |
|---|---|---|---|
| `Rec 17–25 +0x00` | `0x804658` (`+0x49C`) | **`15.56 m/s`** (`56.0 km/h`, Rec 21–25; `16.67` Rec 19) | `0x3C544`, `0x3D994`, `0x3E2B0`, `0x3E314`: **DAS lower deactivation speed** (`v <= V_low_off`) |
| `Rec 17–25 +0x04` | `0x80465C` (`+0x4A0`) | **`16.95 m/s`** (`61.0 km/h`, Rec 21–25; `17.94` Rec 19) | `0x3E2F8..0x3E310`: **DAS lower activation speed** (`v > V_low_on`) |
| `Rec 17–25 +0x08` | `0x80464C` (`+0x490`) | **`68.0 m/s`** (`244.8 km/h`) | `0x3E25C..0x3E274`: **DAS upper speed re-enable** (`v <= 68.0 m/s`) |
| `Rec 17–25 +0x0C` | `0x804650` (`+0x494`) | **`70.0 m/s`** (`252.0 km/h`) | `0x3E1FC`: **DAS upper speed deactivation** (`v > 70.0 m/s`) |
| `Rec 14 +0x1DE` | `0x8041BC+0x0C0` | `600` (`u16→f32`) | Window/timer tick count (`60 s` @ 10 Hz) |
| `Rec 14 +0x1E2/+0x1E4` | `0x8041BC+0x048/+0x04C` | `3000` / `9000` | `5 min` / `15 min` long-term driver baseline windows @ 10 Hz |
| `Rec 14 +0x208..+0x268` | `0x8041BC+...` | `[25.0, 27.8, 31.3, 36.1, 41.7, 70]` → `[1.0 .. 0.278]` | **DAS speed-weighting curve** (previously misattributed to LKA) |
| `Rec 14 +0x36C` | `0x8041BC+0x0A8` | `1800` (`u16→f32`) | `180 s` (`3 min`) timer window |
| `Rec 14 +0x386` | `0x804260` (`+0x0A4`) | `100.0f` | `0x418FC`, `0x41940`: Alertness index scale (`0..100`, 42-bin histogram `0x418E4..0x4193C`) |
| `Rec 14 +0x398..+0x3A4` | `0x8041BC+0x2A0..0x2AC` | `50.0, 30.0, 15.0, 2.0` | `0x3F768..0x3F8F8`: Alertness score thresholds for bar/drowsiness levels |
| `Rec 14 +0x3A8..+0x3AB` | `0x80467C..0x80467F` | `5, 3, 2, 1` (`u8`) | `0x41A94`, `0x41B28`, `0x41B84`: Max bars (`5`) & drowsiness bar thresholds (`3, 2, 1`) |
| `Rec 14 +0x3DE` | `0x80467B` (`+0x4BF`) | `3` (`u8`) | `0x41BCC`, `0x41C80`: Recovery bar ceiling (`min(3, bar_at_warn + 1)`) |
| `Rec 14 +0x3E0` | `0x80461C` (`+0x460`) | **`120.0f` s** | `0x41C04..0x41C18`: Level-1 (Amber) warning minimum/recovery timer (`2 min`) |
| `Rec 14 +0x3E4` | `0x804620` (`+0x464`) | **`300.0f` s** | `0x41CB0..0x41CC4`: Level-2 (Red) warning minimum/recovery timer (`5 min`) |
| `Rec 14 +0x3E8` | `0x80462C` (`+0x470`) | **`0.1f` s** | `0x41CE8..0x41D00`: DAS warning timer step (`dt = 100 ms` = 10 Hz) |
| `Rec 14 +0x3F4` | **`0x8041B0`** | **`3.5f` m** | `0x3A80C` → `0x3AB98`/`0x3AC34`: Default lane width when one or both lines drop out |

### 2.4 DAS Warning FSM (`0x41AB0..0x41D60`) `[VERIFIED]`
State is stored in `dwork+0x295[7:6]` (`1 = Idle`, `2 = Amber/Lvl1`, `3 = Red/Lvl2`) with timer `dwork+0x268` (seconds):
- **State 1 (`0x40`, `DasWarn=0`):** Requires `sp+0xB7 == 3` (active) and `sp+0x1F == 1` (warnings enabled). If `state+0x3FE == 1` → enters **State 2 (`0x80`, `DasWarn=1`)**; if `state+0x3FE == 2` → enters **State 3 (`0xC0`, `DasWarn=2`)**. In both transitions, `dwork+0x268 = 0.0f` and recovery target `dwork+0x291 = min(5, current_bar + 1)`.
- **State 2 (`0x80`, `DasWarn=1`):** Escalates to **State 3 (`0xC0`, `DasWarn=2`)** if `state+0x3FE == 2`. Clears to **State 1 (`DasWarn=0`)** if `current_bar >= min(3, dwork+0x291)` AND `dwork+0x268 >= 120.0 s`, or if DAS becomes inactive/disabled. Otherwise `dwork+0x268 += 0.1 s`.
- **State 3 (`0xC0`, `DasWarn=2`):** Clears to **State 1 (`DasWarn=0`)** if `current_bar >= min(3, dwork+0x291)` AND `dwork+0x268 >= 300.0 s`, or if DAS becomes inactive/disabled. Otherwise `dwork+0x268 += 0.1 s`.

---

## 3. LKA / LCA / LDW Control Stack (`0x42544..0x4B4BC` → `HS 0x0A5`)

### 3.1 Calibration Record Structure (`Rec 0–12`, `0x624` B, Active = `Rec 5` @ `cal+0x2090`) `[VERIFIED]`

`0x000AD31C..0x000AD404` splits the selected `0x624` B record into 4 pointers, then invokes **`0x00042544..0x00044374`** to convert IEEE-754 floats into scaled fixed-point RAM (`0x804708..0x804A32`):

| Sub-block | `Rec 5` Range | Size | Loader Ptr | RAM Dest | Functional Role |
|---|---|---|---|---|---|
| **SB1** | `+0x000..+0x07F` | `0x080` B | `0x82C228` | `0x804708..0x80476A`, `0x804A22..25` | Shared hysteresis (`0.5 m` width, `0.5` lat accel, `0.5` long accel), driver override torque (`-70/-30/+30/+70`), IPC status debounce timers (`2.0/2.0/0.5/0/1.0/0.15/0.5 s`), curvature/heading filters |
| **SB2** | `+0x080..+0x333` | `0x2B4` B | `0x82C218` | `0x80476C..0x8048BE`, `0x804A27..28` | **LDW**: Speed gates (`61..172 km/h` / `37.04..119.5 mph`, hyst `5/3`), lane width (`2.7..7.1 m`), conf (`70`, hyst `20`), long accel (`-2.0..+1.3 m/s²`), 4 sensitivity profiles (`+0x10C..0x330`), warning duration/cooldown (`+0x1F4=3.9 s`, `+0x1F8=0.1 s`) |
| **SB3** | `+0x334..+0x597` | `0x264` B | `0x82C21C` | `0x8048C0..0x8049DC`, `0x804A29..31` | **LKA**: Speed gates (`61..172 km/h` / `37.04..110 mph`, hyst `5/3`), lane width (`2.7..7.1 m`), conf (`70`, hyst `20`), long accel (`-2.0..+1.3 m/s²`), **hold timer `+0x4AC = 6.0 s`** (`0x804974`), hands-off window (`+0x4C4..4CC`), **5-pt lane-width→margin LUT (`+0x4DC..528`)**, hands-off/override supervision (`+0x540..594`) |
| **SB4** | `+0x598..+0x623` | `0x08C` B | `0x82C220` | `0x804734`, `0x8049E0..0x804A20`, `0x804A32` | **LCA & Lateral Control Law**: Speed gates (`80..180 km/h` / `50..110 mph`, hyst `5/3`), conf (`70`), hands-off levels (`+0x5E0..5E8 = 2/4/6 s`), lookahead `T_LA`, `L_offset`, `L_min`, `L_max`, `L_scale_LKA/LCA`, `K_lat`, `K_head0`, `K_curv` |

### 3.2 12-Stage Master Execution Pipeline (`0x45A80 → 0x44388 / 0x45238 → 0x4ACB4 / 0x45268`) `[VERIFIED]`

Main scheduler `0x00045A80` (normal mode `*(u8*)0x8046EC == 0`) executes:
1. **`0x00044388`**: Input adapter — populates `0x80997C` (DSP lane block `0xB195C`, PSCM `0x140` via `0xB0FD8`, turn signals `0xAE760`, driver torque `0xAF3BC`, vehicle wheelbase/width `0xB40EC`/`0xB42CC` → `0x809B26`/`0x809B24`, VDY speed `0xAE5C8` → `0x8099AE` [cm/s], VDY long accel `0xAE62C` → `0x8099C6`, lat accel `0xAE39C` → `0x8099C4`, units km/h-vs-mph `0xAF180` → `0x8099B6`, brake/wiper/reverse flags `0xAEE98`/`0xAF10C`/`0xB1000` → `0x8099BC`).
2. **`0x00045238 → 0x0004ACB4(mode, state=0x809B20, in=0x80997C, mid=0x8099D4, out=0x809AC8)`**:
   - **Stage 1 (`0x04A370`)**: Feature enable (`0x49B2C` reads NVM & DID `0xB4F80`), steering/yaw override pre-checks (`0x4A1A8` uses `0x80475A/5C/A22/A23`).
   - **Stage 2 (`0x049A54`)**: Computes left/right wheel-to-line distances (`d_left`, `d_right`) from `lat_offset`, `lane_width`, and `W_veh`.
   - **Stage 3 (`0x047740`)**: `0x47F68` (vehicle half-width `0x80476E`), `0x4738C` (curvature/heading/lateral-velocity filter using `0x804708..0x804718`, `0x804762/64`), `0x47638`.
   - **Stage 4 (`0x047780 → 0x0479BC`)**: **LDW departure boundary / DLC / TLC** calculator across all 4 sensitivity profiles (`0x80478C..0x8048B6`).
   - **Stage 5 (`0x045D94`)**: **Arm / Suppression Gate Engines** (all 3 share hysteresis primitives `0x45DD4`, `0x45E08`, `0x45E38`, and 5-tick debounce `0x45E68`):
     - **`5a. 0x046CE8`**: **LDW gates** (`SB2`: `61..172 km/h` / `37.04..119.5 mph`, `5/3` hyst, `2.7..7.1 m` width, `70/50` conf, curvature, long/lat accel, turn signal, blockage, roadwork).
     - **`5b. 0x046538`**: **LKA gates** (`SB3`: `61..172 km/h` / `37.04..110 mph`, `5/3` hyst, `2.7..7.1 m` width, `70/50` conf, `[-2.0, +1.3] m/s²` long accel, lat accel, yaw/curvature, turn signal + 5-tick lane-change debounce, roadwork `0x8099AC #5`, blockage `#3/#4`, PSCM/brake/wiper/override flags).
     - **`5c. 0x045F34`**: **LCA gates** (`SB4`: `80..180 km/h` / `50..110 mph`, `5/3` hyst → drops at `75 km/h` stock, `70` conf, curvature/accel/override gates).
   - **Stage 6 (`0x04A94C`)**: **LDW Haptic Warning State Machine**:
     - `0x4A85C`: Evaluates departure zone `r5+0x70` (`0=None, 1=Left, 2=Right, 3=Both, 4=Suppressed`).
     - `0x4A6C8`: Updates LDW warning state **`0x809ACD`** (`out+0x05`: `0=Standby, 1=Warn Left, 2=Warn Right, 3=Suppressed/Cooldown`).
     - `0x4A7E0`: Runs warning duration timer (`0x8048BE` = `rec+0x1F8`) and re-arm cooldown timer (`0x8048BC` = `rec+0x1F4 = 3.9 s`).
   - **Stage 7 (`0x0478AC → 0x0479BC`)**: **LKA intervention trigger boundary** calculator (same `0x479BC` kernel with `SB3` parameters `0x8048D8..0x804970`).
   - **Stage 8 (`0x0484FC`)**: **LKA/LCA Master Intervention FSM & Driver Supervision**:
     - `0x49964`: Arbitration pre-check.
     - `0x49790` (`0x48C38`, `0x48BA8`, `0x48B48`, `0x4886C`, `0x487E4`): **Hands-on / Driver Override detection** using `0x8049B8/BA` (`rec+0x540/544 = 3.0 s`), `0x804A2F`, and driver steering torque (`0x8099CE` vs `0x804744..4A = -70, -30, +70, +30` from `HS 0x180 sig69` at `0x44DBC..0x44E78`!).
     - **`0x493C8`**: **LKA / LCA Master Mode FSM** stored at **`0x809B0C`** (`out+0x44`):
       - `0` = Standby / Idle
       - `1` = **LKA Left intervention** (`0x495E0`)
       - `2` = **LKA Right intervention** (`0x495E0`)
       - `3` = **Suppressed / Override / Cooldown** (`0x4941C`)
       - `4` = **LCA (Continuous Lane Centering)** (`0x4969C`)
       - **Intervention Hold Timer (`0x493DC`, `0x4976C`):** Loads `0x804974` (**`rec+0x4AC = 6.0 s`** in `Rec 5`, `3.7 s` in other records) on LKA entry; uses `0x804976` (`rec+0x4B0 = 1.0 s`) and `0x80497C` (`rec+0x4B8 = 1.0 s`) for transition/cooldown timing; `0x804734` (`rec+0x5DC = 0.02 s`) for LCA entry timing.
   - **Stage 9 (`0x048540`) & Stage 10 (`0x048690`)**: **LKA (`0x809B0D`) & LCA (`0x809B0E`) Hands-Off Escalation Level (`0..3`)** over a `60 s` (`0xEA60 ms`) rolling window (`0x804982` = `rec+0x4C4..4CC` for LKA; `0x804A00` = `rec+0x5E0..5E8` = **`2.0 s / 4.0 s / 6.0 s`** for LCA!). `0x452AC..0x452F8` publishes `max(0x809B0D, 0x809B0E)` (`0..3`).
   - **Stage 11 (`0x048770`)**: **Exact Lateral Control Law (`LaRefAng`)** — detailed in §3.3 below.
   - **Stage 12 (`0x04AD78`: `0x4B2CC`, `0x4B0D0`, `0x4AEC4`)**: Persists LDW/LKA/LCA distance & intervention counters (capped at `0x186A0 = 100000`) to NVM (`0x8904C` / `0x8A1DC`).
3. **`0x00045268`**: Output publisher — runs `0x00047FA4` twice (IPC/PSCM status state encoder with debounce timers `0x80474C..0x804758`) to generate **`LdwActvStats_D_Req`** (`0x809B34`, `0..7`) and **`LkaActvStats_D_Req`** (`0x809B3E`, `0..7`, where `6 = LCA`, `7 = both suppressed`), scales curvature (`0x8099D8 / 100000.0f` → `1/m`) and `LaRefAng` (`0x809B10 / 10000.0f * 1000.0f` → `mrad`), and commits the 56-byte output via `0x000B13D4 → 0x82CF50`.

### 3.3 Exact Lateral Control Law (`0x048770`: `0x49310 → 0x48E70`) `[VERIFIED]`

Every single arithmetic instruction producing **`LaRefAng`** (`*(s32*)0x809B10` = `out+0x48`, in `0.1 mrad` fixed-point) is verified directly from `0x48E70..0x493C4`:

1. **LKA Target Lateral Margin & Curvature Shift (`0x49310..0x493C4`):**
   - Interpolates 5-point LUT `0x804988` (`Rec 5 +0x4DC..0x528`, lane width `[2.6, 2.8, 3.0, 3.2, 3.4] m` → target margin `[0.25, 0.30, 0.40, 0.48, 0.55] m`, in `cm`) via `0x4B4BC` → `margin_cm` (`mid+0xB8`).
   - Computes speed/curvature lateral shift (`0x49360..0x493B8`):
     $$\Delta y_{\text{curv}} = \text{clamp}\!\left(\frac{(C_0 \cdot v_{\text{cm/s}} / 100) \cdot v_{\text{cm/s}}}{100000} \cdot \frac{K_{a_y}}{1000}\right)$$
     where `K_ay` (`0x8049B0`) and clamp `0x8049B4` are `0` in stock `Rec 5` (`rec+0x52C..538 = 0.0f`), producing `mid+0xBA` (left) and `mid+0xBC` (right).

2. **LKA ↔ LCA Blend Ramps (`0x49258`, `0x490F4`, `0x48F98`):**
   - `blend_y` (`mid+0xDC` ∈ `[0..255]`, `0x49258`): Ramps at rate `0x804A08` (`rec+0x5F0 = 0.5 s`) between `0` (LKA edge target) and `255` (LCA lane-center target).
   - `blend_L` (`mid+0xE4` ∈ `[0..255]`, `0x490F4`): When `mode ∈ {1, 2}` (LKA Left/Right), ramps **down** toward `0`; otherwise (LCA/Standby) ramps **up** toward `255` at step `clamp((200 * 255 * dt_ms) / 100000, 1, 255)` (`0x804A06` = `rec+0x5EC = 2.0`).
   - `blend_lca` (`mid+0xEC` ∈ `[0..255]`, `0x48F98`): Ramps up when `mode == 4` (LCA), down otherwise, at rate `0x804A1E` (`rec+0x61C = 0.1`).

3. **Target Lateral Position Error `y_err` (`0x491A8..0x49254` → `mid+0xE0`, in `cm`):**
   - If `blend_y == 255` (pure LCA): $y_{\text{err}} = y_{\text{center}}$ (`mid+0x26`).
   - If `mode == 1` (LKA Left): $y_{\text{LKA}} = d_{\text{left}} - \text{margin} - \Delta y_{\text{curv,L}} - y_{\text{extra}}$ (`0x804A0A = rec+0x5F4 = 0`).
   - If `mode == 2` (LKA Right): $y_{\text{LKA}} = d_{\text{right}} + \text{margin} - \Delta y_{\text{curv,R}} + y_{\text{extra}}$.
   - Otherwise linearly blends `y_LKA` and `y_center` by `blend_y / 255`.

4. **Lookahead Distance `L_eff` (`0x49040..0x490F0` → `mid+0xE8`, in `cm`):**
   - Interpolates mode scale $S_L \in [100, 300]$ (`1.0×`..`3.0×`) between **`0x804A14`** (`rec+0x608 = 3.0` for LKA, `blend_L=0`) and **`0x804A16`** (`rec+0x60C = 1.0` for LCA, `blend_L=255`).
   - Computes base lookahead (`0x49094..0x490E0`):
     $$L_{\text{base}} = \text{clamp}\!\left(v_{\text{cm/s}} \cdot T_{\text{LA}} + L_{\text{off}},\; L_{\min},\; L_{\max}\right)$$
     with stock `Rec 5` values (`0x4425C..0x442C4`):
     - $T_{\text{LA}}$ = `0x804A0E` (`rec+0x5FC = 0.5 s`, stored as `500 ms`)
     - $L_{\text{off}}$ = `0x804A0C` (`rec+0x5F8 = 50.0`, stored as `5000 cm` = `50.0 m`)
     - $L_{\min}$ = `0x804A12` (`rec+0x604 = 10.0 m`, stored as `1000 cm`)
     - $L_{\max}$ = `0x804A10` (`rec+0x600 = 60.0 m`, stored as `6000 cm`)
   - Applies mode multiplier: $L_{\text{eff}} = (S_L \cdot L_{\text{base}}) / 100$ (so LKA uses `3.0×` longer lookahead than LCA for softer boundary nudging).

5. **Final `LaRefAng` Control Law (`0x48E70..0x48F94` → `0x809B10`, in `0.1 mrad`):**
   - Interpolates heading gain $K_{\text{head}}$ (`0x48E84..0x48EC0`) between `0x804A1A` (`K_head0`) and `0x804A1C` (`K_head1`) using `blend_L`.
     - **Dead-field bug verified at `0x44314..0x4432C`:** `0x44314` loads `rec+0x614` (`K_head0 = 0.4f → 40`) and executes `sth r12,@r7 -> sth r12,@r3`, storing the same value into **both** `0x804A1A` and `0x804A1C` while completely skipping `rec+0x618` (`K_head1`)!
   - Evaluates the 3-term lateral guidance law (`0x48EC4..0x48F30`):
     $$\theta_{\text{ref}}\;[0.1\;\text{mrad}] = \frac{1}{100}\left[K_{\text{lat}} \cdot \frac{y_{\text{err}} \cdot 10000}{\max(1,\; L_{\text{eff}})} \;-\; K_{\text{head}} \cdot \psi_{[0.1\;\text{mrad}]} \;+\; K_{\text{curv}} \cdot \frac{(C_{0,[10^{-5}]} \cdot L_{\text{wb,cm}} / 100) \cdot 10000}{100000}\right]$$
     with stock `Rec 5` gains:
     - $K_{\text{lat}} = 100$ (`1.00`, `0x804A18` ← `rec+0x610 = 1.0f`)
     - $K_{\text{head}} = 40$ (`0.40`, `0x804A1A/1C` ← `rec+0x614 = 0.4f`)
     - $K_{\text{curv}} = 80$ (`0.80`, `0x804A20` ← `rec+0x620 = 0.8f`)
     - $L_{\text{wb,cm}}$ = `*(s16*)0x809B26` (vehicle wheelbase/lever arm from `0xB40EC * 100.0f` at `0x44F0C..0x44F38`).
   - Also computes diagnostic/secondary angles `out+0x4C` (same equation with fixed `2000 cm = 20 m` curvature lookahead, `0x48F34..0x48F6C`) and `out+0x50` (raw geometric angle at `4000 cm = 40 m`, `0x48F70..0x48F8C`).

### 3.4 `HS 0x0A5` Wire Encoding, Saturation & Checksums (`0x00024D98..0x000250CC`) `[VERIFIED]`

`0x24660 → 0x24D98` reads the 56-byte LKA output struct from `0x82CF50` (`0x000B137C`) and packs all 9 COM TX signals of **`HS 0x0A5`** (COM TX PDU 2):

| COM Sig | `0xD521A` | Bits in `0x0A5` | Source (`0x82CF50+`) | Scaling / Saturation / Default |
|---:|---|---|---|---|
| **97** | `02 08 00 02` | `b1[1:0]` (2b) | `+0x10` (valid `+0x14`) | `LdwWarn_D_Req` (`0..3`; `0` if invalid) |
| **98** | `03 0C 00 02` | `b1[6:4]` (3b) | `+0x08` (valid `+0x0C`) | `LdwActvStats_D_Req` (`0..7`; `7` if invalid) |
| **94** | `08 10 00 02` | `b2[7:0]` (8b) | Computed (`0x25010..44`) | **Checksum #1:** `~((curv>>8)+(curv&0xFF)+(ang>>8)+(ang&0xFF)+(sig92&1)+(cnt&0xF)) & 0xFF` |
| **102** | `03 1C 00 02` | `b3[6:4]` (3b) | `+0x00` (valid `+0x04`) | **`LkaActvStats_D_Req`** (`0..7`, `6=LCA`, `7=suppressed`; `7` if invalid) |
| **92** | `01 1F 00 02` | `b3[7]` (1b) | `+0x27` (valid `+0x28`) | 1-bit flag (`0` if invalid; `LaRampType` / hands-off) |
| **93** | `0C 20 00 02` | `b4:b3[3:0]` (12b) | `+0x1C` (f32 mrad) | **`LaRefAng`**: clamped `[-102.4f, +102.35f]` (`0xC2CCCCCD`/`0x42CCB333`), `round((x + 102.4) / 0.05)` (`0x3D4CCCCD`), invalid = **`0x800`** |
| **83** | `08 28 00 02` | `b5[7:0]` (8b) | Computed (`0x25048..8C`) | **Checksum #2:** `~((sig97&3) + ((sig98&7)<<2) + ((sig102&7)<<5) + ((cnt&0xF)<<4) + (3<<2)) & 0xFF` |
| **82** | `04 34 00 02` | `b6[7:4]` (4b) | `*(u8*)0x8040DC & 0xF` | 4-bit rolling counter (incremented in `0x2467C`) |
| **84** | `0C 38 00 02` | `b7:b6[3:0]` (12b) | `+0x2C` (f32 `1/m`) | **`LaCurvature`**: clamped `[-0.01024f, +0.010235f]` (`0xBC27C5AC`/`0x3C27B0B4`), `round((x + 0.01024) / 5e-6)` (`0x36A7C5AC`), invalid = **`0x800`** |

### 3.5 PSCM Handshake (`HS 0x140`) `[VERIFIED]`
- CAN `0x140` (CanIf `RX[17]` → PduR `0x0E` → COM PDU 17) carries `sig23` (`b7[3:2]` = **`LaActAvail_D_Actl`**), `sig24` (`b7[4]`), and `sig25` (`b7[5]`).
- RX callbacks `0x22150`, `0x221CC`, `0x22218` write these via **`0x000B1028`** (`0xB0FB0` reads back current struct before update).
- `0x00044388` reads them at `0x44670` (`0xB0FB0`) and `0x4467C` (`0xB0FD8`) and maps `LaActAvail_D_Actl` (`0..3`) into `0x8099C2` bits `[2:1]` (`0x446D8..0x4473C`), plus readiness flags at `0x8099C2` bits `#0` and `#7` (`0x44680..0x446D4`).
- Downstream LKA/LCA gates (`0x46538`, `0x45F34`) and master FSM (`0x493C8`) require PSCM availability in `0x8099C2` before arming or maintaining LKA/LCA steering requests.

---

## 4. Audit: FCW / AEB and Driver Alert (DAS) Status in M32R `[VERIFIED]`

| Feature | Status in `F1FT-14F397-AG` | Code-Backed Proof |
|---|---|---|
| **Driver Alert System (`DAS`)** | **PRESENT & ACTIVE** | Full Simulink/TargetLink pipeline `0x39CC8` / `0x3A81C` / `0x3A948` / `0x3AC7C → 0x3C0B0` / `0x3B184` / `0x3AD44 → 0x82C6A4 → HS 0x298 b5`; calibrated by `Rec 14–16` (`0x3F8` B) + `Rec 17–25` (`16` B); gated by user switch `0x0C8 sig12` (`0xADC80`) and DID feature bit (`0xB4F80`). |
| **FCW / AEB / Pre-Collision (CMbB / PCS)** | **ABSENT (0 code, 0 cal, 0 CAN TX)** | (1) CanIf TX table `0xD4D26` contains **only** `0x70E` (UDS), `0x63E` (NM), `0x298` (AHB+DAS), `0x1B5` (TSR), `0x0A5` (LKA/LCA/LDW) — zero brake/FCW/AEB frames. (2) All 30 calibration records of `F1FT-14F398-AG` are 100% mapped to LKA/LCA/LDW, TSR, DAS, Camera/Blockage, and AHB. (3) String/symbol audit of `F1FT-14F397-AG` finds zero FCW/AEB/PCS/CMbB/radar/pedestrian strings. (4) Per `docs/dsp/WS7_DEEP_PIPELINE_AND_HPI_MAP.md`, DSP `LDObstacleTracker` exports 0 fields to M32R. |

---

## 5. Vehicle Dynamics (`VDY`) Subsystem & HPI `0x2008` (`0x300` B)

### 5.1 Complete CAN RX Signal Inventory (21 COM RX PDUs, `0xD4CC6` → `0xD6084` → `0xD521A`) `[VERIFIED]`

The CanIf RX table (`0xD4CC6`, 24 IDs; `0xD4C66`, 24×4 B descriptors) routes 21 application CAN IDs through PduR (`0xD6084`, 21×4 B) to COM PDUs `0..20` (`0xD521A`, 70 RX signals `sig 0..69`), read via `Com_ReceiveSignal` (`0x00029DCC`) in 52 RX notification callbacks (`0xD4D64..0xD4E34`, `0x21CF0..0x23844`):

| CAN ID | DLC | COM PDU | Key Signals (`sig#`, Byte/Bit, Scaling) | Setter → RAM (`0x82C6C8` block) | Primary Consumers |
|---|---:|---:|---|---|---|
| **`0x010`** | 8 | 19 | `sig45` (`b7[0:+15]`, `*0.06104° * π/180` rad, ±2000°), `sig39` (`b5[0:+15]`, same scale, rad/s), `sig40/43` signs | `0xAE188` → **`0x82C718`** (SteerAng); `0xAE244` → **`0x82C720`** (SteerRate) | VDY (`0xCEDF0`), AHB (`0x639EC`), TSR (`0xA3FC4`), **HPI `0x2008 +0x28`** (`0xB0D68`) |
| **`0x030`** | 8 | 6 | `sig1,2,19,22,38,46,51` (Headlamp / High-beam stalk / Flash-to-pass / Wiper / Lighting) | `0xB03F0`, `0xAEDE4`, `0xAEF90`, `0xAF9CC`, `0xAEF2C`, `0xB25D0` | AHB, LKA (`0x44388`), HPI `0x2008 +0x2B0` (`0xAEEFC`) |
| **`0x080`** | 8 | 13 | `sig5,6,7,21` (Wheel direction / powertrain status) | `0xAE0EC`, `0xAEFF4` | VDY (`0xCEF50`) |
| **`0x0C8`** | 8 | 7 | `sig10,12,18,26..32,35..37` (LKA/LDW/DAS/AHB user switches, cluster settings, units) | `0xADC80` (DAS sw), `0xB1114` (settings) | DAS (`0x3A948`), LKA (`0x44388`), AHB |
| **`0x0D0`** | 3 | 20 | `sig20` (`b2[4:+4]`, gear/PRNDL) | `0x236EC` | VDY / LKA |
| **`0x138`** | 7 | 15 | `sig8,16` (`b2`, `b4`) | — | Body / vehicle status |
| **`0x140`** | 8 | 17 | **`sig23` (`b7[3:2]` = `LaActAvail_D_Actl`)**, `sig24` (`b7[4]`), `sig25` (`b7[5]`) | `0xB1028` → read via `0xB0FD8`/`0xB0FB0` | **LKA/LCA PSCM handshake** (`0x44670/4467C`) |
| **`0x160`** | 8 | 0 | `sig0` (`b4[3:+1]`), `sig53` (`b7[0:+10]`) | `0xAF0D8` | LKA (`0x451D8 → 0xAF10C`) |
| **`0x17E`** | 8 | 11 | `sig47..50` (`b6..b7`: NAVI / country / road class) | `0xB2674/6C0/70C/758` | TSR (`0x99DC0`) & HPI `0x2008` |
| **`0x180`** | 6 | 1 | **`sig52` (`b3[0:+10]`, `*0.035 - 17.9` m/s² LatAccel)**, **`sig69` (`b1[0:+9]`, `raw - 256` Driver Steering Torque)**, `sig55` (`b5[0:+12]`) | `0xAE30C` → **`0x82C728`** (LatAccel); `0xAF388` → `0xAF3BC` (DrvTorque) | VDY (`0xCEE24`), LKA (`0x450B4`, `0x44DBC`), **HPI `0x2008 +0x50`** (`0xB0D84`) |
| **`0x190`** | 8 | 2 | **`sig64..67` (`b1/b3/b5/b7`, 4×15-bit Wheel Speeds FL/FR/RL/RR, `*0.01f` rad/s, `0x7FFE/7FFF`=inv)** | `0xADF00` (FL/FR), `0xADFA8` (RL/RR) → `0x82C6C8` | **VDY** (`0xCEE54/CEED0`), **HPI `0x2008 +0x08..+0x24`** (`0xB0D0C/B0D3C`) |
| **`0x1A8`** | 7 | 12 | `sig11` (`b6[5:+2]`, brake/ESP intervention) | `0xB10BC` | LKA (`0x45204 → 0xB1000`) |
| **`0x1C0`** | 2 | 4 | `sig17` (`b1[0:+2]`) | `0xAEE64` | LKA (`0x451AC → 0xAEE98`) |
| **`0x1E0`** | 7 | 3 | **`sig57` (`b5[0:+16]` `Veh_V_ActlBrk`, `*0.01f` km/h & `/3.6f` m/s)**, **`sig58..61` (4×8-bit wheel pulse counters)**, `sig54` (`b6[4:+2]`) | `0xADDC0` (km/h `0x82C738`), `0xAE4F0` (m/s `0x82C734`), `0xAE884/904` (pulses `0x82C700/0C`) | **VDY** (`0xCF040/CF0BC/CF174`), LKA (`0x45158`) |
| **`0x208`** | 3 | 18 | **`sig56` (`b1[0:+16]`, `*0.0002f - 6.5f` rad/s = Raw Yaw Rate `VehYaw_W_Actl`)** | `0xAE3CC` → **`0x82C72C`** | **VDY** (`0xCEDAC`), AHB (`0x65C50`), TSR (`0xA3F2C`), **HPI `0x2008 +0x58`** (`0xB0D90`) |
| **`0x218`** | 8 | 5 | `sig62,63` (`b7[5:+2]`, `b7[2:+2]`, wheel rotation directions) | `0xAE0EC` | VDY (`0xCEFCC`) |
| **`0x260`** | 6 | 8 | **`sig13` (`b3[4:+2]`), `sig14` (`b5[5:+2]`) = Turn Indicators L/R** | `0xAE72C` → **`0x82C798`** | DAS (`0x3A97C`), LKA (`0x44B2C`) |
| **`0x270`** | 1 | 14 | `sig3` (`b0[2:+2]`) | — | Vehicle status |
| **`0x310`** | 4 | 9 | `sig9` (`b1[5:+1]`), `sig68` (`b3[0:+5]`, display units / settings) | `0xB1114`, `0xAE6C8`, `0xAF228` | LKA/TSR/AHB |
| **`0x340`** | 8 | 16 | `sig4` (`b7[0:+10]`, ambient light / twilight?) | — | AHB/IC `[HYPOTHESIS]` |
| **`0x360`** | 7 | 10 | `sig15` (`b6[6:+1]`), `sig33` (`b0[5:+1]`), `sig34` (`b5[0:+24]` Odometer) | `0xADC1C`, `0xAFA74` | DAS (`0x3A958`), alignment, HPI `0x2008` |

### 5.2 Continental VDY Estimation Architecture (`0x000CE18C → 0x000BA370`) `[VERIFIED]`

The M32R runs Continental's full multi-model **VDY** stack (`0x000B5F08..0x000CF200`):

1. **Input & Vehicle Geometry Acquisition (`0x000CED48`, `0x000CE984`):**
   - `0xCED48` gathers raw CAN signals from `0x82C6C8` (`0xAE450` yaw rate, `0xAE214` steer angle, `0xAE39C` lat accel, `0xADF68`/`0xAE010` 4 wheel speeds, `0xAE0AC`/`0xAE148` wheel directions, `0xAE8DC`/`0xAE95C` 4 wheel pulse counters, `0xAE564` `Veh_V_ActlBrk`).
   - `0xCE984` loads vehicle geometry parameters from DID/NVM (`0xB408C..0xB4330`: wheelbase, track widths, wheel circumference, steering ratio, self-steer gradient).
   - `0xCE8B0` restores learned NVM calibration states (`0x8904C`: persisted yaw-rate zero offset and wheel-circumference correction factors); `0xCE398` writes updated NVM states (`0x8A1DC`).

2. **Sensor Pre-Processing (`0x000BA39C..0x000BA3DC`):**
   - `0x000C48E8` (`vdy_ve`): Velocity & longitudinal acceleration conditioning.
   - `0x000CD170` (`vdy_whs`): Wheel speed & pulse-counter conditioning.
   - `0x000B5F08` (`vdy_aye`): Lateral acceleration sensor conditioning.
   - `0x000B9784` (`vdy_gye`): Yaw-rate gyro sensor conditioning.
   - `0x000C3BD0` (`vdy_sye`): Steering-wheel angle sensor conditioning.
   - `0x000BAD88` / `0x000BAE20`: Input validation & covariance initialization.

3. **8 Sequential Kalman / Offset / Fusion Estimators (`0x000BA3E0..0x000BA478`):**
   - **`0x000C6F44`** (`0x82E088/0x82E0C8`): Longitudinal velocity & acceleration Kalman filter (`vdy_vel`, fuses 4 wheel speeds + `Veh_V_ActlBrk`).
   - **`0x000C3108`** (`0x82E2CC/0x82E31C`): Wheel-velocity correlation & dynamic wheel-circumference ratio estimator (`vdy_velcor`).
   - **`0x000CAD90`** (`0x82E3B4/0x82E424`): Motion state & standstill detector (`vdy_mot_st` → Forward / Reverse / Standstill / Unknown).
   - **`0x000B96D4`** (`0x82E52C/0x82E538`): **Gyro yaw-rate standstill offset compensator** (`vdy_gye` — learns zero-bias at standstill and persists via `0xCE398`).
   - **`0x000B7E0C`** (`0x82E584`): **Lateral acceleration offset compensator** (`vdy_aye`).
   - **`0x000C1F8C`** (`0x82E5F0/0x82E6AC`): **Steering-wheel-angle yaw-rate & steering-offset estimator** (`vdy_sye` — uses `HS 0x010 sig45`).
   - **`0x000CCE8C`** (`0x82E788/0x82E808`): **Wheel-speed-differential yaw-rate estimator** (`vdy_wye` — uses `HS 0x190` L/R wheel speed difference + learned circumference ratios).
   - **`0x000BE91C`** (`0x82E8F8/0x82E97C`): **Master yaw-rate & curvature fusion Kalman filter** (`vdy_ye` — fuses compensated gyro + wheel-diff + steering-angle + lat-accel models into final yaw rate, yaw-rate variance, and path curvature `0x82DE74`).
   - **`0x000BAE38`**: Packs final `VDY_VehDyn_t` struct (`r9`).

4. **VDY Output Publication (`0x000CE284..0x000CE394` → `0x82C6C8` shared block):**

| `VDY_VehDyn_t` Offset | Setter | Shared RAM Address | Getter | Signal & Consumers |
|---|---|---|---|---|
| `+0x04/+0x0C/+0x10` | `0xAE9E8` | `0x82C6C8+0xE8..0xF8` | — | VDY composite motion/velocity telemetry |
| `+0x48` | `0xAE594` | **`0x82C73C`** (valid `0x82C758`) | **`0xAE5C8`** | **VDY Velocity (`m/s`)** → DAS (`0x3A988`), LKA (`0x45018`), AHB (`0x635E8`), TSR (`0xA3EA8`), **HPI `0x2008 +0x68`** (`0xB0D9C`) |
| `+0x1C/+0x20` | `0xAEAC4` | **`0x82C6C8+0xFC/+0x100`** (valid `+0x104`) | **`0xAEB08`** | **VDY Compensated Yaw Rate (`rad/s`) + Variance** → DAS (`0x3A998`), AHB (`0x6382C`), TSR (`0xA3F20`), **HPI `0x2008 +0x70..+0x78`** (`0xB0DAC`) |
| `+0x4C` | `0xAE5F8` | **`0x82C740`** (valid `0x82C75C`) | **`0xAE62C`** | **VDY Longitudinal Acceleration (`m/s²`)** → LKA (`0x45078`), AHB (`0x63754`), **HPI `0x2008 +0x60`** (`0xB0DC4`) |
| `*(f32*)0x82DE74` | `0xAE48C` | **`0x82C730`** (valid `0x82C74C`) | **`0xAE4C0`** | **VDY Path Curvature (`1/m`)** → **HPI `0x2008 +0x7C`** (`0xB0DB8`) |
| `+0x3C/+0x40/+0x44` | `0xAEB4C` | **`0x82C7D0..0x82C7E0`** | `0xAEB84` | VDY lateral dynamics / slip / curvature variance |
| `+0x58` (`0..3`), `+0x5C` | `0xAF13C` | `0x82C6C8+...` | **`0xAF180`** | **Motion State** (`1→0` Forward, `2→1` Reverse, `3→3`, `0→2` Standstill) + state quality → LKA (`0x450F4`), **HPI `0x2008 +0x29C..+0x2A4`** (`0xB0E08`) |

### 5.3 Exact HPI `0x2008` (`0x2DC` B Payload / `0x300` B Frame) Host → DSP Map (`0x000B0CE8..0x000B0E70`) `[VERIFIED]`

Framed to `0x300` B with msg ID `0x2008` by `0x000148A8` / `0x00014F3C`; unpacked on DSP by `0x811F5600`:

| `0x2008` Payload Offset | Size | M32R Getter (`0xB0CE8` / `0xB0B6C`) | Source RAM | Content |
|---|---:|---|---|---|
| `+0x000..+0x007` | 8 B | `0xAF2C0` (`0xB0D00`) | `0x82C854/58` | CAN headlight / ambient status + valid |
| `+0x008..+0x027` | 32 B | `0xADF68` (`0xB0D0C`), `0xAE010` (`0xB0D3C`) | `0x82C6C8` | 4× Wheel speeds (`FL, FR, RL, RR`, rad/s from `0x190`) + 4× validity words (`+0x18..+0x24`) |
| `+0x028..+0x02F` | 8 B | **`0xAE214`** (`0xB0D68`) | **`0x82C718/1C`** | **Steering Wheel Angle (`rad`, from `HS 0x010 sig45`)** + valid |
| `+0x030..+0x03F` | 16 B | `0xAEC74` (`0xB0D70`) | `0x82C6C8` | VDY/CAN auxiliary struct A |
| `+0x040..+0x04F` | 16 B | `0xAED0C` (`0xB0D78`) | `0x82C6C8` | VDY/CAN auxiliary struct B |
| `+0x050..+0x057` | 8 B | `0xAE39C` (`0xB0D84`) | `0x82C728/44` | Raw Lateral Acceleration (`m/s²`, from `HS 0x180 sig52`) + valid |
| `+0x058..+0x05F` | 8 B | `0xAE450` (`0xB0D90`) | `0x82C72C/48` | Raw Yaw Rate (`rad/s`, from `HS 0x208 sig56`) + valid |
| `+0x060..+0x067` | 8 B | `0xAE62C` (`0xB0DC4`) | `0x82C740/5C` | **VDY Longitudinal Acceleration (`m/s²`)** + valid |
| `+0x068..+0x06F` | 8 B | `0xAE5C8` (`0xB0D9C`) | `0x82C73C/58` | **VDY Estimated Velocity (`m/s`)** + valid |
| `+0x070..+0x07B` | 12 B | `0xAEB08` (`0xB0DAC`) | `0x82C6C8+0xFC..104` | **VDY Compensated Yaw Rate (`rad/s`), Variance, Valid** |
| `+0x07C..+0x083` | 8 B | `0xAE4C0` (`0xB0DB8`) | `0x82C730/4C` | **VDY Path Curvature (`1/m`)** + valid |
| `+0x084..+0x14B` | 200 B | `0xB1D5C` (`0xB0DCC`) | `0x82D0F0` (`0xC8` B) | NAVI / GPS / Map data block 1 (CS #18) |
| `+0x14C..+0x1DB` | 144 B | `0xB1DC4` (`0xB0DD4`) | `0x82D1B8` (`0x90` B) | NAVI / Country / TSR context block 2 (CS #19) |
| `+0x1DC..+0x203` | 40 B | `0xB09A8` (`0xB0DE4`) | IC Struct #1 | Imager Control (`MT9V024` AEC state/exposure/brightness #1, DSP `0x80A53B98`) |
| `+0x204..+0x22B` | 40 B | `0xB09D0` (`0xB0DEC`) | IC Struct #2 | Imager Control (`MT9V024` AEC state/exposure/brightness #2, DSP `0x80A53B70`) |
| `+0x22C..+0x233` | 8 B | `0xB08A8` (`0xB0DF8`) | IC / Sensor | Imager status / temperature + valid |
| `+0x234..+0x26B` | 56 B | `0xB0B6C` (`0xB0E24`) | `0x82CE58..8F` (`0xAE804`, `0xAF0A8`, `0xACFBC`, `0xAD110`) | Ambient / calibration / alignment / NVM config snapshot |
| `+0x26C..+0x29B` | 48 B | `0xB1DF0` (`0xB0DDC`) | `0x82D248` (`0x30` B) | NAVI / TSR auxiliary block 3 (CS #19) |
| `+0x29C..+0x2A7` | 12 B | `0xAF180` (`0xB0E08`) | `0x82C6C8` | **VDY Motion State** (`0=Fwd, 1=Rev, 2=Standstill, 3=Unk`) + quality + valid |
| `+0x2A8..+0x2AF` | 8 B | `0xB0B6C` (`0xB0BC4/CC0`) | `0x82CE90/94` (`0xB4BE0`) | Camera / vehicle config status + valid |
| `+0x2B0..+0x2B7` | 8 B | `0xAEEFC` (`0xB0E14`) | `0x82C819/20` | Headlight / wiper / ignition byte + valid |
| `+0x2B8..+0x2C7` | 16 B | `0xB0B6C` (`0xB0CD4`) | `0x82CE98` (`0xB4494`, `0xAE698`) | Display units / country / auxiliary status |
| `+0x2C8..+0x2CB` | 4 B | Inline (`0xB0E34`) | `0x82CE44` | Monotonic sequence counter (`++seq`) |
| `+0x2CC..+0x2CF` | 4 B | Inline (`0xB0E40`) | Constant | Sync marker `0x55AA55AA` |
| `+0x2D0..+0x2D7` | 8 B | `0xA8B40` (`0xB0E58`) | `0x82CE4C` | **CRC-32C** over `[0x000..0x2DC)` (`+0x2D0/+0x2D4` zeroed before calc) |
