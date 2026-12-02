# Ford Focus Mk3.5 IPMA (`F1FT-14F398-AG`) — 100% Byte-Level Calibration Field Map

**Target ECU:** Continental `CSF2F0` IPMA (Renesas M32192, big-endian)  
**Calibration Binary:** `F1FT-14F398-AG.block00.0x00902000.bin` (`0x00902000..0x0090840C`, `25,613` bytes / `0x640D`)  
**Host Disassembly:** `F1FT-14F397-AG` (`tools/dsp_work/WS5/host.lst`, base `0x00010000`)  
**Machine-Readable Schema:** [`docs/re/cal_schema.json`](cal_schema.json)  
**Validator Script:** [`tools/re/parse_cal_schema.py`](../../tools/re/parse_cal_schema.py)

> Every field offset, type, scaling transform, RAM destination, and dead/padding byte below is proven directly from M32R disassembly (`host.lst`) and validated byte-for-byte against `F1FT-14F398-AG.block00.0x00902000.bin`.

---

## 1. Executive Coverage Summary (25,613 / 25,613 Bytes Accounted = 100.00%)

| Region / Record Family | Records | Size/Rec | Total B | Subsystem | Loader / Unpacker | Active `VERIFIED` B | `UNUSED` Pad B | `UNUSED` Dead B | `UNKNOWN` B |
|---|---|---:|---:|---|---|---:|---:|---:|---:|
| **Container Header + Index** | `0x000..0x1DB` | 476 B | 476 B | `BootNfo` + 30×12 B descriptors | `0x00015D94`, `0x000AD1B4` | 476 (100.0%) | 0 | 0 | 0 |
| **`LKS_LDW_LKA_LCA`** | Rec 0..12 (13×) | `0x624` (1572 B) | 20,436 B | Lane Keeping System: Sub-block 0 Common | `0x00042544` | **19,968** (97.7%) | 416 | 52 | **0** |
| **`TSR_HOST`** | Rec 13 | `0x35C` (860 B) | 860 B | Traffic Sign Recognition | `0x0009A414 / 0x00093580 / 0x00093788` | **845** (98.3%) | 15 | 0 | **0** |
| **`DAS_CORE`** | Rec 14..16 (3×) | `0x3F8` (1016 B) | 3,048 B | Driver Alert System | `0x00039CC8` | **2,862** (93.9%) | 147 | 39 | **0** |
| **`DAS_SPEED_GATES`** | Rec 17..25 (9×) | `0x010` (16 B) | 144 B | DAS / Lane-Monitoring Speed Activation & U | `0x0003A81C` | **144** (100.0%) | 0 | 0 | **0** |
| **`IC_THERMAL`** | Rec 26 | `0x030` (48 B) | 48 B | MT9V024 Imager Control | `0x0007B030 / 0x00085170 / 0x000858B8` | **39** (81.2%) | 1 | 8 | **0** |
| **`AHB_HLA`** | Rec 27..29 (3×) | `0x0C8` (200 B) | 600 B | Auto High Beam / Headlight Assist | `0x000AFBA0..0x000B00D4 (8 loaders called from 0x0006408C)` | **585** (97.5%) | 15 | 0 | **0** |
| **End-of-Block Trailer** | `0x640C` | 1 B | 1 B | Trailing `0xFF` sentinel | Outside `end_addr 0x90840C` | 1 (100.0%) | 0 | 0 | 0 |
| **TOTAL (Payload 30 Recs)** | **Rec 0..29** | — | **25,136 B** | **All 6 record families** | **`0x000AD1B4`** | **24,443 (97.24%)** | **594 (2.36%)** | **99 (0.39%)** | **0 (0.00%)** |
| **TOTAL (Full Container)** | **`0x0000..0x640C`** | — | **25,613 B** | **Complete block** | **`0x15D94` + `0xAD1B4`** | **24,920 (97.29%)** | **594** | **99** | **0 (0.00%)** |

---

## 2. Container Header (`0x000..0x073`) & All 30 Record Descriptors (`0x074..0x1DB`)

### 2.1 Integrity Layers & Loader Architecture (`0x00015D94` & `0x000AD1B4`)

- **`0x00015D94`** (called by `0x15F80`, `0x16128`, `0x161F8`): validates 4-byte alignment, bounds (`0xAA110`), and magic `0xAA5AA555` (`cal+0x0C`).
- **`0x000AD1B4(arg0)`** (called ONLY by `0x000B3794` and `0x000B37B8` inside `0x000B36C0`): loads all 6 record families using 128-byte chunked flash reads (`0x00089124`), verifies each record's `JAMCRC-32` (`0x000A8C2C`), immediately invokes unpackers for staged records sharing `0x0081983C` (`0x42544` for Family A, `0x39CC8` for Family C, `0x3A81C` for Family D), keeps permanent RAM copies for Family B (`0x82C240`), Family E (`0x82C59C`), and Family F (`0x82C5CC`), and finally verifies `BootNfo+0x1C` (`0xBFEB7F98` = `~crc32(cal[0x00:0x10] + cal[0x28:0x1DC])`) at `0x000AD8E4..0x000AD910`. Any mismatch logs DTC `0x0E08` (`U2101-00`).
- **`0x000AD954`** is an unreferenced legacy/ROM-pointer stub (0 callers in `F1FT-14F397-AG`).

### 2.2 Global Pointer & Validity Flag Table (`0x0082C210..0x0082C23C`)

| Pointer RAM | Valid Flag RAM | Record Family | `arg0` Selector | RAM Destination | Unpacker / Consumers |
|---|---|---|---|---|---|
| `0x0082C228` | `0x0082C23A` | `LKS_LDW_LKA_LCA` Sub-block 0 (`+0x000`, `0x080` B) | `arg0[0x7]` (`0..12`) | Staging `0x81983C+0x000` → `0x804708..0x804A25` | `0x00042544` |
| `0x0082C218` | `0x0082C236` | `LKS_LDW_LKA_LCA` Sub-block 1 (`+0x080`, `0x2B4` B) | `arg0[0x7]` (`0..12`) | Staging `0x81983C+0x080` → `0x804770..0x804A28` | `0x00042544` |
| `0x0082C21C` | `0x0082C237` | `LKS_LDW_LKA_LCA` Sub-block 2 (`+0x334`, `0x264` B) | `arg0[0x7]` (`0..12`) | Staging `0x81983C+0x334` → `0x8048C0..0x804A31` | `0x00042544` |
| `0x0082C220` | `0x0082C238` | `LKS_LDW_LKA_LCA` Sub-block 3 (`+0x598`, `0x08C` B) | `arg0[0x7]` (`0..12`) | Staging `0x81983C+0x598` → `0x8049E0..0x804A33` | `0x00042544` |
| `0x0082C210` | `0x0082C234` | `DAS_CORE` (`0x3F8` B) | `14 + arg0[0x3]` (`0..2`) | Staging `0x81983C` → `0x8041B0..0x80467F` | `0x00039CC8` → `0x0003C0B0` |
| `0x0082C214` | `0x0082C235` | `DAS_SPEED_GATES` (`0x010` B) | `17 + arg0[0x4]` (`0..8`) | Staging `0x81983C` → `0x80464C/50/58/5C` | `0x0003A81C` → `0x0003C0B0`, `0x0003B550` |
| `0x0082C224` | `0x0082C239` | `TSR_HOST` (`0x35C` B) | `13 + arg0[0xA]` (`0`) | Permanent `0x0082C240..0x0082C59B` | `0x0009A414`, `0x00093580`, `0x00093788` |
| `0x0082C22C` | `0x0082C23B` | `IC_THERMAL` (`0x030` B) | `26 + arg0[0x6]` (`0`) | Permanent `0x0082C59C..0x0082C5CB` | `0x0007B030`, `0x00085170`, `0x000858B8` |
| `0x0082C230` | `0x0082C23C` | `AHB_HLA` (`0x0C8` B) | `27 + arg0[0xB]` (`0..2`) | Permanent `0x0082C5CC..0x0082C693` | `0x000AFBA0..0x000B00D4` (8 loaders) |

### 2.3 All 30 Record Descriptors (`cal+0x074..0x1DB`)

| Rec | Desc Off | Cal Range | Flash Addr | Size | JAMCRC-32 | Family | Selector | Variant Rows (`0xE8824`) |
|---:|---|---|---|---:|---|---|---|---|
| **0** | `0x074` | `0x01DC..0x0800` | `0x009021DC` | `0x0624` (1572 B) | `0x17280E91` | `LKS_LDW_LKA_LCA` | `arg0[0x7]=0` | 0,1,2 |
| **1** | `0x080` | `0x0800..0x0E24` | `0x00902800` | `0x0624` (1572 B) | `0x5BEB12E2` | `LKS_LDW_LKA_LCA` | `arg0[0x7]=1` | 3,4,5 |
| **2** | `0x08C` | `0x0E24..0x1448` | `0x00902E24` | `0x0624` (1572 B) | `0x257455EE` | `LKS_LDW_LKA_LCA` | `arg0[0x7]=2` | 6,7,8 |
| **3** | `0x098` | `0x1448..0x1A6C` | `0x00903448` | `0x0624` (1572 B) | `0x36305AE3` | `LKS_LDW_LKA_LCA` | `arg0[0x7]=3` | 9,10,11 |
| **4** | `0x0A4` | `0x1A6C..0x2090` | `0x00903A6C` | `0x0624` (1572 B) | `0xD6462B8E` | `LKS_LDW_LKA_LCA` | `arg0[0x7]=4` | 12,13,14 |
| **5** | `0x0B0` | `0x2090..0x26B4` | `0x00904090` | `0x0624` (1572 B) | `0x1F5AB140` | `LKS_LDW_LKA_LCA` | `arg0[0x7]=5` | 15,16,17 |
| **6** | `0x0BC` | `0x26B4..0x2CD8` | `0x009046B4` | `0x0624` (1572 B) | `0xBCD18C72` | `LKS_LDW_LKA_LCA` | `arg0[0x7]=6` | 18,19,20 |
| **7** | `0x0C8` | `0x2CD8..0x32FC` | `0x00904CD8` | `0x0624` (1572 B) | `0xBCD18C72` | `LKS_LDW_LKA_LCA` | `arg0[0x7]=7` | 21,22,23 |
| **8** | `0x0D4` | `0x32FC..0x3920` | `0x009052FC` | `0x0624` (1572 B) | `0xF0BC816C` | `LKS_LDW_LKA_LCA` | `arg0[0x7]=8` | 24,25,26,27,28,29 |
| **9** | `0x0E0` | `0x3920..0x3F44` | `0x00905920` | `0x0624` (1572 B) | `0x63A9BE30` | `LKS_LDW_LKA_LCA` | `arg0[0x7]=9` | 34,35 |
| **10** | `0x0EC` | `0x3F44..0x4568` | `0x00905F44` | `0x0624` (1572 B) | `0xF0BC816C` | `LKS_LDW_LKA_LCA` | `arg0[0x7]=10` | 36,37 |
| **11** | `0x0F8` | `0x4568..0x4B8C` | `0x00906568` | `0x0624` (1572 B) | `0x1F5AB140` | `LKS_LDW_LKA_LCA` | `arg0[0x7]=11` | 30,31 |
| **12** | `0x104` | `0x4B8C..0x51B0` | `0x00906B8C` | `0x0624` (1572 B) | `0xBCD18C72` | `LKS_LDW_LKA_LCA` | `arg0[0x7]=12` | 32,33 |
| **13** | `0x110` | `0x51B0..0x550C` | `0x009071B0` | `0x035C` (860 B) | `0x864EEE11` | `TSR_HOST` | `arg0[0xA]=0` | 38 rows (0..37) |
| **14** | `0x11C` | `0x550C..0x5904` | `0x0090750C` | `0x03F8` (1016 B) | `0x55904165` | `DAS_CORE` | `arg0[0x3]=0` | 0,1,2,3,4,5,6,7,8,9,10,11,32,33 |
| **15** | `0x128` | `0x5904..0x5CFC` | `0x00907904` | `0x03F8` (1016 B) | `0x55904165` | `DAS_CORE` | `arg0[0x3]=1` | 16 rows (12..35) |
| **16** | `0x134` | `0x5CFC..0x60F4` | `0x00907CFC` | `0x03F8` (1016 B) | `0x55904165` | `DAS_CORE` | `arg0[0x3]=2` | 24,25,26,27,28,29,36,37 |
| **17** | `0x140` | `0x60F4..0x6104` | `0x009080F4` | `0x0010` (16 B) | `0x95644F4A` | `DAS_SPEED_GATES` | `arg0[0x4]=0` | 0,1,2 |
| **18** | `0x14C` | `0x6104..0x6114` | `0x00908104` | `0x0010` (16 B) | `0xFBF03E4F` | `DAS_SPEED_GATES` | `arg0[0x4]=1` | 3,4,5,32,33 |
| **19** | `0x158` | `0x6114..0x6124` | `0x00908114` | `0x0010` (16 B) | `0xE2BEE028` | `DAS_SPEED_GATES` | `arg0[0x4]=2` | 6,7,8 |
| **20** | `0x164` | `0x6124..0x6134` | `0x00908124` | `0x0010` (16 B) | `0x621596B5` | `DAS_SPEED_GATES` | `arg0[0x4]=3` | 9,10,11 |
| **21** | `0x170` | `0x6134..0x6144` | `0x00908134` | `0x0010` (16 B) | `0x897F8C05` | `DAS_SPEED_GATES` | `arg0[0x4]=4` | 12,13,14 |
| **22** | `0x17C` | `0x6144..0x6154` | `0x00908144` | `0x0010` (16 B) | `0x897F8C05` | `DAS_SPEED_GATES` | `arg0[0x4]=5` | 15,16,17 |
| **23** | `0x188` | `0x6154..0x6164` | `0x00908154` | `0x0010` (16 B) | `0x897F8C05` | `DAS_SPEED_GATES` | `arg0[0x4]=6` | 18,19,20,30,31 |
| **24** | `0x194` | `0x6164..0x6174` | `0x00908164` | `0x0010` (16 B) | `0x897F8C05` | `DAS_SPEED_GATES` | `arg0[0x4]=7` | 21,22,23,34,35 |
| **25** | `0x1A0` | `0x6174..0x6184` | `0x00908174` | `0x0010` (16 B) | `0x897F8C05` | `DAS_SPEED_GATES` | `arg0[0x4]=8` | 24,25,26,27,28,29,36,37 |
| **26** | `0x1AC` | `0x6184..0x61B4` | `0x00908184` | `0x0030` (48 B) | `0x39E7A36A` | `IC_THERMAL` | `arg0[0x6]=0` | 38 rows (0..37) |
| **27** | `0x1B8` | `0x61B4..0x627C` | `0x009081B4` | `0x00C8` (200 B) | `0xF49A3FCD` | `AHB_HLA` | `arg0[0xB]=0` | 0,3,6,9,12,15,18,21,24,27 |
| **28** | `0x1C4` | `0x627C..0x6344` | `0x0090827C` | `0x00C8` (200 B) | `0x9AB8845E` | `AHB_HLA` | `arg0[0xB]=1` | 14 rows (1..36) |
| **29** | `0x1D0` | `0x6344..0x640C` | `0x00908344` | `0x00C8` (200 B) | `0x4329D428` | `AHB_HLA` | `arg0[0xB]=2` | 14 rows (2..37) |

---

## 3. `DE00[0:6] + DE02[13]` Variant Selection Matrix (`0x000B36C0 → 0x000B5AD8 → 0x000AD1B4`)

`0x000B5AD8` scans **380** 8-byte keys at ROM **`0x000E89ED`** (`DE00[0:6]` + `DE02[13]` → `row_idx`) and copies the 12-byte `arg0` vector from ROM **`0x000E8824 + row_idx * 12`** (38 rows total, rows `0..37`). All 30 records (`Rec 0..29`) are reachable!

### Focus Mk3.5 EU (`DE00 = 06 01 01 02 01 12`) Active Record Mapping

| `DE02[13]` | Variant Row | LKS/LDW/LKA/LCA (`b7`) | TSR (`bA`) | DAS Core (`b3`) | DAS Speed (`b4`) | IC/Thermal (`b6`) | AHB (`bB`) |
|---|---:|---|---|---|---|---|---|
| `0x00` **(EU Stock)** | **Row 15 (`0x0F`)** | **Rec 5** | Rec 13 | Rec 15 | Rec 22 | Rec 26 | **Rec 27** |
| `0x01` | **Row 30 (`0x1E`)** | **Rec 11** | Rec 13 | Rec 15 | Rec 23 | Rec 26 | **Rec 28** |
| `0x02` | **Row 17 (`0x11`)** | **Rec 5** | Rec 13 | Rec 15 | Rec 22 | Rec 26 | **Rec 29** |
| `0x03` | **Row 31 (`0x1F`)** | **Rec 11** | Rec 13 | Rec 15 | Rec 23 | Rec 26 | **Rec 29** |
| `0x04` | **Row 15 (`0x0F`)** | **Rec 5** | Rec 13 | Rec 15 | Rec 22 | Rec 26 | **Rec 27** |

### Complete 38-Row ROM Table (`0x000E8824`)

| Row | Raw 12 Bytes (`arg0[0..11]`) | LKS (`b7`) | TSR (`bA`) | DAS (`b3`) | Speed (`b4`) | IC (`b6`) | AHB (`bB`) | Matching Keys |
|---:|---|---|---|---|---|---|---|---:|
| 0 | `00 00 FE 00 00 00 00 00 00 00 00 00` | Rec 0 | Rec 13 | Rec 14 | Rec 17 | Rec 26 | Rec 27 | 12 |
| 1 | `00 00 FE 00 00 00 00 00 00 00 00 01` | Rec 0 | Rec 13 | Rec 14 | Rec 17 | Rec 26 | Rec 28 | 6 |
| 2 | `00 00 FE 00 00 00 00 00 00 00 00 02` | Rec 0 | Rec 13 | Rec 14 | Rec 17 | Rec 26 | Rec 29 | 12 |
| 3 | `01 01 FE 00 01 01 00 01 01 01 00 00` | Rec 1 | Rec 13 | Rec 14 | Rec 18 | Rec 26 | Rec 27 | 8 |
| 4 | `01 01 FE 00 01 01 00 01 01 01 00 01` | Rec 1 | Rec 13 | Rec 14 | Rec 18 | Rec 26 | Rec 28 | 4 |
| 5 | `01 01 FE 00 01 01 00 01 01 01 00 02` | Rec 1 | Rec 13 | Rec 14 | Rec 18 | Rec 26 | Rec 29 | 8 |
| 6 | `02 02 FE 00 02 02 00 02 02 02 00 00` | Rec 2 | Rec 13 | Rec 14 | Rec 19 | Rec 26 | Rec 27 | 4 |
| 7 | `02 02 FE 00 02 02 00 02 02 02 00 01` | Rec 2 | Rec 13 | Rec 14 | Rec 19 | Rec 26 | Rec 28 | 2 |
| 8 | `02 02 FE 00 02 02 00 02 02 02 00 02` | Rec 2 | Rec 13 | Rec 14 | Rec 19 | Rec 26 | Rec 29 | 4 |
| 9 | `03 03 FE 00 03 03 00 03 03 03 00 00` | Rec 3 | Rec 13 | Rec 14 | Rec 20 | Rec 26 | Rec 27 | 8 |
| 10 | `03 03 FE 00 03 03 00 03 03 03 00 01` | Rec 3 | Rec 13 | Rec 14 | Rec 20 | Rec 26 | Rec 28 | 4 |
| 11 | `03 03 FE 00 03 03 00 03 03 03 00 02` | Rec 3 | Rec 13 | Rec 14 | Rec 20 | Rec 26 | Rec 29 | 8 |
| 12 | `03 03 FE 01 04 04 00 04 04 04 00 00` | Rec 4 | Rec 13 | Rec 15 | Rec 21 | Rec 26 | Rec 27 | 24 |
| 13 | `03 03 FE 01 04 04 00 04 04 04 00 01` | Rec 4 | Rec 13 | Rec 15 | Rec 21 | Rec 26 | Rec 28 | 12 |
| 14 | `03 03 FE 01 04 04 00 04 04 04 00 02` | Rec 4 | Rec 13 | Rec 15 | Rec 21 | Rec 26 | Rec 29 | 24 |
| 15 | `04 04 FE 01 05 05 00 05 05 05 00 00` | Rec 5 | Rec 13 | Rec 15 | Rec 22 | Rec 26 | Rec 27 | 36 |
| 16 | `04 04 FE 01 05 05 00 05 05 05 00 01` | Rec 5 | Rec 13 | Rec 15 | Rec 22 | Rec 26 | Rec 28 | 0 |
| 17 | `04 04 FE 01 05 05 00 05 05 05 00 02` | Rec 5 | Rec 13 | Rec 15 | Rec 22 | Rec 26 | Rec 29 | 18 |
| 18 | `04 04 FE 01 06 06 00 06 06 06 00 00` | Rec 6 | Rec 13 | Rec 15 | Rec 23 | Rec 26 | Rec 27 | 24 |
| 19 | `04 04 FE 01 06 06 00 06 06 06 00 01` | Rec 6 | Rec 13 | Rec 15 | Rec 23 | Rec 26 | Rec 28 | 0 |
| 20 | `04 04 FE 01 06 06 00 06 06 06 00 02` | Rec 6 | Rec 13 | Rec 15 | Rec 23 | Rec 26 | Rec 29 | 12 |
| 21 | `02 02 FE 01 07 07 00 07 07 07 00 00` | Rec 7 | Rec 13 | Rec 15 | Rec 24 | Rec 26 | Rec 27 | 12 |
| 22 | `02 02 FE 01 07 07 00 07 07 07 00 01` | Rec 7 | Rec 13 | Rec 15 | Rec 24 | Rec 26 | Rec 28 | 0 |
| 23 | `02 02 FE 01 07 07 00 07 07 07 00 02` | Rec 7 | Rec 13 | Rec 15 | Rec 24 | Rec 26 | Rec 29 | 6 |
| 24 | `05 05 FE 02 08 08 00 08 08 08 00 00` | Rec 8 | Rec 13 | Rec 16 | Rec 25 | Rec 26 | Rec 27 | 12 |
| 25 | `05 05 FE 02 08 08 00 08 08 08 00 01` | Rec 8 | Rec 13 | Rec 16 | Rec 25 | Rec 26 | Rec 28 | 0 |
| 26 | `05 05 FE 02 08 08 00 08 08 08 00 02` | Rec 8 | Rec 13 | Rec 16 | Rec 25 | Rec 26 | Rec 29 | 6 |
| 27 | `05 06 FE 02 08 08 00 08 08 08 00 00` | Rec 8 | Rec 13 | Rec 16 | Rec 25 | Rec 26 | Rec 27 | 12 |
| 28 | `05 06 FE 02 08 08 00 08 08 08 00 01` | Rec 8 | Rec 13 | Rec 16 | Rec 25 | Rec 26 | Rec 28 | 0 |
| 29 | `05 06 FE 02 08 08 00 08 08 08 00 02` | Rec 8 | Rec 13 | Rec 16 | Rec 25 | Rec 26 | Rec 29 | 6 |
| 30 | `04 04 FE 01 06 0B 00 0B 0B 0B 00 01` | Rec 11 | Rec 13 | Rec 15 | Rec 23 | Rec 26 | Rec 28 | 18 |
| 31 | `04 04 FE 01 06 0B 00 0B 0B 0B 00 02` | Rec 11 | Rec 13 | Rec 15 | Rec 23 | Rec 26 | Rec 29 | 18 |
| 32 | `01 01 FE 00 01 0C 00 0C 0C 0C 00 01` | Rec 12 | Rec 13 | Rec 14 | Rec 18 | Rec 26 | Rec 28 | 12 |
| 33 | `01 01 FE 00 01 0C 00 0C 0C 0C 00 02` | Rec 12 | Rec 13 | Rec 14 | Rec 18 | Rec 26 | Rec 29 | 12 |
| 34 | `02 02 FE 01 07 09 00 09 09 09 00 01` | Rec 9 | Rec 13 | Rec 15 | Rec 24 | Rec 26 | Rec 28 | 6 |
| 35 | `02 02 FE 01 07 09 00 09 09 09 00 02` | Rec 9 | Rec 13 | Rec 15 | Rec 24 | Rec 26 | Rec 29 | 6 |
| 36 | `05 05 FE 02 08 0A 00 0A 0A 0A 00 01` | Rec 10 | Rec 13 | Rec 16 | Rec 25 | Rec 26 | Rec 28 | 12 |
| 37 | `05 05 FE 02 08 0A 00 0A 0A 0A 00 02` | Rec 10 | Rec 13 | Rec 16 | Rec 25 | Rec 26 | Rec 29 | 12 |

---

## 4. Family `LKS_LDW_LKA_LCA` — `Rec 0..12` (`0x624` = 1572 B)

- **Purpose:** Lane Keeping System: Sub-block 0 Common (0x000..0x07F), Sub-block 1 LDW (0x080..0x333), Sub-block 2 LKA (0x334..0x597), Sub-block 3 LCA (0x598..0x623)
- **Loader Pointer(s):** `{'sub0_common_0x000_0x080': '0x0082C228', 'sub1_ldw_0x080_0x2B4': '0x0082C218', 'sub2_lka_0x334_0x264': '0x0082C21C', 'sub3_lca_0x598_0x08C': '0x0082C220'}` | **Valid Flag(s):** `['0x0082C23A', '0x0082C236', '0x0082C237', '0x0082C238']`
- **Staging / Permanent RAM:** `0x0081983C` → `0x00804708..0x00804A33`
- **Unpacker / Entry Consumers:** `0x00042544`

