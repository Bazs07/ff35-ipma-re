# WS7 — TI DM6437 C64x+ DSP (`F1FT-14F397-BE`) Mély Statikus Pipeline, HPI/DDR2 Térkép és Patch-Biztonsági Audit

> **Célpont:** `F1FT-14F397-BE` (Continental MFC / Ford Focus Mk3.5 IPMA, TI TMS320DM6437 C64x+ DSP, DSP/BIOS 5, Little-Endian)  
> **Forrásfájlok:** `dsp_re/dsp_full.dis`, `dsp_re/dsp.elf`, `dsp_re/strings.tsv`, `dsp_re/refs.tsv`, `extracted/F1FT-14F397-BE.dsp_inflated.bin`  
> **Előzmények:** `docs/IPMA_DSP_TELJES_ARCHITEKTURA.md`, `dsp_re/findings/WS1..WS6` (0 duplikált alapozás, kizárólag mélyítés és hiányzó láncszemek lezárása)  
> **Jelölések:** `[B]` = binárisból/disassembly-ból közvetlenül bizonyított; `[K]` = következtetés/megjegyzés.  
> **Elemző segédscriptek és dumpok:** `dsp_re/work/WS7/` (kizárólag read-only elemzés és statikus `T3.0` prototípus-verifikáció; semmilyen `.VBF` nem módosult).

---

## Vezetői összefoglaló (4 pillér legfontosabb `[B]` áttörései)

1. **Sávdetektor (`LDLaneTracker`) & `T3.2`/`T3.3` küszöbök:**
   - Az adaptív éldetektor/Canny küszöb (`0x81160D00`) **kizárólag ROM konstansokból** építkezik (nem HPI/M32R paraméterből): alap szorzó **`3.0f`** (`0x81160D54`), alsó korlát **`18`** (`ctx+0x6F4`, `0x81156E68`), amely **`9`-re feleződik** (`SHR 1`, `0x81161234`), ha `ctx+0x70C != 0`; követett sáv esetén dinamikus padló `trunc(3/8 * contrast)` (`0x81161340/58`, `0x81161484/B4`); felső plafon **`500`** (`ctx+0x6F8`, `0x81156FA0`).
   - Sávjel-szélesség korlátok: **`0.07 m .. 0.60 m`** (`0x81156E44..58`, Q10 `71..614` + `3/4..5/4` párosítási tolerancia `0x8115C224`); sávszélesség korlátok **`1.80 m .. 5.50 m`** (`0x81156EF8/6F18`, `0x8113E5B4`); szaggatott/záró osztályozó (`0x8112F12C`): arányküszöb **`0.70f`**, hiszterézis **`25.0 m`** (`0x8112F314`); konfidencia LUT **`0x81110040`** (`{0.0, 0.1, 0.6, 0.6, 1.0}`).
   - **Road-edge / padka (`MarkerType == 6` → output `7`):** A kimeneti csomagoló (`0x811E59A4`, `0x811E5A44`) ismeri a belső `6` → kimeneti `7` (Botts dots / road-edge / padka) kódolást, DE a normál `MarkerTypeDetermination` (`0x8112F12C`) csak `{0, 1, 2}` értékeket állít elő — a gyári kód **nem rendelkezik sávfestés-nélküli aszfalt/padka road-edge fallback-kel**. A `T3.3` hook a `0x811E5EB8` hívási ponton (4 regiszter-argumentum továbbítással!) a `*(const uint16_t* const*)0x8091BAEC` (`LaneDetectionInput::SetImage` `0x811EEF60` → `0x8091BAE8 + 4`) címről közvetlenül, 100%-osan determinisztikusan eléri az aktuális nyers képkockát.
2. **CCDC 7-pufferes gyűrű, szakadásmentes Frame Grabber pointer és HPI/DDR2 térkép:**
   - **WS3 korrekció `[B]`:** A CCDC nem 6, hanem **pontosan 7 darab** `752×480×2` (`0xB0400 = 721 920` B) DDR2 képkocka-puffert használ **`0x80000E00 .. 0x804D2A00`** között (`0x811C99F0..9B00`), 7 db 64 bájtos csomag-leíróval (`0x80000C08 .. 0x80000DC7`).
   - **Tore-free legfrissebb kész képkocka pointer `[B]`:** A `TSK_ccdc` egy 4 elemű (pinelt!) kész-képkocka FIFO-t vezet a **`0x80000100`** címen (`4 × 12 B`: `{FrameCnt, lines-1, pkt_ptr}`), a következő írási index a **`*(uint32_t*)0x80A57700`** (`DP[848]`). A legfrissebb befejezett képkocka: `slot = (*(0x80A57700) - 1) & 3` → `pkt = *(0x80000100 + slot*12 + 8)` → **`pixel_buf = *(pkt + 8)`** (4 képkockáig, ~264 ms-ig garantáltan pinelt, nem írja felül a DMA). Az aktív DMA írási buffer: `*(uint32_t*)0x80000B88` (`SDR_ADDR` `0x01C7042C`).
   - **AHB / IHC fényforrás-blobok `[B]`:** A DSP firmware **NEM tartalmaz AHB/IHC fényforrás-feldolgozást**! Mind a 19 db `0x3010` getter (`0x811E9070..93A0`, köztük a Provider 5 AHB `0x811E90D0` és Provider 9 Night Light `0x811E91C0`) **0 hivatkozású halott kód**; a DSP-n kizárólag **2 db** képfeldolgozó ROI pipeline létezik (`MHLaneROIdefine` + `TSR ROIDefine`), és a `0x2010` (`0x49C` B) egyetlen AHB blob mezőt sem szállít.
3. **`MT9V024` I2C / AEC / AGC (`R0x35`) DSP-oldali audit `[B]`:**
   - A DM6437 I2C perifériára (`0x01C21000`) **NULLA** hivatkozás van a teljes DSP image-ben. Az egyetlen soros busz a **McBSP0 (`0x01D00000`) + GPIO15**, amely JEDEC **SPI NOR Flash** driver (`0xAB/0x05/0x9F/0x0B`), kizárólag boot-kor hívva (`0x811FA540`).
   - Az Imager Control (`IC`) telemetria (`0x80A53B98`, `0x80A53B70`, State `0..2`, brightness, exp time `0..40000 µs`) **csak olvasásra** érkezik az M32R-től a `0x2008` üzenet `+0x1DC` / `+0x204` ofszetein (`0x811F5600`). Az `MT9V024` I2C és `R0x35` analóg gain (`0x0012`) vezérlés **100%-ban az M32R (`F1FT-14F397-AG`) oldalon van**.
