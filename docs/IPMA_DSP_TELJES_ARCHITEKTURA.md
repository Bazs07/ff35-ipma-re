# IPMA DSP (`F1FT-14F397-BE`, TI TMS320DM6437) — teljes architektúra és Tier 3 módosítási terv

**Dátum:** 2026-11-30 · **Státusz:** 100% statikus elemzés (+ M32R emulátor + `cl6x` prototípus-fordítás), semmi nem lett flashelve, egyetlen VBF sem módosult.
**Forrás-riportok (részletes bizonyítékkal, `[VERIFIED]`/`[HYPOTHESIS]` jelöléssel):** `findings/WS1_bios_memmap.md` (BIOS, memória, boot, cache),
`findings/WS2_integrity.md` (checksum, stage-1 loader, újrazárás), `findings/WS3_video_diag.md` (+ `WS3_*.md`; CCDC, VPBE, McASP, UART),
`findings/WS4_outputs_params.md` (`0x2010`, lane-kimenetek, `0x3010`), `findings/WS5_m32r_consumers_canny.md` (M32R-fogyasztók, élküszöb),
`findings/WS6_deep_closure.md` (pipeline-elcsúszás, 11 kapu, teljes 35-szavas lane-blokk, 0x3010 providerek, sebességkapu, alrendszerek, `cl6x` hook-próba). A kulcsállítások a `dsp_full.dis`-ben és a `host.lst`-ben visszaellenőrizve (lent ✔).

---

## 0. Eszközlánc (a gépen telepítve)

