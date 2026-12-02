# M32R host RE — TSR fusion / MT9V024 IC+DRI / HPI+DSP boot (W1-M32R-TSR-IC)

**Firmware:** `F1FT-14F397-AG` (Renesas M32192, big-endian, flash base `0x00010000`, image `0x00010000..0xF4E37`)
**Inputs (read-only):**
- Disassembly: `D:\FF3.5 firmware mods\_github_staging\IPMA\tools\dsp_work\WS5\host.lst` (234 382 lines, `addr  bytes  disasm`, file offset = addr − `0x10000`)
- Binary: `D:\FF3.5 firmware mods\_github_staging\IPMA\firmware\stock\extracted\F1FT-14F397-AG.block00.0x00010000.bin` (937 528 B)
- Context docs: [m32r_csf2f0_architecture.md](/D:/FF3.5 firmware mods/_github_staging/IPMA/docs/architecture/m32r_csf2f0_architecture.md), [WS7_DEEP_PIPELINE_AND_HPI_MAP.md](/D:/FF3.5 firmware mods/_github_staging/IPMA/docs/dsp/WS7_DEEP_PIPELINE_AND_HPI_MAP.md), [WS4_outputs_params.md](/D:/FF3.5 firmware mods/_github_staging/IPMA/docs/dsp/WS4_outputs_params.md), [night_vision_r0x35.md](/D:/FF3.5 firmware mods/_github_staging/IPMA/docs/m32r/night_vision_r0x35.md), [multi_object_0x299_and_imager.md](/D:/FF3.5 firmware mods/_github_staging/IPMA/docs/m32r/multi_object_0x299_and_imager.md), [m32r_callgraph_summary.md](/D:/FF3.5 firmware mods/_github_staging/IPMA/docs/re/m32r_callgraph_summary.md), [m32r_symbols.tsv](/D:/FF3.5 firmware mods/_github_staging/IPMA/docs/re/m32r_symbols.tsv)

**Tags:** `[VERIFIED]` = checked byte-for-byte against `host.lst` and the `.bin` with Python in this session (addresses below quote the listing line). `[HYPOTHESIS]` = structural inference not yet pinned to a single instruction.

**Revision W2-M32R-TSR-FIX:** Section 1 (TSR) was rewritten from the listing with all M32192 FPU opcodes decoded; it corrects two Wave-1 mislabels (`0xE89ED`/`0xE8824`, `0xE2158`) and the `0.7` threshold claim. Sections 2 and 3 are unchanged except the `0xE2158` correction in §3.3. Additional read-only inputs for Section 1: `F1FT-14F398-AG.block00.0x00902000.bin` (`Rec 13` at `0x9071B0`), [fpu.rs](/D:/FF3.5 firmware mods/_github_staging/IPMA/emulator/m32r_emu/src/fpu.rs), [cal_100pct_field_map.md](/D:/FF3.5 firmware mods/_github_staging/IPMA/docs/re/cal_100pct_field_map.md), [m32r_xcp_meas_debug.md](/D:/FF3.5 firmware mods/_github_staging/IPMA/docs/re/m32r_xcp_meas_debug.md), [m32r_uds_did_dtc_can.md](/D:/FF3.5 firmware mods/_github_staging/IPMA/docs/re/m32r_uds_did_dtc_can.md).

**Method note:** `0x81100..0x81590` and the other "init tables" are *code* (straight-line register pokes into a RAM shadow), not data tables. For the IC shadow I executed the init code `0x80F6C..0x81590` (mode-1 path of the dispatcher at `0x80F2C`, jump table `0xE2040[1] = 0x80F6C`) with a small instruction-level emulator over `host.lst` and dumped the resulting shadow RAM. All values below are emulator output cross-checked against individual listing lines.

---

## 1. TSR host application: `0x82D3A8` → `0x99DC8` task → `0x82D34C` → HS `0x1B5` (`0x24698`)

> **W2-M32R-TSR-FIX revision.** This section replaces the Wave-1 text. Three Wave-1 statements were wrong and are corrected here:
> 1. **`0xE89ED → 0xE8824` is not a TSR sign-ID table.** It is the `DE00[0:6] + DE02[13]` calibration **variant-selection** matrix (380 keys × 8 B → 38 rows × 12 B `arg0` vectors), proven in [cal_100pct_field_map.md §3](/D:/FF3.5 firmware mods/_github_staging/IPMA/docs/re/cal_100pct_field_map.md). See §1.3.
> 2. **`0xE2158` is not an HPI dispatch table.** It is the 28-entry `MEASFreezeData` virtual-address filter, proven in [m32r_xcp_meas_debug.md §2.2](/D:/FF3.5 firmware mods/_github_staging/IPMA/docs/re/m32r_xcp_meas_debug.md). See §1.1 and §3.3.
> 3. **The display confidence gate is not a fixed `0.7`.** It is a per-sign-class threshold from `Rec 13` (34 × `0.6`), looked up by `0x9AE88`. The only `0.7f` compare in the TSR code (`0x94434..0x94440`) belongs to an auxiliary counter, not to sign acceptance. See §1.6.
>
> 4. **`0xB3994` / `0x82D768` is not a TSR working state.** [VERIFIED] `0xB3994` (called only from `0x25564`) is the vehicle-configuration loader: its callee `0xB36C0` reads NVM blocks `0x117` and `0x119` through `0x8904C` into `0x82D768+0x1A8` (`0x000B36CC: ldi16 r4,#0x117`, `0x000B36EC: ldi16 r4,#0x119`) and runs the variant selection `0xB5AD8` → `0xAD1B4`; `0xB37FC` → `0xB4FB4` then publishes the configuration bytes. Its only FPU pair is `0x000B3BF4: itof r1,r0` / `0x000B3BF8: fsub r2,r2,r1` on `0x82D768+0x1F0`, unrelated to signs. The TSR code reaches this block only through the bytes `0x82D8DC..0x82D8EC` (`0x82D768+0x174..`): `0x82D8DE` (TSR enable source, §1.8.5) and `0x82D8DF` (fusion enable, §1.10). The real TSR working state is `0x82A008..0x82AFC4` plus `0x8058B4..0x805A4C` (§1.4).
>
> **FPU decode.** Every `.word 0xD…` in the listing was decoded with the rules of [fpu.rs](/D:/FF3.5 firmware mods/_github_staging/IPMA/emulator/m32r_emu/src/fpu.rs) (`fadd/fsub/fmul/fdiv/fcmp/fcmpe/itof/utof/ftoi`; `fcmpe rD,rA,rB` → `rD = -1/0/+1` for `A<B / A==B / A>B`). Float immediates are `seth`/`or3` pairs and are quoted with their IEEE value.

### 1.1 Ingress: DSP message `0x2010` (0x49C B) → RAM

[VERIFIED] The M32R dispatch record for message `0x2010` is at `0xD452C`:
`0x000D452C: 20 10 FF FF 00 01 45 FC 04 9C FF FF 30 00 FF FF` → id `0x2010`, handler `0x145FC`, payload len `0x049C`. `0x145FC` adds 36 (MSGQ/ACTL outer header) and calls the parser `0xB0E74` (`0x00014600: FE 02 72 1D  bl 0xB0E74`).

[VERIFIED] Parser `0xB0E74` copies fixed sub-blocks out of the message (all copies via `0xD291C` = bidirectional memcpy). The four TSR writers are called only from `0xB0E74` (`0xB0E98`, `0xB0EC4`, `0xB0ED0`, `0xB0EDC`):

| `0x2010` offset | size | handler | host RAM | content |
|---|---:|---|---|---|
| `+0x000` | `0x8C` | `0xB1920` | `0x82D040` (+valid `0x82D0CC`) | Lane Detection / LKA |
| **`+0x090`** | **`0x36C`** | **`0xB28A4`** (`0x000B28BC: 96 F0 03 6C  ldi16 r6,#0x36C`, `0x000B28C4: E4 82 D3 A8  ld24 r4,#0x82D3A8`) | **`0x82D3A8`** (+valid `0x82D714`) | **TSR result table** |
| `+0x400` | `0x10` | `0xB1994` | `0x82D0D0` | alignment words |
| `+0x414` | `0x08` | `0xB19F8` | `0x82D0E4` | alignment status |
| `+0x420` | `0x08` | `0xB0A2C` | `0x82CB54` | status |
| `+0x42C` | `0x08` | `0xB09F8` | `0x82CB60` | status |
| `+0x438` | `0x0C` | `0xB29EC` (`0x000B2A04: 66 0C … ldi8 r6,#12`) | `0x82D718` (valid `0x82D724`) | TSR aux block A (read back by `0xB2A28`) |
| `+0x448` | `0x1C` | `0xB2A5C` (`0x000B2A74: 66 1C … #28`) | `0x82D728` (valid `0x82D744`) | TSR aux block B — carries the **speed unit** (§1.4; read back by `0xB2A98`) |
| `+0x468` | `0x1C` | `0xB2ACC` (`0x000B2AE4: 66 1C … #28`) | `0x82D748` (valid `0x82D764`) | TSR aux block C (read back by `0xB2B08`) |

[VERIFIED] Trailer: `+0x488` echoed host sequence (checked vs `0x82CE44`), `+0x48C` marker `55AA55AA→AA55AA55` echo, `+0x490` inbound CRC echo (vs `0x82CE4C`), `+0x494` outgoing **CRC-32C over the 0x49C bytes** — host recomputes at `0x000B0E58: bl.l 0x000A8B40` (CRC core with table `0xE7278`, `0x000A8B44: ld24 r7,#0xE7278`). [VERIFIED] Table `0xE7278` is the reflected Castagnoli (poly `0x82F63B78`) lookup table; DSP mirror at `0x81108400`.

[VERIFIED] The TSR receive-prepare function `0xB2810` (called from `0xAC694`) memsets `0x82D3A8..0x82D768` (0x3C0 B) via `0xD3448` (`0x000B2818: 96 F0 03 C0  ldi16 r6,#0x3C0`), sets `*0x805EE0 = 0xEABA0` (sub-block descriptor), then loads/validates the three aux blocks through `0x891E0` (returns 0/9):
- `0x82D3A8+0x370 = 0x82D718`, id `0xBE` → valid flag at `+0x37C` (`0x000B2858: a0 48 03 7C  st r0,@(0x37C,r8)`)
- `0x82D3A8+0x380 = 0x82D728`, id `0xBF` → flag `+0x39C` (`0x000B287C`)
- `0x82D3A8+0x3A0 = 0x82D748`, id `0xC0` → flag `+0x3BC` (`0x000B2898`)

