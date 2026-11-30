# IPMA Flash Útmutató (17 db 100%-osan verifikált VBF: 7 CAL + 6 M32R EXE + 4 DM6437 DSP)

**Modul:** IPMA (első kamera, Continental `CSF2F0`, ECU `0x706`, HS-CAN)  
**Utolsó frissítés:** 2026-11-30  
**Verifikációs és építő eszközök:** [`emulator/m32r_emu`](../../emulator/m32r_emu/README.md) (`verify-matrix`, `verify-exe`, `reseal-exe`, `patch-cal`, `sim-uds-upload`), `tools/m32r/build_tier0_298_patch.py`, `tools/m32r/build_framegrabber_patch.py`, `tools/m32r/build_night_vision_patch.py`, `tools/m32r/build_lca_cal.py`, `tools/m32r/build_ahb_signfix_cal.py`, `tools/client/ipma_frame_grabber.py` (v2 `--auto-fifo`, `--read-t30-smoke`), `tools/dsp/build_dsp_vbf.py`

> [!CAUTION]
> **BIZTONSÁGI ÉS JOGI FIGYELMEZTETÉS:**
> Az ADAS kalibráció, az M32R host EXE vagy a DM6437 DSP firmware módosítása megváltoztatja a sávtartó (LKA/LCA), a távolsági fényszóró (AHB) és a képfeldolgozó (LD/TSR) viselkedését.
> 1. **Flashelés előtt KÖTELEZŐ** UDS-sel kiolvasni és elmenteni a gyári `F1FT-14F398-AG` kalibrációt, `F1FT-14F397-AG` M32R EXE-t és `F1FT-14F397-BE` DSP képet (visszaállításhoz).
> 2. Csak zárt, biztonságos tesztkörnyezetben, élő HS-CAN naplózással és azonnali kézi felülbírálással tesztelj!
> 3. Közúti használatnak típusjóváhagyási és jogi vonzatai vannak.

---

## 1. A 17 db verifikált VBF (7 M32R CAL + 6 M32R EXE + 4 DM6437 DSP)

### 1.1 M32R Kalibrációs VBF-ek (`firmware/patched/cal/F1FT-14F398-AG_*.VBF`, partíció `0x00902000` — **egyszerre CSAK EGYET flashelj!**)

Mind a **7** kalibrációs VBF **4/4 rétegen lezárt** és **`39 / 39 PASS`** eredményt ad a valós M32R `0x000AD1B4` rutinon (`13 LKA × 3 AHB`, `DTC 0x0E08 = 0`, **0 EXE kockázat**):

