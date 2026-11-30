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
