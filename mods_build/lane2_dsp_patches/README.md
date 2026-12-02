# Lane 2 — DSP-oldali TSR patchek (F1FT-14F397-BE, TI DM6437 C64x+)

> **Hatáskör:** kizárólag offline build és statikus elemzés. Semmi nincs flashelve, hardvert senki nem érintett. Meglévő fájl nem módosult; minden kimenet ebben a mappában van.
> **Jelölések:** `[VERIFIED]` = ebben a munkamenetben a `tools/dsp/dsp_full.dis`-ben ÉS az inflált binben (`firmware/stock/extracted/F1FT-14F397-BE.dsp_inflated.bin`) is ellenőrizve; `[HYPOTHESIS]` = mérnöki következtetés.
> **Stock alap:** `firmware/stock/F1FT-14F397-BE.VBF`, SHA-256 `fb592c083fdb396880116f612ef0faa694c249f9de545646313283697475f777`. **Rollback minden esetben = ennek a stock VBF-nek a visszaírása.**

## 0. Státusz egy pillantásra

| Artefakt | Fájl | Build/ellenőrzés | Várható hatás az autóban | Ajánlás |
|---|---|---|---|---|
| **D1a** reject-szorzó 0,33→0,20 | `vbf/F1FT-14F397-BE_D1a_rejradius_0p20.VBF` | **OK** (selftest, builder verify, független 6-réteg ellenőrzés, diff = 2 szó, zlib round-trip) | **valószínűleg NINCS** — lásd §1.2 (gyári `reject_mode = 1`, a patchelt kód csak `reject_mode == 2`-nél fut) | csak diagnosztikai célra; előbb XCP-vel mérd a `reject_mode`-ot |
| **D1b** reject-szorzó 0,33→0,10 | `vbf/F1FT-14F397-BE_D1b_rejradius_0p10.VBF` | **OK** (mint fent) | mint D1a | mint D1a |
| **D2** megerősítés 5→3/4 | — | **NEM KÉSZÜLT (szándékosan)** | a doksi szerinti 4 helyes patch **inkonzisztens** lenne (12 fogyasztó), és az „5” nem a megerősítési frame-szám, hanem a nyers detekció-gyűrű kapacitása | §2: helyette mérési terv |
| **D3** candidate thresh | — | **NEM KÉSZÜLT** (opcionális; a slot `+0x30` szemantikája a forrásdoksik közt ellentmondásos, nem tisztáztam) | — | — |
| **Osztály-remap** | — | **NEM KÉSZÜLT — „no useful remap”** (§3) | — | egy jelölt (zóna-vége) mérési feltétellel dokumentálva |
| Ellenőrző eszköz | `tools/independent_verify.py` | OK + negatív teszt (hiányzó szónál `rc=1`) | — | — |

Sub-agenteket nem indítottam: minden lépés szoros, cím-szintű visszaellenőrzést igényelt, a delegált eredményt úgyis újra kellett volna verifikálni.

---

## 1. D1 — reject-szorzó (Reject/Background osztály sugara)

### 1.1 Patch tábla `[VERIFIED]`

Hely: `0x811E34C0` (bank `rej_radii_thresh[]` init), Sec 9: `infl = 0xA930 + (VA − 0x81110220)` (a független ellenőrző a boot-tábla bejárásából is kiszámolja, egyezik).

| Variáns | VA | infl. offset | stock szó | új szó | asm (asm6x → dis6x round-trip) |
|---|---|---|---|---|---|
| stock 0,33f (`0x3EA8F5C3`) | `0x811E354C` / `0x811E3550` | `0x0DDC5C` / `0x0DDC60` | `0x027AE1AA` / `0x021F546A` | — | `MVK.S2 0xF5C3,B4` / `MVKH.S2 0x3EA80000,B4` (asm6x bitre reprodukálja a stock szavakat) |
| **D1a 0,20f** (`0x3E4CCCCD`) | ugyanaz | ugyanaz | ugyanaz | `0x026666AA` / `0x021F266A` | `MVK.S2 0xCCCD,B4` / `MVKH.S2 0x3E4C0000,B4` |
| **D1b 0,10f** (`0x3DCCCCCD`) | ugyanaz | ugyanaz | ugyanaz | `0x026666AA` / `0x021EE66A` | `MVK.S2 0xCCCD,B4` / `MVKH.S2 0x3DCC0000,B4` |

Mindkét szó 32 bites utasítás egy header-es (compact) fetch packetben; a p-bit (bit 0) mindkét új szóban 0, mint a stockban → a packet-szerkezet nem változik (dis6x a patchelt VBF-ből: `logs/D1*_dis6x.log`). Asm forrás: `asm/d1.asm`, round-trip: `logs/D1_asm6x_roundtrip.log`.

