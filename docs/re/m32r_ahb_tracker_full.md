# M32R AHB/IHC full pipeline RE — F1FT-14F397-AG (W1-M32R-AHB-FULL)

**Scope:** 100% code-backed reverse engineering of the M32R (Renesas M32192, big-endian) AHB vision
detector, multi-object tracker, 3D ray projector, light-source classifier and AHB state machine in
`F1FT-14F397-AG`, extending the calibration-level summary in
[D:\FF3.5 firmware mods\_github_staging\IPMA\docs\m32r\ahb_road_sign_false_dip.md](D:\FF3.5 firmware mods\_github_staging\IPMA\docs\m32r\ahb_road_sign_false_dip.md)
to full C-level algorithm + RAM-struct documentation.

**Inputs (read-only):**
- Disassembly: [D:\FF3.5 firmware mods\_github_staging\IPMA\tools\dsp_work\WS5\host.lst](D:\FF3.5 firmware mods\_github_staging\IPMA\tools\dsp_work\WS5\host.lst) (234,382 words, addr = `0x00010000 + 4*line`)
- EXE image: [D:\FF3.5 firmware mods\_github_staging\IPMA\firmware\stock\extracted\F1FT-14F397-AG.block00.0x00010000.bin](D:\FF3.5 firmware mods\_github_staging\IPMA\firmware\stock\extracted\F1FT-14F397-AG.block00.0x00010000.bin) (flash `0x00010000..0x000F4E37`)
- Calibration: [D:\FF3.5 firmware mods\_github_staging\IPMA\firmware\stock\extracted\F1FT-14F398-AG.block00.0x00902000.bin](D:\FF3.5 firmware mods\_github_staging\IPMA\firmware\stock\extracted\F1FT-14F398-AG.block00.0x00902000.bin) (Rec 27–29 @ `0x9081B4` / `0x90827C` / `0x908344`, each `0xC8` = 200 B)
- Prior art: [docs/architecture/m32r_csf2f0_architecture.md](../../architecture/m32r_csf2f0_architecture.md),
  [docs/m32r/ahb_road_sign_false_dip.md](../m32r/ahb_road_sign_false_dip.md),
  [docs/m32r/hcm_0x298_integration.md](../m32r/hcm_0x298_integration.md),
  [docs/m32r/multi_object_0x299_and_imager.md](../m32r/multi_object_0x299_and_imager.md),
  [docs/m32r/hook_0x2548c_trace.md](../m32r/hook_0x2548c_trace.md),
  [docs/re/m32r_symbols.tsv](m32r_symbols.tsv), [docs/re/m32r_callgraph_summary.md](m32r_callgraph_summary.md)

**Tags:** `[VERIFIED]` = proven byte-exact in `host.lst` / the `.bin` files (address cited). `[HYPOTHESIS]` =
strongly inferred from context, not line-by-line proven.

**M32192 FPU (decoded from [emulator/m32r_emu/src/fpu.rs](../../emulator/m32r_emu/src/fpu.rs), verified against
firmware opcodes):** the `.word 0xD......` entries in `host.lst` are hardware FPU ops, encoding
`0xD | src1 | 0 | src2 | op_hi | dst | op_lo`:
`fadd`=(0,00), `fsub`=(0,40), `fmul`=(1,00), `fdiv`=(2,00), `fcmp`=(0,C0), `fcmpe`=(0,D0),
`itof`=(4,00), `utof`=(4,40), `ftoi`=(4,80). Soft-float wrappers used all over the AHB code:
`0x1F614`=`__addsf3` (fallback `fadd r0,r4,r5`), `0x1F65C`=`__mulsf3` (fallback `fmul r0,r5,r4`),
`0x1F6DC/0x1F6E4`=`__divsf3` (fallback `fdiv r0,r4,r5`), `0x1F784`=`__subsf3` (fallback `fsub r0,r4,r5`),
`0x1F7CC`= x² (`fmul r0,r4,r4`) — all `[VERIFIED]` by opcode decode.
Library helpers: `0xD3448`=memset(dst,val,len), `0xD291C`=memcpy(dst,src,len), `0xD28D0`=float→int
(ftoi-based), `0xD3160`=sqrtf `[HYPOTHESIS]`, `0x8E4D4`=RTOS task/message dispatch.

---

## 1. Per-frame dispatch & DRI pixel-ingestion pipeline (Area 1)

### 1.1 Frame entry: `0x0006C5C0` (per 30–40 ms tick)

`0x0006C5C0(r4..r7 = frame counters)` `[VERIFIED]`:

1. `r9 = 0x80C930`; `r0 = *r9` — if ROI pointer NULL, skip frame.
2. Compares args against `u16[0x804E74/76/78/7A]` (last-processed frame IDs); if all match → skip (dedup).
3. Otherwise calls `0x6BCAC` (ROI release/check), then dispatches the vision task via RTOS `0x8E4D4`
   with a 64-byte stack arg block containing **function pointers `0x72B60` and `0x72BB8`**
   (`ld24` @ `0x6C638`/`0x6C640`), the literal **`21`** (rows), `u16[0x805086]`, and mode words `2,4,3`.
   Error/retry path at `0x6C6A8` re-dispatches with extra args `0x146`, `9`, `0x2E8` (= 740, row stride).
4. On success stores the frame counters back to `0x804E74..0x804E7A` (`sth` @ `0x6C680..0x6C698`).

### 1.2 ROI struct — `*0x80C930`

`[VERIFIED]` offsets used across the pipeline:

| offset | type | meaning | evidence |
|---|---|---|---|
| `+0x54` | u16 | `roi_x` (DRI-relative x origin; full-sensor `u = x_px + roi_x`) | `lduh @(0x54,r)` @ `0x72A00`, `0x73828`, `0x6E114`, `0x75204`; default computed at `0x6BB60..0x6BC30` = `clamp(ftoi(u_horizon − 367.5f)` parity-adj, 0..11) → **9 px** |
| `+0x5A` | s16/u16 | `roi_y` (full-sensor `v = y_px + roi_y`); default **1 px** (`0x6BBF8..0x6BC0C`, `[0x80BC9C+2]` parity) | `lduh @(0x5A,r)` @ `0x72A00`, `0x6E174`; `ldh` @ `0x73828` |
| `+0x5C` | u16 | `roi_y2` (bottom); ROI height = `+0x5C − +0x5A` | `0x72A00`: `sub r1,r0` on `+0x5C`,`+0x5A` |

Sensor geometry `[VERIFIED]`: image **752 × 480** (`cmpui #752` @ `0x6BC2C`, `cmpui #480` @ `0x6BC4C`),
row stride **0x2E4 = 740 B**, ring of **21 rows** (literal `21` pushed @ `0x6C658`).
Row scan range in the peak detector: from `[0x805084]/2` to `u16[0x80BCA2] − 1 − [0x805084]/2`
(`0x7391C..0x73950`). Derived row limits: `[0x80CD42] = (u16[0x80BD18] * (roi_y2−roi_y)) / 100`,
`[0x80CD44] = (u16[0x80BD1A] * (roi_y2−roi_y)) / 100` (`0x72A00`, `div #100`).

