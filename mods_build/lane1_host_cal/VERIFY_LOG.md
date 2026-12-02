# Lane 1 — független ellenőrzési napló (verify_lane1.py)

```
stock VBF: firmware\stock\F1FT-14F398-AG.VBF  size=26744
stock VBF block00 == firmware/stock/extracted/...block00.bin : OK
  STOCK L1 per-record JAMCRC-32        OK  30/30 ok
  STOCK L2 BootNfo+0x1C JAMCRC-32      OK  stored BFEB7F98 calc BFEB7F98
  STOCK L3 VBF block CRC16-CCITT       OK  stored C572 calc C572
  STOCK L4 VBF file_checksum CRC-32    OK  stored 0676391F calc 0676391F
  STOCK parse_cal_schema.py: PASS  VALIDATION RESULT: PASS (0 errors)
```

## F1FT-14F398-AG_TSR_R1_CONF045_SEL.VBF

```
VBF re-parse: blocks=1 addr=0x00902000 len=0x640D size=26744  OK
VBF header: 8 differing bytes, all inside file_checksum value: OK
  L1 per-record JAMCRC-32        OK  30/30 ok
  L2 BootNfo+0x1C JAMCRC-32      OK  stored 522A9FC4 calc 522A9FC4
  L3 VBF block CRC16-CCITT       OK  stored 71E4 calc 71E4
  L4 VBF file_checksum CRC-32    OK  stored D95E864E calc D95E864E
byte diff vs stock: 48 bytes; outside (intended ∪ CRC fields): 0  OK
intended field values (10 f32 + timers): OK
   cal+0x001C flash 0x0090201C: BFEB7F98 -> 522A9FC4
   cal+0x0118 flash 0x00902118: 864EEE11 -> 427DD143
   cal+0x51C0 flash 0x009071C0: 3F19999A -> 3EE66666
   cal+0x51C8 flash 0x009071C8: 3F19999A -> 3EE66666
   cal+0x51D0 flash 0x009071D0: 3F19999A -> 3EE66666
   cal+0x51D8 flash 0x009071D8: 3F19999A -> 3EE66666
   cal+0x51E0 flash 0x009071E0: 3F19999A -> 3EE66666
   cal+0x51E8 flash 0x009071E8: 3F19999A -> 3EE66666
   cal+0x51F0 flash 0x009071F0: 3F19999A -> 3EE66666
   cal+0x51F8 flash 0x009071F8: 3F19999A -> 3EE66666
   cal+0x5200 flash 0x00907200: 3F19999A -> 3EE66666
   cal+0x5210 flash 0x00907210: 3F19999A -> 3EE66666
parse_cal_schema.py (patched-expectation schema copy): PASS  VALIDATION RESULT: PASS (0 errors)
parse_cal_schema.py (stock schema) errors: 2, all on intended fields/Rec13 CRC: OK
```

## F1FT-14F398-AG_TSR_R1U_CONF045_ALL.VBF