| Fájl (`cal/`) | Érintett rekordok | Módosítás a gyárihoz képest | `BootNfo+0x1C` / `CRC16` / `FileCRC32` | Verifikáció |
|---|---|---|---|---|
| [`F1FT-14F398-AG_AHB_35_25_2s.VBF`](../../docs/archive/README_AHB_35_25_2s.md) | AHB `Rec 27–29` | AHB `V_ON` 40→**35 km/h**, `V_OFF` 31→**25 km/h**, `P1` sötét-megerősítés 4.0→**2.0 s** (LKA/LCA/AEB gyári) | `0x3D2B7DA3` / `0x0A2D` / `0xE84B8AD8` | ✅ **39/39 PASS** (+18,9% AHB ON idő, 12 log) |
| `F1FT-14F398-AG_AHB_35_25_2s_SIGNFIX.VBF` | AHB `Rec 27–29` | `AHB_35_25_2s` + **Opció A2 KRESZ-tábla szűrő** (`+0x5C=-100`, `+0x5F=0`, `+0x60=35.0`, `+0x6C=4.5`, `+0x4E=10`, `+0x44=-0.5`, `+0x4D=32`, `+0x50=140`; [`ahb_road_sign_false_dip.md`](../../docs/m32r/ahb_road_sign_false_dip.md)) | `0xE414DC5E` / `0x3351` / `0x8B98760A` | ✅ **39/39 PASS** · `load-ahb-cal` / `sim-ahb` PASS |
| `F1FT-14F398-AG_LKA35_LCA35_HOLD12_AHB30_25_1p5s.VBF` | LKA/LCA `Rec 2–12, 19` + AHB `Rec 27–29` | LKA arm (`+0x080/+0x334`) → **35 km/h**, LKA hold (`+0x4AC`) 6→**12 s**, LCA arm (`+0x598`) 80→**35 km/h**; AHB `30/25 km/h`, `P1 = 1.5 s` | `0xF289E516` / `0x7A06` / `0x7B58B0F5` | ✅ **39/39 PASS** |
| `F1FT-14F398-AG_LCA_BALANCED_REC5.VBF` | LCA `Rec 5` (Focus Mk3.5 EU aktív rekord) | `T_LA` (`+0x5FC`) 0.5→**0.8 s**, `L_max` (`+0x600`) 60→**95 m**, `K_head0` (`+0x614`) 0.4→**0.675** (minden más gyári) | `0x75BA07ED` / `0x9D0F` / `0x62180895` | ✅ **39/39 PASS** |
| `F1FT-14F398-AG_LKA35_LCA35_HOLD12_AHB30_25_1p5s_LCA_BALANCED_REC5.VBF` | LKA/LCA `Rec 2–12, 19` + `Rec 5` LCA Balanced + AHB `Rec 27–29` | A `LKA35_LCA35_HOLD12_AHB30_25_1p5s` ÉS a `Rec 5` `LCA_BALANCED` (`T_LA=0.8 s`, `L_max=95 m`, `K_head0=0.675`) kombinációja | `0x38D89D63` / `0x227B` / `0x1F36817F` | ✅ **39/39 PASS** |
| `F1FT-14F398-AG_LKA35_LCA35_HOLD12_AHB30_25_1p5s_LCA_BALANCED_REC5_SIGNFIX.VBF` | Teljes kombinált + AHB `Rec 27–29` Opció A2 | Teljes LKA/LCA/AHB + `LCA_BALANCED_REC5` + **Opció A2 táblaszűrő** (`+0x4E=10`, `+0x50=140`) gyári `R0x35` (`1,125×`) szenzor-erősítéshez | `0xE1E73C9E` / `0x1B07` / `0x7CE57DAD` | ✅ **39/39 PASS** · `load-ahb-cal` / `sim-ahb` PASS |
| `F1FT-14F398-AG_LKA35_LCA35_HOLD12_AHB30_25_1p5s_LCA_BALANCED_REC5_SIGNFIX_NV.VBF` | Teljes kombinált + AHB `Rec 27–29` Opció A2-NV | Ugyanez **Night Vision `R0x35 1,5×` mellé hangolt** telítési küszöbökkel (**`+0x4E=14`**, **`+0x50=155`**) — kötelező párja `NIGHTVISION_1p5x` / `TIER0_FG_NV1p5x`-nek! | `0xE597E0B0` / `0xE98E` / `0x032B060F` | ✅ **39/39 PASS** · `load-ahb-cal` / `sim-ahb` PASS |

> **Megjegyzés a sebességküszöbökhöz:** A Focus Mk3.5 EU As-Built (`DE00 = 06 01 01 02 01 12`, `DE02[13] = 0`) aktív rekordjai **`Rec 5`** (LKA/LCA) és **`Rec 27`** (AHB). A PSCM saját belépési kapuja ~**40 km/h** (`LaActAvail_D_Actl`), ezért 40 km/h alatt új sávtartás nem élesedik, viszont a már aktív LCA lassításkor 40 km/h alatt is tart (mérve `23,4 km/h`-ig), amíg az IPMA ki nem lép ([`lca_low_speed_gate.md`](../../docs/m32r/lca_low_speed_gate.md)).

---

### 1.2 M32R Futtatható (EXE) VBF-ek (`firmware/patched/m32r_exe/F1FT-14F397-AG_*.VBF`, partíció `0x00010000` — **egyszerre CSAK EGYET flashelj!**)

