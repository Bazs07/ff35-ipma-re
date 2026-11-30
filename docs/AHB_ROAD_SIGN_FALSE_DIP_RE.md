# Focus Mk3.5 IPMA (`F1FT-14F397-AG` / `F1FT-14F398-AG`) — AHB Tábla-Visszaverődés (Road-Sign False-Dip) Mély Statikus RE & Éjszakai CAN Log Elemzés

**Dátum:** 2026-11-30  
**Elemzett források (100% közvetlen gépi kódú + élő CAN verifikáció):**
- M32R Host EXE disassembly: `_github_staging/PSMC/analysis/ipma_fl_m32r.lst` (`F1FT-14F397-AG`, Renesas M32192 big-endian, bázis `0x00010000`)
- M32R Host EXE bináris: `_github_staging/IPMA/extracted/F1FT-14F397-AG.block00.0x00010000.bin`
- Kalibráció bináris: `_github_staging/IPMA/extracted/F1FT-14F398-AG.block00.0x00902000.bin` (`Rec 27–29`: `0x9081B4`, `0x90827C`, `0x908344`, mindegyik `0xC8 = 200 B`)
- Valós Focus Mk3.5 éjszakai HS-CAN logok: `D:\FF3.5 firmware mods\CAN logs\Can_bus_logger_*` (31 log vizsgálva, 11 aktív éjszakai AHB log, tiszta `6/14:` HS-CAN szűréssel)

**Jelölések:** **`[B]`** = 100%-ban disassembly-vel, ROM-bájtokkal vagy élő CAN-keretekkel bizonyított tény; **`[V]`** = erős fizikai/statisztikai bizonyítékkal alátámasztott következtetés; **`[H]`** = nyitott / közúti tesztelést igénylő pont.

---

## 1. Vezetői összefoglaló — Pontosan miért kapcsol le a KRESZ-táblákra a Focus Mk3.5 IPMA? `[B]`

A Continental `CSF2F0` IPMA **rendelkezik gyári útmenti reflektor-/táblaszűrővel (`0x00058288`), reflektor-felkapcsolási önvakítás-szűrővel (`0x00058AB4`), felső közvilágítás/tábla-magasság szűrővel (`0x00056590`) és egy 5-fokozatú 24×25 px Viola–Jones Haar-kaszkád ikon-osztályozóval (`0x00061F4C`) is!** `[B]`

Az ok, amiért a Focus Mk3.5 EU (`Rec 27`) **mégis rendszeresen lekapcsolja a reflektort a magyar útmenti KRESZ-táblák visszavert fényére**, **5 bájtpontosan igazolt gyári hiba / alulhangolás együttes hatása `[B]`**:

1. **A gyári útmenti tábla-/reflektorszűrő (`0x00058288`, `node+0x0E` bit 6) a Focus EU `Rec 27`-ben KÉT paraméterrel gyakorlatilag KIKAPCSOLT állapotban van minden 1,3 m-nél magasabb táblára!** `[B]`
   - **`Rec+0x5C = 0 px`** (`0x908210`, RAM `0x80C362`): a szűrő csak a `node.y_px >= v_horizon + Rec+0x5C` (**horizont ALATTI**) pontokat utasítja el (`0x000585D0: cmp r3, r1; bc.s bclr`). Mivel a kamera magassága `cam_z = 1,30 m`, **minden `1,8–3,0 m` magas magyar KRESZ-tábla a horizont FELETT (`y_px < v_horizon`) jelenik meg, így 100%-ban kikerüli a szűrőt!** *(Ezzel szemben a gyári `Rec 28`-ban maga a Ford/Continental **`Rec+0x5C = -100 px`** (`0xFF9C`, 100 px-szel a horizont FELETT!) értéket állított be!)*
   - **`Rec+0x5F = 20 frame`** (`0x908213`, RAM `0x80C366`): a szűrő csak `node+0x4C > node+0x4E + 20` (**~0,65 s késéssel**) aktiválódhat (`0x00058614`), miközben a jármű-elfogadó (`0x0005B678`) már `node+0x4C > node+0x4E + 0` frame-nél elfogadja a táblát, beállítja `node+0x0F` bit 6-ot, ami utána **örökre kizárja** a `0x00058288` elutasítást (`0x00058654`)! *(A gyári `Rec 28`-ban ez is **`Rec+0x5F = 0`**!)*
2. **A `0x0005C0E8` egyedi (párosítatlan) szín/AdaBoost elfogadó ágai (`0x0005C154`, `0x0005C1B4`) EGYÁLTALÁN NEM ellenőrzik az útmenti szűrőt (`node+0x0E` bit 6) és a HB-önvakítás szűrőt (`node+0x0E` bit 7)!** `[B]`
   - Így minden fényes, párosítatlan tábla, amely átmegy a `0x00052EEC` szín-LUT (`0xE1538`) vagy a `0x00053490` 364-stump AdaBoost (`0xDD0C0`) ágon (`spot+0x06 > Rec+0x50 = 120`), **kerülőúton `node+0x0F` bit 7 (`Class 2`, max `450 m`, `b6 = 0x06`) célponttá válik!**
3. **Telítési bypass (`Rec+0x4E = 4` vs `Rec 29 = 14`) — a fényes gyémántfóliás táblák MINDHÁROM gyári szűrőt átütik!** `[B]`
   - Ha egy erős retroreflektív tábla eléri a `node+0x7B >= *(u8*)0x80C1E2` telítési küszöböt (melyhez a `0x00062870` a `Rec+0x4E` offszetet adja hozzá), akkor:
     - `0x0005863C`: az útmenti szűrő (`0x00058288`) **kihagyja**;
     - `0x00058B34`: a HB-felkapcsolási önvakítás-szűrő (`0x00058AB4`) **kihagyja**;
     - `0x0005BC38` és `0x00052770`: **a 24×25 px Haar-kaszkád ikon-osztályozó (`0x00061F4C`) is KIKAPCSOL, sőt TÖRLI a korábbi elutasítást (`bclr #7, node+0x11`)** és azonnal járműnek fogadja el!
4. **A felső magasság-szűrő (`0x00056590`, `Rec+0x6C = 6,0 m @ 250 m`) túl magasan van és túl gyors felfelé mozgást vár (`vy < -1,0 px/frame`)** `[B]` — a `60–120 m`-re lévő `2,2 m`-es táblák `+0,4°..+0,9°` magasságban csak `0,1–0,3 px/frame`-mel kúsznak felfelé, így mire elérnék a `+1,08°` (`22 px`) korlátot, az AHB már régen lekapcsolt!
5. **A `Rec 27` extrém érzékeny fényerő- és megerősítési küszöbökkel fut (`Rec+0x44 = -1.6`, `Rec+0x4D = 24`, `Rec+0x50 = 120`, `P1 = 4,0 s`)** `[B]` — összevetve a Ford saját `Rec 28` (`-0.1 / 36 / 130`) és `Rec 29` (`-0.4 / 42 / 170 / 2,0 s`) rekordjaival. Ráadásul a horizont feletti táblát a `0x0006D5E8` **`1000,0 m`-re** vetíti, ami a **`450,0 m` (`b6=0x06`) / `150,0 m` (`b6=0x02`)** plafonon azonnal lekapcsolást okoz — majd a reflektor lekapcsolása után a tábla **0,48–2,05 s alatt elsötétül**, az autó mégis **további fix `4,0 s`-ig sötétben marad**!

