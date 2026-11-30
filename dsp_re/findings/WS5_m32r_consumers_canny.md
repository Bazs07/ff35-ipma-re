# WS5 — M32R lane-block consumers and DSP edge thresholds

Scope is stock F1FT-14F397-AG (M32R, big-endian, flash base 0x10000) and F1FT-14F397-BE (C64x+ DSP, little-endian). Host excerpts are from the stock bytes decoded with the existing GNU opcode-table disassembler in PSMC, checked against `tools/m32r_emu/src/cpu.rs` for slot and local instruction semantics. DSP excerpts use the TI `dsp_full.dis` listing. No firmware images were modified.

## A. Lane-block ingress and cross-reference inventory

[VERIFIED] In the word-aligned LD24 scan of the complete AG image, the five base materializations are `B1888`, `B1940`, `B1974`, `B1A04` and `B1C84`. The only additional LD24 into `82D040–82D0CF` is `82D0CC` at `B1948` and `B1980`. An all-byte scan found no aligned big-endian pointer into the lane block. The only unaligned lane-range hit, `B1DDD = 00 82 D0 64`, crosses two instructions. The three image occurrences of `seth #0x82` are checked separately below. The scan script is `work/WS5/host_scan.py`.

[VERIFIED] `B187C` initializes the lane and adjacent alignment state, `B1920` publishes the copy from message 0x2010, and `B19F8` uses the lane base to **write** only the adjacent alignment words at offsets A4/A8/AC. The reader `B195C` copies all 0x8C bytes to argument r4 and writes validity to *r5, in critical section 21. Its direct calls are at `3A970`, `443A0` and `A5BA8`. The whole-block copy physically reads LR pitch and LR blockage. The downstream field-level question is addressed separately below.

```text
0x000B1888  e8 82 d0 40  ld24 r8,#0x82D040
0x000B1938  96 f0 00 8c  ldi16 r6,#0x8C
0x000B1940  e4 82 d0 40  ld24 r4,#0x82D040
0x000B1948  e0 82 d0 cc  ld24 r0,#0x82D0CC
0x000B1968  fe ff 68 21  bl.l 0x0008B9EC
0x000B1974  e5 82 d0 40  ld24 r5,#0x82D040
0x000B1978  fe 00 83 e9  bl.l 0x000D291C
0x000B1980  e0 82 d0 cc  ld24 r0,#0x82D0CC
0x000B1984  20 c0 20 49  ld r0,@r0 -> st r0,@r9
0x000B1A04  e8 82 d0 40  ld24 r8,#0x82D040
0x000B1A1C  a0 48 00 a4  st r0,@(0xA4,r8)
0x000B1C84  e5 82 d0 40  ld24 r5,#0x82D040
```

### Field-use matrix

[VERIFIED] Each row uses the lane-relative offset at the left. The load addresses are from the three `B195C` consumers, whose local copies start at `sp+24`, `sp+134`, and `sp+0C`, respectively. `B195C` also delivers the separate validity word to each caller. Width of all listed field loads is 32 bits.

| Lane offsets | Lane-side/LKA processing (`3A948`) | LDW/diagnostic preparation (`44388`) | Lane-model input adapter (`A5B94`) |
|---|---|---|---|
| 00, 04 | 00 `3AA74` | 00 `443D0`, 04 `443B8` | 00 `A5BB8` |
| 10 (LR pitch) | — | — | — |
| 10–2B, excluding 10 | — | 14 `4443C`, 20 `44404` | — |
| 2C, 30, 34 | 2C `3AA70` | 2C `443E8` | 2C `A5BC0`, 30 `A5BC8`, 34 `A5BD0` |
| 3C, 40, 44, 48, 4C | 3C `3AA68`, 40 `3AA64`, 48 `3AA6C` | 3C `44450`, 40 `44460`, 48 `44470`, 4C `4448C` | 48 `A5BD8`, 4C `A5C08` |
| 50, 54, 58, 5C, 60, 64, 68, 6C | — | — | 50 `A5BE0`, 54 `A5BE8`, 58 `A5BF0`, 5C `A5BF8`, 60 `A5C34`, 64 `A5C64`, 68 `A5C90`, 6C `A5CB0` |
| 70, 74, 78 | — | 70 `444D4`, 74 `44524`, 78 `445F4` | 70 `A5CD4`, 74 `A5D34`, 78 `A5D90` |
| 7C (LR blockage) | — | `44570` | — |
| 88 | — | — | `A5C00` |
| 8C (validity) | `3AA5C`, `3AA8C` | `443A8` | `A5BB0` |

