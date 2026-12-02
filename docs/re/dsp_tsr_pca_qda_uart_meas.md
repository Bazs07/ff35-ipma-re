# W1 — DSP TSR/Sign-Recognition pipeline, PCA+QDA data, UART0 framing, MEAS_ASP and 0x3010 providers

Read-only static reverse engineering of `F1FT-14F397-BE` (TMS320DM6437Q C64x+, Continental CSF2F0 IPMA).
Evidence comes from `tools/dsp/dsp_full.dis` (dis6x listing), `tools/dsp/refs.tsv` (MV-pair/DP/call
cross-references), and direct parsing of the post-cinit image with `tools/dsp/dsp_mem.py`
(`firmware/stock/extracted/F1FT-14F397-BE.dsp_inflated.bin`). DP = B14 = `0x80A569C0`.
Companion machine-readable data: `docs/re/dsp_sr_classes.json`.

Claims are tagged **[VERIFIED]** (backed by quoted instructions or parsed bytes) or **[HYPOTHESIS]**.
Where the originating brief makes an assertion this workstream could not reproduce, that is stated
explicitly rather than papered over.

---

## 1. Executive summary

| Topic | Result |
|---|---|
| SR pipeline task/ROI scheduling | **[VERIFIED]** 5 BIOS tasks (`TSK_ROI_HIGH/MID/LOW/DMAJobHandler/BuildRoiList`) with task-function addresses recovered from the cinit TSK objects; all three priority ROI tasks converge on dispatcher `0x811ECAAC`. |
| 17x17 patch | **[VERIFIED]** Patch dimension 289 (`0x121`) appears in the SRN patch code (`0x811C88B4`, `0x811C97C4`) and in the runtime classifier descriptor built at `0x811E3BE4`. |
| Classifier | **[VERIFIED]** `SRCLApplyPcClassifier` = `0x811DD1F0` (string ref `0x8110D79A` at `0x811DD178`), called from the TSR candidate stage at `0x811B79EC`/`0x811B7B28`. |
| "7 banks, classes 8/17/17/6/14/14/5" | **[NOT VERIFIED]** No table with these counts exists anywhere in Sec 15; see §3.5 for what the data actually contains. |
| Q14 | **[NOT VERIFIED]** No `SHR/SHRU #14` arithmetic exists in any SR classifier code; all 167 shift-14 sites in the image are in `0x8111xxxx-0x8122xxxx` library code. The bank data is 16-bit fixed-point-like, but the radix point is unproven. |
| Country table | **[VERIFIED]** 245 entries x 24 B at `0x81101710..0x81102E07`; entry `+0x00` = ISO-3166-1 numeric; loader = `0x811B3B1C..0x811B3CC0`; `+0x10` is read (always 0 in flash), `+0x14` is never read. |
| UART0 framing | **[VERIFIED]** Binary frames with magic `0xADC0C11A`, XOR checksum, sequence counters; RX parser `0x811F5240`, TX builder `0x811F5430`, resync scanner `0x811F556C`. **The protocol has no command-ID table** — it is a status/counter link. The real command dispatch is the HPI/MSGQ transport table at `0x8110E250` (all 15 rows decoded, §5.3). |
| MEAS_ASP | **[VERIFIED]** `TSK_MEAS_ASP` task fn = `0x811ED560`; worker `0x811E0C54`; registration loop bound 1005 (`0x3ED`); MEAS record size 48 B; per-element 24-B linked-list nodes; 9 registrars per element. The "1005-entry descriptor table with virtual addresses/sizes/cycle IDs" of the brief is the per-element registration loop, not a flat static table (§6). |
| 0x3010 providers | **[VERIFIED]** Both provider tables decoded completely (46 provider IDs). The 19 banks inside `0x80A526C0..0x80A52B3B` (1148 B) tile the region exactly; all 19 mirror getters are dead code (0 call refs, 0 data pointer refs). |

---

## 2. SR* pipeline end-to-end

### 2.1 Task layer (ROI scheduling) [VERIFIED]

Task objects live in the cinit section (`0x81211xxx`); each object stores its name pointer at
`nameptr_addr` and its task function at `nameptr_addr + 0x80` (same layout WS3 used for
`TSK_UART_TX`/`TSK_UART_RX`). The `0x60`-byte records at `0x80F2AA18..0x80F2ADE0` carry per-task
{id, stack} pairs.

```text
81211AB0: 8110E22A  ; "TSK_MEAS_ASP" name ptr (WS3)
nameptr+0x80 -> fn
```

| Task | Object | Name ptr | Fn | {id, stack} |
|---|---|---|---|---|
| TSK_ROI_HIGH | `0x81211454` | `0x8110E1C9` | **`0x811ECE64`** | `{4, 0x10}` @`0x80F2AA40` |
| TSK_ROI_MID | `0x8121153C` | `0x8110E1D6` | **`0x811ECD08`** | `{5, 0x20}` @`0x80F2AAA0` |
| TSK_ROI_LOW | `0x81211624` | `0x8110E1E2` | **`0x811ECDE8`** | `{2, 4}` @`0x80F2AB00` |
| TSK_ROI_DMAJobHandler | `0x8121170C` | `0x8110E1EE` | **`0x811D5AD0`** | `{0xB, 0x800}` @`0x80F2AB60` |
| TSK_ROI_BuildRoiList | `0x812117F4` | `0x8110E204` | **`0x811D6298`** | `{0xB, 0x800}` @`0x80F2ABC0` |
| TSK_MEAS_ASP | `0x81211AAC` | `0x8110E22A` | **`0x811ED560`** | `{0xF, 0x8000}` @`0x80F2ACE0` |
| TSK_UART_TX | `0x81211B94` | `0x8110E237` | **`0x811EE390`** (matches WS3) | `{0xC, 0x1000}` @`0x80F2AD40` |
| TSK_UART_RX | `0x81211C7C` | `0x8110E243` | **`0x811EE808`** (matches WS3) | `{0xC, 0x1000}` @`0x80F2ADA0` |

