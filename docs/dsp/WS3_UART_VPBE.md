# WS3 — UART (DM6437 UART0/UART1) + VPBE/VENC/OSD reverse-engineering findings

Scope: read-only static RE of `F1FT-14F397-BE` (TMS320DM6437, C64x+). Evidence from `dsp_full.dis`,
`refs.tsv`, `dsp_mem.py` (post-cinit), `/tmp/dm6437.txt` (SPRS345D text). Dis dumps saved in
`dsp_re/work/WS3/` (`uart_task.dis`, `uart1_fn.dis`, `uart_rx_811c00.dis`, `uart_app_811c0.dis`,
`vpbe_811ea500.dis`, `dispatch_811f13.dis`, `uart_isr_811fd.dis`, `pll_pinmux.dis`, …).

## PART A — UART driver

### A1. Device registration [VERIFIED]
DSP/BIOS DEV table in low DDR, 4 records {link, obj, prev, magic 0xABC5, name, fxnTable, …}:
- 0x80000040 `/MCASP` (0x8110E190), fxns 0x80A567A0 = {0x811E0C56, 0x8121E3A0, 0x811E0CA0, 0x811E0CC0, 0x811E0FB0, 0x811E1290}
- 0x80000064 `/UART0` (0x8110E197), fxns 0x80A48720 = {0x811DBB50, 0x811DB1E0, 0x811DB5F2, 0x811DB3A4, 0x811DB2E2, 0x811DB260} (SIO/GIO-level driver; creates semaphores "UART_TX_SYNC_SEM" 0x8110F96A / "UART_RX_SYNC_SEM" 0x8110F959 at 0x811DB4B4/0x811DB4C8)
- 0x80000088 `/CCDC` (0x8110E19E), fxns 0x80A5674C = {0x811D197C, …, 0x811D2ABC}
- 0x800000AC `/VPBE` (0x8110E1A4), fxns 0x80A56774 = {0x811EA3E4, 0x8121E3A0, 0x811EA3C0, 0x811EA42C, 0x811EA698, 0x811EA758, 0x811EA828, 0x811EA944, 0x811EAA90}

App opens channels via 0x812197e0 (GIO_create) at exactly: 0x811C9F64 `"/CCDC"` (0x81109F91),
0x811ED058 `"/MCASP"` (0x811101F8), 0x811EE844/0x811EE874 `"/UART0"` (0x8110F043).
No `"/VPBE"` create call site exists [VERIFIED refs].

### A2. Which UART MMRs are touched [VERIFIED]
All UART MMR code is the mini-driver region **0x811F29xx–0x811F2Dxx**, reached from 0x811C0xxx
(app glue: RX ring consumer 0x811C0300, TX loop 0x811C0A80, open 0x811C0E60) and 0x811DBxxx.
Base selection (function containing 0x811f2bd8):
```
811f2bd0  MVK.S1 225,A3          ; 0xE1
811f2bd8  SHL.S1 A3,0x11,A3      ; A3 = 0x01C20000  (UART0!)
811f2c00  [B0] MVK.S1 0x0400,A3
811f2c0c  [B0] MVKH.S1 0x1c20000,A3  ; A3 = 0x01C20400 (UART1) if flag
811f2c14  STW.D1T1 A3,*+A4[1]    ; channel->base = A3
```
So the driver can address **both UART0 (0x01C20000) and UART1 (0x01C20400)**, chosen by a config
flag; the runtime-selected value is stored into the channel struct. **UART2 (0x01C20800) is never
referenced** (no K-refs, no data refs) [VERIFIED].

FALSE LEAD debunked [VERIFIED]: the u32 0x01C20000 at DDR 0x80A32594 is NOT a UART pointer — it is
the ISO-3166 numeric of "MDG" (450 = 0x1C2) in the high half of a country-table record at
0x80A32590 (strings "MDG" @0x80A3259B, "Malawi" @0x80A325A0). No code references 0x80A32594; the only
other occurrence is the cinit data word at 0x8120F0E4 that initializes it.

### A3. DM6437 UART register map [VERIFIED, /tmp/dm6437.txt Table 6-48/6-49]
0x00 RBR/THR, 0x04 IER, 0x08 IIR(read)/FCR(write), 0x0C LCR, 0x10 MCR, 0x14 LSR, 0x18/0x1C reserved,
**0x20 DLL, 0x24 DLH**, 0x28 PID1, 0x2C PID2, 0x30 PWREMU_MGMT. (UART0 @0x01C20000, UART1 @0x01C20400,
same layout.) NOTE: DLL/DLH are at +0x20/+0x24, not +0/+4 like a PC 8250.