Mind a **6** M32R EXE VBF **4/4 rétegen lezárt** (`verify-exe` 4/4 PASS, sentinelek `0xB0F0FFFF / 0xB0F0FFFF` OK) és M32R emulátoron (`cargo test` **30/30 PASS**) teljes mértékben tesztelt:

| Fájl (`m32r_exe/`) | Patch specifikáció (`m32r_exe/patches/`) | Funkció | `L0 ~CRC32C` / `L1 BootNfo` / `L2 CRC16` / `L3 FileCRC32` | Verifikáció |
|---|---|---|---|---|
| `F1FT-14F397-AG_298HOOK_TIER0.VBF` | `exe_298_hook_tier0.patch` | Tier 0 `0x2548C → 0x1013C` hook: `HS 0x298 b0[1:0]:b1` (10-bit célpont függőleges szög `q`) + `b2[5:0]` (szaturált `80C8C0` fényerő) a HCM dinamikus tompított-magasság vezérléséhez ([`hook_0x2548c_trace.md`](../../docs/m32r/hook_0x2548c_trace.md)) | `0x19F6336E` / `0x62F23865` / `0x5DC1` / `0x5FE55C2B` | ✅ **4/4 PASS** · `cargo test` 30/30 |
| `F1FT-14F397-AG_FRAMEGRABBER.VBF` | `exe_raw_frame_grabber.patch` | UDS `0x35/0x36/0x37` Raw Frame Grabber (`0x032E40` + `0x08BFF8`, 156 B/blokk, HPI `0x4F3EC` + DRI): teljes `752×480` 10-bit DSP CCDC képkocka kiolvasása OBD-II-n (Tore-Free v2 kliens: `--auto-fifo`, `--read-t30-smoke`; [`raw_frame_grabber.md`](../../docs/m32r/raw_frame_grabber.md)) | `0x2E3B32C4` / `0x4606AF0F` / `0xEA68` / `0xCF50C9D9` | ✅ **4/4 PASS** · `721 920 B` emuláció PASS |
| `F1FT-14F397-AG_TIER0_FRAMEGRABBER.VBF` | `exe_tier0_plus_framegrabber.patch` | Kombinált Tier 0 `0x298` hook + UDS `0x35/0x36/0x37` Raw Frame Grabber (0 flash/RAM átfedés) | `0x710EAFE4` / `0x2848F7AB` / `0xE1E3` / `0x30C885BA` | ✅ **4/4 PASS** · `sim-uds-upload` PASS |
| `F1FT-14F397-AG_NIGHTVISION_1p5x.VBF` | `exe_night_vision_1p5x.patch` | Dinamikus State 2 Night Vision Boost (`MT9V024 R0x35`: `1,125× → 1,50×`, `0x0018`, `#31→#41` anti-oszcilláció + egzakt `3/4` `ambient_lux` kompenzáció; [`night_vision_r0x35.md`](../../docs/m32r/night_vision_r0x35.md)). **Ajánlott párja:** `*_SIGNFIX_NV.VBF`! | `0xA9E9326E` / `0x714394C0` / `0xBDCB` / `0x4A5FAA47` | ✅ **4/4 PASS** · `night_vision` 4/4 PASS |
| `F1FT-14F397-AG_NIGHTVISION_2p0x.VBF` | `exe_night_vision_2p0x.patch` | Erősebb State 2 Night Vision Boost (`MT9V024 R0x35`: `1,125× → 2,00×`, `0x0020`, `#31→#55` anti-oszcilláció + egzakt `9/16` `ambient_lux` kompenzáció; csak `SIGNFIX_NV` / magasabb `Rec+0x4E` mellett ajánlott!) | `0xA6178867` / `0xB6952B2D` / `0x12E1` / `0x32688778` | ✅ **4/4 PASS** · `night_vision` 4/4 PASS |
| `F1FT-14F397-AG_TIER0_FG_NV1p5x.VBF` | `exe_tier0_fg_nv1p5x.patch` | **Minden-egyben M32R EXE:** Tier 0 `0x298` hook + Raw Frame Grabber + Night Vision `1,5×` (840 B össz-patch, 0 flash/RAM átfedés). **Ajánlott CAL párja:** `*_SIGNFIX_NV.VBF`! | `0x9E2433C4` / `0x55B703AA` / `0x0A62` / `0xDAEA3FB5` | ✅ **4/4 PASS** · `sim-uds-upload --full-frame` PASS |

