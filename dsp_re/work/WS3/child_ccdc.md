# WS3-CCDC: CCDC/VPFE capture configuration & frame buffers (child notes)

Target: TMS320DM6437 CCDC (VPFE) @ 0x01C70400, Aptina MT9V024 752x480 sensor.
All addresses/values below read from `dsp_full.dis` / `dsp_mem.py` (post-cinit). Tags: [VERIFIED] = read end-to-end in disasm/data; [HYPOTHESIS] = inferred.

## 0. Device / call structure [VERIFIED]
- CCDC DEV entry at 0x80000090 (cinit): `{0xABC5, "/CCDC" @0x8110E19E, 0x80A5674C, 0,0,1, 0x80000B50, 0x80A56430}`. Runtime ops vtable copied to **0x80A5674C** from const table at **0x812172FC**:
  `0x812172FC: 0x80A5674C` then ops: `[0]=0x811D197C [1]=0x8121E3A0 [2]=0x811D1820 [3]=0x811D19C0 [4]=0x811D1EF0 [5]=0x811D1FAC [6]=0x811D2354 [7]=0x811D2488 [8]=0x811D2714 [9]=0x811D2ABC ...`
  (const table at 0x81217300; runtime copy at 0x80A5674C, dumped verbatim).
- GIO create for "/CCDC" at 0x811C9F30..0x811C9F64 (CALLP 0x812197e0 with A4=0x81109F91 "/CCDC"): builds create-params at **0x80000BF0 = {0x80000B64, 0x80000BAC, ...}** (0x811c9f4a `STW B1,*+B6[1]` B1=0x80000BAC; 0x811c9f52 `STW A2,*+B6[0]` A2=0x80000B64). So channel object = **0x80000B64** (0x48 B, zeroed), params struct = **0x80000BAC**.
- Config fn = ops[3] = **0x811D19C0** (fphead at 0x811D19BC). Prologue: `811d19c4 MV A4,A12`, `811d19e4 MV.S2X A8,B10`, `811d1a84 LDW *+B10[1],B11` → B10 = create-params 0x80000BF0, **B11 = *+B10[1] = 0x80000BAC** (params). `811d1af4 MVK 0x0400,A12` + `811d1b00 MVKH 0x1c70000,A12` → **A12 = 0x01C70400** (CCDC base). All `STW *+A12[n]` below are MMR 0x01C70400+4n.

## 1. Params struct 0x80000BAC [VERIFIED dump, post-cinit; no runtime writes found — only reads at 0x811C9F30, 0x811C9A68/0x811C9C38 read 0x80000BE0 as LDHU, 0x811CAC98 reads 0x80000BE8]
```
80000BAC: 0 0 6 0 0 0 0 0 0x32 4 0x320 0x3E8 0 0x2F0 0 0x1E0 0x32   (p0..p16)
          0 0 6 0 0 0 0 0  50  4  800   1000  0  752   0  480   50
```
i.e. p2=6, p8=0x32(50), p9=4, p10=0x320(800), p11=0x3E8(1000), p13=0x2F0(752), p15=0x1E0(480), p16=0x32(50). Size 0x44 (17 u32) matches record at 0x81215E10 `{0x44, 0x80000BAC, 0,0, 6,0,0,0,0, 0x32,4,0x320,0x3E8,0,0x2F0,0,0x1E0,0x32, 0}` (an inline copy in the create descriptor). Struct is .cinit-initialized (0x80000BAC is outside all 21 loaded sections; values come from .cinit records applied by dsp_mem). Frame size computed from it in open fn: 0x811c9a88-0x811c9aae `LDW *+B10[0],B0` (B10=0x80000BE8→480), `LDW *+A10[0],A0` (A10=0x80000BE0→752), `MPY32 B0,A0,B0`, `ADD B0,B0,B0` → **752*480*2 = 0xB0400 bytes/frame**.

