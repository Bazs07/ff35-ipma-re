# Független review — Lane 1 / 2 / 3 (IPMA CSF2F0, F1FT-14F397-BE DSP + F1FT-14F398-AG cal)

> Dátum: 2026-12-01. Hatáskör: kizárólag olvasás és offline újraszámolás. Semmit nem flasheltem, meglévő fájlt nem módosítottam, sub-agentet nem indítottam, commit nincs. Az egyetlen új fájl ez a riport.
> Módszer: a VBF-eket saját parserrel bontottam (a lane-ek verifierei és logjai nélkül), a DSP-képet saját boot-tábla bejárással ELF-be csomagoltam és TI `dis6x`-szel (cgt 8.3.12) visszafejtettem, a lane 3 forrást saját `cl6x` futtatással újrafordítottam, a cal CRC-ket saját táblás JAMCRC-vel számoltam.
> Jelölés: **[ÚJRASZÁMOLVA]** = ebben a review-ban a binárisból magam vezettem le; **[NEM ELLENŐRZÖTT]** = a szerző vagy a doksik állítása, amit nem tudtam vagy nem volt időm újra levezetni.

---

## 0. A legfontosabb leletek

1. **BLOCKER (lane 3): a szűrő a jelenlegi VBF-ben soha nem fut.** A hook a kapott táblacímet `0x8080E820`-hoz hasonlítja, a stock kód viszont `0x8081E820`-at ad át. A szerző a `MVK 0xffffe820` + `MVKH 0x80810000` párt előjeles összeadásként olvasta; az `MVKH` valójában a felső 16 bitet írja felül, tehát a cím `0x8081E820`. Az egyezés mindig hamis, így a hook minden hívásnál a fail-open ágon az eredeti táblával hívja a stock publishert. A VBF funkcionálisan stock, plusz egy 13 utasításos kitérő.
2. **Ugyanez a címhiba a lane 2 mérési tervében:** a `reject_mode` nem `0x8080DE0C`, hanem **`0x8081DE0C`** (param blokk `0x8081DCC8`). A README összes `0x8080Dxxx` mérési címe `0x10000`-rel el van tolva.
3. **A DSP DDR címei nem olvashatók XCP-vel.** Az XCP az M32R-en fut; DSP-memóriához a `F1FT-14F397-AG_FRAMEGRABBER.VBF` (UDS `0x35`, DFI `0x02`) kell, ami maga is host-flash. A lane 2 „mérd XCP-vel" lépése így nem végrehajtható.
4. **Lane 1: a binárisok hibátlanok, az alap rossz.** Mind az 5 VBF stock calra épült. A `docs/m32r/lca_low_speed_gate.md` §3 szerint az autón nem gyári cal van (az LCA ~30 km/h-ig megmarad, a gyári ~75 km/h-nál ejtene). A stock alapú fájl flashelése visszaállítaná gyárira az LKA/LCA/AHB rekordokat.
5. **Integritás: mind a 7 VBF minden rétege stimmel**, a diffek pontosan a szándékolt helyekre korlátozódnak. Az UDS `FD22` 2. szó állítás (`0xC96BC90C`) a lane 3 wrapper `crc_comp` mezőjével egyezik.
6. A repóban nincs nyoma, hogy újratömörített (`wbits=11`, rövidebb stream + nulla padding) DSP-kép valaha elindult volna valódi hardveren. Az első DSP-flash ezért padon történjen, a legkisebb diffel.

---

## A. Lane 3 — DSP plauzibilitási szűrő (`F1FT-14F397-BE_TPF_LANE3.VBF`)

SHA-256 `5783c8bd5b031aea32f785437dfa1cec6409bdee782e0531af4e9ad54f1a3296`, 1 537 280 B.

### A.1 Integritás és diff [ÚJRASZÁMOLVA]

| Réteg | Tárolt | Számolt |
|---|---|---|
| L1 VBF `file_checksum` (CRC32 a bináris törzsön) | `5E1B9B85` | egyezik |
| L2 blokk CRC16-CCITT ×3 (`0x00200000` / `0x00900048` / `0x00901EB0`) | `C04D` / `DB8E` / `DB8E` | egyezik |
| L3 wrapper `crc_comp` (= UDS `FD22` w2) | `C96BC90C` | egyezik |
| L4 wrapper `crc_uncomp` | `85405ED9` | egyezik |
| L5 `BootNfo+0x24` CRC32, tartomány `0x00200000..0x0037707B` | `99038016` | egyezik |
| L6 zlib `38cb` (CINFO=3), `wbits=11` inflate teljes, boot-tábla 24 szekció, terminátor pontosan a végén | — | rendben |

