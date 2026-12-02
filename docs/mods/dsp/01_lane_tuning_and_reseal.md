# 01 — DSP sávérzékelés finomhangolás és újratömörítés (reseal) — statikus kutatás

> **Célpont:** Ford Focus Mk3.5 IPMA, Continental `CSF2F0` — Renesas M32R host (`F1FT-14F397-AG`) + TI TMS320DM6437 C64x+ DSP (`F1FT-14F397-BE`) + Aptina `MT9V024`.
> **Hatáskör:** 100% statikus elemzés. Nincs flash, nincs hardver-hozzáférés, **nincs patchelt firmware** — ez a dokumentum csak patch-pontokat és eljárást ír le.
> **Jelölések:** `[VERIFIED]` = közvetlen bizonyíték (cím + bináris/disassembly olvasat); `[HYPOTHESIS]` = mérnöki következtetés. Minden VA C64x+ virtuális cím; az „infl. offset” a `firmware/stock/extracted/F1FT-14F397-BE.dsp_inflated.bin` (2 245 760 B) fájlon belüli ofszet.
> **Infl. offset szabály** `[VERIFIED]` (a bin hex6x boot-táblájának bejárásával: 21 szekció, terminátor @`0x22447C`): Sec 9 kód (`0x81110220..`, size `0xF0E20`): `infl = 0xA930 + (VA − 0x81110220)`; Sec 15 const (`0x81000000..`, size `0x110207`): `infl = 0x113D78 + (VA − 0x81000000)`. Pl. `0x81160D54 → 0x5B464`, ahol a bin bájtjai `6a 20 20 05` = LE `0x0520206A` [VERIFIED: közvetlenül kiolvasva].

---

## 0. Gyors összefoglaló

1. A fő érzékenységi patch a `0x81160D54` (`MVKH.S2 0x40400000,B10`, `3.0f`) egyetlen 32 bites szava; az inflált binben `0x5B464`-n van, értéke `0x0520206A` [VERIFIED].
2. `2.5f`-re (`0x0520106A`) vagy `2.25f`-re (`0x0520086A`) egy szavas, tiszta csere — csak olyan lebegőpontos érték írható be egy MVKH-val, amelynek alsó 16 bitje `0x0000` [VERIFIED asm6x/dis6x].
3. A `B10` (3.0f) minden fogyasztója a `0x81160D00..0x8116150C` adaptív küszöbfüggvényen belül van (4 szorzási pont: `0x811611BC/0x81161334/0x81161478/0x81161544`) [VERIFIED].
4. Minden DSP-oldali sáv-tuner ROM-ból jön (kód-immediate vagy Sec 15 `.const` adat) — **nem** a kalibrációs bankból és **nem** a `0x3010` HPI-providerekből (mind a 19 getter halott) [VERIFIED].
5. A futásidejű CODE SEG CRC önreferenciás: a stage-1 loader minden bootkor újraszámolja `0x10800018`-ra; kódpatch után **semmit nem kell frissíteni a DSP képen belül** [VERIFIED].
6. A reseal egy paranccsal megvan: `tools/dsp/build_dsp_vbf.py build --patch-word ...` — 6 integritási réteg automatikusan újraszámolódik, `selftest` byte-azonos round-trip [VERIFIED].
7. Resealhez kötelező `zlib level=9, wbits=11` (fejléc `38 cb`); a blokk-0 hossz marad `0x17707C` [VERIFIED].
8. Top patch kopott felfestésre: `3.0f→2.5f` a `0x81160D54`-en; lásd a 4. szekció top-5 tábláját.

---

## 1. Q1 — Patch site `0x81160D54` `MVKH.S2 0x40400000,B10` (3.0f · sqrt(E) energia elő-küszöb)

### 1.1 Kódolás `[VERIFIED]`

```asm
; tools/dsp/dsp_full.dis
81160d34   0500a35b ||        MVK.L2        0,B10             ; B10 = 0 (alsó 16 bit is 0)
81160d38       9577 ||        STDW.D2T2     B11:B10,*B15--[1] ; mentés stackre
...
81160d54   0520206a           MVKH.S2       0x40400000,B10    ; B10 = 3.0f (IEEE-754)
```

- Utasítás szó: `0x0520206A`; a binárisban infl. offset `0x5B464`-en: `6a 20 20 05` [VERIFIED: `dd`/`od` közvetlen olvasat]. A következő szó (`0x5B468`: `78 a0 28 06` = `0x0628A078` = `ADD.L1 A5,A10,A12` @ `0x81160D58`) megerősíti a leképezést [VERIFIED].
- Az MVKH immediate mező a szó bits[22:7]-ben van (imm[31:16]); ezért asm6x-szel ellenőrizve [VERIFIED]:

| Cél gain | float bits | patch szó (MVKH.S2 …,B10) | megjegyzés |
|---:|---:|---:|---|
| 3.0f (stock) | `0x40400000` | `0x0520206A` | a binben `0x5B464`-n [VERIFIED] |
| 2.5f | `0x40200000` | `0x0520106A` | WS8 `dis6x` visszaolvasással is igazolt |
| 2.25f | `0x40100000` | `0x0520086A` | asm6x [VERIFIED] |
| 3.5f | `0x40600000` | `0x0520306A` | asm6x [VERIFIED] |
| 1.0f | `0x3F800000` | `0x051FC06A` | asm6x [VERIFIED] |

