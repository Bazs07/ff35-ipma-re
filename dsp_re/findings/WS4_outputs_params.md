# WS4 — DSP result frame, lane outputs and host-supplied inputs

[VERIFIED] This is a static analysis of DSP F1FT-14F397-BE and M32R F1FT-14F397-AG. DSP excerpts below are from TI `dsp_full.dis`. M32R excerpts include the original big-endian bytes at flash addresses, with file offset = address − `0x10000`. Offset notation in the frame tables starts at the application payload. Evidence such as `000B0EE4  96 F0 04 9C` refers to those original bytes.

## 1. Message 0x2010

[VERIFIED] `0x811F6804` allocates `0x4C0 = 0x24 + 0x49C` bytes, sets the 16-bit ID at message `+0x12`, and calls `0x811F5894` with `message+0x24`. The M32R dispatch record at `0xD452C` specifies the same payload length and calls `0x145FC`, which adds 36 before calling `0xB0E74`. The M32R parser uses fixed block offsets and fixed copy lengths, and calculates the CRC over `0x49C`. There is no application header before the first Lane Detection word. The outer 36 bytes contain MSGQ/ACTL metadata. The identified slots are queue ID (halfword at `+0x0E`), message ID (halfword at `+0x12`) and the ACTL word at `+0x1C` loaded from DSP DP word 998. Semantics of the other outer header slots were not resolved in this workstream.

```text
811f6836       4b22           SET.S1        A6,10,10,A6
811f6838   104d1412           CALLP.S2      0x8121d0c0,B3
811f6846       a923           SET.S2        B2,13,13,B2
811f6854   02053d41           ADDAW.D1      A1,0x9,A4
811f6864   1ffe0693           CALLP.S2      0x811f5894,B3
811f6868   011122d6 ||        STH.D2T2      B2,*+B4[9]
811f687a       f005           STW.D2T2      B0,*B4[7]
811f6880   104d4c12 ||        CALLP.S2      0x8121d2e0,B3
8121d304       e245           STH.D2T1      A4,*B4[7]
000D452C  20 10 ff ff 00 01 45 fc 04 9c ff ff
000145FE  44 24        addi r4,#36
00014600  FE 02 72 1D  bl 0xB0E74
000B0EE4  96 F0 04 9C  ldi r6,#0x049C
```

[VERIFIED] All nine validity fields occupy full 32-bit words. The host checks for value 1 before updating the corresponding data. The table cites the DSP copy getter and an exact instruction showing the source base, plus the host copy or equivalent stores. The DSP packer invokes the nine getters in the displayed order at `0x811F58A0, 0x811F58AC, 0x811F58C0, 0x811F58CC, 0x811F58D8, 0x811F58E8, 0x811F58F8, 0x811F5910, 0x811F5928`. Type-level gaps within the aggregate copies were not proved reusable.

