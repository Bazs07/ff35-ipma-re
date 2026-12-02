# DAS/FCW Deep-Dive — Closed Appendix (Workstream W2-M32R-DAS-CLOSE)

Companion to [`docs/re/m32r_das_fcw_deep.md`](m32r_das_fcw_deep.md). This appendix closes the four open
items listed in §9 of the deep-dive:

1. Closed-form equation of `S.0C0` (52-sample path-history deviation estimator, final line at `0x407A4`).
2. Full RTL of the inner classification FSM `0x3B78C` (producer of trigger `S.3FE`).
3. Complete decode of the state-init routine `0x41E00`.
4. Cross-check of the three `[HYPOTHESIS]` inputs against the Wave 1 reports
   ([`m32r_uds_tables.json`](m32r_uds_tables.json), [`m32r_lka_lca_ldw_vdy.md`](m32r_lka_lca_ldw_vdy.md),
   [`m32r_rtos_hw_sbl_stage1.md`](m32r_rtos_hw_sbl_stage1.md)).

**Tag convention**: `[VERIFIED]` = proven from disassembly / data in this workstream, address cited.
`[HYPOTHESIS]` = semantic interpretation, structurally supported but not proven.

**Primary inputs** (read-only): `tools/dsp_work/WS5/host.lst`,
`firmware/stock/extracted/F1FT-14F397-AG.block00.0x00010000.bin`, `emulator/m32r_emu/src/fpu.rs`,
the three Wave 1 reports above, and the deep-dive document.

**Notation**: `S` = state block `0x808FF8` (0x468 B), `T` = `0x809460` (0x464 B), `U` = `0x809910` (12 B).
`S.NNN` / `T.NNN` = byte offset from block base. `cp_0xNNN` = calibration field `das_param_0xNNN`
(RAM map per §7.2 of the deep-dive). `vXXX` = stack frame slot `sp+0xXXX` of the main body `0x3C0B0`.

---

## 1. Scheduling cross-check — 20 ms task, 100 ms effective estimator step — CONFIRMED

### 1.1 Alarm chain `[VERIFIED]`

- OSEK task #9 entry is `0xA82F8` (not `0xA8340`, which is inside it). Dispatcher:
  `WaitEvent(57)` — mask 57 = bits {0,3,4,5} — then `GetEvent(9,&ev)` and dispatch on the bits.
- Boot init (task-0 init, `0x8F358`): `SetAlarm(10, start=14, cycle=20)`.
- Runtime re-arm on the task-9 "enable" path (`0xA8370`): `SetAlarm(10, 20, 20)`.
- Alarm core `0x8C180(alarm, start, cycle)`: alarm id = slot index;
  `0x8262CA[id]` = countdown, `0x8262E6[id]` = reload value.
- Tick ISR `0x8DEE4` → alarm tick `0x8AB94` (unrolled 14 slots); slot 10 expiry calls
  core `0x8C8C0(task, mask)` = `SetEvent(9, 1)`.
- Task-9 dispatch (bits corrected for the MSB-first `btst` convention, §7.1):
  - bit 3 (mask 8, set by `SetEvent(9,8)` at `0x13C58`/`0x1416C`) → arm alarm + `0x3AE20(0)` disable path;
  - bit 4 (mask 16, from `0x13A6C`) → `CancelAlarm(10)` (`0x8C428`);
  - **bit 0 (mask 1, the alarm expiry) → cyclic path → `0x3AE20(r4=1)` at `0xA8524`**;
  - bit 5 (mask 32) → no-op.
  Every path clears its own bit via `0x8CA74(mask)` = **ClearEvent** (not "call runnable"; §7.2).
- OS tick = 1 ms `[VERIFIED]`, triangulated: COM TX `0x0A5` (Ford 10 ms frame) at cycle_ticks = 1,
  `0x298`/`0x1B5` (20 ms frames) at 2 ticks; the DAS odometry integrator adds `2·v` cm per call,
  i.e. a 20.0 ms call period.

