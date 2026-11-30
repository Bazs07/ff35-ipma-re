# Raw Frame Grabber — kutatási terv (ötletbank Tier 2 / 5. pont)

**Dátum:** 2026-11-30  
**Cél:** nyers kamera-képkocka kiolvasása az IPMA-ból OBD-II/UDS-en át — UDS `0x35 RequestUpload` + `0x36 TransferData` + `0x37 RequestTransferExit` — forrás: a DSP DDR2-ben lévő `752×480` 10-bit CCDC képkocka (HPI `0x4F3EC`-en át) vagy a `0x81983C` DRI sáv (M32R RAM, közvetlen).  
**Státusz:** ✅ **IMPLEMENTÁLVA, 4-RÉTEGŰ VBF ÚJRAZÁRVA & TELJES KÉPKOCKÁVAL EMULÁLVA (26/26 PASS)**.

> **KRITIKUS BINÁRIS KORREKCIÓK & MEGVALÓSÍTOTT VÉGLEGES SPECIFIKÁCIÓ (2026-11-30, felülírja a korai kutatási vázlat §1/§6/§7 feltételezéseit!):**
> 1. **Vector CANdesc közös RX/TX puffer = CSAK 160 BÁJT (`0x00808EE6..0x00808F85`)!** Közvetlenül utána (`0x808F86..0x808F97`) élnek a Desc globálisok (`g_descNegResCode` @ `0x808F8C`). Ezért 4096 B-os közvetlen válasz összeomlasztaná az ECU-t; helyette single-buffer módban **`156 B / blokk`** (`maxNumberOfBlockLength = 0x009E` = `158 = 0x76 + BSC + 156 B`), ahol `resData+1 = 0x00808EE8` pontosan 4 B-ra igazított, így `0x4F3EC` közvetlenül beleírhat temp puffer nélkül!
> 2. **Valódi `0x35`/`0x36`/`0x37` táblakiosztás (`0x0DA829 -> 0x0D9FA8 -> 0x0DA038`):** `0x35` (slot 9, hIdx 26, `0x0DA1E4`), `0x36` (slot 10, hIdx 27, `0x0DA1F4`), `0x37` (slot 11, hIdx 28, `0x0DA204`). A gyári `0x36`/`0x37` Programming-only (`0x20`/`0x2E`), ezért `0x0D9FFB`/`0x0DA003` (`0x20->0xF0`) és `0x0DA1EC`/`0x0DA1FC` (`0x2E->0xFE`) patchelve, így Default és Extended (`10 03`) sessionben is futnak. *(A korábban hivatkozott `0x32700`/`0x32798` valójában `2E DE01`/`2E DE02`, a reflash az SBL-ben fut.)*
> 3. **Flash & RAM elhelyezés (0 átfedés a `0x1013C` Tier 0 `0x298` hookkal!):**
>    - Cave 1 (`0x00032E40..0x00032EAB`, 108/112 B): `handler_37`, `read_be32` (igazítás-biztos bájt-összeállító a páratlan `0x808EE9` reqData-hoz), `hpi_read_locked` (`0x39C40` IRQ lock → `0x4F3EC` → OEM `HPIA=0` + `+0x1C` flush → `0x39C74` IRQ unlock).
>    - Cave 2 (`0x0008BFF8..0x0008C17F`, 392/392 B, hivatkozás nélküli holt OSEK függvény): `handler_35` (`0x08BFF8`, 220 B) + `handler_36` (`0x08C0D4`, 172 B, mod-256 BSC átfordulással).
>    - Szabad RAM állapot: `0x0082F800..0x0082F80F` (16 B, BSS vég `0x82F688` felett, boot RAM `0x82FEE0` alatt).
> 4. **DSP DDR2 CCDC képkocka-pufferek (`F1FT-14F397-BE`, bájtpontosan igazolt):** **7 db összefüggő puffer** `0x80000E00 + k * 0x0B0400` (`k=0..6`), `752×480` 10-bit unpacked (`uint16_t` LE, stride `1504 B`, **`721 920 B` = `0x0B0400`**); élő `curptr`/`lastptr` struktúra: `0x80000100` (`0x30` B). HPI 32-bites szavakat érték szerint visz át → host oldalon `bswap32` adja vissza a pontos LE `uint16_t` pixeleket.
> 5. **Leszállított eszközök & VBF-ek:**
>    - Patch generátor: `tools/build_framegrabber_patch.py` → `patches/exe_raw_frame_grabber.patch` (516 B) + `patches/exe_tier0_plus_framegrabber.patch` (676 B).
>    - 4-rétegű VBF-ek (`verify-exe` 4/4 PASS): `patches/F1FT-14F397-AG_FRAMEGRABBER.VBF` (`L0=0x2E3B32C4, L1=0x4606AF0F, L2=0xEA68, L3=0xCF50C9D9`) és kombinált **`patches/F1FT-14F397-AG_TIER0_FRAMEGRABBER.VBF`** (`L0=0x710EAFE4, L1=0x2848F7AB, L2=0xE1E3, L3=0x30C885BA`).
>    - Emulátor (`m32r_emu`): `HpiDevice` (`0x00100000`), `uds_request`/`uds_upload`, `sim-uds-upload --full-frame` (721 920 B, 4 628 blokk, 180 480 HPI szó, 4 628 OEM flush, 32 ms alatt PASS), `cargo test` **26/26 PASS**.
>    - OBD-II kliens: `tools/ipma_frame_grabber.py` (ISO-TP `0x706`/`0x70E`, `bswap32`, 10-bit/8-bit PGM export, `--self-test` PASS).

