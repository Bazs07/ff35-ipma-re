# WS3 — Video & diagnostic data paths, TMS320DM6437 DSP firmware F1FT-14F397-BE (IPMA front camera)

Read-only static RE. Evidence: `dsp_re/dsp_full.dis` (dis6x v8.3.12), `dsp_re/refs.tsv`, `dsp_re/strings.tsv`,
`dsp_re/dsp_mem.py` (post-.cinit image), SPRS345D text (`/tmp/dm6437.txt`). DP = B14 = 0x80A569C0.
Every claim tagged **[VERIFIED]** (read end-to-end, addr + verbatim excerpt below) or **[HYPOTHESIS]**.
Sub-workstream reports: [WS3_MEAS_ASP_McASP.md](WS3_MEAS_ASP_McASP.md), [WS3_UART_VPBE.md](WS3_UART_VPBE.md),
[WS3_ENC.md](WS3_ENC.md), CCDC child notes `tools/dsp_work/WS3/child_ccdc.md`, MMR recompute `tools/dsp_work/WS3/calc_mmr.py`.

DM6437 CCDC base = **0x01C70400** (SPRS345D Table 6-30): 0x00 PID, 0x04 PCR, 0x08 SYN_MODE, 0x0C HD_VD_WID,
0x10 PIX_LINES, 0x14 HORZ_INFO, 0x18 VERT_START, 0x1C VERT_LINES, 0x20 CULLING, 0x24 HSIZE_OFF, 0x28 SDOFST,
0x2C SDR_ADDR, 0x30 CLAMP, 0x34 DCSUB, 0x38 COLPTN, 0x3C BLKCMP, 0x48 VDINT, 0x4C ALAW, 0x50 REC656IF,
0x54 CCDCFG, 0x58 FMTCFG, 0x94 VP_OUT. **[VERIFIED]** from /tmp/dm6437.txt.

---

## 1. /CCDC capture configuration

### 1.1 Driver structure [VERIFIED]
- BIOS DEV table (low DDR): `/CCDC` record at 0x80000090 with fxn table 0x80A5674C, copied at boot from const
  table **0x812172FC**: `812172FC: 80A5674C`, ops at 0x81217300:
  `[0]=0x811D197C [1]=0x8121E3A0 [2]=0x811D1820 [3]=0x811D19C0 [4]=0x811D1EF0 [5]=0x811D1FAC [6]=0x811D2354 [7]=0x811D2488 [8]=0x811D2714 [9]=0x811D2ABC`
  (dumped verbatim from image).
- `GIO_create("/CCDC")` at 0x811C9F64 (name 0x81109F91); create-params at **0x80000BF0 = {channel obj 0x80000B64, params 0x80000BAC}** (`811c9f4a STW B1,*+B6[1]` B1=0x80000BAC; `811c9f52 STW A2,*+B6[0]` A2=0x80000B64).
- MMR config function = ops[3] = **0x811D19C0**. Params struct B11 = `*+B10[1]` = **0x80000BAC** (`811d1a84 LDW *+B10[1],B11`); CCDC base A12:
  ```
  811d1af4   MVK.S1        0x0400,A12
  811d1b00   MVKH.S1       0x1c70000,A12      ; A12 = 0x01C70400
  ```
- Params struct 0x80000BAC (17 u32, .cinit record; no runtime writes found) [VERIFIED dump]:
  `p0..p16 = {0, 0, 6, 0, 0, 0, 0, 0, 0x32(50), 4, 0x320(800), 0x3E8(1000), 0, 0x2F0(752), 0, 0x1E0(480), 0x32(50)}`

