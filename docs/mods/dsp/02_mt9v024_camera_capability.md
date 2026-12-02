# MT9V024 kamera-szenzor képesség-felmérés — IPMA (CSF2F0) statikus RE

**Cél:** mennyi marad kihasználatlanul az Aptina/ON Semi `MT9V024` (752×480, global shutter, chip ID `0x1324`) képességéből a Ford Focus Mk3.5 IPMA firmware-ben, mit lehetne engedélyezni (HDR, companding, frame rate, expozíció/gain stratégia, ROI/binning), és mit törne el vele a downstream feldolgozás. Statikus analízis, semmi flash/ semmi hardver.

**Jelölések:** `[VERIFIED]` = bájtra pontosan ellenőrizve a `host.lst` / `dsp_full.dis` ellen (cím megadva); `[DATASHEET]` = publikus MT9V024/ON Semi register reference és datasheet tudás (külső forrás, nem a repo); `[HYPOTHESIS]` = szerkezeti következtetés.

**Bemenetek:** [IPMA_BIBLE.md](/D:/FF3.5 firmware mods/_github_staging/IPMA/docs/IPMA_BIBLE.md) §4.4/§5 · [m32r_tsr_ic_hpi.md](/D:/FF3.5 firmware mods/_github_staging/IPMA/docs/re/m32r_tsr_ic_hpi.md) §2 (emulátorral végrehajtott init-dump) · [night_vision_r0x35.md](/D:/FF3.5 firmware mods/_github_staging/IPMA/docs/m32r/night_vision_r0x35.md) · [m32r_xcp_meas_debug.md](/D:/FF3.5 firmware mods/_github_staging/IPMA/docs/re/m32r_xcp_meas_debug.md) · [cal_100pct_field_map.md](/D:/FF3.5 firmware mods/_github_staging/IPMA/docs/re/cal_100pct_field_map.md) §8 (Rec 26) · [dsp_video_edma_canny_actl.md](/D:/FF3.5 firmware mods/_github_staging/IPMA/docs/re/dsp_video_edma_canny_actl.md) · [WS3_video_diag.md](/D:/FF3.5 firmware mods/_github_staging/IPMA/docs/dsp/WS3_video_diag.md) · [m32r_csf2f0_architecture.md](/D:/FF3.5 firmware mods/_github_staging/IPMA/docs/architecture/m32r_csf2f0_architecture.md) · listingek: `D:\FF3.5 firmware mods\_github_staging\PSMC\analysis\ipma_fl_m32r.lst`, `D:\FF3.5 firmware mods\_github_staging\IPMA\tools\dsp\dsp_full.dis`.

---

## 0. A szenzor-vezérlés architektúrája (a későbbi kérdésekhez kell)

```
MT9V024 (I2C slave 0x98)  <── 0x4DC4C write / 0x4DFB8 read  ──  M32R
        ▲                                                              │
        │ 0x00080274(reg,val)  OEM RMW író: RO-maszk 0xE1DC4+2*reg,     │
        │   csak változásra ír, visszaolvasás-ellenőrzés nincs itt      │
        │                                                                ▼
        └──────────── shadow RAM u16[0x81953C + 2*reg]  +  flag u8[0x81973C + reg]
                                                   ▲                │ bit0 = "dirty"
   init: 0x80F2C dispatcher (mode-1: 0x80F6C..0x81590) írja a shadow-t;
          boot push 0x817F8..0x819xx (0x80274 / 0x804BC write+verify)
   runtime ciklus: 0x7F238 (OSEK task hívja 0x13668-ból)
          → 0x7F058 → 0x7EC24 (R0x08/09/0xD3/0xD4 push) + R0x0B/R0xD5 újraírás (0x7F1DC..0x7F220)
          → 0x7ECC8 3-állapotú expozíciós állapotgép (R0x0F, R0x0B=590 push)
          → 0x7F534 → 0x7CF28 dirty-flush: minden reg, ahol flag bit0 set:
              0x80274(reg, shadow[reg]) → I2C-re kimegy, bit törlődik
   audit (csak olvassa a fizikai reget, összehasonlít, számlál 0x81EAEC-be,
          NEM ír vissza): 0x80538(reg,val), hívva 0x80A44-ről (R0x35/R0xAB/R0x71) és 0x808xx-ből
```