| Payload data | Size | Valid word | DSP RAM data / valid | Host RAM data / valid | Contents and evidence |
|---|---:|---|---|---|---|
| `+000–08B` | `0x8C` | `+08C` | `80A52610 / 80A5269C` | `82D040 / 82D0CC` | [VERIFIED] Lane Detection/LKA, 35 words. Includes LR pitch at `+010` and blockage at `+07C`. Getter `811E904C` uses `811e9050   0213082a \|\|        MVK.S2        0x2610,B4`. Host `B1938 96 F0 00 8C`, `B1940 E4 82 D0 40`. |
| `+090–3FB` | `0x36C` | `+3FC` | `80A52B3C / 80A52EA8` | `82D3A8 / 82D714` | [VERIFIED] TSR output buffer, count + 8 × `0x6C` records (4 + 8 × 108 = 876). DSP `811f1a78   02159e2a \|\|        MVK.S2        0x2b3c,B4` and `811f1a8c   03184ca0 \|\|        SHL.S1        A6,0x2,A6`, where A6 starts at 219. Host `B28BC 96 F0 03 6C`, `B28C4 E4 82 D3 A8`. Individual TSR-record padding remains unresolved. |
| `+400–40F` | `0x10` | `+410` | `80A526A0 / 80A526B0` | `82D0D0 / 82D0E0` | [VERIFIED] Four automatic alignment words. Signal monitor labels them odometer, pitch, roll and yaw in order (rows `81105340–811053D0`, source `811BF4C8–811BF538`). `811e93d0   02135028 \|\|        MVK.S1        0x26a0,A4`. Host `B19AC 66 14` copies 20 including validity. |
| `+414–41B` | `0x08` | `+41C` | `80A526B4 / 80A526BC` | `82D0E4 / 82D0EC` | [VERIFIED] Alignment result/status pair. `811e93b4   02135a28 \|\|        MVK.S1        0x26b4,A4`; host `B1A1C A0 48 00 A4`, `B1A24 A0 48 00 A8` store at `82D040+0xA4/+0xA8`. |
| `+420–427` | `0x08` | `+428` | `80A53BC8 / 80A53BD0` | `82CB54 / 82CB5C` | [VERIFIED] 2-word status record. `811f7cc0` copies two values and the validity from its argument. At `811BDD04` that argument is built from `[0x8081EB8C], 66, 1`. Getter `811f7eac   021de428 \|\|        MVK.S1        0x3bc8,A4`; host `B0A44 66 0C`, `B0A48 E4 82 CB 54`. Meaning of the first word unresolved. |
| `+42C–433` | `0x08` | `+434` | `80A53BD4 / 80A53BDC` | `82CB60 / 82CB68` | [VERIFIED] 2-word status record, setter `811F7CE8`, getter `811f7ec8   021dea28 \|\|        MVK.S1        0x3bd4,A4`; host `B0A10 66 0C`, `B0A14 E4 82 CB 60`. Active producer and word meanings unresolved. |
| `+438–443` | `0x0C` | `+444` | `80A52EAC / 80A52EB8` | `82D718 / 82D724` | [VERIFIED] 3-word supplemental TSR record identified by host group 22 and initialization provider `0x25`; runtime setter also called by `811BDD34` with three words from `8081EB90`. Individual fields unresolved. `811f19ec   02975628           MVK.S1        0x2eac,A5`; host `B2A04 66 0C`, `B2A08 E4 82 D7 18`. |
| `+448–463` | `0x1C` | `+464` | `80A52EBC / 80A52ED8` | `82D728 / 82D744` | [VERIFIED] 7-word supplemental TSR record, provider `0x26`; runtime setter `811BDD8C` receives seven words from `8081EB9C`. `811f1a14   02175e28 \|\|        MVK.S1        0x2ebc,A4`; host `B2A74 66 1C`, `B2A78 E4 82 D7 28`. Individual fields unresolved. |
| `+468–483` | `0x1C` | `+484` | `80A52EDC / 80A52EF8` | `82D748 / 82D764` | [VERIFIED] 7-word supplemental TSR record, provider `0x27`; read through `811F1B80`. `811f1b84   02176e28 \|\|        MVK.S1        0x2edc,A4`; host `B2AE4 66 1C`, `B2AE8 E4 82 D7 48`. Individual fields unresolved. |

[VERIFIED] Trailer is four words. `+488` comes from DSP `80A568AC`, an echoed host sequence word (incoming `0x2008` payload `+2C8`), checked against the host counter at `0x82CE44`. `+48C` is the inbound marker echo from `80A568B0` (incoming `+2CC`), changing `55AA55AA` to `AA55AA55` on the recognized path. `+490` comes from `80A568B4`, the incoming CRC echo retained if the inbound CRC matches and otherwise set to zero, checked against `0x82CE4C` on the host. `+494` is the outgoing CRC-32C. The DSP zeroes this word, seeds the CRC with 0, processes `0x49C` bytes and writes the result. M32R saves and zeroes that word and recomputes from seed 0. The Castagnoli reflected lookup table starts at `0x81108400` (index 1 is `0xF26B8303`, host mirror at `0xE7278`). The callable DSP wrapper is `0x811FB764` and its core is `0x811FB5E0`. The aligned DSP loop uses the high byte of the loaded word first, matching M32R word order. The CRC is a raw update from seed zero with no final complement shown by these callers.

```text
811f5834   002802f7 ||        STW.D2T2      B0,*+B10[0]
811f583a       0005           STW.D2T1      A0,*B4[0]
811f5854   d59002f4    [!A0]  STW.D2T1      A11,*+B4[0]
811f5858   c69002f5    [ A0]  STW.D2T1      A13,*+B4[0]
811f5960   01d52ae8 ||        MVKH.S1       0xaa550000,A3
811f5978   41a88a75 || [ B1]  STW.D1T1      A3,*+A10[A4]
811f598c   01288a74 ||        STW.D1T1      A2,*+A10[A4]
811f5990   100bbc93           CALLP.S2      0x811fb764,B3
811f5994   00296a77 ||        STW.D1T2      B0,*+A10[A11]
811f59a4   02296a75           STW.D1T1      A4,*+A10[A11]
811fb768   0340886a           MVKH.S2       0x81100000,B6
811fb76e       e81b ||        CALLP.S2      0x811fb5e0,B3
811fb6b0   028f09a0           SHRU.S1       A3,0x18,A5
81108400  00 00 00 00 03 83 6b f2 f7 70 3b e1 f4 f3 50 13
000B0EEC  A0 C9 04 88  ld r0,@(1160,r9)
000B0EF4  81 A9 04 94  add3 r1,r9,#1172
000B0EFA  24 41        st r4,@r1
000B0EFC  FE FF DF 11  bl 0xA8B40
000B0F10  A2 C9 04 8C  ld r2,@(1164,r9)
000B0F18  A2 C9 04 90  ld r2,@(1168,r9)
```

