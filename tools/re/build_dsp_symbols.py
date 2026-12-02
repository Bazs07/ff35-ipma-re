#!/usr/bin/env python3
"""Build a comprehensive TI TMS320DM6437 (C64x+) DSP symbol table and call-graph index
for Ford Focus Mk3.5 IPMA firmware F1FT-14F397-BE.

Inputs (read-only):
  tools/dsp/dsp_full.dis
  tools/dsp/refs.tsv
  tools/dsp/strings.tsv
  tools/dsp/dsp_mem.py
  firmware/stock/extracted/F1FT-14F397-BE.dsp_inflated.bin

Outputs:
  docs/re/dsp_symbols.tsv

Usage:
  python -B tools/re/build_dsp_symbols.py [--stats]
"""

from __future__ import annotations

import argparse
import bisect
import pathlib
import re
import struct
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
DSP_DIR = REPO_ROOT / "tools" / "dsp"
OUT_TSV = REPO_ROOT / "docs" / "re" / "dsp_symbols.tsv"

sys.path.insert(0, str(DSP_DIR))
from dsp_mem import DSPImage  # noqa: E402

DP_BASE = 0x80A569C0  # B14 set in c_int00 @ 0x81220580

# Executable sections from F1FT-14F397-BE.dsp_inflated.bin / dsp_full.dis
CODE_SECTIONS: Dict[str, Tuple[int, int, str]] = {
    ".sec00_text": (0x80000000, 0x80000040, "reset_stub"),
    ".sec04_text": (0x10804A00, 0x10807800, "l2_selftest"),
    ".sec05_text": (0x8121E4C0, 0x8121F1A0, "ti_rts_fp"),
    ".sec07_text": (0x81221000, 0x81221200, "hwi_vectors"),
    ".sec08_text": (0x81217A80, 0x8121E4C0, "ti_dspbios"),
    ".sec09_text": (0x81110220, 0x81201040, "app_text"),
    ".sec13_text": (0x8121FE20, 0x81220820, "ti_dspbios_init"),
    ".sec14_text": (0x8121F1A0, 0x8121FE20, "ti_rtdx"),
}

LINE_RE = re.compile(
    r"^([0-9a-f]{8})\s+([0-9a-f]{4,8})\s+(\|\|)?\s*(\[[ !AB0-9]+\])?\s*([A-Za-z0-9._]+)\s*(.*)$"
)

