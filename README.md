# IPMA — Image Processing Module A (Ford Focus Mk3.5, Continental `CSF2F0`)

Teljes körű firmware-visszafejtés, saját **Renesas M32R (`M32192`)** CPU + FPU + HPI emulátor, reprodukálható kalibráció / M32R EXE / TI DM6437 DSP patch-építők és **17 db 100%-osan verifikált VBF** a Ford Focus Mk3.5 első kameramoduljához (**IPMA**, UDS cím `0x706` HS-CAN-on, SW `4.93.06` / DSP `4.90.03`).

Az IPMA egy **kétprocesszoros** Continental A.D.C. `CSF2F0` szélvédő mögötti kamera, amely a **Sávtartó / Sávközéptartó (LKA/LCA)**, az **Automatikus Távolsági Fényszóró (AHB)**, a **Jelzőtábla-felismerés (TSR)** és az **Ütközésmegelőző (FCW/AEB)** funkciókat látja el.

---

## Hol kezdjem? (Gyorskalauz)

- **Ha a kész, flashelhető fájlok érdekelnek:** nyisd meg a [**`firmware/patched/FLASH_GUIDE.md`**](firmware/patched/FLASH_GUIDE.md) útmutatót (mind a 17 verifikált VBF + pontos CRC-k + ellenőrző parancsok).
- **Ha a hardver és a firmware teljes működése érdekel:** kezdd az egységes [**`docs/IPMA_BIBLE.md`**](docs/IPMA_BIBLE.md) fő referenciával (100% kalibrációs térkép, 3 343 M32R + 2 157 DSP szimbólum, UDS/CAN/XCP/DAS/LKA/AHB/TSR/DSP teljes lefedés) vagy a [**`docs/README.md`**](docs/README.md) tartalomjegyzékkel:
  - M32R host + integritás + AHB/LKA: [`docs/architecture/m32r_csf2f0_architecture.md`](docs/architecture/m32r_csf2f0_architecture.md)
  - TI DM6437 DSP + Lane/TSR pipeline: [`docs/architecture/dsp_dm6437_architecture.md`](docs/architecture/dsp_dm6437_architecture.md)
- **Ha emulálni, visszajátszani vagy saját patchet építeni szeretnél:** nézd meg az [`emulator/m32r_emu/README.md`](emulator/m32r_emu/README.md) leírást és a `tools/` alatti Python buildereket.

---

## 1. Repó könyvtár-térkép

```text
.
├── README.md                          # Projekt áttekintés, hardver-specifikáció, VBF mátrix és gyorsparancsok
├── firmware/
│   ├── stock/                         # Gyári F1FT-14F397-AG/BE, 14F398-AG, 14F399-AD VBF-ek (LFS)
│   │   └── extracted/                 # Kibontott gyári binárisok, fejlécek, manifestek (+ sbl/ disassembly)
│   └── patched/
│       ├── FLASH_GUIDE.md             # Részletes flashelési útmutató & biztonsági szabályok
│       ├── cal/                       # 7 db verifikált M32R kalibrációs VBF (F1FT-14F398-AG_*.VBF)
│       ├── m32r_exe/                  # 6 db verifikált M32R EXE VBF (F1FT-14F397-AG_*.VBF)
│       │   └── patches/               # 6 db hozzájuk tartozó emberi olvasható exe_*.patch fájl
│       └── dsp_exe/                   # 4 db verifikált TI DM6437 DSP VBF (F1FT-14F397-BE_*.VBF)
├── docs/
│   ├── IPMA_BIBLE.md                  # Egységes fő referencia (100% CAL, M32R+DSP szimbólumok, összes alrendszer)
│   ├── README.md                      # Olvasási sorrend & teljes dokumentáció-index
│   ├── re/                            # Mély RE riportok (14 .md), szimbólumtáblák (.tsv), sémák (.json), exports/ (.a2l, Ghidra)
│   ├── architecture/                  # M32R + DM6437 architektúra, CRC-rétegek, rekordválasztás
│   ├── m32r/                          # AHB táblaszűrő, Night Vision R0x35, LCA, Frame Grabber, HCM 0x298
│   ├── dsp/                           # WS1–WS8 DM6437 DSP visszafejtési és patch jelentések (11 db .md)
│   └── archive/                       # Korábbi vizsgálati jegyzetek és mérési összefoglalók
├── emulator/
│   └── m32r_emu/                      # Rust Renesas M32192 + FPU + HPI emulátor, szimbólum-profilozó & disasm (47/47 teszt)
└── tools/
    ├── re/                            # M32R/DSP szimbólum-generátorok, 100% CAL validátor, Ghidra + ASAP2 .a2l exportáló
    ├── m32r/                          # 5 db M32R CAL/EXE patch builder (AHB SIGNFIX, LCA, Tier0, FG, NightVision)
    ├── dsp/                           # TI DM6437 DSP VBF builder/verifier (build_dsp_vbf.py) + RE segédeszközök
    ├── client/                        # OBD-II / ISO-TP Frame Grabber v2 kliens (ipma_frame_grabber.py)
    └── dsp_work/                      # WS1–WS8 DSP kutatási scriptek, disassembly kivonatok és C prototípusok
```

