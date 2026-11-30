# Focus Mk3.5 IPMA (`F1FT-14F397-AG`, M32192) — Multi-Object `0x299..0x29B`, CAN TX Mailboxok & Imager (`MT9V024`) / LVDA Statikus RE

**Dátum:** 2026-11-30  
**Elemzett binárisok és források (közvetlen gépi kódú verifikáció):**
- M32R EXE disassembly: `_github_staging/PSMC/analysis/ipma_fl_m32r.lst` (`F1FT-14F397-AG`, base `0x00010000`, Renesas M32192 big-endian)
- M32R EXE nyers bináris: `_github_staging/IPMA/extracted/F1FT-14F397-AG.block00.0x00010000.bin` (`937 528 B`, `0x00010000..0x000F4E37`)
- Mk4 HCM Option 2c spec: `_github_staging/HCM/mk4_HCM/MK4_HCM_GLARE_FREE_SPEC_OPTION2C.md`
- DSP RE leletek: `_github_staging/IPMA/dsp_re/findings/WS4_outputs_params.md`, `WS6_deep_closure.md`

**Jelölések:** **`[B]`** = 100%-ban disassembly- és bináris-címekkel bizonyított tény; **`[H]`** = hipotézis / még futásidőben igazolandó részlet.

---

## 0. Négy kritikus korrekció és biztonsági megállapítás a korábbi dokumentumokhoz képest `[B]`

A közvetlen M32R disassembly-audit 4 olyan kritikus pontot tárt fel, amelyet a korábbi jegyzetek/specifikációk pontatlanul vagy hibásan kezeltek:

1. **`spot+0x07` (`*(u32*)(node+0x04) + 0x07`) NEM pixel-szélesség, hanem szín-/fényerő-csatorna (`0..255`) `[B]`:**
   - A `0x00074CE0..0x00074E84` kód (`(r8 + sp[0x2F] + r9) / 3` clamp `0..255`) 3 csatornás fényerő/szín mintákat másol `spot+0x07`, `spot+0x08`, `spot+0x09` bájtokba (nem bounding-box szélességet!).
   - A `MK4_HCM_GLARE_FREE_SPEC_OPTION2C.md` §4.1 `w = spot+0x07` képlete egy fényes fényszórónál (`~200..255`) fél képernyő széles téves sötét zónát adna! **Javítás:** párosított (`node+0x08 != NULL`) járműnél a két lámpa `(x1, x2)` középpontja adja a járműszélességet (+ kis fix margó, pl. `±4 px`), párosítatlan célpontnál fix fél-szélesség (`±4 px`) és ESP32-oldali szögmargó használandó.
2. **`node+0x52` (`x_px`) és `node+0x54` (`y_px`) valóban DRI ROI-relatívak (`roi_x ≈ 9 px`, `roi_y ≈ 1 px`) `[B]`:**
   - Minden valódi 3D projekció (`0x00054124`, `0x00054C14`, `0x0006E37C`, `0x00077A2C`, `0x0007A90C`) **hozzáadja** `roi_x = *(u16*)(*(u32*)0x80C930 + 0x54)` és `roi_y = *(u16*)(*(u32*)0x80C930 + 0x5A)` értékét a `0x0080E268` kameramodell hívása előtt.
   - `0x0006BB60..0x0006BC78` (`0x0006C6FC` fallbackkal egyezően) ROM defaulttal `roi_x = 9 px` (`0..11 px` tartomány), `roi_y = 1 px` (`0..1 px`). **`roi_x` elhagyása `~0,44°` szisztematikus balra-eltolást okozna azimutban!** (`roi_y ≈ 1 px = 0,05°`, ezért nem okozott észrevehető hibát a gyári `0x0006D4FC`-ben, de `0x299..0x29B`-ben mindkettőt kötelező hozzáadni!)
3. **A `0x000D4F38..0x000D5055` NEM egybefüggő 286 B `0xFF` code cave — a közepén (`0x000D4FC4..0x000D4FC9`) élő Vector COM tábla (`0x000D4FC6`) lakik `[B]`:**
   - A `0x000281C8`, `0x00028B78` és `0x00029A28` utasítások közvetlenül `ld24 rX, #0xD4FC6`-ot hivatkoznak! Valójában **két különálló 140 B-os `0xFF` zóna** van itt (`0x000D4F38..0x000D4FC3` és `0x000D4FCA..0x000D5055`).
   - Továbbá az M32192 CAN0 32 mailboxából **PONTOSAN 3 szabad mailbox van: `MB 5` (BasicCAN TX), `MB 6` (`UNUSED`, `C0IMK=0`), `MB 7` (`UNUSED`, `C0IMK=0`)**, míg **`MB 30` és `MB 31` FOGLALT UDS RX (`0x7DF`/`0x706`) BasicCAN RX slotok** (`0x00026A9C`, `0x00025D04/30`)!
4. **Az `MT9V024` `R0x35` (`0x0012` = `1,125×`) Night Vision Boost State 2-ben oszcillációt (State 1 ↔ State 2 villogást) okoz, HA nem emeljük arányosan a `0x0007F030` (`cmpui r9, #31`) kilépési küszöböt `[B]`:**
   - Sem az IC állapotgép (`0x0007ED40`), sem az `ambient_lux` LUT (`0x0007FCCC`) nem olvassa/kompenzálja `R0x35`-öt (`0x008195A6`). `R0x35` `1,125× → 2,0×` (`+78%`) növelésével az átlagfényerő `r9` is ~`+78%`-kal nő, ami a `31`-es kilépési küszöböt efektíve `17,4`-re (a `25`-ös belépési küszöb @ `0x0007EFE0` alá!) csökkenti. A `0x0007F032` küszöböt arányosan kell emelni (`1,5× → #41`, `2,0× → #55`).

---

## 1. Multi-Object Tracker Lista (`0x008050A0`) & Kamera Intrinsics (`0x0080E268`) M32R RAM RE `[B]`

### 1.1 A `0x008050A0` tracker lista és `0x00811260` pool bizonyítása

A `0x00078994..0x000789EC` (pool init), a `0x0007ADC0..0x0007ADD4` (`node_to_index`) és a `0x0006DB2C..0x0006DBB0` (AHB célpont-választó) 100%-osan **IGAZOLJA** a tracker lista szerkezetét:

```asm
; Pool inicializáció (0x0007899C..0x000789EC) [B]:
0x0007899C: ld24 r8, #0x811260         ; Pool báziscím = 0x00811260
; for r3 = 0 .. 198 (0x789CC: cmpi r3, #199; bc):
;   node[r3] = 0x811260 + r3 * 0xA0    ; Struktúra méret = 0xA0 = 160 bájt!
;   node[r3]->next (+0x00) = &node[r3+1]
;   node[r3]->age  (+0x4A) = 0
0x000789D4: st r0(=0), @(0x7C60, r8)   ; node[199]->next = NULL (199 * 0xA0 = 0x7C60)
0x000789D8: *(u32*)0x0080509C = 0x811260  ; free_list_head
0x000789E0: *(u32*)0x008050A0 = 0         ; active_list_head = NULL
0x000789E8: *(u32*)0x00805098 = 0         ; active_count = 0

; node_to_index helper (0x0007ADC0..0x0007ADD4) [B]:
idx = ((uint32_t)node_ptr - 0x00811260) / 0xA0;  // & 0xFF
```

| Tulajdonság | Bizonyított érték `[B]` | Disassembly hivatkozás |
|---|---|---|
| **Aktív lista head pointer** | **`*(u32*)0x008050A0`** (NULL ha üres) | `0x0006DB2C`, `0x000789E0`, `0x00052EF8` |
| **Szabad lista head pointer** | **`*(u32*)0x0080509C`** | `0x000789D8`, `0x0007543C` |
| **Aktív elemszám** | **`*(u32*)0x00805098`** | `0x000789E8`, `0x000768E4` |
| **Adatszerkezet típusa** | **Egyszeresen láncolt lista** (`node+0x00 = next`) | `0x0006DB98: ld r4, @r4` |
| **Fix RAM pool bázis** | **`0x00811260 .. 0x00818F5F`** (`32 000 B = 0x7D00 B`) | `0x0007899C`, `0x0007ADC0` |
| **Max elemszám** | **`200` node** (`0..199`, `199 × 0xA0 = 0x7C60`) | `0x000789CC: cmpi r3, #199` |
| **Node struktúra méret** | **`0xA0` = `160` bájt** | `0x000789AC`, `0x0007ADC8: ldi16 r1, #0xA0` |
| **Kiegészítő 24 B/node tömb** | **`*(u32*)0x00810A9C`** (`idx * 24`) | `0x00072A88`, `0x000761E4`, `0x000773D8` |

### 1.2 Tracker Node (`0xA0` = 160 B) pontos mezőtérképe `[B]`

| Offset | Típus (BE) | Mező / Jelentés | Skála / Tartomány | Disassembly bizonyíték |
|---|---|---|---|---|
| **`+0x00`** | `u32` | **`next`** | Következő aktív node pointer (`0` = lista vége) | `0x0006DB98`, `0x000789C8` |
| **`+0x04`** | `u32` | **`spot_ptr`** | Aktuális képkocka DRI spot rekordja (`0` ha nincs párosított spot); **`spot+0x0A == 2`** = aktív match! | `0x00052F10`, `0x00076324`, `0x0007AAF4..0x0007AB0C` |
| **`+0x08`** | `u32` | **`partner_ptr`** | **Párosított testvérlámpa node pointer** (kétirányú link: `A->+0x08 = B`, `B->+0x08 = A`; `0` ha párosítatlan) | `0x000531F4`, `0x0006EFC4`, `0x00070268..0x00070270` |
| `+0x10..+0x17` | `u8[8]` | Státusz / osztályozási flag bitek | `+0x10` bit 7 (`0x773CC`), `+0x12` bit 0/2/4 (`0x7ABE0`/`0x54C1C`), `+0x17` bit 0/7 (`0x53200`/`0x5325C`) | `0x0006D960..0x0006D99C` |
| **`+0x15`** | `u8` | **`ahb_class`** (alsó 2 bit: `byte & 0x03`) | **`0`** = nem osztályozott, **`1`** = Class 1 (előttünk haladó hátsó lámpa), **`2`** = Class 2 (szembejövő fényszóró), **`3`** = Class 3 (fallback / egyéb) | `0x0006DB34..0x0006DB84` (`and3 r2, r0, #0x3`), `0x0006D990..0x0006D99C` |
| `+0x28/+0x2C` | `f32 / f32` | Szűrt X/Y sebesség / szórás (IIR) | `0x0007ABE8..0x0007AC38`, `0x0006D9E0..0x0006D9F4` | `0x0007ABE8` |
| `+0x30/+0x34` | `f32 / f32` | Kalman / predikált pixel-sebesség `(vx, vy)` | `0x0007AB98..0x0007AC88` | `0x0007AB98` |
| **`+0x44`** | **`s16` (bitfield)** | **`dist_packed`** | **`bits[15:6]` (`((s16)val) >> 6`)**: becsült távolság **méterben (`-512..+511 m`, `1,0 m/LSB`; `< 0` vagy `0xFFC0` sentinel = ismeretlen!)**; `bits[5:0]`: 6 bites alsó almező | `0x0006EFD8..0x0006EFF0`, `0x0007029C..0x000702A4`, `0x0006E394..0x0006E3A8`, `0x00054178` |
| **`+0x4A`** | `u16` | **`track_age`** (vagy kezdeti match-állapot) | Init `0` (`0x789C4`, `0x755E0`), első matchnél `1` (`0x7635C`) | `0x000755E0`, `0x0007635C`, `0x0007AA24` |
| **`+0x4C`** | `u16` | **`matched_frames`** (folyamatos találatszám) | Minden sikeres matchnél `++` (`max 65535`) — **valódi követési élettartam!** | `0x00075A34..0x00075A44`, `0x00076364`, `0x00052F28` |
| **`+0x52`** | **`s16`** | **`x_px` (ROI-relatív vízszintes közép)** | **`0..735` px** (`+ roi_x` → teljes szenzor `0..751`, kisebb = BALRA!) | `0x0006D51C`, `0x0007AC64`, `0x0005413C`, `0x0006E384` |
| **`+0x54`** | **`s16`** | **`y_px` (ROI-relatív függőleges közép)** | **`0..478` px** (`+ roi_y` → teljes szenzor `0..479`, nagyobb = LEFELÉ / közelebb!) | `0x0006DB48`, `0x0006D528`, `0x0007AC84`, `0x0006E398` |
| `+0x56/+0x58` | `s16 / s16` | `x_pred / y_pred` (következő képkocka előrejelzett pozíció) | ROI-relatív px (`0x7AC8C..0x7AC9C` fallback copy ha nincs spot!) | `0x00076238`, `0x0007AB28`, `0x0007AC90` |
| `+0x5A/+0x5C` | `s16 / s16` | `dx_px / dy_px` (előző frame-hez képesti pixel-elmozdulás) | `spot->x - x_prev`, `spot->y - y_prev` (NEM szög!) | `0x0007AB10..0x0007AB20` |
| **`+0x6C`** | `u16` | **`pair_conf_cnt`** (osztályozási/konfidencia számláló) | `0..1000` (`0x3E8`), párosított/megerősített találatnál `+1` (sajátnak és partnernek is) | `0x000531D0..0x00053250`, `0x00075490` |
| **`+0x7A`** | **`u8`** | **`missed_frames`** (kihagyott képkockák száma) | **`0`** = aktuális képkockán detektált aktív fényforrás; `> 0` = coasting / elvesztett | `0x00052F08`, `0x000755D8`, `0x00075A30`, `0x00076370` |

