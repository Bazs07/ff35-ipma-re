# WS1 — DSP/BIOS architecture and memory map

Target: TI TMS320DM6437 firmware `F1FT-14F397-BE`. Static analysis only; `.cinit` is applied before reading objects.

**Evidence convention.** Numeric fields marked **[VERIFIED]** were read directly from the post-cinit image and cross-checked against the cinit record. Functional descriptions marked **[HYPOTHESIS]** are based on the cited entry-point instructions and calls, not execution. Stack ranges below are `[base, base+size)`.

## 1. DSP/BIOS tasks

**[VERIFIED]** Thirteen 0x60-byte `TSK` objects occupy `0x80F2A8F8..0x80F2ADD8`. Object `+0x28/+0x2C` is priority/mask, `+0x30` initial SP, `+0x44/+0x48/+0x4C` stack base/size/segment ID, and `+0x50` name. Each initial stack frame has `0x8121D000` at frame `+0x08`, `0x8121BEF8` at `+0x10`, and the application PC at `+0x50`. The application PC is used as the task entry below.

| TSK object | Name | Entry PC | Priority (mask) | Stack range | Size | Segment ID | Entry behavior |
|---|---|---:|---:|---|---:|---:|---|
| `0x80F2A8F8` | `TSK_MON` | `0x811E970C` | 7 (`0x80`) | `0x80F2A0F8..0x80F2A8F8` | `0x800` | `0x80A56DD0` | **[VERIFIED, WS1b]** Safety monitor: initializes monitor records at `0x80A554D0`/`0x80A554F0`, then loops on semaphore `0x80A563E4`; every 10th cycle it runs one of the seven L2 CPU self-test routines through `0x81201020` (§6) and reports a failure with id `0x80F`, then compares system-module registers `0x01C40000/04` with constants. |
| `0x80F2A958` | `TSK_idle` | `0x8121E380` | 0 (`0x1`) | `0x80A57AE8..0x80A57EE8` | `0x400` | `0xFFFFFFFF` | **[VERIFIED]** BIOS idle body: loads a pointer at `0x80A572A8` and branches to `0x8121DD44`; it returns to `0x8121E380`. |
| `0x80F2A9B8` | `TSK_ACTL_main` | `0x811FA628` | 8 (`0x100`) | `0x80F100F8..0x80F140F8` | `0x4000` | `0x80A56DD0` | **[HYPOTHESIS]** Main application control: performs startup calls (`0x81200C80`, `0x811EFFD8`, `0x811F8FA0`), then loops on `0x811F1704`. |
| `0x80F2AA18` | `TSK_ROI_HIGH` | `0x811ECE64` | 4 (`0x10`) | `0x80F140F8..0x80F180F8` | `0x4000` | `0x80A56DD0` | **[HYPOTHESIS]** High-priority ROI worker: waits through `0x8121D240` on DP object `0x80A57744`, invokes common ROI worker `0x811ECAAC`, releases through `0x8121E1C0`, and repeats. |
| `0x80F2AA78` | `TSK_ROI_MID` | `0x811ECD08` | 5 (`0x20`) | `0x80F1C0F8..0x80F200F8` | `0x4000` | `0x80A56DD0` | **[HYPOTHESIS]** Mid-priority ROI worker, using DP object `0x80A57740` and the same `0x811ECAAC` worker; includes a bounded retry/error loop. |
| `0x80F2AAD8` | `TSK_ROI_LOW` | `0x811ECDE8` | 2 (`0x4`) | `0x80F180F8..0x80F1C0F8` | `0x4000` | `0x80A56DD0` | **[HYPOTHESIS]** Low-priority ROI worker, using DP object `0x80A5773C` and `0x811ECAAC`. |
| `0x80F2AB38` | `TSK_ROI_DMAJobHandler` | `0x811D5AD0` | 11 (`0x800`) | `0x80F240F8..0x80F260F8` | `0x2000` | `0x80A56DD0` | **[HYPOTHESIS]** Waits for queued DMA work, selects a job/function from the packet, calls `0x811F8E10` and `0x811EC820`, then posts completion. |
| `0x80F2AB98` | `TSK_ROI_BuildRoiList` | `0x811D6298` | 11 (`0x800`) | `0x80F220F8..0x80F240F8` | `0x2000` | `0x80A56DD0` | **[HYPOTHESIS]** Builds/copies ROI-list records: waits on DP object `0x80A57738`, calls `0x8121E040` and `0x811D5260`, updates list links/flags, and posts completion. |
| `0x80F2ABF8` | `TSK_ccdc` | `0x811C9F08` | 10 (`0x400`) | `0x80A66000..0x80A68000` | `0x2000` | `0xFFFFFFFF` | **[HYPOTHESIS]** CCDC capture task: initializes channel state, opens `/CCDC` (`0x81109F91`) through `0x812197E0`, then enters frame/channel processing. |
| `0x80F2AC58` | `TSK_ERR` | `0x811F9C70` | 6 (`0x40`) | `0x80F2ADD8..0x80F2B1D8` | `0x400` | `0x80A56DD0` | **[HYPOTHESIS]** Error/measurement task: waits on DP object `0x80A57728`, timestamps via `0x811ED580`, and handles queued error records with timeouts. |
| `0x80F2ACB8` | `TSK_MEAS_ASP` | `0x811ED560` | 15 (`0x8000`) | `0x80F200F8..0x80F220F8` | `0x2000` | `0x80A56DD0` | **[VERIFIED]** One-shot measurement setup wrapper: calls `0x811ECEE0`, `0x811ECFC8`, and `0x811ED530`, then returns. |
| `0x80F2AD18` | `TSK_UART_TX` | `0x811EE390` | 12 (`0x1000`) | `0x80F280F8..0x80F2A0F8` | `0x2000` | `0x80A56DD0` | **[HYPOTHESIS]** UART transmit task: waits on a synchronization object, then repeatedly calls transmit routine `0x811EE2C0`. |
| `0x80F2AD78` | `TSK_UART_RX` | `0x811EE808` | 12 (`0x1000`) | `0x80F260F8..0x80F280F8` | `0x2000` | `0x80A56DD0` | **[HYPOTHESIS]** UART receive task: opens `/UART0` (`0x8110F043`) through `0x812197E0`, initializes RX state through `0x811EE3D4`, then calls receive routine `0x811EE68C`. |

**Correction (WS1b).** The DP-relative wait objects in the table were originally listed at wrong addresses (`0x5C0`/`0x5F0` too high); they are now `0x80A57744` (`811ece88 LDW *+B14[865]`), `0x80A57740`, `0x80A5773C`, `0x80A57738` and `0x80A57728` (`811f9c90 LDW *+B14[858]`), as indexed in `refs.tsv` **[VERIFIED]**. These words are initialised to `0xFFFFFFFF` and hold handles passed to `0x8121D240`. The "segment ID" column is explained in §4.3.

Representative post-cinit evidence (MON object and its initial frame):

```text
80F2A8F8: 80F2A958 80A56418 0000ABC2 80F2A904
80F2A918: 80F2A914 80A55ED8 00000007 00000080  ; +0x24 environment, +0x28 pri, +0x2C mask
80F2A928: 80F2A890 00000000 00000000 80A6A054  ; +0x30 initial SP
80F2A938: 00000000 80F2A0F8 00000800 80A56DD0  ; +0x44 stack, +0x48 size, +0x4C segment
80F2A948: 8110E1AA 00000000 00000000 00000001  ; +0x50 name = "TSK_MON"
80F2A894: 00000000 00000000 8121D000 00000000  ; frame +0x00/+0x08
80F2A8A4: 8121BEF8 00000000 00000000 00000000  ; frame +0x10
80F2A8E4: 811E970C 8121C1A0 00000000 00000000  ; frame +0x50 entry PC
```

The separate application name-pointer table at `0x80A554D0` has only eight entries (`ACTL_main`, `ccdc`, `MEAS_ASP`, `MON`, `BuildRoiList`, `DMAJobHandler`, `LOW`, `MID`) and is not the BIOS object table **[VERIFIED]**:

```text
80A554D0: 8110D9D2 8110D9E0 8110D9E9 8110D9F6
80A554E0: 8110D9FE 8110DA13 8110DA29 8110DA35
```

Entry-point evidence examples:

```text
811ed560  STW.D2T2 B3,*B15--[2]
811ed564  CALLP.S2 0x811ecee0,B3
811ed568  CALLP.S2 0x811ecfc8,B3
811ed56c  CALLP.S2 0x811ed530,B3
811ed576  BNOP.S2 B3,5

811c9f58  MVK.S1  0xffff9f91,A4
811c9f64  CALLP.S2 0x812197e0,B3
811c9f68  MVKH.S1 0x81100000,A4       ; A4 = 0x81109F91 = "/CCDC"

811ee82c  MVK.S2  0xfffff043,B10
811ee830  MVKH.S2 0x81100000,B10      ; B10 = 0x8110F043 = "/UART0"
811ee844  CALLP.S2 0x812197e0,B3
```

## Remaining sections

§2 device table, §3 HWI vectors, §4 memory map / `.cinit`, §5 free-DDR2 verification, §6 L2 code and data, §7 boot, cache and EDMA3 follow below; a summary of the whole file is at the end (§8).

## 2. DEV / GIO / IOM device table

**[VERIFIED]** Four 0x24-byte DEV objects are linked at `0x80000040..0x800000D0`; their type tag is `0xABC5`. The first six function pointers follow the usual IOM order `mdBindDev`, `mdUnBindDev`, `mdControlChan`, `mdCreateChan`, `mdDeleteChan`, `mdSubmitChan`. CCDC and VPBE have two additional operation pointers. `devid` is zero for all four; only UART0 has a non-NULL parameter pointer, and its pointed-to words are zero.

| DEV object | Name | `IOM_Fxns` | bind | unbind | control | create | delete | submit | Extra operations | Params / instance |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| `0x80000040` | `/MCASP` (`0x8110E190`) | `0x80A567A0` | `0x811E0C56` | `0x8121E3A0` | `0x811E0CA0` | `0x811E0CC0` | `0x811E0FB0` | `0x811E1290` | — | `NULL` / `0x80A56798` |
| `0x80000064` | `/UART0` (`0x8110E197`) | `0x80A48720` | `0x811DBB50` | `0x811DB1E0` | `0x811DB5F2` | `0x811DB3A4` | `0x811DB2E2` | `0x811DB260` | — | `0x80A551C4` (zero) / `0x80A551C0` (zero) |
| `0x80000088` | `/CCDC` (`0x8110E19E`) | `0x80A5674C` | `0x811D197C` | `0x8121E3A0` | `0x811D1820` | `0x811D19C0` | `0x811D1EF0` | `0x811D1FAC` | `0x811D2354`, `0x811D2488` | `NULL` / `0x80000B50` |
| `0x800000AC` | `/VPBE` (`0x8110E1A4`) | `0x80A56774` | `0x811EA3E4` | `0x8121E3A0` | `0x811EA3C0` | `0x811EA42C` | `0x811EA698` | `0x811EA758` | `0x811EA828`, `0x811EA944` | `NULL` / `0x80A56534` |