Források (mind ellenőrizve, file:line hivatkozással):
- Disassembly: `_github_staging/PSMC/analysis/ipma_fl_m32r.lst` (10 MB, címek `0x000XXXXX` formában; a továbbiakban `lst:<sor>`)
- Nyers M32R EXE: `_github_staging/IPMA/extracted/F1FT-14F397-AG.block00.0x00010000.bin` (base `0x10000`, csak olvasva; file offset = cím − `0x10000`)
- Architektúra: `_github_staging/IPMA/docs/IPMA_CSF2F0_VERIFIKALT_ARCHITEKTURA.md`
- Ötletbank: `_github_staging/IPMA/docs/IPMA_FEJLESZTESI_OTLETBANK.md` (55–57. sor)
- Referencia-repó: `_referencia_repok/IPMA_Firmware_Mod-master/`

---

## 1. UDS tényállás — Vector Desc tábla és a `0x35/0x36/0x37` bejegyzések

### 1.1 A tábla helye és szerkezete
- **Vector Desc tábla base: `0x000D9FA8`** — `lst:206827`. 8 bájtos rekordok, big-endian `[u32 meta][u32 handler]`:
  - `meta = 0xNNMMFFFF` → aktív, `handler` = kódpointer (pl. `0x000DA150`: `05 00 ff ff | 00 03 27 00` → handler `0x00032700`)
  - `meta = 0x00xxF0FF` → üres slot, handler mező `0xFE000000`/`0xDE000000` (pl. `lst:206967` `0x000DA1D8: 00 00 f0 ff | fe 00 00 00`)
- Olvasó kód (SID → rekord = `0xD9FA8 + SID*8`):
  - `lst:39995` `0x000370E8`: `ld24 r0,#0xD9FA8; slli r8,#0x3; add r8,r0` (fő UDS dispatch, `0x00037090` függvény)
  - `lst:41112` `0x0003825C`: ugyanez a minta a válasz-építő ágon
  - `lst:39817` `0x00036E20`, `lst:39857` `0x00036EC0`: session/security lekérdezések ugyanezen táblából
- **SID→slot bájttábla: `0x000DA829`** — `lst:39967` (`0x00037078`: `ld24 r0,#0xDA829; add r4,r0; ldub r0,@r4`); tábla tartalma `lst:207361–207392` (bináris: `0xDA829+0x35 = 0xDA85E` byte = `0x09` → "slot 9", `+0x36 → 0x0A`, `+0x37 → 0x0B`). A slot→rekord pontos leképezéshez még a `0x808F8A` betöltési útvonal kell — **lásd §7 nyitott kérdések**.