| Offset | Size | Type | Name | Units | Scale / Conv | RAM Dest | Stock Value(s) | Consumers | Status | Description |
|---|---:|---|---|---|---|---|---|---|---|---|
| `0x000` | 4 | `f32` | `lks_common_0x000_s16_x100` | - | `x100 (s16)` | `0x00804738` | 0.2 | `0x00042544`, `0x00045F34`, `0x00046538`, `0x00046CE8` | `VERIFIED` | Common LKS threshold (0.2 -> 20 @ 0x804738), read by 0x45F34/0x46538/0x46CE8 |
| `0x004` | 4 | `f32` | `lks_common_0x004_s16_x1000` | s | `x1000 (s16)` | `0x0080473A` | 0.5 | `0x00042544`, `0x00045F34`, `0x00046538`, `0x00046CE8` | `VERIFIED` | Common LKS time/rate param (0.5 -> 500 @ 0x80473A) |
| `0x008` | 4 | `f32` | `lks_common_0x008_s16_x1000` | s | `x1000 (s16)` | `0x0080473C` | 0.5 | `0x00042544`, `0x00045F34`, `0x00046538`, `0x00046CE8` | `VERIFIED` | Common LKS time/rate param (0.5 -> 500 @ 0x80473C) |
| `0x00C` | 4 | `f32` | `lks_common_0x00C_timer_s` | s | `x1000 (u16 ms)` | `0x0080473E` | 5.0 | `0x00042544`, `0x00044388` | `VERIFIED` | Common LKS timer (5.0 s -> 5000 ms @ 0x80473E), read by 0x44388 |
| `0x010` | 4 | `f32` | `lks_common_0x010_timer_s` | s | `x1000 (u16 ms)` | `0x00804740` | 3.0 | `0x00042544`, `0x00044388` | `VERIFIED` | Common LKS timer (3.0 s -> 3000 ms @ 0x804740) |
| `0x014` | 4 | `f32` | `lks_common_0x014_s16_x100` | - | `x100 (s16)` | `0x00804742` | 0.5 | `0x00042544`, `0x00045F34`, `0x00046538`, `0x00046CE8` | `VERIFIED` | Common LKS threshold (0.5 -> 50 @ 0x804742) |
| `0x018` | 2 | `s16` | `lks_swa_neg_hi_deg` | deg | `1 (s16)` | `0x00804744` | -70 | `0x00042544`, `0x00044388` | `VERIFIED` | Steering wheel angle suppress threshold negative high (-70 deg @ 0x804744) |
| `0x01A` | 2 | `s16` | `lks_swa_neg_lo_deg` | deg | `1 (s16)` | `0x00804746` | -30 | `0x00042544`, `0x00044388` | `VERIFIED` | Steering wheel angle release threshold negative low (-30 deg @ 0x804746) |
| `0x01C` | 2 | `s16` | `lks_swa_pos_hi_deg` | deg | `1 (s16)` | `0x00804748` | 70 | `0x00042544`, `0x00044388` | `VERIFIED` | Steering wheel angle suppress threshold positive high (+70 deg @ 0x804748) |
| `0x01E` | 2 | `s16` | `lks_swa_pos_lo_deg` | deg | `1 (s16)` | `0x0080474A` | 30 | `0x00042544`, `0x00044388` | `VERIFIED` | Steering wheel angle release threshold positive low (+30 deg @ 0x80474A) |
| `0x020` | 4 | `f32` | `lks_turn_sig_suppress_s` | s | `x1000 (u16 ms)` | `0x0080474C` | 2.0 | `0x00042544`, `0x00045268` | `VERIFIED` | Driver override / turn-signal suppression timer (2.0 s -> 2000 ms @ 0x80474C), read by 0x45268 |
| `0x024` | 4 | `f32` | `lks_override_timer_0x024_s` | s | `x1000 (u16 ms)` | `0x0080474E` | 3.0 | `0x00042544`, `0x00045268` | `VERIFIED` | Driver override timer (3.0 s -> 3000 ms @ 0x80474E), read by 0x45268 |
| `0x028` | 4 | `f32` | `lks_override_timer_0x028_s` | s | `x1000 (u16 ms)` | `0x00804750` | 0.5 | `0x00042544`, `0x00045268` | `VERIFIED` | Driver override timer (0.5 s -> 500 ms @ 0x804750), read by 0x45268 |
| `0x02C` | 4 | `f32` | `lks_override_timer_0x02C_s` | s | `x1000 (u16 ms)` | `0x00804752` | 0.0 | `0x00042544`, `0x00045268` | `VERIFIED` | Driver override timer (0.0 s -> 0 ms @ 0x804752), read by 0x45268 |
| `0x030` | 4 | `f32` | `lks_override_timer_0x030_s` | s | `x1000 (u16 ms)` | `0x00804754` | 1.0 | `0x00042544`, `0x00045268` | `VERIFIED` | Driver override timer (1.0 s -> 1000 ms @ 0x804754), read by 0x45268 |
| `0x034` | 4 | `f32` | `lks_override_timer_0x034_s` | s | `x1000 (u16 ms)` | `0x00804756` | 0.15 | `0x00042544`, `0x00045268` | `VERIFIED` | Driver override timer (0.15 s -> 150 ms @ 0x804756), read by 0x45268 |
| `0x038` | 4 | `f32` | `lks_override_timer_0x038_s` | s | `x1000 (u16 ms)` | `0x00804758` | 0.5 | `0x00042544`, `0x00045268` | `VERIFIED` | Driver override timer (0.5 s -> 500 ms @ 0x804758), read by 0x45268 |
| `0x03C` | 1 | `u8` | `lks_cnt_0x03C_u8` | raw | `1 (u8)` | `0x00804A22` | 7 | `0x00042544`, `0x0004A240` | `VERIFIED` | Common LKS counter/threshold (7 @ 0x804A22), read by 0x4A240 |
| `0x03D` | 1 | `u8` | `lks_cnt_0x03D_u8` | raw | `1 (u8)` | `0x00804A23` | 21 | `0x00042544`, `0x0004A1A8` | `VERIFIED` | Common LKS counter/threshold (21 @ 0x804A23), read by 0x4A1A8 |
| `0x03E` | 2 | `u16` | `lks_thresh_0x03E_u16` | raw | `1 (u16)` | `0x0080475A` | 210 | `0x00042544`, `0x0004A1A8` | `VERIFIED` | Common LKS u16 threshold (210 @ 0x80475A), read by 0x4A1A8 |
| `0x040` | 4 | `f32` | `lks_timer_0x040_s` | s | `x1000 (u16 ms)` | `0x0080475C` | 5.0 | `0x00042544`, `0x0004A1A8` | `VERIFIED` | Common LKS timer (5.0 s -> 5000 ms @ 0x80475C) |
| `0x044` | 4 | `f32` | `lks_timer_0x044_s` | s | `x1000 (u16 ms)` | `0x0080475E` | 2.5 | `0x00042544`, `0x0004A370` | `VERIFIED` | Common LKS timer (2.5 s -> 2500 ms @ 0x80475E), read by 0x4A370 |
| `0x048` | 4 | `f32` | `lks_timer_0x048_s` | s | `x1000 (u16 ms)` | `0x00804760` | 2.0 | `0x00042544` | `VERIFIED` | Common LKS timer (2.0 s -> 2000 ms @ 0x804760) |
| `0x04C` | 1 | `u8` | `lks_flag_0x04C_u8` | bool | `1 (u8)` | `0x00804A24` | 1 | `0x00042544`, `0x00045268` | `VERIFIED` | Common LKS enable flag (1 @ 0x804A24), read by 0x45268 |
| `0x04D` | 3 | `pad` | `pad_0x04D` | — | `0` | `NONE` | 00 00 00 | — | `UNUSED` | 4-byte struct alignment padding (3 B, all 0x00 across Rec 0..12, never read) |
| `0x050` | 4 | `f32` | `lks_lane_width_ref_m` | m | `x100 (s16 cm)` | `0x00804762` | 2.9 | `0x00042544`, `0x0004738C`, `0x0004A988` | `VERIFIED` | Reference/nominal lane width parameter (2.9 m -> 290 cm @ 0x804762), read by 0x4A988 |
| `0x054` | 1 | `u8` | `lks_flag_0x054_u8` | bool | `1 (u8)` | `0x00804A25` | 1 | `0x00042544`, `0x0004738C` | `VERIFIED` | Common LKS enable flag (1 @ 0x804A25), read by 0x4738C |
| `0x055` | 3 | `pad` | `pad_0x055` | — | `0` | `NONE` | 00 00 00 | — | `UNUSED` | 4-byte struct alignment padding (3 B, all 0x00 across Rec 0..12, never read) |
| `0x058` | 4 | `f32` | `lks_timer_0x058_u32_s` | s | `x1000 (u32 ms)` | `0x00804708` | 10.0 | `0x00042544`, `0x0004738C` | `VERIFIED` | Common LKS 32-bit timer (10.0 s -> 10000 ms @ 0x804708), read by 0x4738C |
| `0x05C` | 4 | `f32` | `lks_param_0x05C_s32_x1000` | - | `x1000 (s32)` | `0x0080470C` | 1.0 | `0x00042544`, `0x0004738C` | `VERIFIED` | Common LKS signed param (1.0 -> 1000 @ 0x80470C), read by 0x4738C |
| `0x060` | 4 | `f32` | `lks_param_0x060_s32_x1000` | - | `x1000 (s32)` | `0x00804710` | -100.0 | `0x00042544`, `0x0004738C` | `VERIFIED` | Common LKS signed param (-100.0 -> -100000 @ 0x804710), read by 0x4738C |
| `0x064` | 4 | `f32` | `lks_param_0x064_s32_x1000` | - | `x1000 (s32)` | `0x00804714` | 0.1 | `0x00042544`, `0x0004738C` | `VERIFIED` | Common LKS signed param (+0.1 -> +100 @ 0x804714), read by 0x4738C |
| `0x068` | 4 | `f32` | `lks_param_0x068_s32_x1000` | - | `x1000 (s32)` | `0x00804718` | -0.1 | `0x00042544`, `0x0004738C` | `VERIFIED` | Common LKS signed param (-0.1 -> -100 @ 0x804718), read by 0x4738C |
| `0x06C` | 4 | `f32` | `lks_param_0x06C_s16_x100` | m | `x100 (s16 cm)` | `0x00804764` | 0.4 | `0x00042544`, `0x0004738C` | `VERIFIED` | Common LKS distance/width param (0.4 m -> 40 @ 0x804764) |
| `0x070` | 4 | `f32` | `lks_param_0x070_s16_x100` | m | `x100 (s16 cm)` | `0x00804766` | 3.5 | `0x00042544`, `0x00045BB0` | `VERIFIED` | Common LKS lane/dist param (3.5 m -> 350 @ 0x804766), read by 0x45BB0 |
| `0x074` | 4 | `f32` | `lks_param_0x074_s16_x100` | m | `x100 (s16 cm)` | `0x00804768` | 0.5 | `0x00042544`, `0x00045BB0` | `VERIFIED` | Common LKS param (0.5 -> 50 @ 0x804768), read by 0x45BB0 |
| `0x078` | 4 | `f32` | `lks_param_0x078_s16_x100` | m | `x100 (s16 cm)` | `0x0080476A` | 0.4 | `0x00042544`, `0x00045BB0` | `VERIFIED` | Common LKS param (0.4 -> 40 @ 0x80476A), read by 0x45BB0 |
| `0x07C` | 4 | `f32` | `lks_timer_0x07C_s` | s | `x1000 (u16 ms)` | `0x0080476C` | 3.0 | `0x00042544`, `0x00045BB0` | `VERIFIED` | Common LKS timer (3.0 s -> 3000 ms @ 0x80476C), read by 0x45BB0 |
| `0x080` | 4 | `f32` | `ldw_v_min_kph` | km/h | `x100 (s16)` | `0x00804774` | **R5=61.0** (VAR: [59.599998, 64.599998, 60.599998, 61.0]) | `0x00042544`, `0x00046CE8` | `VERIFIED` | LDW minimum arm speed (km/h cluster mode; Rec 5 = 61.0 km/h -> 6100 @ 0x804774) |
| `0x084` | 4 | `f32` | `ldw_v_min_mph` | mph | `x100 (s16)` | `0x00804776` | 37.040001 | `0x00042544`, `0x00046CE8` | `VERIFIED` | LDW minimum arm speed (mph cluster mode; 37.04 mph -> 3704 @ 0x804776) |
| `0x088` | 4 | `f32` | `ldw_v_max_kph` | km/h | `x100 (s16)` | `0x00804770` | 191.0 | `0x00042544`, `0x00046CE8` | `VERIFIED` | LDW maximum arm speed (km/h cluster mode; 191.0 km/h -> 19100 @ 0x804770) |
| `0x08C` | 4 | `f32` | `ldw_v_max_mph` | mph | `x100 (s16)` | `0x00804772` | 119.5 | `0x00042544`, `0x00046CE8` | `VERIFIED` | LDW maximum arm speed (mph cluster mode; 119.5 mph -> 11950 @ 0x804772) |
| `0x090` | 4 | `f32` | `ldw_v_min_hyst_kph` | km/h | `x100 (s16)` | `0x00804778` | **R5=5.0** (VAR: [5.0, 4.3]) | `0x00042544`, `0x00046CE8` | `VERIFIED` | LDW lower speed hysteresis band (km/h; Rec 5 = 5.0 km/h -> disarm @ 56.0 km/h) |
| `0x094` | 4 | `f32` | `ldw_v_min_hyst_mph` | mph | `x100 (s16)` | `0x0080477A` | 3.0 | `0x00042544`, `0x00046CE8` | `VERIFIED` | LDW lower speed hysteresis band (mph; 3.0 mph) |
| `0x098` | 4 | `f32` | `ldw_v_max_hyst_kph` | km/h | `x100 (s16)` | `0x0080477C` | 5.0 | `0x00042544`, `0x00046CE8` | `VERIFIED` | LDW upper speed hysteresis band (km/h; 5.0 km/h) |
| `0x09C` | 4 | `f32` | `ldw_v_max_hyst_mph` | mph | `x100 (s16)` | `0x0080477E` | 3.0 | `0x00042544`, `0x00046CE8` | `VERIFIED` | LDW upper speed hysteresis band (mph; 3.0 mph) |
| `0x0A0` | 4 | `f32` | `ldw_lane_width_min_m` | m | `x100 (s16 cm)` | `0x00804780` | 2.7 | `0x00042544`, `0x00046CE8` | `VERIFIED` | LDW minimum valid lane width (2.7 m -> 270 cm @ 0x804780) |
| `0x0A4` | 4 | `f32` | `ldw_lane_width_max_m` | m | `x100 (s16 cm)` | `0x00804782` | 7.1 | `0x00042544`, `0x00046CE8` | `VERIFIED` | LDW maximum valid lane width (7.1 m -> 710 cm @ 0x804782) |
| `0x0A8` | 1 | `u8` | `ldw_lane_qual_min_pct` | % | `1 (u8)` | `0x00804A27` | 70 | `0x00042544`, `0x00046CE8` | `VERIFIED` | LDW minimum lane quality/confidence threshold (70 @ 0x804A27) |
| `0x0A9` | 1 | `u8` | `ldw_lane_qual_hyst_pct` | % | `1 (u8)` | `0x00804A28` | 20 | `0x00042544`, `0x00046CE8` | `VERIFIED` | LDW lane quality hysteresis (20 @ 0x804A28) |
| `0x0AA` | 2 | `pad` | `pad_0x0AA` | — | `0` | `NONE` | 00 00 | — | `UNUSED` | 4-byte struct alignment padding (2 B, all 0x00 across Rec 0..12, never read) |
| `0x0AC` | 4 | `f32` | `ldw_curv_or_lat_0x0AC` | - | `x1000 (s16)` | `0x00804784` | 3.5 | `0x00042544`, `0x00046CE8` | `VERIFIED` | LDW geometric/curvature limit (3.5 -> 3500 @ 0x804784) |
| `0x0B0` | 4 | `f32` | `ldw_curv_or_lat_0x0B0` | - | `x1000 (s16)` | `0x00804786` | 1.3 | `0x00042544`, `0x00046CE8` | `VERIFIED` | LDW geometric/curvature limit (1.3 -> 1300 @ 0x804786) |
| `0x0B4` | 4 | `f32` | `ldw_curv_or_lat_0x0B4` | - | `x1000 (s16)` | `0x00804788` | -2.0 | `0x00042544`, `0x00046CE8` | `VERIFIED` | LDW geometric/curvature limit (-2.0 -> -2000 @ 0x804788) |
| `0x0B8` | 4 | `f32` | `ldw_geom_0x0B8_m` | m | `x100 (s16 cm)` | `0x0080478A` | 1.0 | `0x00042544`, `0x00046CE8` | `VERIFIED` | LDW geometric threshold (1.0 m -> 100 @ 0x80478A) |
| `0x0BC` | 20 | `f32[5]` | `ldw_set0_inner_lut_x_lane_width_m` | m | `x100 (s16 cm)` | `0x0080478C..+0x12 (even)` | R5=[2.6, 2.8, 3.0, 3.2, 3.4] (VAR: 2 distinct) | `0x00042544`, `0x00047780` | `VERIFIED` | LDW set 0 inner trigger-zone LUT X-axis (lane width [m]), interleaved into RAM |
| `0x0D0` | 20 | `f32[5]` | `ldw_set0_inner_lut_y_offset_m` | m | `x100 (s16 cm)` | `0x0080478E..+0x12 (odd)` | R5=[-0.15, -0.1, 0.0, 0.04, 0.08] (VAR: 3 distinct) | `0x00042544`, `0x00047780` | `VERIFIED` | LDW set 0 inner trigger-zone LUT Y-values (lateral offset [m]) |
| `0x0E4` | 20 | `f32[5]` | `ldw_set0_outer_lut_x_lane_width_m` | m | `x100 (s16 cm)` | `0x008047DC..+0x12 (even)` | R5=[2.6, 2.8, 3.0, 3.2, 3.4] (VAR: 2 distinct) | `0x00042544`, `0x00047780` | `VERIFIED` | LDW set 0 outer trigger-zone LUT X-axis (lane width [m]) |
| `0x0F8` | 20 | `f32[5]` | `ldw_set0_outer_lut_y_offset_m` | m | `x100 (s16 cm)` | `0x008047DE..+0x12 (odd)` | [-0.35, -0.35, -0.35, -0.35, -0.35] | `0x00042544`, `0x00047780` | `VERIFIED` | LDW set 0 outer trigger-zone LUT Y-values (lateral offset [m]) |
| `0x10C` | 4 | `f32` | `ldw_set0_tlc_thresh_s` | s | `x1000 (u16 ms)` | `0x0080482C` | **R5=0.35** (VAR: [0.25, 0.35]) | `0x00042544`, `0x00047780` | `VERIFIED` | LDW set 0 time-to-line-crossing / debounce param [s] |
| `0x110` | 4 | `f32` | `ldw_set0_lat_vel_min_ms` | m/s | `x100 (s16)` | `0x00804834` | **R5=0.35** (VAR: [0.2, 0.35]) | `0x00042544`, `0x00047780` | `VERIFIED` | LDW set 0 lateral velocity / distance param |
| `0x114` | 4 | `f32` | `ldw_set0_param2_x1000` | - | `x1000 (s16)` | `0x0080483C` | **R5=-0.06** (VAR: [-0.1, -0.06]) | `0x00042544`, `0x00047780` | `VERIFIED` | LDW set 0 signed scaled param (-0.06/-0.10) |
| `0x118` | 4 | `f32` | `ldw_set0_param3_x100` | m | `x100 (s16 cm)` | `0x00804844` | **R5=0.15** (VAR: [0.2, 0.15]) | `0x00042544`, `0x00047780` | `VERIFIED` | LDW set 0 lateral threshold param (0.15/0.20) |
| `0x11C` | 4 | `f32` | `ldw_set0_param4_x100` | m | `x100 (s16 cm)` | `0x0080484C` | 0.1 | `0x00042544`, `0x00047780` | `VERIFIED` | LDW set 0 lateral threshold param (0.10) |
| `0x120` | 4 | `f32` | `ldw_set0_param5_x100` | m | `x100 (s16 cm)` | `0x00804854` | 0.1 | `0x00042544`, `0x00047780` | `VERIFIED` | LDW set 0 lateral threshold param (0.10) |
| `0x124` | 4 | `f32` | `ldw_set0_param6_x100` | m | `x100 (s16 cm)` | `0x0080485C` | **R5=0.1** (VAR: [0.1, 0.15]) | `0x00042544`, `0x00047780` | `VERIFIED` | LDW set 0 lateral threshold param (0.10/0.15) |
| `0x128` | 20 | `f32[5]` | `ldw_set0_reset_lut_x_lane_width_m` | m | `x100 (s16 cm)` | `0x00804864..+0x12 (even)` | R5=[2.6, 2.8, 3.0, 3.2, 3.4] (VAR: 2 distinct) | `0x00042544`, `0x00047780` | `VERIFIED` | LDW set 0 reset-hysteresis LUT X-axis (lane width [m]) |
| `0x13C` | 20 | `f32[5]` | `ldw_set0_reset_lut_y_offset_m` | m | `x100 (s16 cm)` | `0x00804866..+0x12 (odd)` | R5=[0.2, 0.3, 0.4, 0.45, 0.5] (VAR: 2 distinct) | `0x00042544`, `0x00047780` | `VERIFIED` | LDW set 0 reset-hysteresis LUT Y-values (return distance [m]) |
| `0x150` | 4 | `f32` | `ldw_set0_reset_margin_m` | m | `x100 (s16 cm)` | `0x008048B4` | 0.1 | `0x00042544`, `0x00047780` | `VERIFIED` | LDW set 0 reset margin (0.10 m) |
| `0x154` | 4 | `f32` | `ldw_set0_reset_timeout_s` | s | `x1000 (u32 ms)` | `0x0080471C` | 120.0 | `0x00042544`, `0x00047780` | `VERIFIED` | LDW set 0 reset timeout (120.0 s -> 120000 ms) |
| `0x158` | 20 | `f32[5]` | `ldw_set1_inner_lut_x_lane_width_m` | m | `x100 (s16 cm)` | `0x008047A0..+0x12 (even)` | R5=[2.6, 2.8, 3.0, 3.2, 3.4] (VAR: 2 distinct) | `0x00042544`, `0x00047780` | `VERIFIED` | LDW set 1 inner trigger-zone LUT X-axis (lane width [m]), interleaved into RAM |
| `0x16C` | 20 | `f32[5]` | `ldw_set1_inner_lut_y_offset_m` | m | `x100 (s16 cm)` | `0x008047A2..+0x12 (odd)` | R5=[-0.15, -0.1, 0.0, 0.04, 0.08] (VAR: 2 distinct) | `0x00042544`, `0x00047780` | `VERIFIED` | LDW set 1 inner trigger-zone LUT Y-values (lateral offset [m]) |
| `0x180` | 20 | `f32[5]` | `ldw_set1_outer_lut_x_lane_width_m` | m | `x100 (s16 cm)` | `0x008047F0..+0x12 (even)` | R5=[2.6, 2.8, 3.0, 3.2, 3.4] (VAR: 2 distinct) | `0x00042544`, `0x00047780` | `VERIFIED` | LDW set 1 outer trigger-zone LUT X-axis (lane width [m]) |
| `0x194` | 20 | `f32[5]` | `ldw_set1_outer_lut_y_offset_m` | m | `x100 (s16 cm)` | `0x008047F2..+0x12 (odd)` | [-0.3, -0.3, -0.3, -0.3, -0.3] | `0x00042544`, `0x00047780` | `VERIFIED` | LDW set 1 outer trigger-zone LUT Y-values (lateral offset [m]) |
| `0x1A8` | 4 | `f32` | `ldw_set1_tlc_thresh_s` | s | `x1000 (u16 ms)` | `0x0080482E` | **R5=0.35** (VAR: [0.25, 0.35]) | `0x00042544`, `0x00047780` | `VERIFIED` | LDW set 1 time-to-line-crossing / debounce param [s] |
| `0x1AC` | 4 | `f32` | `ldw_set1_lat_vel_min_ms` | m/s | `x100 (s16)` | `0x00804836` | **R5=0.35** (VAR: [0.2, 0.35]) | `0x00042544`, `0x00047780` | `VERIFIED` | LDW set 1 lateral velocity / distance param |
| `0x1B0` | 4 | `f32` | `ldw_set1_param2_x1000` | - | `x1000 (s16)` | `0x0080483E` | **R5=-0.06** (VAR: [-0.1, -0.06]) | `0x00042544`, `0x00047780` | `VERIFIED` | LDW set 1 signed scaled param (-0.06/-0.10) |
| `0x1B4` | 4 | `f32` | `ldw_set1_param3_x100` | m | `x100 (s16 cm)` | `0x00804846` | **R5=0.15** (VAR: [0.2, 0.15]) | `0x00042544`, `0x00047780` | `VERIFIED` | LDW set 1 lateral threshold param (0.15/0.20) |
| `0x1B8` | 4 | `f32` | `ldw_set1_param4_x100` | m | `x100 (s16 cm)` | `0x0080484E` | 0.1 | `0x00042544`, `0x00047780` | `VERIFIED` | LDW set 1 lateral threshold param (0.10) |
| `0x1BC` | 4 | `f32` | `ldw_set1_param5_x100` | m | `x100 (s16 cm)` | `0x00804856` | 0.1 | `0x00042544`, `0x00047780` | `VERIFIED` | LDW set 1 lateral threshold param (0.10) |
| `0x1C0` | 4 | `f32` | `ldw_set1_param6_x100` | m | `x100 (s16 cm)` | `0x0080485E` | 0.1 | `0x00042544`, `0x00047780` | `VERIFIED` | LDW set 1 lateral threshold param (0.10/0.15) |
| `0x1C4` | 20 | `f32[5]` | `ldw_set1_reset_lut_x_lane_width_m` | m | `x100 (s16 cm)` | `0x00804878..+0x12 (even)` | R5=[2.6, 2.8, 3.0, 3.2, 3.4] (VAR: 2 distinct) | `0x00042544`, `0x00047780` | `VERIFIED` | LDW set 1 reset-hysteresis LUT X-axis (lane width [m]) |
| `0x1D8` | 20 | `f32[5]` | `ldw_set1_reset_lut_y_offset_m` | m | `x100 (s16 cm)` | `0x0080487A..+0x12 (odd)` | R5=[0.2, 0.3, 0.4, 0.45, 0.5] (VAR: 2 distinct) | `0x00042544`, `0x00047780` | `VERIFIED` | LDW set 1 reset-hysteresis LUT Y-values (return distance [m]) |
| `0x1EC` | 4 | `f32` | `ldw_set1_reset_margin_m` | m | `x100 (s16 cm)` | `0x008048B6` | 0.1 | `0x00042544`, `0x00047780` | `VERIFIED` | LDW set 1 reset margin (0.10 m) |
| `0x1F0` | 4 | `f32` | `ldw_set1_reset_timeout_s` | s | `x1000 (u32 ms)` | `0x00804720` | 120.0 | `0x00042544`, `0x00047780` | `VERIFIED` | LDW set 1 reset timeout (120.0 s -> 120000 ms) |
| `0x1F4` | 4 | `f32` | `ldw_warn_max_dur_s` | s | `x1000 (u16 ms)` | `0x008048BC` | 3.9 | `0x00042544`, `0x0004A7E0` | `VERIFIED` | LDW warning maximum duration timer (3.9 s -> 3900 ms @ 0x8048BC), read by 0x4A7E0 |
| `0x1F8` | 4 | `f32` | `ldw_warn_min_dur_s` | s | `x1000 (u16 ms)` | `0x008048BE` | 0.1 | `0x00042544`, `0x0004A7E0` | `VERIFIED` | LDW warning minimum/debounce duration (0.1 s -> 100 ms @ 0x8048BE), read by 0x4A7E0 |
| `0x1FC` | 20 | `f32[5]` | `ldw_set2_inner_lut_x_lane_width_m` | m | `x100 (s16 cm)` | `0x008047B4..+0x12 (even)` | R5=[2.6, 2.8, 3.0, 3.2, 3.4] (VAR: 2 distinct) | `0x00042544`, `0x00047780` | `VERIFIED` | LDW set 2 inner trigger-zone LUT X-axis (lane width [m]), interleaved into RAM |
| `0x210` | 20 | `f32[5]` | `ldw_set2_inner_lut_y_offset_m` | m | `x100 (s16 cm)` | `0x008047B6..+0x12 (odd)` | [-0.5, -0.5, -0.5, -0.5, -0.5] | `0x00042544`, `0x00047780` | `VERIFIED` | LDW set 2 inner trigger-zone LUT Y-values (lateral offset [m]) |
| `0x224` | 20 | `f32[5]` | `ldw_set2_outer_lut_x_lane_width_m` | m | `x100 (s16 cm)` | `0x00804804..+0x12 (even)` | R5=[2.6, 2.8, 3.0, 3.2, 3.4] (VAR: 2 distinct) | `0x00042544`, `0x00047780` | `VERIFIED` | LDW set 2 outer trigger-zone LUT X-axis (lane width [m]) |
| `0x238` | 20 | `f32[5]` | `ldw_set2_outer_lut_y_offset_m` | m | `x100 (s16 cm)` | `0x00804806..+0x12 (odd)` | [-0.6, -0.6, -0.6, -0.6, -0.6] | `0x00042544`, `0x00047780` | `VERIFIED` | LDW set 2 outer trigger-zone LUT Y-values (lateral offset [m]) |
| `0x24C` | 4 | `f32` | `ldw_set2_tlc_thresh_s` | s | `x1000 (u16 ms)` | `0x00804830` | **R5=0.35** (VAR: [0.1, 0.35]) | `0x00042544`, `0x00047780` | `VERIFIED` | LDW set 2 time-to-line-crossing / debounce param [s] |
| `0x250` | 4 | `f32` | `ldw_set2_lat_vel_min_ms` | m/s | `x100 (s16)` | `0x00804838` | **R5=0.35** (VAR: [0.2, 0.35]) | `0x00042544`, `0x00047780` | `VERIFIED` | LDW set 2 lateral velocity / distance param |
| `0x254` | 4 | `f32` | `ldw_set2_param2_x1000` | - | `x1000 (s16)` | `0x00804840` | **R5=-0.06** (VAR: [-0.2, -0.06]) | `0x00042544`, `0x00047780` | `VERIFIED` | LDW set 2 signed scaled param (-0.06/-0.10) |
| `0x258` | 4 | `f32` | `ldw_set2_param3_x100` | m | `x100 (s16 cm)` | `0x00804848` | **R5=0.15** (VAR: [0.2, 0.15]) | `0x00042544`, `0x00047780` | `VERIFIED` | LDW set 2 lateral threshold param (0.15/0.20) |
| `0x25C` | 4 | `f32` | `ldw_set2_param4_x100` | m | `x100 (s16 cm)` | `0x00804850` | 0.1 | `0x00042544`, `0x00047780` | `VERIFIED` | LDW set 2 lateral threshold param (0.10) |
| `0x260` | 4 | `f32` | `ldw_set2_param5_x100` | m | `x100 (s16 cm)` | `0x00804858` | 0.1 | `0x00042544`, `0x00047780` | `VERIFIED` | LDW set 2 lateral threshold param (0.10) |
| `0x264` | 4 | `f32` | `ldw_set2_param6_x100` | m | `x100 (s16 cm)` | `0x00804860` | 0.1 | `0x00042544`, `0x00047780` | `VERIFIED` | LDW set 2 lateral threshold param (0.10/0.15) |
| `0x268` | 20 | `f32[5]` | `ldw_set2_reset_lut_x_lane_width_m` | m | `x100 (s16 cm)` | `0x0080488C..+0x12 (even)` | R5=[2.6, 2.8, 3.0, 3.2, 3.4] (VAR: 2 distinct) | `0x00042544`, `0x00047780` | `VERIFIED` | LDW set 2 reset-hysteresis LUT X-axis (lane width [m]) |
| `0x27C` | 20 | `f32[5]` | `ldw_set2_reset_lut_y_offset_m` | m | `x100 (s16 cm)` | `0x0080488E..+0x12 (odd)` | R5=[0.2, 0.3, 0.4, 0.45, 0.5] (VAR: 2 distinct) | `0x00042544`, `0x00047780` | `VERIFIED` | LDW set 2 reset-hysteresis LUT Y-values (return distance [m]) |
| `0x290` | 4 | `f32` | `ldw_set2_reset_margin_m` | m | `x100 (s16 cm)` | `0x008048B8` | 0.1 | `0x00042544`, `0x00047780` | `VERIFIED` | LDW set 2 reset margin (0.10 m) |
| `0x294` | 4 | `f32` | `ldw_set2_reset_timeout_s` | s | `x1000 (u32 ms)` | `0x00804724` | 120.0 | `0x00042544`, `0x00047780` | `VERIFIED` | LDW set 2 reset timeout (120.0 s -> 120000 ms) |
| `0x298` | 20 | `f32[5]` | `ldw_set3_inner_lut_x_lane_width_m` | m | `x100 (s16 cm)` | `0x008047C8..+0x12 (even)` | R5=[2.6, 2.8, 3.0, 3.2, 3.4] (VAR: 2 distinct) | `0x00042544`, `0x00047780` | `VERIFIED` | LDW set 3 inner trigger-zone LUT X-axis (lane width [m]), interleaved into RAM |
| `0x2AC` | 20 | `f32[5]` | `ldw_set3_inner_lut_y_offset_m` | m | `x100 (s16 cm)` | `0x008047CA..+0x12 (odd)` | [-0.5, -0.5, -0.5, -0.5, -0.5] | `0x00042544`, `0x00047780` | `VERIFIED` | LDW set 3 inner trigger-zone LUT Y-values (lateral offset [m]) |
| `0x2C0` | 20 | `f32[5]` | `ldw_set3_outer_lut_x_lane_width_m` | m | `x100 (s16 cm)` | `0x00804818..+0x12 (even)` | R5=[2.6, 2.8, 3.0, 3.2, 3.4] (VAR: 2 distinct) | `0x00042544`, `0x00047780` | `VERIFIED` | LDW set 3 outer trigger-zone LUT X-axis (lane width [m]) |
| `0x2D4` | 20 | `f32[5]` | `ldw_set3_outer_lut_y_offset_m` | m | `x100 (s16 cm)` | `0x0080481A..+0x12 (odd)` | [-0.6, -0.6, -0.6, -0.6, -0.6] | `0x00042544`, `0x00047780` | `VERIFIED` | LDW set 3 outer trigger-zone LUT Y-values (lateral offset [m]) |
| `0x2E8` | 4 | `f32` | `ldw_set3_tlc_thresh_s` | s | `x1000 (u16 ms)` | `0x00804832` | **R5=0.35** (VAR: [0.1, 0.35]) | `0x00042544`, `0x00047780` | `VERIFIED` | LDW set 3 time-to-line-crossing / debounce param [s] |
| `0x2EC` | 4 | `f32` | `ldw_set3_lat_vel_min_ms` | m/s | `x100 (s16)` | `0x0080483A` | **R5=0.35** (VAR: [0.2, 0.35]) | `0x00042544`, `0x00047780` | `VERIFIED` | LDW set 3 lateral velocity / distance param |
| `0x2F0` | 4 | `f32` | `ldw_set3_param2_x1000` | - | `x1000 (s16)` | `0x00804842` | **R5=-0.06** (VAR: [-0.2, -0.06]) | `0x00042544`, `0x00047780` | `VERIFIED` | LDW set 3 signed scaled param (-0.06/-0.10) |
| `0x2F4` | 4 | `f32` | `ldw_set3_param3_x100` | m | `x100 (s16 cm)` | `0x0080484A` | **R5=0.15** (VAR: [0.2, 0.15]) | `0x00042544`, `0x00047780` | `VERIFIED` | LDW set 3 lateral threshold param (0.15/0.20) |
| `0x2F8` | 4 | `f32` | `ldw_set3_param4_x100` | m | `x100 (s16 cm)` | `0x00804852` | 0.1 | `0x00042544`, `0x00047780` | `VERIFIED` | LDW set 3 lateral threshold param (0.10) |
| `0x2FC` | 4 | `f32` | `ldw_set3_param5_x100` | m | `x100 (s16 cm)` | `0x0080485A` | 0.1 | `0x00042544`, `0x00047780` | `VERIFIED` | LDW set 3 lateral threshold param (0.10) |
| `0x300` | 4 | `f32` | `ldw_set3_param6_x100` | m | `x100 (s16 cm)` | `0x00804862` | 0.1 | `0x00042544`, `0x00047780` | `VERIFIED` | LDW set 3 lateral threshold param (0.10/0.15) |
| `0x304` | 20 | `f32[5]` | `ldw_set3_reset_lut_x_lane_width_m` | m | `x100 (s16 cm)` | `0x008048A0..+0x12 (even)` | R5=[2.6, 2.8, 3.0, 3.2, 3.4] (VAR: 2 distinct) | `0x00042544`, `0x00047780` | `VERIFIED` | LDW set 3 reset-hysteresis LUT X-axis (lane width [m]) |
| `0x318` | 20 | `f32[5]` | `ldw_set3_reset_lut_y_offset_m` | m | `x100 (s16 cm)` | `0x008048A2..+0x12 (odd)` | R5=[0.2, 0.3, 0.4, 0.45, 0.5] (VAR: 2 distinct) | `0x00042544`, `0x00047780` | `VERIFIED` | LDW set 3 reset-hysteresis LUT Y-values (return distance [m]) |
| `0x32C` | 4 | `f32` | `ldw_set3_reset_margin_m` | m | `x100 (s16 cm)` | `0x008048BA` | 0.1 | `0x00042544`, `0x00047780` | `VERIFIED` | LDW set 3 reset margin (0.10 m) |
| `0x330` | 4 | `f32` | `ldw_set3_reset_timeout_s` | s | `x1000 (u32 ms)` | `0x00804728` | 120.0 | `0x00042544`, `0x00047780` | `VERIFIED` | LDW set 3 reset timeout (120.0 s -> 120000 ms) |
| `0x334` | 4 | `f32` | `lka_v_min_kph` | km/h | `x100 (s16)` | `0x008048C0` | **R5=61.0** (VAR: [59.599998, 64.599998, 60.599998, 61.0]) | `0x00042544`, `0x00046538` | `VERIFIED` | LKA minimum arm speed (km/h cluster mode; Rec 5 = 61.0 km/h -> 6100 @ 0x8048C0) |
| `0x338` | 4 | `f32` | `lka_v_min_mph` | mph | `x100 (s16)` | `0x008048C2` | 37.040001 | `0x00042544`, `0x00046538` | `VERIFIED` | LKA minimum arm speed (mph cluster mode; 37.04 mph -> 3704 @ 0x8048C2) |
| `0x33C` | 4 | `f32` | `lka_v_max_kph` | km/h | `x100 (s16)` | `0x008048C4` | **R5=172.0** (VAR: [173.0, 172.0]) | `0x00042544`, `0x00046538` | `VERIFIED` | LKA maximum arm speed (km/h cluster mode; Rec 5 = 172.0 km/h, Rec 0-3 = 173.0 km/h @ 0x8048C4) |
| `0x340` | 4 | `f32` | `lka_v_max_mph` | mph | `x100 (s16)` | `0x008048C6` | 110.0 | `0x00042544`, `0x00046538` | `VERIFIED` | LKA maximum arm speed (mph cluster mode; 110.0 mph -> 11000 @ 0x8048C6) |
| `0x344` | 4 | `f32` | `lka_v_min_hyst_kph` | km/h | `x100 (s16)` | `0x008048C8` | **R5=5.0** (VAR: [5.0, 4.3]) | `0x00042544`, `0x00046538` | `VERIFIED` | LKA lower speed hysteresis band (km/h; Rec 5 = 5.0 km/h) |
| `0x348` | 4 | `f32` | `lka_v_min_hyst_mph` | mph | `x100 (s16)` | `0x008048CA` | 3.0 | `0x00042544`, `0x00046538` | `VERIFIED` | LKA lower speed hysteresis band (mph; 3.0 mph) |
| `0x34C` | 4 | `f32` | `lka_v_max_hyst_kph` | km/h | `x100 (s16)` | `0x008048CC` | 5.0 | `0x00042544`, `0x00046538` | `VERIFIED` | LKA upper speed hysteresis band (km/h; 5.0 km/h) |
| `0x350` | 4 | `f32` | `lka_v_max_hyst_mph` | mph | `x100 (s16)` | `0x008048CE` | 3.0 | `0x00042544`, `0x00046538` | `VERIFIED` | LKA upper speed hysteresis band (mph; 3.0 mph) |
| `0x354` | 4 | `f32` | `lka_lane_width_min_m` | m | `x100 (s16 cm)` | `0x008048D0` | 2.7 | `0x00042544`, `0x00046538` | `VERIFIED` | LKA minimum valid lane width (2.7 m -> 270 cm @ 0x8048D0) |
| `0x358` | 4 | `f32` | `lka_lane_width_max_m` | m | `x100 (s16 cm)` | `0x008048D2` | 7.1 | `0x00042544`, `0x00046538` | `VERIFIED` | LKA maximum valid lane width (7.1 m -> 710 cm @ 0x8048D2) |
| `0x35C` | 1 | `u8` | `lka_lane_qual_min_pct` | % | `1 (u8)` | `0x00804A29` | 70 | `0x00042544`, `0x00046538` | `VERIFIED` | LKA minimum lane quality threshold (70 @ 0x804A29) |
| `0x35D` | 1 | `u8` | `lka_lane_qual_hyst_pct` | % | `1 (u8)` | `0x00804A2A` | 20 | `0x00042544`, `0x00046538` | `VERIFIED` | LKA lane quality hysteresis (20 @ 0x804A2A) |
| `0x35E` | 2 | `pad` | `pad_0x35E` | — | `0` | `NONE` | 00 00 | — | `UNUSED` | 4-byte struct alignment padding (2 B, all 0x00 across Rec 0..12, never read) |
| `0x360` | 4 | `f32` | `lka_curv_or_lat_0x360` | - | `x1000 (s16)` | `0x008048D4` | 3.5 | `0x00042544`, `0x00046538` | `VERIFIED` | LKA geometric/curvature limit (3.5 -> 3500 @ 0x8048D4) |
| `0x364` | 4 | `f32` | `lka_curv_or_lat_0x364` | - | `x1000 (s16)` | `0x008048D6` | 1.3 | `0x00042544`, `0x00046538` | `VERIFIED` | LKA geometric/curvature limit (1.3 -> 1300 @ 0x8048D6) |
| `0x368` | 4 | `f32` | `lka_curv_or_lat_0x368` | - | `x1000 (s16)` | `0x008048D8` | -2.0 | `0x00042544`, `0x00046538` | `VERIFIED` | LKA geometric/curvature limit (-2.0 -> -2000 @ 0x8048D8) |
| `0x36C` | 1 | `u8` | `lka_flag_0x36C_u8` | bool | `1 (u8)` | `0x00804A2B` | 0 | `0x00042544`, `0x00046538` | `VERIFIED` | LKA gate option flag (0 @ 0x804A2B), read by 0x46538 |
| `0x36D` | 3 | `pad` | `pad_0x36D` | — | `0` | `NONE` | 00 00 00 | — | `UNUSED` | 4-byte struct alignment padding (3 B, all 0x00 across Rec 0..12, never read) |
| `0x370` | 4 | `f32` | `lka_geom_0x370_m` | m | `x100 (s16 cm)` | `0x008048DA` | 1.0 | `0x00042544`, `0x00046538` | `VERIFIED` | LKA geometric threshold (1.0 m -> 100 @ 0x8048DA) |
| `0x374` | 20 | `f32[5]` | `lka_set0_inner_lut_x_lane_width_m` | m | `x100 (s16 cm)` | `0x008048DC..+0x12 (even)` | R5=[2.6, 2.8, 3.0, 3.2, 3.4] (VAR: 2 distinct) | `0x00042544`, `0x000478AC` | `VERIFIED` | LKA set 0 inner trigger-zone LUT X-axis (lane width [m]) |
| `0x388` | 20 | `f32[5]` | `lka_set0_inner_lut_y_offset_m` | m | `x100 (s16 cm)` | `0x008048DE..+0x12 (odd)` | R5=[0.05, 0.1, 0.2, 0.28, 0.35] (VAR: 3 distinct) | `0x00042544`, `0x000478AC` | `VERIFIED` | LKA set 0 inner trigger-zone LUT Y-values (lateral offset [m]) |
| `0x39C` | 20 | `f32[5]` | `lka_set0_outer_lut_x_lane_width_m` | m | `x100 (s16 cm)` | `0x00804904..+0x12 (even)` | R5=[2.6, 2.8, 3.0, 3.2, 3.4] (VAR: 2 distinct) | `0x00042544`, `0x000478AC` | `VERIFIED` | LKA set 0 outer trigger-zone LUT X-axis (lane width [m]) |
| `0x3B0` | 20 | `f32[5]` | `lka_set0_outer_lut_y_offset_m` | m | `x100 (s16 cm)` | `0x00804906..+0x12 (odd)` | [-0.8, -0.8, -0.8, -0.8, -0.8] | `0x00042544`, `0x000478AC` | `VERIFIED` | LKA set 0 outer trigger-zone LUT Y-values (lateral offset [m]) |
| `0x3C4` | 4 | `f32` | `lka_set0_tlc_thresh_s` | s | `x1000 (u16 ms)` | `0x0080492C` | **R5=0.35** (VAR: [0.25, 0.35]) | `0x00042544`, `0x000478AC` | `VERIFIED` | LKA set 0 time-to-line-crossing / debounce param [s] |
| `0x3C8` | 4 | `f32` | `lka_set0_lat_vel_min_ms` | m/s | `x100 (s16)` | `0x00804930` | **R5=0.35** (VAR: [0.2, 0.35]) | `0x00042544`, `0x000478AC` | `VERIFIED` | LKA set 0 lateral velocity / distance param |
| `0x3CC` | 4 | `f32` | `lka_set0_param2_x1000` | - | `x1000 (s16)` | `0x00804934` | **R5=-0.06** (VAR: [-0.2, -0.06]) | `0x00042544`, `0x000478AC` | `VERIFIED` | LKA set 0 signed scaled param (-0.06/-0.20) |
| `0x3D0` | 4 | `f32` | `lka_set0_param3_x100` | m | `x100 (s16 cm)` | `0x00804938` | **R5=0.15** (VAR: [0.2, 0.15]) | `0x00042544`, `0x000478AC` | `VERIFIED` | LKA set 0 lateral threshold param (0.15/0.20) |
| `0x3D4` | 4 | `f32` | `lka_set0_param4_x100` | m | `x100 (s16 cm)` | `0x0080493C` | 1.0 | `0x00042544`, `0x000478AC` | `VERIFIED` | LKA set 0 lateral threshold param (1.00) |
| `0x3D8` | 4 | `f32` | `lka_set0_param5_x100` | m | `x100 (s16 cm)` | `0x00804940` | 0.1 | `0x00042544`, `0x000478AC` | `VERIFIED` | LKA set 0 lateral threshold param (0.10) |
| `0x3DC` | 4 | `f32` | `lka_set0_param6_x100` | m | `x100 (s16 cm)` | `0x00804944` | **R5=0.15** (VAR: [0.15, 0.1]) | `0x00042544`, `0x000478AC` | `VERIFIED` | LKA set 0 lateral threshold param (0.15/0.10) |
| `0x3E0` | 20 | `f32[5]` | `lka_set0_reset_lut_x_lane_width_m` | m | `x100 (s16 cm)` | `0x00804948..+0x12 (even)` | R5=[2.6, 2.8, 3.0, 3.2, 3.4] (VAR: 2 distinct) | `0x00042544`, `0x000478AC` | `VERIFIED` | LKA set 0 reset-hysteresis LUT X-axis (lane width [m]) |
| `0x3F4` | 20 | `f32[5]` | `lka_set0_reset_lut_y_offset_m` | m | `x100 (s16 cm)` | `0x0080494A..+0x12 (odd)` | R5=[0.2, 0.3, 0.4, 0.45, 0.5] (VAR: 2 distinct) | `0x00042544`, `0x000478AC` | `VERIFIED` | LKA set 0 reset-hysteresis LUT Y-values (return distance [m]) |
| `0x408` | 4 | `f32` | `lka_set0_reset_margin_m` | m | `x100 (s16 cm)` | `0x00804970` | 0.1 | `0x00042544`, `0x000478AC` | `VERIFIED` | LKA set 0 reset margin (0.10 m) |
| `0x40C` | 4 | `f32` | `lka_set0_reset_timeout_s` | s | `x1000 (u32 ms)` | `0x0080472C` | 120.0 | `0x00042544`, `0x000478AC` | `VERIFIED` | LKA set 0 reset timeout (120.0 s -> 120000 ms) |
| `0x410` | 20 | `f32[5]` | `lka_set1_inner_lut_x_lane_width_m` | m | `x100 (s16 cm)` | `0x008048F0..+0x12 (even)` | R5=[2.6, 2.8, 3.0, 3.2, 3.4] (VAR: 2 distinct) | `0x00042544`, `0x000478AC` | `VERIFIED` | LKA set 1 inner trigger-zone LUT X-axis (lane width [m]) |
| `0x424` | 20 | `f32[5]` | `lka_set1_inner_lut_y_offset_m` | m | `x100 (s16 cm)` | `0x008048F2..+0x12 (odd)` | R5=[0.05, 0.1, 0.2, 0.28, 0.35] (VAR: 2 distinct) | `0x00042544`, `0x000478AC` | `VERIFIED` | LKA set 1 inner trigger-zone LUT Y-values (lateral offset [m]) |
| `0x438` | 20 | `f32[5]` | `lka_set1_outer_lut_x_lane_width_m` | m | `x100 (s16 cm)` | `0x00804918..+0x12 (even)` | R5=[2.6, 2.8, 3.0, 3.2, 3.4] (VAR: 2 distinct) | `0x00042544`, `0x000478AC` | `VERIFIED` | LKA set 1 outer trigger-zone LUT X-axis (lane width [m]) |
| `0x44C` | 20 | `f32[5]` | `lka_set1_outer_lut_y_offset_m` | m | `x100 (s16 cm)` | `0x0080491A..+0x12 (odd)` | [-0.8, -0.8, -0.8, -0.8, -0.8] | `0x00042544`, `0x000478AC` | `VERIFIED` | LKA set 1 outer trigger-zone LUT Y-values (lateral offset [m]) |
| `0x460` | 4 | `f32` | `lka_set1_tlc_thresh_s` | s | `x1000 (u16 ms)` | `0x0080492E` | **R5=0.35** (VAR: [0.25, 0.35]) | `0x00042544`, `0x000478AC` | `VERIFIED` | LKA set 1 time-to-line-crossing / debounce param [s] |
| `0x464` | 4 | `f32` | `lka_set1_lat_vel_min_ms` | m/s | `x100 (s16)` | `0x00804932` | **R5=0.35** (VAR: [0.2, 0.35]) | `0x00042544`, `0x000478AC` | `VERIFIED` | LKA set 1 lateral velocity / distance param |
| `0x468` | 4 | `f32` | `lka_set1_param2_x1000` | - | `x1000 (s16)` | `0x00804936` | **R5=-0.06** (VAR: [-0.2, -0.06]) | `0x00042544`, `0x000478AC` | `VERIFIED` | LKA set 1 signed scaled param (-0.06/-0.20) |
| `0x46C` | 4 | `f32` | `lka_set1_param3_x100` | m | `x100 (s16 cm)` | `0x0080493A` | **R5=0.15** (VAR: [0.2, 0.15]) | `0x00042544`, `0x000478AC` | `VERIFIED` | LKA set 1 lateral threshold param (0.15/0.20) |
| `0x470` | 4 | `f32` | `lka_set1_param4_x100` | m | `x100 (s16 cm)` | `0x0080493E` | 1.0 | `0x00042544`, `0x000478AC` | `VERIFIED` | LKA set 1 lateral threshold param (1.00) |
| `0x474` | 4 | `f32` | `lka_set1_param5_x100` | m | `x100 (s16 cm)` | `0x00804942` | 0.1 | `0x00042544`, `0x000478AC` | `VERIFIED` | LKA set 1 lateral threshold param (0.10) |
| `0x478` | 4 | `f32` | `lka_set1_param6_x100` | m | `x100 (s16 cm)` | `0x00804946` | **R5=0.15** (VAR: [0.15, 0.1]) | `0x00042544`, `0x000478AC` | `VERIFIED` | LKA set 1 lateral threshold param (0.15/0.10) |
| `0x47C` | 20 | `f32[5]` | `lka_set1_reset_lut_x_lane_width_m` | m | `x100 (s16 cm)` | `0x0080495C..+0x12 (even)` | R5=[2.6, 2.8, 3.0, 3.2, 3.4] (VAR: 2 distinct) | `0x00042544`, `0x000478AC` | `VERIFIED` | LKA set 1 reset-hysteresis LUT X-axis (lane width [m]) |
| `0x490` | 20 | `f32[5]` | `lka_set1_reset_lut_y_offset_m` | m | `x100 (s16 cm)` | `0x0080495E..+0x12 (odd)` | R5=[0.2, 0.3, 0.4, 0.45, 0.5] (VAR: 2 distinct) | `0x00042544`, `0x000478AC` | `VERIFIED` | LKA set 1 reset-hysteresis LUT Y-values (return distance [m]) |
| `0x4A4` | 4 | `f32` | `lka_set1_reset_margin_m` | m | `x100 (s16 cm)` | `0x00804972` | 0.1 | `0x00042544`, `0x000478AC` | `VERIFIED` | LKA set 1 reset margin (0.10 m) |
| `0x4A8` | 4 | `f32` | `lka_set1_reset_timeout_s` | s | `x1000 (u32 ms)` | `0x00804730` | 120.0 | `0x00042544`, `0x000478AC` | `VERIFIED` | LKA set 1 reset timeout (120.0 s -> 120000 ms) |
| `0x4AC` | 4 | `f32` | `lka_intervention_max_hold_s` | s | `x1000 (u16 ms)` | `0x00804974` | **R5=6.0** (VAR: [3.7, 6.0]) | `0x00042544`, `0x000493C8` | `VERIFIED` | LKA maximum single-intervention hold duration (Rec 5 = 6.0 s -> 6000 ms, Rec 0-3 = 3.7 s @ 0x804974) |
| `0x4B0` | 4 | `f32` | `lka_intervention_min_hold_s` | s | `x1000 (u16 ms)` | `0x00804976` | 1.0 | `0x00042544`, `0x000493C8` | `VERIFIED` | LKA minimum intervention/cooldown timer (1.0 s -> 1000 ms @ 0x804976) |
| `0x4B4` | 4 | `f32` | `lka_timer_0x4B4_s` | s | `x1000 (u16 ms)` | `0x00804978` | 0.1 | `0x00042544` | `VERIFIED` | LKA intervention timing parameter (0.1 s -> 100 ms @ 0x804978) |
| `0x4B8` | 4 | `f32` | `lka_timer_0x4B8_s` | s | `x1000 (u16 ms)` | `0x0080497A` | 1.0 | `0x00042544` | `VERIFIED` | LKA intervention timing parameter (1.0 s -> 1000 ms @ 0x80497A) |
| `0x4BC` | 4 | `f32` | `lka_timer_0x4BC_s` | s | `x1000 (u16 ms)` | `0x0080497C` | 0.5 | `0x00042544`, `0x000493C8` | `VERIFIED` | LKA intervention timing parameter (0.5 s -> 500 ms @ 0x80497C) |
| `0x4C0` | 1 | `u8` | `lka_flag_0x4C0_u8` | bool | `1 (u8)` | `0x00804A2C` | 1 | `0x00042544`, `0x00048540` | `VERIFIED` | LKA hands-off/intervention enable flag (1 @ 0x804A2C), read by 0x48540 |
| `0x4C1` | 3 | `pad` | `pad_0x4C1` | — | `0` | `NONE` | 00 00 00 | — | `UNUSED` | 4-byte struct alignment padding (3 B, all 0x00 across Rec 0..12, never read) |
| `0x4C4` | 4 | `f32` | `lka_escalation_t0_s` | s | `x1000 (u16 ms)` | `0x00804982` | 2.0 | `0x00042544`, `0x00048540` | `VERIFIED` | LKA 3-stage escalation timer[0] (2.0 s -> 2000 ms @ 0x804982), loop @ 0x43C1C |
| `0x4C8` | 4 | `f32` | `lka_escalation_t1_s` | s | `x1000 (u16 ms)` | `0x00804984` | 4.0 | `0x00042544` | `VERIFIED` | LKA 3-stage escalation timer[1] (4.0 s -> 4000 ms @ 0x804984), loop @ 0x43C1C |
| `0x4CC` | 4 | `f32` | `lka_escalation_t2_s` | s | `x1000 (u16 ms)` | `0x00804986` | **R5=65.0** (VAR: [6.0, 65.0]) | `0x00042544` | `VERIFIED` | LKA 3-stage escalation timer[2] (Rec 5 = 65.0 s -> 65000 ms, Rec 0-3 = 6.0 s @ 0x804986) |
| `0x4D0` | 4 | `f32` | `lka_param_0x4D0_s16_x100` | - | `x100 (s16)` | `0x0080497E` | 30.0 | `0x00042544`, `0x00048540` | `VERIFIED` | LKA controller parameter (30.0 -> 3000 @ 0x80497E), read by 0x48540 |
| `0x4D4` | 4 | `f32` | `lka_timer_0x4D4_s` | s | `x1000 (u16 ms)` | `0x00804980` | 1.0 | `0x00042544`, `0x00048540` | `VERIFIED` | LKA timer parameter (1.0 s -> 1000 ms @ 0x804980), read by 0x48540 |
| `0x4D8` | 1 | `u8` | `lka_bool_0x4D8_u8` | bool | `bool (u8)` | `0x00804A2D` | 1 | `0x00042544`, `0x000479BC` | `VERIFIED` | LKA boolean option normalized (!=0 -> 1 @ 0x804A2D) at 0x43BFC, read by 0x479BC |
| `0x4D9` | 3 | `pad` | `pad_0x4D9` | — | `0` | `NONE` | 00 00 00 | — | `UNUSED` | 4-byte struct alignment padding (3 B, all 0x00 across Rec 0..12, never read) |
| `0x4DC` | 20 | `f32[5]` | `lka_sec_lut0_x_lane_width_m` | m | `x100 (s16 cm)` | `0x00804988..0x0080499A (even)` | [2.6, 2.8, 3.0, 3.2, 3.4] | `0x00042544`, `0x00049310` | `VERIFIED` | LKA secondary LUT 0 X-axis (lane width [m]) |
| `0x4F0` | 20 | `f32[5]` | `lka_sec_lut0_y_offset_m` | m | `x100 (s16 cm)` | `0x0080498A..0x0080499C (odd)` | [0.25, 0.3, 0.4, 0.48, 0.55] | `0x00042544`, `0x00049310` | `VERIFIED` | LKA secondary LUT 0 Y-values ([0.25,0.30,0.40,0.48,0.55] m) |
| `0x504` | 20 | `f32[5]` | `lka_sec_lut1_x_lane_width_m` | m | `x100 (s16 cm)` | `0x0080499C..0x008049AE (even)` | [2.6, 2.8, 3.0, 3.2, 3.4] | `0x00042544`, `0x00049310` | `VERIFIED` | LKA secondary LUT 1 X-axis (lane width [m]) |
| `0x518` | 20 | `f32[5]` | `lka_sec_lut1_y_offset_m` | m | `x100 (s16 cm)` | `0x0080499E..0x008049B0 (odd)` | [0.25, 0.3, 0.4, 0.48, 0.55] | `0x00042544`, `0x00049310` | `VERIFIED` | LKA secondary LUT 1 Y-values ([0.25,0.30,0.40,0.48,0.55] m) |
| `0x52C` | 4 | `f32` | `lka_lut2_param_a0` | - | `x1000 (s16)` | `0x008049B0` | 0.0 | `0x00042544`, `0x00049310` | `VERIFIED` | LKA secondary trigger parameter[0] (0.0 @ 0x8049B0), selected by 0x49310 |
| `0x530` | 4 | `f32` | `lka_lut2_param_a1` | - | `x1000 (s16)` | `0x008049B2` | 0.0 | `0x00042544` | `VERIFIED` | LKA secondary trigger parameter[1] (0.0 @ 0x8049B2), selected by 0x49310 |
| `0x534` | 4 | `f32` | `lka_lut2_param_b0` | - | `x100 (s16)` | `0x008049B4` | 0.0 | `0x00042544`, `0x00049310` | `VERIFIED` | LKA secondary trigger offset[0] (0.0 @ 0x8049B4), selected by 0x49310 |
| `0x538` | 4 | `f32` | `lka_lut2_param_b1` | - | `x100 (s16)` | `0x008049B6` | 0.0 | `0x00042544` | `VERIFIED` | LKA secondary trigger offset[1] (0.0 @ 0x8049B6), selected by 0x49310 |
| `0x53C` | 1 | `u8` | `lka_bool_0x53C_u8` | bool | `bool (u8)` | `0x00804A2E` | **R5=1** (VAR: [0, 1]) | `0x00042544`, `0x000493C8` | `VERIFIED` | LKA feature flag (Rec 4-12 = 1, Rec 0-3 = 0 -> normalized @ 0x804A2E at 0x43D64), read by 0x493C8 |
| `0x53D` | 1 | `u8` | `lka_bool_0x53D_u8` | bool | `bool (u8)` | `0x00804A2F` | 1 | `0x00042544`, `0x00049790` | `VERIFIED` | LKA feature flag (1 -> normalized @ 0x804A2F at 0x43D80), read by 0x49790 |
| `0x53E` | 2 | `pad` | `pad_0x53E` | — | `0` | `NONE` | 00 00 | — | `UNUSED` | 4-byte struct alignment padding (2 B, all 0x00 across Rec 0..12, never read) |
| `0x540` | 4 | `f32` | `lka_timer_0x540_s` | s | `x1000 (u16 ms)` | `0x008049B8` | 3.0 | `0x00042544`, `0x00049790` | `VERIFIED` | LKA timer (3.0 s -> 3000 ms @ 0x8049B8), read by 0x49790 |
| `0x544` | 4 | `f32` | `lka_timer_0x544_s` | s | `x1000 (u16 ms)` | `0x008049BA` | 3.0 | `0x00042544`, `0x00049790` | `VERIFIED` | LKA timer (3.0 s -> 3000 ms @ 0x8049BA), read by 0x49790 |
| `0x548` | 4 | `f32` | `lka_curv_thresh_0x548` | 1/m | `x100000 (s16)` | `0x008049BC` | 0.01 | `0x00042544`, `0x00048C38` | `VERIFIED` | LKA small curvature/rate threshold (0.01 -> 1000 @ 0x8049BC), read by 0x48C38 |
| `0x54C` | 4 | `f32` | `lka_lpf_cutoff_hz` | Hz | `100000*(1-1/(1+2*pi*f*0.02))` | `0x008049BE` | 0.1 | `0x00042544`, `0x00048C38` | `VERIFIED` | LKA 1st-order low-pass filter cutoff frequency (0.1 Hz -> alpha @ 0x8049BE), computed @ 0x43DF0..0x43E30 |
| `0x550` | 4 | `f32` | `lka_ctrl_0x550_x1000` | - | `x1000 (s16)` | `0x008049C0` | 0.3 | `0x00042544`, `0x00048C38` | `VERIFIED` | LKA lateral controller param (0.3 -> 300 @ 0x8049C0), read by 0x48C38 |
| `0x554` | 4 | `f32` | `lka_ctrl_0x554_x1000` | - | `x1000 (s16)` | `0x008049C2` | 0.1 | `0x00042544`, `0x00048C38` | `VERIFIED` | LKA lateral controller param (0.1 -> 100 @ 0x8049C2), read by 0x48C38 |
| `0x558` | 4 | `f32` | `lka_timer_0x558_s` | s | `x1000 (u16 ms)` | `0x008049C4` | 0.5 | `0x00042544`, `0x00048C38` | `VERIFIED` | LKA timer (0.5 s -> 500 ms @ 0x8049C4), read by 0x48C38 |
| `0x55C` | 4 | `f32` | `lka_timer_0x55C_s` | s | `x1000 (u16 ms)` | `0x008049C6` | 0.5 | `0x00042544`, `0x00048C38` | `VERIFIED` | LKA timer (0.5 s -> 500 ms @ 0x8049C6), read by 0x48C38 |
| `0x560` | 1 | `u8` | `lka_cnt_0x560_u8` | raw | `1 (u8)` | `0x00804A30` | 3 | `0x00042544`, `0x0004886C` | `VERIFIED` | LKA state counter/mode (3 @ 0x804A30), read by 0x4886C |
| `0x561` | 3 | `pad` | `pad_0x561` | — | `0` | `NONE` | 00 00 00 | — | `UNUSED` | 4-byte struct alignment padding (3 B, all 0x00 across Rec 0..12, never read) |
| `0x564` | 4 | `f32` | `lka_ctrl_0x564_x100` | - | `x100 (s16)` | `0x008049C8` | 0.1 | `0x00042544`, `0x0004886C` | `VERIFIED` | LKA param (0.1 -> 10 @ 0x8049C8), read by 0x4886C |
| `0x568` | 4 | `f32` | `lka_ctrl_0x568_x100` | - | `x100 (s16)` | `0x008049CA` | 0.1 | `0x00042544`, `0x0004886C` | `VERIFIED` | LKA param (0.1 -> 10 @ 0x8049CA), read by 0x4886C |
| `0x56C` | 1 | `u8` | `lka_flag_0x56C_u8` | bool | `1 (u8)` | `0x00804A31` | 1 | `0x00042544`, `0x0004886C` | `VERIFIED` | LKA flag (1 @ 0x804A31), read by 0x4886C |
| `0x56D` | 3 | `pad` | `pad_0x56D` | — | `0` | `NONE` | 00 00 00 | — | `UNUSED` | 4-byte struct alignment padding (3 B, all 0x00 across Rec 0..12, never read) |
| `0x570` | 4 | `f32` | `lka_timer_0x570_s` | s | `x1000 (u16 ms)` | `0x008049CC` | 0.1 | `0x00042544`, `0x0004886C` | `VERIFIED` | LKA timer (0.1 s -> 100 ms @ 0x8049CC), read by 0x4886C |
| `0x574` | 4 | `f32` | `lka_timer_0x574_s` | s | `x1000 (u16 ms)` | `0x008049CE` | 2.0 | `0x00042544`, `0x0004886C` | `VERIFIED` | LKA timer (2.0 s -> 2000 ms @ 0x8049CE), read by 0x4886C |
| `0x578` | 1 | `u8` | `lka_cnt_0x578_u8` | raw | `1 (u16)` | `0x008049D0` | 3 | `0x00042544`, `0x0004886C` | `VERIFIED` | LKA counter/threshold (3 -> u16 @ 0x8049D0), read by 0x4886C |
| `0x579` | 3 | `pad` | `pad_0x579` | — | `0` | `NONE` | 00 00 00 | — | `UNUSED` | 4-byte struct alignment padding (3 B, all 0x00 across Rec 0..12, never read) |
| `0x57C` | 4 | `f32` | `lka_ctrl_0x57C_x100` | - | `x100 (s16)` | `0x008049D2` | 0.15 | `0x00042544`, `0x00048BA8` | `VERIFIED` | LKA param (0.15 -> 15 @ 0x8049D2), read by 0x48BA8 |
| `0x580` | 4 | `f32` | `lka_ctrl_0x580_x100` | - | `x100 (s16)` | `0x008049D4` | 0.2 | `0x00042544`, `0x00048BA8` | `VERIFIED` | LKA param (0.2 -> 20 @ 0x8049D4), read by 0x48BA8 |
| `0x584` | 4 | `f32` | `lka_timer_0x584_s` | s | `x1000 (u16 ms)` | `0x008049D6` | 0.25 | `0x00042544`, `0x00048BA8` | `VERIFIED` | LKA timer (0.25 s -> 250 ms @ 0x8049D6), read by 0x48BA8 |
| `0x588` | 4 | `f32` | `lka_ctrl_0x588_x100` | - | `x100 (s16)` | `0x008049D8` | 0.3 | `0x00042544`, `0x000487E4`, `0x00048B48` | `VERIFIED` | LKA param (0.3 -> 30 @ 0x8049D8), read by 0x487E4/0x48B48 |
| `0x58C` | 4 | `f32` | `lka_ctrl_0x58C_x100` | - | `x100 (s16)` | `0x008049DA` | **R5=0.25** (VAR: [0.2, 0.25]) | `0x00042544`, `0x00048B48` | `VERIFIED` | LKA variant-tuned param (Rec 5 = 0.25, Rec 0-4 = 0.2 -> @ 0x8049DA), read by 0x487E4/0x48B48 |
| `0x590` | 4 | `f32` | `lka_ctrl_0x590_x100` | - | `x100 (s16)` | `0x008049DC` | 0.5 | `0x00042544`, `0x000487E4` | `VERIFIED` | LKA param (0.5 -> 50 @ 0x8049DC), read by 0x487E4 |
| `0x594` | 4 | `f32` | `lka_ctrl_0x594_x100` | - | `x100 (s16)` | `0x008049DE` | 0.5 | `0x00042544`, `0x000487E4` | `VERIFIED` | LKA param (0.5 -> 50 @ 0x8049DE), read by 0x487E4 |
| `0x598` | 4 | `f32` | `lca_v_min_kph` | km/h | `x100 (s16)` | `0x008049E4` | 80.0 | `0x00042544`, `0x00045F34` | `VERIFIED` | LCA minimum arm speed (km/h cluster mode; stock 80.0 km/h -> 8000 @ 0x8049E4) |
| `0x59C` | 4 | `f32` | `lca_v_min_mph` | mph | `x100 (s16)` | `0x008049E6` | 50.0 | `0x00042544`, `0x00045F34` | `VERIFIED` | LCA minimum arm speed (mph cluster mode; stock 50.0 mph -> 5000 @ 0x8049E6) |
| `0x5A0` | 4 | `f32` | `lca_v_max_kph` | km/h | `x100 (s16)` | `0x008049E0` | 180.0 | `0x00042544`, `0x00045F34` | `VERIFIED` | LCA maximum arm speed (km/h cluster mode; stock 180.0 km/h -> 18000 @ 0x8049E0) |
| `0x5A4` | 4 | `f32` | `lca_v_max_mph` | mph | `x100 (s16)` | `0x008049E2` | 110.0 | `0x00042544`, `0x00045F34` | `VERIFIED` | LCA maximum arm speed (mph cluster mode; stock 110.0 mph -> 11000 @ 0x8049E2) |
| `0x5A8` | 4 | `f32` | `lca_v_min_hyst_kph` | km/h | `x100 (s16)` | `0x008049E8` | 5.0 | `0x00042544`, `0x00045F34` | `VERIFIED` | LCA lower speed hysteresis band (km/h; stock 5.0 km/h -> disarm @ 75.0 km/h @ 0x8049E8) |
| `0x5AC` | 4 | `f32` | `lca_v_min_hyst_mph` | mph | `x100 (s16)` | `0x008049EA` | 3.0 | `0x00042544`, `0x00045F34` | `VERIFIED` | LCA lower speed hysteresis band (mph; stock 3.0 mph @ 0x8049EA) |
| `0x5B0` | 4 | `f32` | `lca_v_max_hyst_kph` | km/h | `x100 (s16)` | `0x008049EC` | 5.0 | `0x00042544`, `0x00045F34` | `VERIFIED` | LCA upper speed hysteresis band (km/h; stock 5.0 km/h @ 0x8049EC) |
| `0x5B4` | 4 | `f32` | `lca_v_max_hyst_mph` | mph | `x100 (s16)` | `0x008049EE` | 3.0 | `0x00042544`, `0x00045F34` | `VERIFIED` | LCA upper speed hysteresis band (mph; stock 3.0 mph @ 0x8049EE) |
| `0x5B8` | 4 | `f32` | `lca_lane_width_min_m` | m | `x100 (s16 cm)` | `0x008049F0` | 3.0 | `0x00042544`, `0x00045F34` | `VERIFIED` | LCA minimum valid lane width (3.0 m -> 300 cm @ 0x8049F0) |
| `0x5BC` | 4 | `f32` | `lca_lane_width_max_m` | m | `x100 (s16 cm)` | `0x008049F2` | 5.0 | `0x00042544`, `0x00045F34` | `VERIFIED` | LCA maximum valid lane width (5.0 m -> 500 cm @ 0x8049F2) |
| `0x5C0` | 1 | `u8` | `lca_lane_qual_min_pct` | % | `1 (u8)` | `0x00804A32` | 70 | `0x00042544`, `0x00045F34` | `VERIFIED` | LCA minimum lane quality threshold (70 @ 0x804A32) |
| `0x5C1` | 1 | `u8` | `lca_lane_qual_hyst_pct` | % | `1 (u8)` | `0x00804A33` | 20 | `0x00042544`, `0x00045F34` | `VERIFIED` | LCA lane quality hysteresis (20 @ 0x804A33) |
| `0x5C2` | 2 | `pad` | `pad_0x5C2` | — | `0` | `NONE` | 00 00 | — | `UNUSED` | 4-byte struct alignment padding (2 B, all 0x00 across Rec 0..12, never read) |
| `0x5C4` | 4 | `f32` | `lca_curv_or_lat_0x5C4` | - | `x1000 (s16)` | `0x008049F4` | 3.0 | `0x00042544`, `0x00045F34` | `VERIFIED` | LCA geometric/curvature limit (3.0 -> 3000 @ 0x8049F4) |
| `0x5C8` | 4 | `f32` | `lca_curv_or_lat_0x5C8` | - | `x1000 (s16)` | `0x008049F6` | 2.0 | `0x00042544`, `0x00045F34` | `VERIFIED` | LCA geometric/curvature limit (2.0 -> 2000 @ 0x8049F6) |
| `0x5CC` | 4 | `f32` | `lca_curv_or_lat_0x5CC` | - | `x1000 (s16)` | `0x008049F8` | -2.0 | `0x00042544`, `0x00045F34` | `VERIFIED` | LCA geometric/curvature limit (-2.0 -> -2000 @ 0x8049F8) |
| `0x5D0` | 4 | `f32` | `lca_timer_0x5D0_s` | s | `x1000 (u16 ms)` | `0x008049FA` | 10.0 | `0x00042544` | `VERIFIED` | LCA timer (10.0 s -> 10000 ms @ 0x8049FA) |
| `0x5D4` | 4 | `f32` | `lca_geom_0x5D4_m` | m | `x100 (s16 cm)` | `0x008049FC` | 1.0 | `0x00042544`, `0x00045F34` | `VERIFIED` | LCA geometric threshold (1.0 m -> 100 @ 0x8049FC) |
| `0x5D8` | 4 | `f32` | `lca_timer_0x5D8_s` | s | `x1000 (u16 ms)` | `0x008049FE` | 5.0 | `0x00042544`, `0x00045F34` | `VERIFIED` | LCA timer (5.0 s -> 5000 ms @ 0x8049FE) |
| `0x5DC` | 4 | `f32` | `lca_curv_or_rate_0x5DC` | - | `x10000 (s32)` | `0x00804734` | 0.02 | `0x00042544`, `0x000493C8` | `VERIFIED` | LCA 32-bit scaled param (0.02 -> 200 @ 0x804734), read by 0x493C8 |
| `0x5E0` | 12 | `f32[3]` | `lca_stage_timers_s` | s | `x1000 (u16 ms)` | `0x00804A00..0x00804A05` | [2.0, 4.0, 6.0] | `0x00042544`, `0x00048690` | `VERIFIED` | LCA 3-stage timers ([2.0, 4.0, 6.0] s -> [2000, 4000, 6000] ms) |
| `0x5EC` | 4 | `f32` | `lca_param_0x5EC_x100` | - | `x100 (s16)` | `0x00804A06` | 2.0 | `0x00042544`, `0x000490F4` | `VERIFIED` | LCA parameter (2.0 -> 200 @ 0x804A06), read by 0x490F4 |
| `0x5F0` | 4 | `f32` | `lca_blend_time_s` | s | `x1000 (u16 ms)` | `0x00804A08` | 0.5 | `0x00042544`, `0x00049258` | `VERIFIED` | LCA lateral target blend time (0.5 s -> 500 ms @ 0x804A08), read by 0x49258 |
| `0x5F4` | 4 | `f32` | `lca_lat_target_offset_m` | m | `x100 (s16 cm)` | `0x00804A0A` | **R5=0.0** (VAR: [0.3, 0.38, 0.0]) | `0x00042544`, `0x000491A8` | `VERIFIED` | LCA lateral target offset (Rec 4-12 = 0.0 m, Rec 1-3 = 0.38 m, Rec 0 = 0.30 m @ 0x804A0A), read by 0x491A8 |
| `0x5F8` | 4 | `f32` | `lca_lookahead_v_ref_kph` | km/h | `x100 (s16)` | `0x00804A0C` | **R5=50.0** (VAR: [40.0, 50.0, 30.0]) | `0x00042544`, `0x00049040` | `VERIFIED` | LCA lookahead speed/distance reference (Rec 5 = 50.0, Rec 0 = 40.0, Rec 9 = 30.0 @ 0x804A0C), read by 0x49040 |
| `0x5FC` | 4 | `f32` | `lca_T_LA_s` | s | `x1000 (u16 ms)` | `0x00804A0E` | **R5=0.5** (VAR: [1.4, 0.5]) | `0x00042544`, `0x00049040` | `VERIFIED` | LCA lookahead time T_LA (Rec 5 = 0.5 s -> 500 ms, Rec 0 = 1.4 s @ 0x804A0E), read by 0x49040 |
| `0x600` | 4 | `f32` | `lca_L_max_m` | m | `x100 (s16 cm)` | `0x00804A10` | **R5=60.0** (VAR: [150.0, 60.0, 40.0]) | `0x00042544`, `0x00049040` | `VERIFIED` | LCA max lookahead distance L_max (Rec 5 = 60.0 m -> 6000 cm, Rec 0 = 150 m, Rec 9 = 40 m @ 0x804A10; NOT a speed gate!) |
| `0x604` | 4 | `f32` | `lca_L_min_m` | m | `x100 (s16 cm)` | `0x00804A12` | 10.0 | `0x00042544`, `0x00049040` | `VERIFIED` | LCA min lookahead distance L_min (10.0 m -> 1000 cm @ 0x804A12), read by 0x49040 |
| `0x608` | 4 | `f32` | `lca_lookahead_param_0x608` | - | `x100 (s16)` | `0x00804A14` | 3.0 | `0x00042544`, `0x00049040` | `VERIFIED` | LCA lookahead parameter (3.0 -> 300 @ 0x804A14), read by 0x49040 |
| `0x60C` | 4 | `f32` | `lca_lookahead_param_0x60C` | - | `x100 (s16)` | `0x00804A16` | 1.0 | `0x00042544`, `0x00049040` | `VERIFIED` | LCA lookahead parameter (1.0 -> 100 @ 0x804A16), read by 0x49040 |
| `0x610` | 4 | `f32` | `lca_K_lat` | - | `x100 (s16)` | `0x00804A18` | 1.0 | `0x00042544`, `0x00048E70` | `VERIFIED` | LCA lateral error gain K_lat (1.0 -> 100 @ 0x804A18), multiplied by lat_err/L_la @ 0x48EF4 |
| `0x614` | 4 | `f32` | `lca_K_head0` | - | `x100 (s16)` | `0x00804A1A, 0x00804A1C` | **R5=0.4** (VAR: [0.4, 0.3]) | `0x00042544`, `0x00048E70` | `VERIFIED` | LCA LIVE heading gain K_head0 (Rec 5 = 0.4, Rec 9 = 0.3 -> written to BOTH 0x804A1A & 0x804A1C @ 0x4432C), read by 0x48E70 |
| `0x618` | 4 | `f32` | `lca_K_head1_DEAD` | - | `unused` | `NONE` | **R5=0.4** (VAR: [0.8, 0.4, 0.3]) | — | `UNUSED` | DEAD field (never read by 0x00042544 or any M32R code): 0x44314 writes +0x614 (K_head0) to BOTH 0x804A1A & 0x804A1C and skips +0x618 completely. |
| `0x61C` | 4 | `f32` | `lca_blend_ramp_rate` | 1/s | `x100 (s16)` | `0x00804A1E` | 0.1 | `0x00042544`, `0x00048F98` | `VERIFIED` | LCA heading-gain blend ramp rate (0.1 -> 10 @ 0x804A1E), read by 0x48F98 |
| `0x620` | 4 | `f32` | `lca_K_curv` | - | `x100 (s16)` | `0x00804A20` | **R5=0.8** (VAR: [1.0, 0.8]) | `0x00042544`, `0x00048E70` | `VERIFIED` | LCA curvature feedforward gain K_curv (Rec 5 = 0.8, Rec 0 = 1.0 -> @ 0x804A20), read by 0x48F1C |