**[VERIFIED]** The DEV initialization table at `0x80A56DEC` is `[0x811E0C54 (MCASP), 0x811EE8D0 (UART), 0x811D2BD0 (CCDC), 0x811EAB78 (VPBE)]`, followed by count 4 at `0x80A56DFC`. The separate strings `/CCDC` at `0x81109F91`, `/UART0` at `0x8110F043`, and `/MCASP` at `0x811101F8` are application GIO-open names, not additional DEV objects.

```text
80000088: 800000AC 80000064 0000ABC5 8110E19E  ; /CCDC DEV
80000098: 80A5674C 00000000 00000000 00000001
800000A8: 80000B50
80A5674C: 811D197C 8121E3A0 811D1820 811D19C0
80A5675C: 811D1EF0 811D1FAC 811D2354 811D2488

80000064: 80000088 80000040 0000ABC5 8110E197  ; /UART0 DEV
80000074: 80A48720 00000000 80A551C4 00000001
80000084: 80A551C0
80A48720: 811DBB50 811DB1E0 811DB5F2 811DB3A4
80A48730: 811DB2E2 811DB260 00000000 00000000
```

**Unresolved:** the two extended CCDC/VPBE operation numbers and UART baud/format parameters are runtime channel configuration, not present in the static DEV parameter block.

## 3. HWI vectors and dispatch

**[VERIFIED]** `ISTP <- 0x81221000` at `0x8121FE7C..0x8121FE84`. Section 7 is sixteen 32-byte vectors, `0x81221000 + 0x20*N`. The same init writes `INTMUX1=0x07020100`, `INTMUX2=0x0B0A0903`, `INTMUX3=0x0F040D0C` at `0x01800104/08/0C`. Event names below are from DM6437 datasheet Table 6-21 (SPRS345D). “Unused loop” is a literal self-branch in the firmware, not a guess.

| N | Vector | Selected source | Stub / handler | Interpretation |
|---:|---|---|---|---|
| 0 | `0x81221000` | RESET | `0x81220560` | **[VERIFIED]** Reset entry. |
| 1 | `0x81221020` | NMI/exception | `0x8121AC00` | **[VERIFIED]** NMI/exception path; reads `IERR` and `ISTP`. |
| 2 | `0x81221040` | Reserved | self-loop `0x81221040` | **[VERIFIED]** Unused loop. |
| 3 | `0x81221060` | Reserved CPU vector / BIOS-special | `0x81218B20`, dispatch slot 3 -> `0x8121F3E4` | **[VERIFIED]** Active code despite reserved architectural vector; handler accesses `RTDX_CFG`. Do not assign INTMUX event 0 to this vector. |
| 4 | `0x81221080` | event 0 = combined events 0..31 | `0x81218B20`, slot 4 -> `0x8121C780`, group 0 | **[VERIFIED]** Combined-event dispatcher; arg mask `0x10`. |
| 5 | `0x812210A0` | event 1 = combined events 32..63 | `0x81218B20`, slot 5 -> `0x8121C780`, group 1 | **[VERIFIED]** Combined-event dispatcher; arg mask `0x20`. |
| 6 | `0x812210C0` | event 2 = combined events 64..95 | `0x81218B20`, slot 6 -> `0x8121C780`, group 2 | **[VERIFIED]** Combined-event dispatcher; arg mask `0x40`. |
| 7 | `0x812210E0` | event 7 = `TINTH1` | self-loop `0x812210E0` | **[VERIFIED]** Routed by INTMUX but no installed handler. |
| 8 | `0x81221100` | event 3 = combined events 96..127 | `0x81218B20`, slot 8 -> `0x8121C780`, group 3 | **[VERIFIED]** Combined-event dispatcher; arg mask `0x100`. |
| 9 | `0x81221120` | event 9 = `EMU_DTDMA` | self-loop `0x81221120` | **[VERIFIED]** Unused loop. |
| 10 | `0x81221140` | event 10 = reserved | self-loop `0x81221140` | **[VERIFIED]** Unused loop. |
| 11 | `0x81221160` | event 11 = `EMU_RTDXRX` | `0x81218B20`, slot 11 -> `0x8121F7CC` | **[VERIFIED]** RTDX receive handler; accesses `RTDX_XMT_CNTL`, `RTDX_CFG`, and callback state. |
| 12 | `0x81221180` | event 12 = `EMU_RTDXTX` | `0x81218B20`, slot 12 -> `0x8121F574` | **[VERIFIED]** RTDX transmit handler; accesses `RTDX_REG_CNTL`, `RTDX_WADDR`, `CMSG`. |
| 13 | `0x812211A0` | event 13 = `IDMAINT0` | self-loop `0x812211A0` | **[VERIFIED]** Unused loop. |
| 14 | `0x812211C0` | event 4 = `TINTL0` | `0x8121BC10`, slot 14 -> `0x8121DD44` | **[VERIFIED]** Timer tick path; walks a function-pointer list at `0x80F2B73C` whose first entry is `0x81219700`. |
| 15 | `0x812211E0` | event 15 = reserved | self-loop `0x812211E0` | **[VERIFIED]** Unused loop. |

```text
8121fe7c  MVK.S1   0x1000,A0
8121fe80  MVKH.S1  0x81220000,A0
8121fe84  MVC.S2X  A0,ISTP
8121fe88  MVK.S1   0x0104,A0
8121fe8c  MVKH.S1  0x1800000,A0
8121fe90  MVK.S2   0x0100,B1
8121fe94  MVKH.S2  0x7020000,B1        ; 0x07020100 -> INTMUX1
8121fe98  STW.D1T2 B1,*A0++[1]
8121fe9c  MVK.S2   0x0903,B1
8121fea0  MVKH.S2  0xb0a0000,B1        ; 0x0B0A0903 -> INTMUX2
8121fea4  STW.D1T2 B1,*A0++[1]
8121fea8  MVK.S2   0x0d0c,B1
8121feac  MVKH.S2  0xf040000,B1        ; 0x0F040D0C -> INTMUX3
8121feb0  STW.D1T2 B1,*A0++[1]
```

**[VERIFIED]** The general dispatcher at `0x81218B20` saves CPU context, indexes 16-byte records at `0x80A571A8 + 0x10*N`, loads the handler from record `+0x00`, and branches to it at `0x81218C5C`. Relevant records are:

```text
80A571D8: 8121F3E4 00000008 00000001 00000000  ; slot 3
80A571E8: 8121C780 00000010 00000001 00000000  ; slot 4, group 0
80A571F8: 8121C780 00000020 00000001 00000001  ; slot 5, group 1
80A57208: 8121C780 00000040 00000001 00000002  ; slot 6, group 2
80A57228: 8121C780 00000100 00000001 00000003  ; slot 8, group 3
80A57258: 8121F7CC 00001808 00000001 00000000  ; slot 11
80A57268: 8121F574 00001808 00000001 00000000  ; slot 12
80A57288: 8121DD44 00004000 00000001 80F2B73C  ; slot 14
```

For combined events, `0x8121C780` reads masked-event flags at `0x018000A0 + 4*group`, acknowledges through `0x01800040 + 4*group`, and indirectly calls entries in the per-group function/argument tables based at `0x80A569CC` **[VERIFIED]**. The individual 32 callback slots per group were not all functionally classified.

## 4. Memory map

Scripts for everything in §4–§7 are in `work\WS1b\` (`cinit_ranges.py`, `cinit_class.py`, `occupancy.py`, `constscan.py`,
`ptrscan.py`, `periph_ptrs.py`, `l2_funcs.py`, `dis.sh`). "K ref" = MVK/MVKH-built constant in `refs.tsv`.

### 4.1 Role of the 21 boot-table sections

| # | Range | Size | Role | Evidence / tag |
|---:|---|---:|---|---|
| 0 | `80000000-80000040` | 64 | Reset stub, branches to `c_int00` | `refs.tsv`: `80000028 -> 81220560 K` **[VERIFIED]** |
| 1 | `10800000-10800080` | 128 | L2 HPI boot header (`01010101 10000000 0 0 0 FFFFFFFF 0…`): mode / progress / error / ring pointers / CRC reference `0x10800018` (WS2 §1.3, §3.2) | raw dump **[VERIFIED]** |
| 2 | `10800080-108000FC` | 124 | `BootNfo` record (`"BootNfo\0"`, len `0x7C`, magic `AA5AA555`, `A.D.C._CRCstAdstAdedCrcS`, `CSF2F0`, `DSP`, `F1FT-14F397-BE`) | raw dump **[VERIFIED]** |
| 3 | `10807C0C-10807C2C` | 32 | L2 initialised data `FFFF, 5454, 5151, 3333, AAAA, 2222, FFFFFFFF, 3` = constants of the L2 function at `0x10807540` (§6) | K ref `10807554 -> 10807C0C` **[VERIFIED]** |
| 4 | `10804A00-10807800` | 11776 | L2 code (§6) | §6 |
| 5 | `8121E4C0-8121F1A0` | 3296 | RTS floating-point / arithmetic helpers: leaf functions that build `0x3FF00000`, `0x3F800000`, called from all over `.text` (`81110E80 CALLP 8121ECE0`, `81113B84 CALLP 8121F0A0`, …) | callers **[VERIFIED]**; library name **[HYPOTHESIS]** |
| 6 | `10807CAC-10807D0C` | 96 | Four 24-byte DSP/BIOS `LOG` objects; zero in the image, filled by `.cinit` records 0–3 (§4.2) | raw vs post-cinit dump **[VERIFIED]** |
| 7 | `81221000-81221200` | 512 | HWI vector table (§3) | §3 |
| 8 | `81217A80-8121E4C0` | 27200 | DSP/BIOS kernel: HWI dispatcher `81218B20`, MEM (`8121A840`, `8121B1A0`, `8121DBC0`), cache (`8121C2E0..8121C540`), `auto_init` `8121BF20`, SEM/TSK/driver-open code | **[VERIFIED]** for the cited functions |
| 9 | `81110220-81201040` | 986656 | Application `.text` (incl. `main` `81200F80`, BIOS user-init `81200300`) | |
| 10 | `81201040-81217A74` | 92724 | `.cinit`, 1167 records | `812205a8 MVK 0x1040,A4 / MVKH 0x81200000,A4`, then call of `8121BF20` **[VERIFIED]** |
| 11 | `81220820-81220C70` | 1104 | `.switch` jump tables: 276 words, all 276 are pointers into Sec 9 (`811379F8, 811377F0, … 811D3CEC`) | Python check **[VERIFIED]** |
| 12 | `81220C70-81220D64` | 244 | BIOS fill table: triples `[word count, address, fill value]`, 0-terminated; walked by BIOS init at `8121FF64` | below **[VERIFIED]** |
| 13 | `8121FE20-81220820` | 2560 | BIOS init/start code: `BIOS_init` `8121FE20`, `BIOS_start` `812200E8`, `c_int00` `81220560`, PSC helper `81220620`, `MEM_init` `812206E0` | §7 **[VERIFIED]** |
| 14 | `8121F1A0-8121FE20` | 3200 | RTDX library (handlers `8121F3E4`, `8121F574`, `8121F7CC` of §3; the only code that references `80F0808C..80F080F0`) | refs **[VERIFIED]**; name **[HYPOTHESIS]** |
| 15 | `81000000-81110207` | 1114631 | `.const` (PCA/QDA DB, tables, strings, CRC tables `810FC270..810FE270`, `81108400`, `81108800`) | |
| 16 | `80A57EE8-80A57F0C` | 36 | `.pinit`: 8 constructor pointers `811DE3F8, 811E5C50, 81170874, 811F2080, 81181A40, 811B10B8, 8121F900, 8121F294`, then 0 | call loop `8121BFF8..8121C032` **[VERIFIED]** |
| 17 | `80A57F2C-80A57F38` | 12 | `0000DBEF 0000DBEF 0`. BIOS init copies `[80A57F2C] -> [80A57F30]` (`8121FF48..60`) and sets `[80A57F34] = 1`; `80A57F30` is read by 21 places in the BIOS kernel (`81219058 … 8121D398`) | **[VERIFIED]**; meaning (BIOS trace-enable mask) **[HYPOTHESIS]** |
| 18 | `800000FC-80000100` | 4 | `.args`: `c_int00` loads `argc/argv/envp` from `800000FC/100/104` and calls `main` | `812205c8..d8` **[VERIFIED]** |
| 19 | `80A6A2A0-80A6A4A0` | 512 | Zero-filled BIOS buffer; only pointers to it: `80A5693C`, `80A56940` | **[VERIFIED]**; "SYS trace buffer" **[HYPOTHESIS]** |
| 20 | `80A6A000-80A6A2A0` | 672 | 42 × 16-byte `STS` objects (`0, 0, 0, 80000000`); TSK objects point into it (`+0x3C` = `80A6A054`, `80A6A064`, …) | layout **[VERIFIED]** |

Fill table (Sec 12) and its walker **[VERIFIED]**:

```text
81220C70: 00000FF0 80A60000 00C0FFEE 00000004   ; 0xFF0 words @80A60000 = 00C0FFEE  (system stack)
81220C80: 80F2B72C FFFFFFFF 00002000 80F080F8   ; 4 words @80F2B72C ; 0x2000 words @80F080F8 = FFFFFFFF
81220C90: FFFFFFFF 000001E7 80F2A0F8 BEBEBEBE   ; then the 13 task stacks = BEBEBEBE
81220CA0: 000000E7 80A57AE8 BEBEBEBE 00000FE7
81220CB0: 80F100F8 BEBEBEBE 00000FE7 80F140F8   ; ... 80F1C0F8, 80F180F8, 80F240F8, 80F220F8, 80A66000,
                                                ;     80F2ADD8, 80F200F8, 80F280F8, 80F260F8