### 1.2 MMR values written by 0x811D19C0 [VERIFIED disasm + recomputation, calc_mmr.py]
| MMR (0x01C70400+) | STW site | value | derived from |
|---|---|---|---|
| SYN_MODE +0x08 | 0x811d1bb8 | **0x00030600** | p2=6 → bits[10:8]=6; bits 16,17 set |
| HD_VD_WID +0x0C | 0x811d1bec | **0x00320003** (alt strict trace 0x0FFF0003 — see caveats) | p8=50<<16 \| p9-1=3 |
| PIX_LINES +0x10 | 0x811d1c0c | **0x03E7031F** | lines/frame-1 = 999, px/line-1 = 799 |
| HORZ_INFO +0x14 | 0x811d1c2c | **0x000002EF** (751) | p13-1 → 752 px/HD |
| VERT_START +0x18 | 0x811d1c38 | **0** | p14=0 |
| VERT_LINES +0x1C | 0x811d1c40 | **0x000001DF** (479) | p15-1 → 480 lines |
| CULLING +0x20 | 0x811d1c48 | **0xFFFF00FF** | const |
| HSIZE_OFF +0x24 | 0x811d1c50 | **0x000005E0 (1504 = 752×2)** | `811d1c44 ADD.L1 A3,A3,A4` (p13+p13) |
| SDOFST +0x28 | 0x811d1c60 | 0 | |
| SDR_ADDR +0x2C | 0x811d1c68 | 0 at init; **set per frame** (see §2) | |
| CLAMP +0x30 | 0x811d1c70 | **0x10** | const 16 (`811d1c6c MVK.S1 16,A0`) |
| DCSUB +0x34 / COLPTN +0x38 / BLKCMP +0x3C | 0x811d1c74/80/84 | 0 / 0 / 0 | |
| VDINT +0x48 | 0x811d1c8c | **0x003101DF** | VDINT0=479 (line 480), VDINT1=49 |
| ALAW +0x4C | 0x811d1c90 | **4** | const (`811d1c8a MVK.L2 4,B1`) |
| REC656IF +0x50 | 0x811d1ca0 | 0 | |
| CCDCFG +0x54 | 0x811d1ca4 | **0x8000** (bit15) | `811d1c9a SET.S1 A1,15,15,A1` |
| FMTCFG +0x58 | 0x811d1cac | **0x4000** (bit14) | `811d1ca8 SET.S2 B1,14,14,B1` |
| VP_OUT +0x94 | 0x811d1cb4 | 0 | B4 = A12+148 (`811d1c96 MVK.S2 148,B2`) |

Runtime re-writer ops[2] = **0x811D1820** (B4=0x01C70400 @0x811d1834/0x811d184c) updates CLAMP/DCSUB/COLPTN/BLKCMP and FMTCFG[18:16] from an arg struct with range checks (`CMPLTU 1,A1` / `0x4,A0` / `0x4,A2` / `0xf,B3`; writes at 0x811d1920-0x811d1970). [VERIFIED]

### 1.3 Interpretation
- Active area **752×480** (HORZ_INFO NPH=752, VERT_LINES=480, VERT_START=0) [VERIFIED values]; total frame window 800 px × 1000 lines incl. blanking (PIX_LINES) [VERIFIED value]. Matches Aptina MT9V024 752×480.
- **16 bits (2 bytes) per pixel in SDRAM**: HSIZE_OFF = 1504 = 752×2 bytes/line; firmware itself computes frame size `752*480*2 = 0xB0400` in the open fn (`811c9aa4 MPY32.M2X B0,A0,B0; 811c9aaa ADD.L2 B0,B0,B0` with A0=752 @0x80000BE0, B0=480 @0x80000BE8) [VERIFIED].
- Input data width: SYN_MODE bits[10:8] = 6 (DATSIZ field) → **10-bit input**, matching MT9V024 10-bit parallel out [VERIFIED value 6; field-name/encoding HYPOTHESIS from SPRU977, 0h=16-bit ⇒ 6h=10-bit]. Raw sensor mode: REC656IF=0, SYN_MODE[13:12]=0 (INPMOD=0) [VERIFIED values; name HYPOTHESIS]. COLPTN=0 [VERIFIED; colour-pattern meaning HYPOTHESIS — mono vs Bayer not resolved from bit names]. ALAW=4 (A-law table select) [VERIFIED value]; whether A-law compression is applied in the 16-bpp path is **unresolved** (firmware stride says 2 B/px regardless).
- VD interrupts: VDINT=0x003101DF → VDINT0 at line 479 (+1 ⇒ 480, end of active frame), VDINT1 at line 49 [VERIFIED value; +1 convention HYPOTHESIS]. VDINT1[31:16] is rewritten at runtime by the VD handlers (§2). DSP events 14/15/16 = VDINT0/1/2 [VERIFIED, SPRS345D Table 6-21].
- CCDCFG=0x8000 (bit15), FMTCFG=0x4000 (bit14) [VERIFIED values; bit-name HYPOTHESIS]. CULLING=0xFFFF00FF = no culling [VERIFIED value]. CLAMP=0x10 [VERIFIED].

Caveat: HD_VD_WID — strict register dataflow yields 0x0FFF0003 (an EXTU chain at 0x811d1bd8-0x811d1be8 clobbers p8<<16 within the same packet); intended value is clearly 0x00320003 (HD width 50, VD width 3) [HYPOTHESIS on which lands].

