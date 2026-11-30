# 00 — IPMA Flash Útmutató (7 db 100%-osan verifikált VBF)

**Modul:** IPMA (első kamera, Continental `CSF2F0`, ECU `0x706`, HS-CAN)  
**Utolsó frissítés:** 2026-11-30  
**Verifikációs eszközök:** `tools/m32r_emu` (`verify-matrix`, `verify-exe`, `reseal-exe`, `patch-cal`, `sim-uds-upload`), `tools/build_tier0_298_patch.py`, `tools/build_framegrabber_patch.py`, `tools/build_lca_cal.py`, `tools/ipma_frame_grabber.py`

> [!CAUTION]
> **BIZTONSÁGI ÉS JOGI FIGYELMEZTETÉS:**
> Az ADAS kalibráció vagy futtatható firmware módosítása megváltoztatja a sávtartó (LKA/LCA) és a távolsági fényszóró (AHB) beavatkozási tartományát.
> 1. **Flashelés előtt KÖTELEZŐ** UDS-sel kiolvasni és elmenteni a gyári `F1FT-14F398-AG` kalibrációt és `F1FT-14F397-AG` EXE-t (visszaállításhoz).
> 2. Csak zárt, biztonságos tesztkörnyezetben, élő HS-CAN naplózással és azonnali kézi felülbírálással tesztelj!
> 3. Közúti használatnak típusjóváhagyási és jogi vonzatai vannak.

---

## 1. A 7 db verifikált VBF (kizárólag ezek maradnak a `patches/` mappában)

### 1.1 Kalibrációs VBF-ek (`F1FT-14F398-AG`, partíció `0x00902000` — **egyszerre CSAK EGYET flashelj!**)

Mind a 4 kalibrációs VBF **4/4 rétegen lezárt** és **`39 / 39 PASS`** eredményt ad a valós M32R `0x000AD1B4` rutinon (`13 LKA × 3 AHB`, `DTC 0x0E08 = 0`):

| Fájl | Érintett rekordok | Módosítás a gyárihoz képest | `BootNfo+0x1C` / `CRC16` / `FileCRC32` | Verifikáció |
|---|---|---|---|---|
| [`F1FT-14F398-AG_AHB_35_25_2s.VBF`](README_AHB_35_25_2s.md) | AHB `Rec 27–29` | AHB `V_ON` 40→**35 km/h**, `V_OFF` 31→**25 km/h**, `P1` sötét-megerősítés 4.0→**2.0 s** (LKA/LCA/AEB gyári) | `0x3D2B7DA3` / `0x0A2D` / `0xE84B8AD8` | ✅ **39/39 PASS** (+18,9% AHB ON idő, 12 log) |
| `F1FT-14F398-AG_LKA35_LCA35_HOLD12_AHB30_25_1p5s.VBF` | LKA/LCA `Rec 2–12, 19` + AHB `Rec 27–29` | LKA arm (`+0x080/+0x334`) → **35 km/h**, LKA hold (`+0x4AC`) 6→**12 s**, LCA arm (`+0x598`) 80→**35 km/h**; AHB `30/25 km/h`, `P1 = 1.5 s` | `0xF289E516` / `0x7A06` / `0x7B58B0F5` | ✅ **39/39 PASS** |
| `F1FT-14F398-AG_LCA_BALANCED_REC5.VBF` | LCA `Rec 5` (Focus Mk3.5 EU aktív rekord) | `T_LA` (`+0x5FC`) 0.5→**0.8 s**, `L_max` (`+0x600`) 60→**95 m**, `K_head0` (`+0x614`) 0.4→**0.675** (minden más gyári) | `0x75BA07ED` / `0x9D0F` / `0x62180895` | ✅ **39/39 PASS** |
| `F1FT-14F398-AG_LKA35_LCA35_HOLD12_AHB30_25_1p5s_LCA_BALANCED_REC5.VBF` | LKA/LCA `Rec 2–12, 19` + `Rec 5` LCA Balanced + AHB `Rec 27–29` | A `LKA35_LCA35_HOLD12_AHB30_25_1p5s` ÉS a `Rec 5` `LCA_BALANCED` (`T_LA=0.8 s`, `L_max=95 m`, `K_head0=0.675`) kombinációja | `0x38D89D63` / `0x227B` / `0x1F36817F` | ✅ **39/39 PASS** |