```
VBF re-parse: blocks=1 addr=0x00902000 len=0x640D size=26744  OK
VBF header: 8 differing bytes, all inside file_checksum value: OK
  L1 per-record JAMCRC-32        OK  30/30 ok
  L2 BootNfo+0x1C JAMCRC-32      OK  stored 6CEAB151 calc 6CEAB151
  L3 VBF block CRC16-CCITT       OK  stored 993B calc 993B
  L4 VBF file_checksum CRC-32    OK  stored A2326FD4 calc A2326FD4
byte diff vs stock: 140 bytes; outside (intended ∪ CRC fields): 0  OK
intended field values (33 f32 + timers): OK
   cal+0x001C flash 0x0090201C: BFEB7F98 -> 6CEAB151
   cal+0x0118 flash 0x00902118: 864EEE11 -> 3D3621EC
   cal+0x51B0 flash 0x009071B0: 3F19999A -> 3EE66666
   cal+0x51B4 flash 0x009071B4: 3F19999A -> 3EE66666
   cal+0x51B8 flash 0x009071B8: 3F19999A -> 3EE66666
   cal+0x51BC flash 0x009071BC: 3F19999A -> 3EE66666
   cal+0x51C0 flash 0x009071C0: 3F19999A -> 3EE66666
   cal+0x51C4 flash 0x009071C4: 3F19999A -> 3EE66666
   cal+0x51C8 flash 0x009071C8: 3F19999A -> 3EE66666
   cal+0x51CC flash 0x009071CC: 3F19999A -> 3EE66666
   cal+0x51D0 flash 0x009071D0: 3F19999A -> 3EE66666
   cal+0x51D4 flash 0x009071D4: 3F19999A -> 3EE66666
   cal+0x51D8 flash 0x009071D8: 3F19999A -> 3EE66666
   cal+0x51DC flash 0x009071DC: 3F19999A -> 3EE66666
   cal+0x51E0 flash 0x009071E0: 3F19999A -> 3EE66666
   cal+0x51E4 flash 0x009071E4: 3F19999A -> 3EE66666
   cal+0x51E8 flash 0x009071E8: 3F19999A -> 3EE66666
   cal+0x51EC flash 0x009071EC: 3F19999A -> 3EE66666
   cal+0x51F0 flash 0x009071F0: 3F19999A -> 3EE66666
   cal+0x51F4 flash 0x009071F4: 3F19999A -> 3EE66666
   cal+0x51F8 flash 0x009071F8: 3F19999A -> 3EE66666
   cal+0x51FC flash 0x009071FC: 3F19999A -> 3EE66666
   cal+0x5200 flash 0x00907200: 3F19999A -> 3EE66666
   cal+0x5204 flash 0x00907204: 3F19999A -> 3EE66666
   cal+0x5208 flash 0x00907208: 3F19999A -> 3EE66666
   cal+0x520C flash 0x0090720C: 3F19999A -> 3EE66666
   cal+0x5210 flash 0x00907210: 3F19999A -> 3EE66666
   cal+0x5214 flash 0x00907214: 3F19999A -> 3EE66666
   cal+0x5218 flash 0x00907218: 3F19999A -> 3EE66666
   cal+0x521C flash 0x0090721C: 3F19999A -> 3EE66666
   cal+0x5220 flash 0x00907220: 3F19999A -> 3EE66666
   cal+0x5224 flash 0x00907224: 3F19999A -> 3EE66666
   cal+0x5228 flash 0x00907228: 3F19999A -> 3EE66666
   cal+0x522C flash 0x0090722C: 3F19999A -> 3EE66666
   cal+0x5230 flash 0x00907230: 3F19999A -> 3EE66666
parse_cal_schema.py (patched-expectation schema copy): PASS  VALIDATION RESULT: PASS (0 errors)
parse_cal_schema.py (stock schema) errors: 2, all on intended fields/Rec13 CRC: OK
```

## F1FT-14F398-AG_TSR_R2_NEWPHASE1000MS.VBF

```
VBF re-parse: blocks=1 addr=0x00902000 len=0x640D size=26744  OK
VBF header: 8 differing bytes, all inside file_checksum value: OK
  L1 per-record JAMCRC-32        OK  30/30 ok
  L2 BootNfo+0x1C JAMCRC-32      OK  stored 5633BD46 calc 5633BD46
  L3 VBF block CRC16-CCITT       OK  stored 942F calc 942F
  L4 VBF file_checksum CRC-32    OK  stored A59F9D76 calc A59F9D76
byte diff vs stock: 10 bytes; outside (intended ∪ CRC fields): 0  OK
timers cal+0x098=(5000, 5000, 5000) cal+0x09E=(1000, 5000, 5000, 5000)
intended field values (0 f32 + timers): OK
   cal+0x001C flash 0x0090201C: BFEB7F98 -> 5633BD46
   cal+0x0118 flash 0x00902118: 864EEE11 -> 97A4072C
   cal+0x524E flash 0x0090724E: 1388 -> 03E8
parse_cal_schema.py (patched-expectation schema copy): PASS  VALIDATION RESULT: PASS (0 errors)
parse_cal_schema.py (stock schema) errors: 2, all on intended fields/Rec13 CRC: OK
```

