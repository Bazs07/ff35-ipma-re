# WS3-MEAS: McASP0 + TSK_MEAS_ASP + MEASFreezeData diagnostic data path (DM6437 DSP, F1FT-14F397-BE)

All addresses/excerpts from `dsp_full.dis` (dis6x v8.3.12). DP = B14 = 0x80A569C0.
McASP base pointer lives ONLY at 0x80A5781C (`*+B14[919]`, = 0x01D01000, cinit from 0x812162B8);
`find_u32_refs(0x01D01000)` returns only {0x80A5781C, 0x812162B8}. No code anywhere constructs
0x01D02000/0x01D01400 (no `0x1d02`/`0x1d01` MVK/MVKH in the whole listing).

## 1. McASP init @ 0x811E0898..0x811E0C52 (called from TSK_MEAS_ASP @ 0x811E0DC4 `CALLP 0x811e0898`)

Preamble:
- 0x811e08a4/0x811e08ac: A10 = 0x80A563E4; 0x811e08c0 `CALLP 0x8121dec0` (A4=0x80A563E4,B4=1);
  0x811e08c8 `CALLP 0x811e0800` (A4=0x80A563E4); then poll loop 0x811e08c0..0x811e08d8:
  `LDBU *A4[3],A0` (byte at 0x80A563E7) … `[ B0] BNOP 0x811e08c0` while == 0xFF (B10=255).
  → waits for a shared byte at 0x80A563E7 != 0xFF.
- 0x811e08e4..0x811e08f4: B3 = (byte>2)?1:0; `STW B3,*+B14[918]` → flag @0x80A57818.
- 0x811e0902..0x811e090e: B4 = `*+B14[920]` (=0x01C40000, SYSTEM module); `LDW *B4[1],B0`
  (0x01C40004 = PINMUX1); `CLR B0,24,25` / `SET B0,25,25` / `STW B0,*B4[1]`
  → **PINMUX1.SPBK1[25:24] := 10b** = "McASP0 Transmit and 1 Serializer"
  (pins AXR0[0], ACLKX0, AFSX0, AHCLKX0, AMUTEIN0, AMUTE0 — DM6437 datasheet Table 2-24/§3.7.3).
- 0x811e0920..0x811e0928: A4 = 0x01C40000; `LDW *+A4[18],A0` (0x01C40048 = VDD3P3V_PWDN);
  `CLR A0,7,7`; `STW` → I/O power-up bit 7 cleared (serial-port pin group).

McASP register writes (A4/B4 = `*+B14[919]` = 0x01D01000; bracket/ADDAD offsets are ×4):
| addr | offset | reg (DM6437 Table 6-71) | value | site |
|---|---|---|---|---|
| 0x811e0934 | +0x44 | GBLCTL | 0 | `STW A0,*+A4[17]` (A0=A3=0) |
| 0x811e094a | +0xA4 | XMASK | 0xFFFFFFFF | `MVK 0xffffffff,A0; ADD A0(164),A4; STW A0,*A4[0]` → base+0xA4 |
| 0x811e0958 | +0x54 | (reserved 0x54-0x5C) | 0x80F8 | `ADDAD B4,0x15; STW B0` (B0=0xF8|bit15) |
| 0x811e0980 | +0x58 | (reserved) | 0x60 | `ADDAD B4,0x16; STW A0` (A0=96) |
| 0x811e09b8 | +0x5C | (reserved) | 1 | `ADDAD A4,0x17; STW A0` (A0=1) |
| 0x811e09e0 | +0x64 | RMASK | 0x00FF0000 | `ADDAD A4,0x19; STW A0` (A0=255<<16) |
| 0x811e09f0 | +0x180 | SRCTL0 | 1 | `ADDK 384,A4; STW A0` (A0=1) |
| 0x811e0a04 | +0x184 | SRCTL1 | 0 | `ADDK 388` |
| 0x811e0a10 | +0x188 | SRCTL2 | 0 | `ADDK 392` |
| 0x811e0a20 | +0x18C | SRCTL3 | 0 | `ADDK 396,B4; STW B0` (B0=0) |
| 0x811e09a6 | +0xB4 | AHCLKXCTL | 0x4004 \| (flag?0x8000:0) → 0xC004/0x4004 | `ADD A0(180),A4; OR B0(0x4004),B3; STW` |
| 0x811e096c | +0xAC | AFSXCTL | 2 | `ADD B0(172),B4; MVK 2,B0; STW` |
| 0x811e09ca | +0xBC | XINTCTL | 0 | `ADD A4,B0(0xBC); STW A0(0)` |
| 0x811e0a2c | +0x10 | PFUNC | 0 | `STW B0,*+A4[4]` |
| 0x811e0a52 | +0x14 | PDIR | 0x14000001 \| (flag?0x8000) | `MVK 1,B1; MVKH 0x14000000,B1; OR B0; STW *B4[5]` |
| 0x811e0a60 | +0x50 | DITCTL | 0 | `STW B0,*+A4[20]` |
| 0x811e0a70 | +0x4C | DLBCTL | 0 | `STW A0,*+A4[19]` |
| 0x811e0a80 | +0x48 | AMUTE | 0 (bit7 cleared at 0x811e0928) | `STW A0,*+A4[18]` |
| 0x811e0b34 | +0x60 | RGBLCTL | 0xFFFF | `ADDAD B4,0x18; SET B1,0,15; STW B1` |
| 0x811e0b4c | +0x40 | (reserved 0x24-0x40) | 0xFFFF | `ADDAD B4,0x10; STW A0` |
| 0x811e0a94..0x811e0c04 | +0x44 | GBLCTL |= bit9, bit8, bit10, bit11, bit12, each followed by read-back poll of same bit | | `SET A0,9,9 / 8,8 / 10,10 / 11,11 / 12,12` + `LDW *+B4[17]` poll loops |

