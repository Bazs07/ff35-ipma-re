# 03c — TSR osztály-remap és új jelzőtábla-osztály lehetőségei (statikus RE, kis slice)

> **Célpont:** Ford Focus Mk3.5 IPMA, Continental `CSF2F0` — TI DM6437 DSP (`F1FT-14F397-BE`) `SR*` osztályozó + M32R host TSR (`F1FT-14F397-AG`).
> **Hatáskör:** 100% statikus elemzés. Nincs flash, nincs hardver-hozzáférés, **meglévő fájl nem módosul**, csak ez a dokumentum jön létre.
> **Jelölések:** `[VERIFIED]` = közvetlen bizonyíték (cím/offset + forrás); `[HYPOTHESIS]` = mérnöki következtetés. Minden DSP VA C64x+ virtuális cím; az „infl. offset” a `firmware/stock/extracted/F1FT-14F397-BE.dsp_inflated.bin` (0x224480 B) fájlon belüli ofszet. Sec 15 leképezés `[VERIFIED]` (doc 01 fejléc): `infl = 0x113D78 + (VA − 0x81000000)`.
> **Bemenetek:** [docs/IPMA_BIBLE.md](../../IPMA_BIBLE.md) §5 · [docs/re/dsp_sr_classifier_math.md](../../re/dsp_sr_classifier_math.md) · [docs/re/dsp_sr_classes.json](../../re/dsp_sr_classes.json) · [docs/re/dsp_tsr_pca_qda_uart_meas.md](../../re/dsp_tsr_pca_qda_uart_meas.md) · [docs/mods/dsp/01_lane_tuning_and_reseal.md](01_lane_tuning_and_reseal.md) · [docs/mods/dsp/04_dm6437_hw_headroom.md](04_dm6437_hw_headroom.md) · [docs/re/m32r_tsr_ic_hpi.md](../../re/m32r_tsr_ic_hpi.md) · célzott grep: [tools/dsp/dsp_full.dis](../../../tools/dsp/dsp_full.dis), [tools/dsp/refs.tsv](../../../tools/dsp/refs.tsv), [tools/dsp/build_dsp_vbf.py](../../../tools/dsp/build_dsp_vbf.py), bináris olvasat `F1FT-14F397-BE.dsp_inflated.bin`.

---

## Q1 (Medium) — Meglévő osztály remap másik kimeneti kódra; „Hungary group”-ban tiltott osztály engedélyezése

### 1.1 A leképezési lánc (hol van a mapping table)

A nyers bank-osztályból (`raw c`) a kijelzett StVO kódig három tisztán **adat** (Sec 15 `.const`) tábla visz, kódmódosítás nélkül patcheölhető:

```
raw c ──class_id_lut[c]──▶ global idx ──master StVO table[idx]──▶ 6-jegyű StVO ──▶ 0x2010+0x090 E+0x20
   (per-bank, i32[K])      (0x811DD1A0)      main: 0x8110ADB8 (150×u32)      suppl: 0x8110D818 (56×u32)
```

| Tábla | VA | infl. offset | Tartalom (binárisból visszaolvasva) |
|---|---:|---:|---|
| Bank 0 `class_id_lut` (K=8) | `0x8110FC10` | `0x223988` | identity `0..7` [VERIFIED] |
| Bank 1 `class_id_lut` (K=17) | `0x8110EDC0` | `0x222B38` | `[1,3,5,7,8,9,11,13,15,17,19,20,21,22,29,30,31]` [VERIFIED] |
| Bank 2 / 3 / 4 / 5 / 6 LUT | `0x8110EE08` / `0x8110FEF0` / `0x8110F100` / `0x8110F138` / `0x81110058` | `0x222B80` / `0x223C68` / `0x222E78` / `0x222EB0` / `0x223DD0` | lásd math doc §6 [VERIFIED] |
| Suppl. aktív (EU Case 0/3, K=9) LUT | `0x8110F8A8` | `0x223620` | `[2,38,52,53,30,12,13,14,55]` [VERIFIED] |
| Main master StVO (150×u32) | `0x8110ADB8` | `0x21EB30` | `[0]=0x43049=274505 … [29]=0x43620=276000 … [149]=0xF4236=999990` sentinel [VERIFIED] |
| Suppl. master StVO (56×u32) | `0x8110D818` | `0x221590` | `[55]=0x18A7E=100990` reject [VERIFIED] |
| Outer fallback (0x811F1070) | `0x811F1070` | Sec 9, `0x304DE8` | `801000..807000, 800990` [VERIFIED math doc §1] |