# ---------------------------------------------------------------------------
# Curated verified anchors (seeded from WS1, WS2, WS3, WS4, WS6, WS7 docs
# and direct disassembly verification).
# Format: addr -> (name, layer, subsystem, source_tu, confidence, notes)
# ---------------------------------------------------------------------------
VERIFIED_FUNC_ANCHORS: Dict[int, Tuple[str, str, str, str, str, str]] = {
    # Sec 0: Reset stub
    0x80000000: ("_reset_stub", "TI_DSPBIOS", "TI_DSPBIOS", "boot_stub", "VERIFIED", "Boot-table entry point; disables IER and jumps to c_int00 (0x81220560)"),
    # Sec 4: L2 CPU self-test (WS1 §6.2)
    0x10804A00: ("L2_SelfTest_1_AluShiftMem", "CONT_APP", "DSP_L2_SELFTEST", "l2_cpu_selftest.asm", "VERIFIED", "CPU self-test #1: ALU/shift/compare/64-bit load-store/branch/CALLP checks (86 error exits)"),
    0x10805A80: ("L2_SelfTest_2_MultiplierGalois", "CONT_APP", "DSP_L2_SELFTEST", "l2_cpu_selftest.asm", "VERIFIED", "CPU self-test #2: MPY/DOTP/Galois multiplier unit checks (76 error exits)"),
    0x10806A20: ("L2_SelfTest_4_SatArithCSR", "CONT_APP", "DSP_L2_SELFTEST", "l2_cpu_selftest.asm", "VERIFIED", "CPU self-test #4: SADDUS2/SADDSUB/SSHL saturating arithmetic & CSR SAT checks"),
    0x10806DE0: ("L2_SelfTest_3_BitNorm", "CONT_APP", "DSP_L2_SELFTEST", "l2_cpu_selftest.asm", "VERIFIED", "CPU self-test #3: NORM/CLR/SHL/SUB/XOR checks (6 error exits)"),
    0x10807100: ("L2_SelfTest_0_LoadStoreAddr", "CONT_APP", "DSP_L2_SELFTEST", "l2_cpu_selftest.asm", "VERIFIED", "CPU self-test #0: LDW/LDH/LDB/STW/STH/STB addressing checks on 0x10807C80"),
    0x108073C0: ("L2_SelfTest_6_40BitAddSub", "CONT_APP", "DSP_L2_SELFTEST", "l2_cpu_selftest.asm", "VERIFIED", "CPU self-test #6: 40-bit ADDU/SUBU checks (4 error exits)"),
    0x10807540: ("L2_SelfTest_Dispatch", "CONT_APP", "DSP_L2_SELFTEST", "l2_cpu_selftest.asm", "VERIFIED", "L2 self-test dispatcher; called from TSK_MON via 0x81201020 trampoline; selects test 0..6 via [0x80A575C4]"),
    0x108076A0: ("L2_SelfTest_5_CondBranchReg", "CONT_APP", "DSP_L2_SELFTEST", "l2_cpu_selftest.asm", "VERIFIED", "CPU self-test #5: conditional execution & branch-on-register checks (exits 97..98)"),

    # Sec 9: Core Continental Lane Detection pipeline (WS4, WS6, WS7)
    0x811161A4: ("LaneDetectionAlgo_TrackObstacles", "CONT_APP", "DSP_LANE_OBSTACLE", "src\\kernel\\LaneDetectionAlgoTLB.cpp", "VERIFIED", "Pipeline stage 10 (TrackObstacles): invokes LDObstacleTracker for internal edge masking"),
    0x81117ED4: ("LaneDetectionAlgo_TrackMarkerHeights", "CONT_APP", "DSP_LANE_TRACKER", "src\\kernel\\LaneDetectionAlgoTLB.cpp", "VERIFIED", "Pipeline stage 15 (TrackMarkerHeights): gated by ctx+0x89C=1; calls LDDashedSegmentTracker"),
    0x81122878: ("LaneDetectionAlgo_TrackLB", "CONT_APP", "DSP_LANE_TRACKER", "src\\kernel\\LaneDetectionAlgoTLB.cpp", "VERIFIED", "Pipeline stage 9 (TrackLB): predicts/projects/associates/updates lane boundary tracks"),
    0x81128BE0: ("LaneDetectionAlgo_NewLBTracks", "CONT_APP", "DSP_LANE_TRACKER", "src\\kernel\\LaneDetectionAlgoTLB.cpp", "VERIFIED", "Pipeline stage 21 (NewLBTracks): initializes new lane boundary tracks"),
    0x8112F12C: ("LaneDetectionAlgo_MarkerTypeDetermination", "CONT_APP", "DSP_LANE_TRACKER", "src\\kernel\\LaneDetectionAlgoTLB.cpp", "VERIFIED", "Pipeline stage 11 (MarkerTypeDetermination): dashed/solid classifier (0.70 ratio, 25.0m hysteresis)"),
    0x8113004C: ("LaneDetectionAlgo_MarkerConfidence", "CONT_APP", "DSP_LANE_TRACKER", "src\\kernel\\LaneDetectionAlgoTLB.cpp", "VERIFIED", "Pipeline stage 12 (MarkerConfidence): computes per-marker confidence"),
    0x81131C04: ("LaneDetectionAlgo_YawRateEstimation", "CONT_APP", "DSP_LANE_TRACKER", "src\\kernel\\LaneDetectionAlgo.cpp", "VERIFIED", "Pipeline stage 16 (YawRateEstimation): calls LDYawRateEstimator"),
    0x81137E20: ("LaneDetectionAlgo_InitPreprocess", "CONT_APP", "DSP_LANE_FEATURES_CANNY", "src\\kernel\\LaneDetectionAlgo.cpp", "VERIFIED", "Pipeline stage 3 (InitPreprocess): default branch when ctx+0x888==0"),
    0x8113A298: ("LaneDetectionAlgo_LaneTrackerStep", "CONT_APP", "DSP_LANE_TRACKER", "src\\kernel\\LaneDetectionAlgo.cpp", "VERIFIED", "Pipeline stage 14 (LaneTracker): invokes LDLaneTracker"),
    0x8113D240: ("LaneDetectionAlgo_UpdateLane", "CONT_APP", "DSP_LANE_TRACKER", "src\\kernel\\LaneDetectionAlgo.cpp", "VERIFIED", "Pipeline stage 24 (UpdateLane): fuses FDLAlgo output (ctx+0xD8C20..4C) into Lane (1.80..5.50m gate)"),
    0x811456D8: ("LaneDetectionAlgo_AmbiguousSituations", "CONT_APP", "DSP_LANE_TRACKER", "src\\kernel\\LaneDetectionAlgo.cpp", "VERIFIED", "Pipeline stage 17 (Ambiguous Situations): detects roadworks/ambiguous lane states; DP[485..486]"),
    0x8114708C: ("LaneDetectionAlgo_ConfidenceCalculation", "CONT_APP", "DSP_LANE_TRACKER", "src\\kernel\\LaneDetectionAlgo.cpp", "VERIFIED", "Pipeline stage 18 (ConfidenceCalculation): LUT 0x81110040 + view-range scaling [0.59, 1.0]"),
    0x8114B430: ("LaneDetectionAlgo_AutoCalibrate", "CONT_APP", "DSP_AUTOCAL_BLOCKAGE", "src\\kernel\\LaneDetectionAlgo.cpp", "VERIFIED", "Pipeline stage 19 (AutoCalibrate): gated by ctx+0x880=1; online pitch/yaw/roll alignment"),
    0x8114CEF4: ("LaneDetectionAlgo_AutoCalibrateDisabled", "CONT_APP", "DSP_AUTOCAL_BLOCKAGE", "src\\kernel\\LaneDetectionAlgo.cpp", "VERIFIED", "Pipeline stage 19 fallback when ctx+0x880==0"),
    0x8114D084: ("LaneDetectionAlgo_ApplyTrackedPitchA", "CONT_APP", "DSP_AUTOCAL_BLOCKAGE", "src\\kernel\\LaneDetectionAlgo.cpp", "VERIFIED", "Pipeline stage 22 (ApplyTrackedPitch) part 1"),
    0x8114DA14: ("LaneDetectionAlgo_ApplyTrackedPitchB", "CONT_APP", "DSP_AUTOCAL_BLOCKAGE", "src\\kernel\\LaneDetectionAlgo.cpp", "VERIFIED", "Pipeline stage 22 (ApplyTrackedPitch) part 2"),
    0x8114DED0: ("LaneDetectionAlgo_ProcessFrame", "CONT_APP", "DSP_LANE_TRACKER", "src\\kernel\\LaneDetectionAlgo.cpp", "VERIFIED", "Master 25-stage lane detection pipeline; A11 = ctx 0x8081F298; PROFILE_STOP labels"),
    0x811554CC: ("LaneDetectionAlgoInit_Init", "CONT_APP", "DSP_LANE_TRACKER", "src\\kernel\\LaneDetectionAlgoInit.cpp", "VERIFIED", "Initializes lane ctx 0x8081F298 ROM thresholds (0.07..0.60m, 1.80..5.50m, min_thresh=18, max=500) & 11 gates"),
    0x811598EC: ("LaneDetectionAlgoInit_StaticMethod", "CONT_APP", "DSP_LANE_TRACKER", "src\\kernel\\LaneDetectionAlgoInit.cpp", "VERIFIED", "Method pointer stored in static pair 0x8091BB50 with ctx 0x8081F298"),
    0x8115B770: ("LDFeatures_FindLaneBoundsPost", "CONT_APP", "DSP_LANE_FEATURES_CANNY", "src\\kernel\\LaneDetectionAlgoFeatures.cpp", "VERIFIED", "Pipeline stage 13 (FindLaneBounds) post-pass"),
    0x8115BA90: ("LDFeatures_GroupFeatures", "CONT_APP", "DSP_LANE_FEATURES_CANNY", "src\\kernel\\LaneDetectionAlgoFeatures.cpp", "VERIFIED", "Pipeline stage 8 (Group): groups extracted edge pairs into candidate lane segments"),
    0x8115C224: ("LDFeatures_FindLaneBounds", "CONT_APP", "DSP_LANE_FEATURES_CANNY", "src\\kernel\\LaneDetectionAlgoFeatures.cpp", "VERIFIED", "Pipeline stage 13 (FindLaneBounds): pos-neg edge-pair matcher with 3/4..5/4 width tolerance"),
    0x8115CAA0: ("LDFeatures_InitPreprocessAlt", "CONT_APP", "DSP_LANE_FEATURES_CANNY", "src\\kernel\\LaneDetectionAlgoFeatures.cpp", "VERIFIED", "Pipeline stage 3 alt branch (disabled: ctx+0x888==0)"),
    0x8115D304: ("LDFeatures_ThresholdPrep", "CONT_APP", "DSP_LANE_FEATURES_CANNY", "src\\kernel\\LaneDetectionAlgoFeatures.cpp", "VERIFIED", "Pipeline stage 5 (Threshold) preparation"),
    0x8115D344: ("LDFeatures_ExtractCore", "CONT_APP", "DSP_LANE_FEATURES_CANNY", "src\\kernel\\LaneDetectionAlgoFeatures.cpp", "VERIFIED", "Inner feature extractor invoked by 0x8115FB24"),
    0x8115FB24: ("LDFeatures_Extract", "CONT_APP", "DSP_LANE_FEATURES_CANNY", "src\\kernel\\LaneDetectionAlgoFeatures.cpp", "VERIFIED", "Pipeline stage 7 (Extract): extracts lane marking edges (0.07..0.60m gate)"),
    0x8115FE24: ("LDFeatures_ExtractPass2", "CONT_APP", "DSP_LANE_FEATURES_CANNY", "src\\kernel\\LaneDetectionAlgoFeatures.cpp", "VERIFIED", "Pipeline stage 7 second pass when ctx+0x890==1"),
    0x81160D00: ("LDFeatures_AdaptiveThreshold", "CONT_APP", "DSP_LANE_FEATURES_CANNY", "src\\kernel\\LaneDetectionAlgoFeatures.cpp", "VERIFIED", "Pipeline stage 5 (Threshold): trunc(3.0f*sqrt(E)), floor 18 (9 if ctx+0x70C), tracked 3/8*contrast, cap 500; T3.2 patch @ 0x81160D54"),
    0x81161F80: ("LDFeatures_CannyEdgeDetect", "CONT_APP", "DSP_LANE_FEATURES_CANNY", "src\\kernel\\LaneDetectionAlgoFeatures.cpp", "VERIFIED", "Pipeline stage 6 (Canny): runs Canny edge detector using adaptive thresholds at ctx+0x6DC..6E8"),
    0x8116F040: ("FDLAlgo_Process", "CONT_APP", "DSP_LANE_FDL_CLOTHOID", "src\\kernel\\FDLAlgo.cpp", "VERIFIED", "Pipeline stage 23 (FDLAlgo): active clothoid lane fusion (ctx+0x894=1); writes ctx+0xD8C20..4C"),
    0x811A0024: ("LDPreprocess_Run", "CONT_APP", "DSP_LANE_FEATURES_CANNY", "src\\kernel\\LDPreprocess.cpp", "VERIFIED", "Pipeline stage 4 (Preprocess): gated by ctx+0x890=1"),
    0x811AE940: ("LD_Step", "CONT_APP", "DSP_LANE_TRACKER", "ld_wrapper.cpp", "VERIFIED", "Per-frame LD step wrapper: calls LaneDetectionInput::SetImage (0x811EEF60) then LaneDetectionAlgo_ProcessFrame (0x8114DED0)"),
    0x811B0670: ("LD_Init", "CONT_APP", "DSP_LANE_TRACKER", "ld_wrapper.cpp", "VERIFIED", "Initializes LD subsystem (39 args -> LaneDetectionParam::Set 0x811E83A8 -> LaneDetectionAlgoInit 0x811554CC)"),
    0x811B0EEC: ("LD_GetOutput", "CONT_APP", "DSP_LANE_TRACKER", "ld_wrapper.cpp", "VERIFIED", "Extracts LD output fields (incl. LR pitch 0x8081ED64 & blockage 0x8081F288/0x8081ED54) for packer 0x811E5514"),
    0x811B8560: ("LaneDetectionAlgoBlockage_Run", "CONT_APP", "DSP_AUTOCAL_BLOCKAGE", "src\\kernel\\LaneDetectionAlgoBlockage.cpp", "VERIFIED", "Pipeline stage 20 (Blockage): 16x24 tile 3-state hysteresis FSM (0/1/2), gated by ctx+0x898=1; thresholds 35.0f/16000/15.0f"),

    # Sign Recognition (TSR / SR*) & Camera Calibration / Signal Monitor
    0x8118AB80: ("CamCalib_InitOrSolve", "CONT_APP", "DSP_AUTOCAL_BLOCKAGE", "cam_calib_math.c", "VERIFIED", "Online camera extrinsic calibration solver called from 0x811BF700 with optical center (376.0, 240.0)"),
    0x8118B690: ("CamCalib_UpdateModel", "CONT_APP", "DSP_AUTOCAL_BLOCKAGE", "cam_calib_math.c", "VERIFIED", "Camera extrinsic calibration update called from 0x811BF730"),
    0x8118EF68: ("CamCalib_EvalStep", "CONT_APP", "DSP_AUTOCAL_BLOCKAGE", "cam_calib_math.c", "VERIFIED", "Camera calibration evaluation step called from 0x811BF7D0/860/8C4"),
    0x811B35A0: ("SR_PostProcessAndPack", "CONT_APP", "DSP_SR_SIGN_REC", "sr_main.c", "VERIFIED", "Sign Recognition post-processing & supplemental TSR block builder (obj 0x804D2A18)"),
    0x811B4948: ("SR_InitOrConfig", "CONT_APP", "DSP_SR_SIGN_REC", "sr_main.c", "VERIFIED", "SR init/control entry taking vision instance 0x804D2A18"),
    0x811B4FD8: ("SR_BuildResultTable", "CONT_APP", "DSP_SR_SIGN_REC", "sr_main.c", "VERIFIED", "Builds TSR result table (up to 8x0x6C records) at 0x8081E820 from 0x804D2A18"),
    0x811BDCC0: ("SR_PublishToStaging", "CONT_APP", "DSP_SR_SIGN_REC", "sr_app_adapter.c", "VERIFIED", "Copies TSR output + supplemental blocks (0x80A52B3C..EF8) and updates Blk4 heartbeat (0x80A53BC8, period=66)"),
    0x811BDDA4: ("SigMon_InitDescriptors", "CONT_APP", "DSP_UART_MEAS_MON", "sig_monitor.c", "VERIFIED", "Copies 46x0x30 signal plausibility monitor descriptors from 0x81104D40 to 0x8081DF1C"),
    0x811BE16C: ("SigMon_CheckIntSignal", "CONT_APP", "DSP_UART_MEAS_MON", "sig_monitor.c", "VERIFIED", "Integer signal plausibility/timeout monitor check"),
    0x811BE9C0: ("SigMon_CheckFloatSignal", "CONT_APP", "DSP_UART_MEAS_MON", "sig_monitor.c", "VERIFIED", "Float signal plausibility/timeout monitor check"),
    0x811BEF14: ("SigMon_RunCycle", "CONT_APP", "DSP_UART_MEAS_MON", "sig_monitor.c", "VERIFIED", "Master 46-signal plausibility & calibration monitor loop (38+ callees)"),
    0x811C1E0C: ("LDMatrix_CheckedAccess", "CONT_APP", "DSP_LANE_TRACKER", "src\\kernel\\LDMatrix.cpp", "VERIFIED", "Bounds-checked LDMatrix element access / op (59+ callers)"),
    0x811C3470: ("LDMatrix_CoreHelper", "CONT_APP", "DSP_LANE_TRACKER", "src\\kernel\\LDMatrix.cpp", "VERIFIED", "Core LDMatrix helper (66+ callers)"),

    # CCDC / ROI / Video tasks & drivers (WS1, WS3, WS7)
    0x811C99F0: ("CCDC_InitFrameBufferPool", "CONT_APP", "DSP_CCDC_ROI_VIDEO", "ccdc_task.c", "VERIFIED", "Initializes 7x752x480x2 frame buffers (0x80000E00..0x804D2A00, stride 0xB0400) & 7 descriptors (0x80000C08..DC7)"),
    0x811C9C48: ("CCDC_CalcStripBrightness", "CONT_APP", "DSP_CCDC_ROI_VIDEO", "ccdc_task.c", "VERIFIED", "Computes diagnostic strip average brightness into 0x80000178"),
    0x811C9F08: ("TSK_ccdc_entry", "CONT_APP", "DSP_CCDC_ROI_VIDEO", "ccdc_task.c", "VERIFIED", "DSP/BIOS TSK_ccdc (prio 10): opens /CCDC, manages 7-buffer ring & 4-slot pinned FIFO at 0x80000100"),
    0x811D1820: ("CCDC_mdControlChan", "TI_EDMA3_IOM_DRV", "TI_EDMA3_IOM_DRV", "iom_ccdc_drv.c", "VERIFIED", "/CCDC IOM_Fxns.mdControlChan"),
    0x811D197C: ("CCDC_mdBindDev", "TI_EDMA3_IOM_DRV", "TI_EDMA3_IOM_DRV", "iom_ccdc_drv.c", "VERIFIED", "/CCDC IOM_Fxns.mdBindDev"),
    0x811D19C0: ("CCDC_mdCreateChan", "TI_EDMA3_IOM_DRV", "TI_EDMA3_IOM_DRV", "iom_ccdc_drv.c", "VERIFIED", "/CCDC IOM_Fxns.mdCreateChan: configures VPFE CCDC 0x01C70400 for 752x480 10-bit raw"),
    0x811D1EF0: ("CCDC_mdDeleteChan", "TI_EDMA3_IOM_DRV", "TI_EDMA3_IOM_DRV", "iom_ccdc_drv.c", "VERIFIED", "/CCDC IOM_Fxns.mdDeleteChan"),
    0x811D1FAC: ("CCDC_mdSubmitChan", "TI_EDMA3_IOM_DRV", "TI_EDMA3_IOM_DRV", "iom_ccdc_drv.c", "VERIFIED", "/CCDC IOM_Fxns.mdSubmitChan"),
    0x811D2354: ("CCDC_VD0_Isr", "TI_EDMA3_IOM_DRV", "TI_EDMA3_IOM_DRV", "iom_ccdc_drv.c", "VERIFIED", "/CCDC extra op #1: VD0 ISR (line 480)"),
    0x811D2488: ("CCDC_VD1_Isr", "TI_EDMA3_IOM_DRV", "TI_EDMA3_IOM_DRV", "iom_ccdc_drv.c", "VERIFIED", "/CCDC extra op #2: VD1 ISR (line 49); writes SDR_ADDR 0x01C7042C"),
    0x811D2BD0: ("CCDC_DevInit", "TI_EDMA3_IOM_DRV", "TI_EDMA3_IOM_DRV", "iom_ccdc_drv.c", "VERIFIED", "DEV init entry for /CCDC (from 0x80A56DEC table)"),
    0x811D5260: ("ROI_BuildListCore", "CONT_APP", "DSP_CCDC_ROI_VIDEO", "roi_manager.c", "VERIFIED", "Core ROI list builder invoked by TSK_ROI_BuildRoiList"),
    0x811D56B8: ("ROI_InitDmaChannels", "CONT_APP", "DSP_CCDC_ROI_VIDEO", "roi_manager.c", "VERIFIED", "Allocates EDMA3 channels via 0x811F8D4C"),
    0x811D5AD0: ("TSK_ROI_DMAJobHandler_entry", "CONT_APP", "DSP_CCDC_ROI_VIDEO", "roi_manager.c", "VERIFIED", "DSP/BIOS TSK_ROI_DMAJobHandler (prio 11): dispatches EDMA3 ROI copy jobs via 0x811F8E10"),
    0x811D6298: ("TSK_ROI_BuildRoiList_entry", "CONT_APP", "DSP_CCDC_ROI_VIDEO", "roi_manager.c", "VERIFIED", "DSP/BIOS TSK_ROI_BuildRoiList (prio 11): manages ROI requests from LD/TSR"),

    # UART0 / MCASP / VPBE IOM drivers (WS1 §2)
    0x811DB1E0: ("UART0_mdUnBindDev", "TI_EDMA3_IOM_DRV", "TI_EDMA3_IOM_DRV", "iom_uart_drv.c", "VERIFIED", "/UART0 IOM_Fxns.mdUnBindDev"),
    0x811DB260: ("UART0_mdSubmitChan", "TI_EDMA3_IOM_DRV", "TI_EDMA3_IOM_DRV", "iom_uart_drv.c", "VERIFIED", "/UART0 IOM_Fxns.mdSubmitChan"),
    0x811DB2E2: ("UART0_mdDeleteChan", "TI_EDMA3_IOM_DRV", "TI_EDMA3_IOM_DRV", "iom_uart_drv.c", "VERIFIED", "/UART0 IOM_Fxns.mdDeleteChan (compact16 entry)"),
    0x811DB3A4: ("UART0_mdCreateChan", "TI_EDMA3_IOM_DRV", "TI_EDMA3_IOM_DRV", "iom_uart_drv.c", "VERIFIED", "/UART0 IOM_Fxns.mdCreateChan"),
    0x811DB5F2: ("UART0_mdControlChan", "TI_EDMA3_IOM_DRV", "TI_EDMA3_IOM_DRV", "iom_uart_drv.c", "VERIFIED", "/UART0 IOM_Fxns.mdControlChan (compact16 entry)"),
    0x811DBB50: ("UART0_mdBindDev", "TI_EDMA3_IOM_DRV", "TI_EDMA3_IOM_DRV", "iom_uart_drv.c", "VERIFIED", "/UART0 IOM_Fxns.mdBindDev"),
    0x811E0C54: ("MCASP_DevInit", "TI_EDMA3_IOM_DRV", "TI_EDMA3_IOM_DRV", "iom_mcasp_drv.c", "VERIFIED", "DEV init entry for /MCASP (from 0x80A56DEC table)"),
    0x811E0C56: ("MCASP_mdBindDev", "TI_EDMA3_IOM_DRV", "TI_EDMA3_IOM_DRV", "iom_mcasp_drv.c", "VERIFIED", "/MCASP IOM_Fxns.mdBindDev (compact16 entry)"),
    0x811E0CA0: ("MCASP_mdControlChan", "TI_EDMA3_IOM_DRV", "TI_EDMA3_IOM_DRV", "iom_mcasp_drv.c", "VERIFIED", "/MCASP IOM_Fxns.mdControlChan"),
    0x811E0CC0: ("MCASP_mdCreateChan", "TI_EDMA3_IOM_DRV", "TI_EDMA3_IOM_DRV", "iom_mcasp_drv.c", "VERIFIED", "/MCASP IOM_Fxns.mdCreateChan"),
    0x811E0FB0: ("MCASP_mdDeleteChan", "TI_EDMA3_IOM_DRV", "TI_EDMA3_IOM_DRV", "iom_mcasp_drv.c", "VERIFIED", "/MCASP IOM_Fxns.mdDeleteChan"),
    0x811E1290: ("MCASP_mdSubmitChan", "TI_EDMA3_IOM_DRV", "TI_EDMA3_IOM_DRV", "iom_mcasp_drv.c", "VERIFIED", "/MCASP IOM_Fxns.mdSubmitChan"),
    0x811EA3C0: ("VPBE_mdControlChan", "TI_EDMA3_IOM_DRV", "TI_EDMA3_IOM_DRV", "iom_vpbe_drv.c", "VERIFIED", "/VPBE IOM_Fxns.mdControlChan (unused at runtime)"),
    0x811EA3E4: ("VPBE_mdBindDev", "TI_EDMA3_IOM_DRV", "TI_EDMA3_IOM_DRV", "iom_vpbe_drv.c", "VERIFIED", "/VPBE IOM_Fxns.mdBindDev"),
    0x811EA42C: ("VPBE_mdCreateChan", "TI_EDMA3_IOM_DRV", "TI_EDMA3_IOM_DRV", "iom_vpbe_drv.c", "VERIFIED", "/VPBE IOM_Fxns.mdCreateChan"),
    0x811EA698: ("VPBE_mdDeleteChan", "TI_EDMA3_IOM_DRV", "TI_EDMA3_IOM_DRV", "iom_vpbe_drv.c", "VERIFIED", "/VPBE IOM_Fxns.mdDeleteChan"),
    0x811EA758: ("VPBE_mdSubmitChan", "TI_EDMA3_IOM_DRV", "TI_EDMA3_IOM_DRV", "iom_vpbe_drv.c", "VERIFIED", "/VPBE IOM_Fxns.mdSubmitChan"),
    0x811EA828: ("VPBE_ExtraOp1", "TI_EDMA3_IOM_DRV", "TI_EDMA3_IOM_DRV", "iom_vpbe_drv.c", "VERIFIED", "/VPBE IOM_Fxns extra op #1"),
    0x811EA944: ("VPBE_ExtraOp2", "TI_EDMA3_IOM_DRV", "TI_EDMA3_IOM_DRV", "iom_vpbe_drv.c", "VERIFIED", "/VPBE IOM_Fxns extra op #2"),
    0x811EAB78: ("VPBE_DevInit", "TI_EDMA3_IOM_DRV", "TI_EDMA3_IOM_DRV", "iom_vpbe_drv.c", "VERIFIED", "DEV init entry for /VPBE (from 0x80A56DEC table)"),

    # TI EDMA3 LLD & RM (WS1 §7.4)
    0x8118F460: ("EDMA3_DRV_setTransferParams", "TI_EDMA3_IOM_DRV", "TI_EDMA3_IOM_DRV", "ti_edma3_drv.c", "VERIFIED", "EDMA3 LLD: sets A/B/C transfer counts (WS1 §7.4)"),
    0x8118F580: ("EDMA3_DRV_setSrcParams", "TI_EDMA3_IOM_DRV", "TI_EDMA3_IOM_DRV", "ti_edma3_drv.c", "VERIFIED", "EDMA3 LLD: sets source address & mode"),
    0x8118F740: ("EDMA3_DRV_setSrcIndex", "TI_EDMA3_IOM_DRV", "TI_EDMA3_IOM_DRV", "ti_edma3_drv.c", "VERIFIED", "EDMA3 LLD: sets source B/C index"),
    0x8118FC4C: ("EDMA3_DRV_setOptField", "TI_EDMA3_IOM_DRV", "TI_EDMA3_IOM_DRV", "ti_edma3_drv.c", "VERIFIED", "EDMA3 LLD: sets PaRAM OPT bitfield (24 callers)"),
    0x8118FFC0: ("EDMA3_DRV_setDestParams", "TI_EDMA3_IOM_DRV", "TI_EDMA3_IOM_DRV", "ti_edma3_drv.c", "VERIFIED", "EDMA3 LLD: sets destination address & mode"),
    0x81190188: ("EDMA3_DRV_setDestIndex", "TI_EDMA3_IOM_DRV", "TI_EDMA3_IOM_DRV", "ti_edma3_drv.c", "VERIFIED", "EDMA3 LLD: sets destination B/C index"),
    0x81190AB8: ("EDMA3_DRV_requestChannel", "TI_EDMA3_IOM_DRV", "TI_EDMA3_IOM_DRV", "ti_edma3_drv.c", "VERIFIED", "EDMA3 LLD: allocates DMA channel & TCC (1002/1004=any)"),
    0x811915E0: ("EDMA3_DRV_open", "TI_EDMA3_IOM_DRV", "TI_EDMA3_IOM_DRV", "ti_edma3_drv.c", "VERIFIED", "EDMA3 LLD: opens driver instance -> handle [0x80A57AA8]"),
    0x811922A0: ("EDMA3_DRV_enableTransfer", "TI_EDMA3_IOM_DRV", "TI_EDMA3_IOM_DRV", "ti_edma3_drv.c", "VERIFIED", "EDMA3 LLD: triggers manual/event DMA transfer"),
    0x81192588: ("EDMA3_DRV_create", "TI_EDMA3_IOM_DRV", "TI_EDMA3_IOM_DRV", "ti_edma3_drv.c", "VERIFIED", "EDMA3 LLD: creates controller instance 0 from config 0x80A52098 (stride 0x2D4)"),
    0x811A41B0: ("EDMA3_RM_tcErrorIsr", "TI_EDMA3_IOM_DRV", "TI_EDMA3_IOM_DRV", "ti_edma3_rm.c", "VERIFIED", "EDMA3 TC error ISR plugged on system event 38+"),
    0x811A43E4: ("EDMA3_RM_complIsr", "TI_EDMA3_IOM_DRV", "TI_EDMA3_IOM_DRV", "ti_edma3_rm.c", "VERIFIED", "EDMA3 completion ISR plugged on system event 36"),
    0x811A48D0: ("EDMA3_RM_ccErrorIsr", "TI_EDMA3_IOM_DRV", "TI_EDMA3_IOM_DRV", "ti_edma3_rm.c", "VERIFIED", "EDMA3 CC error ISR plugged on system event 37"),

    # Lane adapter, Param, Output, Staging, Monitor, ROI workers, MEAS, UART, ACTL/HPI (WS1, WS2, WS4, WS6, WS7)
    0x811D7878: ("CalBank_InitFromCinit", "CONT_APP", "DSP_ACTL_HPI_MSGQ", "param_banks.c", "VERIFIED", "Copies 940B (235 floats) vehicle/camera geometry ROM defaults 0x80A4E388 -> 0x80A53820"),
    0x811D7DC0: ("CalBank_SetPixelSize", "CONT_APP", "DSP_ACTL_HPI_MSGQ", "param_banks.c", "VERIFIED", "Provider setter for pixel size @ 0x80A538B4"),
    0x811D8274: ("CalBank_GetPrincipalAxis", "CONT_APP", "DSP_ACTL_HPI_MSGQ", "param_banks.c", "VERIFIED", "Getter for CALI principal axis X/Y"),
    0x811D82A4: ("CalBank_GetPixelSize", "CONT_APP", "DSP_ACTL_HPI_MSGQ", "param_banks.c", "VERIFIED", "Getter for CALI pixel size @ 0x80A538B4"),
    0x811D83F0: ("CalBank_GetFocalLength", "CONT_APP", "DSP_ACTL_HPI_MSGQ", "param_banks.c", "VERIFIED", "Getter for CALI focal length @ 0x80A538D4"),
    0x811E2AA8: ("LD_Adapter_SanitizeSpeed", "CONT_APP", "DSP_LANE_TRACKER", "ld_app_adapter.c", "VERIFIED", "Validates speed in [-27.7, +83.3] m/s (0.10/0.20 fallback, DTC 0x3402); NO low-speed gate"),
    0x811E2BAC: ("LD_Adapter_UpdateAutoAlign", "CONT_APP", "DSP_AUTOCAL_BLOCKAGE", "ld_app_adapter.c", "VERIFIED", "Updates auto-alignment staging via 0x811E8F54 / 0x811E8F20"),
    0x811E2CEC: ("LD_Adapter_BuildConfig", "CONT_APP", "DSP_LANE_TRACKER", "ld_app_adapter.c", "VERIFIED", "Builds 28-word LD config at 0x80A56190 (camera/vehicle geometry + hardcoded gate flags)"),
    0x811E3314: ("LD_Adapter_InitAndRegisterROI", "CONT_APP", "DSP_CCDC_ROI_VIDEO", "ld_app_adapter.c", "VERIFIED", "Initializes LD config and registers MHLaneROIdefine"),
    0x811E5514: ("LD_PackOutput35Words", "CONT_APP", "DSP_LANE_TRACKER", "ld_app_adapter.c", "VERIFIED", "Packs 35-word (0x8C B) Lane Detection output struct for 0x80A52610 / 0x2010; T3.0/T3.3 hook target"),
    0x811E5C50: ("pinit_Ctor_811E5C50", "CONT_APP", "DSP_LANE_TRACKER", "ld_app_adapter.c", "VERIFIED", ".pinit C++ static constructor #2"),
    0x811E5C8C: ("LD_Adapter_InvokeInit", "CONT_APP", "DSP_LANE_TRACKER", "ld_app_adapter.c", "VERIFIED", "Populates 39-arg list with hardcoded FDL/Blockage/MarkerHeight=1 flags -> calls LD_Init 0x811B0670"),
    0x811E5E40: ("LD_FrameCallback", "CONT_APP", "DSP_LANE_TRACKER", "ld_app_adapter.c", "VERIFIED", "Per-frame LD ROI callback: calls LD_Step (0x811AE940) and LD_PackOutput35Words (0x811E5514) @ 0x811E5EB8"),
    0x811E722C: ("CRC32_IEEE_Slice8_Core", "CONT_APP", "DSP_UART_MEAS_MON", "crc32_ieee.c", "VERIFIED", "zlib IEEE CRC-32 slicing-by-8 using tables 0x810FC270..0x810FDE70 (CODE SEG integrity check)"),
    0x811E7460: ("CRC32_IEEE_Compute", "CONT_APP", "DSP_UART_MEAS_MON", "crc32_ieee.c", "VERIFIED", "IEEE CRC-32 entry point used by TSK_MON CODE SEG check"),
    0x811E83A8: ("LaneDetectionParam_Set", "CONT_APP", "DSP_LANE_TRACKER", "src\\kernel\\LaneDetectionParam.cpp", "VERIFIED", "Populates LaneDetectionParam fields and advances state 1 -> 2"),
    0x811E8640: ("LaneDetectionParam_Init", "CONT_APP", "DSP_LANE_TRACKER", "src\\kernel\\LaneDetectionParam.cpp", "VERIFIED", "Initializes LaneDetectionParam state 0 -> 1"),
    0x811E8940: ("LaneDetectionParam_GetFlags", "CONT_APP", "DSP_LANE_TRACKER", "src\\kernel\\LaneDetectionParam.cpp", "VERIFIED", "Copies 11 gate flags param[15..25] -> ctx+0x87C..0x8A4"),
    0x811E8BE0: ("Staging_SetLaneOutput", "CONT_APP", "DSP_ACTL_HPI_MSGQ", "ipc_staging_ld.c", "VERIFIED", "Copies 35-word LD output into 0x80A52610 + valid word 0x80A5269C"),
    0x811E8DF4: ("Provider_0x0D_Set", "CONT_APP", "DSP_ACTL_HPI_MSGQ", "ipc_staging_ld.c", "VERIFIED", "0x3010 provider 0x0D setter -> 0x80A526FC"),
    0x811E8F20: ("Staging_SetAutoAlignStatus", "CONT_APP", "DSP_ACTL_HPI_MSGQ", "ipc_staging_ld.c", "VERIFIED", "Writes auto-alignment status pair -> 0x80A526B4 + valid 0x80A526BC"),
    0x811E8F54: ("Staging_SetAutoAlignData", "CONT_APP", "DSP_ACTL_HPI_MSGQ", "ipc_staging_ld.c", "VERIFIED", "Writes 4-word auto-alignment data -> 0x80A526A0 + valid 0x80A526B0"),
    0x811E8F98: ("Staging_Init0x3010Defaults", "CONT_APP", "DSP_ACTL_HPI_MSGQ", "ipc_staging_ld.c", "VERIFIED", "Copies 1148B ROM defaults 0x80A4E730 -> live 0x3010 mirror 0x80A526C0..B3B"),
    0x811E904C: ("Staging_GetLaneOutput", "CONT_APP", "DSP_ACTL_HPI_MSGQ", "ipc_staging_ld.c", "VERIFIED", "Copies 35-word LD output from 0x80A52610 for 0x2010 packer & SigMon"),
    0x811E90D0: ("Provider_05_AHB_Get_DEAD", "CONT_APP", "DSP_ACTL_HPI_MSGQ", "ipc_staging_ld.c", "VERIFIED", "DEAD getter (0 callers) for 0x3010 provider 5 (AHB/IHC 264B @ 0x80A528F4)"),
    0x811E91C0: ("Provider_09_NightLight_Get_DEAD", "CONT_APP", "DSP_ACTL_HPI_MSGQ", "ipc_staging_ld.c", "VERIFIED", "DEAD getter (0 callers) for 0x3010 provider 9 (Night light 120B @ 0x80A527F0)"),
    0x811E93B4: ("Staging_GetAutoAlignStatus", "CONT_APP", "DSP_ACTL_HPI_MSGQ", "ipc_staging_ld.c", "VERIFIED", "Getter for alignment status pair @ 0x80A526B4"),
    0x811E93CC: ("Staging_GetAutoAlignData", "CONT_APP", "DSP_ACTL_HPI_MSGQ", "ipc_staging_ld.c", "VERIFIED", "Getter for 4-word alignment data @ 0x80A526A0"),
    0x811E9600: ("MON_CheckCodeSegCRC", "CONT_APP", "DSP_UART_MEAS_MON", "tsk_mon.c", "VERIFIED", "Computes IEEE CRC-32 of 0x81000000..0x813FFFFF every 15000 ticks vs *(0x10800018); reports err 0x810 only"),
    0x811E970C: ("TSK_MON_entry", "CONT_APP", "DSP_UART_MEAS_MON", "tsk_mon.c", "VERIFIED", "DSP/BIOS TSK_MON (prio 7): runs L2 self-test every 10 cycles (err 0x80F), CODE SEG CRC, sysreg check"),
    0x811EC160: ("LaneDetectionOutput_Update", "CONT_APP", "DSP_LANE_TRACKER", "src\\kernel\\LaneDetectionOutput.cpp", "VERIFIED", "Pipeline stage 25 (Finish): populates LaneDetectionOutput"),
    0x811EC820: ("ROI_PostDmaDone", "CONT_APP", "DSP_CCDC_ROI_VIDEO", "tsk_roi_workers.c", "VERIFIED", "Signals ROI DMA completion to worker MSGQ"),
    0x811ECAAC: ("ROI_WorkerCommonLoop", "CONT_APP", "DSP_CCDC_ROI_VIDEO", "tsk_roi_workers.c", "VERIFIED", "Shared ROI worker body invoked by TSK_ROI_HIGH/MID/LOW"),
    0x811ECD08: ("TSK_ROI_MID_entry", "CONT_APP", "DSP_CCDC_ROI_VIDEO", "tsk_roi_workers.c", "VERIFIED", "DSP/BIOS TSK_ROI_MID (prio 5): waits on DP 0x80A57740, calls 0x811ECAAC"),
    0x811ECDE8: ("TSK_ROI_LOW_entry", "CONT_APP", "DSP_CCDC_ROI_VIDEO", "tsk_roi_workers.c", "VERIFIED", "DSP/BIOS TSK_ROI_LOW (prio 2): waits on DP 0x80A5773C, calls 0x811ECAAC"),
    0x811ECE64: ("TSK_ROI_HIGH_entry", "CONT_APP", "DSP_CCDC_ROI_VIDEO", "tsk_roi_workers.c", "VERIFIED", "DSP/BIOS TSK_ROI_HIGH (prio 4): waits on DP 0x80A57744, calls 0x811ECAAC"),
    0x811ECEE0: ("MEAS_InitL2Buffers", "CONT_APP", "DSP_UART_MEAS_MON", "tsk_meas_asp.c", "VERIFIED", "Zeroes 6x0xC00 L2 MEAS_ASP buffers 0x10800200..0x10804A00"),
    0x811ECFC8: ("MEAS_OpenMcaspAndTable", "CONT_APP", "DSP_UART_MEAS_MON", "tsk_meas_asp.c", "VERIFIED", "Opens /MCASP and initializes MEAS descriptor table (1005 entries)"),
    0x811ED530: ("MEAS_FinalizeSetup", "CONT_APP", "DSP_UART_MEAS_MON", "tsk_meas_asp.c", "VERIFIED", "Finalizes MEAS_ASP one-shot setup"),
    0x811ED560: ("TSK_MEAS_ASP_entry", "CONT_APP", "DSP_UART_MEAS_MON", "tsk_meas_asp.c", "VERIFIED", "DSP/BIOS TSK_MEAS_ASP (prio 15): one-shot MEAS setup (calls 0x811ECEE0, 0x811ECFC8, 0x811ED530)"),
    0x811ED580: ("TS_GetTimestamp", "CONT_APP", "DSP_UART_MEAS_MON", "tsk_meas_asp.c", "VERIFIED", "Returns system timestamp for ERR/MEAS records"),
    0x811EE2C0: ("UART_TxSendPacket", "CONT_APP", "DSP_UART_MEAS_MON", "tsk_uart.c", "VERIFIED", "Transmits UART0 log packet"),
    0x811EE390: ("TSK_UART_TX_entry", "CONT_APP", "DSP_UART_MEAS_MON", "tsk_uart.c", "VERIFIED", "DSP/BIOS TSK_UART_TX (prio 12): UART0 115200 8N1 log transmit loop"),
    0x811EE3D4: ("UART_RxInitState", "CONT_APP", "DSP_UART_MEAS_MON", "tsk_uart.c", "VERIFIED", "Initializes UART0 binary RX state"),
    0x811EE68C: ("UART_RxLoop", "CONT_APP", "DSP_UART_MEAS_MON", "tsk_uart.c", "VERIFIED", "Reads 128B UART0 packets (0xADC0C11A sync), toggles GPIO28 heartbeat every 16 pkts"),
    0x811EE808: ("TSK_UART_RX_entry", "CONT_APP", "DSP_UART_MEAS_MON", "tsk_uart.c", "VERIFIED", "DSP/BIOS TSK_UART_RX (prio 12): opens /UART0, calls 0x811EE3D4 & 0x811EE68C"),
    0x811EE8D0: ("UART0_DevInit", "TI_EDMA3_IOM_DRV", "TI_EDMA3_IOM_DRV", "tsk_uart.c", "VERIFIED", "DEV init entry for /UART0 (from 0x80A56DEC table)"),
    0x811EEF60: ("LaneDetectionInput_SetImage", "CONT_APP", "DSP_LANE_TRACKER", "src\\kernel\\LaneDetectionInput.cpp", "VERIFIED", "Stores raw frame pointer to *(0x8091BAEC) (this=0x8091BAE8 + 4)"),
    0x811EF480: ("LaneDetectionInput_StaticMethod", "CONT_APP", "DSP_LANE_TRACKER", "src\\kernel\\LaneDetectionInput.cpp", "VERIFIED", "Method pointer stored in static pair 0x8091BB5C with 0x8091BAE8"),
    0x811EFD00: ("ERR_ClearErrorCode", "CONT_APP", "DSP_UART_MEAS_MON", "err_dem.c", "VERIFIED", "Clears DSP error code (e.g. 0x810 CODE SEG OK)"),
    0x811EFF30: ("ERR_ReportErrorToHost", "CONT_APP", "DSP_UART_MEAS_MON", "err_dem.c", "VERIFIED", "Reports DSP error code + payload to M32R via 0x0208 (e.g. 0x810 mismatch)"),
    0x811F1220: ("ACTL_SendHostMsg_0x0106", "CONT_APP", "DSP_ACTL_HPI_MSGQ", "actl_ipc.c", "VERIFIED", "Sends startup/control message 0x0106 to HostACTL"),
    0x811F1368: ("ACTL_HandleMsg_0x2008", "CONT_APP", "DSP_ACTL_HPI_MSGQ", "actl_ipc.c", "VERIFIED", "IPC handler for inbound 0x2008 (len 0x2DC): unpacks VDY/CAN/IC telemetry"),
    0x811F13B4: ("ACTL_HandleMsg_0x3012", "CONT_APP", "DSP_ACTL_HPI_MSGQ", "actl_ipc.c", "VERIFIED", "IPC handler for 0x3012 continuation"),
    0x811F1404: ("ACTL_DispatchProviderCallback", "CONT_APP", "DSP_ACTL_HPI_MSGQ", "actl_ipc.c", "VERIFIED", "Dispatches 0x3010 provider ID via tables 0x8110CE60 / 0x8110F200"),
    0x811F1540: ("ACTL_HandleMsg_0x3010", "CONT_APP", "DSP_ACTL_HPI_MSGQ", "actl_ipc.c", "VERIFIED", "IPC handler for inbound 0x3010 param block; replies with 0x3012 continuation"),
    0x811F15E0: ("ACTL_RxDispatchTableScan", "CONT_APP", "DSP_ACTL_HPI_MSGQ", "actl_ipc.c", "VERIFIED", "Scans 12-byte IPC receive dispatch table at 0x8110E250 and invokes handler"),
    0x811F1704: ("ACTL_MainMsgLoop", "CONT_APP", "DSP_ACTL_HPI_MSGQ", "actl_ipc.c", "VERIFIED", "Main message loop of TSK_ACTL_main"),
    0x811F19A4: ("Staging_InitTSRDefaults", "CONT_APP", "DSP_ACTL_HPI_MSGQ", "ipc_staging_tsr.c", "VERIFIED", "Copies 292B TSR defaults 0x80A4E60C -> 0x80A52EFC"),
    0x811F19E8: ("Staging_GetTSRSuppl1", "CONT_APP", "DSP_ACTL_HPI_MSGQ", "ipc_staging_tsr.c", "VERIFIED", "Getter for 3-word TSR supplemental block 0x80A52EAC (+0x438)"),
    0x811F1A10: ("Staging_GetTSRSuppl2", "CONT_APP", "DSP_ACTL_HPI_MSGQ", "ipc_staging_tsr.c", "VERIFIED", "Getter for 7-word TSR supplemental block 0x80A52EBC (+0x448)"),
    0x811F1A74: ("Staging_GetTSRMain", "CONT_APP", "DSP_ACTL_HPI_MSGQ", "ipc_staging_tsr.c", "VERIFIED", "Getter for 0x36C B TSR table 0x80A52B3C (+0x090)"),
    0x811F1B80: ("Staging_GetTSRSuppl3", "CONT_APP", "DSP_ACTL_HPI_MSGQ", "ipc_staging_tsr.c", "VERIFIED", "Getter for 7-word TSR supplemental block 0x80A52EDC (+0x468)"),
    0x811F1E88: ("LD_FastTrigLUT129_A", "CONT_APP", "DSP_LANE_TRACKER", "ld_trig_lut.c", "VERIFIED", "129-entry pi-scaled trig LUT helper A (uses 0x40490FDB=pi, DP[792/795]; 62+ callers in LDLaneSensor/LD)"),
    0x811F1FC0: ("LD_FastTrigLUT129_B", "CONT_APP", "DSP_LANE_TRACKER", "ld_trig_lut.c", "VERIFIED", "129-entry pi-scaled trig LUT helper B (uses 0x40490FDB=pi, DP[800/801]; 58+ callers in LDLaneSensor/LD)"),
    0x811F2164: ("SPI_Flash_TransferByte", "TI_EDMA3_IOM_DRV", "TI_EDMA3_IOM_DRV", "spi_nor_mcbsp0.c", "VERIFIED", "McBSP0 (0x01D00000) + GPIO15 JEDEC SPI NOR Flash byte/word transfer"),
    0x811F4AD8: ("HPI_Transport_Process", "CONT_APP", "DSP_ACTL_HPI_MSGQ", "hpi_msgq_transport.c", "VERIFIED", "HPI MSGQ ring transport (0x800000D0 TX/RX rings, L2 flag 0x10807C04, HPICTL 0x01C67830)"),
    0x811F4CA8: ("HPI_SignalHostDSPINT", "CONT_APP", "DSP_ACTL_HPI_MSGQ", "hpi_msgq_transport.c", "VERIFIED", "Writes L2 flag 0x10807C04 and triggers HPICTL.DSPINT (0x01C67830)"),
    0x811F5240: ("UART_RxParseBinaryFrame", "CONT_APP", "DSP_UART_MEAS_MON", "uart_proto.c", "VERIFIED", "Parses 0xADC0C11A framed UART0 RX packet -> calls 0x811FB700"),
    0x811F5600: ("ACTL_Unpack_0x2008", "CONT_APP", "DSP_ACTL_HPI_MSGQ", "actl_msg_pack.c", "VERIFIED", "Unpacks inbound 0x2008 payload (incl. IC structs +0x1DC/+0x204 -> 0x80A53B98/B70)"),
    0x811F5894: ("ACTL_Pack_0x2010", "CONT_APP", "DSP_ACTL_HPI_MSGQ", "actl_msg_pack.c", "VERIFIED", "Packs 0x49C B outbound 0x2010 message (9 blocks + 9 valid words + 4-word CRC-32C trailer)"),
    0x811F6164: ("Provider_0x2B_SetCaliOrient", "CONT_APP", "DSP_ACTL_HPI_MSGQ", "actl_cali_prov.c", "VERIFIED", "0x3010 provider 0x2B setter: stores 20B CALI pitch/roll/yaw/qual/valid -> 0x80A5626C"),
    0x811F62AC: ("Cali_GetCamPosXYZ", "CONT_APP", "DSP_ACTL_HPI_MSGQ", "actl_cali_prov.c", "VERIFIED", "Getter for CALI camera X/Y/Z @ 0x80A56258"),
    0x811F62CC: ("Cali_GetCamOrientation", "CONT_APP", "DSP_ACTL_HPI_MSGQ", "actl_cali_prov.c", "VERIFIED", "Getter for CALI pitch/roll/yaw @ 0x80A5626C"),
    0x811F6804: ("ACTL_Send_0x2010", "CONT_APP", "DSP_ACTL_HPI_MSGQ", "actl_ipc.c", "VERIFIED", "Allocates 0x4C0 MSGQ msg, calls ACTL_Pack_0x2010 (0x811F5894), puts to HostACTL (DP[868])"),
    0x811F7CC0: ("Staging_SetHeartbeatBlk4", "CONT_APP", "DSP_ACTL_HPI_MSGQ", "ipc_staging_misc.c", "VERIFIED", "Writes Blk4 vision heartbeat {frame_ts, 66, 1} -> 0x80A53BC8"),
    0x811F7CE8: ("Staging_SetHeartbeatBlk5", "CONT_APP", "DSP_ACTL_HPI_MSGQ", "ipc_staging_misc.c", "VERIFIED", "Writes Blk5 vision heartbeat -> 0x80A53BD4"),
    0x811F7D10: ("Staging_SetIC2", "CONT_APP", "DSP_ACTL_HPI_MSGQ", "ipc_staging_misc.c", "VERIFIED", "Copies 40B IC struct #2 from 0x2008+0x204 -> 0x80A53B70"),
    0x811F7D50: ("Staging_SetIC1", "CONT_APP", "DSP_ACTL_HPI_MSGQ", "ipc_staging_misc.c", "VERIFIED", "Copies 40B IC struct #1 from 0x2008+0x1DC -> 0x80A53B98"),
    0x811F7EA8: ("Staging_GetHeartbeatBlk4", "CONT_APP", "DSP_ACTL_HPI_MSGQ", "ipc_staging_misc.c", "VERIFIED", "Getter for Blk4 heartbeat @ 0x80A53BC8"),
    0x811F7EC4: ("Staging_GetHeartbeatBlk5", "CONT_APP", "DSP_ACTL_HPI_MSGQ", "ipc_staging_misc.c", "VERIFIED", "Getter for Blk5 heartbeat @ 0x80A53BD4"),
    0x811F7EE0: ("Staging_GetIC1", "CONT_APP", "DSP_ACTL_HPI_MSGQ", "ipc_staging_misc.c", "VERIFIED", "Getter for IC struct #1 @ 0x80A53B98"),
    0x811F7F18: ("Staging_GetIC2", "CONT_APP", "DSP_ACTL_HPI_MSGQ", "ipc_staging_misc.c", "VERIFIED", "Getter for IC struct #2 @ 0x80A53B70"),
    0x811F8D02: ("EDMA3_Callback_Chan2", "CONT_APP", "DSP_CCDC_ROI_VIDEO", "roi_edma_glue.c", "VERIFIED", "EDMA3 channel #2 completion callback (compact16 entry)"),
    0x811F8D20: ("EDMA3_Callback_RoiDone", "CONT_APP", "DSP_CCDC_ROI_VIDEO", "roi_edma_glue.c", "VERIFIED", "EDMA3 ROI copy completion callback: posts SEM 0x80F2B344"),
    0x811F8D4C: ("EDMA3_AllocRoiChannels", "CONT_APP", "DSP_CCDC_ROI_VIDEO", "roi_edma_glue.c", "VERIFIED", "Requests 2 EDMA3 DMA channels (1002/1004) -> 0x809F0114.."),
    0x811F8E10: ("EDMA3_CopyRoiJob", "CONT_APP", "DSP_CCDC_ROI_VIDEO", "roi_edma_glue.c", "VERIFIED", "Executes 2D ROI copy via EDMA3 LLD + BCACHE_wbInv/BCACHE_inv + SEM pend 0x80F2B344"),
    0x811F8FA0: ("EDMA3_SubsystemBringup", "CONT_APP", "DSP_CCDC_ROI_VIDEO", "roi_edma_glue.c", "VERIFIED", "Called by TSK_ACTL_main: creates/opens EDMA3 LLD and plugs events 36/37/38+"),
    0x811F9010: ("EDMA3_GetDriverHandle", "CONT_APP", "DSP_CCDC_ROI_VIDEO", "roi_edma_glue.c", "VERIFIED", "Returns EDMA3 driver handle [0x80A57AA8]"),
    0x811F9024: ("EDMA3_CreateAndOpen", "CONT_APP", "DSP_CCDC_ROI_VIDEO", "roi_edma_glue.c", "VERIFIED", "Calls EDMA3_DRV_create, sem create, EDMA3_DRV_open, ISR hookup"),
    0x811F90C8: ("EDMA3_HookInterrupts", "CONT_APP", "DSP_CCDC_ROI_VIDEO", "roi_edma_glue.c", "VERIFIED", "Plugs EDMA3 ISRs 0x811A43E4/48D0/41B0 on combined events 36/37/38+"),
    0x811F9C70: ("TSK_ERR_entry", "CONT_APP", "DSP_UART_MEAS_MON", "tsk_err.c", "VERIFIED", "DSP/BIOS TSK_ERR (prio 6): waits on DP 0x80A57728, timestamps & processes error queue"),
    0x811FA540: ("Boot_ReadSpiNorFlash", "CONT_APP", "DSP_ACTL_HPI_MSGQ", "tsk_actl_main.c", "VERIFIED", "Boot-time JEDEC SPI NOR Flash read -> DP[1046] 0x80A57A18"),
    0x811FA628: ("TSK_ACTL_main_entry", "CONT_APP", "DSP_ACTL_HPI_MSGQ", "tsk_actl_main.c", "VERIFIED", "DSP/BIOS TSK_ACTL_main (prio 8): primary app startup & message dispatch loop"),
    0x811FABC0: ("SR_LogError", "CONT_APP", "DSP_SR_SIGN_REC", "sr_error.c", "VERIFIED", "Sign Recognition error logger ('SR ERROR:' @ 0x811FACB0; 53+ callers)"),
    0x811FB400: ("_rts_libm_f32_811FB400", "TI_RTS_MATH", "TI_RTS_MATH", "ti_rts64plus_libm", "VERIFIED", "TI RTS IEEE-754 float transcendental helper (extracts exp-127; 15+ callers)"),
    0x811FB5E0: ("CRC32C_Castagnoli_Core", "CONT_APP", "DSP_ACTL_HPI_MSGQ", "crc32c.c", "VERIFIED", "Castagnoli CRC-32C core loop (big-endian word order matching M32R)"),
    0x811FB700: ("CRC32C_UartOrTable2", "CONT_APP", "DSP_UART_MEAS_MON", "crc32c.c", "VERIFIED", "CRC-32C / UART binary frame check using table 0x81108800"),
    0x811FB764: ("CRC32C_Compute", "CONT_APP", "DSP_ACTL_HPI_MSGQ", "crc32c.c", "VERIFIED", "Callable CRC-32C wrapper using table 0x81108400 (HPI 0x2008/0x2010 messages)"),
    0x811FB820: ("HPI_InitL2ControlBlock", "CONT_APP", "DSP_ACTL_HPI_MSGQ", "hpi_boot_handshake.c", "VERIFIED", "Zeroes L2 HPI transport block 0x10807800..0x10807C0C"),
    0x811FBEC0: ("LD_AssertReport", "CONT_APP", "DSP_LANE_TRACKER", "ld_assert.cpp", "VERIFIED", "Continental src\\kernel\\*.cpp assertion/error callback dispatcher via DP[875] 0x80A5776C (275+ callers)"),
    0x811FC810: ("OS_CreateEdmaSem", "TI_EDMA3_IOM_DRV", "TI_EDMA3_IOM_DRV", "os_wrappers.c", "VERIFIED", "Creates DSP/BIOS SEM for EDMA3 LLD via 0x8121D940"),
    0x811FC84C: ("edma3OsProtectExit", "TI_EDMA3_IOM_DRV", "TI_EDMA3_IOM_DRV", "os_wrappers.c", "VERIFIED", "EDMA3 LLD OS critical-section exit: calls HWI_restore (0x8121DDCC) when level==1 (15+ callers)"),
    0x811FC864: ("edma3OsProtectEntry", "TI_EDMA3_IOM_DRV", "TI_EDMA3_IOM_DRV", "os_wrappers.c", "VERIFIED", "EDMA3 LLD OS critical-section entry: calls HWI_disable (0x8121DDA0) when level==1 (15+ callers)"),
    0x811FC898: ("App_InitStep5", "CONT_APP", "DSP_ACTL_HPI_MSGQ", "app_main_init.c", "VERIFIED", "5th initializer called by main() 0x81200F80"),
    0x811FC9B0: ("App_HeapFree_DEAD", "CONT_APP", "DSP_ACTL_HPI_MSGQ", "os_wrappers.c", "VERIFIED", "DEAD wrapper around MEM_free (0 callers)"),
    0x811FCA18: ("App_HeapCalloc_DEAD", "CONT_APP", "DSP_ACTL_HPI_MSGQ", "os_wrappers.c", "VERIFIED", "DEAD wrapper around MEM_calloc 0x8121DBC0 (0 callers)"),
    0x811FCA68: ("L2Hdr_SetErrorCode", "CONT_APP", "DSP_ACTL_HPI_MSGQ", "l2_boot_hdr.c", "VERIFIED", "Accesses L2 HPI header +0x08 (0x10800008 error code)"),
    0x811FCAA4: ("L2Hdr_GetCrashText", "CONT_APP", "DSP_ACTL_HPI_MSGQ", "l2_boot_hdr.c", "VERIFIED", "Accesses L2 HPI header +0x1C (0x1080001C crash text)"),
    0x811FCAB4: ("L2Hdr_GetBootNfoPtr", "CONT_APP", "DSP_ACTL_HPI_MSGQ", "l2_boot_hdr.c", "VERIFIED", "Returns BootNfo address 0x10800080"),
    0x811FCAC4: ("L2Hdr_GetHostOption", "CONT_APP", "DSP_ACTL_HPI_MSGQ", "l2_boot_hdr.c", "VERIFIED", "Reads L2 HPI header +0x14 (0x10800014)"),
    0x811FCAC8: ("L2Hdr_GetCodeSegCrcRef", "CONT_APP", "DSP_ACTL_HPI_MSGQ", "l2_boot_hdr.c", "VERIFIED", "Reads stage-1 loader CODE SEG CRC reference at 0x10800018"),
    0x811FCAE4: ("HPI_BootHandshake", "CONT_APP", "DSP_ACTL_HPI_MSGQ", "l2_boot_hdr.c", "VERIFIED", "4th initializer in main(): M32R<->DSP L2 handshake (0x12345670/0x12345678, TX/RX ring ptrs)"),
    0x811FCF40: ("MEASFreezeData", "CONT_APP", "DSP_UART_MEAS_MON", "meas_freeze.c", "VERIFIED", "Continental MEASFreezeData API (error strings: BAD_DATA_ALIGNMENT/BAD_GROUP_ID/FULL_BUFFER/JOB_LIMIT)"),
    0x811FD640: ("MSGQ_OpenHostAndAppQueues", "CONT_APP", "DSP_ACTL_HPI_MSGQ", "actl_msgq_init.c", "VERIFIED", "2nd initializer in main(): opens/locates HostACTL, DspACTL, RoiBuildRoiList, RoiPip*, RoiDMAJob"),
    0x811FDAE0: ("Board_InitBufObjects", "CONT_APP", "DSP_ACTL_HPI_MSGQ", "board_user_init.c", "VERIFIED", "Called from BIOS_user_init 0x81200300: initializes BUF objects"),
    0x811FE160: ("App_InitStep3", "CONT_APP", "DSP_ACTL_HPI_MSGQ", "app_main_init.c", "VERIFIED", "3rd initializer called by main() 0x81200F80"),
    0x811FE454: ("SR_ROIDefine", "CONT_APP", "DSP_SR_SIGN_REC", "sr_roi_if.c", "VERIFIED", "Defines/updates TSR ROI ('ROIDefine failed' / 'ROIUpdate failed')"),

    # Sec 9 tail: TI RTS stdlib/math helpers + BIOS user init + main + L2 trampoline
    0x811FECA0: ("_rts_cmpd", "TI_RTS_MATH", "TI_RTS_MATH", "ti_rts64plus", "VERIFIED", "TI RTS double-precision comparison helper (246+ callers)"),
    0x811FED80: ("_rts_divu", "TI_RTS_MATH", "TI_RTS_MATH", "ti_rts64plus", "VERIFIED", "TI RTS unsigned 32-bit integer divide (165+ callers)"),
    0x811FF2C0: ("memset", "TI_RTS_MATH", "TI_RTS_MATH", "ti_rts64plus", "VERIFIED", "TI RTS memset (173+ callers; called by MEM_calloc 0x8121DBC0 & CCDC/MEAS)"),
    0x811FF520: ("_rts_divi", "TI_RTS_MATH", "TI_RTS_MATH", "ti_rts64plus", "VERIFIED", "TI RTS signed 32-bit integer divide"),
    0x811FF5E0: ("_rts_remi", "TI_RTS_MATH", "TI_RTS_MATH", "ti_rts64plus", "VERIFIED", "TI RTS signed 32-bit integer remainder"),
    0x811FFA20: ("cpp_operator_new", "TI_RTS_MATH", "TI_RTS_MATH", "ti_rts64plus", "VERIFIED", "C++ operator new(size_t): clamps 0->1 and invokes BIOS_malloc (0x81219AA8); 51+ callers"),
    0x811FFD40: ("_rts_remu", "TI_RTS_MATH", "TI_RTS_MATH", "ti_rts64plus", "VERIFIED", "TI RTS unsigned 32-bit integer remainder (e.g. TSK_MON cycle % 10)"),
    0x811FFDE0: ("memcpy", "TI_RTS_MATH", "TI_RTS_MATH", "ti_rts64plus", "VERIFIED", "TI RTS memcpy (called by auto_init 0x8121BF20)"),
    0x81200180: ("_rts_cmpf", "TI_RTS_MATH", "TI_RTS_MATH", "ti_rts64plus", "VERIFIED", "TI RTS single-precision float comparison helper (910+ callers)"),
    0x81200300: ("BIOS_user_init", "CONT_APP", "DSP_ACTL_HPI_MSGQ", "board_user_init.c", "VERIFIED", "BIOS user init hook called by BIOS_init 0x8121FE64; writes DDR2 PBBPR 0x20000020=0x20"),
    0x81200480: ("ERR_Manager_Report", "CONT_APP", "DSP_UART_MEAS_MON", "err_dem.c", "VERIFIED", "Error manager called by TSK_MON on L2 self-test failure (id=0x80F)"),
    0x8120048C: ("SYS_vprintf_log", "TI_DSPBIOS", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "Formatted diagnostic print helper used by BIOS/ROI/MSGQ/POOL/DEV error paths (52+ callers)"),
    0x81200560: ("cpp_vec_or_mem_helper", "TI_RTS_MATH", "TI_RTS_MATH", "ti_rts64plus", "VERIFIED", "C++ runtime helper called across src\\kernel\\*.cpp (63+ callers)"),
    0x81200A00: ("_rts_negf", "TI_RTS_MATH", "TI_RTS_MATH", "ti_rts64plus", "VERIFIED", "TI RTS float negate/sign flip (306+ callers; used on LR pitch in 0x811E5514)"),
    0x81200AC0: ("_rts_memcpy_fast", "TI_RTS_MATH", "TI_RTS_MATH", "ti_rts64plus", "VERIFIED", "Fast word/byte memcpy used by staging getters/setters & SigMon (70+ callers)"),
    0x81200C40: ("App_InitStep1", "CONT_APP", "DSP_ACTL_HPI_MSGQ", "app_main_init.c", "VERIFIED", "1st initializer called by main() 0x81200F80"),
    0x81200C80: ("ACTL_StartupInit1", "CONT_APP", "DSP_ACTL_HPI_MSGQ", "tsk_actl_main.c", "VERIFIED", "Startup initializer called at top of TSK_ACTL_main"),
    0x81200E80: ("__pop_rts", "TI_RTS_MATH", "TI_RTS_MATH", "ti_rts64plus", "VERIFIED", "TI C64x+ compiler epilogue register-restore & return helper (170 callers)"),
    0x81200EA0: ("__push_rts", "TI_RTS_MATH", "TI_RTS_MATH", "ti_rts64plus", "VERIFIED", "TI C64x+ compiler prologue register-save helper (175 callers)"),
    0x81200F80: ("main", "CONT_APP", "DSP_ACTL_HPI_MSGQ", "main.c", "VERIFIED", "C main(argc,argv,envp): calls 5 app initializers then returns to c_int00 -> BIOS_start"),
    0x81201020: ("L2_SelfTest_FarTrampoline", "CONT_APP", "DSP_L2_SELFTEST", "l2_trampoline.asm", "VERIFIED", "Far-call trampoline in DDR2 jumping to L2_SelfTest_Dispatch (0x10807540)"),

    # Sec 8: TI DSP/BIOS 5 kernel (WS1, WS4, WS7)
    0x81218600: ("EXC_internalHandler", "TI_DSPBIOS", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "DSP/BIOS internal exception decoder (IERR bit messages)"),
    0x81218940: ("EXC_exceptionHandler", "TI_DSPBIOS", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "DSP/BIOS external/runtime exception handler (EFR/NRP/mode)"),
    0x81218B20: ("HWI_dispatchCore", "TI_DSPBIOS", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "DSP/BIOS general HWI dispatcher: indexes 0x80A571A8 + 0x10*N"),
    0x81219700: ("CLK_tickHandler", "TI_DSPBIOS", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "Timer0 tick callback (first entry of 0x80F2B73C)"),
    0x812197E0: ("GIO_create", "TI_DSPBIOS", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "DSP/BIOS GIO_create: opens /CCDC, /UART0, /MCASP IOM channels"),
    0x81219AA8: ("BIOS_malloc", "TI_DSPBIOS", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "Heap allocator wrapper calling MEM_alloc (0x8121A840) with size+8 header"),
    0x8121A440: ("MEM_redefine", "TI_DSPBIOS", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "DSP/BIOS MEM_redefine"),
    0x8121A840: ("MEM_alloc", "TI_DSPBIOS", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "DSP/BIOS MEM_alloc(segid, size, align) on heap 0x80E00000..0x80F00000"),
    0x8121AC00: ("EXC_nmiEntry", "TI_DSPBIOS", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "HWI vector 1 NMI/exception entry point; reads IERR & ISTP"),
    0x8121B1A0: ("MEM_free", "TI_DSPBIOS", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "DSP/BIOS MEM_free(segid, addr, size); reads MEM_memtab [0x80A57358]"),
    0x8121B8A0: ("_BCACHE_block", "TI_DSPBIOS", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "DSP/BIOS block cache maintenance core (L2WBAR/L2WIBAR/L2IBAR)"),
    0x8121BA10: ("BCACHE_wbInv", "TI_DSPBIOS", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "DSP/BIOS BCACHE_wbInv(ptr[A4], len[B4], wait[A6]) -> L2WIBAR 0x01844010"),
    0x8121BA24: ("BCACHE_wb", "TI_DSPBIOS", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "DSP/BIOS BCACHE_wb(ptr, len, wait) -> L2WBAR 0x01844000"),
    0x8121BA34: ("BCACHE_inv", "TI_DSPBIOS", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "DSP/BIOS BCACHE_inv(ptr, len, wait) -> L2IBAR 0x01844018"),
    0x8121BC10: ("HWI_timer0Dispatch", "TI_DSPBIOS", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "HWI vector 14 Timer0 TINTL0 dispatcher (slot 14 -> 0x8121DD44)"),
    0x8121BEF8: ("TSK_glue", "TI_DSPBIOS", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "DSP/BIOS TSK initial stack frame glue (+0x10)"),
    0x8121BF20: ("_auto_init", "TI_DSPBIOS", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "Processes .cinit (0x81201040), calls BIOS_init (0x8121FE20), runs .pinit ctors (0x80A57EE8)"),
    0x8121C1A0: ("TSK_exit", "TI_DSPBIOS", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "DSP/BIOS TSK exit return trampoline (initial stack frame +0x54)"),
    0x8121C2E0: ("BCACHE_setSize", "TI_DSPBIOS", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "Sets L1PCFG=3 (16K), L1DCFG=7 (32K), L2CFG=2 (64K cache + 64K SRAM)"),
    0x8121C324: ("BCACHE_setMar", "TI_DSPBIOS", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "Writes MAR0..255 registers at 0x01848000"),
    0x8121C374: ("BCACHE_disableAll", "TI_DSPBIOS", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "Zeroes L2CFG/L1DCFG/L1PCFG early in c_int00 before .cinit"),
    0x8121C3F4: ("BCACHE_getMar", "TI_DSPBIOS", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "Reads MAR register"),
    0x8121C420: ("BCACHE_setMarMask", "TI_DSPBIOS", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "Applies 32-bit MAR bitmask (MAR128..159 = 1 -> all DDR2 cacheable)"),
    0x8121C484: ("BCACHE_bootConfig", "TI_DSPBIOS", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "Called by BIOS_init: configures L1P/L1D/L2 sizes and all MAR masks"),
    0x8121C780: ("ECM_dispatch", "TI_DSPBIOS", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "DSP/BIOS combined-event dispatcher (HWI 4/5/6/8 -> groups 0..3 @ 0x80A569CC)"),
    0x8121C980: ("MSGQ_locate", "TI_DSPBIOS", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "DSP/BIOS MSGQ_locate (locates HostACTL, RoiBuildRoiList, etc.)"),
    0x8121CD80: ("TSK_disable", "TI_DSPBIOS", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "DSP/BIOS TSK_disable / scheduler lock"),
    0x8121D000: ("TSK_startupGlue", "TI_DSPBIOS", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "DSP/BIOS TSK initial stack frame entry (+0x08)"),
    0x8121D0C0: ("MSGQ_alloc", "TI_DSPBIOS", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "DSP/BIOS MSGQ_alloc (allocates IPC/ROI messages from POOL)"),
    0x8121D240: ("MSGQ_get", "TI_DSPBIOS", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "DSP/BIOS MSGQ_get (waits on MSGQ handle)"),
    0x8121D2E0: ("MSGQ_put", "TI_DSPBIOS", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "DSP/BIOS MSGQ_put (sends message to local/remote HostACTL queue)"),
    0x8121D8C0: ("SEM_createCore", "TI_DSPBIOS", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "DSP/BIOS dynamic object/SEM allocator via MEM_alloc"),
    0x8121D940: ("SEM_create", "TI_DSPBIOS", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "DSP/BIOS SEM_create (called by UART/EDMA3)"),
    0x8121DBC0: ("MEM_calloc", "TI_DSPBIOS", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "DSP/BIOS MEM_calloc (MEM_alloc + memset 0x811FF2C0)"),
    0x8121DCE0: ("ECM_dispatchPlug", "TI_DSPBIOS", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "Plugs combined-event ISR handler into table 0x80A569CC"),
    0x8121DD44: ("FXN_F_runList", "TI_DSPBIOS", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "Runs function-pointer list (used by TSK_idle and Timer0 tick 0x80F2B73C)"),
    0x8121DDA0: ("HWI_disable", "TI_DSPBIOS", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "DSP/BIOS HWI_disable (clears CSR.GIE; used by EDMA3/CCDC/VPBE critical sections)"),
    0x8121DDCC: ("HWI_restore", "TI_DSPBIOS", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "DSP/BIOS HWI_restore (restores CSR.GIE; paired with HWI_disable)"),
    0x8121DEC0: ("SEM_pend", "TI_DSPBIOS", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "DSP/BIOS SEM_pend (55+ callers)"),
    0x8121DF58: ("SEM_post", "TI_DSPBIOS", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "DSP/BIOS SEM_post (23+ callers)"),
    0x8121E140: ("ECM_enableEvent", "TI_DSPBIOS", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "Clears EVTMASK bit at 0x01800080 to enable system event"),
    0x8121E1C0: ("MSGQ_free", "TI_DSPBIOS", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "DSP/BIOS MSGQ_free"),
    0x8121E280: ("SYS_abort", "TI_DSPBIOS", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "DSP/BIOS SYS_abort ('SYS abort called with message')"),
    0x8121E320: ("FXN_F_nop", "TI_DSPBIOS", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "DSP/BIOS empty no-op function stub"),
    0x8121E340: ("BIOS_getVersion", "TI_DSPBIOS", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "Returns BIOS version 0x5201 checked by BIOS_init"),
    0x8121E380: ("TSK_idle_entry", "TI_DSPBIOS", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "DSP/BIOS TSK_idle (prio 0): loops executing idle list via 0x8121DD44"),
    0x8121E3A0: ("IOM_mdUnBindDev_nop", "TI_DSPBIOS", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "Shared no-op mdUnBindDev stub for /MCASP, /CCDC, /VPBE"),
    0x8121E3C0: ("LOG_printf", "TI_DSPBIOS", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "DSP/BIOS LOG_printf (42+ callers; writes to L2 LOG obj 0x10807CC4)"),
    0x8121E3E0: ("TSK_enable", "TI_DSPBIOS", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "DSP/BIOS TSK_enable / scheduler unlock"),
    0x8121E420: ("FXN_F_zero", "TI_DSPBIOS", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "DSP/BIOS zero-return stub"),
    0x8121E460: ("SYS_error", "TI_DSPBIOS", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "DSP/BIOS SYS_error ('SYS_error called: error id = 0x%x')"),
    0x8121E4A0: ("CLK_getltime", "TI_DSPBIOS", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "DSP/BIOS low-res tick counter getter (21+ callers)"),

    # Sec 5: TI RTS IEEE-754 floating-point library (verified directly from disasm)
    0x8121E4C0: ("__c6xabi_divd_core", "TI_RTS_MATH", "TI_RTS_MATH", "ti_rts64plus_fp", "VERIFIED", "TI RTS 64-bit double division SUBC helper"),
    0x8121E640: ("__c6xabi_rcpd", "TI_RTS_MATH", "TI_RTS_MATH", "ti_rts64plus_fp", "VERIFIED", "TI RTS double reciprocal (loads 1.0 -> falls into __c6xabi_divd)"),
    0x8121E64C: ("__c6xabi_divd", "TI_RTS_MATH", "TI_RTS_MATH", "ti_rts64plus_fp", "VERIFIED", "TI RTS IEEE-754 double-precision divide"),
    0x8121E7E0: ("__c6xabi_subd", "TI_RTS_MATH", "TI_RTS_MATH", "ti_rts64plus_fp", "VERIFIED", "TI RTS IEEE-754 double-precision subtract (flips sign -> __c6xabi_addd)"),
    0x8121E7EC: ("__c6xabi_addd", "TI_RTS_MATH", "TI_RTS_MATH", "ti_rts64plus_fp", "VERIFIED", "TI RTS IEEE-754 double-precision add"),
    0x8121EA00: ("__c6xabi_mpyd", "TI_RTS_MATH", "TI_RTS_MATH", "ti_rts64plus_fp", "VERIFIED", "TI RTS IEEE-754 double-precision multiply"),
    0x8121EB20: ("__c6xabi_subf", "TI_RTS_MATH", "TI_RTS_MATH", "ti_rts64plus_fp", "VERIFIED", "TI RTS IEEE-754 single-precision subtract (768+ callers)"),
    0x8121EB30: ("__c6xabi_addf", "TI_RTS_MATH", "TI_RTS_MATH", "ti_rts64plus_fp", "VERIFIED", "TI RTS IEEE-754 single-precision add (1344+ callers)"),
    0x8121EC0C: ("__c6xabi_divf", "TI_RTS_MATH", "TI_RTS_MATH", "ti_rts64plus_fp", "VERIFIED", "TI RTS IEEE-754 single-precision divide (382+ callers)"),
    0x8121ECE0: ("__c6xabi_mpyf", "TI_RTS_MATH", "TI_RTS_MATH", "ti_rts64plus_fp", "VERIFIED", "TI RTS IEEE-754 single-precision multiply (2721+ callers)"),
    0x8121EDA0: ("__c6xabi_fixdi", "TI_RTS_MATH", "TI_RTS_MATH", "ti_rts64plus_fp", "VERIFIED", "TI RTS double -> int32 conversion"),
    0x8121EE00: ("__c6xabi_fixdli", "TI_RTS_MATH", "TI_RTS_MATH", "ti_rts64plus_fp", "VERIFIED", "TI RTS double -> int40/64 conversion"),
    0x8121EE60: ("__c6xabi_cvtdf", "TI_RTS_MATH", "TI_RTS_MATH", "ti_rts64plus_fp", "VERIFIED", "TI RTS double -> float conversion (-896 exponent bias)"),
    0x8121EEC0: ("__c6xabi_fixdu", "TI_RTS_MATH", "TI_RTS_MATH", "ti_rts64plus_fp", "VERIFIED", "TI RTS double -> uint32 conversion"),
    0x8121EF20: ("__c6xabi_fltid", "TI_RTS_MATH", "TI_RTS_MATH", "ti_rts64plus_fp", "VERIFIED", "TI RTS int32 -> double conversion"),
    0x8121EF80: ("__c6xabi_fltlid", "TI_RTS_MATH", "TI_RTS_MATH", "ti_rts64plus_fp", "VERIFIED", "TI RTS int40/64 -> double conversion"),
    0x8121EFE0: ("__c6xabi_fixfi", "TI_RTS_MATH", "TI_RTS_MATH", "ti_rts64plus_fp", "VERIFIED", "TI RTS float -> int32 conversion (181+ callers)"),
    0x8121F040: ("__c6xabi_fltud", "TI_RTS_MATH", "TI_RTS_MATH", "ti_rts64plus_fp", "VERIFIED", "TI RTS uint32 -> double conversion"),
    0x8121F0A0: ("__c6xabi_fltif", "TI_RTS_MATH", "TI_RTS_MATH", "ti_rts64plus_fp", "VERIFIED", "TI RTS int32 -> float conversion (390+ callers)"),
    0x8121F0E0: ("__c6xabi_cvtfd", "TI_RTS_MATH", "TI_RTS_MATH", "ti_rts64plus_fp", "VERIFIED", "TI RTS float -> double conversion (+896 exponent bias, 326+ callers)"),
    0x8121F120: ("__c6xabi_fixfu", "TI_RTS_MATH", "TI_RTS_MATH", "ti_rts64plus_fp", "VERIFIED", "TI RTS float -> uint32 conversion"),
    0x8121F160: ("__c6xabi_fltuf", "TI_RTS_MATH", "TI_RTS_MATH", "ti_rts64plus_fp", "VERIFIED", "TI RTS uint32 -> float conversion"),

    # Sec 14: TI RTDX (WS1 §3, §4.1)
    0x8121F294: ("RTDX_pinit_ctor2", "TI_RTDX", "TI_RTDX", "ti_rtdx", "VERIFIED", ".pinit C++ constructor #8 (RTDX)"),
    0x8121F3E4: ("RTDX_hwiSlot3_Isr", "TI_RTDX", "TI_RTDX", "ti_rtdx", "VERIFIED", "HWI slot 3 handler: accesses RTDX_CFG"),
    0x8121F574: ("RTDX_txIsr", "TI_RTDX", "TI_RTDX", "ti_rtdx", "VERIFIED", "HWI slot 12 (EMU_RTDXTX): accesses RTDX_REG_CNTL/WADDR/CMSG"),
    0x8121F7CC: ("RTDX_rxIsr", "TI_RTDX", "TI_RTDX", "ti_rtdx", "VERIFIED", "HWI slot 11 (EMU_RTDXRX): accesses RTDX_XMT_CNTL/CFG"),
    0x8121F900: ("RTDX_pinit_ctor1", "TI_RTDX", "TI_RTDX", "ti_rtdx", "VERIFIED", ".pinit C++ constructor #7 (RTDX)"),

    # Sec 13: TI DSP/BIOS init & c_int00 (WS1 §7.1)
    0x8121FE20: ("BIOS_init", "TI_DSPBIOS", "TI_DSPBIOS", "ti_dspbios5_init", "VERIFIED", "Checks version 0x5201, calls BIOS_user_init, sets ISTP/INTMUX, caches, fill table, MEM_init, TSCL"),
    0x812200E8: ("BIOS_start", "TI_DSPBIOS", "TI_DSPBIOS", "ti_dspbios5_init", "VERIFIED", "Enables Timer0 via PSC, programs Timer0 tick (HWI 14), starts TSK scheduler"),
    0x81220220: ("MSGQ_init", "TI_DSPBIOS", "TI_DSPBIOS", "ti_dspbios5_init", "VERIFIED", "Initializes DSP/BIOS MSGQ configuration"),
    0x81220340: ("POOL_init", "TI_DSPBIOS", "TI_DSPBIOS", "ti_dspbios5_init", "VERIFIED", "Initializes DSP/BIOS POOL allocators"),
    0x81220460: ("DEV_init", "TI_DSPBIOS", "TI_DSPBIOS", "ti_dspbios5_init", "VERIFIED", "Walks DEV init table 0x80A56DEC (/MCASP, /UART0, /CCDC, /VPBE)"),
    0x81220560: ("_c_int00", "TI_DSPBIOS", "TI_DSPBIOS", "ti_dspbios5_init", "VERIFIED", "C runtime entry: SP=0x80A63FF8, DP=0x80A569C0, caches OFF -> _auto_init -> main -> BIOS_start -> idle"),
    0x81220620: ("PSC_enableModule", "TI_DSPBIOS", "TI_DSPBIOS", "ti_dspbios5_init", "VERIFIED", "DM6437 PSC module power-domain helper (0x01C41120 PTCMD)"),
    0x812206E0: ("MEM_init", "TI_DSPBIOS", "TI_DSPBIOS", "ti_dspbios5_init", "VERIFIED", "Builds MEM heap segment 0 free list (0x80E00000..0x80F00000)"),
}