[VERIFIED] **Correction (Error 2):** `0xB29D8` is a `MEASFreezeData` call, not a message dispatch: `0x000B29DC: ld24 r4,#0xE8818` / `0x000B29E0: ld24 r5,#0x82D3A8` / `0x000B29E4: bl.l 0x00083088`. The `MEASInfo_t` descriptor at `0xE8818` is `{VA 0x800AA000, len 4}` (bytes `80 0A A0 00 00 00 00 04`). `0x8301C` matches `0x800AA000` against the VA-filter table `0xE2158` (entry 25, mask bit 23 of `0x805124`). It has no role in TSR reception.

### 1.2 TSR result-table layout (`0x82D3A8`, 0x36C B)

[VERIFIED] `0x36C = 4 + 8 × 0x6C + 8`: a u32 record count, eight 108-byte records, and two trailing u32 words. (The Wave-1 "`0xC` header" split was wrong.) Evidence: `0x93908` scans `rec = base + 4 + 108·i` for `i < *base` (`0x0009390C: ldi8 r1,#108`, `0x00093910: add3 r3,r5,#0x4`); `0x943C4` does the same with `cmpi r9,#8` as the cap; `0xA40DC` zeroes `+0x000` and `+0x364` and writes `2` to `+0x368` when the RTE valid flag `0x82D714` is not 1 (`0x000A4114: st r0,@(0x364,r9)`, `0x000A411C: st r0,@(0x368,r9)`).

| offset | type | meaning | evidence |
|---|---|---|---|
| `+0x000` | u32 | record count (0..8) | `0x93934`, `0x9445C` |
| `+0x004 + 108·i` | 108 B | sign record `i` | `0x9390C`, `0x943D0` |
| `+0x364` | u32 | word copied to the overtaking context when status ∈ {4,5,6} | `0x940C0..0x940FC` |
| `+0x368` | u32 | DSP TSR status (`2` = no valid result) | `0xA411C`, `0x99EEC`, `0x9A014` |

Per-record fields read by the host:

| record offset | type | meaning | evidence |
|---|---|---|---|
| `R+0x00` | s32 | track / object ID (`> 0` = used); lookup key | `0x93918: ld r1,@r1` / `bne r1,r4`; `0x943E0: blez` |
| `R+0x04` | s32 | state (`≥ 1` required) | `0x943E8..0x943EC` |
| `R+0x20` | s32 | **sign ID** (numeric code, §1.5) | `0x93924: ld r0,@(0x20,r2)`; `0xA1344: ld r4,@(0x20,r8)` → `0x9AE88` |
| `R+0x2C` | f32 | **sign confidence** | `0xA1350: ld fp,@(0x2C,r8)`; `0x9443C` |
| `R+0x64` | f32 | auxiliary float (compared with `1e-4`) | `0x94400..0x9440C` |
| `R+0x68` | s32 | auxiliary counter (compared with 10 / 20) | `0x943F4..0x94418` |

[HYPOTHESIS] `R+0x30` (supplementary-sign code) and `R+0x3C` (qualifier) from the Wave-1 table are consistent with the tracker's working copy (`0x829BF4` supplementary ID, `0x829BFC` supplementary confidence, §1.6) but the copy instruction from the raw record into that working copy sits in the tracker sub-tree (`0x9B054`) that was not walked instruction-by-instruction.

### 1.3 Correction (Error 1): `0xE89ED → 0xE8824` is the cal variant-selection matrix

[VERIFIED] `0xB5AD8` scans **380** 8-byte entries at `0xE89ED` (`{6-byte key, sub-index, row}`; first entry `02 01 01 02 01 11 00 00`, last `71 01 01 03 01 55 04 1B`), memcmp's 6 bytes (`0xD3408`, r6=6) then 1 byte, and takes `row = ldub(entry+7)` (`0x000B5B28: a8 9d 00 07`). It then copies 12 B from `0xE8824 + row·12` (`0x000B5B4C: e1 0e 88 24  ld24 r1,#0xE8824`). Table bounds: `0xE8824 + 38·12 = 0xE89EC`, `0xE89ED + 380·8 = 0xE95CD`.

[VERIFIED] The 6-byte key is `DE00[0:6]` and the sub-index is `DE02[13]`; the 12-byte row is the `arg0` vector that selects which of the 30 calibration records each family loads (column `arg0[0xA]` is `0` in every row → `TSR_HOST` always loads **`Rec 13`**). The full 38-row table and the key→row matrix are in [cal_100pct_field_map.md §3](/D:/FF3.5 firmware mods/_github_staging/IPMA/docs/re/cal_100pct_field_map.md); they are not repeated here. **None of these bytes are sign IDs, display classes or CAN codes.** The real sign-ID translation is code, not a ROM table — see §1.5 and §1.7.

### 1.4 Task structure, RAM map and inputs

[VERIFIED] The TSR host component is one init function and one cyclic function, both called only from `0xA7FB0`:

- **Init `0x99C88`**: memsets the work areas, calls the sub-inits (`0x96250`, `0x95548`, `0x93650`, `0x92224`), seeds `*0x82A00C = 0x1869F` (99 999 = "no variant loaded").
- **Cyclic `0x99DC8`**, in call order:

| step | call | purpose |
|---|---|---|
| 1 | `0xA3C94(0x82A010)` | build input struct `In` (0xB0 B): unit, speed, flags |
| 2 | `0xA3E80`, `0xA40CC`, `0xA40DC(0x82A0F8)`, `0xA5B94`, `0xA4128`, `0xA3B7C`, `0xA3B20` | vehicle dynamics (`0x82A0C0`), **TSR result copy `0x82A0F8`** (0x36C B, via `0xB28E0`), lane (`0x82A464`), feature flags |
| 3 | `0x9A414(P, In[0x20])` when `In[0x20] != *0x82A00C` | unpack `Rec 13` → parameter struct `P` (§1.4.1) |
| 4 | `0x96310(…)` when `*0x82ABD8 == 1`, else `0x96250` + `0xA31F8` | sign tracker / selection → `S` (`0x82AABC`, 88 B) |
| 5 | `0x936EC(0x82A0C0, result, In, 0x82AB14)`; skipped when `P.byte[0x80] != 0` (`cal+0x346`, stock 0) and `In[4] == 1` | overtaking-ban handler → `O` (`0x82AB14`) (§1.9) |
| 6 | `0xA3150` → `*0x82A008` → `0x9A204` | component state → RTE port `0xB2034` |
| 7 | `0xA4FD0(S, P, O, 0x82A0C0, In, Out)` | **display output builder** → `Out` (`0x82AC14`, 80 B) (§1.8) |
| 8 | `0x922D4`, `0xB264C(0x82AA80)`, `0x93580(0x82AA68)`, `0x93418(…, Out)` | **NAVI fusion** (§1.10) |
| 9 | `0xA5AD4(Out, P)` | publish `Out` → RTE `0x82D34C` (`0xB24A8`) and `0x82D280` (`0xB27D8`) (§1.11) |
| 10 | `0xA32E0`, `0xA2E94`, `0x94478`, `0x94568`, `0xA3BE0`, `0xA3C68`, `0x9683C` | diagnostics, DEM, auxiliary outputs |
| 11 | `0x9A280` | ten `MEASFreezeData` freezes, VA `0x20040000..0x20041600` (`In`, vehicle dynamics, lane, `S`, tracker and output blocks) |

[VERIFIED] Input struct `In` (`0x82A010`) fields that matter below, from `0xA3C94`:
- `In[4]` = **speed unit**: aux block B valid (`*0x82D744 == 1`) and `*(0x82D72C)` ∈ {1,3} → `0` (km/h); `== 2` → `1` (mph); otherwise `3` (`0x000A3D20..0x000A3D4C`).
- `In[0x40]`: aux block A valid and `*(0x82D71C)` = 1 → `2`, = 2 → `1`, else `0` (`0x000A3E08..0x000A3E3C`).
- `In[0x20]` = parameter-set index from `0xB1D5C` (`0x82B790+8`); it is the `0x9A414` argument and indexes the ROM tables `0xE4E7C`, `0xE50FC`, `0xE5124`. `In[0x24]` = its validity.

[VERIFIED] `0x82A0C0[0]` is vehicle speed in km/h (it is the operand of every distance integrator, §1.8.3).

#### 1.4.1 `Rec 13` → parameter struct `P` (`0x82A4B8`, 0x5B0 B)

[VERIFIED] `0x9A414` copies `Rec 13` (pointer `*0x82C224`) into `P`; the field map is in [cal_100pct_field_map.md §5](/D:/FF3.5 firmware mods/_github_staging/IPMA/docs/re/cal_100pct_field_map.md). Offsets used in this section (`cal+` = offset in `Rec 13`):

| `P` offset | source | stock | consumer |
|---|---|---|---|
| `P+0x014` f32 | ROM `0xE484C` | **60.0** (cycle time, ms) | `0x9E1CC`, `0xA669C` |
| `P+0x08C..0x113` f32[34] | `cal+0x000` | 34 × **0.6** | `0x9AE88` (§1.6) |
| `P+0x244` f32 | ROM `0xE5124[variant]` | **0.5** | supplementary-sign confidence gate (`0x950E0`, `0x96604`) |
| `P+0x268` u8 | `cal+0x2F8` | 0 | speed-dependent blanking enable (§1.8.5) |
| `P+0x26C` / `P+0x270` f32 | `cal+0x2F9` / `cal+0x2FA` (utof) | 60 / 50 | blanking hysteresis, km/h |
| `P+0x275` u8 | `cal+0x090` | 1 | same-type arbitration: 1 = keep higher value (§1.8.1) |
| `P+0x276..0x27B` u16[3] | `cal+0x098` | 5000 ×3 | phase timers, ms (§1.8.3) |
| `P+0x27C..0x283` u16[4] | `cal+0x09E` | 5000 ×4 | phase timers, ms (§1.8.3) |
| `P+0x284..0x3AB` f32[37][2] | `cal+0x0A8` | see §1.8.4 | persistence distances, km/h variant |
| `P+0x3AC..0x4D3` f32[37][2] | `cal+0x1D0` | see §1.8.4 | persistence distances, mph variant |
| `P+0x4D4` f32[13] / `P+0x508` u32[13] | `cal+0x310` / `cal+0x2FD` | §1.8.4 | overspeed distance / margin, km/h |
| `P+0x53C` f32[6] / `P+0x554` u32[6] | `cal+0x32A` / `cal+0x30A` | §1.8.4 | overspeed distance / margin, mph |
| `P+0x57C` u8 | `cal+0x337` | 3 | distance multiplier for flagged signs (§1.8.3) |
| `P+0x57D` u8 | `cal+0x336` | 0 | debug-byte enable (`== 68`) (§1.11) |
| `P+0x58C` f32 | immediate `0x3DCCCCCD` | 0.1 | `0x94540` |
| `P+0x598` f32 / `P+0x59C` u32 | immediates | 110.0 / 4 | `0x944B0`, `0x944DC` |