- Shadow: `u16 @ 0x81953C + 2*reg` [VERIFIED, pl. `0x8195A6` = shadow[0x35], `0x819552` = shadow[0x0B], `0x8196E6` = shadow[0xD5]]; flag bájtok `0x81973C + reg` [VERIFIED `0x7CBB4`, `0x7CBE0`, `0x7CF38`].
- `0x804BC(reg,val)` = írás + I2C visszaolvasás + RO-maszk összehasonlítás, eltérésnél `0x81EAEC++`, max 5 újrapróbálkozás [VERIFIED `0x804BC..0x80534`].
- `0x80538(reg,val)` = csak audit (read via `0x803C4`, összehasonlít, `0x81EAEC++`), **nem push-ol** [VERIFIED `0x80538..0x80588`].
- Dirty-flush: `0x7CF28` (hurok r11=1..255, `btst #0x7` a flagon → `0x80274(reg, shadow[reg])` → `bclr #0x7`) [VERIFIED `0x7CF28..0x7CF90`, hívó `0x7F534`].
- RO maszk: `0xE1DC4 + 2*reg`; R0x35 maszkja `0xE1E2E = 0x0000`, azaz teljesen írható [VERIFIED].
- Chip ID ellenőrzés: R0x00 & 0xFFFF == `0x1324` [VERIFIED `0x81608..0x8160C`].
- A teljes shadow (512 B @ `0x81953C`) MEAS-fagyasztható (`VA 0x80110200`) [VERIFIED, m32r_xcp_meas_debug.md §2.4].
- Frame időzítés: 16 MHz pixel clock, ~30,13 ms/frame (~33,2 fps), 752×480 aktív + 113 blank [architektúra-dok]; 590 sor záridő = 29,98 ms [VERIFIED night_vision_r0x35.md]. R0x05 (HBlank) és R0x06 (VBlank) **soha nincs írva** → POR default marad [VERIFIED: nincs írás a listingben].

---

## 1. Minden írt MT9V024 regiszter (init + runtime)

Init értékek: emulátorral végrehajtott dump of `0x80F6C..0x81590` [VERIFIED, m32r_tsr_ic_hpi.md §2.2]. Regiszter nevek: [DATASHEET] (MT9V024 register reference: 0x08/0x09 = ContextA_ShutterWidth1/2, 0x0A = ContextA_ShutterWidthCtrl, 0x0B = ContextA_TotalShutterWidth, 0x0D = ContextA_ReadMode (BIN_ROW[1:0], BIN_COL[3:2], FLIP_ROW[4], FLIP_COL[5]), 0x0F = SensorTypeCtrl (bit6 = HDR enable), 0x1C = ADCCompMode (12→10 companding), 0x31..0x34 = ContextA_V1..V4 (HDR knee feszültségek), 0x35 = ContextA_AnalogGain (gain = reg/16, max 0x40 = 4,0×), 0x46 = DarkAvgThresholds, 0x47/0x48 = BlackLevelCalibCtrl/Val, 0x70/0x71 = RowNoiseCorrCtrl/RowNoiseConst, 0x80..0x98 = 5×5 lens-shading gain grid (Gain_X0_Y0..), 0x99..0xA4 = AEC/AGC ablak koordináták, 0xA5 = AEC_AGC_Bin, 0xA6 = AEC_UpdateFreq, 0xAB = MaxAnalogGain, 0xAC/0xAD = AEC_MinExp/MaxExp, 0xAE = BinDiffThresh, 0xAF = AEC_AGC_EnableAB, 0xB0 = AEC_AGC_PixCount).

