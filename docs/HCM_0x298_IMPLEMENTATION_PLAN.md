# HCM oldali implementációs terv — HS 0x298 (Tier 0: #2 dinamikus tompított-magasság, #3 dombtető-anti-vakítás, #4 fényerő/úttípus AFS mód)

**Dátum:** 2026-11-30 (egységesítve a verifikált HCM `patch_smart_lighting.py` és a javított IPMA `build_tier0_298_patch.py` architektúrával)  
**Státusz:** ✅ **IMPLEMENTÁLVA & EMULÁLVA**
- **HCM oldal (`HCM/FL_HCM/patch_smart_lighting.py`):** `F1CB-14D063-AJ_SMART.vbf` és `F1CB-14D063-AJ_SMART_LED.vbf` (V850E emulátoros tesztek PASS; 6 sebészi hook P1–P6, 0 B buffer-túlcsordulás).
- **IPMA oldal (`IPMA/tools/build_tier0_298_patch.py`):** `F1FT-14F397-AG_298HOOK_TIER0.VBF` és `F1FT-14F397-AG_TIER0_FRAMEGRABBER.VBF` (4/4 CRC PASS, 26/26 `m32r_emu` teszt PASS, valódi unhooked Vector COM TX PDU ellenőrzéssel).

**Források:** `HCM/FL_HCM/patch_smart_lighting.py`, `HCM/FL_HCM/HCM_reszletes_jegyzokonyv.md`, `IPMA/docs/HOOK_0x2548C_TRACE.md`, `IPMA/docs/IPMA_FEJLESZTESI_OTLETBANK.md` §0.2–0.4.

---

## 1. IPMA → HCM HS `0x298` keretformátum (verifikált végleges protokoll)

Az IPMA Tier 0 hook (`0x0002548C -> 0x0001013C`, `tools/build_tier0_298_patch.py`) közvetlenül a valódi 8 bájtos Vector COM TX PDU bufferbe (**`0x00807C44..0x00807C4B`**) írja `b0..b2`-t, a gyári COM `sig 70..81` jelek (`b3..b7`) teljes megőrzésével:

| Byte | Mező | Kódolás (patchelt IPMA) | Gyári IPMA (Stage 1 fallback) |
|---|---|---|---|
| **`b0[1:0]:b1`** | `q` (10 bit, BE) | Aktív célpont: `clamp(trunc(((v_horizon - y_px) / fy) * 5729.578125 + 512.5), 1, 1022)` (`0,01°/LSB`, `512 = 0,00°`, horizont felett `+`). Nincs célpont / kalibrálatlan: **`q = 512`** (**SOHA nem `0`!**). `b0[7:2]` RMW-vel megőrizve. | `0` (inaktív → HCM Stage 1 távolságalapú mód) |
| **`b2[7:6]`** | `aim_mode` (2 bit) | Fix `0` (a HCM `b2 & 0x3F` maszkot használ, nem igényli). | `0` |
| **`b2[5:0]`** | `lux6` (6 bit) | `min(u32[0x0080C8C0] >> 10, 63)` (`~1,024 lux/LSB`, unsigned szaturáció `63`-on nappali `<= 15 000 000` mlux mellett; `< 5` koromsötét, `>= 8` közvilágított város). | `0` |
| `b4[4:3]` | `sig 70` (AHB req) | Gyári: `1` = távolsági aktív (ilyenkor a HCM V-trim = `0`). | Gyári |
| `b6[3:0]` | `sig 73` + `sig 74` | Gyári: `0x02` = Class 1 (előttünk), `0x06` = Class 2 (szembejövő), `0x09` = nincs célpont. (`b6[6:5]` = `sig 77`, a HCM `b6 & 0x0F`-fel maszkolja!) | Gyári |
| `b7` | `sig 75` (távolság) | Gyári: `2,5 m/LSB` (`0xF0` = 600 m / nincs célpont). | Gyári |

> **Miért kritikus `q = 512` (és nem `0`) üres úton?** A HCM `patch_smart_lighting.py` `q != 0` alapján különíti el a patchelt IPMA-t (Stage 2) a gyári IPMA-tól (Stage 1). Ha üres úton vagy alsó clampnél `q = 0` menne ki, a HCM visszaugrana Stage 1-be, elveszítve az 1,5 s oncoming hold-ot és a `lux6`-kapuzott sötét `empty_boost`-ot.

---

## 2. Hogyan fogadja a HCM a `0x298` keretet (valódi bináris táblák!)

A `F1CB-14D063-AJ` ROM közvetlen elemzése igazolta, hogy a `0x55AC` (CAN ID tábla) és a `0x560C`/`0x566C`/`0x56C8` táblák között van egy **`0x55DC` u16 indirekciós tábla**:

- **CAN `0x298` = `rx_idx 6`** (`mb 15 -> k=8 -> rx_idx=6`), **MÁR GYÁRILAG `DLC = 8`!**
  - RX buffer: **`0x03FFBAF0..0x03FFBAF7`** (8 bájt).
  - CAN driver staging buffer (a handler hívásakor): **`0x03FFB7B0..0x03FFB7B7`** (8 bájt, `gp - 30800`).
  - RX handler pointer: **`0x000056E0`** (file `0x016E0`, gyári `0x000152A2`).
- *(Megjegyzés a korai vázlat hibájáról: a korábban vélt `rx_idx = 8` / `0x03FFBB18` / `0x056E8` / `DLC = 2` valójában a CAN **`0x270`** mailboxa, mindössze 4 B stride-dal. **DLC patch NEM szükséges és TILOS `0x05614`/`0x056E8`-at módosítani!**)*
- **P1 hook (`0x000056E0`):** `0x000152A2` → `hcm_rx_298` wrapper, amely kiolvassa a teljes 8 bájtos `0x03FFB7B0` staging bufferből `q`, `b2`, `b4`, `b6`, `b7`-et a dedikált állapotblokkba, nullázza a frissességi számlálót (`age = 0`), majd meghívja a gyári `0x000152A2` handlert.

---

## 3. Dedikált, kanári-biztos HCM RAM állapotblokk és a 20 ms-os szabályozási lánc

### RAM-allokáció (`0x03FFEBBC..0x03FFEBFB`, 64 B)
- A korai tervben javasolt `0x03FFB3A2/A4`-et a gyári `0x1E1AE` 10 ms-onként felülírja, a `0x03FFC718..0x03FFEBFC` tartományt pedig a `0x0E494` folyamatosan `0xF840F840` kanárira ellenőrzi (RAM fault `0x5A`).
- **Verifikált megoldás (`patch_smart_lighting.py`):**
  1. Kanári-vég szűkítése (`VA 0x0BEB4`: `0x03FFEBFC -> 0x03FFEBBC`) → boot fill (`0x0BEC4`) és runtime kanári-ellenőrzők (`0x0E3FA`, `0x0E494`) megállnak `0x03FFEBBC`-nél.
  2. `.bss` slot #2 (`VA 0x2452C`) beállítása `(0x03FFEBBC, 0, 0x40)`-ra → boot (`0x0BEEE`) automatikusan nullázza.
  3. `0x03FFEBBC = gp - 17476` (`-0x4444`), 16 bites `disp16[gp]`-vel közvetlenül címezhető; a stack (`0x03FFEC04..0x03FFEFF8`) és a 8 B guard (`0x03FFEBFC..0x03FFEC04`) 100%-ban érintetlen.

### Teljes vertikális & AFS adatút (P1–P6 hookok, `0x00026800..` a 102 KiB szabad `FF FE` flashben)

```
IPMA HS 0x298 (b0:b1=q, b2=lux6, b4=AHB, b6=cls, b7=dist)
   │  CAN (gyári DLC = 8)
   ▼
HCM P1 (0x056E0 -> hcm_rx_298): 0x03FFB7B0 staging -> STATE_RAM (0x03FFEBBC) -> gyári 0x152A2
   │  (+ P2/P3: MB 30 = HS 0x0A5 görbület, MB 31 = HS 0x1B5 TSR)
   ▼
HCM P4 (0x06E14 -> hcm_tick_20ms, determinisztikus 50 Hz / dt = 20 ms):
   ├─ #1 Predictive Cornering (HS 0x0A5) -> H trim (Pair 2)
   ├─ #2 Dynamic Cut-Off (Class 1, b6&0xF == 0x02):
   │     Stage 2 (q != 0): tgt = (q - 512)*0.01 deg - 0.40 deg
   │     Stage 1 (q == 0): mid-range 22.5..50 m -> -0.25 deg
   ├─ #3 Crest Anti-Glare (Class 2, b6&0xF == 0x06):
   │     Stage 2: tgt = (q - 512)*0.01 deg - 0.35 deg, gyors lebillentés + 1,5 s (75 tick) hold
   ├─ Üres út (hold == 0):
   │     Stage 2: ha lux6 < 8 (sötét) ÉS v >= 40 km/h -> +0.35 deg empty_boost
   ├─ Failsafe: ride-height fault (0x03FFB3A7 & 0x38 != 0) VAGY 0x298 timeout > 300 ms (15 tick)
   │     VAGY AHB aktív (b4[4:3] == 1) -> tgt = 0
   └─ Aszimmetrikus 1. rendű szűrés (gyors lefelé, lassú felfelé) + hard trim clamp
   │
   ├─ P5 (0x1DA7A wrapper 0x219A2 körül): #4 Smart AFS Beam Mode (b2 lux6 + 0x1B5 TSR -> 0x03FFB388 Mode 2/3/7)
   └─ P6 (0x1DB58 wrapper 0x21D98 körül): additív V/H trim-ek a 0x03FFB3A8/AA (Pair 1 V) és
         0x03FFB3AC/AE (Pair 2 H) szavakra a gyári 0x23482 Final Arbiter (±28000 travel clamp) előtt!
         ▼
   0x23482 (±28000 clamp) -> 0x03FFB38E/90 -> 0x1D3DC (LIN 10-bit páros konverzió)
         -> 0x03FFB23C -> LIN 0x31 (PID 0xB1) -> lámpa vertikális aktuátor (ch 1 / ch 4)
```