## 2. MMR values written by 0x811D19C0 (A12=0x01C70400) [VERIFIED disasm + computation; values replicated in work/WS3/calc_mmr.py]
C64x EXTU semantics verified against SPRU733/E2E + cl6x round-trip: `EXTU src,A,B` → `(src>>((B-A)&31)) & ((1<<(32-B))-1)`; `SET src,A,B` sets bits A..B; printed `CMPLTU cst,reg,dst` → reg<cst.

| MMR | STW addr | value | derived from |
|---|---|---|---|
| SYN_MODE +0x08 | 0x811d1bb8 `STW B1,*+A12[2]` | **0x00030600** | SET(p7\|(p5\|2*(p6\|((p4\|((p2\|((p3\|2p1)<<3))<<2))<<3))<<2),16,17) → bits 9,10 (p2=6 → DATSIZ field) + bits 16,17 |
| HD_VD_WID +0x0C | 0x811d1bec `STW B0,*+A12[3]` | **0x00320003** (see note) | p8=50<<16 (0x811d1bd4 `SHL B1,0x10,B1`) \| (p9-1)=3; strict dataflow also shows a masking EXTU chain (0x811d1bd8-0x811d1be8) that would give 0x0FFF0003 — see "unresolved" |
| PIX_LINES +0x10 | 0x811d1c0c `STW A3,*+A12[4]` | **0x03E7031F** | (p11<<16)-0x10000 \| (p10-1) → lines=1000-1=0x3E7 in [31:16], px/line=800-1=0x31F in [15:0] |
| HORZ_INFO +0x14 | 0x811d1c2c `STW A4,*+A12[5]` | **0x000002EF** (751) | EXTU(p13-1,17,17) \| EXTU(p13-1,17,1) = 751 \| 0 → NPH = 752-1 |
| VERT_START +0x18 | 0x811d1c38 `STW A4,*+A12[6]` | **0x00000000** | EXTU(p14,17,1), p14=0 |
| VERT_LINES +0x1C | 0x811d1c40 `STW A5,*+A12[7]` | **0x000001DF** (479) | A5 = EXTU(p15-1,17,17) (0x811d1b82/0x811d1b88) = 480-1 |
| CULLING +0x20 | 0x811d1c48 `STW B7,*+A12[8]` | **0xFFFF00FF** | MVK 0x00ff + MVKH 0xffff0000 (0x811d1bc8/cc) |
| HSIZE_OFF +0x24 | 0x811d1c50 `STW A3,*+A12[9]` | **0x000005E0** (1504) | A3 = p13+p13 (0x811d1c44 `ADD A3,A3,A4`, `[!A0] MV A4,A3` 0x811d1c4c) = 752*2 bytes/line |
| SDOFST +0x28 | 0x811d1c60 | **0** | |
| SDR_ADDR +0x2C | 0x811d1c68 | **0** (init; set per-frame in TSK_ccdc) | |
| CLAMP +0x30 | 0x811d1c70 `STW A0,*+A12[12]` | **0x10** (16) | MVK 16 (0x811d1c6c) |
| DCSUB +0x34 | 0x811d1c74 | **0** | |
| COLPTN +0x38 | 0x811d1c80 | **0** | |
| BLKCMP +0x3C | 0x811d1c84 | **0** | |
| VDINT +0x48 | 0x811d1c8c `STW A0,*+A12[18]` | **0x003101DF** | A5(479) \| EXTU(SET(0,16,30)+(p16<<16),1,1) → VDINT0[15:0]=0x1DF=479, VDINT1[31:16]=0x31=49 |
| ALAW +0x4C | 0x811d1c90 `STW B1,*+A12[19]` | **0x4** | MVK.L2 4,B1 (0x811d1c8a) |
| REC656IF +0x50 | 0x811d1ca0 | **0** | |
| CCDCFG +0x54 | 0x811d1ca4 `STW A1,*+A12[21]` | **0x8000** | SET(0,15,15) (0x811d1c9a) → bit15 |
| FMTCFG +0x58 | 0x811d1cac `STW B1,*+A12[22]` | **0x4000** | SET(0,14,14) (0x811d1ca8) → bit14 |
| VP_OUT +0x94 | 0x811d1cb4 `STW B0,*B4[0]` (B4=A12+148, 0x811d1cb0) | **0** | |