81220D30: 00002000 80A58000 FFFFFFFF 00000800   ; LOG buffers = FFFFFFFF
81220D40: 80A68000 FFFFFFFF 00000800 80A64000
81220D50: FFFFFFFF 00000400 10808000 FFFFFFFF
81220D60: 00000000
8121ff64  MVK.S1 0x0c70,A4          8121ff68  MVKH.S1 0x81220000,A4
8121ff6c  LDW.D1T2 *A4++[1],B0      ; count
8121ff6e  LDW.D1T1 *A4++[1],A0      ; address
8121ff70  LDW.D1T2 *A4++[1],B2      ; value
8121ff74  [!B0] BNOP.S2 0x8121ff8a,0
8121ff78  STW.D1T2 B2,*A0++[1]      8121ff80  SUB.D2 B0,1,B0      8121ff82  [ B0] BNOP.S2 0x8121ff78,0
```

### 4.2 `.cinit` — 1167 records, 79 940 payload bytes, destinations `0x10807CAC..0x80F2B744`

No record targets `0x81000000..0x82000000` **[VERIFIED]** (`cinit_ranges.py`). Records merged when the gap is
≤ 0x100 bytes → 44 ranges, grouped here by content (`cinit_class.py` counts code/const/data pointers per range):

| Destination range | Recs | Bytes | Content | Tag |
|---|---:|---:|---|---|
| `10807CAC-10807D0C` (L2) | 4 | 96 | 4 `LOG` objects: buffers `80A58000` (mask `7FFF`), `80A68000` (`1FFF`), `80A64000` (`1FFF`), `10808000` (`0FFF`). `10807CC4` is the handle used by the application's `LOG_printf` `8121E3C0` | **[VERIFIED]** |
| `80000040-80000150` | 6 | 200 | 4 DEV objects (§2) + zeroed CCDC driver state | **[VERIFIED]** |
| `80000B10-80000BF0` | 3 | 152 | CCDC driver: 16-entry function table `80000B10` (`8121DDA0 … 8121B1A0`), instance `80000B50`, capture parameters `80000BAC` (`… 0x320, 0x3E8, 0, 0x2F0 (752), 0, 0x1E0 (480), 0x32`) | data **[VERIFIED]**, field names **[HYPOTHESIS]** |
| `8081EBD4`, `8091BB38-8091BB68`, `80974C68-80974CCB`, `809A46F0-809A4750`, `809A5A60` | 7 | 251 | isolated initialised statics inside the big `.far` area: `8091BB50 = {0, 8081F298 (lane ctx), 811598EC}`, `8091BB5C = {0, 8091BAE8, 811EF480}` (object + method pairs), a 99-byte LUT at `80974C68` | data **[VERIFIED]** |
| `80A05100-80A0EBA0` | 23 | 39390 | **Buffer-pool configuration**: 16 pool descriptors `{base, total, elem}` at `80A05100` covering exactly `809FB100..80A05100` (3×(48×0x80), 2×(16×0x80), 4×(6×0x80), 3×0x300, 3×0x500, 2×(4×0x180), 3×(16×0x80)); large initialised tables `80A05388` (0x1000), `80A06388` (0x2000), `80A08388` (0x6800) picked up at `811F3BA8..811F3BD8` | pool table **[VERIFIED]**; "MSGQ/POOL" naming **[HYPOTHESIS]** |
| `80A1F768-80A1F834` | 1 | 204 | s16 ramp LUT (`F5F6 F737 F878 … 0A0A`) used by the CCDC task (`811C9784`) | data **[VERIFIED]** |
| `80A308F8-80A37290` | 193 | 21006 | Country table (`"Afghanistan"`, `"AQ"`, `"AT"`, `"Reunion"` …); only user `811C4xxx` | strings **[VERIFIED]** |
| `80A3A2A0-80A3A2E0`, `80A42160-80A421A0`, `80A48720`, `80A4C568` | 8 | 156 | small statics; `80A48720` = UART `IOM_Fxns` (§2) | **[VERIFIED]** |
| `80A4DCC0-80A4E148`, `80A4E388-80A4EBB0` | 4 | 3248 | **float parameter banks** (`3EA147AE 3E4CCCCD 3E75C28F …`), descriptor list at `80A4DCCC = {80A4E388, 1, 80A4E3A4, 2, …}`; users `811A4xxx–811A6xxx`, `811D7xxx`, `811E8xxx`, `811F1xxx`, `811FExxx`, `81200xxx` | data **[VERIFIED]**; owner algorithm → WS4 |
| `80A50F30-80A51A9B` | 19 | 2858 | byte/colour tables (`80808080`, `80C06060`, `80FF8040`), users `81173xxx/81174xxx` | purpose **[HYPOTHESIS]** |
| `80A52098-80A52610` | 2 | 1396 | **EDMA3 LLD global configuration** (§7.4) | **[VERIFIED]** |
| `80A54138-80A543A2`, `80A54CD4-80A54E71` | 20 | 765 | **monitor / measurement tables**: 42 code pointers + 20 string pointers (`8110CFA8 …`); users `811EDxxx`, `811F0xxx`, `811FDxxx` | data **[VERIFIED]** |
| `80A55000..80A55F20` (7 ranges) | 30 | 1176 | task-name table `80A554D0` (§1), UART parameters `80A55188..C4`, `double` LUT at `80A55B58` (`3FF00000:00000000, 3FEEA4AF:A2A490DA …`) | data **[VERIFIED]** |
| `80A560F0-80A57AE6` | 703 | 4454 | **BIOS static objects + initialised `.bss`**: queue heads `80A56400..80A56440` (SEM list → `80F2B1D8`, TSK list → `80F2A8F8`, DEV list → `80000040`), `IOM_Fxns` `80A5674C/74/A0`, segment-id word `80A56DD0`, DEV init table `80A56DEC`, HWI dispatch table `80A571A8`, `MEM_memtab` pointer `80A57358`; 200 code pointers in total | cited objects **[VERIFIED]** |
| `80A57E84-80A57F2C` | 3 | 128 | idle-task initial frame + BIOS function table `80A57F0C` (`8121D940, 8121E3E0, 8121DEC0, 8121CD80, 8121E280, 8121E460, 8121E480, 8121DF80`) | **[VERIFIED]** |
| `80A67F9C`, `80F14094`, `80F18094`, `80F1C094`, `80F20094`, `80F22094`, `80F24094`, `80F26094`, `80F28094`, `80F2A094`, `80F2A894`, `80F2B174` | 12 | 1152 | 96-byte initial stack frames of the 12 non-idle tasks (§1) | **[VERIFIED]** |
| `80A6A000-80A6A2A0` | 42 | 672 | STS objects (same bytes as Sec 20) | **[VERIFIED]** |
| `80F0808C-80F080E8` | 3 | 12 | RTDX state: `80F0808C = 80F00080`, `80F08090 = 80F08088` (buffer begin / end) | data **[VERIFIED]** |
| `80F2A8F8-80F2ADD8` | 13 | 1248 | 13 `TSK` objects (§1) | **[VERIFIED]** |
| `80F2B1D8-80F2B744` | 70 | 1372 | 20 `SEM` objects (44 B each, tag `ABC0`, `8121B520`) at `80F2B1D8..80F2B548`; two pipe-like objects `80F2B548..80F2B600` (buffers `80F2B72C`/4 words and `80F080F8`/0x2000 words); idle-loop function tables `80F2B6C8/80F2B6E4` (WS2 §1.2); tick list `80F2B73C` (§3) | data **[VERIFIED]**; "PIP/HST" naming **[HYPOTHESIS]** |

### 4.3 Stacks, heap, log buffers (BIOS configuration)

**System (boot/HWI) stack** **[VERIFIED]**: `c_int00` sets `B15 = (0x80A60000 + 0x3FFC) & ~7 = 0x80A63FF8`; the fill table
pre-paints `0x80A60000..0x80A63FC0` with `0x00C0FFEE`. Stack region = `0x80A60000..0x80A64000` (16 KB).

```text
81220568  MVK.S2  0x0000,B15        8122056c  MVKH.S2 0x80a60000,B15
81220570  MVK.S2  0x3ffc,B0         81220578  ADD.D2  B0,B15,B15       8122057c  AND.D2 -8,B15,B15
81220580  MVK.S2  0x69c0,B14        81220584  MVKH.S2 0x80a50000,B14   ; DP = 0x80A569C0
```

**Task stacks** (§1 + fill table, pattern `BEBEBEBE`): `80A57AE8..80A57EE8` idle; `80A66000..80A68000` ccdc;
`80F100F8..80F2A0F8` contiguous: ACTL_main 0x4000, ROI_HIGH 0x4000, ROI_LOW 0x4000, ROI_MID 0x4000, MEAS_ASP 0x2000,
BuildRoiList 0x2000, DMAJobHandler 0x2000, UART_RX 0x2000, UART_TX 0x2000; `80F2A0F8..80F2A8F8` MON;
`80F2ADD8..80F2B1D8` ERR. The "segment id" `0x80A56DD0` stored in the TSK objects is the **address of a word that
holds segment number 0** (`80A56DD0: 00000000`); the stacks are static objects, not heap blocks **[VERIFIED]**.

**MEM heap** **[VERIFIED]**: `MEM_free` `8121B1A0` indexes 12-byte segment records through two `.bss` words:

```text
8121b1ac  LDW.D2T2 *+B14[614],B4        ; [0x80A57358] = 0x80A569C0  -> segment table
8121b1b0  SHL.S1   A4,0x3,A3            8121b1b4  ADDAW.D1 A3,A4,A3   ; segid * 12
8121b1b8  LDW.D2T2 *+B14[613],B6        ; [0x80A57354] = 1           -> number of segments
80A569C0: 80E00000 00100000 00000001    ; segment 0: base 0x80E00000, length 0x100000
```

There is exactly one heap: **`0x80E00000..0x80F00000` (1 MB)**. Allocator entry points: `8121A840` = alloc
(A4 = segid, B4 = size, A6 = align), `8121DBC0` = alloc + fill (same args, B6 = fill byte; calls `8121A840` then
`memset` `811FF2C0`), `8121B1A0` = free. Static callers: BIOS object creation `8121D8C0` (← `8121D940`, a 32-byte
semaphore-style create, called from `811DB4D8`, `811DB510`, `811DB590` in the UART driver and from `811FC828`), the
BIOS driver-open code `812197E0..81219D00` (4 application callers: `811C9F64` "/CCDC", `811ED058`, `811EE844`,
`811EE874`), and one application wrapper `811FCA18` (`811fca24 CALLP 0x8121dbc0`) that has **no caller and no data
pointer** (its `free` twin `811FC9B0` likewise) — dead code. Conclusion: the application itself allocates nothing
from the heap; only a few small BIOS objects live at its start **[VERIFIED for direct calls; calls through the
function table `80A57F0C` were not traced]**.

**LOG buffers** **[VERIFIED]**: `80A58000..80A60000` (32 KB), `80A64000..80A66000` (8 KB), `80A68000..80A6A000` (8 KB),
`10808000..10809000` (4 KB, in L2) — all pre-filled with `FFFFFFFF` by the fill table.

### 4.4 Uninitialised data referenced by code (`.far` / `.bss`)

Method (`occupancy.py`): every K and DP target in `refs.tsv`, every aligned pointer found in initialised data, the
fill table and all cinit destinations were merged into one sorted anchor list. Object **start** addresses are exact;
object **sizes** are only bounded by the next anchor and are **[HYPOTHESIS]** unless stated. Sizes use MB = 2^20 bytes.

| Range | Size | What | Evidence |
|---|---:|---|---|
| `80000000-80000E00` | 3.5 KB | reset stub, DEV table, CCDC driver objects, frame-buffer pointer table at `80000C08` | §2; `811c99f0 MVK 0x0c08,A3 / 811c99f8 MVKH 0x80000000,A3` **[VERIFIED]** |
| `80000E00-804D2A00` | 4.82 MB | **7 video frame buffers, 0xB0400 bytes apart (721 920 = 752 × 480 × 2)**: `80000E00, 800B1200, 80161600, 80211A00, 802C1E00, 80372200, 80422600`, stored into the table by the CCDC task | `811c9a00 MVK 0x1600,B2 / 811c9a24 MVKH 0x80160000,B2 … 811c9a60 STW B2,*B5[0]` (same pattern for all 7) **[VERIFIED]** addresses; size = spacing |
| `804D2A00-8081DCC8` | 3.29 MB | `804D2A00/0C` CCDC-task records; **`804D2A18` = large vision-algorithm instance**, passed as first argument to `811B4948`, `811B4FD8`, `811B35A0` | `811f9f0c MVK 0x2a18,B11 / 811f9f10 MVKH 0x804d0000,B11` **[VERIFIED]**; extent **[HYPOTHESIS]** (member offsets as large as `+0x32B02C` are added to an object pointer at `811df744..4e`) |
| `8081DCC8-8091BB68` | 0.99 MB | lane-detection statics: `8081DCC8`, `8081DED0`, `8081E820`, `8081EB8C/90`, `8081EBD8`, `8081ED94`, **lane context `8081F298`** (26 K refs; ~0xE9000 B per brief; further K refs up to `80910C6C`), `8091BAE8` | users `811AExxx–811B1xxx`, `811F9Exx` **[VERIFIED]** refs |
| `8091BB68-809F00C8` | 0.83 MB | further algorithm work areas (`80930000`, `80974C68…80977A70`, `809867F0`, `809A42F0…809A5A68`, three blocks 0x8000 apart `809A5A68/809ADA68/809B5A68`, `809BEDA8…809CF7A8`, `809D77A8…809E42C8`); users `8116Cxxx–811A3xxx`, `811D2xxx–811D5xxx` | refs **[VERIFIED]** |
| `809F00C8-809FB100` | 44 KB | TSR / ROI statics (`809F0110 … 809FB0B8`); users `81110xxx–8112Fxxx`, `811D5xxx`, `811A7xxx` | refs **[VERIFIED]** |
| `809FB100-80A05100` | 40 KB | 16 buffer pools (§4.2) | **[VERIFIED]** |
| `80A05100-80A569C0` | 326 KB | initialised + uninitialised `.far` statics (pool config, three buffers 0x2000 apart `80A26790/80A28790/80A2A790` used by `811E00xx–811E05xx`, country table, parameter banks, monitor tables) | §4.2 |
| `80A569C0-80A57AE8` | 4.4 KB | **`.bss` (DP-relative)**: 2524 DP references, lowest `80A569C0`, highest `80A57AE4`; begins with the MEM segment table | **[VERIFIED]** |
| `80A57AE8-80A57F38` | 1.1 KB | idle stack, `.pinit`, BIOS function table, Sec 17 | **[VERIFIED]** |
| `80A58000-80A6A4A0` | 74 KB | LOG 32 K, system stack 16 K, LOG 8 K, ccdc stack 8 K, LOG 8 K, STS (Sec 20), Sec 19 | §4.3 **[VERIFIED]** |
| **`80A6A4A0-80E00000`** | **3.59 MB** | **no K/DP reference, no data pointer, no cinit / fill-table entry** | §5 **[VERIFIED]** absence of static references |
| `80E00000-80F00000` | 1 MB | BIOS heap, segment 0 (almost empty) | §4.3 **[VERIFIED]** |
| `80F00080-80F080F8` | 32 KB | RTDX buffer `80F00080..80F08088` + RTDX state | §4.2 |
| `80F080F8-80F100F8` | 32 KB | 0x2000-word BIOS pipe buffer (pre-filled `FFFFFFFF`) | fill table **[VERIFIED]** |
| `80F100F8-80F2B744` | 110 KB | task stacks, TSK / SEM / pipe objects, idle and tick function lists | §1, §4.2 |
| **`80F2B744-81000000`** | **850 KB** | **no static reference** | §5 **[VERIFIED]** absence |
| `81000000-81221200` | 2.13 MB | `.const`, `.text`, `.cinit`, BIOS, vectors (Sec 15, 9, 10, 8, 5, 14, 13, 11, 12, 7); never written at run time | section map; WS2 §1 |
| **`81221200-82000000`** | **13.87 MB** | not loaded and not referenced by the application; `81400000..81E02BD6` is used **only by the stage-1 loader, before the application starts** | §5 |

### 4.5 DDR2 occupancy (`0x80000000..0x82000000`, 32 MB)

```text
80000000 +- stub / DEV / CCDC objects                 3.5 KB
80000E00 +- 7 frame buffers (752x480x2 each)          4.82 MB
804D2A00 +- vision-algorithm instance + lane context  ~5.1 MB   .far, uninitialised
809F00C8 +- TSR/ROI statics, pools, tables, .bss      ~0.42 MB
80A58000 +- LOG buffers, system stack, STS            74 KB
80A6A4A0 +- ---- unreferenced ----                    3.59 MB   free RAM candidate
80E00000 +- BIOS heap, segment 0                      1 MB      nearly empty; allocator usable
80F00000 +- RTDX, pipe buffer, task stacks, objects   174 KB
80F2B744 +- ---- unreferenced ----                    850 KB    free RAM candidate
81000000 +- const + code + cinit + vectors            2.13 MB   inside CODE SEG CRC, read-only at run time
81221200 +- ---- unloaded, inside CRC window ----     1.87 MB   new code/const only (must come from the image)
81400000 +- stage-1 loader scratch (dead after boot)  12 MB     loader refuses sections here; free RAM at run time
82000000 +-
```

## 5. Free DDR2 verification

Claim under test: "`0x81221200..0x82000000` (~14 MB) is unused". Result: **confirmed for the running application**, with
one refinement (the stage-1 loader uses `0x81400000..0x81E02BD6` before the application starts) and two additional
unreferenced holes below `0x81000000`.

### 5.1 Checks performed and results

| # | Check | Tool | Result | Tag |
|---|---|---|---|---|
| 1 | High halves of **all 6901 `MVKH`/`MVKLH`** instructions in the image (all code sections incl. L2) | `constscan.py` → `mvkh_all.tsv` | Present `0x8xxx` halves: `8000, 800B, 8016, 801B, 801C, 8021, 802C, 8037, 8042, 804D, 8080, 8081, 8086, 8088, 8090, 8091, 8093, 8097–809F, 80A0–80A6, 80F0, 80F2, 8100–8122` plus arithmetic constants (`8765, 88E3, 893A, 89AB, 8E38, 8FFF`). **None in `0x8123..0x81FF`, none in `0x80A7..0x80EF`, none `0x80F1`/`0x80F3..0x80FF`, none `0x8200`.** Highest `0x8122xxxx` constant = `0x81221000` (ISTP, §3) | **[VERIFIED]** |
| 2 | Constant propagation over the whole listing (MVK/MVKH/MVKL/MVKLH/ZERO/SET/CLR/SHL/SHRU/ADDK/ADD/SUB/ADDA*/OR/AND/XOR/MV), 55 315 register-constant events | `constscan.py` → `consts.tsv` | Values in `81221200..82000000`: 3 events (`811DF74E`, `811DF7AC`, `811DF820`); in `80A6A4A0..80E00000`: 2 (`8115C0D0`, `8115C100`); in `80F2B744..81000000`: 0. All 5 are artefacts of the linear (non-flow-sensitive) scan — see below | **[VERIFIED]** by reading each site |
| 3 | Aligned 32-bit words in all initialised data (Sec 1,2,3,6,11,12,15–20 + every cinit destination) with a value in the three ranges | `ptrscan.py` | `80A514F8..80A519E4` (7 words: `80C06060`, `80C0C0C0`, `80C0E0E0`, `80C0E060`, `80FF8040`) and `80A05BB0..80A05C04` (`81818282`, `81818181`) = byte/colour tables; Sec 15: `810FC5C0 … 810FE20C`, `8110864C`, `81108B50` = entries of the CRC tables (`810FC270..810FE270`, `81108400..81108C00`), `81103734..81103750` = `0x81` fill bytes, `810FE220`, `81108588` = CRC entries. **No pointer.** Unaligned scan: 35 hits, all straddles of the same byte patterns | **[VERIFIED]** |
| 4 | `.cinit` destinations, BIOS fill table, section load addresses | `cinit_ranges.py`, Sec 12 dump | highest cinit byte `0x80F2B743`; no fill-table entry and no section above `0x81221200` or inside the two lower holes | **[VERIFIED]** |
| 5 | BIOS `MEM` heap | §4.3 | one segment, `0x80E00000..0x80F00000`; end is far below `0x81000000` | **[VERIFIED]** |
| 6 | Size / bound constants (`0x82000000`, `0x02000000`, `0x01000000`, `0x00E00000`, …) | `consts.tsv` | `8121B8E0 SET A14,25,25` (= `0x02000000`) with `8121B8EC MVKH 0x80000000,A15`, `0x09FFFFFF`, `0x8FFFFFFF`, `0x42000000`, `0x49FFFFFF` is the BIOS cache routine's "is this address external memory" classification (`CMPGTU` only, no memory access); `811776A8` (`4 << 23`) and `8121AA74` are arithmetic masks; `0x00400000` at `811E966A` is the CODE SEG CRC length (WS2). The 33 K-references to `0x80000000` in application code are sign-bit / `INT_MIN` constants (checked: `811FCC54` MSB mask of a bit-serial CRC with poly `04C11DB7`, `811FD230..811FD2AC` 64-bit compare, `8122002C` STS init). **No loop bound or base in the free ranges.** | **[VERIFIED]** for the cited sites |
| 7 | EDMA3 PaRAM set-up | §7.4 | PaRAM entries are written through the EDMA3 LLD with run-time arguments: source = `job[7]` (frame data) + offset, destination = pointer taken from the ROI object (`811d5b60..6c`). No static source/destination constant exists, hence none in the free ranges | **[VERIFIED]** no constant; run-time values **[HYPOTHESIS]** (stay inside frame buffers / ROI buffers) |
| 8 | CCDC `SDR_ADDR` (`0x01C7042C` = base `0x01C70400` + word 11) | grep `STW …[11]` in `811D1xxx–811D2xxx` | three writers: `811d1c68 STW B0,*+A12[11]` (B0 = 0, init), `811d25d4 STW B0,*+B11[11]` (B0 = `*+A11[2]`, frame descriptor), `811d2b34 [!A0] STW B3,*+A11[11]` (ISR path). All run-time; the frame pool is the 7-entry table of §4.4 | writers **[VERIFIED]**; values **[HYPOTHESIS]** |
| 9 | Peripheral / megamodule pointers in data | `periph_ptrs.py` | only `80A314BC`, `80A320C4` (country-table bytes) and the EDMA3 config `80A520B8..C0` | **[VERIFIED]** |

Artefacts of check 2, each read in the listing **[VERIFIED]**:

```text
811df744  MVK.S1 0xffffb02c,A3 / 811df748 MVKH.S1 0x320000,A3   ; A3 = 0x0032B02C (member offset)
811df74e  ADD.L1 A3,A4,A4          ; A4 = function argument (object pointer); the scanner still held the
                                   ; previous function's A4 = 0x8110FACB (string) -> bogus 0x8143AAF7
