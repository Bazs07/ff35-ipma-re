# 35 — IPMA calibration: auto high-beam (6.5) + AEB/FCW tuning (6.4) float map

> [!WARNING]
> **CORRECTION 2026-11-30 (proven via M32R disassembly & live `tools/m32r_emu` emulation — supersedes sections below):**
> 1. **There IS a two-stage runtime `JAMCRC`** on `F1FT-14F398-AG` (`0x000AD1B4`: 30× per-record `~CRC32` + `BootNfo +0x1C` `~CRC32`). Omitting these causes `U2101-00` / `DTC 0x0E08`. Use `tools/m32r_emu` (`patch-cal`, `verify-matrix`) or `tools/build_lca_cal.py` (never legacy scripts without 4-layer resealing).
> 2. **Block B (`Rec 14–16`, `0x03F8`, `0x907610/0x907a08/0x907e00`) is NOT AHB** — it drives `HS 0x298 b5` lane-assist signals (`0x3A018 → 0x3C0B0`). **The real AHB calibration is `Rec 27–29` (`0x00C8`: `0x9081B4`, `0x90827C`, `0x908344`)**, with **`Rec 27`** active on Focus Mk3.5 EU! The verified AHB patch is **`patches/F1FT-14F398-AG_AHB_35_25_2s.VBF`** (`V_ON=35`, `V_OFF=25 km/h`, P1 dark-confirm=`2.0 s`, `39/39 PASS`).
> 3. **The `60.0` float at `rec+0x600`** is `L_max` (lookahead distance in meters), not an LKA speed threshold. The active Focus Mk3.5 EU LKA/LCA record is **`Rec 5`** (`cal+0x2090`); the legacy `LKA20..50` VBFs have been removed.
> 4. See [`../docs/IPMA_CSF2F0_VERIFIKALT_ARCHITEKTURA.md`](../docs/IPMA_CSF2F0_VERIFIKALT_ARCHITEKTURA.md), [`../patches/README_AHB_35_25_2s.md`](../patches/README_AHB_35_25_2s.md), and [`../patches/00_FLASH_GUIDE.md`](../patches/00_FLASH_GUIDE.md) for the verified architecture and final VBF set.

**Date:** 2026-09-14 · **Cal:** `extracted/IPMA/F1FT-14F398-AG.block00.0x00902000.bin` (25613B, base **0x902000**,
M32R **big-endian**). The same calibration that the LKA patches (14_lka20.md) edited — **no payload CRC** →
editable per-offset (`tools/calpatch_offset.py`). Static analysis only.

## Method confirmation
BE-float scan over the calibration. **60.0 = 11× one/record, stride 0x624 (1572B)** — exactly the known **LKA
threshold** (11 variant records). This confirms the scan is correct and the record structure.

Float histogram (BE): 20(3×), 25(6×), 30(**17×**), 35(1×), 40(**11×**), 50(27×), 60(11× LKA), 65(9×), 70(12×).

## 6.5 Auto high-beam (AHB) — thresholds LOCALIZED *(updated 2026-11-29: see `docs/AHB_FINOMITAS_ELEMZES.md`)*

### Block A — 0x905f10–0x905f3c (**CORRECTION 2026-11-29: NOT AHB — 12th LKA record [B]**)
```
0x905f18: 30.0   <- LKA lower speed (12th record of the 0x624-stride LKA family, NOT AHB!)
0x905f20: 40.0   <- LKA upper speed (matches live 2026-11-29 Focus logs: LKA active ~32–40 km/h, standby <30 km/h)
0x905f1c: 0.5   0x905f24: 10   0x905f28: 3   0x905f34/38: 0.3   0x905f3c: 0.1
```
*(Because the existing `LKA20..50` patches only edit `60.0` records, they do not touch this 12th 30/40 km/h record.)*

### Block B — 0x907610 / 0x907a08 / 0x907e00 (3 identical copies, stride 0x3F8 — CONFIRMED AHB table [B])
Speeds and **ms timers** interleaved (the non-float words are ms constants):
```
R+0x04: 15    R+0x0c: 25    R+0x10: 30.5 (AHB turn-OFF speed [V])    R+0x14: 40.0 (AHB turn-ON speed [V])
R+0x00: 0x3e8=1000ms   R+0x18..0x1f: 4×u16 0x1770=6000ms (hold >40 km/h [V])   R+0x20: 0x258=600ms
R+0x24: 12    R+0x2c: 40    R+0x30: 0xbb8=3000ms   R+0x34: 0xfa=250ms
R+0x38: 10    R+0x40: 40    R+0x44: 0x1f4=500ms    R+0x48: 0.1   R+0x4c: 0.3
```
Live 2026-11-29 CAN logs (`HS 0x298 b4[4:3]` → `BCM HS 0x290`) confirmed turn-OFF around 30.9 km/h (`1755`/`1822`), turn-ON +6.19 s after crossing 40 km/h (`1724`), and a fixed 3.98 s (4000 ms) oncoming-car re-activation timer that is **not** in this calibration block (EyeQ/EXE-internal). See `docs/AHB_FINOMITAS_ELEMZES.md`.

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