[VERIFIED] `3A948` feeds the lane-assist state processing at `3AC7C → 3C0B0`. The same scheduler calls `3AD44`, which publishes lane state via `ADB20`. The getter at `ADAF8` reads `82C6A4` for `250D0` and the stock HS 0x298 lane signals, so the frame contains derived lane-assist results. Its dedicated signal offsets and input selection exclude the pitch and blockage words in the traced path. `A5B94` writes a selected and re-encoded lane record at `82A464` via `99E18`. The same wrapper gives that record to the workers at `96310` and `9A280`. The exact vehicle-level roles of all the fields within the second lane-model chain were not resolved.

```text
0x0003AA68  a0 cf 00 60  ld r0,@(0x60,sp)
0x0003AA70  a5 cf 00 50  ld r5,@(0x50,sp)
0x0003AD18  fe 00 04 e6  bl.l 0x0003C0B0
0x0003ADEC  fe 01 cb 4d  bl.l 0x000ADB20
0x000ADB08  e5 82 c6 a4  ld24 r5,#0x82C6A4
0x000251E0  fe 02 22 46  bl.l 0x000ADAF8
0x000A5BD8  a1 cf 00 54  ld r1,@(0x54,sp)
0x00099E14  e4 82 a4 64  ld24 r4,#0x82A464
0x00099E18  fe 00 2f 5f  bl.l 0x000A5B94
0x00099E88  fe ff f1 22  bl.l 0x00096310
0x0009A150  fe 00 00 4c  bl.l 0x0009A280
```

[VERIFIED] The fourth read path is whole-record measurement output, `A8010 → AF2F0 → B1C7C → 83088 → 828D4`. At `E87F4`, class `800A` and length `B0` describe the lane plus alignment RAM. With the capture enabled and space available, `82AA0/82AA4` copies that span consecutively into the capture buffer addressed through `821618`. This path includes pitch, blockage, validity and the adjacent alignment state. Capture transport beyond the buffer and production availability were not verified.

```text
0x000AF310  fe 00 0a 5b  bl.l 0x000B1C7C
0x000B1C80  e4 0e 87 f4  ld24 r4,#0xE87F4
0x000B1C84  e5 82 d0 40  ld24 r5,#0x82D040
000E87F4 80 0a 70 00 00 00 00 b0 8b 00 00 00 80
0x00082908  a4 cc 00 04  ld r4,@(0x4,r12)
0x00082910  64 06 1a 80  ldi8 r4,#6 -> mv r10,r0
0x00082AA0  2a 40 2a e8  st r10,@r0 -> ld r10,@r8+
0x00082AA4  2a 41 f0 00  st r10,@r1 || nop
```

[VERIFIED] The other `seth #0x82` candidates form `82C024` (`AB768/AB76C`), `82FFFC` (`D2464/D2468`) and `82FFF4` (`D2478/D247C`). The `B1DDD` hit joins the branch at `B1DDC` to the instruction starting at `B1DE0`. The neighboring `82D000` hit at `67AD6` likewise joins instructions (`67AD4 A0 9C 00 82`, `67AD8 D0 00 48 00`). No address-taken occurrence of the shared getter `000B195C` was found in the complete image. Arbitrary computed references without a lane-range literal cannot be excluded by these scans.

### Stock blockage, DTC and UDS

