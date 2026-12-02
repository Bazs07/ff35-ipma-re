# 04 — DM6437 hardver-headroom: mi használatlan a DSP-n, és mire lehetne használni

**Dátum:** 2026-11-30 · **Státusz:** 100% statikus kutatás — semmi nem lett flashelve, egyetlen meglévő fájl sem módosult.
**Scope:** TI TMS320DM6437 (a `F1FT-14F397-BE` DSP képében) periféria-kihasználtsága, VPBE/VENC állapota, számítási/memória/flash headroom, kimenő adatutak, és rangsorolt „hasznosítsuk az üres hardvert” ötletek. Az MT9V024 szenzorregisztereket egy külön ág tárgyalja — itt nem szerepelnek.
**Források:** `tools/dsp/dsp_full.dis` (604k sor), `tools/dsp/refs.tsv`, `firmware/stock/extracted/F1FT-14F397-BE.dsp_inflated.bin`, `F1FT-14F397-BE.block00.0x00200000.bin`, `F1FT-14F397-AG.block00.0x00010000.bin`, `firmware/stock/extracted/*.manifest.json`, `_github_staging/PSMC/analysis/ipma_fl_m32r.lst`, valamint a repo már igazolt doksija: [`docs/IPMA_BIBLE.md`](../../IPMA_BIBLE.md), [`docs/architecture/dsp_dm6437_architecture.md`](../../architecture/dsp_dm6437_architecture.md), [`docs/dsp/WS1_bios_memmap.md`](../../dsp/WS1_bios_memmap.md), [`docs/dsp/WS3_UART_VPBE.md`](../../dsp/WS3_UART_VPBE.md), [`docs/dsp/WS3_video_diag.md`](../../dsp/WS3_video_diag.md), [`docs/dsp/WS3_MEAS_ASP_McASP.md`](../../dsp/WS3_MEAS_ASP_McASP.md), [`docs/dsp/WS7_DEEP_PIPELINE_AND_HPI_MAP.md`](../../dsp/WS7_DEEP_PIPELINE_AND_HPI_MAP.md), [`docs/re/dsp_video_edma_canny_actl.md`](../../re/dsp_video_edma_canny_actl.md), [`docs/re/m32r_rtos_hw_sbl_stage1.md`](../../re/m32r_rtos_hw_sbl_stage1.md), [`docs/re/dsp_tsr_pca_qda_uart_meas.md`](../../re/dsp_tsr_pca_qda_uart_meas.md), [`docs/re/m32r_xcp_meas_debug.md`](../../re/m32r_xcp_meas_debug.md), [`docs/m32r/raw_frame_grabber.md`](../../m32r/raw_frame_grabber.md).
**Jelölések:** `[VERIFIED]` = közvetlen bizonyíték, cím megadva · `[DATASHEET]` = TI DM6437 adatlap (SPRS345D) alapján · `[HYPOTHESIS]` = statikusan nem bizonyítható, csak következtetés.

---

## 1. DM6437 periféria-kihasználtsági térkép (Kérdés 1)

A teljes `dsp_full.dis` + `refs.tsv` + nyers adatszekciók átnézése a `0x01C00000..0x01D1FFFF` periféria-tartományra (MVKH/MVK párok és K-hivatkozások szerint; a saját ellenőrzésem: `MVKH 0x1c70000`×14, `0x1c60000`×10, `0x1c40000`×7, `0x1c20000`×2, `0x1c00000`×1, `0x1cf70000`×1 = 0x01CFC580 konstans, `0x1d01000` 29 K-ref; semmi más `0x01C/0x01D` prefixed konstans nincs a kódban).

