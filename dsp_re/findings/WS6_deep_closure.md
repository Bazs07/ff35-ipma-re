# WS6 — Mély statikus lezárás (Pipeline, Kapuk, 35-szavas Lane-blokk, 0x3010 Providerek, Sebességkapu, Alrendszerek, `cl6x` Hook)

**Dátum:** 2026-11-30 · **Státusz:** 100% csak olvasású statikus elemzés (`dsp_full.dis`, `host.lst`, `refs.tsv`, `F1FT-14F397-AG.block00.0x00010000.bin`) + helyi `cl6x` 8.3.12 fordítási próba (`work/WS6/`). Egyetlen VBF, `extracted/`, `patches/` vagy `tools/m32r_emu/` fájl sem módosult.

---

## 1. Nyitott kérdés #1 lezárása: Profiler-címke ↔ Függvény elcsúszás (`[VERIFIED]`)

**Gyökérok:** A Continental profiler makró (`PROFILE_STOP("StageName")`) minden egyes fázis **VÉGÉN** rögzíti a címkét és az időbélyeget, nem az elején! Emiatt a korábbi táblázat pontosan **1 lépéssel el volt csúszva**.

**Bizonyítási módszer:** Mind a 25 `src\kernel\*.cpp` fordítási egység (TU) kódtartományát kinyertük az assert-hivatkozásokból (`refs.tsv`), és az összes `LaneDetectionAlgo` (`0x8114DED0`, `ctx = A11 = 0x8081F298`) hívást összevetettük a saját és alhívott TU-kkal:

| # | Valódi fázis | Profiler-címke címe | Valódi hívott kód / függvény | `.cpp` fordítási egység | Kapu (`ctx` flag) |
|---:|---|---|---|---|---|
| 1 | `Init` | `0x8114DF64` | prológus + `0x811F1C20` | `LaneDetectionAlgo.cpp` | — |
| 2 | `PixelPerMeter` | `0x8114E7F8` | `0x8114DF98..E780` (`0x811EF1E8/350/188/120/0A8`, `0x811A76A8`, `0x8113E284/488/760`) | `LaneDetectionInput.cpp`, `LDYawRateEstimator.cpp` | — |
| 3 | `InitPreprocess` | `0x8114E97C` | `0x8114E840..E920` (`0x81137E20` / alt `0x8115CAA0`) | `LaneDetectionAlgoFeatures.cpp` | `ctx+0x888` (=0) |
| 4 | `Preprocess` | `0x8114EB60` | `0x8114E9B8..EA80` (`0x811EF268/2E8`, `B 0x811A0024`) | `LDPreprocess.cpp` | `ctx+0x890` (=1) |
| 5 | `Threshold` | `0x8114EC24` | `0x8115D304` + `CALLP 0x81160D00` (`trunc(3.0f*sqrt(E))`) | `LaneDetectionAlgoFeatures.cpp` | — |
| 6 | `Canny` | `0x8114ECC4` | `CALLP 0x81161F80` | `LaneDetectionAlgoFeatures.cpp` | — |
| 7 | `Extract` | `0x8114ED88` | `CALLP 0x8115FB24` + `B 0x8115FE24` (`0.07..0.60 m` kapu) | `LaneDetectionAlgoFeatures.cpp` | `ctx+0x890` (=1) |
| 8 | `Group` | `0x8114EE18` | `CALLP 0x8115BA90` | `LaneDetectionAlgoFeatures.cpp` | — |
| 9 | `TrackLB` | `0x8114EEA4` | `CALLP 0x81122878` | `LaneDetectionAlgoTLB.cpp` (`LDBoundaryTracker`, `LDUDUtKalman`) | — |
| 10 | `TrackObstacles` | `0x8114EF34` | `CALLP 0x811161A4` | `LaneDetectionAlgoTLB.cpp` → `LDObstacleTracker.cpp` | — |
| 11 | `MarkerTypeDetermination` | `0x8114EFC0` | `CALLP 0x8112F12C` | `LaneDetectionAlgoTLB.cpp` | — |
| 12 | `MarkerConfidence` | `0x8114F04C` | `CALLP 0x8113004C` | `LaneDetectionAlgoTLB.cpp` | — |
| 13 | `FindLaneBounds` | `0x8114F0F8` | `CALLP 0x8115C224` + `0x8115B770` | `LaneDetectionAlgoFeatures.cpp` | — |
| 14 | `LaneTracker` | `0x8114F18C` | `CALLP 0x8113A298` | `LaneDetectionAlgo.cpp` → `LDLaneTracker.cpp` | — |
| 15 | `TrackMarkerHeights` | `0x8114F22C` | `[A0] B 0x81117ED4` | `LaneDetectionAlgoTLB.cpp` → `LDDashedSegmentTracker.cpp` | **`ctx+0x89C` (=1)** |
| 16 | `YawRateEstimation` | `0x8114F2B4` | `CALLP 0x81131C04` | `LaneDetectionAlgo.cpp` → `LDYawRateEstimator.cpp` | — |
| 17 | `Ambiguous Situations` | `0x8114F340` | `CALLP 0x811456D8` | `LaneDetectionAlgo.cpp` | — |
| 18 | `ConfidenceCalculation` | `0x8114F3D8` | `CALLP 0x8114708C` | `LaneDetectionAlgo.cpp` (`LDHistogram`) | — |
| 19 | `AutoCalibrate` | `0x8114F4A0` | `[A0] B 0x8114B430` / `[!A0] B 0x8114CEF4` | `LaneDetectionAlgo.cpp` | **`ctx+0x880` (=1)** |
| 20 | `Blockage` | `0x8114F544` | `[A0] B 0x811B8560` | **`LaneDetectionAlgoBlockage.cpp`** | **`ctx+0x898` (=1)** |
| 21 | `NewLBTracks` | `0x8114F5D4` | `CALLP 0x81128BE0` | **`LaneDetectionAlgoTLB.cpp`** | — |
| 22 | `ApplyTrackedPitch` | `0x8114F684` | `CALLP 0x8114D084` + `0x8114DA14` | `LaneDetectionAlgo.cpp` | — |
| 23 | `FDLAlgo` | `0x8114FA54` | inline `0x8114F684..FA34`, benne **`B 0x8116F040`** | **`FDLAlgo.cpp`** → `clothoidtracker.cpp`, `LDLaneSensor.cpp` | **`ctx+0x894` (=1)** |
| 24 | `UpdateLane` | `0x8114FAE4` | `CALLP 0x8113D240` | `LaneDetectionAlgo.cpp` → **`Lane.cpp`** | — |
| 25 | `Finish` | `0x81150004` | `0x8114FB10..FF88` (`CALLP 0x811EC160`) + `0x811FC024` | `LaneDetectionAlgo.cpp` → **`LaneDetectionOutput.cpp`** | `ctx+0x880/884` (=1) |

---

## 2. Nyitott kérdés #2 lezárása: `ctx+0x87C..0x8A4` kapuk írói (`[VERIFIED]`)

**Teljes inicializálási lánc:**
`0x811E3314` → `0x811E2CEC` (28-szavas konfig `0x80A56190` felépítése: kamera/jármű geometria `0x811D80F0..83F0`-ból + fix flag-ek) → `0x811E5C8C(0x80A56190)` → `0x811B0670` (`LD_Init`, 39 argumentum) → `0x811E83A8` (`LaneDetectionParam::Set`) → `0x811554CC` (`LaneDetectionAlgoInit`) → `0x811E8940` (`LaneDetectionParam::GetFlags`, `param[15..25]` → `ctx+0x87C..0x8A4`).

**Verdikt:** Mind a 11 kapu **100%-ban beégetett firmware-konstans** (`0x811E32C4..32F2` és `0x811E5D28..5DA0`) — egyik sem függ DID-től, as-built-től vagy `0x3010`-től:

| `ctx` offset | `param` idx | Forrás utasítás | Gyári érték | Szerep |
|---|---:|---|---:|---|
| `ctx+0x87C` | `param[15]` | `0x811E32C8` (`cfg[20]`) | **1** | Engedélyezve |
| `ctx+0x880` | `param[16]` | `0x811E32D2` (`cfg[17]`) | **1** | `AutoCalibrate` (`0x8114B430`) és `Finish` aktív |
| `ctx+0x884` | `param[20]` | `0x811E32CE` (`cfg[26]`) | **1** | `AutoCalibrate`/`Finish` al-kapu |
| `ctx+0x888` | `param[17]` | `0x811E32F2` (`cfg[18]`) | **0** | `InitPreprocess` alt-ág (`0x8115CAA0`) tiltva; `0x81137E20` fut |
| `ctx+0x88C` | `param[18]` | `0x811E32CA` (`cfg[19]`) | **1** | Init flag |
| `ctx+0x890` | `param[19]` | `0x811E32C6` (`cfg[23]`) | **1** | `Preprocess` és `Extract` 2. menet (`0x8115FE24`) aktív |
| `ctx+0x894` | `param[21]` | `0x811E5D58` | **1** | **`FDLAlgo` (`0x8116F040`) AKTÍV gyárilag** |
| `ctx+0x898` | `param[22]` | `0x811E5D76` | **1** | **`Blockage` (`0x811B8560`) AKTÍV gyárilag** |
| `ctx+0x89C` | `param[23]` | `0x811E5DA0` | **1** | **`TrackMarkerHeights` (`0x81117ED4`) AKTÍV gyárilag** |
| `ctx+0x8A0` | `param[25]` | `0x811E5D60` | **2** | Init mód enum = 2 |
| `ctx+0x8A4` | `param[24]` | `0x811E5D28` | **0** | Init flag = 0 |

*(Bónusz: `0x811E2CEC` a `0x80A56190[0..16, 21..25]` szavaiba a jármű/kamera geometriát tölti tartomány-ellenőrzéssel és gyári fallback-ekkel: járműszélesség `1.80 m` `[0..3.0]`, kameramagasság `1.40 m` `[0.9..4.1]`, lat. offset `0.0 m` `[-0.5..+0.5]`, pitch `-2.0°` `[-20°..+5°]`, tengelytáv `2.80 m`, COG `1.40 m`, fókusztáv `1000 px` `[750..1500]`, optikai közép `(376, 240)`, lookahead `[7.5 m, 60.0 m]`.)*

---

## 3. Nyitott kérdés #3 lezárása: A 35-szavas (`0x8C` B) Lane-kimenet teljes térképe (`[VERIFIED]`)

**Adatút:** `LaneDetectionAlgo` → `0x811AE940` (`LD_Step` output wrapper → `0x8081EC88..0x8081ED94`) → `0x811E5E40` → **`0x811E5514` (35-szavas packer)** → `0x811E8BE0` (`memcpy` → DSP `0x80A52610`) → `0x811F5894` (`0x2010` IPC) → M32R `0x000B0E74` → `0x000B1920` → **M32R `0x82D040`** (+ valid flag `0x82D0CC`).

**M32R fogyasztók:** `0x0003A948` (LKA), `0x00044388` (LDW/diag → `0x809980..AC`), `0x000A5B94` (sávmodell adapter → `0x82A464` → `0x00096310` & MEAS `0x20041500`).