[VERIFIED] `44388` reads LR blockage at `44570` from `sp+134+7C` after testing the block-valid word. The decoded state becomes a pair at `82C124/82C125` via `ACACC`; `82C128` stores its validity. For state 0 or 1 the pair is (0,0), for 2 it is (0,1), and the handler reserves (1,1) for 3. The scheduled diagnostic path `141AC → 12898 → ACB14` reads the second byte, converts it to a boolean, and calls the DTC event updater `2CD04` with event `1E1E`. This establishes that stock blockage state 2 drives the diagnostic event. The SAE/display name and the exact wire DTC suffix were not established. The event table selector has group 15 and slot 30, with 10-byte record `D8778`.

```text
0x00044570  a2 cf 01 b0  ld r2,@(0x1B0,sp)
0x000445B8  62 01 f0 00  ldi8 r2,#1 || nop
0x000445BC  a4 0f 01 29  stb r4,@(0x129,sp)
0x000445C0  a2 0f 01 28  stb r2,@(0x128,sp)
0x000445F0  fe 01 a1 37  bl.l 0x000ACACC
0x000ACAF0  a0 08 00 48  stb r0,@(0x48,r8)
0x000ACAF8  a0 08 00 49  stb r0,@(0x49,r8)
0x000ACB24  e5 82 c1 24  ld24 r5,#0x82C124
0x000128AC  fe 02 68 9a  bl.l 0x000ACB14
0x000128F0  a0 99 00 01  ldub r0,@(0x1,r9)
0x00012900  94 f0 1e 1e  ldi16 r4,#0x1E1E
0x00012904  fe 00 69 00  bl.l 0x0002CD04
0x0002CB38  e1 0d 65 74  ld24 r1,#0xD6574
000D8778 02 ff 00 07 0a 01 00 ff 01 20
```

[VERIFIED] A separate consumer at `7B358` reads the same pair and maps it to status `0`, `4` or `6` at `8193F0` when the pair is valid. It is in the `25564 → 7CB74` periodic path. No standard frame bit was confirmed to carry that word. The stock 0x298 TX producer uses signal IDs 70–81 and the independent `ADAF8` lane-status getter. The stock direct CAN TX config at `D4D26` contains `70E, 63E, 298, 1B5, 0A5`, with `298` at `D4D32`. There is no 0x3D3 entry in this TX config. The stock 0x298 path above has no field-specific pitch or blockage read.

[VERIFIED] Service 0x22 has 58 sorted rows at `DA238–DA5D7`. Dispatcher `3808C/38090` calls row+0xC. None of the traced lane mailbox readers is a DID callback. No stock 0x22 DID carrying LR pitch, raw LR blockage, or another verified field from `82D040–82D0CF` was identified. The three 0x22 DIDs that may look similar expose different data, including `41BB → 3319C → B1A40` (copy from adjacent `82D0E4`), `FD06 → 34110` (online calibration record) and `FD09 → 34268` (one constant zero byte in this image). The blockage event update belongs to the DTC machinery. Deferred diagnostics and arbitrary intermediate aliases remain static-analysis limits.

```text
0x00037904  63 39 65 00  ldi8 r3,#57 -> ldi8 r5,#0
0x00037918  e1 0d a2 38  ld24 r1,#0xDA238
0x0003808C  a0 c1 00 0c  ld r0,@(0xC,r1)
0x00038090  14 89 1e c0  mv r4,r9 -> jl r0
0x000331A8  fe 01 fa 26  bl.l 0x000B1A40
0x000B1A50  e5 82 d0 e4  ld24 r5,#0x82D0E4
000DA438 fd 09 00 01 5e 00 00 00 f0 00 00 00 00 03 42 68
0x00034268  2e 7f 61 00  st lr,@-sp -> ldi8 r1,#0
```

## B. Host-only telemetry proposal

[VERIFIED] The stock flash range `1013C–101FF` is 196 consecutive bytes of `FF` (raw image offsets `13C–1FF`). The preceding word at `10138` is `00 08 c5 b0`, and BootNfo starts immediately afterward at `10200`. This verifies the physical fill in the stock AG image. The separate Tier 0 0x298 patch in the repository uses this same space and hook site.