| Periféria | Báziscím | Használt? | Melyik kód / funkció |
|---|---|---|---|
| **EDMA3 CC0 + TC0/1/2** | `0x01C00000`, TC `0x01C10000/0x01C10400/0x01C10800` | **Igen, de alig** | Konfig struktúra `0x80A520B8..C0` = {CC, TC0, TC1, TC2} [VERIFIED, WS1 §7.4]; 64 DMA csatorna / 8 QDMA / 64 TCC / 128 PaRAM [VERIFIED `0x80A52098`]. Bring-up `0x811F8FA0→0x811F9024` [VERIFIED]; megszakítások event 36/37/38+ [VERIFIED `0x811F90EC..`]. Csak **2 csatorna** foglalt (kérés-kód `1002`/`1004` = „any free channel”) az ROI-másoláshoz: `0x811F8D4C` [VERIFIED]. A CCDC-nek saját DMA-ja van, nem EDMA3. IDMA ch1: `0x01820100/0x01820108` [VERIFIED, WS1 §7.3]. |
| **VPFE / CCDC** | `0x01C70400` | **Igen** | `TSK_ccdc` `0x811C9F08`, driver `0x811D2340..0x811D2BC0`, konfig `0x811D19C0`, `SDR_ADDR = 0x01C7042C` [VERIFIED, WS3/WS7]. 752×480, 10-bit raw, 16 bit/px, 7 puffer. |
| **VPBE (VENC + OSD + VPBE PCR)** | VENC `0x01C72400`, OSD `0x01C72600`, PCR `0x01C72784` | **Driver igen, aktív kimenet NEM** | DEV objektum `/VPBE` `0x800000AC`, fxn-tábla `0x80A56774` [VERIFIED, WS3 Part B]; VENC+DAC órajel engedélyezve: `VPSS_CLKCTL 0x01C40044 = 0x18` (`0x811ea564`) [VERIFIED]; `DACSEL (0x01C724C4) = 0` (`0x811ea600`) [VERIFIED]; bekapcsoló ág `VMOD |= 3` (`0x811eab60`) létezik, de **nincs `GIO_create("/VPBE")` hívás** és a VPBE task üres stub (`0x811EAB78 = BNOP`) [VERIFIED, WS3 B3/B4]. Részletesen lásd §2. |
| **HPI (host interfész)** | DSP-oldal `0x01C67800` blokk, `HPICTL = 0x01C67830`; M32R-oldal ablak `0x00100000` | **Igen** | `HPICTL.DSPINT = 4` írás `0x811F4CA8`-ból [VERIFIED]; M32R: HPIA `+0x08`, HPID read `+0x14`, write `+0x1C` [VERIFIED `0x4F3EC/0x4F424/0x4F4F0`]. HPI16 [DATASHEET]. |
| **GPIO** | `0x01C67000` blokk | **Igen** | `0x01C67018/0x01C67018+4` = GPIO15 (külső SPI flash CS) [VERIFIED, WS7 §3.1]; `0x01C67064` bit 28 = UART heartbeat minden 16. csomagnál [VERIFIED, WS3 A5]; `0x01C67068` BIOS init közben (`0x81200340`) [VERIFIED]; `0x01C60704` diagnosztikai toggle a `TSK_ccdc` ciklusban (`0x811ca9b8..0x811caad4`) [VERIFIED írás, jelentése HYPOTHESIS]. |
| **UART0 / UART1** | `0x01C20000` / `0x01C20400` | **Igen** | Mini-driver `0x811F29xx..0x811F2Dxx` (mindkét bázis választható flag alapján, `0x811f2bd8/0x811f2c0c`) [VERIFIED]; taskok `TSK_UART_TX 0x811EE390` / `TSK_UART_RX 0x811EE808` [VERIFIED cinit]; **115200 8N1, 27 MHz órajel** [VERIFIED konfig `0x80A56460`/`0x8110FF80`, osztó írása `0x811f2a8c/0x811f2a9a`, pontos osztó HYPOTHESIS]. **UART2 `0x01C20800`: soha nem hivatkozott** [VERIFIED, WS3_video_diag:158 + saját grep: 0 találat]. |
| **Timer0** | `0x01C21400` | **Igen** | DSP/BIOS tick, megszakítás vektor 14 [VERIFIED: programozás `0x81220138/0x81220150`, `IER` bit14 `0x81220144`, WS1 §7]. Timer1 `0x01C21800` és watchdog `0x01C21C00`: **nem használt** [VERIFIED, nincs hivatkozás]. |
| **I2C** | `0x01C21000/0x01C22000` régió | **NEM** | Nulla hivatkozás a teljes `0x01C00000..0x01D1FFFF` tartományban [VERIFIED, WS7 §3.1 audit + saját grep: `0x1c21000/0x1c22000` 0 találat]. A szenzor I2C-je (`0x98/0x99`) kizárólag az M32R-en él (`0x4DFB8`) [VERIFIED, IPMA_BIBLE §2.1]. |
| **McBSP0 (+GPIO15)** | `0x01D00000` | **Igen (egyszer, bootkor)** | JEDEC SPI NOR driver bit-bangeléssel (`0xAB` RES, `0x05` RDSR, `0x9F` RDID, `0x0B` Fast Read), hívva `0x811FA540`-ből [VERIFIED, WS7 §3.1]. Ez a külső SPI flash (M25P-család) [VERIFIED, m32r_rtos_hw_sbl_stage1 §5.4]. McBSP1: **nem használt** [VERIFIED]. Megjegyzés: a DM6437-nek nincs dedikált SPI perifériája [DATASHEET] — ezért bit-bangel a firmware. |
| **McASP0** | `0x01D01000` (29 K-ref) | **Igen, de csak strobe** | MEAS_ASP: PINMUX1 `0x01C40004` SPBK1=10b → AXR0[0] TX 1 serializer [VERIFIED `0x811e0902`]; `XFMT/ACLKXCTL/XTDM` soha nincs írva [VERIFIED negatívum, WS3_video_diag:121]; `XBUF0 = 0x01D01200` átadva a MEAS regisztrátornak [VERIFIED `0x811e0e6c..90`], de CPU store XBUF0-ba nem található [VERIFIED negatívum]. McASP1/2: nincs a chiten (1 db McASP) [DATASHEET]. |
| **EMAC / MDIO** | `0x01C80000` régió | **NEM** | Nincs `0x01C8xxxx` hivatkozás [VERIFIED, saját grep]. |
| **VLYNQ / PCI** | chipen van, pin-muxolt pár | **NEM** | Nincs hivatkozás [VERIFIED, grep]; jelenlét [DATASHEET]. |
| **USB / PWM** | — | **Nincs a chapen** | [DATASHEET — a DM6437 perifériakészletében nincs USB és nincs PWM]. |
| **DDR2 EMIF** | konfiguráció `0x20000000` régió; SDRAM `0x80000000..0x82000000` (32 MB) | **Igen** | `PBBPR 0x20000020 = 0x20` írás `0x81200328`-nál [VERIFIED, WS1 §7]; további `0x20001412` hivatkozás `0x81219D2C`-nél [VERIFIED refs.tsv]; 32 MB DDR2 `0x80000000..0x81FFFFFF` [VERIFIED, IPMA_BIBLE §2.1]. |
| **System module** | `0x01C40000` régió | **Igen** | PINMUX0 `0x01C40000` boot-scan olvasás `0x811e9804/0x811e9830` [VERIFIED]; PINMUX1 írás McASP-hoz [VERIFIED]; `VPSS_CLKCTL 0x01C40044` [VERIFIED]; `VDD3P3V_PWDN 0x01C40048` [VERIFIED]; PSC `0x01C41000+` (`PTCMD 0x01C41120`, `MDSTAT 0x01C4186C`, `MDCTL 0x01C41A6C` — csak a Timer0 power domain kapcsolása) [VERIFIED, WS1 §7]; boot entry reg `0x01C40008`, M32R írja HPI-n át (`0x388001<<3`, `0x90C4C`) [VERIFIED, m32r_rtos_hw_sbl_stage1 §6.2]. |
| **PLL1 / PLL2** | `0x01C40800` / `0x01C40C00` | **NEM (egyik képben sem)** | Nincs `0x01C408xx/0x01C40Cxx` hivatkozás sem a DSP appban [VERIFIED, WS3 A7], sem az M32R `ipma_fl_m32r.lst`-ben [VERIFIED, grep]. Az órajel tehát az applikáció képeken kívül áll be (boot strapping / stage-1 loader) [HYPOTHESIS]. DM6437Q: 600 MHz, 4800 MIPS [DATASHEET]. |
| **Cache/L2 megamodule** | `0x01840000` (L2CFG), `0x01840020` (L1PCFG), `0x01840040` (L1DCFG), `0x01844000/10/18` (L2WBAR/WIBAR/IBAR), `0x01848000` (MAR) | **Igen (konfig)** | L1PCFG=3 (16 KB L1P), L1DCFG=7 (32 KB L1D), L2CFG=2 (64 KB cache + 64 KB SRAM), MAR128..159=1 → teljes DDR2 cache-elhető [VERIFIED, WS1 §7.2, `0x8121c388..0x8121c508`]. |
| **RTDX/JTAG** | megszakítás vektor 11/12 | Igen (debug) | [VERIFIED, WS1 §3]. |

