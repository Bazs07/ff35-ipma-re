# IPMA TI TMS320DM6437Q DSP (`F1FT-14F397-BE`) — Symbol Table & Call-Graph Architecture Summary

- **Target:** Ford Focus Mk3.5 IPMA (Continental `CSF2F0`, TI TMS320DM6437Q C64x+ little-endian Vision DSP, DSP/BIOS 5)
- **Workstream:** `W1-SYM-DSP`
- **Generator:** [`tools/re/build_dsp_symbols.py`](../../tools/re/build_dsp_symbols.py) (`python -B tools/re/build_dsp_symbols.py --stats`, ~2.3 s runtime)
- **Symbol Table:** [`docs/re/dsp_symbols.tsv`](dsp_symbols.tsv) (**2,158 rows**: 2,090 code functions + 68 key DDR2/L2/DP/`.const` globals)
- **Evidence Convention:**
  - `[VERIFIED]` — directly proven by disassembly (`dsp_full.dis`), cross-references (`refs.tsv`), string literals (`strings.tsv`), post-`.cinit` binary tables (`F1FT-14F397-BE.dsp_inflated.bin`), or corroborated WS1–WS7 findings.
  - `[HYPOTHESIS]` — inferred from translation-unit adjacency, call-graph neighborhood voting, or constant/mnemonic signatures.

---

## 1. Quantitative Coverage & Layer Breakdown

`build_dsp_symbols.py` parses all **8 executable sections** of `F1FT-14F397-BE` (**301,455** disassembly lines, only **1** undecoded `.word` at `0x811F0032`) and achieves **100.00% byte coverage** across **1,035,264 bytes (`0xFCC00`)** of executable code `[VERIFIED]`.

### 1.1 Coverage by Boot-Table Code Section `[VERIFIED]`

| Section | Address Range | Bytes | Functions | Role |
|---|---|---:|---:|---|
| `.sec00_text` | `0x80000000..0x80000040` | 64 | 1 | Reset trampoline (`_reset_stub` -> `_c_int00`) |
| `.sec04_text` | `0x10804A00..0x10807800` | 11,776 | 8 | L2 SRAM CPU instruction self-test (`L2_SelfTest_Dispatch` + 7 routines) |
| `.sec09_text` | `0x81110220..0x81201040` | 986,656 | 1,837 | Main `.text`: Continental LD/SR/ACTL/CCDC/ROI/UART/MEAS + TI EDMA3/IOM + TI RTS `libm`/stdlib |
| `.sec08_text` | `0x81217A80..0x8121E4C0` | 27,200 | 170 | TI DSP/BIOS 5 kernel (`HWI`, `ECM`, `TSK`, `SEM`, `MSGQ`, `MEM`, `GIO`, `BCACHE`, `EXC`, `LOG`, `SYS`) |
| `.sec05_text` | `0x8121E4C0..0x8121F1A0` | 3,296 | 25 | TI RTS64+ IEEE-754 software float/double arithmetic (`__c6xabi_*`) |
| `.sec14_text` | `0x8121F1A0..0x8121FE20` | 3,200 | 19 | TI RTDX JTAG host-transfer library |
| `.sec13_text` | `0x8121FE20..0x81220820` | 2,560 | 14 | TI DSP/BIOS init/start (`BIOS_init`, `BIOS_start`, `MSGQ/POOL/DEV/MEM_init`, `_c_int00`, `PSC`) |
| `.sec07_text` | `0x81221000..0x81221200` | 512 | 16 | C64x+ HWI vector table (`ISTP = 0x81221000`, 16 x 32 B) |
| **Total** | | **1,035,264** | **2,090** | **100.0% of executable code sections** |

### 1.2 Continental Application vs. TI Infrastructure Ratio `[VERIFIED / HYPOTHESIS]`

| Layer | Functions | Func % | Code Bytes | Byte % | Notes |
|---|---:|---:|---:|---:|---|
| `CONT_APP` | 1,522 | 72.82% | 922,148 | **89.07%** | Continental vision algorithms, IPC/ACTL, CCDC/ROI, UART/MEAS/MON, L2 self-test |
| `TI_EDMA3_IOM_DRV` | 201 | 9.62% | 58,712 | **5.67%** | TI EDMA3 LLD/RM + `/CCDC`, `/UART0`, `/MCASP`, `/VPBE` IOM drivers + SPI NOR McBSP0 |
| `TI_DSPBIOS` | 202 | 9.67% | 30,452 | **2.94%** | TI DSP/BIOS 5 kernel, init, vectors, reset stub |
| `TI_RTS_MATH` | 146 | 6.99% | 20,752 | **2.00%** | TI C64x+ RTS IEEE-754 FP, integer div/rem, `memcpy`/`memset`, C++ runtime, `libm` |
| `TI_RTDX` | 19 | 0.91% | 3,200 | **0.31%** | TI RTDX JTAG library |
| **Total TI Stack** | **568** | **27.18%** | **113,116** | **10.93%** | `TI_EDMA3_IOM_DRV + TI_DSPBIOS + TI_RTS_MATH + TI_RTDX` |

**Confidence distribution across the 2,090 functions:**
- **`VERIFIED`:** 1,194 functions (**57.13%**) — backed by exact `src\kernel\*.cpp` assertion strings, section identity (TI BIOS/RTS/RTDX/L2), structural table pointers (`TSK`, `IOM`, `HWI`, `IPC`, `0x3010` providers, `.pinit`), peripheral base registers, or verified WS1–WS7 anchors.
- **`HYPOTHESIS`:** 896 functions (**42.87%**) — classified by contiguous TU spans, call-graph neighborhood voting, or constant signatures.

### 1.3 Subsystem Breakdown