# ---------------------------------------------------------------------------
# Wave 1 enrichment (docs/re/dsp_lane_fdl_autocal_blockage.md,
# dsp_video_edma_canny_actl.md, dsp_tsr_pca_qda_uart_meas.md).  Every entry
# names a function whose entry address is cited by a [VERIFIED] statement
# (call chain, string reference or struct-method call site) in those reports.
# Format: addr -> (name, subsystem, source_tu, notes); layer CONT_APP, VERIFIED.
# These upgrade generic <tu>_sub_XXXXXXXX / HYPOTHESIS rows; the main table
# above wins on any address present in both.
# ---------------------------------------------------------------------------
WAVE1_DSP_ANCHORS: Dict[int, Tuple[str, str, str, str]] = {
    # LDBoundaryTracker (7 instances @ ctx+0x6E530, stride 0xD48) - lane doc 2.2
    0x811878AC: ("LDBoundaryTracker_StateTransitionF", "DSP_LANE_TRACKER", "src\\kernel\\LDBoundaryTracker.cpp", "TrackLB per-track predict step: state transition F, then LDUDUtKalman_Predict"),
    0x811879C0: ("LDBoundaryTracker_MeasurementUpdate", "DSP_LANE_TRACKER", "src\\kernel\\LDBoundaryTracker.cpp", "large (5232 B) boundary-tracker body between StateTransitionF and Init; used by TrackLB / ApplyTrackedPitch loops"),
    0x81189538: ("LDBoundaryTracker_Init", "DSP_LANE_TRACKER", "src\\kernel\\LDBoundaryTracker.cpp", "wraps a 4-state U-D-U^T Kalman (LDUDUtKalman_Init); lane doc 2.2"),
    0x81189DF8: ("LDBoundaryTracker_GetState", "DSP_LANE_TRACKER", "src\\kernel\\LDBoundaryTracker.cpp", "extracts clothoid state; 8 callers (TrackObstacles 0x811163B8, ApplyTrackedPitch)"),
    0x81189F88: ("LDBoundaryTracker_PostPredict", "DSP_LANE_TRACKER", "src\\kernel\\LDBoundaryTracker.cpp", "invoked right after LDUDUtKalman_Predict in the TrackLB per-track loop"),
    # LDUDUtKalman (U-D-U^T Kalman) - lane doc 2.2, 3.3, 4.2
    0x811BBF2C: ("LDUDUtKalman_Predict", "DSP_LANE_TRACKER", "src\\kernel\\LDUDUtKalman.cpp", "U-D-U^T time update; called per track from TrackLB"),
    0x811BC0E0: ("LDUDUtKalman_Update", "DSP_LANE_TRACKER", "src\\kernel\\LDUDUtKalman.cpp", "sequential measurement update"),
    0x811BC1EC: ("LDUDUtKalman_ScalarUpdate", "DSP_LANE_TRACKER", "src\\kernel\\LDUDUtKalman.cpp", "4-byte entry; scalar measurement update (10 callers)"),
    0x811BC1F0: ("LDUDUtKalman_Init", "DSP_LANE_TRACKER", "src\\kernel\\LDUDUtKalman.cpp", "U-D-U^T filter init (LDBoundaryTracker / LDObstacleTracker / ClothoidTracker)"),
    0x811BC56C: ("LDUDUtKalman_MeasurementUpdate", "DSP_LANE_TRACKER", "src\\kernel\\LDUDUtKalman.cpp", "initial/regular measurement update (ClothoidTracker_Step @0x811C5304)"),
    0x811BC9A0: ("LDUDUtKalman_CovarianceUpdateB", "DSP_LANE_TRACKER", "src\\kernel\\LDUDUtKalman.cpp", "covariance update after AutoCalibrate converges (@0x8114CA90/CDC0)"),
    0x811BCFE0: ("LDUDUtKalman_CovarianceUpdateA", "DSP_LANE_TRACKER", "src\\kernel\\LDUDUtKalman.cpp", "covariance update after AutoCalibrate converges (@0x8114CA90/CDC0)"),
    0x811BD634: ("LDUDUtKalman_InnovationVariance", "DSP_LANE_TRACKER", "src\\kernel\\LDUDUtKalman.cpp", "S = H P H^T + R (ClothoidTracker_Step @0x811C5504)"),
    # LDObstacleTracker (7 instances, 0xAB8 B) / TrackObstacles helpers - lane doc 2.5
    0x81113C34: ("LaneDetectionAlgo_ObstacleEdgeExtract", "DSP_LANE_OBSTACLE", "src\\kernel\\LaneDetectionAlgoTLB.cpp", "extracts vertical-obstacle edge segments along the boundary corridor into track+0x3F4/+0x1074"),
    0x81114960: ("LaneDetectionAlgo_TrackObstacles_Pass1", "DSP_LANE_OBSTACLE", "src\\kernel\\LaneDetectionAlgoTLB.cpp", "TrackObstacles helper run before 0x81114F58 / LDObstacleTracker update"),
    0x81114F58: ("LaneDetectionAlgo_TrackObstacles_Pass2", "DSP_LANE_OBSTACLE", "src\\kernel\\LaneDetectionAlgoTLB.cpp", "TrackObstacles helper; drives LDObstacleTracker init/fit/update"),
    0x81176F74: ("LDObstacleTracker_KalmanUpdate", "DSP_LANE_OBSTACLE", "src\\kernel\\LDObstacleTracker.cpp", "Kalman update with scratch 0x809F83A0 / 0x809F1958"),
    0x8117756C: ("LDObstacleTracker_KalmanTrack", "DSP_LANE_OBSTACLE", "src\\kernel\\LDObstacleTracker.cpp", "4-state U-D-U^T Kalman per obstacle track"),
    0x81177B28: ("LDObstacleTracker_Init", "DSP_LANE_OBSTACLE", "src\\kernel\\LDObstacleTracker.cpp", "tracker init (state/covariance 0x81177BAE..BC4)"),
    0x81177F68: ("LDObstacleTracker_GetState", "DSP_LANE_OBSTACLE", "src\\kernel\\LDObstacleTracker.cpp", "obstacle track state getter"),
    0x81178E50: ("LDObstacleTracker_MeasurementFit", "DSP_LANE_OBSTACLE", "src\\kernel\\LDObstacleTracker.cpp", "14.5 KB measurement-fit body"),
    # MarkerType grouping - lane doc 2.3
    0x8112F608: ("LaneDetectionAlgo_MarkerGroupCollinearSegments", "DSP_LANE_TRACKER", "src\\kernel\\LaneDetectionAlgoTLB.cpp", "collinear segment grouping feeding MarkerTypeDetermination"),
    # FDLAlgo + ClothoidTracker - lane doc 3.2 / 3.3
    0x8116AA00: ("FDLAlgo_FarCurveQuality", "DSP_LANE_FDL_CLOTHOID", "src\\kernel\\FDLAlgo.cpp", "far-field curve quality / range merge (0.4f/0.3f weighting + sqrt)"),
    0x8116C3C0: ("FDLAlgo_FarFeatureExtract", "DSP_LANE_FDL_CLOTHOID", "src\\kernel\\FDLAlgo.cpp", "extracts far-distance road/marking features"),
    0x8116C7A0: ("FDLAlgo_BoundaryScanPerSide", "DSP_LANE_FDL_CLOTHOID", "src\\kernel\\FDLAlgo.cpp", "per-side boundary scan (called twice from FDLAlgo_Process); special marker type 6"),
    0x8116E3C4: ("FDLAlgo_FarFieldToClothoid", "DSP_LANE_FDL_CLOTHOID", "src\\kernel\\FDLAlgo.cpp", "far-field points -> ego clothoid coordinates (sin/cos LUT)"),
    0x811704D8: ("FDLAlgo_Init", "DSP_LANE_FDL_CLOTHOID", "src\\kernel\\FDLAlgo.cpp", "initializes FDL object at ctx+0xE8C58 (init state = 2)"),
    0x811C5024: ("ClothoidTracker_Step", "DSP_LANE_FDL_CLOTHOID", "src\\kernel\\clothoidtracker.cpp", "Kalman step on 200-point arrays; called 3x from FDLAlgo_Process"),
    0x811C5C90: ("ClothoidTracker_Init", "DSP_LANE_FDL_CLOTHOID", "src\\kernel\\clothoidtracker.cpp", "Dimensions init"),
    0x811C5E98: ("ClothoidTracker_ResetState", "DSP_LANE_FDL_CLOTHOID", "src\\kernel\\clothoidtracker.cpp", "reset when a side is newly acquired (@0x8116F96C/FA08/FF80)"),
    # Yaw-rate estimator / lane tracker / dashed segments / histogram - lane doc 4.x, 1.2
    0x811A834C: ("LDYawRateEstimator_Init", "DSP_LANE_TRACKER", "src\\kernel\\LDYawRateEstimator.cpp", "init (@0x81158954..68); instance ctx+0x0AA8"),
    0x811A8AC8: ("LDYawRateEstimator_Reset", "DSP_LANE_TRACKER", "src\\kernel\\LDYawRateEstimator.cpp", "reset"),
    0x81181D90: ("LDLaneTracker_Step", "DSP_LANE_TRACKER", "src\\kernel\\LDLaneTracker.cpp", "coupled ego-lane U-D-U^T Kalman (LaneTrackerStep -> 0x81181D90/20CC)"),
    0x81185D80: ("LDLaneTracker_Reinit", "DSP_LANE_TRACKER", "src\\kernel\\LDLaneTracker.cpp", "re-initialised when AutoCalibrate converges (@0x8114CB04)"),
    0x811BAAF4: ("LDDashedSegmentTracker_Step", "DSP_LANE_TRACKER", "src\\kernel\\LDDashedSegmentTracker.cpp", "dashed segment height/period tracker (7 instances, 0xA98 B)"),
    0x811EBDA8: ("LDHistogram_AddValue", "DSP_AUTOCAL_BLOCKAGE", "src\\kernel\\LDHistogram.cpp", "256-bin pitch/yaw calibration histogram update (@0x8114BA60/BBF0)"),
    # AutoCalibrate / ApplyTrackedPitch helpers - lane doc 4.2 / 4.3
    0x8114A0E0: ("AutoCalibrate_HistogramUpdateClamp", "DSP_AUTOCAL_BLOCKAGE", "src\\kernel\\LaneDetectionAlgo.cpp", "online histogram update clamp +-4.0 deg"),
    0x8115A6B0: ("LDGeometry_ReprojectImageGroundA", "DSP_AUTOCAL_BLOCKAGE", "src\\kernel\\LaneDetectionAlgoFeatures.cpp", "image<->ground reprojection used by ApplyTrackedPitch"),
    0x8115AB20: ("LDGeometry_ReprojectImageGroundB", "DSP_AUTOCAL_BLOCKAGE", "src\\kernel\\LaneDetectionAlgoFeatures.cpp", "image<->ground projection (3 callers)"),
    # Blockage helper - lane doc 5.1
    0x811B7C60: ("Blockage_DownsampleTileHelper", "DSP_AUTOCAL_BLOCKAGE", "src\\kernel\\LaneDetectionAlgoBlockage.cpp", "pixel downsample (SHR 5) helper called @0x811B8AE8 from LaneDetectionAlgoBlockage_Run"),
    # TSR / SR classifier - tsr doc 2.2 / 2.4 / 4.2
    0x811B7018: ("SR_ApplyCountryToBanks", "DSP_SR_SIGN_REC", "sr_country_table.c", "applies matched country to the SR banks (country loader)"),
    0x811DCC68: ("SRCL_StackFrameSetup", "DSP_SR_SIGN_REC", "sr_srcl_pca_qda.c", "stack-frame setup helper of the SRCL cluster"),
    0x811DCD58: ("SRCL_Helper_811DCD58", "DSP_SR_SIGN_REC", "sr_srcl_pca_qda.c", "SRCLApplyPcClassifier helper cluster"),
    0x811DCE08: ("SRCL_ScatterCopy", "DSP_SR_SIGN_REC", "sr_srcl_pca_qda.c", "scatter-copy (SPLOOP)"),
    0x811DD0B0: ("SRCL_PerClassIterate", "DSP_SR_SIGN_REC", "sr_srcl_pca_qda.c", "called recursively from 0x811DD3B0 / 0x811DD7CA (per-class or per-eigenvector iteration)"),
    0x811DD1F0: ("SRCLApplyPcClassifier", "DSP_SR_SIGN_REC", "sr_srcl_pca_qda.c", "string ref 'SRCLApplyPcClassifier: invalid conversion method' @0x811DD178 fixes identity"),
    0x811DFBE8: ("SRCL_SharedFinisherC", "DSP_SR_SIGN_REC", "sr_srcl_pca_qda.c", "shared SRCL finisher"),
    0x811DFC60: ("SRCL_SharedFinisherA", "DSP_SR_SIGN_REC", "sr_srcl_pca_qda.c", "shared SRCL finisher (8 callers incl. 0x811AD2D4/0x811F9758)"),
    0x811DFD80: ("SRCL_SharedFinisherB", "DSP_SR_SIGN_REC", "sr_srcl_pca_qda.c", "shared SRCL finisher"),
    0x811EF9D8: ("SR_ParamPlausibilityCheck", "DSP_SR_SIGN_REC", "sr_param_check.c", "'sr param checksum not ok' / 'signal not ok' / 'member may not be initialized' checker"),
    # UART0 protocol (magic 0xADC0C11A) - tsr doc 5.1
    0x811F5430: ("UART_TxBuildBinaryFrame", "DSP_UART_MEAS_MON", "uart_proto.c", "TX builder 0x811F5430..0x811F5560 (called from TSK_UART_TX app 0x811EE308)"),
    0x811F556C: ("UART_RxResyncScanner", "DSP_UART_MEAS_MON", "uart_proto.c", "scans the RX buffer for the frame magic at any byte offset"),
    # MEAS_ASP - tsr doc 2.1 / 6
    0x811ED5D0: ("MEAS_ASP_Registrar_A", "DSP_UART_MEAS_MON", "tsk_meas_asp.c", "MEAS registrar fed by the ROI message pump 0x811ECAAC"),
    0x811ED614: ("MEAS_ASP_Registrar_B", "DSP_UART_MEAS_MON", "tsk_meas_asp.c", "MEAS registrar fed by the ROI message pump 0x811ECAAC"),
    0x811FD220: ("MEASFreezeData_Body", "DSP_UART_MEAS_MON", "meas_freeze.c", "MEASFreezeData body reached via TS_GetTimestamp (0x811ED580) from the ROI pump"),
    # CCDC / ROI - video doc 1.x / 2.x
    0x811C9778: ("CCDC_ThreeTapFirFilter", "DSP_CCDC_ROI_VIDEO", "ccdc_task.c", "coefficient-driven 3-tap FIR over 0x80A0F768 (instructions verified, purpose unknown)"),
    0x811D54C0: ("CCDC_LatencyAccount", "DSP_CCDC_ROI_VIDEO", "ccdc_task.c", "per-frame latency accounting with 16-bit signed wrap (@0x811CA7C4)"),
    0x811D52AC: ("ROI_ValidateAlignRoi", "DSP_CCDC_ROI_VIDEO", "roi_manager.c", "ROI bounds validation; x0 aligned down to 4 px, width to 4/8 multiples"),
    0x811D5538: ("ROI_DispatchFramePacket", "DSP_CCDC_ROI_VIDEO", "roi_manager.c", "hands the raw frame packet to the ROI/EDMA3 subsystem (called from TSK_ccdc @0x811CA7E0)"),
    0x811D5658: ("ROI_SubsystemInit", "DSP_CCDC_ROI_VIDEO", "roi_manager.c", "ROI subsystem init (A4=752, B4=480) from TSK_ACTL_main @0x811FA658"),
    # Wave 1 round 2 (task-function table + lane/auto-cal/blockage + integrity, all [VERIFIED] in the reports)
    0x811BBF0C: ("LDUDUtKalman_Base", "DSP_LANE_TRACKER", "src\\kernel\\LDUDUtKalman.cpp", "Unified U-D-U^T software-float Kalman base 0x811BBF0C..0x811BDB14 shared by all 6 trackers (lane doc 2.2)"),
    0x8114F924: ("FDLAlgo_Process", "DSP_LANE_FDL_CLOTHOID", "src\\kernel\\FDLAlgo.cpp", "FDLAlgo main process (lane doc stage 23)"),
    0x8114F684: ("FDLAlgo_FarRefine", "DSP_LANE_FDL_CLOTHOID", "src\\kernel\\FDLAlgo.cpp", "FDLAlgo far-distance clothoid refinement 0x8114F684..FA34 -> 0x8116F040 (gate ctx+0x894=1)"),
    0x81158808: ("FDLAlgo_Init2", "DSP_LANE_FDL_CLOTHOID", "src\\kernel\\FDLAlgo.cpp", "FDLAlgo::Init second site 0x81158808 (init state via 0x81158430/434)"),
    0x8114BF88: ("AutoCalibrate_Main", "DSP_AUTOCAL_BLOCKAGE", "src\\kernel\\LaneDetectionAlgo.cpp", "AutoCalibrate main 0x8114BF88 (lane doc 4.2); alt 0x8114CEF4 when ctx+0x880==0"),
    0x811B8574: ("Blockage_Gate", "DSP_AUTOCAL_BLOCKAGE", "src\\kernel\\LaneDetectionAlgoBlockage.cpp", "Blockage gate (<=768/<=512 thresholds) inside 0x811B8560..0x811B98B0"),
    0x811B8580: ("Blockage_Init", "DSP_AUTOCAL_BLOCKAGE", "src\\kernel\\LaneDetectionAlgoBlockage.cpp", "Blockage init @0x811B8580 (called with FDLAlgo::Init)"),
    0x811B8EA0: ("Blockage_Evaluate", "DSP_AUTOCAL_BLOCKAGE", "src\\kernel\\LaneDetectionAlgoBlockage.cpp", "Blockage evaluate @0x811B8EA0"),
    0x811B8EC0: ("Blockage_StateUpdate", "DSP_AUTOCAL_BLOCKAGE", "src\\kernel\\LaneDetectionAlgoBlockage.cpp", "Blockage state update @0x811B8EC0 (variance<35 low-contrast counter)"),
    0x811B9024: ("Blockage_CounterUpdate", "DSP_AUTOCAL_BLOCKAGE", "src\\kernel\\LaneDetectionAlgoBlockage.cpp", "Blockage track-age/counter update 0x811B9024..58"),
    0x811CA5B2: ("TSK_ccdc_main", "DSP_CCDC_ROI_VIDEO", "ccdc_task.c", "TSK_ccdc main body 0x811CA5B2..0x811CAD8C (CALLP 0x811c99f0)"),
    0x811E77D0: ("CRC32C_CodeSeg", "DSP_ACTL_HPI_MSGQ", "crc32c.c", "CRC-32C over code seg 0x81000000.. (result -> DP[782]=0x80A575F8, flags bit22)"),
    0x811D7604: ("CalBank_GeomDecode", "DSP_ACTL_HPI_MSGQ", "param_banks.c", "decodes ROM cal banks 0x80A4DCC8 & 0x80A4E388 (6 vehicle variant records + geometry)"),
    0x811B3B1C: ("CountryTable_Loader", "DSP_SR_SIGN_REC", "sr_country_table.c", "country table loader 0x811B3B1C..0x811B3CC0 (245 entries x 24B at 0x81101710..0x81102E07)"),
    0x811E3BE4: ("SR_ClassifierDescriptorBuild", "DSP_SR_SIGN_REC", "sr_srcl_pca_qda.c", "builds runtime SR classifier descriptor (17x17 patch dim 289 @0x811E3BE4)"),
    0x811C88B4: ("SRN_Patch17x17_a", "DSP_SR_SIGN_REC", "sr_srcl_pca_qda.c", "SRN 17x17 patch code site a (patch dim 289=0x121)"),
    0x811C97C4: ("SRN_Patch17x17_b", "DSP_SR_SIGN_REC", "sr_srcl_pca_qda.c", "SRN 17x17 patch code site b"),
    0x811B79EC: ("TSR_CandidateStage_a", "DSP_SR_SIGN_REC", "sr_main.c", "TSR candidate stage calling SRCLApplyPcClassifier 0x811DD1F0"),
    0x811B7B28: ("TSR_CandidateStage_b", "DSP_SR_SIGN_REC", "sr_main.c", "TSR candidate stage b calling SRCLApplyPcClassifier"),
}
for _a, (_n, _sub, _tu, _note) in WAVE1_DSP_ANCHORS.items():
    VERIFIED_FUNC_ANCHORS.setdefault(_a, (_n, "CONT_APP", _sub, _tu, "VERIFIED", _note))