| Szó | Offset | Típus | Egység / Érték | DSP forrás (`0x811E5514`) | M32R fogyasztók | Jelentés |
|---:|---|---|---|---|---|---|
| 0 | `+0x00` | `float` | m (`+` = balra) | `(d_right - d_left) * 0.5f`; egyoldali esetén hiányzó = `3.5 - másik` | `3A948`, `44388` (`*100` cm → `8099A4`), `A5B94` (`r8+00`) | **Sávközéptől mért oldalsó eltérés (`lat_offset`)** |
| 1 | `+0x04` | `float` | rad | `B15[63]` ← `0x8081ED1C` (`Lane[5]` `0x811D7314`) | `44388` (`*10000` → `809994`) | **Sáv irányeltérés (`heading / yaw`)** |
| 2 | `+0x08` | `float` | rad | `B15[62]` ← `B9[4]` (`0x8081EC98`) | — | Bal határvonal irányeltérés |
| 3 | `+0x0C` | `float` | rad | `B15[61]` ← `B9[22]` (`0x8081ECE0`) | — | Jobb határvonal irányeltérés |
| 4 | `+0x10` | `float` | rad | `-B15[50]` ← `-0x8081ED64` | `44388` (`*10000` → `80999C`), DSP `811BF490` | **LR kamera pitch szög** |
| 5 | `+0x14` | `float` | 1/m | `B15[66]` ← `0x8081ED18` (`0x811D7214`) | `44388` (`*100000` → `809982`) | **Sáv görbület (`C0`)** |
| 6 | `+0x18` | `float` | 1/m | `B15[65]` ← `B9[2]` (`0x8081EC90`) | — | Bal határvonal görbület (`C0_L`) |
| 7 | `+0x1C` | `float` | 1/m | `B15[64]` ← `B9[20]` (`0x8081ECD8`) | — | Jobb határvonal görbület (`C0_R`) |
| 8 | `+0x20` | `float` | 1/m² | Kisebb `|heading|`-ű érvényes oldal `C1`-e (`B15[57]` vagy `B15[58]`) | `44388` (`*100000` → `809984`) | **Sáv görbületváltozás (`C1`, kombinált)** |
| 9 | `+0x24` | `float` | 1/m² | `B15[58]` ← `B9[3]` (`0x8081EC94`) | — | Bal görbületváltozás (`C1_L`) |
| 10 | `+0x28` | `float` | 1/m² | `B15[57]` ← `B9[21]` (`0x8081ECDC`) | — | Jobb görbületváltozás (`C1_R`) |
| 11 | `+0x2C` | `float` | m | `d_left + d_right` (egyoldalinál `3.50f`) | `3A948` (`r5`), `44388` (`*100` cm, def. `280` → `809980`), `A5B94` (`r8+04`) | **Sávszélesség (`lane_width`)** |
| 12 | `+0x30` | `float` | m | `B15[60]` ← `B9[5]` (`0x811D6F70`) | `A5B94` (`r8+08`) | Bal vonal előrelátási távolság (`view_range_L`) |
| 13 | `+0x34` | `float` | m | `B15[59]` ← `B9[23]` (`0x811D6CE8`) | `A5B94` (`r8+0C`) | Jobb vonal előrelátási távolság (`view_range_R`) |
| 14 | `+0x38` | `float` | `0.0..1.0` | Mindkettő: `(cL+cR)/200`; egyoldali: `c/100`; különben `0.0` | — | Kombinált minőségi mutató |
| 15 | `+0x3C` | `float` | `0..100` | `float(B15[81])` (0 ha `B15[75]&2`) ← `B9[0]` (`Lane[1]`) | `3A948` (15/60/90 → 0/1/2/3 `8098D8`), `44388` (`809986`) | **Bal vonal megbízhatóság (`conf_L`)** |
| 16 | `+0x40` | `float` | `0..100` | `float(B15[80])` (0 ha `B15[75]&4`) ← `B9[18]` (`Lane[2]`) | `3A948` (15/60/90 → 0/1/2/3 `8098DC`), `44388` (`809987`) | **Jobb vonal megbízhatóság (`conf_R`)** |
| 17 | `+0x44` | `float` | m/s | `(out[0] - prev_out[0]) / 0.06f` (`0x3D75C28F`) | — | Oldalsó sebesség (`d(lat_offset)/dt`) |
| 18 | `+0x48` | `u32` | `0/1` | `(left_valid \|\| right_valid) ? 1 : 0` | `3A948` (`r6`), `44388` (`8099AC` bit 0), `A5B94` (`r8+10`) | **Sáv érvényes (`lane_valid`)** |
| 19 | `+0x4C` | `u32` | `0/1/2` | `B15[74]==1` → `|A12|` vs `|A10|` → 1/2, különben 0 | `44388` (`8099AC` bit 1..2), `A5B94` (`r8+14`) | **Sávátlépés / sávváltás esemény** (`0=nincs, 1=bal, 2=jobb`) |
| 20 | `+0x50` | `u32` | `0/1` | `(B15[39] > 0.0f) ? 1 : 0` | `A5B94` (`r8+18`) | Szomszédos bal sáv érvényes |
| 21 | `+0x54` | `u32` | `0/1` | `(B15[38] > 0.0f) ? 1 : 0` | `A5B94` (`r8+1C`) | Szomszédos jobb sáv érvényes |
| 22 | `+0x58` | `float` | m | `B15[39]` ← `0x8081ED88` | `A5B94` (`r8+20`) | Szomszédos bal sáv szélesség/táv |
| 23 | `+0x5C` | `float` | m | `B15[38]` ← `0x8081ED8C` | `A5B94` (`r8+24`) | Szomszédos jobb sáv szélesség/táv |
| 24 | `+0x60` | `u32` | fix `1` | `MVK 1` (`0x811E5A98`) | `A5B94` (`r8+28`, enum 0..3) | Bal vonal színe (fix 1 = fehér) |
| 25 | `+0x64` | `u32` | fix `1` | `MVK 1` (`0x811E5AA0`) | `A5B94` (`r8+2C`, enum 0..3) | Jobb vonal színe (fix 1 = fehér) |
| 26 | `+0x68` | `u32` | `0/1` | `B15[70] == 1` | `A5B94` (`r8+30`) | **Bal határvonal érvényes (`left_valid`)** |
| 27 | `+0x6C` | `u32` | `0/1` | `B15[69] == 1` | `A5B94` (`r8+34`) | **Jobb határvonal érvényes (`right_valid`)** |
| 28 | `+0x70` | `u32` | `{0..7,9}` | `B15[54,52,83]` (vagy `9` ha csak jobb érvényes = virtuális) | `44388` (`80998C` → 0..3), `A5B94` (`r8+38`) | **Bal felfestés típusa** (`1`=szagg., `2`=záró, `3..6`=dupla/vegyes, `7`=padka/Botts, `9`=virtuális) |
| 29 | `+0x74` | `u32` | `{0..7,9}` | `B15[53,51,87]` (vagy `9` ha csak bal érvényes = virtuális) | `44388` (`80998D` → 0..3), `A5B94` (`r8+3C`) | **Jobb felfestés típusa** |
| 30 | `+0x78` | `u32` | `0` vagy `2` | `(B15[75] & 1) ? 2 : 0` | `44388` (`8099AC` bit 5), `A5B94` (`r8+40`) | **Útmunka / elnyomás / kétértelmű helyzet flag** |
| 31 | `+0x7C` | `u32` | `0..3` | `B15[34]` & `B15[35]` (`0=tiszta, 1=részl., 2=blokkolt, 3=mindkettő`) | `44388` (`8099AC` bit 3..4 + `0xACACC` → DTC `1E1E`), DSP `811BF4B4` | **Kamera-blokkoltság (`blockage_state`)** |
| 32 | `+0x80` | `float` | — | `B15[56]` ← `0x8081ED20` (`LaneDetectionOutput[13]`) | — | Kiegészítő kimenet A |
| 33 | `+0x84` | `float` | — | `B15[55]` ← `0x8081ED24` (`LaneDetectionOutput[12]`) | — | Kiegészítő kimenet B |
| 34 | `+0x88` | `u32` | (nem írt) | `0x811E5514` és `0x811E2BAC` **nem írja** (inicializálva 0-ra `0x811E8FC0`) | `A5B94` (`r8+44` → csak MEAS `20041500`) | Tartalék / legacy padding szó |