```text
00010130 00 08 c5 b0 00 08 c5 b0 00 08 c5 b0 ff ff ff ff
000101F0 ff ff ff ff ff ff ff ff ff ff ff ff ff ff ff ff
00010200 42 6f 6f 74 4e 66 6f 00 00 7c 63 14 aa 5a a5 55
00010220 00 0f 4e 37 0c bc 60 c1 43 53 46 32
```

### Preferred bench readout through DID FD09

[HYPOTHESIS] Repurpose the existing FD09 read row as a bench interface. Its stock one-byte lane-assist switch response is replaced by the telemetry response, so existing FD09 clients need a new decoder. The unchanged DID ID keeps the row sorted. A new row after FD24 cannot be appended in place because `DA5D8` starts other populated descriptors. The fixed upper search bound and not-found sentinel are at `37904` and `37948`.

| Stock flash site | Description |
|---|---|
| `DA43A` (raw offset `CA43A`) | Existing response length `00 01` becomes `00 0C`. Length lookup is `378B0`. |
| `DA444` (raw offset `CA444`) | Existing callback `00 03 42 68` becomes the pointer `00 01 01 3C`. Preserve the row DID and its access bytes. |
| `1013C` | New callback entry. Accept the service context in r4, with output byte pointer at `[r4+8]` and actual length at `[r4+0C]` as in `34268`. |

[HYPOTHESIS] Implementation contract for the cave callback. Save LR and r8, keep the service context in r8, allocate a word-aligned `0x9C`-byte stack frame, and invoke `B195C(sp,sp+0x8C)`. Build three aligned words at `sp+0x90`: raw pitch bits from snapshot `+10`, raw blockage from `+7C`, and raw validity from `+8C`. Call stock `D291C(out,sp+0x90,12)`, whose byte path permits an unaligned UDS destination. Store halfword length 12 at context `+0x0C`, restore stack and saved registers, and tail-branch to `372F8` with r4 holding the context. The positive response is `62 FD 09 | BE binary32 radians | BE u32 blockage | BE u32 validity`. Validity 1 marks usable data. The values can be stale when validity differs from 1, since `B1920` retains the last data in that case. The stock snapshot lock keeps the words from the same copy. The sequence fits in substantially fewer than 196 bytes using the stock helper calls and 32-bit loads/stores.

```text
000DA438 fd 09 00 01 5e 00 00 00 f0 00 00 00 00 03 42 68
000DA5D8 4e 00 00 00 f0 00 00 00 2e 00 00 00 f0 00 00 00
0x000378B0  a0 b4 00 02  lduh r0,@(0x2,r4)
0x0003426C  a0 c4 00 08  ld r0,@(0x8,r4)
0x00034274  a0 24 00 0c  sth r0,@(0xC,r4)
0x00034278  fe 00 0c 20  bl.l 0x000372F8
0x000D2958  21 85 45 01  ldb r1,@r5 -> addi r5,#1
```

### Optional HS 0x298 telemetry

[VERIFIED] The real 0x298 TX PDU starts at `807C44`. `25524` installs the config `D5058` through `25AC8 → 29254`. Config `+A8` points to `D5C24`, whose slot 0 contains length 8 and base-relative offset `A8`. `28E14/28E18/28E1C` adds it to `807B9C`. Config `+EC` points to `D5CEC`, whose slot 0 is callback index 1, resolving to `D4F28 → 24650 → 250D0`. The driver mapping at `D60F4` sends slot 0 via CanIf row 2, with CAN ID `0298` in `D4D32`. The two sibling COM slots map to `1B5` and `0A5`. For signal IDs 70–81 all the D521A-table bit-start bytes are at least 0x19, so these writes begin in b3 or later. `8079C4` is scalar signal staging. A store there after `25488` would miss the queued PDU.

