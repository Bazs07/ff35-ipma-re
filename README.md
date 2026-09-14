# IPMA — Image Processing Module A (Ford Focus Mk3.5)

The IPMA is the forward-facing camera module mounted behind the windshield. It is the "eyes" of
the ADAS suite on this vehicle: it processes the camera image to detect lane markings, other
vehicles, and (on facelifted cars) traffic signs, and publishes the results on the vehicle's
HS-CAN bus for other modules to act on. Concretely it is responsible for Lane Departure
Warning / Lane Keeping Aid (LDW/LKA), forward collision warning and autonomous emergency braking
(FCW/AEB), automatic high-beam control (AHB), and — on facelift hardware — traffic sign
recognition (TSR). Its diagnostic address is `0x706` on HS-CAN.

## What we know

- **Architecture:** Renesas M32R (M32192), big-endian. Confirmed by a custom disassembler
  (`m32r_dis.py`) and validated against the binary.
- **Firmware parts present in this repo:**
  - `F1FT-14F397-AG` (0.94 MB) — main application, **readable/plaintext** (not encrypted).
  - `F1FT-14F397-BE` (1.54 MB) — a newer/alternate application build, **encrypted** (entropy ≈ 7.99),
    cannot be statically analyzed.
  - `F1FT-14F398-AG` — the calibration data block (loaded at `0x902000`).
  - `F1FT-14F399-AD` — the Secondary Bootloader (SBL), partially disassembled (`extracted_SBL/sbl.asm`).
- **Key outputs on the bus:** `Lane_Assist_Data*` (`LaRefAng` steering-angle nudge ±5.9°, LKA/LDW
  status), `IPMA_Data` (HMI display + feature configuration), `CmbbBrkDecel`/`Fcw*` (AEB/FCW),
  `AhbcHiBeam_D_Rq` (high-beam request).
- **Calibration loader** at `0x15D94`: performs bounds checking against RAM/flash (`0xAA110`),
  validates a magic value `header[0x0C] == 0xAA5AA555`, and relocates the calibration block. It was
  proven that **there is no payload CRC** on the calibration data, meaning the calibration can in
  principle be edited at runtime (only a float value change plus the magic/structure and the
  outer VBF-level CRC need to be kept consistent).
- **Which calibration record is live is chosen at runtime** by a single configuration byte indexing a
  12-byte-entry descriptor table (loader at `0x15D94`, consumer at `0x000AD1B4`). The value of that
  byte is not statically known, which directly affects how a calibration patch must be written — see
  [`docs/CALIBRATION_RECORD_SELECTION.md`](docs/CALIBRATION_RECORD_SELECTION.md). That document also
  contains a full cross-platform comparison against a Ford Kuga Mk2.5 IPMA calibration, including an
  exact diff of a known-good third-party LKA/LCA modification on that platform.
- **Speed thresholds:** the LKA-related lookup axis in the executable (`0xD11F4`) contains
  `[50, 55, 60, 65, 70, 80]` km/h; the calibration block itself references 60/65/180 km/h.
- **LKA lane-angle math constants** (added 2026-09-13 update): the internal lane math is
  radian/milliradian based. `LaRefAng` is output at **0.05 mrad/bit** (constants `0.05`, `20.0`,
  `1000.0`/`0.001`, `57.2958`/`0.01745` found repeated through the constant pool around `0x10450`
  and rodata `0xE09F0`–`0xEB800`). The 12-bit `LaRefAng` field is centered at 2048 (signed,
  ±2048 = ±102.4 mrad ≈ **±5.9°**) — this is the torque-overlay reference-angle ceiling, and it
  is small enough to confirm this is a lane-centering *nudge*, not a full lane-centering system.
- **AHB (auto high-beam) calibration**, localized in the calibration block: two related parameter
  blocks were found — a hysteresis pair at `0x905f10`–`0x905f3c` (30.0/40.0 km/h on/off speeds
  with lux/rate coefficients), and a stronger, structured table at `0x907a08`–`0x907a60`
  interleaving speeds (15/25/30.5/40 km/h) with millisecond dwell timers (1000/6000/600/3000/500 ms)
  and lux coefficients — consistent with a genuine on/off-speed + dwell-time + light-threshold AHB
  table. The exact on-vs-off assignment and lux threshold still need CAN/UDS correlation to close out.