---

## 2. Verifikált hardver- és firmware-architektúra

Minden alábbi tény közvetlen disassembly-vel, élő M32R emulációval (`emulator/m32r_emu`) és bájtpontos CRC-ellenőrzéssel igazolt.

| Komponens | Hardver | Gyári VBF (`firmware/stock/`) | Memória / Formátum | Szerep |
|---|---|---|---|---|
| **Host MCU** | **Renesas M32R (`M32192`)**, big-endian | `F1FT-14F397-AG.VBF` (938 KB) | `0x00010000..0x000F4E37` (nyílt M32R EXE) | HS-CAN / Vector COM (`0x0A5`, `0x298`, `0x1B5`), UDS (`0x706`), Imager Control (`IC`), Vehicle Dynamics (`VDY`), **teljes AHB fénypont-detektor, tracker & állapotgép** (DRI → `0x8050A0` → `HS 0x298`), LKA/LCA/TSR kimeneti szűrés, DSP boot + HPI híd (`0x00100000`) |
| **Vision DSP** | **TI TMS320DM6437Q** (DaVinci C64x+, little-endian, 600 MHz, 128 KB L2 + 32 MB DDR2) | `F1FT-14F397-BE.VBF` (1,54 MB) | `0x00200000`, 32 B wrapper + **zlib (`wbits=11`)** → 2 245 760 B `hex6x` boot-tábla (entry `0x80000000`) | **Nem titkosított.** Párhuzamosan fut az `AG`-vel. VPFE/CCDC capture (7× `752×480` 10-bit kép @ `0x80000E00`), Sávdetektálás (`LaneDetectionAlgo*`, `Canny`, `FDLAlgo`, `Blockage`), Jelzőtábla-felismerés (`SR*` 7-bank `17×17` `Q14` PCA+QDA). Kötelező `wbits=11, level=9` újratömörítéssel **74 560 B (~74,5 KB)** tömörített flash szabadul fel. |
| **Kalibráció** | M32R flash partíció | `F1FT-14F398-AG.VBF` (26,7 KB) | `0x00902000`, `0x640D` B (30 indexelt rekord) | LKA/LCA (`Rec 2–12, 19`, stride `0x624`), `0x298 b5` sávbitek (`Rec 14–16`, stride `0x3F8`, *nem AHB*), **AHB (`Rec 27–29`, `0xC8` B @ `0x9081B4 / 0x90827C / 0x908344`, 200/200 B feltérképezve)** |
| **SBL** | Secondary Bootloader | `F1FT-14F399-AD.VBF` (6,0 KB) | Disassembly: `firmware/stock/extracted/sbl/` | UDS flashelési bootloader |
| **CMOS szenzor** | **Aptina `MT9V024`** (`752×480`, 12→10 bit HDR, ~33,2 fps) | Shadow-init az `AG`-ben (`0x81100–0x81590`) | Párhuzamos video busz DM6437 VPFE/CCDC & M32192 DRI felé | Közös nyers képfolyam; host-vezérelt 3-állapotú expozíciós hurok (analóg erősítés `R0x35` gyárilag `1,125×`; dinamikus State 2 `1,5×`/`2,0×` boost elérhető) |