> **Megjegyzés a sebességküszöbökhöz:** A Focus Mk3.5 EU As-Built (`DE00 = 06 01 01 02 01 12`, `DE02[13] = 0`) aktív rekordjai **`Rec 5`** (LKA/LCA) és **`Rec 27`** (AHB). A PSCM saját belépési kapuja ~**40 km/h** (`LaActAvail_D_Actl`), ezért 40 km/h alatt új sávtartás nem élesedik, viszont a már aktív LCA lassításkor 40 km/h alatt is tart (mérve `23,4 km/h`-ig), amíg az IPMA ki nem lép ([`../docs/LCA_ALSO_SEBESSEGHATAR_2026-11-30.md`](../docs/LCA_ALSO_SEBESSEGHATAR_2026-11-30.md)).

---

### 1.2 Futtatható (EXE) VBF-ek (`F1FT-14F397-AG`, partíció `0x00010000` — **egyszerre CSAK EGYET flashelj!**)

Mind a 3 EXE VBF **4/4 rétegen lezárt** (`verify-exe` 4/4 PASS) és M32R emulátoron teljes mértékben tesztelt:

| Fájl | Patch specifikáció | Funkció | `L0 ~CRC32C` / `L1 BootNfo` / `L2 CRC16` / `L3 FileCRC32` | Verifikáció |
|---|---|---|---|---|
| `F1FT-14F397-AG_298HOOK_TIER0.VBF` | `exe_298_hook_tier0.patch` | Tier 0 `0x2548C → 0x1013C` hook: `HS 0x298 b0[1:0]:b1` (10-bit célpont függőleges szög `q`) + `b2[5:0]` (szaturált `80C8C0` fényerő) a HCM dinamikus tompított-magasság vezérléséhez ([`../docs/HOOK_0x2548C_TRACE.md`](../docs/HOOK_0x2548C_TRACE.md)) | `0x19F6336E` / `0x62F23865` / `0x5DC1` / `0x5FE55C2B` | ✅ **4/4 PASS** · `cargo test` 26/26 PASS |
| `F1FT-14F397-AG_FRAMEGRABBER.VBF` | `exe_raw_frame_grabber.patch` | UDS `0x35/0x36/0x37` Raw Frame Grabber (`0x032E40` + `0x08BFF8`, 156 B/blokk, HPI `0x4F3EC` + DRI): teljes `752×480` 10-bit DSP CCDC képkocka kiolvasása OBD-II-n ([`../docs/RAW_FRAME_GRABBER_PLAN.md`](../docs/RAW_FRAME_GRABBER_PLAN.md)) | `0x2E3B32C4` / `0x4606AF0F` / `0xEA68` / `0xCF50C9D9` | ✅ **4/4 PASS** · teljes `721 920 B` emuláció PASS |
| `F1FT-14F397-AG_TIER0_FRAMEGRABBER.VBF` | `exe_tier0_plus_framegrabber.patch` | Kombinált Tier 0 `0x298` hook + UDS `0x35/0x36/0x37` Raw Frame Grabber (0 flash/RAM átfedés) | `0x710EAFE4` / `0x2848F7AB` / `0xE1E3` / `0x30C885BA` | ✅ **4/4 PASS** · `sim-uds-upload --full-frame` PASS |

---

### 1.3 Gyári visszaállítási alapfájlok (repo gyökér)