---

## 2. Frame buffers, ring, current-frame pointer, VD ISRs

### 2.1 Frame buffer ring [VERIFIED stores in open fn 0x811C99F0]
Six frame buffers, stored into the CCDC dev descriptor at 0x80000090..0x80000128:
```
811c9a62  STW A2,*B4[0]   ; 0x80000090 = 0x800B1200   (A2=0x800B1200: MVK 0x1200 @811c9a38, MVKH 0x800b0000 @811c9a3c)
811c9a60  STW B2,*B5[0]   ; 0x80000098 = 0x80161600   (B2=0x80161600)
811c9a78  STW B1,*B6[0]   ; 0x800000A0 = 0x80211A00   (B1=0x80211A00)
811c9a6e  STW A1,*A4[0]   ; 0x800000E0 = 0x802C1E00   (A1=0x802C1E00)
811c9a80  STW A0,*A5[0]   ; 0x800000E8 = 0x80372200   (A0=0x80372200)
811c9a7a  STW B0,*B4[0]   ; 0x80000128 = 0x80422600   (B0=0x80422600)
```
**Stride = 0xB0400 = 721,920 = 752×480×2 bytes = one 16-bpp frame** [VERIFIED arithmetic: 0x80161600−0x800B1200 = 0xB0400, etc.].
A 7th contiguous region starts at **0x804D2A00** (= 0x80422600+0xB0400; record built at 0x811c9bb4/0x811c9bf0). Small auxiliary regions: 0x80000E00, 0x801B0000/0x801B1000/0x801B1080.
Open fn clears each buffer (`CALLP 0x811ff2c0` with A6 = 2*480*752 = 0xB0400, loop 0x811c9aa8-0x811c9ae8) and registers it into a BUF pool ("strCCDCFramePacketsObj BUF-pool" string 0x8110ABAA @0x811D5868) [VERIFIED calls; pool layout partly HYPOTHESIS].

### 2.2 Memory layout (summary) [VERIFIED]
- DDR2 frame ring: bases **0x800B1200, 0x80161600, 0x80211A00, 0x802C1E00, 0x80372200, 0x80422600**, stride **0xB0400**, 2 bytes/px, active 752×480, line pitch 1504 B (= active width, no pad), 6 frames kept; region at 0x804D2A00 follows.
- SDR_ADDR (0x01C7042C) is written **per frame** in TSK_ccdc (ops[7] = 0x811D2488, body 0x811D248C; "VD1 Isr" log 0x8110C851 @0x811d2494):
  ```
  811d2504   MVK.S2        0x0400,B11
  811d2518   MVKH.S2       0x1c70000,B11      ; B11 = 0x01C70400
  811d2554   LDW.D1T1      *+A12[9],A11       ; A11 = chanp->frameInUse  (dev=0x80000B64, field[9] @0x80000B88)
  811d25cc   LDW.D2T2      *+A11[2],B0        ; packet[2] = SDRAM buffer address
  811d25d4   STW.D2T2      B0,*+B11[11]       ; SDR_ADDR (0x01C7042C) = buffer addr
  ```
  [VERIFIED]