---

## 5. Family `TSR_HOST` — `Rec 13` (`0x35C` = 860 B)

- **Purpose:** Traffic Sign Recognition (TSR) Host Filtering, Sign Class Confidence, Speed-Limit Persistence Distance Tables & NAVI Fusion
- **Loader Pointer(s):** `{'base': '0x0082C224'}` | **Valid Flag(s):** `['0x0082C239']`
- **Staging / Permanent RAM:** `0x0082C240 (permanent)` → `0x0082C240..0x0082C59B`
- **Unpacker / Entry Consumers:** `0x0009A414 / 0x00093580 / 0x00093788`

| Offset | Size | Type | Name | Units | Scale / Conv | RAM Dest | Stock Value(s) | Consumers | Status | Description |
|---|---:|---|---|---|---|---|---|---|---|---|
| `0x000` | 136 | `f32[34]` | `tsr_sign_conf_thresh` | - | `1 (f32)` | `r8+0x08C..0x113` | [0.6, 0.6, …, 0.6, 0.6] (34 vals) | `0x0009A5EC` | `VERIFIED` | TSR confidence thresholds for 34 sign classes (all 0.60), copied by loop @ 0x9A5EC |
| `0x088` | 1 | `u8` | `tsr_param_0x088_u8` | - | `utof` | `r8+0x158` | 10 | `0x0009A6A8` | `VERIFIED` | TSR uint8 parameter converted to f32 (stock 10) @ 0x9A6A8 |
| `0x089` | 3 | `pad` | `pad_0x089` | — | `0` | `NONE` | 00 00 00 | — | `UNUSED` | 3-byte alignment padding (all 0x00, never read) |
| `0x08C` | 4 | `f32` | `tsr_param_0x08C_f32` | - | `1 (f32)` | `r8+0x15C` | 0.5 | `0x0009A6BC` | `VERIFIED` | TSR float32 threshold (stock 0.5) @ 0x9A6BC |
| `0x090` | 1 | `u8` | `tsr_flag_0x090_u8` | bool | `1 (u8)` | `r8+0x275` | 1 | `0x0009A864` | `VERIFIED` | TSR enable/mode flag (stock 1) @ 0x9A864 |
| `0x091` | 7 | `pad` | `pad_0x091` | — | `0` | `NONE` | 00 00 00 00 00 00 00 | — | `UNUSED` | 7-byte alignment/reserved padding (all 0x00, never read) |
| `0x098` | 6 | `u16[3]` | `tsr_max_dist_grp1_m` | m | `1 (u16)` | `r8+0x276..0x27B` | [5000, 5000, 5000] | `0x0009A87C` | `VERIFIED` | TSR 3x max persistence distance [m] (5000, 5000, 5000 m), loop @ 0x9A870 |
| `0x09E` | 8 | `u16[4]` | `tsr_max_dist_grp2_m` | m | `1 (u16)` | `r8+0x27C..0x283, r9+0x16` | [5000, 5000, 5000, 5000] | `0x0009A8A8`, `0x0009363C` | `VERIFIED` | TSR 4x max persistence distance [m] (5000, 5000, 5000, 5000 m), loop @ 0x9A89C; element [0] also read @ 0x9363C |
| `0x0A6` | 2 | `pad` | `pad_0x0A6` | — | `0` | `NONE` | 00 00 | — | `UNUSED` | 2-byte alignment padding (all 0x00, never read) |
| `0x0A8` | 296 | `f32[74]` | `tsr_persist_dist_tbl_kph_m` | m | `1 (f32[37][2])` | `r8+0x284..0x3AB` | [100.0, 200.0, …, 1100.0, 2200.0] (74 vals) | `0x0009A8CC` | `VERIFIED` | TSR 37x2 (min_m, max_m) sign persistence distance table (km/h / primary), copied by nested loop @ 0x9A8C8..0x9A908 |
| `0x1D0` | 296 | `f32[74]` | `tsr_persist_dist_tbl_mph_m` | m | `1 (f32[37][2])` | `r8+0x3AC..0x4D3` | [100.0, 200.0, …, 1100.0, 2200.0] (74 vals) | `0x0009A914` | `VERIFIED` | TSR 37x2 (min_m, max_m) sign persistence distance table (mph / secondary), copied by nested loop @ 0x9A910..0x9A950 |
| `0x2F8` | 1 | `u8` | `tsr_flag_0x2F8_u8` | raw | `1 (u8)` | `r8+0x268` | 0 | `0x0009A82C` | `VERIFIED` | TSR mode/flag byte (stock 0) @ 0x9A82C |
| `0x2F9` | 1 | `u8` | `tsr_param_0x2F9_u8` | - | `utof` | `r8+0x26C` | 60 | `0x0009A838` | `VERIFIED` | TSR uint8 converted to f32 (stock 60) @ 0x9A838 |
| `0x2FA` | 1 | `u8` | `tsr_param_0x2FA_u8` | - | `utof` | `r8+0x270` | 50 | `0x0009A848` | `VERIFIED` | TSR uint8 converted to f32 (stock 50) @ 0x9A848 |
| `0x2FB` | 1 | `u8` | `tsr_flag_0x2FB_u8` | raw | `1 (u8)` | `r8+0x274` | 0 | `0x0009A858` | `VERIFIED` | TSR mode/flag byte (stock 0) @ 0x9A858 |
| `0x2FC` | 1 | `u8` | `tsr_param_0x2FC_u8` | - | `utof` | `r8+0x588` | 30 | `0x0009AA48` | `VERIFIED` | TSR uint8 converted to f32 (stock 30) @ 0x9AA48 |
| `0x2FD` | 13 | `u8[13]` | `tsr_speed_margin_kph_13` | km/h | `u8->u32` | `r8+0x508..0x53B` | [20, 20, …, 30, 30] (13 vals) | `0x0009A980` | `VERIFIED` | TSR 13-element speed step/margin table [20..30] paired with +0x310 distance table, loop @ 0x9A958 |
| `0x30A` | 6 | `u8[6]` | `tsr_speed_margin_mph_6` | mph | `u8->u32` | `r8+0x554..0x56B` | [10, 15, 15, 20, 20, 20] | `0x0009A9CC` | `VERIFIED` | TSR 6-element speed step/margin table [10..20] paired with +0x32A distance table, loop @ 0x9A9A4 |
| `0x310` | 26 | `u16[13]` | `tsr_dist_curve_kph_13_m` | m | `utof` | `r8+0x4D4..0x507` | [50, 50, …, 700, 800] (13 vals) | `0x0009A960` | `VERIFIED` | TSR 13-element distance table [50..800 m] converted to f32, loop @ 0x9A958 |
| `0x32A` | 12 | `u16[6]` | `tsr_dist_curve_mph_6_m` | m | `utof` | `r8+0x53C..0x553` | [50, 150, 200, 300, 500, 700] | `0x0009A9B0` | `VERIFIED` | TSR 6-element distance table [50..700 m] converted to f32, loop @ 0x9A9A4 |
| `0x336` | 1 | `u8` | `tsr_param_0x336_u8` | raw | `1 (u8)` | `r8+0x57D` | 0 | `0x0009AA38` | `VERIFIED` | TSR byte parameter (stock 0) @ 0x9AA38 |
| `0x337` | 1 | `u8` | `tsr_param_0x337_u8` | raw | `1 (u8)` | `r8+0x57C` | 3 | `0x0009AA2C` | `VERIFIED` | TSR byte parameter (stock 3) @ 0x9AA2C |
| `0x338` | 2 | `u16` | `tsr_dist_0x338_m` | m | `utof` | `r8+0x56C` | 250 | `0x0009A9F4` | `VERIFIED` | TSR u16 distance/threshold converted to f32 (stock 250) @ 0x9A9F4 |
| `0x33A` | 2 | `u16` | `tsr_dist_0x33A_m` | m | `utof` | `r8+0x570` | 200 | `0x0009AA04` | `VERIFIED` | TSR u16 distance/threshold converted to f32 (stock 200) @ 0x9AA04 |
| `0x33C` | 1 | `u8` | `tsr_cnt_0x33C_u8` | raw | `u8->u32` | `r8+0x574` | 15 | `0x0009AA14` | `VERIFIED` | TSR u8 parameter stored as u32 (stock 15) @ 0x9AA14 |
| `0x33D` | 1 | `u8` | `tsr_cnt_0x33D_u8` | raw | `u8->u32` | `r8+0x578` | 10 | `0x0009AA20` | `VERIFIED` | TSR u8 parameter stored as u32 (stock 10) @ 0x9AA20 |
| `0x33E` | 1 | `u8` | `tsr_cnt_0x33E_u8` | raw | `u8->u32` | `r8+0x1AC` | 50 | `0x0009A790` | `VERIFIED` | TSR u8 parameter stored as u32 (stock 50) @ 0x9A790 |
| `0x33F` | 1 | `u8` | `tsr_cnt_0x33F_u8` | raw | `u8->u32` | `r8+0x1B0` | 20 | `0x0009A79C` | `VERIFIED` | TSR u8 parameter stored as u32 (stock 20) @ 0x9A79C |
| `0x340` | 2 | `u16` | `tsr_param_0x340_u16` | raw | `u16->u32` | `r8+0x1B4` | 330 | `0x0009A7A8` | `VERIFIED` | TSR u16 parameter stored as u32 (stock 330 = 0x014A) @ 0x9A7A8 |
| `0x342` | 1 | `u8` | `tsr_mode_0x342_u8` | bool | `1 (u8)` | `r8+0x1BC, 0x829398+0x1D` | 1 | `0x0009A7C0`, `0x000937D4` | `VERIFIED` | TSR mode/enable flag (stock 1) @ 0x9A7C0 & 0x937D4 |
| `0x343` | 1 | `u8` | `tsr_mode_0x343_u8` | bool | `1 (u8)` | `r8+0x170, 0x829398+0x1C` | 1 | `0x0009A6F4`, `0x000937C8` | `VERIFIED` | TSR mode/enable flag (stock 1) @ 0x9A6F4 & 0x937C8 |
| `0x344` | 2 | `u16` | `tsr_param_0x344_u16` | raw | `u16->u32` | `r8+0x1B8` | 100 | `0x0009A7B4` | `VERIFIED` | TSR u16 parameter stored as u32 (stock 100) @ 0x9A7B4 |
| `0x346` | 1 | `u8` | `tsr_flag_0x346_u8` | bool | `1 (u8)` | `r8+0x080` | 0 | `0x0009A5D8` | `VERIFIED` | TSR enable/option flag (stock 0) @ 0x9A5D8 |
| `0x347` | 1 | `u8` | `tsr_fusion_flag_0x347_u8` | bool | `1 (u8)` | `r9+0x01` | 1 | `0x000935B8` | `VERIFIED` | TSR fusion/NAVI enable flag (stock 1) @ 0x935B8 |
| `0x348` | 4 | `f32` | `tsr_fusion_scale_0x348` | - | `1 (f32)` | `r9+0x04` | 1.0 | `0x000935C4` | `VERIFIED` | TSR fusion float32 parameter (stock 1.0) @ 0x935C4 |
| `0x34C` | 2 | `u16` | `tsr_fusion_0x34C_u16` | raw | `1 (u16)` | `r9+0x08` | 50 | `0x000935D0` | `VERIFIED` | TSR fusion u16 parameter (stock 50) @ 0x935D0 |
| `0x34E` | 2 | `u16` | `tsr_fusion_0x34E_u16` | raw | `1 (u16)` | `r9+0x0A` | 10 | `0x000935DC` | `VERIFIED` | TSR fusion u16 parameter (stock 10) @ 0x935DC |
| `0x350` | 2 | `u16` | `tsr_fusion_0x350_u16` | raw | `1 (u16)` | `r9+0x0C` | 500 | `0x000935E8` | `VERIFIED` | TSR fusion u16 parameter (stock 500) @ 0x935E8 |
| `0x352` | 2 | `u16` | `tsr_fusion_0x352_u16` | raw | `1 (u16)` | `r9+0x0E` | 50 | `0x000935F4` | `VERIFIED` | TSR fusion u16 parameter (stock 50) @ 0x935F4 |
| `0x354` | 1 | `u8` | `tsr_fusion_0x354_u8` | raw | `1 (u8)` | `r9+0x10` | 1 | `0x00093600` | `VERIFIED` | TSR fusion u8 parameter (stock 1) @ 0x93600 |
| `0x355` | 1 | `u8` | `tsr_fusion_0x355_u8` | raw | `1 (u8)` | `r9+0x11` | 1 | `0x0009360C` | `VERIFIED` | TSR fusion u8 parameter (stock 1) @ 0x9360C |
| `0x356` | 1 | `u8` | `tsr_fusion_0x356_u8` | raw | `1 (u8)` | `r9+0x12` | 0 | `0x00093618` | `VERIFIED` | TSR fusion u8 parameter (stock 0) @ 0x93618 |
| `0x357` | 1 | `u8` | `tsr_fusion_0x357_u8` | raw | `1 (u8)` | `r9+0x13` | 0 | `0x00093624` | `VERIFIED` | TSR fusion u8 parameter (stock 0) @ 0x93624 |
| `0x358` | 1 | `u8` | `tsr_fusion_0x358_u8` | raw | `1 (u8)` | `r9+0x14` | 70 | `0x00093630` | `VERIFIED` | TSR fusion u8 parameter (stock 70) @ 0x93630 |
| `0x359` | 3 | `pad` | `pad_0x359` | — | `0` | `NONE` | 00 00 00 | — | `UNUSED` | 3-byte trailing struct alignment padding (all 0x00, never read) |

