# IPMA Biblia — Ford Focus Mk3.5 IPMA (Continental `CSF2F0`) Teljes Rendszer- és Firmware-Referencia

**Utolsó frissítés:** 2026-11-30  
**Platform:** Continental A.D.C. GmbH `CSF2F0` · Ford Focus Mk3.5 IPMA (`UDS 0x706` / `0x70E`, HS-CAN)  
**Firmware-alap:** Host M32R `F1FT-14F397-AG` (`4.93.06`) · Vision DSP `F1FT-14F397-BE` (`4.90.03`) · Kalibráció `F1FT-14F398-AG` · SBL `F1FT-14F399-AD`  
**Módszertan:** 100%-ban statikus disassembly (`host.lst`, `dsp_full.dis`, `sbl.asm`), nyers bináris verifikáció, hardveres M32192 FPU dekódolás és `m32r_emu` élő CPU/FPU/HPI emuláció. Minden állítás pontos címmel és `[VERIFIED]` / `[HYPOTHESIS]` címkével dokumentálva a forrásriportokban.

---

## 1. Összefoglaló lefedettségi mátrix

| Réteg / Artifact | Lefedettség & Verifikált darabszám | Fő géppel olvasható fájl | Részletes dokumentáció |
|---|---:|---|---|
| **Kalibráció (`F1FT-14F398-AG`)** | **25 613 / 25 613 B (100,00%)**, 30/30 rekord, **580 mező**, **0 ismeretlen bájt** | [`cal_schema.json`](re/cal_schema.json) · [`F1FT-14F398-AG.a2l`](re/exports/F1FT-14F398-AG.a2l) (**3 915** `CHARACTERISTIC`) | [`cal_100pct_field_map.md`](re/cal_100pct_field_map.md) |
| **M32R Host szimbólumok (`AG`)** | **3 343 sor** (**707 `VERIFIED`**: 670 függvény + 37 RAM globális, 99,9% Flash, 7 411 `bl` él) | [`m32r_symbols.tsv`](re/m32r_symbols.tsv) · [`ghidra_import_m32r.py`](re/exports/ghidra_import_m32r.py) | [`m32r_callgraph_summary.md`](re/m32r_callgraph_summary.md) |
| **TI DM6437 DSP szimbólumok (`BE`)** | **2 179 sor** (**1 302 `VERIFIED`**, 100,0% = 1 035 264 B kód, 25 `.cpp` TU, **0 `UNKNOWN`**) | [`dsp_symbols.tsv`](re/dsp_symbols.tsv) · [`ghidra_import_dsp.py`](re/exports/ghidra_import_dsp.py) | [`dsp_callgraph_summary.md`](re/dsp_callgraph_summary.md) |
| **UDS / DID / RID / DTC / NVM / CAN** | **14 SID**, **59 DID**, **19 RID**, **44 DTC**, **287 EEPROM blokk**, **5 TX + 24 RX CAN ID** (113/113 UDS handler feloldva) | [`m32r_uds_tables.json`](re/m32r_uds_tables.json) | [`m32r_uds_did_dtc_can.md`](re/m32r_uds_did_dtc_can.md) |
| **DSP `SR*` táblafelismerő DB** | **7 fő** (`17×17`) + **7 kieg.** (`12×24`) bank, **150 fő + 56 kieg. StVO** tábla, **245 ország** | [`dsp_sr_classes.json`](re/dsp_sr_classes.json) | [`dsp_sr_classifier_math.md`](re/dsp_sr_classifier_math.md) · [`dsp_tsr_pca_qda_uart_meas.md`](re/dsp_tsr_pca_qda_uart_meas.md) |
| **Rust `m32r_emu` emulátor** | **47/47 teszt PASS** (0 warning, 0 külső crate), `--symbols`, `--trace-calls`, `--profile`, `disasm` | [`emulator/m32r_emu/`](../emulator/m32r_emu/README.md) | [`emu_symbol_integration_plan.md`](re/emu_symbol_integration_plan.md) |

---

## 2. Hardver-, memória- és boot-architektúra