| Fájl | Szerep | Gyári ellenőrzőösszegek |
|---|---|---|
| `../F1FT-14F399-AD.VBF` | Secondary Bootloader (SBL) | Flasheléshez szükséges SBL |
| `../F1FT-14F398-AG.VBF` | Gyári kalibráció (`0x00902000`) | `BootNfo+0x1C=0xBFEB7F98` / `CRC16=0xC572` / `FileCRC32=0x0676391F` (**39/39 PASS**) |
| `../F1FT-14F397-AG.VBF` | Gyári M32R EXE (`0x00010000`) | `L0=0x46C3AE4E` / `L1=0x0CBC60C1` / `L2=0x564A` / `L3=0xA07D1048` (**4/4 PASS**) |
| `../F1FT-14F397-BE.VBF` | Gyári TI DM6437 DSP (`0x00200000`) | Ebben a csomagban érintetlen |

---

## 2. Miért fogadja el a modul ezeket a VBF-eket (4-rétegű integritás)

### Kalibráció (`F1FT-14F398-AG`) — 4 réteg
1. **L1 — Per-rekord `JAMCRC-32` (`cal+0x74 + r*12 + 8`):** mind a 30 rekord bájtonkénti `~zlib.crc32` értéke (futásidőben `0x000AD1B4` ellenőrzi).
2. **L2 — `BootNfo +0x1C` metaadat `JAMCRC-32`:** `~zlib.crc32(cal[0x00:0x10] + cal[0x28:0x1DC])` (futásidőben `0x000AD8E4–0x000AD910` ellenőrzi; kihagyása `U2101-00` / `DTC 0x0E08` hibát ad).
3. **L3 — VBF blokk `CRC16-CCITT`** (init `0xFFFF`).
4. **L4 — VBF header `file_checksum` (`CRC32`)**.

### Futtatható EXE (`F1FT-14F397-AG`) — 4 réteg
0. **L0 — Futásidejű `~CRC-32C` tail (`flash 0x000F4E30`):** Castagnoli `~CRC-32C` (`0x82F63B78`) `[0x10000..0x10224) + [0x10228..0xF4E30)` felett (`B0F0FFFF` sentinelek között). Futásidőben `0x840A4–0x840B4` ellenőrzi; hibája esetén az IPMA ~2 mp után elsötétül!
1. **L1 — `BootNfo` IEEE `CRC-32` (`flash 0x00010224`):** `zlib.crc32` a teljes `0xE4E38` B payloadon (e 4 bájt kihagyásával, az L0-t már beleértve).
2. **L2 — VBF blokk `CRC16-CCITT`**.
3. **L3 — VBF header `file_checksum` (`CRC32`)**.

---

## 3. Ellenőrzési parancsok flashelés előtt

Futtasd a repó gyökeréből (`tools/m32r_emu/target/release/m32r_emu.exe` fordítása: `cargo build --release` a `tools/m32r_emu/` mappában):

```powershell
# 1. EXE VBF-ek 4-rétegű ellenőrzése (mind 4/4 PASS kell legyen)
.\tools\m32r_emu\target\release\m32r_emu.exe verify-exe --vbf .\F1FT-14F397-AG.VBF
.\tools\m32r_emu\target\release\m32r_emu.exe verify-exe --vbf .\patches\F1FT-14F397-AG_298HOOK_TIER0.VBF
.\tools\m32r_emu\target\release\m32r_emu.exe verify-exe --vbf .\patches\F1FT-14F397-AG_FRAMEGRABBER.VBF
.\tools\m32r_emu\target\release\m32r_emu.exe verify-exe --vbf .\patches\F1FT-14F397-AG_TIER0_FRAMEGRABBER.VBF

# 2. CAL VBF-ek élő M32R 0x000AD1B4 39-kombinációs ellenőrzése (mind 39/39 PASS kell legyen)
.\tools\m32r_emu\target\release\m32r_emu.exe verify-matrix --cal .\F1FT-14F398-AG.VBF
.\tools\m32r_emu\target\release\m32r_emu.exe verify-matrix --cal .\patches\F1FT-14F398-AG_AHB_35_25_2s.VBF
.\tools\m32r_emu\target\release\m32r_emu.exe verify-matrix --cal .\patches\F1FT-14F398-AG_LKA35_LCA35_HOLD12_AHB30_25_1p5s.VBF
.\tools\m32r_emu\target\release\m32r_emu.exe verify-matrix --cal .\patches\F1FT-14F398-AG_LCA_BALANCED_REC5.VBF
.\tools\m32r_emu\target\release\m32r_emu.exe verify-matrix --cal .\patches\F1FT-14F398-AG_LKA35_LCA35_HOLD12_AHB30_25_1p5s_LCA_BALANCED_REC5.VBF

# 3. Teljes 752x480 képkocka UDS 0x35/0x36/0x37 emuláció + Python kliens önteszt
.\tools\m32r_emu\target\release\m32r_emu.exe sim-uds-upload --vbf .\patches\F1FT-14F397-AG_TIER0_FRAMEGRABBER.VBF --full-frame
python -B .\tools\ipma_frame_grabber.py --self-test
```

