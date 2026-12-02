# 03b — TSR „cheap tweaks": jelzőtábla-felismerés olcsó állítható pontjai (statikus RE, csak DSP patch + Rec 13 kalibráció)

> **HIBAJEGYZÉK (független review, 2026-12-02, `mods_build/REVIEW_lanes_1_3.md`):** (1) az R2/5c "5 s-ig elrejti az új táblát" állítás **hamis**: az 5000 ms csak a marker hossza, a kijelzést nem késlelteti; (2) D2 (5→3 frame) **nem végezhető el** négy hely átírásával, a ring-bufferek mérete is 5-höz kötött (12 hely); (3) D1 valószínűleg inert (`reject_mode` alapértéke 1, `0x8081DE0C`). A §5 és §6 ennek megfelelően javítva/áthúzva; a szövegtörzs régi "késő tábla ellen R2" mondatai érvénytelenek.
>
> **Célpont:** Ford Focus Mk3.5 IPMA, Continental `CSF2F0` — TI TMS320DM6437 C64x+ DSP (`F1FT-14F397-BE`) + M32R host (`F1FT-14F397-AG`), kalibráció `F1FT-14F398-AG` Rec 13.
> **Hatáskör:** 100% statikus elemzés. Nincs flash, nincs patchelt firmware — ez a dokumentum csak patch-pontokat ír le.
> **Jelölések:** `[VERIFIED]` = közvetlen bizonyíték (VA + a `dsp_full.dis` szó + az inflált bin bájtja egyaránt ellenőrizve ebben a munkamenetben); `[HYPOTHESIS]` = mérnöki következtetés. Minden VA C64x+ virtuális cím; az „infl. offset” a [firmware/stock/extracted/F1FT-14F397-BE.dsp_inflated.bin](/d/FF3.5%20firmware%20mods/_github_staging/IPMA/firmware/stock/extracted/F1FT-14F397-BE.dsp_inflated.bin) fájlon belüli ofszet.
> **Infl. offset szabály** `[VERIFIED]` (a boot-tábla bejárásával, 21 szekció): Sec 9 kód (`0x81110220..`, file off `0xA930`): `infl = 0xA930 + (VA − 0x81110220)`; Sec 15 const (`0x81000000..`, file off `0x113D78`): `infl = 0x113D78 + (VA − 0x81000000)` — minden alábbi címhez a binből kiolvasott szó egyezik a disassemblyvel.
> **Reseal/patch-formátum:** lásd [01_lane_tuning_and_reseal.md](01_lane_tuning_and_reseal.md) §3 (`build_dsp_vbf.py build --patch-word VA:stock_word:new_word`, 6 CRC réteg automatikus, önreferenciás CODE SEG CRC miatt belsőleg semmit nem kell frissíteni). A cal-oldali (Rec 13) tételekhez elég a `F1FT-14F398-AG` VBF-et újraírni — DSP patch NEM kell hozzájuk.
> **Források:** [dsp_sr_classifier_math.md](../../re/dsp_sr_classifier_math.md) · [dsp_tsr_pca_qda_uart_meas.md](../../re/dsp_tsr_pca_qda_uart_meas.md) · [m32r_tsr_ic_hpi.md](../../re/m32r_tsr_ic_hpi.md) · [cal_100pct_field_map.md](../../re/cal_100pct_field_map.md) §5 · [tools/dsp/dsp_full.dis](../../../tools/dsp/dsp_full.dis) · [IPMA_BIBLE.md](../../IPMA_BIBLE.md) §4.4/§5.3

---

## 1. Elutasítási sugár (reject radius) 0,33× — patch helye

A `SRCLApplyPcClassifier` utófeldolgozása (`0x811DD0B0`) minden banknál az utolsó osztályt (`K−1` = Reject/Background) szigorúbb sugárral kezeli: a `0x811E34C0` függvény (reject-mód `cfg[2]==2`, kapu: `0x811E34D4` `CMPEQ.L2 2,B0,B0`) a `0..K−2` osztályoknak `cfg->rej_radius`-t, az utolsó osztálynak `0,33f × rej_radius`-t ír a `rej_radii_thresh[K]` DDR tömbbe.