- `comp_len` `0x1656E6`, `uncomp_len` `0x2250D8`. A stream és a `0x100` bájtos farok között 71 798 nulla bájt van (stockban 0).
- Header: csak a `file_checksum` 8 hex jegye tér el. Blokk 1 és 2 bájtra azonos. A farokban csak a BootNfo CRC 4 bájtja változott.
- Inflált kép a stockhoz képest: pontosan 3 szó és 3 új szekció, semmi más.

| VA | stock | új |
|---|---|---|
| `0x811F9F70` | `1F87AC13` | `120C1413` |
| `0x811FA028` | `1F879413` | `120BFC13` |
| `0x811FA090` | `1F878813` | `120BF013` |

Új szekciók: `0x81300000` (128 B), `0x81300080` (2976 B), `0x81300C20` (32 B). A stock 21 szekció sorrendje és az entry (`0x80000000`) változatlan.

- **A cave reprodukálható:** a `src/tpf_dsp.c` + `tpf_core.h` + `tpf_dsp.cmd` saját fordítása (`-mv6400+ --abi=eabi --mem_model:data=far --mem_model:const=far --no_compress --disable_software_pipeline -O2`) bájtra azonos a VBF-ben lévő 3136 bájttal. A VBF tehát azt a kódot tartalmazza, amit a forrás leír — a hibájával együtt.

### A.2 A három hook-hely [ÚJRASZÁMOLVA, dis6x a VBF-ből]

Mindhárom szó `CALLP.S2 0x81300000,B3`-ként dekódolódik. Az alsó 7 bit és a feltételmező változatlan, a p-bit és a fetch-packet header nem sérül. A `CALLP`-nek nincs delay slotja, a vele párhuzamos utasítások lefutnak.

| Hely | Execute packet | A4 | B4 | A6 | Visszatérés |
|---|---|---|---|---|---|
| `0x811F9F70` | `MV A14,B4` ‖ `CALLP` ‖ `MV A10,A4` ‖ `MV A12,A6` | `0x8081E820` | `0x8081EB8C` | `0x8081EB90` | `0x811F9F78` |
| `0x811FA028` | `MV A10,A6` ‖ `CALLP` ‖ `MV A12,A4` ‖ `MV A13,B4` | ugyanaz | ugyanaz | ugyanaz | `0x811FA030` |
| `0x811FA090` | `CALLP` ‖ `MVKH A6` ‖ `MV A11,A4` ‖ `MV A10,B4` | ugyanaz | ugyanaz | ugyanaz | `0x811FA0A0` |

- A regiszter-szerződés mindhárom helyen azonos. A valós címek viszont `0x8081xxxx`, nem a DESIGN-ban írt `0x8080xxxx`.
- A stock publisher (`0x811BDCC0`) csak A4, B4 és A6 értékét olvassa. Stack-argumentumot és B6-ot nem használ, ezért a hook 16 bájtos kerete nem tol el semmit. Saját kerete 936 + 16 B.
- **Hívók teljessége:** direkt `CALLP` csak ez a három volt. Az inflált képben nincs `0x811BDCC0` adatszó (függvénypointer-tábla). A `MVK 0xffffdcc0` találatok (`0x811A4230` … `0x811A65FC`) mind `MVKH 0x80a40000` párral állnak, tehát a `0x80A4DCC0` adatcímet jelentik. Regiszterben számolt közvetett hívást statikusan nem lehet teljesen kizárni.
- **A hívási kontextus nem azonos:**
  - `0x811F9E60` (1. hely) a képkocka-callback, a `0x811FE3A4/C4` regisztrálja pointerként.
  - `0x811F9FA0` (2. hely) init-út: `0x811FA744` hívja, alapértékeket tölt (`0x811EF560`), üres táblát publikál, majd `0x811FE3A0`-val regisztrálja az 1. helyet.
  - `0x811FA044` (3. hely) reset-jellegű, direkt hívója nincs. Hogy mi hívja, **[NEM ELLENŐRZÖTT]**.
  - A 2. és 3. hely `count = 0` táblát ad át. Javított buildben ez nem árt (a `now` lép, a streak nem). Hogy a callback megszakíthatja-e az init-utat, nem bizonyított; a stock ugyanazt az egy táblát használja, tehát a kockázat nem új.

### A.3 A hook belépő (`0x81300000..0x81300067`) — utasításszintű követés [ÚJRASZÁMOLVA]

```
81300000  MVK 0xffffe820,B5 || STW B10,*B15--[2] || MV B4,B10
8130000c  MV A6,A10 || MVKH 0x80800000,B5 || STDW A11:A10,*B15--[1]   ; B5 = 0x8080E820  <-- HIBA
81300018  CMPEQ B5,A4,B0
8130001c  [!B0] B 0x8130004c
81300020  [ B0] B 0x81300080            ; tpf_run
81300024  [!B0] MVK/MVKH -> A3 = 0x811BDCC0
8130002c  MV B3,A11
81300030  [!B0] B A3
81300034  ADDKPC 0x81300038,B3,0
81300038  A3 = 0x811BDCC0 ; A4 = 0x80C80000 ; B A3 ; MV A10,A6 ; MV B10,B4 ; ADDKPC 0x81300058,B3,2
81300058  MV A11,B3 ; B B3 || LDDW *++B15[1],A11:A10 ; LDW *++B15[2],B10 ; NOP 4
```

