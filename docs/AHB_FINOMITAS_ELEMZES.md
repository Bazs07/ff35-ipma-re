# IPMA – AHB (automatikus távolsági fény) finomítási elemzés

> [!WARNING]
> **2026-11-30 VÉGLEGES HELYESBÍTÉS (M32R EXE disassembly & élő `tools/m32r_emu` emuláció alapján bizonyítva):**  
> Az 1. szakasz élő CAN-mérései továbbra is **érvényesek és pontosak**, a 2–6. szakasz korai kalibrációs célpontjai és CRC-feltételezései azonban **ELAVULTAK** — a végleges, emulátorral igazolt eredményeket a **8. szakasz** és az elkészült **`patches/F1FT-14F398-AG_AHB_35_25_2s.VBF`** ([`../patches/README_AHB_35_25_2s.md`](../patches/README_AHB_35_25_2s.md), `39/39 PASS`) tartalmazza:
> 1. **A „B blokk” (`Rec 14–16`, `0x03F8`: `0x90750C / 0x907904 / 0x907CFC`) NEM AHB!** Az M32R `0x3A018 → 0x3C0B0 → 0x82C6A4` útvonalon a `HS 0x298 b5` sávtartó/lane biteket vezérli (`signals 78–81`). A korai 3. szakasz P1–P3 patch-tervei rossz blokkra mutattak.
> 2. **Az igazi AHB kalibráció a `Rec 27–29` (`0x00C8` = 200 B: `0x9081B4`, `0x90827C`, `0x908344`)!** Focus Mk3.5 EU-n az aktív rekord **`Rec 27`** (`0x9081B4`). Ezt tölti be a `0xAFD34 → 0x80BCC0` (`40/31` ill. `50/42 km/h` m/s-ben, plusz `10000`/`4000` kamera-fényerő hiszterézis) és a `0xAFEE0` (P1 alapértelmezett `4.0 s` sötét-megerősítés @ `+0x74/+0x78/+0x80/+0x88` — 100%-ban kalibrálható!) közvetlenül az AHB állapotgépbe (`0x6C754 → 0x80C870 → 0x298 b4[4:3]`).
> 3. **A teljes AHB fénypont-detektor, tracker és távolságbecslő a titkosítatlan M32R hoston fut** (M32192 DRI → `0x72B60/0x73828` → `0x8050A0`, NEM Mobileye EyeQ!), a `0x298 b7` a célpont távolsága **2,5 m-es lépésekben** (`600 / 2.5 = 0xF0`), és a `F1FT-14F397-BE` nem titkosított, hanem `zlib (wbits=11)` tömörített TI DM6437 DSP firmware.
> 4. **Kalibráció módosításakor kötelező frissíteni mind a 4 réteget:** per-rekord `JAMCRC` (`+8`), `BootNfo +0x1C` metaadat `JAMCRC`, VBF blokk `CRC16`, VBF fájl `CRC32` (`tools/m32r_emu`).
>
> Részletek: **[`IPMA_CSF2F0_VERIFIKALT_ARCHITEKTURA.md`](IPMA_CSF2F0_VERIFIKALT_ARCHITEKTURA.md)** és **[`../patches/00_FLASH_GUIDE.md`](../patches/00_FLASH_GUIDE.md)**.

**Dátum:** 2026-11-29 · **Csak olvasás.** Nem készült és nem módosult VBF.
**Bemenet:** `extracted/F1FT-14F398-AG.block00.0x00902000.bin` (cal, BE), `extracted/F1FT-14F397-AG.block00.0x00010000.bin` (EXE, M32R),
a 2026-11-29-i 23 menetlog (`CAN logs/`), valamint az `ELEMZES_2026-11-29_BLIS_AHB.md` és az `ELEMZES_2026-11-29_IPMA_savtarto.md`.
**Jelölések:** **[B]** bizonyított (mért vagy bájtra igazolt), **[V]** valószínű, **[H]** hipotézis.

---

## 0. Röviden

