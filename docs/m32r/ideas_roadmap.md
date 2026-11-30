# Focus Mk3.5 IPMA (`CSF2F0`) — Fejlesztési Ötletbank & Roadmap

**Dátum:** 2026-11-30  
**Alapdokumentáció:** [`m32r_csf2f0_architecture.md`](../architecture/m32r_csf2f0_architecture.md)  
**Cél:** Összegyűjteni, priorizálni és mérnöki alapokra helyezni minden olyan új funkciót, amelyet a Focus Mk3.5 IPMA (Renesas M32R `F1FT-14F397-AG` + TI TMS320DM6437 DSP `F1FT-14F397-BE` + Aptina `MT9V024` + `F1FT-14F398-AG` kalibráció) hardveréből ki tudunk hozni.

---

## Tier 0 — KÖTELEZŐ: „IPMA → HCM Okos Világítási Csomag”

Mind a négy funkció egyetlen közös CAN-interfészen (`HS 0x0A5` + a szabad `HS 0x298 b0–b2`) és a HCM meglévő `0x15A36` / `0x03FFB3A8/AA` pontjain összedolgozik:

```text
IPMA (M32R)                                              HCM (Bi-Xenon AFS)
 ├─ HS 0x0A5: LaCurvature_No_Calc (már kint van!)  ───▶  #1 Prediktív kanyarfény (vízszintes)
 ├─ HS 0x298 b6/b7: célpont osztály + d (már kint!) ──┐
 ├─ HS 0x298 b0[1:0]:b1 (10 bit, SZABAD!):            ├─▶ #2 Előttünk haladó dinamikus tompított
 │    célpont Y-szög = atan2(qz, hypot(qx,qy))        ├─▶ #3 Dombtető anti-vakítás (szembejövő)
 └─ HS 0x298 b2 (8 bit, SZABAD!):                     │
      [7:6] aim_mode + [5:0] tömörített 80C8C0 fény  ─┴─▶ #4 Fényerő- & úttípus-függő AFS mód
```