---

## 4. Verifikált HCM hook pontok összefoglalása (`patch_smart_lighting.py`)

| # | Cím (VA) | File offset (`VA - 0x4000`) | Funkció |
|---|---|---|---|
| **P1** | `0x000056E0` | `0x016E0` | `0x298` (`rx_idx 6`) handler ptr (`0x152A2 -> hcm_rx_298`, gyári `DLC = 8`, staging `0x03FFB7B0`) |
| **P2** | `0x00010998` | `0x0C998` | CAN0 MB 30 (`0x0A5` görbület) és MB 31 (`0x1B5` TSR) hardver mailbox init |
| **P3** | `0x111DA` / `0x11242` / `0x111FA` / `0x11236` | `0x0D1DA`..`0x0D242` | CAN0 RX ISR elfogadja MB 7..31-et és dispatch-eli MB 30/31-et (`0x107B4`) |
| **P4** | `0x00006E14` | `0x02E14` | Nem használt 10-tick task slot → 1-tick (20 ms / 50 Hz) determinisztikus `hcm_tick_20ms` |
| **P5** | `0x0001DA7A` | `0x19A7A` | Stack-biztos wrapper `0x219A2` körül → Smart AFS Beam Mode (`0x03FFB388`, Mode 2/3/7) |
| **P6** | `0x0001DB58` | `0x19B58` | Stack-biztos wrapper `0x21D98` körül → additív V/H trim (`0x03FFB3A8..AE`) a `0x23482` előtt |
| **RAM** | `0x0000BEB4`, `0x0002452C` | `0x07EB4`, `0x2052C` | Kanári-vég `0x03FFEBFC -> 0x03FFEBBC` + `.bss` slot #2 nullázás (`0x03FFEBBC`, 64 B) |
| **Kód** | `0x00026800..` | `0x22800..` | Konfig tábla (`0x26800`) + V850E stub (`0x26840`) a szabad `FF FE` flashben (`0x26726..0x3FFF5`) |

---

## 5. Biztonsági és futásidejű verifikációs pontok

1. **Végponttól végpontig IPMA ↔ HCM kompatibilitás:**
   - IPMA `q = 512` (nincs célpont) / `q ∈ [1..1022]` (aktív célpont) → HCM mindig Stage 2-ben marad, soha nem esik vissza hibásan Stage 1-be.
   - IPMA `b2 = min(mlux >> 10, 63)` (`b2[7:6] = 0`) → nappal stabilan `63` (`>= 8` városi/nappali küszöb, soha nem csordul át `0`-ba), koromsötétben `0..3` (`< 5` sötét küszöb).
   - IPMA `b6[3:0]` (`0x02`/`0x06`/`0x09`) → HCM `andi 0x000F` maszkkal olvassa, `b6[6:5]` (`sig 77`) nem zavarja.
2. **Hardveres biztonság:**
   - IPMA oldalon 0 pointer-dereferencia (`[0x82C900]` érintetlen, `y_px` statikus `0x80CC34/58/7C` struktúrákból, `fy`/`v_horizon` quiet `fcmp`-vel validálva), 4/4 EXE CRC réteg újraszámolva.
   - HCM oldalon ride-height fault (`0x03FFB3A7 & 0x38`), `> 300 ms` `0x298` timeout, vagy aktív AHB (`b4[4:3] == 1`) esetén a V-trim `0`-ra áll vissza; a `0x23482` gyári `±28000` travel clamp és a `0x1D3DC` LIN konverzió érintetlen.
   - **Kalibrációs megjegyzés (autós teszt):** A HCM belső vertikális egység↔fok áttétele (`FOK2UNIT`) a `0x26800` konfig blokkban él; első valós autós teszten az aktuális fényszóró-billentést célszerű falon ellenőrizni és szükség esetén a konfig táblában finomhangolni.
