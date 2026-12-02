# Lane 3 — DSP TSR plauzibilitási / kontextus-szűrő (TPF) — DESIGN

> **Cél:** Ford Focus Mk3.5 IPMA (Continental CSF2F0), DSP `F1FT-14F397-BE` (TI DM6437, C64x+).
> **Hatáskör:** 100% offline. Semmi nincs flashelve, hardverhez nem nyúltunk, meglévő fájl nem módosult; minden ebben a könyvtárban van.
> **Jelölés:** `[VERIFIED]` = saját ellenőrzés a `tools/dsp/dsp_full.dis`-ben és/vagy az inflált binárisban (`firmware/stock/extracted/F1FT-14F397-BE.dsp_inflated.bin`) ebben a munkamenetben; `[HYPOTHESIS]` = következtetés, autón mérendő.

---

## 0. Verdikt röviden

**Érdemes megépíteni, de csak kísérleti rétegként, mérsékelt várható haszonnal**, és elsősorban akkor, ha más lane-ek lazítják a felismerési küszöböket (D1 reject-szorzó, R1 Rec 13 0,6→0,45, D3 candidate thresh). Stock küszöbök mellett a hatása kicsi (néhány tized másodperc késleltetés, ritka R1-ejtés). Két szabály maradt meg, minden más javaslatot indoklással elvetettem (§3). A szűrő **csak eldobni / késleltetni tud**, soha nem hoz létre és nem módosít rekordot, és érvénytelen kontextusnál **fail-open**.

---

## 1. Mi áll rendelkezésre a DSP-n (és mi nem)

### 1.1 A szűrt adat: az SR eredménytábla `[VERIFIED]`

- A `SR_BuildResultTable` (`0x811B4FD8`) a táblát **nem** közvetlenül a `0x80A52B3C`-be írja, hanem egy belső pufferbe: mindhárom hívási helyen `A6 = 0x8080E820` (`0x811F9F2C/30`, `0x811FA000/04`, `0x811FA060/68`: `MVK 0xffffe820` + `MVKH 0x80810000`). Az elején `memset(tbl, 0, 219·4)` (`0x811B5058` `MVK 219` → `SHL 2` → `CALLP 0x811FF2C0`, `B4=0`).
- A publikálás a `0x811BDCC0`-ban történik: `memcpy(stack, A4, 876)` (`0x811BDCCE..D4`), majd `CALLP 0x811F1804` → a 0x17-es provider setter a `0x80A52B3C`-be másol (`0x811F180C MVK 0x2b3c`, `MVK 219`/`SHL 2`, `CALLP 0x81200AC0`); ezt olvassa a `0x2010` csomagoló (`0x811F1A78`) → host `+0x090`.
- A `0x811BDCC0` pontosan **3 helyről** hívódik (refs.tsv: `0x811F9F70`, `0x811FA028`, `0x811FA090`), mindhárom helyen ugyanazzal a regiszter-szerződéssel: `A4 = 0x8080E820` (tábla), `B4 = 0x8080EB8C` (képkocka-időbélyeg szó), `A6 = 0x8080EB90` (aux blokk). A `0x811BDCC0` B6-ot nem olvassa.
- Tábla: `0x36C B = 4 + 8×0x6C + 8`; `[0]` = darabszám (0..8); rekord `i` = `+4+0x6C·i`; `+0x364`, `+0x368` záró státuszszavak (host: `0x368` = DSP TSR státusz).
- Rekordmezők (host-olvasás `m32r_tsr_ic_hpi.md §1.2` + DSP-írás `0x811B52C8..0x811B5390`): `E+0x00` track ID (s32), `E+0x04` confirmed (`track+0xC48 == 2`), `E+0x20` 6 jegyű StVO kód (`0x811F11EC` visszatérése), `E+0x2C` conf (f32), `E+0x30` normalizált kiegészítő kód (`100000` = érvényes kiegészítő tábla, `0x811D3760`).
- A master StVO táblát (`0x8110ADB8`, infl. `0x21EB30`, 150×u32) magam olvastam vissza: sebességkorlát `274505..274690` (+ `…6/…1` LED/VMS variáns), korlát vége `278505..278691`, `278200/278201/278300/278301`, `282000/282001` (minden tilalom vége), `276000/276001`, `277000/277001` (előzni tilos / tgk), `280000/280001/280100/280101`, `281000/281001` (vége), irány-/zóna-táblák (`209xxx..222xxx`, `270100/270200`), „nem osztályozott” `274990/274991/278990/278991/209990`, sentinel `999990`; outer fallback `801000..807000`, `800990`. **Település eleje/vége (StVO 310/311) nincs** → erre a szűrő nem épít (az a NAVI-fúziós lane dolga).