### 1.2 Kritikus lelet: a patchelt kód a gyári paraméterekkel valószínűleg nem fut

- `0x811E34C0` első lépése: `LDW *+B10[2],B0` → `CMPEQ.L2 2,B0,B0` (`0x811E34D4`) → `[!B0] BNOP 0x811E3570`. A 0,33-as szorzás és a `rej_radii_thresh[]` kitöltése **csak `cfg[2] == 2` (reject_mode) esetén** fut `[VERIFIED]`.
- `cfg` = SR paraméterblokk `+0x13C` (`SR_ApplyCountryToBanks` hívó: `B4 = B12 + 0x13C`, `0x811B3C4E..0x811B3C58`; validátor `0x811B73F0`: `cfg[2] > 2` → „invalid reject mode”, `cfg[12] > 10` → „useMovingAvg too high”) `[VERIFIED]`. A paraméterblokk DDR-ben `0x8080DCC8` (`0x811F9FA4`) → **reject_mode = `0x8080DE0C`**.
- Bootkor a DSP **feltétel nélkül** a beégetett alapértékeket tölti be: `0x811F9FB0 CALLP 0x811EF560` (A4 = `0x8080DCC8`) `[VERIFIED]`. A default-setterben a `+0x144` (word 81) tárolás: `0x811EF808 STW.D1T1 A2,*+A10[A4]`, ahol `A4 = 81` (`0x811EF7F6`), `A2 = 1` (`0x811EF5EC MVK.L1 1,A2`) → **gyári reject_mode = 1** `[VERIFIED: packet-szemantikájú követés, tools/trace_param_defaults.py, kimenet: sr_param_defaults_trace.txt]`. A futásidejű param-validátor (`0x811EFAEC..0x811EFB10`) érvénytelen (>2) értéknél is **1**-re állítja vissza.
- `rej_radius` (cfg[4] = `+0x14C`) gyári értéke `3,0f` (word 83 = `0x40400000`).
- Más írót a `+0x144`-re célzott kereséssel nem találtam (a default-settert csak `0x811EFA20`, `0x811DFAA0` (másik példány, `0x80A2FB58`) és `0x811F9FB0` hívja; a 46 elemű SigMon jel-leíró `0x81104D40` egyike sem SR-paraméter) — **hogy futásidőben semmi nem írja felül, az erős [HYPOTHESIS]**, nem teljes bizonyítás.

**Következmény:** a D1a/D1b a gyári konfiguráció mellett **várhatóan semmit nem változtat** a viselkedésen (a 0,33-as konstans halott ágon van). Ezért a VBF-ek „build OK”, de **flashelésük csak diagnosztikai értelmű**. A korábbi 03b doksi („D1 magas haszon”) ezt a kaput nem vette figyelembe.

### 1.3 Ha a mérés mégis `reject_mode == 2`-t mutatna

- Hatás `[HYPOTHESIS]`: a Reject/Background osztály (utolsó, K−1) elfogadási küszöbe `0,33·3,0 = 0,99` → D1a `0,60`, D1b `0,30`; a reject osztály ritkábban „nyer” → kevesebb eldobott jelölt → kevesebb kihagyott tábla. A pontos összehasonlítási irányt (`r² < thr` = elfogadás) a `0x811CEB84` belsejében nem verifikáltam.
- Trade-off: **0,20** = mérsékelt (a háttér-küszöb ~40%-kal szűkül, a fals pozitív nő, de a host Rec 13 34×0,6 konfidencia-kapuja még szűr); **0,10** = agresszív (a reject osztály gyakorlatilag csak tökéletes illeszkedésnél nyer; zajos képen, LED-táblánál, reklámtábláknál több téves tábla várható). Első körben a 0,20 javasolt.
- FP-kockázat: közepes (0,20) / magas (0,10).

### 1.4 Mit mérj (XCP/MEAS, olvasás)

1. **Döntő mérés:** `u32 @0x8080DE0C` (reject_mode). Ha `1` → D1 hatástalan, ne foglalkozz vele tovább. Ha `2` → van értelme a D1-nek.
2. `f32 @0x8080DE14` (rej_radius, gyári 3,0) és a bankonkénti `rej_radii_thresh[]` DDR tömb (`0x80A55780..`, `[K−1]` elem: stock 0,99 / D1a 0,60 / D1b 0,30) — csak mode 2-nél töltődik.
3. Hatásméréshez: `0x80A52B3C` (`0x2010`+`0x090`, 8×`0x6C` rekord) `E+0x20` StVO kód / `E+0x2C` conf / `E+0x04` confirmed, azonos útvonalon stock vs patch; számold a megjelenített táblák és a téves kijelzések számát.
4. Visszaellenőrzés flash után: UDS `22 FD 22` 2. szava = `crc_comp` (D1a `0x97B9C848`, D1b `0xAB69B267`; stock `0xA6A09E1D`).