1. **Az eddig AHB-nek tartott „A blokk” (`0x905F10–0x905F3C`, 30/40 km/h) NEM az AHB-hez tartozik [B].** Ez az LKA-rekordcsalád **12. példánya**. Ugyanabban a 0x624 bájtos lépésközű sorban áll, mint a 11 darab `60.0` (`0x9058FC + 0x624 = 0x905F20`, `+0x624 = 0x906544`). A mintázata is bájtra azonos: `0.5 · 0 · [30] · 0.5 · [40] · 10 · 3 · 1 · 1 · 0.3 · 0.3 · 0.1 · 0.8`, csak `50/60` helyett `30/40` áll benne (ld. 5. pont).
2. **Az igazi AHB-tábla a „B blokk”, és 3 példányban szerepel** (0x3F8 lépésköz): `0x907610`, `0x907A08`, `0x907E00` [B]. A három példány AHB-szakasza bájtra azonos.
3. A log és a kalibráció egyezése:
   - **Lekapcsolás 30,5 km/h alatt.** Mérve ~30,9 km/h lassuláskor [B], ami a `30.5` értéknek felel meg [V].
   - **Felkapcsolás: 40 km/h felett + 6 s.** Egy tiszta esetben 40,0 km/h átlépése után **+6,19 s** telt el [V]. Ez a `40.0` és a `6000 ms` értékkel egyezik.
4. **Visszakapcsolás szembejövő/előző jármű után: fix ~4,0 s „sötét-megerősítés”** [B]. Az esetek 11/11-ében 3,98 s. A **5–7 s** összidő = a fényforrás láthatósága + 4 s.
   - A 4000 ms / 4.0 s nem található az AHB-táblában, és u16 `4000` sincs a cal-ban. Ezért ez **nagy valószínűséggel nem kalibrálható** (EyeQ- vagy EXE-konstans) [V].
5. A lekapcsolás szembejövő fénynél **azonnali** (≤40 ms, ugyanabban a 0x298-keretben) [B]. Kalibrációs késleltetés nincs benne.

---

## 1. Mért AHB-viselkedés (0x298 `b4[4:3]`, 23 menetlog) [B]

Szkriptek: a scratchpadben (csak olvasás). A sebességet a `HS 0x130 b6:b7 & 0x7FFF / 100` adja. A logidő a log elejétől számít.

| Jelenség | Mérés | Bizt. |
|---|---|---|
| ON → OFF fényforrás miatt | `b6` 09→02/06 és `b4[4:3]` 1→0 **ugyanabban a keretben** | [B] |
| OFF → ON (sötét-megerősítés) | `C0` + `b6=09` futások: **3,98 s** (1717, 1721 ×3, 1724 ×2, 1804, 1813 ×2, 1709 ×2, 40 ms-os felbontás), utána C8 | [B] |
| Teljes visszakapcsolási idő | min. 4,30 s; tipikusan 4,3–6,2 s (1721: 4,94 / 5,18 / 5,35 s; 1804: 5,06 / 6,03 s) | [B] |
| Lekapcsolás alacsony sebességnél | 1755: 125,92 s, **30,95 km/h**; 1822: 7,00 s, **30,94 km/h**. Mindkettőnél `b6=09` maradt, tehát tisztán sebesség miatt | [B] |
| Sötét, de lassú → nincs ON | 1724 95,0–105,8 s (33→48 km/h, 10,9 s sötét); 1822 7,0–13,7 s (20→44 km/h); 1755 (12→32 km/h) | [B] |
| Felkapcsolási sebesség | 1724: sötét 132,72 s óta, 40,0 km/h átlépése **136,50 s**, ON **142,69 s** (66 km/h) → **+6,19 s 40 felett**. Alternatív illesztés: 50 km/h (138,48 s) + 4,21 s | [V] 40+6 s / [H] 50+4 s |
| Nappal → éjjel | 1755: `b6=08` → `C8/09` közvetlenül, 4 s várakozás nélkül (51 km/h-n) | [B] |
| A legkisebb mért ON-sebesség | 50,98 km/h (az összes ON-átmenet ≥ 50,98) | [B] |

