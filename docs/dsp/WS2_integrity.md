# WS2 — DSP image integrity: what is checked, by whom, and how to reseal a modified `F1FT-14F397-BE`

Scope: read-only static analysis. Sources: `dsp_full.dis` (DSP main app), `refs.tsv`, the M32R image
`extracted\F1FT-14F397-AG.block00.0x00010000.bin` (linear listing `FF3.5\PSMC\analysis\ipma_fl_m32r.lst`, verified
byte-identical to the AG image: 234382/234382 lines match), and a **newly extracted DSP stage-1 loader** that is embedded
in the M32R image (`work\WS2\stage1.dis`, built by `work\WS2\mk_stage1_elf.py`).
Reproduction script: `work\WS2\reseal_check.py` (all stored checksums reproduce, output in §5).

Tags: **[VERIFIED]** = code/data path read end to end, **[HYPOTHESIS]** = inferred.

---

## 0. Verdict (short)

1. **"Checksum of CODE SEG" is NOT a check against a stored reference.** It is a periodic RAM-integrity monitor.
   The reference value is computed **by the DSP itself at every boot** (stage-1 loader, right after it has copied the
   sections into DDR2) and parked in L2 at `0x10800018`; the main app re-computes the same CRC from its idle loop and
   compares. A patched image produces a new, self-consistent reference automatically. **Nothing has to be recomputed
   for it.** [VERIFIED]
2. The only gates that a modified DSP image must pass are in the **container**: wrapper magic, two size limits,
   `crc_comp`, `crc_uncomp` (all checked on the DSP by the stage-1 loader), plus the outer `BootNfo` CRC-32, the VBF
   block CRC-16 and the VBF `file_checksum` (programming-time layers). No signature, no hash, no key. [VERIFIED for the
   DSP side; programming-time layers reproduced numerically, their consumer (M32R primary bootloader) is not in any
   image we have.]
3. The M32R application does **not** inflate the image and does **not** hold a reference CRC for it. The DSP
   application container is read from a serial flash **by the DSP stage-1 loader**; the M32R only HPI-boots that
   35 KB loader, which lives inside `F1FT-14F397-AG` at flash `0xEC40C`. [VERIFIED]
4. Correction to earlier notes: recompression must use **zlib windowBits = 11** (the loader initialises inflate with
   wbits 11). Level 9 / wbits 11 is **74 560 B** smaller than stock. The "~138 KB smaller" figure is real
   (138 240 B) but only for wbits 15, whose `78 DA` header the loader rejects ("invalid window size"). [VERIFIED]

---

## 1. DSP main application — "Checksum of CODE SEG %2x"

### 1.1 The only reference to the string

`refs.tsv`: `811E9628  8110DA73  K  "Checksum of CODE SEG %2x "` — single hit. Neighbouring strings (read with
`dsp_mem.py`): `0x8110DA42 "Before calc timestamp:%i"`, `0x8110DA5B "After calc timestamp:%i"`. [VERIFIED]

### 1.2 Function `0x811E9600` (complete)

```
811e9600   05bc54f5           STW.D2T1      A11,*B15--[2]
811e9604   011d4c2b ||        MVK.S2        0x3a98,B2              ; 15000
811e9610   056d39ab ||        MVK.S2        0xffffda73,B10         ; -> 0x8110DA73 "Checksum of CODE SEG %2x "
811e9620   053e6229 ||        MVK.S1        0x7cc4,A10             ; -> 0x10807CC4 (log object, 1st arg of 0x8121E3C0)
811e962c   00830f6e ||        LDW.D2T2      *+B14[783],B1          ; last_run   (0x80A575FC)
811e9630   0002f56e           LDW.D2T2      *+B14[757],B0          ; tick       (0x80A57594)
811e9642       0881           SUB.L2        B0,B1,B0
811e9644       0d69           CMPGTU.L2     B0,B2,B0
811e9646       d73b    [!B0]  BNOP.S2       0x811e96f8,5           ; (tick-last) <= 15000 -> return
811e9654   00030f7e           STW.D2T2      B0,*+B14[783]          ; last_run = tick
811e9658   1069b013           CALLP.S2      0x8121e3c0,B3          ; print "Before calc timestamp:%i"
811e9662       0627           MVK.L2        0,B4
811e9664   0240806b           MVKH.S2       0x81000000,B4          ; buf = 0x81000000
811e9668       0312 ||        MVK.S1        0,A6
811e966a       d322           SET.S1        A6,22,22,A6            ; len = 0x400000
811e966c   1ffc2e13 ||        CALLP.S2      0x811e77d0,B3          ; crc32(0, buf, len)
811e9670   020004f8 ||        ZERO.L1       A5:A4                  ; initial crc = 0
811e9678   02030e7c           STW.D2T1      A4,*+B14[782]          ; result -> 0x80A575F8
811e9688   1069a813           CALLP.S2      0x8121e3c0,B3          ; print "After calc timestamp:%i"
811e96a0   1069a413           CALLP.S2      0x8121e3c0,B3          ; print "Checksum of CODE SEG %2x "
811e96a8   000c021e           LDBU.D2T2     *+B14[3074],B0         ; enable flag (0x80A575C2)
811e96ae       2027           CMPEQ.L2      1,B0,B0
811e96b0   3026a120    [!B0]  BNOP.S1       0x811e96ec,5           ; flag != 1 -> treat as OK
811e96b4   10268512           CALLP.S2      0x811fcac8,B3          ; A4 = *(u32*)0x10800018  (reference)
811e96b8   00030e6e           LDW.D2T2      *+B14[782],B0
811e96c0   13030e7c           ADDAW.D1X     B14,782,A6             ; A6 = &result
811e96c4       8727           MVK.L2        4,B6                   ; B6 = 4 (data length)
811e96c6       2627           MVK.L2        1,B4                   ; B4 = 1 (status = FAILED)
811e96ca       9468           CMPEQ.L1X     A4,B0,A0
811e96cc   c0166120    [ A0]  BNOP.S1       0x811e96ec,3           ; equal -> OK path
811e96d0       1212           MVK.S1        16,A4
811e96d2       6a22           SET.S1        A4,11,11,A4            ; A4 = 0x810 (error id)
811e96d4   100d0e12           CALLP.S2      0x811eff30,B3          ; MISMATCH: ErrSet(0x810, 1, &crc, 4)
   ... epilogue, return
811e96ec       1212           MVK.S1        16,A4
811e96ee       6a22           SET.S1        A4,11,11,A4
811e96f0   100cc413 ||        CALLP.S2      0x811efd00,B3          ; OK: ErrReport(0x810, 0)
811e96f4   0200a35a ||        MVK.L2        0,B4
811e96f8   ... epilogue, return
```