---

## 2. D2 — „megerősítés 5 frame → 3/4”: miért NEM készült VBF

### 2.1 Az „5” valójában a nyers detekció-gyűrű kapacitása `[VERIFIED]`

A track-kontextusban 5 db `0x270` B-os rekord van (`ctx+0x0C .. ctx+0xC3C`, 12 + 5·0x270 = 0xC3C), `ctx+0xC3C` = írt frame-számláló, `ctx+0xC44` = utolsó feldolgozott index. Minden hozzáférés `ctx + 12 + (i mod 5)·0x270` (`_rts_remi` = `0x811FF5E0`) és `i ≥ count − 5` ablak-ellenőrzés. A paraméter-validátor `max_track_length > 5` esetén **5-re vágja** (`0x811EFA74..0x811EFAA0`, „max_track_length too high”), a gyári `max_track_length = 5` (word 51, `+0xCC`) — azaz az 5 egy tárolási plafon, nem megerősítési küszöb.

A 03b doksi 4 helyet sorol fel; a gyűrűnek valójában **12** konstans-fogyasztója van (`logs/D2_ring5_sites.txt`, mind binből visszaolvasva):

| VA | infl. | utasítás | szerep |
|---|---|---|---|
| `0x811B59C0` | `0x0B00D0` (16b) | `MVK.L2 5,B4` | helper `0x811B59A0`: `remi(idx,5)` |
| `0x811B59C4` | `0x0B00D4` | `SUB.D2 B0,0x5,B3` | helper: legrégebbi = count−5 |
| `0x811B5A54` | `0x0B0164` | `[A0] SUB.L1 A3,0x5,A31` | `SRCLUpdateClassHistograms` ablak (belépés) |
| `0x811B5A98` | `0x0B01A8` (16b) | `MVK.L2 5,B4` | `SRCLUpdateClassHistograms` `remi(i,5)` |
| `0x811B5F74` | `0x0B0684` | `[A0] SUB.L1 A3,0x5,A31` | `SRCLUpdateClassHistograms` ablak (hurok) |
| `0x811B69CC` | `0x0B10DC` | `[A0] SUB.L1 A7,0x5,A31` | `0x811B6984` ablak (belépés) |
| `0x811B69F4` | `0x0B1104` | `MVK.L2 5,B4` | `0x811B6984` `remi(i,5)` |
| `0x811B6A50` | `0x0B1160` | `[B0] SUB.S1 A7,0x5,A31` | `0x811B6984` ablak (hurok) |
| `0x811B7494` | `0x0B1BA4` (16b) | `ADD.L1 A0,-5,A1` | helper `0x811B7468`: count−5 |
| `0x811B74A0` | `0x0B1BB0` | `MVK.D2 5,B4` | helper `0x811B7468`: `remi(idx,5)` |
| `0x811B78E8` | `0x0B1FF8` | `[B0] MVK.L2 5,B4` | író `0x811B77D0`: `remi(count,5)` |
| `0x811B78F8` | `0x0B2008` (16b) | `MVK.L2 5,B4` | író: `remi(count+1,5)` |

Ha csak a doksi szerinti 4 helyet írnánk át (pl. 3-ra), az író továbbra is `mod 5` slotba írna, az olvasók egy része `mod 3`-mal olvasna → **más frame-ek rekordjait keverné** (index-aliasing). Ez nem latency-javítás, hanem adatsérülés. A 12 helyes konzisztens csere memóriabiztos lenne (3 slot az 5-ös foglaláson belül), de a késleltetést **nem csökkentené**: a függvények minden frame-ben csak az új rekordokat dolgozzák fel, a gyűrű mélysége csak azt szabja meg, mennyi le-nem-dolgozott múltat tud tárolni.

### 2.2 Mi szabályozza valójában a simítást / megerősítést `[VERIFIED mechanizmus, HYPOTHESIS hatás]`