> **Unit correction for [cal_100pct_field_map.md](/D:/FF3.5 firmware mods/_github_staging/IPMA/docs/re/cal_100pct_field_map.md):** `tsr_max_dist_grp1_m` / `tsr_max_dist_grp2_m` (`cal+0x098`, `cal+0x09E`) are **time limits in milliseconds**, not distances. [VERIFIED] They are compared against a u16 accumulator that grows by `0xD28D0(P+0x14)` per cycle (`0x000A6690..0x000A66A8`) and, in the fusion, against a float accumulator that grows by the cycle time (`0x00093274..0x0009328C`). With `P+0x14 = 60.0`, stock `5000` = 5 s. [HYPOTHESIS] `0xD28D0` is the soft-float float→integer conversion helper (many callers; its entry extracts sign and exponent — `sra3 r1,r4,#31`, `sll3 r2,r4,#1`, `srli r2,#0x18` — but the body was not walked).

### 1.5 Sign-ID scheme (DSP class → host meaning)

[VERIFIED] Sign IDs are plain integers: German StVO sign number × 1000 + sub-code. All classification is done by compare chains in code; there is no ROM table. Every constant below is an `ld24` immediate in the named function.

**Main signs**

| ID (dec) | hex | meaning in code | evidence |
|---|---|---|---|
| `274505 … 274631` | `0x43049 … 0x430C7` | **speed limit**; value = `ID − 274500` if `ID % 5 == 0`, else `ID − 274501` | `0x947A4` (`0x43044` / `0x43045`) |
| `278505 … 278631` | `0x43FE9 … 0x44067` | **end of speed limit** (= limit ID + 4000 or + 4001) | `0x946E0`; `0x94A2C: add3 r0,r11,#0xFA0` |
| `278200`, `278201` | `0x43EB8/9` | end sign (class 2) | `0x946E0`, `0x9AF28` |
| `278300`, `278301` | `0x43F1C/D` | end sign (class 2) | `0x946E0`, `0x9AF00` |
| `282000`, `282001` | `0x44D90/1` | **end of all restrictions** (ends speed limit and overtaking ban) | `0x946E0`, `0x9381C` |
| `276000`, `276001` | `0x43620/1` | **no overtaking** (class 1) | `0x9381C` |
| `277000`, `277001` | `0x43A08/9` | no overtaking for trucks (class 3) | `0x9381C` |
| `280000`, `280001`, `280100`, `280101` | `0x445C0/1`, `0x44624/5` | **end of no-overtaking** (class 2) | `0x9381C` |
| `281000`, `281001` | `0x449A8/9` | end of truck no-overtaking (class 4) | `0x9381C` |
| `310` | `0x136` | special display value → treated as "no limit" (`0xFF`) | `0xA536C..0xA537C` |

[VERIFIED] Helper functions:
- `0x946E0(id)` → `1` speed limit, `2` end sign, `0` other.
- `0x94744(id)` → `1` if speed limit or end sign.
- `0x947A4(id)` → km/h (or mph) value, `0` if not a speed limit.
- `0x94660(id)` → `1` for the base ID (`% 5 == 0` / even), `2` for the `+1` variant.
- `0x947DC(id)` → ID with the `+1` variant removed.
- `0x9381C(id)` → overtaking class 0..4 (table above); `0x93898(id)` → 1 if any overtaking-related ID.

[HYPOTHESIS] The `+1` ID variant (odd IDs) is a second physical rendering of the same sign (for example a variable-message sign); the code only proves that it is a distinct class with its own confidence threshold (§1.6).

**Supplementary signs** (IDs `100000 + n`)

[VERIFIED] `0x950E0(id, conf, P)` returns the supplementary class, or `0` when `conf < P+0x244` (0.5):

| ID (dec) | hex | class |
|---|---|---:|
| `100000`, `100100` | `0x186A0`, `0x18704` | 11 |
| `100010`, `100020`, `100600`, `100601`, `104810` | `0x186AA`, `0x186B4`, `0x188F8`, `0x188F9`, `0x1996A` | 1 |
| `100400` | `0x18830` | 12 |
| `101022`, `101023` | `0x18A7E`, `0x18A7F` | 0 (ignored) |
| `104030`, `104230`, `104231`, `104233` | `0x1965E`, `0x19726`, `0x19727`, `0x19729` | 5 |
| `104610`, `104811`, `104812`, `104913` | `0x198A2`, `0x1996B`, `0x1996C`, `0x199D1` | 9 |
| `105235` | `0x19B13` | 8 |
| `105236` | `0x19B14` | 2 |
| `105237` | `0x19B15` | 4 |
| `105238` | `0x19B16` | 3 |

[VERIFIED] The same 22 IDs form the ROM list `0xE3FD4` (22 × u32, copied to the stack by `0x951C0`, which ranks two supplementary IDs by list position) and the per-ID enable-mask test in `0x94F48`.

[VERIFIED] `0x94B60` remaps a tracker class to the class stored in `S`: `2→5, 3→2, 4→3, 5→4, 6→11, 7→1, 8→6, 9→8, 10→9, 11→10, 12→11`, anything else `→1`. [HYPOTHESIS] Its input is the tracker's own enumeration; that it is the `0x950E0` output is not proven (the two are joined inside the unwalked tracker).

### 1.6 Confidence thresholds — `0.6` per class from `Rec 13`

[VERIFIED] `0x9AE88(id, P)` returns the acceptance threshold for a sign ID. The 34 floats of `cal+0x000` map as follows (all stock `0.6`, `0x3F19999A`):

| `P` offset | `cal` index | applies to |
|---|---:|---|
| `P+0x8C + 4·k`, `k = 0..26` | 0..26 | speed limits `10 + 5·k` km/h, i.e. 10..140 (`0x9AF40..0x9AF70`: value from `0x947A4`, range check `cmpi #10` / `cmpi #141`, index `(v−10)/5`) |
| `P+0xF8` | 27 | `278200` |
| `P+0xFC` | 28 | `278300` and the even end-of-limit IDs in `278505..278631` (`0x9AF00..0x9AF20`) |
| `P+0x100` | 29 | `276000` no overtaking |
| `P+0x104` | 30 | `280000`, `280100` end of no-overtaking |
| `P+0x108` | 31 | `282000` end of all restrictions |
| `P+0x10C` | 32 | **any odd ID** — all `+1` variants, whatever the sign (tested first: `0x0009AE94: ldi8 r1,#2` / `rem r0,r1`) |
| `P+0x110` | 33 | not read by `0x9AE88` |

Speed limits below 10 or above 140, and every even ID not listed (for example `277000`, `281000`), get threshold `0` (`0x0009AF74: ldi8 r9,#0`), i.e. they always pass. `P+0x100` (`cal+0x74`) is also copied into the overtaking config (`0x000937B4`, §1.9).

[VERIFIED] The two compare sites (both "accept if `conf ≥ threshold`"):
- **Raw DSP records**, tracker `0xA11A4`: `0x000A1344: ld r4,@(0x20,r8)` (sign ID) → `0x000A134C: bl.l 0x9AE88` → `0x000A1350: ld fp,@(0x2C,r8)` (confidence) → `0x000A1354: fcmpe r0,r13,r0` → `0x000A1358: bltz r0,0xA1380` (reject when `conf < thr`).
- **Selected candidate**, `0x96310`: `0x000965CC: ld r4,@0x829BF0` → `0x000965D8: bl.l 0x9AE88` → `0x000965E0: ld r1,@0x829BF8` → `0x000965E4: fcmpe r0,r1,r0` → `0x000965E8: bltz r0,0x9663C`. On accept it stores the value `0x947A4(id)` to `S+0x50` and the supplementary ID to `S+0x54` only if its confidence `*0x829BFC ≥ P+0x244` (`0x00096600..0x00096624`).

[VERIFIED] **Where `0.7` really is:** `0x943C4` (called from `0x94478`) is the only place in the TSR range that loads `0x3F333333`: `0x00094434: seth r0,#0x3F33` / `or3 r0,r0,#0x3333` / `0x0009443C: ld r1,@(0xC,r5)` (`r5 = R+0x20`, so `R+0x2C`) / `0x00094440: fcmpe r0,r1,r0` / `bltz`. Its other conditions are `R+0x00 > 0`, `R+0x04 ≥ 1`, (`R+0x68 ≥ 10` and `R+0x64 > 1e-4`) or `R+0x68 ≥ 20`, and **`R+0x20 % 1000 ≥ 990`** (`0x00094420: ldi16 r1,#0x3E8` / `rem` / `cmpi r0,#990`). It registers the track ID in an 8-entry ring (`0x8294B0`, `0x9436C`) and on a new ID multiplies an accumulator by `P+0x58C` (0.1). It never gates a displayed sign. The Wave-1 "`% 1000` → km/h" reading was also wrong: the km/h value is `ID − 274500` (§1.5).

[HYPOTHESIS] Sub-codes `990..999` are the DSP's "detected but unclassified" IDs; `0x94478` is a classification-quality statistic.

### 1.7 From tracker output `S` to the two display slots

[VERIFIED] `0x97EE8` (end of `0x96310`) fills the selected-sign struct `S` (`0x82AABC`):

| `S` offset | meaning | evidence |
|---|---|---|
| `S+0x00` | tracker status (1/3/5 → `Out` status 2, anything else → 4) | `0xA50A8..0xA50E4` |
| `S+0x04`, `S+0x08` | per-candidate state, copied from the slot tracker `+0x10` (4 / 5 are counted in `Out+0x38`) | `0x98114→0x98118`, `0xA59C4..0xA59DC` |
| `S+0x0C`, `S+0x10` | candidate 0 / 1 **value** = `0x947A4(id)`, `id` = slot tracker `+0x18` (36-byte entries at `0x829D3C`) | `0x9811C..0x98128`, `0x9857C..0x98584` |
| `S+0x14`, `S+0x18` | candidate 0 / 1 supplementary class = `0x94B60(slot tracker +0x1C)` | `0x98508..0x98518`, `0x98718→0x98720` |
| `S+0x20` u8, `S+0x24`, `S+0x28` | flag and the two newest sign IDs (`0x8294D0`, `0x8294D4`), stored when either is an end sign (`0x946E0 == 2`) | `0x97F28..0x97F58`, `0xA6780..0xA67A4` |
| `S+0x3C`, `S+0x40` | candidate 0 / 1 slot tracker `+0x04` (f32; compared as a distance stamp by `0xA7180`) | `0x98134→0x98138`, `0x98594→0x98598` |
| `S+0x4C` | common word copied to both slots | `0xA72C4` |
| `S+0x50`, `S+0x54` | value / supplementary ID of the state-26/27 path (§1.6) | `0x965FC`, `0x96624` |