### 1.2 Bináris-igazolt rekordok (od-olvasás a nyers EXE-ből, file offset = cím−0x10000)
| SID / cím | meta | handler | jelentés |
|---|---|---|---|
| `0x23` @ `0x0DA0C0` | `05 00 ff ff` | `0x00032410` | RMBA — `lst:35077`: DTC-írás (`ldi8 r0,#-54` = 0xCA) + NRC jellegű válasz, **nincs valódi memóriaolvasás** (megerősíti az ötletbank állítását) |
| `0x35` @ `0x0DA150` | `05 00 ff ff` | **`0x00032700`** | **valódi RequestUpload váz**: `lst:35265` — 12 B paraméter (ha ≠12 → NRC `0x13`), másolás, majd `bl.l 0x000B2F84`; NRC `0x22` ág (`lst:3275C`), reflash-számláló `0x8041A7` |
| `0x36` @ `0x0DA158` | `00 12 f0 ff` | `48 00 00 00` (nem pointer) | **üres** — közvetlen SID-táblában nincs handler |
| `0x37` @ `0x0DA160` | `05 00 ff ff` | **`0x00032798`** | valódi váz: 15 B paraméter, `bl.l 0x000B30B8` (`lst:35303`) |
| — @ `0x0DA1D0` / `0x0DA1D4` | `05 00 ff ff` | **`0x00032E30`** stub | `lst:206966` |
| — @ `0x0DA1D8` | `00 00 f0 ff` | `fe 00 00 00` üres | `lst:206967` |
| — @ `0x0DA1E0` / `0x0DA1E4` | `05 00 ff ff` | **`0x00032E40`** stub | `lst:206970` |
| — @ `0x0DA1E8` | `00 00 f0 ff` | `2e 00 00 00` üres | `lst:206971` |
| — @ `0x0DA1F0` / `0x0DA1F4` | `05 00 ff ff` | **`0x00032E50`** | `lst:206973` — **4096 B-os TransferData-váz**: `lst:35733` `lduh r0,@(0x4,r4); cmpui r0,#4096; bnc → NRC 0x13` (`lst:35736–35748`), továbbá `cmpui r0,#255` → NRC `0x31` (`lst:35741–35747`) |

**Következtetés:** a `0x35/0x37` már a gyári reflash (FBL) szervizekre mutat (`0x32700`/`0x32798` — ezeket **nem szabad felülírni**, a reflash működik, lásd referencia-repó `FLASH_RESULTS.md:40`, `IPMA_flashing.md:125`: a `0x36` transferData blokkok visszaállnak). A `0x36` közvetlen SID-rekordja üres (`0x0DA158`), és a `0x0DA1D8`/`0x0DA1E8` bejegyzések is üres stub környezetben vannak (`0x0DA1D4`→`0x32E30`, `0x0DA1E4`→`0x32E40` NRC 0x7F). A frame grabberhez tehát vagy a `0x36`-hoz tartozó (slot-táblán keresztüli) rekordot, vagy az üres `0x0DA1D8`/`0x0DA1E8` slotokat kell célba venni — a pontos slot↔SID hozzárendeléshez lásd §7.

## 2. Az üres stub: `0x00032E40` (és párja `0x00032E30`)

Kód (`lst:35725–35732`):
```
0x00032E30  st lr,@-sp ; ldi8 r4,#127      ; 0x7F = NRC serviceNotSupportedInActiveSession
0x00032E34  bl.l 0x00036F10                ; NRC küldő (0x36F10: válasz pufferbe ír)
0x00032E38  bl.l 0x000372F8                ; válasz lezárása/elküldése
0x00032E3C  jmp lr
0x00032E40  (ugyanez, bl 0x36F10 / 0x372F8 eltérő relatív címekkel)
```
Előfordulások a teljes staging fában: csak a két Desc-tábla pointer (`lst:206966` `0x0DA1D4`, `lst:206970` `0x0DA1E4`) és maga a kóddefiníció (`lst:35725`, `lst:35729`). A `0x32E40`-hez közeli, már részben implementált váz a `0x00032E50` (4096 B limit, `lst:35733–35748`), továbbá `0x00032E98` (NRC-szerű, `ldi8 r1,#-1`), `0x00032EB0`/`0x00032EC0` (`bl.l 0x00038674`), `0x00032ED0` (`bl.l 0x000AAE0C` ha r4==1).