**Conclusion** `[VERIFIED]`: `0x3AE20(1)` runs every **20 ms**; the 52-sample estimator path advances
on every 5th call (call-counter gate in P0, first-pass flag `T.295 & 0x10` consumed at `0x3C114`),
giving a **100 ms effective estimator step**. The Wave 1 hypothesis is confirmed on both numbers.

### 1.2 Corrections to Wave 1 / RTOS document

See §7 for the consolidated correction list (btst convention, ClearEvent, tick flag bit, reload array).

---

## 2. DAS enable switch cross-check — CAN `0x0C8` byte 3 bit 1 — CONFIRMED

`[VERIFIED]` The DAS enable input consumed by `0x3AE20`/main body is:

- COM signal 12, CAN frame `0x0C8`, **byte 3, bit 1** (start bit 25, little-endian bit order),
  matching the frame described in the Wave 1 UDS/CAN tables as
  "BCM/IPC — High-Beam Stalk, Wiper, **Driver Assist Switches**, Country/Config".
- RTE sink `0xADC80` stores the signal value byte to `0x82C698` (struct base `0x82C694`, +4)
  and its validity to `0x82C6A0` (+0xC): `stb r10,@(0x4,r8)` / `st r9,@(0xC,r8)`.

**Conclusion**: the Wave 1 hypothesis (enable switch = `0x0C8 b3[1]`) is **confirmed**; no other
PDU/bit in `m32r_uds_tables.json` feeds the DAS enable latch.

---

## 3. VDY input cross-check — `0x82C6C8 + 0xFC` — CONFIRMED

`[VERIFIED]` against `m32r_lka_lca_ldw_vdy.md` §5.2:

- `0x82C6C8 + 0xFC` = **VDY compensated yaw rate** (rad/s), `VDY_VehDyn_t + 0x1C`.
- Variance at `+0x100`, validity at `+0x104`.
- Setter `0xAEAC4`, getter `0xAEB08`; produced by the master yaw-fusion Kalman filter `vdy_ye` (`0xBE91C`).

**Conclusion**: the DAS input is the **compensated yaw rate**, confirming the hypothesis. This also
explains the downstream arithmetic: the main body divides it by vehicle speed, yielding curvature
(1/m), and clamps to ±0.1 — consistent with a rad/s yaw signal, not a lateral-acceleration signal.

---

## 4. `0x41E00` — DAS state init (called by `0x3A854`) — DECODED

`[VERIFIED]` Signature: `0x41E00(r4=1, r5=U=0x809910, r6=S=0x808FF8, r7=T=0x809460, stack: oE=0x8098EC)`.

### 4.1 Block clears

- `memset(U, 0, 12)`; `memset(S, 0, 0x468)`; `memset(T, 0, 0x464)` — via `0xD3448` = `memset(dst,val,len)`.
- Redundant explicit zero fills (generator artifact, overlaps the memsets):
  - S: `+0x18[42]`, `+0x114[42]`, `+0x1BC[42]`, `+0x2E4[6]`, `+0x2FC[6]`, `+0x338[6]`, `+0x350[6]`,
    `+0x368[6]`, `+0x380[12]`, `+0x3B0[12]`
  - T: `+0x1C[42]`, `+0xE4[52]`, `+0x1B4[12]`, `+0x2F0[6]`, `+0x308[6]`, `+0x32C[6]`, `+0x344[6]`,
    `+0x35C[6]`, `+0x374[12]`, `+0x3A4[12]`

### 4.2 Copy-in

- `memcpy(0x8098EC, 0x804680, 36)` via `0xD291C` = `memcpy`: the 36-byte float diagnostic block `oE`
  is preloaded from RAM `0x804680`. **No code writer for `0x804680` exists** — it is part of the boot
  data image; the defaults were not recovered from code. `[VERIFIED absence]`