**Összefoglaló:** a DM6437 perifériáinak nagyobbik fele érintetlen: EMAC, VLYNQ/PCI, I2C, UART2, Timer1, watchdog, McBSP1, a 64 EDMA3 csatornából 62, PLL-regiszterek. Aktív: CCDC (VPFE), EDMA3 (2 csatorna), HPI, GPIO (kevés bit), UART0/1, Timer0, McBSP0 (SPI flash bit-bang), McASP0 (strobe), VPBE (driver betöltve, kimenet inaktív), DDR2 EMIF, system/PSC/cache.

---

## 2. VPBE / VENC: konfigurálva van, aktív videókimenet nincs (Kérdés 2)

**Állapot [VERIFIED, WS3_UART_VPBE Part B]:**
- A driver nem csak power-down stub: bekapcsolja a VENC és DAC órajeleket (`VPSS_CLKCTL 0x01C40044 = 0x18`, `0x811ea564`), írja az OSD ablakregisztereket és a VENC regisztereket, köztük `DACSEL = 0` (`0x811ea600`), és van bekapcsoló (`VMOD |= 3`, `0x811eab60`) és kikapcsoló (`VMOD &= ~3`, `0x811ea7c0`) ága is.
- De: **nincs `GIO_create("/VPBE")` hívási hely** [VERIFIED refs], a VPBE „task” üres stub (`0x811EAB78`), és az OSD ablakcímek kis konstansokkal (150/34) íródnak, nem DDR2 framebuffer-címekkel (`0x811ea5a4/0x811ea5aa`) → ez a kód **nem állít be valódi képet a DDR2-ben**, csak debug/blank kimenetnek felel meg [HYPOTHESIS]. A host `0x2008` üzenetei egy VPBE paraméter-struktúrát (`0x80A55418`) töltenek (`0x811EAB80` ← `0x811F5704`) [VERIFIED call chain], de hogy ez VMOD-ot végül beírja-e, statikusan nem követhető [HYPOTHESIS — WS3 B4 „UNRESOLVED”].