### 1.3 Pipeline functions (call graph, all `[VERIFIED]`)

```
0x6C5C0 ──RTOS 0x8E4D4──▶ 0x72B60 (DRI_pipe_a)          0x72BB8 (DRI_pipe_c)
0x72B60: lock imager buf (0x64064 @0x804E9C); store frame ptr to [0x804E50];
         first-frame init: 0x7368C(roi_y, roi_x), 0x72A00 (row limits), [0x804E9C]=1;
         then 0x73828(raw_buf=[r9+4], rows=u16[r9+0xC])      ← DRI_pipe_b (peak detector)
0x72BB8: [0x804E50] = raw; 0x72C14 (debug-log flags 0x80CDBC); [0x80CD58] = raw; 0x742D4 ← DRI_pipe_d (blob/centroid)
0x72C68 / 0x731C8: sensor-LUT search in flash table 0xE0938 (220 entries × 12 B), relative-eps 1e-5
         (0x3727C5AC), best boundary index → [0x80E65C]/[0x80E660]
0x73D70..0x742D4: clustering → 20-byte spot records at [0x80CD58], count u8[0x80CD5C]
0x742D4..0x750C4 (DRI_pipe_d, 3568 B): 24-byte blob records at [0x810A9C] = frame_buf + 0x1400
         (set @0x72A88), stride 24; color channels averaged ((a+b+c)/3 clamp 0..255) → spot+0x07..0x09
0x761AC..0x764D8 (DRI_pipe_e @0x7638C): spot→node association (see §2.3)
0x75428 (DRI_pipe_f): allocate + init tracker node from spot (see §2.2)
0x72A94 (after DRI): 0x5CD5C classifier pipeline (§4.1), then 0x6C738 AHB state machine (§5)
```

### 1.4 Bright-spot peak detector — `0x73828` (DRI_pipe_b) `[VERIFIED]`

- Exposure/saturation adaptation: `[0x80CD50]` = 7/8 moving average of `u8[0x80CD5C]`
  (`(old*7 + cur)/8` @ `0x73890..0x73A8`); flag byte `[0x80CD54]` set/cleared vs `u16[0x80BD14]`/`u16[0x80BD16]`.
- Per row (loop `r10` over the row range of §1.2), per pixel column: reads a **5×5 diamond (13 px)
  neighborhood**; peak test = center pixel ≥ 4-neighborhood average via the 256-entry Red/Green LUT
  **`0x81099C`** (`0x73C7C..0x73CA4`: `(ub[-1]+ub[+1]+LUT[..]+ub[..])>>2` compared to center).
- On peak: two record paths:
  - 9-byte window copy into a scratch struct + `u16[0x80CD1C]++` (`0x73C28..0x73C78`);
  - full **18-byte peak record** at `0x80E674 + count*18`: `+0x00` s16 x, `+0x02` s16 y,
    `+0x04..+0x10` = 13 neighborhood bytes; counter `u16[0x80CD46]++`;
    **hard cap 500 detections/frame** (`cmpui r12,#500` @ `0x73CB0`).
- Every 16th detection takes a different path (`0x73954`: `(count+1)<<28 != 0` → `0x73A48`).
- `[0x80CA30] = 0x174` (372), `[0x80CA32] = s16 roi_y`; 8 seed bytes copied from
  `raw[0x174 − roi_x + i]` → `0x80CA34+i` (`0x738D8..0x73908`).

### 1.5 Blob/centroid stage — `0x742D4` (DRI_pipe_d) and `0x73D70`

`[VERIFIED]` constants in `0x742D4..0x750C4`: `1000.0f` (0x447A0000), `16.0/8.0/4.0/2.0f`, `72.0f` (0x42880000),
`36.0f` (0x42040000), `200.0f` (0x43880000), `28.0f` (0x41E00000), `0.99f` (0x3FBEB852), `0.5f`,
`255.0f` (0x437F0000), `~1e-3` (0x3586_37BD); output blob arrays at frame-buffer offsets
`+0x1400` (24 B records) and `+0x23A8`; `0x2B7C` bound. Subpixel centroid + RGB demosaic per
[docs/m32r/multi_object_0x299_and_imager.md](../m32r/multi_object_0x299_and_imager.md) §1 (`0x74CE0..0x74E84`
3-channel average clamped 0..255 → `spot+0x07..0x09`; **not** a width).

---

## 2. Multi-object tracker (Area 2)

### 2.1 Pool — `[VERIFIED]` in `0x7899C` (tracker init)

```c
for (i = 0; i < 199; i++) {                       // cmpi r3,#199 @0x789CC
    node[i]      = 0x811260 + i*0xA0;             // ldi16 r0,#0xA0 @0x789AC
    node[i].next = 0x811260 + (i+1)*0xA0;         // st r2,@r1 @0x789C8
    node[i].u16_4A = 0;                           // sth @0x789C4
}
node[199].next = 0;                               // st @(0x7C60, 0x811260) @0x789D4
free_head  [0x80509C] = 0x811260;                 // node[0]
active_head[0x8050A0] = 0;
[0x805098] = 0;
```

So: **200 tracker nodes × 0xA0 (160) B at `0x00811260..0x00811CE60`**, singly-linked **free list**
head at **`0x80509C`**, **active list** head at **`0x8050A0`** (both are `u32` head pointers; `node+0x00` =
link). Spatial-hash side tables: cell array **`0x81120C`**, band counts **`0x819140`** (20 × u16),
count **`0x819190`** (u8), permutation **`0x819191`** (u8[]) — all used by `0x761AC`.

### 2.2 Node allocation & init — `0x75428` (DRI_pipe_f) `[VERIFIED]`

`r4` = spot record, `r5` = &active_head (list to push onto), `r6` = flag (`fp`).

