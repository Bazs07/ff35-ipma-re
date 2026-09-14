# 35 — IPMA calibration: auto high-beam (6.5) + AEB/FCW tuning (6.4) float map

**Date:** 2026-09-14 · **Cal:** `extracted/IPMA/F1FT-14F398-AG.block00.0x00902000.bin` (25613B, base **0x902000**,
M32R **big-endian**). The same calibration that the LKA patches (14_lka20.md) edited — **no payload CRC** →
editable per-offset (`tools/calpatch_offset.py`). Static analysis only.

## Method confirmation
BE-float scan over the calibration. **60.0 = 11× one/record, stride 0x624 (1572B)** — exactly the known **LKA
threshold** (11 variant records). This confirms the scan is correct and the record structure.

Float histogram (BE): 20(3×), 25(6×), 30(**17×**), 35(1×), 40(**11×**), 50(27×), 60(11× LKA), 65(9×), 70(12×).

## 6.5 Auto high-beam (AHB) — thresholds LOCALIZED
Two coherent parameter blocks contain an **AHB-like speed pair + timer**:

### Block A — 0x905f10–0x905f3c (hysteresis pair)
```
0x905f18: 30.0   <- lower speed (AHB-off candidate)
0x905f20: 40.0   <- upper speed (AHB-on candidate)
0x905f1c: 0.5   0x905f24: 10   0x905f28: 3   0x905f34/38: 0.3   0x905f3c: 0.1  (lux/rate coefficients)
```

### Block B — 0x907a08–0x907a60 (structured AHB table — STRONGEST candidate)
Speeds and **ms timers** interleaved (the non-float words are ms constants):
```
0x907a0c: 15    0x907a14: 25    0x907a18: 30.5    0x907a1c: 40
0x907a08: 0x3e8=1000ms   0x907a20/24: 0x1770=6000ms   0x907a28: 0x258=600ms
0x907a2c: 12    0x907a34: 40    0x907a38: 0xbb8=3000ms   0x907a3c: 0xfa=250ms
0x907a40: 10    0x907a48: 40    0x907a4c: 0x1f4=500ms    0x907a50: 0.1   0x907a54: 0.3
```
The 40 km/h activation speed repeats 3× with dwell timers (600/3000/500 ms) + lux coefficients (0.1/0.3) ->
this is the pattern of an **on/off speed + dwell + lux-threshold AHB table**. `[STRONG on the table-like nature]`

**Tuning (6.5):** the on/off speeds (40/30) and the dwell timers at the offsets above can be rewritten with
`calpatch_offset.py`. **The exact "on vs off" assignment + the lux-threshold picture** requires a cal-xref
(which M32R function reads it) or CAN/UDS correlation to finalize with certainty (open item) — but the
**block location and the patch path are ready**.

## 6.4 AEB/FCW tuning — threshold clusters
Clusters per 19/ipma_calmap in the calibration (BE float):
- **TTC/FCW:** values around 2.6/2.8/3.0/3.2/3.4 s + short-TTC/prefill 0.25/0.3/0.4/0.48/0.55.
- **Following-speed thresholds:** 25/30/40/50/60/65/70 (the histogram above) — per record (0x624 stride).
- **AHB/AEB separation:** the 0x907xxx table is the AHB candidate (ms timers + lux); the main record region
  (0x902000–0x906xxx, 0x624 stride, LKA 60.0 + FCW thresholds) is the AEB/FCW/LKA per-variant calibration.

**Tuning (6.4):** FCW following distance and AEB sensitivity = rewriting the TTC thresholds (2.6–3.4) +
speed gates. The **enable** (AEB/FCW on/off) = As-Built `FeatConfigIpmaActl` (not calibration — open item,
FORScan). Exact per-offset AEB threshold identification can be closed out with CAN-log correlation
(open item), but the clusters + patch path are ready.

## Status
- **6.5 AHB:** on/off speed (40/30) + dwell-timer table **localized** (0x907a08 block B, 0x905f18 block A),
  patchable; finalizing the on/off assignment needs cal-xref/CAN (open item). Upgraded from a "TODO: cal-offset".
- **6.4 AEB/FCW:** threshold clusters localized; per-offset identification + enable flag open.
- **Safety:** AEB/emergency-brake logic is not weakened; only sensitivity/high-beam-threshold tuning is documented.