```text
000D5100 00 0d 5c 24
000D5144 00 0d 5c ec
000D5C24 00 08 00 a8 00 00 00 08 00 b0 00 08 00 08 00 b8
000D5CEC 00 01 00 03 00 02
000D4F24 00 00 00 00 00 02 46 50 00 02 46 60 00 02 46 70
000D60F4 00 ff 00 02 00 ff 00 03 00 ff 00 04
000D4D32 02 98 00 02 08 01 01 b5 00 01 08 01 00 a5 00 00
0x00028E14  e5 80 7b 9c  ld24 r5,#0x807B9C
0x00028E18  a4 b4 00 02  lduh r4,@(0x2,r4)
0x00028E1C  04 a5 f0 00  add r4,r5 || nop
0x00028E50  a5 cf 00 0c  ld r5,@(0xC,sp)
0x00028E54  20 c0 1e c0  ld r0,@r0 -> jl r0
0x00028E6C  fe 00 06 9b  bl.l 0x0002A8D8
0x00024654  fe 00 02 9f  bl.l 0x000250D0
0x00025480  e0 80 79 c4  ld24 r0,#0x8079C4
0x00025488  fe 00 13 26  bl.l 0x0002A120
```

[HYPOTHESIS] Alternate cave use for a dedicated bench build. Redirect the call word at `24654` (raw offset `14654`) to `bl.l 1013C` (relative word displacement `FFAEBA`). Save LR and the incoming PDU pointer r5, invoke stock `250D0`, then write the telemetry to the saved PDU. Restore LR and return to `24658`; the stock wrapper returns 1 and the caller queues the populated buffer. The same PDU-pointer argument is passed by the alternate dispatch at `2A0D4/2A0D8`. Use a coherent read of the three aligned words under critical section 21, following `B195C`, without needing its full stack snapshot. For one candidate wire format, encode pitch as signed 12-bit centidegrees, clamped to ±2000 with `0x800` for invalid data. Put the upper six bits in b0[7:2] and the lower six in b2[7:2]. Put blockage 0–2 or invalid value 3 in b2[1:0]. This keeps the HCM-read 10-bit field b0[1:0]:b1 at the stock value and retains b3–b7. Verify the stub size, encoding and frame trace before using this option. UDS needs no float conversion, preserves raw data, and avoids changing CAN payloads. The two proposals use the same cave independently.

### Required integrity writes

[VERIFIED] A stock read-only run of the existing `verify-exe` command against the OEM VBF and extracted AG block passed all four layers and confirmed payload equality. Recalculate in the order shown, with big-endian binary words and ASCII hexadecimal for the file checksum. The DSP image does not change for either proposal.

| Order | Location | Covered bytes and stock result |
|---|---|---|
| 1 | Flash `F4E30` (raw `E4E30`, VBF `E52E1`) | Final-complement reflected CRC-32C, polynomial `82F63B78`, seed `FFFFFFFF`, flash `[10000,10224) + [10228,F4E30)`. Stock `46C3AE4E`. |
| 2 | Flash `10224` (raw `224`, VBF `6D5`) | IEEE/zlib CRC-32 over the complete `E4E38`-byte AG payload excluding raw `[224,228)`. Stock `0CBC60C1`. |
| 3 | VBF `E52E9` | CRC-16/CCITT-FALSE of the final payload. Stock `564A`. |
| 4 | VBF `49D` | ASCII `file_checksum`, IEEE/zlib CRC-32 over VBF `[4A9,EOF)`, including block wrapper and updated CRC16. Stock `A07D1048`. |

```text
000F4E2C b0 f0 ff ff 46 c3 ae 4e b0 f0 ff ff
L0 crc32c tail    block[0xE4E30] (flash 0x000F4E30)        stored=0x46C3AE4E computed=0x46C3AE4E OK
L1 BootNfo crc32  block[0x00224] (flash 0x00010224)        stored=0x0CBC60C1 computed=0x0CBC60C1 OK
L2 VBF block crc16 vbf[0xE52E9] (block 0x00010000 len 0xE4E38) stored=0x564A computed=0x564A OK
L3 VBF file_checksum vbf[0x0049D] = crc32(vbf[0x004A9..EOF]) stored=0xA07D1048 computed=0xA07D1048 OK
```

## C. DSP preprocessing, threshold and edge stages