# HWI Vector names (Sec 7, 0x81221000..0x81221200)
HWI_VECTOR_NAMES = [
    ("HWI_vec00_RESET", "Branches to _c_int00 (0x81220560)"),
    ("HWI_vec01_NMI", "Branches to EXC_nmiEntry (0x8121AC00)"),
    ("HWI_vec02_Reserved_Loop", "Unused self-loop"),
    ("HWI_vec03_RTDX_Special", "HWI_dispatchCore slot 3 -> RTDX_hwiSlot3_Isr (0x8121F3E4)"),
    ("HWI_vec04_ECM_Group0", "INTMUX event 0 (events 0..31) -> ECM_dispatch (0x8121C780)"),
    ("HWI_vec05_ECM_Group1", "INTMUX event 1 (events 32..63, incl. EDMA3 36..38) -> ECM_dispatch"),
    ("HWI_vec06_ECM_Group2", "INTMUX event 2 (events 64..95) -> ECM_dispatch"),
    ("HWI_vec07_TINTH1_Loop", "INTMUX event 7 (TINTH1); unused self-loop"),
    ("HWI_vec08_ECM_Group3", "INTMUX event 3 (events 96..127) -> ECM_dispatch"),
    ("HWI_vec09_EMU_DTDMA_Loop", "Unused self-loop"),
    ("HWI_vec10_Reserved_Loop", "Unused self-loop"),
    ("HWI_vec11_EMU_RTDXRX", "HWI_dispatchCore slot 11 -> RTDX_rxIsr (0x8121F7CC)"),
    ("HWI_vec12_EMU_RTDXTX", "HWI_dispatchCore slot 12 -> RTDX_txIsr (0x8121F574)"),
    ("HWI_vec13_IDMAINT0_Loop", "Unused self-loop"),
    ("HWI_vec14_TINTL0_Tick", "INTMUX event 4 (Timer0) -> HWI_timer0Dispatch (0x8121BC10)"),
    ("HWI_vec15_Reserved_Loop", "Unused self-loop"),
]

