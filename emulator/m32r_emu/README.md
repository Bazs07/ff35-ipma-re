# `m32r_emu` — Renesas M32R (`M32192`) + FPU Mini-Emulator, Cal Patcher & CAN Replay

Rust-alapú, külső crate-függőségektől mentes M32R / M32RX / M32192 CPU + IEEE-754 FPU emulátor a Focus Mk3.5 IPMA (`F1FT-14F397-AG` EXE + `F1FT-14F398-AG` kalibráció) futásidejű verifikációjához, patcheléséhez és CAN-log visszajátszásához.

## Főbb képességek
- **M32R / M32RX CPU mag (`src/cpu.rs`):** teljes 16- és 32-bites utasításkészlet, `||` párhuzamos végrehajtás, `C`-bit (`PSW`/`CBR`), big-endian bitműveletek (`btst`/`bset`/`bclr`), 56-bites `a0`/`a1` DSP/MAC akkumulátorok (~100 MIPS).
- **Renesas M32192 FPU (`src/fpu.rs`):** mind a 9 firmware által használt `0xD...` float utasítás (`fadd`, `fsub`, `fmul`, `fdiv`, `fcmp`, `fcmpe`, `itof`, `utof`, `ftoi`).
- **IPMA futtató harness (`src/ipma.rs`):**
  1. `0x000AD1B4` — teljes kalibráció-betöltő és 2-lépcsős runtime `JAMCRC` ellenőrző (`DTC 0x0E08`).
  2. `0x000AFEE0` + `0x000AFD34` — AHB kalibráció (`Rec 27–29`) kibontása (`0x80BCC0`, `0x80C080..0x80C1DC`: sebességhiszterézis, távolságküszöbök `600 / 450 / 150 / 300 m`, városi/sötétség-hiszterézis küszöbök).
  3. `0x0006C738` + `0x0006E0B4` — M32R AHB állapotgép (sebességhiszterézis, kanyarsugár-gátlás, célpont-injektálás `0x8050A0`, profil-időzítők).
  4. `0x000250D0` — `HS 0x298` CAN TX signal builder (`sig 70`, `sig 73`, `sig 74`, `sig 75`).
- **M32R Bayer képfeldolgozó & fénypont-detektor (`src/vision.rs`):**
  - Valódi M32R `0x00064078` + `0x00072C68` (`0xE0938` flash szenzor-LUT bináris keresési határok) + `0x00072B60 -> 0x00073828` (21-soros circular ring buffer, `740×320` 8-bit raw Bayer 5×5 gyémánt peak-detektor + `0x81099C` 256-elemű Red/Green LUT) + `0x00072BB8 -> 0x000742D4` (2D szubpixel-centroid, RGB demosaic + `0x73D70` klaszterezés, 20 B spot struktúra) — **~9.5 ms / képkocka (~105 FPS)** release módban.
- **JAMCRC + VBF kalibráció-patcher (`src/patch.rs`):** `Rec 27–29` módosítása (`V_ON`, `V_OFF`, `dark-confirm` profil-időzítők, kanyarsugár), per-rekord `JAMCRC`, fejléc `+0x1C` `JAMCRC`, VBF blokk `CRC16-CCITT` és `file_checksum` `CRC32` automatikus újraszámolással és kötelező élő M32R `0xAD1B4` verifikációval.
- **Valós CAN-log visszajátszó (`src/canlog.rs`):** `Can_bus_logger_*.log` (`6/14:` HS-CAN `0x130` + `0x298`) visszajátszása stock vs. módosított kalibrációval egymás mellett.

## Használat