- Frame counter: `dev[5]++` (`811d25a8 LDW *+A12[5],A0; 811d25ae ADD 1; 811d25b0 STW *+A12[5]`) → counter at **0x80000B78** [VERIFIED]; `dev[9][8] = counter` (0x811d25b4).
- VDINT rewritten per event: ops[7] `811d25e8 CLR.S2 B0,16,30 / 811d25f0 EXTU.S1 A0,17,1 / 811d25f8 STW *+B11[18]`; ops[6]=**0x811D2354** (VD0 handler, logs "VD0: READBLOCK frameInUse=%x" 0x8110C818): `dev[9][10] += dev[16][16]` (0x811d238a-0x811d238c) then VDINT[31:16] update at 0x811d23b4-0x811d23ba with B5=0x01C70448 (0x811d237c-0x811d2380) [VERIFIED]. ops[6] is hooked in the HWI config table at **0x81217318** [VERIFIED u32 ref].
- Interrupt plumbing: ISTP = 0x81221000 (`8121fe84 MVC A0,ISTP`); section 7 (0x81221000..0x81221200) = 32-byte stubs all branching to dispatcher **0x81218B20** with the int number on stack; INTMUX writes in c_int00 (0x01800104=0x07020100, 0x01800108=0x0B0A0903, 0x0180010C=0xF0400D0C @0x8121fe88-0x8121feb0) [VERIFIED]; exact event14/15→INTn mapping **unresolved**.
- Consumers: ops[8] = 0x811D2714 IOM_READ path ("IOM_READ CCDC_GETBLKFRAME chanp->blockFrame=%x" 0x811d2820, "CCDC_READBLOCK, status=%d, ptrFrame=%x" 0x811CA1D8, "Frame complete curptr=%x, lastptr=%x" 0x811CA8D4); algo handoff strings "CCDC Frame -> Algo: %d" 0x811CA74C; TSK_ROI_HIGH/MID/LOW, TSK_ROI_DMAJobHandler, TSK_ROI_BuildRoiList [VERIFIED strings]. EDMA3 CC0 0x01C00000 + TC0-2 0x01C10000/0x01C10400/0x01C10800 appear only in data tables (0x80A520B8, 0x81213E48) [VERIFIED data].
- L2 0x10807CB8..0x10807D0C = region table `{{0x80A58000,0x7FFF},{0x80A58000,0},{0x80A68000,0x1FFF},{0x80A68000,0},{0x80A64000,0x1FFF},{0x80A64000,0},{0x10808000,0xFFF},{0x10808000,0}}` [VERIFIED dump]; 0x10807CC4 (init 0) is passed through TSK_ccdc/ops[9] as a shared handle [VERIFIED usage; role HYPOTHESIS].

---

## 3. /VPBE — video output
[VERIFIED unless noted; full detail in WS3_UART_VPBE.md Part B]
- DEV record "/VPBE" at 0x800000AC, fxn table 0x80A56774 = {0x811EA3E4, 0x8121E3A0, 0x811EA3C0, 0x811EA42C, 0x811EA698, 0x811EA758, 0x811EA828, 0x811EA944, 0x811EAA90}. **No `GIO_create("/VPBE")` call site exists**; the "VPBE task" entry 0x811EAB78 is an empty stub (`BNOP.S2 B3,5`).
- Init fn 0x811EA42C writes: VPSS_CLKCTL (0x01C40044) = **0x18** (DACCLKEN|VENCLKEN — VENC+DAC clocks ON) `811ea564 STW A0(0x18),*A5[0]`; VPBE PCR (0x01C72784) = 0 `811ea568`; OSD MODE (0x01C72600) = **0xFC** `811ea56e`; OSDWIN0MD/1MD/ATRMD = 0; RECTCUR = w>>4; OSDWIN0ADR = 150, OSDWIN1ADR = 34 (small constants, **not** DDR framebuffers); VENC VDPRO (0x01C72408) = 0 `811ea5f8`; VENC DACSEL (0x01C724C4) = 0 `811ea600`; OSD VIDWINMD = 0 `811ea60c`.
- Enable/disable paths exist: disable 0x811EA758: `811ea7b8 AND -4 / 811ea7c0 STW` → **VMOD &= ~3**; enable 0x811EAA90:
  ```
  811eab44  MVK.S1  0x2400,A4 ; 811eab4c MVKH.S1 0x1c70000,A4  ; A4 = 0x01C72400 (VENC)
  811eab54  LDW.D1T1 *A4[0],A0      ; VMOD
  811eab58  OR.L1    3,A0,A0
  811eab60  STW.D1T1 A0,*A4[0]      ; VMOD |= 3 → video encoder ON
  ```
- Host msg 0x2008 handler (0x811F5600) feeds VPBE param struct 0x80A55418 via 0x811EAB80/0x811EADC4 [VERIFIED call chain].
- Verdict: driver is real (clocks on, VMOD enable/disable paths) but nothing creates the channel at runtime, OSD window "addresses" are constants, DACSEL=0 → consistent with a **factory/debug video-out only, not an active display path** [HYPOTHESIS on runtime state; MMR writes VERIFIED]. Could be used for debug video out if driven, but no DDR video frame is set up.

---

