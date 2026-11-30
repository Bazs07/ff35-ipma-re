# WS8 — TI DM6437 DSP (`F1FT-14F397-BE`) `T3.0` Smoke-Test, `T3.2` Canny & `T3.3` Útszél-Fallback Build + Verifikáció

> **Célpont:** `F1FT-14F397-BE` (Continental MFC / Ford Focus Mk3.5 IPMA, TI TMS320DM6437 C64x+ DSP, Little-Endian)  
> **Toolchain:** TI C6000 CGT `v8.3.12` (`D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\bin\`, `cl6x`/`dis6x`/`ofd6x`), MinGW-w64 `gcc` (`-Wall -Wextra -Werror -O2 -std=c99`), Python 3.13  
> **Építő és verifikátor eszköz:** `dsp_re/tools/build_dsp_vbf.py`  
> **Kimeneti VBF fájlok:** `dsp_re/builds/` (4 db teljesen verifikált `.VBF`)  
> **Források és host tesztpad:** `dsp_re/work/WS8/`  
> **Stock alapfájl (érintetlen):** `F1FT-14F397-BE.VBF` (`1,537,280 B`, SHA-256 `fb592c083fdb396880116f612ef0faa694c249f9de545646313283697475f777`)

---

## 1. Univerzális DSP VBF Builder & Verifier (`dsp_re/tools/build_dsp_vbf.py`)

### 1.1. Stage-1 Loader (`0x81C06210`) boot-tábla és integritási szabályok (`[VERIFIED]`)
A `work/WS2/stage1.dis` (`0x81C06210..0x81C06344`) teljes utasításszintű elemzése alapján a builder/verifier pontosan tükrözi a DSP Stage-1 loader minden egyes feltételét:
1. **Zlib konténer (`0x81C06344`, `0x81C033C4`):**
   - Magic: `0xADC0C119` (`blk0[0x00..0x03]` LE), `blk0[0x14..0x1F]` = 12 db `0x00`.
   - `comp_len + 0x20 <= 0x200000` (2 MiB SPI Flash határ), fix blokk-méretnél `comp_len <= 0x176F5C`.
   - `uncomp_len <= 0x600000` (6 MiB DDR2 inflate puffer).
   - **Kötelező `wbits = 11`** (`zlib.compressobj(level=9, method=zlib.DEFLATED, wbits=11)`, fejléc `38 cb`, `CM=8`, `CINFO=3` → 2048 B ablak). A verifier szigorúan `zlib.decompressobj(wbits=11)`-gyel bontja vissza!
2. **TI C64x+ boot-tábla (`0x81C06210`):**
   - Első 4 bájt: `entry = 0x80000000`.
   - Szekciók sorozata: `<u32 size><u32 addr><payload[size]><0x00 pad 4 bájtra>`.
   - Szekció-címtartomány: minden szekció szigorúan `addr + size - 1 < 0x81400000` vagy `addr > 0x81FFFFFF` (a `0x81400000..0x81FFFFFF` Stage-1 buffer tiltott!), átfedés-mentes.
   - **Kötelező pontos terminátor (`0x81C0632C: CMPEQ cur_ptr, end_word_ptr`):** A `0x00000000` lezáró szónak **pontosan `uncomp_len - 4`** ofszeten kell állnia!
   - **Runtime `CODE SEG` CRC biztonság (`WS2` §1.3):** Egyetlen írható (`.bss`/`.data`) szekció sem kerülhet `0x81000000..0x813FFFFF` közé; minden új kódszekció read-only (`0x81221200+`), minden futásidejű állapot/telemetria DDR2 `0x80A70000`-n él.
3. **Fix blokkhosszú újracsomagolás (`0x17707C` B):**
   - A `0x17707C` blokk-0 hossz, az `erase = {0x00200000, 0x0017707c}` fejléc és a záró `0x100` B farok (`0x80` B Sec 1 másolat + `0x7C` B `BootNfo` @ `0x176FFC` + 4 záró nulla) változatlan marad; a `level=9, wbits=11` tömörítéssel nyert ~68–75 KiB hely `0x00` paddinggal töltődik ki `0x20 + comp_len` és `0x176F7C` között.
   - Mind a 6 ellenőrző réteg automatikusan újraszámolódik és visszaolvasással igazolódik:
     `VBF file_checksum (CRC32)` · `Block 0/1/2 CRC16-CCITT-FALSE` · `wrapper crc_comp` · `wrapper crc_uncomp` · `BootNfo+0x24 CRC32` · `boot-tábla walk + TI dis6x`.

### 1.2. Self-Test eredmények (`python dsp_re/tools/build_dsp_vbf.py selftest`)
- **Test 1 (Stock verifikáció):** `F1FT-14F397-BE.VBF` mind a 6 CRC rétege + 21 szekciós boot-tábla (`terminator @0x22447C`) **MATCH**.
- **Test 2 (Exact stream round-trip):** `0` bájt eltérés a gyári `.VBF`-től (**SHA-256 bit-azonos**: `fb592c083fdb3968...`).
- **Test 3 (`zlib level=9, wbits=11` round-trip):** Visszabontott boot-tábla **0 bájt eltérés** (`2,245,760 B`), tömörített méret **`-74,560 B`** (`1,535,836 -> 1,461,276 B`, fejléc `38 cb`), minden CRC **MATCH**.

---

## 2. Összes generált DSP VBF összesítő táblázata (`dsp_re/builds/`)

Minden build azonos teljes VBF méretű (`1,537,280 B`), `zlib wbits=11` (`38 cb`, 2048 B ablak), Blocks 1 & 2 érintetlenek (`CRC16 = 0xDB8E`).

| Fájlnév | Patch tartalom | Boot szekciók / `uncomp_len` | `comp_len` (megtakarítás vs stock) | `VBF file_checksum` | Blk0 `CRC16` | `crc_comp` (`FD22` w2!) | `crc_uncomp` | `BootNfo` `CRC32` | SHA-256 (első 16 hex) |
|---|---|---:|---:|---|---|---|---|---|---|
| **Stock `F1FT-14F397-BE.VBF`** | Gyári referencia | 21 / `0x224480` | `1,535,836 B` (`0 B`) | `0x1EF92C70` | `0xC873` | `0xA6A09E1D` | `0x27261A63` | `0xE5905286` | `fb592c083fdb3968` |
| **`F1FT-14F397-BE_T30_SMOKE.VBF`** | `T3.0` Smoke hook (`0x81221200`, 352 B) | 22 / `0x2245E8` | `1,461,600 B` (**`-74,236 B`**) | `0x8A442301` | `0x9913` | `0x488E9D58` | `0x6D632CD4` | `0xEC376A51` | `68d4313638c6be4e` |
| **`F1FT-14F397-BE_T32_CANNY_2p5.VBF`** | `T3.2` Canny `3.0f → 2.5f` (`0x81160D54`) | 21 / `0x224480` | `1,461,276 B` (**`-74,560 B`**) | `0x1EFF2F11` | `0xB247` | `0x2659F3FB` | `0xF8FB35E2` | `0x3EEAA76D` | `df2a10ee7ec27677` |
| **`F1FT-14F397-BE_T30_T32_CANNY_2p5.VBF`** | `T3.0` Smoke + `T3.2` `2.5f` együtt | 22 / `0x2245E8` | `1,461,600 B` (**`-74,236 B`**) | `0x93C966A8` | `0x2293` | `0xD1B404CE` | `0xDF85B474` | `0xEF6B2E7B` | `66b01dd6d71bef67` |
| **`F1FT-14F397-BE_T33_ROADEDGE_PROTO.VBF`** | `T3.3` Road-Edge Fallback (`0x81221200`, 9,376 B) | 24 / `0x226938` | `1,467,527 B` (**`-68,309 B`**) | `0xB5706E76` | `0x5911` | `0xC9BCA3CD` | `0x691453B3` | `0x374173D4` | `fee0d7b72d6547d6` |

> **Flashelés utáni azonnali UDS visszaigazolás (`WS2` §3.3):** A `22 FD 22` DID 2. szava közvetlenül a futó DSP `crc_comp` értékét adja vissza — így a fenti `crc_comp` oszlopból azonnal igazolható, hogy a DSP valóban a patchelt képpel bootolt!

---

## 3. `T3.0` DSP Smoke-Test (`F1FT-14F397-BE_T30_SMOKE.VBF`)

- **Forrás:** `dsp_re/work/WS8/t30_smoke.c` + `t30_smoke.cmd` → `cl6x -mv6400+ --abi=eabi --mem_model:data=far --no_compress -O2`.
- **In-place patch (`0x811E5EB8`, Sec 09, fo `0xE05C8`):** `0x1FFECE92` (`CALLP.S2 0x811E5514, B3`) → **`0x10766C12`** (`CALLP.S2 0x81221200, B3`).
- **Új boot-szekció (Sec 21):** `.t30_entry` @ `0x81221200 .. 0x8122135F` (`0x160` = 352 B). 0 RTS függőség, 0 `B14` DP hozzáférés, 8 B igazított stack (`A10/A11/B3` mentés).
- **64 bájtos DDR2 telemetria (`0x80A70000 .. 0x80A7003F`) + `BCACHE_wbInv(0x80A70000, 64, 1)` (`0x8121BA10`):**
  - `[0] +0x00`: `0x54333021` (`"T30!"`)
  - `[1] +0x04`: `++frame_cnt` (`1, 2, 3...` ~15 Hz)
  - `[2] +0x08`: `*(uint32_t*)0x8091BAEC` (élő CCDC `raw_img_ptr`)
  - `[3] +0x0C`: `out_ptr` (`A4`, várhatóan `0x80A52610`)
  - `[4] +0x10`: `lane_flags` = `lane_valid | (left_valid<<1) | (right_valid<<2) | (blockage<<4) | (type_left<<8) | (type_right<<12)`
  - `[5] +0x14`: `0x00030000` (v3.0.0)
  - `[6..15]`: `0x00000000` (egyenes vonalú `STW`-kel kinullázva)

**`dis6x` visszaolvasási bizonyíték (a generált VBF-ből):**
```asm
; Hook callsite @ 0x811E5EB8:
811e5eb8   10766c12           CALLP.S2      0x81221200,B3
811e5ebc   e6800700           .fphead       n, l, W, BU, nobr, nosat, 0110100b

; Entry @ 0x81221200 (0x811E5514 hívás érintetlen A4/B4/A6/B6-tal):
81221200   01aa8a28           MVK.S1        0x5514,A3
81221204   01c08f68           MVKH.S1       0x811e0000,A3
81221208   05bc54f4           STW.D2T1      A11,*B15--[2]
8122120c   000c1362           B.S2X         A3
81221210   053c22f4           STW.D2T1      A10,*+B15[1]
81221214   05100fd8           MV.L1         A4,A10
81221218   058c1fd8           MV.L1X        B3,A11
8122121c   01882162           ADDKPC.S2     0x81221220,B3,1
...
; BCACHE_wbInv(0x80A70000, 64, 1) @ 0x8121BA10 + tiszta visszatérés:
81221314   00140362 ||        B.S2          B5                ; B5 = 0x8121BA10
81221328   01850162 ||        ADDKPC.S2     0x81221334,B3,0
8122132c   0211e277           STW.D1T2      B4,*+A4[15]
81221330   0200202a ||        MVK.S2        0x0040,B4         ; byteCnt = 64
81221334   01ac1fda           MV.L2X        A11,B3
81221338   000c0363           B.S2          B3
```

---

## 4. `T3.2` Fakó Sáv Canny Küszöb Patch (`2.5f`)

### 4.1. `0x81160D54` környezet auditja (`dsp_full.dis`)
```asm
81160d34   0500a35b ||        MVK.L2        0,B10             ; 5-bites előjeles imm (-16..+15)!
81160d38       9577 ||        STDW.D2T2     B11:B10,*B15--[1]
...
81160d54   0520206a           MVKH.S2       0x40400000,B10    ; stock: 3.0f (0x40400000)
```
- Mivel `0x81160D34` egy `.L2` egységű **`MVK.L2 0, B10`** (amely csak 5 bites előjeles konstanst tud kódolni, és párhuzamos végrehajtási csomagban áll a `STDW`-vel), **`2.4f = 0x4019999A`** nem írható be 1 szóban az alsó 16 bit miatt.
- Ezzel szemben **`2.5f = 0x40200000`** (`0x0520106A`, **-16,7% adaptív élküszöb**) és **`2.25f = 0x40100000`** (`0x0520086A`, -25%) alsó 16 bitje `0x0000`, így **`0x81160D54` egyetlen 32 bites `MVKH.S2` szavának cseréje 100%-osan tiszta, 0-kockázatú patch**!
- `B10` nem módosul a `0x811611BC` (`MV.L2 B10, B4` → `MPYSP(B10, sqrt(E))`) használatáig.

**`dis6x` visszaolvasási bizonyíték (`F1FT-14F397-BE_T32_CANNY_2p5.VBF`):**
```asm
81160d50   020229aa           MVK.S2        0x0453,B4
81160d54   0520106a           MVKH.S2       0x40200000,B10    ; 2.5f (PATCHED)
81160d58   0628a078           ADD.L1        A5,A10,A12
```
Mind a tiszta `T3.2` (`F1FT-14F397-BE_T32_CANNY_2p5.VBF`, 0 új szekció), mind a kombinált `T3.0 + T3.2` (`F1FT-14F397-BE_T30_T32_CANNY_2p5.VBF`) legenerálva és 100%-osan verifikálva.

---

## 5. `T3.3` Útszél-Fallback Prototípus (`F1FT-14F397-BE_T33_ROADEDGE_PROTO.VBF`)

### 5.1. Architektúra és biztonsági kapuk (`t33_roadedge_core.h` + `t33_roadedge_dsp.c`)
- **0 RTS függőség & 0 `B14` DP hivatkozás (`[VERIFIED]`):** A teljes képkocka-beolvasás, aszfalt-referencia, dobozszűrős lépcsőél-detektálás, 2-menetes robusztus lineáris illesztés (OLS + inlier szűrés) és IEEE-754 `binary32` ↔ `Q10` konverzió **100%-ban fixpontos 32 bites egész aritmetikával** valósul meg (fordítási zászlók: `-mv6400+ --abi=eabi --mem_model:data=far --mem_model:const=far --no_compress -O2`).
- **Elhelyezés (linker `GROUP` garanciával + `--expect-entry 0x81221200`):**
  - Sec 21 `.t33_entry`: `0x81221200 .. 0x812212BF` (`0xC0` = 192 B, `t33_roadedge_hook`)
  - Sec 22 `.text`: `0x812212C0 .. 0x8122363F` (`0x2380` = 9,088 B, `t33_fit_edge_side` + `t33_roadedge_process`)
  - Sec 23 `.const`: `0x81223640 .. 0x8122369F` (`0x60` = 96 B, 16 sor előszámított projekciós táblái)
  - Összes kód+konstans: `9,376 B` (0 írható szekció `0x81xxxxxx`-ben, max stack frame `224 B < 512 B`!).
- **Szigorú biztonsági kapuk:**
  1. **4-argumentumos gyári hívás először:** `0x811E5514(out, cal, extra, err)` érintetlenül lefut.
  2. **Soha nem ír felül aktív festett sávot:** ha `left_valid && conf_left >= 15.0f && type_left ∉ {0, 9}` és jobb oldal is aktív → azonnali pass-through (`skip_reason = 1`), 0 képolvasás! Egyoldali hiánynál a meglévő festett oldal mezői 100%-ban érintetlenek maradnak.
  3. **Blockage & suppress kapu:** ha `blockage_state != 0` vagy `suppress_state != 0` → azonnali kilépés (`skip_reason = 2`).
  4. **Pointer- és tartomány-ellenőrzés:** `raw_img_ptr = *(uint32_t*)0x8091BAEC` csak akkor használható, ha `0x80000E00 <= ptr <= 0x80422600` (a 7-pufferes CCDC gyűrű `0x80000E00..0x804D29FF` pontos keretein belül) és 2-bájt igazított (`skip_reason = 3`).
  5. **Sötétség / zaj kapu:** 16 vízszintes soron (`y = 268..418`, lépés `10`, `Z ≈ 6.7..24.1 m`) közép-aszfalt átlag (`>= 16 LSB`) és MAD (`<= 85 LSB`); adaptív lépcsőküszöb `max(36, 3 * MAD)` + távolabbi külső ablak polaritás-igazolása (monoton aszfalt→padka/fű lépcső).
  6. **Geometriai és sor-konzisztencia kapu:** legalább **`10` inlier sor** (`±0.25 m` maradékhibán belül), **`>= 80%` azonos polaritás**, oldal-táv `[0.70..2.60 m]`, `|heading| <= 0.15 rad`, teljes sávszélesség **`[1.80..4.80 m]`**.
  7. **Kimeneti kódolás:** hiányzó oldalra `type = 7` (road-edge), `conf = 60.0f` (`0x42700000`, M32R `3A948` 2-es közepes szint — szigorúan a festett vonalak `90..100` 3-as szintje alatt!), `comb_quality = 0.60f` (`0x3F19999A`).
  8. **Élő 64 bájtos telemetria (`0x80A70000`, magic `0x54333321 "T33!"`) + `BCACHE_wbInv(0x80A70000, 64, 1)`** (`0x8121BA10`), így a Frame Grabberrel / DFI `0x02`-vel menet közben minden számláló, inlier-szám, aszfalt fényerő/MAD és alkalmazott szélesség élőben olvasható!

### 5.2. Natív Host C tesztpad (`dsp_re/work/WS8/test_t33_host.c`)
Fordítás: `gcc -Wall -Wextra -Werror -O2 -std=c99 test_t33_host.c -o test_t33_host.exe -lm` (**0 warning, 0 error**).  
**Eredmény: `9 PASSED, 0 FAILED` (100% PASS):**

| Teszt | Szcenárió (752×480 10-bit szintetikus kép) | Eredmény |
|---|---|---|
| `T01` | `Q10 <-> IEEE-754 binary32` bit-konverziós pontosság | **PASS** (hiba `< 0.002`) |
| `T02` | Tiszta autópálya (mindkét gyári festett sáv aktív) | **PASS** (100% érintetlen kimenet, `skip=BOTH_OK`) |
| `T03` | Kopott jobb festés + világos kavicspadka (`dL=1.75m` stock, `dR=1.85m`) | **PASS** (`typeR=7, confR=60.0f, q=0.60f, W=3.60m, lat=+0.05m, 16/16 inlier`; bal stock érintetlen) |
| `T04` | Kopott bal festés + sötétebb füves padka (`dL=1.70m`, `dR=1.75m` stock) | **PASS** (`typeL=7, confL=60.0f, W=3.45m, 16/16 inlier`; jobb stock érintetlen) |
| `T05` | Festetlen mellékút, eltolt autó (`dL=1.40m, dR=2.20m, yaw=+0.02 rad`, zaj) | **PASS** (`typeL=typeR=7, W=3.58m, lat=+0.39m, L=16/16, R=16/16`) |
| `T06` | Éjszakai vaksötét + extrém véletlen zaj | **PASS** (0 hamis detektálás) |
| `T07` | `NULL` és tartományon kívüli (`0x80900000`) `raw_img_ptr` | **PASS** (`skip=BAD_IMG_PTR, bad_ptr_cnt=2`, 0 crash) |
| `T08` | Kamera `blockage_state=1` és `suppress_state=2` | **PASS** (`skip=BLOCK_SUPP`, inaktív) |
| `T09` | Irreális útszélesség (`1.50 m < 1.80 m` és `5.00 m > 4.80 m`) | **PASS** (elutasítva) |

---

## 6. Biztonságos lépcsőzetes tesztelési sorrend (Pad / Jármű)

1. **1. lépcső — `T3.0` (`F1FT-14F397-BE_T30_SMOKE.VBF`):**
   - Flasheld fel a DSP VBF-et (M32R AG és kalibráció változatlan!).
   - Olvasd ki **`22 FD 22`**: word 2 == **`0x488E9D58`** igazolja, hogy a Stage-1 loader hiba nélkül betöltötte az újratömörített (`wbits=11`) 22-szekciós boot-táblát.
   - Olvasd ki DFI `0x02`-vel **`0x80A70000`** (64 B) két, 1 másodperccel eltolt pillanatban:
     - `[0] == 0x54333021 ("T30!")`
     - `[1]` (`frame_cnt`) ~`+15`-tel növekszik másodpercenként
     - `[2]` (`raw_img_ptr`) a `{0x80000E00 .. 0x80422600}` CCDC gyűrűben forog
     - `[3] == 0x80A52610`
   - Ellenőrizd, hogy 0 új DTC jelent meg (különösen `0x2E0x` DSP boot vagy `0x810` CODE SEG hiba).
2. **2. lépcső — `T3.2` (`F1FT-14F397-BE_T32_CANNY_2p5.VBF` vagy `F1FT-14F397-BE_T30_T32_CANNY_2p5.VBF`):**
   - `FD22` word 2 == `0x2659F3FB` (csak `T3.2`) vagy `0xD1B404CE` (`T3.0+T3.2`).
   - Fakó festésű útszakaszon ellenőrizd a sávtartás (LKA) / figyelmeztetés stabilitását és hamis riasztás-mentességét.
3. **3. lépcső — `T3.3` (`F1FT-14F397-BE_T33_ROADEDGE_PROTO.VBF`):**
   - `FD22` word 2 == `0xC9BCA3CD`.
   - Először **statikus / utasoldali megfigyeléssel** olvasd ki **`0x80A70000`** (64 B): `[0] == 0x54333321 ("T33!")`, nézd meg `fb_left_hits`, `fb_right_hits`, `last_width_q10`, `last_asph_mean/mad` értékeket festett és festetlen útszakaszokon!
   - **Azonnali rollback:** bármely lépcsőnél a gyári `F1FT-14F397-BE.VBF` visszaflashelése (`FD22` word 2 → `0xA6A09E1D`) 100%-osan visszaállítja a gyári állapotot.