---

### 1.3 TI DM6437 DSP VBF-ek (`firmware/patched/dsp_exe/F1FT-14F397-BE_*.VBF`, partíció `0x00200000` — **egyszerre CSAK EGYET flashelj!**)

Mind a **4** DM6437 DSP VBF fix `1 537 280 B` méretű, kötelező **`zlib (wbits=11, level=9)`** tömörítéssel (`38 cb`, `2048 B` ablak, `68–74,5 KiB` szabad flash tartalék), mind a **6** integritási rétegen + Stage-1 boot-tábla walk-on + `dis6x` visszaolvasáson verifikálva ([`WS8_DSP_PATCHES_T30_T32_T33.md`](../../docs/dsp/WS8_DSP_PATCHES_T30_T32_T33.md)):

| Fájl (`dsp_exe/`) | Funkció | `FileCRC32` / Blk0 `CRC16` / `crc_comp` (`FD22` w2!) / `crc_uncomp` / `BootNfo` | Verifikáció |
|---|---|---|---|
| `F1FT-14F397-BE_T30_SMOKE.VBF` | **1. lépcső (`T3.0` Smoke-Test):** `0x811E5EB8 → 0x81221200` (352 B, 22 szekció) 64 B telemetria `0x80A70000` (`"T30!"`, `frame_cnt`, `raw_img_ptr`, `lane_flags`, `BCACHE_wbInv`) — kiolvasható: `ipma_frame_grabber.py --read-t30-smoke` | `0x8A442301` / `0x9913` / **`0x488E9D58`** / `0x6D632CD4` / `0xEC376A51` | ✅ **6/6 PASS** · `dis6x` OK |
| `F1FT-14F397-BE_T32_CANNY_2p5.VBF` | **2. lépcső (`T3.2` Fakó Sáv Canny):** `0x81160D54` `MVKH.S2` `3.0f → 2.5f` (`-16,7%` adaptív élküszöb, 0 új szekció, 21 szekció) | `0x1EFF2F11` / `0xB247` / **`0x2659F3FB`** / `0xF8FB35E2` / `0x3EEAA76D` | ✅ **6/6 PASS** · `dis6x` OK |
| `F1FT-14F397-BE_T30_T32_CANNY_2p5.VBF` | **Kombinált `T3.0` Smoke + `T3.2` Canny `2.5f`:** 22 szekció, `0x80A70000` élő telemetria + fakó sáv élküszöb csökkentés | `0x93C966A8` / `0x2293` / **`0xD1B404CE`** / `0xDF85B474` / `0xEF6B2E7B` | ✅ **6/6 PASS** · `dis6x` OK |
| `F1FT-14F397-BE_T33_ROADEDGE_PROTO.VBF` | **3. lépcső (`T3.3` Útszél-Fallback Prototípus):** 9 376 B fixpontos aszfalt/padka élkövető (24 szekció, `type=7`, `conf=60.0f`, `0x80A70000` `"T33!"` telemetria; aktív festett sávot sosem ír felül) | `0xB5706E76` / `0x5911` / **`0xC9BCA3CD`** / `0x691453B3` / `0x374173D4` | ✅ **6/6 PASS** · Host C `9/9 PASS` |

---

### 1.4 Gyári visszaállítási alapfájlok (`firmware/stock/`)