A remapet a kód a `0x811DD1A0`-n végzi: `LDW *+A12[3],A7` (A7 = `clf+0x0C` = LUT pointer) majd `LDW *+A7[A5],A0` = `lut[raw]` [VERIFIED dis]. A global idx → StVO lépés a `0x811F11EC(outer, inner)` → `0x811F1070` → `0x8110ADB8[inner]` lánc [VERIFIED refs: 0x811F1084 K-ref a `0x8110ADB8`-ra; 0x811F1200 CALL `0x811F1070`]. Kimenet: `SR_BuildResultTable` (`0x811B4FD8`) írja a `0x80A52B3C` (= `0x2010+0x090`) 8×`0x6C` rekordot: `E+0x20` = 6-jegyű StVO, `E+0x2C` = conf, `E+0x30` = suppl kód (a `0x811D3760` minden érvényes suppl kódot `100000`-re kollapszál), `E+0x3C` = országkapuzott suppl conf (`0x811D39A0`) [VERIFIED math doc §5].

**Verdikt Q1a — IGEN, tiszta adatpatch.** Egy osztály másik kimeneti kódra remapelhető a `class_id_lut` vagy a master tábla 1-4 szavának átírásával (pl. bank 3 `270200` „end of zone” helyett `282000`-t kapna: LUT `0x8110FEF0` +4 B és/vagy `0x8110ADB8[idx]` egy u32). Sec 15 a CODE SEG CRC tartományban van, de a CRC önreferenciás (bootkor újraszámolja `0x10800018`-ra), így **belső CRC-t nem kell frissíteni** [VERIFIED doc 01 §3.2]; a reseal egy paranccsal megvan: `tools/dsp/build_dsp_vbf.py build --patch-word ...` [VERIFIED doc 01 §3.3]. **Korlát:** a host M32R a StVO ID-ket kód-compare láncokban értelmezi (`0x946E0/0x94744/0x947A4/0x9381C`, suppl `0x950E0` + 22 elemű ROM lista `0xE3FD4`) [VERIFIED m32r_tsr_ic_hpi §1.5] — tehát olyan cél-ID-t kell választani, amit a host már ért (pl. `276000` előzni tilos, `282000` összes tiltás vége), különben M32R kódpatch is kell. **Ráfordítás: órák, kockázat alacsony** (adatbájt, nincs flow-változás; visszaállítás = stock szó visszaírása).

### 1.2 „Hungary group” — mi tilt le osztályt országonként, és mi HU-ra