### Fontosabb futásidejű tények (Focus Mk3.5 EU)
- **Aktív kalibrációs rekordok (`DE00 = 06 01 01 02 01 12`, `DE02[13] = 0`):**
  - **LKA / LCA:** **`Rec 5`** (`cal+0x2090`, flash `0x00904090`, `0x624` B) — élő heading gain `K_head0` (`+0x614`), a `K_head1` (`+0x618`) halott/soha nem olvasott.
  - **AHB:** **`Rec 27`** (`cal+0x61B4`, flash `0x009081B4`, `0xC8` B) — gyári `V_ON = 40 km/h`, `V_OFF = 31 km/h`, `P1` sötét-megerősítés `4,0 s`; mind a 200 bájt feltérképezve ([`docs/m32r/ahb_road_sign_false_dip.md`](docs/m32r/ahb_road_sign_false_dip.md)).
- **PSCM alsó sebességhatár (~40 km/h):** A PSCM (`LaActAvail_D_Actl`, `HS 0x140 b7[3:2]`) ~40 km/h alatt blokkolja az LKA/LCA *újraélesedését*, de már aktív LCA esetén tart 40 km/h alatt is (mérve `23,4 km/h`-ig; [`docs/m32r/lca_low_speed_gate.md`](docs/m32r/lca_low_speed_gate.md)).
- **LKA szögtartomány-korlát:** `LaRefAng` (`HS 0x0A5`, 12-bit előjeles, közép `2048`) skálája `0,05 mrad/bit` (±102,4 mrad ≈ **±5,87°**).

---

## 3. Integritási rétegek (100%-ban reprodukálva)

Minden M32R CAL/EXE VBF **4 rétegen**, minden DM6437 DSP VBF pedig **6 rétegen + pontos Stage-1 boot-tábla lezáráson** megy keresztül:
- **Kalibráció (`F1FT-14F398-AG`) — 4 réteg:** (1) per-rekord `JAMCRC-32` (`0x000AD1B4`), (2) `BootNfo+0x1C` metaadat `JAMCRC-32` (`0xBFEB7F98` stock), (3) VBF blokk `CRC16-CCITT`, (4) VBF `file_checksum` `CRC32`.
- **Host EXE (`F1FT-14F397-AG`) — 4 réteg:** (0) futásidejű `~CRC-32C` tail @ `0x000F4E30` (`0x46C3AE4E` stock, `0x840A4` ellenőrzi — hiba esetén ~2 mp múlva leáll), (1) `BootNfo` IEEE `CRC32` @ `0x00010224`, (2) VBF blokk `CRC16-CCITT`, (3) VBF `file_checksum` `CRC32`.
- **Vision DSP (`F1FT-14F397-BE`) — 6 réteg:** VBF `file_checksum`, 3× blokk `CRC16-CCITT`, wrapper `crc_comp` (= UDS `22 FD 22` word 2!), wrapper `crc_uncomp`, `BootNfo+0x24` `CRC32`, valamint pontos `wbits=11` Stage-1 boot-tábla séta (`0x81C06210`).

---

## 4. A 17 db verifikált VBF gyors-mátrix

Részletes flashelési útmutató, pontos CRC-k és ajánlott párosítások: [**`firmware/patched/FLASH_GUIDE.md`**](firmware/patched/FLASH_GUIDE.md).

### 4.1 M32R Kalibrációk (`firmware/patched/cal/` — 7 db, mind `39/39 PASS`)

