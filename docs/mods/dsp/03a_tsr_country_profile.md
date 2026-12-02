# 03a — TSR országprofil: ország/ISO forrás, HUN csoport, StVO 310 blanking

**Cél:** statikus RE slice — honnan kapja a DSP az országkódot, melyik jelcsoport aktív Magyarországnak (ISO 348), és pontosan hol blankolja az M32R host a StVO 310 (település-bejáró) jelet `0xFF`-re.
**Firmware:** `F1FT-14F397-AG` (M32R host, flash base `0x00010000`) és `F1FT-14F397-BE` (TI DM6437 DSP).
**Bemenetek:** [docs/IPMA_BIBLE.md](/D:/FF3.5 firmware mods/_github_staging/IPMA/docs/IPMA_BIBLE.md) §4.4/§5, [docs/re/m32r_tsr_ic_hpi.md](/D:/FF3.5 firmware mods/_github_staging/IPMA/docs/re/m32r_tsr_ic_hpi.md), [docs/re/dsp_sr_classifier_math.md](/D:/FF3.5 firmware mods/_github_staging/IPMA/docs/re/dsp_sr_classifier_math.md), [docs/re/dsp_sr_classes.json](/D:/FF3.5 firmware mods/_github_staging/IPMA/docs/re/dsp_sr_classes.json), [docs/re/dsp_symbols.tsv](/D:/FF3.5 firmware mods/_github_staging/IPMA/docs/re/dsp_symbols.tsv), [docs/re/m32r_uds_did_dtc_can.md](/D:/FF3.5 firmware mods/_github_staging/IPMA/docs/re/m32r_uds_did_dtc_can.md), `tools/dsp/dsp_full.dis`, `tools/dsp/refs.tsv`, `tools/dsp_work/WS5/host.lst`, `firmware/stock/extracted/F1FT-14F397-BE.dsp_inflated.bin` (ország-tábla közvetlenül parse-olva).
**Jelölések:** `[VERIFIED] (cím)` = bájtszinten ellenőrizve a binárisban/listában; `[HYPOTHESIS]` = strukturális következtetés.

---

## 1. Honnan kapja a DSP az ország/ISO kódot?

**Válasz: az M32R host küldi át HPI-n a `0x2008` üzenetben, és a host forrása a NAVI/APIM CAN-üzenet (`HS 0x17E`) — NEM As-Built/DE00, NEM UDS-írható DID.**

### 1.1 Host oldal (M32R, `F1FT-14F397-AG`)

- `[VERIFIED]` CAN **HS `0x17E`** (Vector COM RX PDU 11, 500 ms, forrás APIM/GPS) viszi a *Navigation Speed Limit / Road Class / Country* jeleket az RTE blokkba: `0x82D2B0` (írók `0x22AD4`/`0x22B04`/`0x22B34`/`0x22B64`, RX-indication a `0x80795C` bitjeit törli) — [m32r_uds_did_dtc_can.md:509](</D:/FF3.5 firmware mods/_github_staging/IPMA/docs/re/m32r_uds_did_dtc_can.md>).
- `[VERIFIED]` UDS **DID `0xFD1C`** ("Navigation / TSR Input Status", 4 B, read handler `0x34C68`) olvassa vissza: `writable: false`, csak `0x01`/`0x03` session — tehát a country **nem írható UDS-ből** ([m32r_uds_tables.json](</D:/FF3.5 firmware mods/_github_staging/IPMA/docs/re/m32r_uds_tables.json>)).
- `[VERIFIED]` A host a `0x2008` (Host→DSP, `0x300` B) üzenetbe csomagolja a NAVI country + GPS lat/lon mezőket: builder `0x148A0` (foglalás `0x8B8CC(r4=9, r6=0x300)`, id `0x2008` a `+0x10`-en, küldés `0x8B80C` a `0x805588` handle-en, seq `0x804024`); a payloadot a `0x7E5E8` tölti (hívva `0x14F64`-ről), második builder `0x14F58`. HPI ablak: `0x00100000` — [m32r_tsr_ic_hpi.md §3.3](</D:/FF3.5 firmware mods/_github_staging/IPMA/docs/re/m32r_tsr_ic_hpi.md>).
- `[VERIFIED]` Az **As-Built/DE00 nem országforrás**: a `DE00[0:6] + DE02[13]` csak a kalibrációs variáns-mátrix (`0xE89ED`/`0xE8824`, `0xB5AD8`) kulcsa, ami a Rec-13 stb. rekordokat választja — [m32r_tsr_ic_hpi.md §1.3](</D:/FF3.5 firmware mods/_github_staging/IPMA/docs/re/m32r_tsr_ic_hpi.md>).