- Országtábla: `0x81101710`, 245×24 B (infl `0x215488`), loader `0x811B3B1C..0x811B3CC0` [VERIFIED]. **Magyarország (ISO 348) = 98. entry, infl `0x215DB8`:** `+0x00=348, +0x04=1, +0x08=1, +0x0C=2, +0x10=0, +0x14=7` [VERIFIED közvetlen bináris olvasat]. A `+0x14` eloszlás `{7: 237, 0:1, 1:1, 2:1, 3:1, 4:1, 5:1, 6:2}` — a 7 a „default/EU” csoport, tehát **HU az alapértelmezett csoportban van**, semmi speciális nem tilt le [VERIFIED].
- DSP-oldali országfüggő kapuk: (i) suppl. konfidencia-kapu `0x811D39A0`: 8 explicit ISO maszk (40 AT, 56 BE, 250 FR, 276 DE, 380 IT, 442 LU, 620 PT, 724 ES) + **default `0xFFFFFFFF`**; HU nincs a 8 között → **minden suppl bit engedélyezve HU-ra** [VERIFIED math doc §5.2]; (ii) bank-switcher `0x811B7018`: a futásidejű bank-ID-ket `0x80A3A2C0[1..3]`-ból olvassa, Bank 1 csak `{0,2}`, Bank 2 `{0,3}`, Bank 3 `{0,7}` ID-t fogad, máskor `"invalid classifier id"` log (`0x8110FF98`) + a lefordított EU bankkészlet töltődik [VERIFIED math doc §4.1 + dis 0x811B7018..0x811B7120]; (iii) 33 rendezett bájtlista `0x81102E66..0x811036F1` (infl `0x216BDE`), az SRFS `0x81102E08` bázishoz kötve — **fogyasztója nem található** (refs.tsv-ben a bázisra csak az SRFS init `0x8119D15C/0x8119D184` hivatkozik, amely a `{0x81028ACC, 0x81102E08}` párt írja be) [VERIFIED negatív keresés; HYPOTHESIS: országonkénti érvényes-osztály listák, W1 §8.3 nyitott pont].
- Host-oldali „letiltás”: Rec 13 34×`0,6` konfidencia-küszöb (`0x9AE88`) — egy osztály cal-patch-csel effektíve letiltható (küszöb > 1.0 fölé); suppl engedélymaszk `0x94F48` + ROM lista `0xE3FD4` [VERIFIED m32r doc §1.5-1.6].

**Verdikt Q1b:** ebben az EU buildben a DSP szinten **nincs HU-ra letiltva osztály** (default allow-all; a bank-switcher id 7-re az EU készletet tölti). Ha a cél egy konkrét osztály engedélyezése/tiltása HU esetén: a patch-pontok a `0x811D39A0` maszkjai (kód konstansok, ISO 348-hoz explicit maszk hozzáadható), a `+0x14` → bank-ID útvonal, vagy host-oldalon a Rec 13 küszöbök. **Ráfordítás: órák.** Ha viszont olyan tábla „engedélyezése” a cél, amit az EU bank egyáltalán nem osztályoz — az a Q2 (új osztály) kategória.

---

## Q2 (Hard) — ÚJ sign osztály hozzáadása: bank-adat layout, hely, relokáció, training pipeline, ráfordítás

### 2.1 Bank-adat layout (pontos, méretezett)

Futásidejű bank-leíró: `SRClassifierSet` `0x80A37290`, 7 slot × `0x58` B, minden slot `[PcaDesc 0x14 | PcClassifier 0x44]` [VERIFIED math doc §3.1]:

| Slot+off | Mező | Típus | Main bank (17×17=289 px) | Suppl. bank (12×24=288 px) |
|---|---|---|---|---|
| `+0x00` | `N_in` | i16 | `289` | `288` |
| `+0x02` | `N_eig` | i16 | `40` (bank 0) / `48` (bank 1-6) | `40` / `32` |
| `+0x04` | `eigvec[N_eig][N_in]` | ptr | i32* Sec 15, `0xD8C0` B (d=48) / `0xB4A0` (d=40) | i16*, `0x5A00` / `0x4800` |
| `+0x08` | `mean[N_in]` | ptr | i32*, `0x484` B | i16*, `0x240` |
| `+0x0C` | `whiten[N_eig]` | ptr | i32* (ascending ≈ 1/√λ) | i16* |
| `+0x10` | `pca_mode` | char | `'w'` (0x77) | `'w'` |
| `+0x12` | `pca_shift` | i16 | `22` | `23` |
| `+0x14` | `dim_poly` | i32 | `861` (d=40) / `1225` (d=48) | `861` / `561` (d=32) |
| `+0x18` | `degree` | i32 | `2` | `2` |
| `+0x1C` | `num_classes` K | i32 | `8/17/17/6/14/14/5` | `9/11/6/9/10/6/6/3` |
| `+0x20` | `class_id_lut[K]` | i32* | Sec 15 | Sec 15 |
| `+0x24` | `parent_outer_id` | i32 | `-1,1,2,0,4,5,3` | `-1` |
| `+0x28` | `pc_mode` | char | `1` | `1` |
| `+0x2C` | `dim_in` | i32 | = N_eig | = N_eig |
| `+0x30` | `thresh` | f32 | `0.5f` | `0.5f` |
| `+0x34` | `weights[dim_poly][K]` | ptr | i32*, **term-major, class-minor** (`W[t*K+c]`), d=48,K=17 → `0x14564` B; d=40,K=8 → `0x6BA0` | i16* |
| `+0x38` | `scores_out[K]` | f32* | DDR `0x80A55630..` (runtime) | DDR `0x80A566F8` |
| `+0x44` | `rej_radii_thresh[K]` | f32* | DDR `0x80A55780..`, init `0x811E34C0`-ból (utolsó osztály ×0.33 ha cfg[2]==2) | DDR |
| `+0x48..0x54` | `S_x, S_w0, S_w1, S_w2` | i32 | `64, 2^19, 2^18, 2^17` | `32, 2^15..2^17, …, 2^17` |