4. **Szabad kódtér & `T3.0` DSP smoke-test byte-terv `[B]`:**
   - A `0x81221200 .. 0x813FFFFF` (~1,9 MB kódtér, Stage-1 loader `0x81400000` plafon alatt) és a `0x80A6A4A0 .. 0x80DFFFFF` (3,59 MB szabad DDR2 RAM) **0 kód-xref és 0 valós adat-pointer** mellett teljesen szabad.
   - **Kritikus cache-szabály:** `MAR128..159 = 1` miatt a teljes DDR2 cache-elt! Mivel az M32R HPI (és a Frame Grabber DFI `0x02`) megkerüli a DSP L1D/L2 cache-t, a `T3.0` smoke-test hooknak **kötelező** meghívnia a gyári **`BCACHE_wbInv(0x80A70000, 64, 1)`** (`0x8121BA10`, `A4=ptr, B4=len, A6=wait`) rutint a szignatúra kiírása után. A teljes, `cl6x`-szel fordított és ciklusra ellenőrzött **192 bájtos (`0xC0`)** `T3.0` hook és a 4 bájtos `CALLP.S2` patch (`0x811E5EB8`: `0x1FFECE92` → `0x10766C12`) az 5. fejezetben található.

---

## 1. Pillér — Sávdetektor (`LDLaneTracker` / `LaneDetection`) küszöbök, szűrők és `T3.3` Útszél-fallback

### 1.1. Adaptív kontraszt- és Canny-éldetektor küszöbök (`0x81160D00 .. 0x8116150C`, `LaneDetectionAlgoFeatures.cpp`)

A sávdetektor fő jellemző-kinyerője a `0x81160D00` függvényben számítja ki az adaptív éldetektálási küszöböket a `ctx` (`0x8081F298`, globális `LD` algoritmus-kontextus) mezőibe, majd a `0x81161F80` Canny / élkereső ezekből a 4 aktív slotból (`ctx+0x6DC .. ctx+0x6E8`) dolgozik (`0x81162168/70`).

**Bizonyított számítási lánc (`[B]`):**

| Lépés | C64x+ cím | Disassembly / képlet | Konkrét érték / jelentés |
|---|---|---|---|
| Ablaklépés | `0x81160D08/18` | `MVK 0xffffcccd; MVKH 0x3ecc0000` | **`0.4f`** (ablak léptetési tényező) |
| Energia-alapú előküszöb | `0x81160D54`, `0x811611AC..D0` | `MVKH.S2 0x40400000, B10` → `MPYSP(3.0f, sqrt(E_min_of_max))` (seed `0xFE01 = 65025`) | **`3.0f * sqrt(E)`** — a `T3.2` fő érzékenységi szorzója egyetlen 32 bites utasításban (`0x81160D54`, infl. bin ofszet **`0x5B464`**, szó: `0x0520206A`) |
| Alsó padló (`min_thresh`) | `0x811611FC..1244`, init: `0x81156E68/EB8/ECC` | `LDW *(ctx+0x6F4)`; ha `*(ctx+0x70C) != 0` → `SHR 1` (`0x81161234`) | **ROM alapérték = `18` (`0x0012`)** (`ctx+0x6F4`). Ha `ctx+0x70C != 0` (alacsony fényerő / sötét mód flag, írók: `0x8114DD8C` set=1, `0x8114DE94` clear=0, `0x811588EC` init=0), feleződik **`9`-re**! |
| Követett sáv dinamikus padló | `0x81161248..14C0` | Ha `*(ctx+0x6DD48)` ∈ `{1,2,3}` (bal) / `{1,2,4}` (jobb): `floor = trunc((3 * contrast) / 8)` (`MPYLI 3` + `SHR 3` @ `0x81161340/58`, `0x81161484/B4`), forrás `track + 0x4C9AC` (stride `0x36D0`) | Ha már van követett sáv, az adott oldal küszöbpárja (`+0x6DC/+0x6E4` bal, `+0x6E0/+0x6E8` jobb) legalább a track kontrasztjának **37,5%-a (`3/8`)** lesz. |
| Felső plafon (`max_thresh`) | `0x811614C4..14EC`, init: `0x81156FA0..717C` | `LDW *(ctx+0x6F8)` → clamp `min(thresh, max_thresh)` | **ROM alapérték = `500` (`0x01F4`)** (`ctx+0x6F8`). |

```asm
; 0x81160D54 — Canny/edge adaptív szorzó (3.0f) — T3.2 célpont
81160d54   0520206a ||        MVKH.S2       0x40400000,B10    ; B10 = 3.0f (IEEE-754)
...
; 0x81161224..0x81161240 — Alsó küszöb (18, ill. 9 ha ctx+0x70C != 0)
81161234   c1902da0    [ A0]  SHR.S1        A4,0x1,A3         ; ha *(ctx+0x70C)!=0: min_thresh >>= 1 (18 -> 9)
```

> **Kritikus megállapítás (`[B]`):** A `ctx+0x6F4` (`18`), `ctx+0x6F8` (`500`), a `3.0f` szorzó és az összes alábbi geometriai küszöb **ROM-ból, közvetlenül a `LaneDetectionAlgoInit` (`0x811554CC` / `0x81156D00..0x81157600`) kódból inicializálódik** — az M32R `0x3010` paraméter-táblából ezek **nem** felülírhatók (a `0x3010` getterek halottak, lásd 2.4. pont).

### 1.2. Sávjel-szélesség (`mark-width`), sávszélesség, szaggatott/záró és konfidencia küszöbök (`[B]`)

