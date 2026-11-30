# Focus Mk3.5 IPMA (`F1FT-14F397-AG`, M32192) — Night Vision Boost (`MT9V024 R0x35`) & Frame Grabber v2 Útmutató

**Dátum:** 2026-11-30  
**Célplatform:** Ford Focus Mk3.5 FL IPMA (`CSF2F0`, `F1FT-14F397-AG`, Renesas M32192 BE + TI DM6437 DSP + Aptina `MT9V024` CMOS)  
**Reprodukálható builder:** [`tools/m32r/build_night_vision_patch.py`](../../tools/m32r/build_night_vision_patch.py)  
**M32R emulátoros tesztek:** [`emulator/m32r_emu/tests/night_vision.rs`](../../emulator/m32r_emu/tests/night_vision.rs)  
**Frame Grabber v2 kliens:** [`tools/client/ipma_frame_grabber.py`](../../tools/client/ipma_frame_grabber.py)

---

## 1. Áttekintés és biztonsági architektúra

A gyári `F1FT-14F397-AG` firmware boot-kor (`0x00081210`) fixen **`R0x35 = 0x0012` (`18/16 = 1,125×`)** analóg erősítésre állítja az Aptina `MT9V024` kameraszenzort, és futás közben **soha nem emeli meg** — még State 2-ben (koromsötét, maximális `R0x0B = 590` sor záridő) sem.

**Miért TILOS a boot-kori `0x00081210` (`#0x12`) globális emelése?**
- Nappal és szürkületben is megemelné az erősítést, csökkentené a dinamikatartományt (hamarabb klippelő fényszórók/égbolt) és eltolná a nappali `ambient_lux` becslést.

**A Night Vision Boost megoldása (kizárólag State 2 sötétben aktív):**
1. **Dinamikus `R0x35` kapcsolás State 2-ben (`0x0007F048` egységes epilógus-hook → `0x0008C2C0`):**
   - **Konzervatív `1,5×` mód:** `R0x35 = 0x0018` (`24/16 = 1,50×`, **`+33,3%`** a gyári `1,125×`-höz képest).
   - **Erősebb `2,0×` mód:** `R0x35 = 0x0020` (`32/16 = 2,00×`, **`+77,8%`** a gyári `1,125×`-höz képest).
   - State 2-ből kilépve (State 0 vagy State 1): **azonnal visszaállítja `R0x35 = 0x0012`-re (`1,125×`)**.
   - **0 I2C spam:** kizárólag akkor hívja a gyári `0x00080274` I2C írót, ha `shadow[R0x35] != desired_gain` (pontosan `1×` belépéskor és `1×` kilépéskor).
   - **0 DTC / shadow-HW szinkron:** `shadow[R0x35]` (`0x008195A6`) kizárólag sikeres I2C írás (`r0 == 0`) után frissül; tranziens I2C NACK esetén automatikusan újrapróbálkozik a következő képkockán.
2. **Kötelező anti-oszcillációs hiszterézis (`0x0007F030`):**
   - A State 2→1 kilépési fényerő-küszöb (`cmpui r9, #31`) arányosan emelve: **`#41` (`1,5×`)** / **`#55` (`2,0×`)** — teljesen kizárja a State 1 ↔ State 2 villogást.
3. **`ambient_lux` (`0x0007FCCC`) egzakt inverz-gain kompenzáció (`0x0007FDA4`):**
   - State 2 boost alatt visszaskálázza a LUT bemeneti `avg_luma`-t (`3/4` az `1,5×`-nél, `9/16` a `2,0×`-nél), így sem az AHB sötét/városi küszöb (`[0x80C8C0]`, `4 000 / 10 000 mlux`), sem a HCM `lux6` (`0x298 b2[5:0]`) nem tolódik el, és nincs `r4 >= 32` LUT kiesés sem — miközben a DSP CCDC (LD/TSR) és az M32R DRI teljes hardveres analóg erősítést kap!

---

## 2. Disassembly-bizonyított `MT9V024 R0x35` I2C útvonal és OEM önellenőrzés