| Subsystem | Layer | Functions | Code Bytes | Byte % | Primary Scope |
|---|---|---:|---:|---:|---|
| `DSP_LANE_TRACKER` | `CONT_APP` | 362 | 417,004 | 40.28% | `LaneDetectionAlgo`, `TLB`, `Init`, `LDLaneTracker`, `LDBoundaryTracker`, `LDUDUt*`, `LDYawRateEstimator`, `LDDashedSegmentTracker`, `LDMatrix`, `Lane`, `LDSpeedSensor`, `LDParam/Output/Input`, `LDHistogram`, `ld_wrapper`, `ld_app_adapter`, `LD_AssertReport` |
| `DSP_SR_SIGN_REC` | `CONT_APP` | 342 | 192,336 | 18.58% | Traffic Sign Recognition (`SRCS*`, `SRFS*`, `SRCL*` PCA/QDA, `SRN*`, `SRMP`, country table, ROI) |
| `DSP_LANE_FEATURES_CANNY` | `CONT_APP` | 49 | 74,768 | 7.22% | `LaneDetectionAlgoFeatures`, `LDPreprocess`, `LDPreprocess_TMS320DM6437` (adaptive threshold, Canny, edge extract/group/bounds) |
| `DSP_LANE_FDL_CLOTHOID` | `CONT_APP` | 61 | 68,236 | 6.59% | `LDLaneSensor`, `FDLAlgo`, `LDLaneSensorFlow`, `clothoidtracker` (active clothoid lane fusion) |
| `TI_EDMA3_IOM_DRV` | `TI_EDMA3_IOM_DRV` | 201 | 58,712 | 5.67% | TI EDMA3 LLD/RM, `/CCDC`, `/UART0`, `/MCASP`, `/VPBE` IOM drivers, SPI NOR Flash |
| `DSP_ACTL_HPI_MSGQ` | `CONT_APP` | 421 | 46,752 | 4.52% | `TSK_ACTL_main`, HPI MSGQ transport, `0x2008`/`0x2010`/`0x3010`/`0x3012` IPC, CRC-32C, staging getters/setters, `main` |
| `DSP_AUTOCAL_BLOCKAGE` | `CONT_APP` | 57 | 36,252 | 3.50% | `LaneDetectionAlgoBlockage` (16x24 FSM), `AutoCalibrate`, `ApplyTrackedPitch`, `cam_calib_math` (`0x8118AB80..8F3FF`) |
| `DSP_UART_MEAS_MON` | `CONT_APP` | 119 | 32,536 | 3.14% | `TSK_MON`, `TSK_ERR`, `TSK_MEAS_ASP`, `TSK_UART_TX/RX`, `SigMon_RunCycle` (46 signals), IEEE CRC-32, `MEASFreezeData`, DEM errors |
| `TI_DSPBIOS` | `TI_DSPBIOS` | 202 | 30,452 | 2.94% | DSP/BIOS 5 kernel, init, vectors, reset stub, `SYS_vprintf_log` |
| `DSP_LANE_OBSTACLE` | `CONT_APP` | 38 | 27,840 | 2.69% | `LDObstacleTracker` + `TrackObstacles` (internal edge masking only; 0 fields exported in `0x2010`) |
| `TI_RTS_MATH` | `TI_RTS_MATH` | 146 | 20,752 | 2.00% | IEEE-754 float/double ops, int div/rem, `memcpy`/`memset`, C++ `new`, `libm` |
| `DSP_CCDC_ROI_VIDEO` | `CONT_APP` | 64 | 14,616 | 1.41% | `TSK_ccdc`, `TSK_ROI_DMAJobHandler`, `TSK_ROI_BuildRoiList`, `TSK_ROI_HIGH/MID/LOW`, EDMA3 ROI glue |
| `DSP_L2_SELFTEST` | `CONT_APP` | 9 | 11,808 | 1.14% | Sec 4 L2 CPU self-test (`0x10804A00..7800`) + DDR2 far trampoline (`0x81201020`) |
| `TI_RTDX` | `TI_RTDX` | 19 | 3,200 | 0.31% | TI RTDX JTAG library |

---

## 2. Exact `.text` (`0x81110220..0x81221200`) Module & Translation Unit Map

The TI C6000 linker places object-file `.text` contributions in **size-descending order** across `.sec09_text` (`0x81110220..0x81201040`). All **25 Continental `src\kernel\*.cpp` TUs** form strictly contiguous, non-overlapping spans `[VERIFIED]`, interleaved with Sign Recognition (`SR*`), drivers, IPC, and RTS modules.

### 2.1 Complete 25 `src\kernel\*.cpp` Translation Units `[VERIFIED]`

| # | Address Range | Span (B) | Funcs | Subsystem | Source Translation Unit |
|---:|---|---:|---:|---|---|
| 1 | `0x81110220..0x811318C0` | 136,864 | 42 | `DSP_LANE_TRACKER` | `src\kernel\LaneDetectionAlgoTLB.cpp` |
| 2 | `0x81131C04..0x81150304` | 124,672 | 37 | `DSP_LANE_TRACKER` | `src\kernel\LaneDetectionAlgo.cpp` |
| 3 | `0x811554CC..0x811598EC` | 17,440 | 4 | `DSP_LANE_TRACKER` | `src\kernel\LaneDetectionAlgoInit.cpp` |
| 4 | `0x8115A6B0..0x811633C0` | 36,112 | 18 | `DSP_LANE_FEATURES_CANNY` | `src\kernel\LaneDetectionAlgoFeatures.cpp` |
| 5 | `0x811633C0..0x8116A8F8` | 30,008 | 25 | `DSP_LANE_FDL_CLOTHOID` | `src\kernel\LDLaneSensor.cpp` |
| 6 | `0x8116C7A0..0x81170874` | 16,596 | 7 | `DSP_LANE_FDL_CLOTHOID` | `src\kernel\FDLAlgo.cpp` |
| 7 | `0x81171C4C..0x81176E20` | 20,948 | 12 | `DSP_LANE_FEATURES_CANNY` | `src\kernel\LDPreprocess_TMS320DM6437.cpp` |
| 8 | `0x81176E20..0x8117C700` | 22,752 | 37 | `DSP_LANE_OBSTACLE` | `src\kernel\LDObstacleTracker.cpp` |
| 9 | `0x8117C700..0x81181A40` | 21,312 | 10 | `DSP_LANE_TRACKER` | `src\kernel\LDUDUtMatrix.cpp` |
| 10 | `0x81181AA0..0x81185EB0` | 17,424 | 12 | `DSP_LANE_TRACKER` | `src\kernel\LDLaneTracker.cpp` |
| 11 | `0x811863C0..0x8118AAC8` | 18,184 | 17 | `DSP_LANE_TRACKER` | `src\kernel\LDBoundaryTracker.cpp` |
| 12 | `0x8119D5C0..0x811A0A00` | 13,376 | 13 | `DSP_LANE_FEATURES_CANNY` | `src\kernel\LDPreprocess.cpp` |
| 13 | `0x811A6D00..0x811A9320` | 9,760 | 29 | `DSP_LANE_TRACKER` | `src\kernel\LDYawRateEstimator.cpp` |
| 14 | `0x811AA9F8..0x811ABC24` | 4,652 | 9 | `DSP_LANE_FDL_CLOTHOID` | `src\kernel\LDLaneSensorFlow.cpp` |
| 15 | `0x811B8560..0x811B98D0` | 4,976 | 1 | `DSP_AUTOCAL_BLOCKAGE` | `src\kernel\LaneDetectionAlgoBlockage.cpp` |
| 16 | `0x811B9E68..0x811BB9AC` | 6,980 | 16 | `DSP_LANE_TRACKER` | `src\kernel\LDDashedSegmentTracker.cpp` |
| 17 | `0x811BBE08..0x811BDB44` | 7,484 | 21 | `DSP_LANE_TRACKER` | `src\kernel\LDUDUtKalman.cpp` |
| 18 | `0x811C18C0..0x811C3470` | 7,088 | 14 | `DSP_LANE_TRACKER` | `src\kernel\LDMatrix.cpp` |
| 19 | `0x811C5024..0x811C6458` | 5,172 | 12 | `DSP_LANE_FDL_CLOTHOID` | `src\kernel\clothoidtracker.cpp` |
| 20 | `0x811D6460..0x811D74A0` | 4,160 | 21 | `DSP_LANE_TRACKER` | `src\kernel\Lane.cpp` |
| 21 | `0x811E3FA8..0x811E4920` | 2,424 | 17 | `DSP_LANE_TRACKER` | `src\kernel\LDSpeedSensor.cpp` |
| 22 | `0x811E83A8..0x811E8AE8` | 1,856 | 8 | `DSP_LANE_TRACKER` | `src\kernel\LaneDetectionParam.cpp` |
| 23 | `0x811EBA20..0x811EBFF4` | 1,492 | 8 | `DSP_LANE_TRACKER` | `src\kernel\LDHistogram.cpp` |
| 24 | `0x811EC160..0x811EC748` | 1,512 | 14 | `DSP_LANE_TRACKER` | `src\kernel\LaneDetectionOutput.cpp` |
| 25 | `0x811EEF60..0x811EF480` | 1,312 | 9 | `DSP_LANE_TRACKER` | `src\kernel\LaneDetectionInput.cpp` |