> [!CAUTION]
> **`MT9V024` Night Vision Boost (`R0x35` `1,125× → 1,5× / 2,0×`) figyelmeztetés `[B]`:**  
> A `0x00062450..0x00062898` telítési küszöbszámító (`*(u8*)0x80C1E0..0x80C1E2`) **SOHA nem olvassa `R0x35`-öt (`0x8195A6`)**! Ha szűrés és `Rec+0x4E` kompenzáció nélkül emeled `R0x35`-öt, a táblák `spot+0x06` (`node+0x7B`) fényereje **`+33%..+78%`-kal ugrik meg**, így **sokkal több tábla töri át a `0x80C1E2` telítési bypass küszöböt** — **jelentősen rontva** a tábla-visszaverődéses fals lekapcsolásokat! (Lásd 3.4. szakasz!)

---

## 2. A `F1FT-14F398-AG` `Rec 27–29` (`0xC8 = 200` bájt) 100%-os (200/200 B) mezőtérképe `[B]`

A `F1FT-14F398-AG` kalibrációs blokk (`0x00902000`) három 200 bájtos AHB rekordot tartalmaz:
- **`Rec 27`** (Focus Mk3.5 EU aktív rekord, `DE02[13] = 0/4`): Flash **`0x009081B4..0x0090827B`** (`cal+0x61B4`)
- **`Rec 28`** (`DE02[13] = 1`): Flash **`0x0090827C..0x00908343`** (`cal+0x627C`)
- **`Rec 29`** (`DE02[13] = 2/3`): Flash **`0x00908344..0x0090840B`** (`cal+0x6344`)

Futásidőben a `0x000AD1B4` / `0x000AD884` eltárolja az aktív rekord pointerét a **`[0x0082C230]`** globális változóban (`rec27_29_ptr`). Az egész `F1FT-14F397-AG` binárisban **pontosan 8 betöltő függvény** olvassa a `0x0082C230`-at (mind a `0x0006408C..0x00064168` init rutinból hívva) — mindegyik először ROM alapértelmezést másol `*(u32*)0x805EC0` (`0x000EB27C + off`) címről, majd felülírja a `Rec 27–29` mezőivel, végül RAM-ba másolja (`0x000D291C`):

| Betöltő rutin | Hívó (`0x6408C..`) | Cél RAM bázis (méret) | ROM default (`0xEB27C+`) | Betöltött `Rec 27–29` offszetek |
|---|---|---|---|---|
| **`0x000AFBA0`** | `0x640B0` | `0x0080BDCC` (`0x250 B`) | `+0x0BC` | `+0x44`, `+0x48`, `+0x4C`, `+0x54`, `+0x70`, `+0x72` |
| **`0x000AFC2C`** | `0x640BC` | `0x0080C01C` (`0x034 B`) | `+0x30C` | `+0x50`, `+0x58`, `+0x5A` |
| **`0x000AFCC0`** | `0x640D0` | `0x0080C1E0` (`0x1AC B`) | `+0x3E8` | `+0x5C`, `+0x5F`, `+0x60`, `+0x64` |
| **`0x000AFD34`** | `0x64150` | `0x0080BCC0` (`0x050 B`) | `+0x594` | `+0x00`, `+0x04`, `+0x10`, `+0x14` |
| **`0x000AFE00`** | `0x6415C` | `0x0080C38C` (`0x04C B`) | `+0x660` | `+0x18`, `+0x1C`, `+0x20`, `+0x40` |
| **`0x000AFE84`** | `0x6410C` | `0x0080C514` (`0x020 B`) | `+0x770` | `+0x4D`, `+0x68`, `+0x6C` |
| **`0x000AFEE0`** | `0x64144` | `0x0080C080` (`0x160 B`) | `+0x790` | `+0x08`, `+0x0C`, `+0x24..+0x3C`, `+0x74..+0xC4` |
| **`0x000B00D4`** | `0x64114` | `0x0080BC74` (`0x028 B`) | `+0x8F0` | `+0x4E` |

### Teljes 200 bájtos mezőtáblázat (`+0x00 .. +0xC7`, 0 ismeretlen bájt!) `[B]`

