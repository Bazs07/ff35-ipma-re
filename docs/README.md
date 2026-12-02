# IPMA Dokumentáció-index & Ajánlott olvasási sorrend

Üdv a **Ford Focus Mk3.5 IPMA** (Continental `CSF2F0`, Renesas `M32192` + TI `TMS320DM6437Q` + Aptina `MT9V024`) teljes visszafejtési és módosítási dokumentációjában!

---

## Ajánlott olvasási sorrend (ha most találkozol először a projekttel)

1. **Gyors áttekintés és mappatérkép:** [`../README.md`](../README.md)
2. **Egységes fő referencia (IPMA Biblia — 100% kalibráció, 3 343 M32R + 2 157 DSP szimbólum, összes alrendszer):** [**`IPMA_BIBLE.md`**](IPMA_BIBLE.md)
3. **M32R + rendszer-architektúra:** [`architecture/m32r_csf2f0_architecture.md`](architecture/m32r_csf2f0_architecture.md) — a kétprocesszoros felépítés, a 4-rétegű EXE/CAL integritás, a CAN/HPI hidak és az AHB/LKA/TSR térkép.
4. **TI DM6437 DSP architektúra:** [`architecture/dsp_dm6437_architecture.md`](architecture/dsp_dm6437_architecture.md) — a C64x+ DSP memóriatérképe, a `wbits=11` tömörítés és a teljes Lane Detection + Sign Recognition képfeldolgozó lánc.
5. **Flashelési útmutató & VBF mátrix:** [`../firmware/patched/FLASH_GUIDE.md`](../firmware/patched/FLASH_GUIDE.md) — mind a 17 verifikált VBF (7 CAL + 6 M32R EXE + 4 DM6437 DSP), pontos CRC-kkel és ellenőrző parancsokkal.
6. **Konkrét alrendszer-riportok & géppel olvasható táblák:** lásd az alábbi [`docs/re/`](#0-teljes-visszafejtési-referencia--ipma-biblia-docsre), `docs/m32r/` és `docs/dsp/` szekciókat.

---

## 0. Teljes visszafejtési referencia & IPMA Biblia (`docs/re/`)

| Dokumentum / Artifact | Tartalom |
|---|---|
| [**`IPMA_BIBLE.md`**](IPMA_BIBLE.md) | **Egységes fő referencia:** teljes M32R + DM6437 + `F1FT-14F398-AG` összefoglaló, javított tévhitek és parancssori eszközlánc |
| [`cal_100pct_field_map.md`](re/cal_100pct_field_map.md) · [`cal_schema.json`](re/cal_schema.json) | `F1FT-14F398-AG` **25 613 / 25 613 B (100,00%)**, 30/30 rekord, 6 család, 580 mező, 38 soros `DE00`/`DE02` mátrix |
| [`m32r_symbols.tsv`](re/m32r_symbols.tsv) · [`m32r_callgraph_summary.md`](re/m32r_callgraph_summary.md) | **3 343** M32R szimbólum (**707 `VERIFIED`**), 7 411 `bl` él, Flash & RAM tulajdonostérkép |
| [`dsp_symbols.tsv`](re/dsp_symbols.tsv) · [`dsp_callgraph_summary.md`](re/dsp_callgraph_summary.md) | **2 179** DM6437 DSP szimbólum (**1 302 `VERIFIED`**, 100% kódfedés, 25 `.cpp` TU, 0 `UNKNOWN`) |
| [`m32r_uds_did_dtc_can.md`](re/m32r_uds_did_dtc_can.md) · [`m32r_uds_tables.json`](re/m32r_uds_tables.json) | 14 UDS SID, 59 DID, 19 RID, 44 DTC, 287 EEPROM blokk, teljes HS-CAN mátrix (5 TX + 24 RX) |
| [`m32r_lka_lca_ldw_vdy.md`](re/m32r_lka_lca_ldw_vdy.md) | LKA/LCA/LDW egzakt szabályozó (`0x48770`, `HS 0x0A5`), 8-becslős Kalman VDY (`0xCE18C`) és `0x2008` |
| [`m32r_das_fcw_deep.md`](re/m32r_das_fcw_deep.md) · [`m32r_das_closed_appendix.md`](re/m32r_das_closed_appendix.md) | Driver Alert System (`DAS`, `Rec 14..25` → `0x3C0B0` → `HS 0x298 b5`), `S.0C0` (`v2E0` bug) & `0x3B78C` FSM, FCW/AEB audit |
| [`m32r_ahb_tracker_full.md`](re/m32r_ahb_tracker_full.md) | Teljes M32R AHB 5×5 csúcsdetektor, 200×`0xA0` B tracker-struktúra, `0x20F14` 3D projekció és állapotgép |
| [`m32r_tsr_ic_hpi.md`](re/m32r_tsr_ic_hpi.md) | M32R TSR/NAVI fúzió (`Rec 13`, StVO×1000, `HS 0x17E → 0x1B5`), `MT9V024` shadow-emuláció, DRI & HPI híd |
| [`m32r_xcp_meas_debug.md`](re/m32r_xcp_meas_debug.md) | Élő **Vector XCP-on-CAN (`0x63E`/`0x63F`, 39 PID, 10 ms DAQ)** + 169 M32R `MEASFreezeData` hívási hely (`SIO1`) |
| [`m32r_rtos_hw_sbl_stage1.md`](re/m32r_rtos_hw_sbl_stage1.md) | M32192 OSEK 14-task kernel, alarmok, IRQ vektorok, MMIO perifériák, SBL (`F1FT-14F399-AD`, SPI flash DSP) & Stage-1 |
| [`dsp_lane_fdl_autocal_blockage.md`](re/dsp_lane_fdl_autocal_blockage.md) | DSP `LDUDUtKalman`, `LaneContext`, `FDLAlgo`, `ClothoidTracker`, `MarkerType`, `LDObstacleTracker`, `AutoCalibrate`, `Blockage`, 6 Ford ROM platform |
| [`dsp_sr_classifier_math.md`](re/dsp_sr_classifier_math.md) · [`dsp_tsr_pca_qda_uart_meas.md`](re/dsp_tsr_pca_qda_uart_meas.md) · [`dsp_sr_classes.json`](re/dsp_sr_classes.json) | DSP `SR*` Whitened PCA + 2-edfokú Schürmann-polinom (`7+7` bank, 150+56 StVO, 245 ország), `UART0`, `MEAS_ASP`, `0x3010` |
| [`dsp_video_edma_canny_actl.md`](re/dsp_video_edma_canny_actl.md) | DM6437 CCDC 7-puffer, EDMA3 5-taskos ROI, front-end Canny/Extract/Group, `TSK_ACTL/MON/ERR` hibakatalógus, L2 CPU önteszt (`T0..T6`) |
| [`emu_symbol_integration_plan.md`](re/emu_symbol_integration_plan.md) · [`exports/`](re/exports/) | `m32r_emu` szimbólum-terv + kész exportok: [`F1FT-14F398-AG.a2l`](re/exports/F1FT-14F398-AG.a2l), [`ghidra_import_m32r.py`](re/exports/ghidra_import_m32r.py), [`ghidra_import_dsp.py`](re/exports/ghidra_import_dsp.py) |

---

## 1. Architektúra (`docs/architecture/`)

| Dokumentum | Tartalom |
|---|---|
| [`m32r_csf2f0_architecture.md`](architecture/m32r_csf2f0_architecture.md) | A Continental `CSF2F0` kamera verifikált architektúrája: Renesas M32192 host, 4-rétegű EXE/CAL CRC, AHB/LKA/LCA/TSR térkép, CAN/HPI interfészek |
| [`dsp_dm6437_architecture.md`](architecture/dsp_dm6437_architecture.md) | TI TMS320DM6437Q DSP (`F1FT-14F397-BE`) teljes visszafejtése: `hex6x` boot-tábla, kötelező `zlib wbits=11`, VPFE/CCDC, Lane/TSR pipeline |
| [`calibration_record_selection.md`](architecture/calibration_record_selection.md) | `F1FT-14F398-AG` kalibrációs konténer, 30 rekord indexelése, `DE00`/`DE02` rekordválasztás (`Rec 5` LKA/LCA, `Rec 27` AHB), Kuga Mk2.5 összevetés |

---

## 2. M32R Host Funkciók & Patchek (`docs/m32r/`)

| Dokumentum | Tartalom |
|---|---|
| [`ahb_road_sign_false_dip.md`](m32r/ahb_road_sign_false_dip.md) | 200/200 B `Rec 27–29` teljes térkép, KRESZ-tábla téves lekapcsolás (Road-Sign False-Dip) RE, 31 éjszakai CAN-log elemzés, Opció A2 / A2-NV (`SIGNFIX` / `SIGNFIX_NV`) |
| [`night_vision_r0x35.md`](m32r/night_vision_r0x35.md) | Dinamikus State 2 Night Vision Boost (`MT9V024 R0x35` analóg erősítés `1,5×` / `2,0×`), anti-oszcillációs hiszterézis, egzakt `ambient_lux` kompenzáció és `SIGNFIX_NV` párosítás |
| [`lca_low_speed_gate.md`](m32r/lca_low_speed_gate.md) | Élő CAN-log elemzés az LCA/LKA alsó sebességhatáráról: PSCM ~40 km/h belépési kapu (`HS 0x140`) vs. IPMA tartás (`23,4 km/h`-ig) |
| [`raw_frame_grabber.md`](m32r/raw_frame_grabber.md) | UDS `0x35/0x36/0x37` Raw Frame Grabber (HPI `0x4F3EC` + DRI): teljes `752×480` 10-bit CCDC képkocka kiolvasása OBD-II-n |
| [`hook_0x2548c_trace.md`](m32r/hook_0x2548c_trace.md) | A `HS 0x298` TX lánc és a Tier 0 `0x2548C → 0x1013C` hook bájtpontos disassembly elemzése |
| [`hcm_0x298_integration.md`](m32r/hcm_0x298_integration.md) | IPMA → HCM Tier 0 `HS 0x298` dinamikus Bi-Xenon célpont-magasság (`q`) és fényerő (`lux6`) integrációs protokoll |
| [`multi_object_0x299_and_imager.md`](m32r/multi_object_0x299_and_imager.md) | Többcélpontos `0x299..0x29B` AHB/object export tervezés és `MT9V024` Imager Control (`IC`) elemzés |
| [`ideas_roadmap.md`](m32r/ideas_roadmap.md) | Prioritizált IPMA fejlesztési ötletbank és megvalósítási státusz (Tier 0 – Tier 3) |

---

## 3. TI DM6437 DSP Mélyelemzések (`docs/dsp/`, WS1–WS8)

| Dokumentum | Munkafolyamat / Tartalom |
|---|---|
| [`WS1_bios_memmap.md`](dsp/WS1_bios_memmap.md) | DSP/BIOS 5.x kernel objektumok, task-ok (`TSK`), megszakítások (`HWI`), L2/DDR2 memóriatérkép |
| [`WS2_integrity.md`](dsp/WS2_integrity.md) | `F1FT-14F397-BE` 6-rétegű integritás, Stage-1 loader (`0x81C06210`), `wbits=11` korlát és reseal |
| [`WS3_video_diag.md`](dsp/WS3_video_diag.md) | VPFE/CCDC video capture diagnosztika és al-jelentések összefoglalása |
| [`WS3_ENC.md`](dsp/WS3_ENC.md) | VPBE / Video Encoder / analóg kimenet elemzés |
| [`WS3_MEAS_ASP_McASP.md`](dsp/WS3_MEAS_ASP_McASP.md) | `MeasFreeze` / McASP mérési interfész elemzés |
| [`WS3_UART_VPBE.md`](dsp/WS3_UART_VPBE.md) | DSP UART0/UART1 diagnosztika és VPBE periféria-térkép |
| [`WS4_outputs_params.md`](dsp/WS4_outputs_params.md) | DSP kimeneti struktúrák és paraméter-táblák |
| [`WS5_m32r_consumers_canny.md`](dsp/WS5_m32r_consumers_canny.md) | M32R HPI fogyasztók és a DSP Canny élkereső elemzése |
| [`WS6_deep_closure.md`](dsp/WS6_deep_closure.md) | LaneDetection, FDLAlgo, Blockage és kimeneti csomagolók mélyzárása |
| [`WS7_DEEP_PIPELINE_AND_HPI_MAP.md`](dsp/WS7_DEEP_PIPELINE_AND_HPI_MAP.md) | Teljes Lane/TSR pipeline, 7-bufferes CCDC gyűrű + 4-elemű FIFO és HPI kommunikációs térkép |
| [`WS8_DSP_PATCHES_T30_T32_T33.md`](dsp/WS8_DSP_PATCHES_T30_T32_T33.md) | **Kész DSP patchek:** `T3.0` Smoke-Test (`0x80A70000`), `T3.2` Canny `2.5f` és `T3.3` Útszél-Fallback (`9 376 B`) |

---

## 4. Archívum / Történeti jegyzetek (`docs/archive/`)

> [!NOTE]
> Az alábbi fájlok korábbi vizsgálati mérföldköveket és történelmi méréseket őriznek meg. A naprakész, végleges architektúrához és VBF-listához mindig a fenti aktív dokumentumokat és a [`FLASH_GUIDE.md`](../firmware/patched/FLASH_GUIDE.md)-ot használd.

| Dokumentum | Tartalom |
|---|---|
| [`AHB_FINOMITAS_ELEMZES.md`](archive/AHB_FINOMITAS_ELEMZES.md) | 23-logos korai AHB menetlog-elemzés és emulátoros batch-replay validáció |
| [`35_ipma_ahb_aeb_cal.md`](archive/35_ipma_ahb_aeb_cal.md) | Korai AHB/AEB kalibrációs jegyzetek (frissített hivatkozásokkal az aktuális dokumentumokra) |
| [`README_AHB_35_25_2s.md`](archive/README_AHB_35_25_2s.md) | Az első verifikált `F1FT-14F398-AG_AHB_35_25_2s.VBF` önálló leírása |
