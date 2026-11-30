# IPMA AHB Patch — `F1FT-14F398-AG_AHB_35_25_2s.VBF`

**Modul:** IPMA (`0x706`, Focus Mk3.5) · **Alap:** gyári `F1FT-14F398-AG.VBF`  
**Eszköz:** `tools/m32r_emu` (`patch-cal`, M32R `0x000AD1B4` + `0x000AFEE0`/`0x000AFD34` + `0x0006C738` élő emulációval verifikálva)

## Mit módosít (kizárólag az AHB `Rec 27–29` blokkokban)
Mindhárom AHB-rekordban (`Rec 27 @ 0x9081B4`, `Rec 28 @ 0x90827C`, `Rec 29 @ 0x908344`, 200 B/rekord) — minden más (LKA/LDW/AEB/TSR) rekord bájtra érintetlen marad:

| Paraméter | `Rec 27–29` offszet | Gyári (`Rec 27/29` · `Rec 28`) | Új érték |
|---|---|---|---|
| **AHB bekapcsolási sebesség (`V_ON`)** | `+0x00` (`f32`, m/s) | `40.0 km/h` (`11.11`) · `50.0 km/h` (`13.89`) | **`35.0 km/h`** (`9.7222 m/s`) |
| **AHB kikapcsolási sebesség (`V_OFF`)** | `+0x04` (`f32`, m/s) | `31.0 km/h` (`8.61`) · `42.0 km/h` (`11.67`) | **`25.0 km/h`** (`6.9444 m/s`) |
| **Visszakapcsolási sötét-megerősítés (P1 Normal — gyári alap)** | `+0x74, +0x78, +0x80, +0x88` (`f32`, s) | **`4.0 s`** (`100 tick`) | **`2.0 s`** (`50 tick`) |

## Integritás és élő M32R ellenőrzés
- **1. lépcsős per-rekord `JAMCRC-32` (`cal+0x74 + r*12 + 8`):** újraszámolva mindhárom AHB rekordra (`Rec 27–29`).
- **2. lépcsős fejléc `JAMCRC-32` (`cal+0x1C`):** újraszámolva `cal[0x00..0x10] || cal[0x28..0x74] || cal[0x74..0x1DC]` felett (`0xBFEB7F98 → 0x3D2B7DA3`).
- **VBF külső réteg:** blokk `CRC16-CCITT` és `file_checksum` `CRC32` újraszámolva.
- **M32R `0x000AD1B4` mátrix-teszt:** **39 / 39 PASS** (mind a 13 LKA × 3 AHB rekordkombináción `DTC 0x0E08 = 0`).
- **Valós éjszakai CAN-log validáció (12 log, 53 865 `HS 0x298` keret = 35,9 perc):** **+70,9 s (+18,9%)** extra távolsági fény idő, kevesebb (`6 → 4`) rövid `< 2 s`-os felvillanással.

## Flashelés előtti biztonsági emlékeztető
1. **Kötelező mentés:** flashelés előtt olvasd ki és mentsd el UDS-sel a gyári `F1FT-14F398-AG` kalibrációt.
2. **Egyszerre csak egy `14F398` VBF:** az AHB és az LKA kalibráció ugyanazt a partíciót írja.
3. **Tesztelés:** flashelés után ellenőrizd UDS-sel, hogy nincs `U2101-00` / `0x0E08` DTC, majd zárt/biztonságos szakaszon CAN-loggal (`HS 0x298 b4[4:3]` + `HS 0x130`) verifikáld a `35 / 25 km/h` küszöböket és a `2.0 s` visszakapcsolást.