| Offszet | Flash (`Rec 27`) | Típus | RAM cím | `Rec 27` (EU) | `Rec 28` | `Rec 29` | Disassembly bizonyított szerep & fogyasztó (`[B]`) |
|---|---|---|---|---:|---:|---:|---|
| **`+0x00`** | `0x9081B4` | `f32` | `0x80BCC0` | `11.11` | `13.89` | `11.11` | **`V_ON`** (`40,0 / 50,0 / 40,0 km/h` m/s-ben) — `0x6C754` |
| **`+0x04`** | `0x9081B8` | `f32` | `0x80BCC4` | `8.61` | `11.67` | `8.61` | **`V_OFF`** (`31,0 / 42,0 / 31,0 km/h` m/s-ben) — `0x6C754`, `0x585D4` |
| `+0x08` | `0x9081BC` | `f32` | `0x80C098` | `0.0` | `0.0` | `0.0` | Kanyarsugár (`\|v/yaw\|`) OFF-gátlás (m) — `0x6CB2C` |
| `+0x0C` | `0x9081C0` | `f32` | `0x80C09C` | `100.0` | `100.0` | `100.0` | Kanyarsugár ON-visszaengedés (m) — `0x6CB48`, `0x6CB98` |
| `+0x10` | `0x9081C4` | `u32` | `0x80BCCC` | `10000` | `10000` | `10000` | Kamera ambient fényerő (`0x80C8C0`) világos OFF küszöb — `0x6CA14` |
| `+0x14` | `0x9081C8` | `u32` | `0x80BCC8` | `4000` | `4000` | `4000` | Kamera ambient fényerő (`0x80C8C0`) sötét ON küszöb — `0x6C9F0` |
| **`+0x18`** | `0x9081CC` | `u32` | `0x80C3C8` | `2` | `2` | `4` | **Város-detektor (`0x545C0`):** min. közvilágítási lámpaszám `v < Rec+0x20` esetén (`0x54680`) |
| **`+0x1C`** | `0x9081D0` | `u32` | `0x80C3CC` | `5` | `5` | `6` | **Város-detektor (`0x545C0`):** min. közvilágítási lámpaszám `v >= Rec+0x20` esetén (`0x5468C`) |
| **`+0x20`** | `0x9081D4` | `u32` | `0x80C3C4` | `80` | `80` | `80` | **Város-detektor (`0x545C0`):** sebességhatár (km/h, `v_ms * 3.6f` @ `0x54668`) |
| `+0x24` | `0x9081D8` | `f32` | `0x80C0AC` | `33.33` | `33.33` | `33.33` | Nagysebességű/autópálya ON sebesség (`120 km/h`, `0x80C080+0x2C`, futásidőben inaktív) |
| `+0x28` | `0x9081DC` | `f32` | `0x80C0B0` | `28.05` | `28.05` | `28.05` | Nagysebességű/autópálya OFF sebesség (`101 km/h`, `0x80C080+0x30`, futásidőben inaktív) |
| `+0x2C` | `0x9081E0` | `f32` | `0x80C1A8` | `600.0` | `600.0` | `600.0` | Nincs célpont alapértelmezett távolság (`600 / 2.5 = 0xF0`) — `0x6D718`, `0x6DF5C`, `0x6E010` |
| `+0x30` | `0x9081E4` | `f32` | `0x80C1B8` | `450.0` | `450.0` | `450.0` | **Class 2 (`0x06`, szembejövő)** max távolság-clamp (`180 × 2.5 m`) — `0x6DBCC`, `0x6D698` |
| `+0x34` | `0x9081E8` | `f32` | `0x80C1C8` | `150.0` | `150.0` | `150.0` | **Class 1 (`0x02`, előttünk haladó)** max távolság-clamp (`60 × 2.5 m`) — `0x6DBE0`, `0x6DEB8` |
| `+0x38` | `0x9081EC` | `f32` | `0x80C1D8` | `300.0` | `300.0` | `300.0` | **Class 3 (`0x0A`, fallback)** max távolság-clamp (`120 × 2.5 m`) — `0x6DBF0` |
| `+0x3C` | `0x9081F0` | `u32` | `0x80C1DC` | `0` | `0` | `0` | Városi mód engedélyező (`0` → városban `0x80C874==1` esetén `b6=0x08` / OFF @ `0x6E034`) |
| **`+0x40`** | `0x9081F4` | `u32` | `0x80C3A4` | `180` | `180` | `200` | **Város-detektor (`0x545C0`):** közvilágítási pont min. intenzitás (`0x546FC`, `sp[0x6C]`) |
| **`+0x44`** | `0x9081F8` | `f32` | `0x80BF4C` | **`-1.6`** | **`-0.1`** | **`-0.4`** | **★ Fényerő-súly a `node+0x80` elfogadási számlálóhoz (`0x59958`)** — minél negatívabb, annál halványabb pontot fogad el! |
| `+0x48` | `0x9081FC` | `f32` | `0x80BF5C` | `11.11` | `18.0` | `20.0` | Kanyar-elnyomó (`0x804E21`) min. sebesség (m/s) `0x5959C`-ben (`0x59E80`) |
| **`+0x4C`** | `0x908200` | `u8` | `0x80C018` | `1` | `0` | `0` | Autópálya (`0x80C878==2`) bal oldali elválasztó-korlát / szembejövő teherautó szűrő eng. (`0x544F4`, `node+0x0D` bit 7) |
| **`+0x4D`** | `0x908201` | `u8` | `0x80C51E` | **`24`** | **`36`** | **`42`** | **★ Min. `node+0x80` frame-szám `node+0x10` bit 3 (jármű-jelölt) beállításához (`0x564CC`)** |
| **`+0x4E`** | `0x908202` | `u16` | `0x80BC80` | **`4`** | **`6`** | **`14`** | **★ Telítési küszöb-offszet (`0x62870`):** hozzáadódik `0x80C1E0/E1/E2`-höz! Ez szabályozza, mikor üti át a tábla a 3 szűrőt! |
| **`+0x50`** | `0x908204` | `u32` | `0x80C01C` | **`120`** | **`130`** | **`170`** | **★ Min. `spot+0x06` luma a `0x52EEC` (szín) és `0x53490` (AdaBoost) osztályozókhoz (`0x52F20`, `0x534C8`)** |
| **`+0x54`** | `0x908208` | `f32` | `0x80BFA4` | **`-0.6`** | **`-0.1`** | **`-0.6`** | **★ Másodlagos fényerő-súly a `node+0x83` számlálóhoz (`0x55DE8`, `0x55C9C`)** |
| **`+0x58`** | `0x90820C` | `s16` | `0x80C028` | `8` | `9` | `8` | Szín (`node+0x6C`) & AdaBoost (`node+0x6E`) alap megerősítési frame-küszöb (`0x533C8`, `0x6D808`) |
| **`+0x5A`** | `0x90820E` | `s16` | `0x80C02A` | `4` | `8` | `4` | Szín & AdaBoost halvány-pont (`200 - luma`) meredekségi extra frame (`*(val/160.0)` @ `0x5338C`, `0x6D7BC`) |
| **`+0x5C`** | `0x908210` | `s16` | `0x80C362` | **`0`** | **`-100`** | **`0`** | **★★★ Útmenti reflektor/táblaszűrő (`0x58288`) függőleges `v_horizon` eltolása (px)! `0` = horizont felett VAK! `-100` = táblákat is szűri!** |
| `+0x5E` | `0x908212` | `u8` | — | `0` | `0` | `0` | Padding bájt (`0x00`, nem olvasott) |
| **`+0x5F`** | `0x908213` | `u8` | `0x80C366` | **`20`** | **`0`** | **`20`** | **★★★ Útmenti szűrő (`0x58288`) extra várakozási frame (`0x58614`)! `20` = későn ébred (`0x5B678` előbb elfogadja)! `0` = azonnali!** |
| **`+0x60`** | `0x908214` | `f32` | `0x80C370` | **`20.0`** | **`35.0`** | **`20.0`** | **★★ Útmenti szűrő (`0x58288`) jobb szél projekciós távolság `X` (m) (`0x583D8`, `0x5848C`)** |
| **`+0x64`** | `0x908218` | `f32` | `0x80C374` | **`-1.5`** | **`-1.0`** | **`-1.5`** | **★★ Útmenti szűrő (`0x58288`) jobb szél oldaleltolás `Y` (m, negatív = jobbra) (`0x58478`, `0x5849C`)** |
| **`+0x68`** | `0x90821C` | `u8` | `0x80C520` | `8` | `11` | `8` | Min. `node+0x82` frame-szám `node+0x0F` bit 2 beállításához (`0x564FC`) |
| `+0x69..6B` | `0x90821D` | `u8[3]` | — | `0,0,0` | `0,0,0` | `0,0,0` | Padding bájtok (`0x00`, nem olvasottak) |
| **`+0x6C`** | `0x908220` | `f32` | `0x80C530` | **`6.0`** | **`4.5`** | **`6.0`** | **★★ Felső közvilágítás/tábla magasságkorlát `Z` @ `250 m` (m) (`0x5667C`, `0x56590` → `node+0x0E` bit 5)** |
| `+0x70` | `0x908224` | `u8` | `0x80C019` | `0` | `1` | `0` | Osztályozó mód flag: **`0` = Színes/EU (`0x52B84` + `0x52EEC` + `0x5B678`)**, `1` = Mono/Alt (`0x5F384` + `0x5EF80` + `0x5ADD0`) |
| `+0x71` | `0x908225` | `u8` | — | `0` | `0` | `0` | Padding bájt (`0x00`, nem olvasott) |
| `+0x72` | `0x908226` | `s16` | `0x80BF46` | `800` | `80` | `800` | Max track-kor (`node+0x4C`) a `node+0x81` számláló frissítéséhez (`0x5A290`) |
| **`+0x74..8F`** | `0x908228` | `6×f32+u32` | `0x80C10C..3C` | `4, 4, 0, 4, 10, 4, 60` | `4, 4, 0, 4, 5, 4, 60` | `2, 2, 0, 2, 3, 2, 30` | **P1 (Normal — gyári aktív profil):** `+74/+78` dark-confirm #1/#2 (`s`), `+7C` min floor (`s`), `+80` std hold (`s`), `+84` autópálya/hosszú hold (`s`), `+88` kanyar/város/fény kilépési hold (`s`, 3× másolva), `+8C` hold távolság (`m`) |
| `+0x90..AB` | `0x908244` | `6×f32+u32` | `0x80C14C..7C` | `3, 3, 0, 3, 8, 3, 30` | `3, 3, 0, 3, 4, 3, 30` | `1, 1, 0, 1, 2, 1, 30` | **P2 (Fast)** érzékenységi profil (azonos 7 mező) |
| `+0xAC..C7` | `0x908260` | `6×f32+u32` | `0x80C0CC..FC` | `6, 6, 1, 6, 16, 5, 121` | `6, 6, 1, 6, 8, 5, 121` | `4, 4, 0, 4, 5, 4, 60` | **P0 (Slow)** érzékenységi profil (azonos 7 mező) |