### 1.2 Párosított MVKL / alsó fél `[VERIFIED]`

Nincs külön MVKL: a `0x81160D34`-en lévő `MVK.L2 0,B10` (5 bites előjeles immediate-et tudó MVK, amely egyben nullázza a teljes regisztert) adja az alsó 16 bitet (`0x0000`). Következmény: **egy MVKH szót csak akkor lehet tisztán cserélni, ha az új float alsó 16 bitje `0x0000`** — pl. `2.4f = 0x4019999A` NEM fér el egy szóban (WS8 §4.1), `2.5f/2.25f/3.5f/2.0f/1.5f/4.0f` igen. Ellenkező esetben a páros MVK (alsó fél) szavát is cserélni kell — ez is biztonságos, csak 2 szó.

### 1.3 A B10 összes fogyasztója `[VERIFIED]`

A `B10` (3.0f) kizárólag a `LDFeatures_AdaptiveThreshold` (`0x81160D00..0x8116150C`, `LaneDetectionAlgoFeatures.cpp`) függvényen belül él (caller-saved; az epilógus `0x81161500`-n visszaállítja):

| Cím | Szerep |
|---|---|
| `0x81160D34` | `MVK.L2 0,B10` — nullázás (alsó fél) |
| `0x81160D54` | `MVKH.S2 0x40400000,B10` — 3.0f beállítás (a patch hely) |
| `0x81160D38` / `0x81160D98` | stack mentés/visszatöltés (`STDW`/`LDDW B11:B10`) a ciklusban |
| `0x81161328` / `0x8116146C` | további visszatöltés `LDW *+B15[1/2],B10` |
| `0x811611BC` | `MV.L2 B10,B4` → `CALLP 0x8121EFE0` (RTS lebegőpontos f32 szorzás) — fő út: `T = trunc(3.0f·sqrt(E))`, eredmény `STW` `0x811611D0`-n |
| `0x81161334` | `MV.L2 B10,B4` → `CALLP 0x8121EFE0` — követett-sáv ág (párosítva a `MPYLI 3` + `SHR 3` = 3/8 kontraszt-padlóval `0x81161340/58`-n) |
| `0x81161478` | `MV.L2 B10,B4` → `CALLP 0x8121EFE0` — másik oldal ága (`0x81161484/B4`) |
| `0x81161544` | `MV.L2 B10,B6` — 6. argumentum egy híváshoz a Canny-diszpécser régióban |

A számítási lánc [VERIFIED] (`0x811611AC..D0`): `0x8121F0E0` (f32→f64) → `0x811FA300` (sqrt) → `0x8121EE60` (f64→f32) → `0x8121ECE0` → `0x8121EFE0` (szorzás B10-nel) → `STW` a küszöbszóba (`ctx+0x6CC..0x6E8`, 4 aktív {lo,hi} pár). A Canny (`0x81161F80`) ezeket a párokat olvassa (`0x81162168/70`: `ctx+0x6DC/+0x6E0` vagy `+0x6E4/+0x6E8` régiótól függően, A7:A6 = {hi, lo}).

### 1.4 Hatás: gain csökkentése vs növelése

- Küszöb képlete régiónként: `T = trunc(gain · sqrt(E))`, majd clamp: alsó padló `min_thresh = 18` (`ctx+0x6F4`, `0x81156EB8`-on `MVK.S2 0x0012,B4` → `STW` `0x81156ECC`-n), amely `9`-re feleződik (`SHR 1`, `0x81161234`) ha `ctx+0x70C != 0` (low-contrast flag); felső plafon `500` (`ctx+0x6F8`); követett sávnál dinamikus padló `trunc(3/8 · contrast)` (`0x81161340/58`, `0x81161484/B4`) [mind VERIFIED].
- **Csökkentés (3.0→2.5, −16,7%):** minden régió küszöbe lejjebb kerül (pl. E=100 → 30→25; E=400 → 60→50), így a kopott/halvány felfestés élei is átmennek a Canny-n → több valódi sávjel; mellékhatás: több zaj-éljelölt is (ezeket a `0.07..0.60 m` szélességkapu (`0x81156E44..58`), az élpár-tolerancia `3/4..5/4` (`0x8115C224`), a Kalman outlier kapuk (`0.05f`/`3.0f`, `0x811C5498/0x811C55D0`) és a Blockage szűrik) [HYPOTHESIS a szűrő-lánc hatékonyságára, VERIFIED a kapuk címeire]. Az abszolút padló (18, sötétben 9) továbbra is érvényesül — ahol `3·sqrt(E) < 18`, ott a gain változtatása hatástalan, ott a padló számít (ld. Q2/2. tétel).
- **Növelés (3.0→3.5):** kevesebb hamis él → kevesebb hamis sáv; kockázat: nagyon halvány felfestésnél a teljes sáv elveszik (`lane_valid=0` a `0x80A52610[18]`-ban) → LKA/LDW kiesés [HYPOTHESIS a host viselkedésére; VERIFIED a kimeneti mező térkép].
- Kockázat összességében **alacsony**: egyetlen adat-szó, nincs vezérlésflow-változás, a DSP futása nem állhat le tőle; visszaállítás = stock szó visszaírása [VERIFIED a builder expected-word ellenőrzése alapján].