Facts, each **[VERIFIED]** from the excerpt above plus the cited helper:

| Question | Answer | Evidence |
|---|---|---|
| Algorithm | zlib `crc32()` — reflected CRC-32/IEEE, poly `0xEDB88320`, init `0xFFFFFFFF`, xorout `0xFFFFFFFF` (called with running value 0) | `0x811E77D0` does `NOT.L1 A4,A3` at `811e77f0`, table `MVK 0xffffc270 / MVKH 0x810f0000` = `0x810FC270`; that table equals the standard IEEE table (`0, 0x77073096, 0xEE0E612C, 0x990951BA…`, all 256 entries compared in Python); slice-by-4 tables at `+0x400/+0x800/+0xC00` |
| Range | one contiguous block `0x81000000 .. 0x813FFFFF` (4 MB) | `MVKH 0x81000000,B4`, `SET A6,22,22` |
| What lies in the range | Sec 15 const/PCA DB, Sec 9 `.text`, Sec 10 `.cinit`, Sec 8/5/14/13 code, Sec 11/12 data, Sec 7 vectors = 2 232 127 loaded bytes; the remaining 1 962 177 bytes are gaps never loaded (`0x81110207..20`, `0x81217A74..80`, `0x81220D64..0x81221000`, `0x81221200..0x81400000`). L2 code (Sec 4) and all `0x80xxxxxx` data are **not** covered. No `.cinit` record targets the range (targets span `0x10807CAC..0x80F2B744`), so C init does not disturb it. | section map + `.cinit` walk |
| When | From the idle loop, at most once per >15000 ticks. `0x811E9600` is not called directly; its address sits in two 6-entry, NULL-terminated function tables at `0x80F2B6C8..` and `0x80F2B6E4..` (`8121DE00, 812180C0, 81219E00, 811ED980, 811E9600, 811FF8E0, 0`), initialised from `.cinit` records `0x81211D90/0x81211DA0`. | Python scan of Sec 10 |
| Compared against | `*(u32*)0x10800018`, via getter `0x811FCAC8` | `811fcac8 MVK.S1 0x0018,A4 / MVKH.S1 0x10800000,A4 / LDW.D1T1 *A4[0],A4` |
| Who reads the result variable `0x80A575F8` | only this function | `refs.tsv`: `811E9678 STW`, `811E9690 LDW`, `811E96B8 LDW`, `811E96C0 ADDAW` |
| Enable flag `0x80A575C2` | set to 1 once by the module init `0x811E970C` (`811e9784 STB.D2T2 B0,*+B14[3074]`, B0 = 1); no other writer | `refs.tsv` |

[HYPOTHESIS] The two tables are the DSP/BIOS `IDL` function list and its load-calibration twin (structure verified,
names inferred). The tick `0x80A57594` is incremented by BIOS code at `8121adf8 ADD.L2 1,B4,B4 / 8121ae00 STW.D2T2
B4,*+B14[757]`; if it is the 1 ms system tick, the period is ~15 s and the first run is ~15 s after start.
`0x8121E3C0` is a `LOG_printf`-style call into a BIOS log buffer (`0x10807CC4`), not a host-visible message.