GBLCTL bit names (CSL/SPRU041 masks confirmed via web: XSRCLR=0x400 bit10, XSMRST=0x800 bit11):
bit8=XHCLKRST, bit9=XCLKRST, bit10=XSRCLR, bit11=XSMRST, bit12=XFRST — i.e. the TX reset-release
sequence with mandatory read-back ("Importance of Reading Back GBLCTL"). Receiver side released
at once via RGBLCTL=0xFFFF.

NOT written anywhere (whole image; only pointer to McASP is 0x80A5781C and it is used only at
0x811e092c..0x811e0c08, 0x811e0e6c, 0x811f8044, 0x811f8070):
- **XFMT (+0xA8), ACLKXCTL (+0xB0), XTDM (+0xB8), XSTAT/XSLOT/XCLKCHK** — left at reset defaults (0).
- **Data port 0x01D02000 is NOT used on DM6437** (DM6437 map: McASP0 Control 0x01D01000-0x01D013FF,
  McASP0 Data 0x01D01400-0x01D017FF, Table 2-4/6-72; no code references either 0x01D02000 or 0x01D01400;
  no `ADDK 4096` on McASP base, no `[256]` access after `B14[919]`). Instead **XBUF0 = base+0x200
  (0x01D01200)** is used: 0x811e0e6c `LDW *+B14[919],B1` … 0x811e0e8c `ADD B0(0x200),B1,B0` →
  `CALLP 0x8118ffc0` with **A6 = 0x01D01200 (XBUF0)**.

Serializer/direction: SRCTL0=1 (serializer 0 = transmitter), SRCTL1-3=0; PINMUX SPBK1=10 → TX on
AXR0[0] only. PDIR=0x14000001: bit0=AXR0[0] out, bit26=ACLKX0 out, bit28=AFSX0 out (AHCLKX0 bit27
input). AHCLKXCTL=0xC004 when flag set: AHCLKXDIV=4, AHCLKXPOL=bit14, AHCLKXE=bit15.
XINTCTL=0 → **no McASP CPU interrupts**; XSTAT never polled in init.
DMA/EDMA: no EDMA3 MMR (0x01C0xxxx) access found in/around the MEAS path; only 0x811ee7ec touches
0x01C00000 (unrelated queue code). McASP events per datasheet Table 6-21: AXINT0=EVT58 (TX),
ARINT0=EVT59 (RX).

## 2. TX/RX & pump code @ 0x811F7F80..0x811F8240 (contains 0x811F8018..0x811F8100), TSK_MEAS_ASP

- TSK_MEAS_ASP entry = **0x811E0C54** (task-fn table 0x80A56DD0: 0x80A56DEC=0x811E0C54, 0x80A56DF0=
  0x811EE8D0, 0x80A56DF4=0x811D2BD0, 0x80A56DF8=0x811EAB78; BIOS TSK object @0x81211AAC names it
  "TSK_MEAS_ASP" @0x8110E22A, prio/arg fields 0x81211ABC=1, 0x81211AC0=0x10).
- 0x811E0C54..0x811E0FA0: builds a ctx struct (writes *A4[0..15], bytes at +0..+3, `STW B0,*+B14[924]`
  → ctx ptr @0x80A57830), then `CALLP 0x811e0898` (McASP init) at 0x811e0dc4.
- Init loop 0x811e0e00..0x811e0f68: `MVK 0x3ed,B3` (1005) — registers **1005** entries via
  `CALLP 0x81190ab8` with A8=0x811F7F80 (callback = the pump), then calls
  0x8118f580, **0x8118ffc0 (A6=XBUF0=McASP+0x200)**, 0x8118f740, 0x81190188, 0x8118f460,
  0x8118f34c, 0x8118fc4c, 0x81191f4c (MEAS group/job registrars).