---

## 4. Nyitott kérdés #4 + bónuszok: `0x3010` Providerek, Blk4/5, `.cinit` Bank és Sebességkapu (`[VERIFIED]`)

### 4.1 `0x3010` Provider 5 (264 B) és Provider 9 (120 B)
- Az M32R `0x000B1A68..0x000B1C78` függvényei az M32R Flash **`0x0EAE00..0x0EB27B`** (`0x47C = 1148` B) kalibrációs blokkból töltik fel a 19 db `0x3010` blokkot, ami pontosan megfelel a DSP `.cinit` **`0x80A4E730..0x80A4EBAB`** ROM-alapértékeinek (`0x811E8F98` másolja `0x80A526C0..0x80A52B3B`-re).
- **Provider 5 (264 B, M32R `0x0EB034` → DSP `0x80A528F4`):** AHB / IHC (reflektorasszisztens / éjszakai fényérzékelés) sebesség- és ROI-paraméterek: `27.78 m/s (100 km/h)`, `16.67 m/s (60 km/h)`, `55.56 m/s (200 km/h)`, `800`, `3000`, `500`, `65/64`, `380`, `6.7`.
- **Provider 9 (120 B, M32R `0x0EAF30` → DSP `0x80A527F0`):** Éjszakai fény / közvilágítás / hisztogram szűrő paraméterek: `0.999`, `60`, `10`, `0.99`, `65000`, `99`, `2400`, `120`.
- **Verdikt:** **Egyikben sincs sávkövetési (LD) hangolási paraméter** (a `LaneDetectionAlgo` egyáltalán nem hívja a `0x811E90D0`/`0x811E91C0` gettereket).