### 2.2 Interleaved Non-Kernel Modules in `.sec09_text` (`0x8118AB80..0x81201040`)

| Address Range | Module / TU | Subsystem | Tag | Key Evidence / Anchors |
|---|---|---|---|---|
| `0x8118AB80..0x8118F400` | `cam_calib_math.c` | `DSP_AUTOCAL_BLOCKAGE` | `[HYPOTHESIS]` | Called solely by `0x811BF700..8C4` with optical center `(376.0, 240.0)`; heavy IEEE-754 FP |
| `0x8118F400..0x81192A00` | `ti_edma3_drv.c` | `TI_EDMA3_IOM_DRV` | `[VERIFIED]` | TI EDMA3 LLD (`EDMA3_DRV_create` `0x81192588`, `open`, `requestChannel`, `setSrc/Dest/TransferParams`) |
| `0x81192A00..0x8119D500` | `sr_shape_srfs.c` | `DSP_SR_SIGN_REC` | `[VERIFIED]` | `verifyShape error`, `p_params_day->tol_center_x/y`, `autocode for srfs table initialization` |
| `0x811A0B00..0x811A3B00` | `sr_roi_imgproc.c` | `DSP_SR_SIGN_REC` | `[HYPOTHESIS]` | SR image work buffers `0x809BEDA8..0x809CF7A8` |
| `0x811A3B00..0x811A6500` | `ti_edma3_rm.c` | `TI_EDMA3_IOM_DRV` | `[VERIFIED]` | EDMA3 RM + ISRs `0x811A41B0` (TC err), `0x811A43E4` (compl), `0x811A48D0` (CC err) |
| `0x811ABE00..0x811AE940` | `sr_color_detect.c` | `DSP_SR_SIGN_REC` | `[VERIFIED]` | `Red check not implemented for current bayer type` (`0x811ACB74`) |
| `0x811AE940..0x811B1100` | `ld_wrapper.cpp` | `DSP_LANE_TRACKER` | `[VERIFIED]` | `LD_Step` (`0x811AE940`), `LD_Init` (`0x811B0670`), `LD_GetOutput` (`0x811B0EEC`) |
| `0x811B1100..0x811B8560` | `sr_main_classifier.c` | `DSP_SR_SIGN_REC` | `[VERIFIED]` | `SR_PostProcessAndPack` (`0x811B35A0`), `SR_InitOrConfig` (`0x811B4948`), `SR_BuildResultTable` (`0x811B4FD8`), `SRCLUpdateClassHistograms` |
| `0x811BDCC0..0x811BFC00` | `sig_monitor.c` / `sr_app_adapter.c` | `DSP_UART_MEAS_MON` / `DSP_SR_SIGN_REC` | `[VERIFIED]` | `SR_PublishToStaging` (`0x811BDCC0`), `SigMon_InitDescriptors` (`0x811BDDA4`), `SigMon_CheckInt/Float`, `SigMon_RunCycle` (`0x811BEF14`) |
| `0x811BFC00..0x811C1800` | `iom_uart_ddc.c` | `TI_EDMA3_IOM_DRV` | `[VERIFIED]` | `UART : Error: Receive line Error` (`0x811C03A4`, `0x811C1070`) |
| `0x811C3500..0x811C5500` | `sr_srcs_accu_country.c` | `DSP_SR_SIGN_REC` | `[VERIFIED]` | `SRCSHcIslandPointsFrom4AccusFull`, `SRCSFill4HcAccusBoxSorted`, `SRCSAccumulateBar`, country table `0x80A308F8` |
| `0x811C6500..0x811C9700` | `sr_norm_srn.c` | `DSP_SR_SIGN_REC` | `[VERIFIED]` | `SRNStdWhiteMean`, `Bpp != 2 unsupported`, `invalid image dimensions` |
| `0x811C9700..0x811CB000` | `ccdc_task.c` | `DSP_CCDC_ROI_VIDEO` | `[VERIFIED]` | `CCDC_InitFrameBufferPool` (`0x811C99E0`), `TSK_ccdc_entry` (`0x811C9F08`), 4-slot pinned FIFO |
| `0x811CB000..0x811D1800` | `sr_grad_cutout.c` | `DSP_SR_SIGN_REC` | `[VERIFIED]` | `SRCSComputeHcPHIgradDirectShort`, `SRFSComputePhiGradFromXYGrad`, cutout/bayer checks |
| `0x811D1800..0x811D2BE0` | `iom_ccdc_drv.c` | `TI_EDMA3_IOM_DRV` | `[VERIFIED]` | `/CCDC` IOM table (`0x811D1820..0x811D2488`), VPFE `0x01C70400`, VD0/VD1 ISRs, `CCDC_DevInit` (`0x811D2BD0`) |
| `0x811D2BE0..0x811D5260` | `sr_srcs_islands.c` | `DSP_SR_SIGN_REC` | `[VERIFIED]` | `SRCS_ISLAND_POINTS_MAX` (`0x811D4674`), `0x811D2C10` (33 callees) |
| `0x811D5260..0x811D6A00` | `roi_manager.c` | `DSP_CCDC_ROI_VIDEO` | `[VERIFIED]` | `TSK_ROI_DMAJobHandler` (`0x811D5AD0`), `TSK_ROI_BuildRoiList` (`0x811D6298`) |
| `0x811D7500..0x811DB1E0` | `param_banks.c` | `DSP_ACTL_HPI_MSGQ` | `[VERIFIED]` | `CalBank_InitFromCinit` (`0x811D7878`), CALI focal/pixel/principal-axis getters & setters |
| `0x811DB1E0..0x811DBD00` | `iom_uart_drv.c` | `TI_EDMA3_IOM_DRV` | `[VERIFIED]` | `/UART0` IOM table (`0x811DB1E0..0x811DBB50`), `UART_TX/RX_SYNC_SEM` |
| `0x811DBD00..0x811E0C54` | `sr_srcl_pca_qda.c` | `DSP_SR_SIGN_REC` | `[VERIFIED]` | `SRCLApplyPcClassifier`, PCA/QDA classifier loader (`0x810CB9A8..FC270`), `SRMP`, `SRNBlurOutBluePixels` |
| `0x811E0C54..0x811E1500` | `iom_mcasp_drv.c` | `TI_EDMA3_IOM_DRV` | `[VERIFIED]` | `/MCASP` DEV init (`0x811E0C54`) & IOM table (`0x811E0C56..0x811E1290`) |
| `0x811E1500..0x811E2500` | `sr_tracker_mgr.c` | `DSP_SR_SIGN_REC` | `[VERIFIED]` | `track not found`, `cutout not found`, `object not found` |
| `0x811E2500..0x811E3500` | `ld_app_adapter.c` | `DSP_LANE_TRACKER` | `[VERIFIED]` | `LD_Adapter_SanitizeSpeed` (`0x811E2AA8`), `BuildConfig` (`0x811E2CEC`), `MHLaneROIdefine` (`0x811E33C0`) |
| `0x811E3500..0x811E3F80` | `sr_classifier_db.c` | `DSP_SR_SIGN_REC` | `[VERIFIED]` | 7x Q14 PCA/QDA bank loader (`0x81000000..0x810CB9A4`, `0x81105BC0..7B78`), `invalid classifier id` |
| `0x811E4900..0x811E6800` | `ld_app_adapter.c` | `DSP_LANE_TRACKER` | `[VERIFIED]` | `LD_PackOutput35Words` (`0x811E5514`), `LD_Adapter_InvokeInit` (`0x811E5C8C`), `LD_FrameCallback` (`0x811E5E40`; T3.0/T3.3 hook `@ 0x811E5EB8`) |
| `0x811E6800..0x811E7200` | `ti_rts64plus_libm` | `TI_RTS_MATH` | `[HYPOTHESIS]` | Double-precision polynomial/transcendental routines (`0x80A55B98` double LUT) |
| `0x811E7200..0x811E83A0` | `crc32_ieee.c` | `DSP_UART_MEAS_MON` | `[VERIFIED]` | IEEE CRC-32 slicing-by-8 (`0x810FC270..FDE70`) for CODE SEG verification |
| `0x811E8B80..0x811E9500` | `ipc_staging_ld.c` | `DSP_ACTL_HPI_MSGQ` | `[VERIFIED]` | LD/AutoAlign staging (`0x80A52610..6C0`), 19 `0x3010` setters + 19 DEAD getters (`0x811E9074..93A0`) |
| `0x811E9500..0x811EA3C0` | `tsk_mon.c` | `DSP_UART_MEAS_MON` | `[VERIFIED]` | `MON_CheckCodeSegCRC` (`0x811E9600`), `TSK_MON_entry` (`0x811E970C`) |
| `0x811EA3C0..0x811EB200` | `iom_vpbe_drv.c` | `TI_EDMA3_IOM_DRV` | `[VERIFIED]` | `/VPBE` IOM table (`0x811EA3C0..0x811EA944`), `VPBE_DevInit` (`0x811EAB78`); unused at runtime |
| `0x811EC800..0x811ECEE0` | `tsk_roi_workers.c` | `DSP_CCDC_ROI_VIDEO` | `[VERIFIED]` | `ROI_WorkerCommonLoop` (`0x811ECAAC`), `TSK_ROI_MID/LOW/HIGH` (`0x811ECD08/DE8/E64`) |
| `0x811ECEE0..0x811EE200` | `tsk_meas_asp.c` | `DSP_UART_MEAS_MON` | `[VERIFIED]` | `TSK_MEAS_ASP` (`0x811ED560`), L2 MEAS buffers `0x10800200..4A00`, `TS_GetTimestamp` |
| `0x811EE200..0x811EEF00` | `tsk_uart.c` | `DSP_UART_MEAS_MON` | `[VERIFIED]` | `TSK_UART_TX` (`0x811EE390`), `TSK_UART_RX` (`0x811EE808`), `UART0_DevInit` (`0x811EE8D0`) |
| `0x811EF500..0x811EFF00` | `sr_param_check.c` | `DSP_SR_SIGN_REC` | `[VERIFIED]` | `sr param checksum/signal not ok`, `SR_ROI_HEIGHT` checks |
| `0x811EFF00..0x811F2100` | `err_dem.c` / `actl_ipc.c` / `ipc_staging_tsr.c` / `ld_trig_lut.c` | `DSP_UART_MEAS_MON` / `DSP_ACTL_HPI_MSGQ` / `DSP_LANE_TRACKER` | `[VERIFIED]` | `ERR_ReportErrorToHost` (`0x811EFF30`), `ACTL_RxDispatchTableScan` (`0x811F15E0`), TSR staging getters, 129-pt trig LUTs (`0x811F1E88`, `0x811F1FC0`) |
| `0x811F2100..0x811F3800` | `spi_nor_mcbsp0.c` | `TI_EDMA3_IOM_DRV` | `[VERIFIED]` | McBSP0 + GPIO15 JEDEC SPI NOR Flash driver (boot-only) |
| `0x811F3800..0x811FA000` | `sr_srcs_init` / `hpi_msgq_transport` / `actl_msg_pack` / `roi_edma_glue` / `ld_profiler` / `tsk_err` + `libm` | Mixed `CONT_APP` + `TI_RTS_MATH` | `[VERIFIED]` | `HPI_Transport_Process` (`0x811F4AD8`), `ACTL_Unpack_0x2008` (`0x811F5600`), `ACTL_Pack_0x2010` (`0x811F5894`), `ACTL_Send_0x2010` (`0x811F6804`), `EDMA3_CopyRoiJob` (`0x811F8E10`), `TSK_ERR` (`0x811F9C70`), interleaved `libm` (`pi`/`pi/2`/`pi/4`) |
| `0x811FA000..0x811FE4C0` | `tsk_actl_main` / `sr_error` / `crc32c` / `ld_assert` / `l2_boot_hdr` / `meas_freeze` / `actl_msgq_init` / `sr_roi_if` | `CONT_APP` / `TI_EDMA3_IOM_DRV` | `[VERIFIED]` | `TSK_ACTL_main` (`0x811FA628`), `SR_LogError` (`0x811FABC0`), `CRC32C` (`0x811FB5E0..764`), `LD_AssertReport` (`0x811FBEC0`), `edma3OsProtect*` (`0x811FC84C/64`), `HPI_BootHandshake` (`0x811FCAE4`), `MEASFreezeData` (`0x811FCF40`), `SR_ROIDefine` (`0x811FE454`) |
| `0x811FE4C0..0x81201020` | `ti_rts64plus` + `main` / `BIOS_user_init` | `TI_RTS_MATH` / `CONT_APP` | `[VERIFIED]` | `_rts_cmpd/cmpf/divu/divi/remu/remi/negf`, `memset`, `memcpy`, `cpp_operator_new`, `__push_rts` (`0x81200EA0`), `__pop_rts` (`0x81200E80`), `BIOS_user_init` (`0x81200300`), `main` (`0x81200F80`) |
| `0x81201020..0x81201040` | `l2_trampoline.asm` | `DSP_L2_SELFTEST` | `[VERIFIED]` | Far-call trampoline to L2 `0x10807540` |