## F1FT-14F398-AG_TSR_R3_PERSIST_MAX.VBF

```
VBF re-parse: blocks=1 addr=0x00902000 len=0x640D size=26744  OK
VBF header: 7 differing bytes, all inside file_checksum value: OK
  L1 per-record JAMCRC-32        OK  30/30 ok
  L2 BootNfo+0x1C JAMCRC-32      OK  stored 616009CD calc 616009CD
  L3 VBF block CRC16-CCITT       OK  stored 66F4 calc 66F4
  L4 VBF file_checksum CRC-32    OK  stored 4EDA89F5 calc 4EDA89F5
byte diff vs stock: 64 bytes; outside (intended ∪ CRC fields): 0  OK
intended field values (29 f32 + timers): OK
   cal+0x001C flash 0x0090201C: BFEB7F98 -> 616009CD
   cal+0x0118 flash 0x00902118: 864EEE11 -> 75333EBC
   cal+0x5274 flash 0x00907274: 43C80000 -> 44FA0000
   cal+0x527C flash 0x0090727C: 43C80000 -> 44FA0000
   cal+0x5284 flash 0x00907284: 43C80000 -> 44FA0000
   cal+0x528C flash 0x0090728C: 43C80000 -> 44FA0000
   cal+0x5294 flash 0x00907294: 44160000 -> 44FA0000
   cal+0x529C flash 0x0090729C: 44160000 -> 44FA0000
   cal+0x52A4 flash 0x009072A4: 44960000 -> 453B8000
   cal+0x52AC flash 0x009072AC: 44960000 -> 453B8000
   cal+0x52B4 flash 0x009072B4: 44AF0000 -> 453B8000
   cal+0x52BC flash 0x009072BC: 44AF0000 -> 453B8000
   cal+0x52C4 flash 0x009072C4: 44C80000 -> 453B8000
   cal+0x52CC flash 0x009072CC: 44C80000 -> 453B8000
   cal+0x52D4 flash 0x009072D4: 45098000 -> 457A0000
   cal+0x52DC flash 0x009072DC: 45098000 -> 457A0000
   cal+0x52E4 flash 0x009072E4: 45228000 -> 457A0000
   cal+0x52EC flash 0x009072EC: 45228000 -> 457A0000
   cal+0x539C flash 0x0090739C: 43C80000 -> 44FA0000
   cal+0x53A4 flash 0x009073A4: 44160000 -> 44FA0000
   cal+0x53AC flash 0x009073AC: 44960000 -> 44FA0000
   cal+0x53B4 flash 0x009073B4: 44960000 -> 44FA0000
   cal+0x53BC flash 0x009073BC: 44AF0000 -> 44FA0000
   cal+0x53C4 flash 0x009073C4: 44C80000 -> 44FA0000
   cal+0x53CC flash 0x009073CC: 45228000 -> 453B8000
   cal+0x53D4 flash 0x009073D4: 45228000 -> 453B8000
   cal+0x53F4 flash 0x009073F4: 44C80000 -> 453B8000
   cal+0x53FC flash 0x009073FC: 45098000 -> 457A0000
   cal+0x5404 flash 0x00907404: 45098000 -> 457A0000
   cal+0x540C flash 0x0090740C: 45228000 -> 457A0000
   cal+0x5414 flash 0x00907414: 45228000 -> 457A0000
parse_cal_schema.py (patched-expectation schema copy): PASS  VALIDATION RESULT: PASS (0 errors)
parse_cal_schema.py (stock schema) errors: 3, all on intended fields/Rec13 CRC: OK
```

## F1FT-14F398-AG_TSR_COMBINED_R1_R2_R3.VBF