**Mit kellene tenni valódi videókimenethez (kamera kép vagy debug overlay):**
1. Egy DDR2 puffert kell adni a VENC/OSD ablakoknak (pl. `VIDWIN0ADR`/`OSDWIN0ADR` → szabad tartomány `0x80A70000+` vagy `0x80B00000`, teljes kép `752×480×2 = 721 920 B`, félmagas ablak már 361 KB) [VERIFIED szabad tartomány, WS7 §4.1; méret VERIFIED `0xB0400`/kép].
2. VENC mód konfigurálása: digitális kimenet (VMOD/VIDCTL, 8/10-bit YCbCr/RGB a VD/YC lábakon) vagy analóg kompozit/S-video a beépített DAC-okon át (`DACSEL ≠ 0`) [DATASHEET — VENC módok].
3. PINMUX beállítás a video-out lábakra (a boot-scan csak olvassa a PINMUX0-t `0x811e9804`-nál [VERIFIED]; a VENC lábak muxolása PINMUX-ból állítható [DATASHEET]).
4. Bekapcsolás `VMOD |= 3` + `VPBE PCR` (`0x811eab60/0x811ea568` minták alapján) [VERIFIED minta].

**Becsült ráfordítás:** az új kód kicsi — a meglévő VPBE driver függvények (`0x811EA3C0..0x811EAB78`, pár KB) már a képen vannak, egy minimális bring-up task (30-60 VENC/OSD regiszter írása + egy EDMA/CPU másoló a CCDC pufferből a VPBE pufferbe) bőven belefér 1 KB-ba a code cave-ben (`0x81221200..`) [HYPOTHESIS becslés; cave méret VERIFIED]. DDR oldal: 722 KB a 3,59 MB szabad DDR2-ből [VERIFIED]. **Fontos korlát:** hogy a VENC/VD/DAC lábak egyáltalán ki vannak-e vezetve a CSF2F0 NYÁK-on (csatlakozóra vagy tesztpontra), a firmware-ből NEM derül ki [HYPOTHESIS] — ezt kell először hardveren ellenőrizni (folytonosság-mérés, boot PINMUX állapot). Lehetséges pin-konfliktus is a VPFE/CCDC vagy GPIO lábakkal [DATASHEET pinmux táblázat].

---

## 3. Számítási, memória- és flash headroom (Kérdés 3)

### 3.1 Órajel és képkocka-keret
- CPU: DM6437Q, 600 MHz, 8 utasítás/ciklus → 4800 MIPS [DATASHEET]. A PLL1/PLL2 regisztereket egyik firmware-kép sem írja [VERIFIED, §1], ezért a tényleges órajel beállítása az appképeken kívül történik [HYPOTHESIS: boot strapping]; a 600 MHz-et munkahipotézisként vesszük [DATASHEET minősítés].
- Szenzor: ~33,2 fps → **30,1 ms/képkocka** [VERIFIED, IPMA_BIBLE §2.1]. A vision feladat ciklusa **66 ms (15 Hz)** — heartbeat `{frame_ts, period_ms=66, valid=1}` `0x811BDCC0`-nál [VERIFIED, WS6 §].
- Keret 600 MHz-en: 30,1 ms × 600 MHz = **~18,1 M ciklus** szenzor-képkockánként; 66,7 ms × 600 MHz = **~40 M ciklus** vision-ciklusonként. A ténylegesen elfogyasztott ciklus statikusan nem mérhető [HYPOTHESIS]; közvetett jelek: a pipeline a 66 ms-os ciklusba belefér (heartbeat valid=1 [VERIFIED]), van frame-drop watchdog (`0x80E` hibakód) és a `TSK_MON` 10 monitor-ciklusonként L2 CPU-öntesztet futtat [VERIFIED, IPMA_BIBLE §5.1] — tehát a rendszer nem állandóan 100%-on megy [HYPOTHESIS].