### 1.2 Kontextus a DSP-n `[VERIFIED]`

| Kontextus | Hol | Bizonyíték |
|---|---|---|
| **v_ego (m/s, f32)** | `0x80A54B94`, valid szó `0x80A54BB0` (`==1`) | setter `0x811D99A8` (érték csak `valid==1`-nél íródik, a valid szó mindig), hívja a `0x2008`-kicsomagoló `0x811F5730`-nál a payload `[26]/[27]` szavaival; getter `0x811DA0B4`; a `0x811E2AA8` frame-enkénti átvevő `[-27.7, +83.3]` m/s-ra ellenőrzi; `0x811D9E68` ×3.6 (`0x40666666`) km/h-ra vált |
| Saját előzmény | szűrő-állapot a szabad DDR2-ben | §5 |
| Képkocka-időbélyeg | `*(0x8080EB8C)` | `0x811BDCEE..F0` `LDW *B4` → heartbeat `frame_ts` |

**Nincs** a DSP-n: térkép, úttípus, település-státusz, sávszám/lehajtó-geometria. Yaw rate / kormányszög a `0x2008`-ban van, de egy „kanyar nélkül” feltétel itt nem ad megbízható jelet (§3).

### 1.3 Ami a hoston már véd (nem duplikáljuk) `[VERIFIED, m32r_tsr_ic_hpi.md]`

- Osztályonkénti konfidencia-kapu Rec 13 34×`0.6` (`0x9AE88`, két ponton).
- Tracker + perzisztencia (új 5 s, recent/aged távolság-táblák), 0xFB vége-jelzés csak valódi korlát után.
- NAVI fúzió: alacsony sebességű plauzibilitás-felülírás (`0x92854..0x92930`: v<70 km/h, térkép ≤50 és kamera 101..249 → térkép-érték).
- Két feltétel nélküli jelölt esetén **a magasabb** érték nyer (`P+0x275 = 1`) — ez a laza küszöböknél veszélyes irány, ezért a DSP-oldali szűrő az emelő (permisszív) jelzéseket szigorítja.
- A host tracker belseje (`0x96310`) **nincs dekódolva**, így nem tudjuk, a host mennyire debounce-ol; a DSP-oldali kapu ettől függetlenül garantált, mérhető minimum.

---

## 2. A megvalósított szabályok

Jelölés: `L` = sebességkorlát km/h, `last` = utoljára átengedett feltétel nélküli korlát (0 = ismeretlen), `streak` = az adott track ID egymást követő (≤3 hívás kihagyás) azonos kódú észleléseinek száma.

| # | Szabály | Mit csinál | Hatás |
|---|---|---|---|
| **R1** | Sebesség-plauzibilitás | `SPEED` rekord, `L ≤ 40`, v_ego érvényes, és `v_ego_kmh > 2·L + 50` → **eldob** (minden képkockán, amíg fennáll) | 5→60, 10→70, 15→80, 20→90, 25→100, 30→110, 35→120, 40→130 km/h felett |
| **R2** | Aszimmetrikus stabilitási kapu | `streak < need` → **késleltet** (eldob, amíg a stabilitás össze nem gyűlik). `need = 2` korlátozó jelzésnél (`L ≤ last`, előzni tilos), `need = 3` megengedő jelzésnél (`L > last` vagy ismeretlen `last`, bármely „vége” tábla) | 1 ill. 2 hívás késés (~66/~130 ms @15 Hz) |

Állapotfrissítés: átengedett feltétel nélküli (`E+0x30 ≠ 100000`) korlát(ok) minimuma → `last`; átengedett korlát-vége / minden-tilalom-vége → `last = 0` (ha ugyanazon képkockán korlát is átment, a korlát nyer). A döntések a képkocka eleji `last` pillanatképpel számolnak (determinisztikus).