---

## 2. Q2 — Egyéb sáv-tunerek leltára (VA + infl. offset + érték/kódolás + forrás + hatás + kockázat)

**Forrás-verdikt (minden DSP-oldali paraméterre): `[VERIFIED]`** — a sáv-tunerek ROM-ból, kód-immediate-ekből (Sec 9) vagy `.const` adatból (Sec 15) inicializálódnak a `LaneDetectionAlgoInit` (`0x811554CC..`) boot során a `ctx` (`0x8081F298`) mezőibe. **Nem** írhatók felül: (a) az `F1FT-14F398-AG` kalibrációs bank a host M32R paramétereit (Rec 5 `LKS_LDW_LKA_LCA` — zónák, hold, LPF; Rec 13 TSR; Rec 17–25 DAS sebességkapuk) tölti, DSP sávküszöb nincs benne [VERIFIED: `cal_100pct_field_map.md`, `dsp_lane_fdl_autocal_blockage.md` §6]; (b) a `0x3010` HPI-providerek 19 getterje mind halott (0 hívó) [VERIFIED: WS7 §2.4]; (c) a `0x2008` üzenet csak járműdinamikát (v_ego `ctx+0xA88`, yaw, kormányszög `+0x28`) és IC telemetriát visz, plusz futásidejű járműgeometria-felülírást (`0x811D7A74/0x811D7E40` → `0x80A53820`), sávküszöböt nem [VERIFIED]. → **DSP sáv-tunerhez DSP patch kell; host-oldali LKA/LDW/DAS paraméterhez elég a kalibrációs VBF.**

### A. Él / Canny / kontraszt küszöbök (kód-immediates, Sec 9)

| # | Paraméter | VA | infl. offset | Stock érték / kódolás | Típus | Hatás állítgatáskor | Kockázat |
|---|---|---|---|---|---|---|---|
| A1 | Adaptív élgain | `0x81160D54` | `0x5B464` | `3.0f` = `0x40400000`, szó `0x0520206A` (MVKH, alsó fél 0) | kód immediate | ld. §1.4 | alacsony (1 szó) |
| A2 | Min. élküszöb padló | init `0x81156EB8` (`MVK.S2 0x0012,B4`) → `STW` `0x81156ECC` → `ctx+0x6F4`; felezés `SHR 1` `0x81161234` | `0x515C8` / `0x5B944` | `18` (`0x12`), sötétben `9` | kód immediate (MVK) | 18→12 (`0x000C`): gyenge energiájú régiókban (ahol `gain·sqrt(E) < 18`) ez a padló köt; csökkentése több halvány él beengedése sötétben/alkonyatkor | alacsony–közepes (zajpár a Canny-ben, szűrve: szélességkapu + párosítás) |
| A3 | Max. élküszöb plafon | `0x81156FA0..717C` → `ctx+0x6F8` | `0x516B0` | `500` (`0x01F4`) | kód immediate | plafon emelése csak nagyon fényes jelenetben számít; ritkán köt | alacsony |
| A4 | Követett sáv kontraszt-padló | `0x81161340/58` és `0x81161484/B4` (`MPYLI 3` + `SHR 3`, forrás `track+0x4C9AC`) | `0x5BA50` / `0x5BB94` | `3/8 = 37,5%` of contrast | kód immediate (int) | 3/8→1/4 (`MPYLI 1`,`SHR 2`): kopott festésnél (alacsonyabb track-kontraszt) is alacsonyabb marad a küszöb → a követés tovább él | alacsony–közepes |
| A5 | Low-contrast flag (`ctx+0x70C`) küszöbök | `0x8114DA30` (`0.15f`), `0x8114DD50` (`2.50f`), IIR `0.99f` `0x8114DB8C/AC`; set/clear `0x8114DD8C/0x8114DE94`; init `0x811588EC` | `0x48140` / `0x48460` / `0x4849C` / `0x485A4` / `0x52FFC` | flag → A2 felezése 18→9 | kód immediate | a flag gyakoribb beállása (pl. `0.15f`→`0.20f`) sötétben gyakrabban engedi a 9-es padlót | alacsony |

### B. Geometria: festéksáv-szélesség, sávszélesség, előretekintés, szaggatott/záró