| Reg | Stock érték | Jelentés [DATASHEET] | Ki írja (M32R cím) | statikus / hurok |
|---|---|---|---|---|
| 0x00 | — (RO, `0x1324`) | ChipVersion | csak olvassa `0x8161C/0x81608` | — |
| 0x08 | `0x0001` | ContextA_ShutterWidth1 (HDR rövid exp.) | init `0x80F6C..0x81590`; runtime push `0x7EC24` (`0x7EC44..0x7EC4C`) | init + hurok |
| 0x09 | `0x0002` | ContextA_ShutterWidth2 (HDR hosszú exp.) | init; runtime `0x7EC24` (`0x7EC64..0x7EC6C`) | init + hurok |
| 0x0A | `0x8062` init; State 0 `0x0162`, State 1 `0x0194` | ContextA_ShutterWidthCtrl | init; per-state értékek az architektúra-dok szerint [VERIFIED ott]; olvasva `0x7EEB0`, `0x7F188`, `0x8117C`, `0x817B8` | init + állapotgép |
| 0x0B | `0x00A7` (167) init; max `0x24E` = **590** | ContextA_TotalShutterWidth (sorokban) | init; **minden frame** `0x7F1DC..0x7F1F4` (ha számított ≠ shadow → `sth` + push), állapotváltáskor `0x7EF14/0x7F018` (`0x24E`) | hurok |
| 0x0D | `0x0300` | ContextA_ReadMode (binning/flip bitek [9:8] állítva) | init; boot push `0x817F8..0x81800` | statikus |
| 0x0F | `0x0080` [részleges írás] | SensorTypeCtrl (bit6 = HDR enable) | init; boot push `0x8180C..0x81814`; állapotgép push reg 15: `0x7ED40/0x7ED74/0x7EDB4/0x7EE64` | init + állapotgép |
| 0x1C | **nincs írva** → POR default | ADCCompMode (12→10 companding) | — | — |
| 0x2C/0x2E/0x2F | `0x0007[p]` / `0x0003` / `0x0004` | digitális WB gain (GainBlue/GainGreen2/…) | init; boot push `0x81828/0x8183C/0x81850` (via `0x804BC`) | statikus |
| 0x31..0x34 | **nincs írva** → POR default | ContextA_V1..V4 — HDR knee feszültségek | (a mód-dispatcher `0x80598` tudja írni: `0x80730..0x80770`, reg 0x31/0x32/0x33) | csak módváltáskor |
| **0x35** | **`0x0012` = 18/16 = 1,125×** | ContextA_AnalogGain (max `0x40` = 4,0×) | init `0x81200..0x81214`; boot push `0x8185C..0x81864`; **futás közben soha nem írja** (csak audit `0x80A44`) | statikus |
| 0x46 | `0x160E` | DarkAvgThresholds | init; boot push `0x81890` | statikus |
| 0x47 | `0x00E0` | BlackLevelCalibCtrl | init; boot push `0x818A4` | statikus |
| 0x48 | `0x0060` (96) | BlackLevelCalibVal — black level | init; boot push `0x818B8` | statikus |
| 0x71 | `0x0010` | RowNoiseConst (R0x70 RowNoiseCorrCtrl nincs írva) | init; boot push `0x818C8`; audit `0x80A6C..0x80A74` | statikus |
| 0x80..0x98 | `0x0004`..`0x00C4`/`0x00F4` (5×5 rács, közép magasabb) | Gain_X0_Y0.. — lens shading kompenzáció | init; boot push `0x818D8..` (reg 0x80..) | statikus |
| 0x99..0xA4 | `0,150,300,450,600,752` / `0,104,200,291,459,488` | AEC/AGC ablak/zóna koordináták | init; boot push | statikus |
| 0xA5 | `0x001F` (31) | AEC_AGC_Bin | init | statikus |
| 0xA6 | `0x0004` | AEC_UpdateFreq | init | statikus |
| 0xA8/0xA9 | `0` / `0x0008` | AEC/AGC zóna (név nem pinelt) | init | statikus |
| 0xAB | **`0x0040` = 4,0×** | MaxAnalogGain | init; boot push `0x81874..0x8187C`; audit `0x80A58..0x80A60` | statikus |
| 0xAD | `0x024E` (590) | AEC_MaxExp (max exp. sorban) | init | statikus |
| 0xAE | `0x0006` | BinDiffThresh | init | statikus |
| **0xAF** | **`0`** | **AEC_AGC_EnableAB = 0 → on-chip AEC/AGC KI** | init (memset 0); mód-dispatcher `0x80598` írhatja (`0x8077C`) | statikus |
| 0xB0 | `0x4000` (16384) | AEC_AGC_PixCount | init | statikus |
| 0xB1 | `0` [p] | LVDS_MasterCtrl | init | statikus |
| 0xD2 | `0x0001` | (név nem pinelt) | init | statikus |
| 0xD5 | runtime | shadow `0x8196E6`, **minden frame** újraírva + push (`0x7EF4C`, `0x7F1FC..0x7F220`) | hurok | hurok |
| 0x25 (37) | runtime | shadow `0x819586`, push `0x7FFAC..0x7FFB4`, `0x816D8..0x816E0` | hurok/init-védelem | hurok |
| 0x20, 0xC2, 0x1C, 0x72, 0x01..0x06, 0xC9..0xCE | változó | módfüggő készlet (0x20 = snapshot mód bitek TN-09-225 szerint) | mód-dispatcher `0x80598` (`*0x8050F8` ∈ {1..4} választ), boot `0x81784` | csak módváltáskor |

