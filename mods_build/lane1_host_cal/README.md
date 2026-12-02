# Lane 1 — TSR host-oldali (M32R, Rec 13) kalibrációs tweakek

> **Célpont:** Ford Focus Mk3.5 IPMA (Continental CSF2F0), kalibráció `F1FT-14F398-AG`, Rec 13 (`TSR_HOST`, 0x35C B, `cal+0x51B0`, flash `0x009071B0`).
> **Állapot:** CSAK OFFLINE build. Semmi nincs flashelve, hardverhez nem nyúltunk. Meglévő fájl nem módosult; minden kimenet ebben a könyvtárban van.
> **Jelölések:** `[VERIFIED]` = ebben a munkamenetben a `tools/dsp_work/WS5/host.lst`-ben és/vagy a binárisban saját szemmel ellenőrizve; `[LIVE]` = az autó saját CAN-logjaiból (`D:\FF3.5 firmware mods\CAN logs`, 31 fájl) mérve; `[HYPOTHESIS]` = következtetés.

## 1. Kimenetek

| Fájl (`out/`) | Tartalom | file_checksum | Állapot |
|---|---|---|---|
| `F1FT-14F398-AG_TSR_R1_CONF045_SEL.VBF` | R1 szelektív: 10 sebességosztály küszöbe 0,6 → 0,45 | `D95E864E` | OK (4/4 réteg, validátor PASS) |
| `F1FT-14F398-AG_TSR_R1U_CONF045_ALL.VBF` | R1U egyenletes: mind a 33 olvasott küszöb 0,6 → 0,45 | `A2326FD4` | OK — **nem ajánlott** (lásd 3.1) |
| `F1FT-14F398-AG_TSR_R2_NEWPHASE1000MS.VBF` | R2: `cal+0x09E[0]` 5000 → 1000 ms | `A59F9D76` | OK — hatása kozmetikai (lásd 3.2) |
| `F1FT-14F398-AG_TSR_R3_PERSIST_MAX.VBF` | R3: perzisztencia-max emelése 20..95-ös tábláknál (km/h + mph tábla) | `4EDA89F5` | OK |
| `F1FT-14F398-AG_TSR_COMBINED_R1_R2_R3.VBF` | R1 (szelektív) + R2 + R3 | `321B92CD` | OK |

Minden VBF mellett: `.manifest.json` (patch-lista), `.block00.0x00902000.bin` (kicsomagolt cal blokk), `.schema.json` (a `cal_schema.json` másolata, amelyben CSAK a Rec 13 négy érintett mezőjének elvárt értéke és a Rec 13 CRC-je frissült — a validátor ezzel bizonyítja, hogy semmi más nem mozdult).

Eszközök: [build_tsr_host_cal.py](build_tsr_host_cal.py) (a meglévő `tools/m32r/build_ahb_signfix_cal.py` 4-rétegű receptjét importálja, nem másolja és nem módosítja), [verify_lane1.py](verify_lane1.py) (független ellenőrző, közös kód nélkül), [VERIFY_LOG.md](VERIFY_LOG.md), [build_log.txt](build_log.txt), [evidence/](evidence/) (CAN-log elemzések).

```
python -B build_tsr_host_cal.py                                   # mind az 5 variáns, stock alapra
python -B build_tsr_host_cal.py --base <AZ AUTÓN LÉVŐ CAL.VBF> --variant COMBINED --out <új.VBF>
set PYTHONIOENCODING=utf-8 && python -B verify_lane1.py           # független ellenőrzés -> VERIFY_LOG.md
```

### ⚠ Alap-VBF figyelmeztetés
A cal VBF a **teljes** 0x640D B-os kalibrációs blokkot írja. A stock alapra épített fájlok flashelése **visszaírja gyárira az esetleg már felvitt LKA/LCA/AHB cal-modokat** (pl. `firmware/patched/cal/*REC5*`, `*SIGNFIX*`). Ha az autón már módosított cal van, a buildert azzal futtasd `--base`-szel: a builder csak a Rec 13-at érinti, és megtagadja a buildet, ha az alap nem ellenőrizhető 4/4 rétegen vagy ha a Rec 13 érintett mezői nem stock értékűek.