**Spot struktúra (`spot = *(u32*)(node + 0x04)`) ellenőrzött mezői (`0x00074D40..0x00074E94`) `[B]`:**
- `spot+0x00` (`u16`): `spot_x` (ROI-relatív, `0x74E60`)
- `spot+0x02` (`u16`): `spot_y` (ROI-relatív, `0x74E64`)
- `spot+0x06` (`u8`): spot intenzitás/méret pontszám (`0x74E58`, `0x52F1C`)
- **`spot+0x07`, `+0x08`, `+0x09` (`u8` × 3):** **3 szín-/intenzitás-csatorna (`0..255`, átlagolva `(r8 + sp[0x2F] + r9) / 3` @ `0x00074CE0..0x00074CFC`) — NEM pixel-szélesség!**
- `spot+0x0A` (`u8`): match státusz (`0` = szabad, `2` = tracker node-hoz rendelve, `0x7632C`, `0x7AB08`)
- `spot+0x0B` (`u8`): flag (`0x74E94`, `0x7719C`)

**Statikus 3-osztályú AHB nyertes struktúrák (`0x0006DB0C..0x0006DFF0` & `0x0006D4FC`, 36 B = `0x24` / osztály) `[B]`:**
- Class 2 (szembejövő): **`0x0080CC34`** (`+0x00 = node_ptr`, `+0x04 = x_px`, `+0x08 = y_px`, `+0x0C = raw_dist_X`, `+0x10 = raw_lat_Y`, `+0x14 = filt_dist`, `+0x18 = dist_out` @ `0x0080CC4C`)
- Class 1 (előttünk haladó): **`0x0080CC58`** (`+0x08 = y_px` @ `0x0080CC60`, `+0x18 = dist_out` @ `0x0080CC70`)
- Class 3 (egyéb/fallback): **`0x0080CC7C`** (`+0x08 = y_px` @ `0x0080CC84`, `+0x18 = dist_out` @ `0x0080CC94`)

---

### 1.3 Teljes kamera intrinsics & extrinsics struktúra (`0x0080E268`) `[B]`

A `0x0006B994..0x0006BB44` függvény a `0x0080B968` konfigurációs blokkból (melynek ROM defaultját a `0x000AFD98` másolja `0x000EB27C + 0x5E4 = 0x000EB860`-ról, 84 B!) tölti fel a **`0x0080E268`** kamera-modellt három setterrel (`0x000206E0`, `0x000206A4`, `0x0001F804`):

| `0x0080E268` offset | Abszolút M32R RAM cím | Típus | Mező | ROM default (`0x000EB860`) | Setter / Olvasó disassembly |
|---|---|---|---|---|---|
| `+0x00 .. +0x20` | `0x0080E268 .. 0x0080E288` | `9 × f32` | **`R_cam_to_veh`** (3×3 row-major forgásmátrix: sor 0 = `qx`, sor 1 = `qy`, sor 2 = `qz`) | `0x1F804` számítja ZYX Euler-ből | `0x0001F89C..0x0001FA50`, `0x00020F74..0x00021030`, `0x00020B88` |
| `+0x110 .. +0x11C` | `0x0080E378 .. 0x0080E384` | `4 × f32` | Belső projekciós segédmátrix elemek | `0x2057C..0x20648` | `0x0002057C` |
| **`+0x120`** | **`0x0080E388`** | `f32` | **`cam_x` (`t_x`, jármű X pozíció)** | **`-1.2f` m** (`0xBF99999A` @ `0xEB884`) | `0x000206AC`, `0x000208C4`, `0x00020FC4` |
| **`+0x124`** | **`0x0080E38C`** | `f32` | **`cam_y` (`t_y`, jármű Y oldaleltolás)** | **`-0.1f` m** (`0xBDCCCCCD` @ `0xEB888`) | `0x000206B0`, `0x000208DC`, `0x00021020` |
| **`+0x128`** | **`0x0080E390`** | `f32` | **`cam_z` (`camera_height`, szerelési magasság)** | **`+1.3f` m** (`0x3FA66666` @ `0xEB88C`) | `0x000206B4`, `0x00020FAC` |
| **`+0x12C`** | **`0x0080E394`** | `f32` | **`fx` (vízszintes fókusztávolság, px)** | **`1167.0f` px** (`0x4491E000` @ `0xEB868`) | `0x000206E8`, `0x00020770`, `0x0002080C`, `0x00020F38` |
| **`+0x130`** | **`0x0080E398`** | `f32` | **`fy` (függőleges fókusztávolság, px)** | **`1167.0f` px** (`0x4491E000` @ `0xEB86C`) | `0x000206EC`, `0x00020798`, `0x00020878`, `0x00020F5C` |
| **`+0x134`** | **`0x0080E39C`** | `f32` | **`u_cx` (vízszintes főpont, px)** | **`376.0f` px** (`0x43BC0000` @ `0xEB870`) | `0x000206F0`, `0x0002077C`, `0x00020818`, `0x00020F34` |
| **`+0x138`** | **`0x0080E3A0`** | `f32` | **`v_cy` (függőleges főpont, px)** | **`240.0f` px** (`0x43700000` @ `0xEB874`) | `0x000206F8`, `0x000207A4`, `0x00020884`, `0x00020F58` |
| **`+0x13C`** | **`0x0080E3A4`** | `f32` | **`rot_x = -π/2 + pitch`** (rad) | **`-1.58825 rad`** (`-91.0°` → **`pitch = -1.0°` lefelé**, `0xBFCB4BC7` @ `0xEB890`) | `0x0001F844`, `0x0006BA6C` |
| **`+0x140`** | **`0x0080E3A8`** | `f32` | **`rot_y = roll`** (rad) | **`0.0f rad`** (`0.0°`, `0x00000000` @ `0xEB894`) | `0x0001F864`, `0x0006BA8C` |
| **`+0x144`** | **`0x0080E3AC`** | `f32` | **`rot_z = -π/2 + yaw`** (rad) | **`-1.5707963 rad`** (`-90.0°` → **`yaw = 0.0°`**, `0xBFC90FF9` @ `0xEB898`) | `0x0001F884`, `0x0006BAA8` |
| `+0x194` | `0x0080E3FC` | `u8` | `init_mask` (bit 0 = rot, bit 1 = pos, bit 2 = intr; bit 5..7 kész → `0x21140`) | dinamikus | `0x00020654`, `0x000206BC`, `0x00020700` |