## 4. /MCASP + TSK_MEAS_ASP + MEASFreezeData
[Full detail: WS3_MEAS_ASP_McASP.md]
- The **only** runtime pointer to McASP0 is `*+B14[919]` = 0x80A5781C = **0x01D01000** (cinit word at 0x812162B8; `find_u32_refs(0x01D01000)` = {0x80A5781C, 0x812162B8}) [VERIFIED]. Note: on DM6437 the McASP data registers are the RBUF/XBUF alias at **0x01D01400-0x01D017FF** (Table 6-72); the brief's 0x01D02000 does not exist on DM6437 [VERIFIED from Table 2-4]. XBUF0 (serializer 0 TX buffer) = **0x01D01200** (Table 6-71).
- McASP init @ **0x811E0898..0x811E0C52** (called from TSK_MEAS_ASP at 0x811e0dc4 `CALLP 0x811e0898`): PINMUX1 (0x01C40004) SPBK1[25:24] := 10b → "McASP0 TX, 1 serializer" on AXR0[0]/ACLKX0/AFSX0/AHCLKX0/AMUTE0 (`811e0902-0x811e090e`); VDD3P3V_PWDN bit7 cleared (0x811e0928); GBLCTL(0x44)=0 then bits 9,8,10,11,12 set with read-back polls (0x811e0a94-0x811e0c04 = XCLKRST/XHCLKRST/XSRCLR/XSMRST/XFRST) [VERIFIED]; XMASK(0xA4)=0xFFFFFFFF (0x811e094a); RMASK(0x64)=0x00FF0000 (0x811e09e0); **SRCTL0(0x180)=1, SRCTL1-3=0** → serializer 0 = TX (0x811e09f0-0x811e0a20); AFSXCTL(0xAC)=2 (0x811e096c); AHCLKXCTL(0xB4)=0xC004/0x4004 (0x811e09a6); XINTCTL(0xBC)=0 → **no McASP CPU interrupts** (0x811e09ca); PFUNC(0x10)=0, PDIR(0x14)=0x14000001 (AXR0[0], ACLKX0, AFSX0 outputs) (0x811e0a2c/0x811e0a52); RGBLCTL(0x60)=0xFFFF (0x811e0b34); DITCTL/DLBCTL/AMUTE=0. **XFMT(0xA8), ACLKXCTL(0xB0), XTDM(0xB8) are never written anywhere** → left at reset defaults [VERIFIED — no writes in whole image].
- XBUF0 handed to the MEAS registrar: `811e0e6c LDW *+B14[919],B1; 811e0e74 MVK.S2 0x0200,B0; 811e0e8c ADD.L2 B0,B1,B0; 811e0e90 CALLP 0x8118ffc0` with A6 = 0x01D01200 [VERIFIED]. No CPU store to XBUF0 found; no EDMA3 MMR access in the MEAS path [VERIFIED negatives] → how AXR0[0] is actually fed is **unresolved** (EDMA event EVT58 or inside 0x8118FFC0 callees).
- **TSK_MEAS_ASP = 0x811E0C54** (task-fn table 0x80A56DD0 @0x80A56DEC; BIOS TSK obj 0x81211AAC → name 0x8110E22A) [VERIFIED]. It builds a ctx (ptr latched at `*+B14[924]` = 0x80A57830), runs McASP init, registers **1005 (0x3ED)** MEAS entries via 0x81190AB8 with callback **0x811F7F80**, then calls 0x8118f580 / 0x8118ffc0(XBUF0) / 0x8118f740 / 0x81190188 / 0x8118f460 / 0x8118f34c / 0x8118fc4c / 0x81191f4c [VERIFIED calls].
- Pump **0x811F7F80**: sem pend with 1000-tick timeout (0x811ff520, B4=125<<3); when state `*+B14[921]`==2 it sets then clears **AFSXCTL bit0 (FSXM)** around `CALLP 0x811ed580` (0x811f8054-0x811f8082), which reads TSCL/TSCH (timestamp) and calls **0x811FD220 = MEASFreezeData body** [VERIFIED].
- **MEASFreezeData**: thunks 0x811FC84C/0x811FC864 (SEM wrappers); body 0x811FC8C6-0x811FD01C: builds a header into the L2 0x10800000-0x10800080 area (writes 0x10800008 at 0x811fca68), computes **CRC32 poly 0x04C11DB7** (0x811fcc68), uses group/job table 0x80A53020 / 0x80A44EC0+idx*9, writes into the rings described by L2 table 0x10807CB8 (DDR 0x80A58000/0x80A64000/0x80A68000, L2 0x10808000) [VERIFIED structure; exact field layout HYPOTHESIS]. Error paths 0x811FCFB8-0x811FCFF4 print via 0x811F9310 (→ UART/log): strings [VERIFIED via cstr] "MEASFreezeData failed with MEAS_BAD_DATA_ALIGNMENT" (0x8110DC47), "...MEAS_BAD_GROUP_ID" (0x8110DC7A), "...MEAS_FULL_BUFFER" (0x8110DCA7), "...MEAS_JOB_LIMIT" (0x8110DCD3). Callers = the 0x8118Fxxx-0x8119xxx MEAS group/job handlers (e.g. 0x8118FF88 with B4=0xA1 group id) → **MEASFreezeData is invoked per measurement group/job, not on host command directly** [VERIFIED call graph; host 0x2008 trigger not traced into it — unresolved].
- **Host-bound path is HPI, not McASP**: 0x811F4CA8 reads L2 flag 0x10807C04, and if set writes **HPICTL.DSPINT = 4** at **0x01C67830**:
  ```
  811f4cac  MVK.S1  0x7c04,A4 ; 811f4cb0 MVKH.S1 0x10800000,A4   ; A4 = 0x10807C04
  811f4cb4  LDW.D1T1 *A4[0],A0
  811f4cc4  MVK.S1  0x7830,A5 ; 811f4ccc MVKH.S1 0x1c60000,A5    ; A5 = 0x01C67830 (HPICTL)
  811f4cc8  MVK.L1  4,A0
  811f4cd0  STW.D1T1 A0,*A5[0]                                ; DSPINT=4 → interrupt M32R over HPI
  ```
  called from MEASFreezeData body (0x811fca70/0x811fcbac) [VERIFIED]. Other HPI refs: 0x01C67018 @0x811F2410/0x811F24D4, 0x01C67064 @0x811CA9D0/0x811CAAC4/0x811CAAF4, 0x01C67068 @0x81200340. So the 0x2010 DSP→host **0x49C-byte frame goes via DDR/L2 rings + HPICTL.DSPINT over HPI** (M32R unpacker at M32R 0xB0E74) [VERIFIED on DSP side]; McASP AXR0[0] is a **separate auxiliary serial strobe** whose frame-sync is toggled per MEAS freeze.