### 3.2 DDR2 (32 MB) és L1/L2
| Régió | Méret | Állapot |
|---|---:|---|
| `0x80000E00..0x804D2A00` | 4,82 MB | 7 CCDC képkocka-puffer (721 920 B/kép) [VERIFIED] |
| `0x804D2A18..0x80A6A49F` | ~6 MB | algoritmus-példányok, lane context `0x8081F298`, staging, LOG, BIOS heap stb. [VERIFIED, WS1 §4-5] |
| `0x80A6A4A0..0x80DFFFFF` | **3,59 MB szabad** | nincs kód/adat hivatkozás [VERIFIED, WS1 §5, WS7 §4.1] |
| `0x80E00000..0x80F00000` | 1 MB | BIOS heap [VERIFIED] |
| `0x80F2B744..0x80FFFFFF` | **~850 KB szabad** | [VERIFIED, WS7 §4.1] |
| `0x81000000..0x81110207` | 1,05 MB | `.const` (Sec 15: PCA bankok, táblák) — futásidejű írás TILOS (CODE SEG CRC `0x810`) [VERIFIED, WS1 §5] |
| `0x81110220..0x81221200` | ~1,07 MB | kód (Sec 9 `.text` 986 KB) [VERIFIED] |
| `0x81221200..0x82000000` | **~14 MB szabad, 0 hivatkozás** | **biztonságos code cave / új szekció helye** [VERIFIED, WS7 §4.1] |

- Teljes DDR2 cache-elhető (MAR128..159 = 1) [VERIFIED, WS1 §7.2]. L2: 128 KB = 64 KB cache + 64 KB SRAM (L2CFG=2) [VERIFIED `0x8121c4ba`]; szabad L2 SRAM `0x10809000..0x1080FFFF` = **28 KB** [VERIFIED, WS7 §4.1]. L1P 16 KB, L1D 32 KB — tisztán cache, nincs L1 SRAM [VERIFIED `0x8121c4b4/c6`].
- **Összesen ~18,4 MB szabad DDR2 a 32 MB-ból** [VERIFIED tartományok összege].

### 3.3 Flash / képtér
- **DSP képe** külső SPI flash-en (M25P-család [VERIFIED, m32r_rtos_hw_sbl_stage1 §5.4]), logikai cím `0x200000`, VBF erase `{0x00200000, 0x0017707c}` [VERIFIED manifest]. A stage-1 loader hard cap-eket ellenőriz: `comp_len+0x20 ≤ 0x200000` (`0x81c06408 CMPLTU`) és `uncomp_len ≤ 0x600000` (`0x81c0641a`) [VERIFIED, WS2]. → tömörített slack a cap-ig: `0x200000 − 0x17707C − 0x20 = 0x87F64 ≈ 545 KiB` [VERIFIED számítás]; inflált slack: `0x600000 − 0x224400 ≈ 3,86 MB`. A tényleges fizikai flash-méret a firmware-ből nem olvasható ki (a legnagyobb SBL konstans `0x200000` határ) [HYPOTHESIS: legalább 4 MB-os chip]. A zlib level-9 wbits=11 ugyanarra a tartalomra 74 560 B-tal kisebb a gyárinál [VERIFIED, architecture §2]. **Belső padding:** a három nagy binárisban (`dsp_inflated`, BE block00, AG block00) egyetlen ≥2 KB-os `0xFF`/`0x00` futás sincs — a képek tömören csomagoltak [VERIFIED, saját bájt-szkennelés]. A használható kódhely tehát a code cave `0x81221200..0x813FFFFF` = **1 961 472 B (~1,87 MB)** [VERIFIED, WS7 §4.1] — nagyjából az egész app `.text` (986 KB) kétszerese.
- **M32R belső flash** 1 MB (`0x0..0xFFFFF`), app blokk `0x10000..0xF4E38` (erase `0xE4E38`) [VERIFIED manifest + SBL blokk-tábla]. Szabad: `0xF4E38..0xFFFFF` = **45 512 B** [VERIFIED számítás], továbbá kis holtkód-barlangok: `0x32E40` (108 B), `0x8BFF8..0x8C17F` (392 B), `0x1013C..0x101FF` (196 B) [VERIFIED, raw_frame_grabber.md]. A stage-1 loader blob `0xEC40C..0xF4E17` az AG képen belül [VERIFIED].
- **Becsült új feldolgozás, ami belefér:** ~1,87 MB új DSP kód/adat a code cave-ben (loader által betölthető, `0x81400000` alatt kell maradni [VERIFIED WS2]), ami tömörítve kb. 545 KiB flash-slacket fogyaszt a `0x200000`-es cap alatt [HYPOTHESIS az arányra]; RAM-ban 18,4 MB szabad puffer; M32R-oldalon ~45 KB flash + barlangok. Ez gyakorlatilag korlátlan mennyiségű új vision-funkciónak felel meg a jelenlegi ~1 MB-os app mellett.