| Paraméter | Függvény / C64x+ cím | ROM érték (IEEE-754 / Q10 / int) | Cél `ctx` / track ofszet & szerep |
|---|---|---|---|
| **Min. festéksáv-szélesség** | `0x81156E48/58` (`LDAlgoInit`) | **`0.07f`** (`0x3D8F5C29`) / Q10 **`71`** | `ctx+0x85C` (f32), `ctx+0x864` (Q10) — ennél keskenyebb élpár elutasítva |
| **Max. festéksáv-szélesség** | `0x81156E44/50` (`LDAlgoInit`) | **`0.60f`** (`0x3F19999A`) / Q10 **`614`** | `ctx+0x860` (f32), `ctx+0x868` (Q10) — ennél szélesebb sávjel elutasítva |
| **Élpár szélesség-tolerancia** | `0x8115C224` (`FindBounds`) | **`3/4 .. 5/4`** (0,75× .. 1,25×) | Pozitív–negatív élpár szélességének szűrése a várt projekcióhoz képest |
| **Min. / Max. forgalmi sávszélesség** | `0x81156F18` / `0x81156EF8`, `0x8113E5B4` (`UpdateLane`) | **`1.80f`** (`0x3FE66666`) / **`5.50f`** (`0x40B00000`) | Sávpár-validáció: `1.80 m ≤ W_lane ≤ 5.50 m` |
| **Előretekintési távolság-határok** | `0x81156D28..721C` (`LDAlgoInit`) | **`15.0f`**, **`24.0f`**, **`150.0f`**, **`100.0f`** (`ctx+0x8C4`), **`25.0f`** (`ctx+0x930`) | Lookahead ROI / track érvényességi zónák (m) |
| **Szaggatott vs. záróvonal arány** | `0x8112F12C..F608` (`MarkerTypeDetermination`, `LaneDetectionAlgoTLB.cpp`) | **`0.70f`** (`0x3F333333` @ `0x8112F1C4..FC`), **`0.90f`** (`0x3F666666` @ `0x8112F410/1C`), **`3.0 m`** (`0x0C00` Q10 @ `0x8112F168`) | 7 track (`ctx+0x4B178`, stride `0x36D0`): ha `track+0x4CE28 != 0` → jelölt `1` (SOLID); különben `track+0x4CF4C > 0.70f` → jelölt `0` (DASHED), `<= 0.70f` → jelölt `2` (UNKNOWN). |
| **Szaggatott/záró átváltási hiszterézis** | `0x8112F2BC..F5C0` (`MarkerTypeDetermination`) | **`25.0f` m** (`0x41C80000` @ `0x8112F314`) | `track+0x1DDC/1DE0/1DE4` integrálja `v * dt` (`ctx+0xA84 * ctx+0xA88`); **`25.0 m`** megtett út után vált `track+0x1810` (`MarkerType`). |
| **Konfidencia alap-LUT** | `0x8114708C..7C00` (`ConfidenceCalculation`), LUT @ **`0x81110040`** | **`{0.0f, 0.1f, 0.6f, 0.6f, 1.0f}`** (5 × f32) | A track állapot (`track+0x4C98C`, `0..4`) indexeli a ROM LUT-ot (`0x81110040`). |
| **Konfidencia távolság-skálázás** | `0x811471B0..7238` (`ConfidenceCalculation`) | `0.60f + 0.40f * (d / 10.0f)`, clamp **`[0.59, 1.0]`** (`0x3FE2E147AE147AE1` double) | Rövid előretekintési távolság büntetése a végső `conf` (`0x80A52610[8]/[9]`) értékben. |

### 1.3. Hogyan kezeli (vagy utasítja el) a gyári kód az útszélt / padkát / szalagkorlátot (`MarkerType == 6` → `7`)?

A kimeneti csomagoló (`0x811E5514`, konkrétan **`0x811E5980 .. 0x811E5AB4`**) a belső `MarkerType` (`B15[54]` bal, `B15[53]` jobb; getterek: `0x811D6D8C` és `0x811D7014`) alapján írja a `0x80A52610` szavakat (`word 28 / +0x70` bal típus, `word 29 / +0x74` jobb típus):

| Belső `MarkerType` | Sávjel-szám (`B4`) | Kimeneti kód (`0x80A52610[28]/[29]`) | C64x+ bizonyíték | Jelentés |
|---|---|---|---|---|
| `0` (Dashed) | `< 2` | **`1`** | `0x811E5A00` (`MVK 1, B3`) | Szaggatott (egyszeres) |
| `0` (Dashed) | `>= 2` | **`5`** vagy **`6`** | `0x811E598C/98`, `0x811E5A28/2C` | Kettős (szaggatott–záró / szaggatott–szaggatott) |
| `1` (Solid) | `< 2` | **`2`** | `0x811E59A6`, `0x811E5A46` | Záróvonal (egyszeres) |
| `1` (Solid) | `>= 2` | **`3`** vagy **`4`** | `0x811E59CC/D4`, `0x811E5A68/70` | Kettős (záró–záró / záró–szaggatott) |
| **`6`** | bármi | **`7`** | **`0x811E59A4/B0`**, **`0x811E5A44/50`** (`CMPEQ 6, B0` → `MVK 7, B3`) | **Botts dots / padka / road-edge** |
| Egyéb | — | **`2`** (alapértelmezett) | `0x811E59D8`, `0x811E5A74` | Fallback záróvonal |
| Hiányzó oldal (egyoldalas követés) | — | **`9`** | `0x811E59F4/F8`, `0x811E5AAA/B4` | Virtuális (kiszámított) párja |

**Miért nem működik a gyári kód festetlen útszélen (`[B]`):**
1. A **`MarkerTypeDetermination` (`0x8112F12C`) kizárólag `{0, 1, 2}` értékeket ír** `track+0x1810`-be — soha nem generál `6`-ot!
2. A **`FindBounds` (`0x8115C224`)** kizárólag **pozitív–negatív élpárokat** fogad el `[0.07 m, 0.60 m]` szélesség-ablakban (festett világos sávjel sötét aszfalton). Egy egyoldalú aszfalt–padka / aszfalt–fű átmenetnek (monoton lépcsőélnek) nincs lezáró ellenkező irányú éle `0.07..0.60 m`-en belül, így már az élpár-szűrőn kiesik.
3. A **`6`** enum értéket a `LDLaneTracker` / `UpdateLane` (`0x8113DAA8`) és `FDLAlgo` (`0x8116C8CC`, `*+B0[17] == 6`) csak speciális Botts-dot / állapot-átmenet ágakon kezeli, nem általános aszfalt–padka éldetektorként.

### 1.4. A `T3.3` Road-Edge Fallback Hook (`work/WS6/t33_hook_proto.out`) pontos beillesztési és biztonsági specifikációja

A `0x811E5E40` (LD keretfüggvény) a `LD_Step` (`0x811AE940`) sikeres futása (`A10 == 0`) után hívja a kimeneti csomagolót (`0x811E5514`):

```asm
; 0x811E5E40 -> 0x811E5EB0..0x811E5EC8 (infl. bin ofszet 0xE05C0..0xE05D8)
811e5ea8       4646 ||        MV.L1         A4,A10         ; A10 = LD_Step() visszatérési kód
811e5eaa       0506           MV.L1         A10,A0
811e5eac   c0108120    [ A0]  BNOP.S1       0x811e5ec0,4   ; ha LD_Step != 0 -> skip packer
811e5eb0       8786           MV.L1         A15,A4         ; arg0 = out_ptr (0x80A52610)
811e5eb2       8587 ||        MV.L2         B11,B4         ; arg1
811e5eb4       d68e ||        MV.S1X        B13,A6         ; arg2
811e5eb6       d50f ||        MV.S2X        A10,B6         ; arg3 (= 0)
811e5eb8   1ffece92           CALLP.S2      0x811e5514,B3  ; <--- HOOK PONT (patch: 0x10766C12 -> 0x81221200)
811e5ec0   1035f811           CALLP.S1      0x81200e80,A3  ; epilógus
811e5ec4   07bd005b ||        ADD.L2        8,B15,B15
811e5ec8   02280fd8 ||        MV.L1         A10,A4         ; return LD_Step status
```

