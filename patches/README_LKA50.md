# DEMO PATCH — IPMA LKA speed threshold 60 → 50 km/h

File: `F1FT-14F398-AG_LKA50.VBF` (IPMA calibration, ecu 0x706) · Made: 2026-09-13
Tool: `tools/calpatch_ipma.py` · Base: factory `F1FT-14F398-AG.VBF`.

## What it does
- Rewrites the LKA activation threshold in all 11 of the calibration's variant records,
  60.0 → 50.0 km/h (float `42 70 00 00` → `42 48 00 00`). Each variant has exactly one 60.0
  (the same parameter), so there is no side effect on other functions.
- The magic (0xAA5AA555), start/end address, and structure are unchanged.
- Recomputed checksums: block CRC16-CCITT (C572→4198) + file CRC32 (0x40369994).
  `vbf.py info` sees both as valid (round-trip OK).

## Why it will work at runtime (proven)
The IPMA runtime calibration loader (`0x15D94`, M32R disasm) only accepts based on magic + struct +
relocation — there is no payload CRC (see `10_m32r_cal_verify.md`). The SBL
(F1FT-14F399-AD) contains no CRC routine either. So the module will load and use the edited
calibration.

## Open risk — flashing
The `A.D.C._CRCst` field (in the header) is a non-standard value that neither the runtime app nor
the SBL checks. It is theoretically possible that the main bootloader (0x0–0x10000, not in the
VBFs) checks it on download. Therefore:
1. Before flashing, make a backup of the factory calibration (read it out via UDS).
2. Try flashing; if the module rejects it on download, then the bootloader also checks
   `A.D.C._CRCst` → reverse-engineering the main bootloader is then needed (a separate step).
3. After a successful flash, verify: LKA should be available from ~50 km/h.

## Important notes
- Modifying an ADAS threshold: the system may intervene in a speed range the controller was not
  necessarily tuned for (between 40–50 km/h the lane-detection/steering-nudge behavior may differ).
  Proceed only at your own risk, in a closed/safe test environment.
- Road use may have type-approval/legal implications.
- This is a demonstration of the methodology; live validation (CAN monitoring) is recommended
  before real use.