**1721 / 1804 ellenőrzés:**
- A visszakapcsolási idők (4,9–6,0 s) = fényforrás-idő + 3,98 s. Ez megfelel a fix 4 s-os megerősítésnek, nem egy 5–7 s-os kalibrációs időzítőnek.
- 1804: a 126,99 s-os lekapcsolás (32,0 km/h) fényforrás miatt történt (`b6=02`), nem sebesség miatt.
- 1721-ben nincs alacsony sebességű átmenet. Ott a sebességküszöböt nem lehet ellenőrizni.

Megjegyzés: a `HS 0x290 b3.2` (AHB engedélyezés) ki-be váltásai (pl. 1721 19,2 s, 1724 90,0 s) olyankor is jelentkeznek, amikor az IPMA-kérés változatlan. Ez **BCM-oldali** állapot (kar/kapcsoló/felülbírálás) [H], IPMA-kalibrációval nem érinthető.

---

## 2. AHB kalibrációs rekord (3 példány) [B szerkezet, V/H szerep]

Rekordbázisok: **R ∈ {`0x907610`, `0x907A08`, `0x907E00`}**. Index-független patch esetén **mindhármat** írni kell, ld. `CALIBRATION_RECORD_SELECTION.md`.

| Offszet | Típus | Érték | Szerep | Bizt. |
|---|---|---|---|---|
| R+0x00 | u32 | 1000 | időzítő (ms) | [H] |
| R+0x04 | f32 | 15.0 | sebesség (km/h) | [H] |
| R+0x0C | f32 | 25.0 | sebesség (km/h) | [H] |
| **R+0x10** | f32 | **30.5** | **lekapcsolási sebesség (OFF küszöb)** | **[V]** (mért ~30,9) |
| **R+0x14** | f32 | **40.0** | **felkapcsolási sebesség (ON küszöb)** | **[V]** (mért 40 + 6,19 s) |
| **R+0x18…0x1F** | 4×u16 | **6000** ×4 | **ON-minősítési idő (40 km/h felett)** – hogy melyik a 4 közül, nyitott | [V] / melyik: [H] |
| R+0x20 | u16 | 600 | időzítő (ms) | [H] |
| R+0x24 / +0x2C | f32 | 12.0 / 40.0 | 2. sebességpár | [H] |
| R+0x30 / +0x34 | u16 | 3000 ×2 / 250 | 2. időzítőcsoport | [H] |
| R+0x38 / +0x40 | f32 | 10.0 / 40.0 | 3. sebességpár | [H] |
| R+0x44 | u16 | 500 ×2 | 3. időzítőcsoport | [H] |
| R+0x48 / +0x4C | f32 | 0.1 / 0.3 | együtthatók | [H] |
| R−0x54…R−0x04 | u16 | 3 tábla: `[500,450,500,550,700,900,901,1000,500,500 \| 120,100,80]`, `[250,300,350,450,600,601,700,500,500 \| 99,76,58]`, `[50,100,150,200,300,301,400,500,500 \| 40,30,20]` | fényerő- / fényforrás-osztályozási küszöbtáblák (hiszterézispárok: 900/901, 600/601, 300/301) | [H] |

A Kuga Mk2.5 `CV4T-14F398-AF`-ban ugyanez a tábla bájtra azonos (`CALIBRATION_RECORD_SELECTION.md` 4.2): ez közös Ford-hangolás.

**Az EXE-xref nem zárta le** a mezők szerepét [H]. A cal-t a kód bázispointer + eltolás formában éri el. Az `add3 …,#0x5A05` (`0x0E7A6E`, `0x0F2632`) és a `#0x5A56` (`0x0F3654`) találatok a B blokk közelébe mutatnak, de kódként nem igazoltak. A `HS 0x298 b4/b6/b7` összeállító rutinja sincs még meg.

---

## 3. Mi finomítható tisztán kalibrációval (F1FT-14F398-AG)

A javaslatok a meglévő `LKA*` patchek mintáját követik: magic és szerkezet változatlan, a VBF blokk-CRC16 és a fájl-CRC32 újraszámolva. **Egyszerre egy paramétert érdemes változtatni, minden lépés után CAN-loggal ellenőrizve.**