- **Verem:** `STW *B15--[2]` és `STDW *B15--[1]` együtt 16 B, az epilógus szimmetrikus. A 8 bájtos igazítás megmarad. A `STDW` a régi A10-et menti, mert a párhuzamos `MV A6,A10` csak a ciklus végén ír.
- **Regiszterek:** a hook B10, A10 és A11 értékét menti és állítja vissza; B0, B5 és A3 caller-save. A `tpf_run` törzsében nincs A10..A15 vagy B10..B15 írás, nincs veremhasználat, nincs `B14`-relatív elérés, nincs `MVC`, `DINT`, `RINT` vagy `SPLOOP`. Az egyetlen regiszteres ugrás a `0x81300C04` `B A3` (tail-call a `0x8121BA10`-re).
- **`B0 = 1` ág (a szándékolt):** a `0x81300020` ugrás 5 delay slotjának utolsója az `ADDKPC`, tehát `B3 = 0x81300038`. A `tpf_run` a `BCACHE_wbInv`-re tail-callol, az B3-on át tér vissza. A publisher `A4 = 0x80C80000`, `B4 = B10`, `A6 = A10` értékekkel indul, `B3 = 0x81300058`. Az epilógus `LDW`-je az 1. delay slotban indul, az érték a visszatérés előtt megérkezik. Helyes.
- **`B0 = 0` ág (ami ténylegesen fut):** a `0x8130001c` és a `0x81300030` ugrás is érvényes. Az első a `0x8130004c`-re visz (`MV A10,A6`, `MV B10,B4`, `ADDKPC …,B3,2` = 5 ciklus), a második pont ezután ér a publisherhez. A publisher az **eredeti** A4, B4, A6 értékekkel indul, `B3 = 0x81300058`. Ugrás ugrás delay slotjában megengedett, a megszakításokat a CPU a függő ugrások alatt tartja. Helyes.
- **`0x8121BA10`:** `B 0x8121B8A0`, `B6 = 0x01844010` (L2WIBAR), a stock `0x811C9AD4` ugyanígy hívja `A4 = ptr`, `B4 = bájt`, `A6 = 1` argumentumokkal. A szignatúra egyezik.
- **Következmény a jelenlegi VBF-re:** a `0x80C80000..0x80C8083F` tartományt semmi nem írja. A telemetria nem tartalmaz `"TPF1"`-et, és a DESIGN §6.2 szerinti ellenőrzés (`calls` ≈ 15 Hz) megbukna.

### A.4 Memóriatérkép és cache [részben ÚJRASZÁMOLVA]

- A boot-tábla saját bejárása szerint a `0x81221200` fölötti és a `0x80A6A4A0..0x80DFFFFF` tartományba egyetlen stock szekció sem tölt. A heap `0x80E00000..0x80F00000`, a képpufferek `0x80000E00..0x804D2A00` (WS1 §4–5). **[NEM ELLENŐRZÖTT]**: a WS1 „6901 MVKH felső fele" bejárását nem ismételtem meg, és az EDMA PaRAM cél- és forráscímek futásidejűek (WS1 §5.1/7) — ez mérhető maradék kockázat.
- **Figyelem a WS1 MVKH-listájára:** a `0x8080` és `0x8081` felső fél is szerepel benne, vagyis a `0x8080E820` környéke létező, **más** stock adat. A javított buildnek ezért a helyes címmel kell hasonlítania; a mostani hiba szerencsére csak hasonlítás, nem írás.
- A stage-1 betöltő tiltott sávja `0x81400000..0x81FFFFFF`. A cave vége `0x81300C3F`, bőven alatta.
- CODE SEG CRC (`0x81000000..0x813FFFFF`): a referenciát a stage-1 a betöltés után számolja és a `0x10800018`-ba teszi (WS2 §1.3), a cave pedig csak olvasott. **[NEM ELLENŐRZÖTT]**, hogy a `0x81221200..0x813FFFFF` betöltetlen része a stage-1 CRC és a futó app első újraszámolása között bitre stabil marad. A stock is erre épít, de a cave kódként most először függ tőle.
- Cache: a teljes DDR2 cache-elt (MAR128..159). A cave ugyanazon a betöltési úton kerül a memóriába, mint a stock kód. A privát tábla és az állapot csak a DSP-n belül él, ott koherens. A telemetria minden hívásnál `wbInv`-et kap (64 B, egy 128 bájtos L2 sor, amelyben más nem lakik).