### 2.1 Boot init, RO-maszk és I2C író (`F1FT-14F397-AG`)

| Elem | Flash / RAM cím | Disassembly bizonyíték |
|---|---|---|
| **Boot shadow init** | `0x00081200..0x00081214` | `ld24 r1,#0x8195A6` → `or3 r8,r5,#0x12` (`0x0012 = 18/16 = 1,125×`) — **érintetlen marad!** |
| **Boot I2C feltöltés** | `0x0008185C..0x00081864` | `ldi8 r4,#53` (`0x35`), `lduh r5,@0x8195A6`, `bl.l 0x00080274` |
| **RO bitmaszk (`R0x35`)** | `0x000E1DC4 + 2*0x35 = 0x000E1E2E` | `u16 BE = 0x0000` (mind a 16 bit írható `0x00080274`-gyel!) |
| **OEM I2C RMW író** | `0x00080274(r4=reg, r5=val)` | `0x0004DFB8(0x98, sp+0x1C, 3)` (I2C read) → maszk → `beq r1,r11,done` → `0x0004DC4C(0x98, sp+0x1C, 3)` (I2C write) → diag log `0x81EAF4` (`[0x81EC1F] < 8`). Visszatérés: `0` = OK, `3` = I2C hiba. Megőrzi `r8..r12, fp, lr, sp` regisztereket. |
| **Periodikus HW önellenőrzés** | **`0x00080A44 → 0x00080538`** | **`ldi8 r4,#53; lduh r5,@(0x6A,r8)` (`0x81953C+0x6A = 0x8195A6`) → `bl.l 0x00080538`!** Beolvassa I2C-n (`0x803C4`) a fizikai `R0x35`-öt és összehasonlítja `*(u16*)0x8195A6`-tal; eltérés esetén növeli a **`[0x81EAEC]`** hibaszámlálót! |

> **Kritikus felfedezés:** A `0x00080A44 → 0x00080538` periodikus szenzor-audit miatt **kötelező** a `shadow[R0x35]` (`0x008195A6`) és a fizikai `R0x35` szigorú szinkronban tartása. A patch kizárólag sikeres `0x00080274` (`r0 == 0`) után frissíti `0x008195A6`-ot, ezért `[0x81EAEC]` minden állapotban `0` marad!

### 2.2 IC állapotgép (`0x0007ECC8..0x0007F054`) és egységes epilógus-hook (`0x0007F048`)

Az `0x0007ECC8(r4=avg_luma, r5=shutter, r6=...)` függvény összes ága (State 0, 1, 2 és `[0x81EB34]` speciális módok) egyetlen közös epilóguson (`0x0007F048`) lép ki:

```asm
; Gyári State 2 blokk (0x0007F028..0x0007F054):
0x0007F028  80 5a 02 41  cmpui r10,#577          ; shutter < 577 -> State 1
0x0007F02C  7c 03 f0 00  bc.s  0x0007F038 || nop
0x0007F030  80 59 00 1f  cmpui r9,#31            ; <-- PATCH: #41 (0x29, 1.5x) / #55 (0x37, 2.0x)
0x0007F034  7c 03 f0 00  bc.s  0x0007F040 || nop
0x0007F038  e0 81 eb 3c  ld24  r0,#0x81EB3C
0x0007F03C  61 01 21 40  ldi8  r1,#1 -> st r1,@r0 ; State 2 -> State 1
0x0007F040  e1 81 eb 38  ld24  r1,#0x81EB38
0x0007F044  60 01 20 41  ldi8  r0,#1 -> st r0,@r1
0x0007F048  10 88 2e ef  mv r0,r8 -> ld lr,@sp+  ; <-- PATCH: bra.l 0x0008C2C0 (nv_gain_sync)
0x0007F04C  2b ef 2a ef  ld r11,@sp+ -> ld r10,@sp+
0x0007F050  29 ef 28 ef  ld r9,@sp+ -> ld r8,@sp+
0x0007F054  4f 18 1f ce  addi sp,#24 -> jmp lr
```

