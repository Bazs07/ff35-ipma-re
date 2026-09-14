# IPMA — Forward-facing camera (0x706, HS-CAN)

Arch: **Renesas M32R (M32192), big-endian** [PROVEN — custom `m32r_dis.py`, validated] ·
AG (F1FT-14F397-AG, 0.94 MB) **readable**; BE (1.54 MB) **encrypted** (entropy 7.99) ·
Calibration: F1FT-14F398-AG (DATA @0x902000).

## 1. Role
LDW/LKA (lane), AEB/FCW/FDA (forward collision), AHB (auto high-beam), (facelift: TSR). Output:
`Lane_Assist_Data*` (`LaRefAng` ±5.9° nudge, `Lka/Ldw` status), `IPMA_Data` (display+`FeatConfig`),
`CmbbBrkDecel`/`Fcw*` (AEB/FCW), `AhbcHiBeam_D_Rq`. Details: `02_lka_speed.md`, `08_aeb_tsr_ahb.md`.

## 2. Firmware-internal operation (reverse engineered)
- **Vector table** @0x10000 (bra24 + nop padding), trampolines (`seth/or3/jmp`).
- **Calibration loader @0x15D94**: alignment + RAM/flash bounds check (0xAA110) + **magic
  `header[0x0C]==0xAA5AA555`** + relocation. **NO payload CRC** (proven) → the calibration
  **can be edited at runtime** (float + magic/structure + VBF-CRC). Details: `10_m32r_cal_verify.md`.
- Speed thresholds: EXE axis @0xD11F4 **[50,55,60,65,70,80] km/h**; 60/65/180 km/h in the calibration.

## 3. What's worth modifying
- **LKA speed threshold** (60→40-50): calibration float rewrite (F1FT-14F398) + VBF-CRC. Open:
  active variant index + **SBL flash-time verification** (F1FT-14F399-AD needs further reverse engineering).
- AEB/FCW/AHB thresholds: in the same calibration.
- New SW (BE) is encrypted — only the AG line can be modified statically.

## Certainty
- [PROVEN] arch, cal-loader logic, no payload CRC. [STRONG] threshold values. [OPEN] SBL flash-time check.

## UPDATE — LKA lane-angle calculation constants (M32R, 2026-09-13)
The IPMA's internal lane math is **rad/mrad-based**; the `LaRefAng` output is **0.05 mrad/bit**:
- `0.05` (0x3D4CCCCD, ×12), `20.0` (=1/0.05, mrad→raw, ×12), `1000.0`/`0.001` (rad↔mrad, ×12),
  `57.2958`/`0.01745` (rad↔deg). Regions: code constant pool ~0x10450 + rodata ~0xE09F0–0xEB800.
- The 12-bit `LaRefAng` field is **centered at 2048 (0x800)** (signed, ±2048 = ±102.4 mrad ≈ **±5.9°**) —
  this is the upper bound of the torque-overlay reference angle (confirms the 03/07 LCA analysis: a nudge, not centering).
- **Modification handle:** raising the `20.0`/`0.05` scale or the ±2048 saturation would **in principle**
  give a larger angle reference — BUT the PSCM also clamps the incoming `LaRefAng` (03), and the
  authority increase is decided there. The IPMA-side scale increase alone does not enable LCA.