| # | Cél | Címek (mind a 3 példány) | Jelenlegi → javasolt | Várható hatás | Bizt. / kockázat |
|---|---|---|---|---|---|
| P1 | ON küszöb lejjebb | `0x907624`, `0x907A1C`, `0x907E14` (f32) | `40.0` (`42200000`) → **`35.0`** (`420C0000`) | AHB már 35 km/h felett (+6 s) felkapcsol, pl. lassabb országúton vagy kanyarban | [V] · alacsony. Az OFF küszöbtől legalább ~4–5 km/h hiszterézist hagyj |
| P2 | OFF küszöb lejjebb | `0x907620`, `0x907A18`, `0x907E10` (f32) | `30.5` (`41F40000`) → **`25.0`** (`41C80000`) | A távolsági fény lassításkor (pl. kanyar előtt) tovább marad fent | [V] · közepes. Lakott területen nagyobb az esélye a vakításnak. Csak P1 < ON teljesülése mellett |
| P3 | ON-minősítési idő rövidebb | `0x907628…0x90762F`, `0x907A20…0x907A27`, `0x907E18…0x907E1F` (4×u16) | `6000` (`1770`) → **`3000`** (`0BB8`) | 40 km/h átlépése után ~3 s-mal hamarabb jön az ON | [V] szerep, [H] melyik a 4 közül → mind a 4-et írni. **A `calpatch_offset.py` csak f32-t ír**, u16-hoz bővíteni kell |

**Ellenőrzés patch után (CAN):**
- `HS 0x298 b4[4:3]` 0→1 átmenet sebessége, és a 40 (új: 35) km/h átlépésétől eltelt idő.
- Az 1→0 átmenet sebessége `b6=09` mellett.
- Elvárt eredmény: az ON ~35 km/h + 6 s (P1), illetve +3 s (P3) után jön; az OFF ~25 km/h-nál (P2).

**Nem javasolt cal-módosítás:**
- A u16 fényerőtáblák (R−0x54…). A szerepük ismeretlen, és vakítási kockázattal járnak.
- Az `R+0x00/0x04/0x0C/0x20/0x24…0x4C` mezők, amíg a szerepük nincs igazolva.

---

## 4. Ami nem kalibrálható (EyeQ / titkosított oldal)

- **Az észlelés maga: fényforrás, jármű és közvilágítás felismerése** – `0x298 b6` = 02/06/08/09 osztály, `b7` = változó intenzitás/távolság jellegű érték. Képfeldolgozási kimenet. A `b6/b7`-nek nincs kalibrációs megfelelője [V]. A b7 a fényforrás közeledtével egyesével csökken (1800: 08→03).
- **A 4,0 s-os sötét-megerősítés** (a szembejövő jármű utáni visszakapcsolás). Nem található a cal-ban (sem `4000`, sem 100×40 ms nem azonosítható AHB-mezőként) → EyeQ- vagy EXE-belső [V]. Az EXE-ben `ldi16 #4000` jelöltek vannak (`0x048F7C` stb.), de a szerepük nem igazolt [H]. **EXE-patch nem javasolt.**
- Az azonnali lekapcsolás észleléskor, és a nappal/éjjel (`b6=08` ↔ `09`) döntés.
- A **`F1FT-14F397-BE`** alkalmazás titkosított (entrópia 7,99). Statikusan csak az **AG** vonal kezelhető. Ha az autóban BE fut, a cal-kompatibilitást előbb UDS-sel ellenőrizni kell.
- A BCM-oldali AHB-engedélyezés (`HS 0x290 b3.2`) és a HCM-kapcsolás – ezek nem IPMA-funkciók.

---

## 5. Mellékes, de fontos lelet: LKA-patchek [B/V]

- Az LKA-rekordcsalád **12 rekordból** áll, nem 11-ből. A 12. rekord (`0x905F18`=30.0, `0x905F20`=40.0) **30/40 km/h**, a többi 50/60 [B].
- A 23 menetlogban az LKA a `0x0A5` (7,7) készenléti kódját **~32–40 km/h-tól** hagyja el, és **~29–30 km/h alatt** tér vissza készenlétbe [B]. Ez a 30/40-es rekordnak felel meg, nem a 60/50-esnek → **ez a rekord lehet az aktív** [V].
- Következmény: a meglévő `LKA20..50` patchek csak a `60.0`-kat írják át, ezért **ezen az autón valószínűleg hatástalanok** [V]. Lehet, hogy a 40 km/h-s LKA már gyárilag aktív.
- A README és a `35_ipma_ahb_aeb_cal.md` „A blokk = AHB” állítását érdemes javítani.