Megjegyzés: a `0x80598`-as mód-dispatcher által push-olt készlet (0x20, 0xC2, **0x1C**, 0x31..0x33, 0xAF, 0x72, 0x01..0x06, 0xC9..0xCE) azt jelenti, hogy **bizonyos módokban (pl. snapshot mód) az ADCCompMode (0x1C) és a knee feszültségek (0x31..0x33) mégis íródnak** — a fő ágon (mode 1) viszont nem [VERIFIED címek, cél: HYPOTHESIS].

---

## 2. Mi nincs kihasználva / mi korlátozott (pontos stock értékekkel)

| Képesség | Stock állapot | Bizonyíték |
|---|---|---|
| **HDR mód** (R0x0F SensorTypeCtrl bit6 + knee V1..V4 = R0x31..0x34 + SW1/SW2 = R0x08/09) | R0x0F = `0x0080` (bit6 nincs állítva az init dump szerint); R0x31..0x34 nincs írva (POR default); SW1/SW2 = 1/2 sor (jelképes); a tényleges expozíció R0x0B-ből megy | [VERIFIED init dump + `0x80F6C..0x81590`; bit6=HDR: DATASHEET] |
| **12→10 bit companding** (R0x1C ADCCompMode) | fő ágon nincs írva → POR default; a CCDC viszont DATSIZ=6 (10-bit) bemenetet vár, és a bible szerint "12→10 bit" a pipeline alapja | [VERIFIED SYN_MODE=`0x00030600` WS3 §1; R0x1C csak `0x80598`-nál: DATASHEET] |
| **On-chip AEC/AGC** (R0xAF) | **KI**: `0xAF=0`; helyette firmware 3-állapotú hurok (`0x7ECC8`, állapot `0x81EB3C`: belépés State 2 ha shutter≥590 ÉS avg_luma<25 `0x7EFD8/0x7EFE0`; kilépés shutter<577 vagy luma≥31 `0x7F028/0x7F030`). AEC paraméterek (ablak 0x99..0xA4, PixCount 0x4000, MaxGain 0x40, MaxExp 590) elő vannak készítve, csak az enable bit nulla | [VERIFIED `0x7EFD8..0x7F044`, architektúra-dok] |
| **Analóg gain** (R0x35) | fix `0x0012` = 1,125×, **max `0x40` = 4,0×** kihasználatlan; State 2-ben (sötét) sem emeli | [VERIFIED `0x81210`, night_vision_r0x35.md] |
| **Row/column binning** (R0x0D BIN_ROW[1:0]/BIN_COL[3:2]) | R0x0D = `0x0300` — binning bitek nem aktívak (teljes 752×480); datasheet szerint 2×2 és 4×4 binning van a chipben | [VERIFIED érték; BIN bitek: DATASHEET] |
| **ROI / windowing** (R0x01 ColStart, 0x02 RowStart, 0x03 Height, 0x04 Width) | soha nincs írva → teljes aktív tömb | [VERIFIED: nincs írás] |
| **Frame rate / blanking** (R0x05 HBlank, R0x06 VBlank) | soha nincs írva → POR default, ~33,2 fps @ 16 MHz; datasheet: min HBlank 61 (normal), 71 (bin2), 91 (bin4); min row time korlát | [VERIFIED nincs írás; architektúra-dok 33,2 fps; minimumok: DATASHEET] |
| **Context A/B váltás** | egy context használva (SW1/SW2 = 1/2 nem kihasznált); `AEC_AGC_EnableAB` (0xAF) 0 | [VERIFIED] |
| **Black level** | R0x48 = `0x0060` (96), R0x47 = `0x00E0`, R0x46 = `0x160E` — fix kalibrációs értékek; DSP oldalon is van CLAMP/DCSUB (`ops[2] 0x811D1820`) | [VERIFIED] |
| **Row noise correction** | R0x70 nincs írva (POR), R0x71 = `0x0010` RowNoiseConst | [VERIFIED] |
| **Test pattern** (R0x7F/A0..) | nincs írva | [VERIFIED] |