---

## 4. Meglévő kimenő adatutak a modulból (Kérdés 4)

| Út | Mechanizmus | Sávszélesség | Megjegyzés |
|---|---|---|---|
| **HPI (M32R ↔ DSP)** | M32R ablak `0x00100000`: HPIA `+0x08`, HPID read `+0x14`, write `+0x1C`, blokk rutinok `0x4F3EC/0x4F424/0x4F4F0` [VERIFIED]; DSP-oldal `HPICTL 0x01C67830` DSPINT=4 [VERIFIED]; üzenetgyűrűk 4×`0x80` B `0x800000D0` + L2 fejléc `0x10800000` [VERIFIED] | HPI16 [DATASHEET]; teljes kép 721 920 B = 180 480 szó, emulátorban 32 ms alatt [VERIFIED emu]; hardveren [HYPOTHESIS] ≥ 10 MB/s → képkocka töredéke alatt átolvasható. Üzenetszinten: `0x2010` = 1180 B/képkocka DSP→host, `0x2008` = 0x2DC B host→DSP [VERIFIED] | Ez a fő „brute force” export út; a meglévő frame grabber is ezt használja |
| **UART0 (és UART1)** | `0x01C20000`, driver `0x811F29xx..2Dxx`, taskok `0x811EE390/0x811EE808` bootkor létrejönnek [VERIFIED]; **115200 8N1** 27 MHz-ről [VERIFIED]; TX = log (boot „Checksum of CODE SEG”, hibastringek) [VERIFIED]; RX = `0xADC0C11A` bináris framing, **parancs-diszpécser nélkül** (státusz/számláló link) [VERIFIED, dsp_tsr_pca_qda_uart_meas §5.2]; GPIO bit28 heartbeat [VERIFIED] | **11,52 kB/s** → teljes kép 721 920 B ≈ **63 s** [VERIFIED, WS3_video_diag:174]. Gyártásban aktív log csatornaként (eseményvezérelt), de adatfolyamnak lassú [HYPOTHESIS]. Fizikai láb elérhetősége NYÁK-on nyitott [HYPOTHESIS, WS3 A7] | Jó debug overlay/ROI-sáv exportra (pl. 752×60 sáv = ~90 kB ≈ 8 s), teljes képhez nem |
| **XCP DAQ CAN-on (`0x63E`/`0x63F`)** | bootkor feltétel nélkül init `0x000CF460` [VERIFIED]; 39 PID [VERIFIED]; `ProtectionStatus=0x1D`, de `SET_MTA`/`UPLOAD`/`SHORT_UPLOAD`/`BUILD_CHECKSUM` ellenőrizetlen [VERIFIED]; DAQ: 2 event csatorna, csak a `HighRateEvent10ms` aktív [VERIFIED]; 256 B dinamikus pool `0x82F512..0x82F611` → max ~47 ODT bejegyzés [VERIFIED képlet]; MAX_CTO/DTO=8 [VERIFIED] | DAQ DTO: ≤7 B payload / 10 ms event → **~700 B/s ≈ 5,6 kbit/s** [HYPOTHESIS számtan]; bulk UPLOAD block mód (BS=8) 500 kbps HS-CAN-en ~4-6 kB/s gyakorlatban [HYPOTHESIS]; buszplafon 500 kbps | Kényelmes élő telemetria bármely M32R RAM-változóról (és HPI-n át DSP adatról is, ha M32R közvetít) |
| **FRAMEGRABBER.VBF (már megépített mod)** | AG képet patcheli: UDS `0x35/0x36/0x37` slotok átirányítása (`0x032E40` + `0x08BFF8`) → M32R a gyári HPI blokk-olvasóval (`0x4F3EC`) olvassa a DSP DDR2 képkockát és ISO-TP-n (`0x706`/`0x70E`) küldi ki, **156 B/blokk** (a 160 B-os CANdesc puffer miatt) [VERIFIED, raw_frame_grabber.md] | 721 920 B = 4 628 blokk [VERIFIED]; 500 kbps CAN-en gyakorlatilag ~2-3 perc teljes kép [HYPOTHESIS] | Kész, emulálva 26/26 PASS; ez a „hogyan jön ki kép a modulból” bizonyított minta |
| **M32R MEAS / SIO1 (MTS)** | `MEASFreezeData 0x00083088`, SIO1 TX `0x0082F512`-től függetlenül `0x8326C/0x83360`, ~**4 Mbps**, 29,7 ms/frame keret [VERIFIED]; **NVM Blk 38 default 0 → productionben LETILTVA** [VERIFIED, m32r_xcp_meas_debug §2] | 4 Mbps elméletben, 0 a gyakorlatban gyári NVM-mel | Bekapcsolható NVM-mel; külső MTS vevő kellene hozzá [HYPOTHESIS elérhetőség] |
| **DSP McASP0 (MTS strobe)** | `0x01D01000`, PINMUX1 SPBK1=10, 1 serializer TX; `XFMT/XTDM` soha nincs írva → **órajel/strobe csak, adatfolyam nincs** [VERIFIED negatívumok, WS3_video_diag:121-122]; L2 MEAS gyűrűk `0x10800200..0x10804A00` (6×3 KB) [VERIFIED] | nem számolható ki [VERIFIED konfiguráció, HYPOTHESIS szerep] | Asztali/bontott modulon lehet MTS tesztpont; production autóban valószínűleg semmi sincs rákötve [HYPOTHESIS] |