## 2. Patch-tábla

Minden cím: `flash = 0x902000 + 0x51B0 + Rec13_off`. Teljes lista: `out/*.manifest.json` és [VERIFY_LOG.md](VERIFY_LOG.md).

| Tweak | Rec13 off (flash) | stock | új | hatás | kockázat |
|---|---|---|---|---|---|
| R1 | `+0x010,+0x018,+0x020,+0x028,+0x030,+0x038,+0x040,+0x048,+0x050,+0x060` (`0x9071C0..0x907210`) = 30,40,50,60,70,80,90,100,110,130 km/h | `3F19999A` (0,6) | `3EE66666` (0,45) | a 0,45–0,6 konfidenciájú, DSP által már felismert táblák is átjutnak a host kapuján → kevesebb kihagyott tábla | közepes: téves értékek (pl. 80↔30 tévesztés) gyakrabban jutnak ki; csak kijelzés |
| R1U | `+0x000..+0x080` (33 elem) | 0,6 | 0,45 | mint R1, de a ritka/veszélyes osztályokra is | magas: vége-táblák (0xFB → limit eltűnik), előzési tilalom, 10/15/20/25…, „+1” (VMS) osztály is lazul |
| R2 | `+0x09E` (`0x0090724E`) | `1388` (5000 ms) | `03E8` (1000 ms) | a „new” fázis (CAN lifecycle 0) 5 s → 1 s, kamera- és fúziós úton is. **A tábla megjelenését NEM gyorsítja** (3.2) | alacsony; IPC-függő kozmetika |
| R3 | km/h tábla `+0x0C4..+0x13C` (16 sor), mph tábla `+0x1EC..+0x264` (13 sor), csak a max oszlop | pl. 50: `44960000` (1200 m) | 20–45: 2000 m; 50–75: 3000 m; 80–95: 4000 m (`max(stock, cél)`) | a kijelzett limit tovább marad meg, ha nincs ismétlő tábla (település átszelése) | közepes: kimaradt vége-/új tábla esetén az elavult limit tovább látszik |
| — | `+0x098` u16[3] | 5000×3 | **változatlan** | lásd 3.2 | — |

R3 részletesen (km/h tábla; `min` változatlan): 20/25/30/35: 400→2000; 40/45: 600→2000; 50/55: 1200→3000; 60/65: 1400→3000; 70/75: 1600→3000; 80/85: 2200→4000; 90/95: 2600→4000 m. 5/10/15 és ≥100 (már 4500–8400 m), valamint a 36. sor (előzési tilalom 1100/2200) változatlan. Az mph táblán ugyanez a szabály a sorindex (táblaszám) szerint, csak ahol a stock max kisebb a célnál.

## 3. Kódbizonyítékok és döntések

### 3.1 R1 — konfidencia-küszöbök `[VERIFIED]`
- Másolás: `0x9A5EC..0x9A60C` ciklus, 34 szó `cal+0x000` → `P+0x8C` (P = `0x82A4B8`).
- Leképezés `0x9AE88`: páratlan ID → `P+0x10C` (idx 32, **elsőként** vizsgálva, `0x9AE94 rem`); 282000/1 → idx 31; 280000/1/280100/1 → idx 30; 276000/1 → idx 29; 278300/1 és 278505..278631 → idx 28; 278200/1 → idx 27; egyébként `0x947A4` érték 10..140 → idx `(v−10)/5` (`0x9AF48..0x9AF70`); minden más → küszöb 0. Idx 33-at senki nem olvassa (ezért R1U is csak 0..32-t ír).
- Fogyasztók (`bl.l 0x9AE88`): `0xA134C` (nyers DSP rekord) és `0x965D8` (kiválasztott jelölt) — mindkettő „accept ha conf ≥ thr”.
- Szelektivitás indoklása: csak a Magyarországon szabványos 10-es többszörös limiteket lazítjuk 30..130 között (120 kivéve). A 10/15/20/25/35…-ös és 140-es osztályok, a vége-táblák (téves „vége” = a limit eltűnik), az előzési tiltás/vége, és a páratlan „+1” (változtatható jelzésű / VMS) osztály maradnak 0,6-on, mert ott a téves pozitív drágább.
- [HYPOTHESIS] Hogy 0,45 a jó érték, csak méréssel dönthető el (a DSP konfidencia-eloszlása ismeretlen) — lásd 5.