| Mező | Érték |
|---|---|
| Patch hely (alsó szó) | VA `0x811E354C` — `MVK.S2 0xfffff5c3,B4`, szó `0x027AE1AA`, infl. offset `0xDDC5C` [VERIFIED: binből kiolvasva] |
| Patch hely (felső szó) | VA `0x811E3550` — `MVKH.S2 0x3ea80000,B4`, szó `0x021F546A`, infl. offset `0xDDC60` [VERIFIED] |
| Konstans | `B4 = 0x3EA8F5C3` = **0,33f** |
| Szorzás | `0x811E3554` `CALLP 0x8121ECE0` (f32 szorzás `0,33f × cfg->rej_radius`), infl. `0xDDC64` [VERIFIED] |
| Tárolás az utolsó osztályhoz | `0x811E356C` `STW.D1T1 A1,*-A4[1]`, infl. `0xDDC7C` [VERIFIED] |
| Hívóhelyek | init: `0x811E3F10..0x811E3F6C`; runtime bankonként: `0x811B7070` / `0x811B70B8` / `0x811B7104` (mind a 7 fő bankra) [VERIFIED] |

**Jelenlegi kódolás:** MVK+MVKH pár; az MVK/MVKH 16 bites immediate mező a szó bits[22:7]-ben van (a `0,33f`-re való visszaalakítás bitpontosan reprodukálja a stock `0x027AE1AA`/`0x021F546A` szavakat [VERIFIED]).

**New-word példa** (0,33f → 0,10f = `0x3DCCCCCD`, azaz a reject osztály még szorosabban kötött, hogy nyerhessen):

| Cél | float bits | MVK.S2 szó (`0x811E354C`) | MVKH.S2 szó (`0x811E3550`) |
|---:|---:|---:|---:|
| stock 0,33f | `0x3EA8F5C3` | `0x027AE1AA` | `0x021F546A` |
| 0,20f | `0x3E4CCCCD` | `0x026666AA` | `0x021F266A` |
| **0,10f** | `0x3DCCCCCD` | `0x026666AA` | `0x021EE66A` |
| 0,0f (reject soha nem nyer) | `0x00000000` | `0x0200002A` | `0x0200006A` |

**Hatás:** a kisebb szorzó miatt a Reject/Background osztály csak extrém közeli `r²`-nél fogadható el → kevesebb jelöltet dob el az osztályozó → **kevesebb kihagyott tábla** (missed signs). [VERIFIED: a konstans és a tárolási lánc; HYPOTHESIS: a pontos elfogadási irány a [dsp_sr_classifier_math.md](../../re/dsp_sr_classifier_math.md) §3.4 `r_k² = ‖y−e_k‖²` képlete alapján, ahol a kisebb küszöb szigorúbb elfogadást jelent.]
**Kockázat (false positive):** közepes — a zaj/nem-tábla jelöltek nagyobb eséllyel jutnak valódi osztályba; a kijelzés előtt még ott a host Rec 13 34×0,6 konfidencia-kapuja (`0x9AE88` → `0xA1354`/`0x965E4`), ami szűri a megjelenést [VERIFIED: m32r_tsr_ic_hpi.md §1.6]. 2 szavas csere, visszaállítható.

---

## 2. Candidate-stage küszöbök (osztályozó szinten)

Három, kód-immediate-ként állítható küszöb van a jelölt-feldolgozó láncban (`TSR_CandidateStage_a` `0x811B79EC` / `TSR_CandidateStage_b` `0x811B7B28` → `SRCLApplyPcClassifier` `0x811DD1F0`):