### 2.1 Kétprocesszoros hardver-felépítés
| Komponens | Chip / Specifikáció | Tárolás / Memória | Fő szerep |
|---|---|---|---|
| **Host MCU** | **Renesas M32R (`M32192`)**, big-endian, hardveres FPU (`.word 0xD...`) | **1 MB belső Flash** (`0x000000..0x0FFFFF`: 64 KB PBL + `0x10000..0xF4E37` App + `0x902000..0x90840C` Cal ablak), **192 KB RAM** (`0x804000..0x82FFFF`), **8 KB EEPROM** (`287` blokk) | OSEK 14-task RTOS, HS-CAN / Vector COM, UDS (`0x706`), **élő XCP (`0x63E`/`0x63F`)**, `MT9V024` Imager Control (`IC`), 8-becslős Kalman `VDY`, **teljes AHB képfeldolgozó & 200-node tracker (DRI)**, LKA/LCA/LDW szabályozó, Driver Alert (`DAS`), TSR/NAVI fúzió, HPI DSP boot |
| **Vision DSP** | **TI `TMS320DM6437Q`** (DaVinci C64x+, little-endian, 600 MHz) | **Külső SPI Flash** (SBL SIO bit-bang `0x8204D4` @ logikai `0x200000`, zlib `wbits=11`), **32 MB DDR2** (`0x80000000..0x81FFFFFF`), **128 KB L2** (64 KB cache + 64 KB SRAM `0x10800000..0x1080FFFF`) | DSP/BIOS 5.x, VPFE/CCDC 7-pufferes (`752×480×2`) képrögzítés, 5-taskos EDMA3 ROI ütemező, Sávdetektálás (`Canny`, `LDUDUtKalman`, `FDLAlgo`, `ClothoidTracker`, `LDObstacleTracker`, `AutoCalibrate`, `Blockage`), Jelzőtábla-felismerés (`SR*` Whitened PCA + 2-edfokú Schürmann-polinom osztályozó), L2 CPU önteszt |
| **CMOS szenzor** | **Aptina `MT9V024`** (`752×480` aktív + `113` blank, 12→10 bit HDR, ~33,2 fps, chip ID `0x1324`) | I²C `0x98/0x99` (`0x4DFB8`) + M32R shadow (`0x81953C + 2*reg`) | Párhuzamos videobusz egyszerre táplálja a **DM6437 VPFE/CCDC**-t ÉS az **M32192 DRI**-t |

### 2.2 Boot-lánc, OSEK kernel & SBL (`[VERIFIED]`)
Részletek: [`m32r_rtos_hw_sbl_stage1.md`](re/m32r_rtos_hw_sbl_stage1.md) · [`m32r_csf2f0_architecture.md`](architecture/m32r_csf2f0_architecture.md) · [`dsp_dm6437_architecture.md`](architecture/dsp_dm6437_architecture.md)

1. **M32R Elsődleges Bootloader (`0x00000..0x0FFFF`, 64 KB — nincs a VBF-ekben):** validálja az app `BootNfo` CRC-32-t (`0x10224 = 0x0CBC60C1`), majd átadja a vezérlést a `0x10000` reset vektornak (`0x10000 → 0xAB750 → 0xD2340`).
2. **M32R App Startup:** `.data` másolás (`0x1027C → 0x804008`, `0x2124` B + 4 B `0xEC408`), `.bss` nullázás (`0x8064CC..0x82F688`), stack (`SPU=0x810000`, `SPI=0x8064C8`), futásidejű `~CRC-32C` tail ellenőrzés (`0x840A4` vs `0xF4E30 = 0x46C3AE4E`), majd `0xAC2C0 → StartOS (0x8BBA4)`.
3. **OSEK Kernel (`14` task):** belépési tábla `0xE3A54`, stackek `0xE39E4`, TCB-k `0xE3A1C`, prioritások `0xE3A92`, alarm tábla `0xE83EC` (`10 / 20 / 30 / 50` tick ciklusok, `0x8AB94`), master IRQ diszpécser `0xD24FC`, OS tick `0x100BC → 0x8DEE4`.
4. **SBL (`F1FT-14F399-AD`, RAM `0x820000`, 4 912 B):** 1 MB belső flash 64 KB szektor-törléssel (`0x82041C`) és 256 B lapírással (`0x820330`); a logikai `0x200000` DSP blokkot külső **SPI flash-be** írja SIO-n keresztül (`0x8204D4`).
5. **DSP Boot (Stage-1 Loader `0xEC40C..0xF4E17`, 35 KB):** M32R `0x90F44 → 0x90CA0 → 0x4F528` HPI-n (`0x00100000`) feltölti a DM6437 DDR2 `0x81400000`-ra, majd a `0x01C40008` boot-címen indítja (`0x90C4C`). A Stage-1 loader ellenőrzi a `0xADC0C119` wrappert (`crc_comp`, `crc_uncomp`, max `0x600000`), **`zlib wbits=11`**-gyel kicsomagolja a 21-szekciós `hex6x` boot-táblát, kiszámolja a `0x81000000..0x813FFFFF` IEEE CRC-32-t `0x10800018`-ra, és elindítja a DSP `0x80000000 → c_int00 (0x81220560) → main (0x81200F80) → BIOS_start (0x812200E8)` láncot.

### 2.3 Integritási rétegek (100%-ban reprodukálva)
- **Kalibráció (`F1FT-14F398-AG`, 4 réteg):** (1) 30× per-rekord `JAMCRC-32` (`cal+0x74+r*12+8`), (2) `BootNfo+0x1C` metaadat `JAMCRC-32` (`0xBFEB7F98`), (3) VBF blokk `CRC16-CCITT`, (4) VBF `file_checksum` `CRC32`.
- **M32R EXE (`F1FT-14F397-AG`, 4 réteg):** (0) futásidejű `~CRC-32C` tail @ `0xF4E30` (`0x46C3AE4E`), (1) `BootNfo` IEEE `CRC32` @ `0x10224` (`0x0CBC60C1`), (2) VBF blokk `CRC16-CCITT`, (3) VBF `file_checksum` `CRC32`.
- **DM6437 DSP (`F1FT-14F397-BE`, 6 réteg + `wbits=11`):** VBF `file_checksum`, 3× blokk `CRC16-CCITT`, wrapper `crc_comp` (= UDS `FD22` w2), wrapper `crc_uncomp`, külső `BootNfo+0x24` `CRC32`, és pontos `wbits=11` `hex6x` lezárás.