---

## 6. Family `DAS_CORE` — `Rec 14..16` (`0x3F8` = 1016 B)

- **Purpose:** Driver Alert System (DAS / Driver Monitoring, formerly mislabelled Block B / AHB) feeding HS 0x298 b5 signals 78..81 via 0x0003C0B0 -> 0x82C6A4
- **Loader Pointer(s):** `{'base': '0x0082C210'}` | **Valid Flag(s):** `['0x0082C234']`
- **Staging / Permanent RAM:** `0x0081983C` → `0x008041B0..0x0080467F`
- **Unpacker / Entry Consumers:** `0x00039CC8`

| Offset | Size | Type | Name | Units | Scale / Conv | RAM Dest | Stock Value(s) | Consumers | Status | Description |
|---|---:|---|---|---|---|---|---|---|---|---|
| `0x000` | 1 | `u8` | `das_param_0x000` | - | `utof` | `0x008041E8` | 0 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x00039CDC -> 0x008041E8 |
| `0x001` | 1 | `u8` | `das_param_0x001` | - | `utof` | `0x008041E4` | 1 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x00039CEC -> 0x008041E4 |
| `0x002` | 1 | `u8` | `das_param_0x002` | - | `utof` | `0x008041EC` | 0 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x00039CFC -> 0x008041EC |
| `0x003` | 1 | `u8` | `das_param_0x003` | - | `1 (u8)` | `0x0080467A` | 0 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x00039D0C -> 0x0080467A |
| `0x004` | 4 | `f32` | `das_param_0x004` | - | `1 (f32)` | `0x0080449C` | 0.1 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x00039D18 -> 0x0080449C |
| `0x008` | 4 | `f32` | `das_unused_0x008_f32` | - | `unused` | `NONE` | 5e-05 | — | `UNUSED` | DEAD field (0.00005f): never read by 0x00039CC8 (skips directly from +0x004 to +0x018) |
| `0x00C` | 4 | `f32` | `das_unused_0x00C_f32` | - | `unused` | `NONE` | 0.00015 | — | `UNUSED` | DEAD field (0.00015f): never read by 0x00039CC8 |
| `0x010` | 4 | `f32` | `das_unused_0x010_f32` | - | `unused` | `NONE` | 0.0003 | — | `UNUSED` | DEAD field (0.00030f): never read by 0x00039CC8 |
| `0x014` | 1 | `u8` | `das_unused_0x014_u8` | raw | `unused` | `NONE` | 50 | — | `UNUSED` | DEAD field (50 = 0x32): never read by 0x00039CC8 |
| `0x015` | 3 | `pad` | `pad_0x015` | — | `0` | `NONE` | 00 00 00 | — | `UNUSED` | 3-byte alignment padding after dead +0x014 (all 0x00, never read) |
| `0x018` | 4 | `f32` | `das_param_0x018` | - | `1 (f32)` | `0x00804414` | 0.25 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x00039D24 -> 0x00804414 |
| `0x01C` | 1 | `u8` | `das_param_0x01C` | - | `utof` | `0x00804220` | 10 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x00039D30 -> 0x00804220 |
| `0x01D` | 1 | `u8` | `das_param_0x01D` | - | `utof` | `0x00804224` | 40 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x00039D40 -> 0x00804224 |
| `0x01E` | 2 | `pad` | `pad_0x01E` | — | `0` | `NONE` | 00 00 | — | `UNUSED` | Struct alignment padding (2 B, all 0x00 across Rec 14..16, never read) |
| `0x020` | 4 | `f32` | `das_param_0x020` | - | `1 (f32)` | `0x00804488` | 0.07 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x00039D50 -> 0x00804488 |
| `0x024` | 4 | `f32` | `das_param_0x024` | - | `1 (f32)` | `0x00804668` | 0.25 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x00039D5C -> 0x00804668 |
| `0x028` | 4 | `f32` | `das_param_0x028` | - | `1 (f32)` | `0x008041D8` | 0.15 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x00039D68 -> 0x008041D8 |
| `0x02C` | 4 | `f32` | `das_param_0x02C` | - | `1 (f32)` | `0x008041DC` | 0.05 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x00039D74 -> 0x008041DC |
| `0x030` | 1 | `u8` | `das_param_0x030` | - | `utof` | `0x00804230` | 10 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x00039D80 -> 0x00804230 |
| `0x031` | 1 | `u8` | `das_param_0x031` | - | `utof` | `0x00804240` | 80 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x00039D90 -> 0x00804240 |
| `0x032` | 1 | `u8` | `das_param_0x032` | - | `utof` | `0x0080422C` | 15 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x00039DA0 -> 0x0080422C |
| `0x033` | 1 | `u8` | `das_param_0x033` | - | `utof` | `0x00804428` | 1 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x00039DB0 -> 0x00804428 |
| `0x034` | 4 | `f32` | `das_param_0x034` | - | `1 (f32)` | `0x0080437C` | 1.5 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x00039DC0 -> 0x0080437C |
| `0x038` | 4 | `f32` | `das_param_0x038` | - | `1 (f32)` | `0x00804368` | 0.2 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x00039DCC -> 0x00804368 |
| `0x03C` | 4 | `f32` | `das_param_0x03C` | - | `1 (f32)` | `0x00804374` | 0.4 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x00039DD8 -> 0x00804374 |
| `0x040` | 4 | `f32` | `das_param_0x040` | - | `1 (f32)` | `0x00804370` | 0.05 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x00039DE4 -> 0x00804370 |
| `0x044` | 4 | `f32` | `das_param_0x044` | - | `1 (f32)` | `0x00804494` | 0.01 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x00039DF0 -> 0x00804494 |
| `0x048` | 4 | `f32` | `das_param_0x048` | - | `1 (f32)` | `0x00804490` | 0.1 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x00039DFC -> 0x00804490 |
| `0x04C` | 2 | `u16` | `das_param_0x04C` | - | `utof` | `0x0080424C` | 150 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x00039E08 -> 0x0080424C |
| `0x04E` | 2 | `pad` | `pad_0x04E` | — | `0` | `NONE` | 00 00 | — | `UNUSED` | Struct alignment padding (2 B, all 0x00 across Rec 14..16, never read) |
| `0x050` | 4 | `f32` | `das_param_0x050` | - | `1 (f32)` | `0x00804378` | 3.6 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x00039E18 -> 0x00804378 |
| `0x054` | 4 | `f32` | `das_param_0x054` | - | `1 (f32)` | `0x0080448C` | 0.7 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x00039E24 -> 0x0080448C |
| `0x058` | 4 | `f32` | `das_param_0x058` | - | `1 (f32)` | `0x00804364` | 0.3 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x00039E30 -> 0x00804364 |
| `0x05C` | 4 | `f32` | `das_param_0x05C` | - | `1 (f32)` | `0x00804638` | 1.0 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x00039E3C -> 0x00804638 |
| `0x060` | 4 | `f32` | `das_param_0x060` | - | `1 (f32)` | `0x00804604` | 0.9 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x00039E48 -> 0x00804604 |
| `0x064` | 1 | `u8` | `das_param_0x064` | - | `utof` | `0x00804268` | 30 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x00039E54 -> 0x00804268 |
| `0x065` | 3 | `pad` | `pad_0x065` | — | `0` | `NONE` | 00 00 00 | — | `UNUSED` | Struct alignment padding (3 B, all 0x00 across Rec 14..16, never read) |
| `0x068` | 4 | `f32` | `das_param_0x068` | - | `1 (f32)` | `0x00804424` | 0.4 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x00039E64 -> 0x00804424 |
| `0x06C` | 4 | `f32` | `das_param_0x06C` | - | `1 (f32)` | `0x008044BC` | 5.0 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x00039E70 -> 0x008044BC |
| `0x070` | 4 | `f32` | `das_param_0x070` | - | `1 (f32)` | `0x008044B8` | 2.0 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x00039E7C -> 0x008044B8 |
| `0x074` | 4 | `f32` | `das_param_0x074` | - | `1 (f32)` | `0x008044B4` | 0.016 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x00039E88 -> 0x008044B4 |
| `0x078` | 4 | `f32` | `das_param_0x078` | - | `1 (f32)` | `0x0080446C` | 0.05 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x00039E94 -> 0x0080446C |
| `0x07C` | 4 | `f32` | `das_param_0x07C` | - | `1 (f32)` | `0x00804470` | 0.2 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x00039EA0 -> 0x00804470 |
| `0x080` | 4 | `f32` | `das_param_0x080` | - | `1 (f32)` | `0x00804420` | 0.5 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x00039EAC -> 0x00804420 |
| `0x084` | 4 | `f32` | `das_param_0x084` | - | `1 (f32)` | `0x0080441C` | 0.8 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x00039EB8 -> 0x0080441C |
| `0x088` | 4 | `f32` | `das_param_0x088` | - | `1 (f32)` | `0x00804418` | 1.0 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x00039EC4 -> 0x00804418 |
| `0x08C` | 4 | `f32` | `das_param_0x08C` | - | `1 (f32)` | `0x00804660` | 10.0 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x00039ED0 -> 0x00804660 |
| `0x090` | 1 | `u8` | `das_param_0x090` | - | `utof` | `0x008042BC` | 50 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x00039EDC -> 0x008042BC |
| `0x091` | 3 | `pad` | `pad_0x091` | — | `0` | `NONE` | 00 00 00 | — | `UNUSED` | Struct alignment padding (3 B, all 0x00 across Rec 14..16, never read) |
| `0x094` | 4 | `f32` | `das_param_0x094` | - | `1 (f32)` | `0x00804474` | 0.05 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x00039EEC -> 0x00804474 |
| `0x098` | 4 | `f32` | `das_param_0x098` | - | `1 (f32)` | `0x00804484` | 0.05 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x00039EF8 -> 0x00804484 |
| `0x09C` | 4 | `f32` | `das_param_0x09C` | - | `1 (f32)` | `0x00804480` | 0.1 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x00039F04 -> 0x00804480 |
| `0x0A0` | 4 | `f32` | `das_param_0x0A0` | - | `1 (f32)` | `0x008041F8` | 0.1 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x00039F10 -> 0x008041F8 |
| `0x0A4` | 4 | `f32` | `das_param_0x0A4` | - | `1 (f32)` | `0x008041F4` | 0.1 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x00039F1C -> 0x008041F4 |
| `0x0A8` | 4 | `f32` | `das_param_0x0A8` | - | `1 (f32)` | `0x0080447C` | 0.03 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x00039F28 -> 0x0080447C |
| `0x0AC` | 4 | `f32` | `das_param_0x0AC` | - | `1 (f32)` | `0x00804478` | 0.3 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x00039F34 -> 0x00804478 |
| `0x0B0` | 2 | `u16` | `das_param_0x0B0` | - | `utof` | `0x0080435C` | 500 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x00039F40 -> 0x0080435C |
| `0x0B2` | 14 | `u16[7]` | `das_alert_lut1_x` | raw | `utof` | `0x008043B4..0x008043CF` | [450, 500, 550, 700, 900, 901, 1000] | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS curve 1 X-axis (7x u16 -> f32: [450,500,550,700,900,901,1000]) |
| `0x0C0` | 14 | `u16[7]` | `das_alert_lut1_y` | raw | `utof` | `0x00804308..0x00804323` | [500, 500, 120, 100, 80, 0, 0] | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS curve 1 Y-values (7x u16 -> f32: [500,500,120,100,80,0,0]) |
| `0x0CE` | 14 | `u16[7]` | `das_alert_lut2_x` | raw | `utof` | `0x008043F4..0x0080440F` | [250, 300, 350, 450, 600, 601, 700] | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS curve 2 X-axis (7x u16 -> f32: [250,300,350,450,600,601,700]) |
| `0x0DC` | 14 | `u16[7]` | `das_alert_lut2_y` | raw | `utof` | `0x00804340..0x0080435B` | [500, 500, 99, 76, 58, 0, 0] | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS curve 2 Y-values (7x u16 -> f32: [500,500,99,76,58,0,0]) |
| `0x0EA` | 14 | `u16[7]` | `das_alert_lut3_x` | raw | `utof` | `0x008043D4..0x008043EF` | [50, 100, 150, 200, 300, 301, 400] | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS curve 3 X-axis (7x u16 -> f32: [50,100,150,200,300,301,400]) |
| `0x0F8` | 14 | `u16[7]` | `das_alert_lut3_y` | raw | `utof` | `0x00804324..0x0080433F` | [500, 500, 40, 30, 20, 0, 0] | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS curve 3 Y-values (7x u16 -> f32: [500,500,40,30,20,0,0]) |
| `0x106` | 2 | `u16` | `das_param_0x106` | - | `utof` | `0x008043D0` | 1000 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x00039FF8 -> 0x008043D0 |
| `0x108` | 4 | `f32` | `das_param_0x108` | - | `1 (f32)` | `0x00804640` | 15.0 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A008 -> 0x00804640 |
| `0x10C` | 16 | `f32[4]` | `das_speed_timer1_x_ms` | m/s | `1 (f32)` | `0x008042C8..0x008042D7` | [0.0, 25.0, 30.5, 40.0] | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS speed-timer table 1 X-axis ([0, 25.0, 30.5, 40.0] m/s) |
| `0x11C` | 8 | `u16[4]` | `das_speed_timer1_y_ms` | ms | `utof` | `0x008042D8..0x008042E7` | [6000, 6000, 6000, 6000] | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS speed-timer table 1 Y-values ([6000, 6000, 6000, 6000] ms) |
| `0x124` | 2 | `u16` | `das_param_0x124` | - | `utof` | `0x00804410` | 600 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A058 -> 0x00804410 |
| `0x126` | 2 | `pad` | `pad_0x126` | — | `0` | `NONE` | 00 00 | — | `UNUSED` | Struct alignment padding (2 B, all 0x00 across Rec 14..16, never read) |
| `0x128` | 4 | `f32` | `das_param_0x128` | - | `1 (f32)` | `0x00804648` | 12.0 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A068 -> 0x00804648 |
| `0x12C` | 8 | `f32[2]` | `das_speed_timer2_x_ms` | m/s | `1 (f32)` | `0x008042F8..0x008042FF` | [0.0, 40.0] | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS speed-timer table 2 X-axis ([0, 40.0] m/s) |
| `0x134` | 4 | `u16[2]` | `das_speed_timer2_y_ms` | ms | `utof` | `0x00804300..0x00804307` | [3000, 3000] | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS speed-timer table 2 Y-values ([3000, 3000] ms) |
| `0x138` | 2 | `u16` | `das_param_0x138` | - | `utof` | `0x008043F0` | 250 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A0B8 -> 0x008043F0 |
| `0x13A` | 2 | `pad` | `pad_0x13A` | — | `0` | `NONE` | 00 00 | — | `UNUSED` | Struct alignment padding (2 B, all 0x00 across Rec 14..16, never read) |
| `0x13C` | 4 | `f32` | `das_param_0x13C` | - | `1 (f32)` | `0x00804644` | 10.0 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A0C8 -> 0x00804644 |
| `0x140` | 8 | `f32[2]` | `das_speed_timer3_x_ms` | m/s | `1 (f32)` | `0x008042E8..0x008042EF` | [0.0, 40.0] | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS speed-timer table 3 X-axis ([0, 40.0] m/s) |
| `0x148` | 4 | `u16[2]` | `das_speed_timer3_y_ms` | ms | `utof` | `0x008042F0..0x008042F7` | [500, 500] | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS speed-timer table 3 Y-values ([500, 500] ms) |
| `0x14C` | 4 | `f32` | `das_param_0x14C` | - | `1 (f32)` | `0x00804498` | 0.1 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A118 -> 0x00804498 |
| `0x150` | 4 | `f32` | `das_param_0x150` | - | `1 (f32)` | `0x00804618` | 0.3 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A124 -> 0x00804618 |
| `0x154` | 1 | `u8` | `das_param_0x154` | - | `utof` | `0x0080420C` | 1 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A130 -> 0x0080420C |
| `0x155` | 3 | `pad` | `pad_0x155` | — | `0` | `NONE` | 00 00 00 | — | `UNUSED` | Struct alignment padding (3 B, all 0x00 across Rec 14..16, never read) |
| `0x158` | 4 | `f32` | `das_param_0x158` | - | `1 (f32)` | `0x008041E0` | 1.1 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A140 -> 0x008041E0 |
| `0x15C` | 4 | `f32` | `das_param_0x15C` | - | `1 (f32)` | `0x00804608` | 1.0 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A14C -> 0x00804608 |
| `0x160` | 4 | `f32` | `das_param_0x160` | - | `1 (f32)` | `0x008044AC` | 0.1 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A158 -> 0x008044AC |
| `0x164` | 4 | `f32` | `das_param_0x164` | - | `1 (f32)` | `0x00804664` | 0.2 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A164 -> 0x00804664 |
| `0x168` | 1 | `u8` | `das_param_0x168` | - | `utof` | `0x0080421C` | 100 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A170 -> 0x0080421C |
| `0x169` | 3 | `pad` | `pad_0x169` | — | `0` | `NONE` | 00 00 00 | — | `UNUSED` | Struct alignment padding (3 B, all 0x00 across Rec 14..16, never read) |
| `0x16C` | 20 | `f32[5]` | `das_lut4_x` | - | `1 (f32)` | `0x00804290..0x008042A3` | [1.0, 2.0, 3.5, 5.0, 6.0] | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS 5-point curve X-axis ([1.0, 2.0, 3.5, 5.0, 6.0]) |
| `0x180` | 5 | `u8[5]` | `das_lut4_y` | - | `utof` | `0x008042A4..0x008042B7` | [15, 15, 30, 45, 45] | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS 5-point curve Y-values ([15, 15, 30, 45, 45]) |
| `0x185` | 1 | `u8` | `das_param_0x185` | - | `utof` | `0x00804228` | 70 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A1C0 -> 0x00804228 |
| `0x186` | 2 | `pad` | `pad_0x186` | — | `0` | `NONE` | 00 00 | — | `UNUSED` | Struct alignment padding (2 B, all 0x00 across Rec 14..16, never read) |
| `0x188` | 4 | `f32` | `das_param_0x188` | - | `1 (f32)` | `0x008041CC` | 0.5 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A1D0 -> 0x008041CC |
| `0x18C` | 4 | `f32` | `das_param_0x18C` | - | `1 (f32)` | `0x008041C8` | 1.2 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A1DC -> 0x008041C8 |
| `0x190` | 1 | `u8` | `das_param_0x190` | - | `utof` | `0x0080423C` | 25 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A1E8 -> 0x0080423C |
| `0x191` | 3 | `pad` | `pad_0x191` | — | `0` | `NONE` | 00 00 00 | — | `UNUSED` | Struct alignment padding (3 B, all 0x00 across Rec 14..16, never read) |
| `0x194` | 4 | `f32` | `das_param_0x194` | - | `1 (f32)` | `0x008041C4` | 1.0 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A1F8 -> 0x008041C4 |
| `0x198` | 1 | `u8` | `das_param_0x198` | - | `utof` | `0x00804238` | 25 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A204 -> 0x00804238 |
| `0x199` | 1 | `u8` | `das_param_0x199` | - | `utof` | `0x00804248` | 100 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A214 -> 0x00804248 |
| `0x19A` | 2 | `pad` | `pad_0x19A` | — | `0` | `NONE` | 00 00 | — | `UNUSED` | Struct alignment padding (2 B, all 0x00 across Rec 14..16, never read) |
| `0x19C` | 4 | `f32` | `das_param_0x19C` | - | `1 (f32)` | `0x008044A0` | 0.025 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A224 -> 0x008044A0 |
| `0x1A0` | 4 | `f32` | `das_param_0x1A0` | - | `1 (f32)` | `0x0080466C` | 0.05 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A230 -> 0x0080466C |
| `0x1A4` | 1 | `u8` | `das_param_0x1A4` | - | `utof` | `0x008042B8` | 50 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A23C -> 0x008042B8 |
| `0x1A5` | 1 | `u8` | `das_param_0x1A5` | - | `utof` | `0x0080428C` | 30 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A24C -> 0x0080428C |
| `0x1A6` | 2 | `pad` | `pad_0x1A6` | — | `0` | `NONE` | 00 00 | — | `UNUSED` | Struct alignment padding (2 B, all 0x00 across Rec 14..16, never read) |
| `0x1A8` | 4 | `f32` | `das_param_0x1A8` | - | `1 (f32)` | `0x008044A4` | 0.2 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A25C -> 0x008044A4 |
| `0x1AC` | 4 | `f32` | `das_param_0x1AC` | - | `1 (f32)` | `0x008044A8` | 0.025 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A268 -> 0x008044A8 |
| `0x1B0` | 4 | `f32` | `das_param_0x1B0` | - | `1 (f32)` | `0x008041C0` | 0.06 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A274 -> 0x008041C0 |
| `0x1B4` | 4 | `f32` | `das_param_0x1B4` | - | `1 (f32)` | `0x008041BC` | 0.1 | `0x00039CC8`, `0x0003AE20`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A280 -> 0x008041BC |
| `0x1B8` | 1 | `u8` | `das_param_0x1B8` | - | `utof` | `0x0080425C` | 50 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A288 -> 0x0080425C |
| `0x1B9` | 1 | `u8` | `das_param_0x1B9` | - | `utof` | `0x00804258` | 10 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A298 -> 0x00804258 |
| `0x1BA` | 2 | `u16` | `das_param_0x1BA` | - | `utof` | `0x00804234` | 80 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A2A8 -> 0x00804234 |
| `0x1BC` | 1 | `u8` | `das_param_0x1BC` | - | `utof` | `0x00804218` | 10 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A2B8 -> 0x00804218 |
| `0x1BD` | 3 | `pad` | `pad_0x1BD` | — | `0` | `NONE` | 00 00 00 | — | `UNUSED` | Struct alignment padding (3 B, all 0x00 across Rec 14..16, never read) |
| `0x1C0` | 4 | `f32` | `das_param_0x1C0` | - | `1 (f32)` | `0x008041D0` | 1.5 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A2C8 -> 0x008041D0 |
| `0x1C4` | 1 | `u8` | `das_param_0x1C4` | - | `utof` | `0x008041FC` | 20 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A2D4 -> 0x008041FC |
| `0x1C5` | 3 | `pad` | `pad_0x1C5` | — | `0` | `NONE` | 00 00 00 | — | `UNUSED` | Struct alignment padding (3 B, all 0x00 across Rec 14..16, never read) |
| `0x1C8` | 4 | `f32` | `das_param_0x1C8` | - | `1 (f32)` | `0x008041D4` | 3.0 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A2E4 -> 0x008041D4 |
| `0x1CC` | 2 | `u16` | `das_param_0x1CC` | - | `utof` | `0x00804200` | 100 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A2F0 -> 0x00804200 |
| `0x1CE` | 2 | `pad` | `pad_0x1CE` | — | `0` | `NONE` | 00 00 | — | `UNUSED` | Struct alignment padding (2 B, all 0x00 across Rec 14..16, never read) |
| `0x1D0` | 4 | `f32` | `das_param_0x1D0` | - | `1 (f32)` | `0x00804360` | 0.1 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A300 -> 0x00804360 |
| `0x1D4` | 4 | `f32` | `das_param_0x1D4` | - | `1 (f32)` | `0x00804634` | 0.1 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A30C -> 0x00804634 |
| `0x1D8` | 4 | `f32` | `das_param_0x1D8` | - | `1 (f32)` | `0x0080463C` | 2.8 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A318 -> 0x0080463C |
| `0x1DC` | 1 | `u8` | `das_param_0x1DC` | - | `utof` | `0x0080426C` | 0 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A324 -> 0x0080426C |
| `0x1DD` | 1 | `u8` | `das_param_0x1DD` | - | `utof` | `0x00804250` | 50 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A334 -> 0x00804250 |
| `0x1DE` | 2 | `u16` | `das_param_0x1DE` | - | `utof` | `0x0080427C` | 600 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A344 -> 0x0080427C |
| `0x1E0` | 1 | `u8` | `das_param_0x1E0` | - | `utof` | `0x00804244` | 10 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A354 -> 0x00804244 |
| `0x1E1` | 1 | `u8` | `das_param_0x1E1` | - | `utof` | `0x008042C4` | 50 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A364 -> 0x008042C4 |
| `0x1E2` | 2 | `u16` | `das_param_0x1E2` | - | `utof` | `0x00804204` | 3000 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A374 -> 0x00804204 |
| `0x1E4` | 2 | `u16` | `das_param_0x1E4` | - | `utof` | `0x00804208` | 9000 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A384 -> 0x00804208 |
| `0x1E6` | 1 | `u8` | `das_param_0x1E6` | - | `utof` | `0x00804210` | 5 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A394 -> 0x00804210 |
| `0x1E7` | 1 | `u8` | `das_param_0x1E7` | - | `utof` | `0x00804284` | 10 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A3A4 -> 0x00804284 |
| `0x1E8` | 1 | `u8` | `das_param_0x1E8` | - | `utof` | `0x00804288` | 15 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A3B4 -> 0x00804288 |
| `0x1E9` | 1 | `u8` | `das_param_0x1E9` | - | `utof` | `0x00804280` | 20 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A3C4 -> 0x00804280 |
| `0x1EA` | 1 | `u8` | `das_param_0x1EA` | - | `utof` | `0x00804430` | 3 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A3D4 -> 0x00804430 |
| `0x1EB` | 1 | `s8` | `das_param_0x1EB` | - | `itof` | `0x0080442C` | -2 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A3E4 -> 0x0080442C |
| `0x1EC` | 2 | `u16` | `das_param_0x1EC` | - | `utof` | `0x00804270` | 400 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A3F4 -> 0x00804270 |
| `0x1EE` | 2 | `u16` | `das_param_0x1EE` | - | `utof` | `0x00804278` | 350 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A404 -> 0x00804278 |
| `0x1F0` | 2 | `u16` | `das_param_0x1F0` | - | `utof` | `0x00804274` | 500 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A414 -> 0x00804274 |
| `0x1F2` | 2 | `pad` | `pad_0x1F2` | — | `0` | `NONE` | 00 00 | — | `UNUSED` | Struct alignment padding (2 B, all 0x00 across Rec 14..16, never read) |
| `0x1F4` | 4 | `f32` | `das_param_0x1F4` | - | `1 (f32)` | `0x00804624` | 2.7 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A424 -> 0x00804624 |
| `0x1F8` | 40 | `f32[10]` | `das_speed_gain_x_ms` | m/s | `1 (f32)` | `0x00804594..0x008045BB` | [0.0, 16.700001, 19.4, 22.200001, 25.0, 27.799999, 31.299999, 36.099998, 41.700001, 70.0] | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS speed-weighting gain curve X-axis (10 pts: [0, 16.7, 19.4, 22.2, 25.0, 27.8, 31.3, 36.1, 41.7, 70.0] m/s) |
| `0x220` | 40 | `f32[10]` | `das_speed_gain_y` | - | `1 (f32)` | `0x008045BC..0x008045E3` | [1.0, 1.0, 0.906, 0.82, 0.745, 0.69, 0.63, 0.56, 0.485, 0.278] | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS speed-weighting gain curve Y-values (10 pts: [1.0, 1.0, 0.906, 0.82, 0.745, 0.69, 0.63, 0.56, 0.485, 0.278]) |
| `0x248` | 36 | `f32[9]` | `das_curv_weight_x` | 1/m | `1 (f32)` | `0x008044F8..0x0080451B` | [0.0, 0.00025, 0.00075, 0.00125, 0.00175, 0.0025, 0.004, 0.01, 0.015] | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS road-curvature weighting curve X-axis (9 pts: [0..0.015] 1/m) |
| `0x26C` | 36 | `f32[9]` | `das_curv_weight_y` | - | `1 (f32)` | `0x0080451C..0x0080453F` | [1.0, 1.0, 0.94, 0.89, 0.85, 0.78, 0.72, 0.65, 0.65] | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS road-curvature weighting curve Y-values (9 pts: [1.0..0.65]) |
| `0x290` | 28 | `f32[7]` | `das_curv_rate_weight_x` | 1/m2 | `1 (f32)` | `0x008044C0..0x008044DB` | [0.0, 5e-05, 0.00015, 0.00025, 0.0004, 0.0008, 0.001] | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS curvature-rate weighting curve X-axis (7 pts: [0..0.001]) |
| `0x2AC` | 28 | `f32[7]` | `das_curv_rate_weight_y` | - | `1 (f32)` | `0x008044DC..0x008044F7` | [1.0, 1.0, 0.9, 0.85, 0.81, 0.72, 0.72] | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS curvature-rate weighting curve Y-values (7 pts: [1.0..0.72]) |
| `0x2C8` | 4 | `f32` | `das_param_0x2C8` | - | `1 (f32)` | `0x00804434` | 0.02 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A4F0 -> 0x00804434 |
| `0x2CC` | 20 | `f32[5]` | `das_lane_width_weight_x_m` | m | `1 (f32)` | `0x00804540..0x00804553` | [0.0, 4.0, 5.0, 6.0, 7.0] | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS lane-width weighting curve X-axis (5 pts: [0, 4, 5, 6, 7] m) |
| `0x2E0` | 20 | `f32[5]` | `das_lane_width_weight_y` | - | `1 (f32)` | `0x00804554..0x00804567` | [1.0, 1.0, 0.8, 0.6, 0.6] | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS lane-width weighting curve Y-values (5 pts: [1.0, 1.0, 0.8, 0.6, 0.6]) |
| `0x2F4` | 20 | `f32[5]` | `das_narrow_lane_weight_x_m` | m | `1 (f32)` | `0x0080456C..0x0080457F` | [0.0, 1.0, 2.0, 3.0, 4.0] | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS narrow-lane weighting curve X-axis (5 pts: [0, 1, 2, 3, 4] m) |
| `0x308` | 20 | `f32[5]` | `das_narrow_lane_weight_y` | - | `1 (f32)` | `0x00804580..0x00804593` | [0.7, 0.7, 0.85, 1.0, 1.0] | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS narrow-lane weighting curve Y-values (5 pts: [0.7, 0.7, 0.85, 1.0, 1.0]) |
| `0x31C` | 4 | `f32` | `das_param_0x31C` | - | `1 (f32)` | `0x00804568` | 0.02 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A564 -> 0x00804568 |
| `0x320` | 16 | `f32[4]` | `das_weight_lut_0x320_x` | - | `1 (f32)` | `0x008045E4..0x008045F3` | [0.0, 0.2, 1.0, 3.0] | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS 4-point curve X-axis ([0, 0.2, 1.0, 3.0]) |
| `0x330` | 16 | `f32[4]` | `das_weight_lut_0x330_y` | - | `1 (f32)` | `0x008045F4..0x00804603` | [0.0, 0.0, 1.0, 1.0] | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS 4-point curve Y-values ([0, 0, 1.0, 1.0]) |
| `0x340` | 4 | `f32` | `das_param_0x340` | - | `1 (f32)` | `0x00804628` | 0.5 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A5B0 -> 0x00804628 |
| `0x344` | 16 | `f32[4]` | `das_curv_deadband_x` | 1/m | `1 (f32)` | `0x00804380..0x0080438F` | [-0.00055, -5e-05, 5e-05, 0.00055] | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS symmetric curvature curve X-axis ([-0.00055, -0.00005, +0.00005, +0.00055]) |
| `0x354` | 16 | `f32[4]` | `das_curv_deadband_y` | - | `1 (f32)` | `0x00804390..0x0080439F` | [0.0, 0.0, 0.0, 0.0] | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS symmetric curvature curve Y-values ([0, 0, 0, 0]) |
| `0x364` | 4 | `f32` | `das_param_0x364` | - | `1 (f32)` | `0x00804670` | 2.0 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A5F8 -> 0x00804670 |
| `0x368` | 4 | `f32` | `das_param_0x368` | - | `1 (f32)` | `0x00804674` | 0.06 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A604 -> 0x00804674 |
| `0x36C` | 2 | `u16` | `das_param_0x36C` | - | `utof` | `0x00804264` | 1800 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A610 -> 0x00804264 |
| `0x36E` | 2 | `pad` | `pad_0x36E` | — | `0` | `NONE` | 00 00 | — | `UNUSED` | Struct alignment padding (2 B, all 0x00 across Rec 14..16, never read) |
| `0x370` | 4 | `f32` | `das_param_0x370` | - | `1 (f32)` | `0x008043A4` | 0.5 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A620 -> 0x008043A4 |
| `0x374` | 4 | `f32` | `das_param_0x374` | - | `1 (f32)` | `0x008044B0` | 2.5 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A62C -> 0x008044B0 |
| `0x378` | 4 | `f32` | `das_param_0x378` | - | `1 (f32)` | `0x008043A8` | 0.6 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A638 -> 0x008043A8 |
| `0x37C` | 4 | `f32` | `das_param_0x37C` | - | `1 (f32)` | `0x008043A0` | 0.6 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A644 -> 0x008043A0 |
| `0x380` | 4 | `f32` | `das_param_0x380` | - | `1 (f32)` | `0x00804654` | 15.8 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A650 -> 0x00804654 |
| `0x384` | 2 | `u16` | `das_param_0x384` | - | `utof` | `0x008042C0` | 600 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A65C -> 0x008042C0 |
| `0x386` | 2 | `u16` | `das_param_0x386` | - | `utof` | `0x00804260` | 100 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A66C -> 0x00804260 |
| `0x388` | 4 | `f32` | `das_param_0x388` | - | `1 (f32)` | `0x00804440` | 0.0 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A67C -> 0x00804440 |
| `0x38C` | 4 | `f32` | `das_param_0x38C` | - | `1 (f32)` | `0x008043B0` | 10.0 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A688 -> 0x008043B0 |
| `0x390` | 2 | `u16` | `das_param_0x390` | - | `utof` | `0x0080443C` | 1120 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A694 -> 0x0080443C |
| `0x392` | 2 | `pad` | `pad_0x392` | — | `0` | `NONE` | 00 00 | — | `UNUSED` | Struct alignment padding (2 B, all 0x00 across Rec 14..16, never read) |
| `0x394` | 4 | `f32` | `das_param_0x394` | - | `1 (f32)` | `0x00804444` | 0.004 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A6A4 -> 0x00804444 |
| `0x398` | 4 | `f32` | `das_param_0x398` | - | `1 (f32)` | `0x0080445C` | 50.0 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A6B0 -> 0x0080445C |
| `0x39C` | 4 | `f32` | `das_param_0x39C` | - | `1 (f32)` | `0x00804460` | 30.0 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A6BC -> 0x00804460 |
| `0x3A0` | 4 | `f32` | `das_param_0x3A0` | - | `1 (f32)` | `0x00804464` | 15.0 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A6C8 -> 0x00804464 |
| `0x3A4` | 4 | `f32` | `das_param_0x3A4` | - | `1 (f32)` | `0x00804468` | 2.0 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A6D4 -> 0x00804468 |
| `0x3A8` | 1 | `u8` | `das_bar_level_5` | bars | `1 (u8)` | `0x0080467C` | 5 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS cluster display bar count level 0 (stock 5 bars -> 0x80467C) |
| `0x3A9` | 1 | `u8` | `das_bar_level_3` | bars | `1 (u8)` | `0x0080467D` | 3 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS cluster display bar count level 1 (stock 3 bars -> 0x80467D) |
| `0x3AA` | 1 | `u8` | `das_bar_level_2` | bars | `1 (u8)` | `0x0080467F` | 2 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS cluster display bar count level 2 (stock 2 bars -> 0x80467F) |
| `0x3AB` | 1 | `u8` | `das_bar_level_1` | bars | `1 (u8)` | `0x0080467E` | 1 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS cluster display bar count level 3 (stock 1 bar -> 0x80467E) |
| `0x3AC` | 4 | `f32` | `das_param_0x3AC` | - | `1 (f32)` | `0x00804610` | 2.0 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A704 -> 0x00804610 |
| `0x3B0` | 4 | `f32` | `das_param_0x3B0` | - | `1 (f32)` | `0x00804614` | 0.5 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A710 -> 0x00804614 |
| `0x3B4` | 4 | `f32` | `das_param_0x3B4` | - | `1 (f32)` | `0x0080460C` | 0.001 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A71C -> 0x0080460C |
| `0x3B8` | 4 | `f32` | `das_param_0x3B8` | - | `1 (f32)` | `0x00804630` | 10.0 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A728 -> 0x00804630 |
| `0x3BC` | 4 | `f32` | `das_param_0x3BC` | - | `1 (f32)` | `0x008043AC` | 0.45 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A734 -> 0x008043AC |
| `0x3C0` | 4 | `f32` | `das_param_0x3C0` | - | `1 (f32)` | `0x00804454` | 2.5 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A740 -> 0x00804454 |
| `0x3C4` | 4 | `f32` | `das_param_0x3C4` | - | `1 (f32)` | `0x00804450` | 0.035 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A74C -> 0x00804450 |
| `0x3C8` | 4 | `f32` | `das_param_0x3C8` | - | `1 (f32)` | `0x00804458` | 22.0 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A758 -> 0x00804458 |
| `0x3CC` | 4 | `f32` | `das_param_0x3CC` | - | `1 (f32)` | `0x00804448` | 10.0 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A764 -> 0x00804448 |
| `0x3D0` | 4 | `f32` | `das_param_0x3D0` | - | `1 (f32)` | `0x00804438` | 3.0 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A770 -> 0x00804438 |
| `0x3D4` | 4 | `f32` | `das_param_0x3D4` | - | `1 (f32)` | `0x0080444C` | 5.0 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A77C -> 0x0080444C |
| `0x3D8` | 4 | `f32` | `das_param_0x3D8` | - | `1 (f32)` | `0x0080436C` | 0.7 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A788 -> 0x0080436C |
| `0x3DC` | 1 | `u8` | `das_param_0x3DC` | - | `utof` | `0x00804254` | 1 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A794 -> 0x00804254 |
| `0x3DD` | 1 | `u8` | `das_param_0x3DD` | - | `utof` | `0x00804214` | 4 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A7A4 -> 0x00804214 |
| `0x3DE` | 1 | `u8` | `das_param_0x3DE` | - | `1 (u8)` | `0x0080467B` | 3 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A7B4 -> 0x0080467B |
| `0x3DF` | 1 | `pad` | `pad_0x3DF` | — | `0` | `NONE` | 00 | — | `UNUSED` | Struct alignment padding (1 B, all 0x00 across Rec 14..16, never read) |
| `0x3E0` | 4 | `f32` | `das_warn_hold_t1_s` | s | `1 (f32)` | `0x0080461C` | 120.0 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS warning/reset duration 1 (120.0 s -> 0x80461C) |
| `0x3E4` | 4 | `f32` | `das_warn_hold_t2_s` | s | `1 (f32)` | `0x00804620` | 300.0 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS warning/reset duration 2 (300.0 s -> 0x804620) |
| `0x3E8` | 4 | `f32` | `das_param_0x3E8` | - | `1 (f32)` | `0x0080462C` | 0.1 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A7D8 -> 0x0080462C |
| `0x3EC` | 2 | `u16` | `das_param_0x3EC` | - | `1 (u16)` | `0x00804678` | 0 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A7F0 -> 0x00804678 |
| `0x3EE` | 2 | `pad` | `pad_0x3EE` | — | `0` | `NONE` | 00 00 | — | `UNUSED` | Struct alignment padding (2 B, all 0x00 across Rec 14..16, never read) |
| `0x3F0` | 4 | `f32` | `das_param_0x3F0` | - | `1 (f32)` | `0x008041F0` | 0.0 | `0x00039CC8`, `0x0003C0B0` | `VERIFIED` | DAS parameter unpacked by 0x00039CC8 @ 0x0003A7FC -> 0x008041F0 |
| `0x3F4` | 4 | `f32` | `das_lane_width_default_m` | m | `1 (f32)` | `0x008041B0` | 3.5 | `0x00039CC8`, `0x0003A854`, `0x0003A948` | `VERIFIED` | DAS default/initial lane width (3.5 m -> 0x8041B0, read by 0x3A854/0x3A948) |