- **AEB/FCW calibration clusters** were located in the same calibration region (0x624-byte-stride
  records): time-to-collision values around 2.6–3.4 s, short-TTC/prefill values 0.25–0.55, and
  following-speed thresholds 25/30/40/50/60/65/70 km/h. The exact per-offset mapping and the
  AEB/FCW enable bit (which lives in As-Built configuration, not calibration) are not resolved yet.

## Current status / what's been done

- Firmware images extracted and unpacked (`extracted/`, `extracted_SBL/`) from the VBF files with
  manifests describing each block's load address.
- Vector table, calibration loader, and lack of calibration CRC protection reverse engineered and
  documented.
- AHB and AEB/FCW calibration regions located and characterized (see above); not yet modified.
- LKA lane-angle output scaling and its physical limit (±5.9°) derived from constant-pool analysis.
- **A patch set has been built and round-trip verified** (`patches/`, see
  [`patches/00_FLASH_GUIDE.md`](patches/00_FLASH_GUIDE.md)) — **built and verified, but not yet
  flashed to a vehicle**:

  | File | Type | Effect | Risk |
  |---|---|---|---|
  | `F1FT-14F398-AG_LKA50.VBF` | CAL | LKA activation threshold 60 → **50** km/h | low |
  | `F1FT-14F398-AG_LKA40.VBF` | CAL | threshold 60 → **40** km/h | medium |
  | `F1FT-14F398-AG_LKA30.VBF` | CAL | threshold 60 → **30** km/h | medium-high |
  | `F1FT-14F398-AG_LKA20.VBF` | CAL | threshold 60 → **20** km/h | high |
  | `F1FT-14F397-AG_LKAgain20.VBF` | **EXE** | gain-schedule axis floor 50 → **20** (`0xE11F4`) | **high, experimental** |

  The calibration patches are expected to load because the runtime loader validates only magic +
  struct + relation with **no payload CRC**, and the patches preserve the magic/struct while
  recomputing the VBF block CRC16 and file CRC32. Runtime acceptance is proven; **flash-time
  acceptance is untested** — the main bootloader (`0x0`–`0x10000`, absent from the VBFs) could in
  principle check the header's `A.D.C._CRCst` field during download.

  Lowering LKA to 20 km/h is really two separate things: the *activation threshold* (cal patch) makes
  LKA available, but the steering-nudge **gain schedule is only tuned up to 50 km/h**, so between
  20–50 the controller clamps to the 50 km/h gain (conservative, weaker feel). The EXE patch extends
  the gain axis, but it could **not** be confirmed by cross-reference that this table serves LKA
  exclusively — it may also feed another vision function's gain schedule.

## Plans / next steps

- Confirm the AHB on/off speed assignment and the lux threshold mapping via CAN/UDS correlation on
  the vehicle (which of the two calibration blocks maps to "headlights on" vs "headlights off").
- Identify the specific AEB/FCW enable bit in As-Built configuration (via FORScan) to separate
  "threshold is tunable" from "feature is actually enabled" on this vehicle.
- **Resolve the calibration record-selection byte** (see
  [`docs/CALIBRATION_RECORD_SELECTION.md`](docs/CALIBRATION_RECORD_SELECTION.md)) — either by reading
  it live over UDS if it is exposed as a DID, or by observing from a CAN log which speed threshold is
  actually in force. Until this is known, any patch that edits only *some* records of a parameter is
  unverified; the existing patches deliberately edit **all** occurrences to stay index-independent.
- **Flash and validate the LKA threshold patches**, in the documented order: `LKA30` (cal) → CAN-log
  test → if lower is needed, `LKA20` (cal) → CAN-log → and only if the gain feel is unacceptable and
  the risk is accepted, `LKAgain20` (EXE). Before flashing anything, read out and save the factory
  calibration and EXE over UDS so the original can be restored.
- During the CAN-log test, watch at what speed LKA reports "available" and when `LaRefAng_No_Req`
  torque requests actually appear — the **PSCM's own speed gate may turn out to be the real limit**,
  independent of the IPMA threshold (see the PSCM module's analysis).
- The encrypted `BE` firmware variant cannot be statically modified; only the plaintext `AG` line is
  a viable target for calibration edits.

## Safety note

These patches change when an ADAS system will intervene in steering and braking, potentially in a
speed range the factory controller was not tuned for. Test only in a safe, closed environment with
live CAN monitoring. Road use has type-approval and legal implications.