### A.5 Szűrőszabályok — hibamódok (a **javított** buildre érvényesek; a mostaniban a szabályok nem futnak)

| # | Kockázat | Súly | Indoklás |
|---|---|---|---|
| F1 | **Tartós elnyelés, ha a track ID vagy a kód nem stabil képkockáról képkockára** | BLOCKER méréséig | Az R2 `streak ≥ 2/3`-at kér azonos `(E+0x00, E+0x20)` párra, legfeljebb 3 hívás kihagyással. Ha a `SR_BuildResultTable` egy táblát csak egyszer vagy ritkán tesz ki, vagy az ID újraosztódik, akkor minden sebesség-, vége- és előzési rekord **örökre** kiesik. A `0x811B50D8..0x811B5390` kibocsátási feltételeit nem fejtettem vissza teljesen **[NEM ELLENŐRZÖTT]**. |
| F2 | **Statikus/LED variáns villogás** (`2745x0` ↔ `2745x1`) | magas | A `tpf_touch` a nyers kódot hasonlítja. Váltakozó variánsnál a streak mindig 1, a tábla nem megy át. A hasonlítás `(osztály, limit)` párra kellene, nem nyers kódra. |
| F3 | R1 valódi táblát ejt | közepes | 30-as tábla 110 km/h felett, 40-es 130 felett kiesik (fizetőkapu, lehajtó, gyorshajtás). Csak kijelzés, de „kihagyott tábla" irányba hibázik. A v_ego egysége rendben: `0x80A54B94` m/s f32, valid `0x80A54BB0`, setter `0x811D99A8`, a `0x811D9E68` ×`0x40666666` (3,6) szorzóval vált km/h-ra. |
| F4 | Host tracker kölcsönhatás | ismeretlen | A host a `R+0x00` ID-t keresőkulcsként használja (`0x93918`), a `0x96310` tracker belseje nincs dekódolva. Nem tudni, hogyan reagál a lyukakra. |
| F5 | NaN / denormális / negatív | rendben | `v_bits > 0x42A6999A` és az előjelbit kizárja a NaN-t, az Inf-et és a negatívot; denormálisnál az R1 nem tüzel. `valid ≠ 1` esetén az R1 kimarad. |
| F6 | Indulás, reset | rendben | Magic + inverz magic; szemét állapot csak engedékenyebbé tesz. Meleg reset után a DDR megőrizheti az állapotot, ez legfeljebb egy örökölt streak. |
| F7 | mph | nem releváns | HU autó. A lane 1 logja szerint a `0x1B5 b2` egységbit váltakozott; a DSP kódjai ettől függetlenek. |
| F8 | `last_limit` nem jár le | alacsony | Legfeljebb 2 helyett 3 hívást kér. |

### A.6 Verdikt — lane 3

- **Jelenlegi VBF: NO-GO autóra.** Nem veszélyes (stock-ekvivalens pass-through), de a célját nem teljesíti, és a hozzá írt ellenőrzési terv hamis negatívot adna.
- **GO FOR BENCH-TEST**, kizárólag mint „cave + hook betöltési füstteszt": megmutatja, hogy a 3 új szekció, a CALLP-átirányítás és a CODE SEG CRC együtt elindul. Elvárt: `FD22` w2 = `0xC96BC90C`, a TSR státusz és a rekordfolyam változatlan, nincs `0x810`/`0x80F` hiba.
- **Újraépítéshez kötelező:**
  1. `TPF_STOCK_TABLE = 0x8081E820`; a DESIGN, README és a szimulátor címeinek javítása (`0x8081EB8C`, `0x8081EB90`).
  2. Első élő változat **árnyék módban**: a szűrő számol és telemetriát ír, de a publisher az **eredeti** táblát kapja. A `drop_r1`, `drop_r2`, `in_recs`, `out_recs`, `unconfirmed` így kockázat nélkül mérhető (F1, F2, F4).
  3. F2 javítása (normalizált kulcs).
  4. Új review az új binárison.

---

## B. Lane 1 — host kalibráció (Rec 13)

### B.1 Integritás [ÚJRASZÁMOLVA, saját JAMCRC]

Stock `F1FT-14F398-AG.VBF`: 30 rekord, Rec 13 = `cal+0x51B0..0x550B` (`0x35C` B, flash `0x009071B0`), index-CRC `cal+0x118`, BootNfo `cal+0x1C`.