---

## 3. Mit törne el downstream egy-egy változtatás (konkrétan)

1. **CCDC frame formátum (DSP):** `SYN_MODE = 0x00030600` (DATSIZ bits[10:8]=6 → **10-bit bemenet**), `HSIZE_OFF = 1504 = 752×2 B` (`0x811d1c50`), frame méret futás közben számolva `752×480×2 = 0xB0400` (`0x80000BE0/BE8`-ból, `811c9aa4`) [VERIFIED WS3 §1 / dsp_video_edma §1.1]. Bármilyen ablak/binning változtatás (R0x01..0x06, R0x0D) átméretezi a képet → a CCDC `VERT_LINES/HORZ_INFO` csak initkor programozódik, az EDMA3 ROI pitch fixen `hword[0x809F010C] = 752` (`811d56a8`), a 7 puffer fixen `0xB0400` B (`0x80000E00..`) → túlcsordulás vagy szemét; az SR patch-kivágás is beégetett 752 pitch-csel dolgozik (`0x811B43A4/0x811B4500/0x811B4550`: `MVKH 0x2f0000`) [VERIFIED dsp_full.dis]. A M32R DRI oldalon a sorpuffer stride fix `0x2E4` = 740 B (`0x7397C`), 21 soros gyűrű `0x81983C` 16 KiB [VERIFIED]. ROI-k: x0 4 px-re, width 4/8 px-re igazítva (`811d53ec..0x811d5400`) [VERIFIED].
2. **Pixel formátum (10 vs 12 bit):** DATSIZ=6 feltételezi a 10-bites csomagolást. Ha R0x1C-et átállítjuk (companding ki / 12-bit raw), a CCDC minden pixele elcsúszik → teljes kép zaj. [VERIFIED DATSIZ + HYPOTHESIS a következményre, de trivialis.]
3. **HDR knee / tone curve (R0x0F bit6, R0x31..0x34):** a TSR osztályozó whitened PCA-t használ, amelyet a stock tónusgörbére tanítottak; a patch normalizálás (`P_u8 = clamp(mean + ((I<<7)-(mu<<7))/sigma)`, u8 [0,255]) csak globális fényerőt kompenzál, a knee-ok okozta **nemlineáris** átmenetet nem [VERIFIED normalizálás: dsp_sr_classifier_math.md §; következmény HYPOTHESIS]. Ugyanez igaz a lane Canny adaptív küszöbre (`T = trunc(3·sqrt(E))`, `0x81160D00` — lokálisan adaptív, de a cap `ctx+0x6F4`, és `ApplyTrackedPitch_2` felezi 18→9, `ctx+0x70C`) [VERIFIED].
4. **AHB / lux / blob küszöbök (M32R DRI):** `ambient_lux` LUT `0xE1B70` (luma→mlux, sötétben erősen nemlineáris: luma 8→11 között 2700→7300 mlux) → AHB sötét/világos kapu `4000/10000 mlux` (Rec 27 +0x010/+0x014 → `0x80BCCC/0x80BCC8`, olvasva `0xAFD34/0x6CA14/0x6C9F0`) [VERIFIED night_vision_r0x35.md §4 + cal_100pct_field_map.md]. Gain vagy knee változás ezt a leképezést eltolja → AHB téves sötét/nappal döntés. AHB telítési korlát `0x80C1E2` (Rec 27 +0x4E) és a blob/spot küszöbök szintén abszolút fényességűek [VERIFIED night_vision_r0x35.md §4.2 táblázat].
5. **On-chip AEC bekapcsolása (R0xAF=1):** együtt harcolna a firmware 3-állapotú hurokkal (`0x7ECC8`), ami minden frame-ben írja R0x0B-et (`0x7F1DC`) → oszcilláció, double-control; ráadásul R0xAD (AEC_MaxExp=590) és R0xAB (MaxGain=4.0) már a hurokhoz van hangolva [VERIFIED].
6. **Frame rate emelés (R0x05/R0x06 csökkentés):** (a) max expozíció sorokban korlátos — 590 sor = 29,98 ms ≈ teljes frame 33,2 fps-nél, tehát gyorsabb frame-nél a State 2 (éjszakai max expó) **elveszik** [VERIFIED 590 sor = 29,98 ms]; (b) CCDC VD0/VD1 ISR + 5-taskos ROI pipeline + frame-drop watchdog `0x80E` (küszöb 2000/2456 tick, `811ca958/0x811ca424`) túlterhelődhet [VERIFIED]; (c) a HPI/MEAS frame-sync (`0x136F8/0x7D368`) és a `0x2008/0x2010` üzenetek frame-hez kötöttek [VERIFIED]. Datasheet oldal: min HBlank 61 normal módban [DATASHEET].
7. **Geometria (ROI/ablak):** a kamera intrinsics fix: `fx=fy=1167, cx=376, cy=240, pitch=-1°, H=0,5 m` (`0x80E268`) [VERIFIED IPMA_BIBLE §4.3]; az AutoCalibrate pitch/yaw hisztogram (`0x8114B430`, ±4°/±5° klamp) a látóhatár pozícióját (cy=240) feltételezi; bármilyen sor/oszlop-eltolás vagy binning eltolja a vetítést → AutoCalibrate és 3D projekció hibás [VERIFIED konstansok; következmény HYPOTHESIS].
8. **Black level (R0x46..0x48) változtatás:** minden abszolút küszöb (Canny min, AHB blob, lux LUT) eltolódik; a DSP CCDC CLAMP/DCSUB-ja is állítható (`ops[2] 0x811D1820`) → kettős korrekció veszélye [VERIFIED].