### 1.3 Where the reference at `0x10800018` comes from — the stage-1 loader writes it

The main image ships `0x10800018 = 0x00000000` (Sec 1). No instruction in the main app writes it, and the M32R never
addresses it (M32R only uses `0x10800000/04/08/0C/10/14/1C`, see §3.2). The writer is the DSP stage-1 loader
(§2), top-level routine `0x81C0654C`, executed after the sections have been copied:

```
81c0662e       0627           MVK.L2        0,B4
81c06630   0240806b           MVKH.S2       0x81000000,B4          ; buf = 0x81000000
81c06634       0312 ||        MVK.S1        0,A6
81c06636       d322           SET.S1        A6,22,22,A6            ; len = 0x400000
81c06638   1fff0c93 ||        CALLP.S2      0x81c05e84,B3          ; crc32(0, buf, len)
81c06640   020004f8 ||        ZERO.L1       A5:A4
81c06644   00100fd9           MV.L1         A4,A0
81c06648   02000c28 ||        MVK.S1        0x0018,A4
81c0664c   02084068           MVKH.S1       0x10800000,A4
81c06650       0004           STW.D1T1      A0,*A4[0]              ; *(0x10800018) = crc
81c06654   003c8296           LDBU.D2T2     *+B15[4],B0            ; load result
81c06658       2027           CMPEQ.L2      1,B0,B0
81c0665a       a63b    [!B0]  BNOP.S2       0x81c06670,5           ; load failed -> do not start app
81c06660   003c42e6           LDW.D2T2      *+B15[2],B0            ; entry point from boot table
81c06668   00000362           B.S2          B0                     ; jump to application
```

**[VERIFIED]** Same call shape, same range, same length as the runtime check. The reference is therefore a snapshot of
the RAM the loader has just written, taken from whatever image was loaded. Consequences:

* Patching code/const bytes in the image changes both the snapshot and the later re-computation identically → **no
  mismatch, no stored value to fix**.
* The check only fires if bytes in `0x81000000..0x813FFFFF` change *after* boot (DDR2 bit flips, wild pointer writes).
  A patch that writes into this range at run time (self-modifying code, or using the unloaded gap
  `0x81221200..0x813FFFFF` as scratch RAM) **would** trip it. Put new variables in `0x80xxxxxx`, not there.
* `reseal_check.py` prints the value under a zero-filled-gap assumption (`0x49B570F4`); the real value depends on the
  uninitialised DDR2 gap content and is not stored anywhere in any image. [VERIFIED: value searched as LE/BE in AG,
  BE block, cal, inflated image — no hit.]

### 1.4 Consequence branches on mismatch

`0x811EFF30(A4 = id, B4 = status, A6 = data ptr, B6 = data len)` and `0x811EFD00(id, status)` are the DSP error
manager. Decoding of id `0x810` (`811efdb4 SHRU.S1 A0,0x9,A4` → group 4; `EXTU A0,23,23` → index 16) against the
tables `0x8110EFD0` (entries per group; group 4 = 19) and `0x8110E768` (group 4 descriptors at `0x8110EC08`):
entry 16 = `03 00 06 00` → enabled, status slot 6. [VERIFIED]

On mismatch [VERIFIED by reading `0x811EFF30 → 0x811EFBA0 / 0x811EFE0C`]:
1. status bits for slot 6 are set in the active error buffer (pointer at `0x80A578CC`), "changed" flag
   `0x80A578D4 = 1`;
2. an event record `{id 0x810, 4 data bytes = the computed CRC}` is appended (max 10 records, data capped at 10 B:
   `811efeb4 MINU4.L1 A8,A2,A2`, A2 = 10);
3. `0x811F12D0` later allocates a message (`CALLP 0x8121d0c0`, size `0x4C0`), stamps `u16 0x0208` at `msg+0x12`
   (`811f12f6 MVK 8,B0 / SET B0,9,9 / STH B0,*B4[9]`), copies 200 bytes of the error buffer to `msg+0x24`
   (`811f1314 CALLP 0x811ffde0`, A6 = 200) and posts it to the host queue (`CALLP 0x8121d2e0`).

There is **no halt, reset, task kill or branch to a fatal handler** on this path — `0x811E9600` returns normally in
both branches. (The fatal handler does exist elsewhere: `0x811FCA60` writes a code to `0x10800008` and spins at
`811fca8a BNOP.S1 0x811fca80,0`; it is not reached from the checksum code.) [VERIFIED]

**Not resolved:** what the M32R does with DSP error `0x810` once the `0x0208` error message arrives (DTC mapping,
degradation). The DSP side only reports.

### 1.5 Other CRC / checksum code in the DSP main app

Table scan over the whole image (Python, 256-entry tables, LE): IEEE at `0x810FC270` and `0x81108800`, CRC-32C at
`0x81108400`, no MSB-first tables, nothing in L2. Strings with CRC/checksum/integrity/selftest: only
`"Checksum of CODE SEG"`, `"sr param checksum not ok"` and the `A.D.C._CRCst…` BootNfo text. [VERIFIED]