## 3. Gyári HPI block-read rutinok: `0x0004F3EC`, `0x0004F424` (+ write `0x0004F4F0`)

HPI ablak: **M32R `0x00100000`** (architektúra md §3: két 4×`0x80` B gyűrűbuffer, DSP L2 pointerek `0x1080000C`/`0x10800010`, CRC-32C `0x82F63B78`). A `0x100000` használatok: `lst:10063` (`0x19D38`), `lst:38386` (`0x357C4`), `lst:39204` (`0x3648C`), `lst:41526` (`0x388D4`), `lst:41609` (`0x38A20`), `lst:137349` (`0x96210`), `lst:156232` (`0xA891C`), `lst:225722` (`0xEC6E4`).

A három rutin (`lst:64764–64824`):
- **`0x0004F3EC`** (`lst:64764`): `mv r0,r4; … r7>>=2; loop: st r6,@(r0+8); ld r6,@(r0+0x14); st r6,@r5; addi r5,#4; r7--` — **HPI block-READ**: r4 = HPI base (`0x100000`), írja a DSP forráscímet (`r6`) a `base+8`-ba (HPIA), olvassa a `base+0x14`-et (HPID auto-increment), cél: `r5`, darabszám: `r7` bájt (4-gyel osztható, különben visszaadja r7-et). Paraméterek: **r4=0x100000, r5=cél RAM, r6=DSP DDR2/L2 forráscím, r7=bájtszám**.
- **`0x0004F424`** (`lst:64778`): ugyanez nagyobb blokkra, írási változattal a farokban (`st r6,@(r0+8)` + `st @r2`), r2 = r5 (cél). Ugyanaz a paraméterezés.
- **`0x0004F4F0`** (`lst:64806`): **HPI block-WRITE** (`st r5,@(r0+8)` = HPIA, `ld r1,@r6+; st r1,@(r0+4)` = HPID írás).

Hívó példa — `0x0008261C` függvény (HPI üzenet-pumpáló, 4 iteráció, `cmpui r8,#4` `lst:117230`):
- `lst:117156` `0x0008268C: bl.l 0x0004F3EC` — descriptor read, r7=12 (`ldi8 r7,#12` `lst:117152`), r6=r11 (DSP cím), r5=sp+0x18, r4=@(0x8,r8) (HPI base pointer)
- `lst:117177` `0x000826E0: bl.l 0x0004F424` — blokk read, r4=@(0x8,r8), r5/r6/r7 = sp+0x14/0x18/0x1C-ből
- `lst:117100` `0x000825AC: bl.l 0x0004F4F0` — write ág
Tehát a minta: **HPI olvasás = `0x4F424(0x100000, dst_ram, dsp_addr, len)`**, 4096 B-os blokkokban ciklusban — pont ez kell a frame grabberhez. A DSP DDR2 képkocka konkrét címe még nincs kéznél (a BE oldali CCDC frame buffer címét a kitömörített `F1FT-14F397-BE.dsp_inflated.bin`-ből / `IPMA_dsp_application.md` TSK_ccdc/VPFE láncából kell meghatározni — §7).

## 4. A `0x81983C` DRI sáv elérhetősége M32R-ből

A `0x81983C` az **M32R saját RAM-jában** van (0x81xxxxxx tartomány) — a DRI írja, M32R-ből **közvetlenül olvasható, HPI nélkül**.
- `lst:111711` `0x0007D178`: `ld24 r4,#0x81983C; ldi16 r6,#0x4000; bl.l 0x000D3448` — 0x4000 (16384) B sáv másolása (21 sor × stride `0x2E4` = ~0x3DB0, puffer 0x4000) — mellette `0x81D83C` (+0x5E0, `lst:111719`) és `0x81DE1C` (+0xC60, `lst:111725`) rokon sávok.
- Kalibráció-ellenőrzés: `lst:160942,160958,160968,161035,161052,161097,161115` (`0x000AD2B4..0x000AD568`: `0x81983C + offset` → `bl.l 0x00089124` 0x80/0xA8/0xCC méretekkel, összehasonlítás NVM rekorddal).
- Architektúra md §4: „M32192 DRI (`0x802010/20/28`, `0x8E4D4`) 21 soros gyűrűbufferbe (stride 0x2E4)".