### 2.3 Post-`.sec09_text` Sections (`0x81201040..0x81221200`) `[VERIFIED]`

- `0x81201040..0x81217A74` (`.sec10_data`, 92,724 B): `.cinit` (1,167 records targeting `0x10807CAC..0x80F2B744`; 0 records >= `0x81000000`)
- `0x81217A80..0x8121E4C0` (`.sec08_text`, 27,200 B): TI DSP/BIOS 5 kernel (170 functions)
- `0x8121E4C0..0x8121F1A0` (`.sec05_text`, 3,296 B): TI RTS IEEE-754 FP core (25 functions)
- `0x8121F1A0..0x8121FE20` (`.sec14_text`, 3,200 B): TI RTDX JTAG library (19 functions)
- `0x8121FE20..0x81220820` (`.sec13_text`, 2,560 B): TI DSP/BIOS init/start & `_c_int00` (14 functions)
- `0x81220820..0x81220C70` (`.sec11_data`, 1,104 B): `.switch` jump tables (276 intra-function code pointers into `.sec09_text`)
- `0x81220C70..0x81220D64` (`.sec12_data`, 244 B): BIOS boot fill table (`00C0FFEE`, `BEBEBEBE`, `FFFFFFFF`)
- `0x81221000..0x81221200` (`.sec07_text`, 512 B): HWI vector table (16 x 32 B)
- `0x81221200..0x813FFFFF` (**1,961,472 B / ~1.87 MiB**): **Verified free code cave** (0 xrefs, 0 pointers; below Stage-1 loader `0x81400000` cap)