Register map confirmed against /tmp/dm6437.txt (SPRS345D Table 6-30): 0x08 SYN_MODE, 0x0C HD_VD_WID, 0x10 PIX_LINES ("pixels in a horizontal line and lines in a frame"), 0x14 HORZ_INFO, 0x18 VERT_START, 0x1C VERT_LINES, 0x20 CULLING, 0x24 HSIZE_OFF, 0x28 SDOFST, 0x2C SDR_ADDR, 0x30 CLAMP, 0x34 DCSUB, 0x38 COLPTN, 0x3C BLKCMP, 0x48 VDINT, 0x4C ALAW, 0x50 REC656IF, 0x54 CCDCFG, 0x58 FMTCFG, 0x94 VP_OUT. [VERIFIED]

Bit-field interpretation [HYPOTHESIS — SPRS345D text has only the summary table; field names from SPRU977 (DM643x VPFE UG) via web sources]:
- SYN_MODE=0x00030600: bits[10:8]=0b110=6 → DATSIZ=6 → **10-bit input** (MT9V024 10-bit) [HYP]; bits[13:12]=0 → INPMOD=0 → **raw CCD mode, not YCbCr/REC656** [HYP]; bit16=1 → VDHDEN (internal HD/VD timing gen) [HYP]; bit17=1 (reserved/undocumented in SPRUG03-era docs).
- VDINT=0x003101DF: VDINT0 fires 479 lines after VD (≈ last line of the 480-line active area; SPRU977 notes actual line = value+1), VDINT1 at line 49 [HYP on +1]. VDINT[31:16] is rewritten at runtime by the VD handlers (below).
- PIX_LINES=0x03E7031F: 800 px/line total (incl. blanking), 1000 lines/frame total; active area from HORZ_INFO/VERT_LINES = 752x480.
- HSIZE_OFF=1504=752*2 → **16 bits (2 bytes) per pixel stored in SDRAM** [VERIFIED value; interpretation per datasheet "line offset in bytes"]. Consistent with firmware's own frame-size computation 752*480*2=0xB0400.
- ALAW=4 → A-law table 4 selected (10→8 bit compression table) [VERIFIED value; HYPOTHESIS on interaction with 16-bit stride — see unresolved]. COLPTN=0, REC656IF=0, FMTCFG=0x4000 (bit14; FMT_ADDR0-7/FMT_HORZ/FMT_VERT not written → 0), CCDCFG=0x8000 (bit15).