---

## 7. Family `DAS_SPEED_GATES` — `Rec 17..25` (`0x10` = 16 B)

- **Purpose:** DAS / Lane-Monitoring Speed Activation & Upper Cutoff Thresholds in m/s (unpacked into 0x8041BC + 0x490/0x494/0x49C/0x4A0)
- **Loader Pointer(s):** `{'base': '0x0082C214'}` | **Valid Flag(s):** `['0x0082C235']`
- **Staging / Permanent RAM:** `0x0081983C` → `0x0080464C..0x0080465F`
- **Unpacker / Entry Consumers:** `0x0003A81C`

| Offset | Size | Type | Name | Units | Scale / Conv | RAM Dest | Stock Value(s) | Consumers | Status | Description |
|---|---:|---|---|---|---|---|---|---|---|---|
| `0x000` | 4 | `f32` | `das_v_min_off_ms` | m/s | `1 (f32)` | `0x00804658` | R17=15.167 / R18=15.4 / R19=16.67 / R20=15.4 / R21=15.56 / R22=15.56 / R23=15.56 / R24=15.56 / R25=15.56 | `0x0003A81C`, `0x0003C0B0` | `VERIFIED` | DAS/lane-monitoring lower speed disarm threshold [m/s] (Rec 21-25 = 15.56 m/s = 56.02 km/h; Rec 19 Kuga = 16.67 m/s = 60.01 km/h), compared @ 0x3E2B0/0x3E314 |
| `0x004` | 4 | `f32` | `das_v_min_on_ms` | m/s | `1 (f32)` | `0x0080465C` | R17=16.549999 / R18=16.549999 / R19=17.940001 / R20=16.83 / R21=16.950001 / R22=16.950001 / R23=16.950001 / R24=16.950001 / R25=16.950001 | `0x0003A81C`, `0x0003B550`, `0x0003C0B0` | `VERIFIED` | DAS/lane-monitoring lower speed arm threshold [m/s] (Rec 21-25 = 16.95 m/s = 61.02 km/h; Rec 19 Kuga = 17.94 m/s = 64.58 km/h), compared @ 0x3E2F8/0x3B564 |
| `0x008` | 4 | `f32` | `das_v_max_on_ms` | m/s | `1 (f32)` | `0x0080464C` | 68.0 | `0x0003A81C`, `0x0003C0B0` | `VERIFIED` | DAS/lane-monitoring upper speed re-arm threshold [m/s] (all recs = 68.0 m/s = 244.8 km/h), compared @ 0x3E25C/0x3E5E4 |
| `0x00C` | 4 | `f32` | `das_v_max_off_ms` | m/s | `1 (f32)` | `0x00804650` | 70.0 | `0x0003A81C`, `0x0003C0B0` | `VERIFIED` | DAS/lane-monitoring upper speed disarm threshold [m/s] (all recs = 70.0 m/s = 252.0 km/h), compared @ 0x3E1FC/0x3E5B8 |