| Routine | Table | Callers | Covers | Tag |
|---|---|---|---|---|
| `0x811E77D0` zlib `crc32` | `0x810FC270` | `0x811E966C` only | code segment (above). `0x811E7220/0x811E722C` are unused zlib leftovers (`get_crc_table`, `crc32_combine` helper) | [VERIFIED] |
| `0x811FB764` CRC-32C | `0x81108400` | `0x811F5840` (len `220|0x200` = `0x2DC`), `0x811F5990` (len `156|0x400` = `0x49C`, the `0x2010` frame size) | HPI message payloads only — **does not protect code** | [VERIFIED] |
| `0x811FB700` / `0x811FB710` IEEE | `0x81108800` | `0x811F5368`, `0x811F552C`, both on `record+8 .. end` of a data record | parameter/data records, not code | [VERIFIED callers; record identity not traced] |
| `"sr param checksum not ok"` `0x811EFA14` | — | tests a status word at `param+0x1F8` (`1` → "signal not ok", `2` → "checksum not ok"), logs and loads defaults (`CALLP 0x811ef560`) | status of a received SR parameter block; not a CRC over code or the PCA DB | [VERIFIED it is a status test; origin of the status = HYPOTHESIS] |

No checksum or self-test over the PCA/QDA database other than its inclusion in the code-segment CRC range. [VERIFIED
within the limits of the table/string/xref search.]

The Sec 2 `BootNfo` at `0x10800080` keeps the literal placeholder `AdstAdedCrcS` (`0x1080009C..A7`); the main app only
takes its address (`811FCAB4 → 0x10800080`). It is never evaluated as a CRC. [VERIFIED]

---

## 2. The DSP stage-1 loader (new finding)

### 2.1 Where it is

M32R `0x90F44` (HPI boot, called from `0xA8924` with `r4 = 0x100000`, `r5 = 0x02020202`, `r6 = 2`):

```
0x00090F5C  e0 0f 4e 1c  ld24 r0,#0xF4E1C
0x00090F60  29 c0 59 42  ld r9,@r0 -> slli r9,#0x2
0x00090F64  e8 0e c4 0c  ld24 r8,#0xEC40C
0x00090F68  09 a8 49 fc  add r9,r8 -> addi r9,#-4
```

`*(0xF4E1C) = 0x00002283` words → a TI boot table of `0x8A0C` bytes at **M32R flash `0xEC40C..0xF4E17`**, stored as
big-endian words (byte-swap each word to get the usual LE table). `0x90CA0` walks it (`size, addr, data`) and writes
each section over HPI (`bl.l 0x0004F528`); `0x90C4C` writes the entry point to DSP `0x01C40008` (`ld24 r1,#0x388001 /
slli r1,#0x3`) and reads it back. [VERIFIED]

Parsed (`mk_stage1_elf.py`): entry `0x81000000`; sections `0x81000000` (0x40, stub → `0x81C088A0`), `0x10800000`
(0x1C: `01010101 10000000 0 0 0 FFFFFFFF 0`), `0x81C08AE8` (0x9C init records), `0x81C02DE0` (0x5C60 code),
`0x81C08A40` (0xA4 switch tables), `0x81E00000` (0x2BD6 const, contains `" inflate 1.2.3 Copyright 1995-2005 Mark
Adler "`, `"incorrect header check"`, `"invalid window size"`, …). [VERIFIED]

Because this blob is part of the AG payload, it **is** covered by the two AG layers (CRC-32C tail at `0xF4E30` over
`[0x10000..0x10224)+[0x10228..0xF4E30)`, and the AG BootNfo CRC at `0x10224`). The DSP application block at `0x200000`
is covered by neither. [VERIFIED by range]

### 2.2 What it does with the application container (`0x81C06344`)

Buffers: container at `0x81400000`, inflate output at `0x81600000`.