8115c0d0  ADDAW.D1 A7,A15,A3       ; A7/A15 are loop variables of the preceding SPLOOP; stale scanner state
```

Not checkable statically (stated limitation): pointers computed at run time from a legal base plus a data-dependent
index (out-of-bounds writes), and pointers received from the host over HPI. Neither is "use" of the range by design.

### 5.2 The stage-1 loader and the top of DDR2

From `work\WS2\stage1.dis` (loader sections: stub `81000000`, L2 header `10800000`, init records `81C08AE8`, code
`81C02DE0..81C08A40`, tables `81C08A40`, const `81E00000..81E02BD6`):

```text
81c088a0  MVK.S2 0xfffffffc,B15 / 81c088a4 MVKH.S2 0x81df0000,B15 / 81c088a8 AND.D2 -8,B15,B15   ; SP = 0x81DFFFF8
81c088ac  MVK.S2 0x001c,B14     / 81c088b0 MVKH.S2 0x10800000,B14                               ; DP = 0x1080001C
```

All `MVKH` high halves in the loader: `0x10800000`, `0x81000000` (CRC base), `0x81400000` (container buffer),
`0x81600000` (inflate output), `0x81C00000` (own code/state, state at `0x81C00008`), `0x81DF0000` (stack),
`0x81E00000` (const), `0x81FF0000` (the `0x81FFFFFF` section-range test) **[VERIFIED]**. So before the application runs:

| Range | Loader use |
|---|---|
| `81400000-81600000` | 2 MB copy of the serial-flash container (WS2 §2.2) |
| `81600000-81C00000` | inflate output: zeroed (`memset 0x600000`), then filled up to `0x81824480` |
| `81C00000-81C08B84` | loader state, code, switch tables, init records |
| `… -81DFFFF8` | loader stack (grows down from `0x81DFFFF8`) |
| `81E00000-81E02BD6` | loader const (zlib tables/strings) |
| `81E02BD6-82000000` | not touched by the loader |

After the loader jumps to the entry point (`81c06668 B.S2 B0`) nothing returns to it: the application installs its own
vector table (`ISTP = 0x81221000`), resets the caches (§7.2) and has **no constant, pointer, cinit record or branch
into `0x81221200..0x82000000`** (checks 1–4). The loader region is therefore neither reused nor overwritten after
boot; it simply keeps stale loader bytes **[VERIFIED statically]**. It is rewritten on every DSP restart, so nothing
stored there survives a restart.

### 5.3 Conclusion — where new code and new variables can go

| Range | Size | In the image (loader accepts section)? | In CODE SEG CRC? | New code / const | New RAM variables |
|---|---:|---|---|---|---|
| `81221200-813FFFFF` | 1.87 MB | yes (`addr+size-1 < 0x81400000`) | **yes** | **yes — preferred.** Load as an extra boot-table section; the reference CRC is taken after loading (WS2 §1.3), so constant bytes are self-consistent | **no** — any run-time write trips error `0x810` |
| `81400000-81FFFFFF` | 12 MB | **no** (loader rejects, WS2 §2.2 check 7) | no | only if copied there at run time | **yes** — uninitialised at start (stale loader data; `81E03000..82000000` is never written by anyone); must be initialised by the patch |
| `80A6A4A0-80DFFFFF` | 3.59 MB | yes | no | possible (not CRC-monitored) | **yes — preferred** (use `0x80A70000..` to keep a margin). Can also carry an initialised data section in the image |
| `80F2B744-80FFFFFF` | 850 KB | yes | no | possible | yes (use `0x80F30000..`) |
| BIOS heap `80E00000-80EFFFFF` | 1 MB | — | no | — | yes, through the allocator: `0x8121A840(segid 0, size, align)` or `0x8121DBC0(segid 0, size, align, fill)`; task context, after BIOS init |
| `81000000-81221200` | — | occupied | yes | patch in place only (bytes are constant after load) | **no** |

Notes:
* All of `0x80000000..0x9FFFFFFF` is cacheable (MAR128..159 = 1, §7.2), so the free ranges behave like the rest of DDR2.
  Code copied or patched at run time would additionally need a cache write-back/invalidate.
* The small gaps `81110207..81110220`, `81217A74..81217A80`, `81220D64..81221000` are also inside the CRC window and
  unloaded; usable for a few constant bytes, never for variables.
* **[HYPOTHESIS]** Physical DDR2 size = 32 MB. It is implied by the loader executing at `0x81C0xxxx`, keeping const at
  `0x81E00000` and by its section bound `0x81FFFFFF`; the DDR2 controller configuration (`SDBCR` at `0x20000008`) was not
  decoded here. The first 30 MB (`..0x81E02BD6`) are **[VERIFIED]** present because the loader runs from them.
* **[HYPOTHESIS]** The two holes below `0x81000000` are unused link-map space. Evidence is the absence of any static
  reference; a memory dump after a few minutes of operation (fill pattern check) would turn this into a measurement.

## 6. L2 code (Sec 4, `0x10804A00..0x10807800`) and L2 data

### 6.1 What it is: a CPU instruction self-test, not image kernels and not ISRs

**[VERIFIED]** The brief's guess ("fast kernels / ISRs?") is wrong. Sec 4 is one dispatcher plus seven hand-written
assembly test routines that exercise CPU instructions with fixed operands and return an error code. Evidence:

* **Only one address in Sec 4 is referenced from outside**: `0x10807540`, through the far-call trampoline
  `0x81201020`, whose only caller is `TSK_MON` (`811E97F0`). `l2_funcs.py` (all CALL/B/K references in `refs.tsv` plus
  every aligned pointer in initialised data and cinit) finds no other external reference; no HWI dispatch record
  (§3), no `IOM_Fxns` entry (§2), no EDMA callback and no `.switch` entry points into L2.
* Every routine saves **all** registers (`B1`, `B14`, `A0..A31`, `B2..B31`) — the signature of a routine that destroys
  everything on purpose, not of a C-callable kernel.
* Bodies are `MVK/MVKH` operand, one operation, `CMPEQ`, conditional branch to a per-check error exit.

```text
81201020  STW.D2T2 B10,*B15--[2]
81201024  MVK.S2 0x7540,B10 / 81201028 MVKH.S2 0x10800000,B10 / 8120102c B.S2 B10 / 81201030 LDW.D2T2 *++B15[2],B10