---

## 4. Flashelés utáni ellenőrzés az autón

1. **UDS hibakód-ellenőrzés (`0x706`):** győződj meg róla, hogy nincs `U2101-00` (kalibrációs CRC) vagy modul-újraindulás (~2 s timeout).
2. **Kalibráció azonosítás:** UDS DID `FD22` (AG / CAL / BE CRC-ujjlenyomat) kiolvasásával igazolható, melyik kép fut a modulon.
3. **HS-CAN élő ellenőrzés:**
   - **AHB (`Rec 27`):** `HS 0x298 b4[4:3]` + `HS 0x130` sebesség → `V_ON` / `V_OFF` küszöbök és `2.0 s` / `1.5 s` visszakapcsolás.
   - **LKA / LCA (`Rec 5`):** `HS 0x0A5` (`LkaActvStats_D_Req`, `LaRefAng`) + `HS 0x140 b7[3:2]` (`LaActAvail_D_Actl`).
   - **Tier 0 `0x298` hook:** `HS 0x298 b0[1:0]:b1` (10-bit szög `q`) és `b2[5:0]` (szaturált fényerő) aktív célpontnál és sötétben/nappal.
   - **Raw Frame Grabber:** `python -B tools/ipma_frame_grabber.py` (OBD-II / ISO-TP `0x706`/`0x70E`).

---

## 5. Eltávolított, elavult vagy hibás fájlok (NE használd régi mentésből sem!)

Az alábbi korábbi kísérleti fájlok biztonsági és működési hibák miatt **eltávolításra kerültek** a `patches/` és `tools/` mappából (a git történet megőrzi őket, de flashelésük tilos):

- ❌ **`F1FT-14F397-AG_LKAgain20.VBF`:** hiányzó L0 (`~CRC-32C`) és L1 (`BootNfo`) EXE lezárás (`verify-exe` 2/4 FAIL) → **~2 mp után elsötétíti az IPMA-t!**
- ❌ **`F1FT-14F398-AG_LKA20.VBF`, `LKA30.VBF`, `LKA40.VBF`, `LKA50.VBF`:** hibásan a `rec+0x600` (`L_max`, max. előrenézési távolság méterben!) mezőt írták át a sebességküszöbök helyett.
- ❌ **`F1FT-14F398-AG_LCA_CAND3_REC5.VBF`**, **`F1FT-14F398-AG_LKA35_LCA35_HOLD12_AHB30_25_1p5s_LCA_CAND3_REC5.VBF`** és **`tools/build_lca_cand3_cal.py`:** a soha nem olvasott, halott `K_head1` (`rec+0x618`) mezőt módosították az élő `K_head0` (`rec+0x614`) helyett; helyettük a **`LCA_BALANCED_REC5`** VBF-ek és a **`tools/build_lca_cal.py`** használandók.