---

## 3. `.const` (`0x81000000..0x81110207`, Sec 15, 1,114,631 B) Address Map `[VERIFIED]`

| `.const` Range | Size (B) | Owner Subsystem | Contents & Evidence |
|---|---:|---|---|
| `0x81000000..0x810CB9A4` | 833,956 | `DSP_SR_SIGN_REC` | Primary Traffic Sign Recognition (SR) PCA/QDA classifier databases (`0x811E35D4..DF0`, `0x8119C818..D180`) + tiny `"IOM"`/`"MEM"` tags |
| `0x810CB9A8..0x810FC270` | 198,856 | `DSP_SR_SIGN_REC` | Q14 PCA/QDA projection & covariance matrices (`0x811DE4D4..DED30`, 13 banks) |
| `0x810FC270..0x810FE270` | 8,192 | `DSP_UART_MEAS_MON` | 8 x 1 KB IEEE CRC-32 slicing-by-8 tables (`0x811E7228..78A8`, CODE SEG check) |
| `0x810FE270..0x81104D40` | 27,344 | `DSP_SR_SIGN_REC` | SR shape/LUT/classifier helper tables (`0x811DE770..ABC`, `0x811AE718..834`, `0x8119D15C..84`) |
| `0x81104D40..0x81105BC0` | 3,712 | `DSP_UART_MEAS_MON` | 46 x `0x30`-byte signal plausibility monitor descriptor ROM table (`SigMon_InitDescriptors` `0x811BDDA4`) |
| `0x81105BC0..0x81107B78` | 8,120 | `DSP_SR_SIGN_REC` | 7 x `0x488`-byte SR classifier descriptor structs (`0x811E3690..DE4`) |
| `0x81107B78..0x81108400` | 2,184 | `DSP_LANE_FDL_CLOTHOID` | `FDLAlgo` (`0x8116D9CC..E198`) & `0x811FDE10` constant LUTs |
| `0x81108400..0x81108C00` | 2,048 | `DSP_ACTL_HPI_MSGQ` | Castagnoli CRC-32C tables: `0x81108400` (HPI `0x2008`/`0x2010`, `0x811FB764`), `0x81108800` (UART `0x811FB700`) |
| `0x81108C00..0x81109F3C` | 4,924 | `DSP_LANE_TRACKER` / `DSP_LANE_FDL_CLOTHOID` | `FDLAlgo` (`0x81108C00`), `MarkerConfidence` (`0x81109000`), `LD_Step` (`0x81109400`), `0x811C6944..E6C` (`0x81109800..9BA0`) LUTs |
| `0x81109F3C..0x81110207` | 25,291 | All | ASCII string pool (CCDC, SigMon, ROI, BIOS EXC, `src\kernel\*.cpp`, SR*, UART, MEAS), `0x3010` provider tables (`0x8110CE60`, `0x8110F200`), IPC RX dispatch table (`0x8110E250`), C++ vtables (`0x8110F4CC..F804` 84 ptrs, `0x8110FE54..FEEC` 14 ptrs, `0x811100F4..0134` 7 ptrs), LD confidence LUT (`0x81110040`) |

---

## 4. DP (`B14 = 0x80A569C0`) Global Table & DDR2 / L2 Data Map

### 4.1 DP-Relative `.bss` Overview (`0x80A569C0..0x80A57AE8`, 4,392 B) `[VERIFIED]`

`_c_int00` (`0x81220580..84`) initializes `B14 = 0x80A569C0`. Across the entire binary, `refs.tsv` records **2,524 DP-relative accesses** touching **430 unique addresses** spanning `0x80A569C0..0x80A57AE4`.