---

## 3. Teljes kalibrációs szótár (`F1FT-14F398-AG` — 30/30 rekord, 100,00%)

Részletek: [`cal_100pct_field_map.md`](re/cal_100pct_field_map.md) · [`cal_schema.json`](re/cal_schema.json) · [`F1FT-14F398-AG.a2l`](re/exports/F1FT-14F398-AG.a2l) · validátor: [`parse_cal_schema.py`](../tools/re/parse_cal_schema.py)

A `0x000E89ED` (380 kulcs) → `0x000E8824` (38 soros `arg0[12]`) tábla (`DE00[0:6] + DE02[13]` alapján) mind a **30 rekordot** élő, 6 családba rendezett kalibrációs blokkra képezi le. A **Focus Mk3.5 EU gyári As-Built (`DE00 = 06 01 01 02 01 12`, `DE02[13] = 0x00`, Row `15`)** aktív rekordjai:

| Család | Rekordok | Méret/rek. | Aktív (Focus EU) | Mezők | M32R RAM / Fogyasztó | Funkció |
|---|---|---:|---:|---:|---|---|
| **`LKS_LDW_LKA_LCA`** | `Rec 0..12` (13×) | `0x624` (1 572 B) | **`Rec 5`** (`0x904090`) | 251 | `0x42544 → 0x804708..804A33` | Közös LKS + LDW (4 zóna) + LKA (2 zóna, hold `+0x4AC`, LPF `+0x54C`) + LCA (`T_LA`, `L_max`, `K_head0`; egyetlen nem-nulla halott mező: `+0x618` `K_head1`) |
| **`TSR_HOST`** | `Rec 13` (1×) | `0x35C` (860 B) | **`Rec 13`** (`0x90704C`) | 45 | `0x82C240` (`0x9A414`, `0x93580`, `0x93788`) | 34 osztály-konfidencia küszöb (`0,6`), új-tábla `5000 ms` timerek (`+0x098/+0x09E`), `37×2` km/h & mph perzisztencia-távolságok, NAVI fúzió |
| **`DAS_CORE`** | `Rec 14..16` (3×) | `0x3F8` (1 016 B) | **`Rec 15`** (`0x9077A0`) | 204 | `0x39CC8 → 0x8041B0..80467F` | **Driver Alert System (DAS)** fáradtság-algoritmus (`Rec 14..16` bájtra azonos, 13 halott bájt `+0x008..+0x014`) |
| **`DAS_SPEED_GATES`** | `Rec 17..25` (9×) | `0x010` (16 B) | **`Rec 22`** (`0x908104`) | 4 | `0x3A81C → 0x80464C..80465C` | DAS 4 sebességkapu (`v_min_off=15,56`, `v_min_on=16,95`, `v_max_on=68,0`, `v_max_off=70,0` m/s) |
| **`IC_THERMAL`** | `Rec 26` (1×) | `0x030` (48 B) | **`Rec 26`** (`0x908184`) | 18 | `0x82C59C` (`0x7B030`, `0x858B8`, `0x85170`) | `MT9V024` expozíciós időzítések + ECU hővédelem (`75,0 °C` visszahűlés / `97,0 °C` túlmelegedés / `5,0 s` debounce; 8 halott bájt `+0x1A..+0x21`) |
| **`AHB_HLA`** | `Rec 27..29` (3×) | `0x0C8` (200 B) | **`Rec 27`** (`0x9081B4`) | 58 | `0x80BCC0` (`0x6C754`, `0x6D754`) | Teljes AHB/HLA (`V_ON/OFF`, kanyar-rádiusz, `4000/10000` lux hiszterézis, `600/450/150/300 m`, táblaszűrő `+0x4E..+0x6C`, `P0/P1/P2` időzítők) |

---

## 4. M32R Host alkalmazás-alrendszerek (`F1FT-14F397-AG`)