| # | Küszöb | VA / infl. offset | Stock kódolás | Új érték példa |
|---|---|---|---|---|
| 2a | PC-deszkriptor `thresh` = **0,5f** (slot `+0x30`), minden bank initjében | bank 0: `0x811E35A8` (infl. `0xDDCB8`, szó `0x02801FA8` = `MVK.S1 0x003f,A5`) + `0x811E35BA` (infl. `0xDDCCA`, szó `0x300C1E82`, alsó 16 bit `0x1E82` = `SHL.S1 A5,0x18,A5`) → `0x3F000000`; tárolás `0x811E35CC` (infl. `0xDDCDC`) [VERIFIED]. Ugyanez a minta a többi banknál `0x811E358C..0x811E3AE8`-ben [VERIFIED: dsp_sr_classifier_math.md §3.1, `thresh = 0.5f` mind a 7 banknál] | `0,5f` `MVK+SHL` párban (2 szó) | 0,4f (`0x3ECCCCCD`): a `MVK+SHL` párt cserélni `MVK.S1 0xCCCD,A5` + `MVKH.S1 0x3ECC0000,A5`-re (2 szó, asm6x-szel ellenőrizendő; a builder a stock szót ellenőrzi) |
| 2b | Top-m szelekció konstansa `J(m) = (Σy − 0,5)/m`-ben a **0,5f** | `0x811DCFE8`: `MVK.S2 63,B4` (16 bites `0xFA33`) + `0x811DCFEA`: `SHL.S2 B4,0x18,B4` (16 bites `0x1E03`) → `0x3F000000` [VERIFIED] | egy 32 bites fetch-szó két 16 bites utasítása | kisebb `m`-bias: a `63`-at (0,5f) csökkenteni, pl. 0,25f-hez `31` (`0x1F`) — asm6x [HYPOTHESIS az új szóra, a stock szó binből olvasva] |
| 2c | Top-m plafon: `m ≤ min(10, K)` | `0x811DD098` `CMPLT.L1 10,A12,A0` + `0x811DD0A0` `MVK.L1 10,A12` (bin szó `0xC628A358`) [VERIFIED] | 16 bites immediate | cap 10→pl. 14 (több osztály egyidejű megtartása) — asm6x [HYPOTHESIS az új szóra] |

**Hatás:** 2a/2b csökkentése több, gyengébben illeszkedő jelöltet enged át a rendezésen → **kevesebb kihagyott tábla** alacsony konfidenciánál. **Kockázat:** közepes false-positive (a host 0,6-os kapuja és a 0x94478 „unclassified” statisztika még véd); 2c emelése több egyidejű jelöltet tart meg → zsúfolt kereszteződésben segít, zajban ront.

---

## 3. Minimális tábla-méret / maximális távolság (ROI-sáv és méretkapu)

Két külön szint:

**(a) Jelölt-méret kapu a candidate stage előtt** (`0x811B77D0..0x811B79EC`): a jelölt ROI rekord `+0/+1` mezőiből méretet képez, és összehasonlítja a futásidejű paraméter-struktúra `+0xB78` mezőjével:

```
0x811B78B4  LDW *+A14[1],A1        ; infl. 0xB1FC4, szó 0x00B82264 [VERIFIED]
0x811B78B8  LDW *+A14[0],A0
0x811B78C2  LDW *B4[0],B3          ; B3 = ctx+0xB78 = min méret küszöb, infl. 0xB1FD2 [VERIFIED]
0x811B78C6  SUB.L1  A0,A1,A0
0x811B78CC  ADD.L2X 1,A0,B13       ; B13 = méret = rec[0] − rec[1] + 1 (px)
0x811B78D4  CMPLT.L2 B13,B3,B0     ; ha méret < küszöb → elvetés ág, infl. 0xB1FE4, szó 0x000DAAFB [VERIFIED]
```

A tényleges küszöbérték nem kód-immediate, hanem a `p_params_day` stílusú paraméter-struct (`+0xB78`) része — ugyanezt az offsetet olvassa a shape-kód is (`0x81193428`, `0x81196798`, `0x811979C4`, …) [VERIFIED]. Tehát a minimális tábla-méret (ami a **maximális távolság** egyenértéke: messzebb = kisebb px) vagy ROM paraméterből, vagy a `0x811B78D4` compare-ot átíró kódpatch-csel állítható. Egy-szavas patch opció: a `CMPLT` helyett fix immediettel hasonlítani — ehhez 2 szó kell (új utasítás), ezért inkább [HYPOTHESIS] szinten ajánlott.

**(b) TSR ROI sáv (függőleges képsáv = közelség/hatótáv):** az `sr_roi_imgproc.c` (`0x811A0B00..0x811A3B00`) a kamera-geometriából sorokat képez; a sávszélek kód-immediate-ként:

| VA | infl. offset | szó | konstans |
|---|---|---|---|
| `0x811A996C` | `0xA407C` | `0x0200822A` | `260` (0x104) sor [VERIFIED] |
| `0x811A9AD4` | `0xA41E4` | `0x01808C28` | `280` (0x118) sor [VERIFIED] |
| `0x811AA620` / `0x811AA6BC` | `0xA4D30` / `0xA4DCC` | `0x0280822A` / `0x02808C2A` | `260` / `280` ismételve [VERIFIED] |
| környező sorok | `0x811A998A` (`228`), `0x811A994C` (`256`), `0x811A99C0` (`288`), `0x811A9A10` (`300`), `0x811A9A50` (`236`), `0x811A9A88` (`268`), `0x811A9AB4` (`276`), `0x811A9AF4` (`308`) | — | a sáv alsó/felső határai [VERIFIED] |

A sáv felső (kisebb y = messzebbi) sorszáma adja a **maximális felismerési távolságot**, az alsó (nagyobb y) a közeli levágást; a sávba eső minimális blob-méret pedig a min. tábla-méret. [HYPOTHESIS: a sor→távolság megfeleltetés a `focalPointY too high/low` projekciós függvényhez (`0x811B4234..0x811B4624`) tartozik.]
**Hatás:** a sáv felső határának emelése (pl. 260 → 240) több, messzebbi táblát enged be → **kevesebb későn észlelt tábla**. **Kockázat:** közepes — több kis, zajos régió jut be a pipeline-ba, nő a CPU-terhelés és a false-positive; a `verifyShape` (`0x8119A3C0`) és a méretkapu szűr tovább.

---

## 4. Időbeli megerősítés (hány frame kell egy táblához) — 5-frame histogram/gyűrű

A DSP trackerenként **5 bejegyzéses** előzménygyűrű van (`0x270` = 624 B track-stride, `0x811B69F8` `MVK.S1 0x0270,A0` [VERIFIED]):

| Site | VA / infl. offset | szó a binben | jelentés |
|---|---|---|---|
| `MVK.L2 5,B4` a histogram-frissítő (`SRCLUpdateClassHistograms` `0x811B59F4`) elején | `0x811B5A98` / `0xB01A8` | `0x1072A627` (alsó 16 bit `0xA627` = `MVK.L2 5,B4`) [VERIFIED] | gyűrű mélysége = **5** |
| `SUB.L1 A3,0x5,A31` a gyűrű tetején (levágás 5 fölött) | `0x811B5F74` / `0xB0684` | `0xCF8F6058` [VERIFIED] | max 5 bejegyzés marad |
| `SUB.L1 A7,0x5,A31` a track-gyűrűnél | `0x811B69CC` / `0xB10DC`, szó `0xCF9F6058`; és `0x811B6A50` / `0xB1160`, szó `0x2F9F61A1` [VERIFIED] | ugyanez a jelölt-track gyűrűn | 5 frame-os ablak |
| megerősített flag olvasása | `0x811B52CC` `LDB *+B12[B31],B0` (`B31=0x0C48`) / infl. `0xAF9DC`, szó `0x0033EAA6`; `0x811B52D2` `CMPEQ.L2 2,B0,B0` / `0xAF9E2`, szó `0x22F64027`; eredmény `E+0x04`-be `0x811B52D4` / `0xAF9E4`, szó `0x002822F6` [VERIFIED] | `track+0xC48 == 2` → `confirmed_flag` a `0x2010+0x090` rekordban (`SR_BuildResultTable` `0x811B4FD8`) |

Tehát: egy jelölt akkor „confirmed”, ha a track `+0xC48` bájtja eléri a 2-t, miközben a megelőző **5 frame**-et egy gyűrűben tartja a DSP (kb. 5 × 30 ms ≈ **150 ms** plusz késleltetés a felismerés és a host felé jelentés között 33 fps mellett). A `+0xC48 == 2` írási helye a tracker alfüggvényeiben (`0x811B5FA8..0x811B6110` környéke) van — [HYPOTHESIS] a pontos STB-cím, az olvasási oldal viszont [VERIFIED].

**Patch opció:** az `5` csökkentése (pl. 3) a `0x811B5A98`-nál és a két `SUB …,0x5`-nél (`0x811B5F74`, `0x811B69CC`, `0x811B6A50`) rövidíti a megerősítési ablakot → **kisebb kijelzési késés** (late signs). A 16 bites MVK/SUB immediate új szó szerinti kódolását asm6x-szel kell ellenőrizni (a stock szavak binből [VERIFIED]); a `--patch-word` builder ezt automatikusan validálja. **Kockázat:** alacsony–közepes — zajos képnél hamarabb „megerősít” egy-egy falsum jelöltet; a host oldali konfidencia-kapu és perzisztencia még véd.