| Address | DP Offset | Word Idx | Static Refs | Post-`.cinit` Init | Subsystem / Role |
|---|---|---:|---:|---|---|
| `0x80A569C0` | `+0x0000` | `0..2` | 3 | `0x80E00000, 0x100000, 1` | `TI_DSPBIOS`: `MEM` heap segment 0 descriptor |
| `0x80A569CC` | `+0x000C` | `3..258` | table | `0x8121E480`... | `TI_DSPBIOS`: 128 x 8 B `ECM` combined-event callback/arg table |
| `0x80A56DD0` | `+0x0410` | `260` | ptr | `0x00000000` | `TI_DSPBIOS`: heap segment ID word (0) referenced by `TSK` objects |
| `0x80A56DEC` | `+0x042C` | `267..271` | table | 4 init ptrs + `4` | `TI_DSPBIOS`: `DEV_init` table (`/MCASP`, `/UART0`, `/CCDC`, `/VPBE`) |
| `0x80A57154` | `+0x0794` | `485..486` | 6 | `0x00000000` | `DSP_LANE_TRACKER`: persistent state for `AmbiguousSituations` (`0x811456D8`) |
| `0x80A571A8` | `+0x07E8` | `506..569` | table | 16 x 16 B records | `TI_DSPBIOS`: HWI dispatch table indexed by `HWI_dispatchCore` (`0x81218B20`) |
| `0x80A57354` | `+0x0994` | `613..614` | 26 | `1`, `0x80A569C0` | `TI_DSPBIOS`: `MEM` segment count (`613`) & `MEM_memtab` ptr (`614`) |
| `0x80A5758C` | `+0x0BCC` | `755` | 21 | `0x80A55F20` | `TI_DSPBIOS`: active kernel/scheduler pointer `[HYPOTHESIS]` |
| `0x80A575C4` | `+0x0C04` | `769` | 6 | `0x00000000` | `DSP_L2_SELFTEST`: L2 self-test selector (`0..6`, init `8` by `TSK_MON`) |
| `0x80A575CC` | `+0x0C0C` | `771` | 4 | `0x00000000` | `DSP_UART_MEAS_MON`: `TSK_MON` cycle counter (`mod 10`) |
| `0x80A575F8` | `+0x0C38` | `782` | 3 | `0x00000000` | `DSP_UART_MEAS_MON`: computed CODE SEG CRC-32 (enable byte `+0xC02`) |
| **`0x80A57600`** | **`+0x0C40`** | **`784`** | **1,090** | `0x00000000` | **`DSP_LANE_TRACKER` / `TI_RTS_MATH`: highest-traffic DP slot — 1,090 `STW`-only writes (0 `LDW`), volatile `errno`/error-status sink across `src\kernel\*.cpp` & `libm`** `[VERIFIED]` |
| `0x80A57700` | `+0x0D40` | `848` | 4 | `0x00000000` | `DSP_CCDC_ROI_VIDEO`: next write index (`0..3`) for tore-free 4-slot frame FIFO `0x80000100` |
| `0x80A57728..50` | `+0x0D68..90` | `858..868` | 30+ | `0xFFFFFFFF` | `DSP_ACTL_HPI_MSGQ`: MSGQ handles (`858`=ERR, `862`=BuildRoiList, `863..865`=ROI_LOW/MID/HIGH, `868`=HostACTL) |
| `0x80A57758` | `+0x0D98` | `870` | 32 | `0x00000000` | `CONT_APP`: shared runtime status/handle word (31 `LDW`, 1 `STW`) `[HYPOTHESIS]` |
| `0x80A5776C` | `+0x0DAC` | `875` | 2 | `0x00000000` | `DSP_LANE_TRACKER`: assert handler object pointer loaded by `LD_AssertReport` (`0x811FBEC0`) |
| `0x80A5781C` | `+0x0E5C` | `919` | 29 | `0x01D01000` | `TI_EDMA3_IOM_DRV`: McBSP/peripheral register base constant (`29 LDW`) |
| `0x80A578A0..A8` | `+0x0EE0..E8` | `952..954` | 59 | `0x200`, `0x208`, `0x208` | `DSP_ACTL_HPI_MSGQ`: IPC/buffer size constants `[HYPOTHESIS]` |
| `0x80A579F8` | `+0x1038` | `1038` | 32 | `0x00000000` | `CONT_APP`: frequently updated status/counter word (`7 LDW`, `25 STW`) `[HYPOTHESIS]` |
| `0x80A57A18` | `+0x1058` | `1046` | 3 | `0x00000000` | `DSP_ACTL_HPI_MSGQ`: boot-time SPI NOR Flash read result |
| `0x80A57AA8` | `+0x10E8` | `1082` | 3 | `0x00000000` | `TI_EDMA3_IOM_DRV`: opened TI EDMA3 LLD driver handle |

### 4.2 DDR2 (`0x80000000..0x82000000`, 32 MB, all cacheable via `MAR128..159=1`) & L2 (`0x10800000..0x10820000`, 128 KB) Map `[VERIFIED]`

| Memory Region | Range | Size | Purpose |
|---|---|---:|---|
| L2 Boot/HPI/BootNfo | `0x10800000..0x108000FC` | 252 B | HPI boot handshake (`0x12345670`/`78`), TX/RX ring ptrs, CODE SEG CRC ref (`0x10800018`), `BootNfo` |
| L2 `MEAS_ASP` Rings | `0x10800200..0x10804A00` | 18 KB | Six `0xC00`-byte MEAS_ASP buffers |
| L2 Self-Test Code | `0x10804A00..0x10807800` | 11.5 KB | Sec 4: 8 hand-written CPU instruction self-test routines |
| L2 HPI Ctrl + LOG | `0x10807800..0x10809000` | 6 KB | HPI ctrl block (`0x10807C04` DSPINT flag), self-test operands/scratch, 4 BIOS `LOG` objs + 4 KB LOG buf |
| L2 Free / L2 Cache | `0x10809000..0x10820000` | 28 KB + 64 KB | 28 KB unreferenced L2 SRAM + 64 KB L2 cache (`L2CFG=2`) |
| DDR2 Stub/DEV/CCDC | `0x80000000..0x80000E00` | 3.5 KB | Reset stub, 4 `DEV` objs, HPI MSGQ transport (`0x800000D0`), 4-slot pinned frame FIFO (`0x80000100`), CCDC state (`0x80000B10..BF0`), 7 frame descriptors (`0x80000C08..DC7`) |
| DDR2 Video Ring | `0x80000E00..0x804D2A00` | 4.82 MB | 7 x `752x480x2` (`0xB0400` B) raw camera frame buffers |
| DDR2 Vision `.far` | `0x804D2A18..0x809FB100` | 5.16 MB | SR vision instance (`0x804D2A18`), SigMon live table (`0x8081DED0`), `LD_Step` out (`0x8081EBD8`), master LD context (`0x8081F298`), `LDInput` (`0x8091BAE8`, `+4` = `raw_img_ptr`), SR/ROI work areas |
| DDR2 Pools/`.cinit`/`.bss` | `0x809FB100..0x80A6A4A0` | 445 KB | 16 MSGQ pools (`0x809FB100`), country table (`0x80A308F8`), ROM cal/0x3010 defaults (`0x80A4E388/730`), EDMA3 cfg (`0x80A52098`), `0x2010` staging (`0x80A52610..3BE0`), DP `.bss` (`0x80A569C0..7AE8`), `.pinit`, LOG bufs, system stack (`0x80A60000..4000`), STS |
| **DDR2 Free RAM #1** | **`0x80A6A4A0..0x80E00000`** | **3.59 MB** | Unreferenced free RAM (preferred patch RAM, e.g. `0x80A70000` T3.0 signature) |
| DDR2 BIOS Heap & TSKs | `0x80E00000..0x80F2B744` | 1.17 MB | 1 MB `MEM` heap seg 0 (`0x80E00000`), RTDX (`0x80F00080`), pipe buf, 10 task stacks, 13 `TSK` & 20 `SEM` objects |
| **DDR2 Free RAM #2** | **`0x80F2B744..0x81000000`** | **850 KB** | Unreferenced free RAM |
| DDR2 Read-Only Image | `0x81000000..0x81221200` | 2.13 MB | `.const`, `.text`, `.cinit`, BIOS, RTS, RTDX, `.switch`, fill table, HWI vectors (inside CODE SEG CRC) |
| **DDR2 Code Cave** | **`0x81221200..0x813FFFFF`** | **1.87 MB** | Loadable free code/const space (inside CODE SEG CRC, below Stage-1 `0x81400000` limit) |
| Stage-1 Loader Scratch | `0x81400000..0x82000000` | 12.0 MB | Used only by Stage-1 loader before jump to `0x80000000`; unreferenced at runtime |