### 4.3 Non-zero defaults

| Write site | Target | Value | Meaning |
|---|---|---|---|
| `0x42350` | `S.286` | `1` | state flag |
| `0x42354` | `T.295` | `0x10` | bit 4 = first-pass flag (consumed raw at `0x3C114` as `T.295 & 0x10`); bits 7:6, 5 cleared |
| `0x42358` | `T.290` | `0` | call/phase counter (drives the every-5th-call estimator gating) |
| `0x4235C` | `T.270` | `U.004` | input passthrough |
| `0x42364` | `T.28F` | `2` | state |
| `0x42370` | `T.23C` | `3.6f` (`0x40666666`) | gain |
| `0x42384` | `T.240` | `1.0f` | gain |
| `0x42388` | `T.244` | `3.6f` | gain |
| `0x424FC` | `T.004` | `100000.0f` (`0x47C35000`) | distance floor |
| `0x42500` | `T.008` | `100000.0f` | distance floor |
| `0x42510` | `T.000` | `5000.0f` (`0x459C4000`) | bar offset: with fresh `S.010=0`, first bar = `min(1+T.000, 100·k)` = `100·k` (k=5 → bar 5) |
| `0x42514` | `T.292` | `5` | held bar |

Also: `S.282=0`, `S.281=0`, `T.291=0`, `T.268=0`.

### 4.4 Timer expired-inits

`−1.0f` (`0xBF800000`, the "timer expired" sentinel) written via `0x3B404`/`0x3B4A4`/`0x3B658`/`0x3C058`
to T offsets:
`41C, 414, 40C, 410, 44C, 45C, 448, 440, 458, 444, 450, 454, 420, 3F4, 404, 400, 3FC, 3F8, 3F0,
3E0, 3EC, 3D4, 3DC, 3E8, 3E4, 2EC, 2D0, 2D4, 2E0, 2DC, 2D8, 2CC, 2C8, 2C0, 2B4, 2BC, 2B8, 2C4,
2AC, 29C, 298, 2A8, 2A4`.

### 4.5 FSM reset

`0x3BB0C(S+0x3FD, T+0x3D8)`:
`S.3FD=0, S.3FE=0, S.3FF=1, S.400=1, S.401=0, S.402=1, S.403=0`;
clears `T.3D8` bits 7,6,5,4,3,2,1,0 and `T.3D9` bits 6,5,4,3,2 — all sub-states and flags to 0.

---

## 5. Inner classification FSM `0x3B78C` — full RTL

### 5.1 State word

u16 at `T.3D8` (little-endian bit numbering below refers to the u16):

| u16 bits | Field |
|---|---|
| 15 | standalone flag |
| 14:13 | trigger state **C** (`T.3D8` bits 7:6) |
| 12 | flag F5 (`T.3D8` bit 5) |
| 11:10 | **outer FSM state** (0–3, `T.3D8` bits 4:3) |
| 8:7 | 2-bit "level latch" (`T.3D8` bit 0 + `T.3D9` bit 7) |
| 6:5 | **sub-state A** (`T.3D9` bits 6:5) |
| 4 | first-pass flag `0x10` (`T.3D9` bit 4) |
| 3 | flag (`T.3D9` bit 3) |
| 2:1 | **sub-state B** (`T.3D9` bits 2:1) |
| 0 | flag (`T.3D9` bit 0) |

### 5.2 Call structure

`0x3BB78(r4=S.29B, r5=S.27D, r6=S.299, r7=S.28D, stack: S.28F, S.290, S.283, S.284, S.294, S.288,
S.287, cp_0x003, &S.3FD, &T.3D8)` — called at `0x3E9CC` (P9). `cp_0x003` is passed by address.

