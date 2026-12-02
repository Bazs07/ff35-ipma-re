# IPMA M32R — Driver Alert System (DAS) Deep Reverse Engineering & ADAS Feature Audit (`F1FT-14F397-AG` / `-BE`)

**Workstream:** `W1-M32R-DAS-FCW` (research sub-agent, read-only on all other files)
**Target:** Ford Focus Mk3.5 IPMA, Continental `CSF2F0`, Renesas M32192 (big-endian, with the M32R-FPU `0xD…` opcode group)
**Primary inputs:** `tools/dsp_work/WS5/host.lst` (base `0x00010000`), `firmware/stock/extracted/F1FT-14F397-AG.block00.0x00010000.bin`, `F1FT-14F398-AG.block00.0x00902000.bin`, `docs/re/cal_100pct_field_map.md`, `docs/re/cal_schema.json`, `docs/re/m32r_uds_did_dtc_can.md`, `docs/re/dsp_callgraph_summary.md`, `firmware/stock/extracted/AG_strings.txt`

**Tags.** `[VERIFIED]` = read directly from disassembly/bytes in this session (address cited). `[HYPOTHESIS]` = semantic naming or inference that the code does not prove by itself. Everything below was re-derived from `host.lst` with a throw-away lifter; no existing repo file was modified.

**FPU opcode decode used throughout** `[VERIFIED against emulator/m32r_emu/src/fpu.rs and cross-checked on the u8/u16 unpack sites 0x39CDC.. and the lane-class compares 0x3AAA0..]`: word `0xD s1 0 s2 | op dst op_lo` → `fadd/fsub/fmul/fdiv/fcmp(e)/itof/utof/ftoi`. `fcmp rd,a,b` stores `-1/0/+1`; the compiler tests it with `bltz/bgez/bgtz/blez/beqz/bnez`. The `.lst` prints these words as `.word 0xD…`.

---

## 0. Executive summary (what is now closed)

1. `[VERIFIED]` A complete **DAS pipeline exists in this build** and is wired from calibration (Rec 14..16, Rec 17..25) → state machine → RTE → HS-CAN `0x298` byte 5. It is *not* an LKA/LCA output: the four `0x298 b5` signals (`78..81`) are the DAS outputs (§6).
2. `[VERIFIED]` The model is a Simulink/Stateflow-style generated step function `0x0003C0B0` (23 888 B, frame `0x4C8`, 16 stack args) executed from OSEK task body `0x000A8340/0x000A84E4 → 0x0003AE20`. **The estimator body runs once per 5 calls (phase counter `T.290`, ring index `U.009`), the alert-bar/warning stage once per 5 calls as well; all internal rate constants (`÷0.1`, `×0.1`, `0.02`) are consistent with a 100 ms estimator step on a 20 ms call period** (§3). `[HYPOTHESIS]`: the 20 ms call period itself (not read from the OSEK alarm table; supported by the odometer `trunc(v·2000/1000)` = cm per 20 ms in `0x3B184` and the `0.02` constant at `0x3C270`).
3. `[VERIFIED]` Exact outputs of `0x3C0B0` (pointers pushed by `0x3AC7C`): `oA=0x8098E8 ← S.282` (alert **bar level 0..5**), `oB=0x8098E9 ← vB4` (DAS **status 0..3**), `oC=0x8098EA ← (S.299∧in_D0)` (**DAS-enabled bit**), `oD=0x8098EB ← S.281` (**warning stage 0/1/2**), plus a 36-byte float diagnostic block at `0x8098EC` (§5, P17). `0x3AD44` republishes them through `0xADB20` into `0x82C6A4..A7`; the `0x298` builder `0x000250D0` reads them back with `0xADAF8` and packs: sig 81 = `oD`, sig 78 = `oA` (default **5** when invalid), sig 79 = `oB`, sig 80 = `oC` (§6).
4. `[VERIFIED]` **Rec 14, 15, 16 are byte-identical (0 differing bytes of 0x3F8)**, so the `DE00/DE02[13]` variant row only changes the *speed-gate* record (Rec 17..25). Of the 183 non-pad DAS fields (179 `DAS_CORE` + 4 `DAS_SPEED_GATES`), **all 183 have at least one literal `ld24` consumer in code** (scan of the entire `host.lst`, §7); none is a dead calibration byte.
5. `[VERIFIED]` The alert-bar quantiser, the leaky "excess deviation" integrator, the 42-step window, both speed-gate hysteresis pairs, the 120 s / 300 s warning-hold timers, the NVM-backed trip statistics (NVM block `0xC4`, DID `0xFD1B`) and all `0x298` fallbacks are decoded to instruction level (§5, §6). **Not closed** (explicitly flagged `[HYPOTHESIS]`/"open" in §9): the 52-sample path-history estimator (`0x3EA04..0x40900`) and the inner classification FSM `0x3B78C` (which produces trigger level `S.3FE`) are decoded structurally, not to a closed-form equation.
6. `[VERIFIED]` ADAS audit (§8): **present** = LKS/LDW/LKA/LCA, TSR (SR), AHB/HLA, DAS, camera blockage/auto-cal, lane-clothoid tracker; **absent** = FCW, AEB, pre-collision, ACC/radar, pedestrian, active-city-stop, curve-speed, BLIS/CTA. The legacy claim "AEB/FCW TTC 2.6–3.4 s" in `docs/archive/35_ipma_ahb_aeb_cal.md` is **falsified**: those numbers are the *lane-width axis (m)* of the LDW/LKA lookup tables.

---

## 1. Code map (all `[VERIFIED]` from `host.lst`)

| Address | Size | Role |
|---|---:|---|
| `0x000AD1B4` → `0x000AD4F8` / `0x000AD5F0` | — | Cal loader; calls `0x39CC8` (DAS core) and `0x3A81C` (speed gates) |
| `0x00039CC8..0x0003A81C` | 2 900 | **DAS cal unpacker.** Global ptr `0x82C210`, valid byte `0x82C234`; copies/converts Rec 14..16 (`0x3F8` B) into `0x8041B0..0x80467F` (`utof` for u8/u16, plain `ld/st` for f32). Last store: `[0x8041B0] ← cal+0x3F4 = 3.5 f` (`0x3A808..0x3A810`) |
| `0x0003A81C..0x0003A854` | 56 | **Speed-gate unpacker.** Ptr `0x82C214`, valid `0x82C235`; straight word copies `+0→0x804658`, `+4→0x80465C`, `+8→0x80464C`, `+0xC→0x804650` (stores `@(0x49C/0x4A0/0x490/0x494, 0x8041BC)` at `0x3A834..0x3A84C`) |
| `0x0003A854` | 244 | State/IO reset (called when enable latch is 0): clears `0x8098C4` block, `U/V` blocks, seeds `[0x8098D4]=[0x8041B0]`, then `0x41E00` (state init, not decoded) |
| `0x0003A948` | 820 | **Input preparation** (§4) |
| `0x0003AC7C` | 200 | Pushes 16 args, `bl 0x3C0B0`, then `[0x8041B4]++` (saturating) |
| `0x0003C0B0..0x00041E00` | 23 888 | **DAS step function** (`LANE_blockB_b` in `m32r_symbols.tsv`) |
| `0x0003B184` | 580 | Trip statistics + NVM block `0xC4` writer/reader (§6.4) |
| `0x0003AD44` | 220 | Output publisher (`0x3ADEC → 0xADB20`; `0x3AE10 → 0xADD24` stats) |
| `0x0003AE20` | 620 | Enable latch `[0x8041B8]`, dispatch, and 9 capture-block registrations via `0x83088` (`0x8098C4` 36 B, `0x8098E8` 40 B, `0x8041B8`, `0x8041BC` 0x4C4 B, `0x808FF8` 0x468 B, `0x809460` 0x464 B, `0x809910` 12 B, `0x80991C` 32 B, `0x8041B4` 4 B) |
| `0x0003B08C` | 120 | Statistics reset (zero + NVM write block `0xC4` via `0x8A1DC`), caller `0x35E48` |
| `0x0003B104` | 128 | Writes `[0x8098D1]` and `[0x8098E5]` (readiness flags, §4), caller `0x14230` |
| `0x0003B40C` | 152 | `timer_tick(cond, limit, &flag, &cnt)` — retriggerable off-delay: `cnt = cond ? 0 : min(cnt+1, limit)` (init `-1.0` ⇒ expired), `flag = (limit > cnt)` |
| `0x0003B550` | 176 | Speed-weighted persistence accumulator (§5, P5) |
| `0x0003B610` | 72 | ε-guard: `out = (in>ε) ∨ (in<-ε)` kept, else `±ε`-clamped (`ε = 9.53674316e-07 = 2^-20`) |
| `0x0003B3E8` | 28 | 1st-order LPF: `y = α·x + (1-α)·y_prev` (`fmul/fsub/fadd`) |
| `0x0003BB78 / 0x0003B78C` | 144 / 896 | Top-level DAS FSM + nested classification FSM (§5.7) |
| `0x0008FB48 / 0x0008FD48 / 0x0008FAE8` | — | `interp1(x, xs, ys, n_minus_1)` — binary search + linear interpolation, **clamped at both ends** (frac 0 below `xs[0]`, 1 above `xs[n-1]`) |
| `0x000D3160 / D31A0 / D28D0 / D2BC4 / 902C4` | — | libm: `fabsf`, `floorf`, `ftoi`, `sin/cos-class`, `roundf` |

RAM structure map used below (`S`, `T`, `U`, `V` are the `r6/r7/r5` arguments of `0x3C0B0`): `S=0x00808FF8` (current-step state/outputs, 0x468 B), `T=0x00809460` (previous-step state, 0x464 B), `U=0x00809910` (12 B: `U.004` call counter, `U.009` ring index 0..4), `V=0x0080991C` (32 B stats), input block `0x008098C4` (36 B), output block `0x008098E8` (40 B), cal copy `0x008041B0..0x0080467F`.

---

## 2. Calibration records selected on the Focus Mk3.5 EU (`DE00 = 06 01 01 02 01 12`)

`[VERIFIED]` (variant row 15 for `DE02[13]=0`): DAS core = **Rec 15** (byte-identical to Rec 14/16, JAMCRC `0x55904165`), speed gates = **Rec 22** (`15.56 / 16.95 / 68.0 / 70.0` m/s, re-read from the binary at cal+`0x6144`). `DE02[13]=1/3` select Rec 23 (identical values); no variant changes any DAS-core byte.

| Gate (Rec 22) | RAM | m/s | km/h | Code |
|---|---|---:|---:|---|
| `v_min_off` (+0x00) | `0x804658` | 15.56 | 56.0 | `0x3C544` (speed<gate flag `v84`), `0x3D994` (timer input), `0x3E2B0`, `0x3E314` |
| `v_min_on` (+0x04) | `0x80465C` | 16.95 | 61.0 | `0x3E2F8`, `0x3E610`, **`0x3B564`** (inside `0x3B550`) |
| `v_max_on` (+0x08) | `0x80464C` | 68.0 | 244.8 | `0x3E25C/0x3E274`, `0x3E5E4` |
| `v_max_off` (+0x0C) | `0x804650` | 70.0 | 252.0 | `0x3E1FC/0x3E248`, `0x3E5B8` |

---

## 3. Scheduling, phases and persistent state `[VERIFIED]`

```
OSEK task 0x000A8340 (event bits)    bit3 → 0x3AE20(r4=0)   (stop/disable: only 0x3A854 init)
                                    bit0 → 0xA84E4 … 0xA8524: 0x3AE20(r4=1)   (cyclic)
0x3AE20:  [0x8041B8] := latch(r4)         (set on r4==1 when 0, cleared on r4==0)
          [0x8041B8]==0 → 0x3A854 ; ==1 → 0x3A948 → 0x3AC7C(→0x3C0B0) → 0x3B184 → 0x3AD44
```
* **Phase counter.** `0x3C114: if (u8(T.290) != 5) goto 0x418AC`; `0x418B8: T.290 += 1`; the main body ends with `0x418A0: T.290 = 1`. Entry values `0,1,2,3,4,5` ⇒ main body executes on calls 6, 11, 16 … (**every 5th call**). First-pass init (`T.295 & 0x10`) fills the two 42-float windows `S.114[i] = cp_0x386·cp_0x388·ROM[0xDA8EC+4i]` (`=100·0.0·1.0 = 0`) and `S.1BC[i] = cp_0x386·cp_0x3D0·1.0 = 300` (ROM `0xDA8EC` = 42×`1.0`, verified), `S.264 = cp_0x386·42 = 4200`, `S.268=1, S.26C=5, S.270=10, S.274=52, S.278=60.0` (`0x41908..0x4197C`).
* **Output stage.** `0x41984: if (u8(U.009) != 0) goto 0x41D64`. `U.009` is advanced by `0x3B3C8` (`+1`, wraps at 5) at the end of each call, so the bar/warning FSM and `oA..oD` are refreshed **only on calls 1, 6, 11 …** (aligned with the main body). Between refreshes `0x8098E8..EB` hold their last bytes; the 36-byte float block `oE` is rewritten every call.
* **Time base `[HYPOTHESIS]`.** Estimator constants: `/0.100000001` (`0x3DCCCCCD`) at `0x3CDFC, 0x3CE14, 0x3D0AC, 0x3D294, 0x3D460, 0x3FBD8 …`; `×0.1` at `0x3CFD4`; call-delta time `0.02·ΔU.004` at `0x3C28C`. ⇒ 100 ms estimator step, 20 ms call period.

---

## 4. Inputs of `0x3C0B0` (built by `0x3A948`) `[VERIFIED]`

