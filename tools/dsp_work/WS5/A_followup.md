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