Message-queue/pipeline names: `RoiBuildRoiList` `0x8110CFC4`/`0x8110E43B`, `RoiPipLow` `0x8110CFD4`,
`RoiPipMid` `0x8110CFE0`, `RoiPipHigh` `0x8110CFEC`, `RoiDMAJob` `0x8110CFF8`. A four-entry name
pointer list sits at `0x80A554E0` (`BuildRoiList`, `DMAJobHandler`, `LOW`, `MID` -> `0x8110D9FE`,
`0x8110DA13`, `0x8110DA29`, `0x8110DA35`).

All three priority tasks share the same skeleton: pend the pipeline semaphore
(`MVK 0xffffb318` + `MVKH 0x80f20000` -> `0x80F2B318`), fetch a message (`0x8121c980`/`0x8121d240`),
then call the common ROI dispatcher `0x811ECAAC`:

```text
811ecdc0   cedb           CALLP.S2      0x811ecaac,B3   ; TSK_ROI_MID -> dispatcher
811ece1a       cadb       CALLP.S2      0x811ecaac,B3   ; TSK_ROI_LOW -> dispatcher
811ecea4       c0db       CALLP.S2      0x811ecaac,B3   ; TSK_ROI_HIGH -> dispatcher
```

`0x811ECAAC` is a message pump that feeds the MEAS registrars
(`0x811ed5d0`, `0x811ed614`, `0x811ed580` — the latter reads TSCL/TSCH and calls the
`MEASFreezeData` body `0x811FD220`), calls `0x811f8d40`, and returns results by MSGQ
(`0x8121d0c0` alloc, `0x8121d2e0` put). Error strings per pipeline: `0x8110A6FB`/`0x8110A71C`/
`0x8110A782`/`0x8110A7B8`.

### 2.2 ROI definition and the SR kernel stage [VERIFIED at function level]

`0x811FE454` is the TSR `ROIDefine` (pipeline object `0x804D2A18`, per WS7). The per-image lane/SR
kernel stage at `0x811B4240..0x811B4634` repeatedly calls the SRN normalization helpers:

```text
811b43c0   108a1c13           CALLP.S2      0x811f94a0,B3    ; SRN normalize (many sites)
811b43c8   108a4d92 ||        CALLP.S2      0x811f962c,B3
811b4634   108a0d92           CALLP.S2      0x811f968c,B3
```

The 17x17 patch dimension is hard-coded in the patch code:

```text
811c88ac       3393 ||    MVK.S2        17,B7
811c88b4   0f0090ab ||    MVK.S2        0x0121,B30      ; 289 = 17*17
811c97c4   000090ab       MVK.S2        0x0121,B0
```

### 2.3 SR frame processing and TSR output packing [VERIFIED]

The SR ROI/frame processor occupies `0x811F9720..0x811FA100`; it contains the
`error in SRNNormalizeRoi` string reference (`0x8110FDFF` at `0x811F9780`) and invokes the TSR
output builder and post-processor:

```text
811f9f4c   1f761313 ||        CALLP.S2      0x811b4fd8,B3    ; TSR output builder
811f9f68   1f72c813 ||        CALLP.S2      0x811b35a0,B3    ; TSR post-processor
811fa008   1f75fb13           CALLP.S2      0x811b4fd8,B3
811fa018   1f72b413 ||        CALLP.S2      0x811b35a0,B3
811fa080   1f75eb13           CALLP.S2      0x811b4fd8,B3
```

Output staging (consistent with WS4/WS7): `0x80A52B3C` = count + 8 x `0x6C` records (`0x36C` B),
valid flag `0x80A52EA8`; supplemental records `0x80A52EAC` (3w, valid `0x80A52EB8`),
`0x80A52EBC` (7w, valid `0x80A52ED8`), `0x80A52EDC` (7w, valid `0x80A52EF8`). The `0x2010`
packer copies the table into frame `+0x090` (`811f1a78  MVK.S2 0x2b3c,B4`; WS4). Record field
layout inside the `0x6C` records is unchanged from WS7 (`[0]` class ID, `[1]` type/valid, `[2]`
status mask, `[4..7]` bounding box, cap of 8 detected signs @`0x811B50E0`).

The SR state machine logs through `0x811FACB0` (`"SR ERROR: " 0x8110D528`):
`"Stopping SR, setting state to ERROR"` ref `0x811B490C`, `" SR temporarily stopped"` ref
`0x811B4F28`, `" SR reset due to software error"` ref `0x811B4F74`, `"SR stopped due to fatal
error"` ref `0x811B4FB8`. SR parameter plausibility checks ("sr param checksum not ok"
`0x811EFA14`, "sr param signal not ok" `0x811EF9F4`, "sr param member may not be initialized"
`0x811EFA58`) live in the `0x811EF9D8..0x811EFB60` checker.

### 2.4 Classifier invocation [VERIFIED]

```text
811b79ec   104b0213           CALLP.S2      0x811dd1f0,B3    ; SRCLApplyPcClassifier
811b7b28   104ada13 ||        CALLP.S2      0x811dd1f0,B3
```

