# Focus Mk3.5 IPMA (`CSF2F0`) — Verifikált architektúra, integritás és alrendszer-térkép

**Utolsó frissítés:** 2026-11-30  
**Platform:** Continental A.D.C. GmbH `CSF2F0` (Ford Focus Mk3.5 IPMA, ECU `0x706`, SW release `4.93.06` / DSP `4.90.03`)  
**Forrásbinárisok:** `F1FT-14F397-AG.VBF` (M32R host), `F1FT-14F397-BE.VBF` (TI DM6437 DSP), `F1FT-14F398-AG.VBF` (kalibráció), `F1FT-14F399-AD.VBF` (SBL), plusz referencia-repó (`_referencia_repok/IPMA_Firmware_Mod-master`).

> **Fontos:** Ez a dokumentum **bájtpontosan igazolt** disassembly- és számítási eredményeket rögzít, és felülírja a korábbi dokumentumok (`README.md`, `00_FLASH_GUIDE.md`, `35_ipma_ahb_aeb_cal.md`, `AHB_FINOMITAS_ELEMZES.md`) alábbi, időközben megcáfolt feltételezéseit:
> 1. ❌ *„`F1FT-14F397-BE` titkosított újabb verzió / Mobileye EyeQ”* → ✅ **HAMIS.** A `BE` nem titkosított, hanem **zlib-tömörített TI TMS320DM6437 (DaVinci C64x+, little-endian) DSP-alkalmazás** (`F1FT-14F397-AG` és `BE` együtt fut a modul két processzorán).
> 2. ❌ *„A `F1FT-14F398-AG` kalibráción nincs payload CRC”* → ✅ **HAMIS ÉS FLASH-VESZÉLYES.** Az M32R `0xAD1B4` futásidőben **két belső `JAMCRC` réteget** is ellenőriz (mind a 30 rekord `+8` CRC-jét ÉS a `BootNfo +0x1C` metaadat-CRC-t). Ezek javítása nélkül a modul `U2101-00` / `0x0E08` hibával elutasítja a kalibrációt!
> 3. ❌ *„A Block B (`Rec 14–16`, `0x03F8`, `30.5/40.0/4×6000`) az AHB kalibráció”* → ✅ **HAMIS.** A Block B a `0x3A018 → 0x3C0B0 → 0x82C6A4` úton a `HS 0x298 b5` sávtartó/lane biteket vezérli. **Az igazi AHB kalibráció a `Rec 27–29` (`0x00C8` = 200 B: `0x9081B4`, `0x90827C`, `0x908344`)!**
> 4. ❌ *„Az M32R EXE módosításhoz elég a VBF CRC”* → ✅ **HAMIS.** Az M32R `F1FT-14F397-AG` **4 integritási réteget** ellenőriz (köztük egy rejtett futásidejű `~CRC-32C` tail szót `0xF4E30`-on).

---

## 1. Kétprocesszoros hardver- és szerepmegosztás

| Komponens | Hardver | Firmware | Feladatok |
|---|---|---|---|
| **Host MCU** | Renesas **M32R (`M32192`)**, big-endian | `F1FT-14F397-AG` (`0x10000..0xF4E37`) | CAN kommunikáció, UDS/DID, **Imager Control (`IC`)**, **Járműdinamika (`VDY`)**, **teljes AHB képfeldolgozás és állapotgép** (DRI pixel-beolvasás → fénypont-detektor → tracker → távolság → `0x298`), LKA/LCA/TSR kimeneti szűrés, DSP boot + HPI kommunikáció |
| **Vision DSP** | **TI TMS320DM6437Q** (DaVinci C64x+, little-endian, 128 KB L2 + 32 MB DDR2) | `F1FT-14F397-BE` (zlib-tömörítve az M32R `0x200000` flash-ben, kitömörítve 2 245 760 B `hex6x` boot-tábla, entry `0x80000000`) | VPFE/CCDC képrögzítés + EDMA ROI (`TSK_ROI_HIGH/MID/LOW`), **Sávkövetés** (`LaneDetectionAlgo*`, `Canny`, `clothoidtracker`, `LDObstacleTracker`, `ApplyTrackedPitch`, `AutoCalibrate`, `Blockage`, `FDLAlgo`), **Táblafelismerés** (`SR*`: `SRCS` / `SRFS` / `SRN` / `SRCL` PCA+QDA) |
| **CMOS szenzor** | **Aptina `MT9V024`** (vagy azonos magú `MT9V034`, automotive `−40..+105 °C` iBGA) | M32R shadow-init `0x81100–0x81590`, I²C `0x98/0x99` (`0x4DFB8`) | `752×480` aktív + `113` blank sor, `6 µm` pixel, `7,0 mm` fókusz (~`35,7°` HFOV), `16 MHz` → ~`30,13 ms` (~33,2 fps), 12→10 bit companding, Context A 2-knee HDR, párhuzamos videobusz egyszerre eteti a **DM6437 VPFE/CCDC**-t ÉS az **M32192 DRI**-t |