- Data rate: McASP bit rate **not computable** — XFMT/XTDM/ACLKXCTL at reset defaults, AFSXCTL=2 (FWID=0) ⇒ effectively clock/strobe, not a configured data stream [VERIFIED config state; rate HYPOTHESIS]. MEAS cadence = one pump pass per TSK_MEAS_ASP wake (semaphore-driven, likely per VD frame; 1000-tick timeout) [HYPOTHESIS]. Host path = one 0x49C (1180) B frame per 0x2010 round-trip [VERIFIED constant 0x2010 @0x81110d84/0x81175078].

---

## 5. MyEncodeBlock / encoder (0x2010 frame)
[Full detail: WS3_ENC.md]
- String cluster [VERIFIED dump]: 0x8110F208 = `{0x811D7E00,0x29},{0x811D7DC0,0x2A},{0x811F6164,0x2B},{0x811F6144,0x2C},{0x811E8F54,0x2D},{0,0x2E}` (5-entry {funcptr, charcode} command table for ')','*','+',',','-'), immediately followed by **0x8110F238 "MyEncodeBlock out of Boundary"**, 0x8110F256 "Line Start %d %d", 0x8110F267 "LDYRDisposer".
- The string 0x8110F238 has **no** MVK/MVKH pair, no u32 anywhere in the image, no immediate 0xF238 [VERIFIED negatives]. The only computed address landing there is the dispatcher **0x811F1404** (`811f1414 MVK.S2 0xfffff208,B3; 811f1420 MVKH.S2 0x81100000,B3` … `811f146c SHL B0,3,B4; 811f1474 ADD B5,B4,B4; 811f1488 ADDK.S2 -328,B4` → 0x8110F0C0+idx*8, idx=47 → exactly 0x8110F238) [VERIFIED disasm]. [HYPOTHESIS] it is the out-of-range tail/error text of that dispatch region; no print site passing it as char* found — possibly dead debug text.
- Dispatcher 0x811F1404 is a keyed state machine over table1 @0x8110CE60 (41 {handler,key} entries) with state global `*+B14[1005]` (0x80A57AAC); callers: 0x811F1558/0x811F156E (host msg **0x3010** handler 0x811F1540) and 0x811F6960 (ACTL/UART-RX char path) [VERIFIED]. Host-msg table @0x8110E250 (12-byte {code,handler,flags}): 0x2008→0x811F1368, 0x2010→0x811F13B4, 0x3010→0x811F1540, 0x3012→0x811F13B4, … looked up by 0x811F15E0 [VERIFIED]. The 5 table handlers are param-copy routines into 0x80A5xxxx globals, reached from the 0x2008 interpreter 0x811F5600 (0x811F5664/0x811F5674) and 0x811E29E8 [VERIFIED].
- **Encoder candidate [HYPOTHESIS, strong disasm evidence]**: the 0x2010 DSP→host frame builder at **0x81173DA4** (copies a 0x230-B template from 0x8110BFD0; writes header consts 0x10002010/0x20101000/0x10200010 around 0x81175030-0x81175084; entered from pipeline 0x81172604-0x811726B8 and LDYawRate 0x811A014C→0x81176480) calls a per-block packer **0x81173984** (0x81175E20/0x81175E70 `B.S1 0x81173984`). The packer scans a value list with a boundary check (`811739b4 CMPGT A4,A6,A0`, max 60), then does **delta + byte-packing**: LE byte assembly (`81174c66 SHL B6,0x8,B7` + ADDs), 8-bit signed delta extract (`81174d00 CMPGT -2,A4 / 81174d08 CMPLT 2,A4 / SHR 7 / SHRU 0x18`), PACKL4/LDNDW/STNDW SPLOOPs (0x81173cc4-0x81173ce0), and a destination-bounds check `81173c70 CMPGTU.L1X A19,B9,A0` → early exit 0x81173d8c ("out of Boundary" path) [VERIFIED excerpts]. ⇒ algorithm ≈ **delta encoding of per-block value lists packed into bytes** (not DCT/JPEG; no quant tables; not raw pixels) [HYPOTHESIS on exact scheme].
- Output destination: **MSGQ/HPI to the M32R host** (0x2010 → 0x811F13B4 → 0x811FA6A0; HPI MMRs as in §4). **No McASP (0x01D0xxxx) reference exists in the encoder path; UART touched only by the UART driver** [VERIFIED negatives].