`0x811DD1F0` contains the string reference `0x8110D79A`
(`"SRCLApplyPcClassifier: invalid conversion method"`) at `0x811DD178`, fixing the function
identity. Its helper cluster: `0x811DCC68` (stack-frame setup), `0x811DCD58`, `0x811DCE08`
(scatter-copy, `SPLOOP`), `0x811DCE2C`, `0x811DCF78`, `0x811DD0B0` (called recursively from
`0x811DD3B0` and `0x811DD7CA` — per-class or per-eigenvector iteration), `0x811DD820`,
`0x811DDA00`, `0x811DDC0C`, `0x811DE018` (from `0x811DE240..0x811DE302`), and the shared
finishers `0x811DFC60` (also called from `0x811AD2D4/0x811AD740/0x811ADCA8/0x811AE278/0x811F4648/
0x811F9758`), `0x811DFD80`, `0x811DFBE8`.

The Mahalanobis/log-likelihood arithmetic itself is compiler-interleaved SPLOOP code; the exact
dot-product/QDA step ordering was **not** fully decompiled in this workstream. What is pinned
down is the data it consumes (§3).

---

## 3. PCA+QDA classifier data in Sec 15

### 3.1 Runtime classifier descriptor [VERIFIED]

The SRFS bank-config code at `0x811E3BD0..0x811E3C1C` builds a runtime descriptor whose first
halfword is the patch dimension and whose following words are Sec 15 data pointers:

```text
811e3bd0   02636c29       MVK.S1        0xffffc6d8,A4   ; \
811e3be0   02408568 ||    MVKH.S1       0x810a0000,A4   ; / A4 = 0x810AC6D8 (Sec 15 matrix ptr)
811e3be4   060090a9       MVK.S1        0x0121,A12      ; 289 = 17*17
811e3be6   0832           MVK.S1        40,A0
811e3bf0   00282254 ||    STH.D1T1      A0,*+A10[1]     ; descriptor+2 = 40 (u16)
811e3bfc   06280254 ||    STH.D1T1      A12,*+A10[0]    ; descriptor+0 = 289 (u16)  <-- 17x17
811e3bec   01b4ac29       MVK.S1        0x6958,A3      ; +MVKH 0x81100000 -> 0x81106958
811e3bf4   01718429       MVK.S1        0xffffe308,A2  ; +MVKH 0x81100000 -> 0x8110E308
811e3bf8   05000b2b       MVK.S2        0x0016,B10     ; 22
811e3c0c   01a84274 ||    STW.D1T1      A3,*+A10[2]    ; +8  = 0x81106958
811e3c10   01286274 ||    STW.D1T1      A2,*+A10[3]    ; +0xC = 0x8110E308
811e3c04   05292256 ||    STH.D1T2      B10,*+A10[9]   ; +0x12 = 22 (u16)
```

`0x811E358C` then initializes a >= 88-B parent object (fields 64, 40, `0x8110FC10`, `0x3F000000`,
`0x80A55780`, `0x80A55630`, `0x810BEE50`, 861, 2, 8, ...) and the per-bank appliers
`0x811E3614`, `0x811E36A4`, `0x811E3760`, `0x811E37EC` are invoked with bank-index arguments
(`B4 = 2, 3, ...`); `0x811E3938`, `0x811E3A04`, `0x811E3AE8` continue the sequence. These
appliers store the Sec 15 per-bank pointers seen in refs.tsv (series: `0x81039A68`, `0x8104A660`,
`0x8105B258`, `0x81068B18`, `0x810763D8`, `0x81083C98`, `0x81091558`, `0x8109EE18`, `0x810AC6D8`,
`0x810B7B78`, `0x810BEE50`, `0x810C59F0`).

### 3.2 Class-record wiring blocks [VERIFIED]

The setup region `0x811DE400..0x811DEC60` contains 13 distinct blocks, each wiring a *matrix*
pointer (Sec 15, 16-bit data), a *template* pointer (into the `0x240`-stride table at
`0x8110B010`), and an *aux* pointer. Composed constants from refs.tsv:

| Block | Matrix ptr | Template ptr | Aux ptr | Setup site |
|---|---|---|---|---|
| 1 | `0x810CB9A8` | `0x8110B010` | `0x8110EA30` | `0x811DE6C4` |
| 2 | `0x810E11A8` | `0x8110B250` | `0x8110EED0` | `0x811DE668` |
| 3 | `0x810D13A8` | `0x8110B490` | `0x8110EA80` | `0x811DE614` |
| 4 | `0x810E59A8` | `0x8110B6D0` | `0x8110EF10` | `0x811DE4D4` |
| 5 | `0x810EA1A8` | `0x8110B910` | `0x8110EF50` | `0x811DE5C0` |
| 6 | `0x810D6DA8` | `0x8110BB50` | `0x8110EAD0` | `0x811DE56C` |
| 7 | `0x810EE9A8` | `0x8110BD90` | `0x8110EF90` | `0x811DE514` |
| 8 | `0x810DC7A8` | — | `0x8110F298` | `0x811DEB28` |
| 9 | `0x810F31A8` | — | `0x8110F8A8` | `0x811DEA08`/`0x811DEC60` |
| 10 | `0x810F6E38` | — | `0x8110F808` | `0x811DE950` |
| 11 | `0x810F9A10` | — | `0x8110FF20` | `0x811DE8B0` |
| 12 | `0x810FE270` | — | `0x8110FF08` | `0x811DEABC` |
| 13 | `0x810FFCC0` | — | `0x8110FF38` | `0x811DE808` |

Three of the matrix blocks are preceded inline by the ASCII tag `"MEM"` (`0x810CB9A4`,
`0x810F6E32`, `0x8110F9A0C` region) — consistent with a per-class *member* naming scheme, but no
semantic class names exist anywhere in the bank data (**[VERIFIED]**: the only NUL-terminated ASCII
inside `0x81000000..0x81110207` is 323 short tags, none of which is a sign name like "speed" or
"yield").