---

## 2. Integritási és CRC-rétegek (100%-ban reprodukálva)

### 2.1 Kalibráció (`F1FT-14F398-AG.VBF`, `0x00902000`, `0x640D` B)
A blokk `0x74..0x1DB`-n **30 db 12 bájtos rekord-leírót** tárol (`[u32 offset, u32 0x000C0100, u32 ~CRC32]`). Javítási sorrend:
1. **Per-rekord `JAMCRC` (mind a 30 rekord `+8` mezője):** `~zlib.crc32(record_bytes) & 0xFFFFFFFF` (polinom `0xEDB88320`, init `0xFFFFFFFF`, nincs final XOR). Az utolsó rekord (`Rec 29`) vége kizáró `0x640C` (a záró `0xFF` bájt kívül esik). Futásidőben `0xAD1B4 → 0xA8C2C/0xA8B30` ellenőrzi.
2. **`BootNfo +0x1C` metaadat `JAMCRC` (`0xBFEB7F98` stock):** `~zlib.crc32(cal[0x00:0x10] + cal[0x28:0x1DC]) & 0xFFFFFFFF` (egyenértékű: reflected IEEE CRC-32, init `0x3F81FACB`, no final XOR a `cal[0x20:0x1DC]` felett). Futásidőben `0xAD8E4–0xAD910` ellenőrzi; kihagyása **`U2101-00`** hibát okoz! *(A `+0x18` mező fix algoritmus-tag: `0x340BC6D9 = ~crc32("123456789")`.)*
3. **VBF blokk CRC-16/CCITT-FALSE** (`0xC572` stock).
4. **VBF header `file_checksum` (`zlib.crc32`)** (`0x0676391F` stock).

> ✅ **Tisztított patch-készlet (2026-11-30):** A hibás `rec+0x600` (`L_max`) mezőt író régi `LKA20..50.VBF` és a halott `K_head1` mezőt író `LCA_CAND3` fájlok **eltávolításra kerültek** a repóból. A `patches/` mappában kizárólag a **7 db 100%-osan verifikált VBF** (4 db `39/39 PASS` CAL + 3 db `4/4 PASS` EXE) maradt — lásd [`../patches/00_FLASH_GUIDE.md`](../patches/00_FLASH_GUIDE.md). Referencia-implementáció: `_referencia_repok/IPMA_Firmware_Mod-master/F1FT_speed_gates.md`.

### 2.2 M32R Host EXE (`F1FT-14F397-AG.VBF`, `0x10000..0xF4E37`)
Négy réteg, kötelezően ebben a sorrendben újraszámolva (bájtpontosan igazolt stock értékekkel):
0. **Belső `~CRC-32C` tail (`0x46C3AE4E`):** flash `0xF4E30` (VBF file `0xE52E1`), `B0F0FFFF 46C3AE4E B0F0FFFF` sentinelek között. Reflected Castagnoli CRC-32C (`0x82F63B78`), init `0xFFFFFFFF`, bitwise-NOT a `[0x10000..0x10224) + [0x10228..0xF4E30)` sávon. Futásidőben `0x840A4–0x840B4` ellenőrzi — kihagyása esetén a modul ~2 mp után elsötétül!
1. **`BootNfo` CRC-32 (`0x0CBC60C1`):** flash `0x10224` (file `0x6D5`), `zlib.crc32` a teljes `0xE4E38` B-os payloadra e 4 bájt kihagyásával (a 0. réteget már tartalmazza!).
2. **VBF blokk CRC-16/CCITT-FALSE (`0x564A`):** file `0xE52E9`.
3. **VBF header `file_checksum` (`0xA07D1048`):** file `0x49D`, `zlib.crc32(file[0x4A9:EOF])`.