**Új `[B]` felfedezés a tiszta C-ből elérhető `raw_img_ptr`-hez:**  
A `0x811AE940` (`LD_Step`) rögtön az elején (`0x811AEA10..4C`) meghívja a `LaneDetectionInput::SetImage(0x8091BAE8, raw_img_ptr, ...)` (`0x811EEF60`) metódust. A `0x811EEF60` disassemblije bizonyítja:
```asm
811eef68       6256 ||        MV.D1         A4,A3          ; A3 = this = 0x8091BAE8
811eef6a       a247 ||        MV.L2         B4,B5          ; B5 = raw_img_ptr
...
811ef040   028c2276           STW.D1T2      B5,*+A3[1]     ; *(uint32_t*)0x8091BAEC = raw_img_ptr !
```
Ezzel a `T3.3` C hook **nem függ** `A11` vagy stack-ofszet trükköktől: egyszerűen `const uint16_t *img = *(const uint16_t * const *)0x8091BAEC;` utasítással olvassa az aktuális 752×480 16-bpp (12-bit valid) nyers képkockát!

**Kötelező `T3.3` biztonsági korlátok (hard guardrails):**
1. **4-argumentumos ABI továbbítás (`[B]`):** A hooknak kötelezően `(uint32_t a4, uint32_t b4, uint32_t a6, uint32_t b6)` szignatúrával kell indulnia és először érintetlenül meghívnia a `0x811E5514(a4, b4, a6, b6)` gyári packert.
2. **Szigorúan passzív, csak hiányzó oldalon aktív:** A `T3.3` kizárólag akkor nyúlhat a `0x80A52610` kimenethez, ha a gyári sávdetektor az adott oldalt **nem** találta meg (`conf == 0` / `type == 0` vagy `9`), és **soha** nem írhat felül gyárilag detektált festett sávot.
3. **Konfidencia-plafon és típusjelölés:** A road-edge fallback kimeneti típusa **`7`** (`0x80A52610[28]` bal / `[29]` jobb), konfidenciája legfeljebb **`0.60f`–`0.70f`** (a gyári `1.0f` alatt), hogy az M32R LKA/LDW arbitration minden esetben a valódi festett vonalat részesítse előnyben.
4. **Geometriai és sebesség-gate:** Csak `1.80 m ≤ W_lane ≤ 4.50 m` (aszfalt-szélesség korlát), `|c0| ≤ 2.2 m`, `|c1| ≤ 0.15 rad`, `|c2| ≤ 0.004 1/m` (`R ≥ 250 m`) mellett engedélyezett; `c3 = 0.0f`; `v_ego` ellenőrizhető `*(float*)(0x8081F298 + 0xA84)` (`ctx+0xA84`) mezőből (`v ≥ 15 m/s` ≈ 54 km/h, LKA működési küszöb alatt inaktív).
5. **CPU-idő és stack keret:** A `TSK_LD` 15 Hz-es (~66,7 ms) periódusban fut a TSR-rel osztozva; a `T3.3` ROI-vizsgálatának (pl. 8–12 vízszintes sor 2-es vagy 4-es alulmintavételezéssel, `y ∈ [260..420]`) **`< 2 ms`** alatt és **`< 512 B`** stack-igénnyel kell lefutnia, dinamikus allokáció nélkül.
6. **Validációs ellenőrzés:** A nyers pointerre mindig legyen `0x80000E00 <= img < 0x804D2A00` tartomány-ellenőrzés (`[B]` CCDC ring határok).

---

## 2. Pillér — DSP ↔ M32R HPI / DDR2 / L2 megosztott adatstruktúrák teljes térképe

### 2.1. CCDC nyers képkocka pufferek — **7-pufferes gyűrű (`[B]`, WS3 pontosítás!)**

A VPFE/CCDC feladat (`TSK_ccdc`, init `0x811C99E0..0x811C9B00`, driver `0x811D2340..0x811D2BC0`, VPFE regiszter-bázis `0x01C70400`) **pontosan 7 db** összefüggő DDR2 képkocka-puffert inicializál (`0x811C9A30..9AF0`), mindegyiket `0x80`-nal tölti ki (`0x811FF2C0`) és `BCACHE_wbInv` (`0x8121BA10`, `A6=1`) hívással üríti:

- **Képkocka-méret (`[B]`):** `752 × 480 × 2 B = 721 920 B = 0x000B0400` B (16-bpp raw pixel, 12-bit aktív adat).
- **Teljes CCDC video-buffer tartomány:** **`0x80000E00 .. 0x804D29FF`** (`7 × 0xB0400 = 0x4D1C00 = 5 053 440 B ≈ 4,82 MiB`).
- **7 db csomag-leíró struktúra (`0x40` = 64 B / elem):** **`0x80000C08 .. 0x80000DC7`**.

| Slot # | Csomag-leíró (`pkt_ptr`) | DDR2 pixel-puffer (`*(pkt + 0x08)`) | Végcím (excl.) |
|---|---|---|---|
| 0 | `0x80000C08` | **`0x80000E00`** | `0x800B1200` |
| 1 | `0x80000C48` | **`0x800B1200`** | `0x80161600` |
| 2 | `0x80000C88` | **`0x80161600`** | `0x80211A00` |
| 3 | `0x80000CC8` | **`0x80211A00`** | `0x802C1E00` |
| 4 | `0x80000D08` | **`0x802C1E00`** | `0x80372200` |
| 5 | `0x80000D48` | **`0x80372200`** | `0x80422600` |
| 6 | `0x80000D88` | **`0x80422600`** | `0x804D2A00` |

**Csomag-leíró (`0x40` B) kulcsmezői (`[B]`, `0x811C9A30..9B00`, `0x811CAB10..CAC60`, `0x811D25B0..610`):**

| Ofszet | Szó | Jelentés |
|---|---|---|
| `+0x08` | `pkt[2]` | **DDR2 pixel-puffer báziscím** (`0x80000E00 + i * 0xB0400`) |
| `+0x20` | `pkt[8]` | `FrameCnt` (monoton képkocka-számláló) |
| `+0x28` | `pkt[10]` | `lines_captured` (CCDC által rögzített sorok száma) |
| `+0x2C` | `pkt[11]` | **Algo refcount** (`> 0` amíg LD/TSR dolgozik rajta) |
| `+0x30` | `pkt[12]` | `owned_by_ccdc` (1 = a CCDC DMA sorában van) |
| `+0x34` | `pkt[13]` | `lastptr` flag |
| `+0x38` | `pkt[14]` | Időbélyeg (`timestamp`) |
| `+0x3C` | `pkt[15]` | **`pinned_in_fifo`** (1 = benne van a 4-elemes kész-képkocka FIFO-ban!) |

**CCDC csatorna-objektum (`chanp = 0x80000B64`, `[B]`):**
- **`*(uint32_t*)0x80000B78`** (`chanp+0x14`): globális CCDC frame counter.
- **`*(uint32_t*)0x80000B88`** (`chanp+0x24`): **`chanp->frameInUse`**, az éppen DMA-val írt csomag/puffer pointere — a `0x811D25C8` közvetlenül azelőtt írja ide, hogy a `0x811D25D4` beírná a pixel-címet a **`SDR_ADDR` (`0x01C7042C`)** hardver-regiszterbe!