| # | Paraméter | VA | infl. offset | Stock érték / kódolás | Típus | Hatás | Kockázat |
|---|---|---|---|---|---|---|---|
| B1 | Min. festéksáv-szélesség | `0x81156E48/58` → `ctx+0x85C` (f32) + `ctx+0x864` (Q10) | `0x51558/0x5156C` | `0.07f` = `0x3D8F5C29`, Q10 `71` (`0x0047`) | kód immediate (MVK+MVKH pár, alsó fél ≠ 0!) | 0.07→0.05 m (`0x3D4CCCCD`, Q10 `51`=`0x0033`): vékonyra kopott festék is elfogadott élpárt ad | alacsony (csak jelölt-szűrő; párosítási tolerancia `3/4..5/4` `0x8115C224`-n marad) |
| B2 | Max. festéksáv-szélesség | `0x81156E44/50` → `ctx+0x860/0x868` | `0x51554/0x51560` | `0.60f` = `0x3F19999A`, Q10 `614` (`0x0266`) | kód immediate (pár) | szélesebb „sávjel" (pl. 0.60→0.80 m: `0x3F4CCCCD`) több hamisat enged | közepes (hamis széles objektumok) — kopott festésnél nem ajánlott emelni |
| B3 | Élpár szélesség-tolerancia | `0x8115C224` (`FindLaneBounds`) | `0x56934` | `3/4..5/4` (0,75×..1,25×) | kód immediate | tágítás (pl. 2/3..3/2) több párosítást enged perspective-ingadozásnál | közepes |
| B4 | Sávszélesség valid tartomány | `0x81156EF8` (`0x40B00000`=5.50f), `0x81156F18` (`0x3FE66666`=1.80f); fogyasztó `0x8113E5B4` (`UpdateLane`) | `0x51608` / `0x51628` / `0x38CC4` | `1.80..5.50 m` | kód immediate | alsó korlát 1.80→1.60 m: keskeny magyar mellékút is valid sáv; felső emelése nem ajánlott | közepes (keskeny hamis sávok is átmennek) |
| B5 | Előretekintési zónák | `0x81156D28..721C` → `ctx+0x8C4..` ; near `ctx+0x784` (7.5 m), far `ctx+0x840` (60.0 m), `25.0f` `ctx+0x930` | `0x51438` | `15/24/150/100 m`, `7.5 m`, `60.0 m`, `25.0 m` | kód immediate | far lookahead növelése hosszabb távú FDL-hez; zajérzékenység nő | közepes |
| B6 | Szaggatott/záró arányküszöb | `0x8112F1C4..FC` | `0x298D4` | `0.70f` = `0x3F333333` (DASHED), `0.90f` = `0x3F666666` @`0x8112F410` (gyorsváltás) | kód immediate (pár) | 0.70→0.60: kopott szaggatottnál (kisebb dash-ratio) is DASHED marad | alacsony |
| B7 | Típusváltási hiszterézis | `0x8112F314` | `0x29A24` | `25.0 m` = `0x41C80000` (alsó fél 0 → MVKH-only) | kód immediate | kisebb (pl. 15 m): gyorsabb típusváltás; nagyobb: stabilabb | alacsony |
| B8 | Dash/gap ellenőrzés | `0x8112F3A8..F3F0` | `0x29AB8` | `< 3.0 m` Q10 `0x0C00` | kód immediate | rövidebb dash is elfogadott | alacsony |
| B9 | Szegmens-csoportosítás | `0x8112F608..`: min `5` szegmens `0x8112F778`; térköz `0.10/0.30/0.60 m` `0x8112FB44/CA4/DCA8` | `0x29E88` / `0x2A254/0x2A3B4/0x2A4D8` | `5`, `0.10f/0.30f/0.60f` | kód immediate | min 5→3: kevesebb szaggatott darabból is képez tracket | közepes |

### C. Konfidencia (kimeneti minőség)

| # | Paraméter | VA | infl. offset | Stock érték / kódolás | Típus | Hatás | Kockázat |
|---|---|---|---|---|---|---|---|
| C1 | Konfidencia állapot-LUT | `0x81110040` (Sec 15 `.const`) | `0x223DB8` | `{0.0, 0.1, 0.6, 0.6, 1.0}` — binárisan ellenőrizve: `00000000 3DCCCCCD 3F19999A 3F19999A 3F800000` [VERIFIED] | **adat konstans (tiszta adatpatch, kódhoz nem kell nyúlni)** | pl. `[1] 0.1→0.3`: gyenge track is eléri a M32R `15.0f` első küszöbét (`0x3AA9C..0x3AB74`, quality 0→1) | alacsony (csak kimeneti skálázás) |
| C2 | Konfidencia táv-skálázás | `0x811471B0..7238` (`ConfCalc` `0x8114708C`) | `0x478C0` | `0.60 + 0.40·(d/10)` clamp `[0.59, 1.0]` | kód immediate | meredekebb skála → rövid előretekintésnél is magasabb conf | alacsony |
| C3 | M32R conf-kvantizálás (host) | `0x3AA9C..0x3AB74` (M32R AG) | — (M32R flash) | `15.0f/60.0f/90.0f` → quality 0..3 [VERIFIED: `m32r_lka_lca_ldw_vdy.md`] | M32R kód immediate | LKA minőség-lépcsők | M32R EXE patch, nem DSP |

### D. Kalman zajparaméterek (`LDUDUtKalman` mag, `clothoidtracker`, yaw-rate)