- **Outer FSM** (`0x3BB78`): if `T.3D9` bit 4 (first-pass) set or outer state 0 → RESET
  (`0x3BCEC`: outer state ← 1, `S.3FD=0, S.3FE=0, S.400=1, S.401=0, S.402=1, S.403=0, S.3FF=1`).
  Outer states 1/3 with `(S.299==1 ∧ S.27D==0)` → outer state 2, `S.400=0, S.402=0`, `T.3D9` bit 3 set;
  then if `S.28D==1`: `{sub-state A ← 1, S.3FD=2, S.402=1, S.400=1}`;
  else `{sub-state A |= 3, T.3D8 bit3←0 bit2←1, S.3FD=3, S.3FF=1, T.3D8 bit5 set, u16 bit7 set}`.
  Outer state 2 → tail-calls `0x3B78C`, passing r4–r7 through plus stack bytes
  `S.28F, S.290, S.283, S.284, S.294, S.288, S.287, cp_0x003` and `&S.3FD, &T.3D8`.
- **Sub-FSM `0x3B78C` entry guards**:
  - `(S.299==1 ∧ S.27D==1)` → suspended: helper `0x3B704`, `T.3D9 |= 0x18`, `S.3FD=1`,
    exit-block `{S.3FE=0, S.400=1, S.401=0, S.402=1, S.403=0, S.3FF=1}`.
  - `S.299==0` → off: `0x3B704`, `T.3D9 = (x & 0xE7) | 8`, `S.3FD=0`, same exit-block.
  - else main dispatch on sub-state A = `T.3D9[6:5]`.
- **`0x3B704(&S.3FD, &T.3D8)`** (suspend/off cleanup): `T.3D8 &= 0x1F` (clears state C + F5),
  `T.3D9` bit 2 clear, sub-state-A-conditional cleanup (A=1: `S.400=S.402=0`; A=2: latch clear +
  `S.401=0`; A=3: `T.3D8 &= 0xF9`), then `T.3D9` bits 5,4,3 clear.
- **Sub-state A handlers**:
  - A=1: `S.28D≠0` → final; else `S.402=0, S.400=0` → sub-state B ← 2 (`0x3BA38`:
    `T.3D9=(x&0xF9)|4`, `S.3FD=3`, `S.3FF=1`).
  - A=2: latch cascade on u16 bits 8:7 → `S.3FD=5` (bit 7) or `S.3FD=6` (bit 8).
  - A=3: requires `S.28D==0 ∧ S.283==1 ∧ S.28F==1 ∧ S.290==0 ∧ S.294==0 ∧ S.27D==2` →
    sub-state A ← 2, `S.401=1`, then `S.284==0 → S.3FD=5 else S.3FD=6`.
  - else falls through to the `0x3B998` dispatch on sub-state B = `T.3D9[2:1]`.

### 5.3 Final trigger block (always executed at merge `0x3BA50`)

Dispatch on `T.3D8[7:5]` (state C bits 7:6 + F5 bit 5). `S.3FE` is the trigger output:

| Field (C,F5) | Action |
|---|---|
| 1 (C=0, F5=1) | `S.288==1 ∧ cp_0x003==1` → C←2, `S.3FE=2`; `S.288==1 ∧ cp_0x003==0` → C stays, F5 stays, `S.3FE=1`; else `S.3FE` holds |
| 2 (C=1) | `S.288==1` → C←2, `S.3FE=2`; `S.288==0 ∧ S.287==0` → C←0, F5 set, `S.3FE=0` |
| 3 | `S.288==0` → C←1, F5=0, `S.3FE=0` |
| 4 | `S.288==0` → same as field 3 |
| 0 / else | C←0, F5=1, `S.3FE=0` |

`[VERIFIED]` With stock calibration (`cp_0x000=0` forces `S.288 ≡ 0`), the FSM cycles with
`S.3FE=0`; `S.3FE=1` requires `S.288==1`, unreachable under stock calibration. The trigger output
is therefore calibration-gated, not a stock-behaviour trigger.