10807550  MVK.S1 0x7c0c,A0 / MVKH.S1 0x10800000,A0     ; Sec 3 constants
10807558  MVK.S1 0x7c80,A1 / MVKH.S1 0x10800000,A1     ; RAM copy
10807564  MVK.S2 0x0008,B1
10807568  LDW.D1T1 *A0++[1],A2 / STW.D1T1 A2,*A1++[1] / SUB.S2 B1,0x1,B1 / [ B1] B.S1 0x10807568
1080758c  LDW *+A1[0],A4 / *+A1[1],B4 / [2],A6 / [3],B6 / [4],A8 / [5],B8 / [6],A10 / [7],B10
          ; A4=0xFFFF B4=0x5454 A6=0x5151 B6=0x3333 A8=0xAAAA B8=0x2222 A10=0xFFFFFFFF B10=3
108075ac  MVC.S2 CSR,B12
108075b0  MVK.S1 0x75c4,A0 / MVKH.S1 0x80a50000,A0 / LDW.D1T1 *+A0[0],A0      ; selector [0x80A575C4]
108075c0  CMPEQ.L2X 0,A0,B0 / [!B0] BNOP.S1 0x108075d4,5
108075c8  MVK.S2 0x7664,B3 / MVKH.S2 0x10800000,B3 / BNOP.S1 0x10807100,5     ; 0 -> 10807100, return to 10807664
108075e4  B.S1 0x10804a00   ; 1        108075fc  B.S1 0x10805a80   ; 2        10807614  B.S1 0x10806de0   ; 3
1080762c  B.S1 0x10806a20   ; 4        10807644  B.S1 0x108076a0   ; 5        1080765c  B.S1 0x108073c0   ; 6
10807664  MVC.S2 B12,CSR  … 1080767a MV.L1X B0,A4 / 10807680 B.S2 B3          ; result = B0 (0 = pass)