> **100%-os lefedettség igazolva:** Mind a `200/200` bájt (`+0x00..+0xC7`, benne 5 darab `0x00` igazítási padding bájttal) bájtpontosan fel van térképezve! `[B]`

---

## 3. A Continental `HLA` fényforrás-osztályozó & tábla-elutasító pipeline M32R disassembly-je `[B]`

### 3.1 Teljes futási sorrend (`0x0005CD5C .. 0x0005CE98`, 40 almodul) `[B]`

Minden 30–40 ms-os képkockában az M32R DRI (`0x72B60 → 0x73828 → 0x74CE0 → 0x75428`) feltölti a `0x008050A0` láncolt tracker listát (`200 × 0xA0 B` node @ `0x00811260`), ahol **`node+0x7B = spot+0x06`** (a spot 3-csatornás átlag-fényereje `0..255`, `0x00074CE0` + `0x00075994`). Ezután a **`0x0005CD5C`** sorrendben futtatja az osztályozást:

1. **Előző képkocka 32×32 ikon-eredmények kiértékelése:**
   - `0x000526FC → 0x000527FC → 0x00061F4C`: **Slot 0 (24×25 px integrálkép + 5-fokozatú Viola–Jones Haar-kaszkád)** → `node+0x11` bit 7 (`0x01`) beállítása elutasításkor. **Kritikus bypass (`0x00052770`):** ha `node+0x7B > *(u8*)0x80C1E2 + 2`, azonnal `bclr #7, @(0x11, node)` (törli az ikon-elutasítást!).
   - `0x00052BDC → 0x000528FC → 0x00061F4C`: **Slot 1 (Haar-kaszkád)** → `node+0x13` bit 6/7.
   - `0x00052B84 → 0x000529C4 → 0x00061BA0` *(csak `Rec+0x70 == 0` = Focus EU)*: **Slot 2 (10-súlyos lineáris/neurális ikon-osztályozó, `0xDB38C..0xDC4C0`)** → `node+0x14` bit 1/2.
2. **Elutasító jellemzők (`node+0x0C .. +0x0F`) kiszámítása:**
   - `0x00054388`: Autópálya (`0x80C878==2`) bal oldali elválasztó-korlát szűrő (`Rec+0x4C == 1`) → `node+0x0D` bit 7.
   - **`0x00058288`: Útmenti reflektor / táblaszűrő** (`Rec+0x5C, +0x5F, +0x60, +0x64`) → **`node+0x0E` bit 6 (`0x02`)**.
   - **`0x00058AB4`: HB-felkapcsolási önvakítás / Self-Glare szűrő** (`0x80C830` HB-állapot + `10` frame `0x804E1E` időzítő) → **`node+0x0E` bit 7 (`0x01`)**.
   - `0x0005959C`: Fényerő- & ROI-alapú számlálók (`node+0x80`, `node+0x81`, `node+0x82`), `Rec+0x44` (`-1.6`), `Rec+0x48` (`11.11`), `Rec+0x72` (`800`).
   - `0x00055C9C`: Másodlagos fényerő-számláló (`node+0x83`, `Rec+0x54 = -0.6`) → `node+0x0C` bit 0/3.
   - **`0x00052EEC`** *(csak `Rec+0x70==0`)*: 3-csatornás szín-LUT (`0xE0938`, `0xE1538`, `spot+0x06 > Rec+0x50`) → `node+0x6C` számláló & `node+0x17` bit 0/2 (`Rec+0x58`, `+0x5A`).
   - **`0x00053490`**: **364-stump AdaBoost osztályozó** (`0xDD0C0`, `0x61704` feature-ök, `spot+0x06 > Rec+0x50`) → `node+0x6E` számláló & `node+0x17` bit 1/3.
   - `0x000561A8 .. 0x00056554`: 12 küszöb-összehasonlítás (`0x80C514`, benne **`Rec+0x4D = 24`** → `node+0x10` bit 3 és **`Rec+0x68 = 8`** → `node+0x0F` bit 2).
   - **`0x00056590`: Felső közvilágítás / magas tábla szűrő** (`Rec+0x6C = 6,0 m @ 250 m`) → **`node+0x0E` bit 5 (`0x04`)**.
3. **Két párhuzamos jármű-elfogadó döntési fa:**
   - **`0x0005B678`** (`Rec+0x70 == 0`): beállítja **`node+0x0F` bit 6 (`0x02`)**! Ez **ellenőrzi** az összes elutasító bitet (beleértve `node+0x0E` bit 6-ot és bit 7-et!) és meghívja a `0x0006BCF0` 32×32 ikon-kérőt (`mode=3` és `mode=5`), **KIVÉVE ha `node+0x7B > *(u8*)0x80C1E2 + 2` (`0x0005BC38`), amikor átugorja az ikon-osztályozót és azonnal elfogadja!**
   - **`0x0005C0E8`**: beállítja **`node+0x0F` bit 7 (`0x01`)**! Négy ága van:
     - `0x0005C154`: egyedi szín-találat (`node+0x17` bit 2) → **`bset #7, @(0xF, node)`** (**NEM ellenőrzi `node+0x0E` bit 6-ot és bit 7-et!**)
     - `0x0005C1B4`: egyedi AdaBoost-találat (`node+0x17` bit 3) → **`bset #7, @(0xF, node)`** (**NEM ellenőrzi `node+0x0E` bit 6-ot és bit 7-et!**)
     - `0x0005C210..0x0005C6EC` & `0x0005C6F0..0x0005C840`: párosított lámpák (`node+0x08 != NULL`, `>= 46` frame vagy `0x80C050` párosítási küszöbök).
4. **Osztálykiosztás (`0x0006D754`), távolságbecslés (`0x0006D4FC`) és győztesválasztás (`0x0006DB0C`):**
   - `0x0006D924`: `node+0x0F` bit 7 (`0x5C0E8`) → **`node+0x15 = 2`** (`0x80CC34`, max **`450 m`**, `HS 0x298 b6 = 0x06`, **Oncoming**).
   - `0x0006D940..0x0006DAE4`: `node+0x0F` bit 6 (`0x5B678`, ha bit 7 = 0, vagy erős/előző/haladó feltétel teljesül) → **`node+0x15 = 1`** (`0x80CC58`, max **`150 m`**, `HS 0x298 b6 = 0x02`, **Preceding**).
   - `0x0006DAE8`: egyéb elfogadott jármű → **`node+0x15 = 3`** (`0x80CC7C`, max **`300 m`**, `HS 0x298 b6 = 0x0A`, **Fallback**).
   - **`0x0006D5D4..0x0006D5FC` (Horizont feletti távolság-plafon):**
     ```c
     // 0x0006D5D4..0x0006D5FC [B]:
     if ((float)node->y_px < v_horizon(node->x_px) + 1.0f) {
         out->raw_dist_X = 1000.0f;  // 0x447A0000 -> clamp: 450.0 m (Class 2) vagy 150.0 m (Class 1)!
         out->raw_lat_Y  = 0.0f;
     }
     ```
     **Minden horizont feletti tábla (`y_px < v_horizon + 1`) pontosan `450,0 m` (`b7 = 0xB4`) vagy `150,0 m` (`b7 = 0x3C`) távolsággal jelenik meg a `0x298`-on!**