### 4.2 `0x2010` Blk4 (`0x80A53BC8`, 12 B) és Blk5 (`0x80A53BD4`, 12 B)
- A DSP `0x811BDCC0` (`0x811BDD04: CALLP 0x811F7CC0`) a TSR/vision taskból tölti: `{frame_ts, period_ms=66, valid=1}`.
- Az M32R-en mindkettőt a `0x0007F3A8..0x0007F3E8` (`0x000B0A60`/`0x000B0A88`) **watchdog / alive-monitor** olvassa (`0x81EB8C` tábla, 28 B/elem). **Nem látás-eredmény, hanem task-heartbeat.**

### 4.3 `.cinit` paraméterbank `0x80A4E388` (940 B = 235 float)
- A `0x811D7600..0x811D8120` init-modul (`0x811D7878`) tölti be `0x80A53820..0x80A53B6C`-be mint **jármű-/kamerageometria és diagnosztikai ROM-alapérték** (innen olvas a `0x811E2CEC` a `0x811D80F0..83F0` gettereken át).

### 4.4 DSP sebességkapu (`LDSpeedSensor.cpp` + `0x811E2AA8`) — **NINCS ALSÓ SEBESSÉGHATÁR A DSP-N!**
- `0x811E2AA8` (frame-enkénti sebesség-átvétel): csak **`[-27.7 m/s (-100 km/h) .. +83.3 m/s (+300 km/h)]`** érvényességi ellenőrzést végez (érvénytelen → `0.10 m/s`, tartományon kívüli → DTC `0x3402` + `0.20 m/s`).
- `LDSpeedSensor.cpp` (`0x811E3FC8..0x811E48D8`): **0 db sebességküszöb**, kizárólag `LDLaneTracker.cpp` (`0x81184738..5E04`) lineáris mozgás-/odometria-szűrője.
- `LaneDetectionAlgo` (`PixelPerMeter`, `0x8114DF98..E7F8`): a sebességet kizárólag a frame-ek közti elmozdulás-predikcióhoz (`v * dt`) használja.
- **Következmény:** A 60/65 km/h LKA/LDW alsó sebességhatár **100%-ban az M32R hoston (és a PSCM-en) él**; a DSP alacsony városi tempónál is teljes értékű sávgeometriát ad ki.