[VERIFIED] `0xA7220(slots, S, P)` turns the two candidates into two 24-byte slot records (`slot[0]` → CAN `b6`, `slot[1]` → CAN `b7`; ROM defaults from `0xE70B4`):

1. **Type** per candidate from its supplementary class: classes `{2,3,4,5,6,8,9,10}` → type 1 (conditional); `{0,1,11,32}` → type 0 (unconditional); any other class leaves the default 0 (`0x000A7234..0x000A7294`).
2. `slot.flags(+0x10) = class & 0xE0`, `slot(+0x14) = S+0x4C`, `slot.evt(+0x0C) = 1`.
3. **Routing** (`0x000A72D4..0x000A73E8`):
   - types differ: the unconditional candidate goes to `slot[0]`, the conditional one to `slot[1]` (swapped if candidate 0 is the conditional one);
   - both unconditional: only `slot[0]` is filled, with the **higher** value if `P+0x275 == 1` (stock) or the lower if `0`; `slot[1]` is cleared;
   - both conditional: only `slot[1]` is filled by the same rule; `slot[0]` is cleared.

So `b6` is always an unconditional limit and `b7` always a limit with a qualifying supplementary sign.

### 1.8 Display output builder `0xA4FD0`

[VERIFIED] `Out` (`0x82AC14`) is assembled from three stack groups initialised from ROM: group A `0xE7088` = `{0xFF, 2, 1, 0}`, group B `0xE7098` = `{0xFC, 2, 1, 0}`, group C `0xE70A8` = `{0, 2, 1}`. These defaults are what is published whenever processing is skipped.

Persistent per-slot state lives at `0x8059F0 + 32·slot`: `+0x00` last value, `+0x04` u8 "end shown" latch, `+0x0C` type, `+0x10` distance stamp, `+0x14` u16 phase timer, `+0x18` f32 distance, `+0x1C` **lifecycle state**. Group C uses `0x805A30` (last `O` state), `0x805A34`, `0x805A38`, `0x805A3C` (timer), `0x805A40` (distance), `0x805A44` (lifecycle state).

#### 1.8.1 Status word

[VERIFIED] `status = 2` when `S+0x00` ∈ {1,3,5}, else `4` (`0x000A50A8..0x000A50E4`); the slot loop runs only for status 1 or 2. `status` becomes `Out+0x00`. The fusion later rewrites it to `1` when it runs (§1.10). Blanking case (a) below sets it to `0`.

#### 1.8.2 Events and the value sentinel

[VERIFIED] Per slot, `0xA7180` derives an event from the new slot record and the stored state: `1` = same sign continues, `3` = same sign (same value, same type, lifecycle ≠ 0) detected again, `4` = new sign.

[VERIFIED] Value byte (`0x000A5364..0x000A53A0`): slot value `0` → **`0xFF`** for `slot[0]`, **`0xFC`** for `slot[1]`; value `310` (`0x136`) → `0xFF`; otherwise the value itself.

[VERIFIED] **End of restriction `0xFB`** (`0x000A53A4..0x000A53DC`): when `0xA673C` returns 1 the value byte becomes `0xFB` and the slot type is taken from the stored state. `0xA673C` returns 1 when
- the event is not 4 and the "end shown" latch is set, or
- the event is 4, the stored lifecycle ≠ 0, the stored distance > 0, the new slot value is `0`, `S+0x20 == 1`, and `0x946E0(S+0x24) == 2` or `0x946E0(S+0x28) == 2` (an end sign, §1.5).

`0xFB` is cancelled (lifecycle forced to 0) if the latch is not yet set and the previously stored value was `0`, `0xFC` or `0xFF` (`0x000A5408..0x000A5458`), so an end indication only follows a real limit. The latch is `value == 0xFB && lifecycle ≠ 0` (`0x000A555C..0x000A5598`).

#### 1.8.3 Lifecycle state machine `0xA6564`

[VERIFIED] Arguments: slot record, state pointer, timer pointer, distance pointer, event, speed pointer, `In`, `P`, mode. The mode selects the limits:

| mode | used for | timer limit `T` | `min` / `max` distance |
|---:|---|---|---|
| 0 | speed limit shown | `P+0x27C` (5000) | `0x9AF84(value, 0/1)` (§1.8.4); both × `P+0x57C` (3) when the slot flag bit is set (`0x000A662C..0x000A6640`) |
| 1 (4 takes the same branch; no caller passes it) | `0xFB` end-of-limit shown | `P+0x276` (5000) | 0 / 0 |
| 2 | overtaking ban | `P+0x282` (5000) | table row 36: `P+0x3A4` / `P+0x3A8` (km/h) or `P+0x4CC` / `P+0x4D0` (mph) = **1100 / 2200 m** |
| 3 | end of overtaking ban | `P+0x278` (5000) | 0 / 0 |

Per-cycle distance step, `0x9E1CC`: `step = (speed / 3.6) × (P+0x14 × 0.001)` (`0x40666666` = 3.6, `0x3A83126F` = 0.001).

Transitions (`0x000A6654..0x000A6728`):

| event | action |
|---|---|
| 4 (new) | timer = 0, distance = 0, state = **3** if `T ≠ 0` else 2 |
| 2 | timer = `T`, distance = 0, state = **2** |
| 3 (seen again) | distance = 0, then as event 1 |
| 1 (continue), state ≠ 0, `timer < T` | timer += cycle, distance += step, state = **3** |
| 1, state ≠ 0, `timer ≥ T`, `distance ≥ max` | timer = 0, distance = 0, state = **0** (expired) |
| 1, state ≠ 0, `timer ≥ T`, `distance < max` | distance += step; state = **2** if `distance < min`, else **1** |
| anything else, or state = 0 | timer = 0, distance = 0, state = 0 |

So a sign is "new" for 5 s (state 3), "recent" until `min` metres (state 2), "aged" until `max` metres (state 1), then expires. An end-of-limit or end-of-ban indication has `max = 0`, so it expires as soon as its 5 s timer ends.

[VERIFIED] **Overspeed shortcut `0xA6338`** (runs after `0xA6564` for each speed slot): with `idx = (value + 5)/10 − 1`, when the event is 1 and the state is 2 or 3 and the vehicle speed exceeds `value + margin[idx]` (mph: `(value + margin[idx]) × 1.609344`, `0x3FCDFEFC`), an accumulator (`0x82B6F4 + 4·slot`) integrates distance; once it exceeds `curve[idx]` and the state is 2, the state is forced to **1**, the distance is set to `min` (rescaled with `P+0x57C` when the slot flag bit is set), and the timer to `P+0x27C` (`0x000A64B0..0x000A6508`). Below the speed threshold the accumulator is cleared. Valid `idx`: 0..12 (km/h), 0..5 (mph).

[VERIFIED] The slot flag bit tested by `btst #0x2` (`0x000A6630`, `0x000A64D4`) is mask `0x20`: M32R numbers bit 0 as the MSB of the low byte (`mask = 0x80 >> n`, as decoded in [cpu.rs:793](/D:/FF3.5 firmware mods/_github_staging/IPMA/emulator/m32r_emu/src/cpu.rs:793)). The flag word is `class & 0xE0` (`0x000A72BC`), so the bit is set exactly for supplementary class **32**: such signs get their `min` / `max` distances multiplied by `P+0x57C` (3).

#### 1.8.4 Persistence tables — exact lookup and stock values

[VERIFIED] `0x9AF84(value, col, In, P)`: returns `0` unless `5 ≤ value ≤ 180`; row `= (value − 5) / 5` (0..35); table `P+0x3AC` if `In[4] == 1` (mph) else `P+0x284`; result `= table[row][col]`, `col 0 = min`, `col 1 = max` (`0x0009AF88..0x0009AFD0`). Row 36 is never reached by a speed value; it is the overtaking-ban row (mode 2 above).

Stock `Rec 13` values, metres, `min / max` (read from `F1FT-14F398-AG` at `0x9071B0 + 0xA8` and `+ 0x1D0`):

| value | km/h table | mph table | | value | km/h table | mph table |
|---:|---|---|---|---:|---|---|
| 5 | 100 / 200 | 100 / 200 | | 75 | 800 / 1600 | 800 / 1600 |
| 10 | 100 / 200 | 100 / 200 | | 80 | 1100 / 2200 | 1100 / 2200 |
| 15 | 100 / 200 | 200 / 400 | | 85 | 1100 / 2200 | 1100 / 2200 |
| 20 | 200 / 400 | 200 / 400 | | 90 | 1300 / 2600 | 1300 / 2600 |
| 25 | 200 / 400 | 300 / 600 | | 95 | 1300 / 2600 | 1300 / 2600 |
| 30 | 200 / 400 | 600 / 1200 | | 100 | 1500 / 4500 | 1500 / 4500 |
| 35 | 200 / 400 | 600 / 1200 | | 105 | 1500 / 4500 | 1500 / 4500 |
| 40 | 300 / 600 | 700 / 1400 | | 110 | 2200 / 6600 | 2200 / 6600 |
| 45 | 300 / 600 | 800 / 1600 | | 115 | 2200 / 6600 | 2200 / 6600 |
| 50 | 600 / 1200 | 1300 / 2600 | | 120 | 2400 / 7200 | 2400 / 7200 |
| 55 | 600 / 1200 | 1300 / 2600 | | 125 | 2400 / 7200 | 2400 / 7200 |
| 60 | 700 / 1400 | 1500 / 4500 | | 130 | 2600 / 7800 | 2600 / 7800 |
| 65 | 700 / 1400 | 1700 / 5100 | | 135 | 2600 / 7800 | 2600 / 7800 |
| 70 | 800 / 1600 | 2000 / 6000 | | 140..180 | 2800 / 8400 | 2800 / 8400 |

Row 36 (overtaking ban): `1100 / 2200` in both tables.

Overspeed shortcut tables (`cal+0x2FD`, `+0x310`, `+0x30A`, `+0x32A`):

| unit | value for `idx` 0.. | margin | distance (m) |
|---|---|---|---|
| km/h | 10, 20, …, 130 | 20, 20, 20, 20, 25, 25, 30, 30, 30, 30, 30, 30, 30 | 50, 50, 75, 100, 150, 250, 300, 300, 350, 500, 600, 700, 800 |
| mph | 10, 20, …, 60 | 10, 15, 15, 20, 20, 20 | 50, 150, 200, 300, 500, 700 |

#### 1.8.5 Lifecycle → CAN code, and blanking

[VERIFIED] Lifecycle state → group field `+4` (`0x000A54BC..0x000A551C`, same mapping for group C at `0x000A5758..0x000A5790`):