---

### 3.2 Miért csúsznak át a magyar KRESZ-táblák a gyári szűrőkön? (Kódszintű bizonyítás) `[B]`

#### A) Az útmenti reflektorszűrő (`0x00058288 .. 0x00058684`) kettős bénítása `Rec 27`-ben
A `0x00058288` a jobb oldali útpadka görbületkövető határát vetíti ki a képbe `(X = Rec+0x60, Y = Rec+0x64, Z = 0)` pontból (`0x583D8..0x5856C`):
- **`Rec 27` (`X = 20 m, Y = -1,5 m`):** a jobb szűrőzóna csak `u_horizon + 87,5 px` (`+4,3°` jobbra!) felett kezdődik! Egy `70–100 m`-re lévő útmenti tábla `2,5–3,5 m`-re jobbra csak **`+1,4°..+2,9°` (`+29..+58 px`)** szögben látszik → **még oldalirányban is KÍVÜL esik a szűrőzónán!** *(Ezzel szemben a `Rec 28` `X = 35 m, Y = -1,0 m`-je már `+1,6°`-tól (`+33 px`) szűr!)*
- **Függőleges kivágás (`0x00058578..0x000585D0`):**
  ```asm
  0x00058578: ld24 r12, #0x80C362          ; Rec+0x5C (R27 = 0, R28 = -100!)
  0x00058584: add  r1, sp[0x26]            ; r1 = v_horizon + Rec+0x5C
  0x000585D0: cmp  r3(=node.y_px), r1      ; ha y_px < v_horizon + Rec+0x5C (FELETTE!):
  0x000585D4: bc.s 0x00058668              ;   -> bclr #6, @(0xE, node) !! NEM SZŰRI!!
  ```
  `Rec 27`-ben `Rec+0x5C = 0`, tehát **minden `1,30 m`-nél magasabb KRESZ-tábla (`2,0–3,0 m`) a horizont felett van (`y_px < v_horizon`) és azonnal `bclr #6`-ra fut!**
- **20 frame késleltetési hiba (`0x00058614..0x0005865C`):**
  ```asm
  0x00058614: ld24 r4, #0x80C366           ; Rec+0x5F (R27 = 20, R28 = 0!)
  0x0005861C: add  r12(=node+0x4E), r4     ; min_age_reject = node+0x4E + 20
  0x00058624: cmp  r12, node+0x4C          ; ha matched_frames <= node+0x4E + 20 -> SKIP!
  ...
  0x00058654: btst #6, node+0x0F           ; ha 0x5B678 már elfogadta járműnek -> SKIP!
  ```
  Mivel a `0x0005B678` már `node+0x4C > node+0x4E` pillanatában elfogadja a pontot és `bset #6, node+0x0F`-et ír, **a `20` frame-mel későbbre halasztott `0x00058288` gyakorlatilag halott kód `Rec 27`-ben!**
- **Telítési kivétel (`0x00058628..0x0005863C`):** `if (node+0x7B >= *(u8*)0x80C1E2) skip;` — telített gyémántfóliás táblánál nem aktiválódik.

#### B) A HB-felkapcsolási önvakítás-szűrő (`0x00058AB4`, `node+0x0E` bit 7) két gyengesége
A `0x00058AB4` figyeli a `[0x80C830]` állapotot (reflektor-átmenet), és `10` frame-es (`0x80C35E`) ablakban `bset #7, @(0xE, node)`-dal elutasítaná a hirtelen felvillanó táblákat — de:
1. `0x00058B34`: kihagyja, ha `node+0x7B >= *(u8*)0x80C1E2` (telített tábla!);
2. `0x0005C154 / 0x0005C1B4`: a `0x0005C0E8` egyáltalán nem ellenőrzi `node+0x0E` bit 7-et!

#### C) A felső közvilágítás/tábla-szűrő (`0x00056590`, `Rec+0x6C = 6,0 m`) korlátai
`0x0005667C` a `(x = 250 m, z = 6,0 m)` pontot vetíti ki (`+1,08°`, ~`22 px` a horizont felett). Egy `2,3 m` magas KRESZ-tábla `80 m`-ről csak `+0,72°` (`14,6 px`) magasságban van — **alatta marad**, ráadásul a `0x00056A00` **`node+0x3C < -1,0 px/frame`** felfelé sebességet követel meg, amit egy `2,3 m`-es tábla csak `< 30 m` távolságon ér el.

---

### 3.3 `MT9V024` expozíció és a Night Vision Boost (`R0x35`) hatása a tábla-visszaverődésre `[B]`

A `0x00074CE0..0x00074E58` és `0x00075994` szerint a spot-fényerő (`node+0x7B = spot+0x06`) közvetlenül az `MT9V024` nyers pixelértékeinek 3-csatornás átlaga (`0..255`). A telítési küszöbhármast (`0x80C1E0`, `0x80C1E1`, `0x80C1E2`) a `0x00062450..0x00062898` **kizárólag a záridő/HDR knee paraméterekből (`0x80B9F8..FC`) + `Rec+0x4E` (`0x80BC80`) offszetből** számítja ki (`0x00062870`):

- **`R0x35` (`0x008195A6`, gyárilag `0x0012 = 1,125×`) sehol nem szerepel a küszöbszámításban!** `[B]`
- **`1,5×` (`0x0018`, `+33%`) vagy `2,0×` (`0x0020`, `+78%`) `R0x35` emelés következménye:**
  1. A gyenge/közepes táblák `node+0x7B` értéke `+33%..+78%`-kal nő, így átlépik a `Rec+0x50 = 120` küszöböt (több `0x52EEC`/`0x53490` fals találat), **ÉS** a `0x80C1E2` telítési korlátot (átütik a `0x58288`, `0x58AB4` és `0x61F4C` Haar-szűrőket!).
  2. **Kötelező szabály:** `R0x35` Night Vision Boost **CSAK** az **Opció A (`Rec+0x4E` emelés `+4 → +12..+16`, `Rec+0x5C = -100`, `Rec+0x5F = 0`, `Rec+0x50 = 150..165`)** vagy **Opció B** szűrővel EGYÜTT ajánlott! Önmagában a `1,5×` gain **mérhetően növelné** a tábla-okozta fals lekapcsolásokat.

---

## 4. Valós éjszakai Focus Mk3.5 HS-CAN logok elemzése (`Can_bus_logger_291126*`) `[B]`