```c
node = free_head[0x80509C]; if (!node) return 0;      // pop
free_head[0x80509C] = node->next;                     // node+0x00
node->next = *list_head;  *list_head = node;          // push onto active list
node->u8_7B  = spot[0x06];                            // intensity 0..255
node->u8_48  = spot[0x06];  node->u8_99 = spot[0x06]; node->u8_9A = spot[0x06];
node->u8_90 = node->u8_91 = node->u8_92 = 0;
node->u16_6C = node->u16_6E = 0;  node->u8_8E = node->u8_8F = 0;
node->x_px(+0x52) = spot s16[0x00];  node->y_px(+0x54) = spot s16[0x02];
node->u16_56 = spot[0x00]; node->u16_58 = spot[0x02];  // second corner (grid band = +0x58/20)
node->u16_62 = node->x_px; node->u16_64 = node->y_px;
node->f32_18 = 10.0f + spot u16[0];   node->f32_1C = 10.0f + spot u16[2];   // bbox max corner (f32)
node->f32_20 = spot u16[0] - 10.0f;   node->f32_24 = spot u16[2] - 10.0f;   // bbox min corner
node->u16_66 = ftoi([0x80C508] * 100.0f);  node->u16_68 = ftoi([0x80C50C] * 100.0f); // color/gain ×100
node->u16_5A = node->u16_5C = 0;                       // dx, dy
node->f32_28 = node->f32_2C = node->f32_30 = node->f32_34 = 0;  // kinematics
node->u8_78 = flag;
if (flag == 1) { 0x7AE44(node, [0x80BD24+0x70] + [0x80C8E0]);
                 node->f32_30 = itof(node->u16_56 - node->x_px);
                 node->f32_34 = itof(node->u16_58 - node->y_px); }
else             { 0x7AE44(node, -[0x80C8E0]); }
node->u8_7A = 0;  node->u16_4C = 0;  node->u16_4A = 0;
node->u16_4E = 0x75204(spot u16[0], spot u16[2]);     // LUT-remapped projected coord (§3.4)
node->u8_93=0; node->u16_50=0; node->u8_94=node->u8_95=0; node->u16_6A = 0x7530; // 30000
memset(node+0x0C,0,4); memset(node+0x10,0,4); memset(node+0x14,0,4);   // flag bytes
if (spot[0x0B] == 5) bset #3, node+0x0F; else bclr #3, node+0x0F;     // color-class hint
node->src(+0x04) = spot;                              // lineage: spot or parent node
node->u32_40 = node->u32_38 = node->u32_3C = 0; node->u8_98 = 0;
node->u16_46 = 0xFF00 | (node->u16_46 & 0x3F);
node->u16_44 = (node->u16_44 & 0x3F) | ((s16[0x80C4B0] & 0x3FF) << 6); // packed field
node->u32_08 = 0;                                     // pair link = NULL
node->u8_45 &= 0xCF;                                  // clear bits 4,5
memset(node+0x74,0,1); memset(node+0x75,0,1); memset(node+0x76,0,2);
node->u16_5E = node->x_px; node->u16_60 = node->y_px; // previous position
node->u8_96 = node->u8_97 = node->u8_49 = 0;
```

### 2.3 Spot→node association — `0x761AC..0x764D8` (DRI_pipe_e, entry `0x7638C`) `[VERIFIED]`

Part 1 (`0x761C4..0x76388`): for each new 24-byte blob record `i` (`i < u8[0x819190]`, record =
`[0x810A9C] + i*24`, node permuted by `u8[0x819191+i]` → `node_perm = 0x811260 + perm*0xA0`):
search the spatial hash: band `b = node+0x58/20 − 1` must be in `[0,20)`; cells
`[0x81120C + b*4] → ptr`, walk `count = u16[0x819140 + b*2]` cell entries; candidate `r9` accepted if
`s8 blob[+0x0E] ≤ dx ≤ s8 blob[+0x0F]` and `s8 blob[+0x10] ≤ dy ≤ s8 blob[+0x11]`
(`dx = cand.x − node+0x56`, `dy = cand.y − node+0x58`) and `dx²+dy² < 0x56B5E621` (f32, huge ≈ always).
Best candidate → spawn node via `0x75428`, copy `+0x52/+0x54/+0x56/+0x58` from the old node,
`new+0x04 = old_node` (lineage), `old+0x0A = 2`, `new+0x4A = 0`, `0x7AAE0(new)`, `0x7AE44(new, −[0x80C8E0])`,
`new+0x4A = 1`, `new+0x4C = 1`, `new+0x7A = 0`.

Part 2 (`0x7638C..0x764C0`): for each 20-byte spot `r10 < u8[0x80CD5C]`, spot = `[0x80CD58] + r10*20`:
- skip if `spot+0x0A != 0` (consumed), or `spot+0x0B` not in {0,5}, or `spot+0x06` (intensity) `< u8[0x80BD78]`;
- walk active list: node matches if spot (x,y) inside `node+0x56 ± u16[0x80BD2A]` × `node+0x58 ± u16[0x80BD2A]`
  and list walk gated by `[node+0x4A] != 0`;
  - if `spot+0x06 ≥ node+0x48`: `spot+0x0B = 2` (matched), stop;
  - else `node+0x7A = u8[0x80BD28] + 1` (miss bump);
- if no match and `u8[0x80BD8C] != 0` and `spot.x ≥ s16[0x80BD8E]` and `spot.y ≥ s16[0x80BD90]`:
  `0x75428(spot, &sp, 1)`; else `0x75428(spot, &sp, 0)` — create new node.

### 2.4 Association cost / update — `0x76A50..0x772C8` `[VERIFIED]` structure

Walks grid bands/cells; for candidate node ↔ blob (index = `(node − 0x811260)/0xA0`, blob = `[0x810A9C] + idx*24`):
gate = blob s8 bbox `+0x0E..0x11` contains `(dx, dy)` and `dy² < 0x56B5E621`; on match:
`node+0x7C += 1 + blob[0x0C]`; intensity cost: if `node+0x78 == 2`: `c = ((255.0f − spot[6]) / 10.0f)²`
else `c = clamp(|spot[6] − node+0x48| / 3.0f, ≤ 8.0f)²`; total cost `r10 = c + dx² + dy²` compared against
blob `+0x13..0x15` bounds; motion gating via `[0x80E39C]` when `node+0x78 == 2`.

### 2.5 Per-frame kinematics — `0x78FE8..` `[VERIFIED]`

`idx = (node − 0x811260)/0xA0`; `node->f32_18/1C/20/24 += delta` (EMA of bbox corners); if `node+0x7A ≥ 2`
keep `node+0x66/0x68` as `utof(u16)/100.0f`, else recompute from `[0x80C508]/[0x80C50C] × 100`;
`node+0x70` (u16) normalized by `/20000.0f` (0x43480000), clamped to `1.0f` → velocity magnitude.

### 2.6 Reaper — `0x75740` `[VERIFIED]`

Walks active list; if `node+0x7A ≥ u8[0x80BD28]`: `node+0x4A = 0`, unlink from active list, clear
`node+0x0F` bit 1, `node+0x8E/0x8F = 0`, if `node+0x08 != 0` then `[node+0x08 + 0x08] = 0`
(**pair unlink**), push node onto free list (`node->next = [0x80509C]; [0x80509C] = node`).

### 2.7 Complete 0xA0-byte node struct (`0x811260 + i*0xA0`), compiled from all readers/writers