**Fixpontos forward lánc (main bank)** [VERIFIED math doc §3.2-3.3 + dis ellenőrzés ma]:
`x_k = trunc22( (Σ_i (patch[i]−mean[i])·eigvec[k,i]) · whiten[k] )` (i32, `>>22` trunc-toward-zero, kernel `0x811E7E00`);
`p = [S_x=64, x_0..x_{d-1}, x_i·x_j (i≤j)]` (dim_poly = 1+d+d(d+1)/2);
`acc0 = 64·W[0,c]`, `acc1 = Σ x_i·W[1+i,c]`, `acc2 = Σ_{i≤j} x_i x_j·W[idx,c]` (i32 MAC, kernel `0x811CE2F0`);
`y_c = acc0/2^25 + acc1/2^24 + acc2/2^29` (f32). Elfogadási guardok a kernel elején [VERIFIED dis `0x811CE320..0x811CE360`]: `degree ≤ 2` (`CMPLT 2,A6` @`0x811CE324`), **`K < 26`** (`MVK 0x1A` @`0x811CE330`), **`dim_poly ≤ 1350 (0x546)`** (`CMPGT` @`0x811CE358`). Reject: `r_k² = ‖y−e_k‖²`, utolsó osztály (K−1) küszöb `0.33×rej_radius` [VERIFIED math doc §3.4].

**Sec 15 képen belüli hely:** a teljes `0x81000000..0x81110208` nulla résű (zero-gap) csempézés [VERIFIED math doc §4.3; saját szkennelés: nincs ≥128 B-os egynemű futás a használt táblákon kívül, csak <100 B-os rekordközi padding]. Bank 1-nek pl. `weights` `0x81000000..0x81014563`, `eigvec` `0x81091558..` stb. → **Sec 15-ben nincs hely új osztálynak** (egy új osztály d=48 bankba: +`dim_poly`×4 = +4 900 B weights + 4 B LUT).

### 2.2 Relokáció a code cave-be — lehetséges-e?

**Igen.** A leíró pointerei nem Sec 15-höz kötöttek: a slotokat init kód tölti fel kód-immediate-ekből (`0x811E3BCC`, `0x811E358C..0x811E3AE8`; refs.tsv K-ref pl. `0x811E35B0→0x8110FC10`, `0x811E3730→0x8110EDC0`) [VERIFIED refs.tsv]. Tehát a pointer-immediate-ek átírhatók a cave-re mutató értékekre. A cave: `0x81221200..0x813FFFFF` = **1 961 472 B (~1,87 MB), 0 hivatkozás** [VERIFIED doc 04 §3.2/3.3]. Betöltése új hex6x boot-szekcióként: `build_dsp_vbf.py --add-bin VA:path` / `--add-elf` [VERIFIED builder 794-797. sor]; korlátok [VERIFIED builder 41-43. sor + WS2]: szekció nem eshet `0x81400000..0x81FFFFFF`-be (a cave ez alatt van, OK), `uncomp_len ≤ 0x600000` (jelenleg 0x224480 → ~3,86 MB slack), `comp_len+0x20 ≤ 0x200000`. A cave a CODE SEG CRC tartományán (`0x81000000..0x81400000`) belül van, de a CRC önreferenciás → bootkor újraszámolódik, **nincs képen belüli CRC-frissítés** [VERIFIED doc 01 §3.2]. **Következtetés: bank-adat (eigvec/mean/whiten/weights/LUT) teljes egészében áthelyezhető a cave-be**, csak az init immediates-t kell patchelnni.