### 3.3 Matrix data [VERIFIED data, HYPOTHESIS interpretation]

Sample halfwords at `0x810CB9A8`: `06fd 06e9 06bc 06a5 06ab 06b5 069e 0687 ...` — small positive
16-bit values (mean-like), while blocks `0x810DC7A8`, `0x810F31A8`, `0x810F6E38`, `0x810F9A10`,
`0x810FE270`, `0x810FFCC0` mix small and large signed values (e.g. `08bc fc45`, `0d3f 0b21`) —
eigenvector/covariance-like. Distances between consecutive matrix pointers:

| From | Gap (bytes) |
|---|---|
| `0x810CB9A8` | 0x5A00 |
| `0x810D13A8` | 0x5A00 |
| `0x810D6DA8` | 0x5A00 |
| `0x810DC7A8` | 0x4A00 |
| `0x810E11A8` | 0x4800 |
| `0x810E59A8` | 0x4800 |
| `0x810EA1A8` | 0x4800 |
| `0x810EE9A8` | 0x4800 |
| `0x810F31A8` | 0x3C90 |
| `0x810F6E38` | 0x2BD8 |
| `0x810F9A10` | 0x4860 |
| `0x810FE270` | 0x1A50 |

The irregular gaps show the blocks do not have a uniform class-record stride; `N_eig` per class
and the mean/eigenvector/inverse-covariance partition **were not recoverable from data alone** in
this pass. [HYPOTHESIS] the blocks are per-class PCA+QDA members grouped by the bank-index applier
arguments (2, 3, ...), matching the `"MEM"` tags.

### 3.4 Template and auxiliary tables [VERIFIED]

- Templates: `0x240`-byte (576 x u16) records starting `0x8110B010`, stride `0x240`; 7 records
  referenced by the setup code. Values are ~`0x40..0xFF` (pixel domain, unsigned). Example head of
  record 1: `007A 0084 0088 0089 0087 0086 0085 0085 ...`.
- Aux tables `0x8110EA30..0x8110EF90`: ascending u16 pairs
  (`0021 0015 002D 0025 0034 002E ...`), i.e. sorted coordinate/range pairs.
- Aux tables `0x8110F298..0x8110FF38`: small u32 lists (values like
  `{2, 0x26, 0x32, 0x34, 0xC, 0xD, 0xE, 0x1C, 0x37}`) plus embedded BIOS function pointers
  `0x8121E420`/`0x8121E320` — configuration/property lists.
- SRFS "autocode" pair: the SRFS init (`0x8119D0E4..0x8119D190`, error string
  `"autocode for srfs table initialization out of date"` @`0x8110D3D4`) stores the pair
  `{0x81102E08, 0x81028ACC}`. `0x81028ACC` header = `{24, 7, 40, 0x0007FFF9, ...}` (16-bit pair
  data). The SRCS counterpart is at `0x811F3B94` (string `0x8110E84E`).
- At `0x81102E66..0x811036F1` (immediately after the country table): 33 NUL-terminated **sorted
  byte lists** with lengths `17, 23, 27, 33, 35, 39, 41, 43, 47, 49, 51, 51, 53, 55, 56, 55, 54,
  54, 52, 51, 50, 49, 48, 47, 46, 45, 44, 42, 41, 39, 38, 32, 31`, values in `0x18..0x7D`.
  [HYPOTHESIS] per-country or per-threshold valid sign-class ID lists (they are keyed to the SRFS
  table base `0x81102E08`).

### 3.5 Assessment of the brief's "7 banks / class counts 8, 17, 17, 6, 14, 14, 5" [NOT VERIFIED]

- Exhaustive searches of Sec 15 (`0x81000000..0x81110207`) for u32 or u16 sequences
  `{8,17,17,6,14,14,5}`, `{17,17,6}`, `{14,14,5}` found **no match**.
- No header anywhere in Sec 15 carries a 7-entry bank descriptor with those counts.
- The recoverable bank structure is the one in §3.1-3.3: runtime descriptors with a
  bank-index argument, 13 wiring blocks, and per-class "MEM"-tagged matrix data. There is no
  code-proven class count list, and **no class name strings exist** — so per the workstream rules
  no class-ID-to-semantic-name mapping is claimed.
- The Q14 claim is likewise unproven: zero `SHR/SHRU #14` in `0x811B0000..0x811F0000`; all 167
  shift-14 sites are in `0x8111xxxx..0x8122xxxx` (BIOS/lib code). The matrices are 16-bit
  fixed-point, but the Q point must be established by decompiling the classifier MAC loops — a
  concrete open item (§8).

---

## 4. The 245-entry country table and its loader

### 4.1 Table [VERIFIED]

- Region: `0x81101710..0x81102E07`, exactly **245 entries x 0x18 (24) bytes**, zero terminator at
  `0x81102E08`.
- `+0x00` = ISO-3166-1 numeric. All 245 values are unique (`4`=Afghanistan ... `840`=USA,
  `900` last; includes `248` Aaland, `660`, `831`/`832`/`833` Guernsey/Jersey/Isle of Man).
- Order is byte-for-byte the same as the 245 country-name strings at `0x8120DCD8..`
  (strings.tsv; verified for the full first 30 and the general mapping).
- Field distributions over the 245 entries:

| Field | Distinct | Distribution |
|---|---|---|
| `+0x04` | 3 | 0 x204, 1 x40, 2 x1 (only ISO 840 USA) |
| `+0x08` | 3 | 0 x198, 1 x43, 2 x4 (826 GB, 831, 832, 833 — the British Isles) |
| `+0x0C` | 2 | 1 x64, 2 x181 |
| `+0x10` | 1 | 0 for all 245 entries |
| `+0x14` | 8 | 7 x237; 0=Austria(40), 1=Belgium(56), 2=Germany(276), 3=France(250), 4=Italy(380), 5=Lux.(442), 6=Portugal(620)+Spain(724) |