---

## 4. Futás közben, flash nélkül átírható-e egy szenzor-regiszter? (shadow → I2C út nyomon követése)

**Igen, RAM-ból, XCP-n keresztül, két lépésben:**

1. **XCP DOWNLOAD ír a shadow-ba:** élő XCP-on-CAN (`0x63E/0x63F`), bootkor feltétel nélkül init [VERIFIED `0xCF460`]. `DOWNLOAD` (PID `0xF0`/`0xEF`) `CAL_PAG` (0x01) resource mögött van: `GET_SEED`/`UNLOCK` (0xF8/0xF7) után ír; az írás `0xD00D8 → ApplXcpWrite (0xCF6D4)`: a `0x00900000..0x00902000` virtuális EEPROM ablakon kívül **minden cím közvetlen RAM-írás**, tehát `0x81953C+2*reg` (shadow) és `0x81973C+reg` (flag) is írható [VERIFIED m32r_xcp_meas_debug.md §1.2/§1.5]. `SET_MTA`/`UPLOAD`/`SHORT_UPLOAD` egyáltalán nem ellenőrzi a ProtectionStatus-t [VERIFIED].
2. **A shadow-írás önmagában NEM megy ki a szenzorra.** Az egyetlen I2C-író az OEM `0x80274`, és runtime csak ezek hívják: init/boot push (`0x817F8..0x819xx`), a mód-dispatcher `0x80598`, az expozíciós hurok (`0x7EC24`, `0x7ECC8`, `0x7F058`-fa), és a **dirty-flush `0x7CF28`** — ez utóbbi minden olyan regisztert kiír, amelynek flag bit0-ja set: `0x7CF28` (hívva `0x7F534`-ről, `0x7F238` IC-ciklusból, amelyet az OSEK task hív `0x13668`-ból) [VERIFIED címek fent]. Tehát: shadow érték átírása **ÉS** `flag[reg] |= 1` (`0x81973C+reg`) után a következő IC-ciklusban a `0x80274` ténylegesen kiírja I2C-n a szenzorra (RO maszkkal szűrve).

