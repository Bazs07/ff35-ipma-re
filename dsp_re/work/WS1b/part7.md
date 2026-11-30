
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