**Előre kiszámított horizont / vanishing-point statikus RAM-ban (`0x0006BB14..0x0006BB44`) `[B]`:**
- **`[0x0080CDC4]` (`f32`) = `u_horizon`** (`0x000207D0(0x80E268, 5000.0f, 0.0f, 0.0f)` → ROM defaulttal **`375.98 px`**; tartalmazza a kalibrált yaw/roll-t!)
- **`[0x0080CDC8]` (`f32`) = `v_horizon`** (`0x0002083C(0x80E268, 5000.0f, 0.0f, 0.0f)` → ROM defaulttal **`219.93 px`**; tartalmazza a kalibrált pitch/roll-t!)

**DRI ROI eltolás (`*(u32*)0x0080C930`) `[B]`:**
- **`roi_x = *(u16*)(*(u32*)0x0080C930 + 0x54)`**: `0x0006BB60..0x0006BBF4` számolja `clamp(u_horizon - 367.5f, 0, 11)` parity-igazítással (ROM default **`9 px`**, `0x0006C6FC` fallback is `9`).
- **`roi_y = *(u16*)(*(u32*)0x0080C930 + 0x5A)`**: `[0x80BC9C + 2]` (`0` @ `0xEB8B6`) parity-igazítva (ROM default **`1 px`**, `0x0006C704` fallback is `1`).
- **Teljes szenzor-pixelkoordináta (`0..751 × 0..479`, `0x00054124`, `0x00054C14`, `0x0006E37C`):**
  $$u_{\text{full}} = \text{node.x\_px} + \text{roi\_x}, \qquad v_{\text{full}} = \text{node.y\_px} + \text{roi\_y}$$

---

### 1.4 M32192 FPU azimut & eleváció képletek és összevetés az Option 2c (`0x299..0x29B`) formátummal `[B]`

A `0x00020F14` és `0x0001F804` alapján a kamera koordinátarendszeréből az ISO 8855 jármű-sugárvektor (`+qx` előre, **`+qy` BALRA**, **`+qz` FELFELÉ** — **előjelváltás nélkül 1:1 azonos az Mk4 HCM-mel!**):
$$\mathbf{q} = R_{\text{cam}\to\text{veh}} \begin{bmatrix} (u_{\text{full}} - u_{cx})/f_x \\ (v_{\text{full}} - v_{cy})/f_y \\ 1 \end{bmatrix}$$

**1. Ha az M32192 FPU-n közvetlenül szöget akarunk számolni (trigonometria / `atan2` hívás nélkül, hardveres `fsub`/`fdiv`/`fmul`/`fadd`/`ftoi` utasításokkal):**
A horizont pont (`[0x80CDC4]` = `u_horizon`, `[0x80CDC8]` = `v_horizon`) már tartalmazza a kamera pitch/yaw kalibrációját. A teljes Mk4 HCM vízszintes látómezőn (`±20°`) a kis-szög közelítés (`atan(x) ≈ x`) `±20°`-nál `0,84°` hibát ad, míg a **3. fokú Padé / racionális `atan` közelítés** (`atan(x) ≈ x / (1 + 0.28·x²)`, 1 `fmul` + 1 `fmul` + 1 `fadd` + 1 `fdiv`!) **hiba `< 0,03°` a teljes `±20°` tartományon!**

```c
// M32192 FPU (fsub, fdiv, fmul, fadd, ftoi — 0 libm hívás!):
float dx = (u_horizon - (float)u_full) / fx;        // + = BALRA (ISO 8855!)
float dy = (v_horizon - (float)v_full) / fy;        // + = FELFELÉ (ISO 8855!)

// Pontos azimut (fok, hiba < 0.03° ±20°-ig; 0.1°/LSB-hez szorzó: 572.9578f = 0x440F3D4B):
float az_rad  = dx / (1.0f + 0.28f * dx * dx);      // 0.28f = 0x3E8F5C29
int   az_ddeg = (int)(az_rad * 572.9578f);          // 0.1°/LSB (+ balra, - jobbra)

// Pontos eleváció (fok, ±5° tartományon hiba < 0.013°; 0.01°/LSB-hez: 5729.578f = 0x45B30CA0):
float el_deg  = dy * 57.29578f;                     // 57.29578f = 0x42652EE1
```

**2. Összevetés a `MK4_HCM_GLARE_FREE_SPEC_OPTION2C.md` §4.1 `0x299 / 0x29A / 0x29B` formátumával:**
- Az Option 2c spec **nyers, teljes-szenzor pixeleket** (`u_left_px`, `u_right_px` 10-bit `0..751`, `v_px` 9-bit `0..479`) + `class` (2b) + `paired` (1b) + `dist_m` (10b) + `age` (6b) + `luma_hi` (8b) + `flags/seq` küld a CAN-on, és a **pontos `R_cam_to_veh` + `atan2f()`** 3D konverziót az **ESP32-S3 FPU-ja** végzi!
- **A jelen RE alapján szükséges 3 finomítás az Option 2c §4.1 IPMA-oldali csomagolásán:**
  1. **`u_left_px` / `u_right_px` szélesség:** `spot+0x07` **TILOS** (fényerő-csatorna `0..255`!). Párosított objektumnál (`partner = *(u32*)(node+0x08) != NULL`, duplikátum elkerülésére csak akkor vesszük fel, ha `node < partner` vagy `visited` bit alapján):
     - `u_left_px  = clamp(min(x1, x2) + roi_x - 4, 0, 751)`
     - `u_right_px = clamp(max(x1, x2) + roi_x + 4, 0, 751)`
     - `v_px       = clamp(max(y1, y2) + roi_y, 0, 479)`
     Párosítatlan objektumnál: `u_left_px = clamp(x + roi_x - 4, 0, 751)`, `u_right_px = clamp(x + roi_x + 4, 0, 751)`.
  2. **`dist_m` (10 bit):** `d = ((int16_t)node+0x44) >> 6`. Ha `d <= 0` vagy `d > 511` → `1023` (ismeretlen); különben `d` (`1..511 m`, `1,0 m/LSB`).
  3. **`age` (6 bit):** **`min(*(u16*)(node+0x4C), 63)`** (`matched_frames`, a valódi track-kor! A `node+0x6C` a `pair_conf_cnt` konfidencia-számláló, ami párosítatlan célpontnál alacsonyabb/eltérő lehet).

---

## 2. IPMA CAN TX alacsony szintű réteg, M32192 mailboxok & Flash code cave-ek `[B]`

