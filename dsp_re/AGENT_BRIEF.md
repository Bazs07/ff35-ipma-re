# IPMA DSP reverse-engineering — shared brief for all workstreams

Target: Ford Focus Mk3.5 IPMA camera module (Continental CSF2F0). Two CPUs:
- **Host**: Renesas M32R (M32192), big-endian, firmware `F1FT-14F397-AG` (flash 0x10000..0xF4E37), raw image:
  `D:\FF3.5 firmware mods\_github_staging\IPMA\extracted\F1FT-14F397-AG.block00.0x00010000.bin` (file offset 0 = flash 0x10000).
  An M32R emulator (Rust, no disassembler subcommand, but `src/cpu.rs` decodes the full ISA) lives in `..\tools\m32r_emu`.
- **Vision DSP**: TI TMS320DM6437 (C64x+ core, little-endian), firmware `F1FT-14F397-BE` (zlib inside VBF, loaded by the M32R over HPI).
  Inflated TI hex6x boot table: `..\extracted\F1FT-14F397-BE.dsp_inflated.bin` (u32 entry, then [u32 size, u32 addr, data padded to 4] × 21).

This is **read-only static analysis**. Never modify any `.VBF` or anything under `extracted\`. Write only in your own
`dsp_re\work\<WS>\` folder and your findings file `dsp_re\findings\<WS>_*.md`.

## Tools already built (in `D:\FF3.5 firmware mods\_github_staging\IPMA\dsp_re\`)
- `dsp_full.dis` — **complete TI `dis6x` v8.3.12 disassembly** of all 21 sections (C64x+ incl. compact 16-bit insns
  and `.fphead` decoded correctly; data sections shown as `.word`). Line format: `addr  opcode  [||] [pred] MNEM.unit ops`.
  Grep it by lowercase 8-hex-digit address at line start, e.g. `grep -n "^8114fa40" dsp_full.dis`.
- `dsp.elf` — the same image wrapped as a C64x+ ELF (built by `mkelf.py`). TI tools are installed at
  `D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\bin\` (`dis6x.exe`, `ofd6x.exe`, `cl6x.exe`, `lnk6x.exe`, `hex6x.exe`).
  `python mkelf.py out.elf --cinit` builds a variant with .cinit applied.
- `dsp_mem.py` — `DSPImage()` Python class: maps all sections into L2 (0x10800000..0x10820000) + DDR2 (0x80000000..0x82000000),
  **applies `.cinit` (Sec 10, 1167 records)** by default; helpers `u32/u16/f32/cstr/read_bytes/find_str/find_u32_refs`.
  Its own `disasm_range()` uses capstone + a PARTIAL compact decoder — **do not trust it; use `dsp_full.dis` instead.**
- `refs.tsv` — xref index built from `dsp_full.dis` (`xref.py`): `insn  target  kind  note`.
  kind `K` = MVK/MVKH-constructed 32-bit constant (with string preview), `DP:<mnem>` = B14-relative access
  (B14 = DP = **0x80A569C0**, set in `c_int00` @ 0x81220580), `CALL`/`B` = branch targets. Find who references X:
  `grep -i "	8110DA73	" refs.tsv`.
- `strings.tsv` — NUL-terminated strings in non-code sections (post-cinit).

## Section map (idx, addr, end, size)
```
 0 80000000-80000040     64  reset stub -> branches to c_int00 0x81220560
 1 10800000-10800080    128  L2 header/data (HPI ring pointers 0x1080000C/0x10800010)
 2 10800080-108000FC    124  "BootNfo" + AdstAdedCrcS placeholder
 3 10807C0C-10807C2C     32  L2 data
 4 10804A00-10807800  11776  L2 code (fast kernels / ISRs?)
 5 8121E4C0-8121F1A0   3296  code
 6 10807CAC-10807D0C     96  L2 data
 7 81221000-81221200    512  code (likely HWI vector table, 32 B/vector)
 8 81217A80-8121E4C0  27200  code (rts / BIOS?)
 9 81110220-81201040 986656  main .text