Nem kezelt osztály (irány, zóna, „nem osztályozott”, outer fallback, sentinel, ismeretlen kód) és `track ID ≤ 0` → **változatlanul átmegy, állapot nélkül** (fail-open).

### 2.1 Miért pont ezek a számok

- **R1 `2·L+50`, csak `L ≤ 40`:** szándékosan laza. Elkapja az autópálya/autóút melletti lehajtó-, pihenő-, párhuzamos szervizút-táblák (30/40) és a zajból 10–30-ra osztályozott jelöltek tipikus esetét gyorsforgalmi tempónál. Legális szűkítésnél (útépítés 130→110→90→70→50→40, falu 90→50/30) a járműsebesség a táblánál messze a küszöb alatt van; az R1 csak akkor ejt el valódi táblát, ha a vezető a korlát több mint duplája + 50 km/h-val halad el mellette — ilyenkor a host a korábbi (szintén lépcsőzetesen csökkentett) értéket mutatja tovább. `L ≥ 45`-re nincs R1 (a küszöb ≥140 km/h lenne, a haszon elhanyagolható).
- **R2 2/3:** a laza küszöbök tipikus hamis jelöltje 1–2 képkockás „villanás” vagy track-en belüli osztály-villogás (pl. 80↔30 számjegy-tévesztés). Villogó track egyik osztálya sem ér el `streak ≥ 2`-t → mindkettő ki. Valódi tábla 50–90 km/h-n 1–3 s-ig látható (15–45 hívás), így 1–2 hívás késés gyakorlatilag észrevehetetlen a host 5 s-os időzítői mellett.
- **GAP_MAX = 3:** 1–2 kihagyott képkocka (takarás) nem nullázza a streaket; 3 hívásnál hosszabb kiesés után újrakezdés.
- **Hiszterézis nélküli `last`:** nincs lejárat — egy régi alacsony `last` legfeljebb 2 helyett 3-at kér; ez nem tud „beragadni”.

---

## 3. Javasolt szabályok értékelése (mi maradt ki és miért)

| Javaslat | Döntés | Indoklás |
|---|---|---|
| Sebesség-plauzibilitás v_ego ellen | **Megtartva (R1), konzervatívan** | A DSP-n megbízható, valid-flaggel és tartomány-ellenőrzéssel elérhető m/s érték van. |
| „130 → 30 pár másodpercen belül, kanyar nélkül” ugrás-szabály | **Elvetve** | (a) Nagy sebességnél az R1 már lefedi; (b) alacsony sebességnél (dugó az autópályán) legális is lehet (útépítés); (c) a „kanyar nélkül” a DSP-n csak yaw/kormányszögből jönne — egy lehajtó vagy enyhe ív nem különíthető el egy egyenes szakasz melletti táblától; (d) a „previous confirmed limit” valódi értéke a hoston van, nem a DSP-n. Hamis tiltás itt valódi kiesést okozna. |
| Emelésnél 2 konzisztens megerősítés | **Megtartva (R2) — track-szintű értelmezéssel** | „Két külön tábla” megkövetelése megölné a legális emeléseket (sok helyen csak egy tábla van); helyette ugyanazon track 3 egymást követő azonos osztályú észlelése. |
| „Minden tilalom vége” helyes kezelése | **Megtartva** | Megengedő → `need = 3`; R1 nem vonatkozik rá (130 km/h-nál is legális); átengedéskor `last = 0`. Korlát-vége (`278xxx`, `2782xx/2783xx`) ugyanígy. |
| Ambiguitás: villogó tracknél csak az alacsonyabbat engedni | **Beolvadt R2-be** | Külön szabályként „túl alacsony” hamis kijelzést okozhatna (távoli rossz olvasat + közeli jó olvasat); R2 a villogó tracket egészében visszatartja, a stabil szakaszt átengedi. |
| `E+0x04` (confirmed) megkövetelése | **Elvetve, csak telemetria** | Nem tudjuk, a host használja-e a nem megerősített rekordokat; ha igen, ez nagy felismerés-vesztés lenne. A telemetria (`unconfirmed`) megméri. |
| Konfidencia (`E+0x2C`) küszöb a DSP-n | **Elvetve** | A host Rec 13 kapuja ugyanezt teszi és kalibrációból állítható (lane 1). |
| Ország/egység alapú kapuk | **Elvetve** | HU a default csoportban; mph-régióban az R1 csak szigorúbb irányba téved (30 mph-t 30 km/h-ként kezel), ami itt nem releváns. |