### 1.2 DSP oldal (`F1FT-14F397-BE`)

Lánc (minden lépés CALLP/K-ref alapján):

```
HPI/MSGQ RX dispatch tábla 0x8110E250
  → ACTL_HandleMsg_0x2008  0x811f1368
  → 0x811f1380 CALLP ACTL_Unpack_0x2008 0x811f5600   (mezőnév-tábla: "NAVI country" = 0x81105070 → str 0x8110a356)
  → g_SR_VisionInstance 0x804d2a18, country mező +0x1C
  → SR frame processor 0x811f9720
  → 0x811f9f24 CALLP SR_InitOrConfig 0x811b4948
  → 0x811b4a22 LDW *A4[7],A6            (A6 = *(0x804d2a18+0x1C) = ISO kód)  [VERIFIED]
  → 0x811b4a24 CALLP 0x811b3b18 → CountryTable_Loader 0x811b3b1c
```

- `[VERIFIED]` `CountryTable_Loader` (`0x811b3b1c..0x811b3ccc`): a `0x81101710`-en lévő **245 × 24 B ország-táblát** szkenneli (bázis `MVK 0x1710`/`MVKH 0x81100000` @ `0x811b3b78`/`0x811b3b88`, darab `MVK 245` @ `0x811b3ba0`, stride 24 @ `0x811b3bc0`), az entry `+0x00` (ISO numeric) egyezését nézi a keresett ISO-val (`CMPEQ` @ `0x811b3bb4`); találatkor másolja az entry `+0x04`-et (`0x811b3c20`) és `+0x0C`-et (`0x811b3c34`), majd beolvassa az entry `+0x10`-et (`LDW *+A2[4]` @ `0x811b3c44`): **csak ha `+0x10 != 0`, hívja `0x811b3c58`-nál az `SR_ApplyCountryToBanks`-et (`0x811b7018`)**, ami a bank-azonosítókat állítja `0x80A3A2C0[1..3]`-ban (`0x811e3614`/`0x811e36a4`/`0x811e34c0` hívások).
- `[VERIFIED]` Külön ág: a per-track country a `track+0x2870`-ből megy a `0x811b5370 LDW`-n át a `0x811b5378 CALLP 0x811d39a0`-ba (a kiegészítő-táblák konfidencia-kapuzása 8 explicit ISO-maszkkal + default `0xFFFFFFFF`) — [dsp_sr_classifier_math.md §5.2](</D:/FF3.5 firmware mods/_github_staging/IPMA/docs/re/dsp_sr_classifier_math.md>).
- `[HYPOTHESIS]` A `g_SR_VisionInstance+0x1C` (azaz `0x804d2a34`) tényleges író utasítása nem lett közvetlen K-ref alapján kitűzve (a `0x2008` unpack param-bank/staging írói közvetve, pointeren át érik el); az olvasó oldal (`0x811b4a22`) viszont egyértelműen `[VERIFIED]`.

---

## 2. Magyarország (ISO 348) csoportja és engedélyezett jelosztályai

### 2.1 Az ország-tábla felépítése és a HUN entry — közvetlenül parse-olva a binárisból