| # | Paraméter | VA | infl. offset | Stock érték | Típus | Hatás | Kockázat |
|---|---|---|---|---|---|---|---|
| D1 | FDL `ClothoidTracker` Q_C0 | `0x811C50BC` | `0xBF7CC` | `4.0e-5` (`0x3827C5AC`) | kód immediate (pár) | nagyobb Q → gyorsabb követése a görbületváltásnak, zajosabb | közepes |
| D2 | FDL Q_C1 | `0x811C512C` | `0xBF83C` | `3.0e-6` (`0x3649539C`) | kód immediate | ld. D1 | közepes |
| D3 | FDL residual kapu / outlier / IIR / infláció / padló | `0x811C5498` `0.05f`; `0x811C55D0` `3.0f` (`0x40400000`, MVKH-only); `0x811C5688/5698` `0.75/0.25`; `0x811C5700` `1.20f`; `0x811C5238/5634/5708/5724` `0.01f` | `0xBFCE0` (3.0f) stb. | lásd balra | kód immediate | tágabb outlier kapu (3.0→4.0) több mérést enged be → stabilabb követés zajban | közepes |
| D4 | Yaw-rate estimator zajok | `0x811A7408` `(0.5°)²=7.61544e-5`; `0x811A7CD4` `(0.3°)²=2.74156e-5`; `0x811A75D0` `(0.1°)²=3.04617e-6`; `0x811A8E60` `π²`; `0x811A7E94` `1e-5`; IIR `0.9/0.1` `0x811A7C60/6C` | `0xA1B18` / `0xA1CE0` | lásd balra | kód immediate | zajok növelése → simább yaw becslés | közepes |
| D5 | Yaw-rate kapuk | `0x81131C38` `2.0°/s`; `0x81131D04` `2.5°/s`; `0x81131CD8` `0.004 1/m` (R=250 m); sebesség-LUT `0.10..4.30` `0x81132BF0..2F74` | `0x2C348` / `0x2C414` / `0x2C3E8` / `0x2D300` | lásd balra | kód immediate | kapuk tágítása → több helyzetben frissül az estimator | alacsony–közepes |

### E. `FDLAlgo` (távoli sáv) engedély és tartomány

| # | Paraméter | VA | infl. offset | Stock | Típus | Hatás | Kockázat |
|---|---|---|---|---|---|---|---|
| E1 | FDL engedélyező kapu `ctx+0x894` | hardcoded `1` `STW` `0x811E5D58` (Blockage `ctx+0x898` `0x811E5D76`, AutoCal `ctx+0x880` `0x811E32D2`) | `0xE0468` / `0xE0486` / `0xDD9E2` | `1` (aktív gyárilag) | kód immediate (STW forrás-regiszter) | `0`-ra állítás: FDL kikapcsolása, csak közeli `LDLaneTracker` marad (bypass ág `0x8114F94C..9BC`: `C1=0.0f`) | alacsony (kísérleti kapcsoló) |
| E2 | FDL távoli tartomány / pufferek | far lookahead `60.0 m` `ctx+0x840`; puffer-méret ellenőrzések `0x25800`/`0x5000` `0x81170500..18`; merge súlyok `0.4f/0.3f` + sqrt `0x8116AA00..AB98`; kimenet `ctx+0xE8C38..E8C54` → `UpdateLane` `0x8113D240` | `0x66C10` / `0x65110` / `0x37950` | lásd balra | kód immediate / ctx init | FDL súlyok növelése → távoli görbület nagyobb súlya | közepes |

### F. Sebesség- és nézeti korlátok

| # | Paraméter | VA | infl. offset | Stock | Típus | Hatás | Kockázat |
|---|---|---|---|---|---|---|---|
| F1 | DSP sebesség-validitás | `0x811E2ACC` (`0xC1DDCCCD` = −27.7f), `0x811E2AEC` (`0x42A6999A` = +83.3f) | `0xDD1DC` / `0xDD1FC` | `[-27.7, +83.3] m/s` csak érvényesség — **nincs alsó sebességkapu a DSP-n** [VERIFIED] | kód immediate | — (az LKA 60/65 km/h kapui M32R/PSCM oldaliak) | — |
| F2 | Blockage sebességkapu | `0x811B8EAC` (`MVKH.S2 0x41700000,B4` = `15.0f`) | `0xB35BC` | `v_ego > 15.0 m/s` (54 km/h) alatt a teljes IIR frissítés átugrásra kerül | kód immediate (MVKH-only) | kapu csökkentése (pl. 10 m/s) → lassú forgalomban is frissül a blockage | alacsony |
| F3 | Nézeti távolság ellenőrzések | `12.0f` `0x811B90F4/9174/9290` (Blockage), track age `300.0f` `0x811B9024/9058/92C8`, obstacle cutoff row `400` `track+0x1774` | `0xB3804` / `0xB3734` | lásd balra | kód immediate / ctx | — | alacsony |

### G. `Blockage` (koszolódás/köd FSM) — `35.0 / 16000`

| # | Paraméter | VA | infl. offset | Stock / kódolás | Típus | Hatás | Kockázat |
|---|---|---|---|---|---|---|---|
| G1 | Csempe variancia-küszöb | `0x811B8C84/8CEC` (`MVKH.S2 0x420C0000,B4` — a disassemblyből közvetlenül [VERIFIED]) | `0xB3394` | `35.0f` = `0x420C0000` (alsó fél 0 → MVKH-only) | kód immediate | **csökkentés** (pl. 25.0f = `0x41C80000`): több csempe számít „tisztának” → később partial/blocked (kopott, alacsony kontrasztú úton releváns); növelés: korábban blokkol | alacsony |
| G2 | Low-contrast számláló sapka | `0x811B8CA8/D8` (`MVK.S2 0x3E80,B4` [VERIFIED]) | `0xB33B8` | `16000` (`0x3E80`); tile blocked ha `>1000` (`0x03E8` `0x811B8DE8`), degraded ha `>10` (`0x811B8E18`) | kód immediate (MVK) | 16000→30000 (`0x7530`): lassabb blokkolás-akkumuláció | alacsony |
| G3 | FSM küszöbök | `0x811B9514` `0.65f` + `0x811B9528` `0.90f` → BLOCKED; `0x811B9574` `0.33f`/`0.40f` → PARTIAL; `0x811B9734/97F4` `<0.20f/<0.10f` → CLEAR | `0xB3C24` / `0xB3C38` / `0xB3C84` / `0xB3E44`/`0xB3F04` | lásd balra | kód immediate | küszöbök emelése → később DTC `1E1E` (`0x80A52610[31]`) | alacsony |
| G4 | IIR akkumulátorok | gyors `×1.01f/×0.90f` `0x811B90C8..9144`; lassú `×1.006f/×0.97f` `0x811B9194..9250`; clamp `[0.01,1.0]`; stabilitás `0.75` double `0x811B8DA8`; feature-count `<16` `0x811B8EF4` | `0xB3604` stb. | lásd balra | kód immediate | — | alacsony |

