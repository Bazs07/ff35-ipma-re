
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
object **sizes** are only bounded by the next anchor and are **[HYPOTHESIS]** unless stated.

| Range | Size | What | Evidence |
|---|---:|---|---|
| `80000000-80000E00` | 3.5 KB | reset stub, DEV table, CCDC driver objects, frame-buffer pointer table at `80000C08` | §2; `811c99f0 MVK 0x0c08,A3 / 811c99f8 MVKH 0x80000000,A3` **[VERIFIED]** |
| `80000E00-804D2A00` | 4.82 MB | **7 video frame buffers, 0xB0400 bytes apart (721 920 = 752 × 480 × 2)**: `80000E00, 800B1200, 80161600, 80211A00, 802C1E00, 80372200, 80422600`, stored into the table by the CCDC task | `811c9a00 MVK 0x1600,B2 / 811c9a24 MVKH 0x80160000,B2 … 811c9a60 STW B2,*B5[0]` (same pattern for all 7) **[VERIFIED]** addresses; size = spacing |
| `804D2A00-8081DCC8` | 3.29 MB | `804D2A00/0C` CCDC-task records; **`804D2A18` = large vision-algorithm instance**, passed as first argument to `811B4948`, `811B4FD8`, `811B35A0` | `811f9f0c MVK 0x2a18,B11 / 811f9f10 MVKH 0x804d0000,B11` **[VERIFIED]**; extent **[HYPOTHESIS]** (member offsets as large as `+0x32B02C` are added to an object pointer at `811df744..4e`) |
| `8081DCC8-8091BB68` | 1.02 MB | lane-detection statics: `8081DCC8`, `8081DED0`, `8081E820`, `8081EB8C/90`, `8081EBD8`, `8081ED94`, **lane context `8081F298`** (26 K refs; ~0xE9000 B per brief; further K refs up to `80910C6C`), `8091BAE8` | users `811AExxx–811B1xxx`, `811F9Exx` **[VERIFIED]** refs |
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