```
81c06386       c45b           CALLP.S2      0x81c05fc4,B3          ; fetch 0x200000 bytes -> 0x81400000 (B4 = 1<<21)
81c063a0   02000229           MVK.S1        0x0004,A4              ; progress word 0x10800004 = 0x12000000
81c063e0   004008a8           MVK.S1        0xffff8011,A0
81c063e4   0056e068           MVKH.S1       0xadc00000,A0          ; 0xADC08011 = "stored" container
81c063e8   00e08caa           MVK.S2        0xffffc119,B1
81c063ec   00d6e06a           MVKH.S2       0xadc00000,B1          ; 0xADC0C119 = zlib container
81c063f0       100d           LDW.D2T2      *B4[0],B0              ; hdr[0]
81c063f2       1468           CMPEQ.L1X     A0,B0,A0
81c063f4       9a6a    [ A0]  BNOP.S1       0x81c063b2,4           ; -> compressed = 0
81c063f6       04e9           CMPEQ.L2      B0,B1,B0
81c063f8       bcab    [ B0]  BNOP.S2       0x81c063c4,5           ; -> compressed = 1
81c063fa       be8a           BNOP.S1       0x81c063d4,5           ; neither -> return 0
81c06400       300d           LDW.D2T2      *B4[1],B0              ; comp_len
81c06402       0012           MVK.S1        0,A0
81c06404       b022           SET.S1        A0,21,21,A0            ; 0x200000
81c06408   00009ec2           ADDAD.D2      B0,0x4,B0              ; comp_len + 0x20
81c0640e       1c48           CMPLTU.L1X    A0,B0,A0               ; 0x200000 < comp_len+0x20 ?
81c06410   d00da120    [!A0]  BNOP.S1       0x81c0641a,5
81c06414   00a28120           BNOP.S1       0x81c06544,4           ; yes -> return 0
81c0641a       500d           LDW.D2T2      *B4[2],B0              ; uncomp_len
81c06420       6093           MVK.S2        3,B1
81c06422       b483           SHL.S2        B1,0x15,B1             ; 0x600000
81c06426       0ce9           CMPGTU.L2     B0,B1,B0
81c06428   3009a120    [!B0]  BNOP.S1       0x81c06432,5
81c0642c   00928120           BNOP.S1       0x81c06544,4           ; uncomp_len > 0x600000 -> return 0
81c06442       606d           LDW.D2T1      *B4[3],A6              ; crc_comp
81c06444       8ccd           LDW.D2T1      *B15[4],A4             ; buf + 0x20
81c06446       d89b           CALLP.S2      0x81c061c8,B3          ; crc32(buf+0x20, comp_len) == crc_comp ?
81c0644a       2226           CMPEQ.L1      1,A4,A0
81c0644c   c010a120    [ A0]  BNOP.S1       0x81c06460,5
81c06450   00828120           BNOP.S1       0x81c06544,4           ; no -> return 0
   ; progress = 0x12300000; memset(0x81600000, 0, 0x600000); inflate -> 0x81600000 (CALLP 0x81c0618c)
   ; inflate failure -> return 0; progress = 0x12340000
81c064ea       806d           LDW.D2T1      *B4[4],A6              ; crc_uncomp
81c064ee       ce9b           CALLP.S2      0x81c061c8,B3          ; crc32(0x81600000, uncomp_len) == crc_uncomp ?
81c064f4       a42a    [ A0]  BNOP.S1       0x81c06500,5
81c064f6       8c8a           BNOP.S1       0x81c06544,4           ; no -> return 0
   ; progress = 0x12345000
81c06518       d11b           CALLP.S2      0x81c06210,B3          ; boot-table section loader
   ; failure -> return 0; progress = 0x12345600; return 1
```

Verifier `0x81C061C8` = `crc32(0,NULL,0)` then `crc32(crc, buf, len)` (`0x81C05E84`) and `CMPEQ` with the expected
value — the standard zlib idiom; both stock values reproduce with Python `zlib.crc32` (§5). [VERIFIED]

Checks a modified image must satisfy, all **[VERIFIED]**:

| # | Check | Location |
|---|---|---|
| 1 | `hdr[0] == 0xADC0C119` (zlib) or `0xADC08011` (stored, CRC in `hdr[4]`, payload ≤ `0x1FFFE0` — too small for the full image) | `81c063e0..fa` |
| 2 | `comp_len + 0x20 <= 0x200000` | `81c06400..14` |
| 3 | `uncomp_len <= 0x600000` | `81c0641a..2c` |
| 4 | `crc32(container[0x20 : 0x20+comp_len]) == hdr[3]` | `81c06442..50` |
| 5 | zlib stream inflates completely in one call into `uncomp_len` bytes; **header window ≤ 11 bits** | `0x81C0618C → 0x81C083C0` (zlib `uncompress`), init at `0x81C03394` |
| 6 | `crc32(inflated) == hdr[4]` | `81c064ea..f6` |
| 7 | boot table: first word = entry; each section `(size, addr)` must satisfy `addr < 0x81400000 && addr+size-1 < 0x81400000`, or `addr > 0x81FFFFFF && addr+size-1 > 0x81FFFFFF`; table must end with a zero size word exactly at `uncomp_len - 4` | `0x81C06210` (`81c0629c MVKH 0x81400000`, `81c062c8 MVKH 0x81ff0000`, `81c0632c CMPEQ.L2 B0,B1,B0`) |

Check 5, window bits: the loader's `inflateInit_` writes three constants into a static state at `0x81C00008`:

```
81c033c4   [!A1]  MVK.L2        11,B8          ; wbits
81c033c8   [!A1]  MVK.D2        1,B7           ; wrap
81c033cc   [!A1]  MVK.D1        0,A6           ; window = NULL
81c033fc          STW.D2T2      B7,*+B5[0]
81c03404          STW.D2T1      A6,*+B6[0]
81c03408          STW.D2T2      B8,*+B4[0]
```