| state | CAN lifecycle | extra |
|---:|---:|---|
| 3 (new) | **0** | |
| 2 (recent) | **1** | |
| 1 (aged) | **2** | |
| 0 (none / expired) | **2** | speed slots: value byte forced to **`0xFC`**; group C: code forced to 0 |

Group field `+8` is always `1`; field `+0xC` is the slot type (1 = conditional).

[VERIFIED] Blanking, in this order (`0x000A5864..0x000A59BC`):
- **(a) feature off:** `*0x82D38C == 0`, or its status `*0x82D390` ∉ {1,3} → A = `{0xFF,2,1,0}`, B = `{0xFC,2,1,0}`, C = `{0,2,1}`, status = 0, lifecycle states cleared. `0x82D38C` is written by `0xB25D0` from Vector COM RX signal 51 (`0x22B94`) and from config byte `0x82D8DE` (`0xB5090..0xB50BC`).
- **(b) speed-dependent:** `P+0x268 == 1` and the hysteresis flag `0x82BBF8` is clear (set when speed > `P+0x26C`, cleared when speed < `P+0x270`) → same blank values, status = 2, `Out+0x34 = 8`. Disabled in stock (`cal+0x2F8 = 0`).
- **(c) system status:** `0xB04CC` status ∈ {2,3,5,6,7} (7 is substituted when its valid word ≠ 1) → A = `{0xFF,2,1,0}`, B = **`{0xFF,2,1,0}`**, C = `{0,2,1}`.

[VERIFIED] `Out+0x24` = unit: `In[4] == 1` → `1`, `== 0` → `0`, else `2` (`0x000A57E4..0x000A5808`). `Out+0x38` = number of candidates with `S` state 4/5 and value in 5..130 (`0x000A59C4..0x000A5A10`).

### 1.9 Overtaking ban

[VERIFIED] `0x93E74` classifies up to five overtaking candidates (32-byte entries from `0x8292D0 + 0x18`; entry `+4` sign ID, `+8` supplementary ID, `+0x10` supplementary confidence, `+0x1C` state). It runs when any entry has state 2 and reduces them with `0x9381C` by priority:

| priority | sign class present | result class (`0x829490`) | variant (`0x829494`) |
|---:|---|---:|---|
| 1 | 1 — no overtaking (`276000/1`) | 1 | 2 if a supplementary sign qualifies, else 1 |
| 2 | 2 — end (`280000/1`, `280100/1`, `282000/1`) | 2 | 2 if a supplementary sign qualifies, else 1 |
| 3 | 3 — truck ban (`277000/1`) | 3 | 1 |
| 4 | 4 — end of truck ban (`281000/1`) | 4 | 1 |

A supplementary sign qualifies when its confidence ≥ `cfg+0x18` (0.5, `0x000937BC: seth r1,#0x3F00`) and its ID is not `−1`, `0` or `101022` (`0x00093F3C..0x00093F68`). The result is published `cfg.byte[4] = 2` cycles after the detection, via counter `0x8294AC` (`0x00093790`, `0x00094100..0x00094164`). [HYPOTHESIS] The manoeuvre meaning of the `0x8293B8` flags (turn / junction) is not proven.

[VERIFIED] `0x94190` is the ban state machine on `O = {state, variant, distance}` (`0x829388` → copied to `0x82AB14` by `0x936EC`):

| trigger | new `O.state` |
|---|---:|
| new class-1 result | **3** (ban active), variant from the result |
| new class-2 result | **2** (end sign passed) |
| `O.distance > 3000 m` (`0x00093794: 0x453B8000`), or new class-3 / class-4 result, or the context flags `0x8293B8+0xD0` / `+0xD1` (maintained by `0xA34BC` / `0xA37C4`) combined with tracker flags `0x829FEC`, `0x829FFC`, `0x829FFD` and `cal+0x342` (`0x000941BC..0x00094200`) | **1** (no ban) |
| no trigger, state 2 or 3 | unchanged; distance integrates (`speed/3.6 × dt × 0.001`), capped at 10 000 m (`0x461C4000`) |
| no trigger, state 1 | 1 |

A truck-only sign (class 3/4) therefore never sets the car ban; it clears it.

[VERIFIED] `0xA4FD0` converts `O` to group C (`0x000A5664..0x000A56CC`), only when `*0x82B724 == 2` (third event-source word of the `0x82B6FC` context, written by the unwalked `0xA6A48`): `O.state 3` → code **1** (variant ≠ 2) or **2** (variant = 2); `O.state 2` → code **3**; states 0/1 → code **0**. The lifecycle runs through `0xA6564` with mode 2 (state 3: 5 s new phase, then 1100 / 2200 m) or mode 3 (state 2: 5 s only). When the lifecycle state is 0 the code is forced to 0.

### 1.10 NAVI / map fusion

#### 1.10.1 Inputs

[VERIFIED] HS `0x17E` (COM RX PDU 11) delivers four signals whose RX indications clear four flag bits of the `0x17E` timeout word (`bclr #0..#3` on byte `0x80795C`, masks `0x80..0x10`) and store into the RTE block at `0x82D394` (shared valid word `0x82D3A4`). The mapping of `0x80795C` to `0x17E` is from [m32r_uds_did_dtc_can.md §6](/D:/FF3.5 firmware mods/_github_staging/IPMA/docs/re/m32r_uds_did_dtc_can.md):

| COM signal | RX indication | RTE writer | RAM | used by the fusion as |
|---:|---|---|---|---|
| 50 | `0x22B34` | `0xB270C` | `0x82D394` | **map speed-limit code** (`C+0`) |
| 49 | `0x22B64` | `0xB2758` | `0x82D398` | `C+4`, tested for 1 / 2 (unit selector when `cfg.byte[0x11] == 2`) |
| 48 | `0x22B04` | `0xB26C0` | `0x82D39C` | not read by `0x92388` |
| 47 | `0x22AD4` | `0xB2674` | `0x82D3A0` | not read by `0x92388` |

The task reads the 20-byte block with `0xB264C` into `0x82AA80`.

[VERIFIED] **Map code → km/h**, jump table `0xE3F5C` (30 entries) in `0x922E4`:

| code | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| value | 0 | 5 | 7 | 10 | 15 | 20 | 25 | 30 | 35 | 40 | 45 | 50 | 55 | 60 | 65 |

| code | 15 | 16 | 17 | 18 | 19 | 20 | 21 | 22 | 23 | 24 | 25 | 26 | 27 | 28 | 29 | ≥ 30 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| value | 70 | 75 | 80 | 85 | 90 | 95 | 100 | 105 | 110 | 115 | 120 | 130 | 140 | 150 | 160 | `0xFF` |

Codes `0` and `31` are treated as "no map limit" throughout `0x92388` (`beqz` / `ldi8 #31` pairs, e.g. `0x00092664..0x00092670`).

[VERIFIED] Fusion config `0x82AA68` (24 B) from `0x93580`:

| offset | source | stock |
|---|---|---|
| `+0x00` u8 | config byte `0x82D8DF` (15-byte block `0x82D8DC` via `0xB38C4`; `0` when its valid word `0x82D8EC ≠ 1`) | car-dependent |
| `+0x01` u8 | `cal+0x347` | 1 |
| `+0x04` f32 | `cal+0x348` | 1.0 |
| `+0x08`, `+0x0A`, `+0x0C`, `+0x0E` u16 | `cal+0x34C`, `+0x34E`, `+0x350`, `+0x352` | 50, 10, 500, 50 |
| `+0x10..0x14` u8 | `cal+0x354..0x358` | 1, 1, 0, 0, 70 |
| `+0x16` u16 | `cal+0x09E` | 5000 |

[VERIFIED] The second input `N` (`0x8292A8`, 40 B, written by `0x92264` from `0xA5F24`): `N+0x1C` = cycle time (ms), `N+0x20` = vehicle speed (km/h). Fusion distance step = `N+0x1C × N+0x20 / 3600` (`0x00093440..0x00093450`, `0x45610000` = 3600).

#### 1.10.2 Rules proven

[VERIFIED] **Master gate** (`0x000923DC..0x000923F8`): the fusion body runs only when `cfg.byte[0] == 1` **and** `Out` status is neither `0` nor `4`. Otherwise `Out` is published unchanged (camera only). When it runs it sets `Out` status to **1** (`0x000923FC`).

[VERIFIED] **Map-code debounce** (`0x93418`): three distance accumulators advance by the step every cycle — `0x8058D4`, `0x8058D8` (distance since the raw code last changed) and `0x8058DC` (distance since `N+0x24` was last non-zero). When the raw code changes, `0x8058D4` is reset if `0x8058DC < cfg+0x0E` (50 m), otherwise `0x8058D8` is reset (`0x00093464..0x000934A4`). The new code is adopted into `0x8058F6` on the cycle where `0x8058D4` crosses `cfg+0x0A − 1` (9 m) or where `0x8058D8` (tested with a two-step look-ahead) crosses `cfg+0x08 − 1` (49 m) (`0x000934A8..0x00093514`). The adopted code replaces `C+0` before `0x92388` runs. `0x93418` also hands `0x92388` a config copy with `+0x08` overwritten to `1` (`0x00093564..0x0009356C`), so inside `0x92388` every `cfg+0x08` term is 1, not 50.

[VERIFIED] **Low-speed plausibility override** (`0x00092854..0x00092930`, applied at `0x00092E98..0x00092EC4`): active when `cfg.byte[0x14] ≠ 0`, the vehicle speed is **below** `cfg.byte[0x14]` (70 km/h; `0x0009286C: fcmpe r3,r11,r3` / `blez`) and the map code is > 0. The unit comes from `Out+0x24` when `cfg.byte[0x11] == 1` (stock) or from `C+4` (1 = km/h, 2 = mph) when it is `2`. If the map value is ≤ 50 and the selected slot shows 101..249 (km/h), or the map value is ≤ 30 and the slot shows 61..249 (mph), the slot value is **replaced by the map value**, unless the cycle's decision word is `2`.

[VERIFIED] **Reason codes.** Each fusion decision writes a code to `Out+0x44 + 4·slot`: `103`, `104`, `105`, `106`, `107`, `108`, `110`, `111` (`0x92AAC`, `0x92B44`, `0x92AF4`, `0x92BE8`, `0x92580`/`0x92A08`, `0x92CC0`, `0x92D20`, `0x92DA0`). Decisions are delayed by distance timers `0x8058B4`, `0x8058B8`, `0x8058BC`, `0x8058C4` (each advances by the step once non-zero) and compared with `cfg+0x08`, `cfg+0x0C` (500 m, `0x00092E48`) and `cfg+0x0E` (50 m, `0x00092FA0`). `cfg.byte[1]` (`cal+0x347`) selects between the code-`105` path (`== 1`, stock) and the code-`104` path (`== 2`) (`0x00092AB4`, `0x00092B1C`).