---

## 6. Kockázatok és ellenőrzőösszegek

- **Runtime:** a cal-betöltő (`0x15D94`) csak a magicet (`0xAA5AA555`), a szerkezetet és a határokat ellenőrzi; payload-CRC nincs (korábban igazolva) [B].
- **VBF:** a blokk-CRC16-CCITT (0xFFFF init) és a fájl-CRC32 újraszámolandó. A `calpatch_offset.py` ezt elvégzi, de **csak f32-re**; P3-hoz u16-írás kell [B].
- **A cal-fejléc CRC-mezője** (`cal+0x18` = `0x340BC6D9`, tartomány `0x902000–0x90840C`): az algoritmust nem sikerült azonosítani.
  - Kipróbálva, nem egyezett: CRC32, CRC32C és CRC-32/MPEG2 (init 0 és FFFFFFFF, final XOR-ral és anélkül), valamint 32 bites bájt- és szóösszeg, a `0x00…0x80` kezdő- és több végponttal.
  - A negáltja `0xCBF43926`, vagyis a CRC-32 szabványos „123456789” ellenőrző értéke → **helykitöltő lehet** [H].
  - Futásidőben nem ellenőrzik. **Flash-kor ellenőrizheti a fő bootloader** (`0x0–0x10000`, nincs meg) – ez ugyanaz a nyitott kockázat, mint az LKA-patcheknél [H].
- **Flashelés előtt:** UDS-sel ki kell olvasni és el kell menteni a gyári cal-t és EXE-t.
- **Egyszerre csak egy cal-VBF** (az LKA- és az AHB-módosítás ugyanazt a fájlt írja; ha mindkettő kell, egy fájlban kell őket egyesíteni).
- **Jogi és biztonsági kockázat:** alacsonyabb ON/OFF küszöbnél nő a vakítás esélye (lakott terület, gyalogosok). Az AHB-re ENSZ-EGB/R48 jóváhagyási követelmények vonatkoznak. Csak zárt tesztkörnyezetben, CAN-monitorozással próbáld ki.

---

## 7. Nyitott pontok

1. Melyik a 4×`6000` közül az ON-minősítési idő? További alacsony sebességű „sötét + 40 km/h-n átgyorsítás” mérés kell. Ugyanez dönt a 40+6 s és az 50+4 s illesztés között.
2. A 15/25, 12/40 és 10/40 sorok, valamint a 600/3000/250/500 ms-os időzítők szerepe. Talán városi vagy közvilágításos mód, vagy szélvédőtörlő/köd melletti tiltás [H].
3. Az EXE-ben a `0x298` összeállító rutinja és a cal-bázis + `0x5A08` hozzáférés igazolása M32R-disasszemblálással.
4. UDS: az aktív rekordindex (konfigurációs bájt) kiolvasása. Ez az AHB-re (3 rekord) és az LKA-ra (12 rekord) egyaránt kell.

---

## 8. M32R emulátorral igazolt frissítés (2026-11-29) [B]

Az elkészült Rust M32R (`M32192`) + FPU emulátorral (`tools/m32r_emu`, ~100 MIPS) élőben lefuttattuk a valós `F1FT-14F397-AG` EXE rutinokat a gyári `F1FT-14F398-AG` kalibráción és 12 valós éjszakai menetlogon (53 865 `HS 0x298` keret). Ez az alábbi korábbi feltételezéseket [V]/[H] **100%-osan tisztázta és felülírta [B]**:

1. **Az igazi AHB kalibrációs blokk a `Rec 27–29` (`0x9081B4 / 0x90827C / 0x908344`, 200 B) — NEM a `0x907610` B-blokk [B].**
   - `0x000AFD34` (`0x80BCC0`) és `0x000AFEE0` (`0x80C080..0x80C1DC`) közvetlenül a `Rec 27–29`-ből tölti be az AHB paramétereket:
     - `Rec +0x00` (`f32`): **`V_ON`** (`11.11 m/s = 40.0 km/h` a Rec 27/29-ben, `13.89 m/s = 50.0 km/h` a Rec 28-ban)
     - `Rec +0x04` (`f32`): **`V_OFF`** (`8.61 m/s = 31.0 km/h` a Rec 27/29-ben, `11.67 m/s = 42.0 km/h` a Rec 28-ban)
     - `Rec +0x0C` (`f32`): kanyarsugár ON-gátlás (`100.0 m`)
2. **A 4,0 s-os visszakapcsolási idő (`sötét-megerősítés`) 100%-ban kalibrálható [B]!**
   - A `Rec 27–29` tartalmazza mind a 3 érzékenységi profil visszakapcsolási idejét; az ECU alapértelmezett profilja (`0x00063534`) a **Profile 1 („Normal” = `0x80C108`)**:
     - **P0 (Slow):** `Rec +0xAC, +0xB0, +0xB8, +0xC0` = `6.0 s` (`5.0 s`) → `150 tick = 6.00 s`
     - **P1 (Normal — gyári alap):** `Rec +0x74, +0x78, +0x80, +0x88` = **`4.0 s`** → **`100 tick = 4.00 s`** (egyezik a 23 menetlog 3,98 s-os mérésével!)
     - **P2 (Fast):** `Rec +0x90, +0x94, +0x9C, +0xA4` = `3.0 s` → `75 tick = 3.00 s`
3. **Valóban VAN 2-lépcsős runtime `JAMCRC` ellenőrzés (`0x000AD1B4`) [B]!**
   - A korábbi `0x15D94` elemzés nem vette észre a `0x000AD1B4`-et, amely futásidőben ellenőrzi:
     1. minden betöltött rekord `JAMCRC-32` értékét a 30 elemű descriptor tábla `+8` mezője (`cal+0x74 + r*12 + 8`) ellen, és
     2. a fejléc `+0x1C` `JAMCRC-32` értékét (`cal[0x00..0x10] || cal[0x28..0x74] || cal[0x74..0x1DC]`) felett.
   - Eltérés esetén `DTC 0x0E08 = 1` hibát jelent és eldobja a kalibrációt (`rec27_29_ptr = 0`).
   - **Elavult fájlok eltávolítva [B]:** a korai `LKA20..50.VBF` fájlok (amelyek hibásan `rec+0x600 = L_max`-ot írtak és eredetileg nem frissítették a 2-lépcsős `JAMCRC`-t) eltávolításra kerültek a `patches/` mappából. Minden végleges kalibrációs VBF (`AHB_35_25_2s.VBF`, `LKA35_LCA35_HOLD12_AHB30_25_1p5s.VBF`, `LCA_BALANCED_REC5.VBF` és a kombinált VBF) **`39/39 PASS`** eredményű az élő `0x000AD1B4` rutinon (`tools/m32r_emu verify-matrix`).
4. **12 éjszakai CAN-log batch-validáció (53 865 keret = 35,9 perc, `batch-replay`) [B]:**
   - **Stock M32R vs. valós autó egyezés:** **`96,60%`** (3 log 100,0%-os egyezéssel: `1701`, `1727`, `1755`; a szembejövő/előző és 31 km/h-s átmenetek 0,00 s eltéréssel egyeznek).
   - **Összesített eredmények 4 profilra:**
     - **Stock (`40/31 km/h`, `4.0 s`):** `375.1 s` ON · `62` átmenet · `6` rövid (`<2 s`) felvillanás
     - **Konzervatív (`35/28 km/h`, `2.5 s`):** `428.5 s` ON (**`+53.4 s` / `+14.2%`**) · `71` átmenet · `5` rövid felvillanás
     - **Kiegyensúlyozott (`35/25 km/h`, `2.0 s`):** `446.0 s` ON (**`+70.9 s` / `+18.9%`**) · `71` átmenet · **`4` rövid felvillanás** *(ajánlott kompromisszum)*
     - **Gyors (`30/22 km/h`, `1.5 s`):** `464.8 s` ON (**`+89.6 s` / `+23.9%`**) · `75` átmenet · `4` rövid felvillanás