#### ARANYAT ÉRŐ FELFEDEZÉS — Tore-Free legfrissebb kész képkocka pointer a Frame Grabberhez (`[B]`)

A `TSK_ccdc` (`0x811CAB20 .. 0x811CAB74`) minden befejezett képkockát betesz egy **4 elemű, pinelt kész-képkocka FIFO-ba a `0x80000100` DDR2 címen**:

- **FIFO tömb:** **`0x80000100 .. 0x8000012F`** (`4 × 12 B` = 48 B; slotok: `0x80000100`, `0x8000010C`, `0x80000118`, `0x80000124`).
  - `+0x00`: `u32 FrameCnt`
  - `+0x04`: `u32 lines_minus_1` (normál esetben `479` = `0x1DF`)
  - `+0x08`: `u32 pkt_ptr` (egyik a 7 db `0x80000C08..0x80000D88` leíróból)
- **Következő írási index (`0..3`):** **`*(uint32_t*)0x80A57700`** (`DP[848]`, `0x811CAB58..64` lépteti `(idx + 1) & 3`-mal).
- **Pinelési garancia (`0x811CABF8 .. 0x811CAC28`):** A `TSK_ccdc` kizárólag olyan csomagot ad vissza a CCDC DMA-nak, amelynél **`pkt[11] <= 0 && pkt[12] == 0 && pkt[15] == 0`**. A 4 FIFO-slotban lévő csomagok `pkt[15] == 1` miatt **4 teljes képkockán át (~264 ms @ 15 Hz) garantáltan védettek a DMA felülírástól!**

**Tore-free kiolvasási algoritmus M32R / DFI `0x02` Frame Grabber számára:**
1. Olvasd ki: `next_idx = *(uint32_t*)0x80A57700 & 3`.
2. Legfrissebb **befejezett** slot: `slot = (next_idx - 1) & 3`.
3. Olvasd ki a 12 bájtos bejegyzést a `0x80000100 + slot * 12` címről → `pkt_ptr = *(uint32_t*)(0x80000100 + slot*12 + 8)`.
4. Olvasd ki a pixel-puffer címét: **`buf_addr = *(uint32_t*)(pkt_ptr + 0x08)`** (ellenőrzés: `0x80000E00 <= buf_addr <= 0x80422600` és `(buf_addr - 0x80000E00) % 0xB0400 == 0`).
5. **Fontos időzítési korlát (`[K]`):** Bár a `buf_addr` azonnal szakadásmentes és ~264 ms-ig nem íródik felül, egy teljes `721 920 B` CAN UDS/DFI dump több másodpercig tart, ami alatt a 7-es gyűrű körbeér (~466 ms). Valódi 100%-osan szakadásmentes teljes frame mentéshez (a) a DSP-n egy parancsra másolni kell a `buf_addr` tartalmát a szabad **`0x80B00000`** DDR2 területre (`722 KB`, < 3 ms EDMA/CPU), VAGY (b) ideiglenesen növelni/pinelni kell a kiválasztott `pkt[11]` refcountját (a maradék 6 pufferrel a CCDC közben zavartalanul futhat — figyelni kell a DSP cache koherenciára!).

### 2.2. HPI MSGQ transzport és L2 SRAM boot-kézfogás (`[B]`)

| Cím | Régió | Függvény / hivatkozás | Tartalom és szerep |
|---|---|---|---|
| **`0x10800000`** | L2 SRAM | `0x811FCAD4`, `0x811FCB00..8E` | M32R↔DSP boot kézfogás parancsszó (`0x01010101`, `0x02020202`, `0x04040404`) |
| **`0x10800004`** | L2 SRAM | `0x811FCB68..8E` | DSP ready magic **`0x12345670`**, M32R ack **`0x12345678`** |
| **`0x10800008`** | L2 SRAM | `0x811FCB14` | Kézfogás státusz (init = `0`) |
| **`0x1080000C`** | L2 SRAM | `0x811FCB18` → `0x811FB954` | DSP → M32R átadott **TX leírógyűrű pointer** (`*(0x800000D8)`) |
| **`0x10800010`** | L2 SRAM | `0x811FCB24` → `0x811FB954` | DSP → M32R átadott **RX leírógyűrű pointer** (`*(0x800000DC)`) |
| **`0x10800014/18`** | L2 SRAM | `0x811FCAC0..D2` | M32R konfigurációs/státusz szavak |
| **`0x10807C04`** | L2 SRAM | `0x811F4CA8..D0` | HPI interrupt jelzőzászló (`HPICTL` **`0x01C67830`** `DSPINT=4` írással párban) |
| **`0x800000D0`** | DDR2 | `0x811F4AD8..E80`, `0x811FB954` | HPI MSGQ transzport objektum: `[2]` (`+0x08`) = TX gyűrű (`4 × 0x80 B`), `[3]` (`+0x0C`) = RX gyűrű (`4 × 0x80 B`), `[4]/[5]` = TX head/tail, `[6]/[7]` = RX head/tail. Leíró mezők: `[0]=buf`, `[1]=len`, `[2]=meta`, `[3]=state` (`1=free, 2=ready, 4=ack, 8=alloc_req, 0x10=alloc_ok`). |

**DSP/BIOS `BCACHE` rutinok (minden HPI és CCDC buffer-átadásnál használva, `[B]`):**
- **`0x8121BA10` — `BCACHE_wbInv(void *blockPtr [A4], uint32_t byteCnt [B4], uint32_t wait [A6])`** → `B6 = 0x01844010` (`L2WIBAR`) → `_BCACHE_block` (`0x8121B8A0`).
- **`0x8121BA24` — `BCACHE_wb(A4, B4, A6)`** → `B6 = 0x01844000` (`L2WBAR`) → `_BCACHE_block` (`0x8121B8A0`).
- **`0x8121BA34` — `BCACHE_inv(A4, B4, A6)`** → `B6 = 0x01844018` (`L2IBAR`) → `_BCACHE_block` (`0x8121B8A0`).
- **`0x8121C324` — `BCACHE_setMar`** / **`0x8121C3F4` — `BCACHE_getMar`**: `0x01848000` (`MAR0..255`). A boot init `MAR128..159 = 1`-et állít be, tehát a **teljes DDR2 (`0x80000000..0x9FFFFFFF`) cache-elt**!

### 2.3. DSP → M32R eredmény-struktúrák (Sávpolinomok, `LDObstacleTracker`, TSR táblák)

A DSP kimeneteit a `0x2010` (`0x49C = 1180 B`) HPI MSGQ válaszüzenet csomagolja össze (WS4/WS5-ben igazolt keret). Alább a mélyített belső staging-térkép:

| Modul | DDR2 Staging cím | Méret | Fő író / olvasó | Részletes struktúra (`[B]`) |
|---|---|---|---|---|
| **Lane Detection (`LD`)** | **`0x80A52610`** | `42 × u32` (`0xA8` B) | Író: `0x811E5514` (`0x811E5EB8` hívja); Olvasó: `0x2010` packer (`0x811F5B80`) | `[0]` valid, `[1..3]` timestamp/frame, `[4..7]` bal/jobb `c0..c3` vagy kombinált polinom-együtthatók (WS4 teljes mezőtábla!), `[8]/[9]` bal/jobb konfidencia (`0x8114708C`), `[19]` extra státusz (`0x811E5AC0`), `[24]/[25]` left/right valid (`1`), `[26]` (`B15[102]`), `[27]` (`A11`), **`[28]` (`+0x70`) bal vonaltípus**, **`[29]` (`+0x74`) jobb vonaltípus** (`1..7, 9`). |
| **`LDObstacleTracker`** | Belső `ctx` (`0x8081F298`) | `ctx+0x4B19C`, `ctx+0x4C8EC` (stride `0x36D0`) | `0x811161A4` / `0x81176F54` | **`[B]` NEM exportálódik az M32R-re!** Kizárólag a sávdetektor belső élmaszkolására szolgál (elöl haladó járművek szélének kizárása a sávjel-keresésből). `0x80A52610`-be és `0x2010`-be **0 mező** kerül belőle. |
| **TSR (Sign Recognition)** | **`0x80A52B3C`** (valid flag: **`0x80A52EA8`**) | `219 × u32` = `0x36C` B (`4 B count + 8 × 0x6C B`) | Építő: `0x811B4FD8` (→ `0x8081E820`), utófeldolgozó: `0x811B35A0`, másoló: `0x811BDCC0` → `0x80A52B3C` | `0x80A52B3C[0]` = észlelt táblák száma (`0..8`, cap: `CMPGT 8, A3` @ `0x811B50E0`). Minden táblarekord **`0x6C` (108 B = 27 szó)** (base `B10`): `[0]` tábla ID/osztály (`0x811B52C8`), `[1]` típus/valid flag (`0x811B52D4`, `0x811B366C` írhat `3`-at), `[2]` státusz/attribútum bitmaszk (bit 4, 5, 6, 7, 9 kezelve `0x811B5336/38`, `0x811B58C8`, `0x811B3610`, `0x811B36F8`), `[3]` kiegészítő flag (`0x811B58AC`), `[4..7]` 4 db konvertált koordináta/bounding-box érték (`0x8121EFE0` float→int / konverzió @ `0x811B580C..38`), `[8]` tábla-metrika (`0x811B52E0`, `0x811B3644` → `0x811F0D00`), `[11]` (`0x811B5300`), `[12]` (`0x811B5364`, `0x811D3760`), `[15]` (`0x811B5390`, `0x811D39A0`), `[23]` (`0x811B57C4`), `[26]` (`0x811B52EC`). |
| **TSR kiegészítő blokkok** | **`0x80A52EAC`** (3w), **`0x80A52EBC`** (7w), **`0x80A52EDC`** (7w) | `17 × u32` (`68 B`) | `0x811B35A0` (`A13` kimenet @ `0x811B3850..94`, `0x811B38D4`) → `0x811BDCC0` | Globális TSR kontextus-státusz (pl. ország/autópálya/időjárás állapot-gépek, `[0]`, `[3]`, `[4]`, `[5..6]` NDW, `[7]`). |

### 2.4. AHB / IHC fényforrás-blobok — `[B]` BIZONYÍTOTTAN HIÁNYZIK A DSP-RŐL

A teljes DSP bináris szisztematikus auditja egyértelműen kizárta az AHB/IHC fényforrás-detektor jelenlétét ebben a firmware-ben:
1. **Halott `0x3010` getterek (`[B]`):** A `0x811E8C10..0x811E8EE0` paraméter-setter tábla (`0x8110CE60`, 19 provider, köztük Provider 5 = AHB `0x80A528F4` és Provider 9 = Night Light `0x80A527F0`) fogadja az M32R `0x3010` üzeneteit kompatibilitási okból, **DE a hozzájuk tartozó mind a 19 getter (`0x811E9070..0x811E93A0`, köztük `0x811E90D0` és `0x811E91C0`) pontosan 0 közvetlen hívóval és 0 függvény-pointer hivatkozással rendelkezik** a teljes `dsp_full.dis`-ben és az összes adatszekcióban!
2. **Csak 2 db ROI vision pipeline létezik (`[B]`):** A `TSK_ccdc` és az összes ROI-ütemező kizárólag két képfeldolgozó algoritmust hív meg:
   - **Lane Detection:** `MHLaneROIdefine` (`0x811E33C0`) → `0x811E5E40` → `0x811AE940`.
   - **Sign Recognition (TSR):** `ROIDefine` (`0x811FE454`, objektum `0x804D2A18`) → `0x811B4FD8` / `0x811B35A0`.
3. **`0x2010` payload (`[B]`):** A `0x49C` (1180 B) méretű `0x2010` üzenetben **0 bájt** van fenntartva AHB/IHC fényforrás-bloboknak (x, y, szélesség, intenzitás, szín). Ha a járműben AHB létezik (vagy másik hardware/SW variánsban aktív), az ebben a `F1FT-14F397-BE` DSP image-ben **nincs befordítva** (vagy a külső/M32R oldal kezeli).

---

## 3. Pillér — `MT9V024` szenzor I2C / AEC / AGC (`R0x35`) DSP-oldali ellenőrzés

### 3.1. Periféria-audit a DM6437 DSP-n (`[B]`)

A teljes `dsp_full.dis`, `refs.tsv` és a nyers adatszekciók vizsgálata a DM6437 periféria-tartományaira (`0x01C00000 .. 0x01D1FFFF`):

| DM6437 periféria | Báziscím | DSP hivatkozások száma | Valós szerep `[B]` |
|---|---|---|---|
| **I2C0** (`ICMDR`, `ICDXR`, `ICSAR`, stb.) | **`0x01C21000`** | **0 (NULLA!)** | **A DSP NEM használja az I2C buszt!** |
| UART0 / UART1 | `0x01C20000`, `0x01C20400` | Aktív (boot/diag) | Konzol/debug UART |
| Timer0 | `0x01C21400` | Aktív | DSP/BIOS `CLK` tick |
| VPFE / CCDC | `0x01C70400` | Aktív (`0x811D2340..BC0`) | `MT9V024` párhuzamos videó-bemenet DMA (`SDR_ADDR = 0x01C7042C`) |
| HPI / System Module | `0x01C67830`, `0x01C40000` | Aktív | M32R HPI host interfész & `DSPINT` |
| **McBSP0 + GPIO15** | `0x01D00000` (`0x80A569A4`), `0x01C67018/1C` | `0x811F2164..0x811F3614` | **JEDEC SPI NOR Flash driver** (`0xAB` RES, `0x05` RDSR, `0x9F` RDID, `0x0B` Fast Read), egyszer hívva boot-kor (`0x811FA540` → eredmény `DP[1046] = 0x80A57A18`). **NEM kamera-busz!** |