| Stack arg | Name used here | Source | Code |
|---|---|---|---|
| `a0` byte | `in_D2` | `[0x8098D2] ← [0x8098D1] = ([0x8064D8]==0)` — "application initialised" (`0x8064D8` is set to 1 at `0x13990`, tested at `0x12950`) `[HYPOTHESIS]` name | `0x3B10C..0x3B12C`, `0x3AC58` |
| `a1` float | `prevE4` | `utof([0x8098E4]) ← [0x8098E5] = (RTE 0x82CAC0 status ∈ {2,3,5,6,7}) ∧ valid(+0x10)==1` via `0xB04CC` | `0x3B130..0x3B174`, `0x3AC64` |
| `a2` float | `fC4` | `utof([0x8098C4])`, `[0x8098C4] = !(valid([0x82C69C])==1 ∧ [0x82C694]==0)` (CAN `0x360 b6[6]`, COM sig 15 via `0xADC1C`) | `0x3AA1C..0x3AA3C` |
| `a3` float | `fC5` | `utof([0x8098C5])`; `[0x82C798]` (CAN `0x260`, COM sig 13/14 via `0xAE72C`): `1→1`, `2→3`, other→0 | `0x3A9DC..0x3AA18` |
| `a4` float | **`v`** (m/s) | `valid([0x82C758])==1 ? [0x82C73C] : 0` (`0xAE5C8`; `[HYPOTHESIS]` vehicle speed: gates compare it with 15.56…70 m/s, odometer integrates it) | `0x3A988..0x3A9BC` |
| `a5` float | `in_CC` | `valid([0x82C6C8+0x104])==1 ? [0x82C6C8+0xFC] : 0` (written by `0xAEAC4` from `0xCE284` struct field `+0x1C`; `[HYPOTHESIS]` yaw-rate: it is divided by `v` and clamped to ±`cp_0x0A0` = 0.1 m⁻¹ at `0x3D2CC..0x3D34C`) | `0x3A998..0x3A9BC` |
| `a6` byte | `in_D0` | `[0x8098D0] = [0x82C698]` when `valid([0x82C6A0])==1` (CAN `0x0C8 b3[1]`, sig 12 via `0xADC80`; `[HYPOTHESIS]` driver DAS on/off switch bit) | `0x3AA40..0x3AA58`, `0x21EF8` |
| `a7` float | `lanew` | both marker classes ≠ 0 → `lane+0x2C`; else `[0x8041B0]` = **3.5 m** (`cal+0x3F4`) | `0x3AB98..0x3AC30` |
| `a8`/`a9` float | `clsB`/`clsA` | class of `lane+0x40` / `lane+0x3C`: `m<15→0`, `15≤m<60→1`, `60≤m<90→2`, `m≥90→3` | `0x3AA9C..0x3AB70` |
| `a10` float | `yest` | both markers: `lane+0x00`; only `+0x40` valid: `lane+0x00 + (3.5 − lane+0x2C)/2`; only `+0x3C` valid: `lane+0x00 − (3.5 − lane+0x2C)/2`; none/`lane+0x48≠1`/`lane valid≠1` → 0 | `0x3ABA4..0x3AC34` |
| `a11..a15` | `oA..oE` | output pointers `0x8098E8,E9,EA,EB,EC` | `0x3AC84..0x3ACA8` |

The lane record (`0xB195C`, validity word at `+0x8C`) is the one documented in `tools/dsp_work/WS5/A_followup.md`.

---

## 5. Algorithm (block `P0..P17` of `0x3C0B0`)

Notation: `S.xxx/T.xxx` = `0x808FF8+xxx` / `0x809460+xxx`; `cp_0xNNN` = Rec 14..16 offset `0xNNN` (RAM copy in §7). All expressions are transcribed from decompiled statements; addresses are the first instruction of the statement.

### P0 `0x3C0B0..0x3C348` — latch, edge distances, call delta `[VERIFIED]`
* `S.000 = −(yest + lanew/2)`, `S.004 = lanew/2 − yest` (`0x3C100`, `0x3C108`); copied to `S.0F4`, `S.0F8` (`0x3C148/0x3C154`). Signed distances to the two lane markers.
* `T.26C = U.004 − T.270; T.270 = U.004` (`0x3C198..0x3C1A0`) ⇒ calls since last execution.
* `T.274` (u16, cap 2100): `T.274 += ftoi(0.02·T.26C·prevE4)`, reset to 0 on sign-change of `prevE4` (`0x3C1E8..0x3C2DC`). `S.29B = (cp_0x3EC < T.274) ∧ prevE4≠0` (`0x3C244..0x3C27C`). **Arithmetic note `[VERIFIED]`:** the block sits *after* the phase test, so `T.26C = 5` in steady state ⇒ increment `ftoi(0.1·prevE4) = 0` for `prevE4∈{0,1}` ⇒ `T.274` stays 0 and `S.29B ≡ 0` (the "suspended" branch of the top FSM, §5.7, is effectively dead unless the task is starved ≥ 50 calls) `[HYPOTHESIS: generator truncation artefact]`.
* `S.0EC = fC5`, `S.280 = clamp(fC5,0,255)` (`0x3C2E0..0x3C344`).

### P1 `0x3C348..0x3C4E8` — switch gating and speed filter `[VERIFIED]`
* `S.298 = (fC4 ≠ 0)`; **`S.299 = (cp_0x3F0 < 0.5) ? 1 : u8(in_D0)`** (`0x3C36C`). With the stock `cp_0x3F0 = 0.0` the switch gate is forced to 1.
* Speed LPF `S.464 = α·v + (1−α)·T.460`, **α = cp_0x14C = 0.1** (`0x3C3C0`); `S.0E0 = (S.464 − T.254)·10` (rate per 0.1 s); `S.0E4 = v`, `S.0E8 = in_CC`.
* Marker-class bytes `S.0FC/S.100` saturated to 0..255; `vD8 = (class_A ≥ cp_0x033) ∨ (class_B ≥ cp_0x033)` (`0x3C4CC..0x3C4E4`, stock 1.0).

### P2 `0x3C4E8..0x3C860` — marker validity, lane-change/jump detector `[VERIFIED]`
* `v84 = (S.0E4 < v_min_off)` (`0x3C544..0x3C568`, Rec 22: 15.56 m/s).
* Jump detector: `ΔA = T.264 − S.0F4`, `ΔB = T.260 − S.0F8`; `v80 = (−ΔA > cp_0x034) ∨ (−ΔB > cp_0x034)`, `v78 = (ΔB > cp_0x034) ∨ (ΔA > cp_0x034)`; **cp_0x034 = 1.5 m** (`0x3C648..0x3C6B0`).
* Geometry mode `vC4 = 4.0 if v5C else 3.0 if v80 else 2.0 if v78 else 1.0` with `v5C = (T.25C < 0.5) ∨ (v88 ∧ ¬T.294)` (`0x3C598..0x3C5CC`, `0x3C6D4..0x3C708`); `switch((int)vC4)` re-bases the pair of positions (`vB8`/`v7C` = `r2`, `r11`, `r2+ΔA`, `r11−ΔA` or the old `S.0F8/S.0F4`) (`0x3C718..0x3C7A4`). Adjusted position deltas `vD4 = |vB8 − S.0F8|`, `vC0 = |v7C − S.0F4|` (`0x3C7C4/0x3C7E0`).
* Marker-presence `v8C/v6C` mask (`0x3C4F4..0x3C4FC`).

### P3 `0x3C860..0x3D1E4` — slow positional channel and lateral rate `[VERIFIED structure]`
* **Lane-width channels.** `vBC = S.0F8 − S.0F4 (= lanew)` (`0x3C7F0`). Slow estimate `S.0DC = T.24C = cp_0x044·vE4 + (1−cp_0x044)·T.24C` with `vE4 = vBC` (or `T.23C`) and **cp_0x044 = 0.01** (`0x3C858..0x3C894`); the alternative branch `S.0DC = cp_0x050 = 3.6 m` is taken only if `T.240 ≥ 0.5` (`T.240` is written 0 at `0x3E124`; only `0x41E00` init could set it) `[VERIFIED]`. Faster estimate `v90 = T.248 = cp_0x048·vBC + (1−cp_0x048)·T.248`, **cp_0x048 = 0.1** (`0x3C924`), and `vE4 = S.0DC − v90` (width change). `S.0DC` is later the x-axis of the lane-width LUTs (m) `[HYPOTHESIS name; unit evident from the LUT axes [0..7] m]`.
* Debouncers (all `timer_tick`, limit in 100 ms steps): `cp_0x04C = 150` (`0x3C970`), `cp_0x064 = 30` (`0x3D06C`), `cp_0x090 = 50` (`0x3D220`); thresholds `cp_0x038 = 0.2`, `cp_0x03C = 0.4`, `cp_0x040 = 0.05`, `cp_0x068 = 0.4`; saturating counter `T.258 = min(vA8 + F(c), cp_0x06C = 5.0)`, `S.295 = (T.258 ≥ cp_0x070 = 2.0)` (`0x3CBA8..0x3CC04`).
* Marker position smoothing `pos' = prev + (S.0Fx − prev)·g`, **g = cp_0x078 = 0.05** (mode 2) or **cp_0x07C = 0.2** (other modes) (`0x3CCEC..0x3CDA4`); lateral velocities `vC8 = (vA4 − T.228)/0.1`, `vB8 = (vA0 − T.22C)/0.1` (`0x3CDFC/0x3CE14`) and mean `(vC8+vB8)/2` (`0x3CF70`), LPF **cp_0x054 = 0.7** → `S.42C` (`0x3CFA8`).
* Lateral-velocity second derivative `T.210 = (1−cp_0x094)·T.210 + cp_0x094·((v80 − T.208)/0.1)`, cp_0x094 = 0.05, gated by `S.428` hold timer (cp_0x090) (`0x3D294`).

### P4 `0x3D1E4..0x3D8E0` — vehicle-dynamics channels `[VERIFIED]`
* `κ_ψ = clamp(in_CC / (v≠0 ? v : cp_0x08C=10), ±cp_0x0A0)`; `κ_a = clamp(T.210 / (v²≠0 ? v² : cp_0x08C), ±cp_0x0A4)`; `S.424 = LPF(cp_0x09C=0.1)(κ_a + κ_ψ)` (`0x3D2CC..0x3D460`); `vC4 = (S.424 − T.214)/0.1`.
* LPFs `T.220 ← cp_0x0AC (0.3)`, `T.21C ← cp_0x0A8 (0.03)`, `T.218 ← cp_0x004 (0.1)` on `vC4` unless hold timer `S.429` (cp_0x090) (`0x3D4DC, 0x3D528, 0x3D574`).
* Activity thresholds `−cp_0x028 (0.15)`, `−cp_0x02C (0.05)`, `−cp_0x024 (0.25)`; LPF **cp_0x020 = 0.07** → `S.458`; debounce limits `cp_0x030 = 10`, `cp_0x032 = 15`, `cp_0x031 = 80` (`0x3D5A0..0x3D8C4`) feeding `S.297`.

### P5 `0x3D8E0..0x3DC3C` — radius LUTs and persistence timers `[VERIFIED arithmetic]`
* `S.0C8 = S.424` (filtered curvature); `S.438 = ε-guard(S.0C8)`; **`v88 = |1/S.438|` = path radius R in metres** (`0x3D91C..0x3D924`).
* Metric `vE4 = min(v·|S.0C8/S.434|, cp_0x0B0 = 500)` (`0x3D948`).
* Three radius-axis LUT comparisons `vE4 ≥ y_k(R)`: LUT1 `x=[450,500,550,700,900,901,1000] m → y=[500,500,120,100,80,0,0]` (`0x3D980`), LUT3 `x=[50,100,150,200,300,301,400] → [500,500,40,30,20,0,0]` (`0x3DA6C`), LUT2 `x=[250,300,350,450,600,601,700] → [500,500,99,76,58,0,0]` (`0x3DAF0`) (all via `interp1`, ends clamped).
* Speed fed to the timers is `r12 = S.43C ? 0 : v`, `S.43C = timer_tick(v < v_min_off, cp_0x090, …)` (`0x3D9D8`).
* Three `0x3B550` instances (cond = LUT hit): timer1 limit `interp1(v,[0,25,30.5,40],[6000×4])`, (A,B)=(cp_0x106=1000, cp_0x108=15.0); timer2 limit `interp1(v,[0,40],[3000,3000])`, (A,B)=(cp_0x124=600, cp_0x128=12.0); timer3 limit `interp1(v,[0,40],[500,500])`, (A,B)=(cp_0x138=250, cp_0x13C=10.0). `0x3B550` semantics `[VERIFIED]`: `r1 = (flag==0 ∧ v<v_min_on)`; reset `acc=0` if `r1 ∨ ¬cond`; else if (latched ∨ `v ≥ B`) `acc += 0.1·v` (metres per 100 ms) and `acc ≤ y0` (`speed_timerN_y[0]`); output flag = `acc ≥ limit` (or latched while cond∧¬r1 and 4th arg `< A`). **Note:** the schema labels these tables "ms", but the accumulator integrates `0.1·v` ⇒ metres of travel `[HYPOTHESIS: unit is metres, not ms]`.
* Class priority select: `vC8 = 3` (timer-A flag `S.454`) `/ 2` (`S.444`) `/ 1` (`S.44C`) `/ 0` → `S.27F = ftoi(vC8)` (`0x3DB78..0x3DBE0`); `switch(S.27F+1)` → hold length `vC4 = cp_0x1E6 (5) / cp_0x1E7 (10) / cp_0x1E8 (15) / cp_0x1E9 (20)` (`0x3DBEC..0x3DC38`); `T.224 = min(1+T.224, 1+vC4)` unless a marker-presence flag clears it; `S.294 = (T.224' > vC4)` (`0x3DC58..0x3DCC8`).

### P6 `0x3DC3C..0x3E1C0` — slow lane-position change detectors `[VERIFIED structure]`
`S.0CC = vA8`; `vC0 = S.0F8 − T.200` vs ±**cp_0x018 = 0.25 m** (`0x3DCFC`), `vC0' = S.0F4 − T.204`; `timer_tick` limits **cp_0x01C = 10** (`0x3DD84`) and **cp_0x01D = 40** (`0x3DDEC, 0x3DE2C, 0x3DEDC, 0x3DF1C`); outputs `S.41C..S.420 → S.293`.

### P7 `0x3E1C0..0x3E248` — commit `T ← S` (e.g. `T.1F4=S.424`, `T.208=v80`, `T.228=vA4`, `T.22C=vA0`, `T.1F8=S.0D0`) `[VERIFIED]`.

### P8 `0x3E248..0x3E5E0` — **speed gates and warm-up counter** (Rec 17..25) `[VERIFIED]`
* Too-fast hysteresis: `too_fast (vB0) = (v > v_max_off) ? 1 : (v ≤ v_max_on) ? 0 : T.283` (`0x3E248..0x3E298`, 70.0/68.0 m/s); `v5C = ¬too_fast`, `v64 = ¬S.29B` (`0x3E288..0x3E2B8`).
* Low-speed hysteresis: `v84 = (v > v_min_on) ? 1 : (v ≤ v_min_off) ? 0 : T.284` (`0x3E310..0x3E344`, 16.95/15.56 m/s). Auxiliary condition `c = (v > v_min_off) ∧ (S.294 ∨ S.295)` (`0x3E2C8..0x3E2F8`) is the input of `S.418 = f_3B660(c, S.278 = 60.0, …)` (`0x3E39C`).
* Disturbance latch / warm-up counter `T.1F0` (`vC4`): `v ≥ v_min_off`: `cnt = clamp(T.1F0 + (S.418 ? cp_0x1EA (+3) : cp_0x1EB (−2)), 0, cp_0x1F0 (500))`; `v < v_min_off`: `cnt = cp_0x1EC + cp_0x1EB = 398` (`0x3E3B4..0x3E454`); `v78 = (cnt > cp_0x1EC (400)) ? 1 : (cnt ≤ cp_0x1EE (350)) ? 0 : T.285` (`0x3E458..0x3E490`). Because re-entry starts at 398, one step with `S.418=1` sets `v78=1`; it clears ≈26 steps (≈2.6 s) after `S.418` drops `[VERIFIED arithmetic]`.
* `S.28D = (S.298 ∧ v < cp_0x1D8 (2.8 m/s))` (`0x3E59C..0x3E5C0`) — **stop/low-speed reset condition**.
* **Activation level** `S.27E = (v5C ∧ v84) + (S.29A ∧ v64 ∧ v88 ∧ v5C ∧ v84 ∧ ¬v78)` ∈ {0,1,2} (`0x3E4A4..0x3E4F8`), with `S.29A = in_D2` (`0x3C1A8`) and `v88 = (F(S.27F) ≥ cp_0x1DC (0))`. I.e. level 1 = speed inside the hysteresis window, level 2 = additionally ready, not degraded and no recent curve/lane-change disturbance.