---

## 5. Rec 13 (M32R kalibráció) karok — DSP patch NÉLKÜL (csak a `F1FT-14F398-AG` cal VBF-et kell újraírni)

Rec 13 flash címe `0x009071B0`, block-fájl (`F1FT-14F398-AG.block00.0x00902000.bin`) alap `0x902000` → a táblázatban szereplő `cal+XXXX` = fájl offset `0x51B0 + XXXX`-nek felel meg. Minden alábbi stock érték byte-ra ellenőrizve ebben a munkamenetben [VERIFIED].

| Kar | cal offset (flash VA / file off) | stock | fogyasztó (M32R) | hatás állítgatáskor |
|---|---|---|---|---|
| **5a. 34 osztály-konfidencia küszöb** `tsr_sign_conf_thresh` f32[34] | `cal+0x000` (`0x9071B0` / file `0x51B0`) | 34 × **0,6f** (`3F19999A` BE) | `0x9AE88(id,P)` → kapuk `0xA1354` (nyers DSP rekord) és `0x965E4` (kiválasztott jelölt) | **csökkentés (pl. 0,6→0,45 `0x3EE66666`)**: a 0,45–0,6 közötti konfidenciájú valódi táblák is átmennek → **kevesebb kihagyott tábla** |
| **5b. Perzisztencia távolságok** `tsr_persist_dist_tbl_kph_m` f32[37][2] / `_mph_` | `cal+0x0A8` (`0x907258` / file `0x5258`) és `cal+0x1D0` (`0x907380` / file `0x5380`) | soronként min/max m (pl. 5 km/h: 100/200; 100: 1500/4500; 36. sor előzés: **1100/2200**) | `0x9AF84(value,col)` → életciklus `0xA6564` mode 0/2 | **max emelése** → a tábla tovább marad kijelezve az utolsó észlelés után („nem tűnik el túl hamar”); min emelése → hamarabb „aged” |
| **5c. Új-tábla időzítők** `u16[3]` / `u16[4]` | `cal+0x098` (`0x907248` / file `0x5248`) és `cal+0x09E` (`0x90724E` / file `0x524E`) | **5000, 5000, 5000** / **5000×4** (ms!) | `P+0x276..0x283` életciklus `T` (`0xA6564` mode 0..3) ÉS `cal+0x09E[0]` → fusion cfg `+0x16` (`0x9363C`) | **5000→1000** (`0x03E8`): a NAVI-fúziós „new” fázis (`0x93264..0x93338`) 5 s helyett 1 s-ig rejti (lifecycle 0 → érték `0xFC`) az új táblát → **kevésbé késő kijelzés** fúziónál |

**Melyik adja a legtöbbet kihagyott/késő táblára?** [VERIFIED alapokon következtetve]
- **Kihagyott (missed) táblára: 5a, a 34×0,6 küszöb.** Ez a host egyetlen kijelzési konfidencia-kapuja mindkét ponton (nyers rekord és kiválasztott jelölt); 0,6 alatt a DSP által már érzékelt táblát is eldobja. Csökkentése közvetlenül konvertál „érzékelt de eldobott” → „kijelezett” táblákat. A DSP oldali 0,33× reject-szorzó (§1) ugyanebbe az irányba hat, de csak a jelölt-szinten.
- **Késő (late) táblára: ~~5c `cal+0x09E[0]` 5000 ms-ja a fúziós útvonalon (ott ténylegesen elrejti 5 s-ig az új táblát)~~ — ÉRVÉNYTELEN, lásd hibajegyzék; a late-ellenes kar valójában nincs a cal-ban.** Marad: a DSP 5-frame megerősítése (§4, ~150 ms) — ez utóbbi csak DSP patch-csel csökkenthető. Tisztán kamera-úton az 5000 ms csak a „new” fázis hossza, a kijelzés azonnal megy (state 3 → CAN lifecycle 0) [VERIFIED: m32r_tsr_ic_hpi.md §1.8.3/§1.8.5].
- **5b perzisztencia** nem új táblák felismerését, hanem a már kijelzett tábla megtartását javítja (max emelése).

---

## 6. Rangsor (haszon/kockázat és effort szerint)

