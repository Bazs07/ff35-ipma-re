# WS3-ENC: "MyEncodeBlock" encoder hunt (TMS320DM6437 DSP, F1FT-14F397-BE)

Scope: string cluster 0x8110F170..0x8110F2C4, dispatch tables 0x8110CE60 / 0x8110F0C0 / 0x8110F208 /
0x8110E250, functions 0x811F1220..0x811F1A60, 0x811F6804..0x811F6Bxx, frame builder 0x81173DA4.. / packer 0x81173984.
All addresses verified against `dsp_full.dis` / `refs.tsv` / `dsp_mem.py` (post-cinit image).

## 1. String cluster layout (VERIFIED, hexdump)
```
8110F170 "Time is %u\n"          8110F17C "\nTime is %u\n"
8110F189 "Failed to send the message"
8110F1A4 "*** MEM_redefine: invalid segid (%d), no action!\n"   (K-ref @0x8121A448, MEM_redefine)
8110F1D8..8110F208  48 bytes of 0x00000000  (template struct copied to stack by FDLAlgo 0x8113D240:
                     0x8113D278 MVK 0xfffff1d8,A4 ; 0x8113D28C MVKH 0x8110,A4 ; LDDW *A4[0..5] x6 = 48 B)
8110F208 {0x811D7E00,0x29} {0x811D7DC0,0x2A} {0x811F6164,0x2B} {0x811F6144,0x2C} {0x811E8F54,0x2D}
8110F230 {0x00000000,0x2E}
8110F238 "MyEncodeBlock out of Boundary"
8110F256 "Line Start %d %d"
8110F267 "LDYRDisposer"   (u32-ref'd at 0x80A57888 debug-object name and cinit rec @0x81216A28)
```
So 0x8110F208 is a 5-entry {funcptr, charcode} table for ASCII ')','*','+',',','-', terminated by {0,'.'},
and the "MyEncodeBlock…" string sits immediately after it at 0x8110F208+0x30.

## 2. Reference to "MyEncodeBlock out of Boundary" (0x8110F238) — UNRESOLVED, mechanism narrowed
Exhaustive negative results (VERIFIED):
- refs.tsv K (MVK/MVKH pairs): no 0x8110F238; only 0x8110F1A4(@0x8121A448), 0x8110F1D8(@0x8113D28C),
  0x8110F208(@0x811F1420), 0x8110F170/17C/189(@0x811F9CB8/CE8/DB8), 0x8110F100/F138(@0x811E3AD0/B20),
  0x8110F090/F0C8(@0x811469CC/E8), 0x8110F050(@0x811B13EC), 0x8110F298(@0x811DEB70), 0x8110F2F0(@0x811EB8E4).
- Raw image search at ANY byte alignment for u32 0x8110F238, 0x0010F238, 0x0000F238: zero hits (post-cinit DDR+L2).
- No immediate 0xF238/62008 in any MVK/ADD/ADDK/ADDAW/ADDAD in dsp_full.dis.
=> The pointer is computed as base+index. The only code constructing addresses inside 0x8110F200..0x8110F270
   is the dispatcher 0x811F1404:
```
811f1414  MVK.S2  0xfffff208,B3        ; B3 = 0x8110F208
811f1420  MVKH.S2 0x81100000,B3
811f142e  MV.L2   B3,B5                ; B5 = 0x8110F208
811f146c  [A0] SHL.S2  B0,0x3,B4       ; B4 = idx*8
811f1474  [A0] ADD.L2  B5,B4,B4        ; B4 = 0x8110F208 + idx*8
811f1488  ADDK.S2 -328,B4              ; B4 = 0x8110F0C0 + idx*8   (spans 0x8110F0C0..0x8110F238, idx=47 -> 0x8110F238)
811f14a0  [!A0] LDW.D2T2 *+B4[0],B0    ; next-state value
```
[HYPOTHESIS] the string at 0x8110F238 (= 0x8110F208 + 0x30, idx 47) is the tail/out-of-range slot of this
dispatch table region, consumed by the 0x811F1404 state machine — i.e. "MyEncodeBlock out of Boundary" is the
error text associated with the {funcptr,char} command table at 0x8110F208 when a key is out of the table's bounds.
(Could not find a code path that passes 0x8110F238 as a char* to a print call; it may also be a dead debug string.)