| Fájl | Hatáskör | Fő módosítások |
|---|---|---|
| `F1FT-14F398-AG_AHB_35_25_2s.VBF` | AHB (`Rec 27–29`) | `V_ON` 40→**35 km/h**, `V_OFF` 31→**25 km/h**, `P1` 4,0→**2,0 s** (+18,9% AHB ON idő) |
| `F1FT-14F398-AG_AHB_35_25_2s_SIGNFIX.VBF` | AHB `35/25/2s` + Opció A2 | + KRESZ-tábla téves lekapcsolás szűrés (`+0x5C=-100`, `+0x5F=0`, `+0x60=35`, `+0x6C=4.5`, `+0x4E=10`, `+0x50=140`) |
| `F1FT-14F398-AG_LKA35_LCA35_HOLD12_AHB30_25_1p5s.VBF` | LKA/LCA + AHB | LKA/LCA arm → **35 km/h**, LKA hold 6→**12 s**, AHB **30/25 km/h**, `P1 = 1,5 s` |
| `F1FT-14F398-AG_LCA_BALANCED_REC5.VBF` | LCA (`Rec 5`) | `T_LA` 0,5→**0,8 s**, `L_max` 60→**95 m**, `K_head0` 0,4→**0,675** |
| `F1FT-14F398-AG_LKA35_LCA35_HOLD12_AHB30_25_1p5s_LCA_BALANCED_REC5.VBF` | Kombinált LKA/LCA/AHB | A fenti LKA/LCA/AHB + `LCA_BALANCED_REC5` egyben |
| `F1FT-14F398-AG_LKA35_LCA35_HOLD12_AHB30_25_1p5s_LCA_BALANCED_REC5_SIGNFIX.VBF` | Teljes kombinált + A2 | Teljes kombinált + Opció A2 táblaszűrő gyári `R0x35` (`1,125×`) szenzor-gainhez |
| `F1FT-14F398-AG_LKA35_LCA35_HOLD12_AHB30_25_1p5s_LCA_BALANCED_REC5_SIGNFIX_NV.VBF` | Teljes kombinált + A2-NV | Ugyanez **Night Vision `1,5×` mellé hangolva** (`+0x4E=14`, `+0x50=155`) |

### 4.2 M32R EXE-k (`firmware/patched/m32r_exe/` — 6 db, mind `4/4 PASS`)

| Fájl | Patch (`m32r_exe/patches/`) | Funkció |
|---|---|---|
| `F1FT-14F397-AG_298HOOK_TIER0.VBF` | `exe_298_hook_tier0.patch` | Tier 0 `HS 0x298` hook: célpont függőleges szöge `q` (`b0[1:0]:b1`) + szaturált fényerő (`b2[5:0]`) HCM Bi-Xenonhoz |
| `F1FT-14F397-AG_FRAMEGRABBER.VBF` | `exe_raw_frame_grabber.patch` | UDS `0x35/0x36/0x37` Raw Frame Grabber (HPI `0x4F3EC` + DRI): teljes `752×480` 10-bit CCDC kép kiolvasás OBD-II-n |
| `F1FT-14F397-AG_TIER0_FRAMEGRABBER.VBF` | `exe_tier0_plus_framegrabber.patch` | Tier 0 `0x298` hook + Raw Frame Grabber (0 átfedés) |
| `F1FT-14F397-AG_NIGHTVISION_1p5x.VBF` | `exe_night_vision_1p5x.patch` | State 2 dinamikus `MT9V024 R0x35` `1,5×` boost + `#31→#41` hiszterézis + `3/4` `ambient_lux` kompenzáció (`*_SIGNFIX_NV.VBF`-fel!) |
| `F1FT-14F397-AG_NIGHTVISION_2p0x.VBF` | `exe_night_vision_2p0x.patch` | Erősebb State 2 `R0x35` `2,0×` boost + `#31→#55` hiszterézis + `9/16` `ambient_lux` kompenzáció |
| `F1FT-14F397-AG_TIER0_FG_NV1p5x.VBF` | `exe_tier0_fg_nv1p5x.patch` | **Minden-egyben M32R EXE:** Tier 0 `0x298` + Frame Grabber + Night Vision `1,5×` (840 B, 0 átfedés) |