The `+0x14` enum flags exactly the countries with distinct European sign conventions
[VERIFIED values; HYPOTHESIS semantics]. The `+0x08=2` set is exactly the UK Crown dependencies
[VERIFIED values; HYPOTHESIS semantics = UK sign family / left-hand traffic grouping, noting
Japan (392) has `+0x08=1`].

### 4.2 Loader [VERIFIED]

The mission brief's "loader at 0x811B3C44" is inside the loader body `0x811B3B1C..0x811B3CC0`.
It linearly scans the table with an SPLOOP, compares `+0x00` against the wanted ISO code
(argument A6), and on match copies `+0x04` and `+0x0C` into a runtime per-country array:

```text
811b3b78   000b8828 ||^   MVK.S1        0x1710,A0        ; table low half
811b3b88   00408868 ||^   MVKH.S1       0x81100000,A0   ; A0 = 0x81101710
811b3ba0       b473 ||^  MVK.S2        245,B0           ; entry count
811b3bb4   009c6a78           CMPEQ.L1      A3,A7,A1    ; A3 = entry[+0], A7 = wanted ISO
811b3bc0   92000c51 || [!A1]  ADDK.S1       24,A4       ; stride 24
811b3bc8   93007aa9    [!A1]  MVK.S1        0x00f5,A6   ; 245 limit
```

```text
811b3c20   a0082264    [ A2]  LDW.D1T1      *+A2[1],A0    ; entry +0x04
811b3c2c   a01402f4    [ A2]  STW.D2T1      A0,*+B5[0]    ; -> runtime[idx]+8
811b3c34   00086264           LDW.D1T1      *+A2[3],A0    ; entry +0x0C
811b3c3a       0105           STW.D2T1      A0,*B6[0]     ; -> runtime[idx]+4
811b3c44   02088264 ||        LDW.D1T1      *+A2[4],A4    ; entry +0x10  <-- READ
811b3c48       0246           MV.L1         A4,A0
811b3c4a       292a    [ A0]  BNOP.S1       0x811b3c88,1  ; nonzero -> alternate path
```

Findings vs the brief:

- **`+0x10` is read** (branch condition at `0x811B3C44`) but is 0 for all 245 flash entries, so
  the alternate path is unreachable with this image.
- **`+0x14` is never read** by the loader — no `[A2+5]` access exists in the function
  [VERIFIED]. (The `+0x14` value distribution in §4.1 is pure data.)
- If no entry matches, the default ISO **999** (`0x3E7`) is stored (`MVK 0x03e7` @`0x811B3B44`
  and `0x811B3C68`).
- After a match the loader calls `0x811B7018`, which applies the country to the SR banks: it
  compares the new ISO against runtime state `0x80A3A2C4` / `0x80A37290+0x6C` and invokes the
  bank appliers `0x811E3614`, `0x811E36A4`, `0x811E34C0`, `0x811E3760`, `0x811E37EC` — the same
  functions that install the per-bank Sec 15 pointers of §3.1. This is the code path that makes
  the classifier configuration country-dependent.

---

## 5. UART0 and the transport command set

### 5.1 Framing with magic `0xADC0C11A` [VERIFIED]

The magic is composed at two sites:

```text
811f5248   03608d29       MVK.S1        0xffffc11a,A6
811f5258   0356e069 ||    MVKH.S1       0xadc00000,A6   ; A6 = 0xADC0C11A (RX parser)
811f5570   04e08d2b ||    MVK.S2        0xffffc11a,B9
811f5584   04d6e06a ||    MVKH.S2       0xadc00000,B9   ; B9 = 0xADC0C11A (scanner)
```

RX parser `0x811F5240` (called from `0x811EE6F4` inside the UART RX application `0x811EE68C`,
which TSK_UART_RX enters at `0x811EE8B0`):

```text
811f526c       228c           LDBU.D1T1     *A5[1],A0     ; frame bytes [0..3]
...
811f528e       8892 ||        MVK.S1        12,A1
811f5290   0768               CMPEQ.L1      A0,A6,A0      ; == 0xADC0C11A ?
811f52b4   2183e001    [ B0]  SPLOOPW       4             ; XOR checksum loop
811f52c8   000022e0           XOR.S1        A1,A0,A0     ; (init 0xFF, EXTU 24,24)
811f52e0   00290214           LDBU.D1T1     *+A10[8],A0  ; frame[+8] = checksum byte
811f52ea       9469           CMPEQ.L2X     B4,A0,B0      ; computed == stored ?
811f5374   0028a214 ||        LDBU.D1T1     *+A10[5],A0  ; frame[+4..7] as u32
811f539a       0668 ||        CMPEQ.L1      A0,A4,A0     ; == 0xFFFFFFFF (broadcast) ?
811f53a4   c1a92215    [ A0]  LDBU.D1T1     *+A10[9],A3  ; frame[+9] seq counter
811f53b0       7468           CMPEQ.L1X     A3,B0,A0     ; vs DP byte 0x80A57956
```

Frame layout [VERIFIED]:

| Offset | Field |
|---|---|
| `+0x00` | u32 LE magic `0xADC0C11A` |
| `+0x04` | u32 destination; `0xFFFFFFFF` accepted (broadcast) |
| `+0x08` | u8 XOR checksum of the payload region |
| `+0x09` | u8 sequence counter (compared against DP byte `0x80A57956`, DP[3990]) |
| `+0x0A` | u8 peer-counter echo (DP byte `0x80A57955`, DP[3989]) |
| `+0x0B` | u8 payload length (bounds-checked) |
| `+0x0C..` | payload, CRC-protected via wrapper `0x811FB700` (CRC-32C core `0x811FB5E0`, WS4) |