A `0x0008C2C0` code cave-ben lévő `nv_gain_sync` (68 bájt) az `0x0007ECC8` már elmentett `r9`/`r10` keretét használja (0 extra stack-művelet, `sp` változatlan!):

```asm
0x0008C2C0: bnez r8, nv_epilogue          ; ha már volt I2C hiba ebben a tickben -> skip
0x0008C2C4: ld24 r0, #0x81EB3C            ; &IC_state
0x0008C2C8: ld r0, @r0 -> ldi8 r1, #2
0x0008C2CC: ldi8 r5, #0x12 || nop         ; alapértelmezett: gyári 1.125x
0x0008C2D0: bne r0, r1, nv_check_shadow   ; State 0 vagy 1 -> 0x12
0x0008C2D4: ldi8 r5, #BOOST || nop        ; State 2 -> 0x18 (1.5x) vagy 0x20 (2.0x)
nv_check_shadow:
0x0008C2D8: ld24 r2, #0x8195A6            ; &shadow[R0x35]
0x0008C2DC: lduh r1, @r2 || nop
0x0008C2E0: beq r1, r5, nv_epilogue       ; változatlan -> 0 I2C forgalom!
0x0008C2E4: mv r9, r5 -> mv r10, r2       ; desired_gain & &shadow megőrzése (0x80274 callee-saved!)
0x0008C2E8: ldi8 r4, #0x35 || nop
0x0008C2EC: bl.l 0x00080274               ; OEM I2C RMW író (slave 0x98)
0x0008C2F0: mv r8, r0 || nop              ; I2C státusz továbbítása
0x0008C2F4: bnez r0, nv_epilogue          ; I2C hiba -> régi shadow marad (köv. frame újrapróbál!)
0x0008C2F8: sth r9, @r10 || nop           ; shadow[R0x35] = desired_gain (0 DTC!)
nv_epilogue:
0x0008C2FC: mv r0, r8 -> ld lr, @sp+      ; eltolt 0x0007F048 utasítás
0x0008C300: bra.l 0x0007F04C              ; visszatérés a gyári epilógusba
```

---

## 3. Anti-oszcilláció matematika (`0x0007F030`)

State 1→2 belépés gyári feltétele (`0x0007EFD8..0x0007EFE4`):
- `shutter >= 590` **ÉS** `avg_luma < 25` (legvilágosabb belépési pont: `avg_luma = 24` gyári `18/16 = 1,125×` gainnel).

Amint belép State 2-be, az analóg gain a gyári `18/16`-ról `G/16`-ra nő (relatív növekedés: `G / 18`), így a következő képkockán a mért `avg_luma` is arányosan `G / 18`-szorosára ugrik:

| Mód | `R0x35` | Relatív gain (`G / 18`) | Legrosszabb belépési `avg_luma` (`24 × G/18`) | Gyári `#31` küszöbbel | Patchelt `0x0007F030` (`31 × G/18`) | Hiszterézis tartalék | Ekvivalens kilépési `luma` (gyári skálán) |
|---|---|---|---|---|---|---|---|
| **Gyári** | `0x0012` (`1,125×`) | `1,000×` | `24,0` | Stabil (`24 < 31`) | `#31` (`0x1F`) | `7` egység | `31,00` |
| **1,5× (ajánlott)** | **`0x0018` (`1,50×`)** | `24/18 = 1,333×` | **`32,0`** | **OSZCILLÁL (`32 >= 31`)!** | **`#41` (`0x29`)** | **`9` egység (`32..40`)** | `30,75` |
| **2,0× (erős)** | **`0x0020` (`2,00×`)** | `32/18 = 1,778×` | **`42,7`** | **ERŐSEN OSZCILLÁL (`43 >= 31`)!** | **`#55` (`0x37`)** | **`12` egység (`43..54`)** | `30,94` |

---

## 4. `ambient_lux` (`0x0007FCCC`), AHB sötét küszöb (`[0x80C8C0]`) és HCM `lux6` elemzés

### 4.1 A valódi gyári `0x000E1B70` sötét LUT (`shutter == 590`)