**Mikor írja felül a hurok:**
- **R0x0B** (shadow `0x819552`): minden frame-ben, ha a Rec 26 időzítésekből számított záridő eltér (`0x7F1DC..0x7F1F4`, `0x7EF14..0x7F020` — belépés State 2-be: fixen `0x24E`=590) → **R0x0B-et nem érdemes kézzel írni**, a hurok visszaírja.
- **R0xD5** (`0x8196E6`): szintén minden frame (`0x7EF4C`, `0x7F1FC..0x7F220`).
- **R0x0F**: állapotváltáskor push-olódik (`0x7ED40/0x7ED74/0x7EDB4/0x7EE64`).
- **R0x08/0x09/0xD3/0xD4**: `0x7EC24` ágak.
- **R0x25** (37): `0x7FFAC`, `0x816D8`.
- **R0x35 (gain, `0x8195A6`)**: **soha nincs felülírva futás közben** — csak bootkor push-olódik (`0x8185C`) és periodikusan auditálódik (`0x80A44 → 0x80538`, ami csak számol `0x81EAEC`-be, nem ír vissza). Egy XCP-s shadow+flag írás tehát **perzisztens a következő rebootig** [VERIFIED].
- Az audit eltérés esetén csak növeli `0x81EAEC`-et [VERIFIED `0x8050C/0x80574`]; olvassa még `0x8041C`, nullázható `0x8058C` — DTC-riasztás nélkül a symmetric mismatch láthatatlan marad a diagnosztikában [VERIFIED címek; következmény HYPOTHESIS].

**Összefoglaló Q4:** XCP DOWNLOAD (UNLOCK után) → shadow `0x81953C+2*reg` + flag bit0 `0x81973C+reg` → következő IC-ciklus `0x7CF28` → `0x80274` → I2C 0x98 → szenzor. A hurok által kezelt regiszterek (0x0B, 0xD5, 0x0F, 0x08/09, 0xD3/D4, 0x25) felülíródnak; a többiek (pl. 0x35 gain, 0x1C, 0x31..0x34 knee, 0x05/0x06 blanking, 0x0D read mode, 0xAF) kézzel átírva tartósan kint maradnak rebootig. Megjegyzés: a mód-dispatcher (`0x80598`, `*0x8050F8` módválasztó) bizonyos módokban saját készletet push-ol (0x1C, 0x31..0x33 stb.), tehát módváltáskor a kézi értékek egy része felülíródhat [VERIFIED címek; HYPOTHESIS a pontos módokra].

---

## 5. A 3 legígéretesebb kísérlet

1. **Éjszakai analóg gain emelés State 2-ben (R0x35 `0x0012` → `0x0018` (1,5×) vagy `0x0020` (2,0×))** — runtime, XCP-vel vagy a már bizonyított patch-csel (`0x7F048` epilógus-hook). Előny: +33%/+78% jel éjszaka, a DSP CCDC és M32R DRI teljes erősített képet kap; a `0x7FDA4` inverz-gain kompenzációval a lux LUT és AHB kapuk változatlanok maradnak; anti-oszcilláció `0x7F030` küszöb `#41`/`#55`-re emelésével [VERIFIED night_vision_r0x35.md]. Kockázat: AHB retroreflektív tábla false-dip (`0x80C1E2` telítési korlát, kompenzálható Rec 27 `+0x4E=14`, `+0x50=155` kalibrációval), State 1↔2 villogás hiszterézis nélkül.
2. **HDR knee finomhangolás (R0x0F bit6 + ContextA_V1..V4 = R0x31..0x34) alagút/ellenfény ellen** — runtime shadow+flag írással (Q4 út), V1/V2 knee-ok a POR default fölé emelhetők. Előny: a sötét alagút és a világos kijárat/ellenfényszóró egy képen belül is olvasható marad, TSR/AHB nem "vakszik" ki. Kockázat: a tónusgörbe megváltozása a whitened PCA TSR osztályozót és a lux LUT-ot eltolja (ld. Q3/3-4) → először csak a knee-ok kis lépéseit, sötét jelenetben, TSR-statisztikával ellenőrizve; companding (R0x1C) és HDR együttes kezelése datasheet szerint ütközhet.
3. **Frame rate emelés blanking csökkentéssel (R0x06 VBlank, R0x05 HBlank a datasheet minimum 61 felé)** — runtime írható, de a hurok nem írja felül. Előny: 33,2 fps fölé menve kisebb mozgás-elmosódás, jobb sávkövetés nagy sebességnél, kisebb latency. Kockázat: max expozíció sorokban = frame idő → 590 soros éjszakai State 2 ezzel összeomlik (ld. Q3/6); CCDC/EDMA frame budget és `0x80E` watchdog; HPI frame-sync. Alacsonyabb kockázatú változat: nem a frame rate-et, hanem a State 1/2 kapukat (`#590/#25`, `#577/#31` → Rec 26 kalibráció) hangolni — tisztán kalibrációs változtatás, szenzor-regiszter nélkül.

