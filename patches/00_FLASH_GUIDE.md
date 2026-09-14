# 00 — IPMA patch set: flashing guide and risks

**Module:** IPMA (forward-facing camera, ECU 0x706) · **Updated:** 2026-09-13 (overnight work)
**Tools:** `tools/calpatch_ipma.py` (blind float replace), `tools/calpatch_offset.py` (per-offset), `tools/vbf.py` (info/round-trip)

> ⚠️ **IMPORTANT, READ THIS:** modifying ADAS thresholds may allow intervention in a speed/situation
> range the factory controller was not tuned for. Proceed only at your own risk, in a closed/safe
> test environment, with live CAN monitoring. Road use has type-approval/legal implications.
> **Before flashing, ALWAYS read out and save the factory software/calibration via UDS** (for restoring it).

---

## 1. The patch set (all round-trip verified with `vbf.py`)

| File | Type | What it does | Risk | Status |
|------|-------|-----------|----------|---------|
| `F1FT-14F398-AG_LKA50.VBF` | CAL | LKA threshold 60→**50** km/h (all 11 variant records) | low | ✅ done, verified |
| `F1FT-14F398-AG_LKA40.VBF` | CAL | LKA threshold 60→**40** km/h | medium (gain at its edge) | ✅ done, verified |
| `F1FT-14F398-AG_LKA30.VBF` | CAL | LKA threshold 60→**30** km/h | medium-high | ✅ done, verified |
| `F1FT-14F398-AG_LKA20.VBF` | CAL | LKA threshold 60→**20** km/h | high (gain not tuned for 20) | ✅ done, verified |
| `F1FT-14F397-AG_LKAgain20.VBF` | **EXE** | gain-schedule axis floor 50→**20** (0xE11F4) | **high + role not confirmed** | ⚠️ done, EXPERIMENTAL |

**Flash only ONE cal patch** (not several at once — they write the same file). The chosen speed is the
threshold; start with the least aggressive.

---

## 2. Why the cal patch will load (proven)

The IPMA runtime calibration loader (`0x15D94`, M32R disasm — see `10_m32r_cal_verify.md`) accepts the
calibration based on **magic (0xAA5AA555) + struct + relation** — **there is NO payload CRC**. The SBL
(F1FT-14F399-AD) doesn't CRC it either. The `LKA*.VBF` files preserve the magic/struct, and the
VBF block CRC16 + file CRC32 are recomputed → the module loads and uses the edited threshold.

**One open risk:** the main bootloader (0x0–0x10000, not in the VBFs) *could in principle* check the
header's `A.D.C._CRCst` field on download. If it rejects the download → reverse-engineering the
bootloader is the next step. (Runtime acceptance is proven; flash-time acceptance is untested.)

---

## 3. The two layers of LKA@20 (detailed in `14_lka20.md`)

Bringing LKA down to 20 km/h is **two different things**:

1. **Activation threshold** (the `LKA20.VBF` cal patch): LKA becomes *available* from 20 km/h.
   **But** the steering-nudge gain schedule (EXE table) is only tuned up to 50 km/h → between 20–50
   the controller **clamps to the 50 gain** (conservative; works, but weaker/different feel).
2. **Gain-axis extension** (the `LKAgain20.VBF` EXE patch): moves the gain table's axis floor 50→20,
   so the controller has (approximate) tuning at 20 too.
   ⚠️ **EXPERIMENTAL:** (a) EXE reflash = higher risk, the bootloader may check EXE integrity;
   (b) **could not be confirmed by xref** that this table serves the LKA exclusively (it's reached via
   a base pointer, without a direct reference) — it may also feed another vision function's gain
   schedule. **So only try this AFTER the cal-only path has been proven, separately, carefully.**

**Recommended order:** `LKA30` (cal) → CAN-log test → if you need lower, `LKA20` (cal) → CAN-log →
only if the gain feel is bad and you accept the risk: `LKAgain20` (EXE).

---

## 4. Live verification before/after flashing (CAN log, UDS)

- **Before flashing (mandatory):** use UDS to read out and save the factory `F1FT-14F398-AG` cal and the
  `F1FT-14F397-AG` EXE (for restoring).
- **After flashing:** CAN log (HS-CAN) while driving — watch at what speed LKA switches to
  "available" and when `LaRefAng_No_Req` torque requests appear. This gives the *real* active
  threshold, and shows whether the **PSCM/EPS accepts** the nudge at low speed (the PSCM's own
  speed gate may be the actual limit — see `16_lca_impl.md`).

---

## 5. New tool: `calpatch_offset.py` (per-offset, safe)

The old `calpatch_ipma.py` does a **blind float replace** (rewrites every occurrence). This is safe
for the LKA threshold (the 60.0 is isolated), **but DANGEROUS for AEB/AHB parameters**, because one
value (e.g. 3.0, 40.0) can belong to several parameters. In that case, `calpatch_offset.py` writes at a
**specific cal address**:

```bash
F:/Sync3/eszkozok/python/python.exe tools/calpatch_offset.py <in.vbf> <out.vbf> <cal_addr_hex> <new_float> [old_float_check]
```

Identifying the exact address requires CAN-log / UDS correlation (see `17_aeb_ahb_tsr.md`).