### A4. Baud rate [VERIFIED config + writes; exact divisor value HYPOTHESIS]
- Config structs in DDR [VERIFIED data]:
  - 0x80A56460: {0×8, 0x019BFCC0 = **27000000** @+0x20, 0x0001C200 = **115200** @+0x24, 1, 1, 3, 0, 0, 4, …}
  - 0x80A56488: same but +0x1C = 14  (two channels, different FIFO trigger)
  - 0x8110FF80: {3, 1, 0x019BFCC0 = 27000000, 0, 0, 0} (used by task trampoline 0x811EE8D0)
- Divisor computed in 0x811f2a4c: B0 = baud; `SHL B0,4` (0x811f2a64) → baud*16; 64-bit op
  `CALLP 0x811fc240` (0x811f2a74) with dividend = clock (27 MHz) → divisor; then written to the
  latch:
  ```
  811f2a8c  STB.D1T1 A0,*+A4[A5]     ; A5=32 → DLL  (base+0x20)
  811f2a9a  STB.D1T1 A0,*A4[A5]      ; A5=36 → DLH  (base+0x24), A0>>8
  ```
- Computed baud: 27 MHz / (16 × divisor); divisor = 27e6/(16·115200) ≈ 14.65 → 14 or 15
  (datasheet bootloader uses divisor 15 for CLKIN 27–29 MHz → 112.5 kbaud, within 5 % of 115200)
  → **UART runs at ~115200 8N1** [HYPOTHESIS on exact truncation; VERIFIED clock=27 MHz, baud=115200].
- Line/protocol config in open fn 0x811f2c28 [VERIFIED excerpts]:
  ```
  811f2c94  STW B3,*+B4[2]      ; FCR  (base+0x08) = B3 ∈ {1,0x41,0x81,0xC1} (|8 if cfg) — FIFO en + trigger 1/4/8/14
  811f2ca6  STW 0,*B4[4]        ; MCR  (base+0x10) = 0, later |= 0x22/0x34 (0x811f2d4c/0x811f2d60)
  811f2cc2  STW B0,*A4[3]       ; LCR  (base+0x0C) = cfg f4|f5|f6 = 1|1|3 = 3 → 8 data bits, no parity, 1 stop
  811f2cca..cd0  LDW/SET/STW *A4[12]   ; PWREMU_MGMT (base+0x30) |= 0x4000 … then URST bits (0x811f2d6a-0x811f2d7a)
  ```

### A5. TX / RX paths [VERIFIED structure]
- TX byte: 0x811f29a0 `STW B0,*+A5[0]` with A5 = base → **THR (base+0x00)**; counter at chan+0xC
  decremented (0x811f29a6-0x811f29ac). TX loop 0x811C0A80..0x811C0BA0 polls LSR (base+0x14)
  via 0x811f29b0/0x811f29f4/0x811f29c8 (EXTU of *A4[5]) then calls 0x811f29a0.
- RX ISR: 0x811FDB80 wraps `_DDC_uartIsr` (0x811C0F30) and logs `"UART: ERROR returned by _DDC_uartIsr\n"`
  (0x8110F830, ref 0x811FDBB0). Ring consumer 0x811C0300..0x811C0444 pops bytes (head/tail u16 at
  chan+2/+3), on line error logs `"UART : Error: Receive line Error\n"` (0x8110F97B, refs
  0x811C03A4, 0x811C1070) via LOG 0x8121e3c0, updates stats 0x811C00A0, calls 0x811FD110/0x811FD1C0.
- Tasks [VERIFIED via cinit TSK records]: **TSK_UART_TX fn = 0x811EE390** (name 0x8110E237 at cinit
  0x81211B98, fn word 0x81211C18), **TSK_UART_RX fn = 0x811EE808** (name 0x8110E243 at 0x81211C80, fn
  0x81211D00); TSK_MON fn = 0x811E970C (0x81211220). TSK_UART_RX (0x811ee808) does
  `GIO_create("/UART0"=0x8110F043, …)` (CALLP 0x812197e0 at 0x811ee844), then loops
  `SEM_pend(0x8121dec0, 1000)` and services the channel. TSK_UART_TX (0x811ee390) pends SEM
  *+B14[937] and drains via 0x811ee2c0; 0x811EE3D4 is a printf-style writer that calls
  `GIO_write` (0x8121e360) repeatedly with channel object 0x80A563E4.