### P9 `0x3E5E0..0x3EA04` — second gate set and driver-activity qualifiers `[VERIFIED structure]`
Second copies of the two hysteresis pairs (`0x3E5B8..0x3E668`) → `S.28E = ¬too_fast ∧ above_min`; thresholds `|S.0E0|` vs **cp_0x1C8 = 3.0** (limit **cp_0x1CC = 100**) and vs **cp_0x1C0 = 1.5** (limit **cp_0x1C4 = 20**) via `timer_tick` (`0x3E6D0, 0x3E71C`); `cp_0x1E1 = 50` (`0x3E804`), `cp_0x1DE = 600` (`0x3E8C8`), `cp_0x1DD = 50` (`0x3E908`), `cp_0x1E0 = 10` (`0x3E92C`); `S.28F = S.28E ∧ … ∧ ¬S.3FC` (`0x3E82C..0x3E884`), `S.290 = S.410 ∨ S.297 ∨ S.40C`; then `0x3BB78` is called (§5.7) and `S.291 = (F(S.3FD) ≥ cp_0x3DD (4)) ∧ S.283` (`0x3E9CC..0x3EA04`).

### P10 `0x3EA04..0x3F198` — heading/curvature kinematics `[VERIFIED structure, closed form open]`
Uses `in_CC·0.1`, `|in_CC| > 2^-20` guards, fixed-point rounding `roundf(x/0.0009765625)·0.0009765625` (1/1024), 2π wrap (`0x40C90FDB`), 4 low-pass stages `f_3C038` with **cp_0x160 = 0.1**, **cp_0x1A8 = 0.2**, **cp_0x1AC = 0.025**; product `((κ_ref − LPF)·v·cp_0x15C)` with **cp_0x15C = 1.0** (`0x3F060`).

### P11 `0x3F198..0x3F9E0` — activity/zero-crossing detectors `[VERIFIED structure]`
`timer_tick`/`0x3C060` limits: **cp_0x1BA = 80** (`0x3F1D4`), **cp_0x1A4 = 50, cp_0x1A5 = 30, cp_0x1B9 = 10, cp_0x1B8 = 50, cp_0x1BC = 10** (`0x3F224..0x3F3F8`), thresholds **cp_0x164 = 0.2, cp_0x1B4 = 0.1, cp_0x1B0 = 0.06**; LPF **cp_0x19C = 0.025** of `S.0E4·S.0E8·cp_0x15C` (`0x3F4B4/0x3F4D4`); deviation tests `x−S.2B8 ≥ cp_0x194 (1.0)` limit **cp_0x198 = 25**, `x ≥ cp_0x188 (0.5)`/`≥ cp_0x18C (1.2)` limit **cp_0x190 = 25**, **cp_0x199 = 100** (`0x3F51C..0x3F704`); 5-point **lane-width** LUT `interp1(S.0DC,[1,2,3.5,5,6] m→[15,15,30,45,45])` (`0x3F7A8`, schema name `das_lut4_*`), `cp_0x185 = 70` (`0x3F88C`), `cp_0x168 = 100` (`0x3F8C4`).

### P12 `0x3F9E0..0x4090C` — path-history model and deviation metric `S.0C0` `[VERIFIED structure; equation open]`
* 52-element state vectors (`T.1B4`, `T.0E4`, `memcpy` with element counts `0xC`, `0x34`; loops `r4<52`), phase interpolation (`floorf`, `trig`), 2π wrap, `f2i_a/b` rounding.
* Weighting curves (all `interp1`): `|S.0CC|→` curvature-rate weight `x=[0,5e-5,1.5e-4,2.5e-4,4e-4,8e-4,1e-3] → [1,1,0.9,0.85,0.81,0.72,0.72]` (`0x3FE50`); `S.27F →` narrow-lane `x=[0,1,2,3,4]→[0.7,0.7,0.85,1,1]` (`0x3FEAC`); `vBC →` 4-pt `x=[0,0.2,1,3]→[0,0,1,1]` (`0x3FEC0`); `v80 →` **speed gain** `x=[0,16.7,19.4,22.2,25,27.8,31.3,36.1,41.7,70] → [1,1,.906,.82,.745,.69,.63,.56,.485,.278]` (`0x3FEDC`); `|S.0C8| →` curvature weight `x=[0,.00025,.00075,.00125,.00175,.0025,.004,.01,.015] → [1,1,.94,.89,.85,.78,.72,.65,.65]` (`0x3FF08`); `|S.0DC| →` lane-width weight `x=[0,4,5,6,7]→[1,1,.8,.6,.6]` (`0x3FF44`); symmetric curvature dead-band LUT `x=[−5.5e-4,−5e-5,5e-5,5.5e-4]→0` (`0x3F9E0`, `f_8FC14`).
* Combined weight and gate: `t140 = roundf( (vE0·t139·t133·vBC·cp_0x1F4)/0.1 )` with **cp_0x1F4 = 2.7**, `(t140·0.1 < cp_0x340=0.5)` (`0x3FF78..0x3FF98`); slow baseline of `T.1EC` with **cp_0x31C = 0.02**, threshold **cp_0x2C8 = 0.02** (`0x3FDEC..0x3FE70`).
* Final line `0x407A4`: **`S.0C0 = | (vC8 / S.3F8 − (vD8 + v40·v8C) − v2E0) · F(r8) |`** — the per-step lateral deviation magnitude (components are the 52-sample trajectory terms; their individual definitions are open). `S.28B = (F(r8) ≠ 0)`.
* After it: `memcpy` of the rolled vectors back to `T`, `T.0D0..D8`, `T.27D..27F`, `T.0DC`, `T.0E0`.

### P13 `0x4090C..0x41318` — baseline, leaky integrator and 42-step window `[VERIFIED statements]`
* Baseline counter `T.00C = min(1+T.00C, cp_0x36C=1800)` (180 s); `vE4 = T.010 + S.0C0`; **`S.00C = ((cp_0x374·vE4) + (cp_0x36C − n)·cp_0x370)/cp_0x36C`** floored at **cp_0x37C = 0.6** (`cp_0x374 = 2.5`, `cp_0x370 = 0.5`; `cp_0x378 = 0.6` compare) (`0x40974..0x40A90`) — the driver's own "normal deviation" level.
* Enable `vA0`: `S.0E4 > cp_0x380 (15.8 m/s) ∧ S.3FF`; hold-off on `S.400/S.401/S.285` (`0x40AAC..0x40B1C`).
* Deviation clamp `vBC = clamp(S.0C0, 0, cp_0x38C = 10.0)`; excess `vC8 = max(vBC − cp_0x3BC (0.45), 0)`; **leaky integrator `v50 = clamp(T.014 + cp_0x3C0·vC8 − cp_0x3C4, 0, cp_0x3C8)`** with **cp_0x3C0 = 2.5, cp_0x3C4 = 0.035, cp_0x3C8 = 22.0**; forced to 0 when `S.400` (`0x40B70..0x40C24`).
* Forgetting factor `vB8 = clamp((1/S.014prev)·(S.014prev − cp_0x394), 0, 1)` with **cp_0x394 = 0.004** (`0x40CCC`, `T.0C4=S.014prev`, guard `cp_0x388 = 0.0`, `<0.001 → 1`).
* **42-element window**: `W'[i] = T.1C[i]·vB8`, shift-insert of new sample `vC4 = (¬S.400∧¬S.285) ? T.018 : cp_0x388` at index 0 when `T.27C ≥ 0.5`; reset to `S.114` (zeros) on `S.400`, to `S.1BC` (300s) on `S.285`; `S.018[0..41] = window` (`0x40D40..0x40F40`; window length `42`, `cp_0x384/cp_0x386 = 600/100 = 6 → 42` limit at `0x40E80`).
* New sample `v54 = (vB0 ? cp_0x388 : cp_0x390·max(vBC − S.00C, 0)) (+vC4 when ¬T.27C)`, scaled by `vB8` when applicable (`0x40FBC..0x41068`), **cp_0x390 = 1120** — excess over baseline, ×1120.
* **`S.010 = max( X , v50 )`** with `X = (ΣW + (v54 − W[v98−1]·f/cp_0x386)) / cp_0x384` (`0x410A4..0x410F0`: `fdiv r1,r9,r5` with `r5=cp_0x384`, then `fcmpe r1,v50; bltz → v50`), `f = vC0 = v64 ? 1.0 : 1+T.0CC` (`0x40F94..0x40FB4`; `v64` is derived from the reset flags `S.400/S.285`, polarity not independently confirmed); `S.014 = (ΣW₀₋₄₀ + (v54 − W[41]·f/cp_0x386)) / S.264` (`0x41198`, `S.264 = 4200`) — window indices/`f` provenance are structurally verified, the exact `f` definition is open. Commit `T.014=v50, T.018=v54, T.0C4=S.014, T.27C=(vC0≥cp_0x386)` (`0x411A4..0x41204`). `vB0 = (S.014 > cp_0x3CC = 10.0)` (`0x41208..0x41230`); `v5C = vB0 ∧ ¬T.278` (new event outside the 900 s window, `0x41248..0x41258`); 300-s counter `T.004' = S.28D ? cp_0x1E2 (3000) : T.27A ? 0 : min(1+T.004, cp_0x1E2)` (`0x41260..0x412D0`); **`S.008 = (cp_0x001 ≥ 0.5) ? 1.0 : (cp_0x1E2 > T.004')`** (`0x412D4..0x41318` — with the stock `cp_0x001 = 1` it is the constant 1.0); extra marker/score qualifier (`cp_0x002 < 0.5` branch): `S.014 > cp_0x3D4 = 5.0`, `S.0F8 ≥ cp_0x3D8 = 0.7`, `−cp_0x3D8 < S.0F4`, class ≥ `cp_0x3DC = 1` (`0x41348..0x413E0`); `cp_0x000 = 0` forces `S.288 = S.289 = 0` (`0x414B4/0x414E4`).

### P14 `0x41318..0x41818` — alert-bar decay and quantiser `[VERIFIED]`
* `T.008 = min(1+T.008, cp_0x1E4 = 9000)` (900 s) unless `S.28D` (→9000) or `T.27B` (→0); `S.287 = (cp_0x1E4 > T.008')` (`0x4140`..`0x41484`).
* **Step counter** `T.000`: `S.400≠0 ⇒ T.000 = (cp_0x3B8/0.1)·F(bar5) = (10/0.1)·5 = 500`; else `T.000 = min(1+T.000, 100·k)` with **rate class `k = S.288 ? cp_0x3B0 (0.5) : S.289 ? cp_0x3AC (2.0) : 1 + [S.010<cp_0x398 (50)] + [S.010<cp_0x39C (30)] + [S.010<cp_0x3A0 (15)] + [S.010<cp_0x3A4 (2.0)]`** (`0x41584..0x41694`; stock `cp_0x3B8/0.1 = 100`).
* `vB4 = clamp(floor(cp_0x3B4 + (0.1/cp_0x3B8)·T.000), 0, 255)` (`0x416FC`, cp_0x3B4 = 0.001) = whole 10-s units (0..5).
* Floor class `fk = 3.0 if S.287 else 2.0 if S.008 ≥ 0.5 else 1.0` (`0x4169C..0x416D4`) → **`S.27C = clamp(vB4, floor, bar5)`** with `floor = bar1=1 (fk=3) / bar2=2 (fk=2) / bar3=3 (fk=1)` (`0x41764..0x41818`; RAM `0x80467E/0x80467F/0x80467D`, cap `0x80467C = 5`). **Stock consequence:** `S.008 ≡ 1.0` (cp_0x001 = 1) ⇒ `fk ∈ {3, 2}` ⇒ the effective floor is **1 bar inside the 900 s window `S.287`, otherwise 2 bars** (floor 3 is unreachable with the stock calibration). `T.000 = vC8`, `S.283 = (S.28B≠0)`, `S.284 = (S.28A≠0)`, `S.285 = S.288∨S.289`, `S.286 = (S.28C≠0)` (`0x41828..0x41898`).

### P15 `0x41984..0x41AB0` — status byte and bar output `[VERIFIED]`
`vB0 = S.299 ∧ in_D0`; `vB4 = (vB0==0) ? 0 : (int)(prevE4 + 1 + (prevE4≠0 ? 0 : S.27E))` ⇒ **0 = off/not ready, 1 = inactive (S.27E=0), 2 = standby (S.27E=1 or `prevE4=1`), 3 = active (S.27E=2)** (`0x419D0..0x41A28`).
Bar: `vB4==3 ∨ S.28D==1 → S.282 = S.27C`; `vB4∈{1,2} → S.282 = T.292` (held); `vB4==0 → S.282 = bar5 = 5`; `T.292 = S.282` (`0x41A30..0x41AAC`).

### P16 `0x41AB0..0x41D2C` — warning-stage FSM `[VERIFIED]`
State in `T.295[7:6]`; first pass sets bit `0x20` then RESET. **RESET (`0x41D08`): `T.295 = (T.295&0x3F)|0x40` (state 1), `S.281 = 0`.**
* **State 1 (idle):** `S.3FE==2 ∧ vB4==3 ∧ in_D2==1` → `T.291 = min(S.27C+1, 5)`, state 3, `S.281 = 2`, `T.268 = 0`; `S.3FE==1 ∧ vB4==3 ∧ in_D2==1` → `T.291 = min(S.27C+1, 5)`, state 2, `S.281 = 1`, `T.268 = 0` (`0x41AF4..0x41C7C`).
* **State 2 (stage 1 active) / State 3 (stage 2 active):** `lim = min(T.291, cp_0x3DE = 3)`; the warning is held while `S.27C < lim` **or** `T.268 < warn_hold` (`cp_0x3E0 = 120.0 s` for stage 1, `cp_0x3E4 = 300.0 s` for stage 2); RESET when `in_D2==0` ∨ `S.28D==1` (stop: `v<2.8 m/s ∧ S.298`) ∨ `vB4==0` (switch off/not ready) ∨ timer expired; in state 2 an `S.3FE==2 ∧ vB4==3` event escalates to state 3 (`T.295|=0xC0`, `S.281=2`, `T.268=0`); otherwise `T.268 += cp_0x3E8 (0.1 s)` per step (`0x41BCC..0x41D04`).