## 3. Other CCDC writers [VERIFIED]
- **ops[2] = 0x811D1820** (0x811d1810 is NOP pad): B4=0x01C70400 (0x811d1834/0x811d184c). Loads struct A4 (arg1): A1=*A4[0], A0=*A4[1], A2=*A4[2], B3=*A4[4], and with range checks (`CMPLTU 1,A1`, `CMPLTU 0x4,A0`, `CMPLTU 0x4,A2`, `CMPLTU 0xf,B3` OR'd → [!B1] executes writes): writes `*+B4[12]`=CLAMP = EXTU(B3,27,27) | (EXTU(*A4[3],10,20)<<20) (0x811d1920), `*+B4[13]`=DCSUB = EXTU(*A4[5],18,18) (0x811d1938), `*+B4[14]`=COLPTN = *A4[6] (0x811d192c), `*+B4[15]`=BLKCMP = (EXTU(*A4[10],24,24)) | (EXTU(*A4[9],16,24)<<16) (0x811d1928), and `*+B4[22]`=FMTCFG bits[18:16] = *A0[0]<<16 preserved otherwise (`LDW *+B4[22]`, `CLR B0,16,18`, `OR`, `STW` at 0x811d194c-0x811d1970).
- **ops[6] = 0x811D2354** — the **VD0 ISR** (logs "VD0: no pend command active" 0x8110C835 / "VD0: READBLOCK frameInUse=%x" 0x8110C818): B5=0x01C70448 (VDINT) at 0x811d237c-0x811d2380; increments counter `dev[9][10] += dev[16][16]` (0x811d2374-0x811d238c `LDW *+B5[16],B0` / `LDW *+B4[10],B1` / `ADD` / `STW *+B4[10]`), then rewrites VDINT[31:16]: `A0 = (dev[9][10]+dev[16][16])>>16` via EXTU(B1,17,1) (0x811d23b0), `VDINT = (VDINT & ~0x7FFF0000) | A0` (CLR 16,30 + OR + STW 0x811d23b4-0x811d23ba).
- **ops[7] = 0x811D2488 → TSK_ccdc** (body 0x811D248C..0x811D2AB8, logs "VD1 Isr" 0x8110C851 at 0x811d2494): A12 = dev (0x80000B64); B10=0x10807CC4 (L2, 0x811d248c-90).
  - 0x811d24c2-0x811d24ca: `dev[9][10] = dev[16][15]`.
  - 0x811d25a8-0x811d25b0: **frame counter `dev[5]++`** (`LDW *+A12[5],A0; ADD A0,1,A0; STW *+A12[5]`) and `dev[9][8] = counter` (0x811d25b4).
  - 0x811d25b8-0x811d25c8: `dev[9][10]=0; dev[9][9]=0; dev[9]=A11` (A11 = *+A12[9], loaded 0x811d2554).
  - **0x811d25cc-0x811d25d4: `SDR_ADDR (0x01C7042C = *+B11[11], B11=0x01C70400 set 0x811d2504/0x811d2518) = *+A11[2]`** where A11 = *+A12[9] = current frame packet → packet[2] = SDRAM buffer address. **This is the per-frame SDR_ADDR ring write.**
  - 0x811d25d8-0x811d25f8: **VDINT update**: `VDINT = (VDINT & 0x80001FFF) | (EXTU(dev[16][16],17,1))` (CLR 16,30 at 0x811d25e8, EXTU 17,1 at 0x811d25f0, OR, STW *+B11[18] at 0x811d25f8).
  - 0x811d2600-0x811d2704: dispatch/queue logic with log strings "QUE_put: VD1 framePacket!=chanp->frameInUse framePacketFull=%x" (0x811d2578), "FULL_FRAME VD1 rmvque framePacketFull=%x" (0x811d2660/0x811d2664).
  - ops[8] = 0x811D2714: IOM_READ path, logs "IOM_READ CCDC_GETBLKFRAME chanp->blockFrame=%x" (0x811d2820), "IOM_READ: CCDC_READBLOCK chanp->blockFrame=%x" (0x811d28a8).
  - ops[9] = 0x811D2ABC: also writes SDR_ADDR: 0x811d2b34 `[!A0] STW B3,*+A11[11]` (A11=0x01C70400 at 0x811d2b1c/0x811d2b30), B3 = *+B10[2] (0x811d2af0), B10 = *+B4[0]; uses A4=0x10807CC4 (0x811d2b08).

## 4. Frame buffers [VERIFIED stores; ring semantics partly HYPOTHESIS]
Open fn 0x811C99F0 (called from video-task init at 0x811C9F12) stores into the CCDC dev object at 0x80000090 (B4 = A3+0x48, A3=0x80000048):
- 0x811c9a62 `STW A2,*B4[0]` → **0x80000090 = 0x800B1200**
- 0x811c9a60 `STW B2,*B5[0]` (B5=0x80000098) → **0x80000098 = 0x80161600**
- 0x811c9a78 `STW B1,*B6[0]` (B6=0x800000A0) → **0x800000A0 = 0x80211A00**
- 0x811c9a6e `STW A1,*A4[0]` (A4=0x800000E0) → **0x800000E0 = 0x802C1E00**
- 0x811c9a80 `STW A0,*A5[0]` (A5=0x800000E8) → **0x800000E8 = 0x80372200**
- 0x811c9a7a `STW B0,*B4[0]` (B4=0x80000128) → **0x80000128 = 0x80422600**
- 0x811c9a66 `STW B3,*A6[2]` (A6=0x80000048) → 0x80000050 = **0x80000E00**; also 0x811c9b60/0x811c9b64 → 0x800000B0 = 0x80000E00, 0x800000C0 = 0x80000E00.
- 0x811c9bb4/0x811c9bc8/0x811c9be0/0x811ca0d0: **0x804D2A00** (record {0x80000BE0, B10, A11} at 0x804D2A00/0x804D2A0C via 0x811c9bf8/0x811c9c0c/0x811c9bf0), and **0x801B1080 / 0x801B1000 / 0x801B0000** (0x811c9bcc, 0x811c9be0, 0x811ca0d0).
- The 6 big buffers: 0x800B1200, 0x80161600, 0x80211A00, 0x802C1E00, 0x80372200, 0x80422600 — consecutive, **stride 0xB0400 = 752*480*2 bytes = one frame at 16 bpp** [VERIFIED arithmetic]; 0x804D2A00 = 0x80422600+0xB0400 (start of a 7th region). 0x80000E00 is a small separate buffer. 0x801B0000..0x801B1080 = small region (~0x1080 B).
- Open-fn loop 0x811c9aa8-0x811c9ae8 calls memset-like 0x811FF2C0(A4=*+B11[2], A6=2*480*752=0xB0400, B4=0x80) and 0x8121BA10 per buffer slot (B11 walks 0x80000048+8k) — i.e. buffers are cleared and registered into a buffer pool ("strCCDCFramePacketsObj BUF-pool", string 0x8110ABAA used at 0x811D5868). [VERIFIED calls; exact pool layout not fully traced]
- **Current-frame pointer**: channel object 0x80000B64, field **[9] (0x80000B88) = current frame packet** ("chanp->frameInUse" per strings); TSK_ccdc reads A11 = *+A12[9] and writes SDR_ADDR = A11[2] (0x811d25cc-0x811d25d4). Frame counter at dev[5] = 0x80000B64+0x14 = **0x80000B78**, incremented at 0x811d25ae-0x811d25b0. [VERIFIED]

## 5. Interrupt hookup [partly VERIFIED]
- DSP system events 14/15/16 = **VDINT0/VDINT1/VDINT2 (VPSS-CCDC 0/1/2)** [VERIFIED, SPRS345D Table 6-21, /tmp/dm6437.txt line 20135].
- ISTP = 0x81221000 (0x8121fe84 `MVC A0,ISTP`, A0=0x81221000). Section 7 (0x81221000..0x81221200) = 16 stubs of 32 B each: e.g. 0x81221060: `STW B0,*B15--[2]; MVK 3,B0; STW B0,*+B15[1]; MVK 0xffff8b20,B0; MVKH 0x81210000,B0; B B0` → all branch to dispatcher **0x81218B20** with int number on stack. [VERIFIED]
- INTMUX writes in c_int00: 0x01800104=0x07020100, 0x01800108=0x0B0A0903, 0x0180010C=0xF040_0D0C (0x8121fe88-0x8121feb0). Exact mapping of events 14/15 to a CPU INT not fully resolved [UNRESOLVED]; the handler functions are identified via the device ops table: ops[6]=0x811D2354 (VD0 log strings), ops[7]=0x811D2488 TSK_ccdc (VD1) [VERIFIED via vtable + string refs 0x811d23d8/0x811d2494].

## 6. EDMA3 / L2 [VERIFIED data]
- 0x80A520B8 and 0x81213E48 both hold `{4, 0, 0x01C00000, 0x01C10000, 0x01C10400, 0x01C10800, 0, 0}` = EDMA3 CC0 0x01C00000 + TC0/TC1/TC2 0x01C10000/0x01C10400/0x01C10800 (DM6437 EDMA3 map, Table 6-7 in /tmp/dm6437.txt). No code refs found in refs.tsv (data tables).
- L2 table at **0x10807CB8..0x10807D0C** (dumped): `{{0x80A58000,0x7FFF},{0x80A58000,0},{0x80A68000,0x1FFF},{0x80A68000,0},{0x80A64000,0x1FFF},{0x80A64000,0},{0x10808000,0xFFF},{0x10808000,0}}` — pairs of {addr,len} over data sections 16-20 (0x80A58000/0x80A64000/0x80A68000) and L2 0x10808000. [VERIFIED dump; purpose HYPOTHESIS: region/descriptor table for L2/DMA or MPU.]
- **0x10807CC4** (initially 0) is loaded as B10/A4 in TSK_ccdc (0x811d248c-0x811d24ae) and ops[9] (0x811d2b08) and passed as an argument to the indirect calls (e.g. 0x811d24d8 `B.S2X A0` with A4=0x10807CC4) — likely a shared L2 flag/event/queue handle. [VERIFIED usage; exact role HYPOTHESIS]

## 7. Consumers
- Video task reads frames: "CCDC FiFO Frame -> Algo: %d" (0x811CA6A0), "CCDC Frame -> Algo: %d" (0x811CA74C), "CCDC_READBLOCK, status=%d, ptrFrame=%x" (0x811CA1D8), "Frame complete curptr=%x, lastptr=%x" (0x811CA8D4), "Frame complete FrameCnt=%x, GetCnt=%x" (0x811CA934), VSYNC resync logs (0x811CA2E8/0x811CA338). TSK_ROI_HIGH/MID/LOW, TSK_ROI_DMAJobHandler, TSK_ROI_BuildRoiList task names @ 0x8110D9E0-0x8110E219. [VERIFIED strings+refs]

## 8. Unresolved / caveats
- HD_VD_WID: strict register dataflow gives 0x0FFF0003 (an EXTU at 0x811d1bd8 appears to clobber the p8<<16 value), but p8=50/p9=4 clearly intend HDW=50/VDW=3 → 0x00320003; which value lands depends on same-packet write semantics — not fully resolved statically. [HYPOTHESIS: 0x00320003]
- The MMR-write block in 0x811D19C0 is guarded by `[B0] B 0x811d1ee8 / [!B0] STW` (0x811d1bb4/0x811d1bb8) where B0 accumulates param range-check flags (CMPLTU at 0x811d1b58-b98); with shipped params the flags are 0, so the block executes. Exact predicate forwarding across the B0-reuse at 0x811d1ba8-0x811d1bb0 not simulated. [HYPOTHESIS]
- ALAW=4 (10→8 compression table) vs 16-bit SDRAM stride (HSIZE_OFF=1504, frame=0xB0400): firmware itself computes 2 bytes/px, so SDRAM format is 16-bit/px; whether A-law is actually applied in the data path (vs just table selected) not resolved. [UNRESOLVED]
- Exact INTMUX mapping of VDINT0/1 events to CPU interrupts, and the full BUF-pool/QUE ring advance mechanics (which function rotates dev[9] to the next packet), not fully traced. [UNRESOLVED]
- Bit-field name mappings (DATSIZ/INPMOD/VDHDEN/FLDSTAT, CCDCFG bit15, FMTCFG bit14, VDINT line+1) come from SPRU977/TI E2E, not from /tmp/dm6437.txt (which only has the register summary) → [HYPOTHESIS].