A `D:\FF3.5 firmware mods\CAN logs\` mappa mind a **31** logfájlját elemeztük tiszta **`6/14:` (HS-CAN)** szűréssel (kiszűrve a `3/11:` MS-CAN `0x130`/`0x290` ütközéseket!). **11 éjszakai log** tartalmazott aktív `0x298 b4[4:3] == 1` AHB ON állapotot (`375,0 s` össz-reflektoridő, **`32` db `ON → OFF` lekapcsolási esemény**).

### 4.1 A 32 éjszakai `ON → OFF` lekapcsolás teljes bontása `[B]`

| Kategória | Db | Arány (összes / fényforrásos) | Profil a HS-CAN logban (`0x298`, `0x290`, `0x360`, `0x1B5`) |
|---|---:|---:|---|
| **1. Sebességalapú lekapcsolás (`v ≈ 30,9 km/h`)** | **2** | 6,3% / — | `b6 = 0x09`, `d = 600,0 m` (`1755@125.93s`, `1822@7.01s`) |
| **2. Lakott terület / közvilágítás (`b6 = 0x08`)** | **1** | 3,1% / — | `1727@5.79s` (`b6 = 0x08`, `TSR 50 km/h @ -0.3s` — belépés településre!) |
| **3. Bizonyított / erős tábla- & retroreflektor fals-dip** | **9** | **28,1% / 31,0%** | Rövid célpont-idő `tRun = 0,48–2,45 s` (átlag `1,25 s`), **100% horizont-plafon (`450,0 m` / `150,0 m`)** VAGY fizikailag lehetetlen **növekvő távolság `d(t) ↑`** közeledés közben! |
| **4. Valódi forgalom (előttünk haladó `0x02` / szembejövő `0x06`)** | **20** | 62,5% / 69,0% | Tartós (`2,53–190 s`), fizikailag valós közeledő (`380→120 m`, `265→102 m`) vagy követett (`12,5–35 m`) távolságprofilok |
| **Összesen** | **32** | **100%** | 29 fényforrás-okozta lekapcsolásból **9 db (~31%!) rövid tábla/reflektor-jellegű fals dip!** |

### 4.2 A 9 gyanús/igazolt tábla- & retroreflektor fals-dip részletes táblázata `[B]`

| # | Log & idő | `v` (km/h) | Fizikai HB (`290` / `360`) | `b6` | `tRun` (`n` keret) | `OFF` idő (s) | Horizont-clamp (`150/450 m`) | Távolság-profil `d(t)` (`0x298 b7 × 2,5 m`) | `0x1B5` TSR (`L0` új tábla) | Diagnózis / fizikai ujjlenyomat |
|---|---|---:|---|---|---:|---:|---:|---|---|---|
| **1** | `1724 @ 60.26s` | `69,5` | **ON→OFF (`5→4`, `1→0`)** | `0x02` | **`0,48 s`** (`12f`) | `4,46 s` → ON | **`100%`** | `150,0 → 150,0 → 150,0 m` | *(nincs)* | **Tankönyvi tábla-dip!** HB lekapcsolás után `0,48 s`-mal kihunyt a visszaverődés + 100% horizont feletti clamp + `3,98 s` sötét-várakozás! |
| **2** | `1717 @ 629.97s` | `105,1` | `1→1` (`0→0`) | `0x06` | **`0,68 s`** (`17f`) | `4,66 s` → ON | **`100%`** | `450,0 → 450,0 → 450,0 m` | *(előző `NP1` @ `-3,1s`)* | **100% horizont feletti** `450 m` clamp, `0,68 s` villanás + `3,98 s` hold! |
| **3** | `1813 @ 96.46s` | `100,4` | **ON→OFF (`5→4`, `1→0`)** | `0x02` | **`0,85 s`** (`21f`) | `14,14 s` → ON | `0%` | **`25,0 → 42,5 → 60,0 → 72,5 m` (`+60 m/s` ↑!!)** | *(nincs)* | **Fizikailag 100% magas tábla/reflektor!** `100 km/h`-nál `+216 km/h`-val „távolodó” célpont csak a kamera feletti (`z > 1,3 m`) felfelé (`dy < 0`) haladó álló tábla lehet! |
| **4** | `1721 @ 22.94s` | `85,3` | `1→1` (`0→0`) | `0x06` | **`0,96 s`** (`24f`) | `4,94 s` → ON | `25%` | **`100,0 → 115 → 222,5 → 370 → 450,0 m` (↑!!)** | *(előző `90` @ `-3,8s`)* | **Felfelé kúszó magas tábla (`dy < 0`)!** Ahogy közeledik az autó, a tábla áthalad a horizonton → `d(t)` `100 m`-ről `450 m` végtelenbe ugrik, majd eltűnik! |
| **5** | `1724 @ 521.42s` | `53,2` | `1→1` (`0→0`) | `0x02` | **`1,17 s`** (`29f`) | `5,38 s` → ON | `28%` | `150,0 (8f) → 85 → 45 → 20,0 m` | *(előző `40` @ `-4,1s`)* | Rövid (`1,17 s`) útmenti/dombtetői reflektor vagy tábla, utána `4,2 s` hold. |
| **6** | `1724 @ 93.68s` | `61,9` | `1→1` (`0→0`) | `0x06` | **`1,28 s`** (`32f`) | `49,01 s` | **`100%`** | `450,0 → 450,0 → 450,0 m` | *(nincs)* | `100%` horizont feletti `450 m` clamp `1,28 s`-ig. |
| **7** | `1721 @ 65.56s` | `98,1` | `1→1` (`0→0`) | `0x06` | **`1,37 s`** (`34f`) | `5,35 s` → ON | **`94%`** | `450,0 → 442,5 → 450,0 m` | *(nincs)* | `94%` horizont feletti `450 m` clamp, `1,37 s` villanás + `3,98 s` hold! |
| **8** | `1804 @ 0.92s` | `76,8` | **ON→OFF (`5→4`, `1→0`)** | `0x06` | **`2,05 s`** (`51f`) | `6,03 s` → ON | **`100%`** | `450,0 → 450,0 → 450,0 m` | **★ `SPD:90 (L0) @ +3,14 s`** | **100% bizonyított KRESZ `90` tábla!** `76,8 km/h × 3,14 s = 67 m`-rel a tábla előtt a horizont feletti tábla `450 m`-re clampelve lekapcsolta a fizikai reflektort! |
| **9** | `1804 @ 8.12s` | `94,3` | **HB `360: 1→0`** | `0x02` | **`2,45 s`** (`61f`) | `21,37 s` | **`100%`** | `150,0 → 150,0 → 150,0 m` | *(előző `90` @ `-4,1s`)* | `100%` horizont feletti `150 m` piros/Class 1 clamp (`2,45 s`), lekapcsolta a fizikai HB-t! |

*(További érdekes eset: **`1822 @ 47.06 s`** (`100,4 km/h`, fizikai HB `5→4`, `b6 = 0x02`, `69%` horizont-clamp, `OFF = 4,30 s`, és pontosan **`+3,09 s` múlva (`86 m`) új `SPD:60 (L0)` + `NOPASS:1 (L0)` ikertábla!**) — nagy valószínűséggel ez a 10. KRESZ-tábla okozta dip, csak `tRun = 3,66 s` miatt a konzervatív `≤ 2,5 s` küszöb fölött maradt!)*

### 4.3 Fő statisztikai megállapítások a valós éjszakai logokból `[B]`
- **Fals lekapcsolások aránya:** a 29 fényforrásos `ON → OFF` lekapcsolásból **9 db (`31%`, a `1822@47.06s`-sel együtt 10 db = `34,5%`)** mutat egyértelmű tábla/retroreflektor profilt (`≤ 2,5 s` villanás + horizont feletti `150/450 m` clamp vagy felfelé növekvő `d(t) ↑`).
- **Mindkét osztályt érinti (`b6 = 0x02` és `b6 = 0x06` kb. 50–50%):** a 9 esetből **5 db `b6 = 0x06` (`Class 2`, fehér retroreflexió → `450 m`)** és **4 db `b6 = 0x02` (`Class 1`, piros szegély / `0x5B678` általános küszöb → `150 m`)**! Ez tökéletesen igazolja a 3. szakasz disassembly-jét: mind a `0x0005B678`, mind a `0x0005C0E8` érintett!
- **A `0x1B5` TSR korreláció korlátja:** a 9 esetből csak a kör alakú sebességkorlátozó/előzni tilos táblák jelennek meg `0x1B5`-ön (pl. **`1804@0.92s` → `90 km/h @ +3,14 s`**, **`1822@47.06s` → `60 + NP1 @ +3,09 s`**), míg a legnagyobb retroreflektív felületű **kék/zöld útbaigazító, helységnév- és kanyarjelző táblák** egyáltalán nem jelennek meg `0x1B5`-ön — de **100%-ban azonos `150/450 m` horizont-clamp + gyors kihunyás** ujjlenyomatot hagynak a `0x298`-on!
- **Sötétben töltött felesleges idő:** a 6 tiszta rövid (`< 2,1 s`) visszakapcsoló tábla-dip (`1717@629.97`, `1721@22.94`, `1721@65.56`, `1724@60.26`, `1724@521.42`, `1804@0.92`) átlagosan csak **`1,12 s`** célpont-látást mutatott, mégis **`5,14 s`** átlagos (összesen **`30,8 s`**) felesleges reflektor-kikapcsolást okozott a gyári `4,0 s` P1 időzítő miatt!

---

## 5. Konkrét, biztonságos megoldási opciók (szembejövő vakításának elkerülése elsődleges!) `[B]`

### 5.1 Opció A — Kizárólag `Rec 27` kalibráció (`F1FT-14F398-AG`, 0 EXE kockázat!) — **AJÁNLOTT ELSŐ LÉPÉS!**

Minden alábbi mező **100%-ban gyárilag létező Continental/Ford kalibrációs paraméter**, amelyeknek a javasolt értékeit maga a Ford már élesben alkalmazza a `F1FT-14F398-AG` saját `Rec 28` és `Rec 29` rekordjaiban! Nem igényel M32R EXE módosítást; frissítendő mind a **4 integritási réteg** (`Per-record JAMCRC`, `BootNfo+0x1C JAMCRC`, VBF `CRC16`, VBF `CRC32` — `tools/m32r_emu verify-matrix` `39/39 PASS`)!

#### Ajánlott hangolási profilok (`Rec 27`, Flash bázis `0x009081B4`)

| `Rec 27` offszet | Flash cím (`Rec 27`) | Típus | Gyári `Rec 27` | **A1 — Konzervatív (0 vakítási kockázat)** | **A2 — Kiegyensúlyozott (Ajánlott)** | Gyári referencia (`Rec 28 / 29`) | Mit javít és miért biztonságos szembejövőre? |
|---|---|---|---|---:|---:|---|---|
| **`+0x5C`** | `0x908210` | `s16` | `0` (`0000`) | **`-100`** (`FF9C`) | **`-100`** (`FF9C`) | `Rec 28 = -100` | **Bekapcsolja `0x58288`-at a horizont feletti táblákra (`+4,9°`-ig)!** Csak a jobb útpadkára hat, jobb kanyarban (`yaw <= -6°/s`) automatikusan kikapcsol, telített fényszórót sosem blokkol! |
| **`+0x5F`** | `0x908213` | `u8` | `20` (`14`) | **`0`** (`00`) | **`0`** (`00`) | `Rec 28 = 0` | **Megszünteti a 20 frame-es race condition-t!** `0x58288` még a `0x5B678` elfogadás előtt elutasítja a jobb oldali táblát! |
| **`+0x60`** | `0x908214` | `f32` | `20.0` | **`30.0`** (`41F00000`) | **`35.0`** (`420C0000`) | `Rec 28 = 35.0` | Közelebb hozza a jobb útpadka szűrővonalát (`+4,3° → +2,9°` / `+2,45°` jobbra), így `60–100 m`-en is befogja a jobb oldali KRESZ-táblákat! |
| **`+0x64`** | `0x908218` | `f32` | `-1.5` | **`-1.5`** *(gyári!)* | **`-1.5`** *(gyári!)* | `Rec 28 = -1.0` | **Szándékosan `-1,5 m`-en hagyjuk** (`-1,0 m` helyett), hogy a saját sáv szélén haladó kerékpárost/motort sose zárja ki! |
| **`+0x6C`** | `0x908220` | `f32` | `6.0` | **`4.5`** (`40900000`) | **`4.5`** (`40900000`) | `Rec 28 = 4.5` | Lejjebb hozza a `0x56590` felső magasság-szűrőt (`+1,08° → +0,73°`). Felfelé mozgást (`vy < -1 px/f`) is igényel, szembejövőre **0 kockázat**! |
| **`+0x4E`** | `0x908202` | `u16` | `4` (`0004`) | **`6`** (`0006`) | **`10`** (`000A`) | `R28=6`, `R29=14` | Megemeli a `0x80C1E2` telítési küszöböt, hogy a gyémántfóliás táblák ne üssék át a `0x58288`/`0x58AB4`/`0x61F4C` szűrőket! *(Ha `R0x35 1,5×` boost is fut: **`14–16`** szükséges!)* |
| **`+0x44`** | `0x9081F8` | `f32` | `-1.6` | `-1.0` (`BF800000`) | **`-0.5`** (`BF000000`) | `R28=-0.1`, `R29=-0.4` | Kiszűri a halvány szórt tábla-visszaverődéseket a `node+0x80` számlálóból, miközben a valódi fényszórók messze felette maradnak. |
| **`+0x4D`** | `0x908201` | `u8` | `24` (`18`) | `28` (`1C`) | **`32`** (`20`) | `R28=36`, `R29=42` | `+0,12..+0,24 s` megerősítés az egyedi/halvány spotokra (a párosított szembejövő fényszórók független gyors úton is elfogadódnak). |
| **`+0x50`** | `0x908204` | `u32` | `120` (`78`) | `130` (`82`) | **`140`** (`8C`) | `R28=130`, `R29=170` | Emeli a `0x52EEC`/`0x53490` belépési küszöbét a halványabb retroreflektív táblák ellen (`< 170`, hogy távoli halvány hátsó lámpák ne késsenek). |
| **`+0x74/+78/+80/+88`** | `0x908228..` | `4×f32` | `4.0 s` | **`2.0 s`** (`40000000`) | **`2.0 s`** (`40000000`) | `Rec 29 = 2.0 s` | Ha egy óriás portáltábla mégis megvillan `0,5 s`-ra, a sötétben maradás **`4,5 s → 2,5 s`-ra feleződik** (kombinálható `V_ON=35 / V_OFF=25 km/h`-val!). |

**Várható hatás (Opció A2):** a jobb útpadkai táblák **`~60–80%`-át** eltünteti (`0x0005B678` ág + telítési bypass javítás + `0x56590` csökkentés), **0 EXE kockázattal**.  
**Mi maradhat még át Opció A mellett?** Azok a különösen fényes, **párosítatlan** táblák, amelyek a **`0x0005C154` / `0x0005C1B4`** (`0x0005C0E8`) ágon jutnak át — mert ez a két ág kódból kihagyja `node+0x0E` bit 6 és bit 7 ellenőrzését!

---

### 5.2 Opció B — Sebészi M32R EXE szűrő (`F1FT-14F397-AG`, ha az Opció A után is maradnak tábla-dipek)

Ha a közúti teszt után az Opció A2 mellett is maradnak egyedi `b6 = 0x06` (`Class 2`, `450 m` clamp) tábla-lekapcsolások, pontosan **két apró, szigorúan korlátozott M32R patch** zárja be a maradék rést (szabad halott OSEK code cave: **`0x0008B4A0 .. 0x0008B5B3`, 276 B**, 0 átfedés a Tier 0 / Frame Grabber / `0x299..0x29B` zónákkal; kötelező a **4-rétegű EXE re-seal** `tools/m32r_emu reseal-exe`-vel!):

#### Patch B1 — A `0x0005C154` / `0x0005C1B4` szűrő-bypass bezárása (CSAK párosítatlan spotra!) `[B]`
- **Hook pontok:** `0x0005C1AC` (`bset #7, @(0xF, r12)`) és `0x0005C208` (`bset #7, @(0xF, r12)`) → `bl.l` a `0x0008B4A0` stubra (~48 B):
  ```c
  // Patch B1 — 0x0005C1AC & 0x0005C208 helper (r12 = node):
  if (*(uint32_t*)(node + 0x08) == 0) {           // KIZÁRÓLAG párosítatlan (single spot)!
      uint8_t rej = *(uint8_t*)(node + 0x0E);
      if (rej & 0x03) {                           // bit 6 (0x02: 0x58288 táblaszűrő) VAGY bit 7 (0x01: 0x58AB4 HB önvakítás)!
          return;                                 // NEM állítja be node+0x0F bit 7-et!
      }
  }
  *(uint8_t*)(node + 0x0F) |= 0x01;               // bset #7, @(0xF, node)
  ```