### 2.1 Vector COM → CanIf → Can → M32192 CAN0 hardver TX lánc

| Réteg | Függvény / Cím | Szerep és bájtpontos részletek (`[B]`) |
|---|---|---|
| **COM TX** | `Com_TxTransmit` (`0x00028DF4`), `Com_TriggerTransmit` (`0x0002A08C`) | `0x000D5058` COM config (`[0x807E74]`). `0x298` = TX PDU 0 (`0x00807C44..0x00807C4B`), callout `0x00024650 → 0x000250D0` (`0x0002548C` Tier 0 hook!). |
| **CanIf** | `0x000D4AA4` config (`[0x804108]`), `CanIf_TxConfirmation` (`0x00027214`) | `0x000D4AB8 → 0x000D4D26` (`5 × 6 B` TX PDU tábla: `[0]=0x70E/HTH4`, `[1]=0x63E/HTH3`, `[2]=0x298/HTH2`, `[3]=0x1B5/HTH1`, `[4]=0x0A5/HTH0`), `0x000D4AD8 = 0x0018_0005` (`24 RX, 5 TX`). Callback tábla: `0x000D4A64` (`cb[0] = NULL`). |
| **Can Driver** | `Can_Write(r4=hth, r5=&pdu)` (`0x000261E0`), `Can_InitController` (`0x0002680C`), `Can_Isr` (`0x00025CD4`) | Config ptr `[0x00804104]`. HOH tábla `0x000D4948` (`8 B/rekord`). TX state array: `0x00807A18[mb]` (`0xFF` = szabad, `1` = TX folyamatban, `0xFD` = cancel), `swPduHandle` tábla: `0x00807A08[mb*2]`. |
| **IRQ Lock** | `0x00039C40` (lock) / `0x00039C74` (unlock) | OSEK `DisableAllInterrupts` / `EnableAllInterrupts` (lásd `0x000264A4`, `0x0002A0DC`). |
| **M32192 CAN0 HW** | **`0x00801000`** (`0x000D493C`) | **32 hardveres mailbox (`mb = 0..31`)**; bitmaszk tábla: `0x000D6114[mb] = 0x80000000 >> mb`. |

**M32192 CAN0 (`BASE = 0x00801000`) igazolt periféria-regiszterei (`0x00025CD4..0x00026DF0`) `[B]`:**
- `0x00801000` (`+0x00`, `u16`): `C0CTLR` (Control Register)
- `0x00801002` (`+0x02`, `u16`): `C0STR` (Status Register)
- `0x0080100C` (`+0x0C`, `u32`): `C0IST` (32-bit Mailbox Interrupt Status — write-0-to-clear: `st ~mask[mb], @(0xC, base)`)
- `0x00801010` (`+0x10`, `u32`): `C0IMK` (32-bit Mailbox Interrupt Enable Mask — bit `31-mb` = `1` engedélyezi az ISR-t)
- `0x0080101C` (`+0x1C`, `u32`): `C0IDE` (Standard=0 / Extended=1 ID regiszter — `Can_Write` `0x000262A8` törli `mb` bitjét)
- **`0x00801050 + mb`** (`+0x50 + mb`, `u8`, `mb = 0..31`): **`C0MCTL[mb]`** (Message Control Register):
  - `0x80` (M32R `bset #0`): **`TRMREQ`** (Transmit Request — elindítja az adást)
  - `0x40` (`0x00026D90`): **`RECREQ`** (Receive Request)
  - `0x01` (M32R `btst #7`): **`SENTDATA` / `NEWDATA`** (Adás/vétel kész jelző)
  - `0x00`: Mailbox letiltva / reset
- **`0x00801100 + mb*16`** (`+0x100 + mb*16`, `16 B / slot`): **`C0SLOT[mb]`**:
  - `+0x00..+0x01` (`u16` BE): Standard 11-bit ID kódolva (`0x00026240..0x00026250`):
    $$\text{SID\_REG} = \bigl((\text{id} \mathbin{\&} \text{0x7C0}) \ll 2\bigr) \mathbin{|} (\text{id} \mathbin{\&} \text{0x3F})$$
    *(Konkrétan: **`0x299` → `0x0A19`**, **`0x29A` → `0x0A1A`**, **`0x29B` → `0x0A1B`**!)*
  - `+0x05` (`u8`): **DLC** (`0x08`)
  - `+0x06..+0x0D` (`8 × u8`): **Data byte 0..7**

### 2.2 Mind a 32 M32192 CAN0 mailbox teljes kiosztása (`0x000D4948` + `0x0002680C`) `[B]`

| Hardveres MB | `Hoh[]` (`0x0D4948`) | Controller cfg (`0x0D4A3C`) | `C0IMK` bit | Gyári szerep | Állapot |
|---|---|---|---|---|---|
| **MB 0** | `Hoh[0]` (`0xD4948`) | `FullTX` (`0..4`) | `1` (b31) | TX `0x0A5` (8 B) | FOGLALT |
| **MB 1** | `Hoh[1]` (`0xD4950`) | `FullTX` | `1` (b30) | TX `0x1B5` (8 B) | FOGLALT |
| **MB 2** | `Hoh[2]` (`0xD4958`) | `FullTX` | `1` (b29) | TX `0x298` (8 B) | FOGLALT |
| **MB 3** | `Hoh[3]` (`0xD4960`) | `FullTX` | `1` (b28) | TX `0x63E` (8 B) | FOGLALT |
| **MB 4** | `Hoh[4]` (`0xD4968`) | `FullTX` | `1` (b27) | TX `0x70E` (8 B, UDS TX) | FOGLALT |
| **`MB 5`** | `Hoh[5]` (`0xD4970`) | **`BasicTX` (`type=2, cnt=1`)** | `1` (b26) | **Gyárilag 0 TX PDU használja!** | **100% SZABAD (Vector `Can_Write(5)`)** |
| **`MB 6`** | `Hoh[6]` (`0xD4978`) | **`UNUSED` (`0x26CB0..0x26D54`)** | **`0` (TILTOTT)** | `C0MCTL[6]=0x00`, `C0IMK[6]=0`, ISR nem ér hozzá! | **100% SZABAD (közvetlen HW TX)** |
| **`MB 7`** | `Hoh[6]` (`0xD4978`) | **`UNUSED` (`0x26CB0..0x26D54`)** | **`0` (TILTOTT)** | `C0MCTL[7]=0x00`, `C0IMK[7]=0`, ISR nem ér hozzá! | **100% SZABAD (közvetlen HW TX)** |
| **MB 8..29** | `Hoh[7..28]` (`0xD4980..0xD4A28`) | `FullRX` (22 db) | `1` (b23..2) | RX `0x63F, 0x360, 0x340, 0x310, 0x270, 0x260, 0x218, 0x208, 0x1E0, 0x1C0, 0x1A8, 0x190, 0x180, 0x17E, 0x160, 0x140, 0x138, 0x0D0, 0x0C8, 0x080, 0x030, 0x010` | FOGLALT |
| **MB 30..31** | `Hoh[29]` (`0xD4A30`) | `BasicRX` (`0x26A9C`, `0x25D04/30`) | `1` (b1..0) | RX `0x7DF` / `0x706` (UDS RX, lokális maszkkal) | **FOGLALT — TILOS hozzányúlni!** |