| off | type | field | evidence / notes |
|---|---|---|---|
| +0x00 | u32 | `next` (active/free list link) | `0x75428`, `0x75740`, `0x7899C` [VERIFIED] |
| +0x04 | u32 | `src` — originating spot record, or parent node (spawn) | `st r8,@(0x4,r12)` @0x75698; `st r11,@(0x4,r0)` @0x76324 |
| +0x08 | u32 | `pair` — headlight-pair partner node, 0 = unpaired | reaper @0x75788..0x75798; `st r0,@(0x8,r12)` @0x756DC init 0 |
| +0x09 | u8 | (seen in `0x7ADC0`) | [HYPOTHESIS] |
| +0x0A | u8 | node state (2 = spawned-from-existing) | `stb #2,@(0xA,r11)` @0x7632C |
| +0x0B | u8 | spot state (2 = consumed by match) | `stb r4,@(0xB,r9)` @0x76424 |
| +0x0C..0x0F | u8×4 | reject flag bytes (memset @ init) | `0x75428` memsets; bits: `+0x0D` bit0/bit7 (highway gate, `0x54388`), `+0x0E` bit5 streetlight-height (`0x56590`), bit6 roadside-sign (`0x58288`, mask 0x02), bit7 HB-glare (`0x58AB4`), `+0x0F` bit3 color==5, bit6/bit7 class-2 accept (`0x5C0E8`) — [VERIFIED in docs/m32r/ahb_road_sign_false_dip.md] |
| +0x10..0x17 | u8×4 | classifier flags: `+0x10` bit7, `+0x11` bit7 icon/Haar reject (`0x526FC`→`0x61F4C`), `+0x12` bit5, `+0x13` bit6/7 (`0x52BDC`), `+0x14` bit1/2 linear classifier (`0x52B84`), `+0x15` = **final class + sub-scores** (bits0–1 class, bit3 ← score `+0x6C`, bit4 ← score `+0x6E`), `+0x17` bit7 | `0x6D754` [VERIFIED] |
| +0x18/+0x1C | f32 | bbox corner x+10, y+10 | `0x75428` [VERIFIED] |
| +0x20/+0x24 | f32 | bbox corner x−10, y−10 | `0x75428` [VERIFIED] |
| +0x28/+0x2C/+0x30/+0x34 | f32 | kinematic state (EMA; `+0x30/+0x34` = dx,dy at spawn when flag==1) | `0x75428`, `0x78FE8` |
| +0x38/+0x3C/+0x40 | u32 | zeroed scratch | `0x75428` |
| +0x44 | s16 | packed: low 6 bits own, high 10 bits from `s16[0x80C4B0]` | `0x756AC..0x756D4` |
| +0x45 | u8 | flags, bits4–5 cleared at init (`&=0xCF`) | `0x756E0` |
| +0x46 | u16 | `0xFF00 \| (old & 0x3F)` | `0x756AC..0x756BC` |
| +0x48 | u8 | intensity copy (match compares spot+0x06 vs this) | `0x75470`, `0x76418` |
| +0x49 | u8 | zeroed | `0x75728` |
| +0x4A | u16 | miss/age counter (reaper clears; spawn sets 1) | `0x75740`, `0x7635C` |
| +0x4C | u16 | **track age** (main); spawn-from-match sets 1 | `0x75428`, `0x76364`; Rec+0x72 max age consumer `0x5A290` |
| +0x4E | u16 | LUT-remapped projected coordinate (`0x75204`) | `0x755EC` |
| +0x50 | u16 | zeroed | `0x75608` |
| +0x52 | s16 | **x_px** (ROI-relative) | everywhere |
| +0x54 | s16 | **y_px** (ROI-relative; pick = max y per class) | `0x6DB48` |
| +0x56/+0x58 | s16 | second corner x2/y2 (grid band = `+0x58/20`) | `0x761F0`, `0x76238` |
| +0x5A/+0x5C | s16 | **dx_px / dy_px** per-frame pixel delta | `0x7AB10..0x7AB20` (per hook doc), `0x6D9B0` |
| +0x5E/+0x60 | s16 | previous x/y | `0x75710..0x7571C` |
| +0x62/+0x64 | s16 | copies of x/y | `0x754C4..0x754D0` |
| +0x66/+0x68 | u16 | color/gain ×100 (`[0x80C508]/[0x80C50C]` × 100) | `0x754D8..0x75550`, `0x79078` |
| +0x6A | u16 | init 0x7530 (30000) | `0x75614` |
| +0x6C/+0x6E | u16 | class-score accumulators (→ `+0x15` bit3/bit4) | `0x6D754` |
| +0x70 | u16 | velocity magnitude raw (÷20000 → clamp 1.0) | `0x79110..0x79148` |
| +0x74/+0x75/+0x76 | u8×3 | color RGB scratch (memset) | `0x756E8..0x75708` |
| +0x78 | u8 | node kind flag (2 = special cost path) | `0x75570`, `0x76C70` |
| +0x7A | u8 | miss counter (reaper threshold `u8[0x80BD28]`) | `0x75740`, `0x76434` |
| +0x7B | u8 | **intensity 0..255** (`= spot+0x06`; sat bypass vs `[0x80C1E2]+Rec+0x4E`) | `0x75468`; ahb doc |
| +0x7C | u8 | hit counter (`+= 1 + blob[0x0C]` on match) | `0x76C2C..0x76C44` |
| +0x7D..+0x86 | u8 | flag bytes zeroed at init | `0x7562C..0x75658` |
| +0x87..+0x92 | u8 | flag bytes zeroed at init | `0x7561C..0x75628` |
| +0x93..+0x98 | u8 | flag bytes zeroed at init | `0x75604..0x756A8` |
| +0x99/+0x9A | u8 | spot intensity copies | `0x75478..0x75480` |

---

## 3. 3D projection & range estimator (Area 3)

### 3.1 Camera model — RAM struct at `0x80E268` `[VERIFIED]` layout

| off | RAM | content | ROM default (flash) |
|---|---|---|---|
| +0x00..+0x20 | `0x80E268..` | R_cam→world rotation, 9×f32 (row-major) | computed from rot @ `0x6BA6C..` |
| +0x24..+0x44 | `0x80E28C..` | R_world→cam rotation, 9×f32 | |
| +0x120/+0x124/+0x128 | `0x80E388..` | t = camera center in world (f32 ×3) | |
| +0x12C | `0x80E394` | **fx** (px) | `1167.0f` (`0x4491E000` @ `0xEB868`) |
| +0x130 | `0x80E398` | **fy** (px) | `1167.0f` (`0x4491E000` @ `0xEB86C`) |
| +0x134 | `0x80E39C` | **cx** (u principal point, px) | `376.0f` (`0x43BC0000` @ `0xEB870`) |
| +0x138 | `0x80E3A0` | **cy** (v principal point, px) | `240.0f` (`0x43700000` @ `0xEB874`) |
| +0x13C/+0x140/+0x144 | `0x80E3A4..` | rot_x = −π/2+pitch, rot_y = roll, rot_z = −π/2+yaw | −1.58825, 0.0, −1.5707963 (`0xEB890..0xEB898`) → pitch −1.0°, roll 0, yaw 0 |
| +0x148..+0x190 | `0x80E3B0..` | derived: `1/fx²` @+0x148, `fx*R…`/`fy*R…` products, R-differences | computed by `0x21140` |