**Következtetés:** a DRI sáv (`0x81983C`, 0x4000 B) a legolcsóbb forrás — sima `ld`/`memcpy` M32R-ből, csak az időzítés (friss képkocka vs. felülírás) kell figyelni. A teljes 752×480 kép csak a DSP DDR2-ből jön (HPI), mert a DRI csak 21 sor.

## 5. Referencia-repó vonatkozó anyag

- **`EXE_integrity_monitor.md`** — a 4 EXE integritási réteg (belső CRC-32C tail `0xF4E30` körül, BootNfo CRC-32, VBF CRC-16, header CRC-32) és a `work/patch_exe_integrity.py` `reseal()` API — **EXE módosítás (pl. handler átirányítás) után kötelező**. Ugyanez stagingben: architektúra md §2.2.
- **`m32r-tools/`** (`README.md`, `bin/m32r-asm`, `bin/m32r-disasm`, `build.sh`, `tests/smoke-test.sh`) — GNU Binutils 2.42 wrapper big-endian M32R asm/disasm (`m32r-disasm firmware.bin 0x20000 out.dis`). Új handler kód írásához/ellenőrzéséhez közvetlenül használható.
- **DID lista:** `IPMA_ucds_monitor_dids.md` — 49 UCDS monitor DID `0x706`-on, ISO-TP példa (`22 <DID>`, flow control `30 00 00`). Nincs benne upload/frame DID.
- **Upload bizonyíték:** `FLASH_RESULTS.md:40` és `IPMA_flashing.md:125` — a gyári reflash `0x36` transferData blokkjait már vissza tudták állítani candump-ból (221 chunk) → az ISO-TP + `0x35/0x36/0x37` út működik UCDS-szel. `F1FT_vs_CV4T_compatibility.md:34`: OEM tool "uploads to RAM and executes".
- **Nincs még** frame-grabber/upload-keret segéd sem a referencia-repóban, sem a stagingben (grep `RequestUpload|TransferData|RequestTransferExit` csak az ötletbankban és HCM/HVAC UDS táblákban).
- DSP oldal: `IPMA_dsp_application.md` (TSK_ccdc, /CCDC, /VPBE, DDR2 0x148000..0x210000 adat) — a CCDC frame buffer pontos DDR2 címe innen/nyers BE binárisból fejthető vissza (§7).

## 6. Javaslat — megvalósítási terv

### 6.1 Handler átirányítási terv
1. **Ne piszkáljuk a reflash útvonalat** (`0x35`→`0x32700`, `0x37`→`0x32798`): ezek működnek. Célslot kiválasztása a még üres helyek közül:
   - Elsődleges: a `0x36` TransferData üres SID-rekordja (`0x0DA158`, meta `00 12 f0 ff`) VAGY a `0x0DA1D8`/`0x0DA1E8` üres bejegyzések — pontos slot↔SID megfejtés után (§7).
   - Másodlagos: a `0x00032E30`/`0x00032E40` NRC 0x7F stubok (`0x0DA1D4`/`0x0DA1E4` pointerek átírása) — csak 16 B/stub, önmagában kevés, de trampolinként jó.
2. **Új kód helye:** szabad flash **`0x1013C–0x101FF` (196 B, all-`0xFF`, bináris-igazolva: file off `0x13C..0x1FF` mind `0xFF`; architektúra md §4, ötletbank 0.2)** — ez csak a belépő trampolin; a fő logika (blokkonkénti HPI read + válasz pufferelés) nagyobb helyet igényel → opciók: (a) üres handler stubok környéke `0x32E30`–`0x32Fxx` után szabad terület keresése a nyers binárisban; (b) a `0x1013C–0x101FF` trampolin átugrik egy nagyobb, szabad régióba (keresendő: all-`0xFF` futás a `0x10200..0xF4E30` tartományban, a CRC-tail `0xF4E30` előtt 0 B szabad az architektúra md szerint — tehát a 196 B az egyetlen biztos hely, célszerűbb a stub környék vagy RAM-ba töltött kód; **döntéshez nyers bináris scan kell**).
3. **EXE újrazárás kötelező** a 4 réteggel (architektúra md §2.2; referencia `patch_exe_integrity.py reseal()`), különben ~2 s után elsötétül a modul (`0x840A4–0x840B4` ellenőrzés).