### 4.1 LKA / LCA / LDW & 8-becslős VDY (`[VERIFIED]`)
Részletek: [`m32r_lka_lca_ldw_vdy.md`](re/m32r_lka_lca_ldw_vdy.md)
- **DSP sávkimenet (`0x82D040`, `0x8C` B) három fogyasztója:** `0x3A948` (DAS), `0x44388` (LKA/LCA/LDW + `blockage_state → DTC 0x1E1E`), `0xA5B94` (TSR sávmodell `0x82A464` + `MEASFreeze 0x20041500`).
- **Egzakt oldalirányú szabályozó (`0x48770`, `HS 0x0A5` @ 100 Hz):**
  $$L_{\text{eff}} = \frac{S_L}{100}\cdot\operatorname{clamp}(v\cdot T_{\text{LA}} + L_{\text{off}},\, L_{\min},\, L_{\max}) \qquad (S_L = 3{,}0\text{ LKA} / 1{,}0\text{ LCA};\; T_{\text{LA}} = 0{,}5\text{ s},\; L_{\text{off}} = 50\text{ m},\; L_{\min} = 10\text{ m},\; L_{\max} = 60\text{ m})$$
  $$\theta_{\text{ref}} = \frac{1}{100}\left(K_{\text{lat}}\frac{y_{\text{err}}}{L_{\text{eff}}} - K_{\text{head0}}\,\psi + K_{\text{curv}}\,C_0\,L_{\text{wb}}\right) \qquad (K_{\text{lat}}=1{,}0,\; K_{\text{head0}}=0{,}4,\; K_{\text{curv}}=0{,}8)$$
  Kimenet: `LaRefAng` (`±102,4 mrad`, `0,05 mrad/bit`), `LaCurvature` (`5e-6 1/m/bit`), két 8-bites checksum (`sig 94`, `sig 83`). A `Rec 5` `37,04 / 110,0 / 50,0` értékei a `0x8099B6` által váltott **MPH sebességkapuk**.
- **8-becslős Kalman VDY (`0xCE18C → 0xBA370` → `0x82C6C8`):** sebesség (`0xC6F44`), kerékkerület-arány (`0xC3108`), mozgásállapot (`0xCAD90`), giroszkóp-offset (`0xB96D4`), oldalgyorsulás-offset (`0xB7E0C`), kormány-yaw (`0xC1F8C`), kerékkülönbség-yaw (`0xCCE8C`), master yaw/görbület fúzió (`0xBE91C`). A teljes `0x2DC` B HPI `0x2008` payloadba **a `HS 0x010` kormányszög is átmegy (`0x2008 + 0x28`)**.

### 4.2 Driver Alert System (`DAS`) & Teljes ADAS funkció-audit (`[VERIFIED]`)
Részletek: [`m32r_das_fcw_deep.md`](re/m32r_das_fcw_deep.md) · [`m32r_das_closed_appendix.md`](re/m32r_das_closed_appendix.md)
- **Ütemezés & kimenet:** 20 ms-os OSEK alarm (`0x3AE20`), belső fázisszámlálóval 5 hívásonként (**100 ms** / 10 Hz) frissül a `0x3C0B0` (23,9 KB generált Simulink/TargetLink lépésfüggvény). Kimenet (`0x8098E8..EB → 0x82C6A4 → HS 0x298 b5`): `DasWarn` (`b5[7:6]`: `0=nincs, 1=sárga/120 s, 2=piros/300 s`), `DasAlrtLvl` (`b5[5:3]`: `0..5`), `DasStats` (`b5[2:1]`: `0..3`), `DasOn` (`b5[0]`). Perzisztens statisztika: **DID `0xFD1B` / NVM `0xC4`** (megtett km, Stage 1 / Stage 2 figyelmeztetésszám).
- **Bemenetek & belső matek lezárva:** DAS engedélyező kapcsoló = **CAN `0x0C8 b3[1]`**, VDY `+0xFC` = kompenzált yaw rate (`rad/s`), belső osztályozó FSM `0x3B78C` (`S.27E ∈ {0,1,2}` `T.276` 1-ciklusos késleltetéssel), reset `v < 2,8 m/s`-nél.
- **Gyári OEM bug az `S.0C0` (`0x407A4`) pályaelhajlás-metrikában:** a `v2E0` tag **inicializálatlan stack-olvasás** (`0x3B404..0x41E00`-ben senki nem írja), determinisztikus stack-maradvány offsetet visz a képletbe!
- **Teljes ADAS funkció-audit (ezen a Focus Mk3.5 CSF2F0 builden):**
  - ✅ **Jelen van:** LKS/LKA/LCA, LDW, DAS (Driver Alert), TSR, AHB/HLA, AutoCalibrate, Blockage.
  - ❌ **Teljesen hiányzik:** FCW, AEB / Pre-Collision, ACC / radar-fúzió, gyalogos-felismerés, kanyarsebesség-asszisztens, BLIS/CTA.