### 3.2. Honnan jönnek az `IC` (Imager Control) adatok a DSP-be? (`[B]`)

A `strings.tsv`-ben látható `IC state`, `IC brightness`, `IC exp time` jelnevek (a `0x811BF192..258` szignál-monitor 10..16. sorai) **NEM DSP-oldali vezérlésből származnak**, hanem **csak olvasásra érkeznek az M32R-től** minden képkockán a `0x2008` HPI üzenetben:

- **`0x811F5600` (`0x2008` unpacker):**
  - `0x811F56B4`: a `0x2008` payload **`+0x1DC`** ofszetjéről 40 bájtot másol `0x811F7D50` → **`0x80A53B98`** (IC struktúra #1).
  - `0x811F56C8`: a `0x2008` payload **`+0x204`** ofszetjéről 40 bájtot másol `0x811F7D10` → **`0x80A53B70`** (IC struktúra #2).
- **Fogyasztók (`0x811F7EE0` / `0x811F7F18` gettereken át):**
  - **Szignál-monitor (`0x811BF192..258`, 10–16. sor):**
    - `IC state`: tartomány `[0 .. 2]` (ez az M32R-en futó State 0 / 1 / 2 AEC/AGC állapot!)
    - `IC act char`: `[0 .. 1]`
    - `IC brightness`: `[0 .. 10^9]`
    - `IC curr bin`: `[0 .. 2000]`
    - `IC exp time`: `[0 .. 40000 µs]`, default `10000`
    - `IC frame num`, `IC ovr alg id`
  - **`TSK_ccdc` (`0x811C9C48`):** kizárólag egy diagnosztikai sáv-átlag fényerőt számol ki a nyers képkockából (`0x80000178`).

**Végleges ítélet (`[B]`):** Az `MT9V024` szenzor I2C vezérlése, a State 0/1/2 AEC/AGC táblák és az `R0x35` analóg gain (`0x0012` / max gain clamp) **100%-ban az M32R host (`F1FT-14F397-AG`) firmware-ben találhatók** — a DM6437 DSP-n ehhez nem szabad és nem is lehet módosítási pontot keresni.

---

## 4. Pillér — Szabad kódtér (`code cave`), RAM-biztonság és a `T3.0` DSP Smoke-Test byte-terve

### 4.1. Szabad memória-tartományok hivatkozás-mentességi auditja (`[B]`)

A teljes `dsp_full.dis`, `refs.tsv`, a 17 boot-szekció és az összes adatszekció 32 bites pointer-vizsgálata alapján (a Sec 10 / Sec 15-ben talált néhány `0x80A7..`/`0x8122..` 32 bites mintáról igazolódott, hogy **CRC-32 IEEE/Castagnoli tábla-bejegyzések** és bájt-LUT elemek, nem pointerek):

| Tartomány | Méret | Kód xref | Adat pointer | Heap / Stack / DMA | Státusz & ajánlott felhasználás |
|---|---|---|---|---|---|
| **`0x81221200 .. 0x813FFFFF`** | **1 961 472 B (~1,87 MiB)** | **0** | **0** | Nem (Stage-1 loader plafon `0x81400000` alatt!) | **`[B]` 100% BIZTONSÁGOS CODE CAVE** (`T3.0` / `T3.3` patch kód helye, új boot-szekcióként fűzhető a boot-táblához!) |
| **`0x80A6A4A0 .. 0x80DFFFFF`** | **3 758 944 B (~3,59 MiB)** | **0** | **0** | Nem (CCDC `0x804D2A00`-ig, TSR/LD/BSS `0x80A6A49F`-ig) | **`[B]` 100% BIZTONSÁGOS SZABAD DDR2 RAM** — pl. **`0x80A70000`** (`T3.0` szignatúra-blokk), **`0x80B00000`** (722 KB tore-free frame snapshot célterület) |
| **`0x80F2B744 .. 0x80FFFFFF`** | **870 588 B (~850 KiB)** | **0** | **0** | Nem (`DSP/BIOS` heap/stack ezen kívül) | **`[B]` Szabad DDR2 RAM** (tartalék) |
| **`0x10809000 .. 0x1080FFFF`** | **28 672 B (28 KiB)** | **0** | **0** | Nem (L2 SRAM 64 KB `0x10800000..FFFF`; 64 KB L2 cache) | **`[B]` Szabad L2 SRAM** (gyors scratchpad; figyelj arra, hogy HPI DFI `0x02` biztosan DDR2-t olvas, így a `T3.0` szignatúrát DDR2 **`0x80A70000`**-re tedd + `BCACHE_wbInv`!) |

### 4.2. Első biztonságos `T3.0` DSP Smoke-Test pontos byte-terve (statikus spec — `.VBF` NEM módosult!)

#### Opció A — Minimális 1-bájtos `.const` pipeline-próba (0 kód-végrehajtási kockázat)
Ha először kizárólag a **DSP infláció → újratömörítés → VBF header/CRC → M32R boot-betöltés** láncot akarjuk 0%-os futásidejű kockázattal igazolni:
- Célcím: **`0x8110F238`** (Sec 15 `.const`, infl. bin ofszet **`0x222FB0`**, string: `"MyEncodeBlock out of..."` — csak hibaágon nyomtatott ASCII szöveg).
- Módosítás: 1 bájt `'M'` (`0x4D`) → `'m'` (`0x6D`). Ha az IPMA hiba nélkül bootol és működik az LD/TSR, a VBF/boot-lánc igazolva van — viszont önmagában még nem bizonyítja kódfuttatást a code cave-ből.

#### Opció B (AJÁNLOTT) — Aktív `T3.0` DDR2 szignatúra + 15 Hz élő számláló (`0x81221200` + `BCACHE_wbInv`)

Ez a teszt **egyetlen 4 bájtos hívás-átirányítással** bizonyítja: (1) a Stage-1 loader betölti az új `0x81221200` szekciót, (2) a C64x+ DSP hiba nélkül futtatja a saját kódunkat 15 Hz-en az LD pipeline-ban, (3) a gyári sávdetektor érintetlenül fut tovább, és (4) a Frame Grabber **DFI `0x02`** ki tudja olvasni az élő eredményt DDR2-ből (`0x80A70000`)!

**1. Patch #1 — 4 bájtos `CALLP.S2` átirányítás a Sec 9-ben (`0x811E5EB8`):**
- DSP virtuális cím: **`0x811E5EB8`** (fetch packet bázis: `0x811E5EA0`, infl. bin fájlozszet: **`0xE05C8`**).
- Gyári 32-bites szó (LE): **`0x1FFECE92`** (`92 CE FE 1F`) → `CALLP.S2 0x811E5514, B3` (`disp = -611 = 0x1FFD9D`).
- Patchelt 32-bites szó (LE): **`0x10766C12`** (`12 6C 76 10`) → `CALLP.S2 0x81221200, B3` (`disp = (0x81221200 - 0x811E5EA0) >> 2 = +0xECD8`, opcode bit28 + bits[6:0]=`0x12`).

**2. Patch #2 — Új 192 bájtos (`0xC0`) boot-tábla szekció `0x81221200`-ra (`dsp_re/work/WS7/t30_smoke_proto.c` → `cl6x 8.3.12 -mv6400+ -O2 --abi=eabi`):**
- Elhelyezés az `F1FT-14F397-BE.dsp_inflated.bin` boot-táblájában: közvetlenül a `0x00000000` záró-rekord elé szúrva 8 bájtos fejléc (`size = 0x000000C0`, `addr = 0x81221200`) + 192 bájt payload + `0x00000000` terminátor.
- **Működése (100% EABI/COFFABI kompatibilis, 0 `B14` DP hivatkozás, 8-bájt igazított stack):**
  1. Menti `B11`, `B10`, `B3` és `A4` (`out_ptr`), majd **érintetlen `A4, B4, A6, B6` argumentumokkal** meghívja a gyári `0x811E5514` packert.
  2. Frissíti a **`0x80A70000`** DDR2 szignatúra-blokkot (5 × `u32`):
     - `0x80A70000`: **`0x54333021`** (`"T30!"` magic)
     - `0x80A70004`: **`frame_cnt`** (első futáskor `1`, majd minden `LD_Step == 0` képkockán `+1`, ~15 Hz!)
     - `0x80A70008`: **`*(uint32_t*)0x8091BAEC`** (élő `raw_img_ptr` a 7-es CCDC gyűrűből — egyúttal élőben visszaigazolja a `T3.3` pointer-forrást!)
     - `0x80A7000C`: **`out_ptr`** (`A4` értéke a hívási ponton, várhatóan `0x80A52610`)
     - `0x80A70010`: **`*(uint32_t*)0x80A52610`** (aktuális LD `valid` flag)
  3. Meghívja a gyári **`BCACHE_wbInv(0x80A70000, 64, 1)` (`0x8121BA10`)** rutint (`A4=0x80A70000, B4=0x40, A6=1`), garantálva, hogy az M32R HPI / DFI `0x02` olvasás **azonnal a friss DDR2 adatot** lássa a DSP cache helyett!
  4. Visszaállítja `B10, B11, B3, B15`-öt és visszatér `0x811E5EC0`-ra.

**Ellenőrzött C64x+ gépi kód (`0x81221200 .. 0x812212BF`, 192 bájt, `dis6x`-szel visszaigazolva):**
```text
0x81221200: 28 8A AA 01 68 8F C0 01 F6 54 BC 05 62 13 0C 00
0x81221210: DA 0F 8C 05 F6 22 3C 05 DA 1F 10 05 62 21 88 01
0x81221220: 58 A3 00 02 E8 53 40 02 64 02 90 01 A8 10 98 02
0x81221230: E8 19 AA 02 51 96 47 D2 78 6A 14 00 00 00 00 E4
0x81221240: E4 02 14 C3 A6 25 55 01 2A 76 5D 02 EA 48 40 02
0x81221250: 58 20 98 C1 B5 00 4D 10 28 08 DD 03 00 00 40 E4
0x81221260: 5A 10 11 03 E8 90 C0 03 07 A5 45 11 29 08 93 02
0x81221270: 58 80 91 01 77 02 8C 02 E8 52 C0 02 20 00 80 E0
0x81221280: 63 13 1C 00 DC 00 B0 85 53 02 26 27 62 01 85 01
0x81221290: 74 02 8C 02 87 65 EF 01 E6 22 3C 05 00 08 C0 E4
0x812212A0: E6 52 BC 05 00 60 00 00 00 00 00 00 00 00 00 00
0x812212B0: 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00
```

**Várható DFI `0x02` visszaolvasási verifikáció (`0x80A70000`, 20 bájt):**
- `word[0] == 0x54333021` (magic egyezik → DSP code cave fut!)
- `word[1]` két, ~1 s különbséggel végzett olvasás között ~`+15`-tel nő (élő 15 Hz LD ciklus!)
- `word[2]` értéke a `{0x80000E00, 0x800B1200, ..., 0x80422600}` 7-es CCDC gyűrű elemei közt forog!
- `word[3] == 0x80A52610` (megerősíti az `out_ptr` paramétert a `T3.3`-hoz).

**VBF újracsomagolási előfeltételek (emlékeztető WS2/WS6 alapján):**
- A DSP bináris deflate-újratömörítése után frissítendő az M32R-oldali DSP konténer hossza, a **CODE SEG CRC** és a **VBF file checksum** (és az M32R-oldali aláírás/validáció megkerülésére/megtartására a WS1–WS6 flashing-lánc érvényes).

---

## Melléklet — WS7 során létrehozott read-only elemző fájlok (`dsp_re/work/WS7/`)

- Elemző scriptek: `recon_periph_and_maps.py`, `check_ccdc_ic_ahb_tsr.py`, `deep_ic_ccdc_ipc.py`, `verify_ccdc_spi_ic_tsr.py`, `deep_ahb_tsr_hpi_check.py`, `dump_pillar1_and_hpi.py`, `deep_pillar1_roadedge_and_tables.py`, `close_all_details.py`, `final_micro_verify.py`
- Kivonatolt `.dis` dumpok: `ccdc_task.dis`, `ccdc_driver.dis`, `ccdc_task_tail.dis`, `hpi_transport.dis`, `msg2008_unpack.dis`, `mcbsp_callers.dis`, `gpio15_func.dis`, `monitor_feed.dis`, `p1_threshold_81160d00.dis`, `p1_canny_81161f80.dis`, `p1_marker_type_8112f12c.dis`, `p1_conf_calc_8114708c.dis`, `p1_findbounds_8115c224.dis`, `ld_init_consts.dis`, `ld_wrapper_callsite.dis`, `fdl_markertype.dis`, `updatelane_full.dis`, `tsr_build_811b4fd8.dis`, `tsr_fill_811b35a0.dis`, `tsr_fields_811b52c0.dis`, `bios_init.dis`
- `T3.0` statikus prototípus (kizárólag `cl6x`/`dis6x` byte-verifikációhoz): `t30_smoke_proto.c`, `t30_smoke_proto.cmd`, `t30_smoke_proto.out`, `t30_smoke_proto.map`