### 5.4 Classification input chain — `S.27D` / `S.27E` / `S.27F` (NEW, supersedes §5.7 of the deep-dive)

Frame byte slots are the big-endian **low** bytes of word slots
(`sp+0x34→0x37`, `sp+0x38→0x3B`, `sp+0x5C→0x5F`, `sp+0x64→0x67`, `sp+0x68→0x6B`, `sp+0xB0→0xB3`).

**`S.27F` = curve class (transient)** `[VERIFIED]`:
- P5 `0x3DBE0`: `S.27F = ftoi(vC8)` — the curve classification (0..3).
- Consumed within the same call by: P8 `0x3E350` (compare vs `cp_0x1DC`, §7.2 → boolean `v88`),
  P9 `0x3E780` (same compare → boolean `v80`), P11 `0x3F278`, P12 `0x3FE9C` (feeds interp1 LUT
  `0x80456C/0x804580`).
- P12 commit `0x408F8`: `S.27F ← byte sp+0x6B` — the low byte of the float flag at `sp+0x68`,
  which P4 (`0x3D6E0–0x3D710`) sets to `{0.0f, −1.0f}`. **Both encodings have low byte 0**, so the
  committed value is always 0. Net effect: `S.27F` is a *within-call* classification byte, zeroed
  at commit; the external reader at `0x41DA8` only ever sees 0.

**`S.27E` = 3-level classification (P8)** `[VERIFIED]` — `0x3E45C–0x3E4F8`:
```
r5   = 1 if (vC4 > [r9] ... threshold chain @0x3E45C..0x3E48C incl. cp@[0x804278], S.285)
r1   = 1 if (S.29A≠0 ∧ byte0x67≠0 ∧ byte0x8B≠0 ∧ byte0x5F≠0 ∧ byte0x87≠0 ∧ byte0x7B==0)
S.27E = (byte0x5F ∧ byte0x87) + r1        ∈ {0, 1, 2}
```
where (live values at gate time):
- `byte0x5F` = `(S.2E0 == 0)` — t95-family timer state byte `S.2E0` (ticked by `0x3B40C` at `0x3F1D4`),
  written by the timer, i.e. "timer expired / never armed";
- `byte0x87` = `(S.284 ≠ 0)` (`0x3E330–0x3E344`);
- `byte0x8B` = `(F(S.27F) ≥ cp_0x1DC)` (`0x3E350–0x3E368`); stock `cp_0x1DC = 0` → ≡ 1;
- `byte0x7B` = P8 magnitude qualifier (`0x3E45C–0x3E498`).

Semantics `[HYPOTHESIS]`: **2** = full path-model confidence (model valid + tracked + class active),
**1** = model valid but not fully qualified, **0** = no valid model.

**`S.27D` = previous call's `S.27E`** `[VERIFIED]`:
- P8 `0x3E574/0x3E578`: `S.27D ← T.276`;
- P10 `0x3EA08/0x3EA10`: `T.276 ← S.27E` (i.e. the P8 value, committed before the P12 overwrite);
- therefore at the P9 FSM call (`0x3E9CC`), `S.27D` = **previous call's P8 3-level value ∈ {0,1,2}**.

**P12 commit values (visible to external readers only)** `[VERIFIED]`:
- `S.27D ← byte0x37` (`0x3F344`, `0x408D8`) = `¬(byte0xDF==0 ∧ byte0xB3==0 ∧ byte0x67==0)` —
  an OR of activity flags, where `byte0xB3` = `(S.27F == 0)` i.e. class==0 (`0x3F264–0x3F290`),
  and `byte0xDF`/`byte0x67` are P4/P6 activity booleans. The `[0x8041BC] < 0` short-circuit in this
  gate (`0x3F2F4`, `0x3F320`) never fires under stock cal because `0x8041BC = cp_0x1B4 = 0.1f ≥ 0`.