### 2.3 Biztonságos M32R architektúraterv `0x299`, `0x29A`, `0x29B` kiküldésére (40 ms ciklus)

**Miért kritikus a 3 mailbox együttes használata?**  
Egyetlen 8 bájtos keret 500 kbps HS-CAN buszon ~`250 µs` adási időt igényel. Ha kizárólag a `Can_Write(hth=5, &pdu)` rutint hívnánk meg 3× egymás után a `0x2548C` hookból, a 2. és 3. hívás **`CAN_BUSY` (`r0 = 3` @ `0x00026318`)** hibával elbukna, mert `0x00807A18[5]` még `1` (TX folyamatban)!

**Ajánlott (0 `CAN_BUSY`, 0 µs blokkolás, 100% atomi) hibrid 3-mailboxos terv:**
- **Ütemezés:** a már meglévő `0x0002548C` (25 Hz / 40 ms `0x298` TX builder vége) hook meghívja az új multi-object stubot (közvetlenül a Tier 0 `0x298 b0..b2` írása után, vagy külön ugrással a `0x0008D8CC` code cave-be).
- **1. keret (`0x299` — Slot 0) → `MB 5` (`Can_Write(hth=5, &pdu)`):**
  - A `CanIf` TX tábla (`0x000D4D26`, 5 × 6 B) átmásolva a **`0x000D4F38..0x000D4F5B`** tiszta `0xFF` zónába (36 B = 5 gyári + 1 dummy 6. rekord `id=0x299, hth=5, dlc=8, user_cb_idx=0` → `0x000D4A64[0] = NULL`!), `0x000D4AB8 = 0x000D4F38`, `0x000D4ABC = 0x000D4F5C` (0xFF terminator). *(0xD4FC4..0xD4FC9 érintetlen marad!)*
  - `Can_Write(5, &pdu_299)` IRQ-lock alatt (`0x39C40`/`0x39C74`) indítja `MB 5`-öt; a `Can_Isr` lefutásakor `cb[0] == NULL`, így mellékhatásmentesen felszabadítja `0x807A18[5] = 0xFF`-re.
- **2. keret (`0x29A` — Slot 1) → `MB 6` (`C0SLOT[6] = 0x00801160`, `C0MCTL[6] = 0x00801056`)** és **3. keret (`0x29B` — Slot 2) → `MB 7` (`C0SLOT[7] = 0x00801170`, `C0MCTL[7] = 0x00801057`):**
  - `MB 6` és `MB 7` gyárilag **`UNUSED` és `C0IMK` bitjeik `0`-k** (`0x00026CB0..0x00026D54`), a CAN0 ISR **soha** nem vizsgálja őket (`0x00025E38` TX loop `< 6`, `0x00025D60` RX loop `8..29`)!
  - Küldési szekvencia **`0x00039C40` (IRQ lock) .. `0x00039C74` (IRQ unlock)** alatt (mindkét slotra):
    1. Ellenőrzés: ha `(C0MCTL[mb] & 0x80) != 0` ÉS `(C0MCTL[mb] & 0x01) == 0` (előző TX még aktív — pl. bus-off), akkor **skip** (soha nem blokkol!).
    2. `C0MCTL[mb] = 0x00` (törli a `SENTDATA` és `TRMREQ` biteket).
    3. `C0IDE &= ~(0x80000000 >> mb)` (11-bit standard ID biztosítása; `C0IDE` @ `0x0080101C` már `0` reset óta).
    4. Írás `C0SLOT[mb]`: `+0x00 = 0x0A1A` (`0x29A`) / `0x0A1B` (`0x29B`), `+0x05 = 0x08` (DLC), `+0x06..+0x0D = payload[0..7]`.
    5. `C0MCTL[mb] = 0x80` (`TRMREQ` — hardveres adás indítása).
  - **Alternatíva (100% egységes HW-TX):** Ha `MB 5` helyett `MB 6` és `MB 7` mellett `MB 5`-nél is `Can_Write(5)`-öt használjuk (fenti hibrid), **egyetlen `C0IMK` bitet sem kell módosítani**, és 100%-ban összefér a gyári Vector `Can_InitController` bus-off recovery-vel (`0x0002680C`, ami `MB 6/7`-et minden bus-off után újra `0x00`-ra és `C0IMK=0`-ra állítja!).
- **Eredmény:** Mindhárom keret (`0x299`, `0x29A`, `0x29B`) **egyazon 40 ms-os képkocka-pillanatból, 0 `CAN_BUSY` hibával, ~750 µs alatt** egymás után kimegy a HS-CAN buszra (0 időbeli szétcsúszás a 3 objektum között!).

---

### 2.4 Összes szabad Flash code cave felmérése (0 átfedés Tier 0-val és Frame Grabberrel!) `[B]`

**Már foglalt patch-zónák (TILOS átfedni):**
- Tier 0 `0x298` hook: `0x0002548C` (4 B) + **`0x0001013C..0x000101FF`** (196 B `0xFF`)
- Raw Frame Grabber: **`0x00032E40..0x00032EAB`** (108 B) + **`0x0008BFF8..0x0008C17F`** (392 B halott OSEK) + `0x000D9FFB`/`0x0DA003`/`0x0DA1EC`/`0x0DA1FC` (4 B) + `0x0082F800..0x0082F80F` (16 B RAM)

**Szabad, 100%-osan ellenőrzött Flash területek (`F1FT-14F397-AG.block00.0x00010000.bin`):**