### 2.3 Új osztály hozzáadásának konkrét útjai

- **A) Olcsóbb: új osztály meglévő inner bankhoz (pl. Bank 1, K 17→18).** Guard `K<26` OK. Kell: weights egy új oszlop (d=48 → 4 900 B) a cave-ben, a bank összes pointerét átállítani cave-re, `K` immediate-et patchelnni az initializerben, `class_id_lut`-hoz +1 bejegyzés, a reject osztály maradjon az utolsó (a `0x811E34C0` csak a K−1 indexnek ad ×0.33-at). A master tábla **teljesen foglalt** (150/150, `149`=sentinel) [VERIFIED visszaolvasás] → vagy (i) a master táblát is cave-be kell költöztetni 151 entry-vel és a `0x811F1084` K-ref immediate-et átírni + a tracker bound `inner<150`-et (`0x811B59F4` környék) 151-re patchelnni, vagy (ii) egyszerűbben: az új osztályt **meglévő global idx-re remapelni** (Q1 mechanizmus) — ekkor master tábla sem kell.
- **B) Új teljes bank:** 8. slot a `0x80A374F8..0x80A37550` tartományba fér (a következő hivatkozott DDR cím `0x80A375B8`) [HYPOTHESIS — refs alapján, DDR futásidejű]; init kód cave-ben írja a slotot; outer routing: bank 0 K 8→9, a `0x81220C28` jump table-nek csak 8 entry-je van (mind használt) → 9. entry kell (Sec 9 patch) — ez már több kódműtét, mint az A) út.
- **Host kijelzés:** új StVO kódhoz M32R compare-lánc patch kell (`0x946E0/0x947A4/0x9381C/0x950E0`); meglévő kódra remapnél nem.

### 2.4 Training pipeline — mit kell reprodukálni

1. **Adatgyűjtés:** nyers kép/ROI export: `FRAMEGRABBER.VBF` HPI-n át (721 920 B/kép) [VERIFIED doc 04 §4], vagy DSP-oldali dump hook a cave-ben `SRNNormalizeRoi` (`0x811F9720`) után, kimenet UART0/HPI. Címkézés kézzel.
2. **Normalizálás pontos reprodukálása** [VERIFIED math doc §2.1]: 17×17 u16 resample (`0x811C9560`); 2D illumination-plane fit a ROM mátrixszal `0x80A1F838` (289×34, `>>17`); shading osztás clamp 1023; belső 11×11 (margin 3) átlag + mintaszórás (osztó `N−1+1e-6`); σ_min kapu → flat fill; affine kvantálás u8-ra (`target_mean` + `(I'<<7 − μ<<7)/σ`); körmaszk `0x8110D0D8` (289 B, infl `0x220E50`). Minden konstans a képen van, kinyerhető.
3. **PCA:** új mean + eigenvektorok a tanító patch-eken; `whiten[k] = round(C/√λ_k)` ugyanabban az i32 skálában, mint a meglévő bankok (referenciaként kinyerhető `0x8110E010`-ből stb.); forward = `>>22` trunc.
4. **Schürmann poly fit:** feature vektor `[64, x_i, x_i x_j]`, one-hot cél `e_c`; a hiba lineáris W-ben → per-osztály least squares; kvantálás: `W0→×2^19, W1→×2^18, W2→×2^17` i32-be, hogy `y_c = acc0/2^25+acc1/2^24+acc2/2^29` illeszkedjen; validálás a pontos integer kernellel (trunc `>>22`, i32 wrap) held-out adaton; `rej_radius` beállítás (DP B14 cfg, reject ×0.33).
5. **Méret új osztályhoz (d=48 bank):** ~4 904 B (weights oszlop + LUT); új teljes bank: ~139 KB (eigvec `0xD8C0` + mean `0x484` + whiten `0xC0` + weights `0x14564` + LUT) — bőven belefér a cave 1,87 MB-jába.