### Státusz 2026-11-30
- **(a) EXE re-seal tooling — KÉSZ:** `emulator/m32r_emu/src/exe_patch.rs` (`crc32c` + `reseal_exe_block` + `reseal_exe_vbf`), **5/5 teszt zöld** (`emulator/m32r_emu/tests/exe_reseal.rs`); stock értékek self-tesztelve (`0x46C3AE4E` / `0x0CBC60C1` / `0x564A` / `0xA07D1048`); CLI: `m32r_emu verify-exe` / `reseal-exe`. Részletek: [`m32r_csf2f0_architecture.md`](../architecture/m32r_csf2f0_architecture.md) §2.2.
- **(b) IPMA `0x2548C` Tier 0 `0x298` hook — KÉSZ, AUDITÁLVA & EMULÁLVA:** `tools/m32r/build_tier0_298_patch.py` → `firmware/patched/m32r_exe/patches/exe_298_hook_tier0.patch` + `firmware/patched/m32r_exe/F1FT-14F397-AG_298HOOK_TIER0.VBF` (`0x1013C..0x101F7`, statikus `0x80CC7C/58/34` célpont-struktúrákból, 0 pointer-dereferencia, `0x00807C44..0x00807C46` TX PDU írás, szaturált fényerő), `verify-exe` **4/4 PASS**, `cargo test` **30/30 zöld** ([`hook_0x2548c_trace.md`](hook_0x2548c_trace.md)).
- **(c) HCM Okos Világítás V850E patch (#1/#2/#3/#4) — KÉSZ, HARDENELVE & V850E E2E EMULÁLVA:** `HCM/FL_HCM/patch_smart_lighting.py` → `HCM/FL_HCM/F1CB-14D063-AJ_SMART.vbf` (`ROM-CRC16=0xC332`, `CRC16=0x4C9D`, `CRC32=0xEAFD7B20`) és `F1CB-14D063-AJ_SMART_LED.vbf` (`ROM-CRC16=0x8BD0`), `sim_hcm_e2e.py` (boot + canary + **61 441-tickes valós `0x14928` ROM-CRC16 `0x3FFF6` ellenőrzés, 0 Fault 58 / 0 Fault 90** + CAN0 RX ISR + Stage 1/Stage 2/`sig 77` maszk) **100% PASS** *(a régi `patch_hcm_tier0_298.py` / `F1CB-14D063-AJ_TIER0_298.vbf` v1 elavult/hibás volt és el lett távolítva)*. Részletek: [`hcm_0x298_integration.md`](hcm_0x298_integration.md) és `HCM/FL_HCM/HCM_OKOS_VILAGITAS_TERV.md`.
- **(d) IPMA Raw Frame Grabber (`0x35/0x36/0x37` + HPI `0x4F3EC` + DRI) — KÉSZ & M32R EMULÁLVA:** `tools/m32r/build_framegrabber_patch.py` → `firmware/patched/m32r_exe/patches/exe_raw_frame_grabber.patch` (516 B, `0x032E40` + `0x08BFF8`, 0 átfedés a Tier 0 hookkal) + `firmware/patched/m32r_exe/F1FT-14F397-AG_FRAMEGRABBER.VBF` + kombinált **`firmware/patched/m32r_exe/F1FT-14F397-AG_TIER0_FRAMEGRABBER.VBF`** (`verify-exe` **4/4 PASS** mindkettőn). `m32r_emu`: `HpiDevice` (`0x00100000`), `sim-uds-upload --full-frame` (teljes `752×480×2 = 721 920 B` DSP CCDC képkocka 4 628 blokkban, `bswap32` bájtpontosan PASS!), `cargo test` **30/30 zöld**. PC OBD-II ISO-TP kliens: `tools/client/ipma_frame_grabber.py` (`--self-test` PASS). Részletek: [`raw_frame_grabber.md`](raw_frame_grabber.md).

### 0.1 Prediktív kanyarfény (*Predictive Cornering Light*)
- **IPMA módosítás:** **0 bájt** (`HS 0x0A5 LaCurvature_No_Calc` + `0x1B5 LaLLineStats/LaRLineStats` már a buszon van).
- **Működés (HCM):** `L = clamp(0.9 s · v, 15 m, 45 m)` → `θ_pred = clamp(atan(L · curvature), -8°, +8°)`. Csak `v > 40 km/h`, stabil sávkövetés, és kormányszöggel azonos irány esetén aktív; `max 12°/s` ramp, sávvesztésnél `1,0 s` lágy visszaállás a gyári AFS-re.

### 0.2 Előttünk haladóhoz igazított tompított-magasság (*Dynamic Cut-Off / Predictive Aiming*)
- **1. lépcső (0 IPMA EXE patch):** `HS 0x298 b6` (Class 1 = `0x02`) + `b7` (távolság `2,5 m/lépés`) már kint van a CAN-on.
- **2. lépcső (M32R `0x2548C` hook + `0x20F14` sugárvektor):** `α = atan2(qz, hypot(qx, qy))` kitéve `0x298 b0[1:0]:b1`-re (`0 = inaktív`, `1..1022 = -5,00°..+5,00°`, `0,01°/LSB`; `196 B` szabad `0xFF` flash @ `0x1013C–0x101FF`, 4-rétegű EXE CRC megoldva).
- **Szabályozás (HCM `0x03FFB3A8/AA`):**
  - Üres sötét út (tompított): `+0,3°..+0,45°` finom emelés (`55 m → ~85 m` látótáv).
  - Előttünk haladó (`Class 1`, `80CC58`): cél = `α_target - 0,40°` (mindig a hátsó lámpa / lökhárító alatt, távolodáskor utánaemel).
  - Aszimmetrikus szűrés: lefelé gyors (`τ ≈ 0,12 s`), felfelé lassú (`τ ≈ 1,2 s`), hard clamp `[-1,5°, +0,5°]`, `>300 ms` timeoutnál `0°` gyári alap.

### 0.3 Dombtető-anti-vakítás szembejövőnél tompítottal (*Crest Anti-Glare*)
- **Ugyanaz a szabályozó, mint a 0.2!** Ha dombtetőn a szembejövő (`Class 2`, `80CC34`) alacsony szögben bukkan fel (`α < jelenlegi_fényhatár - 0,2°`), azonnali (`τ ≈ 0,1 s`) billentés `α_oncoming - 0,35°`-ra, elhaladás után `1,5 s` lágy visszaemelés.

### 0.4 Fényerő- és úttípus-függő AFS fénykúp-váltás (*Smart AFS Beam Mode*)
- **IPMA oldal:** `0x298 b2[5:0]` viszi a tömörített, unsigned szaturált `80C8C0` kamera-fényerőt (`lux6 = min(u32[0x80C8C0] >> 10, 63)`; HCM küszöbök: `lux6 < 5` [~5 120 mlux] koromsötét országút vs `lux6 >= 8` [~8 192 mlux] közvilágított város; nappal `63`).
- **HCM oldal:** `Town` csak ha `v < 55 km/h` ÉS (`fényerő > 8000` VAGY `TSR ≤ 50`) — így sötét 45 km/h-s szerpentinen nem vált rövid városi fényre; `Country` sötét `40–105 km/h`; `Motorway` `v > 105 km/h` vagy `TSR ≥ 110`; `Adverse Weather` ablaktörlő + `Blockage`.

---

## Tier 1 — „Ne feledkezzünk meg róla” (kiemelt projektek)

1. **Távlati „Virtual Glare-Free / Matrix LED” vezérlő:** Az M32R `0x8050A0` listában minden követett fényforrás vízszintes `X` (`+0x52`) és függőleges `Y` (`+0x54`) szöge megvan → CAN-on kiadható sötét-zóna szög (`left_angle`, `right_angle`) későbbi Mk4 Matrix lámpához vagy egyedi árnyékoló-lamellához.
2. **„Elindult az előtted álló autó!” (*LVDA — Leading Vehicle Departure Alert*):** Álló helyzetben (`v = 0`) az előttünk álló `Class 1` távolságának növekedése (`b7`: `7,5 m → 12,5 m`) vagy DSP `LDObstacleTracker` alapján finom hangjelzés 2–3 mp késlekedésnél.
3. **Kanyar-sebesség előrejelző (*Curve Speed Advisory*):** `a_lat = v² · LaCurvature_No_Calc` kiszámítása még a kanyar *előtt* → figyelmeztetés beláthatatlan, túl gyorsan megközelített kanyarnál.
4. **„Night Vision Boost” (`MT9V024` `R0x35` analóg erősítés):** A gyári firmware teljes sötétben (State 2) is `R0x35 = 0x0012` (`1,125×`) erősítéssel fut (a szenzor `4,0×`-ig bírja!). State 2-ben `1,5×–2,0×`-re emelve képkockaidő-veszteség és bemozdulás nélkül javítható az éjszakai láthatóság (sávtartó + táblák + hátsó lámpák). *(Külön LCA/LKA szálon is nyomon követve.)*

---

## Tier 2 — Hasznos kiegészítők & fejlesztőeszközök

5. **✅ ELKÉSZÜLT & EMULÁLVA — Nyers kamera-képkocka kimentő (*Raw Frame Grabber* OBD-II / HS-CAN-on):**
   - **Megvalósítás (`firmware/patched/m32r_exe/F1FT-14F397-AG_FRAMEGRABBER.VBF` és `F1FT-14F397-AG_TIER0_FRAMEGRABBER.VBF`, `tools/client/ipma_frame_grabber.py`):** A Vector `Desc` `0x35/0x36/0x37` slotok átirányításával (`0x032E40` + `0x08BFF8`, `156 B/blokk` a 160 B-os CANdesc puffer miatt) az M32R a gyári HPI block-read (`0x4F3EC`) segítségével kiolvassa a DSP DDR2-ben lévő teljes `752×480` 10-bit CCDC képkockát (721 920 B) vagy a `0x81983C` DRI buffert. `verify-exe` 4/4 PASS, `sim-uds-upload --full-frame` PASS. Részletek: [`raw_frame_grabber.md`](raw_frame_grabber.md).
   - *(Asztali/bontott IPMA-n opció: gyári DSP `/MCASP` MTS, `/UART0`, `MyEncodeBlock`, `/VPBE` videokimenet.)*
6. **Adaptív „Konvoj-memóriás” AHB visszakapcsolás (M32R EXE):** Ha az elmúlt 15 mp-ben már volt szembejövő, a `P1` visszakapcsolási idő automatikusan `1,5 s → 3,0 s`-re nyúlik (nem villan fel két konvoj-autó között); üres úton marad a gyors `1,5 s`.
7. **Prediktív alagút-fény (*Predictive Tunnel Light*):** Az `MT9V024` felső-középső képcsempéi (`R0x8A–0x8E`) vagy a DSP kép már `20–40 m`-rel az alagút szája *előtt* elsötétednek → előre kapcsolható a tompított.
8. **Szélvédő-koszolódás / pára / sűrű köd korai jelző (`Blockage` + `IC`):** DSP `LaneDetectionAlgoBlockage` (`0x811B8560`) + `80C8C0` fényerő → korai figyelmeztetés a teljes ADAS-kiesés előtt.
9. **Fényforrás-alapú „Kereszteződés / Dombtető előrejelző” (*Indirect Oncoming Preview*):** Sötét kanyarban/dombtetőn a szembejövő fénycsóvája már a lámpatest felbukkanása előtt megemeli a `80C8C0` fényerőt / `Class 3` jelölteket → AHB-előkészítés.
10. **Sávszélesség-függő & egyoldali okos LKA/LCA (*Narrow-Road Mode*):** Keskeny (`< 2,8 m`) kétoldalt felfestett úton lágyított középre-tartás, egyoldali felfestésnél stabilabb követés. *(Felfestés nélküli útpadka → lásd Tier 3 D4!)*

---

## Tier 3 — TI TMS320DM6437 DSP (`F1FT-14F397-BE`) módosítási lehetőségek

### Technikai megvalósíthatóság (méréssel igazolva!)
- **Hardver erőforrás:** `600 MHz` C64x+ VLIW DSP (`~4800 MIPS` 8-utas fixpontos SIMD: `DOTPU4`, `SUBABS4`, `MPY2`), `128 KB` L2 SRAM + **`32 MB` DDR2**, amelyből **`~14 MB` (`0x81221200..0x82000000`) teljesen szabad!**
- **Flash hely:** A gyári `BE` kép `zlib`-tömörített (NEM titkosított), és az M32R stage-1 loader **kötelezően `windowBits = 11`-et igényel** (`wbits=15`-öt elutasítja!). `zlib.compressobj(level=9, wbits=11)` **74 560 bájttal (~74,5 KB-tal)** kisebb a gyári streamnél → **~150–200 KB új tömörítetlen DSP-kód és adat** fér be kényelmesen ugyanabba a `0x200000..0x376FFC` partícióba! *(Részletek: [`dsp_dm6437_architecture.md`](../architecture/dsp_dm6437_architecture.md).)*
- **Toolchain:** Ingyenes, hivatalos **TI C6000 CGT (`cl6x`)** és GNU `tic6x` C-fordító létezik → **tiszta C nyelven** írható új képfeldolgozó kód és hozzáfűzhető a 21-szekciós `hex6x` boot-táblához!
- **Első kötelező próba DSP-módosítás előtt:** 1 db ártalmatlan 1-bájtos string-módosítás + `zlib (level=9, wbits=11)` + 32 B wrapper CRC32 + külső `BootNfo` CRC32 (`0xE5905286`) + VBF CRC16/CRC32 próba, hogy 100%-ra igazoljuk az M32R stage-1 betöltést (a futásidejű `Checksum of CODE SEG` `0x811E9600` bizonyítottan csak hibakódot küld a hostnak, nem állítja meg a DSP-t).

### Mit nyit ki a DSP módosítása?
- **D1. [Könnyű] Rejtett DSP jelek exportja M32R-re (`0x2010`):** Élő `LR pitch angle` (±20°), `LR block det` (`0–3`), `LDObstacleTracker` akadály-koordináták és `FDLAlgo` távoli sávgeometria kiküldése a `0x2010` üzenet szabad mezőiben → onnan CAN-ra / HCM-be!
- **D2. [Könnyű–Közepes] `Sec 15` Magyar KRESZ PCA+QDA újratanítás:** DSP-kódmódosítás nélkül, csak a `Sec 15` 7-bankos `17×17` PCA+QDA súlyainak frissítése magyar `MK` betűkészletre (`F:\Advanced LCA using AI\Táblák` + Raw Frame Grabber úti minták). *(Külön TSR chatben már elindítva.)*
- **D3. [Közepes] `LaneDetectionAlgo` & `FDLAlgo` hangolás:** `Canny`/`Threshold` kontraszt-küszöbök finomítása kopott magyar felfestésekre, `FDLAlgo` engedélyezése/hangolása, `Blockage` (`35.0`/`16000`) érzékenység kalibrálása.
- **D4. [Közepes–Komoly] Felfestés nélküli útpadka / aszfalt-szél detektor (*Road-Edge Fallback*, Suzuki SX4 stílusban!):**
  - **Hogyan fér el CNN nélkül is a 600 MHz-es C64x+-on (< 3–4 ms/frame)?**
  - Az autó előtti alsó-középső útrészből (biztosan aszfalt) képkockánként adaptív referencia-mintát vesz (átlagos intenzitás + lokális textúra-szórás + RCCC/szín arány), majd soronként kifelé pásztázva megkeresi a textúra-ugrást (aszfalt → fű/kavics/sár) vagy a szegély-gradienst (padka), és RANSAC egyenes/parabola illesztéssel **fallback virtuális sávszéleket** ad át a `LaneDetectionOutput`-nak, amikor a gyári felfestés-kereső mindkét vonalat elveszti!
  - *Korlát:* nappal és jó fényszóróval tiszta aszfalt–fű/padka határon jól működhet; vizes, csillogó vagy havas úton bizonytalan, ezért alacsonyabb prioritású fallback-ként és kézi kikapcsolhatósággal szabad használni.
- **D5. [Közepes–Komoly] Téglalap-tábla detektor (`SRCS` mellé):** Kék/fehér integrálkép/Haar + QDA detektor a magyar **autópálya/autóút (`220–223`)**, **lakott terület (`295–298`)** és **kiegészítő táblák (`366–373`)** felismerésére.
- **D6. [Komoly] Nappali jármű-/akadálydetektor (HoG+SVM vagy apró `int8` SIMD háló):** A DM6437 `DOTPU4` SIMD-je elbír egy könnyűsúlyú nappali jármű-hátsó detektort → nappali **LVDA** (dugó-elindulás) és nappali **követési távolság** radar nélkül is!

---

## Kapcsolódó aktív munkaszálak & eszközök
- **M32R Rust emulátor & VBF/AHB patcher:** `tools/m32r_emu/` (`m32r_emu.exe`)
- **Elkészült, verifikált 7 db tiszta VBF (`patches/00_FLASH_GUIDE.md`):** 4 db 39/39 `0xAD1B4`-verifikált CAL (`AHB_35_25_2s`, `LKA35_LCA35_HOLD12_AHB30_25_1p5s`, `LCA_BALANCED_REC5`, kombinált) + 3 db 4/4 `verify-exe`-verifikált EXE (`298HOOK_TIER0`, `FRAMEGRABBER`, `TIER0_FRAMEGRABBER`).
- **Külön munkaszálak:** M32R emulátor, Virtuális autó (CAN + IPMA→HCM szimulátor), Magyar TSR (`SR*` PCA/QDA), LCA/LKA fejlesztés.