| Kategória | Flash tartomány | Méret | Ellenőrzés (`bin_ptr_hits`, `lst` xrefs) | Ajánlott felhasználás |
|---|---|---:|---|---|
| **`0xFF` cave** | **`0x000D4F38 .. 0x000D4FC3`** | **140 B** | Tiszta `0xFF`; **STOP `0xD4FC3`-nál** (`0xD4FC6` élő COM!) | `CanIf` bővített TX tábla (36 B) + konstansok |
| **`0xFF` cave** | **`0x000D4FCA .. 0x000D5055`** | **140 B** | Tiszta `0xFF` (`0xD5058` COM config előtt) | Konstansok / mini-trampolin |
| **`0xFF` cave** | **`0x000D5ACA .. 0x000D5B59`** | **144 B** | Tiszta `0xFF` | Konstansok / Night Vision helper |
| **`0xFF` cave** | `0x000E3801 .. 0x000E3846` | 70 B | Tiszta `0xFF` (igazítva: `0xE3804..0xE3843`, 64 B) | Adat / LUT |
| **Halott OSEK** | **`0x0008D8CC .. 0x0008DD07`** | **1 084 B** | `OSServiceId_ChainTask` (`#7`, 688 B) + `OSServiceId_Schedule` (`#9`, 396 B); **0 külső hívás, 0 ROM ptr** | **ELSŐDLEGES KÓD-BARLANG `0x299..0x29B` multi-object builderhez!** (~400–600 B kényelmesen elfér + marad hely LVDA-nak!) |
| **Halott OSEK** | **`0x0008C2C0 .. 0x0008C427`** | **360 B** | `OSServiceId_SetAbsAlarm` (`#51`); **0 külső hívás, 0 ROM ptr** | Night Vision Boost + LVDA segédlogika |
| **Halott OSEK** | **`0x0008B4A0 .. 0x0008B5B3`** | **276 B** | Halott OSEK API; **0 külső hívás, 0 ROM ptr** | Tartalék code cave |
| **Halott kód** | `0x000BE948 .. 0x000BF003` | 1 724 B | 0 külső hívás, 0 ROM ptr (további dinamikus ellenőrzés ajánlott használat előtt `[H]`) | Nagy tartalék |
| **Halott kód** | `0x000C3E08 .. 0x000C41F3` | 1 004 B | 0 külső hívás, 0 ROM ptr (`[H]`) | Nagy tartalék |

**Szabad M32R RAM (BSS vég `0x82F688` felett, boot RAM `0x82FEE0` alatt):**
- Frame Grabber: `0x0082F800..0x0082F80F` (16 B)
- Multi-object `0x299..0x29B` + LVDA + Night Vision állapot: **`0x0082F810..0x0082F87F`** (112 B teljesen szabad, 4 B igazított!).

---

## 3. Tier 1: Night Vision Boost (`MT9V024` `R0x35` & State 0/1/2 AEC/AGC) + LVDA Statikus RE `[B]`

### 3.1 `MT9V024` kamera szenzor vezérlés — 100%-ban az M32R hoston fut! `[B]`

A disassembly 100%-osan bizonyítja, hogy az **Aptina `MT9V024` CMOS szenzor teljes I2C konfigurációja és futásidejű AEC/AGC (Imager Control, `IC`) hurka az M32R hoston fut** (a DM6437 DSP csak passzívan veszi a 10-bites párhuzamos VPFE/CCDC pixel-streamet):

- **I2C hardveres író-olvasó:** `0x0004DFB8` (I2C bitbang/periféria `0x0080072B`/`0x0080074B` lábakon), 8-bites I2C slave cím: **`0x98`** (`0x000802B0: ldi16 r4, #0x98` → 7-bit `0x4C`, gyári MT9V024 cím!).
- **Regiszter-író API:** **`0x00080274(r4=reg_addr, r5=u16_val)`** — RMW írás a `0x000E1DC4 + 2*reg` read-only bitmaszk-táblán keresztül. Ellenőrizve: **`R0x35` maszkja `0x000E1E2E = 0x0000`** (teljes 16 bit írható `0x00080274`-gyel!), ugyanígy `R0x0A`, `R0x0B`, `R0x0F`, `R0xAB`, `R0xAF`, `R0xD5` is mind `0x0000` (teljesen írható)!
- **Shadow regisztertábla M32R RAM-ban:** **`0x0081953C + 2 * reg_addr`** (`u16` BE, `0x0081953C..0x0081973B`), kísérő flag tömb `0x0081973C + reg_addr`.

**`R0x35` (Analog Gain, shadow `0x008195A6`) összes hivatkozása az egész firmware-ben (csak 2 hely!) `[B]`:**
1. **`0x00081200..0x00081214`** (boot-kori shadow init — **EGYETLEN írási pont!**):
   ```asm
   0x00081200: ld24 r1, #0x8195A6      ; shadow[R0x35]
   0x00081204: bclr #0x0, @(0x0, r1)   ; bit 15 = 0
   0x00081208: ldub r5, @(0x1, r1)
   0x0008120C: and3 r5, r5, #0x80
   0x00081210: or3  r8, r5, #0x12      ; 0x0012 = 18/16 = 1.125x analóg erősítés! (Flash: 0x00081212 = 0x0012)
   0x00081214: stb  r8, @(0x1, r1)
   ```
2. **`0x0008185C..0x00081864`** (boot-kori I2C feltöltés): `0x00080274(reg=0x35, val=*(u16*)0x8195A6)`.

*(Boot-kor még beállítja: `R0x08 = 1` @ `0x8116C`, `R0x09 = 2` @ `0x81174`, `R0x0A = 0x0162` @ `0x8117C`, `R0x0B = 0x00A7` @ `0x8118C`, `R0x80..R0x98` 5×5 AGC/AEC csempe-súlyok `0x04/0x24/0x84` @ `0x81280..0x81350`, `R0xAB` @ `0x81874`. A szenzor belső AEC/AGC-je kikapcsolva marad, az expozíciót teljesen az M32R vezérli!)*

### 3.2 Futásidejű State 0 / State 1 / State 2 AEC/AGC állapotgép (`0x0007ED40..0x0007F054`) `[B]`

Állapotváltozó: **`[0x0081EB3C]` (`u32`)** (`0` = nappal, `1` = szürkület, `2` = teljes sötét / éjszaka). Bemenetek: `r10` = számított záridő sorokban (`shutter`), `r9` = mért kép-átlagfényerő (`avg_luma`).