---

## 4. Do-no-harm és fail-open

1. A kimenet a bemenet **bitre azonos másolata**, amelyből rekordok **hiányozhatnak**: a darabszám csökken, a túlélők eredeti sorrendben tömörítődnek, a felszabadult slotok nullázódnak (pontosan úgy, ahogy a stock `memset` a nem használt slotokat hagyja). A `+0x364/+0x368` záró szavak és a darabszámon túli slotok érintetlenek. Rekordot nem hoz létre, mezőt nem módosít.
2. A DSP saját táblája (`0x8080E820`) **soha nem íródik** — a publisher egy privát, szűrt másolatot kap. A DSP tracker/hisztogram állapota így érintetlen.
3. Fail-open: darabszám > 8 → változatlan másolat; v_ego `valid ≠ 1`, negatív, NaN/Inf vagy > 83.3 m/s → R1 kimarad; nem kezelt osztály / `ID ≤ 0` → átmegy; ha a hook bármi mást kap A4-ben, mint `0x8080E820`, érintetlenül továbbadja és semmit nem ír.
4. Állapot-sérülés (pl. bootkor szemét a DDR-ben): magic + ~magic ellenőrzés → újrainicializálás; ha a magic véletlenül stimmel, a sérült törzs legfeljebb **engedékenyebbé** teszi a szűrőt (nagy streak → azonnal átmegy), vagyis a stock viselkedés felé hibázik. Teszt: `init_random_garbage_state`, `init_valid_magic_corrupt_body`, `now_counter_wrap`.
5. Nincs olyan állapot, amely tartósan mindent elnyelne: R2 késleltetése tracken belül korlátos (≤ 2 hívás), R1 állapotmentes és csak érvényes v_ego mellett hat.

---

## 5. Implementáció

### 5.1 Hook (a stock kódban pontosan 3 szó) `[VERIFIED]`

| VA | infl. offset | stock szó | stock jelentés | új szó | új jelentés |
|---|---:|---:|---|---:|---|
| `0x811F9F70` | `0xF4680` | `0x1F87AC13` | `CALLP.S2 0x811BDCC0,B3` | `0x120C1413` | `CALLP.S2 0x81300000,B3` |
| `0x811FA028` | `0xF4738` | `0x1F879413` | `CALLP.S2 0x811BDCC0,B3` | `0x120BFC13` | `CALLP.S2 0x81300000,B3` |
| `0x811FA090` | `0xF47A0` | `0x1F878813` | `CALLP.S2 0x811BDCC0,B3` | `0x120BF013` | `CALLP.S2 0x81300000,B3` |

Kódolás: `cst21 = (target − (VA & ~0x1F)) / 4` a bits[27:7]-ben; az alsó 7 bit (`0x13`: p-bit=1, s=1, op) és a felső nibble változatlan → a fetch-packet header és a párhuzamos csomag nem sérül. A stock szavak visszakódolása `0x811BDCC0`-t ad (képlet-validáció), az új szavakat a builder TI `dis6x` visszaolvasása `CALLP.S2 0x81300000,B3`-ként mutatja (`logs/builder_verify.txt`).

### 5.2 Cave és RAM

| Mi | Cím | Méret |
|---|---|---:|
| `.tpf_entry` (`tpf_publish_hook`) | `0x81300000..0x8130007F` | 128 B |
| `.text` (`tpf_run`, inline szűrő) | `0x81300080..0x81300C1F` | 2976 B |
| `.const` (R1 küszöbtábla) | `0x81300C20..0x81300C3F` | 32 B |
| Szűrt tábla (privát) | `0x80C80000` | 876 B |
| `tpf_state_t` | `0x80C80400` | 272 B |
| `tpf_telem_t` (BCACHE_wbInv-vel visszaírva) | `0x80C80800` | 64 B |