`0x20F14` uses `+0x12C` as fx and `+0x130` as fy (`0x20F34/0x20F58`); the hook doc's `fy=[0x80E398]` matches +0x130. ROM defaults verified byte-exact in the EXE `.bin`. [VERIFIED]

### 3.2 Projection helpers `[VERIFIED]`

- `0x208A8(model, &out1, &out2, &out3, X, Y, Z)`: **world→camera**: `cam = R_wc · (P − t)`
  (`sub` vs `+0x120/124/128`, then rows of `+0x24..0x44`).
- `0x207D0(model, range, …)` → **u = cx + fx·cam_x/cam_z** (`div` `+0x12C`/`cam_z`, `mul` cam_x, `add` `+0x134`).
- `0x2083C(model, range, …)` → **v = cy + fy·cam_y/cam_z** (same with `+0x130`/`+0x138`).
- `0x20724(model, &u, &v, X, Y, Z)` = `0x208A8` + `0x207D0/0x2083C` (full pinhole projection of a world point).
- `0x20F14(model, &out_X, &out_Y, H, x_px, y_px)` — **ground-plane intersection at height H** (Area 3 core, §3.3).
- Horizon: `0x6BB14..0x6BB44`: `[0x80CDC4] = 0x207D0(model, 5000.0f, 0, 0)` = **u_horizon ≈ 375.98 px**,
  `[0x80CDC8] = 0x2083C(...)` = **v_horizon ≈ 219.93 px** (ROM defaults) [VERIFIED].

### 3.3 `0x20F14` — ground-plane ray intersection (exact equations, `[VERIFIED]`)

Args: `r4`=model, `r5`=&out_X, `r6`=&out_Y, `r7`=H, stack: x_px, y_px. Body (all float ops decoded):

```c
float xn = (x_px - cx) / fx;              // fx = model+0x12C, cx = +0x134  (0x20F30..0x20F48)
float yn = (y_px - cy) / fy;              // fy = model+0x130, cy = +0x138  (0x20F54..0x20F6C)
float d0 = R[0][0]*xn + R[0][1]*yn + R[0][2];   // R = model+0x00..0x20 (cam→world)
float d1 = R[1][0]*xn + R[1][1]*yn + R[1][2];
float d2 = R[2][0]*xn + R[2][1]*yn + R[2][2];
float lambda = (H - t_z) / d2;            // t_z = model+0x128               (0x20FA8..0x20FB8)
*out_X = t_x + d0 * lambda;               // t_x = model+0x120               (0x20FC0..0x21010)
*out_Y = t_y + d1 * lambda;               // t_y = model+0x124               (0x21014..0x21058)
return *out_Y;
```

i.e. `P = t + λ·R_cw·(xn, yn, 1)` with `P.z = H` ⇒ `λ = (H − t_z)/(R[2]·d)`. Pair-width triangulation is
**not** used; range comes from the ground-plane intersection. `[VERIFIED]`

### 3.4 Range computation & saturation `[VERIFIED]`

- In the per-class struct builder `0x6D4FC` (`0x6D500..0x6D740`): `[struct+4] = node+0x52`, `[struct+8] = node+0x54`;
  projects the pixel at ±500 m via `0x20724` (`0x43FA0000` = 500.0f, `0xC3FA0000` = −500.0f) to get the
  ray direction; if `y_px < (1 + v_horizon-ish)` ⇒ **`[struct+0x0C] = 1000.0f` (0x447A0000), `[struct+0x10] = 0`**
  (horizon-above saturation, `0x6D5D4..0x6D5F8`); else `0x20F14(model, &struct+0x0C, &struct+0x10, H = 0.5f, x, y)`
  — **`seth r7,#0x3F00` = 0.5f @ `0x6D61C..0x6D628`** ⇒ X,Y at headlight height **H = 0.5 m** [VERIFIED].
- `struct+0x14` = EMA of X with per-class weight `[cal+4]` (or `[cal+0]`), clamped to
  `[0x80C1B8]`/`[0x80C1C8]` (`0x6D63C..0x6D6D4`).
- **`[struct+0x18] = dist_out = min(cal_param+8 + struct+0x14, cal_param+0xC)`** (`0x6D6D8..0x6D6FC`) —
  per-class range clamp (e.g. Class 2 max 450 m = Rec+0x30).
- `0x75204(x,y)` (→ `node+0x4E`): projects at 10000.0f (`0x461C3F9A`), subtracts roi_x/roi_y, `ftoi`, then
  bilinear LUT remap over `u16[0x80BD34..0x80BD40]`, clamped to `[0x80BD38]..[0x80BD3C]` — a normalized
  16-bit vertical coordinate [VERIFIED code path, HYPOTHESIS exact semantics].
- Published range: `0x6DF40..0x6DFF0` selects per `[0x80C88C]` and writes **`[0x80C884] = range_m`**
  (default `[0x80C1A8]` when none; per-class `min(struct+0x18)` for cls 1/2/3). `[0x80C888]` = valid flag,
  `[0x80C88C]` = selected class (0 none, 1/2 class, 3 other, 4 forced-clear). [VERIFIED]
- HS-CAN angle `q` (sig 71, from `[0x82C8FC/0x82C900]`): `q = clamp(trunc((v_horizon − y_px)/fy · 5729.578125 + 512.5), 1, 1022)`
  (`5729.578125f = 0x45B30CA0`) — [VERIFIED in docs/m32r/hook_0x2548c_trace.md].

---

## 4. Light classifier & reject filters (Area 4)

### 4.1 Per-frame classifier pipeline — `0x5CD5C` `[VERIFIED]` call order (40 submodules)

```
0x526FC → 0x61F4C   slot0 24×25 px integral-image + 5-stage Viola–Jones Haar cascade → node+0x11 bit7
                    (sat bypass at 0x52770: if node+0x7B > [0x80C1E2]+2 → clear icon reject)
0x52BDC → 0x61BA0   slot1 Haar → node+0x13 bit6/7
0x52B84 (if [0x80BDCC+0x24D]==0) → 0x61BA0  slot2 10-weight linear icon classifier (0xDB38C..) → node+0x14 bit1/2
0x6040C, 0x60314   (if u8[0x80C810]==1)
0x5AD04, 0x54528, 0x54388 (highway divider gate → node+0x0D bit7), 0x56DDC, 0x58688, 0x5701C, 0x572DC,
0x57460, 0x57E08, 0x58964, 0x58AB4 (HB self-glare filter → node+0x0E bit7), 0x58288 (roadside sign/reflector
                    → node+0x0E bit6), 0x58200, 0x58B94, 0x592F0, 0x5959C, 0x55C9C,
0x52EEC (if [0x80BDCC+0x24D]==0: color LUT 0xE1538), 0x53490 (364-stump AdaBoost 0xDD0C0),
0x5FDC0, 0x5F8B0, 0x5F4A0, (if ==1: 0x5F384, 0x5EF80 mono path), 0x5A854, 0x561A8, 0x56230, 0x563F0,
0x562AC, 0x56330, 0x563A0, 0x56590 (upper streetlight/sign height filter → node+0x0E bit5),
0x5644C, 0x56554, 0x56488, 0x564B0, 0x56518,
(if ==1: 0x5ADD0 else 0x5B678 vehicle acceptor → node+0x0F bit6), 0x5C0E8 (single-light accept → node+0x0F bit7),
0x537F4, 0x70D08, 0x545C0, 0x53F58, 0x5374C, 0x70D3C, 0x5EE68
```