### 3.2 R2 — miért csak `+0x09E[0]`, és miért nem gyorsít `[VERIFIED]` + `[LIVE]`
- Kicsomagolás: `0x9A870..0x9A894` `cal+0x098` u16[3] → `P+0x276/0x278/0x27A`; `0x9A89C..0x9A8C0` `cal+0x09E` u16[4] → `P+0x27C/0x27E/0x280/0x282`. Közvetlen olvasás: `0x9363C lduh r0,@(0x9E,r1)` → fúziós `cfg+0x16`.
- Fogyasztók az életciklus-gépben `0xA6564` (`0xA65A4..0xA65F0`): mode 0 (sebességlimit) → `P+0x27C` = **`cal+0x09E[0]`**; mode 1/4 (`0xFB` vége-kijelzés) → `P+0x276` = `cal+0x098[0]`; mode 2 (előzési tilalom) → `P+0x282` = `cal+0x09E[3]`; mode 3 (tilalom vége) → `P+0x278` = `cal+0x098[1]`. Továbbá `P+0x27C`-t olvassa `0xA6500` (túllépés-rövidítés) és `0xA68A0` (`0xA67B8`). `P+0x27A/0x27E/0x280`-at a TSR tartományban (`0x90000..0xA8000`) senki nem olvassa.
- **Mit jelent a 5000 ms?** Az `0xA6564` új táblánál azonnal `state 3`-at ad (CAN lifecycle **0** = „new”), az **érték azonnal kimegy** a `0x1B5 b6`-ra; T ms után `state 2/1` (CAN 1/2). A fúziós blokk `0x93264..0x93338`: amíg a slot-akkumulátor (`0x8058C8/0x8058CC`, új értéknél nullázódik `0x931F0..0x93260`) < `cfg+0x16`, az `Out` lifecycle-mezőjét (`+0x08`/`+0x18`) **0-ra** írja (`0x9329C..0x932A0`), utána a 0-t 1-re (ha az érték ≠ `0xFB`). Az értéket **nem** rejti el — a `03b_tsr_cheap_tweaks.md` §5 „elrejti (lifecycle 0 → érték 0xFC)” állítása téves: `0xFC` csak a *belső* state 0-nál (lejárt) jön.
- `[LIVE]` ([evidence/can_lifecycle_durations.txt](evidence/can_lifecycle_durations.txt)): új táblánál a `0x1B5 b5[6:5]` lifecycle 0 medián **4,94–4,98 s**, utána 1, az érték végig látszik. A `0xFB` kijelzés medián **5,06 s** (= `cal+0x098[0]`).
- Döntés: **`cal+0x098` stock marad** — `[0]` a „korlátozás vége” kijelzés hossza (1 s-ra vágva alig látszana), `[1]` a tilalom-vége hossza, `[2]` nem olvasott. `cal+0x09E[1..3]` is marad. R2 értéke 1000 ms (≥ 16 ciklus a 60 ms-os ütemből; a lejárati logika `timer ≥ T ÉS distance ≥ max` miatt az alacsonyabb T a lejáratot gyakorlatilag nem befolyásolja, mert 5 s alatt egyik max sem érhető el 144 km/h alatt).
- Következmény: R2 csak a „new” jelölés hosszát rövidíti (hogy az IPC ezt mire használja — kiemelés/animáció —, nincs bizonyítva). **A „késő tábla” gondot nem ez okozza**; a késés a DSP felismerésben/trackerben van (03b §4: 5-frame gyűrű, DSP patch kell).