[VERIFIED] **Map-value substitution by mode** (`0x00092E6C..0x00092E94`): when the map mode byte `0x8058E4` is non-zero, the map km/h is written into the secondary value (`Out+0x14`), or into the primary value (`Out+0x04`) when the mode is `13`. An active mode is re-evaluated every cycle at `0x000926E8..0x000927B0`: it becomes `13` only if the map code is valid, `N+0x00 ≠ 0` and the primary value is `0xFB`; in every other case it is cleared to 0 (the intermediate values `10` and `11` only select which timer is armed). A mode is entered at `0x00092624..0x000926E4` with value `7`, `2`, `3` or `1`; the entry test requires primary value < 251, `Out+0x10 == 1`, `N+0x14 == 0`, `N+0x04 == 0`, a valid map code, primary value < map value and `Out+0x28 == 0`.

[VERIFIED] **Fused "new" phase** (`0x00093264..0x00093338`): per slot, an accumulator (`0x8058C8 + 4·slot`) adds the cycle time; while it is below `cfg+0x16` (5000 ms) the slot lifecycle is forced to `0`; after that a lifecycle `0` on a value other than `0xFB` becomes `1`.

[VERIFIED] **Final normalisation** (`0x0009335C..0x000933B8`): primary value `0` or ≥ 254 → lifecycle 2; secondary value `0` or ≥ 254 → value `0xFC`, lifecycle 2; either value equal to `0xFC` → lifecycle 2.

[HYPOTHESIS] The meaning of each reason code and of map modes 1, 2, 3 and 7 is not pinned. The branches of `0x92388` are decoded instruction-by-instruction, but their per-slot inputs `N+0x00..0x1B` come from `0xA5F24`, which was not walked, so the conditions cannot yet be stated in terms of signs. One consequence to check: `0xA7220` always leaves the primary slot with type 0, so the mode-entry test `Out+0x10 == 1` can only be satisfied through a path not yet identified.

[VERIFIED] GPS latitude/longitude is not an input of `0x92388` or `0x93418`: the only map inputs they read are the `0x17E` signals in `0x82D394` / `0x82D398`.

### 1.11 RTE output block `0x82D34C` and HS `0x1B5` packing

[VERIFIED] `0xA5AD4` copies `Out` into a 0x3C-byte struct `T` and publishes it with `0xB24A8(T, 1)` → `0x82D34C..0x82D387`, valid word `0x82D388`. `T+0x38` is a debug byte: `0xA5DE8(P)` when `P+0x57D == 68`, else `0` (stock: `0`). The same three groups go to `0x82D280` (44 B) via `0xB27D8`. `0xB4FB4` (called from `0xB3154` / `0xB383C`) is a second writer: it reads `T` back, replaces `T+0x00` with config byte `0x82D8DF` and republishes it (`0x000B50C0..0x000B50E0`).

[VERIFIED] HS `0x1B5` builder `0x24698` (called from `0x24670`; PDU buffer `0x807C4C`, TX config `0xD4D38`, 20 ms) reads `T` with `0xB256C` (frame offset `sp+0x64`, valid at `sp+0x60`) and the TSR function state `*0x82D33C` with `0xB23D0` (`sp+0x54`; written by `0x12898` through `0xB239C`). Only two values are tested: `1` enables the TSR fields, `4` forces status 0 and unit 2. Let **G** = (`*0x82D388 == 1` and `*0x82D33C == 1`). Each signal is staged in `0x8079C4` and written with `0x2A120(signal, 0x8079C4)`:

| COM sig | CAN bits | source when G | value when not G | call site |
|---:|---|---|---|---|
| 114 | `b6` (8) | `T+0x04` primary value; `0` is replaced by `0xFF` | **`0xFF`** | `0x24B9C` |
| 111 | `b5[6:5]` | `T+0x08` primary lifecycle | `2` | `0x24B54` |
| 113 | `b3[2]` | `T+0x0C` (always 1) | `1` | `0x2494C` |
| 112 | `b3[3]` | `T+0x10` primary type (1 = conditional) | `0` | `0x24980` |
| 118 | `b7` (8) | `T+0x14` secondary value; `0` is replaced by `0xFC` | **`0xFC`** | `0x24BE4` |
| 115 | `b4[1:0]` | `T+0x18` secondary lifecycle | `2` | `0x24A50` |
| 117 | `b3[4]` | `T+0x1C` (always 1) | `1` | `0x249B4` |
| 116 | `b3[5]` | `T+0x20` secondary type | `0` | `0x249E8` |
| 108 | `b5[2:0]` | `T+0x28` overtaking code (0 none, 1 ban, 2 ban with supplementary sign, 3 end of ban) | `0` | `0x24B20` |
| 107 | `b4[3:2]` | `T+0x2C` overtaking lifecycle | `2` | `0x24A84` |
| 109 | `b3[6]` | `T+0x30` (always 1) | `1` | `0x24A1C` |
| 110 | `b0[7:4]` | `T+0x34` (0, or 8 in blanking case (b)) | `0` | `0x247A8` |

Signals with their own gating:

| COM sig | CAN bits | rule | call site |
|---:|---|---|---|
| 119 | `b2[4:3]` **speed unit** | `T` valid and state = 4 → `2`; `T` valid otherwise → `T+0x24` (0 km/h, 1 mph, 2 unknown); `T` invalid but aux block B valid → `*0x82D72C`: 1 → `0`, 2 → `1`, else `2`; else `T+0x24` | `0x248D8` |
| 106 | `b2[2:0]` **TSR status** | `T` valid: `0` if state = 4, else `T+0x00` (0 = blanking case (a), 1 = fusion ran, 2 = tracker running, 4 = tracker not running; or the config byte written by `0xB4FB4`); `T` invalid: via `0xB4F80` / `0xB25A0` fallback | `0x24870` |
| 105 | `b1[4:0]` | `T+0x38` debug byte when `T` valid and state ≠ 4, else `0` | `0x247DC` |

The remaining `0x1B5` signals (87, 104, 96, 86, 95, 103, 91, 101, 85, 89, 88, 100, 90, 99) are filled from the lane/LKA display struct returned by `0xB13AC` and are not TSR signals.

[VERIFIED] Summary of the value sentinels on the wire:

| byte | value | produced when |
|---|---|---|
| `b6` | `0xFF` | no unconditional limit, value 310, blanking, `T` invalid, or TSR state ≠ 1 |
| `b6` / `b7` | `0xFB` | end of restriction (§1.8.2), shown for the 5 s timer |
| `b6` / `b7` | `0xFC` | slot lifecycle expired (state 0); `b7` also when no conditional limit or `T` invalid |
| `b7` | `0xFF` | blanking case (c) only |

### 1.12 What is still open in the TSR host

- **Tracker internals.** `0x96310` and its sub-tree (`0x98938`, `0x9727C`, `0x96B08`, `0x99500`, `0x99A94`, `0x9B054` → `0x9F114` / `0xA11A4` / `0x9EDC0`, about 30 KB) decide which track becomes candidate 0 / 1 in `S`. Only the entry/exit contracts are proven here: the per-class confidence gate (§1.6), the ID → value conversion (§1.5), and the layout of `S` (§1.7). Association, debounce counts and lane / exit filtering inside the tracker are **not decoded**; nothing is claimed about them.
- **Output-stage helpers not walked:** `0xA6A48` (1848 B; uses `P+0x56C` = 250, `P+0x570` = 200, `P+0x574` = 15, `P+0x578` = 10), `0xA67B8` (656 B; uses `P+0x274`, `P+0x27C`), `0xA5F24` (1044 B; builds `N`).
- **Fusion semantics:** reason codes, map modes 1/2/3/7 and the `Out+0x10 == 1` entry test — see the [HYPOTHESIS] paragraph in §1.10.2.
- **Signal 106 fallback** when `T` is invalid (`0x00024808..0x0002485C`: mask `0x08` of the first `0xB4F80` byte, then the `0x82D38C` / `0x82D390` pair).
- **Which sign produces supplementary class 32**, and the meaning of each supplementary class number: the class tables are proven (§1.5), their real-world names are not.

---

## 2. W2 — Aptina MT9V024 imager control (IC) + M32192 DRI

### 2.1 Shadow RAM layout and I2C path

[VERIFIED] RAM shadow of the sensor registers: **u16 array at `0x81953C + 2*reg`** (`0x8195A6 = shadow[0x35]`; read `lduh` by the I2C writer at `0x0008185C..0x81864`), plus a **per-register flag byte array at `0x81973C + reg`** (set to the boot arg byte, `0x0A`/`0x0E`, for the ranges pushed to HW). IC state word at **`0x81EB3C`** (0/1/2 exposure state), sub-state `0x81EB34`, `0x81EB38`.

[VERIFIED] I2C: slave addr `0x98`; read `0x4DFB8(0x98, buf, 3)`, write `0x4DC4C(0x98, buf, 3)` (called from the OEM RMW writer **`0x80274(reg, val)`**: reads RO mask u16 at **`0xE1DC4 + 2*reg`** (`0x00080290: e1 0e 1d c4  ld24 r1,#0xE1DC4`), masks, compares, writes only if changed, returns 0=OK/3=I2C error, logs to `0x81EA94+0x58`). Raw I2C read also at `0x803C4` (`bl.l 0x803C4` from `0x8024C`, `0x815F8`, `0x8162C`, `0x8163C`). [VERIFIED] `mask[0x35] @ 0xE1E2E = 0x0000` (fully writable); boot pushes R0x35 first (`0x8185C`), then R0x2F (`0x81848`, reg 47), R0x35 again, R0xAB (`0x81874`, reg 0xAB), R0x71 (`0x818C8`, reg 113), then regs 0x80.. (`0x818D8…`).

[VERIFIED] Chip-version check: `0x8161C: bl 0x80E78` reads R0x00 and `0x00081608: 82 c1 13 24  and3 r2,r1,#0x1324` / `0x0008160C: 91 f0 13 24  ldi16 r1,#0x1324` — **MT9V024 version = `0x1324`**.

### 2.2 Shadow-init register table (executed dump of `0x80F6C..0x81590`)

Emulator-executed init (mode 1). u16 shadow `0x81953C+2*reg`; only non-zero writes listed; `[partial]` = only one byte of the u16 was written explicitly (the other byte stays 0 from the memset at `0x80F74/0x80F84`):