- Worker loop @0x811e1204..0x811e1374 (called from 0x811e1320): waits on flag byte ctx+1
  (`LDBU *B4[1]`), BIOS sem calls 0x8121e228/0x8121e4a0/0x8121e2c0, per-element loop calling
  0x8119034c, then `STB 1,*+B4[1]` (0x811e1368), and at 0x811e1278 `CALLP 0x811f7f80`
  (A4=ctx[15], A6=ctx) — the pump.
- Pump **0x811F7F80**: if B4==1 and ctx[+0x14] nonzero → post SEM (0x8121e228), clear it; then
  pend SEM (0x8121e4a0/0x8121e2c0), timeout wait `CALLP 0x811ff520` with B4=125<<3=**1000** ticks,
  queue drain loop 0x811f8004..0x811f8012.
- 0x811F8018..0x811F8088 (inside pump): state machine on `*+B14[922]` (0x80A57828) and `*+B14[921]`
  (0x80A57824, values 0/1/2). When state==2: sets **AFSXCTL bit0 (FSXM)** (`B4=[919]+0xAC;
  LDW; SET B0,0,0; STW` @0x811f8054-0x811f805a), `CALLP 0x811ed580`, then clears bit0
  (@0x811f8080-0x811f8082). 0x811ed580 reads TSCL/TSCH (timestamp) and `CALLP 0x811fd220`
  (MEASFreezeData body) with B4=`*+B14[810]`.
  → i.e. each MEAS freeze toggles McASP frame-sync mode around the freeze call.
- Then per-item processing @0x811F808C..0x811F81AC: reads u16 at ctx+7 (`LDHU *A4[7]`), u32s at
  ctx+13/+14, calls 0x8119034c, 0x8118fb8c, 0x8118f8b0, 0x8118faf4, 0x811922a0×2 …
- Separate per-frame MEAS loop @0x811F8E10.. (reads u16 fields from 0x809F010C table, MPYU
  arithmetic, calls 0x8118f580 / 0x8118ffc0 / 0x8118f740 / 0x81190188 / 0x8118f460 / 0x8118fc4c).

## 3. MEASFreezeData

- Thunks: 0x811FC84C (if A4==1 → A4=B4, `CALLP 0x8121ddcc` — BIOS SEM_pend) and 0x811FC864
  (0x8121dda0 = SEM_post + `STW A4,*B4[0]`). Real body **0x811FC8C6..0x811FD01C** (also entered
  directly as 0x811FD220 from 0x811ED584 with timestamp args).
- Body: builds a header via SPLOOP byte stores; touches **L2 0x10800008** (`MVK 0x8,A4; MVKH
  0x10800000; STW A0,*A4[0]` @0x811fca68), calls 0x811f4ca8, 0x811e95f0, 0x811ffde0, accesses
  0x10800080/0x10800014/0x10800018/0x10800000; CRC32 with poly **0x04C11DB7** (@0x811fcc68);
  table at 0x80A53020 / 0x80A44EC0+idx*9; latches `STH 1,*+B14[2147]` (0x80A57B3C).
- Error paths @0x811FCFB8..0x811FCFF4: B4 = 0x8110DCD3 / 0x8110DCA7 / 0x8110DC7A / 0x8110DC47
  for A3 = 3 / 2 / 5? / 0, then `CALLP 0x811f9310` (log/print; 0x811f9310 → 0x811f9220/0x811f0b18,
  UART) and `CALLP 0x811fabc0`. Strings [VERIFIED via dsp_mem.cstr]:
  - 0x8110DC47 "MEASFreezeData failed with MEAS_BAD_DATA_ALIGNMENT"
  - 0x8110DC7A "MEASFreezeData failed with MEAS_BAD_GROUP_ID"
  - 0x8110DCA7 "MEASFreezeData failed with MEAS_FULL_BUFFER"
  - 0x8110DCD3 "MEASFreezeData failed with MEAS_JOB_LIMIT"
  Error latch byte `*+B14[4384]` (0x80A5AE20) set/cleared around the report.
- Callers of the thunks (refs.tsv): 0x8118FF88, 0x81190774/0x81190774, 0x81190FAC…, 0x81191094,
  0x8119110C, 0x81191874, 0x811919A4, 0x81191AA4, 0x811929E8/0x81192A00, 0x81190FD8, … (the
  0x8118f000-0x8119xxxx MEAS group handlers) — i.e. MEASFreezeData is invoked **per measurement
  group/job from the MEAS handlers**, which are themselves called per element from the pump/frame
  loops above (and from CCDC-side code 0x811BD…, 0x811DD…). Host-command trigger (0x2008 consts
  appear at 0x10805e6c, 0x811cb604, 0x811cbe68) was **not** traced into the MEAS path — unresolved.