### 4.3 TI DM6437 DSP-k (`firmware/patched/dsp_exe/` — 4 db, mind `6/6 PASS`)

| Fájl | Funkció | `crc_comp` (`22 FD 22` w2) |
|---|---|---|
| `F1FT-14F397-BE_T30_SMOKE.VBF` | `T3.0` Smoke-Test: 64 B élő telemetria @ `0x80A70000` (`"T30!"`, `frame_cnt`, `raw_img_ptr`, `lane_flags`, `BCACHE_wbInv`) | `0x488E9D58` |
| `F1FT-14F397-BE_T32_CANNY_2p5.VBF` | `T3.2` Fakó sáv Canny: `0x81160D54` `3.0f → 2.5f` (-16,7% adaptív élküszöb) | `0x2659F3FB` |
| `F1FT-14F397-BE_T30_T32_CANNY_2p5.VBF` | Kombinált `T3.0` Smoke-Test + `T3.2` Canny `2.5f` | `0xD1B404CE` |
| `F1FT-14F397-BE_T33_ROADEDGE_PROTO.VBF` | `T3.3` Útszél-fallback prototípus (9 376 B fixpontos aszfalt/padka követés, `type=7`, `conf=60.0f`, `"T33!"` telemetria) | `0xC9BCA3CD` |

---

## 5. Gyors parancssori verifikáció (a repó gyökeréből)

```powershell
# 1. Rust M32R emulátor fordítása és teljes tesztkészlet (30/30 PASS)
cargo test --manifest-path .\emulator\m32r_emu\Cargo.toml
cargo build --release --manifest-path .\emulator\m32r_emu\Cargo.toml

# 2. M32R EXE 4-rétegű ellenőrzés (pl. minden-egyben EXE) + teljes 752x480 UDS emuláció
.\emulator\m32r_emu\target\release\m32r_emu.exe verify-exe --vbf .\firmware\patched\m32r_exe\F1FT-14F397-AG_TIER0_FG_NV1p5x.VBF
.\emulator\m32r_emu\target\release\m32r_emu.exe sim-uds-upload --vbf .\firmware\patched\m32r_exe\F1FT-14F397-AG_TIER0_FG_NV1p5x.VBF --full-frame

# 3. M32R CAL élő 0x000AD1B4 mátrix ellenőrzés (39/39 PASS)
.\emulator\m32r_emu\target\release\m32r_emu.exe verify-matrix --cal .\firmware\patched\cal\F1FT-14F398-AG_LKA35_LCA35_HOLD12_AHB30_25_1p5s_LCA_BALANCED_REC5_SIGNFIX_NV.VBF

# 4. Frame Grabber v2 kliens önteszt + TI DM6437 DSP round-trip & VBF verifier
python -B .\tools\client\ipma_frame_grabber.py --self-test
python -B .\tools\dsp\build_dsp_vbf.py selftest
python -B .\tools\dsp\build_dsp_vbf.py verify .\firmware\patched\dsp_exe\F1FT-14F397-BE_T30_T32_CANNY_2p5.VBF
```

---

## Biztonsági megjegyzés

Az ADAS kalibráció, az M32R host EXE vagy a DM6437 DSP firmware módosítása a gyári validált határokon kívül változtatja meg a kormányzás-rásegítés, a világítás és a képfeldolgozás működését. Flashelés előtt mindig mentsd le UDS-sel a gyári `F1FT-14F398-AG`, `F1FT-14F397-AG` és `F1FT-14F397-BE` képeket, ellenőrizz minden VBF-et az `m32r_emu` / `build_dsp_vbf.py` eszközökkel, és kizárólag biztonságos, zárt tesztkörnyezetben, élő CAN-naplózással tesztelj. Közúti használatnak típusjóváhagyási és jogi következményei vannak.