```
VBF re-parse: blocks=1 addr=0x00902000 len=0x640D size=26744  OK
VBF header: 8 differing bytes, all inside file_checksum value: OK
  L1 per-record JAMCRC-32        OK  30/30 ok
  L2 BootNfo+0x1C JAMCRC-32      OK  stored 65792B4F calc 65792B4F
  L3 VBF block CRC16-CCITT       OK  stored 833F calc 833F
  L4 VBF file_checksum CRC-32    OK  stored 321B92CD calc 321B92CD
byte diff vs stock: 106 bytes; outside (intended ∪ CRC fields): 0  OK
timers cal+0x098=(5000, 5000, 5000) cal+0x09E=(1000, 5000, 5000, 5000)
intended field values (39 f32 + timers): OK
   cal+0x001C flash 0x0090201C: BFEB7F98 -> 65792B4F
   cal+0x0118 flash 0x00902118: 864EEE11 -> A0EAE8D3
   cal+0x51C0 flash 0x009071C0: 3F19999A -> 3EE66666
   cal+0x51C8 flash 0x009071C8: 3F19999A -> 3EE66666
   cal+0x51D0 flash 0x009071D0: 3F19999A -> 3EE66666
   cal+0x51D8 flash 0x009071D8: 3F19999A -> 3EE66666
   cal+0x51E0 flash 0x009071E0: 3F19999A -> 3EE66666
   cal+0x51E8 flash 0x009071E8: 3F19999A -> 3EE66666
   cal+0x51F0 flash 0x009071F0: 3F19999A -> 3EE66666
   cal+0x51F8 flash 0x009071F8: 3F19999A -> 3EE66666
   cal+0x5200 flash 0x00907200: 3F19999A -> 3EE66666
   cal+0x5210 flash 0x00907210: 3F19999A -> 3EE66666
   cal+0x524E flash 0x0090724E: 1388 -> 03E8
   cal+0x5274 flash 0x00907274: 43C80000 -> 44FA0000
   cal+0x527C flash 0x0090727C: 43C80000 -> 44FA0000
   cal+0x5284 flash 0x00907284: 43C80000 -> 44FA0000
   cal+0x528C flash 0x0090728C: 43C80000 -> 44FA0000
   cal+0x5294 flash 0x00907294: 44160000 -> 44FA0000
   cal+0x529C flash 0x0090729C: 44160000 -> 44FA0000
   cal+0x52A4 flash 0x009072A4: 44960000 -> 453B8000
   cal+0x52AC flash 0x009072AC: 44960000 -> 453B8000
   cal+0x52B4 flash 0x009072B4: 44AF0000 -> 453B8000
   cal+0x52BC flash 0x009072BC: 44AF0000 -> 453B8000
   cal+0x52C4 flash 0x009072C4: 44C80000 -> 453B8000
   cal+0x52CC flash 0x009072CC: 44C80000 -> 453B8000
   cal+0x52D4 flash 0x009072D4: 45098000 -> 457A0000
   cal+0x52DC flash 0x009072DC: 45098000 -> 457A0000
   cal+0x52E4 flash 0x009072E4: 45228000 -> 457A0000
   cal+0x52EC flash 0x009072EC: 45228000 -> 457A0000
   cal+0x539C flash 0x0090739C: 43C80000 -> 44FA0000
   cal+0x53A4 flash 0x009073A4: 44160000 -> 44FA0000
   cal+0x53AC flash 0x009073AC: 44960000 -> 44FA0000
   cal+0x53B4 flash 0x009073B4: 44960000 -> 44FA0000
   cal+0x53BC flash 0x009073BC: 44AF0000 -> 44FA0000
   cal+0x53C4 flash 0x009073C4: 44C80000 -> 44FA0000
   cal+0x53CC flash 0x009073CC: 45228000 -> 453B8000
   cal+0x53D4 flash 0x009073D4: 45228000 -> 453B8000
   cal+0x53F4 flash 0x009073F4: 44C80000 -> 453B8000
   cal+0x53FC flash 0x009073FC: 45098000 -> 457A0000
   cal+0x5404 flash 0x00907404: 45098000 -> 457A0000
   cal+0x540C flash 0x0090740C: 45228000 -> 457A0000
   cal+0x5414 flash 0x00907414: 45228000 -> 457A0000
parse_cal_schema.py (patched-expectation schema copy): PASS  VALIDATION RESULT: PASS (0 errors)
parse_cal_schema.py (stock schema) errors: 5, all on intended fields/Rec13 CRC: OK
```

**ÖSSZESÍTÉS: MINDEN ELLENŐRZÉS OK**