- The 4th fn in the 0x80A56DD0 hook object, 0x811EE8D0, is a trampoline: loads {3,1,27 MHz} from
  0x8110FF80 and tail-jumps to 0x811F8FA0 → 0x811F9024 [VERIFIED dis].

### A6. Debug console? [HYPOTHESIS, strongly supported]
Yes — the UART is the log/console channel: boot self-check prints `"Checksum of CODE SEG %2x "`
(0x8110DA73, ref 0x811E9628 in fn 0x811E9600, LOG 0x8121e3c0 with buffer 0x10807CC4, CRC from
0x811E77D0 over 0x81000000..+0x400000); `"Time is %u\n"` (0x8110F170, ref 0x811F9CB8); explicit
`GIO_write` of "Tests Stop string" with error string 0x8110F00E (refs 0x811EE350, 0x811EE7A8).
RX command protocol: received bytes go ring → 0x811C0300 → 0x811C00A0/0x811FD110; the byte-level
command set was NOT resolved. The {cmd,handler,mask} table at 0x8110E250 (cmds 0x4,0x10,0x104,0x106,
0x206,0x208,0x1000,0x1002,**0x2008**→0x811F1368, **0x2010**→0x811F13B4, **0x3000**→0x811F1358…;
referenced at 0x811F15F8) is the **HPI/MSGQ host transport**, not UART: 0x2008 handler
0x811F1368 → 0x811CAE68 + 0x811F5600 [VERIFIED].

### A7. Connector reachability [UNRESOLVED / HYPOTHESIS]
docs/ has no pinout. Only mention: `IPMA_FEJLESZTESI_OTLETBANK.md` line 64 "(bench/broken-out IPMA
option: factory DSP `/MCASP` MTS, `/UART0`, `MyEncodeBlock`, `/VPBE` video out)". DM6437 UART0 pins
URXD0/UTXD0/UCTS0/URTS0 are GPIO-muxed (datasheet Table 2-26); whether they reach the IPMA module
connector is not documented → UNRESOLVED. The boot pinmux scan code at 0x811e9804/0x811e9830 reads
PINMUX0 (0x01C40000) and 0x01C40048 (VDD3P3V_PWDN) [VERIFIED] — those are system-module regs, not PLL
(PLL1 is at 0x01C40800; no code refs 0x01C408xx/0x01C40Cxx found).

## PART B — VPBE / VENC / OSD

### B1. Register maps [VERIFIED, /tmp/dm6437.txt]
- VENC 0x01C72400 (Table 6-41): 0x00 **VMOD**, 0x04 VIDCTL, 0x08 VDPRO, 0x0C SYNCCTL, …, 0x24C4 **DACSEL**, …
- OSD 0x01C72600 (Table 6-40): 0x00 MODE, 0x04 **VIDWINMD**, 0x08 OSDWIN0MD, 0x0C OSDWIN1MD, 0x10 OSDATRMD,
  0x14 RECTCUR, 0x1C/0x20/0x24/0x28 window offsets, 0x30 VIDWIN0ADR … 0x3C OSDWIN0ADR, 0x40 OSDWIN1ADR,
  0x44 BASEPX, 0x48 BASEPY, 0x4C VIDWIN0XP, 0x50 VIDWIN0YP, …
- VPBE 0x01C72780 (Table 6-39): 0x00 PID, 0x04 **PCR**
- System module: 0x01C40044 = **VPSS_CLKCTL** (bit4 DACCLKEN, bit3 VENCLKEN, bit2 PCLKINV, bits1:0 MUXSEL)