[VERIFIED] The profiling strings and entry calls are Preprocess `81160D00`, Threshold `81161F80`, Canny `8115FB24`, Extract `8115BA90` and Group `81122878`. The `8115FE24` call is **additional** after successful `8115FB24` when `ctx+890` is nonzero. The first call is issued before checking the gate. Both receive the lane context `8081F298` (A11 in the caller).

```text
8114ebc8   10242813           CALLP.S2      0x81160d00,B3
8114ec60   10266413           CALLP.S2      0x81161f80,B3
8114ecf8   1021c893           CALLP.S2      0x8115fb24,B3
8114ed04   01844828 ||        MVK.S1        0x0890,A3
8114ed0c   01ac6078 ||        ADD.L1        A3,A11,A3
8114ed10   d00c0264    [!A0]  LDW.D1T1      *+A3[0],A0
8114ed20   c0222091    [ A0]  B.S1          0x8115fe24
8114edc0   10199a13           CALLP.S2      0x8115ba90,B3
8114ee4c   1fa74713      CALLP.S2      0x81122878,B3
```



### Adaptive edge threshold

[VERIFIED] The code establishes an adaptive amplitude threshold, with gain **3.0f** from `81160D54`. `81160D00` computes values for eight beam/region slots in context words `+6CC,+6D0,+6D4,+6D8,+6DC,+6E0,+6E4,+6E8` (absolute `8081F964–8081F980`). Context initialization at `81150320` zeroes these four word pairs. For each observed slot path, Preprocess obtains a statistics-array pointer from the region scratch area at `ctx+0xA7B38/+0xA7C24/+0xA7C28` plus region indexing, scans maxima of overlapping windows of unsigned words, and retains a minimum of the maxima produced by the scan. The accumulator upper seed is `0x0000FE01` (65025). Its positive-range result is converted to double, square-rooted (`811FA300`), narrowed to binary32, multiplied by 3.0f and truncated to signed integer. The resulting integer is stored through A11 at `811611D0`. Thus the pre-cap threshold is `trunc(float32(3 * float32(sqrt(E))))` for the selected runtime statistic E. There is no single stock per-frame threshold value. The seed would give 765 before caps. The `0.4f` immediate pair `81160D08/81160D18` affects the statistic-selection window: e.g. the product at `81160E18` becomes B6 after `81160E28`, and B6 steps/bounds the statistic windows. It serves a different role from the amplitude multiplier.

```text
81160d08   026666ab ||        MVK.S2        0xffffcccd,B4
81160d18   021f666b ||        MVKH.S2       0x3ecc0000,B4
81160d54   0520206a           MVKH.S2       0x40400000,B10
81160e2c       d257           MV.D2X        A4,B6
81160ef4   0f83722b ||        MVK.S2        0x06e4,B31
81160f10   25fd51e0 || [ B0]  ADD.S1X       A10,B31,A11
81161068   c1836629 || [ A0]  MVK.S1        0x06cc,A3
81161080   037f00a8           MVK.S1        0xfffffe01,A6
81161084   03000069           MVKH.S1       0x0000,A6
811610dc   01943664           LDW.D1T1      *A5++[1],A3
811610e2       8de8           CMPGTU.L1     A4,A3,A0
811610e8   d20c0fd8 || [!A0]  MV.L1         A3,A4
8116110c   30188bf9 || [!B0]  CMPLTU.L1     A4,A6,A0
81161114   c3100fd8    [ A0]  MV.L1         A4,A6
811611ac   117be812           CALLP.S2      0x8121f0e0,B3
811611b0   11322c12           CALLP.S2      0x811fa300,B3
811611b4   117b9812           CALLP.S2      0x8121ee60,B3
811611b8   117b6813           CALLP.S2      0x8121ece0,B3
811611bc   02280fda ||        MV.L2X        B10,B4
811611c0   117bc412           CALLP.S2      0x8121efe0,B3
811611d0   022c0274 ||        STW.D1T1      A4,*+A11[0]
```