---

## 3. Q3 — Reseal útvonal: a patchelt inflált bin visszacsomagolható, és a CODE SEG CRC nem igényel belső frissítést

### 3.1 A 6 integritási réteg (mind újraszámolandó a konténerben) `[VERIFIED]`

`F1FT-14F397-BE` (VBF, 1 537 280 B, stock SHA-256 `fb592c08…5f777`):

1. VBF header `file_checksum` = CRC32-IEEE a header `}` utáni teljes body fölött (stock `0x1EF92C70`).
2. 3× VBF blokk CRC16-CCITT-FALSE (poly `0x1021`, init `0xFFFF`, big-endian u16 a blokk után): block0 `@0x00200000` len `0x17707C` (`0xC873`), block1/2 `@0x00900048/0x00901EB0` (`0xDB8E`, érintetlen marad).
3. DSP wrapper (block0 eleje): magic `0xADC0C119`, `comp_len` @`+0x04`, `uncomp_len` @`+0x08`, `crc_comp` @`+0x0C` (a tömörített stream CRC32-je — ez lesz az UDS `FD22` 2. szava), `crc_uncomp` @`+0x10` (az inflált boot-tábla CRC32-je), 12 nulla bájt `+0x14..1F`.
4. Külső BootNfo CRC32 (BE) `BootNfo+0x24` (block0 vége előtt, stock `0xE5905286` @ block `+0x177020`).
5. Boot-tábla keret: entry `0x80000000`, 21 szekció `<u32 size><u32 addr><payload 4-re igazítva>`, pontos `0x00000000` terminátor `uncomp_len−4`-en [VERIFIED: a bin bejárása, 21 rekord, terminátor `0x22447C`].
6. Stage-1 korlátok: `comp_len+0x20 ≤ 0x200000`, `uncomp_len ≤ 0x600000`, egy szekció se essen `0x81400000..0x81FFFFFF`-be, **kötelező zlib `wbits=11`** (fejléc `38 cb`, CINFO=3) [VERIFIED: `build_dsp_vbf.py` + WS2 §2.2].

### 3.2 A self-referenciás CODE SEG CRC32 — kódpatch után nincs mit frissíteni `[VERIFIED]`

- A stage-1 loader (a `F1FT-14F397-AG` flash `0xEC40C..0xF4E17` tárolt 35 KB-os DSP kód, amelyet az M32R HPI-n tölt fel; a DSP-n `0x81C06210+` fut) minden bootkor kiszámolja `crc32(0x81000000, len=0x400000)`-t és a `0x10800018`-ra írja (`stage1.dis`: `0x81C06630 MVKH 0x81000000,B4`; `0x81C06636 SET A6,22,22` (len `0x400000`); `0x81C06638 CALLP 0x81C05E84` (crc32); `0x81C06650 STW A0,*A4[0]` `A4=0x10800018`), majd ugró az entry-re [VERIFIED: WS2 §1.3, `tools/dsp_work/WS2/stage1.dis`].
- A futásidejű ellenőrző (`0x811E9600`, idle táblából, >15000 tick után) ugyanezt a tartományt számolja újra és összeveti `*(0x10800018)`-cal; eltérés esetén **csak `0x810` hibaüzenet megy a hostnak a `0x0208` csatornán — nincs halt/reset** [VERIFIED: WS2 §1.2/§1.4].
- Következmény: a referencia **nem tárolt érték**, hanem a betöltött kép pillanatfelvétele → egy patchelt kód/konstans bájt mindkét oldalon ugyanúgy változik, **nincs a DSP képen belül frissítendő CRC** [VERIFIED: WS2 §0.1]. A `0x10800018` értéke nincs benne egyetlen image-ben sem (keresve AG/BE/cal/inflált binben — nincs találat) [VERIFIED: WS2 §1.3].
- Egyetlen megkötés: futásidőben semmi ne írjon `0x81000000..0x813FFFFF`-be (új kód mehet `0x81221200..0x813FFFFF`-be loadable read-only szekcióként; új változók `0x80xxxxxx`-be) [VERIFIED: WS2 §1.3 + builder ellenőrzése].
- Az M32R oldal: az AG apply nem inflálja a BE-t és nem tartalmaz rá referencia-CRC-t; a BE konténert a DSP stage-1 olvassa a külső SPI flash-ből [VERIFIED: WS2 §0.3]. A BE patch tehát **az AG-t és a kalibrációt érintetlenül hagyja** — így az AG `0xEC40C` stage-1-je és annak CRC-i nem érintettek. A külső BootNfo CRC-t (3.1/4) viszont kötelezőnek kell venni, mert az elsődleges M32R bootloader nincs a VBF-ekben [VERIFIED: WS2 §4, nyitott pontként jelölve].