> 🗑️ A hibás, lezáratlan régi `F1FT-14F397-AG_LKAgain20.VBF` (`verify-exe` 2/4 FAIL) **eltávolításra került** a repóból.

> ✅ **Implementálva (2026-11-30):** A 4-rétegű EXE re-seal működik a `tools/m32r_emu/src/exe_patch.rs`-ban (`crc32c` + `reseal_exe_block` + `reseal_exe_vbf`), a fenti stock értékek self-tesztelve: `0x46C3AE4E` / `0x0CBC60C1` / `0x564A` / `0xA07D1048` — `cargo test` **26/26 PASS**. CLI: `m32r_emu verify-exe --vbf PATH [--exe PATH]` és `m32r_emu reseal-exe --vbf ORIG.vbf [--exe EXE.bin] [--patch PATCHFILE] --out OUT.vbf`. A végleges 3 db `4/4 PASS` EXE VBF (`298HOOK_TIER0`, `FRAMEGRABBER`, `TIER0_FRAMEGRABBER`) részletei: [`../patches/00_FLASH_GUIDE.md`](../patches/00_FLASH_GUIDE.md) és [`HOOK_0x2548C_TRACE.md`](HOOK_0x2548C_TRACE.md).

### 2.3 TI DM6437 DSP (`F1FT-14F397-BE.VBF`, `0x200000`)
- 32 B little-endian wrapper: `magic = 0xADC0C119`, `comp_len = 0x176F5C`, `uncomp_len = 0x224480`, `crc_comp = 0xA6A09E1D`, `crc_uncomp = 0x27261A63` + szabványos zlib stream (`+0x20`) + záró `BootNfo` (`file 0x17744A`, `CRC32 = 0xE5905286`).
- Kitömörítve 21 szekciós TI `hex6x` boot-tábla (`Sec 9` `.text` 986 KB @ `0x81110220`, `Sec 10` `.cinit` 92 KB @ `0x81201040`, `Sec 15` PCA DB + const 1,11 MB @ `0x81000000`). A belső `Sec 2` `BootNfo` csak `AdstAdedCrcS` helyőrzőt tartalmaz; a futásidejű `Checksum of CODE SEG` (`0x811E9600 → 0x811E77D0`) IEEE CRC-32-t számol `0x81000000..+0x400000`-on és logolja.

---

## 3. Host ↔ DSP kommunikáció & fő M32R RAM / CAN interfészek

- **HPI ablak:** M32R `0x00100000`, két **4 × `0x80` B** gyűrűbuffer (DSP L2 pointerek `0x1080000C`/`0x10800010`), felette DSP/BIOS `MSGQ` (`HostACTL`/`DspACTL`), **CRC-32C (`0x82F63B78`)** védelemmel.
- **`0x2008` (Host → DSP, `0x300` B):** CAN keréksebességek (`L/R`), yaw rate, `CAN head light` (`0/1`), VDY sebesség/yaw/mozgásállapot, IC expozíció/fényerő, `NAVI country / GPS lat-lon`. *(Nincs kormányszög, váltófokozat vagy ablaktörlő bemenet.)*
- **`0x3012` / `0x3010` (DSP pull ← Host):** 44 elemű provider tábla (`0xD4574`), index `0x2B` = `0xAD110` NVM kalibráció + `CALI` paraméterek (`pos X/Y/Z`, `pitch/roll/yaw`, `focal len`, `pixel size`).
- **`0x2010` (DSP → Host, `0x49C` B, `0xB0E74`):** 9 érvényesség-bites blokk + `AA55AA55` + `CRC-32C`:
  - `+0x000 → 0x82D040` (`0x8C` B): Lane Detection / LKA kimenet.
  - `+0x090 → 0x82D3A8` (`0x36C` = 876 B): **TSR eredménytábla** (`count` + max 8×`0x6C` B rekord: `E+0x00` fő ID, `E+0x20` érték `%1000`, `E+0x2C` float score vs `0.7`, `E+0x30` kiegészítő tábla kód, `E+0x3C` qualifier).
  - `+0x400 → 0x82D0D0` (16 B) & `+0x414 → 0x82D0E4` (8 B): kamera-alignment szögek (`0x12600`) & állapot (`41BB`).