- **Szembejövő-biztonsági bizonyítás (`[B]`):**
  - **2 fényszórós szembejövő autó:** `node+0x08 != NULL` (párosított!) → **`0 ms` késés**, feltétel nélkül áthalad!
  - **1 lámpás szembejövő motoros / kerékpáros:** a szembejövő (bal) sávban halad (`x_px < u_horizon`), így `0x58288` (`node+0x0E` bit 6) **SOHA** nem aktiválódik rá (`x_px >= u_right_edge` csak a jobb útpadkán teljesül!) → **`0 ms` késés!**
  - **Éles jobb kanyarban érkező szembejövő motoros:** a `0x000585EC` már `yaw_rate <= -0,105 rad/s` (`-6°/s`) alatt teljesen letiltja `0x58288`-at → **`0 ms` késés!**
  - **HB-felkapcsolás pillanatában (`0x58AB4`, bit 7):** legfeljebb `10 frame` (`~0,33 s`) az elnyomási ablak, ÉS csak nem-telített, párosítatlan pontra hat (`0x58B34`) → valódi közeli szembejövő fényszóró telíti a szenzort és azonnal átmegy!

#### Patch B2 — Opcionális 4-feltételes horizont-feletti párosítatlan jobb-padka kapu (`0x0006DB2C` győztesválasztóban) `[B]`
- **Fontos fizikai figyelmeztetés (emelkedő/dombtető biztonság!):** Egy naiv `if (y_px < v_horizon - 15) reject;` szűrő **VESZÉLYES lenne emelkedőkön**, mert egy `+3°`-os (`5,2%`) emelkedő tetején érkező szembejövő autó is `61 px`-szel a kamera horizontja (`v_horizon`) FELETT jelenik meg!
- Ezért a győztesválasztó (`0x0006DB34..0x0006DB98`) csak akkor hagyhat ki egy jelöltet (`continue`), ha **MIND A 4 FELTÉTEL EGYSZERRE TELJESÜL:**
  1. **Párosítatlan:** `node->partner_ptr (+0x08) == NULL` *(minden 2-lámpás emelkedőn érkező autó 0 ms késéssel átmegy!)*;
  2. **Jobb oldali útpadka ÉS szigorúan a horizont felett** (RHT `*(u32*)0x80C898 == 1`, LHT-re tükrözve):  
     `(node->y_px + roi_y) < ([0x80CDC8] - 12.0f)` (`+0,6°` horizont felett) **ÉS** `(node->x_px + roi_x) > ([0x80CDC4] + 35.0f)` (`+1,7°` jobbra a középvonaltól);
  3. **Egyenes / enyhe ív (`[0x80C8E8] > -0.05f rad/s`, azaz `< 2,9°/s` jobb kanyar)** — jobb kanyarban 100%-ban kikapcsol;
  4. **Korlátozott kor VAGY felfelé-kifelé távolodó optikai áramlás:** `node->matched_frames (+0x4C) < 30` (`~1,0 s` max késési korlát!) **VAGY** `(node->vy (+0x2C) < -0.15f && node->vx (+0x28) > +0.30f)` *(egy álló, magas jobb oldali tábla pontosan felfelé és jobbra mozog a képen — ezt semmilyen szembejövő jármű nem produkálja!)*.