### P17 `0x41D2C..0x41E00` — write-back `[VERIFIED]`
`*oA = S.282; *oB = vB4; *oC = vB0; *oD = S.281` (`0x41D38..0x41D5C`, only on refresh calls), then every call the float block `oE[0..8] = {F(S.27E), F(S.3FD), S.0C0, S.00C, S.0C8, S.0CC, F(S.27F), F(S.294), S.0D0}` (`0x41D74..0x41DC4`), `U.004 += 1`, `0x3B3C8(U)`.

### 5.7 Top-level FSM `0x3BB78` and classification `0x3B78C` `[VERIFIED structure / HYPOTHESIS semantics]`
Args `(S.29B, S.27D=T.276, S.299, S.28D | S.28F, S.290, S.283, S.284, S.294, S.288, S.287, cp_0x003, &S+0x3FD, &T+0x3D8)`; state in `T.3D8[4:3]`; output struct `&S+0x3FD` = `{S.3FD level, S.3FE trigger 0/1/2, S.3FF, S.400, S.401, S.402, S.403}`. Reset path (`0x3BCEC`): `S.3FD=0, S.3FE=0, S.400=1, S.401=0, S.402=1, S.403=0, S.3FF=1`. `S.299==0` → reset (bar forced full, integrator/window cleared via `S.400`); `S.299==1 ∧ S.29B==1` → suspended (`S.3FD=1`); `S.299==1 ∧ S.29B==0` → running; `0x3B78C` (sub-FSM on `T.3D8>>5 ∈ {1..4}`) sets `S.3FE = 1` (`or 0x60`) or `2` (`or 0x80`) from the booleans `S.28F, S.290, S.283, S.284, S.294`. **Open:** the exact boolean equations of `S.3FE` (§9).

### 5.8 Condensed end-to-end equations (what the verified statements above add up to)

```
phase: every 5th call (≈100 ms)  [main body, T.290==5]  — oA..oD refreshed on the same call (U.009==0)

geometry     dA = −(y + w/2)           dB = w/2 − y            (w = lanew, y = yest; Sec. 4)
jump         v80 = (−(dA_prev−dA) > 1.5) ∨ (−(dB_prev−dB) > 1.5) …   (cp_0x034)        P2
curvature    κ  = LPF[0.1]( clamp(ψ̇/v , ±0.1) + clamp( LPF(Δ²lateral)/v² , ±0.1 ) )   R = |1/κ|    P4/P5
class        S.27F = 3 / 2 / 1 / 0  ← three persistence accumulators fed by LUT1/2/3(R)            P5
deviation    S.0C0 = | path-model residual |  (52-sample path history; weights: speed gain,
                        curvature, curvature-rate, lane width, narrow lane, dead-band)               P12  [equation open]
baseline     n = min(n+1, 1800) ; b = max( 0.6 , (2.5·Σdev + (1800−n)·0.5) / 1800 )                  P13
excess       s = 1120 · max( clamp(S.0C0,0,10) − b , 0 )
integrator   I = clamp( I + 2.5·max(clamp(S.0C0,0,10) − 0.45, 0) − 0.035 , 0 , 22 )                   P13
window       W[0..41]: W[i] ← W[i]·max(0,min(1, 1 − 0.004/S.014_prev)),  shift-insert s              P13
score        S.010 = max( (ΣW + …)/600 , I )          S.014 = (ΣW + …)/4200                         P13
rate class   k = S.288 ? 0.5 : S.289 ? 2.0 : 1 + [S.010<50] + [S.010<30] + [S.010<15] + [S.010<2]    P14
bar counter  T.000 ← S.400 ? 500 : min(T.000 + 1 , 100·k)                                            P14
bar level    S.27C = clamp( floor(0.001 + T.000/100) , fl , 5 )
             fl = 1 if (<900 s since last event, S.287) else 2 if S.008≥0.5 [stock: always] else 3     P14
activation   S.27E = [speed in hysteresis window] + [… ∧ ready ∧ no disturbance ∧ ¬S.29B]          P8
status       oB = off(0) | 1+S.27E (or 2 if camera-degraded)                                         P15
warning      stage 1/2 ← FSM(S.3FE, oB==3, in_D2) ;  hold ≥120 s / ≥300 s and S.27C ≥ min(T.291,3);
             RESET on stop (v<2.8 m/s), oB==0, in_D2==0                                              P16
```
Reading: **lower score `S.010` ⇒ more bars** (5 = fully alert). The bar can fall immediately (the cap `100·k` clips `T.000`) but recovers only at 1 bar per 10 s (`T.000 += 1` per 100 ms step), and never below `fl` (1/2/3) depending on how recently a reset event occurred.

---

## 6. Output → HS-CAN `0x298` byte 5 (signals 78..81) `[VERIFIED]`

### 6.1 Data path
```
0x3C0B0 → oA 0x8098E8 | oB 0x8098E9 | oC 0x8098EA | oD 0x8098EB
0x3AD44: bytes[0..3] = {oD, oA, oB, oC}, per-byte flag = ([0x8041B4] call counter ≥ 6) ? 1 : 2   (0x3AD5C cmpui #6 / bc)
0xADB20 (0x3ADEC): if flag==1 store → [0x82C6A4]=oD, [0x82C6A5]=oA, [0x82C6A6]=oB, [0x82C6A7]=oC;
                   flags → 0x82C6AC (oD), 0x82C6B0 (oA), 0x82C6B4 (oB), 0x82C6B8 (oC)
0x251E0: 0xADAF8 copies 28 B of 0x82C6A4 to the stack of builder 0x000250D0, then 0x2A120(sig, &data)
```
So the first 6 calls after reset publish `flag=2` (not updated); thereafter the four bytes follow the DAS outputs.

### 6.2 `0x298` signal table (bit positions from `m32r_uds_did_dtc_can.md` §6.2; sources from code)
| Sig | Byte[bit] / len | Valid path (flag==1) | Invalid/other path | Meaning `[VERIFIED mapping / HYPOTHESIS name]` |
|---:|---|---|---|---|
| **81** | `b5[6]`, 2 b | `sp+0x20` = `oD` = `S.281` (`0x2533C..0x25344`) | `0` | **warning stage 0/1/2** (FSM states 1→2→3, §5 P16); IPC coffee-cup trigger `[HYPOTHESIS]` |
| **78** | `b5[3]`, 3 b | `oA` = `S.282` (`0x25310`) | **`5`** (`0x2530C: ldi8 r0,#5`) | **alertness bar level 0..5** (5 = full alert; also the value sent when the system is off, `vB4==0`) |
| **79** | `b5[1]`, 2 b | `oB` = `vB4` unless `[0x82C6A8]==4` (then 0) (`0x2528C..0x252E0`) | if DE01[0][6:5]==0 → 0; elif `valid([0x82C6A0])==1` → `([0x82C698]==1)?1:0`; else stale `oB` | **DAS status 0 off / 1 inactive / 2 standby / 3 active** |
| **80** | `b5[0]`, 1 b | `oC` = `S.299∧in_D0` unless `[0x82C6A8]==4` (then 0) (`0x251E8..0x25268`) | if DE01[0][6:5]==0 → 0; elif flag(`[0x82C6A0]`)==2 → signal **not refreshed** (keeps last COM value); else `[0x82C698]==1` (echo of CAN `0x0C8 b3[1]`) (`0x25210..0x25268`) | **DAS enabled (driver switch) bit** |

`[0x82C6A8]` is the RTE word written by `0xADD5C` (caller `0x12E88`); when it equals 4 sigs 79/80 are forced to 0 (also gates sig 70/71, so it is a power/ignition-class status `[HYPOTHESIS]`). The "DE01[0] bits[6:5]" test is `0xB4F80` reading the as-built DE01 mirror `0x82D8CC` (`ldub; slli #0x19; srli #0x1E`); it gates **both** the `0x298` fallback (`0x252B0`) **and** the NVM statistics (`0x3B1EC`) ⇒ it is the as-built DAS-fitted field `[HYPOTHESIS name]`.

### 6.3 Reset / clear conditions on the outputs (all code-verified)
| Condition | Effect | Where |
|---|---|---|
| `U.009==0` refresh only | outputs `oA..oD` change every 100 ms | `0x41984` |
| `S.299==0` (switch gate) | FSM reset → `S.400=1` → `T.000=500` ⇒ bar = 5, integrator/window cleared | `0x3BCEC`, `0x4154C..0x4157C` |
| `vB4==0` | status 0, `S.282=5`, warning RESET | `0x41A90..0x41AA0`, `0x41C38`, `0x41CE4` |
| standstill `S.28D` (`S.298 ∧ v<2.8 m/s = 10.1 km/h`) | RESET warning; bar follows `S.27C` | `0x3E59C`, `0x41C30`, `0x41CDC` |
| `in_D2==0` (`[0x8064D8]≠0`) | warning RESET (stays at RESET) | `0x41C20`, `0x41CCC` |
| speed outside gates (`≤15.56 → inactive`, `>70 → inactive`) | `S.27E` falls to 0/1 ⇒ `vB4` 1/2 ⇒ bar held at `T.292` and no new warning (`vB4==3` required) | §5 P8 |
| camera status ∈ {2,3,5,6,7} (`prevE4`) | `vB4` forced ≤2 | `0x419F0..0x41A18` |
| stage timers | stage 1 ≥ 120 s, stage 2 ≥ 300 s **and** `S.27C ≥ min(T.291,3)` | `0x41C18`, `0x41CC4` |

Door/ignition resets are **not** separate inputs of the DAS model: the only discrete vehicle-state bits are `0x82C694` (CAN `0x360 b6[6]`, feeds `fC4`/`S.298`) and `0x82C698` (CAN `0x0C8 b3[1]`, feeds `in_D0`) plus the power/ignition status word gating the `0x298` builder (`[0x82C6A8]==4`) `[HYPOTHESIS: these carry ignition/door-class information]`.

### 6.4 Trip statistics, NVM block `0xC4`, DID `0xFD1B` `[VERIFIED]`
`0x3B184` (called every cycle, after `0x3C0B0`), all `[VERIFIED]` unless tagged:
* Skips everything while the NVM image is not loaded (`[0x80992C]==0` → `0x8904C` read of block `0xC4`, 8 B, at `0x3B1A4`; loaded words go to `[0x809938]` (km base), `[0x809924]`, `[0x809926]`).
* Requires the as-built field `DE01[0][6:5] ≠ 0` (`0xB4F80`, `0x3B1EC..0x3B204`).
* Takes the 28-byte RTE snapshot of `0x82C6A4` (`0xADAF8`, `0x3B210`) and speed `0xAE5C8` (`0x3B21C`).
* **Distance accumulator** (`0x3B220..0x3B270`): if `flag(oB)==1 ∧ oB≠0` (DAS status ≠ off) `∧ valid(speed)==1`: `[0x809930] += ftoi(v·2000/1000)` (= `2·v`, **centimetres per 20 ms call `[HYPOTHESIS: period]`**) and `[0x809934] = [0x809930] / 100000` (u16, km). `[0x809920] = [0x809938] + [0x809934]` (total km, `0x3B274..0x3B288`).
* **Warning counters** (`0x3B28C..0x3B2F0`): with `last = [0x80991C]`: `oD==1 ∧ last≠1 ∧ cnt₁<0xFFFF → [0x809924]++` (entry into stage 1); `oD==2 ∧ last≠2 ∧ cnt₂<0xFFFF → [0x809926]++` (entry into stage 2, so 1→2 escalation counts as a stage-2 entry); `last := oD` when its flag==1 (`0x3B2F4..0x3B304`).
* **Persist** (`0x3B308..0x3B3BC`, `0x8A1DC`, block `0xC4`, 8 B `{u32 km_total, u16 cnt₁, u16 cnt₂}`): when `AF180` returns flag 1 ∧ value 3 and `[0x8041B4] ≥ [0x809928] + 30 000` calls (≈10 min at 20 ms `[HYPOTHESIS]`), **or** `[0x809934] ≥ [0x809936] + 20` km, **or** retry flag `[0x80992D]==1`; result stored to `[0x80992D]`. `AF180` value 3 is a power-state class `[HYPOTHESIS: key-off]`.
* `0x3AD44` then copies `{[0x809920] u32, [0x809924] u16, [0x809926] u16}` through `0xADD24` into `0x82C6C0` (8 B) — **this is DID `0xFD1B` "Lane Assist Controller Output (8 B)"** (`m32r_uds_did_dtc_can.md` DID table): i.e. the DAS statistics block: *km driven with the DAS switched on*, *number of stage-1 warnings*, *number of stage-2 warnings*. Reset by `0x3B08C` (zero + write block `0xC4`, caller `0x35E48`).

---

## 7. Calibration → DAS equation cross-reference (`Rec 14..16`, `0x3F8` B, and `Rec 17..25`, `0x10` B)

All offsets/stock values come from `docs/re/cal_schema.json` (re-checked against the binary for the fields quoted in §5). Consumer addresses were recomputed by scanning **all of `host.lst`** for `ld24 rX,#<RAM>` of every DAS RAM word; the "code context" column is the decompiled statement at the first site inside `0x3C0B0`.

### 7.1 Groups (what each calibration group does in the equations)