| Fájl (`../stock/`) | Szerep | Gyári ellenőrzőösszegek |
|---|---|---|
| `F1FT-14F399-AD.VBF` | Secondary Bootloader (SBL) | Flasheléshez szükséges SBL |
| `F1FT-14F398-AG.VBF` | Gyári kalibráció (`0x00902000`) | `BootNfo+0x1C=0xBFEB7F98` / `CRC16=0xC572` / `FileCRC32=0x0676391F` (**39/39 PASS**) |
| `F1FT-14F397-AG.VBF` | Gyári M32R EXE (`0x00010000`) | `L0=0x46C3AE4E` / `L1=0x0CBC60C1` / `L2=0x564A` / `L3=0xA07D1048` (**4/4 PASS**) |
| `F1FT-14F397-BE.VBF` | Gyári TI DM6437 DSP (`0x00200000`) | `FileCRC32=0x1EF92C70` / `CRC16=0xC873` / `crc_comp=0xA6A09E1D` / `crc_uncomp=0x27261A63` / `BootNfo=0xE5905286` (**6/6 PASS**) |

---

## 2. Miért fogadja el a modul ezeket a VBF-eket (integritási rétegek)

### Kalibráció (`F1FT-14F398-AG`) — 4 réteg
1. **L1 — Per-rekord `JAMCRC-32` (`cal+0x74 + r*12 + 8`):** mind a 30 rekord bájtonkénti `~zlib.crc32` értéke (futásidőben `0x000AD1B4` ellenőrzi).
2. **L2 — `BootNfo +0x1C` metaadat `JAMCRC-32`:** `~zlib.crc32(cal[0x00:0x10] + cal[0x28:0x1DC])` (futásidőben `0x000AD8E4–0x000AD910` ellenőrzi; kihagyása `U2101-00` / `DTC 0x0E08` hibát ad).
3. **L3 — VBF blokk `CRC16-CCITT`** (init `0xFFFF`).
4. **L4 — VBF header `file_checksum` (`CRC32`)**.

### M32R EXE (`F1FT-14F397-AG`) — 4 réteg
0. **L0 — Futásidejű `~CRC-32C` tail (`flash 0x000F4E30`):** Castagnoli `~CRC-32C` (`0x82F63B78`) `[0x10000..0x10224) + [0x10228..0xF4E30)` felett (`B0F0FFFF` sentinelek között). Futásidőben `0x840A4–0x840B4` ellenőrzi; hibája esetén az IPMA ~2 mp után elsötétül!
1. **L1 — `BootNfo` IEEE `CRC-32` (`flash 0x00010224`):** `zlib.crc32` a teljes `0xE4E38` B payloadon (e 4 bájt kihagyásával, az L0-t már beleértve).
2. **L2 — VBF blokk `CRC16-CCITT`**.
3. **L3 — VBF header `file_checksum` (`CRC32`)**.

### TI DM6437 DSP (`F1FT-14F397-BE`) — 6 réteg
1. **VBF `file_checksum` (`CRC32`)** és **Block 0/1/2 `CRC16-CCITT`**.
2. **Wrapper `crc_comp`** (a tömörített `wbits=11` folyam CRC-32-je — egyben UDS `22 FD 22` word 2!) és **`crc_uncomp`** (a kibontott `hex6x` boot-tábla CRC-32-je).
3. **`BootNfo+0x24` `CRC32`** (`[0x00200000..0x0037707B]`) + **Stage-1 boot-tábla pontos terminátor (`uncomp_len - 4`)** és `0x81400000..0x81FFFFFF` tiltott zóna mentes szekciók.

---

## 3. Ellenőrzési parancsok flashelés előtt

Futtasd a repó gyökeréből (`emulator/m32r_emu/target/release/m32r_emu.exe` fordítása: `cargo build --release` az `emulator/m32r_emu/` mappában):