`F1FT-14F397-BE.dsp_inflated.bin`, `0x81101710`, 245 × 24 B = 5880 B:

- Entry = 6 × u32: `+0x00` = ISO-3166 numeric, `+0x04`/`+0x08`/`+0x0C` = flag-ek, **`+0x10` = 0 mind a 245 entryben**, `+0x14` = csoport.
- `[VERIFIED] (0x81101710 + 98·24)` **HUN = index 98, ISO 348 (0x15C)**, entry: `{0x15C, 1, 1, 2, 0, 7}` → **+0x14 = 7, az alapértelmezett csoport** (237/245 entry ide tartozik). A kivételek: AT(40)=0, BE(56)=1, DE(276)=2, FR(250)=3, IT(380)=4, LU(442)=5, PT(620)=6, ES(724)=6 — éppen a `0x811d39a0` 8 explicit maszkjának országai.

### 2.2 Melyik bank-készlet fut HUN alatt?

- `[VERIFIED]` Mivel minden entry `+0x10`-e 0, a `CountryTable_Loader` soha nem hívja az `SR_ApplyCountryToBanks`-et (`0x811b3c44`-nél a `BNOP` ág), ezért **stockban minden ország — köztük HUN — ugyanazt a fordított EU bank-készletet futtatja**: fő bankok 0..6 (`SRClassifierSet 0x80A37290`, K = 8/17/17/6/14/14/5) + kiegészítő bank Case 0/3 (K=9, `*0x809A5A60 = 3` @ `0x811deba4`) — [dsp_sr_classifier_math.md §4](</D:/FF3.5 firmware mods/_github_staging/IPMA/docs/re/dsp_sr_classifier_math.md>).
- `[VERIFIED]` Az egyetlen ország-függő kapu a `0x811d39a0` (hívva `0x811b5378`-nál): HUN (348) nincs a 8 explicit ISO-maszk között (AT/BE/FR/DE/IT/LU/PT/ES) → **default maszk `0xFFFFFFFF`** → minden kiegészítő-tábla kategória átengedett, `E+0x3C = raw_conf` (a `0x811d3760` továbbra is minden érvényes StVO kiegészítőt `100000`-re kollapszál `E+0x30`-ba).

### 2.3 Magyar szempontból releváns jelek lefedettsége

| Jel | DSP oldal | Host oldal | HUN alatt |
|---|---|---|---|
| Település-bejáró/kijáró **StVO 310/311** (implicit 50 km/h) | **NINCS** a fő master táblában: `0x8110ADB8` 150 entry, 136..149 = kék kötelezők `209100..222200`, `209990`, `270100/270200` (zóna), `999990` — parse-olva, nincs `310xxx/311xxx` [VERIFIED] | érték `310 (0x136)` → `0xFF` (lásd §3) | **nem érkezik kamera felől; implicit 50 nincs kijelezve** |
| Kiegészítő táblák: **idő** (StVO 104030), **időjárás** (105235 nedves, 105236 hó), **járműtípus** (104812 HGV) | aktív suppl bank Case 0/3 K=9 (LUT `0x8110F8A8`): `100020, 104812, 105235, 105236, 104030, 100600, 100601, 100602, 100990` [VERIFIED] | 22 suppl ID ROM-lista `0xE3FD4`, osztály `0x950E0`, conf-kapu 0.5 (`Rec 13` `P+0x244`) | **fedve** — default maszk miatt `E+0x3C = raw_conf` |
| Egyéb járműtípusok (104810/104811/104913 stb.) | a 22 tagú host listában és a `0x811d39a0` bitmaszkban (bit 11..14) benne vannak, de **nincsenek az aktív K=9 bankban** [VERIFIED LUT] | — | kamera nem osztályozza (EU modell) |
| **Minden korlátozás vége** StVO 282000/282001 | Bank 3 idx 3 → `282000` (LUT `0x8110FEF0`), Bank 6 → `282001` (LUT `0x81110058`) [VERIFIED] | `0x9381C`/`0x946E0` felismeri, kijelzés `0xFB` 5 s-ig (`0xA53A4..0xA53DC`) | **fedve** |