### 4.3 AHB / HLA képfeldolgozó, 200-node tracker & 3D projekció (`[VERIFIED]`)
Részletek: [`m32r_ahb_tracker_full.md`](re/m32r_ahb_tracker_full.md) · [`ahb_road_sign_false_dip.md`](m32r/ahb_road_sign_false_dip.md)
- **DRI → Peak → Blob:** `0x6C5C0 → 0x8E4D4 → 0x72B60/72BB8` (21-soros mod-21 gyűrűbuffer `0x81983C`, `stride 0x2E4`), 5×5 gyémánt peak-detektor (`0x73828`, max **500 csúcs/frame** @ `0x80E674`), blob-fázis (`0x742D4`).
- **200 × `0xA0` B tracker (`0x811260`):** teljes `+0x00..+0x9F` struktúra (ROI X/Y `+0x52/+0x54`, térbeli hash `0x81120C/0x819140`, asszociáció `0x761AC/0x7638C`, kinematika `0x78FE8`, reaper `0x75740`).
- **3D projekció (`0x20F14`, kamera `0x80E268`):** `fx=fy=1167,0`, `cx=376`, `cy=240`, `pitch=-1°`, síkmetszés `H=0,5 m` (`0x6D61C`), 1000 m horizont-klamp, 40-hívásos `0x5CD5C` osztályozó → `0x6D754`/`0x6DB34` (Class 1/2/3: `0x80CC58`/`34`/`7C`) → `0x80CBE4 → 0x82C88C → HS 0x298` (`0x250D0`, Tier 0 hook `0x2548C`).

### 4.4 TSR Host fúzió (`Rec 13` → `HS 0x1B5`), `MT9V024` IC & HPI (`[VERIFIED]`)
Részletek: [`m32r_tsr_ic_hpi.md`](re/m32r_tsr_ic_hpi.md) · [`night_vision_r0x35.md`](m32r/night_vision_r0x35.md)
- **TSR Host (`0x99C88` init, `0x99DC8` ciklikus):** DSP `0x2010 +0x090` (`0x82D3A8`) **StVO × 1000** kódokat ad (`274505..274631` sebesség, `+4000` feloldás, `282000` általános feloldás, `276/277/280/281xxx` előzni tilos). Kijelzési konfidencia-kapu = `Rec 13` 34×`0,6` (`0x9AE88` → `0xA1354`/`0x965E4`). Életciklus: `3` (új, `5000 ms` @ `Rec 13 +0x098/+0x09E`) → `2` (`min` m) → `1` (`max` m) → lejárt; `37×2` km/h & mph táblák (36. sor: előzés `1100 / 2200 m`), 22 kiegészítő tábla (`0x950E0`, `b7` routing `0xA7220`), **NAVI fúzió a `HS 0x17E` 4 jeléből** (30-elemű térképkód-tábla) → `HS 0x1B5` (`0x24698`).
- **`MT9V024` IC (`0x80F6C..0x81590` → `0x81953C + 2*reg`):** teljes shadow regiszter-tábla leemulálva (`R0x35 = 0x0012` = `1,125×`, `R0x0B = 590`, chip ID `0x1324`, RO maszk `0xE1DC4`), 3-állapotú expozíciós hurok (`#590/#25` be State 2, `#577/#31` ki State 2).
- **HPI híd (`0x00100000`):** 44-elemű provider tábla (`0xD4574`), `0x3010` pull (`0x14700`), `0x2008` builder (`0x148A0`), DSP felügyelet (`0x7F3B8/3D0`, `0x2E00..0x2E06`, `0x12345678` handshake).

---

## 5. TI DM6437 DSP Vision Pipeline (`F1FT-14F397-BE`)

Részletek: [`dsp_callgraph_summary.md`](re/dsp_callgraph_summary.md) · [`dsp_video_edma_canny_actl.md`](re/dsp_video_edma_canny_actl.md) · [`dsp_lane_fdl_autocal_blockage.md`](re/dsp_lane_fdl_autocal_blockage.md) · [`dsp_sr_classifier_math.md`](re/dsp_sr_classifier_math.md) · [`dsp_tsr_pca_qda_uart_meas.md`](re/dsp_tsr_pca_qda_uart_meas.md)

### 5.1 Video / EDMA3 ROI / System Tasks / L2 CPU Self-Test
- **App vs. TI réteg:** `CONT_APP` **89,07%** (1 522 függvény / 922 KB, 25 `src\kernel\*.cpp` TU), `TI_EDMA3_IOM_DRV` 5,67%, `TI_DSPBIOS` 2,94%, `TI_RTS_MATH` 2,00%, `TI_RTDX` 0,31%.
- **VPFE/CCDC & EDMA3:** `TSK_ccdc` (`0x811C9F08`) 7-pufferes (`0x80000E00`, `stride 0xB0400`) + 4×12 B FIFO tear-check (`0x80000100`, IOM cmd `0x320086`, VSYNC msg `4`); 5-taskos ROI-pipeline (EDMA3 csatornák `1002/1004`, 164 B ROI-leíró, 4/8-px igazítás, ping-pong L2 DMA).
- **DSP hibakatalógus (`TSK_MON` / `TSK_ERR`):** `0x80D` (SigMon), `0x80E` (frame-drop watchdog), `0x80F` (L2 önteszt), `0x810` (CODE SEG CRC), `0x811` (PSC alive), `0x3403` (ROI hiba).
- **L2 CPU önteszt (`0x10804A00..0x10807800`):** 7 C64x+ kernel (`T0..T6`: címzés, 64-bit ALU, Galois `DOTPNRSU2`, `NORM`, CSR SAT, predikáció, 40-bit `ADDU/SUBU`).
- **`UART0` (`0xADC0C11A`) & `MEAS_ASP` & `0x3010`:** UART0 csak státusz/számláló/test-GPIO link (nincs parancs-diszpécser; az igazi a 15 soros HPI/MSGQ `0x8110E250`); `MEAS_ASP` `1005` (`0x3ED`) futásidejű regisztrációs kapacitás; mind a **19 `0x3010` tükör-getter halott kód a DSP-n** (0 élő hívó).