---

## 8. Family `IC_THERMAL` — `Rec 26` (`0x30` = 48 B)

- **Purpose:** MT9V024 Imager Control (IC) Exposure Timing Parameters [us/ms] + ECU Thermal Protection / Over-Temperature Shutdown Thresholds
- **Loader Pointer(s):** `{'base': '0x0082C22C'}` | **Valid Flag(s):** `['0x0082C23B']`
- **Staging / Permanent RAM:** `0x0082C59C (permanent)` → `0x0082C59C..0x0082C5CB`
- **Unpacker / Entry Consumers:** `0x0007B030 / 0x00085170 / 0x000858B8`

| Offset | Size | Type | Name | Units | Scale / Conv | RAM Dest | Stock Value(s) | Consumers | Status | Description |
|---|---:|---|---|---|---|---|---|---|---|---|
| `0x000` | 2 | `u16` | `ic_exp_timing_0_us` | us | `*1000/line_time_ns` | `0x008194F4` | 230 | `0x0007B054`, `0x0007AFD4`, `0x0007B8F4`, `0x0007BF04` | `VERIFIED` | MT9V024 IC exposure/timing parameter 0 (stock 230 us; fallback 240 us @ 0x7B138) |
| `0x002` | 2 | `u16` | `ic_exp_timing_1_us` | us | `*1000/line_time_ns` | `0x008194F6` | 230 | `0x0007B068`, `0x0007B8F4`, `0x0007BF04` | `VERIFIED` | MT9V024 IC exposure/timing parameter 1 (stock 230 us; fallback 240 us @ 0x7B154) |
| `0x004` | 2 | `u16` | `ic_exp_timing_2_us` | us | `*1000/line_time_ns` | `0x008194F8` | 600 | `0x0007B078`, `0x0007B8F4`, `0x0007BF04` | `VERIFIED` | MT9V024 IC exposure/timing parameter 2 (stock 600 us; fallback 600 us @ 0x7B14C) |
| `0x006` | 2 | `u16` | `ic_exp_timing_3_us` | us | `*1000/line_time_ns` | `0x008194FA` | 0 | `0x0007B088`, `0x0007B280`, `0x0007B8F4` | `VERIFIED` | MT9V024 IC exposure/timing parameter 3 (stock 0 us; fallback 0 @ 0x7B16C) |
| `0x008` | 2 | `u16` | `ic_exp_timing_4_us` | us | `*1000/line_time_ns` | `0x008194FC` | 240 | `0x0007B098`, `0x0007B8F4`, `0x0007BF04` | `VERIFIED` | MT9V024 IC exposure/timing parameter 4 (stock 240 us; fallback 240 us @ 0x7B170) |
| `0x00A` | 2 | `u16` | `ic_exp_timing_5_us` | us | `*1000/line_time_ns` | `0x008194FE` | 6 | `0x0007B0A8`, `0x0007B8F4`, `0x0007BF04` | `VERIFIED` | MT9V024 IC exposure/timing parameter 5 (stock 6 us; fallback 6 us @ 0x7B15C) |
| `0x00C` | 2 | `u16` | `ic_exp_timing_6_us` | us | `*1000/line_time_ns` | `0x00819500` | 0 | `0x0007B0B8`, `0x0007B8F4`, `0x0007BF04` | `VERIFIED` | MT9V024 IC exposure/timing parameter 6 (stock 0 us; fallback 0 @ 0x7B17C) |
| `0x00E` | 2 | `u16` | `ic_exp_timing_7_us` | us | `*1000/line_time_ns` | `0x00819502` | 480 | `0x0007B0C8`, `0x0007B8F4`, `0x0007BF04` | `VERIFIED` | MT9V024 IC exposure/timing parameter 7 (stock 480 us; fallback 480 us @ 0x7B180) |
| `0x010` | 4 | `f32` | `ic_exp_step_ms` | ms | `ftou(val*1000/line_time)` | `0x00819504` | 0.3 | `0x0007B0DC`, `0x0007C374` | `VERIFIED` | MT9V024 IC exposure step/min parameter [ms] (stock 0.3 ms = 300 us -> u8 lines @ 0x819504; fallback 300.0 @ 0x7B164) |
| `0x014` | 2 | `u16` | `ic_exp_timing_8_us` | us | `*1000/line_time_ns` | `0x00819506` | 60 | `0x0007B0F4`, `0x0007B8F4` | `VERIFIED` | MT9V024 IC exposure/timing parameter 8 (stock 60 us; fallback 60 us @ 0x7B19C) |
| `0x016` | 1 | `u8` | `ic_mode_flag_u8` | bool | `u8->u32` | `0x00819508` | 1 | `0x0007B108` | `VERIFIED` | MT9V024 IC mode/enable flag (stock 1; fallback 1 @ 0x7B194) |
| `0x017` | 1 | `pad` | `pad_0x017` | — | `0` | `NONE` | 00 | — | `UNUSED` | 1-byte alignment padding (0x00, never read) |
| `0x018` | 2 | `u16` | `ic_exp_timing_9_us` | us | `*1000/line_time_ns` | `0x0081950C` | 60 | `0x0007B110`, `0x0007BE8C` | `VERIFIED` | MT9V024 IC exposure/timing parameter 9 (stock 60 us; fallback 60 us @ 0x7B1BC) |
| `0x01A` | 8 | `bytes` | `ic_unused_0x01A_8b` | raw | `unused` | `NONE` | 02 02 02 02 00 00 00 7D | — | `UNUSED` | UNUSED 8 bytes (02 02 02 02 00 00 00 7D): skipped between +0x18 (0x7B110) and +0x22 (0x7B124); never read by any M32R code |
| `0x022` | 2 | `u16` | `ic_exp_timing_10_us` | us | `*1000/line_time_ns` | `0x0081950E` | 180 | `0x0007B124`, `0x0007B1C0` | `VERIFIED` | MT9V024 IC exposure/timing parameter 10 (stock 180 us; fallback 180 us @ 0x7B1B0) |
| `0x024` | 4 | `f32` | `thermal_derate_exit_degC` | degC | `1 (f32)` | `0x0082C5C0` | 75.0 | `0x000858D4` | `VERIFIED` | Over-temperature cool-down release threshold [degC] (stock 75.0 C; valid [0..100], fallback 75.0 C @ 0x858C0) |
| `0x028` | 4 | `f32` | `thermal_derate_enter_degC` | degC | `1 (f32)` | `0x0082C5C4` | 97.0 | `0x00085908` | `VERIFIED` | Over-temperature high-temp entry threshold [degC] (stock 97.0 C; valid [0..100], fallback 97.0 C @ 0x858C4) |
| `0x02C` | 4 | `f32` | `thermal_shutdown_delay_s` | s | `ftou(val*1000/20)` | `0x0082C5C8` | 5.0 | `0x0008518C`, `0x0008529C` | `VERIFIED` | Critical over-temperature (state 3) shutdown debounce timer [s] (stock 5.0 s = 250 x 20ms ticks before 0xAAE0C(22); valid [0..10], fallback 5.0 s) |