10804a74  SHL.S2X A4,0x4,B9 / SHL.S2 B9,0x8,B9 / SHL.S2 B9,0x4,B9 / NOT.L2 B9,B11 / SUB.S2X B11,A4,B1
10804a88  [ B1] B.S2 0x10805558            ; 10805558: MVK.S2 33,B0  (error code)
10806b48  SADDUS2.S2 B18,B16,B20 / CMPEQ.L2 B19,B20,B0 / [!B0] B.S1 0x10806d34
```

Caller (`TSK_MON`, entry `811E970C`) **[VERIFIED]**:

```text
811e9710  MVK.L2 0,B0 / 811e9712 MVK.L2 8,B0 / 811e9714 STW.D2T2 B0,*+B14[769]   ; selector [80A575C4] = 8 (no test on 1st pass)
811e97cc  CALLP.S2 0x8121dec0,B3            ; pend on semaphore 0x80A563E4 (monitor period)
811e97d8  LDW.D2T2 *+B14[771],B5 / MVK.L2 10,B4 / 811e97e4 CALLP.S2 0x811ffd40,B3   ; cycle counter mod 10
811e97ec  [ A0] BNOP.S1 0x811e98a4,5       ; only every 10th cycle
811e97f0  CALLP.S2 0x81201020,B3           ; run one self-test
811e97f4  MV.L1 A4,A0
811e97f8  [!A0] LDW.D2T2 *+B14[769],B0 / 811e980c [!A0] ADD.L2 1,B0,B0 / 811e9810 [!A0] STW.D2T2 B0,*+B14[769]
811e9820  [!A0] CMPLTU.L2 0x6,B0,B1 / 811e9824 [ B1] STW.D2T2 B3,*+B14[769]       ; selector > 6 -> 0
811e9828  CALLP.S2 0x81200480,B3  (A4 = A15 = 0x80F)                              ; failure path only
```

So one routine runs per 10 monitor cycles, in rotation 0→6; a non-zero result is passed to `0x81200480` with id
`0x80F` (the id next to the CODE SEG checksum id `0x810` of WS2 §1.4; `0x81200480` semantics **[HYPOTHESIS]**: error
manager). The same loop then reads the system-module registers `0x01C40000` / `0x01C40004` and compares them with
constants (`811e9834 LDW *A4[0],A0 / 811e9838 CMPEQ.L1 A0,A12,A0`, A12 = `0x40500000`; `811e984c EXTU … / 811e9850
CMPEQ.L1 A0,A13,A0`), and the task's init sets the enable flag of the CODE SEG checksum (`811e9784`, WS2 §1.2) —
`TSK_MON` is the DSP's safety monitor (purpose of the register compare **[HYPOTHESIS]**: pin-mux integrity).

### 6.2 Function list

| Start | End | Size | Selector | External references | Class | Content (mnemonic profile, error codes) |
|---|---|---:|---:|---|---|---|
| `10804A00` | `10805A80` | 4224 | 1 | none (`108075E4 B`) | CPU self-test | logic/shift/compare/arith: `SHL, SHR, SHRU, NOT, OR, AND, XOR, ABS, ADD2, CMPGT/LT`, 64-bit and unaligned load/store `LDDW/STDW/LDNW/STNW/LDNDW/STNDW` on scratch `10807C40`, branch forms `BDEC`, `BPOS`, `ADDKPC`+`B B17` (`10805480..10805988`), `CALLP` to its own stub `108054D8`. 888 instructions, 86 exits: codes 33–38, `F001–F07A`, `A004–A032` |
| `108054D8` | (`108054E0`) | 8 | — | `108054D2 CALLP` | part of the above | `[!B0] BNOP.S2X A3,5` — return stub for the CALLP check |
| `10805A80` | `10806A20` | 4000 | 2 | none (`108075FC B`) | CPU self-test | multiplier unit: `MPY, MPYHL, DOTPRSU2, DOTPNRSU2`, Galois (`MVC B16,GPLYB`) …; 814 instructions, 76 exits: codes 49–53, `F019…`, up to `A03D` |
| `10806A20` | `10806DE0` | 960 | 4 | none (`1080762C B`) | CPU self-test | saturating arithmetic and `CSR` SAT bit: `SADDUS2, SADDSUB, SSHL`, `MVC CSR`; reads `[10807CA8]`; 20 exits from code 81, up to `A038` |
| `10806DE0` | `10807100` | 800 | 3 | none (`10807614 B`) | CPU self-test | `NORM, CLR, SHL, SUB, XOR`; 6 exits, codes 65–69 |
| `10807100` | `108073C0` | 704 | 0 | none (`108075D0 BNOP`) | CPU self-test | load/store addressing on the operand copy `10807C80`: `LDW/LDH/LDHU/LDB/LDBU/STW/STH/STB` (`10807174..`); 13 exits from code 17, up to `A03C` |
| `108073C0` | `10807540` | 384 | 6 | none (`1080765C B`) | CPU self-test | 40-bit `ADDU/SUBU`; 4 exits, codes 129–131 |
| `10807540` | `108076A0` | 352 | — | **`81201028` K (trampoline `81201020` ← `811E97F0`)** | dispatcher | copies 8 words `10807C0C → 10807C80`, loads operands, saves/restores `CSR`, dispatches on `[80A575C4]`, returns `B0` in `A4` |
| `108076A0` | `10807800` | 352 | 5 | none (`10807644 B`) | CPU self-test | conditional-execution / branch-on-register checks; exits 97, 98 |

No function in Sec 4 is an ISR, an EDMA callback, an image kernel, a `memcpy`, a cache operation or BIOS code
**[VERIFIED by the reference scan above; the per-routine "what is tested" column is a summary of the mnemonic
histogram, not an instruction-by-instruction proof]**. Absolute references *from* Sec 4: `10807C0C`, `10807C40`,
`10807C80`, `10807CA8` (L2 data), `80A575C4` (selector), and the constants `80008000`, `80807F7F`, `8000FFFF`
(test operands at `10806210..10806C38`, not addresses).

[HYPOTHESIS] Why L2: the test must not depend on external memory (it runs with every register clobbered and checks
the core itself), and it is the only code that has to stay valid if DDR2 content is corrupted; placing it in internal
RAM also keeps it out of the CODE SEG CRC window, which it complements.

### 6.3 L2 data and the L2 SRAM / cache split

`L2CFG = 2` (§7.2) → **64 KB of L2 is cache, 64 KB stays SRAM**. All L2 addresses used by the firmware are below
`0x10809000`, i.e. in the lower half **[VERIFIED: every `0x1080xxxx` constant in `consts.tsv` is listed below]**;
that the cache occupies the upper half `0x10810000..0x1081FFFF` is standard C64x+ behaviour (SPRU871K) **[HYPOTHESIS, not
observable in code]**.

| L2 range | Size | Content | Evidence |
|---|---:|---|---|
| `10800000-10800080` | 128 | Sec 1, HPI boot/status header: `+0` mode word, `+4` progress (`0x12345670` when up), `+8` error code, `+0C/+10` ring pointers, `+14` host option, `+18` CODE SEG CRC reference, `+1C` crash text | WS2 §1.3/§3.2; DSP accessors `811FCA68 (…08)`, `811FCAC4 (…14)`, `811FCACC (…18)`, `811FCAA4 (…1C)`, `811FCB18/24 (…0C/10)` **[VERIFIED]** |
| `10800080-108000FC` | 124 | Sec 2, `BootNfo`; only its address is taken (`811FCAB4`) | **[VERIFIED]** |
| `10800200-10804A00` | 18 KB | six 0xC00-byte buffers of the `MEAS_ASP` task: `memset(0x10800200, 0, 9<<11)` at `811ecf34..4c`, per-buffer pointers `0x10800200 + i*0xC00` stored at `80A55C84 + 16*i` (`811ecf60..8c`) | **[VERIFIED]** |
| `10804A00-10807800` | 11.5 KB | Sec 4 code (§6.2) | |
| `10807800-10807C0C` | 1036 | HPI message-transport control block: `memset(0x10807800, 0, 0x40C)` at `811fb82c..30`, sub-areas `10807800/10807A00` (+0x400 per iteration), flag word `10807C04` (5 users `811F4B88..811F4E30`, see WS3) | clear **[VERIFIED]**; role **[HYPOTHESIS]** |
| `10807C0C-10807C2C` | 32 | Sec 3, self-test operand constants | §6.1 **[VERIFIED]** |
| `10807C40`, `10807C80-10807CA0`, `10807CA8` | — | self-test scratch (64-bit store/load target, operand copy, saturation test word) | K refs from `108052xx`, `10807560/88`, `10806B5C` **[VERIFIED]** |
| `10807CAC-10807D0C` | 96 | Sec 6, four `LOG` objects (§4.2); `10807CC4` used by 18 `LOG_printf` call sites | **[VERIFIED]** |
| `10808000-10809000` | 4 KB | LOG buffer of the object at `10807CF4` (users `811C9984`, `811CA108`, `811D63E4`) | fill table **[VERIFIED]** |
| `10809000-10810000` | 28 KB | no reference — free L2 SRAM | **[VERIFIED]** absence of static refs |
| `10810000-10820000` | 64 KB | L2 cache | `L2CFG = 2` **[VERIFIED]**; placement **[HYPOTHESIS]** |

Unused L2 holes that a patch could use for small, fast, HPI-visible variables: `108000FC..10800200` (260 B),
`10807D0C..10808000` (756 B), `10809000..10810000` (28 KB). L2 is outside the CODE SEG CRC.

## 7. Boot and cache

### 7.1 Boot chain (all **[VERIFIED]** unless tagged)

```text
stage-1 loader (WS2 §2)  81c06668 B.S2 B0        ; B0 = boot-table entry word = 0x80000000
Sec 0     80000000  B.S2 0x80000020
          80000020  STW B10,*B15--[2] / MVK.S2 0x0560,B10 / MVKH.S2 0x81220000,B10 / B.S2 B10   -> c_int00
c_int00   81220560  MVK.L2 0,B0 / MVC.S2 B0,IER                       ; interrupts off
          81220568  B15 = (0x80A60000 + 0x3FFC) & ~7 = 0x80A63FF8     ; system stack (§4.3)
          81220580  B14 = 0x80A569C0                                  ; DP
          81220588  MVK.L2 0,B3 / MVC.S2 B3,AMR / MVC.S2 B3,CSR
          81220594  A3 = 0x8121C374 ; B.S2X A3 (return 812205A8)      ; caches OFF (§7.2)
          812205a8  A4 = 0x81201040 (.cinit), B4 = B14 ; B0 = 0x8121BF20 ; BNOP.S2 B0 (return 812205C8)   ; auto_init
          812205c8  A0 = 0x800000FC ; A6 = [A0+8], B4 = [A0+4], A4 = [A0] ; B0 = 0x81200F80 ; BNOP.S2 B0   ; main(argc, argv, envp)
          812205f4  CALLP.S2 0x812200e8,B3                            ; BIOS_start
          812205f8  CALLP.S2 0x8121e380,B3                            ; idle loop (TSK_idle body, never returns)