DSP-oldali tételek (mindegyik `--patch-word` szintű, reseal: [01_lane_tuning_and_reseal.md](01_lane_tuning_and_reseal.md) §3):

| # | Tétel | VA / infl. offset | stock → új | effort | haszon (missed/late) | FP kockázat |
|---|---|---|---|---|---|---|
| D1 | Reject-szorzó 0,33×→**0,10×** | `0x811E354C`/`0x811E3550` / `0xDDC5C`/`0xDDC60` | `0x027AE1AA,0x021F546A` → `0x026666AA,0x021EE66A` | 2 szó | magas (kevesebb eldobott jelölt) | közepes (host 0,6 kapu még véd) |
| D2 | ~~Megerősítés 5 frame→3~~ **NEM MEGVALÓSÍTHATÓ ÍGY** | `0x811B5A98` / `0xB01A8` (+ `0x811B5F74`, `0x811B69CC`, `0x811B6A50`) | stock szavak binből VERIFIED; új szó asm6x | **JAVÍTVA (review): az 5 a ring-buffer méretéhez is kötött (12 helyen); csak a 4 hely átírása a pufferek sérüléséhez vezetne.** Elvetve, amíg a teljes függőségi térkép nincs meg | közepes | magas |
| D3 | Candidate `thresh` 0,5f→**0,4f** (bankonként) | `0x811E35A8`/`0x811E35BA` / `0xDDCB8`/`0xDDCCA` (+6 bank) | `0x02801FA8`+`0x1E82` → MVK+MVKH pár | 2 szó/bank | közepes | közepes |
| D4 | ROI-sáv felső sor 260→**240** (max táv nő) | `0x811A996C` / `0xA407C` (+`0x811AA620`/`0x811AA828`) | `0x0200822A` → imm 240 (0xF0) | 1–3 szó | közepes (messzebbi táblák) | közepes (több zaj) |
| D5 | Min. méret kapu (`ctx+0xB78`) | `0x811B78C2`/`0x811B78D4` / `0xB1FD2`/`0xB1FE4` | küszöb runtime structból jön; compare átírás 2 szó | közepes | alacsony–közepes | alacsony |

Rec 13 (M32R cal) tételek — **DSP patch nélkül**:

| # | Tétel | cal offset / file off | stock → új | haszon | kockázat |
|---|---|---|---|---|---|
| R1 | 34× konfidencia küszöb | `cal+0x000` / `0x51B0` | 34×`0x3F19999A` → pl. `0x3EE66666` (0,45f) | **legnagyobb missed ellen** | közepes FP (kijelzés előtt nincs több kapu) |
| R2 | Új-tábla timer fúziónál | `cal+0x09E[0]` / `0x524E` | `5000` (`0x1388`) → `1000` (`0x03E8`) | **JAVÍTVA (független review 2026-12-02): kozmetikai.** Az 5000 ms csak az "új tábla" marker hossza, a táblát nem rejti el 5 s-ig; késés ellen nem hat | alacsony |
| R3 | Perzisztencia max | `cal+0x0A8`/`cal+0x1D0` / `0x5258`/`0x5380` | max oszlop emelése | közepes („tovább marad”) | alacsony |

**Ajánlott sorrend kihagyott/késő táblára (javítva a független review után, 2026-12-02):** R1 (0,6→0,45; a car aktuális cal-jára építve, külön, A/B naplózással) → R3 → D1 csak pad-teszt (valószínűleg inert: `reject_mode` alapértéke 1, címe `0x8081DE0C`, DSP-memória XCP-n nem olvasható). R2 kozmetikai, D2 elvetve, D3/D4/D5 nincs megépítve.

---

## 7. Nyitott pontok

- A `ctx+0xB78` min-méret és a `p_params_day` (`tol_center_x/y`, string `0x8110D380`/`0x8110D3AA`) ROM-paraméter struktúra pontos címe és értéke még nincs Sec 15-ből kiolvasva — a D5-höz kell.
- A `track+0xC48 == 2` írási hely pontos STB címe a trackerben (`0x811B5FA8..0x811B6110`) még nincs megjelölve [HYPOTHESIS].
- A 16 bites immediate-ek (D2, D4) új szóit asm6x/dis6x round-trip kell igazolni a builder `--patch-word` ellenőrzése előtt.