# Key verified DDR2 / L2 / DP / .const globals (WS1, WS4, WS6, WS7)
# Format: (addr, end_addr, name, layer, subsystem, source_tu, confidence, notes)
KEY_GLOBALS: List[Tuple[int, int, str, str, str, str, str, str]] = [
    # L2 SRAM (0x10800000..0x10810000)
    (0x10800000, 0x10800080, "g_L2_HPI_BootHeader", "DATA_L2", "DSP_ACTL_HPI_MSGQ", "l2_boot_hdr.c", "VERIFIED", "HPI boot/status header: +00 mode, +04 ready 0x12345670, +08 err, +0C/+10 TX/RX rings, +18 CODE SEG CRC ref"),
    (0x10800080, 0x108000FC, "g_L2_BootNfo", "DATA_L2", "DSP_ACTL_HPI_MSGQ", "l2_boot_hdr.c", "VERIFIED", "Continental BootNfo descriptor (CSF2F0 / DSP / F1FT-14F397-BE)"),
    (0x10800200, 0x10804A00, "g_L2_MEAS_ASP_Buffers", "DATA_L2", "DSP_UART_MEAS_MON", "tsk_meas_asp.c", "VERIFIED", "Six 0xC00-byte MEAS_ASP staging ring buffers (18 KB)"),
    (0x10807800, 0x10807C0C, "g_L2_HPI_TransportCtrl", "DATA_L2", "DSP_ACTL_HPI_MSGQ", "hpi_msgq_transport.c", "VERIFIED", "HPI message-transport control block; +0x404 (0x10807C04) = DSPINT flag"),
    (0x10807C0C, 0x10807C2C, "g_L2_SelfTest_Operands", "DATA_L2", "DSP_L2_SELFTEST", "l2_cpu_selftest.asm", "VERIFIED", "Sec 3: 8 constant test operands copied to 0x10807C80 by L2_SelfTest_Dispatch"),
    (0x10807CAC, 0x10807D0C, "g_L2_BIOS_LOG_Objects", "DATA_L2", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "Sec 6: 4x24B DSP/BIOS LOG objects (0x10807CC4 = primary app LOG_printf handle)"),
    (0x10808000, 0x10809000, "g_L2_BIOS_LOG_Buf3", "DATA_L2", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "4 KB L2 LOG buffer for LOG object 0x10807CF4"),
    # DDR2 Low & Frame Buffers & Algorithm Contexts
    (0x80000040, 0x800000D0, "g_BIOS_DEV_Table", "DATA_DDR2", "TI_EDMA3_IOM_DRV", "ti_dspbios5", "VERIFIED", "4x0x24B DEV objects: /MCASP (0x80000040), /UART0 (0x80000064), /CCDC (0x80000088), /VPBE (0x800000AC)"),
    (0x800000D0, 0x800000FC, "g_HPI_MSGQ_TransportObj", "DATA_DDR2", "DSP_ACTL_HPI_MSGQ", "hpi_msgq_transport.c", "VERIFIED", "HPI MSGQ transport object: +08 TX ring, +0C RX ring, +10/+14 TX head/tail, +18/+1C RX head/tail"),
    (0x80000100, 0x80000130, "g_CCDC_PinnedFrameFIFO", "DATA_DDR2", "DSP_CCDC_ROI_VIDEO", "ccdc_task.c", "VERIFIED", "4x12B tore-free completed-frame FIFO {FrameCnt, lines-1, pkt_ptr}; index @ DP 0x80A57700"),
    (0x80000B10, 0x80000BF0, "g_CCDC_DriverState", "DATA_DDR2", "TI_EDMA3_IOM_DRV", "iom_ccdc_drv.c", "VERIFIED", "CCDC 16-entry fn table, chanp 0x80000B64 (+14 frameCnt 0x80000B78, +24 frameInUse 0x80000B88), params 0x80000BAC (752x480)"),
    (0x80000C08, 0x80000DC8, "g_CCDC_FrameDescriptors", "DATA_DDR2", "DSP_CCDC_ROI_VIDEO", "ccdc_task.c", "VERIFIED", "7x64B frame packet descriptors (+08 pixel_buf, +20 FrameCnt, +2C refcnt, +30 dma_owned, +3C pinned)"),
    (0x80000E00, 0x804D2A00, "g_CCDC_VideoFrameBuffers", "DATA_DDR2", "DSP_CCDC_ROI_VIDEO", "ccdc_task.c", "VERIFIED", "7 contiguous 752x480x2 (0xB0400 = 721,920 B) raw 10-bit-in-16-bit frame buffers"),
    (0x804D2A18, 0x8081DCC8, "g_SR_VisionInstance", "DATA_DDR2", "DSP_SR_SIGN_REC", "sr_main.c", "VERIFIED", "Primary Sign Recognition (TSR) vision algorithm instance (~3.29 MB .far)"),
    (0x8081DED0, 0x8081E820, "g_SigMon_LiveDescriptors", "DATA_DDR2", "DSP_UART_MEAS_MON", "sig_monitor.c", "VERIFIED", "46x0x30B live signal plausibility monitor descriptors (+0x4C=0x8081DF1C)"),
    (0x8081E820, 0x8081EB8C, "g_SR_ResultWorkBuf", "DATA_DDR2", "DSP_SR_SIGN_REC", "sr_main.c", "VERIFIED", "TSR working result buffer populated by 0x811B4FD8"),
    (0x8081EBD8, 0x8081ED94, "g_LD_StepOutputBlock", "DATA_DDR2", "DSP_LANE_TRACKER", "ld_wrapper.cpp", "VERIFIED", "LD_Step intermediate output block (LR pitch @ 0x8081ED64, blockage @ 0x8081ED54)"),
    (0x8081F298, 0x8091BAE8, "g_LD_AlgoContext", "DATA_DDR2", "DSP_LANE_TRACKER", "src\\kernel\\LaneDetectionAlgo.cpp", "VERIFIED", "Master LaneDetectionAlgo context (A11): +0x6DC..6F8 Canny thresh, +0x87C..8A4 11 gates, +0xA84 v_ego, +0x4B178 tracks (stride 0x36D0), +0xD8C20 FDL out"),
    (0x8091BAE8, 0x8091BB50, "g_LD_InputObj", "DATA_DDR2", "DSP_LANE_TRACKER", "src\\kernel\\LaneDetectionInput.cpp", "VERIFIED", "LaneDetectionInput instance; +0x04 (0x8091BAEC) = active raw_img_ptr"),
    (0x809FB100, 0x80A05100, "g_BIOS_MSGQ_BufferPools", "DATA_DDR2", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "16 contiguous MSGQ/POOL message buffer pools (40 KB); descriptors @ 0x80A05100"),
    (0x80A308F8, 0x80A37290, "g_SR_CountryTable", "DATA_DDR2", "DSP_SR_SIGN_REC", "sr_country_table.c", "VERIFIED", "245-entry country name & traffic sign rules table (.cinit)"),
    (0x80A48720, 0x80A48738, "g_UART0_IOM_Fxns", "DATA_DDR2", "TI_EDMA3_IOM_DRV", "iom_uart_drv.c", "VERIFIED", "/UART0 6-entry IOM function pointer table"),
    (0x80A4E388, 0x80A4E730, "g_ROM_CalibGeomDefaults", "DATA_DDR2", "DSP_ACTL_HPI_MSGQ", "param_banks.c", "VERIFIED", "ROM default vehicle/camera geometry (235 floats) + 292B TSR defaults @ 0x80A4E60C"),
    (0x80A4E730, 0x80A4EBAC, "g_ROM_0x3010_Defaults", "DATA_DDR2", "DSP_ACTL_HPI_MSGQ", "ipc_staging_ld.c", "VERIFIED", "1148B (0x47C) ROM defaults mirrored to 0x80A526C0..B3B (matches M32R 0x0EAE00..B27B)"),
    (0x80A52098, 0x80A52610, "g_EDMA3_GlobalConfig", "DATA_DDR2", "TI_EDMA3_IOM_DRV", "ti_edma3_drv.c", "VERIFIED", "TI EDMA3 LLD global config (64 DMA/8 QDMA/128 PaRAM, CC 0x01C00000, events 36..40)"),
    (0x80A52610, 0x80A526A0, "g_IPC_Staging_LaneOut", "DATA_DDR2", "DSP_ACTL_HPI_MSGQ", "ipc_staging_ld.c", "VERIFIED", "35-word (0x8C B) Lane Detection output staging + valid word 0x80A5269C -> 0x2010 +0x000"),
    (0x80A526A0, 0x80A526C0, "g_IPC_Staging_AutoAlign", "DATA_DDR2", "DSP_ACTL_HPI_MSGQ", "ipc_staging_ld.c", "VERIFIED", "Auto-alignment 4w data + status pair + valid words -> 0x2010 +0x400/+0x414"),
    (0x80A526C0, 0x80A52B3C, "g_IPC_Live_0x3010_Bank", "DATA_DDR2", "DSP_ACTL_HPI_MSGQ", "ipc_staging_ld.c", "VERIFIED", "Live 1148B 0x3010 parameter mirror (Prov 5 AHB @ 0x80A528F4, Prov 9 NightLight @ 0x80A527F0; getters DEAD)"),
    (0x80A52B3C, 0x80A52EFC, "g_IPC_Staging_TSROut", "DATA_DDR2", "DSP_SR_SIGN_REC", "ipc_staging_tsr.c", "VERIFIED", "0x36C B TSR table (count+8x0x6C) + valid 0x80A52EA8 + 3 supplemental blocks -> 0x2010 +0x090/+0x438..484"),
    (0x80A53B70, 0x80A53BC0, "g_IPC_Staging_ICTelemetry", "DATA_DDR2", "DSP_ACTL_HPI_MSGQ", "ipc_staging_misc.c", "VERIFIED", "Read-only M32R Imager Control (IC) structs #2 (0x80A53B70) & #1 (0x80A53B98) from 0x2008"),
    (0x80A53BC8, 0x80A53BE0, "g_IPC_Staging_Heartbeats", "DATA_DDR2", "DSP_ACTL_HPI_MSGQ", "ipc_staging_misc.c", "VERIFIED", "Blk4 (0x80A53BC8) & Blk5 (0x80A53BD4) vision task heartbeats {ts, 66ms, valid} -> 0x2010 +0x420/+0x42C"),
    (0x80A554D0, 0x80A554F0, "g_MON_TaskNameTable", "DATA_DDR2", "DSP_UART_MEAS_MON", "tsk_mon.c", "VERIFIED", "8-entry application monitored task name table"),
    (0x80A56190, 0x80A56200, "g_LD_ConfigStruct28W", "DATA_DDR2", "DSP_LANE_TRACKER", "ld_app_adapter.c", "VERIFIED", "28-word LD geometry & hardcoded gate configuration built by 0x811E2CEC"),
    (0x80A56258, 0x80A56280, "g_Cali_PosAndOrient", "DATA_DDR2", "DSP_ACTL_HPI_MSGQ", "actl_cali_prov.c", "VERIFIED", "Camera X/Y/Z (0x80A56258) & Provider 0x2B pitch/roll/yaw/qual/valid (0x80A5626C)"),
    (0x80A5674C, 0x80A567BC, "g_IOM_Fxns_CCDC_VPBE_MCASP", "DATA_DDR2", "TI_EDMA3_IOM_DRV", "ti_dspbios5", "VERIFIED", "IOM_Fxns tables for /CCDC (0x80A5674C), /VPBE (0x80A56774), /MCASP (0x80A567A0)"),
    (0x80A568AC, 0x80A568B8, "g_IPC_TrailerEchoWords", "DATA_DDR2", "DSP_ACTL_HPI_MSGQ", "actl_msg_pack.c", "VERIFIED", "0x2008->0x2010 echoed seq (0x80A568AC), 55AA55AA marker (0x80A568B0), CRC echo (0x80A568B4)"),
    # DP-relative .bss globals (B14 = 0x80A569C0..0x80A57AE8)
    (0x80A569C0, 0x80A569CC, "g_DP_MEM_SegmentTable", "DATA_DP_BSS", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "DP[0..2]: MEM heap segment 0 descriptor {base=0x80E00000, len=0x100000, flags=1}"),
    (0x80A569CC, 0x80A56DCC, "g_DP_ECM_DispatchTable", "DATA_DP_BSS", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "DP+0x00C..0x40C: 128 combined-event ISR/arg callback slots (groups 0..3)"),
    (0x80A56DD0, 0x80A56DD4, "g_DP_DDR2_HeapSegId", "DATA_DP_BSS", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "DP[260]: holds segment ID 0 referenced by TSK objects"),
    (0x80A56DEC, 0x80A56E00, "g_DP_DEV_InitTable", "DATA_DP_BSS", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "DP[267..271]: 4 DEV init pointers (/MCASP, /UART0, /CCDC, /VPBE) + count=4"),
    (0x80A57154, 0x80A5715C, "g_DP_LD_YawEstState", "DATA_DP_BSS", "DSP_LANE_TRACKER", "src\\kernel\\LaneDetectionAlgo.cpp", "VERIFIED", "DP[485..486]: persistent state used by AmbiguousSituations/YawRateEstimation (0x811456D8)"),
    (0x80A571A8, 0x80A572A8, "g_DP_HWI_DispatchTable", "DATA_DP_BSS", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "DP+0x7E8: 16x16B HWI dispatch records indexed by HWI_dispatchCore (0x81218B20)"),
    (0x80A57354, 0x80A5735C, "g_DP_MEM_SegCountAndPtr", "DATA_DP_BSS", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "DP[613]=1 segment count, DP[614]=0x80A569C0 MEM_memtab pointer"),
    (0x80A575C4, 0x80A575C8, "g_DP_L2SelfTest_Selector", "DATA_DP_BSS", "DSP_L2_SELFTEST", "tsk_mon.c", "VERIFIED", "DP[769]: self-test rotation index (0..6, init=8) shared by TSK_MON & L2_SelfTest_Dispatch"),
    (0x80A575CC, 0x80A575D0, "g_DP_MON_CycleCounter", "DATA_DP_BSS", "DSP_UART_MEAS_MON", "tsk_mon.c", "VERIFIED", "DP[771]: TSK_MON cycle counter (mod 10 triggers L2 self-test)"),
    (0x80A575EC, 0x80A575FC, "g_DP_MON_CodeSegCrcState", "DATA_DP_BSS", "DSP_UART_MEAS_MON", "tsk_mon.c", "VERIFIED", "DP[782] (0x80A575F8): computed CODE SEG CRC-32; DP byte 3074 (0x80A575C2) enable flag"),
    (0x80A57600, 0x80A57604, "g_DP_ErrnoOrErrorSink", "DATA_DP_BSS", "DSP_LANE_TRACKER", "ld_assert.cpp", "VERIFIED", "DP[784]: highest-traffic DP slot (1,090 STW writes across src\\kernel\\*.cpp & libm error/status paths)"),
    (0x80A57700, 0x80A57704, "g_DP_CCDC_FifoNextIdx", "DATA_DP_BSS", "DSP_CCDC_ROI_VIDEO", "ccdc_task.c", "VERIFIED", "DP[848]: next write index (0..3) into 4-slot pinned frame FIFO 0x80000100"),
    (0x80A57728, 0x80A57754, "g_DP_MSGQ_Handles", "DATA_DP_BSS", "DSP_ACTL_HPI_MSGQ", "actl_msgq_init.c", "VERIFIED", "DP[858]=ERR, [862]=BuildRoiList, [863..865]=ROI_LOW/MID/HIGH, [868]=HostACTL (0x80A57750)"),
    (0x80A5776C, 0x80A57770, "g_DP_LD_AssertHandlerPtr", "DATA_DP_BSS", "DSP_LANE_TRACKER", "ld_assert.cpp", "VERIFIED", "DP[875]: handler object pointer loaded by LD_AssertReport (0x811FBEC0)"),
    (0x80A5781C, 0x80A57820, "g_DP_McBSP0_RegBase", "DATA_DP_BSS", "TI_EDMA3_IOM_DRV", "spi_nor_mcbsp0.c", "VERIFIED", "DP[919]: initialized to 0x01D01000 (McBSP1/periph base; 29 LDW refs)"),
    (0x80A57A18, 0x80A57A1C, "g_DP_SPI_FlashBootStatus", "DATA_DP_BSS", "DSP_ACTL_HPI_MSGQ", "tsk_actl_main.c", "VERIFIED", "DP[1046]: boot-time SPI NOR Flash status/ID"),
    (0x80A57AA8, 0x80A57AAC, "g_DP_EDMA3_DrvHandle", "DATA_DP_BSS", "TI_EDMA3_IOM_DRV", "roi_edma_glue.c", "VERIFIED", "DP[1082]: opened TI EDMA3 LLD driver handle"),
    # Stacks, Heap, RTDX, BIOS objects
    (0x80A57EE8, 0x80A57F0C, "g_PINIT_CtorTable", "DATA_DDR2", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "Sec 16: 8 C++ static constructor pointers + NULL terminator"),
    (0x80A57F0C, 0x80A57F2C, "g_BIOS_KernelFxnTable", "DATA_DDR2", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "8-entry BIOS kernel function table (SEM/TSK/SYS)"),
    (0x80A60000, 0x80A64000, "g_BIOS_SystemStack", "DATA_DDR2", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "16 KB boot/HWI system stack (pre-filled 0x00C0FFEE, SP=0x80A63FF8)"),
    (0x80E00000, 0x80F00000, "g_BIOS_MEM_HeapSeg0", "DATA_DDR2", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "1 MB DSP/BIOS dynamic heap segment 0 (almost empty at runtime)"),
    (0x80F00080, 0x80F080F8, "g_RTDX_BufferAndState", "DATA_DDR2", "TI_RTDX", "ti_rtdx", "VERIFIED", "32 KB JTAG RTDX ring buffer + state @ 0x80F0808C..E8"),
    (0x80F100F8, 0x80F2A8F8, "g_BIOS_TaskStacks", "DATA_DDR2", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "Contiguous static stacks for 10 app tasks (pre-filled 0xBEBEBEBE)"),
    (0x80F2A8F8, 0x80F2ADD8, "g_BIOS_TSK_Objects", "DATA_DDR2", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "13x0x60B static DSP/BIOS TSK objects"),
    (0x80F2B1D8, 0x80F2B548, "g_BIOS_SEM_Objects", "DATA_DDR2", "TI_DSPBIOS", "ti_dspbios5", "VERIFIED", "20x44B static DSP/BIOS SEM objects (tag 0xABC0)"),
    # Key .const tables
    (0x810FC270, 0x810FE270, "k_CRC32_IEEE_Tables", "DATA_CONST", "DSP_UART_MEAS_MON", "crc32_ieee.c", "VERIFIED", "8 KB IEEE CRC-32 slicing-by-8 lookup tables (CODE SEG check)"),
    (0x81104D40, 0x81105BC0, "k_SigMon_DescriptorTable", "DATA_CONST", "DSP_UART_MEAS_MON", "sig_monitor.c", "VERIFIED", "46x0x30B signal plausibility monitor descriptor ROM table"),
    (0x81108400, 0x81108C00, "k_CRC32C_Castagnoli_Tables", "DATA_CONST", "DSP_ACTL_HPI_MSGQ", "crc32c.c", "VERIFIED", "2 KB Castagnoli CRC-32C tables (HPI IPC 0x81108400 & UART 0x81108800)"),
    (0x8110CE60, 0x8110CFA0, "k_IPC_0x3010_ProviderTable1", "DATA_CONST", "DSP_ACTL_HPI_MSGQ", "actl_ipc.c", "VERIFIED", "Primary 0x3010 provider dispatch table (8B entries: fn_ptr, id)"),
    (0x8110E250, 0x8110E304, "k_IPC_RxDispatchTable", "DATA_CONST", "DSP_ACTL_HPI_MSGQ", "actl_ipc.c", "VERIFIED", "DSP IPC receive dispatch table (12B entries: msgId, handler, flags|len)"),
    (0x8110F200, 0x8110F230, "k_IPC_0x3010_ProviderTable2", "DATA_CONST", "DSP_ACTL_HPI_MSGQ", "actl_ipc.c", "VERIFIED", "Secondary 0x3010 provider dispatch table (incl. 0x2B CALI @ 0x8110F218)"),
    (0x81110040, 0x81110054, "k_LD_ConfidenceBaseLUT", "DATA_CONST", "DSP_LANE_TRACKER", "src\\kernel\\LaneDetectionAlgo.cpp", "VERIFIED", "5-float track-state confidence LUT {0.0, 0.1, 0.6, 0.6, 1.0}"),
]