## 3. Dispatcher 0x811F1404 (VERIFIED disassembly)
- Entry: B4 = flag; if B4==0 return (0x811f1410 `[!B0] B 0x811f152c`). Key A5 = *+B14[1005] (DP+1005 = 0x80A57AAC
  state global); if B4!=0, A5 = *(A4+0x18) (0x811f1428 `[B0] LDW *+A6[6],A5`).
- Scan table1 @0x8110CE60 (A1, 0x811f1430): 41 entries of 8 B {handler, key}, keys sequential 0..0x28:
  {0x811D7D88,0},{0x811D7E90,1},...,{0x811F1904,0x27},{0x00000000,0x28}; table ends 0x8110CFA8 (then strings
  "…he HostACTL", "de DspACTL", "RoiBuildRoiList"…). Loop bound 40 (B4=0x28 @0x811f1434); '.'(0x2E) key extends
  bound to 0x178 (0x811f1480-84, 0x811f14c4).
- On match at index B3: next-state = *(0x8110F0C0 + B3*8) (region: 16x 0xFFFFFFFF, then charcodes 0x25,0x27,0x29,
  0x2B,0x2D,0x2F,0x31,0x33,0x34,0x35,0x36,0x3D,0x3E,0x3F x2 at 0x8110F100..0x8110F170, then the {funcptr,char}
  table at 0x8110F208); stored to *+B14[1005] (0x811f1528 `STW B0,*+B14[1005]`); handler = table1[B3].first;
  tail-jump `811f14f4 B.S2X A1` with A4 = arg+0x24 (ADDAW A6,0x9), B4 = arg+0x10 (ADDAD A6,0x4).
- Callers: 0x811F1558 / 0x811F156E inside 0x811F1540; 0x811F6960 (ACTL/UART-RX path, char ring at DP+3597/3599 =
  0x80A5A224/0x80A5A22C read at 0x811f68e8/0x811f6914).

## 4. Host-message dispatch table @0x8110E250 (VERIFIED dump)
12-byte entries {msgcode, handler, flags}:
0x0000→0x811F13F4, 0x0004→0x811F13E4, 0x0104→0x811F13C4, 0x0106/0x0206/0x0208→0x811F13B4, 0x1000→0x811F13A8,
0x1002→0x811F1398, 0x2008→0x811F1368, 0x2010→0x811F13B4, 0x3000→0x811F1358, 0x3002→0x811F134C,
0x3010→0x811F1540, 0x3012→0x811F13B4. Looked up by 0x811F15E0 (scans entries, compares u16, tail-calls handler
via `811f16e2 LDW *B4[1],B0; 811f16e6 BNOP.S2 B0`), called from 0x811F1720. 0x811F1540 (0x3010 handler) calls the
dispatcher 0x811F1404 twice (B4=4 / B4=arg->0x1C) then sends msg 0x3012 back (`811f15a0 MVK 0x3012,B1;
811f15ac STH B1,*+B5[9]; 811f15a8 CALLP 0x8121d2e0` = MSGQ_put).

## 5. Callers of the 5 {funcptr,char} handlers (VERIFIED via refs.tsv / find_callp_refs)
- 0x811F6164 ← CALLP @0x811F5664 ; 0x811F6144 ← CALLP @0x811F5674 — both inside the big 0x2008-msg interpreter
  0x811F5600 (field-dispatch switch calling ~40 handlers in 0x811D9xxx/0x811Exxxx/0x811Fxxxx).