| Group (cal offsets) | Stock | Equation / role | Block |
|---|---|---|---|
| **Option bytes** `+0x000, +0x001, +0x002, +0x003, +0x3F0` | 0,1,0,0,0.0 | `+0x3F0`: `S.299 = (cp<0.5)?1:in_D0` (switch gate); `+0x000`: `S.288/S.289 := 0` when `<0.5`; `+0x002`: zeroes the marker-quality test when `≥0.5`; `+0x001 ≥ 0.5` forces `S.008 = 1.0` (`0x412E4`); `+0x003` is arg7 of FSM `0x3BB78` | P1, P13/14, 5.7 |
| **Lane default width** `+0x3F4` | 3.5 m | `[0x8041B0]`: width used when a marker is missing (`0x3AB98`, `0x3AC34`) and initial `[0x8098D4]` | inputs |
| **Marker geometry** `+0x033, +0x034, +0x074, +0x058, +0x078, +0x07C, +0x3D8, +0x3DC` | 1, 1.5, 0.016, 0.3, 0.05, 0.2, 0.7, 1 | marker-class floor, **1.5 m jump threshold**, `T.258−0.016` hysteresis, position-smoothing gains (0.05 / 0.2), 0.3/0.7 m & class-1 gating of `S.008` | P1–P3, P14 |
| **Speed/curvature filters** `+0x14C, +0x054, +0x094, +0x098, +0x09C, +0x0A0, +0x0A4, +0x0A8, +0x0AC, +0x004, +0x020, +0x31C, +0x160, +0x1A8, +0x1AC, +0x19C, +0x2C8, +0x15C` | 0.1,0.7,0.05,0.05,0.1,0.1,0.1,0.03,0.3,0.1,0.07,0.02,0.1,0.2,0.025,0.025,0.02,1.0 | first-order LPF coefficients α (`y = αx + (1−α)y`) and clamps (±0.1 m⁻¹ curvature) | P1, P3, P4, P10–P12 |
| **Activity thresholds** `+0x018, +0x024, +0x028, +0x02C, +0x03C, +0x038, +0x040, +0x068, +0x06C, +0x070, +0x080..+0x088, +0x164, +0x188..+0x199, +0x1B0..+0x1BC, +0x1C0..+0x1D4` | 0.25,0.25,0.15,0.05,… | thresholds on lateral deviation/velocity/lane-position change feeding the `timer_tick` debouncers | P2–P6, P9, P11 |
| **Debounce/hold lengths** `+0x01C, +0x01D, +0x030, +0x031, +0x032, +0x04C, +0x064, +0x090, +0x168, +0x185, +0x1A4, +0x1A5, +0x1B8, +0x1B9, +0x1BA, +0x1BC, +0x1C4, +0x1CC, +0x1DD, +0x1DE, +0x1E0, +0x1E1` | 10,40,10,80,15,150,30,50,100,70,50,30,50,10,80,10,20,100,50,600,10,50 | `timer_tick` limits in 100 ms steps (e.g. `+0x04C = 150` ⇒ 15 s, `+0x1DE = 600` ⇒ 60 s) | P3–P11 |
| **Curvature-radius LUTs** `+0x0B0, +0x0B2..+0x0FA` | 500; 3×7-pt | LUT1/2/3 thresholds over path radius R (m); `+0x0B0` caps the metric | P5 |
| **Persistence timers** `+0x106, +0x108, +0x10C..+0x118, +0x11C.., +0x124, +0x128, +0x12C.., +0x134.., +0x138, +0x13C, +0x140.., +0x148..` | 1000,15 / 600,12 / 250,10; limits 6000/3000/500 | three `0x3B550` accumulators (acc += 0.1·v while cond ∧ v ≥ B; flag when acc ≥ speed-LUT limit) | P5 |
| **Curve hold class** `+0x1E6..+0x1E9` | 5,10,15,20 | hold length per curve class `S.27F` | P5 |
| **Warm-up/disturbance counter** `+0x1EA, +0x1EB, +0x1EC, +0x1EE, +0x1F0, +0x1D8, +0x1DC` | +3, −2, 400, 350, 500, 2.8 m/s, 0 | `T.1F0` ramp and hysteresis; stop threshold 2.8 m/s | P8 |
| **Path-model weights** `+0x16C/+0x180, +0x1F8/+0x220, +0x248/+0x26C, +0x290/+0x2AC, +0x2CC/+0x2E0, +0x2F4/+0x308, +0x320/+0x330, +0x344/+0x354, +0x1F4, +0x340, +0x150, +0x154, +0x158` | LUTs; 2.7, 0.5, 0.3, 1, 1.1 | speed class, speed gain, curvature, curvature-rate, lane-width, narrow-lane weights; `×2.7` and `<0.5` gate | P11, P12 |
| **Baseline & integrator** `+0x36C, +0x370, +0x374, +0x378, +0x37C, +0x380, +0x384, +0x386, +0x388, +0x38C, +0x390, +0x394, +0x3BC, +0x3C0, +0x3C4, +0x3C8, +0x3CC, +0x3D0` | 1800, 0.5, 2.5, 0.6, 0.6, 15.8, 600, 100, 0.0, 10, 1120, 0.004, 0.45, 2.5, 0.035, 22, 10, 3.0 | baseline `b`, enable speed 15.8 m/s, window normalisers 600/100, clamp 10, ×1120, forgetting 0.004, dead-zone 0.45, integrator gain/decay/cap, alert threshold `S.014 ≥ 10`, init of window `S.1BC = 100·3.0` | P13 |
| **Bar quantiser** `+0x398, +0x39C, +0x3A0, +0x3A4, +0x3A8..+0x3AB, +0x3AC, +0x3B0, +0x3B4, +0x3B8, +0x1E2, +0x1E4, +0x3D4` | 50,30,15,2; 5/3/2/1; 2.0, 0.5, 0.001, 10.0; 3000, 9000 | score thresholds → rate class; bar cap 5 and floors 3/2/1 (`0x80467C/D/F/E`); class overrides 2.0/0.5; 10 s per bar; `T.004`/`T.008` windows (300 s / 900 s) | P14 |
| **Warning FSM** `+0x3DD, +0x3DE, +0x3E0, +0x3E4, +0x3E8` | 4, 3, 120 s, 300 s, 0.1 | `S.291 = (S.3FD ≥ 4)∧S.283`, hold limit `min(T.291,3)`, **hold 120 s / 300 s**, timer step 0.1 s | P9, P16 |
| **Speed gates** `Rec 17..25 +0x00..+0x0C` | Rec 22: 15.56/16.95/68/70 m/s | two hysteresis pairs (lower arm 16.95 / disarm 15.56, upper disarm 70 / re-arm 68) used twice (P8, P9) plus inside `0x3B550` and the speed-timer feed | P2, P5, P8, P9 |

Rec 14, 15, 16 are byte-identical (JAMCRC `0x55904165`): changing the EU variant row never changes a DAS-core byte; only Rec 17..25 differ (Rec 17 = 15.167/16.55 m/s, Rec 18/20 = 15.4/16.55 or 16.83, Rec 19 = 16.67/17.94, Rec 21..25 = 15.56/16.95; all 68.0/70.0 upper).

### 7.2 Every non-pad field (183)

`Block` = code block of the first site (`P0..P17`, §5); `ext:` = consumed outside `0x3C0B0` (e.g. `0x3A854`, `0x3A948` for `+0x3F4`, `0x3AE20` for the `0x8041BC` capture block). Types/stock values from `cal_schema.json` (Rec 15 / Rec 22). `p_0xNNN` = `das_param_0xNNN`.