---

## 6. UART0/UART1 (TSK_UART_TX/RX)
[Full detail: WS3_UART_VPBE.md Part A]
- DEV record "/UART0" at **0x80000064**, fxn table 0x80A48720 = {0x811DBB50, 0x811DB1E0, 0x811DB5F2, 0x811DB3A4, 0x811DB2E2, 0x811DB260} (creates "UART_TX_SYNC_SEM" 0x8110F96A / "UART_RX_SYNC_SEM" 0x8110F959); app opens it at 0x811EE844 (name 0x8110F043) [VERIFIED].
- All UART MMR code is the mini-driver **0x811F29xx-0x811F2Dxx**. Base selection [VERIFIED]:
  ```
  811f2bd0  MVK.S1  225,A3 ; 811f2bd8 SHL.S1 A3,0x11,A3   ; A3 = 0x01C20000 (UART0)
  811f2c00  [B0] MVK.S1 0x0400,A3 ; 811f2c0c [B0] MVKH.S1 0x1c20000,A3 ; = 0x01C20400 (UART1) if flag
  811f2c14  STW.D1T1 A3,*+A4[1]                            ; channel->base = A3
  ```
  Both UART0 (0x01C20000) and UART1 (0x01C20400) can be selected; **UART2 (0x01C20800) never referenced** [VERIFIED]. The u32 0x01C20000 at DDR 0x80A32594 is a debunked false lead (ISO numeric of "MDG"/Malawi country-table entry) [VERIFIED].