# Mapping from src\kernel\*.cpp TU name to canonical Continental subsystem
KERNEL_TU_TO_SUBSYSTEM: Dict[str, str] = {
    "src\\kernel\\LaneDetectionAlgoTLB.cpp": "DSP_LANE_TRACKER",
    "src\\kernel\\LaneDetectionAlgo.cpp": "DSP_LANE_TRACKER",
    "src\\kernel\\LaneDetectionAlgoInit.cpp": "DSP_LANE_TRACKER",
    "src\\kernel\\LaneDetectionAlgoFeatures.cpp": "DSP_LANE_FEATURES_CANNY",
    "src\\kernel\\LDLaneSensor.cpp": "DSP_LANE_FDL_CLOTHOID",
    "src\\kernel\\FDLAlgo.cpp": "DSP_LANE_FDL_CLOTHOID",
    "src\\kernel\\LDPreprocess_TMS320DM6437.cpp": "DSP_LANE_FEATURES_CANNY",
    "src\\kernel\\LDObstacleTracker.cpp": "DSP_LANE_OBSTACLE",
    "src\\kernel\\LDUDUtMatrix.cpp": "DSP_LANE_TRACKER",
    "src\\kernel\\LDLaneTracker.cpp": "DSP_LANE_TRACKER",
    "src\\kernel\\LDBoundaryTracker.cpp": "DSP_LANE_TRACKER",
    "src\\kernel\\LDPreprocess.cpp": "DSP_LANE_FEATURES_CANNY",
    "src\\kernel\\LDYawRateEstimator.cpp": "DSP_LANE_TRACKER",
    "src\\kernel\\LDLaneSensorFlow.cpp": "DSP_LANE_FDL_CLOTHOID",
    "src\\kernel\\LaneDetectionAlgoBlockage.cpp": "DSP_AUTOCAL_BLOCKAGE",
    "src\\kernel\\LDDashedSegmentTracker.cpp": "DSP_LANE_TRACKER",
    "src\\kernel\\LDUDUtKalman.cpp": "DSP_LANE_TRACKER",
    "src\\kernel\\LDMatrix.cpp": "DSP_LANE_TRACKER",
    "src\\kernel\\clothoidtracker.cpp": "DSP_LANE_FDL_CLOTHOID",
    "src\\kernel\\Lane.cpp": "DSP_LANE_TRACKER",
    "src\\kernel\\LDSpeedSensor.cpp": "DSP_LANE_TRACKER",
    "src\\kernel\\LaneDetectionParam.cpp": "DSP_LANE_TRACKER",
    "src\\kernel\\LDHistogram.cpp": "DSP_LANE_TRACKER",
    "src\\kernel\\LaneDetectionOutput.cpp": "DSP_LANE_TRACKER",
    "src\\kernel\\LaneDetectionInput.cpp": "DSP_LANE_TRACKER",
}


@dataclass
class Insn:
    addr: int
    size: int
    parallel: bool
    pred: str
    mn: str
    ops: str


@dataclass
class FunctionRecord:
    addr: int
    end_addr: int
    sect: str
    name: str = ""
    layer: str = ""
    subsystem: str = ""
    source_tu: str = ""
    confidence: str = "HYPOTHESIS"
    notes: str = ""
    entry_reasons: Set[str] = field(default_factory=set)
    callers: Set[int] = field(default_factory=set)
    callees: Set[int] = field(default_factory=set)
    strings: List[str] = field(default_factory=list)
    dp_refs: Set[int] = field(default_factory=set)
    periph_refs: Set[int] = field(default_factory=set)
    data_refs: Set[int] = field(default_factory=set)
    const_refs: Set[int] = field(default_factory=set)


def in_any_code_section(addr: int) -> Optional[str]:
    for sect, (lo, hi, _) in CODE_SECTIONS.items():
        if lo <= addr < hi:
            return sect
    return None


def parse_disassembly(dis_path: pathlib.Path) -> Dict[str, List[Insn]]:
    by_sect: Dict[str, List[Insn]] = {s: [] for s in CODE_SECTIONS}
    cur_sect: Optional[str] = None
    with open(dis_path, "r", encoding="latin-1") as f:
        for line in f:
            s = line.strip()
            if s.startswith(".sect"):
                m = re.search(r'"([^"]+)"', s)
                cur_sect = m.group(1) if m and m.group(1) in CODE_SECTIONS else None
                continue
            if cur_sect is None:
                continue
            m = LINE_RE.match(line.rstrip("\r\n"))
            if not m:
                continue
            addr = int(m.group(1), 16)
            hexop = m.group(2)
            size = 2 if len(hexop) == 4 else 4
            parallel = bool(m.group(3))
            pred = (m.group(4) or "").strip()
            mn = m.group(5)
            ops = m.group(6).strip()
            by_sect[cur_sect].append(Insn(addr, size, parallel, pred, mn, ops))
    return by_sect


def load_strings(path: pathlib.Path) -> Dict[int, str]:
    out: Dict[int, str] = {}
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            parts = line.rstrip("\r\n").split("\t", 1)
            if len(parts) == 2:
                out[int(parts[0], 16)] = parts[1]
    return out


def load_refs(path: pathlib.Path) -> Tuple[List[Tuple[int, int, str]], Dict[int, List[Tuple[int, str]]]]:
    all_refs: List[Tuple[int, int, str]] = []
    by_insn: Dict[int, List[Tuple[int, str]]] = defaultdict(list)
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            if line.startswith("insn\t"):
                continue
            parts = line.rstrip("\r\n").split("\t")
            if len(parts) < 3:
                continue
            ia = int(parts[0], 16)
            ta = int(parts[1], 16)
            kind = parts[2]
            all_refs.append((ia, ta, kind))
            by_insn[ia].append((ta, kind))
    return all_refs, by_insn


def extract_structural_code_ptrs(img: DSPImage) -> Tuple[Dict[int, Set[str]], Set[int]]:
    """Extract verified code pointers from post-.cinit DDR2/L2/.const tables and .switch jump tables."""
    ptr_reasons: Dict[int, Set[str]] = defaultdict(set)

    # .switch jump tables (Sec 11: 0x81220820..0x81220C70) -> intra-function branch targets!
    switch_targets: Set[int] = set()
    for a in range(0x81220820, 0x81220C70, 4):
        w = img.u32(a)
        if w is not None and in_any_code_section(w):
            switch_targets.add(w)

    # 13 TSK objects (0x80F2A8F8..0x80F2ADD8, stride 0x60)
    for i in range(13):
        obj = 0x80F2A8F8 + i * 0x60
        init_sp = img.u32(obj + 0x30)
        name_ptr = img.u32(obj + 0x50)
        tname = img.cstr(name_ptr) if name_ptr else f"TSK_{i}"
        if init_sp:
            pc = img.u32(init_sp + 0x54)
            if pc and in_any_code_section(pc):
                ptr_reasons[pc].add(f"TSK:{tname}")

    # 4 DEV / IOM_Fxns tables + DEV init table 0x80A56DEC
    for i in range(4):
        dev = 0x80000040 + i * 0x24
        fxns = img.u32(dev + 0x10)
        dname = img.cstr(img.u32(dev + 0x0C)) or f"DEV_{i}"
        if fxns:
            n_ops = 8 if dname in ("/CCDC", "/VPBE") else 6
            for j in range(n_ops):
                fn = img.u32(fxns + j * 4)
                if fn and in_any_code_section(fn):
                    ptr_reasons[fn].add(f"IOM:{dname}[{j}]")
    for j in range(4):
        fn = img.u32(0x80A56DEC + j * 4)
        if fn and in_any_code_section(fn):
            ptr_reasons[fn].add("DEV_INIT")

    # .pinit C++ constructors (0x80A57EE8..0x80A57F0C)
    for a in range(0x80A57EE8, 0x80A57F08, 4):
        fn = img.u32(a)
        if fn and in_any_code_section(fn):
            ptr_reasons[fn].add("PINIT")

    # HWI dispatch table (0x80A571A8, 16x16B), ECM table (0x80A569CC, 128x8B), BIOS fn table (0x80A57F0C)
    for i in range(16):
        fn = img.u32(0x80A571A8 + i * 16)
        if fn and in_any_code_section(fn):
            ptr_reasons[fn].add(f"HWI_SLOT:{i}")
    for i in range(128):
        fn = img.u32(0x80A569CC + i * 8)
        if fn and in_any_code_section(fn):
            ptr_reasons[fn].add("ECM_TBL")
    for a in range(0x80A57F0C, 0x80A57F2C, 4):
        fn = img.u32(a)
        if fn and in_any_code_section(fn):
            ptr_reasons[fn].add("BIOS_FXN_TBL")

    # Tick list & idle function lists
    for tbl, cnt, tag in [(0x80F2B73C, 1, "TICK_LIST"), (0x80F2B6C8, 7, "IDLE_LIST"), (0x80F2B6E4, 5, "IDLE_LIST")]:
        for j in range(cnt):
            fn = img.u32(tbl + j * 4)
            if fn and in_any_code_section(fn):
                ptr_reasons[fn].add(tag)

    # IPC receive dispatch table (0x8110E250, 15 entries x 12B)
    for i in range(15):
        base = 0x8110E250 + i * 12
        msg_id = img.u16(base)
        fn = img.u32(base + 4)
        if fn and in_any_code_section(fn):
            ptr_reasons[fn].add(f"IPC_RX:0x{msg_id:04X}")

    # 0x3010 Provider tables (0x8110CE60..0x8110CFA0, 0x8110F208..0x8110F230)
    for base_lo, base_hi, tag in [(0x8110CE60, 0x8110CFA0, "PROV1"), (0x8110F208, 0x8110F230, "PROV2")]:
        for a in range(base_lo, base_hi, 8):
            fn = img.u32(a)
            pid = img.u32(a + 4)
            if fn and in_any_code_section(fn):
                ptr_reasons[fn].add(f"{tag}:0x{pid:02X}")

    # General post-cinit DDR2 & .const aligned code pointer scan (C++ vtables, monitor tables, CCDC vtable, etc.)
    for base, buf_len in [(0x80000000, 0x1000000), (0x81000000, 0x110208)]:
        blob = img.read_bytes(base, buf_len)
        n = len(blob) // 4
        words = struct.unpack(f"<{n}I", blob)
        for i, w in enumerate(words):
            a = base + i * 4
            if (0x810FC270 <= a < 0x810FE270) or (0x81108400 <= a < 0x81108C00):
                continue  # skip CRC tables
            if (w & 1) == 0 and ((0x81110220 <= w < 0x81201040) or (0x81217A80 <= w < 0x81220820)):
                if w not in switch_targets:
                    ptr_reasons[w].add("DATA_PTR")

    return ptr_reasons, switch_targets