- 0x811E8F54 ← CALLP @0x811E2A04, 0x811E2C5C, 0x811E2CAC (function 0x811E29E8).
- 0x811D7E00, 0x811D7DC0: NO direct CALLP/B — reached only indirectly via the 0x8110F208 table / dispatcher.
- Handler bodies: all are param-copy routines into globals at 0x80A5xxxx, e.g. 0x811D7DC0/0x811D7E00 copy
  arg fields to 0x80A538B4/0x80A538C4/0x80A53A08 (guarded by CMPEQ 1), 0x811F6144/0x811F6164 copy 12 B between
  0x80A56258/0x80A5626C and 0x80A56244/0x80A56280, 0x811E8F54 copies 20 B to 0x80A526A0 + memcpy 124 B.
  => the {funcptr,char} table at 0x8110F208 dispatches host command chars ')','*','+',',','-' to config setters.

## 6. Encoder candidate: 0x2010 frame builder + block packer (HYPOTHESIS, strong disassembly evidence)
- Frame builder: big function starting 0x81173DA4 (prologue `STW B3,*B15--[2]` @0x81173db8, ADDK -608 @0x81173dc0;
  memcpy 0x230 B template from 0x8110BFD0 to stack @0x81173dc8 CALLP 0x811ffde0). Writes frame header consts
  0x10002010 / 0x20101000 / 0x10200010 around 0x81175030-0x81175084 (msg 0x2010 = DSP->host 0x49C-B frame per
  architecture doc); stores counters to DP+654..665 (0x80A57C50..). Entered from pipeline code at
  0x81172604..0x811726B8 and from LDYawRate region 0x811A014C -> 0x81176480.
- Block packer: function 0x81173984, called from the frame builder at 0x81175E20 and 0x81175E70
  (`B.S1 0x81173984` with A4=*B15[24], A6=*B15[40], B6=B13 / B13+2 — i.e. per-block calls with block offsets).
  Body: scans a pointer list with a boundary check (`81173aac LDW *++A12[1],A4; 811739b4 CMPGT A4,A6,A0`,
  max 60 entries @0x81173996), then index math (MPY32/ADDAW, consts 0x964/0x5a4/0x694) and byte packing:
  `81174c50 LDBU *+A18[3],B19; 81174c54 SHL B7,0x8; 81174c66 SHL B6,0x8,B7` + ADDs = little-endian byte assembly;
  delta handling `81174d00 CMPGT -2,A4 / CMPLT 2,A4` + `SHR 7 / SHRU 0x18` (8-bit signed delta extract);
  and PACKL4/LDNDW/STNDW SPLOOP loops @0x81173cc4-0x81173ce0 packing 16-bit lanes to bytes; dst-bounds check
  `81173c70 CMPGTU A19,B9,A0` ("out of Boundary" style: if dst index > dst bound -> early exit 0x81173d8c).
  => consistent with "MyEncodeBlock": encode one block (list of values) into a packed byte stream inside the
  0x2010 frame, with a destination-boundary check.
- Output path: 0x2010 frames are sent to the M32R host over MSGQ/HPI (msg table 0x2010 -> handler 0x811F13B4,
  which stores 3 msg fields to global 0x80A56848 and calls 0x811FA6A0; HPI MMRs 0x01C67018/0x01C6701C/0x01C67830
  touched at 0x811F2166/0x811F2400-0x811F24D4/0x811F4AC8/0x811F4CCC; HPI driver 0x811CA9xx touches 0x01C67064).
  NO references to McASP (0x01D0xxxx) anywhere in the image — McASP is NOT the encoder output.
  UART (0x01C20400) touched only by the UART driver at 0x811F2C0C.

## 7. Unresolved
- No code passes 0x8110F238 ("MyEncodeBlock out of Boundary") or 0x8110F256 ("Line Start %d %d") as a constant or
  u32; only computed table address (0x8110F208+idx*8-328, idx=47) lands exactly on 0x8110F238. Exact print site not found.
- Exact binding of the name "MyEncodeBlock" to 0x81173984 (packer) vs another block writer is inferential.
- Exact trigger timing of the frame builder (which task/event calls 0x81173DA4) not fully traced.