```powershell
# 1. Mind a 7 M32R EXE VBF 4-rétegű ellenőrzése (stock + 6 patchelt -> mind 4/4 PASS)
.\emulator\m32r_emu\target\release\m32r_emu.exe verify-exe --vbf .\firmware\stock\F1FT-14F397-AG.VBF
.\emulator\m32r_emu\target\release\m32r_emu.exe verify-exe --vbf .\firmware\patched\m32r_exe\F1FT-14F397-AG_298HOOK_TIER0.VBF
.\emulator\m32r_emu\target\release\m32r_emu.exe verify-exe --vbf .\firmware\patched\m32r_exe\F1FT-14F397-AG_FRAMEGRABBER.VBF
.\emulator\m32r_emu\target\release\m32r_emu.exe verify-exe --vbf .\firmware\patched\m32r_exe\F1FT-14F397-AG_TIER0_FRAMEGRABBER.VBF
.\emulator\m32r_emu\target\release\m32r_emu.exe verify-exe --vbf .\firmware\patched\m32r_exe\F1FT-14F397-AG_NIGHTVISION_1p5x.VBF
.\emulator\m32r_emu\target\release\m32r_emu.exe verify-exe --vbf .\firmware\patched\m32r_exe\F1FT-14F397-AG_NIGHTVISION_2p0x.VBF
.\emulator\m32r_emu\target\release\m32r_emu.exe verify-exe --vbf .\firmware\patched\m32r_exe\F1FT-14F397-AG_TIER0_FG_NV1p5x.VBF

# 2. Mind a 8 M32R CAL VBF élő 0x000AD1B4 ellenőrzése (stock + 7 patchelt -> mind 39/39 PASS)
.\emulator\m32r_emu\target\release\m32r_emu.exe verify-matrix --cal .\firmware\stock\F1FT-14F398-AG.VBF
.\emulator\m32r_emu\target\release\m32r_emu.exe verify-matrix --cal .\firmware\patched\cal\F1FT-14F398-AG_AHB_35_25_2s.VBF
.\emulator\m32r_emu\target\release\m32r_emu.exe verify-matrix --cal .\firmware\patched\cal\F1FT-14F398-AG_AHB_35_25_2s_SIGNFIX.VBF
.\emulator\m32r_emu\target\release\m32r_emu.exe verify-matrix --cal .\firmware\patched\cal\F1FT-14F398-AG_LKA35_LCA35_HOLD12_AHB30_25_1p5s.VBF
.\emulator\m32r_emu\target\release\m32r_emu.exe verify-matrix --cal .\firmware\patched\cal\F1FT-14F398-AG_LCA_BALANCED_REC5.VBF
.\emulator\m32r_emu\target\release\m32r_emu.exe verify-matrix --cal .\firmware\patched\cal\F1FT-14F398-AG_LKA35_LCA35_HOLD12_AHB30_25_1p5s_LCA_BALANCED_REC5.VBF
.\emulator\m32r_emu\target\release\m32r_emu.exe verify-matrix --cal .\firmware\patched\cal\F1FT-14F398-AG_LKA35_LCA35_HOLD12_AHB30_25_1p5s_LCA_BALANCED_REC5_SIGNFIX.VBF
.\emulator\m32r_emu\target\release\m32r_emu.exe verify-matrix --cal .\firmware\patched\cal\F1FT-14F398-AG_LKA35_LCA35_HOLD12_AHB30_25_1p5s_LCA_BALANCED_REC5_SIGNFIX_NV.VBF

# 3. Minden-egyben EXE teljes 752x480 képkocka UDS emuláció + Rust tesztkészlet (30/30) + Frame Grabber v2 önteszt
.\emulator\m32r_emu\target\release\m32r_emu.exe sim-uds-upload --vbf .\firmware\patched\m32r_exe\F1FT-14F397-AG_TIER0_FG_NV1p5x.VBF --full-frame
cargo test --manifest-path .\emulator\m32r_emu\Cargo.toml
python -B .\tools\client\ipma_frame_grabber.py --self-test

# 4. Mind a 4 DM6437 DSP VBF 6-rétegű ellenőrzése + round-trip önteszt
python -B .\tools\dsp\build_dsp_vbf.py selftest
python -B .\tools\dsp\build_dsp_vbf.py verify .\firmware\patched\dsp_exe\F1FT-14F397-BE_T30_SMOKE.VBF
python -B .\tools\dsp\build_dsp_vbf.py verify .\firmware\patched\dsp_exe\F1FT-14F397-BE_T32_CANNY_2p5.VBF
python -B .\tools\dsp\build_dsp_vbf.py verify .\firmware\patched\dsp_exe\F1FT-14F397-BE_T30_T32_CANNY_2p5.VBF
python -B .\tools\dsp\build_dsp_vbf.py verify .\firmware\patched\dsp_exe\F1FT-14F397-BE_T33_ROADEDGE_PROTO.VBF
```