---

## 5. Alrendszer mélyelemzés: `FDLAlgo`, `LDObstacleTracker`, `Blockage`, `TSK_UART_RX` (`[VERIFIED]`)

- **`FDLAlgo` (`0x8114F7AC..FA34` → `0x8116F040`):** **Aktív végső klotoid-fúziós fokozat** (`ctx+0x894 = 1`). A `FDLAlgo.cpp` (`0x8116AA00` `LDLaneSensor`, `0x811C5E98` `clothoidtracker`) közvetlenül a `ctx+0xD8C20..0xD8C4C` mezőkbe írja a végső sávmodellt, amelyből `0x8114F920..FA0C` kivonja a kamera oldalsó eltolását (`ctx+0x758`), majd átadja a `0x8113D240` (`UpdateLane`)-nek.
- **`LDObstacleTracker` (`0x811161A4` → `0x81176F54..C698`):** Kizárólag belső `ctx` akadály-sávokat követ a `LaneDetectionAlgoTLB.cpp` (`TrackLB`) számára hamis élek kimaszkolásához. **Semmi nem exportálja** a `LaneDetectionOutput`-ba vagy a `0x80A52610`-be (nappali LVDA-hoz külön DSP+IPC export kellene).
- **`Blockage` (`0x811B8560..B98B0`):** 3-állapotú hiszterézises FSM (`0=tiszta, 1=részleges, 2=blokkolt`) **384 képcsempén (`16×24`)**. IIR időállandók: `0.90f`, `0.97f`, `1.002f`, padló `0.01f`, plafon `1.0f`. Küszöbök: blokkolt (`→2`) `>0.65f` & IIR `>0.90f`; részleges (`→1`) `>0.33f`/`0.40f`/`0.50f`; tisztulás (`→0`) `<0.20f`/`<0.10f`.
- **`TSK_UART_RX` (`0x811EE808` → `0x811EE68C` → `0x811F5240`):** `/UART0` 128 B-os csomagok olvasása (`0x80A55280`). **Nem interaktív ASCII konzol**, hanem Continental bináris framing (**sync magic `0xADC0C11A`** + 12 B fejléc → `0x811FB700` diszpécser). Minden 16. csomagnál billenti a `0x01C67064` GPIO bit 28 heartbeat lábat.

---

## 6. T3.3 Hook interfész és `cl6x` 8.3.12 fordítási próba (`[VERIFIED]`)

- **Optimális hook-pont:** `0x811E5EB8: CALLP.S2 0x811E5514, B3` (`0x1FFECE92`).
  - Önálló 32 bites utasítás (nem párhuzamos csomagban, `.fphead` nem sérül).
  - C64x+ ABI regiszterek készen: `A4 = ipma_lane_out_t* out` (35 szó), `B4 = cal_out` (16 B), `A6 = extra_out` (8 B), `B6 = err`; az aktuális `752×480` nyers kép pointere `A11`-ben (`0x811E5E40` mentette) ill. `ctx` (`0x8081F298`) `LaneDetectionInput`-ban.
  - Egyszavas átirányítás `0x81221200`-ra: `0x10766C12` (`CALLP.S2 0x81221200, B3`, delta `+0x3B360` B, jócskán a `±8 MB` határon belül).
- **Fordítási próba (`work/WS6/t33_hook_proto.c` + `.cmd`):**
  - Parancs: `cl6x -mv6400+ --abi=eabi --mem_model:data=far --no_compress -O2` → linkelés `0x81221200` (`.t33_entry`, `0x80` B) + `0x80A70000` (`.fardata`, `0x8` B).
  - `dis6x` + `ofd6x` igazolta: **0 RTS függőség**, `B14` (`DP = 0x80A569C0`, `_c_int00` `0x81220580`) **érintetlen**, 8-bájt stack-igazítás és callee-saved regiszterek (`A10/A11/B3/B15`) pontosan megegyeznek a gyári firmware-rel.