```powershell
# Fordítás & tesztek
cargo build --release
cargo test

# 1. Kalibráció 2-lépcsős JAMCRC ellenőrzés (.bin vagy .VBF)
.\target\release\m32r_emu.exe verify-cal --cal "..\..\firmware\stock\F1FT-14F398-AG.VBF"
.\target\release\m32r_emu.exe verify-cal --tamper 0x009081B8

# 2. AHB kalibráció kibontása (Rec 27 / 28 / 29)
.\target\release\m32r_emu.exe load-ahb-cal --ahb-rec 0

# 3. Sebességhiszterézis + célpont-injektálás (P0=6s, P1=4s gyári alap, P2=3s)
.\target\release\m32r_emu.exe sim-ramp
.\target\release\m32r_emu.exe sim-target --profile 1 --oncoming --dist-m 120 --hold-s 6.0

# 4. Kalibráció patchelés + kötelező élő M32R 0xAD1B4 verifikáció (dry-run vagy --out .VBF/.bin)
.\target\release\m32r_emu.exe patch-cal --cal "..\..\firmware\stock\F1FT-14F398-AG.VBF" --v-on-kmh 35 --v-off-kmh 25 --dark-confirm-s 2.0 --out "..\..\firmware\patched\cal\F1FT-14F398-AG_AHB_35_25_2s.VBF"

# 4b. Külsőleg módosított kalibráció mind a 30 JAMCRC + fejléc CRC javítása és 39/39 mátrix-ellenőrzése
.\target\release\m32r_emu.exe fix-crc --cal "..\..\firmware\patched\cal\F1FT-14F398-AG_AHB_35_25_2s.VBF" --out "..\..\firmware\patched\cal\F1FT-14F398-AG_AHB_35_25_2s.VBF"
.\target\release\m32r_emu.exe verify-matrix --cal "..\..\firmware\patched\cal\F1FT-14F398-AG_AHB_35_25_2s.VBF"

# 4c. M32R EXE 4-rétegű ellenőrzés és UDS Raw Frame Grabber emuláció
.\target\release\m32r_emu.exe verify-exe --vbf "..\..\firmware\patched\m32r_exe\F1FT-14F397-AG_TIER0_FG_NV1p5x.VBF"
.\target\release\m32r_emu.exe sim-uds-upload --vbf "..\..\firmware\patched\m32r_exe\F1FT-14F397-AG_TIER0_FG_NV1p5x.VBF" --full-frame

# 5. Valós CAN menetlog visszajátszása (egy log vagy batch az összes éjszakai logon)
.\target\release\m32r_emu.exe replay-log --log "D:\FF3.5 firmware mods\CAN logs\Can_bus_logger_2911261755.log" --v-on-kmh 35 --v-off-kmh 25 --dark-confirm-s 2.0
.\target\release\m32r_emu.exe batch-replay --dir "D:\FF3.5 firmware mods\CAN logs" --prefix "Can_bus_logger_291126"

# 6. M32R Bayer fénypont-detektor (`0x72B60->0x73828` + `0x72BB8->0x742D4`) szintetikus éjszakai kameraképen
.\target\release\m32r_emu.exe sim-vision --scene demo
.\target\release\m32r_emu.exe sim-vision --scene dark
```

## Szimbólumok: hívás-trace, profilozás, annotált disassembly (`src/syms.rs`)

A `docs/re/m32r_symbols.tsv` (3 300 függvény) betölthető bármelyik emuláló parancshoz. Szimbólumok nélkül
a futás **bitre azonos** a korábbival (regressziós teszt: `tests/symbols.rs`).

| Kapcsoló | Hatás |
|---|---|
| `--symbols PATH\|auto` | TSV betöltése (`auto` = `docs/re/m32r_symbols.tsv`); a `--trace` sorok `<név+0xOFF>` oszlopot kapnak, CPU-hibánál szimbolikus backtrace |
| `--trace-calls` | függvény-belépés/visszatérés soronként (stderr; `--trace-calls-out FÁJL`, `--trace-calls-limit N`) |
| `--profile` (szám nélkül) / `--sym-profile` | függvényenkénti hívásszám, exkluzív és inkluzív packet/utasítás; `--profile 0\|1\|2` **számmal** továbbra is az AHB érzékenységi profil |
| `--profile-top N` | a profil-táblázat sorai (alap: 20) |

`--trace-calls`/`--profile` `--symbols` nélkül automatikusan az `auto` táblát tölti. Több emulátor-példányt
futtató parancsoknál (`verify-matrix`, `patch-cal`, `batch-replay`) a profil összesítve jelenik meg.

```powershell
.\target\release\m32r_emu.exe verify-matrix --cal "..\..\firmware\stock\F1FT-14F398-AG.VBF" --symbols auto --profile
.\target\release\m32r_emu.exe sim-uds-upload --symbols auto --profile --profile-top 12
.\target\release\m32r_emu.exe verify-cal --symbols auto --trace-calls 2> calls.txt

# Annotált statikus disassembly a tools/dsp_work/WS5/host.lst alapján (függvényfejléc, bl-célnevek, függvényvég)
.\target\release\m32r_emu.exe disasm --func 0x000250D0
.\target\release\m32r_emu.exe disasm --func CAL_record_apply
.\target\release\m32r_emu.exe disasm --range 0x000AD1B4:0x000AD200     # vagy START+LEN, vagy --addr HEX [--len HEX]
```