| VBF | L1 rekord JAMCRC (30/30) | L2 `BootNfo+0x1C` | L3 CRC16 | L4 `file_checksum` | Diff a stockhoz |
|---|---|---|---|---|---|
| `…TSR_R1_CONF045_SEL` | rendben | `522A9FC4` | `71E4` | `D95E864E` | 48 B, csak Rec 13 |
| `…TSR_R1U_CONF045_ALL` | rendben | `6CEAB151` | `993B` | `A2326FD4` | 140 B, csak Rec 13 |
| `…TSR_R2_NEWPHASE1000MS` | rendben | `5633BD46` | `942F` | `A59F9D76` | 10 B, csak Rec 13 |
| `…TSR_R3_PERSIST_MAX` | rendben | `616009CD` | `66F4` | `4EDA89F5` | 64 B, csak Rec 13 |
| `…TSR_COMBINED_R1_R2_R3` | rendben | `65792B4F` | `833F` | `321B92CD` | 106 B, csak Rec 13 |

Mindegyiknél: 1 blokk, `0x00902000`, `0x640D` B; a header csak a `file_checksum` jegyeiben tér el; a Rec 13 adatán, a Rec 13 index-CRC-n (`cal+0x118..0x11B`) és a `cal+0x1C..0x1F`-en kívül **nulla** eltérő bájt.

**Korlát:** a 4 rétegű recept visszafejtett. Hogy az ECU pontosan ezt ellenőrzi, azt az támasztja alá, hogy az autó a jelek szerint ugyanezzel a recepttel készült módosított calt futtat — ezt nem tudtam igazolni.

### B.2 Mezők és az R1 osztálylista [ÚJRASZÁMOLVA a `host.lst`-ből]

- Másolás `0x9A5EC..0x9A60C`: 34 szó `*(0x82C224)+4i` → `P+0x8C+4i`.
- Leképezés `0x9AE88`:
  - páratlan ID → `P+0x10C` (idx 32), ez az első vizsgálat;
  - `282000/1` → idx 31; `280000/1`, `280100/1` → idx 30; `276000/1` → idx 29;
  - `278300/1` és `278505..278631` → idx 28; `278200/1` → idx 27;
  - egyébként `0x947A4(ID)` értéke 10..140 → idx `(v−10)/5`.
- Idx 33-at semmi nem olvassa.
- **R1 SEL:** Rec13 `+0x10, +0x18, +0x20, +0x28, +0x30, +0x38, +0x40, +0x48, +0x50, +0x60` = idx 4, 6, 8, 10, 12, 14, 16, 18, 20, 24 = 30, 40, 50, 60, 70, 80, 90, 100, 110, 130 km/h. **Nincs elcsúszott index.** Kimaradt: 10/15/20/25, az 5-re végződők, 120, 140, a vége- és előzési osztályok.
- **Mellékhatás, amit a README nem emel ki:** minden **páratlan** ID (LED/VMS variáns, `…1`) az idx 32-t használja, ami 0,6 marad. Az R1 SEL tehát a változtatható jelzésű táblákon semmit nem lazít.
- Mivel a stockban mind a 34 érték 0,6, az index-hozzárendelés csak a kódból igazolható, adatból nem. A `0x947A4` visszatérési értékét (km/h az ID-ből) nem követtem **[NEM ELLENŐRZÖTT]**.
- **R1U:** idx 0..32 mind 0,45 (`+0x000..+0x080`), idx 33 érintetlen. Egyezik a leírással.
- **R2:** `Rec13+0x09E` u16 `5000 → 1000`. A szomszédos `+0x09C` (a `cal+0x098[2]`) érintetlen.
- **R3:** km/h tábla `+0x0C4..+0x13C`, 16 sor, csak a max oszlop (400/600 → 2000; 1200/1400/1600 → 3000; 2200/2600 → 4000). mph tábla 13 sor (`+0x1EC..+0x224`, `+0x244..+0x264`). A min oszlopok változatlanok.

### B.3 Az „alap" probléma

- `docs/m32r/lca_low_speed_gate.md` §3: az autó calja a viselkedés alapján nem gyári, de **nem bizonyított, melyik VBF van fent**. A cikkszám módosítás után is `F1FT-14F398-AG`.
- A `firmware/patched/cal/` jelöltjei a stockhoz képest:
  - `…AHB_35_25_2s[_SIGNFIX]` → Rec 27, 28, 29;
  - `…LCA_BALANCED_REC5` → Rec 5;
  - `…LKA35_LCA35_HOLD12_AHB30_25_1p5s*` → Rec 2..12, 19, 27..29.
  - Rec 13-hoz egyik sem nyúl.