[VERIFIED] Preprocess can cap or override these values. One cap takes another context word from `+6F4` and, when `+70C` is set, halves it before applying the cap at `81161244`. The tracked-lane path at `81161340–81161384` can raise selected thresholds to trunc(3*derived/8), and there is a related two-sided clamp path at `81161484`. These are runtime paths, so final thresholds depend on field/track state as well as the adaptive pass. The startup zero initializer is also distinct from a live threshold.

```text
81161200   0303862b ||        MVK.S2        0x070c,B6
81161208   01837a29 ||        MVK.S1        0x06f4,A3
81161234   231c2da0 || [ B0]  SHR.S1        A7,0x1,A6
81161244   c31420f4 || [ A0]  STW.D2T1      A6,*-B5[1]
81161340   02106571      MPYLI.M1      A3,A4,A5:A4
81161358   02106da2           SHR.S2        B4,0x3,B4
81161360   c2300276    [ A0]  STW.D1T2      B4,*+A12[0]
81161384   ceac02f4    [ A0]  STW.D1T1      A29,*+B11[0]
```

[VERIFIED] The Threshold stage applies the Preprocess values before the stage labelled Canny. For example, `81162168/81162170` loads an adjacent pair from `ctx+6E4/+6E8` or `ctx+6DC/+6E0` depending on the current region/index. These are the A6 and B6 threshold arguments on the `811616E4` branch. The signed sample tests choose a threshold and compare against its positive or negative form (one instance at `81161A08–81161A18`). Neighbor comparisons and the selected coordinate-list writes are in the same kernel. The `8116150C` and `81161CC0` alternatives use local comparisons over signed halfwords from the region's input pointer (`B12` argument). The selected candidate coordinates go to the region structures that the Canny entry uses via stride `0xD3C`.

```text
8116210c   02837228           MVK.S1        0x06e4,A5
81162148   0e836e29           MVK.S1        0x06dc,A29
81162168   d338ab24 || [!A0]  LDNDW.D1T1    *+A14(A5),A7:A6
81162170   c33bab24 || [ A0]  LDNDW.D1T1    *+A14(A29),A7:A6
81162188   4ffeac90 || [ B1]  B.S1          0x811616e4
811621c0       d3c7           MV.L2X        A7,B6
81161a04   68b30a54    [ B2]  STH.D1T1      A17,*+A12[A24]
81161a08   04a0a244           LDH.D1T1      *+A8[5],A9
81161a0c   029000da           NEG.L2        B4,B5
81161a10   02c8bafa           CMPLT.L2X     B5,A18,B5
81161a14   024898fa           CMPGT.L2X     B4,A18,B4
8115d34c   02869e2a ||        MVK.S2        0x0d3c,B5
8115d354   0210a803 ||        MPY32.M2      B5,B4,B4
```

[HYPOTHESIS] E is a local squared magnitude or energy statistic. The exact image-filter producer and physical units of its input array were not closed. The traced dual threshold operands are separate runtime values for region-dependent signed tests. A conventional high/low hysteresis chain, or a second fixed contrast threshold in `8115FE24`, was not proven. No host provider is directly read at the threshold calculation or gain load. The parameter block reached through `0x3010` can still affect geometry, region selection, or other upstream inputs. An exhaustive identity of those indirect dependencies was outside the verified path.

[HYPOTHESIS] For a controlled static change, the straight-line edit site for adaptive gain is DSP VA `81160D54` (inflated boot table section 9). Change the high half in the existing `MVKH.S2` while preserving its destination and execute-packet bits. A gain encodable with zero low half, e.g. 2.5f (`40200000`), uses that one word. Arbitrary precision would need a low-half load before it, or a new value source. The 0.4f pair can adjust the sampling window separately. Threshold RAM words are rewritten during Preprocess and may also be capped. This workstream did not build or flash a DSP image.

### Candidate separation and width