---

## 4. Flashelés utáni ellenőrzés az autón

1. **UDS hibakód-ellenőrzés (`0x706`):** győződj meg róla, hogy nincs `U2101-00` (kalibrációs CRC), `0x81EAEC` (szenzor-audit), `0x2E0x` (DSP boot) vagy modul-újraindulás (~2 s timeout).
2. **Firmware / DSP azonosítás:** UDS DID `22 FD 22` (AG / CAL / BE CRC-ujjlenyomat — word 2 pontosan a futó DSP `crc_comp` értéke!).
3. **HS-CAN & OBD-II élő ellenőrzés:**
   - **AHB (`Rec 27`):** `HS 0x298 b4[4:3]`, `b6` (`0x02`/`0x06`), `b7` (`×2.5 m`) + `HS 0x130` sebesség → `V_ON` / `V_OFF`, `2.0 s` / `1.5 s` visszakapcsolás és `SIGNFIX` tábla-dip csökkenés.
   - **LKA / LCA (`Rec 5`):** `HS 0x0A5` (`LkaActvStats_D_Req`, `LaRefAng`) + `HS 0x140 b7[3:2]` (`LaActAvail_D_Actl`).
   - **Tier 0 `0x298` hook:** `HS 0x298 b0[1:0]:b1` (10-bit szög `q`) és `b2[5:0]` (szaturált fényerő).
   - **Tore-Free Frame Grabber v2:**
     - `python -B tools/client/ipma_frame_grabber.py --interface socketcan --channel can0 dsp-frame --auto-fifo --out frame0`
     - `python -B tools/client/ipma_frame_grabber.py --interface socketcan --channel can0 --read-t30-smoke`

---

## 5. Eltávolított, elavult vagy hibás fájlok (NE használd régi mentésből sem!)

Az alábbi korábbi kísérleti fájlok biztonsági és működési hibák miatt **eltávolításra kerültek** a repóból (a git történet megőrzi őket, de flashelésük tilos):

- ❌ **`F1FT-14F397-AG_LKAgain20.VBF`:** hiányzó L0 (`~CRC-32C`) és L1 (`BootNfo`) EXE lezárás (`verify-exe` 2/4 FAIL) → **~2 mp után elsötétíti az IPMA-t!**
- ❌ **`F1FT-14F398-AG_LKA20.VBF`, `LKA30.VBF`, `LKA40.VBF`, `LKA50.VBF`:** hibásan a `rec+0x600` (`L_max`, max. előrenézési távolság méterben!) mezőt írták át a sebességküszöbök helyett.
- ❌ **`F1FT-14F398-AG_LCA_CAND3_REC5.VBF`**, **`F1FT-14F398-AG_LKA35_LCA35_HOLD12_AHB30_25_1p5s_LCA_BALANCED_REC5` elődje (`CAND3`)** és **`build_lca_cand3_cal.py`:** a soha nem olvasott, halott `K_head1` (`rec+0x618`) mezőt módosították az élő `K_head0` (`rec+0x614`) helyett; helyettük a **`LCA_BALANCED_REC5`** VBF-ek és a **`tools/m32r/build_lca_cal.py`** használandók.