---

## 5. Rangsorolt „hasznosítsuk az üres hardvert” ötletek (Kérdés 5)

| # | Ötlet | Hol él meg | Erőforrás-igény | Erőfeszítés | Kockázat | Mit kell először ellenőrizni valódi hardveren |
|---|---|---|---|---|---|---|
| 1 | **Extra vision-funkció szabad ciklusokban a DSP-n** (pl. útpadka-fallback, új detektor) — code cave `0x81221200..0x813FFFFF`, hook minta `0x811E5EB8 → 0x81221200`, `cl6x` lánc bizonyított | DSP BE kép | ~1,87 MB kódhely [VERIFIED], 18,4 MB RAM [VERIFIED], 40 M ciklus/66 ms keret [DATASHEET+HYPOTHESIS] | Közepes (C kód + reseal; a reseal lánc és a self-referencing CODE SEG CRC miatt nem kell külön CRC-t számolni [VERIFIED WS2]) | Alacsony-közepes (boot stabilitás) | T3.0 smoke boot; HPI RAM-dump a szabad tartományokról; `0x810`/`0x80E` hibakódok figyelése |
| 2 | **Képkocka/vision-adat export HPI-n át** (FRAMEGRABBER.VBF már kész erre UDS-en) | M32R AG + DSP BE (csak olvasás) | 721 920 B/kép HPI-n [VERIFIED struktúra] | Alacsony (kész és emulálva 26/26) | Alacsony | Valódi HPI throughput; tear-free pinning (`pkt[11]` refcount) [VERIFIED WS7 §2.1]; ISO-TP időzítés CAN-on |
| 3 | **DSP belső telemetria → M32R → XCP DAQ** (új üzenet a HPI gyűrűn, vagy a MEAS L2 gyűrűk HPI-s olvasása; kimenet XCP `0x63E`-n) | DSP + M32R | `0x2010` tele van (0 szabad bájt [VERIFIED]) → új msg ID vagy L2 gyűrű kell; DAQ ~700 B/s [HYPOTHESIS] | Közepes | Alacsony | XCP DAQ pool 256 B korlát [VERIFIED]; 10 ms event csak [VERIFIED] |
| 4 | **UART0 debug/ROI stream** (meglévő driver + taskok újrahasználata) | DSP BE | 11,52 kB/s [VERIFIED] → csak leskálázott sáv/ROI (~8 s/sáv) | Alacsony | Alacsony | Van-e UART0 tesztpont a NYÁK-on; boot logok láthatók-e [HYPOTHESIS] |
| 5 | **VPBE/VENC debug videókimenet** (kamera kép vagy overlay kompozit/DAC kimenetre) | DSP BE (+esetleg pinmux) | <1 KB új kód [HYPOTHESIS] + 722 KB DDR2 puffer [VERIFIED hely] | Közepes-magas (VENC konfig + pinmux + framebuffer másolás) | **Magas**: a VENC/VD/DAC lábak NYÁK-ra vitele ismeretlen [HYPOTHESIS]; ütközhet a CCDC/GPIO lábakkal [DATASHEET] | Folytonosság a VENC lábak és bármely csatlakozó/tesztpont között; boot PINMUX állapot; DAC jelenléte a NYÁK-on |
| 6 | **EMAC** használata | — | — | Magas | Magas (kameramodulon szinte biztosan nincs magnetics/csatlakozó [HYPOTHESIS]) | csak ha forrszem/tesztpont található a NYÁK-on |
| 7 | **Maradék McBSP1 / I2C / Timer1** kiegészítő perifériaként | DSP BE | — | Alacsony önmagában | Alacsony, de értékük csak NYÁK-moddal együtt van (külső eszköz híján nincs kimenet) [HYPOTHESIS] | szabad lábak a NYÁK-on |