### 5.2 Sávkövetés, `FDLAlgo`, `AutoCalibrate` & `Blockage` (`[VERIFIED]`)
- **Egységes Kalman-mag (`LDUDUtKalman`, `0x811BBF0C`):** mind a 6 tracker (`Boundary`, `Obstacle`, `DashedSegment`, `Lane`, `YawRate`, `Clothoid`) 64-bites szoftveres lebegőpontos `{mantissa_q30, exp_0x380}` **U-D-U^T Kalman-szűrőn** fut.
- **`LaneContext` (`A11 = 0x8081F298`, ~`0xFC850` B):** 7×`0x36D0` határvonal-track (`+0x4B178`), `LDObstacleTracker` (`+0x7C4C0`, 7×4-állapotú okklúziós vágás), `FDLAlgo` (`+0xE8C58`, `ctx+0x894 = 1`, 2× 2-állapotú `ClothoidTracker`), FDL kimenet **`+0xE8C38..+0xE8C54`**, `Blockage` (`+0xF1A50..FC850`, `16×24 = 384` csempe).
- **`MarkerType` (`0x8112F12C` + `0x8112F608`):** `0,70` arány, `v·dt` integrálás, `25 m` fő váltási küszöb + 3 gyorsváltási ág; `0x8112F608` `>=5` kollineáris 44 B szegmensből képez max 7×52 B derivált rekordot.
- **`AutoCalibrate` (`0x8114B430`) & `ApplyTrackedPitch` (`0x8114D084/DA14`):** dupla 256-bines pitch/yaw hisztogram (`<0,003 1/m` egyenes-kapu, `0,10°` holtsáv, `±4°`/`±5°` klamp) → `0x2010 +0x400/+0x414` (DID `41BB`). `ApplyTrackedPitch_2` a `ctx+0x70C`-n felezi a Canny min küszöböt (`18 → 9`).
- **`Blockage` (`0x811B8560`):** `384` csempe (`var < 35,0`), **`v_ego > 15,0 m/s` (`54 km/h`) sebességkapuval** (`0x811B8EAC`), 3-állapotú FSM (`0,65/0,90 → 2`, `0,33/0,40 → 1`, `<0,20/<0,10 → 0`) → `0x80A52610[31]` (`0..3` → DTC `1E1E`).
- **ROM platform-bankok (`0x80A4DCC8` / `0x80A4E388`):** 6 Ford platform-rekord (Focus C346, Focus ST, Kuga C520, C-Max C344, Focus alt, Transit Connect V408), 7 kamera/futómű alrekord és 73 szó TSR alapérték.

### 5.3 Jelzőtábla-felismerés (`SR*` — Whitened PCA + 2-edfokú Schürmann-polinom, `[VERIFIED]`)
- **Matematika (`SRCLApplyPcClassifier` `0x811DD0B0`/`0x811DD1F0`):** NEM QDA és NEM Q14! Fő tábláknál `17×17` (`289` px) normalizált patch → int32 whitened PCA (`>> 22`) → 2-edfokú polinom (`p = [S_x, x_i, x_i x_j]`, `dim_poly = 861/1225/561`, `S_x=64, S_w0=2^19, S_w1=2^18, S_w2=2^17`) → euklideszi elutasítási sugár ($r_k^2 = \|\mathbf{y} - \mathbf{e}_k\|^2$, reject `0,33×`). Kiegészítő tábláknál `12×24` (`288` px), int16 PCA (`>> 23`, `S_x=32`).
- **`Sec 15` bankok (`0x81000000..0x81101710`, 0 rés):** **7 fő 32-bites bank** (`8 / 17 / 17 / 6 / 14 / 14 / 5` — Bank 0 router `K=8`, Bank 1–2 statikus sebesség/előzés `K=17`, Bank 3 statikus feloldás `K=6`, Bank 4–5 LED/VMS `K=14`, Bank 6 LED feloldás `K=5`) + **7 kiegészítő 16-bites bank** (`0x240`-stride template-ek; EU build Case 0/3 `K=9`).
- **StVO & Országtábla:** **150 fő StVO** (`0x8110ADB8`, statikus `+0` / LED `+1`) + **56 kiegészítő StVO** (`0x8110D818`) → `SR_BuildResultTable` (`0x811B4FD8`) → `0x2010 +0x090` (`0x80A52B3C`). A **245 országos tábla** (`0x81101710`, ISO-3166 numeric) `+0x10` mezője mindenhol `0`, `+0x14` halott.