### `HS 0x298` (AHB & Lane státusz, `0x250D0`)
| Byte | Jel / forrás | Megjegyzés |
|---|---|---|
| `b0–b2` | Mindig `00 00 00` | **Teljesen szabad!** A HCM (`0x15A36`) eleve olvas egy 10 bites mezőt `b0[1:0]:b1`-ből. |
| `b3` | `[2:1]` signal 72 (`0x82CAB8`) | + update bitek |
| `b4` | `[4:3]` **AHB kérés** (`0x82C88C`) | `0/1` ha valid & mode==1, egyébként `3`; forrása **Rec 27–29 (`0x00C8`)** → `0x80BCC0` → `0x6C754` |
| `b5` | Lane-assist jelek `78–81` (`0x82C6A4`) | Forrása **Block B (`Rec 14–16`, `0x03F8`)** → `0x3A018 → 0x3C0B0` |
| `b6` | `[3:2]` host állapot (`0x82C8B8`), `[1:0]` qualifier (`0x82C8B4`) | `02`/`06` = aktív fényforrás; `09` = no-target (`state=3, qual=1`) |
| `b7` | **Célpont távolsága 2,5 m-es lépésekben** (`0x25390`: `round(range_m / 2.5)`) | Nincs célpont: `600 / 2.5 = 240 = 0xF0` (`09 F0`); `08 → 03` = `20 m → 7,5 m` |

### `HS 0x1B5` (TSR kijelzés, `0x24698`)
- `b6`: fő sebességhatár (`1 km/h`, `0xFB` feloldás, `0xFF` üres), `b5[6:5]`: életciklus, `b7`: másodlagos sebesség (`0xFC` üres), `b5[2:0]`: előzni tilos (`0/1/2/3`), `b4[3:2]`: előzni tilos életciklus.

---

## 4. Fő alrendszerek összefoglalása

- **AHB (`Rec 27–29`, `0x00C8` + M32R DRI):**
  - **Aktív rekord kiválasztása (`0xB36C0 → 0xB5AD8 → 0xAD7FC`):** `DE00[0:6] + DE02[13]` kulcs alapján. A Focus Mk3.5 EU As-Built (`WF06XXGCC6GY08411.xml`, kulcs `06 01 01 02 01 12 00`) a **15. sort (`arg0[0xB] = 0`) → `Rec 27`-et (`0x9081B4`)** választja! Ugyanebben a kulcscsaládban: `DE02[13] = 0/4 → Rec 27` (`40/31 km/h`, `4 s`), `1 → Rec 28` (`50/42 km/h`, `4 s`), `2/3 → Rec 29` (`40/31 km/h`, **`2 s`**!).
  - **Teljes `Rec 27–29` (`0xC8` B) kulcsmezők (BE):**
    - `+0x00 / +0x04`: `V_ON / V_OFF` m/s (`11.11/8.61` = 40/31 km/h Rec 27&29; `13.89/11.67` = 50/42 km/h Rec 28).
    - `+0x08 / +0x0C`: kanyar-rádiusz (`abs(v/yaw_rate)`) tiltási/visszaengedési küszöb (`0 m` / `100 m`).
    - `+0x10 / +0x14`: **`10000` / `4000` = kamera-fényerő (`80C8C0`) hiszterézis-küszöbök** (NEM időzítők! `F <= 4000` sötét/engedélyezve, `F >= 10000` világos/tiltva).
    - `+0x2C / +0x30 / +0x34 / +0x38`: `600 m` (no-target), `450 m` (Class 2 szembejövő), `150 m` (Class 1 előttünk haladó), `300 m` (Class 3 fallback).
    - `+0x74..+0x8F` (**`P1` alapértelmezett érzékenységi profil**), `+0x90..+0xAB` (`P2` gyors), `+0xAC..+0xC7` (`P0` lassú): a mért **3,98 s** visszakapcsolási késleltetést pontosan a **`P1` (`+0x74/+0x78/+0x80/+0x88` = `4.0 s` Rec 27-ben, `2.0 s` Rec 29-ben)** állítja be! (`+0x84` = `10/5/3 s` alternatív hold.) **Teljes mértékben kalibrációból állítható!**
  - **DRI képfeldolgozás & `0x8050A0` tracker (200 × `0xA0` B node @ `0x811260`):**
    - M32192 DRI (`0x802010/20/28`, `0x8E4D4`) 21 soros gyűrűbufferbe (`stride 0x2E4`) olvassa a pixeleket → `0x72B60 → 0x73828` / `0x72BB8 → 0x742D4` → `0x7638C → 0x75428`.
    - Node `+0x52 / +0x54` (`s16`): ROI-relatív `(X jobbra+, Y lefelé+)` pixel (teljes képhez `+ u16[*80C930+0x54]` / `+0x5A`).
    - Osztályok (`0x6D754`, `0x6DB34–0x6DB9C` legnagyobb pozitív Y-t választja): **Class 1 (`80CC58`, `b6 = 0x02`, ≤150 m) = előttünk haladó / hátsó lámpa**, **Class 2 (`80CC34`, `b6 = 0x06`, ≤450 m) = szembejövő / fényszóró**, **Class 3 (`80CC7C`, ≤300 m) = fallback**.
    - 3D projekció (`0x20F14`, `H = 0.5 m`, modell `0x80E268`): kiszámolja a `(qx, qy, qz)` jármű-sugárvektort → pontos függőleges magassági szög = `atan2(qz, hypot(qx, qy))` (felfelé+).
    - `0x298 b0[1:0]:b1` (10-bit) hook helye: `0x2548C` (vagy `0x24654` wrapper): `BE16[0x807C44] = (BE16[0x807C44] & 0xFC00) | (q & 0x03FF)`. Szabad flash jelölt: **`196 B` all-`0xFF` @ `0x1013C–0x101FF`** (`0xF4E30` előtt 0 B szabad hely).