```
R0x08 = 0x0001        R0x09 = 0x0002        R0x0A = 0x8062        R0x0B = 0x00A7
R0x0D = 0x0300        R0x0F = 0x0080 [p]    R0x2C = 0x0007 [p]    R0x2E = 0x0003
R0x2F = 0x0004        R0x35 = 0x0012        R0x46 = 0x160E        R0x47 = 0x00E0
R0x48 = 0x0060        R0x71 = 0x0010        R0x80..0x85 = 0x0004 [p]
R0x86 = 0x0024 [p]    R0x87 = 0x0084 [p]    R0x88 = 0x0024 [p]    R0x89 = 0x0004 [p]
R0x8A = 0x0004 [p]    R0x8B = 0x0084 [p]    R0x8C = 0x00C4 [p]    R0x8D = 0x0084 [p]
R0x8E..0x90 = 0x0004/0x0084 [p]   R0x91 = 0x00F4 [p]  R0x92 = 0x0084 [p]
R0x93..0x98 = 0x0004 [p]          R0x99 = 0x0000      R0x9A = 0x0096 (150)
R0x9B = 0x012C (300)  R0x9C = 0x01C2 (450)  R0x9D = 0x0258 (600)  R0x9E = 0x02F0 (752)
R0x9F = 0x0000        R0xA0 = 0x0068 (104)  R0xA1 = 0x00C8 (200)  R0xA2 = 0x0123 (291)
R0xA3 = 0x01CB (459)  R0xA4 = 0x01E8 (488)  R0xA5 = 0x001F (31)   R0xA6 = 0x0004
R0xA8 = 0x0000 [p]    R0xA9 = 0x0008        R0xAB = 0x0040        R0xAD = 0x024E (590)
R0xAE = 0x0006        R0xB0 = 0x4000        R0xB1 = 0x0000 [p]    R0xD2 = 0x0001
```

Register names (MT9V024 map; names for 0x00–0x0E and 0x35 are certain, the 0x80+ block is the AEC/AGC zone which is disabled — see below):

| reg | MT9V024 name | init value | note |
|---|---|---|---|
| 0x00 | Chip Version (RO) | — | must read `0x1324` [VERIFIED `0x81608`] |
| 0x08/0x09 | Shutter Width 1 / 2 | `1` / `2` | [VERIFIED] |
| 0x0A | Shutter Width Control | `0x8062` | changed at runtime per state (arch doc: State 0 `0x0162`, State 1 `0x0194`) |
| 0x0B | Shutter Width (row count) | `0x00A7` (167) init; runtime max `0x24E` = **590** written at `0x7F01C` (`sth r0,@0x819552` = shadow[0x0B]) via I2C `0x80274(reg 11)` at `0x7F020` [VERIFIED] |
| 0x0D | Read Mode 2 | `0x0300` | |
| 0x2C/0x2E/0x2F | HDR knee / mode regs | `7` / `3` / `4` | [HYPOTHESIS on exact bit meaning] |
| **0x35** | **Analog Gain** | **`0x0012` = 18/16 = 1,125×** [VERIFIED `0x81210: or3 r8,r5,#0x12`] | max 4.0× (`0x40`); fixed at boot, never raised by stock code |
| 0x46/0x47/0x48 | (HDR/V1/V2 knee voltages region) | `0x160E` / `0x00E0` / `0x0060` | V1/V2 saturation voltages adjusted in State 2 [HYPOTHESIS on reg names] |
| 0x71 | | `0x0010` | |
| 0x80..0xA6 | AEC/AGC window/histogram zone | see dump | pushed to HW (flag 0x0A) but AEC/AGC disabled: R0xAF = 0 (shadow zeroed by memset; arch doc [VERIFIED]) |
| 0x9A..0x9E | (host-side thresholds mirrored in shadow) | 150/300/450/600/752 | match AHB class distances 150/300/450/600 m [VERIFIED values; interpretation HYPOTHESIS] |
| 0xA8/0xA9 | | `0` / `8` | |
| 0xAB | | `0x0040` | written early via `0x80274(reg 0xAB)` at `0x8187C` [VERIFIED] |
| 0xAD | (max shutter rows mirror) | `590` | |
| 0xAE | | `6` | |
| 0xB0 | | `0x4000` | |
| 0xD2 | | `1` | |

### 2.3 Three-state exposure/HDR control loop

[VERIFIED] State word `0x81EB3C` ∈ {0,1,2}; transitions in `0x7ED40..0x7F054`:
- Enter State 2 (night): `0x0007EFD8: 80 5a 02 4e  cmpui r10,#590` (shutter rows) and `0x0007EFE0: 80 59 00 19  cmpui r9,#25` (avg luma) — if `r10 >= 590 && r9 < 25` → state 2 (`0x0007EFE4..0x7EFEC: ldi8 r3,#2; st r3,@0x81EB3C`). [VERIFIED]
- Leave State 2 → State 1: `0x0007F028: cmpui r10,#577` / `0x0007F030: cmpui r9,#31` — if `r10 < 577 || r9 >= 31` → state 1 (`0x0007F038..0x7F03C: ldi8 r1,#1; st r1,@0x81EB3C`), sets `0x81EB38 = 1` (`0x7F044`). [VERIFIED] (`0x7F030` `#31` is the anti-oscillation threshold noted in [night_vision_r0x35.md](/D:/FF3.5 firmware mods/_github_staging/IPMA/docs/m32r/night_vision_r0x35.md).)
- Shutter write: on entering the 590-row state, R0x0B is set to `0x24E` (590) if shadow differs: `0x0007F000: 90 f0 02 4e  ldi16 r0,#0x24E` … `0x0007F018: sth r0,@r5 (r5=0x819552=shadow[0x0B])` … `0x0007F020: bl.l 0x00080274` (reg 11). [VERIFIED]
- R0x0A per-state values `0x0162` (State 0, ≤394/399 rows), `0x0194` (State 1, 590/295 rows) per arch doc [VERIFIED there]; V1/V2 knee voltages (R0x46..R0x48 region) adjusted in State 2 [HYPOTHESIS].
- `ambient_lux` LUT at **`0x7FCCC`** [VERIFIED ref], with inverse-gain compensation hook at `0x7FDA4` (night-vision doc); result feeds **AHB brightness `0x80C8C0`** (read at `0x6C770/0x6C798`, hysteresis 4000/10000 mlux) and the **DSP `0x2008` message** (IC exposure/brightness fields) [VERIFIED: `0x2008` built at `0x148A0..0x14908`, `0xA8F24: or3 r4,r4,#0x2008`].

### 2.4 M32192 DRI peripheral + 21-line ring buffer

[VERIFIED] DRI peripheral registers: **`0x802010`** (control; written at `0x7DF30..0x7DF34`: `srli r1,#1; st r1,@0x802010`), **`0x802020`** (`0x7DF3C..0x7DF58`: line-addr bits `[13:2]` = `and 0x3FFFD`, `slli #0xE/slli #2`), **`0x802028`** (`0x7DF7C..0x7DF8C`: same field for the second bank), plus `0x802034/0x36/0x3A/0x3C/0x40` (line-record fields, 16-bit each). DRI IRQ/handler `0x8E4D4` (called from `0x6BFE0`, `0x6C050`, `0x6C0C0`, `0x6C674`, `0x6C708`, `0x1D538`).

[VERIFIED] 21-line ring buffer consumed at `0x73970..0x73A48`: `0x00073974: 62 15 f0 00  ldi8 r2,#21` + `rem r1,r2` (line index mod 21), stride **`0x2E4`** = 740 B/line (`0x0007397C: 90 f0 02 e4  ldi16 r0,#0x2E4; mul r1,r0`), ring base from `*(0x80CD18)`, per-line counters at `0x80CD2C/0x80CD30/0x80CD38/0x80CD3A/0x80CD44`. Line records are 16 B headers (`addi r3,#16` loop at `0x739A4/0x739FC`). [VERIFIED]

[VERIFIED] DRI raw buffer: **`0x81983C`, 16 384 B** (DFI `0x01` read target; refs at `0x7D178`, `0xAD2B4`, `0xAD2F4`, `0xAD31C`). AHB consumer chain: `0x72B60`/`0x72BB8` (read at `0x6C638/0x6C6C8`) → `0x73828` → `0x742D4` → `0x75428` (→ `0x7638C` per arch doc) — the spot/blob extraction feeding the `0x8050A0` tracker. [VERIFIED refs; full chain semantics in [multi_object_0x299_and_imager.md](/D:/FF3.5 firmware mods/_github_staging/IPMA/docs/m32r/multi_object_0x299_and_imager.md)].

---

## 3. W3 — HPI driver (`0x00100000`), DSP boot/stage-1, alive/fault supervision

### 3.1 HPI peripheral window

[VERIFIED] HPI peripheral base **`0x00100000`** referenced 18× (e.g. `0x19D38`, `0x19DFC`, `0x1A4B0`, `0x357C4`, `0x3648C`, `0x388D4`, `0x38A20`, `0x96210`). `0x19D20..0x19DE8` decodes an HPIC/HPISTATUS word: `&0x100000→0x1000`, bit7→`0x2000`, bit4→`0x8000`, `&0x20000→0x10000`, bit2→`0x20000`, bit1→`0x40000`, bit0→`0x80000` — the HPIA/HPIC auto-increment and DSPINT/DSPHINT flag bits. `0x388A0..0x38928` decodes the same bitfield into a 0..3 status (1 = `0x10000` …). [VERIFIED]

[VERIFIED] Shared-memory handshake (host side): ack magic **`0x12345678`** present in boot header at `0x11B1C` (`12 34 56 78`) and at `0xD2376`; DSP-side magics `0x12345670`/`0x12345678` at L2 `0x10800004` with command words `0x01010101/0x02020202` at `0x10800000`, ring pointers at L2 **`0x1080000C`/`0x10800010`**, interrupt flag `0x10807C04` (DSP side HPICTL `0x01C67830`, DSPINT=4) — [VERIFIED on DSP side in WS7 §2.2](/D:/FF3.5 firmware mods/_github_staging/IPMA/docs/dsp/WS7_DEEP_PIPELINE_AND_HPI_MAP.md); host side ring = **two 4 × 0x80 B descriptor rings** (TX/RX), descriptor fields `{buf, len, meta, state}` with state bits `1=free, 2=ready, 4=ack, 8=alloc_req, 0x10=alloc_ok`.

[VERIFIED] Host-side HPI RX state: `0x805EE0` = pointer to the current sub-block descriptor (set to `0xEABA0` for the TSR block at `0xB2820`); family `0xB2918..0xB29D8` extracts sub-blocks from `*0x805EE0` (+72 B, +92, +0x84, +0xAC, +0xE8, +0x108 …) into RAM (`0x82D2AC`, `0x82D280`, `0x82D3A8`, `0x82D718`, `0x82D728`, `0x82D748`); per-block pointers/flags at `0x805EE4/0x805EE8/0x805EEC/0x805EF4/0x805EF8..0x805F22`. [VERIFIED]