= zlib 1.2.3 `inflateInit2_(strm, 11, …)`. The stock stream header is `38 8D` (CM 8, CINFO 3 → 2048-byte window),
matching. A stream produced with wbits 15 (`78 xx`) fails zlib's `BITS(4)+8 > state->wbits` test
(`"invalid window size"`, string present at blob offset `0x879C`). [VERIFIED constants; the header test is standard
zlib 1.2.3 behaviour, not re-read instruction by instruction → that single step is HYPOTHESIS]

### 2.3 Failure behaviour of the loader (`0x81C0654C`)

```
81c065a4       da5b           CALLP.S2      0x81c06344,B3          ; load, A4 = &entry, B4 = 1
81c065ac   023c82b4           STB.D2T1      A4,*+B15[4]            ; result
81c065b8       2027           CMPEQ.L2      1,B0,B0
81c065ba       ae3b    [!B0]  BNOP.S2       0x81c06610,5
   ; success: restore the 28-byte header saved from 0x10800000, write 0x12345600 to 0x10800004
81c06610   0200042a           MVK.S2        0x0008,B4
81c06614   0208406b           MVKH.S2       0x10800000,B4
81c06618       8427 ||        MVK.L2        4,B0
81c0661a       1005           STW.D2T2      B0,*B4[0]              ; failure: *(0x10800008) = 4
```

On any failed check: error code **4** in `0x10800008`, GPIO toggles, the code-segment CRC is still written to
`0x10800018`, and the application entry is **not** taken (`81c0665a [!B0] BNOP 0x81c06670`). No retry inside the
loader. [VERIFIED]

### 2.4 Where the container bytes come from

`0x81C05FC4` is not an HPI receive. It probes a serial memory (`81c0604c SET.S2 B1,8,23,B1` mask `0x00FFFF00`,
`81c06050 MVK.S1 0x2000,A0 / MVKH.S1 0x200000,A0` → ID `0x2020xx`, then a jump table on the capacity byte
`0x10..0x17` → `1<<16 .. 1<<23`) and reads `0x200000` bytes into `0x81400000` (`CALLP 0x81c07bd8`, A6 = 0). The
loader's init records point at `0x01C67000` (GPIO) and `0x01D00000` (McBSP0). [VERIFIED instructions]

[HYPOTHESIS] The DSP application container therefore lives in a 2 MB ST/Numonyx M25P-family SPI flash wired to the
DSP (McBSP0 as SPI + GPIO chip select), and "address `0x200000`" in the VBF is a logical download address that the
M32R programming path maps onto that device. The M32R internal-flash range tables (`0xD4704..`: `0..0x1FFF`,
`0x4000..0xFFFF`, `0x804000..0x81FFFF`, `0x10000..0x1FFFF`, `0x10000..0x2FFFF`, `0x2000..0x21FF`, `0x3000..0x31FF`,
`0..0xFFFFF`) contain no `0x200000` entry, which fits.

---

## 3. Host (M32R) side

### 3.1 What the M32R application does NOT contain

Byte/listing searches over the AG image [VERIFIED]:
* no `0xADC0C119` as BE or LE bytes, no `seth …,#0xADC0` followed by `#0xC119` (the three `seth #0xADC0` hits at
  `0xAA88C/0xABBDC/0xABC50` build a different constant, `0xADC00CDA`);
* no inflate tables or zlib strings in M32R byte order (they exist only inside the byte-swapped DSP blob);
* `ld24 …,#0x200000` hits at `0x19E18, 0x19F04, 0x1D2B8, …` are bit masks, not addresses.

So the M32R application neither inflates nor CRC-checks the DSP application. It verifies nothing about block
`0x200000` at run time. The M32R BootNfo scanner (`0x15CD4`, magic test `0x00015D18 seth r0,#0xAA5A / or3
r0,r0,#0xA555`) only walks the ranges listed in §2.4.

### 3.2 HPI boot handshake (L2 header words)

M32R writes/reads through HPIA/HPID at `0x100008/0x10000C/0x10001C`. DSP addresses used [VERIFIED by `seth
…,#0x1080 / or3 …` pairs at `0x82174..0x913EC`]: `0x10800000` (mode `0x02020202`, written at `0x90D20`), `0x10800004`
(progress), `0x10800008` (error code), `0x1080000C/10` (ring pointers), `0x10800014` (a host option word, sanitised to
small enums at `0x90D74..0x90DA8`), `0x1080001C` (100-byte crash text, read by `0x91284`). **`0x10800018` is never
touched by the host.**

`0x90E24` polls after boot: leaves the loop when `0x10800008 != 0` or `0x10800004 == 0x12345670`, else gives up after
4000 polls with `0x2E01`:

```
0x00090EB0  d0 c0 12 34  seth r0,#0x1234
0x00090EB4  80 e0 56 70  or3 r0,r0,#0x5670
0x00090EBC  b1 00 00 03  beq r1,r0,0x00090EC8
0x00090EC0  80 59 0f a0  cmpui r9,#4000
0x00090ED0  90 f0 2e 01  ldi16 r0,#0x2E01
```

`0x912FC` recognises exactly the loader's progress codes as "still booting" (`0x12000000`, `0x10000000`,
`0x12300000`, `0x12340000`, `0x12345000`, `0x12345600`) — an independent cross-check of §2.2. [VERIFIED]

Mismatch outcome as seen by the host: the DSP never reaches `0x12345670` (written only by the main app,
`811fcb68 MVK.S2 0x5670,B0 … STW`), `0x10800008` reads 4, the boot state machine at `0xA88DC..0xA8978` stores the
code in `0x805A8C` and reports events `0x2E00..0x2E06` through `0x2CD04(id, status)`; a restart counter at
`0x805A98` raises `0x2E04` when it reaches 5. [VERIFIED code path; mapping of `0x2Exx` events to DTCs = not traced]
Net effect: **DSP not started, no lane/TSR function, host keeps running.** [HYPOTHESIS for the vehicle-level symptom]

### 3.3 Does the host read a checksum back from the DSP?

Yes, but only for display. DID table row `0xDA5A8: fd 22 00 0c … 00 03 4f 2c` → handler `0x34F2C`; its third word is
copied from RAM `0x808F98`:

```
0x00034F48  e8 80 8f 98  ld24 r8,#0x808F98
0x00034FC0  20 98 f0 00  ldub r0,@r8 || nop
0x00034FC4  a0 0b 00 08  stb r0,@(0x8,r11)
```

The only writer is the DSP-message handler `0x144D4` (`memcpy(0x806808, msg+0x20, 0xBC)` then
`0x00014528 addi sp,#4 -> ld r8,@r8` with `r8 = msg+0xDC`, `0x0001452C ld24 r0,#0x808F98`, `st r8,@r0`). No compare
against any stored value; the variable has exactly these two references. [VERIFIED]
The reference repo reports FD22 word 2 = `0xA6A09E1D` = `crc_comp` on a car; **not resolved here:** where inside the
DSP that message field is filled (no `0x8140xxxx` constant exists in the main app).

### 3.4 Not available / not resolved

* The M32R primary bootloader (flash below `0x10000`) is in none of the VBFs. It owns the UDS download of logical
  `0x200000` into the DSP flash and any post-download check of the outer BootNfo CRC. The SBL `F1FT-14F399-AD`
  (4912 B at `0x820000`) was only scanned for constants (contains `aa5aa555` at `0x82000C`, one `00200000` at
  `0x821265`), not disassembled.
* Whether a wrong outer BootNfo CRC is rejected at programming time is therefore **[HYPOTHESIS: yes]** (same
  BootNfo scheme as AG and cal). Treat it as mandatory.

---

## 4. Reseal recipe for a modified DSP image

Input: the inflated boot table (`F1FT-14F397-BE.dsp_inflated.bin`, `0x224480` B) with your patch applied.

Constraints on the patch itself [VERIFIED, §2.2/§1.3]: keep the boot-table framing (entry word, `size/addr/data`
padded to 4, single zero word at the very end); no section inside `0x81400000..0x81FFFFFF`; total ≤ `0x600000`;
do not write to `0x81000000..0x813FFFFF` at run time.

Steps, in this order:

| # | What | Algorithm | Range | Location | Tag |
|---|---|---|---|---|---|
| 1 | Recompress | zlib/deflate, **wbits = 11** (`zlib.compressobj(level, zlib.DEFLATED, 11)`), any level | whole boot table | block `+0x20` | [VERIFIED] |
| 2 | `comp_len`, `uncomp_len` | LE u32; `comp_len + 0x20 ≤ 0x200000` | — | block `+0x04`, `+0x08` | [VERIFIED] |
| 3 | `crc_comp` | `zlib.crc32` | `block[0x20 : 0x20+comp_len]` | block `+0x0C` LE | [VERIFIED] |
| 4 | `crc_uncomp` | `zlib.crc32` | inflated boot table | block `+0x10` LE | [VERIFIED] |
| 5 | Tail | keep the stock last `0x100` bytes layout: `0x80` B copy of Sec 1, `0x7C` B BootNfo, 4 zero bytes. BootNfo `+0x1C` start `0x00200000`, `+0x20` end = `0x200000 + block_len − 1` (BE) | — | block end − `0x100` | [VERIFIED layout] |
| 6 | Outer BootNfo CRC | `zlib.crc32` | entire block with the 4 CRC bytes cut out | BootNfo `+0x24` BE (stock block `+0x177020`) | [VERIFIED numerically] |
| 7 | VBF block CRC | CRC-16/CCITT-FALSE (poly `0x1021`, init `0xFFFF`) | block 0 data | BE u16 after the block data | [VERIFIED numerically] |
| 8 | VBF `file_checksum` | `zlib.crc32` | every byte after the header's closing `}` (all 3 blocks incl. addr/len/CRC16) | text header | [VERIFIED numerically] |