---

## 5. Call-Graph Architecture: Task Roots & Top Hubs

### 5.1 All 13 DSP/BIOS Task Roots & Boot Chain `[VERIFIED]`

**Boot root:** `_reset_stub` (`0x80000000`) -> `_c_int00` (`0x81220560`) -> `BCACHE_disableAll` (`0x8121C374`) -> `_auto_init` (`0x8121BF20`: `.cinit` -> `BIOS_init` `0x8121FE20` [-> `BIOS_user_init` `0x81200300`] -> `.pinit` 8 ctors) -> `main` (`0x81200F80`, 5 init calls) -> `BIOS_start` (`0x812200E8`) -> `TSK_idle_entry` (`0x8121E380`).

| Priority | Task Name | Entry Address | Out-Degree | Subsystem | Primary Call Targets |
|---:|---|---:|---:|---|---|
| 15 | `TSK_MEAS_ASP` | `0x811ED560` | 3 | `DSP_UART_MEAS_MON` | One-shot: `MEAS_InitL2Buffers`, `MEAS_OpenMcaspAndTable`, `MEAS_FinalizeSetup` |
| 12 | `TSK_UART_TX` | `0x811EE390` | 3 | `DSP_UART_MEAS_MON` | `SEM_pend` -> `UART_TxSendPacket` (`0x811EE2C0`) |
| 12 | `TSK_UART_RX` | `0x811EE808` | 5 | `DSP_UART_MEAS_MON` | `GIO_create("/UART0")` -> `UART_RxInitState` -> `UART_RxLoop` (`0x811EE68C`) -> `UART_RxParseBinaryFrame` (`0x811F5240`) |
| 11 | `TSK_ROI_DMAJobHandler` | `0x811D5AD0` | 11 | `DSP_CCDC_ROI_VIDEO` | `MSGQ_get` -> `EDMA3_CopyRoiJob` (`0x811F8E10`) -> `ROI_PostDmaDone` (`0x811EC820`) |
| 11 | `TSK_ROI_BuildRoiList` | `0x811D6298` | 13 | `DSP_CCDC_ROI_VIDEO` | `MSGQ_get(DP[862])` -> `ROI_BuildListCore` (`0x811D5260`) |
| 10 | `TSK_ccdc` | `0x811C9F08` | 25 | `DSP_CCDC_ROI_VIDEO` | `GIO_create("/CCDC")`, 7-buffer ring, 4-slot pinned FIFO (`0x80000100`), triggers ROI/ACTL |
| 8 | `TSK_ACTL_main` | `0x811FA628` | 16 | `DSP_ACTL_HPI_MSGQ` | `ACTL_StartupInit1`, `EDMA3_SubsystemBringup`, `Boot_ReadSpiNorFlash`, `ACTL_MainMsgLoop` (`0x811F1704`) -> `ACTL_RxDispatchTableScan` (`0x811F15E0`) |
| 7 | `TSK_MON` | `0x811E970C` | 12 | `DSP_UART_MEAS_MON` | `SEM_pend` -> `L2_SelfTest_FarTrampoline` (`0x81201020`, every 10 cycles), `MON_CheckCodeSegCRC` (`0x811E9600`), sysreg check |
| 6 | `TSK_ERR` | `0x811F9C70` | 9 | `DSP_UART_MEAS_MON` | `MSGQ_get(DP[858])` -> `TS_GetTimestamp` (`0x811ED580`), error queue handler |
| 5 | `TSK_ROI_MID` | `0x811ECD08` | 7 | `DSP_CCDC_ROI_VIDEO` | `MSGQ_get(DP[864])` -> `ROI_WorkerCommonLoop` (`0x811ECAAC`) -> LD/SR callbacks |
| 4 | `TSK_ROI_HIGH` | `0x811ECE64` | 5 | `DSP_CCDC_ROI_VIDEO` | `MSGQ_get(DP[865])` -> `ROI_WorkerCommonLoop` (`0x811ECAAC`) |
| 2 | `TSK_ROI_LOW` | `0x811ECDE8` | 6 | `DSP_CCDC_ROI_VIDEO` | `MSGQ_get(DP[863])` -> `ROI_WorkerCommonLoop` (`0x811ECAAC`) |
| 0 | `TSK_idle` | `0x8121E380` | 1 | `TI_DSPBIOS` | `FXN_F_runList` (`0x8121DD44`) over idle tables `0x80F2B6C8`/`E4` |

### 5.2 Top Call-Graph In-Degree Hubs (Unique Calling Functions) `[VERIFIED]`

| Rank | Address | Callers | Subsystem | Symbol Name | Role |
|---:|---|---:|---|---|---|
| 1 | `0x811FBEC0` | **275** | `DSP_LANE_TRACKER` | `LD_AssertReport` | Continental `src\kernel\*.cpp` assertion/diagnostic callback via `DP[875]` (`0x80A5776C`) |
| 2 | `0x8121ECE0` | **231** | `TI_RTS_MATH` | `__c6xabi_mpyf` | Software IEEE-754 single-precision float multiply (2,721 total call sites) |
| 3 | `0x8121EB30` | **226** | `TI_RTS_MATH` | `__c6xabi_addf` | Software IEEE-754 single-precision float add (1,344 total call sites) |
| 4 | `0x8121EB20` | **181** | `TI_RTS_MATH` | `__c6xabi_subf` | Software IEEE-754 single-precision float subtract (768 total call sites) |
| 5 | `0x81200180` | **180** | `TI_RTS_MATH` | `_rts_cmpf` | Single-precision float comparison (910 total call sites) |
| 6 | `0x81200EA0` | **175** | `TI_RTS_MATH` | `__push_rts` | Compiler-generated callee-saved register prologue helper |
| 7 | `0x81200E80` | **170** | `TI_RTS_MATH` | `__pop_rts` | Compiler-generated callee-saved register epilogue/return helper |
| 8 | `0x8121EC0C` | **149** | `TI_RTS_MATH` | `__c6xabi_divf` | Single-precision float divide |
| 9 | `0x8121F0A0` | **114** | `TI_RTS_MATH` | `__c6xabi_fltif` | `int32` -> `float` conversion |
| 10 | `0x811FF2C0` | **99** | `TI_RTS_MATH` | `memset` | Standard `memset` |
| 11 | `0x8121F0E0` | **73** | `TI_RTS_MATH` | `__c6xabi_cvtfd` | `float` -> `double` conversion |
| 12 | `0x811FED80` | **64** | `TI_RTS_MATH` | `_rts_divu` | Unsigned 32-bit integer divide |
| 13 | `0x811FECA0` | **62** | `TI_RTS_MATH` | `_rts_cmpd` | Double-precision float comparison |
| 14 | `0x81200AC0` | **61** | `TI_RTS_MATH` | `_rts_memcpy_fast` | Fast staging/struct `memcpy` |
| 15 | `0x8121EFE0` | **60** | `TI_RTS_MATH` | `__c6xabi_fixfi` | `float` -> `int32` conversion |
| 16 | `0x811FABC0` | **53** | `DSP_SR_SIGN_REC` | `SR_LogError` | Traffic Sign Recognition error logger (`"SR ERROR:"`) |
| 17 | `0x81200A00` | **53** | `TI_RTS_MATH` | `_rts_negf` | Float sign negate |
| 18 | `0x811FFA20` | **51** | `TI_RTS_MATH` | `cpp_operator_new` | C++ `operator new` -> `BIOS_malloc` (`0x81219AA8`) -> `MEM_alloc` (`0x8121A840`) |
| 19 | `0x811FFDE0` | **45** | `TI_RTS_MATH` | `memcpy` | Standard `memcpy` (used by `_auto_init`) |
| 20 | `0x8121DEC0` | **35** | `TI_DSPBIOS` | `SEM_pend` | DSP/BIOS semaphore pend |