---

## 9. Family `AHB_HLA` — `Rec 27..29` (`0xC8` = 200 B)

- **Purpose:** Auto High Beam / Headlight Assist (HLA) Classifier, Roadside/Height Filters, Speed/Ambient/Curve Gates & P0/P1/P2 Hold Profiles (200/200 B verified)
- **Loader Pointer(s):** `{'base': '0x0082C230'}` | **Valid Flag(s):** `['0x0082C23C']`
- **Staging / Permanent RAM:** `0x0082C5CC (permanent)` → `0x0082C5CC..0x0082C693`
- **Unpacker / Entry Consumers:** `0x000AFBA0..0x000B00D4 (8 loaders called from 0x0006408C)`

| Offset | Size | Type | Name | Units | Scale / Conv | RAM Dest | Stock Value(s) | Consumers | Status | Description |
|---|---:|---|---|---|---|---|---|---|---|---|
| `0x000` | 4 | `f32` | `ahb_v_on_ms` | m/s | `1 (f32)` | `0x0080BCC0` | R27=11.11 / R28=13.89 / R29=11.11 | `0x000AFD34`, `0x0006C754` | `VERIFIED` | AHB minimum activation speed V_ON [m/s] (Rec 27/29 = 11.11 m/s = 40 km/h; Rec 28 = 13.89 m/s = 50 km/h) |
| `0x004` | 4 | `f32` | `ahb_v_off_ms` | m/s | `1 (f32)` | `0x0080BCC4` | R27=8.61 / R28=11.67 / R29=8.61 | `0x000AFD34`, `0x0006C754`, `0x000585D4` | `VERIFIED` | AHB deactivation speed V_OFF [m/s] (Rec 27/29 = 8.61 m/s = 31 km/h; Rec 28 = 11.67 m/s = 42 km/h) |
| `0x008` | 4 | `f32` | `ahb_curve_radius_off_m` | m | `1 (f32)` | `0x0080C098` | 0.0 | `0x000AFEE0`, `0x0006CB2C` | `VERIFIED` | AHB curve-radius (|v/yaw|) inhibit threshold [m] (0.0 m) |
| `0x00C` | 4 | `f32` | `ahb_curve_radius_on_m` | m | `1 (f32)` | `0x0080C09C` | 100.0 | `0x000AFEE0`, `0x0006CB48`, `0x0006CB98` | `VERIFIED` | AHB curve-radius re-enable threshold [m] (100.0 m) |
| `0x010` | 4 | `u32` | `ahb_ambient_bright_off` | raw | `1 (u32)` | `0x0080BCCC` | 10000 | `0x000AFD34`, `0x0006CA14` | `VERIFIED` | Camera ambient brightness (0x80C8C0) bright/daylight OFF threshold (10000) |
| `0x014` | 4 | `u32` | `ahb_ambient_dark_on` | raw | `1 (u32)` | `0x0080BCC8` | 4000 | `0x000AFD34`, `0x0006C9F0` | `VERIFIED` | Camera ambient brightness (0x80C8C0) dark/night ON threshold (4000) |
| `0x018` | 4 | `u32` | `ahb_city_min_lamps_lo_v` | lamps | `1 (u32)` | `0x0080C3C8` | R27=2 / R28=2 / R29=4 | `0x000AFE00`, `0x000545C0`, `0x00054680` | `VERIFIED` | City/streetlight detector min streetlamp count when v < +0x20 (Rec 27/28 = 2; Rec 29 = 4) |
| `0x01C` | 4 | `u32` | `ahb_city_min_lamps_hi_v` | lamps | `1 (u32)` | `0x0080C3CC` | R27=5 / R28=5 / R29=6 | `0x000AFE00`, `0x000545C0`, `0x0005468C` | `VERIFIED` | City/streetlight detector min streetlamp count when v >= +0x20 (Rec 27/28 = 5; Rec 29 = 6) |
| `0x020` | 4 | `u32` | `ahb_city_speed_split_kph` | km/h | `1 (u32)` | `0x0080C3C4` | 80 | `0x000AFE00`, `0x000545C0`, `0x00054668` | `VERIFIED` | City/streetlight detector speed split threshold [km/h] (80 km/h) |
| `0x024` | 4 | `f32` | `ahb_hwy_v_on_ms` | m/s | `1 (f32)` | `0x0080C0AC` | 33.330002 | `0x000AFEE0` | `VERIFIED` | Highway/high-speed ON threshold [m/s] (33.33 m/s = 120 km/h; copied to 0x80C0AC) |
| `0x028` | 4 | `f32` | `ahb_hwy_v_off_ms` | m/s | `1 (f32)` | `0x0080C0B0` | 28.049999 | `0x000AFEE0` | `VERIFIED` | Highway/high-speed OFF threshold [m/s] (28.05 m/s = 101 km/h; copied to 0x80C0B0) |
| `0x02C` | 4 | `f32` | `ahb_dist_no_target_m` | m | `1 (f32)` | `0x0080C1A8` | 600.0 | `0x000AFEE0`, `0x0006D718`, `0x0006DF5C`, `0x0006E010` | `VERIFIED` | Default no-target distance on HS 0x298 b7 (600.0 m -> 0xF0 * 2.5 m) |
| `0x030` | 4 | `f32` | `ahb_dist_clamp_class2_m` | m | `1 (f32)` | `0x0080C1B8` | 450.0 | `0x000AFEE0`, `0x0006DBCC`, `0x0006D698` | `VERIFIED` | Class 2 (oncoming headlight, b6=0x06) max distance clamp [m] (450.0 m) |
| `0x034` | 4 | `f32` | `ahb_dist_clamp_class1_m` | m | `1 (f32)` | `0x0080C1C8` | 150.0 | `0x000AFEE0`, `0x0006DBE0`, `0x0006DEB8` | `VERIFIED` | Class 1 (preceding taillight, b6=0x02) max distance clamp [m] (150.0 m) |
| `0x038` | 4 | `f32` | `ahb_dist_clamp_class3_m` | m | `1 (f32)` | `0x0080C1D8` | 300.0 | `0x000AFEE0`, `0x0006DBF0` | `VERIFIED` | Class 3 (fallback vehicle, b6=0x0A) max distance clamp [m] (300.0 m) |
| `0x03C` | 4 | `u32` | `ahb_city_mode_enable` | bool | `1 (u32)` | `0x0080C1DC` | 0 | `0x000AFEE0`, `0x0006E034` | `VERIFIED` | City mode allow flag (0 -> dip to b6=0x08 in lit urban areas) |
| `0x040` | 4 | `u32` | `ahb_city_lamp_min_luma` | luma | `1 (u32)` | `0x0080C3A4` | R27=180 / R28=180 / R29=200 | `0x000AFE00`, `0x000545C0`, `0x000546FC` | `VERIFIED` | City detector minimum streetlamp spot intensity (Rec 27/28 = 180; Rec 29 = 200) |
| `0x044` | 4 | `f32` | `ahb_luma_weight_primary` | - | `1 (f32)` | `0x0080BF4C` | R27=-1.6 / R28=-0.1 / R29=-0.4 | `0x000AFBA0`, `0x00059958` | `VERIFIED` | Primary brightness weight for node+0x80 acceptance counter (Rec 27 = -1.6, Rec 28 = -0.1, Rec 29 = -0.4) |
| `0x048` | 4 | `f32` | `ahb_curve_suppress_v_min_ms` | m/s | `1 (f32)` | `0x0080BF5C` | R27=11.11 / R28=18.0 / R29=20.0 | `0x000AFBA0`, `0x0005959C`, `0x00059E80` | `VERIFIED` | Curve suppressor (0x804E21) min speed [m/s] (Rec 27 = 11.11, Rec 28 = 18.0, Rec 29 = 20.0) |
| `0x04C` | 1 | `u8` | `ahb_hwy_barrier_filter_en` | bool | `1 (u8)` | `0x0080C018` | R27=1 / R28=0 / R29=0 | `0x000AFBA0`, `0x00054388`, `0x000544F4` | `VERIFIED` | Highway left median-barrier / oncoming-truck filter enable (Rec 27 = 1, Rec 28/29 = 0) |
| `0x04D` | 1 | `u8` | `ahb_min_accept_frames` | frames | `1 (u8)` | `0x0080C51E` | R27=24 / R28=36 / R29=42 | `0x000AFE84`, `0x000564CC` | `VERIFIED` | Min node+0x80 frame count to set vehicle-candidate bit node+0x10[3] (Rec 27 = 24, Rec 28 = 36, Rec 29 = 42) |
| `0x04E` | 2 | `u16` | `ahb_sat_bypass_offset` | luma | `1 (u16)` | `0x0080BC80` | R27=4 / R28=6 / R29=14 | `0x000B00D4`, `0x00062870` | `VERIFIED` | Saturation threshold offset added to 0x80C1E0..E2 (Rec 27 = 4, Rec 28 = 6, Rec 29 = 14) |
| `0x050` | 4 | `u32` | `ahb_classifier_min_luma` | luma | `1 (u32)` | `0x0080C01C` | R27=120 / R28=130 / R29=170 | `0x000AFC2C`, `0x00052F20`, `0x000534C8` | `VERIFIED` | Min spot+0x06 luma for 0x52EEC color-LUT & 0x53490 AdaBoost classifiers (Rec 27 = 120, Rec 28 = 130, Rec 29 = 170) |
| `0x054` | 4 | `f32` | `ahb_luma_weight_secondary` | - | `1 (f32)` | `0x0080BFA4` | R27=-0.6 / R28=-0.1 / R29=-0.6 | `0x000AFBA0`, `0x00055C9C`, `0x00055DE8` | `VERIFIED` | Secondary brightness weight for node+0x83 counter (Rec 27/29 = -0.6, Rec 28 = -0.1) |
| `0x058` | 2 | `s16` | `ahb_color_adaboost_base_frames` | frames | `1 (s16)` | `0x0080C028` | R27=8 / R28=9 / R29=8 | `0x000AFC2C`, `0x000533C8`, `0x0006D808` | `VERIFIED` | Color/AdaBoost base confirmation frame count (Rec 27/29 = 8, Rec 28 = 9) |
| `0x05A` | 2 | `s16` | `ahb_color_adaboost_dim_slope` | frames | `1 (s16)` | `0x0080C02A` | R27=4 / R28=8 / R29=4 | `0x000AFC2C`, `0x0005338C`, `0x0006D7BC` | `VERIFIED` | Color/AdaBoost dim-spot extra frames *(200-luma)/160 (Rec 27/29 = 4, Rec 28 = 8) |
| `0x05C` | 2 | `s16` | `ahb_roadside_v_horizon_off_px` | px | `1 (s16)` | `0x0080C362` | R27=0 / R28=-100 / R29=0 | `0x000AFCC0`, `0x00058288`, `0x00058578` | `VERIFIED` | Roadside reflector/sign filter vertical horizon offset [px] (Rec 27/29 = 0 = blind above horizon; Rec 28 = -100 px) |
| `0x05E` | 1 | `pad` | `pad_0x05E` | — | `0` | `NONE` | 00 | — | `UNUSED` | 1-byte alignment padding (0x00, never read) |
| `0x05F` | 1 | `u8` | `ahb_roadside_delay_frames` | frames | `1 (u8)` | `0x0080C366` | R27=20 / R28=0 / R29=20 | `0x000AFCC0`, `0x00058288`, `0x00058614` | `VERIFIED` | Roadside filter extra frame delay over node+0x4E (Rec 27/29 = 20, Rec 28 = 0) |
| `0x060` | 4 | `f32` | `ahb_roadside_edge_x_m` | m | `1 (f32)` | `0x0080C370` | R27=20.0 / R28=35.0 / R29=20.0 | `0x000AFCC0`, `0x000583D8`, `0x0005848C` | `VERIFIED` | Roadside filter right-edge projection distance X [m] (Rec 27/29 = 20.0, Rec 28 = 35.0) |
| `0x064` | 4 | `f32` | `ahb_roadside_edge_y_m` | m | `1 (f32)` | `0x0080C374` | R27=-1.5 / R28=-1.0 / R29=-1.5 | `0x000AFCC0`, `0x00058478`, `0x0005849C` | `VERIFIED` | Roadside filter right-edge lateral offset Y [m] (Rec 27/29 = -1.5, Rec 28 = -1.0) |
| `0x068` | 1 | `u8` | `ahb_min_node82_frames` | frames | `1 (u8)` | `0x0080C520` | R27=8 / R28=11 / R29=8 | `0x000AFE84`, `0x000564FC` | `VERIFIED` | Min node+0x82 frame count to set node+0x0F[2] (Rec 27/29 = 8, Rec 28 = 11) |
| `0x069` | 3 | `pad` | `pad_0x069` | — | `0` | `NONE` | 00 00 00 | — | `UNUSED` | 3-byte alignment padding (all 0x00, never read) |
| `0x06C` | 4 | `f32` | `ahb_upper_height_z_250m` | m | `1 (f32)` | `0x0080C530` | R27=6.0 / R28=4.5 / R29=6.0 | `0x000AFE84`, `0x00056590`, `0x0005667C` | `VERIFIED` | Upper streetlight/overhead-sign height Z @ 250 m [m] (Rec 27/29 = 6.0 m, Rec 28 = 4.5 m) |
| `0x070` | 1 | `u8` | `ahb_classifier_mode` | enum | `1 (u8)` | `0x0080C019` | R27=0 / R28=1 / R29=0 | `0x000AFBA0`, `0x0005CD5C` | `VERIFIED` | Classifier pipeline mode: 0 = Color/EU (Rec 27/29), 1 = Mono/Alt (Rec 28) |
| `0x071` | 1 | `pad` | `pad_0x071` | — | `0` | `NONE` | 00 | — | `UNUSED` | 1-byte alignment padding (0x00, never read) |
| `0x072` | 2 | `s16` | `ahb_max_track_age_node81` | frames | `1 (s16)` | `0x0080BF46` | R27=800 / R28=80 / R29=800 | `0x000AFBA0`, `0x0005A290` | `VERIFIED` | Max track age (node+0x4C) for node+0x81 counter update (Rec 27/29 = 800, Rec 28 = 80) |
| `0x074` | 4 | `f32` | `ahb_p1_dark_confirm1_s` | s | `1 (f32)` | `0x0080C10C` | R27=4.0 / R28=4.0 / R29=2.0 | `0x000AFEE0` | `VERIFIED` | P1 (Normal/Active) dark-confirm delay #1 [s] (Rec 27/28 = 4.0, Rec 29 = 2.0) |
| `0x078` | 4 | `f32` | `ahb_p1_dark_confirm2_s` | s | `1 (f32)` | `0x0080C110` | R27=4.0 / R28=4.0 / R29=2.0 | `0x000AFEE0` | `VERIFIED` | P1 (Normal/Active) dark-confirm delay #2 [s] (Rec 27/28 = 4.0, Rec 29 = 2.0) |
| `0x07C` | 4 | `f32` | `ahb_p1_hold_min_floor_s` | s | `1 (f32)` | `0x0080C114` | 0.0 | `0x000AFEE0` | `VERIFIED` | P1 (Normal/Active) min hold floor [s] (0.0) |
| `0x080` | 4 | `f32` | `ahb_p1_std_hold_s` | s | `1 (f32)` | `0x0080C118` | R27=4.0 / R28=4.0 / R29=2.0 | `0x000AFEE0` | `VERIFIED` | P1 (Normal/Active) standard target-lost hold delay [s] (Rec 27/28 = 4.0, Rec 29 = 2.0) |
| `0x084` | 4 | `f32` | `ahb_p1_hwy_long_hold_s` | s | `1 (f32)` | `0x0080C11C` | R27=10.0 / R28=5.0 / R29=3.0 | `0x000AFEE0` | `VERIFIED` | P1 (Normal/Active) highway/long hold delay [s] (Rec 27 = 10.0, Rec 28 = 5.0, Rec 29 = 3.0) |
| `0x088` | 4 | `f32` | `ahb_p1_exit_hold_s` | s | `1 (f32)` | `0x0080C120..0x0080C12B` | R27=4.0 / R28=4.0 / R29=2.0 | `0x000AFEE0` | `VERIFIED` | P1 (Normal/Active) curve/city/ambient exit hold [s] (copied 3x; Rec 27/28 = 4.0, Rec 29 = 2.0) |
| `0x08C` | 4 | `u32` | `ahb_p1_hold_dist_m` | m | `1 (u32)` | `0x0080C13C` | R27=60 / R28=60 / R29=30 | `0x000AFEE0` | `VERIFIED` | P1 (Normal/Active) hold distance [m] (Rec 27/28 = 60, Rec 29 = 30) |
| `0x090` | 4 | `f32` | `ahb_p2_dark_confirm1_s` | s | `1 (f32)` | `0x0080C14C` | R27=3.0 / R28=3.0 / R29=1.0 | `0x000AFEE0` | `VERIFIED` | P2 (Fast) dark-confirm delay #1 [s] (Rec 27/28 = 3.0, Rec 29 = 1.0) |
| `0x094` | 4 | `f32` | `ahb_p2_dark_confirm2_s` | s | `1 (f32)` | `0x0080C150` | R27=3.0 / R28=3.0 / R29=1.0 | `0x000AFEE0` | `VERIFIED` | P2 (Fast) dark-confirm delay #2 [s] (Rec 27/28 = 3.0, Rec 29 = 1.0) |
| `0x098` | 4 | `f32` | `ahb_p2_hold_min_floor_s` | s | `1 (f32)` | `0x0080C154` | 0.0 | `0x000AFEE0` | `VERIFIED` | P2 (Fast) min hold floor [s] (0.0) |
| `0x09C` | 4 | `f32` | `ahb_p2_std_hold_s` | s | `1 (f32)` | `0x0080C158` | R27=3.0 / R28=3.0 / R29=1.0 | `0x000AFEE0` | `VERIFIED` | P2 (Fast) standard hold delay [s] (Rec 27/28 = 3.0, Rec 29 = 1.0) |
| `0x0A0` | 4 | `f32` | `ahb_p2_hwy_long_hold_s` | s | `1 (f32)` | `0x0080C15C` | R27=8.0 / R28=4.0 / R29=2.0 | `0x000AFEE0` | `VERIFIED` | P2 (Fast) highway/long hold delay [s] (Rec 27 = 8.0, Rec 28 = 4.0, Rec 29 = 2.0) |
| `0x0A4` | 4 | `f32` | `ahb_p2_exit_hold_s` | s | `1 (f32)` | `0x0080C160..0x0080C16B` | R27=3.0 / R28=3.0 / R29=1.0 | `0x000AFEE0` | `VERIFIED` | P2 (Fast) curve/city/ambient exit hold [s] (copied 3x; Rec 27/28 = 3.0, Rec 29 = 1.0) |
| `0x0A8` | 4 | `u32` | `ahb_p2_hold_dist_m` | m | `1 (u32)` | `0x0080C17C` | 30 | `0x000AFEE0` | `VERIFIED` | P2 (Fast) hold distance [m] (30 m) |
| `0x0AC` | 4 | `f32` | `ahb_p0_dark_confirm1_s` | s | `1 (f32)` | `0x0080C0CC` | R27=6.0 / R28=6.0 / R29=4.0 | `0x000AFEE0` | `VERIFIED` | P0 (Slow) dark-confirm delay #1 [s] (Rec 27/28 = 6.0, Rec 29 = 4.0) |
| `0x0B0` | 4 | `f32` | `ahb_p0_dark_confirm2_s` | s | `1 (f32)` | `0x0080C0D0` | R27=6.0 / R28=6.0 / R29=4.0 | `0x000AFEE0` | `VERIFIED` | P0 (Slow) dark-confirm delay #2 [s] (Rec 27/28 = 6.0, Rec 29 = 4.0) |
| `0x0B4` | 4 | `f32` | `ahb_p0_hold_min_floor_s` | s | `1 (f32)` | `0x0080C0D4` | R27=1.0 / R28=1.0 / R29=0.0 | `0x000AFEE0` | `VERIFIED` | P0 (Slow) min hold floor [s] (Rec 27/28 = 1.0, Rec 29 = 0.0) |
| `0x0B8` | 4 | `f32` | `ahb_p0_std_hold_s` | s | `1 (f32)` | `0x0080C0D8` | R27=6.0 / R28=6.0 / R29=4.0 | `0x000AFEE0` | `VERIFIED` | P0 (Slow) standard hold delay [s] (Rec 27/28 = 6.0, Rec 29 = 4.0) |
| `0x0BC` | 4 | `f32` | `ahb_p0_hwy_long_hold_s` | s | `1 (f32)` | `0x0080C0DC` | R27=16.0 / R28=8.0 / R29=5.0 | `0x000AFEE0` | `VERIFIED` | P0 (Slow) highway/long hold delay [s] (Rec 27 = 16.0, Rec 28 = 8.0, Rec 29 = 5.0) |
| `0x0C0` | 4 | `f32` | `ahb_p0_exit_hold_s` | s | `1 (f32)` | `0x0080C0E0..0x0080C0EB` | R27=5.0 / R28=5.0 / R29=4.0 | `0x000AFEE0` | `VERIFIED` | P0 (Slow) curve/city/ambient exit hold [s] (copied 3x; Rec 27/28 = 5.0, Rec 29 = 4.0) |
| `0x0C4` | 4 | `u32` | `ahb_p0_hold_dist_m` | m | `1 (u32)` | `0x0080C0FC` | R27=121 / R28=121 / R29=60 | `0x000AFEE0` | `VERIFIED` | P0 (Slow) hold distance [m] (Rec 27/28 = 121, Rec 29 = 60) |