**Általános hardveres előfeltételek (mindegyikhez):** (a) a DSP táp/PLL tényleges állapota élő modulon (PLL regisztereket egyik kép sem írja [VERIFIED]); (b) a szabad DDR2/L2 tartományok futásidejű érintetlensége HPI RAM-dump-pal [VERIFIED statikusan, élőben ellenőrizendő]; (c) UART0/VENC/McASP lábak fizikai elérhetősége a CSF2F0 NYÁK-on — ezek tisztán hardveres kérdések, firmware-ből nem válaszolhatók [HYPOTHESIS].

---

## 6. Forrásjegyzék (ellenőrizhető állításokhoz)

- Periféria-audit és báziscímek: [`docs/dsp/WS7_DEEP_PIPELINE_AND_HPI_MAP.md`](../../dsp/WS7_DEEP_PIPELINE_AND_HPI_MAP.md) §3.1; [`docs/dsp/WS3_UART_VPBE.md`](../../dsp/WS3_UART_VPBE.md) Part A/B; [`docs/dsp/WS3_video_diag.md`](../../dsp/WS3_video_diag.md) §McASP/UART; saját grep: `tools/dsp/dsp_full.dis` MVKH-szkennelés (`0x1c70000`×14, `0x1c60000`×10, `0x1c40000`×7, `0x1c20000`×2, `0x1c00000`×1) és `refs.tsv` (`0x01D01000`×29).
- Cache/L2/PSC/Timer0 bring-up: [`docs/dsp/WS1_bios_memmap.md`](../../dsp/WS1_bios_memmap.md) §7 (`0x8121c388..0x8121c508`, `0x81220138..0x81220194`, `0x81200328`).
- EDMA3: [`docs/dsp/WS1_bios_memmap.md`](../../dsp/WS1_bios_memmap.md) §7.4 (`0x80A52098`, `0x80A520B8`, `0x811F8D4C`); [`docs/re/dsp_video_edma_canny_actl.md`](../../re/dsp_video_edma_canny_actl.md) §2.
- Memóriatérkép / szabad tartományok: [`docs/dsp/WS1_bios_memmap.md`](../../dsp/WS1_bios_memmap.md) §4-6; [`docs/dsp/WS7_DEEP_PIPELINE_AND_HPI_MAP.md`](../../dsp/WS7_DEEP_PIPELINE_AND_HPI_MAP.md) §2.1, §4.1 (CCDC gyűrű `0x80000E00+7×0xB0400`, FIFO `0x80000100`, code cave `0x81221200..0x813FFFFF`).
- Flash cap-ek és integritás: [`docs/dsp/WS2_integrity.md`](../../dsp/WS2_integrity.md) (`0x81c06408`, `0x81c0641a`, wbits=11); manifestok: `firmware/stock/extracted/F1FT-14F397-BE.manifest.json` (erase `{0x200000, 0x17707c}`), `F1FT-14F397-AG.manifest.json` (erase `{0x10000, 0xE4E38}`); padding-szkennelés: saját `od|awk` futás a három binárison (nincs ≥2 KB-os üres futás).
- HPI / boot / SBL / külső SPI flash: [`docs/re/m32r_rtos_hw_sbl_stage1.md`](../../re/m32r_rtos_hw_sbl_stage1.md) §5-6 (`0x8204D4`, `0x90C4C`, `0x90CA0`, `0x4F3EC/0x4F424/0x4F4F0`, M25P, `0x01C40008`); [`docs/m32r/raw_frame_grabber.md`](../../m32r/raw_frame_grabber.md) §3.
- UART0 protokoll/ráta: [`docs/re/dsp_tsr_pca_qda_uart_meas.md`](../../re/dsp_tsr_pca_qda_uart_meas.md) §5; [`docs/dsp/WS3_UART_VPBE.md`](../../dsp/WS3_UART_VPBE.md) A4-A6; 63 s/kép: [`docs/dsp/WS3_video_diag.md`](../../dsp/WS3_video_diag.md) §UART táblázat.
- XCP/DAQ: [`docs/re/m32r_xcp_meas_debug.md`](../../re/m32r_xcp_meas_debug.md) §1 (`0x000CF460`, 39 PID, `0x82F512` 256 B pool, `HighRateEvent10ms`, `ProtectionStatus=0x1D`, ellenőrizetlen UPLOAD/SET_MTA), §2 (SIO1 ~4 Mbps, NVM Blk 38 = 0).
- Frame grabber: [`docs/m32r/raw_frame_grabber.md`](../../m32r/raw_frame_grabber.md) (156 B/blokk, 4 628 blokk, 721 920 B, `0x4F3EC`).
- Datasheet tények (600 MHz/4800 MIPS, HPI16, 1 McASP, 2 McBSP, VPFE+VPBE, VENC módok, nincs USB/PWM/SPI periféria, pinmux): TI SPRS345D / ti.com product page — [DATASHEET].