- A cave **szándékosan `0x81300000`**, nem a T30/T33 által használt `0x81221200`, és a RAM `0x80C80000` (nem a T30/T33 `0x80A70000` telemetria) → a többi lane/proto patchével kombinálható. A stock boot-táblában ezekre a tartományokra 0 szekció és 0 hivatkozás van (saját bejárás: 21 szekció, `refs.tsv`, `MVKH` keresés).
- Minden új szekció read-only, a `0x81000000..0x813FFFFF` CODE SEG CRC tartományba futásidőben semmi nem ír (a CRC önreferenciás, belső frissítés nem kell — doc 01 §3.2).
- Nincs RTS-hívás, nincs B14 (DP) hozzáférés, nincs SPLOOP / DINT / RINT / MVC (`--disable_software_pipeline`, a megszakítás-állapothoz nem nyúl), nincs osztás/modulo (`floor(d/5) = (d·13108)>>16`, 0..200-ra egzakt), nincs lebegőpontos művelet (az f32 sebességet bitmintaként, előjel/tartomány-ellenőrzés után egészként hasonlítja — pozitív IEEE-754 értékeknél ez monoton).
- Külső hívások: csak a stock publisher (`0x811BDCC0`) és a DSP/BIOS `BCACHE_wbInv` (`0x8121BA10`, `L2WIBAR` — `dsp_symbols.tsv` VERIFIED; a stock is így hívja pl. `0x811C9AD4`-ről).

### 5.3 Büdzsé

- **Kód:** 3136 B a ~1,87 MB-os cave-ből. Tömörített VBF: `comp_len` 1 464 038 B (stock 1 535 836 B; a wbits=11 újratömörítés miatt még kisebb is) — a `0x200000` korlát messze.
- **Ciklus:** a C64x+ szimulátorban mért maximum **5263 ciklus/hívás** (cache-stall nélkül, a két külső stub 2×20 ciklusával). ~2,2 KB adatforgalom (be/ki tábla + állapot + telemetria) DDR2 cache-miss-ekkel becsülten < 20 000 ciklus ≈ **< 35 µs @600 MHz**, a 66 ms-os ciklus < 0,05%-a `[HYPOTHESIS a cache-részre]`.
- **Stack:** a hook keret 16 B (B10 + A11:A10), a `tpf_run` keret nélküli, a `BCACHE_wbInv`-t tail-callként hívja → a publisher alatti többlet-mélység **16 B**.

### 5.4 Párhuzamosság

A 3 hívási hely különböző kontextusból jön (`0x811F9E60`: függvénypointer `0x811FE3C4`-ről — SR képkocka-callback; `0x811F9FA0`: `TSK_ACTL_main` ágból `0x811FA744`; `0x811FA044`: nincs direkt hívó). Mindhárom ugyanazt az egyetlen stock táblát (`0x8080E820`) építi és publikálja, tehát a stock tervezés már feltételezi a sorosítást; a privát pufferek ugyanezt a feltételezést öröklik, új versenyhelyzet-osztályt nem hoznak `[HYPOTHESIS a stock sorosításra]`.

---

## 6. Ellenőrzési mátrix

| Szint | Eszköz | Eredmény |
|---|---|---|
| Python referencia-modell (normatív) | `model/tpf_model.py` | — |
| Host C (ugyanaz a `tpf_core.h`, gcc `-Wall -Wextra -Werror`) | `host/tpf_host.dll` + ctypes | bit-egyezés minden képkockán |
| **A valódi C64x+ cave bináris** (a `.out` TI `dis6x` listáján futtatva, ciklus-szintű interpreterrel, a valódi hook-belépési ponton át) | `model/c64sim.py` | bit-egyezés minden képkockán (tábla + állapot + telemetria), ABI/stack/memória-szerződés |
| Osztályozó kimerítő teszt | 8707 kód host-C vs modell | PASS |
| Szcenáriók (szemantikai elvárásokkal) | 33 determinisztikus szcenárió + hook pass-through teszt + 2×3000 képkocka fuzz (összesen 6169 képkocka a szimulátoron) | PASS |
| Mutációs teszt (a teszt „foga”) | 3 C-, 2 szimulátor-, 1 modell-mutáns | mind elkapva |
| Builder | `selftest`, 6 integritási réteg, `dis6x` visszaolvasás | PASS |
| Független stock-vs-mod diff (saját VBF/zlib/boot-tábla parser) | `build.py` §5 | csak a 3 hook-szó + 3 cave-szekció különbözik |

Részletek és ami offline **nem** tesztelhető: `README.md`.