[VERIFIED] **0 unallocated payload bytes.** The nine data lengths sum to `0x468`, the nine validity words use `0x24), and the trailer uses `0x10`, for `0x49C` total. The host dispatch size and parser copies corroborate every interval. A false validity word or a TSR count below 8 can leave occupied data semantically inactive for that update. Internal source-structure padding and spare bit positions have no verified reusable-byte budget here. Supporting boundaries include `811f58aa       4403           SHL.S2        B0,0x2,B0` for `+3FC`, `811f5928   1ff84c13           CALLP.S2      0x811f1b80,B3` for the last block, and `811f5994   00296a77 ||        STW.D1T2      B0,*+A10[A11]` for the final CRC slot.

[VERIFIED] The application send call at `0x811F6880` is the DSP/BIOS queue put to the handle opened by the `HostACTL` name. DP `0x80A569C0 + 868*4 = 0x80A57750`. The remote path in `0x8121D2E0` loads the transport interface and calls through its method at `0x8121D334`. [HYPOTHESIS] The HPI ring described in the shared brief is the remote queue transport. The per-packet HPI ring copy and its runtime byte swapping were not followed from this virtual call.

```text
811fd6e4   0267d628           MVK.S1        0xffffcfac,A4
811fd6e8   103e5413           CALLP.S2      0x8121c980,B3
811fd6f0   1203647f ||        ADDAW.D2      B14,868,B4
811f6874   0203646c           LDW.D2T1      *+B14[868],A4
8121d330   018c8264           LDW.D1T1      *+A3[4],A3
8121d334   000c1362           B.S2X         A3
8110cfac   74736f48           .word 0x74736f48
8110cfb0   4c544341           .word 0x4c544341
```

## 2. Lane pipeline and monitor

[VERIFIED] The per-image lane context base passed by `0x811AEA7C` is `0x8081F298`. The pipeline preserves it in A11. The call runs on the lane image-processing path below `0x811E5E40`; stage calls run once when execution reaches them. A stage can be skipped on error or its explicit gate. These observations establish updates in units of processed frames. A fixed real-time Hz and measured freshness require runtime evidence.

```text
811e5e8c   1f915813           CALLP.S2      0x811ae940,B3
811aea70   03794c2a ||        MVK.S2        0xfffff298,B6
811aea78   034040ea ||        MVKH.S2       0x80810000,B6
811aea7c   df3e8e13    [!A0]  B.S2          0x8114ded0
811aea88       9346 ||        MV.L1X        B6,A4
8114defa       6646           MV.L1         A4,A11
```

[VERIFIED] LR pitch angle is already on the wire. The DSP publisher writes the float at Lane Detection word 4, then the staging copy at `811E8BE0` preserves it as **`0x80A52620`**, frame **`+0x010`**, host **`0x82D050`**. The monitor reads the same word from `811E904C` into stack word 105 with the copy starting at word 101. Descriptor row 30 is selected with `B10+0x5EC`. The monitor tests the float against `0xBEB2B8C2…0x3EB2B8C2` (±0.34906584, ±20° in radians). Its publication path takes stack word 50 from the `0x811B0EEC` getter and passes it through `0x81200A00` before the store. The getter's B12 output reads `0x8081ED94-12*4 = 0x8081ED64`. [HYPOTHESIS] This is the upstream float input for the published angle. The writer near `0x811AEDB4` and the full transform to the published value still need proof. The descriptor range and float comparisons support radians and no integer wire scaling.

```text
811b0f00   01c040e9           MVKH.S1       0x80810000,A3
811b0f18       a1c6 ||        MV.L1         A3,A5
811b0fd0   02158064           LDW.D1T1      *-A5[12],A4
811b0fd8   023002f5           STW.D2T1      A4,*+B12[0]
811e5664   160032ff           ADDAW.D2      B15,50,B12
811e5944   020032ec           LDW.D2T1      *+B15[50],A4
811e5958   10361812 ||        CALLP.S2      0x81200a00,B3
811e5968   022882f4           STW.D2T1      A4,*+B10[4]
811bf484   120065fd ||        ADDAW.D1X     B15,101,A4
811bf48c   0002f628           MVK.S1        0x05ec,A0
811bf490   030069ed           LDW.D2T1      *+B15[105],A6
811bf498   1ffea813           CALLP.S2      0x811be9c0,B3
811052e0   8110a411           .word 0x8110a411
811052e4   beb2b8c2           .word 0xbeb2b8c2
811052ec   3eb2b8c2           .word 0x3eb2b8c2
8110A411  4c 52 20 70 69 74 63 68 20 61 6e 67 6c 65 00
```

[VERIFIED] ApplyTrackedPitch converts signed per-track words at `ctx+0x4CF30+i*0x36D0`, with the two track indices at `ctx+0x6E4F0/+0x6E4F4`. It stores two float intermediates at `ctx+0xE8C38/+0xE8C48` (absolute `0x80907ED0/0x80907EE0`). The conversion normalizes the magnitude by leading zero count, inserts the sign, and uses exponent bias `0x4A000000`, giving a factor `2^-10` for the signed input. A zero input or invalid track follows the zero path. There is optional processing via `0x8116F040` when `ctx+0x894` is nonzero. [HYPOTHESIS] These intermediates are the selected left/right track-pitch values. Their direct identity with the published float is unresolved.

```text
8114f680   03800368           MVKH.S1       0x60000,A7
8114f6b0   02186571 ||        MPYLI.M1      A3,A6,A5:A4
8114f6cc   d200026a    [!A0]  MVKH.S2       0x40000,B4
8114f6d8   01a50068           MVKH.S1       0x4a000000,A3
8114f734   0f800768 ||        MVKH.S1       0xe0000,A31
8114f73c   07fcddc0           SUBAW.D1      A31,0x6,A15
8114f744   01900274           STW.D1T1      A3,*+A4[0]
8114f7b8   02044a2a ||        MVK.S2        0x0894,B4
8114f7e8   020c0275           STW.D1T1      A4,*+A3[0]
8114f8d4   003ef012 ||        B.S2          0x8116f040
```

[VERIFIED] LR blockage is already on the wire as a discrete 32-bit state at Lane Detection word 31, DSP **`0x80A5268C`**, frame **`+0x07C`**, host **`0x82D0BC`**. The publisher at `0x811E5B50–0x811E5B8C` combines two inputs from stack words 34 and 35. The code interprets stack 34 by comparison with zero and stack 35 by equality to 0 or 1. Branches store 0, 1 or 2. The monitor accepts the wider range 0–3. The monitor fetches lane word 31 from stack word 132 and selects row 31 (`B10+0x61C`). The getter at `0x811B0EEC` sources these two inputs from `0x8081F288` and `0x8081ED54` respectively. Exact producer-to-getter links and the enum labels remained unresolved. Update is on the same successful lane publication path as the pitch.

```text
811b0f04   08f9442b ||        MVK.S2        0xfffff288,B17
811b106c   01960064           LDW.D1T1      *-A5[16],A3
811b1074   01a40274           STW.D1T1      A3,*+A9[0]
811b107c   024402e6 ||        LDW.D2T2      *+B17[0],B4
811e5b74   d22be2f7    [!A0]  STW.D2T2      B4,*+B10[31]
811e5b88   41abe2f6 || [ B1]  STW.D2T2      B3,*+B10[31]
811e5b8c   01abe2f4           STW.D2T1      A3,*+B10[31]
811bf4ac   00030e2a           MVK.S2        0x061c,B0
811bf4b0   1ffd9993           CALLP.S2      0x811be16c,B3
811bf4b4   030084ed ||        LDW.D2T1      *+B15[132],A6
81105310   8110a420           .word 0x8110a420
8110531c   00000003           .word 0x00000003
8110A420  4c 52 20 62 6c 6f 63 6b 20 64 65 74 00
```

[VERIFIED] Stage names and source filenames give two different pieces of evidence. The profiler pushes `AutoCalibrate` (`0x8110CE0A`) over the call to `0x811B8560` when `ctx+0x898` is set, then pushes `Blockage` (`0x8110CE18`) over the unconditional call to `0x81128BE0`. The body entered at `0x811B8560` really does include a reachable assertion referencing `LaneDetectionAlgoBlockage.cpp` at `0x8110F417` and writes a 0–2 state at `0x811B97F8–0x811B9880`. Treat the profiler labels as observed call-site labels. [HYPOTHESIS] The first body implements a blockage computation despite its caller's label, and `0x81128BE0` is a wider pipeline stage. Exact context offset of the first body's final state remained unresolved.

```text
8114f488   0fe70528           MVK.S1        0xffffce0a,A31
8114f490   0f044c2a           MVK.S2        0x0898,B30
8114f4b8   0fb48af4           STW.D2T1      A31,*+B13[B4]
8114f4c8   c0d21411    [ A0]  B.S1          0x811b8560
8114f540   0fe70c28           MVK.S1        0xffffce18,A31
8114f578   1fb2d013           CALLP.S2      0x81128be0,B3
811b8614   20025491    [ B0]  B.S1          0x811b98a4
811b98a4   027a0ba9           MVK.S1        0xfffff417,A4
811b98b0   02408869 ||        MVKH.S1       0x81100000,A4
811b9878   219002f4 || [ B0]  STW.D2T1      A3,*+B4[0]
```

[VERIFIED] TrackObstacles calls `0x8112F12C` within the per-image pipeline. It reads per-track records at stride `0x36D0` and reads/writes state via `ctx+0x1DD8`. The source filename at `0x8110FAAA` is independently referenced by a cluster of LDObstacleTracker routines at `0x81176F54–0x8117C698`. [HYPOTHESIS] `ctx+0x1DD8` (`0x80821070`) is tracker control/state. A full obstacle record layout, coordinate units/scales, and links from these records to any of the Lane Detection frame words were not proved.

```text
8114ef68   1fc03993           CALLP.S2      0x8112f12c,B3
8112f254   020eec28           MVK.S1        0x1dd8,A4
8112f2b4   d29002f6    [!A0]  STW.D2T2      B5,*+B4[0]
81176f54   02408868           MVKH.S1       0x81100000,A4
8110FAAA  73 72 63 5c 6b 65 72 6e 65 6c 5c 4c 44 4f 62 73
```

[VERIFIED] The stage profiled as FDLAlgo reaches `0x8113D240` at `0x8114FA88`. A separate `0x8116F040` call is under ApplyTrackedPitch, gated by `ctx+0x894` (`0x8081FB2C`), and has its own reachable FDLAlgo.cpp references. It has multiple output pointers supplied by the caller, including `ctx+0xE8C38` as a stack argument at `0x8114F914` on the shown path. [HYPOTHESIS] FDL lane geometry is retained in context-owned records. Field types/units, a final result base, and specific outbound frame fields were not established. Both paths are per processed image when reached.

```text
8114fa54   0fc08868           MVKH.S1       0x81100000,A31
8114fa74   0fb48af4           STW.D2T1      A31,*+B13[B4]
8114fa88   1fdaf813           CALLP.S2      0x8113d240,B3
8114f8f4   08ade1e1 ||        ADD.S1X       A15,A11,A17
8114f914   08bc62f5 ||        STW.D2T1      A17,*+B15[3]
8116f1cc   0bac6276 ||        STW.D1T2      B23,*+A11[3]
```

[VERIFIED] YawRateEstimation calls `0x811456D8` at `0x8114F2E8` when the pipeline reaches that stage. It uses `ctx+0x089C` as an input, and has DP-backed persistent state, including `DP+4*485 = 0x80A57154` and `DP+4*486 = 0x80A57158`. It seeds single-precision constants `0.3` and `2.6` in guarded setup paths. [HYPOTHESIS] The DP words are estimator state. Final estimated yaw output, physical unit, and correspondence to an outbound lane word remain unresolved. The `CAN yaw rate` and `VDY yaw rate` monitor names describe other source buffers.

```text
8114f2e8   1fec7f13           CALLP.S2      0x811456d8,B3
811456f0   024ccd2a           MVK.S2        0xffff999a,B4
811456f4   021f4cea           MVKH.S2       0x3e990000,B4
81145750   0181e57c           STW.D2T1      A3,*+B14[485]
81145764   0220136a           MVKH.S2       0x40260000,B4
811457b4   0281e67f ||        STW.D2T2      B5,*+B14[486]
81145e10   d2044e2b    [!A0]  MVK.S2        0x089c,B4
```

[VERIFIED] The auto-alignment publication does reach the frame independently of the unresolved kernel-stage naming. The getter at `0x811E93CC` supplies DSP `0x80A526A0/+4/+8/+0xC` (odometer and three float angles as identified by the monitor), `0x80A526B0` (validity), and the separate status block at `0x80A526B4`. These are the four descriptor rows after LR pitch/blockage. `0x811E2BAC` has condition-dependent updates through `0x811E8F54` and `0x811E8F20`. [HYPOTHESIS] The alignment angles use radians based on the identical float acceptance range as LR pitch. The odometer scaling, the rate of accepted calibration updates, and a direct `0x811B8560` to alignment staging lineage are unresolved.

```text
811e2c5c   100c6293           CALLP.S2      0x811e8f54,B3
811e2c64   100c5813           CALLP.S2      0x811e8f20,B3
811e8f54   00108264           LDW.D1T1      *+A4[4],A0
811e8f58   0213502a           MVK.S2        0x26a0,B4
811e8f80   819023f4    [ A1]  STNDW.D2T1    A3:A2,*+B4[1]
811bf4c8   1053e193           CALLP.S2      0x811e93cc,B3
81105340   8110a42d           .word 0x8110a42d
81105370   8110a439           .word 0x8110a439
```

[VERIFIED] The monitor copies 46 × `0x30` descriptors from `0x81104D40` to `0x8081DED0+0x4C = 0x8081DF1C`. Descriptor `+00` is the name pointer, `+04/+0C` are min/max, `+08` is the initialized substitute/current accepted field, `+10` is a time limit (commonly 1,000,000), and `+14…+1B` are four 16-bit diagnostic codes. Verified mutable slots include `+24` last sample and `+28` status. Float and integer paths use `0x811BE9C0` and `0x811BE16C`. The two live sample slots in the descriptor copies are `0x8081E4E0` and `0x8081E510`. The integer check compares raw values; the float check uses float helpers. Diagnostic strings following the name table include `not plausible`, `signal not ok`, `timeout`, `not calibrated`. [HYPOTHESIS] Units of the timeout are microseconds. The table has a verified plausibility/diagnostic role. A direct data-stream connection from the table to MEAS was not identified.

```text
811bdda4   0226a02a           MVK.S2        0x4d40,B4
811bddac       0732 ||        MVK.S1        160,A6
811bddb0   1085a413 ||        CALLP.S2      0x81200ac0,B3
811bddb4   02127d41 ||        ADDAW.D1      A4,0x13,A4
811bddb8   03196b88 ||        SET.S1        A6,11,11,A6
811f9ff0   1f87b892 ||        CALLP.S2      0x811bdda4,B3
811be194   01a92274           STW.D1T1      A3,*+A10[9]
811be1d4   d1a84274 || [!A0]  STW.D1T1      A3,*+A10[2]
811be9e4   05a92274           STW.D1T1      A11,*+A10[9]
811bea0c   02282266 ||        LDW.D1T2      *+A10[1],B4
811bea14   02286267 ||        LDW.D1T2      *+A10[3],B4
811bea4c   d0a94276   [!A0]  STW.D1T2      B1,*+A10[10]
811052f0   000f4240           .word 0x000f4240
811052f4   163f163e           .word 0x163f163e
811052f8   16400000           .word 0x16400000
```

## 3. Parameters and calibration

[VERIFIED] `0x3012` is a small **DSP-to-host continuation/control message**, with a 40-byte allocation and a control word at message `+0x18`. It is sent by `0x811F1540` after processing an inbound `0x3010`. Startup can be initiated by DSP `0x0106` at `0x811F1220`. Host `0x1463C` extracts the `0x3012` control word, and `0x14694` iterates provider callbacks and emits host→DSP `0x3010` records. Each response sets provider ID at message `+0x18`, phase/control at `+0x1C`, validity at `+0x20`, and response data at `+0x24`. DSP uses provider ID and its internal state in `0x811F1404`, then dispatches a callback with data and validity pointers.

```text
811f1248   0600832b ||        MVK.S2        0x0106,B12
811f1574   10576c13 ||        CALLP.S2      0x8121d0c0,B3
811f1580       0b32 ||        MVK.S1        40,A6
811f15a0   0098092b ||        MVK.S2        0x3012,B1
811f15a6       c015           STW.D2T1      A1,*B4[6]
811f15ac   009522d6 ||        STH.D2T2      B1,*+B5[9]
811f14ec   02193d40           ADDAW.D1      A6,0x9,A4
811f14f4   00041362           B.S2X         A1
00014640  A4 C4 00 18  ld r4,@(24,r4)
000147AC  EC 0D 45 74  ld24 12,#0x0D4574
000147BC  95 F0 30 10  ldi r5,#0x3010
0001480C  95 F0 30 10  ldi r5,#0x3010
00014660  A6 40 00 18  st r6,@(24,r0)
00014664  A7 40 00 1C  st r7,@(28,r0)
```

[VERIFIED] The shared brief's statement about `0x8110E250` conflicts with this image. This address **is** the base of the DSP transport receive descriptor table used by `0x811F15E0`. The handler scans with stride 12, compares the low halfword of each row against the incoming message ID, tests the state mask at entry `+0xA`, and branches through the callback at `+4`. The `3010` row at `0x8110E2E0` points to `0x811F1540`, and the `3012` row points to `0x811F13B4`. The separate **provider** tables start at `0x8110CE60` and `0x8110F200`; these have 8-byte records holding callback and provider ID. The monotonic IDs in those latter tables should be interpreted together with the callback pointers.

```text
811f15f4   01f1282a           MVK.S2        0xffffe250,B3
811f15f8   01c0886a           MVKH.S2       0x81100000,B3
811f1600   00018f02           MPYSU.M2      12,B0,B0
811f1634       120d           LDHU.D2T2     *B4[0],B0
811f1638       06e9           CMPEQ.L2      B0,B5,B0
811f16ac       b20d           LDHU.D2T2     *B4[5],B0
811f16e2       300d           LDW.D2T2      *B4[1],B0
811f16e6       006f           BNOP.S2       B0,0
8110E2E0  10 30 00 00 40 15 1f 81 0c 00 10 00 12 30 00 00
8110E2F0  b4 13 1f 81 04 00 00 80 00 00 00 00 f4 13 1f 81
```

[VERIFIED] The M32R provider tables are split, with IDs `0x00…0x27` at `0xD4574` and `0x29…0x2D` at `0xD46BC`. The main loop skips `0x28`. The entry for `0x2B` is at **`0xD46CC`** in the secondary table, containing `0xAD110`. This function copies 20 bytes from M32R RAM `0x82C1BC`. The inverse writer at `0xAD0B8` stores the 20-byte record there and starts NVM operation 40. DSP `0x811F6164` copies the same provider record into **`0x80A5626C`**. The corresponding DSP getter `0x811F62CC` feeds monitor rows 23–25, so the first three words are CALI pitch, roll, yaw (float), with word 3 context/quality and word 4 used as validity. The companion position getter `0x811F62AC` feeds CALI X/Y/Z from words 2/1/0 of `0x80A56258`.

```text
000147E4  EC 0D 46 BC  ld24 12,#0x0D46BC
000147E8  80 A0 FE B8  add3 r0,r0,#-328
000D46CC  00 0a d1 10 00 00 00 2b
000AD11C  66 14        ldi r6,#20
000AD120  E5 82 C1 BC  ld24 5,#0x82C1BC
000AD0CC  E4 82 C1 BC  ld24 4,#0x82C1BC
000AD0D4  64 28        ldi r4,#40
8110F218  64 61 1f 81 2b 00 00 00 44 61 1f 81 2c 00 00 00
811f6170   02313628           MVK.S1        0x626c,A4
811f6178       8214           STW.D1T1      A1,*A4[4]
811f62d0   02313628 ||        MVK.S1        0x626c,A4
811bf364   106ded93           CALLP.S2      0x811f62cc,B3
811bf374   03005eec           LDW.D2T1      *+B15[94],A6
811bf2e0   106df993           CALLP.S2      0x811f62ac,B3
811bf2f4   03005bec           LDW.D2T1      *+B15[91],A6
```

[VERIFIED] CALI focal length and pixel size are separate from the NVM orientation record. Monitor focal-length row 26 comes from `80A538D4` via `0x811D83F0`. Pixel-size row 27 comes from `80A538B4` via `0x811D82A4` and that buffer has its own setter at `0x811D7DC0`. The monitor also reads CALI principal-axis X/Y separately via `0x811D8274`. [VERIFIED] The 20-byte record at provider `0x2B` has no lane-tuning array. [HYPOTHESIS] Lane tuning can still enter via other host-backed providers. There are several sizeable host blocks (for example provider 5 has 264 bytes, copied from the host parameter image, and provider 9 has 120 bytes). Their entire field map and influence on Canny/FDL/Blockage were not established. Therefore the whole `0x3010` stream cannot be described as camera geometry alone or as DSP-only tuning.

```text
811bf3e4   10320213 ||        CALLP.S2      0x811d83f0,B3
811bf40c   1031d493           CALLP.S2      0x811d82a4,B3
811bf434   1031ca93           CALLP.S2      0x811d8274,B3
811d83f4   021c6a28 ||        MVK.S1        0x38d4,A4
811d82a8   021c5a28 ||        MVK.S1        0x38b4,A4
811d7dc4   029c5a2a           MVK.S2        0x38b4,B5
000B1B34  96 F0 01 08  ldi r6,#0x0108
000B1B3C  85 A0 02 34  add3 r5,r0,#564
000B1BC4  66 78        ldi r6,#120
```

[VERIFIED] The `LaneDetectionParam.cpp` class is a DSP type with state transitions. `0x811E8640` sets the state word to 1 if it was zero. `0x811E83A8` checks for state 1, writes the passed arguments into the object, and sets state 2. Several accessors at `0x811E869C–0x811E8AE6` then read subsets of the object. The caller in `0x811B0670` receives a populated argument list from `0x811E5CFC` and ultimately calls the initializer. These routines establish how the object is populated. The object fields and their upstream providers are only partially decoded.

```text
811e8648   027cdfa9 ||        MVK.S1        0xfffff9bf,A4
811e8668   d28c0277 || [!A0]  STW.D1T2      B5,*+A3[0]
811e8428   00242a58           CMPEQ.L1      1,A9,A0
811e852c   0208a35a           MVK.L2        2,B4
811e8530   02340276           STW.D1T2      B4,*+A13[0]
811e853c   0534c276           STW.D1T2      B10,*+A13[6]
811b0a90   106f2513           CALLP.S2      0x811e83a8,B3
811e5dec   1f951212 ||        CALLP.S2      0x811b0670,B3
```

[VERIFIED] Default banks are initialized through a `.cinit` record at **`0x81212A60`**, destination `0x80A4E388`, length `0x824`. The code copies 292 bytes from `0x80A4E60C` (initializer bytes start at `0x81212CEC`) to `0x80A52EFC` at `0x811F19A4`. It copies 1,148 bytes from `0x80A4E730` (initializer bytes at `0x81212E10`) to `0x80A526C0` at `0x811E8F98`. These are mutable message/staging banks. The provider setters above show that registration data can replace particular subrecords after startup. Example default words are below. Meaning beyond the identified subrecords is unresolved.

| Initializer byte address | Initial RAM → live copy | Raw words, in increasing address |
|---|---|---|
| `81212CEC` | `80A4E60C → 80A52EFC` | [VERIFIED] `00001F40 000000C8 3DCCCCCD 3E800000` (8000, 200, 0.1f, 0.25f if interpreted accordingly). |
| `81212E10` | `80A4E730 → 80A526C0` | [VERIFIED] `3E19999A 3FC00000 40E9999A 3F000000` (0.15f, 1.5f, 7.3f, 0.5f). |
| `81212E4C` | `80A4E76C → 80A526FC` | [VERIFIED] `3F000000 3F000000 42AA0000 42C80000` (0.5f, 0.5f, 85.0f, 100.0f). Same live start is overwritten by provider `0x0D` at `0x811E8DF4`. |

```text
811f19a8   0273062a           MVK.S2        0xffffe60c,B4
811f19b4   0240526a ||        MVKH.S2       0x80a40000,B4
811f19c2       0b22 ||        SET.S1        A6,8,8,A6
811e8fa0   0273982b ||        MVK.S2        0xffffe730,B4
811e8fa4   02136028           MVK.S1        0x26c0,A4
811e8fb0       4b22 ||        SET.S1        A6,10,10,A6
80A4E60C  40 1f 00 00 c8 00 00 00 cd cc cc 3d 00 00 80 3e
80A4E730  9a 99 19 3e 00 00 c0 3f 9a 99 e9 40 00 00 00 3f
80A4E76C  00 00 00 3f 00 00 00 3f 00 00 aa 42 00 00 c8 42
```

[VERIFIED] The blockage implementation uses embedded code immediates for `35.0f` (`0x811B8C84`, `0x811B8CEC`), `16000` (`0x811B8CA8`, `0x811B8CD8`), and another comparison against `15.0f` with context float `ctx+0xA88` at `0x811B8EA0–0x811B8EB4`. These specific immediate operands are compile-time thresholds on the observed paths. They have no RAM parameter load at the point of use. [HYPOTHESIS] The 35.0 and 15.0 tests are operating-condition thresholds and 16000 is a cap or reset for an integer accumulator. Full physical meaning was not established.

```text
811b8c84   0221066a           MVKH.S2       0x420c0000,B4
811b8ca8   021f402a           MVK.S2        0x3e80,B4
811b8cd8   321f402a || [!B0]  MVK.S2        0x3e80,B4
811b8ce0   323402f6 || [!B0]  STW.D2T2      B4,*+B13[0]
811b8cec   0221066a           MVKH.S2       0x420c0000,B4
811b8cf4   108e9412 ||        CALLP.S2      0x81200180,B3
811b8ea0   01854429           MVK.S1        0x0a88,A3
811b8eac   0220b86a ||        MVKH.S2       0x41700000,B4
811b8eb4   020c0264 ||        LDW.D1T1      *+A3[0],A4
```

[VERIFIED] The preprocessing threshold stage is `0x81161F80`. Canny calls `0x8115FB24`, which can enter `0x8115D344`, and a separate Canny path calls `0x8115FE24` when `ctx+0x890` is set. [HYPOTHESIS] The working buffer/region selection at `ctx+0x768/+0x76C` is part of Canny setup. The values are used in address arithmetic, so they cannot be labeled hysteresis thresholds from these instructions. The requested Canny high/low threshold settings and the object bases for the suggested FDL `+0x54` and Blockage `+0x58` parameter blocks were not verified. A `0x54` or `0x58` immediate alone does not identify a field.

```text
8114ec60   112ff012           CALLP.S2      0x81161f80,B3
8114ecf8   1021c893           CALLP.S2      0x8115fb24,B3
8114ed04   01844828 ||        MVK.S1        0x0890,A3
8114ed20   c0222091    [ A0]  B.S1          0x8115fe24
8115fb28   0203b42b ||        MVK.S2        0x0768,B4
8115fb34   0283b62b ||        MVK.S2        0x076c,B5
8115fbc8   0ffaf090           B.S1          0x8115d344
8115fbcc   01fc8800           MPY32.M1      A4,A31,A3
```