---

## 3. StVO 310 blanking az M32R host oldalon — pontos kód és a feloldás módja

### 3.1 A blanking pontos helye

A `0x96310` tracker csak továbbadja az értéket (`0x965FC: st r0,@(0x50,r1)` = `S+0x50`, ahol `r0 = 0x947A4(id)`); a tényleges `310 → 0xFF` átírás a kijelző-kimenet építőben (`0xA4FD0`, a ciklikus `0x99DC8` 7. lépése) történik, a slot-érték bájtépítésénél:

```
0x000A5364  st r5,@r4 / ld r2,@r2        ; r2 = slot érték
0x000A5368  beqz r2,0x000A5378           ; érték == 0 → 0xA5378
0x000A536C  ldi16 r0,#0x136              ; 310  [VERIFIED]
0x000A5370  beq r2,r0,0x000A537C         ; érték == 310 → 0xA537C  [VERIFIED]
0x000A5374  bra.s 0x000A538C
0x000A5378  bnez r12,0x000A5384          ; érték==0: slot1 → 0xFC
0x000A537C  ldi16 r4,#0xFF               ; 0xFF  [VERIFIED]
0x000A5384  ldi16 r4,#0xFC               ; slot1, érték 0 → 0xFC
0x000A538C  mv r4,r2                     ; egyébként az érték megy tovább
0x000A53A0  st r4,@r3                    ; érték-bájt tárolása az Out csoportba
```

- `[VERIFIED] (0xA536C..0xA5390)` Tehát a `310 (0x136)` display-érték ugyanúgy `0xFF`-re (a `b6`-on "nincs korlátozás" sentinel) íródik, mint a 0 érték a slot0-n. Ez a `host.lst`-ben byte-szinten ellenőrizve (`0x000A536C  90 f0 01 36  ldi16 r0,#0x136`).
- `[VERIFIED] (0x94858..0x94868)` Kapcsolódó leképezés: az érték→ID helper itt `0x136`-ot `0x44D90`-re (282000, "minden korlátozás vége") képezi.
- `[VERIFIED] (0x947A4..0x947D8)` A `0x947A4(id)` csak `274505..274631`-re ad vissza km/h-t, minden másra 0-t — így egy esetleges `310xxx` kamera-ID a `0x965FC`-nél már 0 értéket kapna (`S+0x50 = 0` → kijelzés `0xFF`/`0xFC`), tehát a blankolás kétszeresen is véd.

### 3.2 Mit kellene tenni a feloldáshoz?

- **Csak host-oldali patch kell** az `F1FT-14F397-AG` flashben: a `beq r2,r0,0x000A537C` (4 bájt, `b2 00 00 03`) NOP-olása `0xA5370`-nél (fájl-offset `0xA5370 − 0x10000 = 0x95370` az `F1FT-14F397-AG.block00.0x00010000.bin`-ben) már átengedi a 310-es értéket a CAN `b6`-ra. Alternatíva: a `ldi16 r0,#0x136` helyett (`0xA536C`) egy soha elő nem forduló értéket betölteni, vagy a `0xA537C`-nél `0xFF` helyett `50`-et (`0x32`) írni, ha a cél az implicit 50 km/h kijelzése.
- `[HYPOTHESIS]` DSP-oldali patch nélkül a kamera soha nem fog `310xxx/311xxx` ID-t küldeni (nincs a `0x8110ADB8` master táblában), így a feloldás önmagában csak a hoston már meglévő 310-es értékforrásokat (pl. NAVI/fúziós útvonal) érinti; valódi település-tábla felismeréshez DSP oldali osztály vagy host oldali `310 → 50` remap kellene.