[VERIFIED] The main Canny/feature path `8115FB24 → 8115D344` uses a pair of geometry-scale limits at `ctx+864/868` (absolute `8081FAFC/8081FB00`). The init route `811B0AD0 → 811554CC` uses A13 for the lane context. It synthesizes **0.07f** (0x3D8F5C29 via `81156E48/81156E58`) and **0.60f** (0x3F19999A via `81156E44/81156E50`). The binary32 mantissa/exponent shift in this path truncates both numbers to Q10 integers, **71** and **614**, respectively. The stores to these fields are `811574BC` and `81157500`. `8115D3A4/8115D3A6` loads the limits and `8115D3B8/8115D3C0` multiplies them by a region scale. The subsequent candidate pairing compares a coordinate separation at `8115DB8C–8115DBA4`. A later pairing/matching helper at `8115C224` also loads these fields and gates a coordinate difference using `3/4` times the lower bound and `5/4` times the upper bound at `8115C5D0–8115C638`.

```text
811b0aac   02794c28           MVK.S1        0xfffff298,A4
811b0ab0   024040e8           MVKH.S1       0x80810000,A4
811b0ad0   df494190    [!A0]  B.S1          0x811554cc
81155510       a64e ||        MV.S1         A4,A13
81156e44   0ecccd28           MVK.S1        0xffff999a,A29
81156e48   092e14a8           MVK.S1        0x5c29,A18
81156e50   0e9f8ce8           MVKH.S1       0x3f190000,A29
81156e58   091ec7e8           MVKH.S1       0x3d8f0000,A18
81156e6c   0ebfa2f5           STW.D2T1      A29,*+B15[29]
81156e78   093f82f4 ||        STW.D2T1      A18,*+B15[28]
81156f44   01843229 ||        MVK.S1        0x0864,A3
811570fc   0e84342a ||        MVK.S2        0x0868,B29
811573c8   2866b9e1 || [ B0]  SHRU.S1X      B25,A21,A16
81157468   295ec9e3    [ B0]  SHRU.S2       B23,B22,B18
811574bc   08580274 ||        STW.D1T1      A16,*+A22[0]
81157500   095002f7 ||        STW.D2T2      B18,*+B20[0]
8115d3b8   02946801           MPY32.M1      A3,A5,A5
8115d3c0   038c9802 ||        MPY32.M2X     B4,A3,B7
8115db8c   029900fa           SUB.L2        B8,B6,B5
8115db90   0010aafb           CMPLT.L2      B5,B4,B0
8115dba0   0010a8fa           CMPGT.L2      B5,B4,B0
8115c5d0   03348572 ||        MPYLI.M2      B4,B13,B7:B6
8115c618   d20c8570    [!A0]  MPYLI.M1      A4,A3,A5:A4
```

[HYPOTHESIS] The lower and upper values correspond to 0.07 m and 0.60 m of stripe/feature width. They act as geometry gates and are converted by region scale, so they should not be treated as fixed pixel counts. Changing the corresponding MVK/MVKH immediate pairs above changes the initialized bounds in every consumer. The exact physical width convention, the span of adaptive overrides, and any separate contrast magnitude inside Extract or Group were not resolved. `81122F34` does materialize `+868` within Group. The fixed-point computations around `81160044–811602E0` in the gated additional pass did not establish an independent patchable hysteresis pair.

## Reproduction files

`work/WS5/host_scan.py` scans literal references and dumps DID rows and selected raw bytes. `work/WS5/did_flow.py` independently walks direct M32R control flow from all 58 stock 0x22 callbacks. It found only the neighboring alignment getter `B1A40` as a hit among the watched lane sources. Indirect dispatches are reported without inferred targets. `work/WS5/can_scan.py` prints the COM signal/PDU descriptors. Recreate the host listing from the IPMA repository root with the existing decoder.

```powershell
python -B ../PSMC/analysis/m32r_disasm.py extracted/F1FT-14F397-AG.block00.0x00010000.bin --load-address 0x10000 --length 0xE4E38 |
    Set-Content -Encoding ascii dsp_re/work/WS5/host.lst
python -B dsp_re/work/WS5/host_scan.py refs
python -B dsp_re/work/WS5/host_scan.py dids
python -B dsp_re/work/WS5/did_flow.py
python -B dsp_re/work/WS5/can_scan.py
```