### 3.2 CRC-32C framing

[VERIFIED] All `0x2010`/`0x2008` frames are CRC-32C (reflected Castagnoli, poly `0x82F63B78`, seed 0, no final complement): host table **`0xE7278`**, core `0xA8B40` (called at `0xB0E58` for `0x2010`; the `0x2008` builder computes the inbound echo at `0xA8F24` area). A bitwise CRC core also exists at `0x3892C..0x38A20`. DSP mirror table `0x81108400` (entry 1 = `0xF26B8303`). [VERIFIED]

### 3.3 Message IDs, dispatch tables, and the `0xE2158` MEAS filter

> **Correction (W2-M32R-TSR-FIX).** Wave 1 labelled `0xE2158` as an HPI message dispatch table. That was wrong. [VERIFIED] It is the 28-entry **`MEASFreezeData` virtual-address filter** (8 B/entry `{VA prefix, enable-mask bit}`, terminator `FFFFFFFF` at `0xE2238`), proven in [m32r_xcp_meas_debug.md §2.2](/D:/FF3.5 firmware mods/_github_staging/IPMA/docs/re/m32r_xcp_meas_debug.md): `0x8301C(vaddr)` matches the VA of a freeze request (64 KB granularity, 4 KB for `0x800Axxxx`) and tests the bit against the RAM enable mask `0x805124` (NVM block 38). The left column below is therefore a measurement virtual address, **not** an HPI message ID (`0x20080000` and `0x20090000` are the LKA/LCA and AHB measurement groups, unrelated to messages `0x2008` / `0x2009`); the table has no part in `0x2008` / `0x2010` / `0x3010` routing. The TSR entries are `0x20040000` (the `0x9A280` freezes of the TSR task, §1.4) and `0x800AA000` (the `0xB29D8` freeze of `0x82D3A8`, §1.1). The real message dispatch is the `0xD44C0` record table in the next paragraph.

[VERIFIED] 28-entry `MEASFreezeData` VA-filter table **`0xE2158`** (`VA prefix → mask bit in 0x805124`):

```
0x20060000→0x00002000, 0x20010000→0x00000002, 0x20020000→0x00000004, 0x20050000→0x00000010,
0x20040000→0x00000008, 0x80110000→0x00001000, 0x80000000→0x00000020, 0x800E0000→0x00000800,
0x800F0000→0x02000000, 0x800C0000→0x00000200, 0x80070000→0x00000100, 0x800D0000→0x00000400,
0x80120000→0x00000080, 0x80020000→0x00000040, 0x80130000→0x01000000, 0x800A0000→0x00000001,
0x800A1000→0x00004000, 0x800A2000→0x00008000, 0x800A3000→0x00010000, 0x800A4000→0x00020000,
0x800A5000→0x00040000, 0x800A6000→0x00080000, 0x800A7000→0x00100000, 0x800A8000→0x00200000,
0x800A9000→0x00400000, 0x800AA000→0x00800000, 0x20080000→0x04000000, 0x20090000→0x08000000
```

[VERIFIED] Message dispatch records (like `0xD452C` for `0x2010`): table **`0xD44C0`**, 12 B entries `{u16 id, ?, handler}` — iterated at `0x1490C..0x14974` (`lduh` id compare, mask via `0x8064CC`, `jl r0` handler). [VERIFIED]

[VERIFIED] Message builders:
- **`0x2008`** (Host→DSP inputs, `0x300` B): `0x148A0` — alloc `0x8B8CC(r4=9, r6=0x300)`, id `0x2008` at `+0x10` (`0x148C8: 90 f0 20 08  ldi16 r0,#0x2008`), send `0x8B80C` via handle `0x805588`, errors `0x1E00/0x1E01`, seq counter `0x804024`. Second builder at `0x14F58`. Contents per arch doc: wheel speeds, yaw, headlights, VDY, **IC exposure/brightness**, **NAVI country + GPS lat/lon** (these go to the DSP; the host-side map fusion of §1.10 does not read them — it uses the HS `0x17E` signals in `0x82D394`). [VERIFIED]
- **`0x3010`** (Host→DSP parameter pulls): task `0x14700..0x14840` iterates provider index, calls handler from table **`0xD4574`** (`0x14714: ld24 r12,#0xD4574`), then `bl.s 0x14650` with `r5 = 0x3010` (`0x14724: 95 f0 30 10`) and `r6 = [entry+4]` (length). [VERIFIED]

[VERIFIED] Provider table **`0xD4574`** = 44 entries × 8 B `{handler, provider_id}`, ids `0x00..0x2E`:
`0→0xB4920, 1→0xB45B4, 2→0xB4864, 3→0xB48B0, 4→0xB1B10, …, 0x17→0xB2918, 0x18→0xB2930, 0x19→0xB294C, 0x1A→0xB2968, 0x1B→0xB2984, 0x1C→0xB29A0, 0x1D→0xB429C, 0x1E→0xB42FC, 0x1F→0xB29BC, 0x20→0xB1A68, 0x21→0xB4B74, 0x22→0xB40EC, 0x23→0xB466C, 0x24→0xB42CC, 0x25→0xB2A28, 0x26→0xB2A98, 0x27→0xB2B08, 0x28→0, 0x29→0xB4804, 0x2A→0xB4780, 0x2B→0xAD110, 0x2C→0xACFBC, 0x2D→0xB19D0, 0x2E→0`.
**[VERIFIED] provider `0x2B` → handler `0xAD110` = NVM calibration + CALI parameters** (matches arch doc: index 0x2B = 0xAD110). The `0x3010` 19-provider *default parameter* flash table is **`0xEAE00..`** (`0xB188C: ld24 r1,#0xEAE00`; floats: `0.15, 1.5, 7.3, 0.5, 0.6, id=1, 30, 3.1, 5.0, 20.0, 1.55, 30.0, 0.6, id=2, 0.5, 0.5, 85.0, 100.0, 1.0, 0.5, 0.04, 3.25, 220 …`). [VERIFIED]

### 3.4 DSP boot / stage-1 loader and supervision

[VERIFIED] Stage-1 loader `0x90F44..0x910BC`: reads stage count from **`0xF4E1C`** (`0x90F5C: ld24 r0,#0xF4E1C`), builds pointer into flash stage table **`0xEC40C`** (`0x90F64: ld24 r8,#0xEC40C`, `r9 = 0xEC40C + count*4 - 4`), loads via `0x9039C`/`0x903C8`, logs DTCs **`0x2E01`** (fail) / **`0x2E01` ok** (`0x90F7C/0x90F8C`), **`0x2E00`** (`0x90FA0/0x90FB0`), checks magic `0x0202202` (`0x90FC0..0x90FC8: seth r0,#0x202; or3 #0x202`), then DSP reset/boot calls `0x904FC` / `0x905E4`, logs **`0x2E05`** (`0x90FE4/0x90FF4`), final `0x90698` → **`0x2E06`** (`0x9100C/0x9101C`). [VERIFIED] Error-code family `0x2E00..0x2E06` also raised at `0x15940..0x15A08` (HPI/comm layer). So DSP boot/stage-1 flash region = **`0xEC40C..0xF4E17`** with count word at `0xF4E1C`, immediately before the CRC-32C tail sentinels at `0xF4E30`. [VERIFIED]

[VERIFIED] Alive/fault supervision in the IC/monitor task: at `0x7F3B8: bl.l 0xB0A60` and `0x7F3D0: bl.l 0xB0A88` — processing the provider/status table at `0x81EB8C` (28 B entries, indexed by `0x81EC1E`) when `0x81EC1E==1` vs else; watchdog log `0x2603` at `0x7F364/0x7F37C` with flag `0x8050EC`; supervision state `+0x4B/+0x4C` on the `0x81ECxx` block (`0x7F340..0x7F354: cmpui r0,#6`). [VERIFIED call sites; full recovery semantics HYPOTHESIS]. DSP heartbeat/watchdog recovery (DSP reset, HPI re-handshake) is driven from `0xB0A60/0xB0A88` and the boot path above.

---

## 4. Cross-workstream notes / open items

- **Closed by W2-M32R-TSR-FIX (all [VERIFIED], §1):** the `0xE89ED`/`0xE8824` and `0xE2158` mislabels; the sign-ID scheme and ID → value conversion (§1.5); the per-class `0.6` confidence gate and the real location of the `0.7` compare (§1.6); slot routing (§1.7); `0xFF` / `0xFC` / `0xFB` sentinels, lifecycle states and their CAN codes (§1.8); the 37 × 2 persistence lookup with stock values and the overspeed shortcut (§1.8.3–1.8.4); the overtaking-ban state machine and codes (§1.9); the unit source (§1.4, §1.11); the `0x17E` map inputs, map-code table, fusion gate, debounce, low-speed override and final normalisation (§1.10); the full TSR part of the `0x1B5` packing (§1.11).
- **Wave-1 statements withdrawn:** the persistence state machine is `0xA6564` with state at `0x8059F0`, not `0xB4FB4` / `0xB2E54` / `0x82D768` (that block is the vehicle-configuration store loaded by `0xB3994`, §1 correction 4); the km/h value is not `ID % 1000`; the host fusion does not use the `0x2008` NAVI/GPS fields.
- **Still open in the TSR host (§1.12):** tracker internals under `0x96310`; helpers `0xA6A48`, `0xA67B8`, `0xA5F24`; the meaning of the fusion reason codes and map modes; the `0x1B5` signal-106 fallback path; real-world names of the supplementary classes.
- **Follow-up for [cal_100pct_field_map.md](/D:/FF3.5 firmware mods/_github_staging/IPMA/docs/re/cal_100pct_field_map.md) (not edited here):** `Rec 13` `+0x098` / `+0x09E` are millisecond timers, not metres (§1.4.1); `+0x000` index map is in §1.6; row 36 of both distance tables is the overtaking-ban row (§1.8.3); `+0x090` is the same-type arbitration flag (§1.7); `+0x2F8..0x2FA` are the speed-blanking enable and hysteresis (§1.8.5); `+0x337` is a distance multiplier and `+0x336` the debug-byte enable.
- MT9V024 register names for 0x2C/0x2E/0x2F/0x46..0x48 and the 0x80..0xA6 AEC/AGC block: values [VERIFIED], names [HYPOTHESIS] (public MT9V024 map names 0x00..0x0E, 0x35 with certainty).

*All addresses are M32R flash/RAM addresses; `.bin` offset = address − `0x00010000`. Every quoted instruction byte string was re-read from `host.lst` / the `.bin` during this session.*