```

`auto_init` `8121BF20`: walks `.cinit` (`8121bf34 LDW *+B10[0],B0` size, `8121bf74 LDW *B10++[1],B5` address,
copy via `8121bf70 [!B0] B.S1 0x811ffde0` = `memcpy`, next record at 8-byte alignment `8121bf92/94`), then branches to
**`BIOS_init` `8121FE20`** (`8121bfe8 MVK 0xfffffe20,B4 / MVKH 0x81210000,B4 / 8121bff0 B.S2 B4`, return `8121BFF8`), then
calls the `.pinit` constructors (`8121bff8 A3 = 0x80A57EE8`, loop `8121c024 B.S2 B0 … 8121c02c LDW *++B10[1],B0`).

`BIOS_init` `8121FE20`, in order:

| Address | Action |
|---|---|
| `8121FE24..2C` | call `8121E340` (returns `A4 = 0x5201`); `8121FE3C..4C` hang (`B 0x8121fe4c`) if the value is not `0x5201` (BIOS version check) |
| `8121FE64..6C` | call **`81200300`** — the BIOS "user init" hook: calls `81200F60`, `811FDAE0`, `811CAD8C`, `81200B80`, `811ED94C`, `811ED5A4`, then writes `0x20` to `0x20000020` (DDR2 controller `PBBPR`) (`81200328 MVK 32,A4 / SET A4,29,29,A4 / STW B0,*A4[0]`). Board/PLL/pinmux bring-up lives behind these calls (WS3) **[HYPOTHESIS for the callee roles]** |
| `8121FE7C..B0` | `ISTP = 0x81221000`, `INTMUX1..3` (§3) |
| `8121FEB8..CC` | `ICR = 0xFFFFFFFF`, `IER |= 2` (NMI) |
| `8121FED0..FF3C` | cache configuration, call `8121C484` (§7.2) |
| `8121FF48..60` | `[80A57F30] = [80A57F2C]` (Sec 17) |
| `8121FF64..88` | fill table of Sec 12: stacks, pipe and LOG buffers (§4.1) |
| `8121FF8C..94` | `[80A57F34] = 1` |
| `8121FF98..A4` | call `812206E0` = `MEM_init` (builds the free list of segment 0 from `[80A57358]`, `[80A57354]`) |
| `8121FFB4..BC` | call `81220340` |
| `8121FFCC` | `MVC.S2X A0,TSCL` — starts the time-stamp counter |
| `8121FFD0..81220008` | two indirect calls through `[80A572AC] = 0x8121E180` |
| `81220010..44` | clears a record at `[80A577A4]` (`0, 0, 0, 0x80000000`), calls `812188E0` |
| `81220048..7C` | `EVTMASK0..3` (`0x01800080..8C`) = `0xFFFFFFFF` (all system events masked) |
| `81220080..D4` | module init calls `81220460`, `81220220`, `81220780`, `8121BA60`, … then return to `auto_init` |

`main` `81200F80` only runs five initialisers and returns: `CALLP 81200C40`, `811FD640`, `811FE160`, `811FCAE4`,
`811FC898`. `BIOS_start` `812200E8` first calls the PSC helper `81220620` with `A4 = 0` (module-state registers
`0x01C41A6C`/`0x01C4186C`, `PTCMD 0x01C41120`: enables the Timer0 power domain module), then programs Timer0
(`0x01C21400`: `81220138 STH B2,*+A0[16]`, `81220150 STW A1,*+A0[6]` period from `[80A572E8]`, …), clears and enables
`IER` bit 14 (`81220144 MVK 0x4000,B2 / MVC B2,ICR`, `8122018c..94`) — the system tick of vector 14 (§3) — and then
calls `8121B108`, `8121CB80`, `81218FE0`, `8121CCE8`, … (scheduler start, roles **[HYPOTHESIS]**). Tasks then start in
priority order from the static TSK objects of §1; the application start-up proper is `TSK_ACTL_main` (`811FA628` →
`81200C80`, `811EFFD8`, `811F8FA0` = EDMA3 bring-up, §7.4).

### 7.2 Cache configuration **[VERIFIED]**

Three BIOS routines write the megamodule cache registers; they are the only code that builds `0x0184xxxx` addresses
for configuration (`consts.tsv`):

```text
8121c374  MVK.L1 0,A3 / MVKH.S1 0x1840000,A3 / MVK.S2 64,B4 / MVK.L2 0,B6 / ADD.S2X B4,A3,B4
8121c388  STW.D1T2 B6,*+A3[0]      ; L2CFG  (0x01840000) = 0
8121c38c  SUBAW.D2 B4,0x8,B5       ; B5 = 0x01840020
8121c394  STW.D2T2 B6,*B4[0]       ; L1DCFG (0x01840040) = 0
8121c396  STW.D2T2 B6,*B5[0]       ; L1PCFG (0x01840020) = 0        <- called first thing from c_int00

8121c2e0  (set sizes, A4 -> {l1p, l1d, l2})
8121c2e8  LDW.D1T1 *A4[2],A5 / MVKH.S1 0x1840000,A3 / 8121c2f4 STW.D1T1 A5,*+A3[0]     ; L2CFG  = size[2]
8121c2f8  LDW.D1T1 *+A4[1],A5 / 8121c30a STW.D2T1 A5,*B5[0]   (B5 = A3+64)             ; L1DCFG = size[1]
8121c30c  LDW.D1T1 *A4[0],A3  / 8121c310 STW.D2T1 A3,*B4[0]   (B4 = B5-32)             ; L1PCFG = size[0]

8121c324  (set MAR, A4 = base address, B4 = byte count, A6 = value)
8121c328  MVK.S2 0xffff8000,B6 / 8121c334 MVKH.S2 0x1840000,B6          ; 0x01848000
8121c330  SHRU.S1 A3,0x18,A6 / 8121c338 SHRU.S2X A3,0x16,B4 / AND.L2 -4,B4,B4   ; index = addr >> 24
8121c368  STW.D1T1 A4,*A3++[1]                                          ; MAR[n] = value
```

The caller is `BIOS_init`, which passes constants only:

```text
8121fed8  MVK.S1 0x0007,A4 / 8121fee8 STW.D2T1 A4,*B15--[1]     ; stack argument = 7
8121fedc  MVK.S2 0x0003,B12
8121feea  MVK.S1 2,A4
8121feec  MVK.S2 0x0000,B4 / 8121fef8 MVK.S1 0,A6 / 8121fefa MVK.S2 0,B6 / 8121ff08 MVK.S1 0x0000,A8
8121ff0c  MVK.S2 0xffffffff,B8 / 8121ff18 MVKH.S2 0xffff0000,B8          ; B8 = 0xFFFFFFFF
8121ff1c  MVK.S1 0x0000,A10 / 8121ff20 MVK.S2 0x0000,B10 / 8121ff2c MVK.S1 0x0000,A12
8121ff10  B.S2 B0                                                        ; B0 = 0x8121C484