---

## 10. Variant Diff Analysis Across Multi-Record Families

### 10.1 Family A (`LKS_LDW_LKA_LCA`, `Rec 0..12`) — Identical Groups & Varying Fields

- **Identical CRC groups among the 13 records:**
  - Unique records: `Rec 0`, `Rec 1`, `Rec 2` (Kuga/Escape `64.6 km/h`), `Rec 3`, `Rec 4`, `Rec 9` (`L_max=40 m, K_head0=0.3`).
  - Duplicate group 1 (`0x1F5AB140`): **`Rec 5 == Rec 11`** (Focus Mk3.5 EU active!).
  - Duplicate group 2 (`0xBCD18C72`): **`Rec 6 == Rec 7 == Rec 12`** (differs from `Rec 5` only in `+0x124 = 0.15` vs `0.10`).
  - Duplicate group 3 (`0xF0BC816C`): **`Rec 8 == Rec 10`** (softer LDW inner trigger curve & `+0x478 = 0.10`).
- **Two major calibration generations:**
  - **Legacy platform group (`Rec 0..3`, paired with `Rec 17..20`):** wider lane-width LUT axis `[2.6, 2.8, 3.0, 3.5, 4.0] m`, `LKA max hold = 3.7 s`, `LKA v_max = 173 km/h`, `+0x4CC = 6.0 s`, `+0x53C = 0`, `lca_lat_target_offset = 0.30/0.38 m`.
  - **Focus Mk3.5 EU / newer C1MCA group (`Rec 4..12`, paired with `Rec 21..25`):** narrower lane-width LUT axis `[2.6, 2.8, 3.0, 3.2, 3.4] m`, `LDW/LKA v_min = 61.0 km/h`, `LKA v_max = 172 km/h`, `LKA max hold = 6.0 s`, `+0x4CC = 65.0 s`, `+0x53C = 1`, `lca_lat_target_offset = 0.0 m`.

| Offset | Field | R0 | R1 | R2 | R3 | R4 | **R5 (EU)** | R6/7/12 | R8/10 | R9 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `0x080` | `ldw_v_min_kph` | 59.599998 | 59.599998 | 64.599998 | 60.599998 | 61.0 | **61.0** | 61.0 | 61.0 | 61.0 |
| `0x090` | `ldw_v_min_hyst_kph` | 5.0 | 4.3 | 5.0 | 5.0 | 5.0 | **5.0** | 5.0 | 5.0 | 5.0 |
| `0x10C` | `ldw_set0_tlc_thresh_s` | 0.25 | 0.25 | 0.25 | 0.25 | 0.35 | **0.35** | 0.35 | 0.35 | 0.35 |
| `0x110` | `ldw_set0_lat_vel_min_ms` | 0.2 | 0.2 | 0.2 | 0.2 | 0.35 | **0.35** | 0.35 | 0.35 | 0.35 |
| `0x114` | `ldw_set0_param2_x1000` | -0.1 | -0.1 | -0.1 | -0.1 | -0.06 | **-0.06** | -0.06 | -0.06 | -0.06 |
| `0x118` | `ldw_set0_param3_x100` | 0.2 | 0.2 | 0.2 | 0.2 | 0.15 | **0.15** | 0.15 | 0.15 | 0.15 |
| `0x124` | `ldw_set0_param6_x100` | 0.1 | 0.1 | 0.1 | 0.1 | 0.1 | **0.1** | 0.15 | 0.1 | 0.15 |
| `0x1A8` | `ldw_set1_tlc_thresh_s` | 0.25 | 0.25 | 0.25 | 0.25 | 0.35 | **0.35** | 0.35 | 0.35 | 0.35 |
| `0x1AC` | `ldw_set1_lat_vel_min_ms` | 0.2 | 0.2 | 0.2 | 0.2 | 0.35 | **0.35** | 0.35 | 0.35 | 0.35 |
| `0x1B0` | `ldw_set1_param2_x1000` | -0.1 | -0.1 | -0.1 | -0.1 | -0.06 | **-0.06** | -0.06 | -0.06 | -0.06 |
| `0x1B4` | `ldw_set1_param3_x100` | 0.2 | 0.2 | 0.2 | 0.2 | 0.15 | **0.15** | 0.15 | 0.15 | 0.15 |
| `0x24C` | `ldw_set2_tlc_thresh_s` | 0.1 | 0.1 | 0.1 | 0.1 | 0.35 | **0.35** | 0.35 | 0.35 | 0.35 |
| `0x250` | `ldw_set2_lat_vel_min_ms` | 0.2 | 0.2 | 0.2 | 0.2 | 0.35 | **0.35** | 0.35 | 0.35 | 0.35 |
| `0x254` | `ldw_set2_param2_x1000` | -0.2 | -0.2 | -0.2 | -0.2 | -0.06 | **-0.06** | -0.06 | -0.06 | -0.06 |
| `0x258` | `ldw_set2_param3_x100` | 0.2 | 0.2 | 0.2 | 0.2 | 0.15 | **0.15** | 0.15 | 0.15 | 0.15 |
| `0x2E8` | `ldw_set3_tlc_thresh_s` | 0.1 | 0.1 | 0.1 | 0.1 | 0.35 | **0.35** | 0.35 | 0.35 | 0.35 |
| `0x2EC` | `ldw_set3_lat_vel_min_ms` | 0.2 | 0.2 | 0.2 | 0.2 | 0.35 | **0.35** | 0.35 | 0.35 | 0.35 |
| `0x2F0` | `ldw_set3_param2_x1000` | -0.2 | -0.2 | -0.2 | -0.2 | -0.06 | **-0.06** | -0.06 | -0.06 | -0.06 |
| `0x2F4` | `ldw_set3_param3_x100` | 0.2 | 0.2 | 0.2 | 0.2 | 0.15 | **0.15** | 0.15 | 0.15 | 0.15 |
| `0x334` | `lka_v_min_kph` | 59.599998 | 59.599998 | 64.599998 | 60.599998 | 61.0 | **61.0** | 61.0 | 61.0 | 61.0 |
| `0x33C` | `lka_v_max_kph` | 173.0 | 173.0 | 173.0 | 173.0 | 172.0 | **172.0** | 172.0 | 172.0 | 172.0 |
| `0x344` | `lka_v_min_hyst_kph` | 5.0 | 4.3 | 5.0 | 5.0 | 5.0 | **5.0** | 5.0 | 5.0 | 5.0 |
| `0x3C4` | `lka_set0_tlc_thresh_s` | 0.25 | 0.25 | 0.25 | 0.25 | 0.35 | **0.35** | 0.35 | 0.35 | 0.35 |
| `0x3C8` | `lka_set0_lat_vel_min_ms` | 0.2 | 0.2 | 0.2 | 0.2 | 0.35 | **0.35** | 0.35 | 0.35 | 0.35 |
| `0x3CC` | `lka_set0_param2_x1000` | -0.2 | -0.2 | -0.2 | -0.2 | -0.06 | **-0.06** | -0.06 | -0.06 | -0.06 |
| `0x3D0` | `lka_set0_param3_x100` | 0.2 | 0.2 | 0.2 | 0.2 | 0.15 | **0.15** | 0.15 | 0.15 | 0.15 |
| `0x3DC` | `lka_set0_param6_x100` | 0.15 | 0.15 | 0.15 | 0.15 | 0.15 | **0.15** | 0.15 | 0.1 | 0.15 |
| `0x460` | `lka_set1_tlc_thresh_s` | 0.25 | 0.25 | 0.25 | 0.25 | 0.35 | **0.35** | 0.35 | 0.35 | 0.35 |
| `0x464` | `lka_set1_lat_vel_min_ms` | 0.2 | 0.2 | 0.2 | 0.2 | 0.35 | **0.35** | 0.35 | 0.35 | 0.35 |
| `0x468` | `lka_set1_param2_x1000` | -0.2 | -0.2 | -0.2 | -0.2 | -0.06 | **-0.06** | -0.06 | -0.06 | -0.06 |
| `0x46C` | `lka_set1_param3_x100` | 0.2 | 0.2 | 0.2 | 0.2 | 0.15 | **0.15** | 0.15 | 0.15 | 0.15 |
| `0x478` | `lka_set1_param6_x100` | 0.15 | 0.15 | 0.15 | 0.15 | 0.15 | **0.15** | 0.15 | 0.1 | 0.15 |
| `0x4AC` | `lka_intervention_max_hold_s` | 3.7 | 3.7 | 3.7 | 3.7 | 6.0 | **6.0** | 6.0 | 6.0 | 6.0 |
| `0x4CC` | `lka_escalation_t2_s` | 6.0 | 6.0 | 6.0 | 6.0 | 65.0 | **65.0** | 65.0 | 65.0 | 65.0 |
| `0x53C` | `lka_bool_0x53C_u8` | 0 | 0 | 0 | 0 | 1 | **1** | 1 | 1 | 1 |
| `0x58C` | `lka_ctrl_0x58C_x100` | 0.2 | 0.2 | 0.2 | 0.2 | 0.2 | **0.25** | 0.25 | 0.25 | 0.25 |
| `0x5F4` | `lca_lat_target_offset_m` | 0.3 | 0.38 | 0.38 | 0.38 | 0.0 | **0.0** | 0.0 | 0.0 | 0.0 |
| `0x5F8` | `lca_lookahead_v_ref_kph` | 40.0 | 50.0 | 50.0 | 50.0 | 50.0 | **50.0** | 50.0 | 50.0 | 30.0 |
| `0x5FC` | `lca_T_LA_s` | 1.4 | 0.5 | 0.5 | 0.5 | 0.5 | **0.5** | 0.5 | 0.5 | 0.5 |
| `0x600` | `lca_L_max_m` | 150.0 | 60.0 | 60.0 | 60.0 | 60.0 | **60.0** | 60.0 | 60.0 | 40.0 |
| `0x614` | `lca_K_head0` | 0.4 | 0.4 | 0.4 | 0.4 | 0.4 | **0.4** | 0.4 | 0.4 | 0.3 |
| `0x618` | `lca_K_head1_DEAD` | 0.8 | 0.4 | 0.4 | 0.4 | 0.4 | **0.4** | 0.4 | 0.4 | 0.3 |
| `0x620` | `lca_K_curv` | 1.0 | 0.8 | 0.8 | 0.8 | 0.8 | **0.8** | 0.8 | 0.8 | 0.8 |

### 10.2 Family C (`DAS_CORE`, `Rec 14..16`)

- **0 differing bytes:** `Rec 14`, `Rec 15`, and `Rec 16` are **100% byte-identical** (`JAMCRC-32 = 0x55904165`).

### 10.3 Family D (`DAS_SPEED_GATES`, `Rec 17..25`)

Paired 1-to-1 with `Rec 0..12` lower speed thresholds (in m/s vs km/h):

| Record | `+0x00` `v_min_off` (m/s → km/h) | `+0x04` `v_min_on` (m/s → km/h) | `+0x08` `v_max_on` | `+0x0C` `v_max_off` | Paired `Rec 0..12` |
|---|---:|---:|---:|---:|---|
| **Rec 17** | 15.167 (54.60) | 16.550 (59.58) | 68.0 | 70.0 | Rec 0 (59.6 - 5.0) |
| **Rec 18** | 15.400 (55.44) | 16.550 (59.58) | 68.0 | 70.0 | Rec 1 (59.6 - 4.3) / Rec 12 |
| **Rec 19** | 16.670 (60.01) | 17.940 (64.58) | 68.0 | 70.0 | Rec 2 (64.6 - 5.0, Kuga) |
| **Rec 20** | 15.400 (55.44) | 16.830 (60.59) | 68.0 | 70.0 | Rec 3 (60.6 - 5.0) |
| **Rec 21** | 15.560 (56.02) | 16.950 (61.02) | 68.0 | 70.0 | Rec 4 (61.0 - 5.0) |
| **Rec 22** | 15.560 (56.02) | 16.950 (61.02) | 68.0 | 70.0 | **Rec 5 (61.0 - 5.0, Focus EU)** |
| **Rec 23** | 15.560 (56.02) | 16.950 (61.02) | 68.0 | 70.0 | Rec 6 / Rec 11 |
| **Rec 24** | 15.560 (56.02) | 16.950 (61.02) | 68.0 | 70.0 | Rec 7 / Rec 9 |
| **Rec 25** | 15.560 (56.02) | 16.950 (61.02) | 68.0 | 70.0 | Rec 8 / Rec 10 |

### 10.4 Family F (`AHB_HLA`, `Rec 27..29`)

| Offset | Field | **Rec 27 (EU)** | Rec 28 | Rec 29 |
|---|---|---:|---:|---:|
| `0x000` | `ahb_v_on_ms` | **11.11** | 13.89 | 11.11 |
| `0x004` | `ahb_v_off_ms` | **8.61** | 11.67 | 8.61 |
| `0x018` | `ahb_city_min_lamps_lo_v` | **2** | 2 | 4 |
| `0x01C` | `ahb_city_min_lamps_hi_v` | **5** | 5 | 6 |
| `0x040` | `ahb_city_lamp_min_luma` | **180** | 180 | 200 |
| `0x044` | `ahb_luma_weight_primary` | **-1.6** | -0.1 | -0.4 |
| `0x048` | `ahb_curve_suppress_v_min_ms` | **11.11** | 18.0 | 20.0 |
| `0x04C` | `ahb_hwy_barrier_filter_en` | **1** | 0 | 0 |
| `0x04D` | `ahb_min_accept_frames` | **24** | 36 | 42 |
| `0x04E` | `ahb_sat_bypass_offset` | **4** | 6 | 14 |
| `0x050` | `ahb_classifier_min_luma` | **120** | 130 | 170 |
| `0x054` | `ahb_luma_weight_secondary` | **-0.6** | -0.1 | -0.6 |
| `0x058` | `ahb_color_adaboost_base_frames` | **8** | 9 | 8 |
| `0x05A` | `ahb_color_adaboost_dim_slope` | **4** | 8 | 4 |
| `0x05C` | `ahb_roadside_v_horizon_off_px` | **0** | -100 | 0 |
| `0x05F` | `ahb_roadside_delay_frames` | **20** | 0 | 20 |
| `0x060` | `ahb_roadside_edge_x_m` | **20.0** | 35.0 | 20.0 |
| `0x064` | `ahb_roadside_edge_y_m` | **-1.5** | -1.0 | -1.5 |
| `0x068` | `ahb_min_node82_frames` | **8** | 11 | 8 |
| `0x06C` | `ahb_upper_height_z_250m` | **6.0** | 4.5 | 6.0 |
| `0x070` | `ahb_classifier_mode` | **0** | 1 | 0 |
| `0x072` | `ahb_max_track_age_node81` | **800** | 80 | 800 |
| `0x074` | `ahb_p1_dark_confirm1_s` | **4.0** | 4.0 | 2.0 |
| `0x078` | `ahb_p1_dark_confirm2_s` | **4.0** | 4.0 | 2.0 |
| `0x080` | `ahb_p1_std_hold_s` | **4.0** | 4.0 | 2.0 |
| `0x084` | `ahb_p1_hwy_long_hold_s` | **10.0** | 5.0 | 3.0 |
| `0x088` | `ahb_p1_exit_hold_s` | **4.0** | 4.0 | 2.0 |
| `0x08C` | `ahb_p1_hold_dist_m` | **60** | 60 | 30 |
| `0x090` | `ahb_p2_dark_confirm1_s` | **3.0** | 3.0 | 1.0 |
| `0x094` | `ahb_p2_dark_confirm2_s` | **3.0** | 3.0 | 1.0 |
| `0x09C` | `ahb_p2_std_hold_s` | **3.0** | 3.0 | 1.0 |
| `0x0A0` | `ahb_p2_hwy_long_hold_s` | **8.0** | 4.0 | 2.0 |
| `0x0A4` | `ahb_p2_exit_hold_s` | **3.0** | 3.0 | 1.0 |
| `0x0AC` | `ahb_p0_dark_confirm1_s` | **6.0** | 6.0 | 4.0 |
| `0x0B0` | `ahb_p0_dark_confirm2_s` | **6.0** | 6.0 | 4.0 |
| `0x0B4` | `ahb_p0_hold_min_floor_s` | **1.0** | 1.0 | 0.0 |
| `0x0B8` | `ahb_p0_std_hold_s` | **6.0** | 6.0 | 4.0 |
| `0x0BC` | `ahb_p0_hwy_long_hold_s` | **16.0** | 8.0 | 5.0 |
| `0x0C0` | `ahb_p0_exit_hold_s` | **5.0** | 5.0 | 4.0 |
| `0x0C4` | `ahb_p0_hold_dist_m` | **121** | 121 | 60 |