- **`MT9V024` / `IC` (M32R `0x81EB3C`):** Szenzor AEC/AGC kikapcsolva (`R0xAF=0`). Host 2-fázisú, 3-állapotú hurok: State 0 (nappal: `R0x0A=0x0162`, ≤394/399 sor), State 1 (szürkület: `R0x0A=0x0194`, 590/295 sor), State 2 (sötét: 590 sor = 29,98 ms + V1/V2 telítési feszültség). **Az analóg erősítés (`R0x35 = 0x0012`) gyárilag végig `1,125×`-re fixált** (a szenzor `4,0×`-ig bírja).
- **Lane Detection (DSP `0x8114DED0`):** 25 lépéses pipeline (`Canny` → `TrackLB` → `TrackObstacles` → `LaneTracker` → `YawRateEstimation` → `AutoCalibrate` → `Blockage` → `ApplyTrackedPitch` → `FDLAlgo` [kapuzott clothoid sávfinomító, `context+0x894`] → `UpdateLane`). Monitorozott élő `LR pitch angle` (±20°) és `LR block det` (`0–3`) létezik a DSP-ben.
- **Sign Recognition (DSP `SR*`, `Sec 15`):** 7 db `17×17` pixeles (`289` px) `Q14` PCA + kvadratikus QDA osztályozó bank (`8`, `2×17`, `6`, `2×14`, `5` osztály). A 245 országos tábla (`0x81101710`) `+0x14` mezőjét a betöltő (`0x811B3C44`) nem használja (a mindenütt `0` értékű `+0x10`-et olvassa), így `HUN`, `DEU` és `AUT` azonos PCA-bankokat futtat.
- **LKA / LCA (`F1FT-14F398-AG`, 11 db `0x624` rekord):** Mindkét LKA arm példány (`+0x080`, `+0x334`) és az LCA arm (`+0x598`) + `5 km/h` sáv + LKA intervenciós tartási idő (`+0x4AC`, gyári `3,7 s` / `6 s` → akár `12 s`, max `65,5 s`) közvetlenül kalibrálható; SecurityAccess secret: `0x00009875CA`. Hasznos UDS DID-ek: `FD05` (statikus kamera-geometria), `FD06`/`FD07` (LDW/AHBC online cal), `41BB` (alignment), `FD22` (AG/cal/BE CRC-ujjlenyomat).