### 2.5 Becsült ráfordítás (őszinte)

| Lépés | Idő |
|---|---|
| Adatgyűjtés (valódi felvételek, fény/távolság/kopás variánsok, címkézés) | **2-6 hét** (vezetés + FRAMEGRABBER), vagy szintetikus render a reprodukált normalizálón át: 3-7 nap mérnöki munka, de generalizációs kockázat [HYPOTHESIS] |
| Normalizáló + PCA + poly fit pipeline reprodukálása, fixpontos kvantálás-illesztés, validálás | ~1 hét |
| Firmware integráció (init immediates, cave szekció, LUT/master/tracker bound, esetleg M32R kijelzés) + reseal + emulátor/bench ellenőrzés | ~1 hét |
| **Összesen** | **~4-8 hét valódi adattal; ~2-4 hét szintetikus első körrel.** Csak mérnöki munka (adat nélkül): ~2 hét. |

**Verdikt Q2: technikailag lehetséges** (layout, guardok, cave-relokáció mind VERIFIED), de ez már valódi fejlesztési projekt, nem patch — az adatgyűjtés a szűk keresztmetszet.

---

## Q3 — Retraining nélküli alternatívák (post-classifier szabály + host kontextus)

**Igen, több is van**, ráadásul a legolcsóbbak már most is patch-pontok:

1. **DSP Sec 15 táblás remap (Q1 mechanizmus)** — tiszta adatpatch, órák, reseal egy paranccsal; a host által már értett StVO kódra kell célozni [VERIFIED].
2. **DSP code-cave post-classifier szabály** — új kis C függvény a cave-ben (`0x81221200..`, 1,87 MB szabad [VERIFIED doc 04 §3.3]) hookolva `SR_BuildResultTable` (`0x811B4FD8`) után vagy a `0x2010+0x090` írásnál; szabály pl. „ha `inner==X` és `v_ego` ∈ [a,b] és ország == 348 → kimenet Y”. A kontextus a DSP-n már megvan: `v_ego` a `ctx+0xA88`-ban a `0x2008` üzenetből [VERIFIED doc 01 §2], **NAVI ország + GPS lat/lon is átmegy a `0x2008`-on a DSP-re** [VERIFIED m32r_tsr_ic_hpi §3], ország a loaderből (`0x811B3B1C`). Nincs tanítás, nincs adat — **ráfordítás: napok** [mechanizmus VERIFIED, a konkrét szabály HYPOTHESIS szintű dizájn].
3. **Országkapu patchelése** a `0x811D39A0`-nál (suppl konfidencia maszkok, kód konstansok; ISO 348-hoz explicit maszk) — órák [VERIFIED math doc §5.2].
4. **Host-oldali, tisztán kalibrációs/NAVI útvonal:** Rec 13 cal patch (34×0,6 konfidencia-küszöb `0x9AE88`, suppl kapu `P+0x244`=0.5, sebességfüggő blanking `P+0x268`) [VERIFIED m32r doc §1.4/1.6]; a meglévő NAVI fúzió már tud térkép-alapú felülírást: HS `0x17E` map speed kód → `0x82D394`, 30 elemű map-kód tábla `0xE3F5C`, low-speed plausibility override `0x92854..0x92930` (`cfg+0x14` = 70 km/h), mode-13 esetén a térkép érték beíródik az elsődleges kijelzésbe ha az `0xFB` [VERIFIED m32r doc §1.10]. Tehát **tisztán navigációs alapon is lehet „táblát” kijelezni kamera-osztályozás nélkül**; egy magyar specifikus jelzéshez elég a host TSR task (`0x99DC8`) egy kis szabálya: kamera-osztály + NAVI/sebesség kontextus → kimeneti kód, ami HS `0x1B5`-ön (`0x24698`) megy ki [VERIFIED]. Ráfordítás: napok (M32R patch) vagy órák (csak cal).