### 4.2 Final class select — `0x6D754` (`AHB_class_select`, 952 B) `[VERIFIED]`

Iterates active list from `[0x8050A0]` (`node = node->next`), computes `node+0x15`:

- clear `+0x15` bits0–1;
- if `node+0x0F` bit7 set (Class-2 candidate) and bit6 clear and `node+0x7A == 0`:
  `score = |200 − node+0x7B| · (s16[0x80C01C+0x0E]/10000.0f) + s16[0x80C01C+0x0C]`
  (0x43200000 = 10000.0f); if `score > utof(node+0x6C)` → `bset #3, node+0x15`, else if
  `!(node+0x17 bit7) && node+0x6C==0 && node+0x7A==0 && node+0x7B < 240` → `bclr #3`;
  same for bit4 with `node+0x6E` (`0x6D858..0x6D924`);
- if `node+0x0F` bit7 → `node+0x15 = (.. & 0xFC) | 2` (**Class 2 = oncoming headlight**);
- `+0x0F` bit6&bit7, or bit6 + (`+0x0D` bit1 / `+0x10` bit7 / `+0x14` bit4 …) → class **1** (preceding taillight);
- if `[0x80C898] == 1`: geometric gate — `node+0x5A ≥ −200.0f` (0xC079999A), `node+0x5C ≤ 1.95` (0x3FF33333),
  `node+0x28 ≥ −1.0f`, `node+0x2C ≤ 0.9f` (0x3F666666), `u_horizon − 50.0f < node+0x52`,
  `node+0x54 ≤ 10.0f + [0x80CDC4+4]` → `bset #0` → class bits |= 1;
- fallback: if `(node+0x15 & 3) == 0` → `node+0x15 |= 3` (**Class 3 = other**).

### 4.3 Per-class target pick — `0x6DB0C..0x6DB9C` `[VERIFIED]`

After `0x6D754`: walk list; `cls = node+0x15 & 3`; keep the node with **max `y_px` (ldh +0x54)** per class:
class 2 → `[0x80CC34]`, class 1 → `[0x80CC58]`, class 3 → `[0x80CC7C]`
(struct base = `0x80CC7C − (cls−1)*36`). Then `0x6D4FC(struct, cal_block, cls−1)` for each with cal blocks
`0x80C1AC` / `0x80C1BC` / `0x80C1CC`.

**36-byte class struct** (`0x80CC34` = Class 2, `0x80CC58` = Class 1, `0x80CC7C` = Class 3) `[VERIFIED]`:

| off | content |
|---|---|
| +0x00 | node ptr (0 = none) |
| +0x04 | x_px (s32) |
| +0x08 | y_px (s32) |
| +0x0C | X_world instant (f32; 1000.0f if above horizon) |
| +0x10 | Y_world instant (f32; 0 if saturated) |
| +0x14 | X smoothed (EMA, clamped) |
| +0x18 | **dist_out (m)** = min(cal+8 + X_smooth, cal+0xC); default `[0x80C1A8]` when no node |
| +0x1C | 2 (valid marker) |
| +0x20 | class id (0/1/2 stored) |

Final selection `0x6DD00..0x6E0B0`: per-class age counters `[0x80CCA0/A4/A8]` (clamp 1000); oncoming (cls 2)
gates: node != 0, struct+0x20 == 2, lateral `|[0x80CC6C]−[0x80CC48]| > [0x80C198]`, age `[0x80CCA4] ≥ [0x80C19C]`;
preceding (cls 1) gates with `[0x80C188/18C/190/194]`; writes `[0x80C88C]` = chosen class, `[0x80C884]` = range,
`[0x80C888]` = valid; forced-clear paths via `[0x80C874]==1 && [0x80C1DC]==0`, `[0x80CC20]`, `[0x80C8A8]` bit7,
`[0x80DBBC]`. [VERIFIED]

### 4.4 Rec 27–29 (AHB calibration records) — raw bytes `[VERIFIED]` from the cal `.bin`

Flash `0x9081B4` (Rec 27, EU/Focus), `0x90827C` (Rec 28, factory), `0x908344` (Rec 29), each 0xC8 B.
Decoded (big-endian), shared layout; differences noted:

| Rec off | type | Rec 27 | Rec 28 | Rec 29 | meaning |
|---|---|---|---|---|---|
| +0x00 | f32 | 11.11 | 13.89 | 11.11 | **V_ON m/s** (40/50/40 km/h) — RAM `0x80BCC0+0x00` patched at runtime from `[0x82C230]` |
| +0x04 | f32 | 8.61 | 11.67 | 8.61 | **V_OFF m/s** (31/42/31 km/h) — speed hysteresis vs `[0x80C8E0]` @ `0x6CABC`/`0x6CAEC` |
| +0x08 | u32 | 0 | 0 | 0 | — |
| +0x0C | f32 | 100.0 | 100.0 | 100.0 | — (→ `0x80BCC0+0x0C` used as lux scale @ `0x6CA14`) |
| +0x10 | u32 | 10000 | 10000 | 10000 | bright/urban lux threshold (mlux) |
| +0x14 | u32 | 4000 | 4000 | 4000 | dark lux threshold (mlux) — `0x80BCC0+0x08` |
| +0x18/+0x1C | u32 | 2 / 5 | 2 / 5 | 4 / 6 | mode flags |
| +0x20 | u32 | 80 | 80 | 80 | — |
| +0x24 | f32 | 33.33 | 33.33 | 33.33 | — |
| +0x28 | f32 | 28.05 | 28.05 | 28.05 | — |
| +0x2C | f32 | **600.0** | 600.0 | 600.0 | distance threshold (m) |
| +0x30 | f32 | **450.0** | 450.0 | 450.0 | Class-2 max range (m) |
| +0x34 | f32 | **150.0** | 150.0 | 150.0 | distance threshold (m) |
| +0x38 | f32 | **300.0** | 300.0 | 300.0 | distance threshold (m) |
| +0x3C | u32 | 0 | 0 | 0 | — |
| +0x40 | u8 | 180 | 180 | 200 | — |
| +0x44 | f32 | −1.6 | −0.1 | −0.4 | curve coeff |
| +0x48 | f32 | 11.11 | 18.0 | 20.0 | — |
| +0x4C | u8[4] | 04 00 18 01 | 06 00 24 00 | 0E 00 2A 00 | packed: +0x4E sat offset (4/6/14), +0x50 intensity (120/130/170) |
| +0x50 | u8 | 120 | 130 | 170 | color-LUT threshold (`spot+0x06 > Rec+0x50`) |
| +0x54 | f32 | −0.6 | −0.1 | −0.6 | — |
| +0x58 | u8[4] | 04 00 08 00 | 08 00 09 00 | 04 00 08 00 | packed |
| +0x5C | s16 | **20** | **−100 (0xFF9C)** | **20** | roadside-filter y-margin px (RAM `0x80C362`) |
| +0x5E | u8 | 0 | 0 | 0 | — |
| +0x5F | u8 | **20** | **0** | **20** | roadside-filter extra wait frames (RAM `0x80C366`) |
| +0x60 | f32 | 20.0 | 35.0 | 20.0 | roadside-filter X at range (m) |
| +0x64 | f32 | −1.5 | −1.0 | −1.5 | roadside-filter Y offset (m) |
| +0x68 | u8 | 8 | 11 | 8 | min `node+0x82` frames for `+0x0F` bit2 (`0x564FC`) |
| +0x6C | f32 | 6.0 | 4.5 | 6.0 | streetlight height Z @250 m (m) → `node+0x0E` bit5 |
| +0x70 | u8 | 0 | 1 | 0 | classifier mode (0 = color/EU, 1 = mono) |
| +0x72 | s16 | 800 | 80 | 800 | max track age for `node+0x81` (`0x5A290`) |
| +0x74..+0x8F | 6×f32+u32 | **P1 (Normal)**: 4,4,0,4,10,4,60 | P1': 4,4,0,4,5,4,60 | 2,2,0,2,3,2,30 | dark-confirm #1/#2 (s), min floor (s), std hold (s), highway hold (s), curve/urban exit hold (s), hold distance (m) |
| +0x90..+0xAB | same | **P2 (Fast)**: 3,3,0,3,8,3,30 | 3,3,0,3,4,3,30 | 1,1,0,1,2,1,30 | |
| +0xAC..+0xC7 | same | **P0 (Slow)**: 6,6,1,6,16,5,121 | 6,6,1,6,8,5,121 | 4,4,0,4,5,4,60 | |