- `S.27E ← byte0x3B` (`0x3F3C8`, `0x408E0`) = `(S.2D0 < cp_0x1B8=50)` — debounced timer flag
  (t97 = `f_3C060(u8(vE0), 0, cp_0x1B8, &S.2D0)` at `0x3F388/0x3F3AC`).
- Both commits are **overwritten in P8 of the next call before the FSM runs**, so the FSM never
  sees them; they exist for the post-call readers (`0x419E4`, `0x41D68`).

**Important correction to the earlier analysis**: because `S.27D` is 3-level, the FSM's `S.27D==2`
branches (A=3 cascade at `0x3B93C`, sub-state B=2 handler at `0x3B9C4/0x3B9E0`) are **live**, not
dead code. The P12-commit-only reading (which yields booleans) was an artifact of missing the P8
writer `0x3E4F8`.

---

## 6. `S.0C0` — 52-sample path-history deviation estimator — closed form

### 6.1 Final line `[VERIFIED]` (`0x40744–0x407B0`)

```
S.0C0 = | ( vC8 / S.3F8  −  ( v44 + v40·v8C )  −  v2E0 ) · itof(gate) |
```
- `fabsf` = `0xD3160` (r4→r0); result committed at `0x407B0` (`st r0,@(0xC0,r1)` with r1=S).
- `gate` (`0x40744–0x4075C`) = `byte sp+0x67 ∧ byte sp+0x5F ∧ byte sp+0xB3`, as integer 0/1,
  converted with `itof r0,r8` (`0x40798`). So the whole metric is **multiplied by 0 when any gate
  input is clear** — the deviation is only reported when the situation qualifier is active.
  - `byte0x5F` = `(S.2E0 == 0)` — timer-expired flag `[VERIFIED]` (`0x3F2C4–0x3F2D4`);
  - `byte0xB3` = `(S.27F == 0)` — curve-class == 0 `[VERIFIED]` (`0x3F264–0x3F290`);
  - `byte0x67` — P6 activity boolean `[VERIFIED address 0x3DE9C]`.

### 6.2 Backward slice `[VERIFIED]`

```
vC8 = vD8 − ( vBC − cosf(vE0)·vE4 ) · vC0            ; 0x40710–0x4073C
vD8 = ( vB8 − sinf(vE0)·vE4 ) · vD4                   ; 0x406E8–0x40704
vE4 ← vE4 · (sp+0x80) · t140                          ; 0x406C8–0x406DC
S.3F8 = eps_guard( 2^-20, vD4·sinf(π/2) − vC0·cosf(π/2), &S.3F8, 0x8046E0 )
      = eps_guard( 2^-20, vD4, … )                    ; 0x40694–0x406A8
```
- `sinf = 0xD2DF8`, `cosf = 0xD2EA8` `[VERIFIED]`: both are fdlibm-style entries sharing kernel
  `0xD2C5C` with the classic `__kernel_sinf(x, y, iy)` 3-argument signature — `0xD2DF8` calls with
  `iy=0` (sin), `0xD2EA8` with `iy=1` (cos); `0xD2DF8` flips the input sign for negative x (odd
  function) and passes the sign-class as `y`; `0xD2EA8` computes on `|x|` (even function).
  Domain/range wrappers write errno (`0x806128`) codes 101/102; thresholds `0x52800000` (≈2^38) and
  `0x4F000000` (2^31) match the fdlibm sinf/cosf argument-reduction limits. This also corrects the
  deep-dive's label on `0xD2BC4` (below).
- `eps_guard = 0x3B610(ε, x, &out, &thr_ptr)`: keeps `x` if `x ≤ *thr` or `x ≥ ε`, else clamps —
  a near-zero divisor guard. Threshold pointer `0x8046E0` has **no code writer** (boot data image)
  `[VERIFIED absence]`.