---

## Források

- [IPMA_BIBLE.md](/D:/FF3.5 firmware mods/_github_staging/IPMA/docs/IPMA_BIBLE.md) — §2.1 szenzor, §4.4 IC/HPI, §5 DSP pipeline
- [re/m32r_tsr_ic_hpi.md](/D:/FF3.5 firmware mods/_github_staging/IPMA/docs/re/m32r_tsr_ic_hpi.md) — §2.1 shadow/I2C, §2.2 init dump, §2.3 3-állapotú hurok
- [m32r/night_vision_r0x35.md](/D:/FF3.5 firmware mods/_github_staging/IPMA/docs/m32r/night_vision_r0x35.md) — R0x35 út, `0x80274/0x804BC/0x80538/0x80A44`, lux LUT
- [re/m32r_xcp_meas_debug.md](/D:/FF3.5 firmware mods/_github_staging/IPMA/docs/re/m32r_xcp_meas_debug.md) — XCP DOWNLOAD/UNLOCK, `0xCF6D4`, shadow MEAS VA
- [re/cal_100pct_field_map.md](/D:/FF3.5 firmware mods/_github_staging/IPMA/docs/re/cal_100pct_field_map.md) — Rec 26 IC_THERMAL (exp. időzítések, 75/97 °C), Rec 27 AHB (4000/10000 mlux)
- [re/dsp_video_edma_canny_actl.md](/D:/FF3.5 firmware mods/_github_staging/IPMA/docs/re/dsp_video_edma_canny_actl.md) + [dsp/WS3_video_diag.md](/D:/FF3.5 firmware mods/_github_staging/IPMA/docs/dsp/WS3_video_diag.md) — CCDC SYN_MODE/HSIZE_OFF, 7 puffer, ROI pitch 752, watchdog 0x80E
- [architecture/m32r_csf2f0_architecture.md](/D:/FF3.5 firmware mods/_github_staging/IPMA/docs/architecture/m32r_csf2f0_architecture.md) — 16 MHz/33,2 fps, R0x0A állapotértékek, AEC/AGC ki
- Listingek: `D:\FF3.5 firmware mods\_github_staging\PSMC\analysis\ipma_fl_m32r.lst` (0x7CF28 flush, 0x7ECC8 állapotgép, 0x7F238 IC-ciklus, 0x80274 író, 0x80538 audit, 0x804BC verify, 0x80598 mód-dispatcher, 0x817F8..0x819xx boot push, 0x80F6C..0x81590 init); `D:\FF3.5 firmware mods\_github_staging\IPMA\tools\dsp\dsp_full.dis` (0x811B43xx pitch 752, 0x811FA628 init 752/480)
- [DATASHEET] MT9V024 register reference / ON Semi MT9V024-D datasheet (külső, publikus): register nevek (0x0A/0x0B/0x0D/0x0F bit6 HDR/0x1C ADCCompMode/0x31..0x34 V1..V4/0x35 gain=reg/16 max 4,0/0x46..0x48 black level/0x70/0x71/0x80..0x98 shading grid/0x99..0xB0 AEC-AGC/0xAF EnableAB), 2×2 és 4×4 binning, min HBlank 61/71/91, 10-bit ADC + 12→10 companding, 752×480 aktív.