A `0x0007FCCC(r4=avg_luma, r5=shutter)` függvény State 2-ben (`r5 >= 590`) a `0x0007FDA4` ágra ugrik, ahol `0 < r4 < 32` esetén a `0x000E1B70` ROM táblából (`[13..22]`) lineárisan interpolálja a `mlux` értéket (8-elemes mozgóátlag `0x81EC30..4F`, eredmény → `[0x80C8C0]`, HCM `lux6 = [0x80C8C0] >> 10`):

| LUT index | `shutter` | `avg_luma` (`r4`) | `mlux` (`[0x80C8C0]`) | HCM `lux6` (`mlux >> 10`) | AHB zóna (`Rec 27`: `<= 4 000` ON / `>= 10 000` OFF) |
|---:|---:|---:|---:|---:|---|
| 13 | 590 | 31 | 46 000 | 44 | Világos / városi (`>= 10 000`) |
| 14 | 590 | 29 | 40 000 | 39 | Világos / városi |
| 15 | 590 | 26 | 22 000 | 21 | Világos / városi |
| 16 | 590 | 23 | 16 500 | 16 | Világos / városi |
| 17 | 590 | 17 | 8 800 | 8 | Hiszterézis (`4 000..10 000`) |
| 18 | 590 | 11 | 7 300 | 7 | Hiszterézis (`lux6 >= 5`) |
| 19 | 590 | 10 | 5 350 | 5 | Szürkület határ (`lux6 = 5`) |
| **20** | **590** | **8** | **2 700** | **2** | **Sötét országút (`<= 4 000`, `lux6 < 5`)** |
| 21 | 590 | 1 | 400 | 0 | Koromsötét |
| 22 | 590 | 0 | 0 | 0 | Koromsötét |

### 4.2 Mi történne kompenzáció NÉLKÜL vs. a `0x0007FDA4` (`nv_lux_comp`) kompenzációval?

A `0x000E1B70` tábla **erősen nemlineáris** a sötét tartományban (`luma = 8 → 11` között `2 700 → 7 300 mlux`, azaz `2,70×`-es ugrás!), ráadásul a `0x0007FDA8` (`cmpui r4, #32`) **`r4 >= 32` felett eldobja a frissítést (`r0 = 0`)**:

| Valós jelenet (gyári `luma`) | Gyári `mlux` / `lux6` | Naiv lineáris becslés (`2700 × 1,5` / `× 2,0`) | **Valós nemlineáris LUT kompenzáció NÉLKÜL** | **Patchelt `nv_lux_comp` (`0x0007FDA4`) eredménnyel (emulátorral igazolva)** |
|---|---|---|---|---|
| Sötét országút (`luma = 8`) | **`2 700 mlux` (`lux6 = 2`)** | `1,5×`: `4 050 mlux` (`lux6 = 3 < 5`) <br> `2,0×`: `5 400 mlux` (`lux6 = 5`) | `1,5×` (`luma = 11`): **`7 300 mlux` (`lux6 = 7`)** — AHB `4 000` felett!<br>`2,0×` (`luma = 14`): **`8 050 mlux` (`lux6 = 7`)** | **`1,5×` (`luma=11 → 8`): `2 700 mlux` (`lux6 = 2`) — 0,0% hiba!**<br>**`2,0×` (`luma=14 → 8`): `2 700 mlux` (`lux6 = 2`) — 0,0% hiba!** |
| Sötét közvilágítás határ (`luma = 12`) | `7 550 mlux` (`lux6 = 7`) | — | `2,0×` (`luma = 21`): **`13 933 mlux`** (átlépi a `10 000` AHB OFF küszöböt!) | `2,0×` (`luma=21 → 12`): **`7 550 mlux` — 0,0% hiba!** |
| State 2 belépési határ (`luma = 24`) | `18 333 mlux` (`lux6 = 17`) | — | `1,5×` (`luma = 32`) / `2,0×` (`luma = 43`): **`0` (LUT dropout @ `0x7FDA8`!)** | **`1,5×` (`32→24`) & `2,0×` (`43→24`): `18 333 mlux` (0 dropout!)** |