Runtime loading `[VERIFIED]`: dispatcher `0x64078` calls per-struct loaders with RAM dest + `[0x805EC0]`
cal-blob base: `0xAFEE0→0x80C080` (0x160 B from blob+0x790), `0xAFD34→0x80BCC0` (0x80 B from blob+0x594,
then words +0x00/+0x04/+0x08/+0x0C patched from the `[0x82C230]` config struct — runtime/UDS-settable
V_ON/V_OFF), plus `0x80BD10, 0x80BD24, 0x80BDCC, 0x80C01C, 0x80C49C, 0x80C1E0, 0x80B968, 0x80BC9C,
0x80BCB0, 0x80C534, 0x80C514, 0x80BC74, 0x80CDD0, 0x80C050, 0x80CD98, 0x80C38C, 0x80C3D8`.
Per-field RAM mirrors (speed hysteresis, distance thresholds 600/450/150/300, urban/dark lux hysteresis)
are documented in [docs/m32r/ahb_road_sign_false_dip.md](../m32r/ahb_road_sign_false_dip.md) §2 (200/200 B
mapped) — consistent with the bytes above.

### 4.5 Anti-sign / streetlight / saturation logic (summary, cross-checked)

- Roadside reflector/sign filter `0x58288` → `node+0x0E` bit6: rejects only `node.y_px ≥ v_horizon + Rec+0x5C`
  after `node+0x4C > node+0x4E + Rec+0x5F` frames, with X/Y projection limits Rec+0x60/+0x64; permanently
  bypassed once the vehicle acceptor `0x5B678` set `node+0x0F` bit6; **saturation bypass**: if
  `node+0x7B ≥ [0x80C1E2] + Rec+0x4E` (0x5863C/0x58B34/0x5BC38/0x52770 skip all three filters).
  [VERIFIED in ahb_road_sign_false_dip.md; Rec bytes above]
- HB self-glare filter `0x58AB4` → `node+0x0E` bit7; upper streetlight/sign height filter `0x56590`
  (Rec+0x6C, Z @ 250 m) → `node+0x0E` bit5; Haar icon cascade `0x61F4C` → `node+0x11` bit7;
  color LUT `0x52EEC` (table `0xE1538`) + 364-stump AdaBoost `0x53490` (table `0xDD0C0`) with
  `spot+0x06 > Rec+0x50`.

---

## 5. AHB top-level state machine & HS 0x298 packing (Area 5)

### 5.1 Entry & environment adaptation — `0x6C738..0x6D4FC` (`0x6C754` = AHB_req_calc site) `[VERIFIED]`

Registers: `r9 = 0x80CBE4` (state struct), `r10 = 0x80C860`, `r11 = 0x80BCC0` (active cal).

- `0x64058(0x804E88, 0, 0x80CBE4, 0x80C860, 0x80BCC0)`; if `u8[0x80CDD5] != 0` → `0x6E8B0`.
- **Ambient lux**: raw `u32[0x80C8C0]` (mlux, 0..15,000,000); EMA into `[0x80CBE4+0x48]` with gain
  `0.5f` if lux ≥ cal+0x08 else `0.001f` (0x3F000000 / 0x3A83126F); `[r9+0x40] = sqrt([0x80C8E0]/[0x80C8E8])`
  or 100000.0f (0x47C35000) if smoothed lux ≤ 0.001 (`0x6C77C..0x6C7F0`; 0xD3160=sqrt [HYPOTHESIS]).
- **Curve metric EMAs**: `[r9+0x34] += [0x80CD20]·(1 − w)`, `[r9+0x38] += [0x80CD28]·w` where `w` =
  `cal+0x34·[0x80C8E0]·[0x80B96C] + cal+0x38·[0x80B96C]²`-style blend (`0x6C800..0x6C8B8`).
- Gate: `[0x80C8BC]==1` and `[r10+0x14]==1` and `utof(cal+0x40) ≤ [r9+0x34]` and `utof(cal+0x48) ≥ [r9+0x38]`
  → set `[r9+0x3C]` (`0x6C8B8..0x6C968`).
- Timer `[r9+0x2C]` (init 32 if `[0x804E88]==0`, decrement) (`0x6C994..0x6C9E8`).
- **Dark flag** `[r9+0x04]`: bit7 set → if smoothed lux > utof(cal+0x08) clear bit7; bit7 clear →
  if smoothed lux ≤ utof(cal+0x0C) set bit0 (`0x6C9E8..0x6CA38`).
- **Speed hysteresis**: `[0x80C8E0]` (f32 speed m/s) compared with cal+0x00 (V_ON, `0x6CABC`) and
  cal+0x04 (V_OFF, `0x6CAEC`); `[r9+0x0C] = ftoi([0x804E60]+0x34 / [0x80B96C])`; `[r9+0x00] = 1`.
