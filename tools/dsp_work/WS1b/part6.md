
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
manager). The same task afterwards compares `PINMUX0/1` (`0x01C40000/04`) with expected values and runs the
checksum of WS2 from its idle hook — `TSK_MON` is the DSP's safety monitor.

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