- DM6437 UART register map [VERIFIED, SPRS345D Tables 6-48/49]: 0x00 RBR/THR, 0x04 IER, 0x08 IIR/FCR, 0x0C LCR, 0x10 MCR, 0x14 LSR, **0x20 DLL, 0x24 DLH**, 0x30 PWREMU_MGMT (DM6437-specific, not PC-style 0/4).
- **Baud [VERIFIED config + writes; exact divisor HYPOTHESIS]**: config structs 0x80A56460/0x80A56488 = {…, **27000000** @+0x20, **115200** @+0x24, 1, 1, 3, …}; 0x8110FF80 = {3, 1, 27 MHz}. Divisor computed as 27 MHz/(16·baud) via 64-bit op (`811f2a64 SHL B0,4`; `811f2a74 CALLP 0x811fc240`) then written `811f2a8c STB A0,*+A4[32]` (DLL, base+0x20), `811f2a9a STB A0,*+A4[36]` (DLH, base+0x24, A0>>8) [VERIFIED excerpts]. 27e6/(16·115200) ≈ 14.65 → divisor 14/15 ⇒ **≈115200 8N1** [HYPOTHESIS on truncation]. Open fn 0x811f2c28: FCR(base+0x08) ∈ {0x01,0x41,0x81,0xC1} (FIFO en + trigger, `811f2c94 STW B3,*+B4[2]`), LCR(base+0x0C) = 3 → 8 data bits, no parity, 1 stop (`811f2cc2 STW B0,*A4[3]`), MCR=0 then |=0x22/0x34, PWREMU_MGMT(base+0x30) enabled [VERIFIED].
- TX: byte out via `811f29a0 STW B0,*+A5[0]` (THR, base+0x00); TX loop 0x811C0A80 polls LSR (base+0x14). RX: ISR `_DDC_uartIsr` 0x811C0F30 wrapped by 0x811FDB80 (logs "UART: ERROR returned by _DDC_uartIsr\n" 0x8110F830); ring consumer 0x811C0300 (head/tail u16 at chan+2/+3; line-error log 0x8110F97B) [VERIFIED].
- Tasks [VERIFIED via cinit TSK records]: **TSK_UART_TX fn = 0x811EE390**, **TSK_UART_RX fn = 0x811EE808** (GIO_create("/UART0") at 0x811ee844 then SEM_pend(…,1000) loop); 0x811EE3D4 = printf-style GIO_write(0x8121e360, chan 0x80A563E4) [VERIFIED].
- Debug console [HYPOTHESIS, strongly supported]: boot self-check "Checksum of CODE SEG %2x " (0x8110DA73 @0x811E9628), "Time is %u\n" (0x8110F170 @0x811F9CB8), "Tests Stop string" (0x8110F00E @0x811EE350/0x811EE7A8), MEASFreezeData errors via 0x811F9310 — all emitted over this UART [VERIFIED refs]. The {cmd→handler} table at 0x8110E250 (0x2008/0x2010/0x3010…) is the **HPI/MSGQ host transport, not UART** [VERIFIED]. Byte-level UART RX command set: **unresolved**. Whether UART0 pins reach the IPMA module connector: **unresolved** (docs mention only a bench/broken-out option).

---

## 7. Raw-frame-grabber feasibility (conclusion)

| Channel | Carries | Verdict for raw frame grab |
|---|---|---|
| CCDC SDR_ADDR ring in DDR2 (0x800B1200..0x80422600, 6×0xB0400, 16 bpp, 752×480) | raw captured frames | **Yes** — readable from the M32R over **HPI** (HPI gives host access to DSP DDR2; ring bases are fixed constants) or by DSP-side hook at TSK_ccdc/ops[7] after VD1 (0x811D2488) |
| HPI 0x2010 path (0x49C-B frames, HPICTL.DSPINT @0x01C67830) | encoded/algorithm blocks (delta-packed value lists, builder 0x81173DA4/packer 0x81173984), MEAS freeze records | No raw pixels — measurement/algorithm output only |
| McASP0 AXR0[0] (XBUF0 0x01D01200, 1 serializer TX, XFMT/XTDM at reset defaults, FSXM toggled per MEAS freeze) | auxiliary strobe/diagnostic serial | No — not a configured data stream; bit rate not defined by firmware |
| UART0/1 @ ~115200 8N1 (DLL/DLH base+0x20/0x24, 27 MHz clk) | debug console/log strings | Too slow for raw frames (721,920 B/frame ⇒ ~63 s/frame); fine for debug commands |

**Raw frame grabber is feasible via HPI/DDR2** (sniff the fixed ring at 0x800B1200+0xB0400·n after each VDINT, or add a DSP-side tap where SDR_ADDR is loaded at 0x811D25D4) — not via MEAS/McASP (frozen measurement blocks only) and not via UART (console only).

### Unresolved items (explicit)
- HD_VD_WID final value (0x00320003 vs 0x0FFF0003, same-packet clobber).
- Exact INTMUX event→CPU-INT mapping for VDINT0/1/2; full BUF-pool ring-advance mechanics (which function rotates dev[9] at 0x80000B88).
- ALAW=4 interaction with 16-bpp SDRAM stride; COLPTN=0 mono-vs-Bayer meaning (SPRU977 field names not in local datasheet).
- McASP XFMT/XTDM semantics (SPRU041 not local) → exact McASP bit rate not computable; who writes XBUF0 (0x01D01200); what wakes the 0x811e1204 worker (VDINT vs host 0x2008).
- Exact print site of "MyEncodeBlock out of Boundary" (0x8110F238); exact binding of the name to packer 0x81173984; trigger of frame builder 0x81173DA4.
- UART byte-level RX command set; UART pin reachability on the module connector.
- Whether VPBE VMOD|=3 (0x811eab60) is ever executed at runtime (no GIO_create("/VPBE")).