8121c4ac  LDW.D1T1 *+A15[1],A3      ; 7
8121c4b0  MV.L2X A4,B5              ; 2
8121c4b4  STW.D2T2 B12,*+B15[1]     ; size[0] = 3
8121c4ba  STW.D2T2 B5,*B15[3]       ; size[2] = 2
8121c4c6  STW.D2T1 A3,*B15[2]       ; size[1] = 7
8121c4c8  CALLP.S2 0x8121c2e0,B3  || ADD.L1X 4,B15,A4
8121c4d6  MVK.S2 16,B4  / CALLP 0x8121c420 (A4 = A11 = B4in = 0)        ; MAR16..31
8121c4e0  MVK.S2 32,B4  / CALLP (A13 = A6in = 0)      8121c4e6  64  (A14 = B6in = 0)     8121c4ec  96 (B11 = A8in = 0)
8121c4f2  MVK.S2 128,B4 / CALLP (A4 = B13 = B8in = 0xFFFFFFFF)          ; MAR128..159 = 1
8121c4f8  160 (A10 = 0)      8121c502  192 (B10 = 0)      8121c508  224 (A12 = 0)
```

`8121C420` turns one 32-bit mask into 32 MAR writes (`8121c42c SHL.S1X B4,0x18,A13` base address = index << 24,
`8121c440 SET A11,24,24,A11` step 16 MB, `8121c458 AND.S1 1,A10,A6` value = next mask bit, `8121c464 SHRU A10,0x1,A10`).

| Register | Value | Meaning (SPRU871K tables 2-2, 3-2, 4-3) |
|---|---:|---|
| `L1PCFG` `0x01840020` | 3 | 16 KB L1P cache |
| `L1DCFG` `0x01840040` | 7 | maximum L1D cache (32 KB) |
| `L2CFG` `0x01840000` | 2 | 64 KB L2 cache, 64 KB L2 SRAM (§6.3) |
| `MAR128..MAR159` `0x01848200..0x0184827C` | 1 | **`0x80000000..0x9FFFFFFF` cacheable** |
| all other MARs written (16..127, 160..255) | 0 | not cacheable (EMIFA `0x02000000..`, `0x42000000..` etc.) |

Consequences: the whole DDR2 (`0x80000000..0x82000000`, MAR128 and MAR129) is cacheable, including the free ranges of
§5 — there is no uncached DDR2 window. `8121C2E0` has a single caller (`8121C4C8`) and `8121C324` is reached only
through `8121C420`, so the configuration is never changed after `BIOS_init`. The stage-1 loader had its own setting
(`81c05f2e MVK 3,B0 … STW B0,*B4[0]` to `0x01840020`, MAR loop at `81c05f94..a0`); `c_int00` discards it by zeroing all
three CFG registers before `auto_init` runs, so `.cinit` processing executes with caches off.

Run-time cache maintenance exists as BIOS block operations: `8121BA10` (builds `0x01844010` = `L2WIBAR`, write-back +
invalidate), `8121BA2C` (`0x01844000` = `L2WBAR`, write-back), `8121BA34` (`0x01844018` = `L2IBAR`, invalidate), and
whole-cache operations at `8121DA94..DAC4` (`0x01845004`, `0x01845000`, `0x01845028`, `0x01844004`)
**[VERIFIED constants; register names from SPRU871K]**. The ROI DMA job uses the block operations around each
transfer (§7.4).

### 7.3 Internal DMA

`8121AB38..8121ABBC` builds `0x01820100` and `0x01820108` (IDMA channel 1 status / source registers) and
`0x01844030`, `0x01844020` **[VERIFIED constants; function not analysed]**. It belongs to the BIOS kernel section,
not to the ROI code.

### 7.4 EDMA3

**Configuration data** **[VERIFIED]** — `.cinit` record at `80A52098` is a TI EDMA3 LLD global-configuration structure:

```text
80A52098: 00000040 00000008 00000040 00000080   ; 64 DMA channels, 8 QDMA channels, 64 TCCs, 128 PaRAM sets
80A520A8: 00000003 00000003 00000004 00000000   ; 3 event queues, 3 TCs, 4 regions
80A520B8: 01C00000 01C10000 01C10400 01C10800   ; EDMA3CC base, TC0, TC1, TC2
80A520D8: 00000000 00000024 00000025 00000026   ; completion event 36, CC error 37, TC errors 38,
80A520E8: 00000027 00000028 …                   ;   39, 40
80A52128: 00000010 00000010 … 80A52144: 00000010 00000020 00000040   ; queue watermarks / default burst sizes
80A52168: 00000001 00000002 00000003 …          ; channel -> PaRAM / TCC maps
```

The structure size is `0x2D4` (`81192634 MVK 0x02d4,A4 … 81192640 MPYLI A4,A3,A5:A4`, `81192644 MVK 0x2098,B4 /
8119264c MVKH 0x80a50000,B4`, copy at `81192650`), i.e. it is indexed per controller instance by the driver-create
routine `81192588`.

**Bring-up** **[VERIFIED call chain]**: `TSK_ACTL_main` `811FA628` → `811F8FA0` → `811F9024`:

```text
811f9058  CALLP.S2 0x81192588,B3     ; driver create (instance 0, reads the table above)
811f9084  CALLP.S2 0x811fc810,B3     ; semaphore for the driver (-> 8121D940, heap)
811f9098  CALLP.S2 0x811915e0,B3     ; driver open
811f90a8  STW.D2T1 A4,*+B14[1082]    ; handle -> [0x80A57AA8]
811f90b4  CALLP.S2 0x811f90c8,B3     ; interrupt hookup:
811f90ec  MVK.S2 0x43e4,B4 / MVKH.S2 0x811a0000,B4 / 811f90f6 MVK.S1 36,A4 / 811f9100 CALLP 0x8121dce0 / 811f9108 CALLP 0x8121e140
811f9110  MVK.S2 0x48d0,B4 / MVKH.S2 0x811a0000,B4 / 811f911a MVK.S1 37,A4 / 811f9128 CALLP 0x8121dce0 / 811f912c CALLP 0x8121e140
811f9134  MVK.S2 0x41b0,B4 / MVKH.S2 0x811a0000,B4 …                        ; third handler (TC error)
```

So system events 36 (EDMA3 completion, region 1), 37 (CC error) and 38.. (TC error) are plugged into the combined-event
dispatcher of §3 (group 1, events 32..63) with handlers `811A43E4`, `811A48D0`, `811A41B0`; `8121DCE0` = plug,
`8121E140` = enable (it builds `0x01800080`, the event-mask register) **[names HYPOTHESIS, register use VERIFIED]**.
These three are the "EDMA callbacks" of the system — they are in DDR2 `.text`, not in L2.

**Channel allocation** **[VERIFIED]** — `811F8D4C` (called from `811D56B8`) requests two channels with `81190AB8`:

```text
811f8d54  CALLP.S2 0x811f9010,B3                   ; A4 = driver handle [0x80A57AA8]
811f8d60  B10 = 0x809E42C8, B11 = 0xBE4C ; 811f8d78 ADD.L2 B11,B10,B4   ; B4 = 0x809F0114
811f8d84  STW.D2T1 A4,*B4[0]                       ; [809F0114] = handle
811f8d74  MVK.S1 0x03ea,A11 ; 811f8d90 STW.D2T1 A11,*+B4[1]             ; [809F0118] = 1002  (channel: "any DMA channel")
811f8d8c  ADD.L2X 2,A11,B12 ; 811f8da4 STW.D2T2 B12,*+B4[2]             ; [809F011C] = 1004  (TCC: "any")
811f8d7c  MVK.S1 0xffff8d20,A8 / 811f8d94 MVKH.S1 0x811f0000,A8         ; completion callback 0x811F8D20
811f8da0  CALLP.S2 0x81190ab8,B3                   ; (handle, &channel, &tcc, queue 1, callback, 0)
811f8db4  MVK.S1 0xffff8d02,A8 … 811f8de8 CALLP.S2 0x81190ab8,B3        ; second channel, callback 0x811F8D02, block 809F0120..
```

`1002`/`1004` match the EDMA3 LLD "any channel"/"any TCC" request codes **[HYPOTHESIS for the names]**, so the real
channel and TCC numbers are chosen by the driver at run time from its resource tables. The callback `811F8D20`
posts the semaphore `0x80F2B344` (`811f8d28` K ref) on which the job routine below waits.

**Use** **[VERIFIED]**: the only transfer set-up found is the ROI copy job `811F8E10`, called from
`TSK_ROI_DMAJobHandler` (`811D5B68`):

```text
811f8e24  MVK.S1 0x010c,A4 / MVKH.S1 0x809f0000,A4 ; 811f8e54 LDW *+A4[2],A13 (handle) ; 811f8e60 LDW *+A4[3],B10 (channel)
811f8e50  LDW.D2T1 *+B12[7],A10                    ; source image base = job[7]
811f8e68  CALLP.S2 0x8121ba10,B3                   ; cache write-back+invalidate of the source block
811f8e84  CALLP.S2 0x8118f580,B3                   ; set source      (A6 = job[7] + 2*offset)
811f8eb8  CALLP.S2 0x8118ffc0,B3                   ; set destination (A6 = A11 = 2nd argument of the job routine)
811f8ed0  CALLP.S2 0x8118f740,B3  / 811f8ee8 CALLP.S2 0x81190188,B3     ; source / destination index
811f8f0c  CALLP.S2 0x8118f460,B3                   ; counts (A6 = 2*width, B6 = B8 = lines)
811f8f24  CALLP.S2 0x8118fc4c,B3  (x3: option fields 7, 3, 2)
811f8f54  CALLP.S2 0x8121ba34,B3                   ; cache invalidate of the destination block
811f8f58  CALLP.S2 0x811922a0,B3                   ; start transfer (A6 = 0: manual trigger)
811f8f78  CALLP.S2 0x8121dec0,B3                   ; pend on semaphore 0x80F2B344 until the completion ISR posts
```

The destination pointer comes from the ROI object (`811d5b60 ADD.L2 B0,B1,B4 / 811d5b64 ADDK.S2 340,B4 /
811d5b6c LDW.D2T2 *B4[0],B4`), the source from the job record; both are run-time values. The LLD function names in
the comments are inferred from argument shapes **[HYPOTHESIS]**; the addresses, argument registers and order are
**[VERIFIED]**. No code writes PaRAM entries (`0x01C04000 + 0x20*n`) directly: the only EDMA register constant in the
whole image is `0x01C01010` (`811EE7EC`, event-set register, UART RX task), everything else goes through the base
pointers of the configuration structure.

**Not resolved:** the concrete DMA channel and TCC numbers (assigned by the driver at run time), the purpose of the
second channel (`809F0120..`, callback `811F8D02`), the semantics of the two indirect calls through `[80A572AC]`, and the individual roles of the module-init calls at
`81220080..D4`.

## 8. Summary of WS1 (15 lines)

1. **Tasks** (§1): 13 static DSP/BIOS `TSK` objects at `80F2A8F8..80F2ADD8`; application start-up is `TSK_ACTL_main` (`811FA628`); `TSK_MON` (`811E970C`) is the safety monitor. [VERIFIED]
2. **Devices** (§2): 4 DEV objects `/MCASP /UART0 /CCDC /VPBE` at `80000040..800000D0`, `IOM_Fxns` at `80A567A0`, `80A48720`, `80A5674C`, `80A56774`. [VERIFIED]
3. **Interrupts** (§3): `ISTP = 81221000`; vectors 4/5/6/8 = combined-event dispatcher `8121C780`, 11/12 = RTDX, 14 = Timer0 tick; the rest are self-loops. [VERIFIED]
4. **Sections** (§4.1): Sec 12 is a BIOS fill table (stacks `BEBEBEBE`, system stack `00C0FFEE`, LOG/pipe buffers `FFFFFFFF`), Sec 11 `.switch`, Sec 16 `.pinit`, Sec 18 `.args`, Sec 20 = 42 STS objects, Sec 5 = RTS math helpers, Sec 14 = RTDX. [VERIFIED roles; some names HYPOTHESIS]
5. **`.cinit`** (§4.2): 1167 records → 44 ranges, all in `10807CAC..80F2B744`, none in `81000000+`; holds BIOS objects, 16 buffer pools (`809FB100..80A05100`), float parameter banks (`80A4DCC0`, `80A4E388`), monitor tables (`80A54138`), country table (`80A308F8`), EDMA3 config (`80A52098`). [VERIFIED]
6. **Stacks/heap** (§4.3): system stack `80A60000..80A64000`; task stacks static; one BIOS heap `80E00000..80F00000` (1 MB) used only by a few BIOS objects — the application's own alloc wrapper `811FCA18` is dead code. [VERIFIED]
7. **Big RAM users** (§4.4): 7 frame buffers of 752×480×2 bytes at `80000E00..804D2A00`; vision-algorithm instance at `804D2A18` (≤ 3.3 MB); lane context `8081F298`; `.bss` `80A569C0..80A57AE8` (DP). [VERIFIED starts, sizes HYPOTHESIS]
8. **Free DDR2** (§5): no MVKH half (6901 checked), no propagated constant (55 315), no data pointer, no cinit/fill entry points into `81221200..82000000`, `80A6A4A0..80E00000` (3.59 MB) or `80F2B744..81000000` (850 KB). [VERIFIED statically]
9. **Stage-1 loader** (§5.2): uses `81400000..81E02BD6` (container, inflate buffer, own code, stack top `81DFFFF8`, const) only before the jump to the application; never reused afterwards, rewritten on each DSP restart. [VERIFIED]
10. **Where to patch** (§5.3): new code/const → `81221200..813FFFFF` (loadable, inside the CODE SEG CRC, constant → fine); new variables → `80A70000..80DFFFFF`, `80F30000..80FFFFFF`, `81400000..81FFFFFF` (run time only) or the BIOS heap via `8121A840`/`8121DBC0`; never variables in `81000000..813FFFFF`.
11. **L2 code** (§6): Sec 4 is **a CPU instruction self-test** — dispatcher `10807540` (only external entry, via trampoline `81201020` from `TSK_MON`) + 7 routines selected by `[80A575C4]`; no ISR, EDMA callback, kernel or memcpy lives in L2. [VERIFIED]
12. **L2 data** (§6.3): HPI header `10800000`, BootNfo, six MEAS_ASP buffers `10800200..10804A00`, HPI transport block `10807800`, 4 LOG objects `10807CAC`, LOG buffer `10808000..10809000`; `10809000..10810000` unused; upper 64 KB is cache. [VERIFIED / placement HYPOTHESIS]
13. **Boot** (§7.1): stub `80000000` → `c_int00` `81220560` (SP `80A63FF8`, DP `80A569C0`, caches off) → `auto_init` `8121BF20` (cinit → `BIOS_init` `8121FE20` → pinit) → `main` `81200F80` → `BIOS_start` `812200E8` → idle `8121E380`. [VERIFIED]
14. **Cache** (§7.2): `L1PCFG = 3` (16 K), `L1DCFG = 7` (32 K), `L2CFG = 2` (64 K); MAR128..159 = 1 → all of `80000000..9FFFFFFF` cacheable, everything else not; set once in `BIOS_init`. [VERIFIED]
15. **EDMA3** (§7.4): TI EDMA3 LLD, config at `80A52098` (CC `01C00000`, events 36/37/38+ → handlers `811A43E4`, `811A48D0`, `811A41B0`); only user found is the ROI copy job `811F8E10` with run-time source/destination; open items: real channel/TCC numbers, DDR2 size from `SDBCR`, a RAM dump to confirm the free holes.