**A `nv_lux_comp` (`0x0008C304..0x0008C32F`, 44 B, 0 osztás) működése:**
- Csak akkor aktiválódik, ha `*(u16*)0x8195A6 == BOOST_GAIN` (tehát State 0/1-ben 100%-ban átlátszó).
- **`1,5×` (`18/24 = 3/4`):** `r4 = max((r4 * 3 + 2) >> 2, 1)`
- **`2,0×` (`18/32 = 9/16`):** `r4 = max((r4 * 9 + 8) >> 4, 1)`
- Az AHB (`4 000 / 10 000 mlux`) és a HCM `lux6` **mind `1,5×`, mind `2,0×` módban 100%-osan gyári fizikai skálán marad**, míg a DM6437 DSP CCDC (LD/TSR) és az M32R DRI a teljes felerősített 10-bites képet kapja!

> [!IMPORTANT]
> **AHB tábla-visszaverődés (Road-Sign False-Dip) kompenzáció `R0x35 1,5×` mellé (lásd [`ahb_road_sign_false_dip.md`](ahb_road_sign_false_dip.md) §3.3 és §5.1):**  
> Az AHB telítési küszöbszámítója (`0x00062870`) nem olvassa a `R0x35` erősítést (`0x8195A6`), ezért `1,5×` Night Vision boost mellett a retroreflektív KRESZ-táblák spot-fényereje (`node+0x7B`) `+33%`-kal emelkedik és könnyebben átüti a gyári `0x80C1E2` telítési korlátot (`Rec+0x4E = 4`).  
> **`NIGHTVISION_1p5x` vagy `TIER0_FG_NV1p5x` mellé kifejezetten a [`firmware/patched/cal/F1FT-14F398-AG_LKA35_LCA35_HOLD12_AHB30_25_1p5s_LCA_BALANCED_REC5_SIGNFIX_NV.VBF`](../../firmware/patched/FLASH_GUIDE.md) kalibráció ajánlott**, amely az Opció A2 táblaszűrő (`Rec+0x5C=-100`, `+0x5F=0`, `+0x60=35.0`, `+0x6C=4.5`, `+0x44=-0.5`, `+0x4D=32`) mellett a `1,5×` gainhez hangolt **`Rec+0x4E = 14`** és **`Rec+0x50 = 155`** küszöböket alkalmazza (builder: [`tools/m32r/build_ahb_signfix_cal.py`](../../tools/m32r/build_ahb_signfix_cal.py)).

---

## 5. Code cave audit és 0-átfedés igazolás

- **Elutasított zóna (`0x000D5ACA..0x000D5B59`):** A bináris pointer-audit feltárta, hogy a Vector COM konfigurációs tábla (`0x000D50E0` / `0x000D50E4`) élő 32-bites pointerekkel hivatkozik `0x000D5ACA`-ra és `0x000D5B12`-re (`0xFF` default szignáltáblák) — **ezért szándékosan elkerültük!**
- **Választott, 100%-ban tiszta code cave: `0x0008C2C0..0x0008C427` (360 B, halott OSEK `OSServiceId_SetAbsAlarm` `#51`):**
  - Használt terület: **`0x0008C2C0..0x0008C32F` (112 B / 360 B)**; `0` db 32-bites pointer, `0` db `ld24` hivatkozás, `0` db külső branch/call a teljes firmware-ben.
  - **0 átfedés** mind a 3 aktív és tervezett M32R patch-csel:
    - Tier 0 `0x298`: `0x0001013C..0x000101FF` + `0x0002548C`
    - Raw Frame Grabber: `0x00032E40..0x00032EAF` + `0x0008BFF8..0x0008C17F` + `0x000D9FFB..0x000DA207`
    - Night Vision Boost: `0x0007F030` + `0x0007F048` + `0x0007FDA4` + **`0x0008C2C0..0x0008C32F`**
    - Fenntartott `0x299..0x29B` multi-object: `0x0008D8CC..0x0008DD07` (érintetlen!)

---

## 6. Generált VBF-ek, 4-rétegű CRC-k és teszteredmények