10 81201040-81217A74  92724  .cinit
11 81220820-81220C70   1104  data (pointer table -> code, e.g. 0x811379F8...)
12 81220C70-81220D64    244  data
13 8121FE20-81220820   2560  code (c_int00 at 0x81220560)
14 8121F1A0-8121FE20   3200  code
15 81000000-81110207 1114631 const: PCA/QDA DB, tables, strings
16 80A57EE8-80A57F0C     36  data
17 80A57F2C-80A57F38     12  data
18 800000FC-80000100      4  data
19 80A6A2A0-80A6A4A0    512  data
20 80A6A000-80A6A2A0    672  data
```
DSP/BIOS 5.x style (strings `TSK_MON, TSK_idle, TSK_ACTL_main, TSK_ROI_HIGH/MID/LOW, TSK_ROI_DMAJobHandler,
TSK_ROI_BuildRoiList, TSK_ccdc, TSK_ERR, TSK_MEAS_ASP, TSK_UART_TX/RX` @ 0x8110E1AA.., devices `/MCASP /UART0 /CCDC /VPBE`
@ 0x8110E190..). DM6437 peripheral MMRs: VPFE/CCDC 0x01C70400 (CCDC regs, VPFE base 0x01C70000), VPBE/VENC 0x01C72400/0x01C72780 (OSD 0x01C72600),
EDMA3 CC 0x01C00000, McASP0 0x01D01000 (data port 0x01D02000), UART0 0x01C20000, HPI 0x01C67800, I2C 0x01C21000,
PSC 0x01C41000, timers 0x01C21400.., interrupt controller in megamodule 0x01800000 (see SPRU871K).

## Reference docs
- Verified architecture so far: `..\docs\IPMA_CSF2F0_VERIFIKALT_ARCHITEKTURA.md` (Hungarian) — section 3 covers HPI/MSGQ,
  `0x2008` host->DSP, `0x3012/0x3010` DSP pull from host (44-entry provider table at M32R 0xD4574, index 0x2B = NVM cal),
  `0x2010` DSP->host 0x49C-byte frame (M32R unpacker 0xB0E74; blocks +0x000 LD 0x8C B, +0x090 TSR 0x36C B, +0x400/+0x414 alignment).
- Idea bank: `..\docs\IPMA_FEJLESZTESI_OTLETBANK.md`. Older reference analysis (unverified, treat as hints only):
  `D:\FF3.5 firmware mods\_referencia_repok\IPMA_Firmware_Mod-master\IPMA_dsp_application.md`.
- TI docs: DM6437 datasheet `C:\Users\vbazs\.t3\userdata\attachments\mcp-d8a9ac5d-d9b5-4144-a96f-a0b0fa11ea0f-a98abb06-96ca-4f40-af51-bc72b8d1a5ab-pdf.pdf`,
  C64x+ Megamodule ref (SPRU871K) `C:\Users\vbazs\.t3\userdata\attachments\thread-mcp-c0366b7d-2d2c-43c9-b749-b196572404a8-90928b3a-d8f6-45bb-a3bd-ffade5a3-3523f8d8-a014-4302-9ccd-d6af919d4c34-pdf.pdf`.

## Known claims from a previous (unreliable) session — verify, don't inherit
- LaneDetectionAlgo 25-step pipeline at 0x8114DED0 (stage names via strings: Canny, LDBoundaryTracker, LDObstacleTracker,
  LaneTracker, YawRateEstimation, AutoCalibrate, Blockage 0x811B8560, ApplyTrackedPitch, FDLAlgo 0x8116F040 gated by context+0x894).
- "Checksum of CODE SEG %2x" (string 0x8110DA73) printed by code near 0x811E9600 calling CRC routine 0x811E77D0 over 0x81000000..+0x400000.
- Signal-monitor name table near 0x81104D40 with "LR pitch angle" (~0x811052E0) and "LR block det" (~0x81105310).
- **CORRECTED (coordinator, verified)**: stage calls in LaneDetectionAlgo (ctx = A11): AutoCalibrate = 0x811B8560 (gated by
  [ctx+0x898]) — NOT Blockage; Blockage = CALLP 0x81128BE0; Canny = 0x8115FB24 (alt 0x8115FE24 if [ctx+0x890]);
  FDLAlgo stage = CALLP 0x8113D240; ApplyTrackedPitch inlined 0x8114F684..0x8114FA34 (uses ctx+0x894, B 0x8116F040).
- **CORRECTED AGAIN (verified by WS4 + coordinator)**: 0x8110E250 IS the DSP message-receive dispatch table, 12-byte rows
  [u16 msgId, u16 0][u32 handler][u32 flags|len]: 0x0000,0x0004,0x0104,0x0106,0x0206,0x0208,0x1000,0x1002,
  0x2008 (len 0x2DC, handler 0x811F1368), 0x2010, 0x3000, 0x3002, 0x3010 (handler 0x811F1540), 0x3012. The
  "monotonic integers" seen earlier are a different table further on.

## Evidence standard (mandatory)
Every claim must cite addresses and a short verbatim excerpt from `dsp_full.dis` (or a hexdump). Tag each claim
**[VERIFIED]** (you read the code/data path end to end) or **[HYPOTHESIS]** (inferred). Say explicitly what you could not
resolve. Prefer fewer correct facts over many guesses. Remember C64x+ has 5 branch delay slots and calls via
`CALLP`/`B` + `ADDKPC`/`MVK` return setups; function args A4,B4,A6,B6,A8,B8...; return A4; SP = B15; DP = B14.