### 6.2 Memóriaablak (RequestUpload `0x35` paraméterek: ALFI + address + size)
Javasolt ablak-kódolás a `0x35` válasz előtt beállított kontextusban (DFI/ALFI byte-ok):
- **Ablak 0x01 — DRI sáv:** `0x81983C`, max `0x4000` B, M32R RAM, közvetlen másolás (nincs HPI, nincs DSP-függés).
- **Ablak 0x02 — DSP DDR2 frame:** tetszőleges DSP cím (CCDC képkocka), HPI-n át `0x4F424(0x100000, puffer, dsp_cím, 4096)` blokkonként.
- `0x36 TransferData`: blockSequenceCounter (1..255, 0xFF =无效 → NRC 0x31, lásd `0x32E50` váz `lst:35741`), blokkméret **4096 B** (`maxBlockLength` a `0x35` pozitív válaszban: `0x10 0x00` = 4096, big-endian — egyezik a `cmpui r0,#4096` korláttal `lst:35735`).
- `0x37 RequestTransferExit`: transferSession lezárása, NRC 0x7F helyett pozitív válasz.

### 6.3 ISO-TP folyamat (HS-CAN 500 kbit/s, ECU `0x706`)
- Kérés: SF (≤7 B): `35 DFI ALFI addr… size…`, `36 seq data…`, `37`.
- Válasz: `0x36` blokk = `36 seq <4095 adat>` → ISO-TP FF (`36 10 FF …` 4095 B) + 1 CF; teljes képnél 89 blokk.
- Flow control a tesztelő oldalon: `30 00 00` (lásd referencia `IPMA_ucds_monitor_dids.md` §1 — ugyanez a minta).

### 6.4 Időbecslés (HS-CAN 500 kbit/s ≈ 111–130 bit/keret → ~3900–4500 keret/s ≈ 27–31 kB/s hasznos)
| Kép | Bájt | Blokk (4096 B) | ISO-TP keretek (FF+CF, 7 B/CF) | Idő |
|---|---|---|---|---|
| 376×240 (fél kép) | 90 240 | 23 | ~12 900 | **~2,5–3,0 s** |
| 752×480 (teljes) | 360 960 | 89 | ~51 600 | **~9–12 s** |
| DRI sáv 21 sor | 16 384 | 4 | ~2 340 | **~0,5–0,6 s** |
(az ötletbank 2,5 s / 9–10 s becslése konzisztens a felső határral; pontosítás CAN-log méréssel.)

### 6.5 Emulátoros tesztterv (`_github_staging/IPMA/tools/m32r_emu`, `cargo test`)
Az emulátor ma: `IpmaEmu::load(exe, cal)` (`src/ipma.rs:174`), kalibráció-verifikáció `run_cal_verify` (`src/ipma.rs:298`), AHB állapotgép, CAN TX `run_can_tx_298` (`src/ipma.rs:577`), CLI parancsok `src/main.rs` (`verify-cal`, `sim-ahb`, `replay-log`, …). Javasolt új teszt (`tests/` + új `sim-uds-upload` parancs):
1. Töltsük be a (patchelt) EXE-t; töltsük fel a `0x81983C..0x8199C3C` DRI sávot ismert mintaadattal (pl. inkrementáló byte-ok), és az emulált HPI ablak mögé (`0x100000` + HPIA/HPID regisztermodell — **ma még nincs HPI modell `mem.rs`-ben, ezt kell hozzáírni**) tegyünk egy „DDR2" tömböt.
2. Szimulált UDS kérés: állítsuk be az UDS kontextust (`0x808E78` struktúra, SID byte `0x808F8A`, kérés puffer), hívjuk a `0x35` handler-t → assert: pozitív válasz, `maxBlockLength == 4096`.
3. `0x36` ciklus N blokkra (seq 1..N) → minden válasz puffer összehasonlítva a forrás (DRI/HPI) aktuális tartalmával.
4. `0x37` → assert: session lezárva, nincs NRC.
5. **Fő assert:** kiküldött `0x36` bájtok == DDR2/DRI tartalom (bájtonként), blokkonként 4096 B, utolsó blokk maradék.
6. Negatív tesztek: `0x35` rossz ALFI → NRC 0x31/0x13; `0x36` seq-szökés → NRC 0x73 (blockSequenceCounter); méret > 4096 → NRC 0x13 (a meglévő `0x32E50` logika szerint).