| Cal off | Schema name | Type | Stock (Rec 15 / Rec 22) | RAM | First load site(s) | Block | Code context (first site, decompiled) |
|---|---|---|---|---|---|---|---|
| C0x000 | `p_0x000` | u8 | 0 | `0x8041E8` | 0x4149C, 0x414D4 | P14 | `0414B4: if (cp_0x000 < 0.5) goto L_0414C8;` |
| C0x001 | `p_0x001` | u8 | 1 | `0x8041E4` | 0x412D4 | P13 | `0412E4: if (cp_0x001 < 0.5) goto L_0412F0;` |
| C0x002 | `p_0x002` | u8 | 0 | `0x8041EC` | 0x41334 | P14 | `041348: if (cp_0x002 < 0.5) goto L_041358;` |
| C0x003 | `p_0x003` | u8 | 0 | `0x80467A` | 0x3E974 | P9 | `03E978: push(u8(cp_0x003));` |
| C0x004 | `p_0x004` | f32 | 0.1 | `0x80449C` | 0x3D550 | P4 | `03D574: vE4 = ((vC4 * cp_0x004) + (T.218 - (cp_0x004 * T.218)));` |
| C0x018 | `p_0x018` | f32 | 0.25 | `0x804414` | 0x3DCB8, 0x3DE98 | P6 | `03DCDC: vC8 = -(cp_0x018);` |
| C0x01C | `p_0x01C` | u8 | 10 | `0x804220` | 0x3DD5C | P6 | `03DD84: t40 = timer_tick(u8(S.296), cp_0x01C, &S+0x41C, &T+0x3F4);` |
| C0x01D | `p_0x01D` | u8 | 40 | `0x804224` | 0x3DDDC, 0x3DE10, 0x3DEC0 | P6 | `03DDEC: t41 = timer_tick(r8&0xFF, cp_0x01D, &S+0x420, &T+0x404);` |
| C0x020 | `p_0x020` | f32 | 0.07 | `0x804488` | 0x3D5C8 | P4 | `03D5E4: t16 = lpf(cp_0x020, S.0C4, &S+0x458, &T+0x43C);` |
| C0x024 | `p_0x024` | f32 | 0.25 | `0x804668` | 0x3D590 | P4 | `03D5C4: vC8 = -(cp_0x024);` |
| C0x028 | `p_0x028` | f32 | 0.15 | `0x8041D8` | 0x3D578, 0x3D884 | P4 | `03D5A0: vBC = -(cp_0x028);` |
| C0x02C | `p_0x02C` | f32 | 0.05 | `0x8041DC` | 0x3D598, 0x3D7B0 | P4 | `03D5AC: vAC = -(cp_0x02C);` |
| C0x030 | `p_0x030` | u8 | 10 | `0x804230` | 0x3D600, 0x3D810 | P4 | `03D614: vD8 = cp_0x030;` |
| C0x031 | `p_0x031` | u8 | 80 | `0x804240` | 0x3D740, 0x3D7E4 | P4 | `03D74C: t20 = f_3B4AC(r8, cp_0x031, (r9 != T.250)&0xFF, &S+0x45C);` |
| C0x032 | `p_0x032` | u8 | 15 | `0x80422C` | 0x3D76C, 0x3D864 | P4 | `03D788: vDC = &cp_0x032;` |
| C0x033 | `p_0x033` | u8 | 1 | `0x804428` | 0x3C4B4 | P1 | `03C4CC: if (F(u8(vB4)) >= cp_0x033) goto L_03C4E8;` |
| C0x034 | `p_0x034` | f32 | 1.5 | `0x80437C` | 0x3C638, 0x3C684 | P2 | `03C648: if (-(vE4) <= cp_0x034) goto L_03C668;` |
| C0x038 | `p_0x038` | f32 | 0.2 | `0x804368` | 0x3C97C, 0x3C9B0, 0x3CBC0 | P3 | `03C9CC: v5C = (!(cmp(vD4,cp_0x038) < 1) & 0xFF);` |
| C0x03C | `p_0x03C` | f32 | 0.4 | `0x804374` | 0x3C9DC | P3 | `03CA00: v64 = (!(cmp(t10,cp_0x03C) < 1) & 0xFF);` |
| C0x040 | `p_0x040` | f32 | 0.05 | `0x804370` | 0x3CAD0 | P3 | `03CAE0: if (vC4 < cp_0x040) goto L_03CAF0;` |
| C0x044 | `p_0x044` | f32 | 0.01 | `0x804494` | 0x3C864 | P3 |  |
| C0x048 | `p_0x048` | f32 | 0.1 | `0x804490` | 0x3C900 | P3 | `03C924: v90 = ((vBC * cp_0x048) + (T.248 - (cp_0x048 * T.248)));` |
| C0x04C | `p_0x04C` | u16 | 150 | `0x80424C` | 0x3C948 | P3 | `03C970: t9 = timer_tick(u8(T.28B), cp_0x04C, &S+0x430, &T+0x41C);` |
| C0x050 | `p_0x050` | f32 | 3.6 | `0x804378` | 0x3C85C, 0x3C8DC | P2,P3 |  |
| C0x054 | `p_0x054` | f32 | 0.7 | `0x80448C` | 0x3CF90 | P3 | `03CFA8: t11 = lpf(cp_0x054, r8, &S+0x42C, &T+0x418);` |
| C0x058 | `p_0x058` | f32 | 0.3 | `0x804364` | 0x3D194 | P3 | `03D1A8: if (S.0F8 < cp_0x058) goto L_03D1C8;` |
| C0x05C | `p_0x05C` | f32 | 1.0 | `0x804638` | 0x3D09C | P3 | `03D0AC: if (-(cp_0x05C) < ((vC8 + (vD4 * 2)) / 0.100000001)) goto L_03D0BC;` |
| C0x060 | `p_0x060` | f32 | 0.9 | `0x804604` | 0x3D0F8 | P3 | `03D108: v48 = (cp_0x060 * v7C);` |
| C0x064 | `p_0x064` | u8 | 30 | `0x804268` | 0x3D048 | P3 | `03D06C: vD8 = cp_0x064;` |
| C0x068 | `p_0x068` | f32 | 0.4 | `0x804424` | 0x3CB68 | P3 | `03CB78: if (vC8 < cp_0x068) goto L_03CB8C;` |
| C0x06C | `p_0x06C` | f32 | 5.0 | `0x8044BC` | 0x3CB8C | P3 | `03CBA8: if (cp_0x06C > (vA8 + F(r0))) goto L_03CBB4;` |
| C0x070 | `p_0x070` | f32 | 2.0 | `0x8044B8` | 0x3CBE4 | P3 | `03CC04: S.295:u8 = !(cmp(vE4,cp_0x070) < 0);` |
| C0x074 | `p_0x074` | f32 | 0.016 | `0x8044B4` | 0x3C4F0 | P2 | `03C520: if (0 < (T.258 - cp_0x074)) goto L_03C530;` |
| C0x078 | `p_0x078` | f32 | 0.05 | `0x80446C` | 0x3CCE4, 0x3CD68 | P3 | `03CCEC: vE4 = cp_0x078;` |
| C0x07C | `p_0x07C` | f32 | 0.2 | `0x804470` | 0x3CCF4, 0x3CD78 | P3 | `03CCFC: vE4 = cp_0x07C;` |
| C0x080 | `p_0x080` | f32 | 0.5 | `0x804420` | 0x3E0A0 | P6 | `03E0BC: vE0 = cp_0x080;` |
| C0x084 | `p_0x084` | f32 | 0.8 | `0x80441C` | 0x3E070 | P6 | `03E0BC: vE0 = cp_0x080;` |
| C0x088 | `p_0x088` | f32 | 1.0 | `0x804418` | 0x3E0D8 | P6 | `03E0EC: if (vE4 >= cp_0x088) goto L_03E0F4;` |
| C0x08C | `p_0x08C` | f32 | 10.0 | `0x804660` | 0x3D1C8, 0x3D2F0, 0x3D3C0 | P3,P4 | `03D210: vD8 = cp_0x090;` |
| C0x090 | `p_0x090` | u8 | 50 | `0x8042BC` | 0x3D1F8, 0x3D488, 0x3D9BC | P4,P5 | `03D210: vD8 = cp_0x090;` |
| C0x094 | `p_0x094` | f32 | 0.05 | `0x804474` | 0x3D258 | P4 | `03D294: vC8 = ((T.210 - (cp_0x094 * T.210)) + (((v80 - vC8) / 0.100000001) * cp_0x094));` |
| C0x098 | `p_0x098` | f32 | 0.05 | `0x804484` | 0x3D34C | P4 | `03D360: vD8 = (r10 * cp_0x098);` |
| C0x09C | `p_0x09C` | f32 | 0.1 | `0x804480` | 0x3D420 | P4 | `03D438: t14 = lpf(cp_0x09C, (r7 + vC0), &S+0x424, &T+0x408);` |
| C0x0A0 | `p_0x0A0` | f32 | 0.1 | `0x8041F8` | 0x3D2C0 | P4 | `03D2CC: vBC = -(cp_0x0A0);` |
| C0x0A4 | `p_0x0A4` | f32 | 0.1 | `0x8041F4` | 0x3D37C, 0x3D3D8 | P4 | `03D3A0: vA8 = -(cp_0x0A4);` |
| C0x0A8 | `p_0x0A8` | f32 | 0.03 | `0x80447C` | 0x3D504 | P4 | `03D528: v78 = ((vC4 * cp_0x0A8) + (T.21C - (cp_0x0A8 * T.21C)));` |
| C0x0AC | `p_0x0AC` | f32 | 0.3 | `0x804478` | 0x3D4B8 | P4 | `03D4DC: vA8 = ((vC4 * cp_0x0AC) + (T.220 - (cp_0x0AC * T.220)));` |
| C0x0B0 | `p_0x0B0` | u16 | 500 | `0x80435C` | 0x3D93C, 0x3D964 | P5 | `03D948: if (cp_0x0B0 > (S.0E4 * vD4)) goto L_03D958;` |
| C0x0B2 | `das_alert_lut1_x` | u16[7] | [450, 500, 550, 700, 900, 901, 1000] | `0x8043B4..0x8043CF` | 0x3D974 | P5 | `03D980: t29 = interp1(v88, 0x8043B4, 0x804308, 0x6);` |
| C0x0C0 | `das_alert_lut1_y` | u16[7] | [500, 500, 120, 100, 80, 0, 0] | `0x804308..0x804323` | 0x3D978 | P5 | `03D980: t29 = interp1(v88, 0x8043B4, 0x804308, 0x6);` |
| C0x0CE | `das_alert_lut2_x` | u16[7] | [250, 300, 350, 450, 600, 601, 700] | `0x8043F4..0x80440F` | 0x3DAE4, 0x85F40 | P5+ext | `03DAF0: t36 = interp1(v88, 0x8043F4, 0x804340, 0x6);` |
| C0x0DC | `das_alert_lut2_y` | u16[7] | [500, 500, 99, 76, 58, 0, 0] | `0x804340..0x80435B` | 0x3DAE8 | P5 | `03DAF0: t36 = interp1(v88, 0x8043F4, 0x804340, 0x6);` |
| C0x0EA | `das_alert_lut3_x` | u16[7] | [50, 100, 150, 200, 300, 301, 400] | `0x8043D4..0x8043EF` | 0x3DA60 | P5 | `03DA6C: t33 = interp1(v88, 0x8043D4, 0x804324, 0x6);` |
| C0x0F8 | `das_alert_lut3_y` | u16[7] | [500, 500, 40, 30, 20, 0, 0] | `0x804324..0x80433F` | 0x3DA64 | P5 | `03DA6C: t33 = interp1(v88, 0x8043D4, 0x804324, 0x6);` |
| C0x106 | `p_0x106` | u16 | 1000 | `0x8043D0` | 0x3DA3C | P5 | `03DA40: push(cp_0x106);` |
| C0x108 | `p_0x108` | f32 | 15.0 | `0x804640` | 0x3DA30 | P5 | `03DA38: push(cp_0x108);` |
| C0x10C | `das_speed_timer1_x_ms` | f32[4] | [0.0, 25.0, 30.5, 40.0] | `0x8042C8..0x8042D7` | 0x3D9FC | P5 | `03DA00: t31 = interp1(r12, 0x8042C8, 0x8042D8, 0x3);` |
| C0x11C | `das_speed_timer1_y_ms` | u16[4] | [6000, 6000, 6000, 6000] | `0x8042D8..0x8042E7` | 0x3D9F4 | P5 | `03DA28: push(speed_timer1_y_ms[0]);` |
| C0x124 | `p_0x124` | u16 | 600 | `0x804410` | 0x3DB4C | P5 | `03DB50: push(cp_0x124);` |
| C0x128 | `p_0x128` | f32 | 12.0 | `0x804648` | 0x3DB40 | P5 | `03DB44: push(cp_0x128);` |
| C0x12C | `das_speed_timer2_x_ms` | f32[2] | [0.0, 40.0] | `0x8042F8..0x8042FF` | 0x3DB14 | P5 | `03DB20: t37 = interp1(r12, 0x8042F8, 0x804300, 0x1);` |
| C0x134 | `das_speed_timer2_y_ms` | u16[2] | [3000, 3000] | `0x804300..0x804307` | 0x3DAF8 | P5 | `03DB3C: push(speed_timer2_y_ms[0]);` |
| C0x138 | `p_0x138` | u16 | 250 | `0x8043F0` | 0x3DAC4 | P5 | `03DAC8: push(cp_0x138);` |
| C0x13C | `p_0x13C` | f32 | 10.0 | `0x804644` | 0x3DAB8 | P5 | `03DAC0: push(cp_0x13C);` |
| C0x140 | `das_speed_timer3_x_ms` | f32[2] | [0.0, 40.0] | `0x8042E8..0x8042EF` | 0x3DA8C | P5 | `03DA94: t34 = interp1(r12, 0x8042E8, 0x8042F0, 0x1);` |
| C0x148 | `das_speed_timer3_y_ms` | u16[2] | [500, 500] | `0x8042F0..0x8042F7` | 0x3DA74 | P5 | `03DAB4: push(speed_timer3_y_ms[0]);` |
| C0x14C | `p_0x14C` | f32 | 0.1 | `0x804498` | 0x3C39C | P1 | `03C3C0: t3 = lpf(cp_0x14C, S.10C, &S+0x464, &T+0x460);` |
| C0x150 | `p_0x150` | f32 | 0.3 | `0x804618` | 0x40048, 0x403E4, 0x404FC | P12 | `040074: if (((vAC + ((r9 / 0.100000001) * 0.200000003)) - (cp_0x150 / 0.5)) < 1) goto L_040088;` |
| C0x154 | `p_0x154` | u8 | 1 | `0x80420C` | 0x3F958 | P11 | `03F970: t114 = f_3BD38((cp_0x154 + (1 + v70)), (r15 + 0x2E4), &S+0x3F4, r7);` |
| C0x158 | `p_0x158` | f32 | 1.1 | `0x8041E0` | 0x3F980, 0x3F994 | P11 | `03F990: if (t115 < cp_0x158) goto L_03F9B8;` |
| C0x15C | `p_0x15C` | f32 | 1.0 | `0x804608` | 0x3F048, 0x3F48C | P10,P11 | `03F060: vE4 = (((vD4 - S.2DC) * S.0E4) * cp_0x15C);` |
| C0x160 | `p_0x160` | f32 | 0.1 | `0x8044AC` | 0x3ECF4 | P10 | `03ED08: t72 = f_3C038(cp_0x160, S.0C4, &S+0x2A8, &T+0x2A0);` |
| C0x164 | `p_0x164` | f32 | 0.2 | `0x804664` | 0x3F22C, 0x3F890 | P11 | `03F248: v68 = (!(cmp(vB4,cp_0x164) < 1) & 0xFF);` |
| C0x168 | `p_0x168` | u8 | 100 | `0x80421C` | 0x3F8B0 | P11 | `03F8C4: t112 = timer_tick((!(cmp(vC4,cp_0x164) < 0) & 0xFF), cp_0x168, &S+0x2AC, &T+0x2A4);` |
| C0x16C | `das_lut4_x` | f32[5] | [1.0, 2.0, 3.5, 5.0, 6.0] | `0x804290..0x8042A3` | 0x3F798 | P11 | `03F7A8: t108 = interp1(S.0DC, 0x804290, 0x8042A4, 0x4);` |
| C0x180 | `das_lut4_y` | u8[5] | [15, 15, 30, 45, 45] | `0x8042A4..0x8042B7` | 0x3F79C | P11 | `03F7A8: t108 = interp1(S.0DC, 0x804290, 0x8042A4, 0x4);` |
| C0x185 | `p_0x185` | u8 | 70 | `0x804228` | 0x3F86C | P11 | `03F88C: t111 = timer_tick((!(cmp(r7,r10) < 0) & 0xFF), cp_0x185, &S+0x2AD, &T+0x2A8);` |
| C0x188 | `p_0x188` | f32 | 0.5 | `0x8041CC` | 0x3F454, 0x3F570 | P11 | `03F468: vC8 = -(cp_0x188);` |
| C0x18C | `p_0x18C` | f32 | 1.2 | `0x8041C8` | 0x3F46C, 0x3F610 | P11 | `03F478: vB8 = -(cp_0x18C);` |
| C0x190 | `p_0x190` | u8 | 25 | `0x80423C` | 0x3F59C, 0x3F5D8, 0x3F644 | P11 | `03F5B4: t102 = timer_tick((!(cmp(vB4,cp_0x188) < 0) & 0xFF), cp_0x190, &S+0x2BF, &T+0x2C0);` |
| C0x194 | `p_0x194` | f32 | 1.0 | `0x8041C4` | 0x3F460 | P11 | `03F468: vC8 = -(cp_0x188);` |
| C0x198 | `p_0x198` | u8 | 25 | `0x804238` | 0x3F4F8 | P11 | `03F50C: vD8 = &cp_0x198;` |
| C0x199 | `p_0x199` | u8 | 100 | `0x804248` | 0x3F6E4 | P11 | `03F704: t106 = timer_tick(u8(vDC), cp_0x199, &S+0x2C0, &T+0x2C4);` |
| C0x19C | `p_0x19C` | f32 | 0.025 | `0x8044A0` | 0x3F49C | P11 | `03F4D4: t99 = lpf(cp_0x19C, vB4, &S+0x2B8, &T+0x2B0);` |
| C0x1A0 | `p_0x1A0` | f32 | 0.05 | `0x80466C` | 0x3F1D8 | P11 | `03F224: t94 = f_3C060(CBIT&0xFF, 0, cp_0x1A4, &S+0x2C4);` |
| C0x1A4 | `p_0x1A4` | u8 | 50 | `0x8042B8` | 0x3F204 | P11 | `03F224: t94 = f_3C060(CBIT&0xFF, 0, cp_0x1A4, &S+0x2C4);` |
| C0x1A5 | `p_0x1A5` | u8 | 30 | `0x80428C` | 0x3F2A8, 0x3F30C | P11 | `03F2B8: t95 = f_3C060(r4, 0, cp_0x1A5, &S+0x2C8);` |
| C0x1A8 | `p_0x1A8` | f32 | 0.2 | `0x8044A4` | 0x3EFC0 | P10 | `03EFE4: vE0 = &cp_0x1A8;` |
| C0x1AC | `p_0x1AC` | f32 | 0.025 | `0x8044A8` | 0x3F020 | P10 | `03F040: t89 = f_3C038(cp_0x1AC, S.0E8, &S+0x2DC, &T+0x2E8);` |
| C0x1B0 | `p_0x1B0` | f32 | 0.06 | `0x8041C0` | 0x3F124 | P10 | `03F134: if (vC8 < cp_0x1B0) goto L_03F140;` |
| C0x1B4 | `p_0x1B4` | f32 | 0.1 | `0x8041BC` | 0x39CD0, 0x3A824, 0x3AF60 | P11+ext |  |
| C0x1B8 | `p_0x1B8` | u8 | 50 | `0x80425C` | 0x3F388 | P11 | `03F3AC: t97 = f_3C060(u8(vE0), 0, cp_0x1B8, &S+0x2D0);` |
| C0x1B9 | `p_0x1B9` | u8 | 10 | `0x804258` | 0x3F16C, 0x3F360 | P10,P11 | `03F180: if (T.0DC < cp_0x1B9) goto L_03F188;` |
| C0x1BA | `p_0x1BA` | u16 | 80 | `0x804234` | 0x3F1C0 | P11 | `03F1D4: t93 = timer_tick((r9 & 0xFF), cp_0x1BA, &S+0x2E0, &T+0x2EC);` |
| C0x1BC | `p_0x1BC` | u8 | 10 | `0x804218` | 0x3F3DC | P11 | `03F3F8: t98 = f_3C060(u8(v60), 0, cp_0x1BC, &S+0x2CC);` |
| C0x1C0 | `p_0x1C0` | f32 | 1.5 | `0x8041D0` | 0x3E6E4 | P9 | `03E71C: t56 = timer_tick((!(cmp(vE4,cp_0x1C0) < 1) & 0xFF), cp_0x1C4, &S+0x411, &T+0x3EC);` |
| C0x1C4 | `p_0x1C4` | u8 | 20 | `0x8041FC` | 0x3E708 | P9 | `03E71C: t56 = timer_tick((!(cmp(vE4,cp_0x1C0) < 1) & 0xFF), cp_0x1C4, &S+0x411, &T+0x3EC);` |
| C0x1C8 | `p_0x1C8` | f32 | 3.0 | `0x8041D4` | 0x3E68C | P9 | `03E6D0: t55 = timer_tick((!(cmp(vE4,cp_0x1C8) < 1) & 0xFF), cp_0x1CC, &S+0x405, &T+0x3E0);` |
| C0x1CC | `p_0x1CC` | u16 | 100 | `0x804200` | 0x3E6B0, 0x85F38 | P9+ext | `03E6CC: vE0 = &cp_0x1CC;` |
| C0x1D0 | `p_0x1D0` | f32 | 0.1 | `0x804360` | 0x3E730 | P9 |  |
| C0x1D4 | `p_0x1D4` | f32 | 0.1 | `0x804634` | 0x3E750 | P9 | `03E79C: v80 = (!(cmp(F(u8(S.27F)),cp_0x1DC) < 0) & 0xFF);` |
| C0x1D8 | `p_0x1D8` | f32 | 2.8 | `0x80463C` | 0x3E59C | P8 | `03E5B0: if (S.0E4 >= cp_0x1D8) goto L_03E5B8;` |
| C0x1DC | `p_0x1DC` | u8 | 0 | `0x80426C` | 0x3E340, 0x3E770 | P8,P9 | `03E368: v88 = (!(cmp(F(u8(S.27F)),cp_0x1DC) < 0) & 0xFF);` |
| C0x1DD | `p_0x1DD` | u8 | 50 | `0x804250` | 0x3E8FC | P9 | `03E908: t59 = timer_tick((r0 & 0xFF), cp_0x1DD, &S+0x410, &T+0x3E8);` |
| C0x1DE | `p_0x1DE` | u16 | 600 | `0x80427C` | 0x3E8B0 | P9 | `03E8C8: t58 = timer_tick((CBIT & 0xFF), cp_0x1DE, &S+0x404, &T+0x3DC);` |
| C0x1E0 | `p_0x1E0` | u8 | 10 | `0x804244` | 0x3E914 | P9 | `03E92C: t60 = f_3B660(u8(S.293), cp_0x1E0, &S+0x408, &T+0x3E4);` |
| C0x1E1 | `p_0x1E1` | u8 | 50 | `0x8042C4` | 0x3E7E8 | P9 | `03E804: t57 = timer_tick((r5 & 0xFF), cp_0x1E1, &S+0x3FC, &T+0x3D4);` |
| C0x1E2 | `p_0x1E2` | u16 | 3000 | `0x804204` | 0x4126C, 0x41294, 0x412F0 | P13 | `041274: vD4 = cp_0x1E2;` |
| C0x1E4 | `p_0x1E4` | u16 | 9000 | `0x804208` | 0x41454, 0x41478, 0x41484 | P14 | `04145C: vE0 = cp_0x1E4;` |
| C0x1E6 | `p_0x1E6` | u8 | 5 | `0x804210` | 0x3DC00 | P5 | `03DC08: vC4 = cp_0x1E6;` |
| C0x1E7 | `p_0x1E7` | u8 | 10 | `0x804284` | 0x3DC10 | P5 | `03DC18: vC4 = cp_0x1E7;` |
| C0x1E8 | `p_0x1E8` | u8 | 15 | `0x804288` | 0x3DC20 | P5 | `03DC28: vC4 = cp_0x1E8;` |
| C0x1E9 | `p_0x1E9` | u8 | 20 | `0x804280` | 0x3DC30 | P5 | `03DC38: vC4 = cp_0x1E9;` |
| C0x1EA | `p_0x1EA` | u8 | 3 | `0x804430` | 0x3E3D4 | P8 | `03E3DC: vC4 = cp_0x1EA;` |
| C0x1EB | `p_0x1EB` | s8 | -2 | `0x80442C` | 0x3E3E4, 0x3E448 | P8 | `03E3EC: vC4 = cp_0x1EB;` |
| C0x1EC | `p_0x1EC` | u16 | 400 | `0x804270` | 0x3E444, 0x3E458 | P8 | `03E454: vC4 = (cp_0x1EC + cp_0x1EB);` |
| C0x1EE | `p_0x1EE` | u16 | 350 | `0x804278` | 0x3E46C | P8 | `03E47C: if (vC4 <= cp_0x1EE) goto L_03E48C;` |
| C0x1F0 | `p_0x1F0` | u16 | 500 | `0x804274` | 0x3E3F0 | P8 | `03E408: if ((vBC + vC4) < cp_0x1F0) goto L_03E414;` |
| C0x1F4 | `p_0x1F4` | f32 | 2.7 | `0x804624` | 0x3FF60 | P12 | `03FF78: t140 = roundf((((((vE0 * t139) * t133) * vBC) * cp_0x1F4) / 0.100000001));` |
| C0x1F8 | `das_speed_gain_x_ms` | f32[10] | [0.0, 16.700001, 19.4, 22.200001, 25.0, 27.79... | `0x804594..0x8045BB` | 0x3FEC8 | P12 | `03FEDC: t135 = interp1(v80, 0x804594, 0x8045BC, 0x9);` |
| C0x220 | `das_speed_gain_y` | f32[10] | [1.0, 1.0, 0.906, 0.82, 0.745, 0.69, 0.63, 0.... | `0x8045BC..0x8045E3` | 0x3FECC | P12 | `03FEDC: t135 = interp1(v80, 0x804594, 0x8045BC, 0x9);` |
| C0x248 | `das_curv_weight_x` | f32[9] | [0.0, 0.00025, 0.00075, 0.00125, 0.00175, 0.0... | `0x8044F8..0x80451B` | 0x3FEE4 | P12 | `03FEF4: vD8 = &curv_weight_x[0];` |
| C0x26C | `das_curv_weight_y` | f32[9] | [1.0, 1.0, 0.94, 0.89, 0.85, 0.78, 0.72, 0.65... | `0x80451C..0x80453F` | 0x3FEE8 | P12 | `03FF08: t137 = interp1(t136, vD8, 0x80451C, 0x8);` |
| C0x290 | `das_curv_rate_weight_x` | f32[7] | [0.0, 5e-05, 0.00015, 0.00025, 0.0004, 0.0008... | `0x8044C0..0x8044DB` | 0x3FE30 | P12 | `03FE50: t132 = interp1(t131, 0x8044C0, 0x8044DC, 0x6);` |
| C0x2AC | `das_curv_rate_weight_y` | f32[7] | [1.0, 1.0, 0.9, 0.85, 0.81, 0.72, 0.72] | `0x8044DC..0x8044F7` | 0x3FE34 | P12 | `03FE50: t132 = interp1(t131, 0x8044C0, 0x8044DC, 0x6);` |
| C0x2C8 | `p_0x2C8` | f32 | 0.02 | `0x804434` | 0x3FE54 | P12 | `03FE70: if ((cp_0x2C8 + T.1E8) > t132) goto L_03FE7C;` |
| C0x2CC | `das_lane_width_weight_x_m` | f32[5] | [0.0, 4.0, 5.0, 6.0, 7.0] | `0x804540..0x804553` | 0x3FF20 | P12 | `03FF44: t139 = interp1(t138, 0x804540, 0x804554, 0x4);` |
| C0x2E0 | `das_lane_width_weight_y` | f32[5] | [1.0, 1.0, 0.8, 0.6, 0.6] | `0x804554..0x804567` | 0x3FF24 | P12 | `03FF44: t139 = interp1(t138, 0x804540, 0x804554, 0x4);` |
| C0x2F4 | `das_narrow_lane_weight_x_m` | f32[5] | [0.0, 1.0, 2.0, 3.0, 4.0] | `0x80456C..0x80457F` | 0x3FEA4 | P12 | `03FEAC: t133 = interp1(F(u8(S.27F)), 0x80456C, 0x804580, 0x4);` |
| C0x308 | `das_narrow_lane_weight_y` | f32[5] | [0.7, 0.7, 0.85, 1.0, 1.0] | `0x804580..0x804593` | 0x3FEA8 | P12 | `03FEAC: t133 = interp1(F(u8(S.27F)), 0x80456C, 0x804580, 0x4);` |
| C0x31C | `p_0x31C` | f32 | 0.02 | `0x804568` | 0x3FDC8 | P12 | `03FDEC: vE4 = ((vE4 * cp_0x31C) + (T.1EC - (cp_0x31C * T.1EC)));` |
| C0x320 | `das_weight_lut_0x320_x` | f32[4] | [0.0, 0.2, 1.0, 3.0] | `0x8045E4..0x8045F3` | 0x3FEB4 | P12 | `03FEC0: t134 = interp1(vBC, 0x8045E4, 0x8045F4, 0x3);` |
| C0x330 | `das_weight_lut_0x330_y` | f32[4] | [0.0, 0.0, 1.0, 1.0] | `0x8045F4..0x804603` | 0x3FEB8 | P12 | `03FEC0: t134 = interp1(vBC, 0x8045E4, 0x8045F4, 0x3);` |
| C0x340 | `p_0x340` | f32 | 0.5 | `0x804628` | 0x3FF88, 0x3FFA0 | P12 | `03FF98: if ((t140 * 0.100000001) < cp_0x340) goto L_03FFA0;` |
| C0x344 | `das_curv_deadband_x` | f32[4] | [-0.00055, -5e-05, 5e-05, 0.00055] | `0x804380..0x80438F` | 0x3F9CC | P11 | `03F9E0: t116 = f_8FC14((r15 + 0x2E4), &curv_deadband_y[0], S.0CC, &curv_deadband_x[0]);` |
| C0x354 | `das_curv_deadband_y` | f32[4] | [0.0, 0.0, 0.0, 0.0] | `0x804390..0x80439F` | 0x3F9C8 | P11 | `03F9E0: t116 = f_8FC14((r15 + 0x2E4), &curv_deadband_y[0], S.0CC, &curv_deadband_x[0]);` |
| C0x364 | `p_0x364` | f32 | 2.0 | `0x804670` | 0x3FA3C | P12 |  |
| C0x368 | `p_0x368` | f32 | 0.06 | `0x804674` | 0x3FACC | P12 |  |
| C0x36C | `p_0x36C` | u16 | 1800 | `0x804264` | 0x40954, 0x40A00 | P13 | `040974: if (cp_0x36C > (1 + T.00C)) goto L_040980;` |
| C0x370 | `p_0x370` | f32 | 0.5 | `0x8043A4` | 0x40A0C | P13 | `040A38: if ((((cp_0x374 * vE4) + ((cp_0x36C - vD4) * cp_0x370)) / cp_0x36C) < cp_0x37C) goto L_040A44;` |
| C0x374 | `p_0x374` | f32 | 2.5 | `0x8044B0` | 0x40A04 | P13 | `040A38: if ((((cp_0x374 * vE4) + ((cp_0x36C - vD4) * cp_0x370)) / cp_0x36C) < cp_0x37C) goto L_040A44;` |
| C0x378 | `p_0x378` | f32 | 0.6 | `0x8043A8` | 0x40A50 | P13 | `040A60: if (vC8 > cp_0x378) goto L_040A68;` |
| C0x37C | `p_0x37C` | f32 | 0.6 | `0x8043A0` | 0x40A10 | P13 | `040A38: if ((((cp_0x374 * vE4) + ((cp_0x36C - vD4) * cp_0x370)) / cp_0x36C) < cp_0x37C) goto L_040A44;` |
| C0x380 | `p_0x380` | f32 | 15.8 | `0x804654` | 0x40A98 | P13 | `040AAC: if (S.0E4 <= cp_0x380) goto L_040AC0;` |
| C0x384 | `p_0x384` | u16 | 600 | `0x8042C0` | 0x40E68, 0x410A4 | P13 | `040E80: if ((cp_0x384 / cp_0x386) < 42) goto L_040E8C;` |
| C0x386 | `p_0x386` | u16 | 100 | `0x804260` | 0x40E6C, 0x41090, 0x410E8 | P13,P15 | `040E80: if ((cp_0x384 / cp_0x386) < 42) goto L_040E8C;` |
| C0x388 | `p_0x388` | f32 | 0.0 | `0x804440` | 0x40C50, 0x40C6C, 0x40FC0 | P13,P15 | `040C58: vC4 = cp_0x388;` |
| C0x38C | `p_0x38C` | f32 | 10.0 | `0x8043B0` | 0x40B1C | P13 | `040B30: if (S.0C0 < cp_0x38C) goto L_040B3C;` |
| C0x390 | `p_0x390` | u16 | 1120 | `0x80443C` | 0x4100C | P13 | `041018: vD4 = (cp_0x390 * r9);` |
| C0x394 | `p_0x394` | f32 | 0.004 | `0x804444` | 0x40CB0 | P13 | `040CCC: vE4 = ((1 / r9) * (r9 - cp_0x394));` |
| C0x398 | `p_0x398` | f32 | 50.0 | `0x80445C` | 0x415D8 | P14 |  |
| C0x39C | `p_0x39C` | f32 | 30.0 | `0x804460` | 0x415F0 | P14 |  |
| C0x3A0 | `p_0x3A0` | f32 | 15.0 | `0x804464` | 0x41604 | P14 |  |
| C0x3A4 | `p_0x3A4` | f32 | 2.0 | `0x804468` | 0x41620 | P14 |  |
| C0x3A8 | `das_bar_level_5` | u8 | 5 | `0x80467C` | 0x41560, 0x41764, 0x4179C | P14,P15,P16 | `04157C: vC8 = ((cp_0x3B8 / 0.100000001) * F(u8(bar_level_5)));` |
| C0x3A9 | `das_bar_level_3` | u8 | 3 | `0x80467D` | 0x41778 | P14 | `041784: if (u8(bar_level_3) < u8(vB4)) goto L_04178C;` |
| C0x3AA | `das_bar_level_2` | u8 | 2 | `0x80467F` | 0x417B0 | P14 | `0417BC: if (u8(bar_level_2) < u8(vB4)) goto L_0417C4;` |
| C0x3AB | `das_bar_level_1` | u8 | 1 | `0x80467E` | 0x417E4 | P14 | `0417F0: if (u8(bar_level_1) < u8(vB4)) goto L_0417FC;` |
| C0x3AC | `p_0x3AC` | f32 | 2.0 | `0x804610` | 0x415C0 | P14 | `0415C8: vD4 = cp_0x3AC;` |
| C0x3B0 | `p_0x3B0` | f32 | 0.5 | `0x804614` | 0x415A4 | P14 | `0415AC: vD4 = cp_0x3B0;` |
| C0x3B4 | `p_0x3B4` | f32 | 0.001 | `0x80460C` | 0x416D4 | P14 | `0416FC: t191 = floorf((cp_0x3B4 + ((0.100000001 / cp_0x3B8) * vC8)));` |
| C0x3B8 | `p_0x3B8` | f32 | 10.0 | `0x804630` | 0x4155C, 0x41654, 0x416D8 | P14 | `04157C: vC8 = ((cp_0x3B8 / 0.100000001) * F(u8(bar_level_5)));` |
| C0x3BC | `p_0x3BC` | f32 | 0.45 | `0x8043AC` | 0x40B74 | P13 | `040B8C: if ((vD8 - cp_0x3BC) < 0) goto L_040B98;` |
| C0x3C0 | `p_0x3C0` | f32 | 2.5 | `0x804454` | 0x40BB4 | P13 | `040BE0: if (((T.014 + (cp_0x3C0 * r0)) - cp_0x3C4) > cp_0x3C8) goto L_040BEC;` |
| C0x3C4 | `p_0x3C4` | f32 | 0.035 | `0x804450` | 0x40BD0 | P13 | `040BE0: if (((T.014 + (cp_0x3C0 * r0)) - cp_0x3C4) > cp_0x3C8) goto L_040BEC;` |
| C0x3C8 | `p_0x3C8` | f32 | 22.0 | `0x804458` | 0x40BAC | P13 | `040BE0: if (((T.014 + (cp_0x3C0 * r0)) - cp_0x3C4) > cp_0x3C8) goto L_040BEC;` |
| C0x3CC | `p_0x3CC` | f32 | 10.0 | `0x804448` | 0x4120C | P13 | `041230: vB0 = (!(cmp(S.014,cp_0x3CC) < 1) & 0xFF);` |
| C0x3D0 | `p_0x3D0` | f32 | 3.0 | `0x804438` | 0x4191C | P15 | `041930: *((&S+0x1BC + (r4 << 2))) = ((cp_0x386 * cp_0x3D0) * *(((r4 << 2) + 0xDA8EC)));` |
| C0x3D4 | `p_0x3D4` | f32 | 5.0 | `0x80444C` | 0x413BC | P14 | `0413D0: if (S.014 <= cp_0x3D4) goto L_0413D8;` |
| C0x3D8 | `p_0x3D8` | f32 | 0.7 | `0x80436C` | 0x41370, 0x41388 | P14 | `041384: if (S.0F8 < cp_0x3D8) goto L_0413BC;` |
| C0x3DC | `p_0x3DC` | u8 | 1 | `0x804254` | 0x41358, 0x413A4 | P14 | `04136C: if (S.0FC < cp_0x3DC) goto L_041388;` |
| C0x3DD | `p_0x3DD` | u8 | 4 | `0x804214` | 0x3E9D4 | P9 | `03E9E8: if (F(u8(*(v80))) < cp_0x3DD) goto L_03E9FC;` |
| C0x3DE | `p_0x3DE` | u8 | 3 | `0x80467B` | 0x41BCC, 0x41C80 | P16 | `041BDC: if (u8(cp_0x3DE) < u8(T.291)) goto L_041BE4;` |
| C0x3E0 | `das_warn_hold_t1_s` | f32 | 120.0 | `0x80461C` | 0x41C04 | P16 | `041C18: if (T.268 >= warn_hold_t1_s) goto L_041D08;` |
| C0x3E4 | `das_warn_hold_t2_s` | f32 | 300.0 | `0x804620` | 0x41CB0 | P16 | `041CC4: if (T.268 >= warn_hold_t2_s) goto L_041D08;` |
| C0x3E8 | `p_0x3E8` | f32 | 0.1 | `0x80462C` | 0x41CE8 | P16 |  |
| C0x3EC | `p_0x3EC` | u16 | 0 | `0x804678` | 0x3C234 | P0 | `03C244: if (u16(cp_0x3EC) >= r11) goto L_03C254;` |
| C0x3F0 | `p_0x3F0` | f32 | 0.0 | `0x8041F0` | 0x3C358 | P1 | `03C36C: if (cp_0x3F0 < 0.5) goto L_03C378;` |
| C0x3F4 | `das_lane_width_default_m` | f32 | 3.5 | `0x8041B0` | 0x3A808, 0x3A890, 0x3AB98 | ext:39CC8,3A854,3A948 |  |
| G0x000 | `das_v_min_off_ms` | f32 | 15.56 | `0x804658` | 0x3C544, 0x3D994, 0x3E2B0 | P2,P5,P8,P9 |  |
| G0x004 | `das_v_min_on_ms` | f32 | 16.950001 | `0x80465C` | 0x3B564, 0x3E2F8, 0x3E610 | P8,P9+ext |  |
| G0x008 | `das_v_max_on_ms` | f32 | 68.0 | `0x80464C` | 0x3E25C, 0x3E5E4 | P8,P9 | `03E274: if (S.0E4 <= v_max_on_ms) goto L_03E284;` |
| G0x00C | `das_v_max_off_ms` | f32 | 70.0 | `0x804650` | 0x3E1FC, 0x3E5B8 | P7,P8 | `03E248: if (S.0E4 > v_max_off_ms) goto L_03E254;` |

---

## 8. ADAS feature audit — `F1FT-14F397-AG` (M32R host) and `F1FT-14F397-BE` (DM6437 DSP)

### 8.1 Verdict matrix

| Feature | Verdict | Primary evidence (addresses / IDs) |
|---|---|---|
| **LKS / LKA (steering-torque request)** | **PRESENT** `[VERIFIED]` | Cal family `LKS_LDW_LKA_LCA` Rec 0..12 (`0x624` B), unpacker `0x00042544`, consumers `0x47780/0x478AC/0x48C38` (`cal_100pct_field_map.md` §4); lane-side processing `0x3A948` and lane-state publisher `0x3AD44`; **TX CAN `0x0A5`** (builder `0x024660→0x024D98`, 9 signals: LKA intervention/intensity, torque/ramp/rate, request state, curvature-valid, heading/angle/offset, curvature, checksum, alive counter — `m32r_uds_did_dtc_can.md` §6.2); RX `0x140` PSCM LKA feedback (`U0131`); alive-counter DTC `B1304-82` (EPAS) |
| **LCA (lane-centring)** | **PRESENT** `[VERIFIED name via signal]` | same record family (`+0x598` LCA gate 80 km/h, band 5 km/h, `docs/m32r/lca_low_speed_gate.md`); `0x0A5 b3[6:4] = LkaActvStats_D_Req` (6 = LCA active, 7 = both sides suppressed); the **PSCM** (not IPMA) enforces the ≈40 km/h entry gate |
| **LDW (lane departure warning)** | **PRESENT** | LDW sets 0..3 (`ldw_set*_tlc_thresh_s`, trigger/reset zone LUTs over lane width), LDW/diagnostic preparation `0x00044388` (blockage word `+0x7C` → `0x82C124/125` → DTC event `0x1E1E`, `A_followup.md`); DID `0xFD06` LDW online calibration angles (NVM blk `0x3E`), DID `0xFD02` AHB/LDW counters |
| **DAS (Driver Alert / drowsiness)** | **PRESENT** `[VERIFIED]` | this document: `0x39CC8`, `0x3A81C`, `0x3A948`, `0x3AC7C`, `0x3AE20`, `0x3B184`, `0x3C0B0`; calibration Rec 14..25; outputs `0x298 b5` sigs 78..81; statistics DID `0xFD1B` + NVM blk `0xC4` |
| **TSR / SR (traffic-sign recognition)** | **PRESENT** | cal Rec 13 (`0x35C` B; loaders `0x9A414/0x93580/0x93788`); DSP `DSP_SR_SIGN_REC` = 342 functions, 833 956 B PCA/QDA classifier databases (`dsp_callgraph_summary.md` L51, L164); **TX `0x1B5`** "TSR & Lane Assist IPC display" (29 signals); RX `0x17E` APIM navigation speed limit/road class/country; DIDs `0xFD03` (TSR counters), `0xFD1C` (nav/TSR input) |
| **AHB / HLA (auto high beam, headlamp assist)** | **PRESENT** | cal Rec 27..29 (`0xC8` B; 8 loaders `0xAFBA0..0xB00D4` called from `0x6408C`); **TX `0x298 b3/b4/b6/b7`** sigs 70..77 (builder `0x250D0`: `0x25120..0x25488`); hook point `0x2548C` used by the Tier-0 patches; DIDs `0xFD1A` (AHB live output), `0xFD1D` (AHB status word) |
| **Camera blockage / auto-calibration / imager control** | PRESENT | DSP `LaneDetectionAlgoBlockage` (16×24 FSM), `AutoCalibrate`, `ApplyTrackedPitch` (57 fn); DTC `B115E-54` "Camera module – missing calibration", `B13A7-11/12/13` windshield-heater; cal Rec 26 (`IC_THERMAL`) |
| **Lane clothoid tracker / Canny lane features** | PRESENT (infrastructure) | DSP `LDLaneSensor`, `FDLAlgo`, `clothoidtracker` (61 fn), `DSP_LANE_FEATURES_CANNY` (49 fn), `DSP_LANE_TRACKER` (362 fn) |
| **FCW (forward collision warning)** | **ABSENT** | no radar/lidar/brake RX frame in the 24-ID RX matrix; no warning TX (only `0x0A5`, `0x1B5`, `0x298`); no cal family/record; no DID; no DTC; no string; DSP `LDObstacleTracker` is "internal edge masking only; **0 fields exported in `0x2010`**" (`dsp_callgraph_summary.md` L59) |
| **AEB / pre-collision / Active City Stop** | **ABSENT** | no brake-request or deceleration TX; no collision object input; no TTC table (see §8.3); the only brake-related RX is ABS/ESC status for the DAS and `U0121/U0415` timeout DTCs |
| **ACC / radar fusion / ACC-linked LKA** | **ABSENT** | no radar CAN IDs; `DSP_UART_MEAS_MON` (119 fn) is a measurement/signal monitor, not a radar link; no target-list DID |
| **Pedestrian / vehicle / cyclist detection** | **ABSENT** | DSP has *sign* classifiers only; `LDObstacleTracker` exports nothing; no object output block in the DSP→host table (`0x2010`) |
| **Curve speed warning / curve-speed control** | **ABSENT** | the only curvature use is internal to the DAS (P4/P5/P12) and LKA lookahead; no speed-advisory signal in TX; `0x17E` is nav speed-limit input to TSR, not curve data |
| **BLIS / cross-traffic alert** | **ABSENT** | no rear-radar signals/DTCs; this is a windshield-camera module |
| **Cabin driver-monitoring camera** | **ABSENT** | single forward imager (MT9V024); the DAS estimates alertness from *lane-keeping behaviour* only (no face/eye data) |

### 8.2 CAN evidence (from `m32r_uds_did_dtc_can.md` §6, cross-checked on the `0x298` builder)

* **TX (3 vehicle frames):** `0x0A5` (10 ms, LKA/LCA request), `0x1B5` (20 ms, TSR + lane-assist IPC display), `0x298` (20 ms, AHB + **DAS** status; builder `0x000250D0`, PDU `0x807C44`). Plus XCP `0x63E`, UDS `0x70E`.
* **RX (21 vehicle IDs):** `0x010` SASM steering, `0x030` BCM power/ignition/lighting/turn, `0x080` EPAS, `0x0C8` BCM high-beam/wiper/driver-assist switches (`b3[1]` feeds `in_D0`, **candidate DAS switch bit** `[HYPOTHESIS]`), `0x0D0`, `0x138`, `0x140` PSCM, `0x160/0x180/0x190/0x1E0/0x208/0x218` ABS/RCM wheel speed/yaw, `0x17E` APIM nav, `0x1A8`, `0x1C0`, `0x260`, `0x270`, `0x310`, `0x340`, `0x360`. **No** radar, ACC, brake-torque, lidar or target frames.
* **DTC modules named:** ECM/PCM, TCM, ABS, SASM, PSCM, BCM, RCM, IPC, SCCM, camera heater, camera calibration, EPAS counter, internal DSP/HPI (`U3000-00`, 48 events), configuration (`U2100/U2101`). No radar/brake/ACC module DTC exists in the 44-slot table.
* **As-built:** `DE00..DE03`; `DE02[13]` selects AHB Rec 27/28/29, `DE00[0:6]+DE02[13]` selects the other five record families through the 38-row ROM table `0x000E8824`; only six selector bytes of the 12-byte vector are consumed by the loader (`cal_100pct_field_map.md` §3). `DE01` (12 B, mirror `0x82D8CC`) holds 2-bit feature fields read at 29 call sites of `0xB4F80` (call sites `0x128C8, 0x22368, 0x224B8, 0x22574, 0x2393C..0x23ED4 (×10), 0x243D8..0x24814 (×5), 0x2521C, 0x252B0, 0x3B1EC, 0x44754, 0x49BA4, 0x4A480, 0x7B534, 0x7C8D0, 0xAC510, 0xB337C`).

### 8.3 Falsified legacy claim
`docs/archive/35_ipma_ahb_aeb_cal.md` §6.4 ("AEB/FCW tuning — TTC thresholds 2.6/2.8/3.0/3.2/3.4 s") `[FALSIFIED]`: in the verified schema the values `[2.6, 2.8, 3.0, 3.2, 3.4]` are the **lane-width axis in metres** of `ldw_set{0..3}_{inner,outer,reset}_lut_x_lane_width_m` and `lka_set{0,1}_{inner,outer,reset}_lut_x_lane_width_m` (e.g. offsets `+0x0BC, +0x0E4, +0x128, +0x158, … +0x47C`); the only time-to-line-crossing fields are `ldw_set*_tlc_thresh_s` / `lka_set*_tlc_thresh_s` (0.1–0.35 s). The legacy claim that the 4-record region contains "AEB/FCW" is therefore wrong; the same file's "A block = AHB" statement was already corrected by `AHB_FINOMITAS_ELEMZES.md`, and the correct statement for Rec 14..16 is **DAS** (§0).

### 8.4 Caveat
Absence is established for **this module's firmware, calibration, CAN matrix, DIDs, DTCs and strings**. Whether the *vehicle* has FCW/AEB hardware elsewhere (e.g. a separate radar/lidar module) cannot be decided from the IPMA image `[HYPOTHESIS: such functions, if fitted, live in another ECU and do not use the IPMA]`.

---

## 9. Open items and hypothesis ledger

| # | Item | Status |
|---|---|---|
| 1 | Closed-form definition of the per-step deviation metric `S.0C0` (`0x407A4`): terms `vC8/S.3F8`, `vD8`, `v40·v8C`, `v2E0` come from the 52-sample path/heading estimator `0x3EA04..0x40900` (decoded structurally: weights, LUTs, `memcpy` of 12/52-element vectors, 2π wrap, 1/1024 rounding) | **OPEN** |
| 2 | Boolean equations of the trigger level `S.3FE` inside `0x3B78C` (nested Stateflow FSM on `T.3D8`) and of `S.3FD/S.3FF/S.401..S.403` | **OPEN** (transitions of the outer FSM `0x3BB78` are verified) |
| 3 | Physical meaning of `lane+0x3C/+0x40` (classes at 15/60/90) and `lane+0x2C` (treated as measured width) | `[HYPOTHESIS]` (marker visibility/quality range; width) |
| 4 | Sign convention of `y` (which marker is left/right) | **OPEN** |
| 5 | `in_CC = [0x82C6C8+0xFC]` = yaw rate? (only its `÷v` use and ±0.1 clamp are verified) | `[HYPOTHESIS]` |
| 6 | Call period 20 ms (OSEK alarm table not read) | `[HYPOTHESIS]` supported by `2000/1000` cm/20 ms and `0.02` constant |
| 7 | Units of the three persistence tables (schema says ms; code integrates `0.1·v`) | `[HYPOTHESIS: metres]` |
| 8 | `[0x8064D8]==0` as "application initialised"; `0x82CAC0` states {2,3,5,6,7} as "camera degraded"; `0x82C694` bit (CAN `0x360 b6[6]`) and `0x82C698` bit (CAN `0x0C8 b3[1]`) as odometer-frame status and DAS switch | `[HYPOTHESIS]` names, `[VERIFIED]` data flow |
| 9 | `[0x82C6A8]==4` (setter `0xADD5C`, caller `0x12E88`) blanking sigs 70/71/79/80; `AF180` value 3 = save trigger | `[HYPOTHESIS]` (power/ignition class) |
| 10 | Coffee-cup icon / 5-bar rendering is done by the IPC from `0x298` sigs 81/78 — nothing in the IPMA image renders it | `[HYPOTHESIS]` |
| 11 | `T.274` (and hence `S.29B`) never leaves 0 for `prevE4∈{0,1}`, `T.26C=5` (truncation) | `[VERIFIED arithmetic]`, intent unknown |
| 12 | `0x41E00` (state init called by `0x3A854`) not decoded | **OPEN** |

---

## 10. Method / reproducibility

1. `host.lst` rows `0xADDR  b0 b1 b2 b3  mnemonic` were parsed with a regex; two-instruction words (`a -> b`, `a || b`) were treated as sequential.
2. `.word 0xD…` words were decoded with the M32R-FPU format `0xD s1 0 s2 | op dst op_lo` (`fadd 0x00, fsub 0x40, fmul 0x1_00, fdiv 0x2_00, fcmp 0xC0, fcmpe 0xD0, itof 0x4_00, utof 0x4_40, ftoi 0x4_80`).
3. A register-forwarding lifter resolved `ld24/seth+or3` constants, `sp`-slot spills (`0xCC=T, 0xD0=S, 0x9C=U`), float constants and the compiler's `cmpui #1; subx; addi #1` boolean idiom; conditions were re-expressed from `fcmp` + `bltz/bgez/bgtz/blez/beqz/bnez`.
4. Cal consumers: every `ld24 rX,#0x8041B0..0x80467F` in the entire `host.lst`, matched to the exact RAM word/array ranges of `cal_schema.json`.
5. Constants were re-read from `F1FT-14F398-AG.block00.0x00902000.bin` (Rec 15 at `0x5904`, Rec 22 at `0x6144`), ROM `0xDA8EC` (42×1.0) from the host image.
6. No scripts were left in the repository; `docs/re/m32r_das_fcw_deep.md` is the only file written.