### 3.3 Exact reseal lépéslista (meglévő repo eszközzel, patchelt firmware gyártása nélkül ez csak a leírás)

Eszköz: `tools/dsp/build_dsp_vbf.py` (selftestje: stock VBF byte-azonos round-trip + `wbits=11` rekompressziós round-trip, 0 bájt diff; SHA-256 `fb592c08…`) [VERIFIED: WS8 §1.2].

1. **Verifikáld a stockot:** `python -B tools\dsp\build_dsp_vbf.py selftest` — minden CRC réteg MATCH, round-trip byte-identical.
2. **Patchold az inflált boot-táblát** a builderrel (a builder kötelezően ellenőrzi a stock szót, pl. `0x81160D54:0x0520206A:0x0520106A`): `python -B tools\dsp\build_dsp_vbf.py build --out <out.VBF> --patch-word 0x81160D54:0x0520206A:0x0520106A`; új kódhoz `--add-elf 0x81221200:<cl6x .out>` / `--add-bin` (a terminátor elé szúrja, stage-1 tartományellenőrzéssel).
3. **Recompress automatikus:** `zlib.compressobj(level=9, DEFLATED, wbits=11)` (fejléc `38 cb`); `level 9/wbits 11` **74 560 B-tal kisebb** a gyárinál [VERIFIED: WS2 §5 mérés] → bőven van hely.
4. **Blokk-0 hossz fixen `0x17707C`:** a rövidebb stream után nulla padding a `0x100` bájtos tail (`0x80` Sec1 másolat + `0x7C` BootNfo + 4 nulla) előtt; `erase {0x00200000, 0x0017707C}` és BootNfo címek nem mozdulnak [VERIFIED: WS2 §4 opció (a)].
5. **CRC rétegek automatikusan újraszámolódnak** a builderben: `crc_comp` (`+0x0C`), `crc_uncomp` (`+0x10`), `comp_len`/`uncomp_len` (`+0x04/+0x08`), BootNfo`+0x24` CRC32 (BE), 3× blokk CRC16, VBF `file_checksum` (ASCII header) — majd read-back verifikáció + `dis6x` visszaolvasás a patch helyekről [VERIFIED: `build_dsp_vbf.py reseal_vbf()`].
6. **Ellenőrzés:** `python -B tools\dsp\build_dsp_vbf.py verify <out.VBF> --dis6x-addrs 0x81160D54` — minden réteg MATCH, a patch helyen az új szó látszik.
7. **Boot utáni ellenőrzés élő rendszeren (jövőbeni lépés):** UDS `22 FD 22` 2. szava = az új `crc_comp` (pl. csak T3.2 2.5f esetén `0x2659F3FB` stock `0xA6A09E1D`-del szemben) [VERIFIED: WS8 §2/§6]; rollback = stock `F1FT-14F397-BE.VBF` visszaírása.

---

## 4. Q4 — Top 5 jelölt patch kopott magyar úti felfestésre (haszon/kockázat szerint)

Mindegyik ROM immediate vagy tiszta adat; mindegyik egy-szavas vagy két-szavas (MVK+MVKH pár) csere, és mindegyik visszaállítható a stock szóval. Reseal: §3.

| # | Patch | VA / infl. offset | Stock → új | Új szó | Hatás kopott festésnél | Kockázat |
|---|---|---|---|---|---|---|
| 1 | Adaptív élgain `3.0f→2.5f` | `0x81160D54` / `0x5B464` | `0x0520206A` → `0x0520106A` (`0x40200000`) | asm6x+WS8 dis6x [VERIFIED] | minden régió küszöbe −16,7% → halvány élek is átmennek; a 18-as padló és a szélességkapu továbbra is véd | **alacsony** (1 szó, nincs flow-változás; zajt a B1/B3/Kalman kapuk szűrik) |
| 2 | Min. élküszöb padló `18→12` | `0x81156EB8` / `0x515C8` | `MVK.S2 0x0012,B4` (`0x0200092B`) → `0x000C` (`0x0200062B`, immediate mező bits[22:7] alapján) | [HYPOTHESIS-szintű levezetés, builder ellenőrzi a stock szót] | ahol `gain·sqrt(E) < 18`, ott itt köt a küszöb — sötétben/alkonyatkor ez engedi be a gyenge éleket (a meglévő low-contrast felezés 18→9 mellé további lépcső) | alacsony–közepes (sötétben több zajpár; Canny párosítás + szélességkapu szűri) |
| 3 | Min. festéksáv-szélesség `0.07→0.05 m` | `0x81156E48/58` / `0x51558/0x5156C` (+ Q10 `0x864`: `71`→`51`) | `0x3D8F5C29` → `0x3D4CCCCD` (MVK `0x4CCD`+`MVKH 0x3D4C0000`, asm6x [VERIFIED]); Q10 `0x0047`→`0x0033` (asm6x [VERIFIED]) | vékonyra kopott sávjel is átmegy a szélességkapun | alacsony (jelölt-szűrő; páros tolerancia `3/4..5/4` marad) |
| 4 | Követett sáv kontraszt-padló `3/8→1/4` | `0x8116133C/40` és `0x81161480/84` / `0x5BA4C/0x5BA50`, `0x5BB90/0x5BB94` | `MPYLI 3`+`SHR 3` → `MPYLI 1`+`SHR 2` (`MVK.L1 1,A3` = `0x0184A358` asm6x [VERIFIED]) | alacsonyabb track-kontraszt esetén is alacsonyabb a dinamikus padló → a követés nem veszik el olyan hamar | alacsony–közepes |
| 5 | Konfidencia LUT `[1] 0.1→0.3` | `0x81110040+4` / `0x223DBC` (Sec 15 `.const`) | `0x3DCCCCCD` → `0x3E99999A` | **tiszta adatbájt-patch** (kódhoz nem nyúl) | gyenge, de valódi track eléri a M32R `15.0f` első minőségi küszöbét → LKA quality 0 helyett 1 | alacsony (csak kimeneti érték) |