- Because `sinf(π/2)=1` and `cosf(π/2)=0`, the guarded divisor is exactly `vD4` — the y-scale gain.
- `vE4` is the amplitude/radius term, pre-scaled by the weight product `sp+0x80 · t140`.
  `t140` = the P12 weighting cascade result (`0x3FE50–0x3FFB0`): interp1 LUT chain
  (curv-rate w `0x8044C0/DC`, narrow-lane `0x80456C/80`, weight-lut `0x8045E4/F4`,
  speed-gain `0x804594/BC`, curv-w `0x8044F8/51C`, lane-width `0x804540/54`),
  × `cp_0x1F4=2.7` (`0x804624`) ÷ 0.1, `roundf` (`0x902C4`), gated ≥ `cp_0x340=0.5` (`0x804628`).
- `v40 = local52[ftoi(0xD2BC4(phase))−1]` (`0x3FCF8`), `local52` = 52-element float array at
  `sp+0x484` (the path-history accumulator); `v8C` = `sp+0x8C` (`0x3FD24/30`), `v44` = `sp+0x44`
  (`0x3FD14`).

### 6.3 The `v2E0` term — uninitialized read `[VERIFIED absence]`

`v2E0 = *(float*)(sp+0x2E0)` (`ld r11,@(0x2E0,sp)` at `0x40790`) is read by the final line but has
**no writer anywhere in the DAS code region `0x3B404–0x41E00`** (checked: every `ld/st`/`add3`
reference to offset `0x2E0` on `sp`, `S`, and `T`). The slot therefore holds stale stack memory at
whatever depth previously used it. `[HYPOTHESIS]` The generator intended a model bias/offset term
(the subtraction slot is symmetric with the other terms); as shipped, the term is deterministic
stack residue on the OSEK task-9 stack, effectively a constant. This is a finding worth flagging
for anyone porting or re-implementing the metric: the stock binary's `S.0C0` includes this
uninitialized term.

### 6.4 Model structure `[VERIFIED mechanics, HYPOTHESIS semantics]`

P12 implements a harmonic/phase-table model:

- dead-band LUT `f_8FC14` on `S.0CC`; 2π wrap (`0x40C90FDB`); heading phase accumulator `sp+0xAC`
  advanced by a weight-scaled step;
- 12-element phase tables `S+0x380`, `S+0x3B0`; 6-element tables `S+0x2E4/0x2FC/0x338/0x350/0x368`;
- repeated `sincos(0xD2BC4)` + `floorf(0xD31A0)` interpolation pattern:
  `value = T[i−1]·(1−frac) + T[i]·frac`, `i = ftoi(0xD2BC4(phase))−1`.
- `0xD2BC4` is a `frexpf(0xD417C)`-based floorf-family decomposition — **the deep-dive's
  "sin/cos-class" label for `0xD2BC4` is wrong** (correction; §7 item 7).

Semantics `[HYPOTHESIS]`: `(vB8, vBC)` is a 2-D point/state in the path frame, `(vD4, vC0)` the
direction/scale vector of the predicted path, `vE0` the heading/phase angle, `vE4` the weighted
amplitude. `vC8/S.3F8` is the deviation of an arc-model projection from the filtered position,
normalized by the guarded scale; `(v44 + v40·v8C)` is the phase-table (harmonic) prediction from
the 52-sample history; the difference — lateral weaving deviation — is gated by the situation
qualifier and committed as `S.0C0`.

### 6.5 Post-commit block (`0x407AC–0x4090C`) `[VERIFIED]`

`S.28B` (gate boolean); S→T array copies: `S+0x2A8→T+0x2A0`, `S+0x320→T+0x324`,
`memcpy(T+0x1B4 ← sp+0x484, 12×4)`, `S+0x32C→T+0x328`, `S+0x314→T+0x320`, `S+0x368→T+0x35C`,
`S+0x350→T+0x344`, `S+0x338→T+0x32C`, `S+0x2D8→T+0x2E4`, `S+0x2DC→T+0x2E8`, `S+0x2B0→T+0x2AC`;
scalar commits `S.27D/S.27E/S.0DC/S.0E0/S.27F` per §5.4. Copy helpers: `0x3BFB8`/`0x3C050`
(single float), `0x3BF48` (6-float), `0x3BD38` (timer wrapper).