---

## 7. Ami már igazolható vs. amihez még nyers bináris/disassembly kell

**Igazolható most (file:line + bináris olvasás alapján):**
- Vector Desc tábla `0x0D9FA8`, 8 B-os `[meta][handler]` rekordok; olvasók `lst:39817/39857/39995/41112`; SID→slot tábla `0x0DA829` (`lst:39967`).
- `0x35`→`0x32700` és `0x37`→`0x32798` valódi (reflash) handler; `0x36` közvetlen rekordja üres (`0x0DA158`); `0x0DA1D4`→`0x32E30`, `0x0DA1E4`→`0x32E40` NRC 0x7F stubok; `0x0DA1D8`/`0x0DA1E8` üres; `0x0DA1F4`→`0x32E50` 4096 B-os váz (`cmpui r0,#4096`, `lst:35735`).
- HPI block-read `0x4F424` / `0x4F3EC` paraméterezése (r4=0x100000, r5=dst, r6=DSP src, r7=len) és hívási minta `lst:117156/117177`; HPI ablak `0x00100000`.
- DRI sáv `0x81983C`, 0x4000 B, M32R RAM, közvetlenül olvasható (`lst:111711`, `lst:160942+`).
- Szabad flash `0x1013C–0x101FF` (196 B all-0xFF, bináris-igazolva); 4-rétegű EXE CRC újrazárás kötelező.
- Referencia-repó: `patch_exe_integrity.py` reseal, `m32r-tools` asm/disasm, UCDS DID/ISO-TP példa, működő `0x36` reflash bizonyíték.

**Még nyers bináris / további disassembly kell:**
1. A pontos **slot↔SID↔rekord lánc**: mi írja `0x808F8A`-t (a `0x37060`-as függvény pontos index-logikája: `lst:39960–39970`), és így melyik rekord a `0x36` tényleges dispatch célja — ehhez a `0xD9FA8`-tábla teljes, slot szerint rendezett kiolvasása a nyers binárisból (file off `0xC9FA8`).
2. A **DSP DDR2 CCDC képkocka címe** (a `752×480` frame buffer a BE oldalon; kiindulás: `IPMA_dsp_application.md` TSK_ccdc/VPFE lánc, `F1FT-14F397-BE.dsp_inflated.bin`).
3. Nagyobb szabad kódterület keresése a `0x10200..0xF4E30` között (all-`0xFF` futások) a 196 B-nál nagyobb handlerhez — nyers bináris scan.
4. A válasz-puffer (TX buffer) címe és az ISO-TP réteg helye az M32R-en (a `0x372F8` lezáró és a CAN TX út), hogy az emulátorban assertálhassuk a kiküldött bájtokat.
5. HPI regisztermodell az emulátorba (`mem.rs`-be HPIA `base+8` / HPID `base+0x14` auto-increment).

## 8. Javasolt első implementációs lépés

**Emulátoros „DRI-sáv grabber" prototípus kód-modosítás nélkül:** új `m32r_emu` parancs (`sim-uds-upload`), ami betölti a stock EXE-t, feltölti a `0x81983C` sávot mintával, meghívja a meglévő `0x35`-dispatch utat a `0x36` üres slotjára egy **emulátor-oldali** (nem flash-írt) handlerrel, és assertálja: `0x35` → 4096 B maxBlockLength, `0x36(N)` blokkok == DRI tartalom, `0x37` → pozitív válasz. Ez bizonyítja a teljes UDS/ISO-TP adatutat és a blokk-logikát még egyetlen flash-bájt módosítása előtt; ezután következik a valódi handler a `0x1013C–0x101FF` trampolin + stub-környéki helyre, `patch_exe_integrity.py reseal()`-lel, majd jármű/emulátor vegyes teszt.