### 3.3 R3 — perzisztencia `[VERIFIED]`
- Másolás `0x9A8C8..0x9A908` (`cal+0xA8` → `P+0x284`, 37×2 f32) és `0x9A910..0x9A950` (`cal+0x1D0` → `P+0x3AC`). Lookup `0x9AF84`: `5 ≤ v ≤ 180`, sor `(v−5)/5`, `In[4]==1` → mph tábla, különben km/h; col 0 = min, col 1 = max.
- `0xA6564` (`0xA6688..0xA6718`): T után ha `distance ≥ max` → state 0 (lejárt, érték `0xFC`); különben `< min` → state 2, egyébként 1. A távolság újra-észlelésnél (event 3) nullázódik.
- Mindkét tábla patchelve, mert `[LIVE]` a `0x1B5 b2` 2026-11-27-én `0x09` (egységbit beállítva), 11-29-én `0x01` volt — az egységjelző tehát változhat, és mph módban az mph tábla él. [HYPOTHESIS] a bit-sorrend (b2[4:3]) értelmezése; XCP-vel ellenőrizendő (`In[4]` = `0x82A014`).
- `[LIVE]` A 31 logban egyszer sem jelent meg `0xFC` a `b6`-on, azaz lejárat nem fordult elő a rögzített utakon — R3 haszna eddig nem igazolt, csak hosszabb ismétlő-tábla nélküli szakaszon jön elő.

## 4. (b) Település-bejáró 50 km/h csak kalibrációval, a NAVI-fúzión át? — **NEM**

Bizonyítékok:
1. **A fúzió már fut az autóban** `[LIVE]`: a `0x1B5 b2[2:0]` (TSR status) mind a 114 540 keretben **1** („fusion ran”, `0x923FC`). A master-kapu `cfg.byte[0]` = config byte `0x82D8DF` = **As-Built DE02[3]** (`0x93594..0x935AC` → `0xB38C4`, blokk `0x82D8DC` = DE02, NVM 0x119) — ez nem kalibráció, és már be van kapcsolva.
2. **A térkép-limit megérkezik** `[LIVE]`: HS `0x17E` jelen van; a kód a `b6[6:2]` mezőben [HYPOTHESIS a bitpozícióra, de erős korreláció]: térkép 50 ↔ kijelzett 50 26 396 keret, térkép 90 ↔ 90 30 194 keret ([evidence/can_map_vs_display.txt](evidence/can_map_vs_display.txt)).
3. **Mégis üres marad a kijelző térkép=50 mellett** `[LIVE]`: 7 szakasz 3,9–58,7 s hosszan `0x17E`=50 és `0x1B5 b6`=`0xFF`, 3–42 km/h-s városi haladás közben ([evidence/can_map_display_runs.txt](evidence/can_map_display_runs.txt), [evidence/speed_during_map50_blank.txt](evidence/speed_during_map50_blank.txt)). A gyári fúzió tehát nem tölti ki a kamera-üres slotot a térkép értékével.
4. **A létező helyettesítő utak kódban rögzített feltételűek** `[VERIFIED]`:
   - Alacsony-sebességű felülírás `0x92854..0x92930`: csak ha a térkép-érték `< 51` (`0x928D8 cmpui #51`) ÉS a kijelzett slot `101..249` (`0x928EC cmpui #101`, `0x928F4 cmpui #250`) — mph-ban `<31`/`61..249`. A `0xFF`/`0xFC` slot (255/252) **kiesik**. Kalibrálható csak a sebességküszöb `cal+0x358` (70 km/h) és az egységforrás `cal+0x355`.
   - Mód-13 helyettesítés `0x92E6C..0x92E94`: csak ha a primer érték `0xFB`; a mód-belépés `Out+0x10 == 1`-et (feltételes típus) kíván, amit `0xA7220` a primer slotra sosem állít. `[LIVE]` `0xFB` után (térkép 30, 5,1 s) nem a térkép-érték, hanem `0xFF` következett.
   - A többi térkép→primer író (`0x93024..0x93040`, `0x930E0..0x930E4`, `0x93190..0x93194`) belső állapotszavaktól (`0x8058E5/EF/F0/ED`, döntésszó `sp+0x2B`) és az `N` struktúrától (`0xA5F24`, nincs bejárva) függ; egyik feltétele sem `Rec 13` mező.
5. A kamera település-táblát nem ismer (03a §2.3: nincs `310xxx/311xxx` a DSP master táblában), a host a `310` értéket `0xFF`-re blankolja (`0xA536C`).