- **`useMovingAvg`** (cfg[12] = param `+0x16C` = `0x8080DE34`, gyári **10**, a validátor max 10, a második gyűrű `ctx+0xFF8` 10×`0x270` slottal, init `0x811B7388..0x811B73B4`): az osztály-hisztogramok mozgóátlaga. A `0x811B6648` összegzés hossza `min(count, useMovingAvg)` (`0x811B6670 LDW *+B4[12]` → `0x811B668E CMPLT` → `[!B0] MV`). **Új táblánál** (friss track, kis count) ez már eleve rövid ablak → a csökkentés az *első* megjelenés késését várhatóan alig javítja, csak hosszú trackeken gyorsítja az osztályváltást és zajosabbá teszi.
- **`min_track_length`** (param `+0xC4`, gyári **2**, validátor figyelmeztet, ha > 4): a legvalószínűbb megerősítési kapu (2 frame); a fogyasztóját nem azonosítottam. A 2 már most nagyon alacsony.
- A `track+0xC48 == 2` „confirmed” állapot írója továbbra sincs pontosan megjelölve.

**Döntés:** D2-re nincs bizonyítékkal alátámasztott, biztonságos patch → **nem építettem VBF-et.** Ha mégis kísérletezni akarsz: a `useMovingAvg` gyári default a `0x811EF836` 16 bites `MVK.L2 10,B0` (`0x4C27`; pl. 5 → `0xA427`, 6 → `0xC427`, mindkettő ugyanebben a binben más helyen is így dekódol) — ez a gyártó által validált tartományon (1..10) belül marad, de a várható haszon kicsi (fenti indoklás).

### 2.3 Mit mérj D2 előtt

`u32 @0x8080DE34` (useMovingAvg), `u32 @0x8080DD8C` (min_track_length, `+0xC4`), `u32 @0x8080DD94` (max_track_length, `+0xCC`); trackenként `ctx+0xC3C/0xC44/0xC48`; és időbélyeggel a `0x80A52B3C` rekord `E+0x04` (confirmed) felfutását a tábla első detektálásához képest. Ha a confirmed már 2–3 frame után 1, akkor a DSP-oldali késés elhanyagolható, és a valódi késés a host oldalon (Rec 13 új-tábla időzítők, 03b §5c) keresendő.

---

## 3. Osztály-remap tanulmány (Magyarország) — **verdikt: nincs hasznos remap**

### 3.1 Mit ért a host `[VERIFIED]`

A M32R a kimeneti StVO-kódokat `ld24` immediate-ekkel hasonlítja (AG blokk keresés): `282000` 15×, `278200` 7×, `276000` 3× fordul elő; **`270100`/`270200` (zóna eleje/vége) és `274530` egyszer sem** — a sebességhatárokat tartományként (`0x947A4`), a vége-táblákat `0x946E0`, az előzési tilalmakat `0x9381C` láncban kezeli. Értelmezett kimenetek: `274505..274631` (+LED), `278505..278631`, `278200/1`, `278300/1`, `282000/1`, `276000/1`, `277000/1`, `280000/1`, `280100/1`, `281000/1`.

### 3.2 DSP-táblák (binből visszaolvasva)

| Tábla | VA / infl. | tartalom |
|---|---|---|
| Bank 0 LUT | `0x8110FC10` / `0x223988` | `0..7` |
| Bank 1 LUT | `0x8110EDC0` / `0x222B38` | `1,3,5,7,8,9,11,13,15,17,19,20,21,22,29,30,31` |
| Bank 3 LUT (statikus vége) | `0x8110FEF0` / `0x223C68` | `130,131,132,95,148,96` |
| Bank 6 LUT (LED vége) | `0x81110058` / `0x223DD0` | `133,134,135,128,129` |
| Master `[95]` / `[148]` / `[149]` | `0x21ECAC` / `0x21ED80` / `0x21ED84` | `282000` / `270200` / `999990` |

### 3.3 Értékelés HU utakra

- Sebességkorlátozás (10…130), előzési tilalmak, korlátozás vége, minden korlátozás vége: a KRESZ-táblák a bécsi egyezmény szerintiek, **jelentésük azonos** a betanított StVO-osztályokkal → remap nem ad semmit.
- Kiegészítő táblák: a DSP mindent `100000`-re kollapszál, HU (ISO 348) az alapértelmezett „allow-all” maszkot kapja → nincs mit javítani.
- „Lakott terület” (implicit 50) és zóna-eleje: **nincs rájuk betanított osztály**; remappel nem pótolható (új osztály kellene, 03c Q2).
- **Egyetlen jelölt — zóna vége:** Bank 3 raw 4 → `148` = `270200`, amit a host **figyelmen kívül hagy**. Átírható lenne `95`-re (`282000`, „minden korlátozás vége”: LUT szó `0x8110FF00`, infl. `0x223C78`, stock `0x00000094` → `0x0000005F`), hogy egy 30-as zónából kilépve ne ragadjon a „30”. **Nem építettem**, mert (a) nincs bizonyíték, hogy a magyar „Övezet vége” táblát ez az osztály felismeri, (b) nincs bizonyíték, hogy a zóna-eleje egyáltalán „30”-at jelenít meg, (c) a `282000` az előzési tilalmat is törli → téves osztályozásnál valódi tilalmat oltana ki. Feltétel az építéshez: CAN/XCP-log, amelyben HU zóna-vége tábla mellett a `0x80A52B3C` rekordban `E+0x20 = 270200` megjelenik, és előtte a kijelzőn ragadt 30-as látszik.