- Serialized structure [HYPOTHESIS from body]: group id (B4, e.g. 0xA1 at 0x8118ff88), job id /
  index (B4>>3, B4&7), payload words, CRC32 (0x04C11DB7), written into the ring described by the
  L2 table at 0x10807CB8: {0x80A58000,0x7FFF}, {0x80A68000,0x1FFF}, {0x80A64000,0x1FFF},
  {0x10808000,0xFFF} (DDR/L2 HPI rings), header flags in L2 0x10800000..0x10800080
  (0x10800014 init 0xFFFFFFFF).

## 4. Host-bound path (HPI) vs McASP

- 0x811F4CA8 [VERIFIED]: A4=0x10807C04; `LDW *A4[0],A0; OR A1,A0,A0`; if nonzero: `MVK 0x7830,A5;
  MVKH 0x1c60000,A5` → A5=**0x01C67830 = HPI HPICTL**, `MVK 4,A0; STW A0,*A5[0]` → **HPICTL=4
  (DSPINT: DSP interrupts host over HPI)**, then `STW B0(0),*A4[0]`. Called from MEASFreezeData
  body (0x811fc a70/0x811fc bac) and 0x811f4e64.
- Other HPI refs: 0x811F2410/0x811F24D4 → 0x01C67018; 0x811CA9D0/0x811CAAC4/0x811CAAF4 →
  0x01C67064; 0x81200340 → 0x01C67068 (all in the 0x01C67000 block = HPI data/HPIA area per
  Table 2-4; 0x01C67800+ = HPI control).
- So the **0x2010 DSP→host 0x49C-byte frame goes over HPI**: DSP writes frame into DDR/L2 rings,
  sets L2 0x10807C04 flag, pulses HPICTL.DSPINT; M32R (unpacker @0xB0E74) reads it via HPI.
  The 0x2010 constant appears at 0x81110d84 and 0x81175078.
- **McASP AXR0[0] is a separate serial output** (PINMUX SPBK1=10): frame sync toggled per MEAS freeze
  (AFSXCTL.FSXM), data register XBUF0 (0x01D01200) handed to the MEAS registrar 0x8118ffc0, but no
  direct CPU store to XBUF0 was found (no `ST* *A6[...]` outside BIOS) — actual XBUF0 writes, if
  any, would be via EDMA (not found) or inside 0x8118ffc0's callees [UNRESOLVED]. The McASP stream
  is therefore **not** the 0x2010 host frame; it is an auxiliary serial diagnostic/meas strobe.

## 5. Data rate

- McASP TDM config is at reset defaults (XFMT=0, XTDM=0 never written) → slot size/num-slots not
  configured by this code [VERIFIED: no writes]; AFSXCTL=2 (bit1; FWID bits[15:8]=0), AHCLKXCTL=
  0xC004 (AHCLKXDIV=4, AHCLKXPOL=1, AHCLKXE=1 when flag), ACLKXCTL=0. Bit rate = f(ACLKX0) with
  frame width FWID+1 = 1 bit [HYPOTHESIS — SPRU041 bit fields not in DM6437 datasheet; XTDM=0 would
  mean no slots, so the stream is likely clock/strobe-only, or XTDM semantics differ].
  → bytes/sec over McASP **not computable from verified config**; the meaningful MEAS data rate is
  per TSK_MEAS_ASP pass (pump called once per pass; timeout 1000 ticks), i.e. per frame/VDI event
  [HYPOTHESIS: VDINT0 = DSP event 16 (Table 6-21); CCDC+0x48 = VDINT is touched at 0x811d2398,
  setting bit 16 (VDINT1 field)]. Camera frame rate is sensor-driven (not in CCDC config found).
- Host path rate: one 0x49C (1180) byte frame per 0x2010 command round-trip over HPI.

## Unresolved
- Exact XFMT/XTDM/AFSXCTL bit semantics (SPRU041 not available locally; used CSL masks via web).
- Writes to McASP reserved offsets +0x40/+0x54/+0x58/+0x5C (0xFFFF/0x80F8/0x60/1) — likely header
  offset mismatch, harmless on DM6437.
- Who sets the ctx flag byte / posts the semaphore that wakes the 0x811e1204 worker (VDINT HWI vs
  host 0x2008 command) — not traced.
- Whether anything actually writes XBUF0 (0x01D01200) — no CPU store found.
- 0xC0000000-region byte stores in MEASFreezeData body (0x811fc8c6 SPLOOP) — purpose unclear.