| Eszköz | Hely | Megjegyzés |
|---|---|---|
| TI C6000 CGT 8.3.12 (`dis6x`, `cl6x`, `lnk6x`, `ofd6x`, `hex6x`) | `D:\tools_dl\ti-cgt-c6000\ti-cgt-c6000_8.3.12\bin\` | hivatalos, ingyenes; C64x+ fordítás igazolva (`work\WS6\t33_hook_proto.out`) |
| `mkelf.py` | `dsp_re\` | a hex6x boot-táblát C64x+ ELF-be csomagolja (`.c6xabi.attributes` Tag_ISA=C64x+) → `dis6x` hibátlan |
| `dsp_full.dis` | `dsp_re\` | **teljes disassembly** (604k sor), compact 16-bites utasítások + `.fphead` helyesen; kódszekciókban 1 dekódolatlan szó |
| `refs.tsv` / `strings.tsv` / `xref.py` | `dsp_re\` | 30 689 hivatkozás (MVK/MVKH 32-bit konstansok, DP=B14-relatív globálisok, ugrási célok), stringek címmel |
| `dsp_mem.py` | `dsp_re\` | DDR2+L2 kép `.cinit`-tel; (a saját capstone-disasm-ja részleges — disassemblyre a `dsp_full.dis` használandó) |
| M32R: `PSMC\analysis\m32r_disasm.py`, `work\WS5\host.lst`, `tools\m32r_emu` | | host-oldal |

---

## 1. Rendszer- és memóriatérkép

### 1.1 Boot-lánc (WS1 §7, WS2 §2) ✔
1. **M32R** (`F1FT-14F397-AG`) HPI-n bebootolja a **DSP stage-1 loadert**, ami **az AG flash-ben van** (`0xEC40C..0xF4E17`, 35 KB, zlib inflate 1.2.3) — tehát az AG integritási rétegei védik, nem a BE-é.
2. A stage-1 loader (DDR2 `0x81400000..0x81E02BD6`-ban fut) beolvassa a BE konténert, ellenőrzi: magic `0xADC0C119`, `comp_len+0x20 ≤ 0x200000`, `uncomp_len ≤ 0x600000`, `crc_comp`, `crc_uncomp`, és hogy **egy szekció se essen `0x81400000..0x81FFFFFF`-be**; hiba → `4` a `0x10800008`-ra, az alkalmazás nem indul, a host `0x2E0x` eseményekkel timeoutol.
3. Kicsomagol (**zlib windowBits = 11**), szekciókat másol, majd **kiszámolja és a `0x10800018`-ra írja a CRC-32-t a `0x81000000..0x813FFFFF` tartományra** — ez lesz a futásidejű CODE SEG ellenőrzés referenciája.
4. Reset stub `0x80000000` → `c_int00` `0x81220560` (SP `0x80A63FF8`, **DP=B14=`0x80A569C0`** `0x81220580..84` ✔) → `auto_init` `0x8121BF20` (`.cinit`, `BIOS_init` `0x8121FE20`, konstruktorok) → `main` `0x81200F80` → `BIOS_start` `0x812200E8` → idle `0x8121E380`.

### 1.2 DDR2 foglaltság (32 MB, `0x80000000..0x82000000`) (WS1 §4–5, WS6)
| Tartomány | Tartalom |
|---|---|
| `80000000-80000E00` | reset stub, DEV objektumok (`80000040..0x800000D0`), CCDC driver-állapot (`80000B10..0x80000BF0`, leírók) |
| **`80000E00-804D2A00`** | **7 db képkocka-puffer, 752×480×2 B (16 bit/pixel), lépésköz `0xB0400`** ✔ (`0x811C99F0`: `80000E00, 800B1200, 80161600, 80211A00, 802C1E00, 80372200, 80422600`) |
| `804D2A18…` | nagy látás-algoritmus példány + `LD_Step` output blokk (`0x8081EBD8..0x8081ED94`) |
| `8081F298…` (~`0xE9000`+) | **lane context** (a pipeline `A11`-je) |
| `809FB100-80A05100` | 16 buffer-pool (MSGQ) |
| `80A05100-80A57AE8` | `.cinit` táblák: pool-leírók, országtábla, **ROM default kalibrációs bankok** (`80A4DCC8`, `80A4E388` = jármű/kamera geometria 235 float ✔; `80A4E730` = `0x47C` B `0x3010` ROM-tükör ✔), EDMA3 config (`80A52098`), **`0x2010` staging** (`80A52610` lane output, `80A526C0..B3B` élő `0x3010` tükör, `80A53BC8/BD4` Blk4/5 heartbeat), `.bss` (`80A569C0..80A57AE8`) |
| `80A60000-80A64000` | rendszer-stack |
| `80A6A4A0-80E00000` | **szabad (3,59 MB)** |
| `80E00000-80F00000` | BIOS heap (1 MB) |
| `80F08000-80F2B744` | RTDX, task stackek (`80F100F8..80F2B1D8`), TSK/SEM objektumok |
| `80F2B744-81000000` | **szabad (850 KB)** |
| `81000000-81110207` | `.const` (Sec 15: PCA/QDA DB, táblák, stringek, CRC táblák) |
| `81110220-81221200` | kód (Sec 9 `.text` 986 KB — mind a 25 `src\kernel\*.cpp` TU leképezve, `.cinit`, BIOS, RTS, RTDX, vektorok) |
| **`81221200-82000000`** | **szabad (~14 MB)** — statikusan igazolva: egyetlen konstans/pointer/cinit/fill sem mutat ide (WS1 §5) |

**Hova mehet új kód és változó (WS1 §5.3 + WS2 + WS6):**
- **Új kód/konstans: `0x81221200..0x813FFFFF`** (~1,9 MB) — betölthető (a loader csak `0x814xxxxx+`-t tilt), benne van a CODE SEG CRC-ben, de **konstans bájtoknál ez nem baj** (a referencia minden bootkor újraszámolódik).
- **Új változók: `0x80A70000..0x80DFFFFF` vagy `0x80F30000..0x80FFFFFF`** (vagy BIOS heap `0x8121A840`/`0x8121DBC0`). `0x81400000+` csak futásidőben, nem tölthető.
- ⛔ **Soha ne legyen futásidőben írt változó `0x81000000..0x813FFFFF`-ben** → a CODE SEG ellenőrzés `0x810` hibát jelezne.
- Cache: L1P 16K, L1D 32K, **L2 = 64 KB cache + 64 KB SRAM**, MAR128..159 = 1 → **teljes DDR2 cache-elhető** (WS1 §7.2). Az új kódnak a CCDC/EDMA-val írt pufferek olvasása előtt cache-invalidálnia kell (BIOS cache-rutinok `0x8121C2E0..0x8121C540`).

### 1.3 L2 (128 KB) (WS1 §6)
- **Sec 4 (`0x10804A00..0x10807800`) NEM képfeldolgozó kernel és nem ISR, hanem CPU-utasítás önteszt:** diszpécser `0x10807540` + 7 rutin, a `TSK_MON` hívja (`0x81201020` trambulinon át), 10 monitor-ciklusonként egyet; hiba → `0x80F` hibakód.
- L2 adat: HPI fejléc `10800000` (mód/állapot/hiba/gyűrű-pointerek, **CRC-referencia `10800018`**), `BootNfo` `10800080`, 6 MEAS_ASP puffer `10800200..10804A00`, LOG objektumok/puffer, `10809000..10810000` hivatkozatlan.

### 1.4 DSP/BIOS taskok (WS1 §1, WS6)
| Task | Belépés | Prio | Szerep |
|---|---|---:|---|
| `TSK_MEAS_ASP` | `0x811ED560` | 15 | egyszeri MEAS-setup (1005 MEAS bejegyzés) |
| `TSK_UART_TX` / `_RX` | `0x811EE390` / `0x811EE808` | 12 | UART0 log TX + bináris framing RX (`0xADC0C11A` magic, lásd §5) ✔ |
| `TSK_ROI_DMAJobHandler` / `_BuildRoiList` | `0x811D5AD0` / `0x811D6298` | 11 | ROI DMA-jobok / ROI-lista |
| `TSK_ccdc` | `0x811C9F08` | 10 | képrögzítés, frame-csere |
| `TSK_ACTL_main` | `0x811FA628` | 8 | fő vezérlő/üzenet-ciklus |
| `TSK_MON` | `0x811E970C` | 7 | monitor (CODE SEG CRC, L2 önteszt) |
| `TSK_ERR` | `0x811F9C70` | 6 | hibakezelés |
| `TSK_ROI_MID` / `HIGH` / `LOW` | `0x811ECD08` / `0x811ECE64` / `0x811ECDE8` | 5 / 4 / 2 | ROI-workerek (közös `0x811ECAAC`) |
| `TSK_idle` | `0x8121E380` | 0 | BIOS idle (benne az idle-függvénytábla) |

**Eszközök:** `/MCASP` `/UART0` `/CCDC` `/VPBE` DEV objektumok `0x80000040..0x800000D0`, IOM függvénytáblákkal (WS1 §2).
**Interruptok:** ISTP = `0x81221000`; vektor 4/5/6/8 → combined-event diszpécser `0x8121C780`, 11/12 RTDX (JTAG), 14 Timer0 tick, a többi önmagára ugró hurok; INTMUX = `07020100 / 0B0A0903 / 0F040D0C` (WS1 §3).

---

## 2. Integritás — a CODE SEG ellenőrzés végleges verdiktje (WS2) ✔

- `0x811E9600` (✔): ha `DP[3074]` bájt = 1 és legalább 15000 tick telt el, `crc32(0x81000000, 0x400000)` (zlib IEEE, tábla `0x810FC270`) → `DP[782]`, összeveti `*(0x10800018)`-cal (`0x811FCAC8`). Eltérés → `0x811EFF30(0x810, 1, &crc, 4)` = **csak egy DSP hibaüzenet a hostnak** (`0x0208`), egyezés → `0x811EFD00(0x810, 0)` törlés. **Nincs halt/reset ág.**
- A referencia **nem tárolt érték**: a stage-1 loader számolja bootkor ugyanarra a tartományra. → **DSP-kódpatch után ezzel nem kell foglalkozni.**
- CRC-32C (`0x81108400`) csak a HPI üzeneteket védi; más kód-/DB-védelem nincs.
- A host a DSP CRC-jét csak megjeleníti: **DID `FD22` 2. szó** (M32R RAM `0x808F98`).

**Újrazárási recept módosított BE-hez (sorrendben, WS2 §4, a gyári értékek reprodukálva):**
1. Újratömörítés **zlib windowBits = 11** (level 9 → 74 560 B-tal kisebb a gyárinál; a korábbi „138 KB” csak wbits 15-nél igaz, azt a loader elutasítja!).
2. `comp_len`, `uncomp_len`, `crc_comp` (stream CRC, `+0x0C`), `crc_uncomp` (boot-tábla CRC, `+0x10`), little-endian.
3. A blokkhosszt tartsd a gyári `0x17707C`-n (nullával kitöltve a `0x100` B-os tail előtt), így az `erase` és a BootNfo címek nem mozdulnak.
4. Külső BootNfo CRC-32 (`BootNfo+0x24`, BE).
5. VBF blokk CRC-16/CCITT-FALSE, VBF `file_checksum`.
Az AG és a kalibráció érintetlen marad. Repro: `work\WS2\reseal_check.py`. **Nyitott:** az M32R elsődleges bootloadere nincs egyik VBF-ben sem, ezért a külső BootNfo CRC-t kötelezőnek kell venni.

---

## 3. Host ↔ DSP kommunikáció (WS4 + WS6) ✔

- **DSP üzenetfogadó diszpécser-tábla `0x8110E250`** (12 B sorok `[u16 msgId][u32 handler][u32 flags|len]`): `0x0000, 0x0004, 0x0104, 0x0106, 0x0206, 0x0208, 0x1000, 0x1002, 0x2008 (len 0x2DC → 0x811F1368), 0x2010, 0x3000, 0x3002, 0x3010 (→ 0x811F1540), 0x3012` ✔.
- Küldés: DSP/BIOS MSGQ a `HostACTL` nevű queue-ra (`0x811F6880`), alatta HPI gyűrű + `HPICTL.DSPINT` (`0x01C67830`).
- **`0x2010` (DSP→host, `0x49C` B), packer `0x811F5894`, host `0xB0E74`:** 9 blokk + 9 érvényesség-szó + 4 szavas trailer (szekvencia-echo, `55AA55AA→AA55AA55` marker, bejövő CRC-echo, CRC-32C). **0 szabad bájt** — a méretet a host is fixen kezeli.

| Payload | Méret | DSP forrás | Host RAM | Tartalom |
|---|---:|---|---|---|
| `+000` | `0x8C` | `80A52610` | `82D040` | **Lane Detection** (35 szó — teljes mezőtérkép alább §3.1 ✔) |
| `+090` | `0x36C` | `80A52B3C` | `82D3A8` | TSR eredménytábla (count + 8×`0x6C`) |
| `+400` | `0x10` | `80A526A0` | `82D0D0` | auto-alignment: odometer, pitch, roll, yaw |
| `+414` | `0x08` | `80A526B4` | `82D0E4` | alignment eredmény/állapot (→ DID `41BB`) |
| `+420`, `+42C` | 2×`0x0C` | `80A53BC8`, `80A53BD4` | `82CB54`, `82CB60` | **Vision-task heartbeat / ciklusidő** (`{frame_ts, period_ms=66, valid=1}`; M32R `0x7F3B8/3D0` alive-monitor olvassa) ✔ |
| `+438`, `+448`, `+468` | `0x0C`, `0x1C`, `0x1C` | `80A52EAC…` | `82D718…` | kiegészítő TSR rekordok (provider `0x25..0x27`) |

- **`0x3010` / `0x3012` (lezárva, WS6 §4.1) ✔:** A host az M32R Flash **`0x0EAE00..0x0EB27B`** (`0x47C = 1148` B) blokkból 19 provider-rekordot küld (`0xB1A68..B1C78`), amelyek a DSP **`0x80A526C0..0x80A52B3B`** területét írják felül (ROM-alapérték: `.cinit` `0x80A4E730`).
  - **`0x2B` (20 B → `0x80A5626C`):** kamera pitch/roll/yaw + minőség + érvényesség.
  - **Provider 5 (264 B, M32R `0x0EB034` → DSP `0x80A528F4`):** **AHB/IHC reflektorasszisztens** sebesség- és ROI-paraméterek (`27.78 m/s`, `16.67 m/s`, `55.56 m/s`, `380`, `65/64`).
  - **Provider 9 (120 B, M32R `0x0EAF30` → DSP `0x80A527F0`):** **Éjszakai fény / közvilágítás-hisztogram** szűrő (`0.999`, `0.99`, `65000`, `2400`, `120`).
  - **Verdikt:** **A `0x3010` providerekben NINCS sávkövetési (LD) hangolási paraméter.**

### 3.1 A 35-szavas (`0x8C` B) Lane-kimenet teljes mezőtérképe (`DSP 0x80A52610` ↔ `M32R 0x82D040`, WS6 §3) ✔
Producer: `0x811E5514` → `0x811E8BE0`; M32R fogyasztók: `0x3A948` (LKA), `0x44388` (LDW/diag), `0xA5B94` (sávmodell → `0x82A464` → `0x96310` & MEAS).

| Szó | Offset | Típus | Egység / Tartomány | Jelentés (DSP forrás + M32R használat) |
|---:|---|---|---|---|
| 0 | `+0x00` | `float` | m (`+` = balra) | **Oldalsó eltérés sávközéptől (`lat_offset`)** = `(d_right - d_left)/2` (egyoldalinál hiányzó = `3.5 - másik`); `3A948`, `44388` (`*100` cm), `A5B94` |
| 1 | `+0x04` | `float` | rad | **Sáv irányeltérés (`heading / yaw`)** (`Lane[5]`); `44388` (`*10000` → `809994`) |
| 2–3 | `+0x08..0C` | `float` | rad | Bal / Jobb határvonal irányeltérés |
| 4 | `+0x10` | `float` | rad | **LR kamera pitch szög** (`-0x8081ED64`); `44388` (`*10000` → `80999C`, LKA nem olvassa) |
| 5 | `+0x14` | `float` | 1/m | **Sáv görbület (`C0`)** (`0x811D7214`); `44388` (`*100000` → `809982`) |
| 6–7 | `+0x18..1C` | `float` | 1/m | Bal / Jobb határvonal görbület (`C0_L`, `C0_R`) |
| 8 | `+0x20` | `float` | 1/m² | **Görbületváltozás (`C1`, kombinált)** — kisebb `|heading|`-ű érvényes oldal; `44388` (`*100000` → `809984`) |
| 9–10 | `+0x24..28` | `float` | 1/m² | Bal / Jobb görbületváltozás (`C1_L`, `C1_R`) |
| 11 | `+0x2C` | `float` | m | **Sávszélesség (`lane_width`)** = `d_left + d_right` (egyoldalinál `3.50f`); `3A948`, `44388` (`*100` cm), `A5B94` |
| 12–13 | `+0x30..34` | `float` | m | Bal / Jobb előrelátási távolság (`view_range_L`, `view_range_R`); `A5B94` |
| 14 | `+0x38` | `float` | `0.0..1.0` | Kombinált minőség: `(cL+cR)/200` (kétoldali), `c/100` (egyoldali), `0.0` (nincs) |
| 15–16 | `+0x3C..40` | `float` | `0..100` | **Bal / Jobb vonal megbízhatóság (`conf_L`, `conf_R`)**; `3A948` (15/60/90 → 0/1/2/3 minőség), `44388` (`809986/87`) |
| 17 | `+0x44` | `float` | m/s | Oldalsó sebesség `(out[0] - prev_out[0]) / 0.06f` |
| 18 | `+0x48` | `u32` | `0/1` | **Sáv érvényes (`lane_valid`)** = `left_valid \|\| right_valid`; `3A948`, `44388`, `A5B94` |
| 19 | `+0x4C` | `u32` | `0/1/2` | **Sávátlépés esemény** (`0=nincs, 1=bal, 2=jobb`); `44388`, `A5B94` |
| 20–21 | `+0x50..54` | `u32` | `0/1` | Szomszédos bal / jobb sáv érvényes (`adj_width > 0.0f`); `A5B94` |
| 22–23 | `+0x58..5C` | `float` | m | Szomszédos bal / jobb sáv szélesség/táv; `A5B94` |
| 24–25 | `+0x60..64` | `u32` | fix `1` | Bal / Jobb vonal színe (DSP fixen `1` = fehér); `A5B94` |
| 26–27 | `+0x68..6C` | `u32` | `0/1` | **Bal / Jobb határvonal érvényes (`left_valid`, `right_valid`)**; `A5B94` |
| 28–29 | `+0x70..74` | `u32` | `{0..7,9}` | **Bal / Jobb felfestés típusa** (`1`=szagg., `2`=záró, `3..6`=dupla/vegyes, `7`=padka/Botts, `9`=virtuális); `44388`, `A5B94` |
| 30 | `+0x78` | `u32` | `0` vagy `2` | **Útmunka / elnyomás flag** (`(flags & 1) ? 2 : 0`); `44388`, `A5B94` |
| 31 | `+0x7C` | `u32` | `0..3` | **Kamera-blokkoltság (`blockage_state`)** (`0=tiszta, 1=részl., 2=blokkolt, 3=mindkettő`); `44388` → DTC `1E1E` |
| 32–33 | `+0x80..84` | `float` | — | Kiegészítő `LaneDetectionOutput[13]` / `[12]` mezők |
| 34 | `+0x88` | `u32` | (nem írt) | Legacy/padding szó (DSP `0x811E5514` nem írja; 0-ra inicializálva) |

---

## 4. Látás-pipeline

### 4.1 `LaneDetectionAlgo` (`0x8114DED0`, context = `A11` = `0x8081F298`) — 100% lezárva (WS6 §1–2) ✔
**Elcsúszás feloldva:** A Continental profiler makró (`PROFILE_STOP`) minden fázis **végén** naplóz, így az összes hívott függvény és `.cpp` fordítási egység 1-az-1-ben illeszkedik:

| # | Fázis | Valódi hívott cím | `.cpp` forrás | Kapu (`ctx` flag, gyári érték) |
|---:|---|---|---|---|
| 1–2 | `Init` / `PixelPerMeter` | `811F1C20` / `8114DF98..E780` (`811EF*`, `811A76A8`) | `LaneDetectionAlgo`, `LaneDetectionInput`, `LDYawRateEstimator` | — |
| 3–4 | `InitPreprocess` / `Preprocess` | `81137E20` (alt `8115CAA0`) / `811A0024` | `LaneDetectionAlgoFeatures`, `LDPreprocess` | `ctx+0x888` (**0**) / `ctx+0x890` (**1**) |
| 5–6 | `Threshold` / `Canny` | `8115D304` + **`81160D00`** / **`81161F80`** | `LaneDetectionAlgoFeatures` (adaptív `3.0·sqrt(E)`) | — |
| 7–8 | `Extract` / `Group` | `8115FB24` (+ `8115FE24`) / `8115BA90` | `LaneDetectionAlgoFeatures` (`0.07..0.60 m`) | `ctx+0x890` (**1**) |
| 9–10 | `TrackLB` / `TrackObstacles` | `81122878` / `811161A4` | `LaneDetectionAlgoTLB` → `LDObstacleTracker` | — |
| 11–12 | `MarkerType` / `MarkerConf` | `8112F12C` / `8113004C` | `LaneDetectionAlgoTLB` | — |
| 13–14 | `FindLaneBounds` / `LaneTracker` | `8115C224` + `8115B770` / `8113A298` | `LaneDetectionAlgoFeatures` / `LDLaneTracker` | — |
| 15 | `TrackMarkerHeights` | `[A0] B 0x81117ED4` | `LaneDetectionAlgoTLB` → `LDDashedSegmentTracker` | `ctx+0x89C` (**1**, beégetett `811E5DA0`) |
| 16–18 | `YawRate` / `Ambiguous` / `ConfCalc` | `81131C04` / `811456D8` / `8114708C` | `LaneDetectionAlgo` (`LDYawRateEstimator`, `LDHistogram`) | — |
| 19 | `AutoCalibrate` | `[A0] B 0x8114B430` / `[!A0] B 0x8114CEF4` | `LaneDetectionAlgo` | `ctx+0x880` (**1**, beégetett `811E32D2`) |
| 20 | **`Blockage`** | `[A0] B 0x811B8560` | **`LaneDetectionAlgoBlockage.cpp`** | **`ctx+0x898` (**1**, beégetett `811E5D76`)** |
| 21–22 | `NewLBTracks` / `ApplyTrackedPitch` | `81128BE0` / `8114D084` + `8114DA14` | `LaneDetectionAlgoTLB` / `LaneDetectionAlgo` | — |
| 23 | **`FDLAlgo`** | inline `8114F684..FA34`, **`B 0x8116F040`** | **`FDLAlgo.cpp`** → `clothoidtracker`, `LDLaneSensor` | **`ctx+0x894` (**1**, beégetett `811E5D58`)** |
| 24–25 | `UpdateLane` / `Finish` | `8113D240` / `8114FB10..FF88` (`811EC160`) + `811FC024` | `Lane.cpp` / `LaneDetectionOutput.cpp` | `ctx+0x880/884` (**1**) |

- **Kapuk eredete (`ctx+0x87C..0x8A4`):** Mind a 11 kapu **100% firmware-konstans** (`0x811E2CEC` + `0x811E5C8C` → `LD_Init` `0x811B0670` → `LaneDetectionParam::GetFlags` `0x811E8940`). `AutoCalibrate`, `Blockage`, `FDLAlgo` és `TrackMarkerHeights` **mind aktív gyárilag**!
- **DSP sebességkapu (`LDSpeedSensor.cpp` + `0x811E2AA8`) ✔:** **NINCS alsó sebességhatár a DSP-n!** A `0x811E2AA8` csak `[-27.7, +83.3] m/s` érvényességet ellenőriz (`0.10`/`0.20 m/s` fallback); a `LDSpeedSensor.cpp` kizárólag lineáris odometria-szűrő. A 60/65 km/h küszöb **teljes egészében M32R/PSCM-oldali**.

### 4.2 Élküszöb, szélességkapu, Blockage FSM és alrendszerek (WS5 §C + WS6 §5) ✔
- **Adaptív élküszöb (`0x81160D00`, `Threshold` fázis):** régiónként (8 slot, `ctx+0x6CC..0x6E8`) `küszöb = trunc(3.0 · sqrt(E))`, majd sávállapot szerint korlátoz (`ctx+0x6F4`, `+0x70C`).
  - **Patch-hely:** a `3.0f` szorzó egyetlen utasítás — **`0x81160D54: MVKH.S2 0x40400000, B10`** (pl. `0x4020` → `2.5f` érzékenyebb, `0x4060` → `3.5f`).
- **Sávjel-szélesség kapu:** **`0.07 m … 0.60 m`** (`0x81156E44..58` → Q10 `71`/`614` a `ctx+0x864/0x868`-ban); `0x8115C224` páros-illesztő `3/4..5/4` tűréssel.
- **`Blockage` (`0x811B8560..B98B0`):** 384 képcsempén (`16×24`) futó 3-állapotú hiszterézises FSM (`0=tiszta, 1=részleges, 2=blokkolt`). Csempe-küszöbök: `35.0f` (`0x811B8C84/EC`), `16000` (`0x811B8CA8/D8`), `15.0f` (`0x811B8EA0..B4`); IIR tényezők: `0.90f`/`0.97f`/`1.002f`; átmenetek: `→2` (`>0.65f` & IIR `>0.90f`), `→1` (`>0.33f/0.40f/0.50f`), `→0` (`<0.20f/<0.10f`).
- **`FDLAlgo` (`0x8116F040`):** aktív végső klotoid-fúzió, amely közvetlenül a `ctx+0xD8C20..0xD8C4C` mezőkön át eteti a `0x8113D240` (`UpdateLane`)-t.
- **`LDObstacleTracker` (`0x811161A4` → `0x81176F54..C698`):** csak belső él-maszkolásra szolgál a `TrackLB`-ben; **egyik mezője sem kerül a `0x80A52610`-be**.

### 4.3 Táblafelismerés (`SR*`)
7 db `17×17` Q14 PCA + QDA bank a Sec 15-ben; a 245 országos tábla `+0x14` mezőjét a betöltő nem használja.

---

## 5. Videó- és diagnosztikai csatornák (WS3 + WS6)

- **CCDC** (`0x01C70400`, config `0x811D19C0`, paraméterek `0x80000BAC`): aktív **752×480**, teljes ablak 800×1000, **10 bites bemenet (DATSIZ=6), raw mód, 16 bit/pixel a memóriában** (HSIZE_OFF = 1504), COLPTN = 0 (mono), VDINT0 = 480. sor, VDINT1 = 49. sor.
- **Frame-pufferek:** 7 db, `0x80000E00 + n·0xB0400` (721 920 B/kép) ✔. A `TSK_ccdc` (`0x811D2488`) a `0x811D25D4`-en írja a `SDR_ADDR`-t (`0x01C7042C`), frame-számláló `0x80000B78`, aktuális frame-csomag `0x80000B88`.
- **VPBE:** valódi driver (VENC/DAC órajelek), de nincs `GIO_create("/VPBE")`, DACSEL = 0 → **nincs aktív videókimenet**.
- **McASP / `TSK_MEAS_ASP` / `MEASFreezeData`:** Continental „MEAS” mérés-befagyasztó mechanizmus (időbélyeges blokkok, CRC32 `0x04C11DB7`, L2 gyűrűk), a McASP csak strobe — **nem videó- és nem adatfolyam-kimenet**.
- **`MyEncodeBlock out of Boundary`:** ✔ string a `0x3010` provider-tábla (`0x8110F208`) után; **nincs képtömörítő**.
- **UART0 (`TSK_UART_TX` `0x811EE390`, `TSK_UART_RX` `0x811EE808` → `0x811EE68C` → `0x811F5240`) ✔:** ~115200 8N1 log TX + Continental bináris RX-protokoll (**sync magic `0xADC0C11A`**, 128 B blokkok → `0x811FB700`, minden 16. csomagnál `0x01C67064` GPIO bit 28 heartbeat); **nem interaktív ASCII CLI**. A fizikai lábak elérhetősége NYÁK-szinten nyitott.
- **Raw frame grabber:** megvalósítható **HPI-n át** (M32R olvassa a DSP DDR2 `0x80000E00 + n·0xB0400` pufferét) + UDS `0x35/0x36/0x37` (`docs/RAW_FRAME_GRABBER_PLAN.md`); 1 kép = 721 920 B (~177 db 4 KB-os blokk).

---

## 6. Az M32R hogyan használja a lane-kimenetet (WS5 §A + WS6)

- A `0x82D040` lane-blokkot 3 fogyasztó másolja (`0x3A948` LKA, `0x44388` LDW/diag, `0xA5B94` sávmodell → `0x82A464`) + a MEAS-capture.
- **Az LR pitch-et (`+0x010`) az LKA nem olvassa** (csak a `0x44388` diag-strukturáló másolja `0x80999C`-re `*10000` skálával).
- **A blockage (`+0x07C`) gyárilag diag-eseményt vezérel:** 2-es állapot → `0x82C124/125` pár → **DTC esemény `0x1E1E`** (`0x141AC → 0x12898 → 0xACB14 → 0x2CD04`), illetve státusz `0/4/6` a `0x8193F0`-n. CAN-bitre nem kerül.
- Egyik meglévő `0x22` DID sem adja ki a két értéket; a `FD09` sor gyárilag 1 konstans nulla bájtot ad (`0x34268`).

---

## 7. Javítások a korábbi dokumentumokhoz

| Korábbi állítás | Helyesen (igazolva) |
|---|---|
| „+135 KB szabad tömörített flash (`level=9`)” | **wbits 11 kötelező → ~74,5 KB** |
| „A CODE SEG checksum blokkolhatja a bootot / tárolt referencia” | **önreferenciás, csak `0x810` hibaüzenet**, nincs mit újraszámolni |
| „Az M32R inflate-eli a DSP-t (`inflate 1.2.3`)” | **a DSP stage-1 loader inflate-el** (AG `0xEC40C`) |
| „D1: rejtett jelek exportja a `0x2010` szabad mezőiben” | **nincs szabad mező; az LR pitch és blockage már átmegy** (`+0x10`, `+0x7C`) |
| „Sec 4 = gyors CV-kernelek/ISR-ek” | **CPU-önteszt** (`0x10807540`) |
| „Canny kontraszt-küszöbök” | **adaptív, `3.0·sqrt(E)`; a gain egyetlen utasítás (`0x81160D54`)** |
| „`0x8110E250` nem diszpécser-tábla” | **az üzenet-diszpécser tábla** |
| „`MyEncodeBlock` képtömörítő” | nem az; string a provider-tábla mögött |
| „Pipeline profiler-címke ↔ függvény elcsúszás (4.1)” | **lezárva:** `PROFILE_STOP` a fázis végén naplóz → `Blockage = 0x811B8560` (`ctx+0x898`), `FDLAlgo = 0x8116F040` (`ctx+0x894`) ✔ |
| „`0x3010` Provider 5/9 vagy `LDSpeedSensor` tartalmazhat LD-kaput” | **lezárva:** Provider 5/9 = AHB/éjszakai fény; DSP-n **nincs alsó sebességkapu** ✔ |
| „`0x2010` Blk4/Blk5 ismeretlen státuszpárok” | **lezárva:** Vision-task heartbeat (`{frame_ts, 66 ms, valid}`) ✔ |

---

## 8. Tier 3 terv — végleges mérnöki specifikáció (csak tervezet, nincs flashelve)

### T3.0 — DSP smoke test (1 bájt, viselkedés nélkül, megfigyelhető)
- **Mit:** egy soha nem használt string 1 bájtja a `.const`-ban (pl. `"MyEncodeBlock out of Boundary"` `0x8110F238` utolsó betűje), Sec 15-ben.
- **Ellenőrzés:** **DID `FD22` 2. szava** megváltozik, nincs `0x2E0x` timeout, nincs `0x810` hiba.
- **Előfeltétel:** `reseal_check.py` alapú builder + gyári BE VBF visszaállításhoz.

### T3.1 — LR pitch + blockage diagnosztikai export (M32R-oldal, DSP-módosítás nélkül)
- Specifikáció: `findings/WS5_m32r_consumers_canny.md` §B (DID `FD09` vagy HS `0x298` szabad bitek). Megjegyzés: élő M32R bináris patch-fájl ebben a munkafolyamatban szándékosan nem készült; a specifikáció kizárólag dokumentáció.

### T3.2 — Hangolás (egyszavas DSP-paraméterek, T3.0 után, bench-teszttel)
1. **Élküszöb-gain** `0x81160D54` (`3.0f` → pl. `2.5f` kopott felfestéshez).
2. **Szélességkapu** `0x81156E44..58` (`0.07/0.60 m`).
3. **Blockage FSM küszöbök** (`0x811B8C84/EC` `35.0f`, `0x811B8CA8/D8` `16000`, `0x811B9510` `0.65f`, `0x811B9524` `0.90f`) — most már 100%-ban azonosítva (`ctx+0x898` kapu alatt).
4. **Kapu-flag-ek** (`0x811E5D58` `FDLAlgo`, `0x811E5D76` `Blockage`, `0x811E32D2` `AutoCalibrate`): beégetett `1`-esek, igény esetén kísérleti célból külön-külön kapcsolhatók.

### T3.3 — Saját C kód (út-szél / padka fallback, Suzuki-stílus) — fordítási lánc igazolva ✔
- **Kód:** C nyelven `cl6x -mv6400+ --abi=eabi --mem_model:data=far --no_compress -O2`-vel fordítva, fix címre linkelve **`0x81221200`-tól** (22. `hex6x` szekció; határ `0x813FFFFF` és `uncomp_len ≤ 0x600000`). **Prototípus sikeresen fordítva és ellenőrizve (`work\WS6\t33_hook_proto.c` → `.out`, `0x80` B, 0 RTS függőség, `B14 = 0x80A569C0` érintetlen) ✔.**
- **Változók:** `0x80A70000..0x80DFFFFF` (`.fardata`/`.far`).
- **Optimális hook-pont:** **`0x811E5EB8`** (`CALLP.S2 0x811E5514, B3`, önálló 32 bites utasítás, gyári szó `0x1FFECE92` → átirányítás `0x81221200`-ra: **`0x10766C12`**).
  1. Meghívja a gyári `0x811E5514(out, cal, extra, err)` packert.
  2. Ha `out->blockage_state != 0` vagy mindkét gyári megbízhatóság `>= 15.0f` (`out->conf_left`, `out->conf_right` — a `0x3A948` LKA alsó minőségküszöbe), azonnal visszatér **zéró beavatkozással**.
  3. Ha valamelyik oldal elveszett, az aktuális `752×480` nyers szürkeárnyalatos képből (cache-invalidálás után: `0x8121C2E0..540`) padka/útpadka-élt illeszt, és csak a hiányzó oldal `lat_offset` (`+0x00`), `heading` (`+0x04`), `curv_c0` (`+0x14`), `lane_width` (`+0x2C`), `conf_L/R` (`+0x3C/+0x40`, pl. `35.0f` = quality 1), `lane_valid` (`+0x48 = 1`), `left/right_valid` (`+0x68/+0x6C = 1`), `type_L/R` (`+0x70/+0x74 = 7` road-edge) mezőit tölti fel.
- **Első fázis:** csak mér és számlál (passzív mód, nulla kormánymódosítás), valódi magyar úti frame-eken (HPI frame grabber) validálva.

---

## 9. Nyitott kérdések (már csak hardver-függő pontok maradtak)

### Lezárt statikus kérdések (WS6 ✔)
- ~~1. Profiler-címke ↔ függvény elcsúszás (4.1)~~ → **LEZÁRVA** (`PROFILE_STOP` vég-címkézés, mind a 25 fázis 100%-ban igazolva).
- ~~2. `ctx+0x880/0x890/0x894/0x898/0x89C` kapuk írói~~ → **LEZÁRVA** (mind a 11 kapu beégetett konstans `0x811E32C4..F2` / `0x811E5D28..A0`, FDL/Blockage/AutoCalibrate/TrackMarkerHeights aktív gyárilag).
- ~~3. A lane-blokk 35 szavának teljes mezőtérképe~~ → **LEZÁRVA** (mind a 35 szó feltérképezve DSP + M32R oldalon, §3.1).
- ~~4. A `0x3010` provider 5 (264 B) és 9 (120 B) tartalma~~ → **LEZÁRVA** (AHB/IHC és éjszakai fény szűrő, nincs benne LD-paraméter; DSP sebességkapu sincs).

### Folyamatban / hardveres ellenőrzést igénylő pontok
1. Az M32R elsődleges bootloadere nincs a VBF-ekben → a gyakorlatban T3.0-val igazolandó, hogy ellenőrzi-e a BE BootNfo CRC-t (mindenképp számolandó).
2. A szabad DDR2 tartományok (`0x80A70000+`, `0x81221200+`) futásidejű érintetlensége → élő RAM-dump (HPI frame grabber / JTAG) ajánlott T3.3 előtt.
3. A `/UART0` fizikai tesztpontjainak elérhetősége a NYÁK-on (a protokollja már ismert: `0xADC0C11A` bináris framing + 115200 8N1 log TX).