Magic `0xADC0C119` at `+0x00` and the 12 zero bytes at `+0x14` stay. Blocks 1 and 2 (`"F1FT-14F397-BE\0" + B5` at
`0x900048` / `0x901EB0`) stay byte-identical.

Nothing else: **no change to `F1FT-14F397-AG`, no change to the calibration, no value inside the DSP image itself.**

Size handling — two options, both **[HYPOTHESIS]** as far as acceptance by the unseen primary bootloader goes:
* (a) *recommended:* keep the block length at `0x17707C`. The new stream is shorter, so insert zero padding between
  the end of the stream and the `0x100`-byte tail. `erase`, block address/length and BootNfo start/end then stay
  identical to stock; the loader ignores everything past `comp_len`.
* (b) shrink the block, and update the VBF block length, the header `erase` length and BootNfo `+0x20` together
  (this is what OEM builds of different size do: CV4T uses `0x1724BC`).

Post-flash confirmation: DID `FD22` word 2 should read the new `crc_comp` (§3.3).

## 5. Reproducibility (`python -I work\WS2\reseal_check.py`)

```
[1] VBF container  (F1FT-14F397-BE.VBF, 1537280 bytes, header_end=0x446)
  header file_checksum = crc32(body) calc=1EF92C70 stored=1EF92C70  MATCH
  block @0x00200000 len 0x17707C CRC16 calc=C873 stored=C873  MATCH
  block @0x00900048 len 0x10 CRC16   calc=DB8E stored=DB8E  MATCH
  block @0x00901EB0 len 0x10 CRC16   calc=DB8E stored=DB8E  MATCH
  erase = {0x00200000, 0x0017707c}
[2] DSP wrapper @block+0x00: magic=ADC0C119 comp_len=0x176F5C uncomp_len=0x224480  bytes 0x14..0x1F=000000000000000000000000
  crc_comp   = crc32(blk[0x20:0x20+clen]) calc=A6A09E1D stored=A6A09E1D  MATCH
  crc_uncomp = crc32(inflated)       calc=27261A63 stored=27261A63  MATCH
  zlib header 388d: CM=8 CINFO=3 (window 2048 B) FLEVEL=2 ; adler32 ok=True
  stage-1 limits: comp_len+0x20 <= 0x200000 -> True ; uncomp_len <= 0x600000 -> True
[3] trailing BootNfo @block+0x176FFC (flash 0x376FFC), struct len field=0x7C, magic=aa5aa555
  +0x1C start=0x00200000  +0x20 end=0x0037707B (block_start+len-1=0x0037707B)  pad between stream end 0x176F7C and BootNfo: 128 bytes, values=[0, 1, 16, 255]
  BootNfo+0x24 = crc32(block minus those 4 B) calc=E5905286 stored=E5905286  MATCH
[4] runtime CODE SEG crc32(0x81000000..0x81400000), assuming gaps = 0x00: 49B570F4
[5] recompression of the 0x224480-byte boot table (stock comp_len = 1535836)
  level 6 wbits 11 (hdr 388d): 1462772 bytes  delta vs stock -73064  fits 0x1FFFE0=True
  level 9 wbits 11 (hdr 38cb): 1461276 bytes  delta vs stock -74560  fits 0x1FFFE0=True
  level 6 wbits 15 (hdr 789c): 1412040 bytes  delta vs stock -123796  fits 0x1FFFE0=True
  level 9 wbits 15 (hdr 78da): 1397596 bytes  delta vs stock -138240  fits 0x1FFFE0=True
ALL STORED CHECKSUMS REPRODUCED
```

Notes: the "128 bytes of pad" in [3] are the Sec 1 copy (`01 01 01 01 00 00 00 10 … ff ff ff ff …`), i.e. the tail is
`0x80 + 0x7C + 4` bytes directly after the stream. The stock stream is not byte-reproducible with Python zlib (OEM
used a different deflate), which does not matter: nothing compares compressed bytes except `crc_comp`, which you
recompute.

Size limits: stock uses `0x176F5C` of the allowed `0x1FFFE0` compressed bytes (≈ 558 KB of headroom, +74 KB after
recompression) and `0x224480` of `0x600000` uncompressed. The limit is imposed by the DSP stage-1 loader, not by the
M32R application. [VERIFIED]

## 6. Files produced (all under `dsp_re\work\WS2\`)

* `reseal_check.py` — checksum reproduction + recompression measurement.
* `mk_stage1_elf.py`, `stage1.elf`, `stage1.dis`, `dsp_stage1_from_AG_0xEC40C.le.bin` — the embedded DSP stage-1
  loader, extracted and disassembled with `dis6x`.
* `d.sh`, `m.sh` — listing excerpt helpers (DSP / M32R). `sbl_00820000.bin` — SBL payload copy used for the constant scan.