---

## 6. Diagnosztika, HS-CAN mátrix, élő XCP & `MEAS` telemetria

Részletek: [`m32r_uds_did_dtc_can.md`](re/m32r_uds_did_dtc_can.md) · [`m32r_uds_tables.json`](re/m32r_uds_tables.json) · [`m32r_xcp_meas_debug.md`](re/m32r_xcp_meas_debug.md)

- **UDS (`0x706`/`0x70E`/`0x7DF`):** **14 aktív SID** (`0x10`, `0x11`, `0x14`, `0x19`, `0x22`, `0x27`, `0x2E`, `0x31`, `0x34–0x37`, `0x3E`, `0x85`), **59 DID** (58 olvasható + `0xFD08` write-only; 10 írható DID: `D700/01`, `DE00..DE03`, `FD05..FD08`), **19 RoutineControl RID** (`0x0202`, `0x204E..2050`, `0xF008/09`, `0xDC00/01` stb.), **44 DTC slot** (32 külső 3-bájtos Ford/UDS DTC + 12 belső bucket), **287 EEPROM blokk** (`0x000..0x11E` az 8 KB-os EEPROM-ban).
- **Teljes HS-CAN mátrix:**
  - **5 TX ID:** `0x0A5` (LKA/LDW, 100 Hz), `0x1B5` (TSR, 50 Hz), `0x298` (AHB + DAS, 50 Hz), **`0x63E` (Vector XCP TX)**, `0x70E` (UDS Resp).
  - **24 RX ID:** **21 Vector COM RX PDU** (`0x010`, `0x030`, `0x080`, `0x0C8`, `0x0D0`, `0x138`, `0x140`, `0x160`, `0x17E`, `0x180`, `0x190`, `0x1A8`, `0x1C0`, `0x1E0`, `0x208`, `0x218`, `0x260`, `0x270`, `0x310`, `0x340`, `0x360`, 70 RX jel, 21/21 DLC-igazolt) + **`0x63F` (Vector XCP RX)** + `0x706`/`0x7DF`.
- **Élő Vector XCP-on-CAN (`0x63E`/`0x63F`):** gyári `F1FT-14F397-AG`-ben **bootkor feltétel nélkül inicializálódik** (`0x000CF460`), **39 aktív PID** (`0xFF..0xCA` + Continental `USER_CMD 0xF1`), `HighRateEvent10ms` (Event 0, 10 ms, OSEK Task 7), 256 B dinamikus DAQ/ODT pool (`0x0082F512..0x0082F611`), `0x00900000..0x00902000` virtuális EEPROM ablak; `SET_MTA`/`UPLOAD`/`SHORT_UPLOAD`/`BUILD_CHECKSUM` nem ellenőriz `ProtectionStatus`-t.
- **M32R `MEASFreezeData` (`0x00083088`):** **169 hívási hely 45 függvényben**, 28-elemű VA szűrőtábla (`0x000E2158`), NVM Block 38 (`0x00805124`) maszkkal engedélyezhető `SIO1` (~4 Mbps MTS) csatorna.

---

## 7. Kereszt-ellenőrzéssel javított tévhitek és pontatlanságok