---

## 7. Corrections to Wave 1 documents

1. **`btst #N` bit-numbering** (`host.lst`): the assembler prints `btst #N` for actual bit
   **(7−N)** (MSB-first). Proven two ways: task-5's wait mask 105 = bits {0,3,5,6} matches exactly
   the tested/cleared masks; the tick-flag poll `btst #0x6` and the clear `and3 #0xFD` both address
   **bit 1** of `0x800230`. The same complement applies to 32-bit `bset/bclr` (init `bset #0x3`
   sets bit 4 = `0x10`, the first-pass flag consumed raw at `0x3C114`).
2. **`0x8CA74` = ClearEvent**, not "call runnable" (RTOS doc mislabel). Every task-9 dispatch path
   clears its own event bit through it.
3. **`0x800230` tick flag is bit 1**, not bit 6.
4. **`0x8262E6[]` holds alarm reload values**, not event ids.
5. **Task #9 entry = `0xA82F8`**, not `0xA8340`.
6. **Alarm 10** is the DAS cyclic alarm: `SetAlarm(10, 14, 20)` at boot (`0x8F358`),
   `SetAlarm(10, 20, 20)` runtime re-arm (`0xA8370`); OS tick = 1 ms → 20 ms period.
7. **`0xD2BC4` label** in the deep-dive: it is a frexpf(0xD417C)-based floorf-family decomposition,
   not sin/cos. The sin/cos entries are `0xD2DF8` (sinf) and `0xD2EA8` (cosf).
8. **Deep-dive §5.7 input table**: `S.27D` is a 3-level classification (previous call's `S.27E` ∈
   {0,1,2}), not a boolean; `S.27F` is a within-call curve-class transient, committed as 0.

---

## 8. Method and residuals

### 8.1 Method

- Disassembly lifted from `tools/dsp_work/WS5/host.lst` (base `0x10000`, 4-byte instructions,
  big-endian) with a throwaway Python lifter kept outside the repo (system temp, `python -B`),
  decoding the hardware-FPU `.word 0xD…` encodings per `emulator/m32r_emu/src/fpu.rs`
  (fadd `0,0x00`; fsub `0,0x40`; fmul `1,0x00`; fdiv `2,0x00`; fcmp `0,0xC0`; fcmpe `0,0xD0`;
  itof `4,0x00`; utof `4,0x40`; ftoi `4,0x80`; fcmp stores −1/0/+1).
- M32R calling convention: args r4–r7 then stack; big-endian word stores place the LSB at `+3`,
  which is why frame byte slots are the low bytes of word slots.
- All conclusions cite instruction addresses; every claim is tagged `[VERIFIED]` or `[HYPOTHESIS]`.

### 8.2 Residuals (deliberately left open)

| Item | Status |
|---|---|
| `0x804680` diagnostic-default block contents | boot data image; no code writer — recover from the flashed image data section, not code |
| `0x8046DC`/`0x8046E0` eps_guard thresholds | boot data image; no code writer |
| `v2E0` (`sp+0x2E0`) | no writer in the entire DAS region (§6.3) — the term is uninitialized stack memory |
| Exact numeric values of `0x804278`-chain cal (`cp` at `0x3E470`) | field identified by address; value lookup against `cal_schema.json` not re-run in this workstream |
| Full genealogy of every frame boolean in the P8 `S.27E` qualifier | structure and live writers verified (§5.4); individual boolean semantics tagged `[HYPOTHESIS]` |

These residuals require either the flashed data image (not code) or calibration-schema cross-indexing
and do not affect the closed items 1–4.