def group_execute_packets(insns: List[Insn]) -> List[List[Insn]]:
    """Group C64x+ instructions into execute packets (skipping .fphead directives)."""
    pkts: List[List[Insn]] = []
    for ins in insns:
        if ins.mn == ".fphead":
            continue
        if ins.parallel and pkts:
            pkts[-1].append(ins)
        else:
            pkts.append([ins])
    return pkts


def parse_branch_target(mn: str, ops: str) -> Optional[int]:
    if mn in ("B", "BNOP", "CALLP") or mn.startswith(("B.", "BNOP.", "CALLP.")):
        m = re.match(r"0x([0-9a-fA-F]{8})", ops)
        if m:
            return int(m.group(1), 16)
    return None


def parse_nop_cycles(ins: Insn) -> int:
    base_mn = ins.mn.split(".")[0]
    if base_mn == "NOP":
        if ins.ops:
            try:
                return int(ins.ops, 0)
            except ValueError:
                return 1
        return 1
    return 0


def is_nop_only_packet(pkt: List[Insn]) -> bool:
    return all(ins.mn.split(".")[0] in ("NOP", ".word") for ins in pkt)


def sets_return_addr_b3(pkts: List[List[Insn]], pi: int) -> bool:
    """True if packets in [pi-2 .. pi+5] load a return address into B3 (manual far-call pattern)."""
    lo = max(0, pi - 2)
    hi = min(len(pkts), pi + 6)
    for j in range(lo, hi):
        for ins in pkts[j]:
            bmn = ins.mn.split(".")[0]
            if bmn == "ADDKPC" and ",B3" in ins.ops:
                return True
            if bmn in ("MVK", "MVKL", "MVKH", "MVKLH") and ins.ops.endswith(",B3"):
                return True
    return False


def is_uncond_return_or_tailcall(
    pkts: List[List[Insn]],
    pi: int,
    confirmed_entries: Dict[int, Set[str]],
    cur_func_start: int,
    saved_b3_regs: Set[str],
) -> Optional[Tuple[str, int]]:
    """If execute packet pkts[pi] is an unconditional return or external tail-call, return (kind, remaining_delay_cycles)."""
    pkt = pkts[pi]
    for ins in pkt:
        if ins.pred:
            continue
        base_mn = ins.mn.split(".")[0]
        # Compiler epilogue helper: CALLP.S1 0x81200e80, A3 (__pop_rts) — 0 delay packets after this packet!
        if base_mn == "CALLP":
            tgt = parse_branch_target(ins.mn, ins.ops)
            if tgt == 0x81200E80:
                return ("POP_RTS", 0)
        # Register branch return or direct tail-call
        if base_mn in ("B", "BNOP"):
            tgt = parse_branch_target(ins.mn, ins.ops)
            if tgt is None:
                # Register branch: e.g. "B3,5" or "A0,3" or "B3" or "IRP" or "NRP"
                m_reg = re.match(r"([AB]\d+|IRP|NRP)(?:,(\d+))?", ins.ops)
                if m_reg:
                    reg = m_reg.group(1)
                    nops = int(m_reg.group(2)) if m_reg.group(2) else 0
                    if reg in ("B3", "IRP", "NRP") or (reg in saved_b3_regs and not sets_return_addr_b3(pkts, pi)):
                        return (f"RET_{reg}", max(0, 5 - nops))
            else:
                # Direct unconditional branch to a confirmed entry point outside current function
                if tgt in confirmed_entries and tgt != cur_func_start:
                    # Exclude manual far-calls where B3 is set to a local return address!
                    if sets_return_addr_b3(pkts, pi):
                        continue
                    m_nop = re.search(r",(\d+)$", ins.ops)
                    nops = int(m_nop.group(1)) if m_nop else 0
                    return ("TAIL_CALL", max(0, 5 - nops))
    return None


def is_stack_prologue(pkt: List[Insn]) -> bool:
    for ins in pkt:
        if ins.pred:
            continue
        base_mn = ins.mn.split(".")[0]
        if base_mn == "CALLP":
            tgt = parse_branch_target(ins.mn, ins.ops)
            if tgt == 0x81200EA0:
                return True
        if base_mn in ("STW", "STDW") and "*B15--" in ins.ops:
            return True
        if base_mn == "ADDK" and ins.ops.startswith("-") and ins.ops.endswith(",B15"):
            return True
        if base_mn in ("SUBAW", "SUB") and "B15," in ins.ops and ins.ops.endswith(",B15"):
            return True
    return False


def discover_functions(
    insns_by_sect: Dict[str, List[Insn]],
    all_refs: List[Tuple[int, int, str]],
    ptr_reasons: Dict[int, Set[str]],
    switch_targets: Set[int],
) -> Dict[int, FunctionRecord]:
    """Discover all C64x+ function entry points and exact [start, end) ranges."""

    # Map valid executable instruction addresses (excluding .fphead)
    valid_insn_addrs: Set[int] = set()
    insn_by_addr: Dict[int, Insn] = {}
    for sect, insns in insns_by_sect.items():
        for ins in insns:
            if ins.mn != ".fphead":
                valid_insn_addrs.add(ins.addr)
                insn_by_addr[ins.addr] = ins

    # Gather confirmed seed entries per section
    entries_by_sect: Dict[str, Dict[int, Set[str]]] = {s: defaultdict(set) for s in CODE_SECTIONS}

    # 1. Fixed exact-layout sections: .sec00_text, .sec04_text (L2 self-test), .sec07_text (HWI vectors)
    entries_by_sect[".sec00_text"][0x80000000].add("SECT_START")
    for a in (0x10804A00, 0x10805A80, 0x10806A20, 0x10806DE0, 0x10807100, 0x108073C0, 0x10807540, 0x108076A0):
        entries_by_sect[".sec04_text"][a].add("L2_SELFTEST_TABLE")
    for i in range(16):
        entries_by_sect[".sec07_text"][0x81221000 + i * 0x20].add(f"HWI_VEC_{i:02d}")

    # 2. Section starts for general code sections
    general_sects = (".sec05_text", ".sec08_text", ".sec09_text", ".sec13_text", ".sec14_text")
    for s in general_sects:
        lo = CODE_SECTIONS[s][0]
        if lo in valid_insn_addrs:
            entries_by_sect[s][lo].add("SECT_START")

    # 3. Verified anchors
    for a in VERIFIED_FUNC_ANCHORS:
        s = in_any_code_section(a)
        if s in general_sects and a in valid_insn_addrs:
            entries_by_sect[s][a].add("ANCHOR")

    # 4. Structural table pointers (TSK, IOM, HWI, ECM, IPC, Providers, .pinit, vtables)
    for a, reasons in ptr_reasons.items():
        s = in_any_code_section(a)
        if s in general_sects and a in valid_insn_addrs:
            entries_by_sect[s][a].update(reasons)

    # 5. Direct CALLP targets from refs.tsv & disassembly
    for ia, ta, kind in all_refs:
        if kind == "CALL":
            s = in_any_code_section(ta)
            if s in general_sects and ta in valid_insn_addrs:
                entries_by_sect[s][ta].add("CALLP")

    # 6. Non-B3 K-refs targeting code (filter out local forward return addresses like A3 in HWI dispatch)
    for ia, ta, kind in all_refs:
        if kind != "K":
            continue
        s = in_any_code_section(ta)
        if s not in general_sects or ta not in valid_insn_addrs or ta in switch_targets:
            continue
        src_ins = insn_by_addr.get(ia)
        if not src_ins:
            continue
        dest_reg = src_ins.ops.split(",")[-1].strip() if "," in src_ins.ops else ""
        if dest_reg == "B3":
            continue  # explicit return address for manual branch-call
        # Skip local forward return-address loads (e.g. A3 = ia + 0x38 inside HWI_dispatchCore)
        if 0 < (ta - ia) <= 0x100 and ta not in ptr_reasons:
            continue
        entries_by_sect[s][ta].add(f"K_PTR:{dest_reg}")

    # 7. All _push_rts (CALLP 0x81200EA0) prologues
    for s in general_sects:
        for ins in insns_by_sect[s]:
            if ins.mn.startswith("CALLP") and not ins.pred:
                tgt = parse_branch_target(ins.mn, ins.ops)
                if tgt == 0x81200EA0:
                    entries_by_sect[s][ins.addr].add("PUSH_RTS")

    # 8. Control-flow-aware post-return / prologue boundary pass for general sections
    # Also detect manual B/BNOP tail-calls to prologues and switch-table extents
    for s in general_sects:
        pkts = group_execute_packets(insns_by_sect[s])
        if not pkts:
            continue
        sec_lo, sec_hi, _ = CODE_SECTIONS[s]
        confirmed = entries_by_sect[s]

        # Precompute B/BNOP targets per packet for reachability tracking
        # Exclude unconditional B/BNOP to already-confirmed external entries (those are tail calls!)
        # Also map each .switch table reference: if a function loads a K-ref into 0x81220820..0x81220C70,
        # keep track of the maximum switch case target inside this section.
        pkt_fwd_branches: Dict[int, List[int]] = defaultdict(list)
        for pi, pkt in enumerate(pkts):
            p_addr = pkt[0].addr
            for ins in pkt:
                base_mn = ins.mn.split(".")[0]
                if base_mn in ("B", "BNOP"):
                    tgt = parse_branch_target(ins.mn, ins.ops)
                    if tgt is not None and sec_lo <= tgt < sec_hi:
                        pkt_fwd_branches[pi].append(tgt)

        # Iterative pass (2 rounds so newly discovered entries act as tail-call targets too)
        for _round in range(2):
            sorted_conf = sorted(confirmed.keys())
            cur_func_start = pkts[0][0].addr
            max_reach = cur_func_start
            saved_b3_regs: Set[str] = set()
            # Track whether we are counting down delay slots after an unconditional return
            pending_ret_cycles: Optional[int] = None
            post_ret_ready = False

            for pi, pkt in enumerate(pkts):
                p_addr = pkt[0].addr

                # If this packet starts a confirmed entry point, reset function state
                if p_addr in confirmed and p_addr != cur_func_start:
                    cur_func_start = p_addr
                    max_reach = p_addr
                    saved_b3_regs.clear()
                    pending_ret_cycles = None
                    post_ret_ready = False

                # If we just finished an unconditional return and skipped NOP padding:
                if post_ret_ready:
                    if is_nop_only_packet(pkt):
                        continue
                    # Check if any earlier branch in this function jumps to or past p_addr
                    if p_addr > max_reach and p_addr not in switch_targets:
                        confirmed[p_addr].add("POST_RET_PROLOGUE" if is_stack_prologue(pkt) else "POST_RET")
                        cur_func_start = p_addr
                        max_reach = p_addr
                        saved_b3_regs.clear()
                        post_ret_ready = False
                        pending_ret_cycles = None
                    else:
                        # Still inside current function (branch jumped over an early return!)
                        post_ret_ready = False

                # Track MV B3, reg (saved return register in leaf/wrapper functions)
                for ins in pkt:
                    if ins.mn.split(".")[0] == "MV" and ins.ops.startswith("B3,"):
                        saved_b3_regs.add(ins.ops.split(",", 1)[1].strip())

                # Find next confirmed entry strictly after cur_func_start to cap intra-function branches
                nxt_idx = bisect.bisect_right(sorted_conf, cur_func_start)
                next_conf = sorted_conf[nxt_idx] if nxt_idx < len(sorted_conf) else sec_hi

                # Update max_reach from intra-function forward branches
                for tgt in pkt_fwd_branches.get(pi, ()):
                    if cur_func_start < tgt < next_conf and tgt not in confirmed:
                        # Heuristic: intra-function branches are within the same function (< 0x4000 ahead)
                        if tgt - p_addr < 0x4000:
                            if tgt > max_reach:
                                max_reach = tgt

                # Check if we are consuming delay slots of an earlier unconditional return
                if pending_ret_cycles is not None:
                    # Determine cycles consumed by this packet
                    nop_c = max((parse_nop_cycles(ins) for ins in pkt), default=0)
                    cyc = max(1, nop_c)
                    pending_ret_cycles -= cyc
                    if pending_ret_cycles <= 0:
                        pending_ret_cycles = None
                        post_ret_ready = True
                    continue

                # Check if THIS packet initiates an unconditional return or tail-call
                ret_info = is_uncond_return_or_tailcall(pkts, pi, confirmed, cur_func_start, saved_b3_regs)
                if ret_info is not None:
                    _, rem = ret_info
                    if rem <= 0:
                        post_ret_ready = True
                    else:
                        pending_ret_cycles = rem

    # Build FunctionRecord map with exact [addr, end_addr)
    funcs: Dict[int, FunctionRecord] = {}
    for sect, (sec_lo, sec_hi, _) in CODE_SECTIONS.items():
        starts = sorted(entries_by_sect[sect].keys())
        for idx, start in enumerate(starts):
            end = starts[idx + 1] if idx + 1 < len(starts) else sec_hi
            funcs[start] = FunctionRecord(
                addr=start,
                end_addr=end,
                sect=sect,
                entry_reasons=set(entries_by_sect[sect][start]),
            )
    return funcs


def populate_callgraph_and_refs(
    funcs: Dict[int, FunctionRecord],
    all_refs: List[Tuple[int, int, str]],
    strings: Dict[int, str],
) -> None:
    """Attach callers, callees, strings, DP globals, peripheral refs, and data/const refs to each function."""
    sorted_starts = sorted(funcs.keys())
    func_ends = [funcs[a].end_addr for a in sorted_starts]

    def owner_of(addr: int) -> Optional[int]:
        idx = bisect.bisect_right(sorted_starts, addr) - 1
        if idx >= 0 and sorted_starts[idx] <= addr < func_ends[idx]:
            return sorted_starts[idx]
        return None

    for ia, ta, kind in all_refs:
        src_fn = owner_of(ia)
        if src_fn is None:
            continue
        frec = funcs[src_fn]

        if kind == "CALL":
            if ta in funcs:
                frec.callees.add(ta)
                funcs[ta].callers.add(src_fn)
            else:
                tgt_fn = owner_of(ta)
                if tgt_fn is not None and tgt_fn != src_fn:
                    frec.callees.add(tgt_fn)
                    funcs[tgt_fn].callers.add(src_fn)
        elif kind == "B":
            # Inter-function branch (tail call or manual far call)
            if ta in funcs and ta != src_fn:
                frec.callees.add(ta)
                funcs[ta].callers.add(src_fn)
        elif kind.startswith("DP:"):
            frec.dp_refs.add(ta)
        elif kind == "K":
            if ta in strings:
                s_val = strings[ta]
                if s_val not in frec.strings:
                    frec.strings.append(s_val)
            elif ta in funcs and ta != src_fn:
                # Function pointer reference (e.g. callback registration or indirect call)
                # Exclude local return-address loads (already filtered)
                pass
            elif 0x01800000 <= ta < 0x02000000 or 0x20000000 <= ta < 0x20010000:
                frec.periph_refs.add(ta)
            elif 0x81000000 <= ta < 0x81110207:
                frec.const_refs.add(ta)
            elif (0x80000000 <= ta < 0x81000000) or (0x10800000 <= ta < 0x10820000):
                frec.data_refs.add(ta)


def infer_tu_ranges(funcs: Dict[int, FunctionRecord]) -> List[Tuple[int, int, str, str, str]]:
    """Compute contiguous translation-unit spans for the 25 src\\kernel\\*.cpp TUs and known module blocks."""
    # Exact min..max function start/end for each src\kernel\*.cpp string reference
    tu_funcs: Dict[str, List[int]] = defaultdict(list)
    for addr, f in funcs.items():
        for s in f.strings:
            if s in KERNEL_TU_TO_SUBSYSTEM:
                tu_funcs[s].append(addr)

    tu_spans: List[Tuple[int, int, str, str, str]] = []
    for tu, addrs in tu_funcs.items():
        lo = min(addrs)
        hi = max(funcs[a].end_addr for a in addrs)
        sub = KERNEL_TU_TO_SUBSYSTEM[tu]
        tu_spans.append((lo, hi, tu, "CONT_APP", sub))
    tu_spans.sort()

    # Check and resolve any slight boundary overlap (none expected; keep sorted)
    # Also add verified contiguous driver / library / subsystem ranges in .sec09_text
    # (only filling gaps outside the 25 src\kernel\*.cpp spans!)
    extra_spans = [
        # Online camera extrinsic calibration math (called from 0x811BF700 with (376,240))
        (0x8118AB80, 0x8118F400, "cam_calib_math.c", "CONT_APP", "DSP_AUTOCAL_BLOCKAGE"),
        # TI EDMA3 LLD & RM (WS1 §7.4)
        (0x8118F400, 0x81192A00, "ti_edma3_drv.c", "TI_EDMA3_IOM_DRV", "TI_EDMA3_IOM_DRV"),
        (0x811A3B00, 0x811A6500, "ti_edma3_rm.c", "TI_EDMA3_IOM_DRV", "TI_EDMA3_IOM_DRV"),
        # Sign Recognition (SR*) contiguous TUs backed by SR* error strings & PCA/QDA tables
        (0x81192A00, 0x8119D500, "sr_shape_srfs.c", "CONT_APP", "DSP_SR_SIGN_REC"),
        (0x811A0B00, 0x811A3B00, "sr_roi_imgproc.c", "CONT_APP", "DSP_SR_SIGN_REC"),
        (0x811ABE00, 0x811AE940, "sr_color_detect.c", "CONT_APP", "DSP_SR_SIGN_REC"),
        (0x811AE940, 0x811B1100, "ld_wrapper.cpp", "CONT_APP", "DSP_LANE_TRACKER"),
        (0x811B1100, 0x811B8560, "sr_main_classifier.c", "CONT_APP", "DSP_SR_SIGN_REC"),
        (0x811B8560, 0x811B9900, "src\\kernel\\LaneDetectionAlgoBlockage.cpp", "CONT_APP", "DSP_AUTOCAL_BLOCKAGE"),
        (0x811BDCC0, 0x811BFC00, "sig_monitor.c", "CONT_APP", "DSP_UART_MEAS_MON"),
        (0x811BFC00, 0x811C1800, "iom_uart_ddc.c", "TI_EDMA3_IOM_DRV", "TI_EDMA3_IOM_DRV"),
        (0x811C3500, 0x811C5500, "sr_srcs_accu_country.c", "CONT_APP", "DSP_SR_SIGN_REC"),
        (0x811C6500, 0x811C9700, "sr_norm_srn.c", "CONT_APP", "DSP_SR_SIGN_REC"),
        (0x811C9700, 0x811CB000, "ccdc_task.c", "CONT_APP", "DSP_CCDC_ROI_VIDEO"),
        (0x811CB000, 0x811D1800, "sr_grad_cutout.c", "CONT_APP", "DSP_SR_SIGN_REC"),
        (0x811D1800, 0x811D2BE0, "iom_ccdc_drv.c", "TI_EDMA3_IOM_DRV", "TI_EDMA3_IOM_DRV"),
        (0x811D2BE0, 0x811D5260, "sr_srcs_islands.c", "CONT_APP", "DSP_SR_SIGN_REC"),
        (0x811D5260, 0x811D6A00, "roi_manager.c", "CONT_APP", "DSP_CCDC_ROI_VIDEO"),
        (0x811D7500, 0x811DB1E0, "param_banks.c", "CONT_APP", "DSP_ACTL_HPI_MSGQ"),
        (0x811DB1E0, 0x811DBD00, "iom_uart_drv.c", "TI_EDMA3_IOM_DRV", "TI_EDMA3_IOM_DRV"),
        (0x811DBD00, 0x811E0C54, "sr_srcl_pca_qda.c", "CONT_APP", "DSP_SR_SIGN_REC"),
        (0x811E0C54, 0x811E1500, "iom_mcasp_drv.c", "TI_EDMA3_IOM_DRV", "TI_EDMA3_IOM_DRV"),
        (0x811E1500, 0x811E2500, "sr_tracker_mgr.c", "CONT_APP", "DSP_SR_SIGN_REC"),
        (0x811E2500, 0x811E3500, "ld_app_adapter.c", "CONT_APP", "DSP_LANE_TRACKER"),
        (0x811E3500, 0x811E3F80, "sr_classifier_db.c", "CONT_APP", "DSP_SR_SIGN_REC"),
        (0x811E4900, 0x811E6800, "ld_app_adapter.c", "CONT_APP", "DSP_LANE_TRACKER"),
        (0x811E6800, 0x811E7200, "ti_rts64plus_libm", "TI_RTS_MATH", "TI_RTS_MATH"),
        (0x811E7200, 0x811E83A0, "crc32_ieee.c", "CONT_APP", "DSP_UART_MEAS_MON"),
        (0x811E8B80, 0x811E9500, "ipc_staging_ld.c", "CONT_APP", "DSP_ACTL_HPI_MSGQ"),
        (0x811E9500, 0x811EA3C0, "tsk_mon.c", "CONT_APP", "DSP_UART_MEAS_MON"),
        (0x811EA3C0, 0x811EB200, "iom_vpbe_drv.c", "TI_EDMA3_IOM_DRV", "TI_EDMA3_IOM_DRV"),
        (0x811EC800, 0x811ECEE0, "tsk_roi_workers.c", "CONT_APP", "DSP_CCDC_ROI_VIDEO"),
        (0x811ECEE0, 0x811EE200, "tsk_meas_asp.c", "CONT_APP", "DSP_UART_MEAS_MON"),
        (0x811EE200, 0x811EEF00, "tsk_uart.c", "CONT_APP", "DSP_UART_MEAS_MON"),
        (0x811EF500, 0x811EFF00, "sr_param_check.c", "CONT_APP", "DSP_SR_SIGN_REC"),
        (0x811EFF00, 0x811F0800, "err_dem.c", "CONT_APP", "DSP_UART_MEAS_MON"),
        (0x811F0800, 0x811F1900, "actl_ipc.c", "CONT_APP", "DSP_ACTL_HPI_MSGQ"),
        (0x811F1900, 0x811F1E88, "ipc_staging_tsr.c", "CONT_APP", "DSP_ACTL_HPI_MSGQ"),
        (0x811F1E88, 0x811F2100, "ld_trig_lut.c", "CONT_APP", "DSP_LANE_TRACKER"),
        (0x811F2100, 0x811F3800, "spi_nor_mcbsp0.c", "TI_EDMA3_IOM_DRV", "TI_EDMA3_IOM_DRV"),
        (0x811F3800, 0x811F4000, "sr_srcs_init.c", "CONT_APP", "DSP_SR_SIGN_REC"),
        (0x811F4AD8, 0x811F5000, "hpi_msgq_transport.c", "CONT_APP", "DSP_ACTL_HPI_MSGQ"),
        (0x811F5240, 0x811F5600, "uart_proto.c", "CONT_APP", "DSP_UART_MEAS_MON"),
        (0x811F5600, 0x811F6000, "actl_msg_pack.c", "CONT_APP", "DSP_ACTL_HPI_MSGQ"),
        (0x811F6100, 0x811F6900, "actl_ipc.c", "CONT_APP", "DSP_ACTL_HPI_MSGQ"),
        (0x811F7800, 0x811F8000, "ipc_staging_misc.c", "CONT_APP", "DSP_ACTL_HPI_MSGQ"),
        (0x811F8D00, 0x811F9300, "roi_edma_glue.c", "CONT_APP", "DSP_CCDC_ROI_VIDEO"),
        (0x811F9400, 0x811F9740, "ld_profiler.c", "CONT_APP", "DSP_LANE_TRACKER"),
        (0x811F9740, 0x811F9C00, "sr_norm_roi.c", "CONT_APP", "DSP_SR_SIGN_REC"),
        (0x811F9C00, 0x811FA000, "tsk_err.c", "CONT_APP", "DSP_UART_MEAS_MON"),
        (0x811FA000, 0x811FA900, "tsk_actl_main.c", "CONT_APP", "DSP_ACTL_HPI_MSGQ"),
        (0x811FA900, 0x811FABC0, "err_dem.c", "CONT_APP", "DSP_UART_MEAS_MON"),
        (0x811FABC0, 0x811FAE00, "sr_error.c", "CONT_APP", "DSP_SR_SIGN_REC"),
        (0x811FB5E0, 0x811FB800, "crc32c.c", "CONT_APP", "DSP_ACTL_HPI_MSGQ"),
        (0x811FB800, 0x811FBEC0, "hpi_boot_handshake.c", "CONT_APP", "DSP_ACTL_HPI_MSGQ"),
        (0x811FBEC0, 0x811FC040, "ld_assert.cpp", "CONT_APP", "DSP_LANE_TRACKER"),
        (0x811FC800, 0x811FCEE0, "l2_boot_hdr.c", "CONT_APP", "DSP_ACTL_HPI_MSGQ"),
        (0x811FCF00, 0x811FD600, "meas_freeze.c", "CONT_APP", "DSP_UART_MEAS_MON"),
        (0x811FD600, 0x811FE400, "actl_msgq_init.c", "CONT_APP", "DSP_ACTL_HPI_MSGQ"),
        (0x811FE400, 0x811FE4C0, "sr_roi_if.c", "CONT_APP", "DSP_SR_SIGN_REC"),
        (0x811FE4C0, 0x81201020, "ti_rts64plus", "TI_RTS_MATH", "TI_RTS_MATH"),
    ]

    # Merge: src\kernel\*.cpp spans take priority over extra_spans
    merged = list(tu_spans)
    for elo, ehi, etu, elayer, esub in extra_spans:
        overlaps = any(not (ehi <= lo or elo >= hi) for lo, hi, _, _, _ in tu_spans)
        if not overlaps:
            merged.append((elo, ehi, etu, elayer, esub))
    merged.sort()
    return merged