| Korábbi állítás (régi doksi / 1. kör) | Bizonyított valóság (`[VERIFIED]`) | Bizonyíték forrása |
|---|---|---|
| „Block B (`Rec 14–16`) sávtartó / AHB paraméter” | **`Rec 14–16` + `Rec 17–25` a teljes Driver Alert System (DAS)** (`0x3C0B0 → HS 0x298 b5`) | [`cal_100pct_field_map.md`](re/cal_100pct_field_map.md), [`m32r_das_fcw_deep.md`](re/m32r_das_fcw_deep.md) |
| „`35_ipma_ahb_aeb_cal.md`: AEB/FCW TTC `2,6–3,4 s`” | Az LDW/LKA **sávszélesség-tengelye méterben** (`Rec 5 +0x4DC..528`); FCW/AEB nincs a modulban | [`m32r_das_fcw_deep.md`](re/m32r_das_fcw_deep.md), [`m32r_lka_lca_ldw_vdy.md`](re/m32r_lka_lca_ldw_vdy.md) |
| „Nincs kormányszög bemenet a DSP `0x2008`-ban” | A **`HS 0x010` kormányszög igenis átmegy** `0x2008 + 0x28`-on | [`m32r_lka_lca_ldw_vdy.md`](re/m32r_lka_lca_ldw_vdy.md) |
| „DSP `SR*` `Q14` PCA + QDA” | **Whitened PCA (`>> 22` / `>> 23`) + 2-edfokú Schürmann-polinom (`PcClassifier`)** | [`dsp_sr_classifier_math.md`](re/dsp_sr_classifier_math.md) |
| „TSR kijelzési küszöb `0,7`” | Osztályonkénti **`Rec 13` 34×`0,6`** küszöb (`0x9AE88 → 0xA1354/0x965E4`) | [`m32r_tsr_ic_hpi.md`](re/m32r_tsr_ic_hpi.md) |
| „`Rec 13 +0x098/+0x09E` = `5000 m` távolság” | **`5000 ms` (`5,0 s`)** új-tábla életciklus-timer (60 ms ciklusidővel léptetve) — javítva `cal_schema.json`-ban is! | [`m32r_tsr_ic_hpi.md`](re/m32r_tsr_ic_hpi.md) |
| „WS6: FDL kimenet `ctx+0xD8C20`, Blockage sebességkapu nincs” | FDL kimenet **`ctx+0xE8C38..0xE8C54`**, Blockage kapu **`v_ego > 15,0 m/s` (`54 km/h`)** | [`dsp_lane_fdl_autocal_blockage.md`](re/dsp_lane_fdl_autocal_blockage.md) |
| „DSP hibaüzenet ID `0x0208`” | `0x0208` **520 bájtos pufferméret**, nem üzenet-ID (`TSK_ERR` → `HostACTL`) | [`dsp_video_edma_canny_actl.md`](re/dsp_video_edma_canny_actl.md) |
| „`0xE89ED` TSR tábla, `0xE2158` HPI tábla” | `0xE89ED` = `DE00`/`DE02` kalibrációs variánstábla; `0xE2158` = 28-elemű `MEASFreezeData` VA szűrő | [`cal_100pct_field_map.md`](re/cal_100pct_field_map.md), [`m32r_xcp_meas_debug.md`](re/m32r_xcp_meas_debug.md) |
| „DSP `F1FT-14F397-BE` az M32R belső flash-ben lakik” | Az SBL (`0x8204D4`) a `0x200000` DSP blokkot **külső SPI flash-be** írja SIO-n keresztül | [`m32r_rtos_hw_sbl_stage1.md`](re/m32r_rtos_hw_sbl_stage1.md) |

---

## 8. Eszközlánc & gyorsparancsok (a repó gyökeréből)

```powershell
# 1. M32R és DSP szimbólumtáblák determinisztikus újragenerálása
python -B .\tools\re\build_m32r_symbols.py
python -B .\tools\re\build_dsp_symbols.py

# 2. Kalibrációs séma 100%-os bináris validálása (30/30 rekord, 0 hiba)
python -B .\tools\re\parse_cal_schema.py

# 3. ASAP2 (.a2l) + Ghidra M32R/DSP exportok újragenerálása és 115/115 önteszt
python -B .\tools\re\export_ghidra_a2l.py --self-test
python -B .\tools\re\export_ghidra_a2l.py --out-dir .\docs\re\exports

# 4. Rust m32r_emu fordítás + 47/47 teszt + szimbolikus profilozás & annotált disassembly
cargo test --manifest-path .\emulator\m32r_emu\Cargo.toml
cargo build --release --manifest-path .\emulator\m32r_emu\Cargo.toml
.\emulator\m32r_emu\target\release\m32r_emu.exe verify-matrix --cal .\firmware\stock\F1FT-14F398-AG.VBF --symbols auto --profile --profile-top 15
.\emulator\m32r_emu\target\release\m32r_emu.exe disasm --func 0x000250D0 --symbols auto
```

---

## 9. Nyitott pontok & következő lehetőségek (5. lépés + új mod-alapok)

1. **Elsődleges M32R Bootloader (`0x00000..0x0FFFF`, 64 KB — 5. lépés):** nem része egyik VBF-nek sem; élő modulon kiolvasható a már kész `FRAMEGRABBER.VBF`-fel (DFI `0x01`) **vagy** akár a gyári firmware-ben élő **XCP-on-CAN (`0x63E`/`0x63F`)** csatorna vizsgálatával.
2. **Új, azonnal építhető mod-lehetőségek ebből a visszafejtésből:**
   - **Finomhangolt TSR (`Rec 13`):** 34 osztály-konfidencia küszöb (`0,6`), `37×2` távolság-táblák, `5000 ms` új-tábla timer közvetlen kalibrációja az új `.a2l` / `cal_schema.json` alapján.
   - **DAS (`Rec 14..25`) finomhangolás** vagy a gyári `v2E0` stack-bug javítása M32R EXE patch-csel.
   - **Éjszakai hővédelmi / `MT9V024` finomhangolás (`Rec 26`)** + élő 10 ms-os **XCP DAQ telemetria** (`HighRateEvent10ms`) bármely M32R RAM-változóról (AHB lux, LKA `LaRefAng`, VDY, TSR, DAS)!
   - **DSP `SR*` / `LaneDetection` finomhangolás:** 25 `.cpp` TU + 1 302 igazolt DSP szimbólum és teljes `LaneContext` / `PcClassifier` térkép alapján.
3. **Apró statikus maradványok (alacsony prioritás):** a 30 KB-os M32R TSR belső tracker (`0x96310`) belseje (a be/kimeneti szerződései már igazoltak), illetve a DAS boot-`.data` alapértékek `0x804680`/`0x8046DC`/`0x8046E0`.