TX builder `0x811F5430..0x811F5560` (called from `0x811EE308` in the TSK_UART_TX application)
fills the same header: `+4..+7 = 0xFFFFFFFF`, `+8` = XOR checksum (SPLOOP at `0x811F5500`),
`+9` = counter echo, `+10..+15` = status bytes from DP (`0, 90, 193, 192, 173` constants at
`0x811F5432..0x811F544E`), then `0x811FB700` CRC over the payload.

Resync scanner `0x811F556C` walks a receive buffer for the magic at any byte offset
(`SPLOOPW 14`, up to `len-3` positions) and returns the offset (or 32).

Buffers and counters [VERIFIED]: TX frame buffer `0x80A55200`, RX staging `0x80A55280`,
alternate RX buffer `0x80A55340`; GIO submit length **128** (`MVK 0x0080,B10` at `0x811EE2F0`
and `0x811EE6B4`); GIO submit helper `0x8121b360`; channel sync semaphore `0x80A563E4`; TX
trigger semaphore `0x80F2B4FC`. Frame counters live at DP words `0x80A57860` (DP[936]),
`0x80A57870` (DP[940]), `0x80A57874` (DP[941]); mode byte `0x80A57884` (DP[3740]). On each
accepted frame the handler toggles test GPIOs in the `0x01C60000` system-module block
(including a write to `0x01C01010`) — this is the factory bench/test link, consistent with the
`"Error: Error from GIO_write for Tests Stop string"` (`0x8110F00E`) and `"Time is %u"`
(`0x8110F170`) strings.

### 5.2 Verdict on the UART command set

**The `0xADC0C11A` UART0 protocol has no command-ID dispatch** [VERIFIED]: the RX path only
validates frames, updates counters and toggles test GPIOs. There is no handler table keyed by a
command byte. Every command-like function in this firmware is dispatched by the **HPI/MSGQ
transport** (message IDs `0x2008`, `0x2010`, `0x3010`, ...), table below. (WS3 reached the same
conclusion for the byte-level UART ring.)

### 5.3 Transport command table `0x8110E250` [VERIFIED]

Stride 12, entry `{u32 msg_id, u32 callback, u32 state_mask}`; dispatcher `0x811F15E0`
(WS4); current state word at DP[1005] = `0x80A57974`.

| ID | Callback | Mask | Action |
|---|---|---|---|
| `0x0000` | `0x811F13F4` | `0x80000004` | echo `0x2222` to `msg[5]`, return 0 |
| `0x0004` | `0x811F13E4` | `0xFFFF0010` | calls `0x811FA6A0` (host-interface sequencer) |
| `0x0104` | `0x811F13C4` | `0xFFFF000C` | shared 3-word handler (see below) |
| `0x0106` | `0x811F13B4` | `0xFFFF0004` | shared 3-word handler |
| `0x0206` | `0x811F13B4` | `0xFFFF0004` | shared 3-word handler |
| `0x0208` | `0x811F13B4` | `0xFFFF0004` | shared 3-word handler |
| `0x1000` | `0x811F13A8` | `0xFFFF0004` | echo `0x2222` |
| `0x1002` | `0x811F1398` | `0xFFFF0004` | echo `0x2222` |
| `0x2008` | `0x811F1368` | `0xFFFF02DC` | `0x811CAE68(msg[8])` + `0x811F5600` (VPBE/param apply, WS3) |
| `0x2010` | `0x811F13B4` | `0xFFFF0004` | shared 3-word handler |
| `0x3000` | `0x811F1358` | `0x80000004` | echo `0x2222` |
| `0x3002` | `0x811F134C` | `0x80000004` | echo `0x2222` |
| `0x3010` | `0x811F1540` | `0x0010000C` | provider dispatch via `0x811F1404` (§7) |
| `0x3012` | `0x811F13B4` | `0x80000004` | shared 3-word handler |
| (fallback) | `0x811F13F4` | `0x00000004` | echo `0x2222` |

Shared 3-word handler `0x811F13B4`: copies `msg[5]`, `msg[6]`, `msg[7]` to
`0x80A56848`/`0x80A5684C`/`0x80A56850`, calls `0x811FA6A0` (reads `0x80A56838`, updates
`0x80A57958` (DP[998]), calls `0x811F69E4`), and echoes `0x2222` to `msg[5]`:

```text
811f13cc   0234242a           MVK.S2        0x6848,B4
811f13d0   024052ea ||        MVKH.S2       0x80a50000,B4   ; B4 = 0x80A56848
811f13d4   001002f6 ||        STW.D2T2      B0,*+B4[0]
811f13f8   00111128           MVK.S1        0x2222,A0       ; echo constant
811f1400       a004           STW.D1T1      A0,*A4[5]
811f13e8   10125812 ||        CALLP.S2      0x811fa6a0,B3
```

`0x3012` (DSP->host, 40 B) is sent by `0x811F1540` after an inbound `0x3010` (WS4).

---

## 6. MEAS_ASP / `0x811ED560`

[VERIFIED] The cinit TSK object for `TSK_MEAS_ASP` resolves to task function **`0x811ED560`**
(name pointer `0x8110E22A` at `0x81211AB0`; fn word at `+0x80`). `0x811ED560` is a short
trampoline: it calls `0x811ECEE0` and `0x811ECFC8` (ROI/MEAS initialization in the ROI task
region) and `0x811ED530` (reads TSCL and enters the `MEASFreezeData` body `0x811FD220` with
`B4 = DP[810]`). The heavy worker remains `0x811E0C54` (hook-table entry `0x80A56DD0 ->
0x80A56DEC`, WS3): McASP init `0x811E0898` (called at `0x811E0DC4`), then the element
registration loop:

```text
811e0de0   3181f6ab || [!B0]  MVK.S2        0x03ed,B3     ; 1005
811e0dec   31bdc2f6    [!B0]  STW.D2T2      B3,*+B15[14]   ; loop bound
811e0f68   3fffd411    [!B0]  B.S1          0x811e0e00    ; loop back
811e0f6c   3181f6ab || [!B0]  MVK.S2        0x03ed,B3
```

Per iteration it builds one 24-byte-stride linked-list node at `ctx+12`
(next pointer at node+4, `ADDK.S2 24,B0` at `0x811E0D8E`) and registers it with:

```text
811e0e04   043fc028 ||        MVK.S1        0x7f80,A8
811e0e10   04408fe9 ||        MVKH.S1       0x811f0000,A8 ; A8 = 0x811F7F80 (pump callback)
811e0e08   1f5f9713           CALLP.S2      0x81190ab8,B3
```

followed by the registrar set `0x8118F580`, `0x8118FFC0` (A6 = XBUF0 = McASP+0x200),
`0x8118F740`, `0x81190188`, `0x8118F460`, `0x8118F34C`, `0x8118FC4C`, `0x81191F4C`.

The registrar `0x81190AB8` uses MEAS record size **48 (0x30) bytes** (`MVK.S1 48,A3` @
`0x81190AE8`) and a per-group capacity of **1005** (`MVK.S1 0x03ed,A3` @`0x81190B18`, compared
against the group count at `[B4+11]`). The per-frame MEAS loop
`0x811F8E10` reads image geometry u16s from `0x809F010C`/`0x809F0304` and u32s from
`0x809F0114`/`0x809F0118`, then re-invokes the registrar set. Freeze/serialize path
(`0x811FD220`/`0x811FC8C6`), CRC32 `0x04C11DB7` and the HPI rings
(`{0x80A58000,0x7FFF},{0x80A68000,0x1FFF},{0x80A64000,0x1FFF},{0x10808000,0xFFF}`) are as
documented in WS3-MEAS.

**Assessment of the brief:** the "1005-entry descriptor table" is not a flat static table of
{virtual address, size, cycle ID}; it is the 1005-iteration registration loop over per-element
linked-list descriptors (24-B nodes) built at runtime from the MEAS context. No static 1005-row
table exists in the image.

---

## 7. `0x3010` providers — complete map

### 7.1 Dispatch [VERIFIED]

`0x3010` handler `0x811F1540` -> `0x811F1404` scans **two** tables:

- Table 1 `0x8110CE60`: 41 entries x 8 B `{callback u32, provider_id u32}`, ids `0x00..0x28`,
  terminator `{0, 0x28}` at `0x8110CFA0`.
- Table 2 `0x8110F208`: ids `0x29..0x2D`, terminator at `0x8110F230`.

```text
811f140c   02673028 ||        MVK.S1        0xffffce60,A4 ; table 1 low
811f1430   02408869 ||        MVKH.S1       0x81100000,A4; A4 = 0x8110CE60
811f1414   01f9042b ||        MVK.S2        0xfffff208,B3; table 2 low
811f1420   01c0886b ||        MVKH.S2       0x81100000,B3; B3 = 0x8110F208
811f1494   02193d41 ||        ADDAW.D1      A6,0x9,A4     ; callback arg data = msg+0x24
811f14e8   00189ec0 ||        ADDAD.D1      A6,0x4,A0     ; validity   = msg+0x20
```

Callbacks receive `A4 = message+0x24` (data) and `B4 = message+0x20` (validity word); nearly all
store `1` to `*B4` on success. The memcpy helper is `0x81200AC0(A4=dest, B4=src, A6=len)`.

### 7.2 The 19-bank main block `0x80A526C0..0x80A52B3B` [VERIFIED]

cinit defaults: 1148 B copied from `0x80A4E730` (init bytes `0x81212E10`) at `0x811E8F98` (WS4).
The 19 providers tile the region **exactly** (28+32+52+72+60+60+120+40+12+12+76+264+32+92+36+88+20+12+40
= 1148), contiguous with no gaps:

| ID | Callback | Dest | Bytes | Style |
|---|---|---|---:|---|
| `0x0F` | `0x811E8EAC` | `0x80A526C0` | 28 | direct |
| `0x0E` | `0x811E8E34` | `0x80A526DC` | 32 | direct |
| `0x0D` | `0x811E8DF4` | `0x80A526FC` | 52 | memcpy |
| `0x0C` | `0x811E8DAC` | `0x80A52730` | 72 | direct |
| `0x0B` | `0x811E8D88` | `0x80A52778` | 60 | direct |
| `0x0A` | `0x811E8D64` | `0x80A527B4` | 60 | memcpy |
| `0x09` | `0x811E8D40` | `0x80A527F0` | 120 | memcpy (night light, WS4) |
| `0x16` | `0x811E8D04` | `0x80A52868` | 40 | direct |
| `0x08` | `0x811E8CE8` | `0x80A52890` | 12 | direct |
| `0x07` | `0x811E8C90` | `0x80A5289C` | 12 | direct |
| `0x06` | `0x811E8E68` | `0x80A528A8` | 76 | memcpy |
| `0x05` | `0x811E8C68` | `0x80A528F4` | 264 | memcpy (AHB/IHC, WS4; `MVK 8,A6; SET A6,8,8` -> 0x108) |
| `0x04` | `0x811E8C34` | `0x80A529FC` | 32 | direct |
| `0x15` | `0x811E8DD0` | `0x80A52A1C` | 92 | memcpy |
| `0x14` | `0x811E8EE0` | `0x80A52A78` | 36 | direct |
| `0x13` | `0x811E8C10` | `0x80A52A9C` | 88 | memcpy |
| `0x12` | `0x811E8E8C` | `0x80A52AF4` | 20 | direct |
| `0x11` | `0x811E8E18` | `0x80A52B08` | 12 | direct |
| `0x20` | `0x811E8CAC` | `0x80A52B14` | 40 | direct (completes the block) |