- `[r9+0x08]` = 0 if (`[0x80C8BC]==1 && [r9+4] bit7 && [r9+0x3C]==1`) else 1; `[0x80C8A8]` bit0 mirrors
  `[r9+0x08]` (`0x6CA38..0x6CAB0`).
- Profile timers P0/P1/P2 from cal+0x74..0xC7 drive the dark-confirm / hold logic in `0x6CB10..0x6D4FC`
  (per-field semantics in ahb_road_sign_false_dip.md §2; exact transition table [HYPOTHESIS] — not
  line-by-line traced here).

### 5.2 Node scan / azimuth — `0x6E0B4..0x6E8B0` `[VERIFIED]` structure

- Projects the 4 ROI corners via `0x207D0/0x2083C` minus roi_x/roi_y → scan window (`0x6E10C..0x6E1B0`).
- Walks active list `[0x8050A0]`: skips nodes with `+0x0F` bit7&bit6 combos, accumulates max
  speed `[sp+0x28]` vs `[0x80B96C]`, counts paired nodes (`node+0x08 != 0`), ORs `+0x0F` bit7 and
  `+0x0D` bit0 into the output arg; for the best node computes azimuth via `0x20B40`
  (full-sensor coords `+roi_x/+roi_y`, model `0x80E268`) → `[0x80CC28]`, node → `[0x80CC30]`;
  writes `[0x80CC04]`; returns `ftoi(0.5f + maxspeed/[0x80B96C])` (`0x6E880..0x6E898`).
- Highway/urban modes: `[0x80C848]==1` or `[0x80C878]==2` switch which config row of `[0x804E60]` is used
  (`0x6E1B0..0x6E1E8`, `0x6E57C..0x6E5F0`).

### 5.3 Publish to AHB_PUB_OUT & HS 0x298 TX builder `[VERIFIED]`

- `AHB_PUB_OUT` = **`0x82C88C`, 52 B** copied by `0xAF9A4` at `0x25170` in the TX builder; fields used by
  the builder: `+0x10` = req (sig 70), `+0x24` = **range f32** (`0x82C8B0`), `+0x28` = **state** (`0x82C8B4`),
  `+0x2C` = **class** (`0x82C8B8`); `[0x82C8FC]` = sig 71 valid (0/1/3), `[0x82C900]` = sig 71 value.
  Writers: `0xAF75C..0xB0400` (init: `0x82C88C+0x3C=15`, `+0x44=255.0f`, `+0xB0=1`, …).
- TX builder **`0x250D0..0x25498`** (called from `0x24650`, PDU 0 = 0x298, buffer `0x807C44..0x807C4B`):
  stages each signal through the 4-byte staging word `0x8079C4` + `Com_SendSignal(0x2A120)`:
  sig 76 (b3[2:1]), sig 71 (b4[7], from `[0x82C8FC/0x82C900]` via `0xAFA4C`), sig 70 (b4[4:3] = AHB req,
  `[0x82C88C+0x10]`, mapping 3 if invalid), sig 72 (b3[2:1]), sig 80, sig 79/78/81 (LKA, b5), sig 77 (b6[6:5]),
  **sig 75 (b7) @ `0x25390..0x253D0`: `q = ftoi(round([0x82C8B0] / 2.5f))`** — `fdiv` by 0x40200000 (2.5f),
  +0.5f/−0.5f round, `ftoi` (0xD28D0) → 2.5 m/LSB;
  **sig 74 (b6[1:0]) @ `0x253D4..0x25428`: `[0x82C8B4]` map 0→0, 1→1, 2→2, else→3**;
  **sig 73 (b6[3:2]) @ `0x2542C..0x2547C`: `[0x82C8B8]` map 1→0, 2→1, 3→3, invalid→2**
  (so state=2,cls=2 → b6[3:0]=0x06; state=2,cls=1 → 0x02; state=1,cls=3 → 0x09).
- Hook site **`0x2548C`** (Tier-0 stub `0x1013C` overwrites b0[1:0]:b1 and b2 = `min(u32[0x80C8C0]>>10, 63)`
  lux6) — [VERIFIED in docs/m32r/hook_0x2548c_trace.md].

---

## 6. Key RAM map summary

| address | content |
|---|---|
| `0x8050A0` | active tracker list head (u32) |
| `0x80509C` | free tracker list head (u32) |
| `0x805098` / `0x8050AA` | tracker grid counters |
| `0x811260..0x81CE60` | 200 × 0xA0 tracker nodes |
| `0x81120C` / `0x819140` / `0x819190` / `0x819191` | spatial-hash cells / band counts / count / permutation |
| `0x80E674` | 18-byte peak records (max 500) |
| `[0x810A9C]` | 24-byte blob records (frame buf + 0x1400) |
| `[0x80CD58]`, `u8[0x80CD5C]` | 20-byte spot array + count |
| `0x80C930` | ROI struct ptr (`+0x54` roi_x, `+0x5A` roi_y, `+0x5C` roi_y2) |
| `0x80E268` | camera model (§3.1); `0x80CDC4/0x80CDC8` = u/v_horizon |
| `0x80BCC0` | active AHB cal struct (V_ON/V_OFF @ +0x00/+0x04 patched at runtime) |
| `0x80C080..0x80C5xx` | scattered Rec 27–29 mirrors (loaders `0xAFB68..0xAFE68`) |
| `0x80C8C0` | raw ambient lux (mlux u32); `0x80C8E0/0x80C8E8` speed/gain f32; `0x80C8BC` mode; `0x80C8A8` flag |
| `0x80CBE4` | AHB state struct (+0x04 state word, +0x2C timer, +0x34/+0x38 curve EMAs, +0x40 metric, +0x48 smoothed lux) |
| `0x80CC34/0x80CC58/0x80CC7C` | 36-byte class structs (Class 2 / 1 / 3) |
| `0x80C884` | published range (m); `0x80C888` valid; `0x80C88C` selected class; `0x80CC28/0x80CC30` azimuth/best node |
| `0x82C88C` (52 B) | AHB_PUB_OUT → HS 0x298 (+0x10 req, +0x24 range, +0x28 state, +0x2C class) |
| `0x82C8FC/0x82C900` | sig 71 valid/value (vertical angle q) |
| `0x807C44..0x807C4B` | CAN TX PDU 0 (0x298) buffer |

## 7. Open items / hypotheses

- `[HYPOTHESIS]` `0xD3160` = sqrtf (single-f32-arg, used in lux and LUT paths).
- `[HYPOTHESIS]` exact P0/P1/P2 profile transition table inside `0x6CB10..0x6D4FC` (field meanings verified, transitions not line-traced).
- `[HYPOTHESIS]` node `+0x09`, `+0x6A` (0x7530), `+0x70` exact semantics beyond the uses cited.
- `0x80BCA0/0x80BCA2` = image width/height globals (752/480 cross-checked at `0x6BC2C/0x6BC4C`).
- Blob stage `0x742D4` internal thresholds (2/4/8/16/28/36/72/200/255/1000 f32 constants) mapped by
  value only; exact per-field use not line-traced.