Következtetés: kalibrációval nem érhető el; nem építettem hozzá VBF-et. Járható utak (nem ennek a lane-nek a hatásköre): host-kódpatch a fúzióban („slot `0xFF`/`0xFC` és térkép-kód érvényes → primer = térkép-érték”, pl. a `0x928EC` alsó határ `101`→`0` és felső `250`→`256` mellett a `cmpui #51` küszöb megtartása), vagy DSP-oldali új osztály (03c). Feltáratlan cal-kar: `cal+0x347` (1 → 2: „104-es” út a „105-ös” helyett) — szemantikája nincs dekódolva, vakon nem javaslom.

## 5. Mit mérj az autón flash után (XCP / CAN)

| Mit | Hol | Elvárt |
|---|---|---|
| Rec 13 betöltődött | XCP `P` = `0x82A4B8`: `+0x8C+4k` (küszöbök), `+0x27C` (u16), `+0x284..` / `+0x3AC..` (f32) | R1: idx 4,6,…,24 = 0,45; R2: `+0x27C` = 1000; R3: pl. `+0x284+9*8+4` = 3000,0 |
| Fúziós cfg | `0x82AA68`: `+0x00` (DE02[3], várhatóan 1), `+0x16` (u16) | R2-nél 1000 |
| Egység | `In[4]` = `0x82A014` (0 km/h, 1 mph) | eldönti, melyik perzisztencia-tábla él |
| Konfidenciák | nyers rekordok a `0xA11A4` trackerben: rekord `+0x20` ID, `+0x2C` conf (`0xA1344..0xA1358`; a rekordtömb báziscíme nincs kitűzve — a `0x82A0F8` eredmény-másolatból indulj ki); kiválasztott jelölt `0x829BF0` (ID) / `0x829BF8` (conf) (`0x965CC..0x965E8`) | a 0,45–0,6 közötti conf-ú elfogadások száma/helyessége |
| Slot állapot | `0x8059F0 + 32·slot`: `+0x14` timer, `+0x18` távolság, `+0x1C` state; fúziós akkumulátor `0x8058C8/0x8058CC` | R3: a távolság túlnőhet a régi max-on lejárat nélkül |
| CAN, műszer nélkül | HS1 `0x1B5`: `b6` érték, `b5[6:5]` lifecycle, `b2[2:0]` status; `0x17E` `b6[6:2]` térkép-kód | `evidence/*.py` szkriptek újrafuttatása az új logokra: R2-nél lifecycle 0 ≈ 1 s; R1-nél kevesebb „térkép=X, kijelző 0xFF/más” szakasz; `0xFB` továbbra is ≈ 5 s |

Javasolt sorrend: R1 (szelektív) egyedül → mérés 1–2 hét → R3 → ha kell, COMBINED. R1U-t csak mérési céllal.

## 6. Visszaállítás
Rollback = a korábbi cal VBF visszaflashelése: gyári esetben `firmware/stock/F1FT-14F398-AG.VBF` (file_checksum `0676391F`), ha az autón módosított cal volt, akkor **annak** a VBF-je. Csak a cal blokk íródik; a host/DSP firmware érintetlen.

## 7. Ellenőrzés összefoglaló
[VERIFY_LOG.md](VERIFY_LOG.md): stock 4/4 réteg + `parse_cal_schema.py` PASS; mind az 5 kimenetre: VBF újra-parse (1 blokk, `0x902000`, `0x640D`), header csak a `file_checksum` értékében tér el, L1/L2/L3/L4 újraszámolva egyezik (független implementáció: `zlib` JAMCRC, `binascii.crc_hqx` CRC16), a stockhoz képesti bájt-diff **kizárólag** a szándékolt mezőkben + a Rec 13 index-CRC-ben (`cal+0x118..0x11B`) + BootNfo+0x1C-ben van, a szándékolt értékek visszaolvasva egyeznek, a validátor a patchelt-elvárású séma-másolattal PASS, a gyári sémával pedig csak a szándékolt mezőkön és a Rec 13 CRC-n jelez hibát.