- **Mit írna felül egy stock alapú lane 1 VBF:** a teljes `0x640D` bájtos blokkot. Az LKA35/LCA35 családnál ez visszaállítaná gyárira az LKA/LCA belépési kapukat (LCA leesés ~75 km/h), a HOLD12-t, a Rec 5 LCA-hangolást és az AHB küszöböket/SIGNFIX-et. Kormányzást érintő funkció viselkedése változna észrevétlenül, a kívánt TSR-módosítás mellékhatásaként.
- **A builder `--base` őre elég-e?**
  - Szerkezetileg igen: 4/4 réteg, Rec 13 helye és mérete, a mezők stock értéke. Kipróbáltam scratch kimenettel a `…LKA35_…_REC5_SIGNFIX.VBF` alapra, `COMBINED` variánssal: 106 bájt diff az alaphoz, mind Rec 13-ban vagy a két CRC-ben.
  - Azonosításra nem: nem tudhatja, mi fut az autón.
  - Csapda: az alapértelmezett kimeneti név nem tartalmazza az alapot, így egy `--base` build ugyanazon a néven felülírhatja a stock alapút. A régi érték ellenőrzése `assert`, ami `python -O` alatt kikapcsol.

### B.4 Verdikt — lane 1

| Artefakt | Verdikt | Feltételek, blokkolók |
|---|---|---|
| R1 SEL | **GO FOR CAR, feltételekkel** | A jelenlegi stock alapú fájl csak akkor mehet fel, ha az `FD22` szerint az autón gyári cal van. Egyébként újraépítés `--base`-szel az azonosított calra, és a kimenet újraellenőrzése. |
| R2 | **GO FOR CAR, feltételekkel** | Mint fent. Hatása kozmetikai (a „new" lifecycle hossza); önmagában nem éri meg a flash-ciklust. |
| R3 | **GO FOR CAR, feltételekkel** | Mint fent. Elavult limit tovább látszik, ha kimarad egy vége- vagy új tábla. Előbb tisztázandó, hogy a `0x1B5` értékét a kijelzésen kívül fogyasztja-e más (pl. intelligens sebességhatároló) **[NEM ELLENŐRZÖTT]**. |
| COMBINED | **GO FOR CAR, feltételekkel**, de nem elsőnek | Csak az egyenkénti A/B után, különben a hatások nem választhatók szét. |
| R1U | **GO FOR BENCH-TEST / rövid mérés** | Tartós használatra NO-GO: a vége-táblák (téves `0xFB` → a limit eltűnik) és az előzési osztályok is lazulnak. |

---

## C. Lane 2 — DSP D1a / D1b, D2

### C.1 Integritás [ÚJRASZÁMOLVA]

| VBF | SHA-256 (eleje) | `file_checksum` | blk0 CRC16 | `crc_comp` | `crc_uncomp` | BootNfo CRC |
|---|---|---|---|---|---|---|
| D1a 0,20 | `75168822484fa6c9` | `0CDE2691` | `26B7` | `97B9C848` | `EACDD34C` | `AD08FE9B` |
| D1b 0,10 | `6b89d47e128ce33f` | `01159F3E` | `3159` | `AB69B267` | `297E3EA3` | `C0C65B4F` |

Mindkettő: 21 szekció, `uncomp_len` változatlan (`0x224480`), `comp_len` `0x164C1C`, 74 560 B nulla padding; blokk 1 és 2 azonos a stockkal. Diff pontosan 2 szó:

- `0x811E354C`: `027AE1AA → 026666AA` (`MVK 0xF5C3 → 0xCCCD`)
- `0x811E3550`: `021F546A → 021F266A` (D1a, `MVKH 0x3E4C`) illetve `021EE66A` (D1b, `MVKH 0x3DCC`)

Az eredmény `0x3E4CCCCD` = 0,20 és `0x3DCCCCCD` = 0,10; a stock `0x3EA8F5C3` = 0,33. Itt az MVK/MVKH olvasat helyes.

### C.2 „D1 inert" — megerősítve, két pontosítással

- **A kapu valódi:** `0x811E34C8 LDW *+B10[2],B0` → `0x811E34D4 CMPEQ 2,B0,B0` → `0x811E34D6 [!B0] BNOP 0x811E3570,5`. A 0,33-as szorzás (`0x811E354C..0x811E356C`) csak `cfg[2] == 2` mellett fut.
- **Gyári érték 1:** `0x811EF5EC MVK 1,A2`, majd `0x811EF7F6 MVK 81,A4` és `0x811EF808 STW A2,*+A10[A4]`, vagyis a 81. szó (`+0x144`) = 1. A2 köztes felülírását csak szúrópróbával néztem (`0x811EF7F0` ugyanezt az 1-et írja a 78. szóba).
- **Betöltés:** a `0x811F9FB0` feltétel nélkül hívja a `0x811EF560` default-settert. A validátor (`0x811EF9D8`, hívó `0x811B4640`) `> 2` értéket 1-re ír vissza (`0x811EFB08..0x811EFB0E`).
- **Pontosítás 1 — cím:** a param blokk `0x811F9FA4 MVK 0xffffdcc8` + `0x811F9FA8 MVKH 0x80810000` = **`0x8081DCC8`**. Helyes mérési címek:

| Paraméter | README szerint | Helyes cím |
|---|---|---|
| `reject_mode` (`+0x144`) | `0x8080DE0C` | **`0x8081DE0C`** |
| `rej_radius` (`+0x14C`) | `0x8080DE14` | **`0x8081DE14`** |
| `useMovingAvg` (`+0x16C`) | `0x8080DE34` | **`0x8081DE34`** |
| `min_track_length` (`+0xC4`) | `0x8080DD8C` | **`0x8081DD8C`** |
| `max_track_length` (`+0xCC`) | `0x8080DD94` | **`0x8081DD94`** |

- **Pontosítás 2 — futásidejű író:** a `0x8081DCC8` bázist csak a `0x811F9E94` és a `0x811F9FA4` építi fel (a `0x811D7618` `MVKH 0x80a40000` párral más cím). Pointeren át történő későbbi írást (HPI/`0x2008` konfiguráció) nem tudtam kizárni **[NEM ELLENŐRZÖTT]**. A szerző „erős hipotézis" minősítése korrekt. Nem találtam jelet arra, hogy a D1 élő lenne.

### C.3 D2 „5 → 3" premissza — téves, megerősítve

- Mind a 12 hely ott van, ahol a szerző írja, és mind az 5-ös konstanst hordozza: `0x811B59C0`, `59C4`, `5A54`, `5A98`, `5F74`, `69CC`, `69F4`, `6A50`, `7494`, `74A0`, `78E8`, `78F8`.
- Az író (`0x811B78E8`/`78F8`) `remi(count,5)` és `remi(count+1,5)` slotba ír (`0x811FF5E0`). Az 5 tehát gyűrűkapacitás, nem megerősítési küszöb.
- A validátor a `max_track_length`-et 5-re vágja (`0x811EFA88 MVK 5,B0`, `0x811EFA94 CMPGT 6,A0`, `0x811EFA9A STW`).
- A doksi szerinti 4 helyes csere index-aliasingot okozna. **Helyes döntés, hogy nem épült VBF.**

### C.4 Verdikt — lane 2

| Artefakt | Verdikt | Megjegyzés |
|---|---|---|
| D1a 0,20 | **GO FOR BENCH-TEST** | Ez a legjobb első DSP-flash: 2 szó, nincs új kód, mégis végigmegy a `wbits=11` újratömörítésen, a paddingen és az összes CRC-n. Autóra **NO-GO**: várható haszon nulla, a flash-kockázat nem. Csak akkor GO, ha a mérés `*(0x8081DE0C) == 2`-t mutat. |
| D1b 0,10 | **NO-GO autóra**, padon D1a mellett fölösleges | Ha a kapu mégis élne, a 0,10 agresszív; előbb a D1a. |
| D2 | nem épült — egyetértek | — |

---

## D. Flash előtti minimális ellenőrzőlista

### D.1 Azonosítás (bármi előtt)

1. UDS `22 FD 22`: AG / cal / BE ujjlenyomat. Várt gyári BE w2 = `0xA6A09E1D`. A cal ujjlenyomatot vesd össze a jelöltekkel — a `FD22` cal-szavának képzését nem ellenőriztem, ezért XCP-vel is olvasd ki: `0x0090201C` (BootNfo+0x1C), 4 B.

| Cal VBF | `BootNfo+0x1C` |
|---|---|
| stock | `BFEB7F98` |
| `AHB_35_25_2s` | `3D2B7DA3` |
| `AHB_35_25_2s_SIGNFIX` | `E414DC5E` |
| `LCA_BALANCED_REC5` | `75BA07ED` |
| `LKA35_LCA35_HOLD12_AHB30_25_1p5s` | `F289E516` |
| `…_LCA_BALANCED_REC5` | `38D89D63` |
| `…_REC5_SIGNFIX` | `E1E73C9E` |
| `…_REC5_SIGNFIX_NV` | `E597E0B0` |

2. Ha egyik sem egyezik: a teljes cal blokk kiolvasása (`0x00902000`, `0x640D` B) és mentése. **Ez a rollback-fájl**; amíg nincs meg, cal-flash nincs.
3. As-Built (`DE00`, `DE02`) és a DTC-lista mentése.

### D.2 Lane 1 (cal) — XCP olvasások flash előtt és után

- Előtte: `0x009071B0..0x0090750B` (Rec 13 flash) dump; `P = 0x82A4B8`: `+0x8C..+0x110` (34 küszöb), `+0x27C` (u16), `+0x284..` és `+0x3AC..` (perzisztencia); `0x82A014` (egység).
- Utána: ugyanezek. R1 SEL-nél idx 4, 6, …, 20, 24 = `0x3EE66666`, a többi `0x3F19999A`. Ezen felül szúrópróba egy **nem** Rec 13 mezőre (pl. a Rec 5 LCA-kapu), hogy az LKA/LCA nem változott.
- A/B: ugyanaz az útvonal előtte és utána; HS `0x1B5` (`b6` érték, `b5[6:5]` lifecycle, `b2[2:0]` státusz) és `0x17E` logolása, kézi jegyzet a téves és kihagyott táblákról. Egyszerre egy variáns, sorrend: R1 SEL → R3 → (R2).
- Rollback: a D.1 szerint azonosított vagy kimentett cal VBF visszaírása.

### D.3 DSP (lane 2 / 3) — csak padon, ebben a sorrendben

1. Előfeltétel: pad-IPMA, gyári AG + BE + cal VBF kéznél. A DSP-kép az M32R flashben van (`0x00200000`), a flashelést az M32R végzi; hibás DSP-képnél a doksik szerint a DSP nem indul, de a modul UDS-en újraírható marad. Ezt az első padi próba igazolja, addig feltevés.
2. **1. lépés: D1a.** Elvárt: `FD22` w2 = `0x97B9C848`; TSR státusz (`0x1B5 b2[2:0]`) 1 vagy 2; nincs új DTC, nincs `0x810`/`0x80F` DSP-hiba 10+ perc alatt (a CODE SEG CRC az idle-hurokból fut).
3. **2. lépés: lane 3 pass-through VBF** (csak füstteszt). Elvárt: `FD22` w2 = `0xC96BC90C`; a `0x1B5` rekordfolyam azonos a stockkal; 30+ perc hiba nélkül.
4. DSP-memória olvasásához `F1FT-14F397-AG_FRAMEGRABBER.VBF` kell (UDS `0x35`, DFI `0x02`). Olvasandó: `0x8081DE0C` (reject_mode), `0x8081DE14`, `0x8081DE34`, `0x8081DD8C`, `0x8081DD94`; javított lane 3 buildnél `0x80C80800` (64 B telemetria). A szóvégrendet előbb egy ismert konstanson ellenőrizd (pl. `0x811E354C` = `027AE1AA` stockban).
5. Rollback: stock `F1FT-14F397-BE.VBF` (SHA-256 `fb592c08…f777`), utána `FD22` w2 = `0xA6A09E1D`.

### D.4 Lane 3 autóra — csak az új build után

Árnyék módú build → pad → autó, A/B loggal (`drop_r1`, `drop_r2`, `in_recs`/`out_recs`, `0x1B5`) → csak ezután az éles szűrő. Egyszerre ne változzon a cal (R1) és a DSP-szűrő.

---

## E. Amit nem ellenőriztem

- A `SR_BuildResultTable` rekord-kibocsátási feltételeit és a track ID stabilitását (A.5 F1).
- A host tracker (`0x96310`) reakcióját hiányzó rekordokra.
- A `0x811FA044` (3. hook-hely) hívóját és a három kontextus kölcsönös kizárását.
- A `reject_mode` minden lehetséges futásidejű íróját.
- A WS1 teljes MVKH-bejárását és az EDMA futásidejű címeit.
- Hogy az ECU cal-ellenőrzése pontosan a 4 rétegű recept, és hogy a `FD22` cal-szava melyik CRC.
- A `0x947A4` ID → km/h leképezést.
- A lane 3 szimulátorát és tesztjeit nem futtattam újra; a címhiba miatt eredményeik a valós hardverre nem vihetők át.

---

## F. Összefoglaló verdikt-tábla

| Artefakt | Integritás | Diff = szándékolt | Verdikt | Fő blokkoló |
|---|---|---|---|---|
| Lane 1 R1 SEL | rendben | igen | GO FOR CAR, feltételekkel | az alap cal azonosítása, `--base` újraépítés |
| Lane 1 R2 | rendben | igen | GO FOR CAR, feltételekkel | ugyanaz; kozmetikai |
| Lane 1 R3 | rendben | igen | GO FOR CAR, feltételekkel | ugyanaz; elavult limit, `0x1B5` fogyasztók |
| Lane 1 COMBINED | rendben | igen | GO FOR CAR, feltételekkel (nem elsőnek) | ugyanaz; előbb egyenkénti A/B |
| Lane 1 R1U | rendben | igen | GO FOR BENCH-TEST / mérés | vége- és előzési osztályok lazulnak |
| Lane 2 D1a | rendben | igen (2 szó) | GO FOR BENCH-TEST; autóra NO-GO | várhatóan inert; címek javítandók |
| Lane 2 D1b | rendben | igen (2 szó) | NO-GO | inert, és ha élne, túl agresszív |
| Lane 2 D2 | — | — | nem épült, helyesen | — |
| Lane 3 TPF (jelenlegi) | rendben | igen (3 szó + 3 szekció) | NO-GO autóra; GO FOR BENCH-TEST füsttesztként | a szűrő halott (`0x8080E820` ≠ `0x8081E820`) |
| Lane 3 TPF (javítandó) | — | — | új build + új review | árnyék mód, F1/F2, címjavítás |