### B2. MMR writes [VERIFIED excerpts; all in fn 0x811EA42C (cmd==2), B10=0]
```
811ea540  MVK 0x0044,A5 ; 811ea544 MVK 0x2784,B5 ; 811ea548 MVK 0x2600,B4
811ea54c  MVKH 0x1c40000,A5   ; A5 = 0x01C40044 VPSS_CLKCTL
811ea550  MVKH 0x1c70000,B4   ; B4 = 0x01C72600 OSD
811ea560  MVKH 0x1c70000,B5   ; B5 = 0x01C72784 VPBE PCR
811ea564  STW A0(0x18),*A5[0] ; VPSS_CLKCTL = 0x18 → DACCLKEN|VENCLKEN = VENC+DAC clocks ON
811ea568  STW B10(0),*+B5[0]  ; VPBE PCR (0x01C72784) = 0
811ea56e  STW A0(0xFC),*B4[0] ; OSD MODE (0x01C72600) = 0xFC
811ea570  STW B10,*+A4[0]     ; OSD+0x08 OSDWIN0MD = 0   (A4=B4+8)
811ea578  STW B10,*+A5[0]     ; OSD+0x0C OSDWIN1MD = 0
811ea580  STW B10,*+A6[0]     ; OSD+0x10 OSDATRMD  = 0
811ea598  STW B0,*A5[0]       ; OSD+0x14 RECTCUR = (*+A11[0])>>4
811ea5a4  STW A0(150),*B4[0]  ; OSD+0x3C OSDWIN0ADR = 150
811ea5aa  STW A0(34),*A5[0]   ; OSD+0x40 OSDWIN1ADR = 34
811ea5c4..5d2                ; OSD+0x4C VIDWIN0XP = w
811ea5f2  STW A0,*B5[0]       ; OSD+0x50 VIDWIN0YP = (w2-34)>>1
811ea5f8  STW B10,*+B6[0]     ; VENC+0x08 VDPRO (0x01C72408) = 0   (B6=0x01C72408 @0x811ea5c8)
811ea600  STW B10,*+A5[0]     ; VENC+0xC4 DACSEL (0x01C724C4) = 0
811ea60c  STW B10,*+B4[0]     ; OSD+0x04 VIDWINMD (0x01C72604) = 0
811ea622  STW A0,*B4[0]       ; 0x01C723E8 = *+A11[2]
811ea628..634               ; HWI int9 disable + MVC ICR (0x200)
```
(More zero-writes at 0x811ea5b0/5b8/5f4/604: OSD+0x44/0x48/0x98-ish, VENC+0xDC.)

### B3. Enable / disable paths [VERIFIED]
- fn 0x811EA758 (mode select; A12=0x01C72400 VENC, B12=0x01C72600 OSD):
  if mode∈{2,3}: `811ea7ac STW B10(0),*+B12[1]` → OSD VIDWINMD=0, and
  `811ea7b0 LDW *+A12[0],A0; 811ea7b8 AND -4,A0,A0; 811ea7c0 STW A0,*+A12[0]` → **VMOD &= ~3 (video OFF)**.
- fn 0x811EAA90 (start path):
  ```
  811eab44  MVK 0x2400,A4 ; 811eab4c MVKH 0x1c70000,A4  ; A4 = 0x01C72400 VENC
  811eab54  LDW *A4[0],A0      ; VMOD
  811eab58  OR 3,A0,A0
  811eab60  STW A0,*+A4[0]     ; VMOD |= 3  → video ON
  811eab64  STB A12(1),*+A10[0]
  ```
- Task entry 0x811EAB78 (one of the 4 fns in hook object 0x80A56DD0) = **`BNOP.S2 B3,5` — empty stub task**
  [VERIFIED].
- 0x811EAB80 = large config-applier, called from host cmd **0x2008** handler (0x811F5704 inside
  0x811F5600, ← 0x811F1380 ← dispatch table 0x8110E250): copies host-message fields into the VPBE
  param struct at 0x80A55418 [VERIFIED call chain]. 0x811EADC4 (called at 0x811F56F0) copies more
  fields to 0x80A55348-region.

### B4. Verdict
NOT a power-down-only stub: the driver explicitly **enables the VENC and DAC clocks**
(VPSS_CLKCTL=0x18, 0x811ea564), configures OSD window regs and VENC regs (incl. DACSEL=0), and has
both an enable (VMOD|=3, 0x811eab60) and disable (VMOD&=~3, 0x811ea7c0) path. The VPBE "task" itself
is an empty stub (0x811EAB78), and no `GIO_create("/VPBE")` call site exists, so whether VMOD|=3 is
ever executed at runtime is UNRESOLVED (the DEV fxn table is the only route into 0x811EA42C/0x811EAA90,
plus host 0x2008 messages feeding the param struct). OSD window "addresses" are written with small
constants (150/34), not DDR2 framebuffer addresses → this code does not set up a real video frame
in DDR; consistent with debug/blank output only. [HYPOTHESIS] Analog DAC out would need DACSEL config;
DACSEL is written 0 here. The idea bank's "/VPBE videokimenet" note (bench IPMA) matches a factory
debug video out being present in the driver.