### 6.1 Új VBF fájlok (mind `verify-exe` 4/4 PASS, sentinelek `0xB0F0FFFF / 0xB0F0FFFF` OK)

| Fájl | Patch méret | L0 (`CRC-32C` @ `0xF4E30`) | L1 (`BootNfo CRC-32` @ `0x10224`) | L2 (`VBF CRC-16` @ `0xE52E9`) | L3 (`file_checksum` @ `0x49D`) |
|---|---:|---|---|---|---|
| *(Gyári referencia `F1FT-14F397-AG.VBF`)* | `0 B` | `0x46C3AE4E` | `0x0CBC60C1` | `0x564A` | `0xA07D1048` |
| **`patches/F1FT-14F397-AG_NIGHTVISION_1p5x.VBF`** | `124 B` | `0xA9E9326E` | `0x714394C0` | `0xBDCB` | `0x4A5FAA47` |
| **`patches/F1FT-14F397-AG_NIGHTVISION_2p0x.VBF`** | `124 B` | `0xA6178867` | `0xB6952B2D` | `0x12E1` | `0x32688778` |
| **`patches/F1FT-14F397-AG_TIER0_FG_NV1p5x.VBF`** *(Minden-egyben: Tier 0 + FG + NV 1,5×)* | `840 B` | `0x9E2433C4` | `0x55B703AA` | `0x0A62` | `0xDAEA3FB5` |

### 6.2 Verifikációs eredmények

- **`cargo test` (`tools/m32r_emu`):** **30 / 30 PASS** (0 warning):
  - `exe_reseal`: 5/5 PASS
  - `frame_grabber`: 4/4 PASS
  - `integration`: 14/14 PASS
  - `night_vision`: 4/4 PASS (valódi `0x0007ECC8`, `0x00080274`, `0x00080538`, `0x0007FCCC` végrehajtás: `1→2` pontosan 1× I2C írás, 0 I2C spam, `r9=32..40` / `43..54` anti-oszcilláció, `r9=41` / `55` és `shutter=576` azonnali visszaállás `0x12`-re, I2C NACK auto-retry, `[0x81EAEC]==0` OEM audit, `ambient_lux` pontos `2 700 mlux` kompenzáció, plusz teljes `TIER0_FG_NV1p5x` regresszió 721 920 B DSP frame-mel!)
  - `vision`: 3/3 PASS
- **`m32r_emu sim-uds-upload --vbf patches/F1FT-14F397-AG_TIER0_FG_NV1p5x.VBF --full-frame`:**
  - `DFI=0x01` M32R DRI (`0x0081983C`, `16 384 B`): **PASS** (106 blokk, `maxBlockLen=158`)
  - `DFI=0x02` DSP DDR2 (`0x80000E00`, `721 920 B`): **PASS** (`bswap32` bájtpontos, 4 628 blokk, 180 480 HPI szó, 4 628 OEM flush)
- **`python -B tools/ipma_frame_grabber.py --self-test`:** **PASS** (DRI 16 KiB + DSP HPI 42 000 B BSC `255→0` wrap + 7-pufferes CCDC FIFO pointer-feloldás `slot 1` és `next_idx=0 → slot 3` wrap + érvénytelen `k=7` elutasítás + `T3.0` 64 B smoke-blokk dekódolás + 10-bit/8-bit PGM export).

---

## 7. Használat és újraépítés

```powershell
# 1. Night Vision patch-ek + mindhárom VBF reprodukálható újragenerálása & 4/4 verify-exe:
python -B tools/build_night_vision_patch.py

# 2. Tore-free CCDC Frame Grabber v2 (7-pufferes gyűrű + 4-elemes pinelt FIFO):
python -B tools/ipma_frame_grabber.py --interface socketcan --channel can0 dsp-frame --auto-fifo --out frame0

# 3. T3.0 DSP smoke-test szignatúra-blokk olvasása (0x80A70000, 64 B, magic 0x54333021):
python -B tools/ipma_frame_grabber.py --interface socketcan --channel can0 --read-t30-smoke

# 4. Offline Frame Grabber v2 önellenőrzés:
python -B tools/ipma_frame_grabber.py --self-test
```