**Top non-RTS/BIOS Continental Application Hubs:** `LD_AssertReport` (`0x811FBEC0`, 275 callers), `SR_LogError` (`0x811FABC0`, 53), `LDMatrix_sub_811C18C0` (33), `LD_FastTrigLUT129_A` (`0x811F1E88`, 22), `sr_shape_srfs_sub_81196740` (21), `LD_FastTrigLUT129_B` (`0x811F1FC0`, 20), `LDMatrix_CoreHelper` (`0x811C3470`, 19), `LDMatrix_sub_811C30D0` (19), `LDMatrix_CheckedAccess` (`0x811C1E0C`, 18), `edma3OsProtectEntry`/`Exit` (`0x811FC864`/`4C`, 15 each), `ERR_ClearErrorCode` (`0x811EFD00`, 12).

### 5.3 Top Call-Graph Fan-Out Hubs (Unique Callees) `[VERIFIED]`

| Rank | Address | Callees | Subsystem | Symbol Name | Architectural Role |
|---:|---|---:|---|---|---|
| 1 | `0x8114DED0` | **56** | `DSP_LANE_TRACKER` | `LaneDetectionAlgo_ProcessFrame` | Master 25-stage lane detection pipeline (`A11 = 0x8081F298`) |
| 2 | `0x811BEF14` | **38** | `DSP_UART_MEAS_MON` | `SigMon_RunCycle` | 46-signal plausibility & timeout monitor orchestrator |
| 3 | `0x811AE940` | **36** | `DSP_LANE_TRACKER` | `LD_Step` | Per-frame LD wrapper (`SetImage` -> `ProcessFrame` -> output extraction) |
| 4 | `0x8113A298` | **35** | `DSP_LANE_TRACKER` | `LaneDetectionAlgo_LaneTrackerStep` | Stage 14 (`LaneTracker`) orchestrator |
| 5 | `0x811D2C10` | **33** | `DSP_SR_SIGN_REC` | `sr_srcs_islands_sub_811D2C10` | SR circular-sign island / Hough pipeline controller |
| 6 | `0x811554CC` | **30** | `DSP_LANE_TRACKER` | `LaneDetectionAlgoInit_Init` | ROM threshold & 11-gate initializer for `g_LD_AlgoContext` |
| 7 | `0x81122878` | **28** | `DSP_LANE_TRACKER` | `LaneDetectionAlgo_TrackLB` | Stage 9 (`TrackLB`) lane-boundary Kalman tracker |
| 8 | `0x811F5600` | **28** | `DSP_ACTL_HPI_MSGQ` | `ACTL_Unpack_0x2008` | Unpacks inbound host telemetry (`0x2008`, `0x2DC` B) to staging setters |
| 9 | `0x811B4624` | **27** | `DSP_SR_SIGN_REC` | `sr_main_classifier_sub_811B4624` | SR per-frame sign detection/classification controller |
| 10 | `0x811B4234` | **26** | `DSP_SR_SIGN_REC` | `sr_main_classifier_sub_811B4234` | SR configuration & focal-point validation controller |
| 11 | `0x8114B430` | **25** | `DSP_AUTOCAL_BLOCKAGE` | `LaneDetectionAlgo_AutoCalibrate` | Stage 19 (`AutoCalibrate`) online pitch/yaw/roll estimator |
| 12 | `0x811C9F08` | **25** | `DSP_CCDC_ROI_VIDEO` | `TSK_ccdc_entry` | CCDC video capture & 7-buffer / 4-FIFO frame lifecycle manager |

---

## 6. Key New Discoveries from `W1-SYM-DSP`

1. **Continental Assert Dispatcher & `DP[784]` Sink `[VERIFIED]`:** `0x811FBEC0` (`LD_AssertReport`) is the single highest in-degree function in the entire firmware (**275 unique callers** across all 25 `src\kernel\*.cpp` TUs), dispatching via `DP[875]` (`0x80A5776C`). Alongside it, `DP[784]` (`0x80A57600`) absorbs **1,090 `STW`-only writes** (43% of all DP accesses in the image) as a write-only error/status sink (`errno` / guarded assertion flag).
2. **Compiler Prologue/Epilogue Helpers (`__push_rts` / `__pop_rts`) `[VERIFIED]`:** `0x81200EA0` (175 callers) and `0x81200E80` (170 callers) are TI C64x+ out-of-line register save/restore helpers. Recognizing `CALLP 0x81200EA0` prologues, `CALLP 0x81200E80` epilogues, and `ADDKPC ..., B3` manual far-calls eliminated false function splits (e.g., reuniting `LaneDetectionAlgo_AutoCalibrate` `0x8114B430`).
3. **Complete TI RTS IEEE-754 Soft-FP Map (`Sec 5`) `[VERIFIED]`:** All 25 routines in `0x8121E4C0..0x8121F1A0` are exact TI C64x+ IEEE-754 software floating-point primitives (`__c6xabi_mpyf` alone accounts for 2,721 call sites across 231 functions — confirming the DM6437 fixed-point core spends heavy compute in soft-FP math).
4. **Online Camera Extrinsic Calibration Engine (`0x8118AB80..0x8118F400`) `[HYPOTHESIS]`:** A previously unclassified 18.5 KB FP-intensive block (`cam_calib_math.c`) is invoked exclusively from `0x811BF700..8C4` alongside the optical center constants `(376.0, 240.0)` and belongs to `DSP_AUTOCAL_BLOCKAGE`.
5. **EDMA3 OS Critical-Section Wrappers `[VERIFIED]`:** `0x811FC864` (`edma3OsProtectEntry` -> `HWI_disable` `0x8121DDA0`) and `0x811FC84C` (`edma3OsProtectExit` -> `HWI_restore` `0x8121DDCC`) provide interrupt-level locking across TI EDMA3 LLD and RM (15 callers each).
6. **129-Entry Trig LUT Helpers (`0x811F1E88`, `0x811F1FC0`) `[VERIFIED]`:** Fast $\pi$-scaled 129-entry lookup-table trig helpers called heavily by `LDLaneSensor.cpp`, `LaneDetectionAlgo.cpp`, and `LDLaneTracker.cpp` (22 and 20 calling functions, >120 total call sites).