def classify_functions(
    funcs: Dict[int, FunctionRecord],
    tu_spans: List[Tuple[int, int, str, str, str]],
) -> None:
    """Assign name, layer, subsystem, source_tu, confidence, and notes to every function."""

    # Pass 1: Section-level & verified anchor assignment
    for addr, f in funcs.items():
        if addr in VERIFIED_FUNC_ANCHORS:
            name, layer, sub, tu, conf, notes = VERIFIED_FUNC_ANCHORS[addr]
            f.name, f.layer, f.subsystem, f.source_tu, f.confidence, f.notes = (
                name, layer, sub, tu, conf, notes
            )
            continue

        if f.sect == ".sec07_text":
            idx = (addr - 0x81221000) // 0x20
            vname, vnote = HWI_VECTOR_NAMES[idx]
            f.name = vname
            f.layer = "TI_DSPBIOS"
            f.subsystem = "TI_DSPBIOS"
            f.source_tu = "ti_dspbios5_vecs"
            f.confidence = "VERIFIED"
            f.notes = vnote
            continue

        if f.sect == ".sec08_text":
            f.layer = "TI_DSPBIOS"
            f.subsystem = "TI_DSPBIOS"
            f.source_tu = "ti_dspbios5"
            f.confidence = "VERIFIED"
            continue

        if f.sect == ".sec13_text":
            f.layer = "TI_DSPBIOS"
            f.subsystem = "TI_DSPBIOS"
            f.source_tu = "ti_dspbios5_init"
            f.confidence = "VERIFIED"
            continue

        if f.sect == ".sec05_text":
            f.layer = "TI_RTS_MATH"
            f.subsystem = "TI_RTS_MATH"
            f.source_tu = "ti_rts64plus_fp"
            f.confidence = "VERIFIED"
            continue

        if f.sect == ".sec14_text":
            f.layer = "TI_RTDX"
            f.subsystem = "TI_RTDX"
            f.source_tu = "ti_rtdx"
            f.confidence = "VERIFIED"
            continue

    # Pass 2: Direct string & peripheral & TU-span classification in .sec09_text
    # Detect libm transcendental math functions in 0x811F4000..0x811FE4C0
    libm_consts = {0x3FE921FB, 0x3FF921FB, 0x400921FB, 0x54442D18, 0x40490FDB, 0x3FC90FDB, 0x3EA2F983, 0x4B800000, 0x43400000}

    for addr, f in sorted(funcs.items()):
        if f.layer:
            continue

        # 2a. Exact src\kernel\*.cpp string reference inside this function
        matched_kernel_tu = None
        for s in f.strings:
            if s in KERNEL_TU_TO_SUBSYSTEM:
                matched_kernel_tu = s
                break
        if matched_kernel_tu:
            f.layer = "CONT_APP"
            f.subsystem = KERNEL_TU_TO_SUBSYSTEM[matched_kernel_tu]
            f.source_tu = matched_kernel_tu
            f.confidence = "VERIFIED"
            continue

        # 2b. Check libm transcendental constants in 0x811F4000..0x811FE4C0
        if 0x811F4000 <= addr < 0x811FE4C0 and (f.data_refs & libm_consts or (not f.strings and not f.periph_refs and not f.dp_refs and any(c in (0x811FECA0, 0x8121E7EC, 0x8121EA00, 0x8121ECE0, 0x8121EB30) for c in f.callees) and len(f.data_refs) == 0)):
            # Check if falls outside known app spans
            pass

        # 2c. Direct string cues (SR*, CCDC, ROI, UART, MEAS, MSGQ, etc.)
        joined_str = " | ".join(f.strings)
        if any(tok in joined_str for tok in ("SRCS", "SRFS", "SRCL", "SRN", "SR ERROR", "SR ", "SRMP", "SR_ROI", "sr param", "classifier", "verifyShape", "p_params_day", "bayer type", "cutout", "suppl sign", "circles reached", "isl_overflow")):
            f.layer = "CONT_APP"
            f.subsystem = "DSP_SR_SIGN_REC"
            f.source_tu = "sr_module"
            f.confidence = "VERIFIED"
            continue
        if any(tok in joined_str for tok in ("CCDC", "VSYNC", "VD0:", "VD1", "Video In", "Videodriver", "Frame complete", "PutFrame")):
            if 0x811D1800 <= addr < 0x811D2BE0:
                f.layer = "TI_EDMA3_IOM_DRV"
                f.subsystem = "TI_EDMA3_IOM_DRV"
                f.source_tu = "iom_ccdc_drv.c"
            else:
                f.layer = "CONT_APP"
                f.subsystem = "DSP_CCDC_ROI_VIDEO"
                f.source_tu = "ccdc_task.c"
            f.confidence = "VERIFIED"
            continue
        if any(tok in joined_str for tok in ("ROI", "Roi", "MQA_ROI", "hBufFrame")):
            f.layer = "CONT_APP"
            f.subsystem = "DSP_CCDC_ROI_VIDEO"
            f.source_tu = "roi_manager.c"
            f.confidence = "VERIFIED"
            continue
        if any(tok in joined_str for tok in ("UART", "/UART0", "Tests Stop")):
            if 0x811DB1E0 <= addr < 0x811DBD00 or 0x811BFC00 <= addr < 0x811C1800:
                f.layer = "TI_EDMA3_IOM_DRV"
                f.subsystem = "TI_EDMA3_IOM_DRV"
                f.source_tu = "iom_uart_drv.c"
            else:
                f.layer = "CONT_APP"
                f.subsystem = "DSP_UART_MEAS_MON"
                f.source_tu = "tsk_uart.c"
            f.confidence = "VERIFIED"
            continue
        if any(tok in joined_str for tok in ("MEASFreeze", "/MCASP", "Checksum of CODE SEG", "Checkpoint failed", "DEM ID")):
            f.layer = "CONT_APP"
            f.subsystem = "DSP_UART_MEAS_MON"
            f.source_tu = "meas_mon.c"
            f.confidence = "VERIFIED"
            continue
        if any(tok in joined_str for tok in ("HostACTL", "DspACTL", "transport message")):
            f.layer = "CONT_APP"
            f.subsystem = "DSP_ACTL_HPI_MSGQ"
            f.source_tu = "actl_msgq_init.c"
            f.confidence = "VERIFIED"
            continue

        # 2d. Direct peripheral cues
        if any(0x01C70400 <= p < 0x01C70500 for p in f.periph_refs):
            f.layer, f.subsystem, f.source_tu, f.confidence = "TI_EDMA3_IOM_DRV", "TI_EDMA3_IOM_DRV", "iom_ccdc_drv.c", "VERIFIED"
            continue
        if any(0x01C72400 <= p < 0x01C72800 for p in f.periph_refs):
            f.layer, f.subsystem, f.source_tu, f.confidence = "TI_EDMA3_IOM_DRV", "TI_EDMA3_IOM_DRV", "iom_vpbe_drv.c", "VERIFIED"
            continue
        if any(p == 0x01C67830 for p in f.periph_refs):
            f.layer, f.subsystem, f.source_tu, f.confidence = "CONT_APP", "DSP_ACTL_HPI_MSGQ", "hpi_msgq_transport.c", "VERIFIED"
            continue

        # 2e. Contiguous TU span lookup
        matched_span = None
        for lo, hi, tu, layer, sub in tu_spans:
            if lo <= addr < hi:
                matched_span = (tu, layer, sub)
                break
        if matched_span:
            tu, layer, sub = matched_span
            f.layer = layer
            f.subsystem = sub
            f.source_tu = tu
            # Verified if inside a src\kernel\*.cpp span or verified driver/RTS span
            f.confidence = "VERIFIED" if (tu.startswith("src\\kernel\\") or layer != "CONT_APP") else "HYPOTHESIS"
            continue

    # Pass 3: Special check for 0x8118AB80..0x8118F400 (math/calib helper called by SigMon/cal 0x811BF700)
    # and remaining unlabeled gaps via call-graph propagation
    for _iter in range(4):
        changed = False
        for addr, f in sorted(funcs.items()):
            if f.layer:
                continue
            # Check if it's a TI RTS libm transcendental function in 0x811F4000..0x811FE4C0
            if 0x811F4000 <= addr < 0x811FE4C0 and not f.strings and not f.periph_refs:
                # If all its callees are TI_RTS_MATH (or leaf) and it has >=2 callers across multiple subsystems
                callee_subs = {funcs[c].subsystem for c in f.callees if c in funcs and funcs[c].subsystem}
                caller_subs = {funcs[c].subsystem for c in f.callers if c in funcs and funcs[c].subsystem}
                if (not callee_subs or callee_subs == {"TI_RTS_MATH"}) and len(caller_subs) >= 2:
                    f.layer = "TI_RTS_MATH"
                    f.subsystem = "TI_RTS_MATH"
                    f.source_tu = "ti_rts64plus_libm"
                    f.confidence = "HYPOTHESIS"
                    changed = True
                    continue

            # Vote from callers & callees (excluding generic TI_RTS_MATH / TI_DSPBIOS)
            votes: Counter = Counter()
            tu_votes: Counter = Counter()
            for nb in f.callers | f.callees:
                nf = funcs.get(nb)
                if nf and nf.subsystem and nf.subsystem not in ("TI_RTS_MATH", "TI_DSPBIOS"):
                    w = 2 if nb in f.callers else 1
                    votes[(nf.layer, nf.subsystem)] += w
                    if nf.source_tu:
                        tu_votes[nf.source_tu] += w
            if votes:
                (lay, sub), _ = votes.most_common(1)[0]
                f.layer = lay
                f.subsystem = sub
                f.source_tu = tu_votes.most_common(1)[0][0] if tu_votes else "unknown"
                f.confidence = "HYPOTHESIS"
                changed = True
        if not changed:
            break

    # Pass 4: Fallback by nearest neighbor TU for any isolated dead/leaf helper in .sec09_text
    sorted_addrs = sorted(funcs.keys())
    for idx, addr in enumerate(sorted_addrs):
        f = funcs[addr]
        if f.layer:
            continue
        # Look left then right within 0x2000 bytes
        assigned = False
        for delta in (-1, 1, -2, 2, -3, 3):
            ni = idx + delta
            if 0 <= ni < len(sorted_addrs):
                nf = funcs[sorted_addrs[ni]]
                if nf.sect == f.sect and nf.layer and abs(nf.addr - addr) < 0x3000:
                    f.layer = nf.layer
                    f.subsystem = nf.subsystem
                    f.source_tu = nf.source_tu or "unknown"
                    f.confidence = "HYPOTHESIS"
                    assigned = True
                    break
        if not assigned:
            f.layer = "CONT_APP"
            f.subsystem = "DSP_ACTL_HPI_MSGQ"
            f.source_tu = "unknown"
            f.confidence = "HYPOTHESIS"

    # Pass 5: Generate deterministic, informative names & notes for unnamed functions
    prefix_map = {
        "TI_DSPBIOS": "BIOS",
        "TI_RTS_MATH": "RTS",
        "TI_RTDX": "RTDX",
        "TI_EDMA3_IOM_DRV": "DRV",
        "DSP_LANE_FEATURES_CANNY": "LDF",
        "DSP_LANE_TRACKER": "LDT",
        "DSP_LANE_OBSTACLE": "LDO",
        "DSP_LANE_FDL_CLOTHOID": "FDL",
        "DSP_AUTOCAL_BLOCKAGE": "LDB",
        "DSP_SR_SIGN_REC": "SR",
        "DSP_ACTL_HPI_MSGQ": "ACTL",
        "DSP_CCDC_ROI_VIDEO": "VID",
        "DSP_UART_MEAS_MON": "MON",
        "DSP_L2_SELFTEST": "L2ST",
    }

    for addr, f in sorted(funcs.items()):
        if not f.name:
            # Check provider / IPC / pinit / vtable hints
            ipc_tags = sorted(r for r in f.entry_reasons if r.startswith("IPC_RX:"))
            prov_tags = sorted(r for r in f.entry_reasons if r.startswith(("PROV1:", "PROV2:")))
            pinit_tags = [r for r in f.entry_reasons if r == "PINIT"]
            if ipc_tags:
                f.name = f"ACTL_HandleMsg_{ipc_tags[0].split(':')[1]}"
                f.confidence = "VERIFIED"
            elif prov_tags:
                f.name = f"Provider_{prov_tags[0].split(':')[1]}_Handler_{addr:08X}"
                f.confidence = "VERIFIED"
            elif pinit_tags:
                f.name = f"pinit_Ctor_{addr:08X}"
                f.confidence = "VERIFIED"
            else:
                pfx = prefix_map.get(f.subsystem, "SUB")
                tu_stem = pathlib.PureWindowsPath(f.source_tu).stem if f.source_tu else ""
                if tu_stem and tu_stem not in ("unknown", "sr_module", "ti_dspbios5", "ti_rts64plus", "ti_rtdx", "ti_dspbios5_init", "ti_rts64plus_fp"):
                    f.name = f"{tu_stem}_sub_{addr:08X}"
                else:
                    f.name = f"{pfx}_sub_{addr:08X}"

        if not f.notes:
            parts: List[str] = []
            reasons_short = sorted(r for r in f.entry_reasons if r != "DATA_PTR")
            if reasons_short:
                parts.append("entry=" + ",".join(reasons_short[:3]))
            elif "DATA_PTR" in f.entry_reasons:
                parts.append("entry=DATA_PTR")
            if f.strings:
                non_tu_strs = [s for s in f.strings if not s.startswith("src\\kernel\\")]
                sample_strs = non_tu_strs[:2] if non_tu_strs else f.strings[:1]
                cleaned = [s.replace("\t", " ")[:48] for s in sample_strs]
                parts.append("str=" + "; ".join(f'"{x}"' for x in cleaned))
            if f.periph_refs:
                parts.append("periph=" + ",".join(f"0x{p:08X}" for p in sorted(f.periph_refs)[:3]))
            if f.dp_refs:
                parts.append(f"dp_refs={len(f.dp_refs)}")
            if not f.callers and "DATA_PTR" not in f.entry_reasons and not any(r.startswith(("TSK:", "IOM:", "HWI_", "IPC_", "PROV", "PINIT", "DEV_INIT", "SECT_START", "L2_")) for r in f.entry_reasons):
                parts.append("no_direct_callers")
            f.notes = " | ".join(parts) if parts else f"sect={f.sect}"


def write_symbols_tsv(
    out_path: pathlib.Path,
    funcs: Dict[int, FunctionRecord],
    all_refs: List[Tuple[int, int, str]],
) -> int:
    """Write combined code functions + key DDR2/L2/DP/.const globals sorted by address."""
    # Count static xrefs to each key global
    global_ref_counts: Counter = Counter()
    for _, ta, kind in all_refs:
        if kind == "K" or kind.startswith("DP:"):
            global_ref_counts[ta] += 1

    rows: List[Tuple[int, str]] = []

    for addr, f in funcs.items():
        size = f.end_addr - f.addr
        notes_clean = f.notes.replace("\t", " ").replace("\r", " ").replace("\n", " ")
        line = (
            f"0x{f.addr:08X}\t0x{f.end_addr:08X}\t{size}\t{f.name}\t"
            f"{f.layer}\t{f.subsystem}\t{f.source_tu}\t"
            f"{len(f.callers)}\t{len(f.callees)}\t{f.confidence}\t{notes_clean}"
        )
        rows.append((addr, line))

    for g_addr, g_end, g_name, g_layer, g_sub, g_tu, g_conf, g_notes in KEY_GLOBALS:
        # Count xrefs targeting anywhere inside [g_addr, g_end)
        ref_cnt = sum(c for ta, c in global_ref_counts.items() if g_addr <= ta < g_end)
        size = g_end - g_addr
        notes_clean = g_notes.replace("\t", " ").replace("\r", " ").replace("\n", " ")
        line = (
            f"0x{g_addr:08X}\t0x{g_end:08X}\t{size}\t{g_name}\t"
            f"{g_layer}\t{g_sub}\t{g_tu}\t"
            f"{ref_cnt}\t0\t{g_conf}\t{notes_clean}"
        )
        rows.append((g_addr, line))

    rows.sort(key=lambda x: x[0])
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8", newline="\n") as out:
        out.write("addr\tend_addr\tsize\tname\tlayer\tsubsystem\tsource_tu\tcallers_count\tcallees_count\tconfidence\tnotes\n")
        for _, line in rows:
            out.write(line + "\n")
    return len(rows)


def print_stats(funcs: Dict[int, FunctionRecord], tu_spans: List[Tuple[int, int, str, str, str]]) -> None:
    print(f"Total code functions discovered: {len(funcs)}")
    total_bytes = sum(f.end_addr - f.addr for f in funcs.values())
    print(f"Total code bytes covered:        {total_bytes:,} (0x{total_bytes:X})")

    print("\n--- By Section ---")
    by_sect = defaultdict(lambda: [0, 0])
    for f in funcs.values():
        by_sect[f.sect][0] += 1
        by_sect[f.sect][1] += f.end_addr - f.addr
    for s in sorted(by_sect):
        cnt, b = by_sect[s]
        lo, hi, role = CODE_SECTIONS[s]
        print(f"  {s:12s} ({role:15s}): {cnt:4d} funcs, {b:7d} / {hi-lo:7d} B")

    print("\n--- By Layer ---")
    by_layer = defaultdict(lambda: [0, 0])
    for f in funcs.values():
        by_layer[f.layer][0] += 1
        by_layer[f.layer][1] += f.end_addr - f.addr
    for lay, (cnt, b) in sorted(by_layer.items(), key=lambda x: -x[1][1]):
        print(f"  {lay:20s}: {cnt:4d} funcs, {b:7d} B ({100.0*b/total_bytes:5.2f}%)")

    print("\n--- By Subsystem ---")
    by_sub = defaultdict(lambda: [0, 0])
    for f in funcs.values():
        by_sub[f.subsystem][0] += 1
        by_sub[f.subsystem][1] += f.end_addr - f.addr
    for sub, (cnt, b) in sorted(by_sub.items(), key=lambda x: -x[1][1]):
        print(f"  {sub:26s}: {cnt:4d} funcs, {b:7d} B ({100.0*b/total_bytes:5.2f}%)")

    print("\n--- By Confidence ---")
    by_conf = Counter(f.confidence for f in funcs.values())
    for k, v in by_conf.items():
        print(f"  {k:12s}: {v:4d} funcs ({100.0*v/len(funcs):5.2f}%)")

    print("\n--- 25 src\\kernel\\*.cpp TU Spans ---")
    for lo, hi, tu, lay, sub in tu_spans:
        if tu.startswith("src\\kernel\\"):
            fcnt = sum(1 for a in funcs if lo <= a < hi)
            print(f"  0x{lo:08X}..0x{hi:08X} ({hi-lo:6d} B, {fcnt:3d} funcs) [{sub:24s}] {tu}")

    print("\n--- Top 20 Call-Graph Hubs (by callers_count) ---")
    for f in sorted(funcs.values(), key=lambda x: -len(x.callers))[:20]:
        print(f"  0x{f.addr:08X}  in={len(f.callers):4d} out={len(f.callees):3d}  [{f.subsystem:20s}] {f.name}")

    print("\n--- Top 15 Fan-Out Hubs (by callees_count) ---")
    for f in sorted(funcs.values(), key=lambda x: -len(x.callees))[:15]:
        print(f"  0x{f.addr:08X}  out={len(f.callees):3d} in={len(f.callers):3d}  [{f.subsystem:24s}] {f.name}")


def main() -> int:
    ap = argparse.ArgumentParser(description="Build TI DM6437 DSP symbol table for F1FT-14F397-BE.")
    ap.add_argument("--stats", action="store_true", help="Print detailed summary statistics")
    args = ap.parse_args()

    img = DSPImage(apply_cinit=True)
    insns_by_sect = parse_disassembly(DSP_DIR / "dsp_full.dis")
    strings = load_strings(DSP_DIR / "strings.tsv")
    all_refs, _ = load_refs(DSP_DIR / "refs.tsv")
    ptr_reasons, switch_targets = extract_structural_code_ptrs(img)

    funcs = discover_functions(insns_by_sect, all_refs, ptr_reasons, switch_targets)
    populate_callgraph_and_refs(funcs, all_refs, strings)
    tu_spans = infer_tu_ranges(funcs)
    classify_functions(funcs, tu_spans)

    total_rows = write_symbols_tsv(OUT_TSV, funcs, all_refs)
    print(f"Wrote {total_rows} symbols ({len(funcs)} functions + {len(KEY_GLOBALS)} globals) to {OUT_TSV}")
    if args.stats:
        print_stats(funcs, tu_spans)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