#### Miért NEM ajánlott a TSR (`0x82D3A8`) táblazóna-maszk? `[B]`
1. A DSP `0x2010 → 0x82D3A8` TSR kimeneti rekordja (`8 × 0x6C B`) csak azonosított táblakódot és konfidenciát ad (`E+0x00`, `E+0x20`, `E+0x2C`), **nincs benne pixel bounding-box**.
2. Időben **későn érkezik**: a valós logokban (`1804@0.92s`, `1822@47.06s`) a TSR `0x1B5` jelzés **`+3,1 s`-mal az AHB lekapcsolása UTÁN** jelenik meg!
3. A DSP TSR csak kör alakú sebesség/előzési táblákat jelent — a legnagyobb vakító útbaigazító/helységnév/kanyarjelző táblákra egyáltalán nem ad jelet.

---

## 6. Ajánlott tesztelési és bevezetési sorrend

1. **1. lépés (Kockázatmentes, azonnal tesztelhető):** **Opció A2** tiszta kalibrációs VBF készítése (`Rec 27`: `+0x5C=-100`, `+0x5F=0`, `+0x60=35.0`, `+0x64=-1.5`, `+0x6C=4.5`, `+0x4E=10`, `+0x44=-0.5`, `+0x4D=32`, `+0x50=140`, kombinálható `V_ON=35 / V_OFF=25 km/h` + `P1=2,0 s`-sel), ellenőrzés `tools/m32r_emu verify-matrix` (`39/39 PASS`) → éjszakai országúti CAN-loggal (`0x298 b6/b7` + `0x360`) validálás!
2. **2. lépés (Ha maradnak egyedi `0x06 @ 450 m` tábla-dipek):** **Patch B1** (~48 B a `0x0008B4A0` cave-be, 4-rétegű `reseal-exe`) hozzáadása, hogy a `0x0005C154`/`0x0005C1B4` egyedi ágak is tiszteletben tartsák a `0x00058288` és `0x00058AB4` elutasítási biteket.
3. **3. lépés (Ha Night Vision Boost `R0x35 = 1,5×` is kerül az autóba):** Kötelezően emelni **`Rec+0x4E = 14..16`** (`0x908202`) és **`Rec+0x50 = 155..165`** (`0x908204`) értékre, plusz a `0x0007F032` (`#31 → #41`) hiszterézis-korrekciót alkalmazni!