Honorable mention (koszolódás/köd, nem kopás): Blockage `35.0f→25.0f` (`0x811B8C84` / `0xB3394`, `0x420C0000`→`0x41C80000`, MVKH-only) és `16000→30000` (`0x811B8CA8`, `0x3E80`→`0x7530` asm6x [VERIFIED]) — későbbi partial/blocked állapot, későbbi DTC `1E1E`; továbbá FDLAlgo kapu `ctx+0x894` (`0x811E5D58`) kísérleti ki/be kapcsoláshoz.

---

## 5. Források

- [docs/IPMA_BIBLE.md](/d/FF3.5%20firmware%20mods/_github_staging/IPMA/docs/IPMA_BIBLE.md) §2.3 (6 réteg + wbits=11), §5 (DSP pipeline)
- [docs/architecture/dsp_dm6437_architecture.md](/d/FF3.5%20firmware%20mods/_github_staging/IPMA/docs/architecture/dsp_dm6437_architecture.md) §2 (CODE SEG verdikt + reseal recept), §4.1–4.2 (patch helyek), §8 (T3.2)
- [docs/dsp/WS7_DEEP_PIPELINE_AND_HPI_MAP.md](/d/FF3.5%20firmware%20mods/_github_staging/IPMA/docs/dsp/WS7_DEEP_PIPELINE_AND_HPI_MAP.md) §1.1–1.2 (küszöb lánc, B10, 18/9/500, szélességkapuk, LUT)
- [docs/re/dsp_lane_fdl_autocal_blockage.md](/d/FF3.5%20firmware%20mods/_github_staging/IPMA/docs/re/dsp_lane_fdl_autocal_blockage.md) (FDL/Clothoid Kalman konstansok, Blockage FSM, ROM bankok §6)
- [docs/re/dsp_video_edma_canny_actl.md](/d/FF3.5%20firmware%20mods/_github_staging/IPMA/docs/re/dsp_video_edma_canny_actl.md) §3.3–3.4 (adaptív küszöb + Canny mag)
- [docs/dsp/WS2_integrity.md](/d/FF3.5%20firmware%20mods/_github_staging/IPMA/docs/dsp/WS2_integrity.md) §0–§5 (stage-1, önreferenciás CRC, reseal recept, reprodukálás)
- [docs/dsp/WS8_DSP_PATCHES_T30_T32_T33.md](/d/FF3.5%20firmware%20mods/_github_staging/IPMA/docs/dsp/WS8_DSP_PATCHES_T30_T32_T33.md) §4 (T3.2 patch asm6x/dis6x bizonyíték), §1.2 (selftest)
- [tools/dsp/build_dsp_vbf.py](/d/FF3.5%20firmware%20mods/_github_staging/IPMA/tools/dsp/build_dsp_vbf.py) (build/verify/selftest, patch-word ellenőrzés, 6 CRC réteg)
- [tools/dsp_work/WS2/stage1.dis](/d/FF3.5%20firmware%20mods/_github_staging/IPMA/tools/dsp_work/WS2/stage1.dis), [tools/dsp_work/WS2/reseal_check.py](/d/FF3.5%20firmware%20mods/_github_staging/IPMA/tools/dsp_work/WS2/reseal_check.py)
- [tools/dsp/dsp_full.dis](/d/FF3.5%20firmware%20mods/_github_staging/IPMA/tools/dsp/dsp_full.dis) (utasítás-szintű bizonyítékok), [docs/re/dsp_symbols.tsv](/d/FF3.5%20firmware%20mods/_github_staging/IPMA/docs/re/dsp_symbols.tsv)
- [firmware/stock/extracted/F1FT-14F397-BE.dsp_inflated.bin](/d/FF3.5%20firmware%20mods/_github_staging/IPMA/firmware/stock/extracted/F1FT-14F397-BE.dsp_inflated.bin) (bájt-szintű ellenőrzések: `0x5B464`→`0x0520206A`, `0x223DB8`→LUT, `0xE05C8`→`0x1FFECE92`)
- [docs/m32r/ideas_roadmap.md](/d/FF3.5%20firmware%20mods/_github_staging/IPMA/docs/m32r/ideas_roadmap.md) D3; [docs/re/m32r_lka_lca_ldw_vdy.md](/d/FF3.5%20firmware%20mods/_github_staging/IPMA/docs/re/m32r_lka_lca_ldw_vdy.md) (15/60/90 conf kvantizálás)