**Ajánlás:** magyar specifikus tábla esetén a 2. vagy 4. út (post-szabály + kontextus, retraining nélkül) a reális; a Q2 retraining csak akkor éri meg, ha a táblát kizárólag pixelekből kell felismerni.

---

## Összefoglaló táblázat

| Kérdés | Válasz | Hol | Ráfordítás |
|---|---|---|---|
| Q1 remap meglévő osztályra | IGEN, tiszta Sec 15 adatpatch | `class_id_lut` `0x8110FC10/0x8110EDC0/0x8110EE08/0x8110FEF0/0x8110F100/0x8110F138/0x81110058`, suppl `0x8110F8A8`; master `0x8110ADB8` / `0x8110D818`; remap kód: `0x811DD1A0`; host: `0x946E0/0x947A4/0x9381C/0x950E0` | órák, alacsony kockázat |
| Q1 „HU-ra tiltott” osztály engedélyezése | DSP-n nincs HU-ra tiltva (ISO 348 → `+0x14=7` default, suppl kapu default `0xFFFFFFFF` allow-all); patch-pontok: `0x811D39A0` maszkok, `0x811B7018` bank-ID útvonal, host Rec 13 | ország tábla `0x81101710` (HU: idx 98, infl `0x215DB8`); 33 lista `0x81102E66` fogyasztója ismeretlen [HYPOTHESIS] | órák |
| Q2 új osztály | Technikailag YES: descriptor `0x58` B/slot `0x80A37290`; adat Sec 15-ben nincs hely → cave `0x81221200..` (1,87 MB) új hex6x szekcióban, init immediates patchelése; guardok K<26, dim_poly≤1350; training = normalizáló + whitened PCA `>>22` + 2-edfokú poly reprodukálása | math doc §3-4; cave [VERIFIED]; builder `--add-bin/--add-elf` | ~4-8 hét valódi adattal (adat a szűk keresztmetszet), ~2 hét mérnöki munka adat nélkül |
| Q3 retraining nélkül | IGEN: cave post-szabály (v_ego `ctx+0xA88`, NAVI/GPS a `0x2008`-on) vagy host NAVI fúzió (`0x17E`, `0x92854..0x92930`, mode 13) + Rec 13 cal | `0x811B4FD8` hook; m32r doc §1.10 | napok |

## Források

- [docs/IPMA_BIBLE.md](../../IPMA_BIBLE.md) §5.3 · [docs/re/dsp_sr_classifier_math.md](../../re/dsp_sr_classifier_math.md) (bank layout §3.1, Sec 15 tiling §4.3, StVO pipeline §5, country gate §5.2) · [docs/re/dsp_sr_classes.json](../../re/dsp_sr_classes.json) · [docs/re/dsp_tsr_pca_qda_uart_meas.md](../../re/dsp_tsr_pca_qda_uart_meas.md) §4 (ország tábla) · [docs/re/m32r_tsr_ic_hpi.md](../../re/m32r_tsr_ic_hpi.md) §1.5-1.6, §1.10 · [docs/mods/dsp/01_lane_tuning_and_reseal.md](01_lane_tuning_and_reseal.md) §3 (reseal, önreferenciás CRC) · [docs/mods/dsp/04_dm6437_hw_headroom.md](04_dm6437_hw_headroom.md) §3 (cave, DDR slack) · [tools/dsp/dsp_full.dis](../../../tools/dsp/dsp_full.dis) (`0x811CE2F0` guardok, `0x811DD1A0` LUT remap, `0x811B7018` switcher — ma ellenőrizve) · [tools/dsp/refs.tsv](../../../tools/dsp/refs.tsv) · [tools/dsp/build_dsp_vbf.py](../../../tools/dsp/build_dsp_vbf.py) (41-43, 387, 533, 650, 794-797 sorok) · [firmware/stock/extracted/F1FT-14F397-BE.dsp_inflated.bin](../../../firmware/stock/extracted/F1FT-14F397-BE.dsp_inflated.bin) (LUT/master/ország visszaolvasás: bank0 LUT infl `0x223988`, bank1 LUT `0x222B38`, main master `0x21EB30`, suppl master `0x221590`, HU entry `0x215DB8`).