| Állapot (`[0x81EB3C]`) | Viselkedés (`R0x0B` @ `0x819552`, `R0xD5` @ `0x8196E6`, `R0x35`) | Átmeneti feltételek (pontos Flash címekkel) |
|---|---|---|
| **State 0 (Nappal)** | Adaptív `R0x0B` (`< 394` sor) + `R0xD5` (`0x7EF14..0x7EF64`); `R0x35` marad **`0x0012` (`1,125×`)**. `[0x81EB88]`: `shutter >= 196` (`0x7EF84`) → `1`, `< 167` (`0x7EF98`) → `0`. | **`0 → 1`**: `shutter >= 394` (`0x0007EFA8: cmpui r10, #394`) |
| **State 1 (Szürkület)** | Adaptív `R0x0B` (`336..590` sor), `[0x81EB88] = 3`; `R0x35` marad **`0x0012` (`1,125×`)**. | **`1 → 0`**: `shutter < 336` (`0x0007EFC8: cmpui r10, #336`) <br> **`1 → 2`**: `shutter >= 590` (`0x0007EFD8: cmpui r10, #590`) **ÉS** `avg_luma < 25` (`0x0007EFE0: cmpui r9, #25`) |
| **State 2 (Éjszaka)** | **`R0x0B` fixen `0x024E` (`590` sor)** (`0x0007EFFC..0x0007F024`); **`R0x35` TOVÁBBRA IS `0x0012` (`1,125×`) — SOHA nem emeli!** | **`2 → 1`**: `shutter < 577` (`0x0007F028: cmpui r10, #577`) **VAGY** `avg_luma >= 31` (`0x0007F030: cmpui r9, #31`) |

**Biztonságos „Night Vision Boost” implementációs recept (`0x0008C2C0` cave, ~80 B) `[B]`:**
- **NEM** szabad a boot-kori `0x00081210` (`#0x12`) értéket globálisan emelni, mert az nappal is emelné a gaint és eltolná a `0x0007FCCC` nappali lux becslést!
- Helyette hook a **`0x0007EFE8`** (`State 1 → 2` belépés) és **`0x0007F038`** (`State 2 → 1` kilépés) pontokon:
  1. `State 1 → 2` belépéskor: `*(u16*)0x8195A6 = 0x0018` (`1,50×`, konzervatív) vagy **`0x001C` (`1,75×`)** / **`0x0020` (`2,00×`)**, majd `bl.l 0x00080274(r4=0x35, r5=new_gain)`.
  2. `State 2 → 1` kilépéskor: `*(u16*)0x8195A6 = 0x0012` (`1,125×`), majd `bl.l 0x00080274(r4=0x35, r5=0x0012)`.
  3. **Kötelező anti-oszcillációs hiszterézis-korrekció (`0x0007F030`):** `0x0007F030` (`80 59 00 1F`, `cmpui r9, #31`) alsó bájtjának arányos emelése:
     - `1,50×` (`0x0018`) gainhez: `#31 → #41` (`0x29`)
     - `1,75×` (`0x001C`) gainhez: `#31 → #48` (`0x30`)
     - `2,00×` (`0x0020`) gainhez: `#31 → #55` (`0x37`)
  4. **Megjegyzés `[0x80C8C0]` ambient lux hatásról (`0x0007FDA4..0x0007FE38`):** State 2-ben (`r5 == 590`) a `0x0007FCCC` a `r4 < 32` ágon (`0x0007FDA8: cmpui r4, #32`) interpolál a `0x000E1B70` LUT-ból; ha az emelt gain miatt `r4` nő (pl. `10 → 18`), az AHB `80C8C0` fényerő még mindig a sötét `<= 4000` mlux zónában maradhat tiszta országúton, de közvilágításnál hamarabb elérheti a `10000` mlux városi küszöböt — ezt `1,5×` (`0x0018`) kezdő értékkel célszerű először tesztelni (vagy a `0x0007FDA8` bemeneténél `r4 = r4 * 18 / new_gain` visszaskálázással 100%-osan kompenzálni!).

---

### 3.3 LVDA (*Leading Vehicle Departure Alert*) statikus RE `[B]`

| Szükséges LVDA jel | M32R RAM / DSP forrás | Típus & mértékegység | Disassembly bizonyíték |
|---|---|---|---|
| **Járműsebesség (`v`)** | **`[0x0080C8E0]`** (és OSEK publikált **`[0x0082C73C]`**) | **`f32` (`m/s`)** — álló helyzet: `v < 0.14f` (`< 0,5 km/h`) | `0x000AE5C8` (`0x82C73C`) → `0x000635E8..0x000636C4` (`0x80C8E0`); AHB `0x00075E10` (`11.11 m/s = 40 km/h`) |
| **Sebesség validitás** | **`[0x0080C8E4]`** (és **`[0x0082C758]`**) | **`u32`** (`1` = érvényes CAN `0x1E0` sebesség) | `0x000AE5E4`, `0x000635F8..0x00063600` |
| **Legközelebbi Class 1 (előttünk álló autó, éjjel/szürkület)** | **`0x0080CC58`** (36 B statikus struktúra) | `+0x00` (`u32`): `node_ptr != 0` <br> `+0x08` (`s32`, `0x0080CC60`): `y_px` (távolodáskor csökken!) <br> `+0x18` (`f32`, `0x0080CC70`): **`dist_out`** (`m`, ez megy `0x0082C8B0` → `0x298 b7` `2,5 m/LSB`-be!) | `0x0006DB0C..0x0006DBF4`, `0x0006D4FC`, `0x0006DF40` |
| **DSP `LDObstacleTracker` (nappali akadálykövető)** | **TI DM6437 DSP belső** (`0x811161A4` / `0x8112F12C`, `LDObstacleTracker.cpp` @ `0x81176F54..0x8117C698`, `ctx+0x1DD8 = 0x80821070`, stride `0x36D0`) | **NEM jut el az M32R RAM-ba!** Kizárólag a DSP `TrackLB` él-maszkolásához használatos; **0 bájtja kerül ki a `0x2010` HPI Lane Detection keretbe!** | `WS4_outputs_params.md` L161–169, `WS6_deep_closure.md` L24 & L140 |

**Mérnöki következtetés LVDA-ra:**
- **Éjszaka / szürkületben (bekapcsolt hátsó lámpa / féklámpa):** Az M32R RAM-ban (`[0x80C8E0] < 0.14f` && `[0x80C8E4] == 1` && `*(u32*)0x80CC58 != 0`) a **`y_px` (`[0x80CC60]`) csökkenése** és a **`dist_out` (`[0x80CC70]`) növekedése** (pl. `d_stop <= 15 m` → `d_now >= d_stop + 3.5 m` vagy `Δy_px <= -4 px` `>= 2,0 s` állás után) 100%-osan detektálható akár közvetlenül az M32R-en, akár 0 extra M32R kóddal a külső ESP32 gateway-en (`0x1E0` sebesség + `0x299..0x29B` / `0x298`)!
- **Nappal (lámpa nélküli jármű):** M32R-only nem megoldható, mert az M32R tracker kizárólag fényforrás-detektor (DRI), a DSP `LDObstacleTracker` pedig nem publikál a `0x2010` HPI csatornára. Nappali LVDA-hoz a DSP firmware (`F1FT-14F397-BE`) `0x2010` csomagjának kiterjesztése (Tier 3 D1/D6) szükséges.