### 7.3 Getters — dead code [VERIFIED]

The mirror getters `0x811E9070..0x811E9370` (one per bank, e.g. `0x811E90D0` reads
`0x80A528F4`, 264 B) have **zero CALL references and zero data-section pointer references**
(verified by scanning every u32 of the post-cinit DDR/L2 images and the refs.tsv call index).
The only live getters past the block are `0x811E93B0` (`0x80A526B4`, called by the `0x2010`
packer at `0x811F58CC`) and `0x811E93CC` (`0x80A526A0`, signal monitor `0x811BF4C8`). This
confirms WS7's finding: the 1148-B provider block is written by the host but read by **no**
live DSP code.

### 7.4 TSR-area providers (outside the main block) [VERIFIED]

| ID | Callback | Dest | Bytes | Notes |
|---|---|---|---:|---|
| `0x17` | `0x811F17E0` | `0x80A52EFC` | 72 | also, when control==1: `memcpy(0x80A52B3C, 0x80A52EFC, 219*4=876)` and `[0x80A52EA8]=1` — pre-seeds the TSR output table |
| `0x18` | `0x811F1838` | `0x80A52F44` | 20 | direct |
| `0x19` | `0x811F1894` | `0x80A52F58` | 40 | direct |
| `0x1A` | `0x811F1858` | `0x80A52F80` | 40 | direct |
| `0x1B` | `0x811F1980` | `0x80A52FA8` | 60 | memcpy |
| `0x1C` | `0x811F1948` | `0x80A52FE4` | 32 | direct |
| `0x1F` | `0x811F18D0` | `0x80A53004` | 28 | direct |
| `0x25` | `0x811F1760` | `0x80A52EAC` | 12 | validity echo `0x80A52EB8` |
| `0x26` | `0x811F1794` | `0x80A52EBC` | 28 | validity echo `0x80A52ED8` |
| `0x27` | `0x811F1904` | `0x80A52EDC` | 28 | validity echo `0x80A52EF8` |

```text
811f180c   02159e28 ||        MVK.S1        0x2b3c,A4     ; TSR output buffer
811f1810   4702           SHL.S1        A6,0x2,A6     ; 219*4 = 876
811f1820   101e5412           CALLP.S2      0x81200ac0,B3
```

The TSR-defaults restore routine `0x811F19A4` (called from `0x81200CAC`, not a provider)
re-copies 292 B from `0x80A4E60C` to `0x80A52EFC` and clears 960 B at `0x80A52B3C`
(covering the 876-B output table, its valid flag and the three supplemental records).

### 7.5 CALI/geometry providers [VERIFIED]

`0x00`->`0x80A538A8`(+`0x80A538B0` echo), `0x01`->`0x80A53820..2C`, `0x02`->`0x80A538D4`
(focal length, monitor row 26, WS4), `0x03`->`0x80A538DC/E0`, `0x10`->`0x80A53AA8` (196 B,
echo `0x80A53B6C`), `0x1D`->`0x80A53938` (echo `0x80A53A4C`), `0x1E`->`0x80A53948`
(echo `0x80A53A60`), `0x21`->`0x80A538EC` (echo `0x80A5390C`), `0x22`->`0x80A53918`
(echo `0x80A53A2C`), `0x23`->`0x80A539FC` (echo `0x80A53A68`), `0x24`->`0x80A53944`
(echo `0x80A53A5C`), `0x29`->`0x80A538C4..D0`, `0x2A`->`0x80A538B4..C0` (pixel size,
monitor row 27), `0x2B`->`0x80A5626C` (20 B mounting/alignment, WS4), `0x2C`->`0x811F6144`
(not decoded here), `0x2D`->`0x80A526A0` (auto-alignment, WS4).

---

## 8. Open questions / next steps

1. **Classifier math**: decompile the SPLOOP MAC kernels under `0x811DD1F0`/`0x811DD0B0` to fix
   `N_eig`, the mean/eigenvector/inverse-covariance partition of each §3.3 matrix block, and the
   fixed-point radix (the "Q14" claim). Then the class counts per bank can be counted from the
   block boundaries rather than guessed.
2. **Country runtime array**: resolve the base register A12 composition in the loader
   (`MVK 0xffffafd8/MVKH 0x320000` at `0x811B3B1C..0x811B3B28`) to name the runtime
   per-country record array, and trace how `+0x08`/`+0x0C`/`+0x14` values influence bank
   selection in `0x811E3614`-family appliers.
3. **Sorted class lists** (`0x81102E66..0x811036F1`): find the consumer to decide whether they
   are per-country valid-sign lists or threshold curves.
4. **`0x8110E219`/`0x8110E222` task names** and their two remaining `0x60`-B records
   (`{0xA, 0x400}`, `{6, 0x40}`) — likely additional tasks (CCDC/VDINT-related), not decoded here.
5. **UART0 peer**: identify the external device speaking `0xADC0C11A` frames (bench tester);
   the DSP side only responds with counters/GPIO toggles.