---

## 4. Ellenőrzési napló (`logs/`)

| Ellenőrzés | Eredmény | Napló |
|---|---|---|
| `build_dsp_vbf.py selftest` (stock round-trip byte-identikus + wbits=11 rekompresszió) | PASS | `00_selftest.log` |
| Build (stock-szó ellenőrzéssel) + builder read-back + dis6x a patch-helyeken | PASS (D1a, D1b) | `D1*_build.log`, `D1*_dis6x.log` |
| `build_dsp_vbf.py verify` (újraparse) | PASS | `F1FT-14F397-BE_D1*_builder_verify.log` |
| **Független** ellenőrzés (`tools/independent_verify.py`, a buildert nem importálja): L1 file_checksum, L2 3×CRC16, L3 wrapper, L4 crc_comp, L5 crc_uncomp, L6 BootNfo CRC; zlib `38cb`/CINFO=3; szigorú wbits=11 inflate + adler32; boot-tábla 21 szekció, pontos terminátor; header/blokk1-2/tail = stock; block-0 hossz `0x17707C` | PASS | `D1*_independent_verify.log` |
| Inflate (wbits 11) → deflate (level 9, wbits 11) round-trip a beágyazott streamre | byte-identikus | ugyanott |
| Bináris diff vs stock inflált kép | pontosan 2 szó (`0x0DDC5C`, `0x0DDC60`) | ugyanott |
| Negatív teszt (hiányzó elvárt szó) | `rc=1`, a verifier jelez | `negtest_missing_word.log` |
| asm6x → dis6x round-trip (stock is reprodukálva) | egyezik | `D1_asm6x_roundtrip.log` |

| VBF | SHA-256 | crc_comp | crc_uncomp | file_checksum |
|---|---|---|---|---|
| D1a 0,20 | `75168822484fa6c90ae87a026ea07607739815273ceb4b5345eb0b1f1339e04e` | `0x97B9C848` | `0xEACDD34C` | `0x0CDE2691` |
| D1b 0,10 | `6b89d47e128ce33f7350807261c0288b5052ff20756e1b5f879eafc3d8a8c815` | `0xAB69B267` | `0x297E3EA3` | `0x01159F3E` |

**Reprodukálás** (az IPMA repo gyökeréből):

```
python -B tools/dsp/build_dsp_vbf.py selftest
python -B tools/dsp/build_dsp_vbf.py build --out mods_build/lane2_dsp_patches/vbf/F1FT-14F397-BE_D1a_rejradius_0p20.VBF --patch-word 0x811E354C:0x027AE1AA:0x026666AA --patch-word 0x811E3550:0x021F546A:0x021F266A
python -B tools/dsp/build_dsp_vbf.py build --out mods_build/lane2_dsp_patches/vbf/F1FT-14F397-BE_D1b_rejradius_0p10.VBF --patch-word 0x811E354C:0x027AE1AA:0x026666AA --patch-word 0x811E3550:0x021F546A:0x021EE66A
python -B mods_build/lane2_dsp_patches/tools/independent_verify.py firmware/stock/F1FT-14F397-BE.VBF firmware/stock/extracted/F1FT-14F397-BE.dsp_inflated.bin <VBF> 811E354C:027AE1AA:<w1> 811E3550:021F546A:<w2>
```

A zlib level 9 / wbits 11 kimenet a Python zlib verziójától függhet; a CRC-k és a SHA-256 a fenti környezetben készültek. Eltérő zlibbel a stream (és így a crc_comp) más lehet, de a független ellenőrző ugyanúgy PASS-t kell adjon.

## 5. Rollback

Bármelyik DSP patch visszavonása: a stock `firmware/stock/F1FT-14F397-BE.VBF` (SHA-256 `fb592c08…f777`) visszaírása; ellenőrzés UDS `22 FD 22` → `crc_comp = 0xA6A09E1D`. A DSP VBF önállóan cserélhető, a host (`F1FT-14F397-AG`) és a cal (`F1FT-14F398-AG`) érintetlen.
