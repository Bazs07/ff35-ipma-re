#!/usr/bin/env python3
"""Build the M32R host firmware symbol table + call-graph classification for
F1FT-14F397-AG (Ford Focus Mk3.5 IPMA, Continental CSF2F0, Renesas M32192
big-endian host MCU, flash base 0x00010000, image 0x00010000..0x000F4E37).

Run (from the IPMA repo root):
    python -B tools/re/build_m32r_symbols.py

Inputs (read-only):
    tools/dsp_work/WS5/host.lst                              full M32R disassembly
    firmware/stock/extracted/F1FT-14F397-AG.block00.0x00010000.bin   raw EXE block
    firmware/stock/extracted/AG_strings.txt                  strings at file offsets
    docs/re/m32r_uds_tables.json                             UDS/DEM/NVM/CAN tables (Wave 1; handler anchors)

Outputs (the only files this script writes):
    docs/re/m32r_symbols.tsv            function symbol table (sorted by addr)
    docs/re/m32r_callgraph_summary.md   flash/RAM map + coverage report

Method:
  1. Parse host.lst (one 4-byte word per line, addr == 0x10000 + 4*line_no).
  2. Function entries = {bl/bl.s targets} U {CPU vector bra.l targets in
     0x10000..0x10400} U {prologue starts (push lr / add3 sp,sp,#neg) preceded
     by a return or unconditional branch} U {documented anchor symbols} U
     {aligned u32 words in flash that point at a prologue and are not already
     inside a detected function -> dispatch/function-pointer tables}.
  3. Function end = next entry (exclusive); call graph from bl edges;
     per-function flash/RAM/cal references from all 0x...... operands;
     ASCII strings attached from the raw image.
  4. Layer/subsystem classification from VERIFIED doc anchors, flash range
     rules (DSP Stage-1 loader 0xEC40C..0xF4E17, boot header), address
     clusters (AUTO_CLUSTER) and a leaf-helper heuristic (CRT_MATH_LIB).
"""
from __future__ import annotations

import re
import sys
from bisect import bisect_right
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LST_PATH = ROOT / "tools" / "dsp_work" / "WS5" / "host.lst"
BIN_PATH = ROOT / "firmware" / "stock" / "extracted" / "F1FT-14F397-AG.block00.0x00010000.bin"
STR_PATH = ROOT / "firmware" / "stock" / "extracted" / "AG_strings.txt"
OUT_TSV = ROOT / "docs" / "re" / "m32r_symbols.tsv"
OUT_MD = ROOT / "docs" / "re" / "m32r_callgraph_summary.md"

FLASH_BASE = 0x00010000
FLASH_END = 0x000F4E38          # exclusive; image is 0x00010000..0x000F4E37
TAIL_START = 0x000F4E18         # tail data (CRC32C word @0xF4E30) begins here
LOADER_START = 0x000EC40C       # DSP Stage-1 loader region start (verified)
LOADER_END = 0x000F4E18         # ..0xF4E17 inclusive (verified)
CAL_BASE = 0x00902000           # F1FT-14F398-AG calibration block
CAL_END = 0x0090840E
RAM_BASE = 0x00800000
RAM_END = 0x00840000
HPI_WINDOW = 0x00100000         # host-peripheral window to the DSP

LINE_RE = re.compile(r"^0x([0-9A-Fa-f]{8})\s+((?:[0-9a-fA-F]{2} ){3}[0-9a-fA-F]{2})\s*(.*)$")
CALL_RE = re.compile(r"\bbl(?:\.[ls])?\s+0x([0-9A-Fa-f]{8})")
BRA_RE = re.compile(r"\bbra(?:\.[ls])?\s+0x([0-9A-Fa-f]{8})")
JL_RE = re.compile(r"\bjl\s+(lr|r\d+|fp|sp)\b")
JMP_RE = re.compile(r"\bjmp\s+(lr|r\d+|fp|sp)\b")
PUSH_RE = re.compile(r"\bst\s+(?:lr|r\d+|fp|sp),@-sp\b")
ADD3NEG_RE = re.compile(r"\badd3\s+sp,sp,#0x(?:FF|F[0-9A-F]|[89A-F][0-9A-F])")
HEX_RE = re.compile(r"0x([0-9A-Fa-f]{6,8})\b")
MEM_RE = re.compile(r"\b(?:ld|ldb|ldub|ldh|lduh|st|stb|sth|lock|unlock|mvfc|mvtc)\b")
STR_RE = re.compile(rb"[\x20-\x7e]{6,}")

# ---------------------------------------------------------------------------
# VERIFIED anchor symbols, seeded from docs/architecture/*.md, docs/m32r/*.md,
# docs/dsp/WS5_m32r_consumers_canny.md.  addr -> (name, layer, subsystem, note)
# ---------------------------------------------------------------------------
ANCHORS = {
    0x000AB750: ("RESET_entry", "RTOS_OSEK", "OSEK_BOOT", "reset vector target @0x10000; SW 4.93.06 init"),
    0x0008C5B0: ("VEC_0x10", "RTOS_OSEK", "CPU_VECTOR", "CPU vector slot 0x10"),
    0x000A944C: ("VEC_0x20", "RTOS_OSEK", "CPU_VECTOR", "CPU vector slot 0x20"),
    0x000A9458: ("VEC_0x30", "RTOS_OSEK", "CPU_VECTOR", "CPU vector slot 0x30"),
    0x000D24FC: ("VEC_0x80", "RTOS_OSEK", "CPU_VECTOR", "CPU vector slot 0x80"),
    0x000D2880: ("VEC_0x90", "RTOS_OSEK", "CPU_VECTOR", "CPU vector slot 0x90"),
    0x0001013C: ("TIER0_stub_0x298", "APP_SYSTEM_MAIN", "PATCH_TIER0", "Tier-0 hook stub in free flash (repo patch)"),
    0x00015D94: ("CAL_loader", "APP_CAL_LOADER", "CAL_LOAD", "F1FT-14F398-AG loader; magic 0xAA5AA555 + bounds via 0xAA110"),
    0x000AA110: ("CAL_bounds_check", "APP_CAL_LOADER", "CAL_LOAD", "bounds helper called from 0x15D94"),
    0x000AD1B4: ("CAL_record_apply", "APP_CAL_LOADER", "CAL_APPLY", "applies selected record (idx@arg0+7)*12; JAMCRC via 0xA8C2C/0xA8B30"),
    0x000A8C2C: ("CAL_jamcrc32", "APP_CAL_LOADER", "CAL_CRC", "per-record ~zlib.crc32"),
    0x000A8B30: ("CAL_jamcrc32_b", "APP_CAL_LOADER", "CAL_CRC", "per-record ~zlib.crc32 (alt path)"),
    0x000AD8E4: ("CAL_bootnfo_jamcrc", "APP_CAL_LOADER", "CAL_CRC", "BootNfo+0x1C JAMCRC 0xAD8E4..0xAD910; mismatch -> U2101-00/0x0E08"),
    0x000AD7FC: ("CAL_record_select", "APP_CAL_LOADER", "CAL_SELECT", "chain 0xB36C0 -> 0xB5AD8 -> 0xAD7FC"),
    0x000B36C0: ("CAL_key_match", "APP_CAL_LOADER", "CAL_SELECT", "As-Built key DE00[0:6]+DE02[13]"),
    0x000B5AD8: ("CAL_key_match_b", "APP_CAL_LOADER", "CAL_SELECT", "selection chain middle"),
    0x000AD110: ("NVM_cal_loader", "VECTOR_UDS_DCM_DEM_NVM", "NVM", "provider table idx 0x2B; NVM cal + CALI params"),
    0x000AAE0C: ("CAL_consumer_a", "APP_CAL_LOADER", "CAL_APPLY", "cal record consumer"),
    0x000AD2B4: ("CAL_consumer_b", "APP_CAL_LOADER", "CAL_APPLY", "cal record consumer"),
    0x000AD568: ("CAL_consumer_c", "APP_CAL_LOADER", "CAL_APPLY", "cal record consumer"),
    0x000B2F84: ("CAL_consumer_d", "APP_CAL_LOADER", "CAL_APPLY", "cal record consumer"),
    0x000B30B8: ("CAL_consumer_e", "APP_CAL_LOADER", "CAL_APPLY", "cal record consumer"),
    0x00032E40: ("UDS_0x35_RequestUpload", "VECTOR_UDS_DCM_DEM_NVM", "UDS_SVC35", "frame-grabber cave 1 (repo patch)"),
    0x00032E50: ("UDS_0x36_TransferData", "VECTOR_UDS_DCM_DEM_NVM", "UDS_SVC36", "156B chunks, mod-256 BSC"),
    0x00032E98: ("UDS_0x37_RequestTransferExit", "VECTOR_UDS_DCM_DEM_NVM", "UDS_SVC37", "frame-grabber cave 1"),
    0x00037904: ("UDS_dispatch", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DISPATCH", "service dispatcher; DID table 0xDA238..0xDA5D8"),
    0x00038090: ("UDS_did_jump", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DISPATCH", "jl r0 -> DID handler"),
    0x000E1B70: ("NVM_flash_drv_a", "VECTOR_UDS_DCM_DEM_NVM", "NVM_FLASH", "NVM/DEM flash driver"),
    0x000E1DC4: ("NVM_flash_drv_b", "VECTOR_UDS_DCM_DEM_NVM", "NVM_FLASH", "NVM/DEM flash driver"),
    0x000E1E2E: ("NVM_flash_drv_c", "VECTOR_UDS_DCM_DEM_NVM", "NVM_FLASH", "NVM/DEM flash driver"),
    0x00024650: ("COM_TX_callout_PDU0", "VECTOR_CAN_COM", "CAN_TX", "TX callout pduId0; 0xD4F24[1]=0x24650; bl 0x250D0 @0x24654"),
    0x000250D0: ("COM_HS_0x298_TX_builder", "VECTOR_CAN_COM", "CAN_TX_0x298", "builds 8B PDU @0x807C44; hook site 0x2548C -> 0x1013C"),
    0x0002A08C: ("Com_TriggerTransmit", "VECTOR_CAN_COM", "CAN_TX", "Vector COM trigger (0x2A0DC IRQ lock, 0x2A0E4 HW memcpy)"),
    0x00028DF4: ("Com_TxTransmit", "VECTOR_CAN_COM", "CAN_TX", "Vector COM TX"),
    0x0002A120: ("Com_SendSignal", "VECTOR_CAN_COM", "CAN_TX", "signal staging via 0x8079C4"),
    0x000285F8: ("Com_bitpack_0x298", "VECTOR_CAN_COM", "CAN_TX", "packs signals into 0x807C44..0x807C4B"),
    0x00039C40: ("OSEK_irq_lock", "RTOS_OSEK", "OSEK_IRQ", "IRQ lock around CAN HW TX"),
    0x00039C74: ("OSEK_irq_unlock", "RTOS_OSEK", "OSEK_IRQ", "IRQ unlock"),
    0x00039BB8: ("CAN_HW_tx_memcpy", "M32R_HAL_DRV", "CAN_HW", "memcpy to CAN HW @0x2A0E4"),
    0x0004DFB8: ("I2C_master_drv", "M32R_HAL_DRV", "I2C", "I2C addr 0x98/0x99 -> MT9V024"),
    0x0004F3EC: ("HPI_read_locked", "APP_HPI_DSP_BOOT", "HPI", "HPI window 0x100000 read + HPIA flush"),
    0x0008E4D4: ("DRI_config", "M32R_HAL_DRV", "DRI", "M32192 DRI regs 0x802010/20/28"),
    0x0008BFF8: ("OSEK_lib_dead_func", "RTOS_OSEK", "OSEK_LIB", "dead unreferenced OSEK lib fn; cave 2 0x8BFF8..0x8C17F"),
    0x00020F14: ("AHB_3d_projection", "APP_AHB", "AHB_TRACK", "3D projection H=0.5m, model 0x80E268"),
    0x0006C754: ("AHB_req_calc", "APP_AHB", "AHB_REQ", "Rec27-29 -> 0x80BCC0 -> 0x6C754 -> HS 0x298 b4"),
    0x00080BCC0: ("AHB_cal_apply", "APP_AHB", "AHB_CAL", "applies Rec 27-29 to RAM"),
    0x0003A018: ("LANE_blockB_a", "APP_LKA_LCA_LDW", "LANE_BITS", "Block B Rec14-16 path 0x3A018->0x3C0B0->0x82C6A4"),
    0x0003C0B0: ("LANE_blockB_b", "APP_LKA_LCA_LDW", "LANE_BITS", "Block B -> HS 0x298 b5"),
    0x000ADAF8: ("LANE_out_writer_a", "APP_LKA_LCA_LDW", "LANE_OUT", "writes 0x82C6A4 lane bits"),
    0x000ADB20: ("LANE_out_writer_b", "APP_LKA_LCA_LDW", "LANE_OUT", "writes 0x82C6A4"),
    0x000B1C7C: ("HPI_lane_consumer", "APP_LKA_LCA_LDW", "HPI_IN", "reads 0x82D040 lane output; refs 0xE87F4"),
    0x000B1888: ("HPI_lane_consumer_b", "APP_LKA_LCA_LDW", "HPI_IN", "reads 0x82D040/0x82D0CC"),
    0x000ACACC: ("LANE_pub_writer", "APP_LKA_LCA_LDW", "LANE_OUT", "lane publish writer"),
    0x000D291C: ("TSR_result_consumer", "APP_TSR", "TSR_IN", "reads TSR table 0x82D3A8 (0x36C B)"),
    0x00024698: ("TSR_display_0x1B5", "APP_TSR", "TSR_OUT", "HS 0x1B5 display build"),
    0x000B0E74: ("HPI_0x2010_producer", "APP_HPI_DSP_BOOT", "HPI_OUT", "host side of DSP->Host 0x2010 (0x49C B)"),
    0x000AFA4C: ("AHB_pub_reader", "APP_AHB", "AHB_PUB", "reads 0x82C8FC/0x82C900 sig71 valid"),
    0x000AF9A4: ("AHB_pub_memcpy", "APP_AHB", "AHB_PUB", "memcpy 0x82C88C, 52 B (AHB_PUB_OUT)"),
    0x000B0314: ("SYS_mode_read", "APP_SYSTEM_MAIN", "SYS", "reads 0x82C938 sys_mode"),
    0x00012600: ("VDY_cam_alignment", "APP_VDY", "VDY", "camera alignment 0x82D0D0/0x82D0E4"),
    0x00025390: ("AHB_range_calc", "APP_AHB", "AHB_TRACK", "round(range_m/2.5) -> HS 0x298 b7"),
    0x0006D754: ("AHB_class_select", "APP_AHB", "AHB_CLASS", "node class select"),
    0x0006DB34: ("AHB_class_pick", "APP_AHB", "AHB_CLASS", "0x6DB34..0x6DB9C largest +Y"),
    0x00072B60: ("DRI_pipe_a", "APP_MEAS", "DRI_PIPE", "DRI ring (stride 0x2E4, 21 rows) -> 0x73828/0x742D4"),
    0x00073828: ("DRI_pipe_b", "APP_MEAS", "DRI_PIPE", "bright-spot detector in"),
    0x00072BB8: ("DRI_pipe_c", "APP_MEAS", "DRI_PIPE", "-> 0x742D4"),
    0x000742D4: ("DRI_pipe_d", "APP_MEAS", "DRI_PIPE", "-> 0x7638C"),
    0x0007638C: ("DRI_pipe_e", "APP_MEAS", "DRI_PIPE", "-> 0x75428"),
    0x00075428: ("DRI_pipe_f", "APP_MEAS", "DRI_PIPE", "-> tracker 0x8050A0"),
    0x008050A0: ("AHB_tracker", "APP_AHB", "AHB_TRACK", "200 x 0xA0 B nodes @0x811260"),
    0x00032410: ("UDS_0x22_RDBI_helper", "VECTOR_UDS_DCM_DEM_NVM", "UDS", "frame-grabber cave context"),
    0x00840A4: ("EXE_crc32c_tail_check", "APP_SYSTEM_MAIN", "INTEGRITY", "runtime ~CRC32C tail check 0x840A4..0x840B4, poly 0x82F63B78, range [0x10000..0x10224)+[0x10228..0xF4E30)"),
}
# IRQ vector slots 0x10040..0x1007C -> 0xA7620..0xA76D4 (16 slots, 12 B apart)
for _i, _a in enumerate(range(0xA7620, 0xA76D8, 0xC)):
    ANCHORS[_a] = (f"IRQ_vec_{0x40 + 4 * _i:02X}", "RTOS_OSEK", "CPU_VECTOR", f"CPU vector slot 0x{0x40 + 4 * _i:02X}")

# ---------------------------------------------------------------------------
# Wave-1 RE enrichment: VERIFIED function anchors harvested from the Wave-1
# reports (docs/re/m32r_uds_did_dtc_can.md, m32r_lka_lca_ldw_vdy.md,
# m32r_das_fcw_deep.md, m32r_ahb_tracker_full.md, m32r_xcp_meas_debug.md,
# m32r_rtos_hw_sbl_stage1.md, cal_100pct_field_map.md).  addr -> (name, layer,
# subsystem, note).  Merged with setdefault so earlier seeds win on collision.
# ---------------------------------------------------------------------------
WAVE1_ANCHORS = {
    # ---- 14 OSEK tasks (entry table 0xE3A54[14], m32r_rtos_hw_sbl_stage1.md §3.3)
    0x000A8058: ("OSEK_task_0", "RTOS_OSEK", "OSEK_TASK", "task 0 entry (prio 13); bl 0x8F058 main init then 0x8D724 TerminateTask"),
    0x000A7FBC: ("OSEK_task_1", "RTOS_OSEK", "OSEK_TASK", "task 1 entry (prio 3); bl 0x134F8 then TerminateTask"),
    0x000ABDC0: ("OSEK_task_2", "RTOS_OSEK", "OSEK_TASK", "task 2 entry (prio 1); WaitEvent(1) -> 0x8CA74, 0xA9470"),
    0x000A7FCC: ("OSEK_task_3", "RTOS_OSEK", "OSEK_TASK", "task 3 entry (prio 0); 0x82820 init, WaitEvent(13); drains MEAS rings at frame sync"),
    0x000ABD04: ("OSEK_task_4", "RTOS_OSEK", "OSEK_TASK", "task 4 entry (prio 13); WaitEvent(1) -> 0x8CA74(1)"),
    0x000A8638: ("OSEK_task_5", "RTOS_OSEK", "OSEK_TASK", "task 5 entry (prio 12); WaitEvent(105) -> 0x8CA74(1)"),
    0x000A8068: ("OSEK_task_6", "RTOS_OSEK", "OSEK_TASK", "task 6 entry (prio 11); bl 0x8EF14 then TerminateTask"),
    0x000ABE2C: ("OSEK_task_7", "RTOS_OSEK", "OSEK_TASK", "task 7 entry (prio 10); WaitEvent(1) -> 0x8CA74(7), 0xCF488(10)"),
    0x000A88DC: ("OSEK_task_8_DSP_boot", "RTOS_OSEK", "OSEK_TASK", "task 8 entry (prio 9); WaitEvent(6) -> 0x90F44 DSP/HPI boot state machine"),
    0x000A82F8: ("OSEK_task_9", "RTOS_OSEK", "OSEK_TASK", "task 9 entry (prio 8); loop over table 0x82BE74"),
    0x000A8078: ("OSEK_task_10", "RTOS_OSEK", "OSEK_TASK", "task 10 entry (prio 7); 0x82BC7C, 0xD3448 TSR consumer chain, event 0xF9"),
    0x000ABE78: ("OSEK_task_11_startup", "RTOS_OSEK", "OSEK_TASK", "task 11 entry (prio 6); 0x8B9E0 then ActivateTask(6..9) via 0xAB6EC - startup task"),
    0x000ABE68: ("OSEK_task_12", "RTOS_OSEK", "OSEK_TASK", "task 12 entry (prio 5); bl 0x87274 then TerminateTask"),
    0x000ABFB4: ("OSEK_task_13", "RTOS_OSEK", "OSEK_TASK", "task 13 entry (prio 4); background loop, calls XcpBackground 0xD06E0; 0xA9510"),
    # ---- OSEK kernel API + scheduler (m32r_rtos_hw_sbl_stage1.md §2.2-§3.5)
    0x0008BBA4: ("StartOS", "RTOS_OSEK", "OSEK_KERNEL", "StartOS entry; reached from reset 0xD24F8 via 0xD27F0"),
    0x000D2340: ("reset_handler", "RTOS_OSEK", "OSEK_BOOT", "reset vector body 0xD2340..0xD24F8"),
    0x000D25E4: ("reschedule_ctx_switch", "RTOS_OSEK", "OSEK_SCHED", "reschedule pseudo-vector (offset 0xF0); saves/restores task context"),
    0x000D2710: ("task_start_frame", "RTOS_OSEK", "OSEK_SCHED", "build fake frame + cr6=0xE3A54[task], spu=0xE39E4[task] -> rte"),
    0x000D2720: ("task_resume", "RTOS_OSEK", "OSEK_SCHED", "reload SPU from 0x821AD8[task], pop context -> rte"),
    0x000D2540: ("irq_epilogue_rte", "RTOS_OSEK", "OSEK_IRQ", "IRQ epilogue; calls 0x8BE2C post-hook if [0x806130]!=0xAAAA; rte"),
    0x000D26AC: ("idle_path", "RTOS_OSEK", "OSEK_SCHED", "idle task path when next task == 0xFFFF"),
    0x000D27F0: ("ctx_switch_helper", "RTOS_OSEK", "OSEK_SCHED", "case5 dispatch -> mvtc 0,psw, fill 0x8064C8..0x806130 canary, StartOS"),
    0x000D27D4: ("irq_lock_read", "RTOS_OSEK", "OSEK_IRQ", "IRQ-lock via PSW bit6 used by event dispatcher"),
    0x000AAE0C: ("event_dispatcher", "RTOS_OSEK", "OSEK_EVENT", "event dispatcher 0xAAE0C(event); walks event table 0xE8384"),
    0x000AAB5C: ("SetEvent_core", "RTOS_OSEK", "OSEK_EVENT", "SetEvent core called from 0xAAE0C"),
    0x000AA9A0: ("wake_task", "RTOS_OSEK", "OSEK_EVENT", "wake task: writes 0x82FF00, copies event mask into TCB"),
    0x000AAB58: ("event_tbl_handler_a", "RTOS_OSEK", "OSEK_EVENT", "event table byte[0] handler"),
    0x000AB740: ("event_tbl_handler_b", "RTOS_OSEK", "OSEK_EVENT", "event table byte[1] handler"),
    0x000AAAE0: ("event_tbl_handler_c", "RTOS_OSEK", "OSEK_EVENT", "event table byte[5] handler"),
    0x000AB1B4: ("event_tbl_handler_d", "RTOS_OSEK", "OSEK_EVENT", "event table byte[7] handler (event,1)"),
    0x000AB174: ("event_tbl_handler_e", "RTOS_OSEK", "OSEK_EVENT", "event table byte[8] handler (event,0)"),
    0x0008CA74: ("call_runnable", "RTOS_OSEK", "OSEK_KERNEL", "call runnable/callback r4 (err 0x4201/0x4202)"),
    0x0008CB6C: ("GetEvent_SetEvent", "RTOS_OSEK", "OSEK_KERNEL", "GetEvent/SetEvent-ish (err 0x4301)"),
    0x0008CC38: ("WaitEvent", "RTOS_OSEK", "OSEK_KERNEL", "WaitEvent (err 0x4404)"),
    0x0008D724: ("TerminateTask", "RTOS_OSEK", "OSEK_KERNEL", "TerminateTask/ChainTask (err 0x1204), switches via prio 0xE3AAE"),
    0x000AB6EC: ("ActivateTask", "RTOS_OSEK", "OSEK_KERNEL", "ActivateTask(r4); dispatch switch 0xAB4E4, task-id table 0xE71F8"),
    0x000AB4E4: ("activate_switch", "RTOS_OSEK", "OSEK_KERNEL", "ActivateTask big switch"),
    0x000AB5B8: ("activate_case5", "RTOS_OSEK", "OSEK_KERNEL", "ActivateTask case 5 -> 0xD27F0"),
    0x000A77A0: ("activate_helper", "RTOS_OSEK", "OSEK_KERNEL", "called by ActivateTask; reads 0x805DFC"),
    0x00008C180: ("SetAlarm_core", "RTOS_OSEK", "OSEK_ALARM", "SetAlarm core (alarm, start, cycle); config table 0xE83EC"),
    0x00008C8C0: ("SetEvent", "RTOS_OSEK", "OSEK_ALARM", "SetEvent core called by alarm tick"),
    0x00008D5A4: ("task_wake", "RTOS_OSEK", "OSEK_ALARM", "task wake/ActivateTask from alarm action"),
    0x00008DEE4: ("OS_tick_handler", "RTOS_OSEK", "OSEK_TICK", "OS tick ICU vector 0x100BC; reads MMIO 0x800230 bit6; 0x826344++; alarm tick 0x8AB94"),
    0x0008AB94: ("alarm_tick", "RTOS_OSEK", "OSEK_ALARM", "walks 14 countdowns 0x8262CA[i]; fires 0x8C8C0/0x8D5A4"),
    0x000AB3F4: ("SetRelAlarm", "RTOS_OSEK", "OSEK_ALARM", "SetRelAlarm -> 0x8C180 with start/cycle from 0xE83EC rec"),
    0x00008BE2C: ("scheduler_post_hook", "RTOS_OSEK", "OSEK_SCHED", "called from IRQ epilogue if [0x806130]!=0xAAAA"),
    0x00008C5A0: ("task_exit_addr", "RTOS_OSEK", "OSEK_KERNEL", "task exit address pushed on fake frame"),
    0x00008C5C8: ("os_err_codes", "RTOS_OSEK", "OSEK_KERNEL", "OS error code table (via 0x8BF44 hook)"),
    0x00008BF44: ("os_err_hook", "RTOS_OSEK", "OSEK_KERNEL", "OS error hook (also used as OSEK lock in XCP path)"),
    0x000D14CC: ("event_disp_helper_a", "RTOS_OSEK", "OSEK_EVENT", "called by event dispatcher 0xAAE0C"),
    0x000D14E0: ("event_disp_helper_b", "RTOS_OSEK", "OSEK_EVENT", "event table byte[4] handler"),
    # ---- DSP/HPI boot state machine (task 8)
    0x00090F44: ("DSP_HPI_boot", "APP_HPI_DSP_BOOT", "DSP_BOOT", "DSP boot state machine; r4=0x100000 HPI window, polls 0x910D4/0x910FC, result -> 0x805A8C"),
    0x000910D4: ("DSP_boot_poll_a", "APP_HPI_DSP_BOOT", "DSP_BOOT", "DSP boot poll loop a"),
    0x000910FC: ("DSP_boot_poll_b", "APP_HPI_DSP_BOOT", "DSP_BOOT", "DSP boot poll loop b"),
    # ---- UDS core engine (m32r_uds_did_dtc_can.md master ROM table)
    0x00037060: ("UDS_sid_lookup", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DISPATCH", "SID->slot lookup via 0xDA829"),
    0x00037090: ("UDS_dispatch_core", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DISPATCH", "service instance dispatch via 0xD9FA8/0xDA038"),
    0x00036D68: ("UDS_state_check", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DISPATCH", "session/security state mask check"),
    0x00036F10: ("UDS_nrc_emit", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DISPATCH", "NRC response emitter"),
    0x000372F8: ("UDS_finish", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DISPATCH", "response finish/send"),
    0x00036CF0: ("UDS_set_session", "VECTOR_UDS_DCM_DEM_NVM", "UDS_SESSION", "set session (transitions 0xD9F80)"),
    0x00036D38: ("UDS_set_security", "VECTOR_UDS_DCM_DEM_NVM", "UDS_SESSION", "set security level"),
    0x00036DA0: ("UDS_apply_transition", "VECTOR_UDS_DCM_DEM_NVM", "UDS_SESSION", "apply session transition"),
    0x00036EE0: ("UDS_get_timing", "VECTOR_UDS_DCM_DEM_NVM", "UDS_SESSION", "P2/P2* timing from 0xDA7F0"),
    0x00036E88: ("UDS_session_id_from_nibble", "VECTOR_UDS_DCM_DEM_NVM", "UDS_SESSION", "CANdesc 0x808E84 session nibble -> session ID (DID D100)"),
    0x00037BC4: ("UDS_0x22_RDBI_entry", "VECTOR_UDS_DCM_DEM_NVM", "UDS_SVC22", "0x22 ReadDataByIdentifier entry; max 6 DIDs/frame (0x37BDC cmpi #6)"),
    0x000378B8: ("UDS_did_state_check", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DID", "DID read-session state check"),
    0x000379C8: ("UDS_0x31_RoutineControl_entry", "VECTOR_UDS_DCM_DEM_NVM", "UDS_SVC31", "0x31 RoutineControl entry"),
    0x00037AB8: ("UDS_rid_lookup", "VECTOR_UDS_DCM_DEM_NVM", "UDS_RID", "RID lookup via 0xDA800"),
    0x0003799C: ("UDS_subfunc_lookup", "VECTOR_UDS_DCM_DEM_NVM", "UDS_RID", "subfunc lookup via 0xDA8A3"),
    0x00038644: ("UDS_routine_cmd_bitmask", "VECTOR_UDS_DCM_DEM_NVM", "UDS_RID", "routine command bitmask via 0x38644 (ops 0xDA670)"),
    0x00037F78: ("UDS_session_change_helper", "VECTOR_UDS_DCM_DEM_NVM", "UDS_SESSION", "appends P2/P2* from 0xDA7F0, calls app callback 0x32EE4"),
    0x00032EE4: ("UDS_app_callback", "VECTOR_UDS_DCM_DEM_NVM", "UDS_SESSION", "application session-change callback"),
    0x00031E50: ("UDS_session_change_cb", "VECTOR_UDS_DCM_DEM_NVM", "UDS_SESSION", "resets routine flags 0x804196..0x8041A5 on return to Default"),
    0x00032ED0: ("UDS_ecureset_postresp_cb", "VECTOR_UDS_DCM_DEM_NVM", "UDS_SVC11", "post-response callback (slot 0xDA030) -> reset via 0xAAE0C(7)"),
    0x0002B2B8: ("DEM_clear_helper_a", "VECTOR_UDS_DCM_DEM_NVM", "DEM", "called by 0x14 ClearDiagnosticInformation"),
    0x0002FB30: ("DEM_clear_helper_b", "VECTOR_UDS_DCM_DEM_NVM", "DEM", "DEM clear (0x14) with (5,1)"),
    0x000123E0: ("DEM_clear_helper_c", "VECTOR_UDS_DCM_DEM_NVM", "DEM", "called by 0x14 ClearDiagnosticInformation"),
    0x00037F28: ("UDS_RequestSeed", "VECTOR_UDS_DCM_DEM_NVM", "UDS_SECACC", "RequestSeed: 3-byte seed; sets 0x808EA8=1, calls 0x32F2C"),
    0x00037ED4: ("UDS_SendKey", "VECTOR_UDS_DCM_DEM_NVM", "UDS_SECACC", "SendKey: verifies 0x808EA8 & level [0x808EAC], validates via 0x32FE0"),
    0x00032F2C: ("UDS_seed_gen", "VECTOR_UDS_DCM_DEM_NVM", "UDS_SECACC", "seed generator called by RequestSeed"),
    0x00032FE0: ("UDS_key_validate", "VECTOR_UDS_DCM_DEM_NVM", "UDS_SECACC", "key validation; NRC 0x35 on invalid key"),
    0x00038674: ("UDS_ControlDTCSetting_core", "VECTOR_UDS_DCM_DEM_NVM", "UDS_SVC85", "0x85 core: 0x32EB0->0x38674(1) ON, 0x32EC0->0x38674(0) OFF"),
    # ---- UDS service handlers (dispatch table 0xD9FA8/0xDA038)
    0x00037658: ("UDS_0x10_Session_01", "VECTOR_UDS_DCM_DEM_NVM", "UDS_SVC10", "DiagnosticSessionControl subfunc 01 (Default)"),
    0x00037664: ("UDS_0x10_Session_02", "VECTOR_UDS_DCM_DEM_NVM", "UDS_SVC10", "DiagnosticSessionControl subfunc 02 (Programming)"),
    0x00037670: ("UDS_0x10_Session_03", "VECTOR_UDS_DCM_DEM_NVM", "UDS_SVC10", "DiagnosticSessionControl subfunc 03 (Extended)"),
    0x00031EF0: ("UDS_0x11_ECUReset_01", "VECTOR_UDS_DCM_DEM_NVM", "UDS_SVC11", "ECUReset hardReset; pos-resp 0x51 01; cb 0x32ED0"),
    0x00031EFC: ("UDS_0x14_ClearDTC", "VECTOR_UDS_DCM_DEM_NVM", "UDS_SVC14", "ClearDiagnosticInformation FFFFFFFF; calls 0x2B2B8+0x2FB30+0x123E0"),
    0x00031F5C: ("UDS_0x19_RDT_01", "VECTOR_UDS_DCM_DEM_NVM", "UDS_SVC19", "ReadDTCInformation sub 01 reportNumberOfDTCByStatusMask"),
    0x00032018: ("UDS_0x19_RDT_02", "VECTOR_UDS_DCM_DEM_NVM", "UDS_SVC19", "ReadDTCInformation sub 02 reportDTCByStatusMask (avail 0xCA @0x38C70)"),
    0x00032228: ("UDS_0x19_RDT_06", "VECTOR_UDS_DCM_DEM_NVM", "UDS_SVC19", "ReadDTCInformation sub 06 reportDTCExtDataRecordByDTCNumber"),
    0x000376AC: ("UDS_0x3E_TesterPresent_00", "VECTOR_UDS_DCM_DEM_NVM", "UDS_SVC3E", "TesterPresent subfunc 00"),
    0x0003767C: ("UDS_0x27_SecAcc_01", "VECTOR_UDS_DCM_DEM_NVM", "UDS_SVC27", "SecurityAccess L1 RequestSeed (sub 01)"),
    0x00037688: ("UDS_0x27_SecAcc_02", "VECTOR_UDS_DCM_DEM_NVM", "UDS_SVC27", "SecurityAccess L1 SendKey (sub 02)"),
    0x00037694: ("UDS_0x27_SecAcc_03", "VECTOR_UDS_DCM_DEM_NVM", "UDS_SVC27", "SecurityAccess L3 RequestSeed (sub 03)"),
    0x0003767A0: ("UDS_0x27_SecAcc_04", "VECTOR_UDS_DCM_DEM_NVM", "UDS_SVC27", "SecurityAccess L3 SendKey (sub 04)"),
    0x00032E30: ("UDS_0x34_RequestDownload", "VECTOR_UDS_DCM_DEM_NVM", "UDS_SVC34", "RequestDownload; stock APP returns NRC 0x7F (real in SBL)"),
    0x00032EB0: ("UDS_0x85_DTCSetting_01", "VECTOR_UDS_DCM_DEM_NVM", "UDS_SVC85", "ControlDTCSetting 01 ON -> 0x38674(1)"),
    0x00032EC0: ("UDS_0x85_DTCSetting_02", "VECTOR_UDS_DCM_DEM_NVM", "UDS_SVC85", "ControlDTCSetting 02 OFF -> 0x38674(0)"),
    0x000324B8: ("UDS_0x2E_WDID_D700", "VECTOR_UDS_DCM_DEM_NVM", "UDS_SVC2E", "WriteDataByIdentifier D700 (Feature Config A)"),
    0x00032590: ("UDS_0x2E_WDID_D701", "VECTOR_UDS_DCM_DEM_NVM", "UDS_SVC2E", "WriteDataByIdentifier D701 (Feature Config B)"),
    0x00032668: ("UDS_0x2E_WDID_DE00", "VECTOR_UDS_DCM_DEM_NVM", "UDS_SVC2E", "WriteDataByIdentifier DE00 (As-Built A)"),
    0x00032700: ("UDS_0x2E_WDID_DE01", "VECTOR_UDS_DCM_DEM_NVM", "UDS_SVC2E", "WriteDataByIdentifier DE01 (As-Built B)"),
    0x00032798: ("UDS_0x2E_WDID_DE02", "VECTOR_UDS_DCM_DEM_NVM", "UDS_SVC2E", "WriteDataByIdentifier DE02 (As-Built C; DE02[13] selects AHB Rec)"),
    0x00032830: ("UDS_0x2E_WDID_DE03", "VECTOR_UDS_DCM_DEM_NVM", "UDS_SVC2E", "WriteDataByIdentifier DE03 (As-Built D)"),
    0x000328C8: ("UDS_0x2E_WDID_FD05", "VECTOR_UDS_DCM_DEM_NVM", "UDS_SVC2E", "WriteDataByIdentifier FD05"),
    0x00032B08: ("UDS_0x2E_WDID_FD06", "VECTOR_UDS_DCM_DEM_NVM", "UDS_SVC2E", "WriteDataByIdentifier FD06"),
    0x00032C68: ("UDS_0x2E_WDID_FD07", "VECTOR_UDS_DCM_DEM_NVM", "UDS_SVC2E", "WriteDataByIdentifier FD07"),
    0x00032DC8: ("UDS_0x2E_WDID_FD08", "VECTOR_UDS_DCM_DEM_NVM", "UDS_SVC2E", "WriteDataByIdentifier FD08 (write-only DID)"),
    # ---- DID read handlers (read table 0xDA238, 58 entries)
    0x00033038: ("UDS_DID_read_0202", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DID", "DID 0202 On-Demand Self-Test Status"),
    0x00033058: ("UDS_DID_read_41B5", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DID", "DID 41B5 Camera/Lane/Alignment Telemetry (10B)"),
    0x00033100: ("UDS_DID_read_41BA", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DID", "DID 41BA Camera Alignment Results (NVM Blk 79)"),
    0x0003319C: ("UDS_DID_read_41BB", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DID", "DID 41BB Camera Alignment Status & Progress"),
    0x00037768: ("UDS_DID_read_D100", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DID", "DID D100 Active Diagnostic Session"),
    0x00033260: ("UDS_DID_read_D700", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DID", "DID D700 Feature/Function Config A (NVM Blk 282)"),
    0x000332C0: ("UDS_DID_read_D701", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DID", "DID D701 Feature/Function Config B"),
    0x00033320: ("UDS_DID_read_DE00", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DID", "DID DE00 As-Built A (NVM Blk 279/286)"),
    0x00033378: ("UDS_DID_read_DE01", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DID", "DID DE01 As-Built B (NVM Blk 280)"),
    0x000333D0: ("UDS_DID_read_DE02", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DID", "DID DE02 As-Built C (NVM Blk 281)"),
    0x00033428: ("UDS_DID_read_DE03", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DID", "DID DE03 As-Built D (NVM Blk 276)"),
    0x00033480: ("UDS_DID_read_F109", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DID", "DID F109 Bootloader SW Version"),
    0x00033508: ("UDS_DID_read_F110", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DID", "DID F110 Online Diagnostic DB ref (ROM 0xD9F65)"),
    0x0003355C: ("UDS_DID_read_F111", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DID", "DID F111 ECU Core Assembly Number (NVM Blk 204)"),
    0x000335F0: ("UDS_DID_read_F113", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DID", "DID F113 ECU Delivery Assembly Number"),
    0x00033738: ("UDS_DID_read_F120", "VECTOR_UDS_DCM_DEM_NVM", "UDS_SVC_DID", "DID F120 ECU Software Assembly Number (NVM Blk 278)"),
    0x000337CC: ("UDS_DID_read_F124", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DID", "DID F124 ECU Calibration Data #1 (flash cal 0x902000)"),
    0x0003778C: ("UDS_DID_read_F15F", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DID", "DID F15F NOS/Diagnostic Specification"),
    0x000377B4: ("UDS_DID_read_F162", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DID", "DID F162 Software Download Specification"),
    0x000377CC: ("UDS_DID_read_F163", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DID", "DID F163 Diagnostic Specification Version"),
    0x000377E4: ("UDS_DID_read_F166", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DID", "DID F166 NOS/Generation Version"),
    0x0003393C: ("UDS_DID_read_F180", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DID", "DID F180 Boot Software Identification"),
    0x00033A7C: ("UDS_DID_read_F188", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DID", "DID F188 Vehicle Manufacturer ECU SW Number"),
    0x00033BB0: ("UDS_DID_read_F18C", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DID", "DID F18C ECU Serial Number"),
    0x00033C1C: ("UDS_DID_read_FD00", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DID", "DID FD00 Error/Event Internal Trace (50B)"),
    0x00033C9C: ("UDS_DID_read_FD01", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DID", "DID FD01 Internal Sensor/Supply Report"),
    0x00033D0C: ("UDS_DID_read_FD02", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DID", "DID FD02 AHB/LDW Operational Counters"),
    0x00033DDC: ("UDS_DID_read_FD03", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DID", "DID FD03 TSR/SR Operational Counters"),
    0x00033E94: ("UDS_DID_read_FD04", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DID", "DID FD04 VDY/System Operational Counters"),
    0x00033F4C: ("UDS_DID_read_FD05", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DID", "DID FD05 (writable, Ext+L3)"),
    0x00034110: ("UDS_DID_read_FD06", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DID", "DID FD06 (writable, Ext+L3)"),
    0x000341BC: ("UDS_DID_read_FD07", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DID", "DID FD07 (writable, Ext+L3)"),
    0x00034268: ("UDS_DID_read_FD09", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DID", "DID FD09 Reserved/Constant Zero"),
    0x00034280: ("UDS_DID_read_FD0A", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DID", "DID FD0A Reserved/Zeroed Buffer"),
    0x000342A4: ("UDS_DID_read_FD0B", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DID", "DID FD0B VDY/Vehicle Dynamics Live"),
    0x00034400: ("UDS_DID_read_FD0C", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DID", "DID FD0C Programming Session Marker"),
    0x00034418: ("UDS_DID_read_FD0D", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DID", "DID FD0D Camera Feature/Variant Flag A"),
    0x00034458: ("UDS_DID_read_FD0E", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DID", "DID FD0E Camera Feature/Variant Flag B"),
    0x00034488: ("UDS_DID_read_FD0F", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DID", "DID FD0F Camera Alignment Validity"),
    0x00034518: ("UDS_DID_read_FD11", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DID", "DID FD11 ECU Flash/Boot Status"),
    0x00034594: ("UDS_DID_read_FD13", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DID", "DID FD13 Host Software Integrity"),
    0x000345EC: ("UDS_DID_read_FD14", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DID", "DID FD14 DSP/Delivery Software Integrity"),
    0x0003467C: ("UDS_DID_read_FD15", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DID", "DID FD15 Vehicle Speed/Yaw/Wheel live"),
    0x000347F0: ("UDS_DID_read_FD16", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DID", "DID FD16 Extended Online Alignment"),
    0x000348E8: ("UDS_DID_read_FD17", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DID", "DID FD17 Lane Detection Live Output A"),
    0x000349AC: ("UDS_DID_read_FD18", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DID", "DID FD18 Lane Detection Live Output B"),
    0x00034A70: ("UDS_DID_read_FD19", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DID", "DID FD19 Lane Detection Live Output C"),
    0x00034B18: ("UDS_DID_read_FD1A", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DID", "DID FD1A AHB/Headlight Live Output"),
    0x00034BDC: ("UDS_DID_read_FD1B", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DID", "DID FD1B Lane Assist Controller Output"),
    0x00034C68: ("UDS_DID_read_FD1C", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DID", "DID FD1C Navigation/TSR Input State"),
    0x00034D00: ("UDS_DID_read_FD1D", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DID", "DID FD1D AHB/System Status Word"),
    0x00034D5C: ("UDS_DID_read_FD1E", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DID", "DID FD1E CAN RX Timeout Flag Bank"),
    0x00034D84: ("UDS_DID_read_FD1F", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DID", "DID FD1F CAN RX Status/Flag Bank"),
    0x00034DAC: ("UDS_DID_read_FD20", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DID", "DID FD20 CAN RX Flag Bank 2"),
    0x00034DD4: ("UDS_DID_read_FD21", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DID", "DID FD21 Optical Intrusion"),
    0x00034F2C: ("UDS_DID_read_FD22", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DID", "DID FD22 Firmware CRC (AG Host BootNfo + Cal 0x2000 + DSP BE CRC)"),
    0x00037808: ("UDS_DID_read_FD23", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DID", "DID FD23 System Runtime/Diagnostic Status"),
    0x00035010: ("UDS_DID_read_FD24", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DID", "DID FD24 Active DEM snapshot (40B)"),
    # ---- RoutineControl handlers (RIDs via 0xDA800, 19 RIDs / 23 sub-ops)
    0x00035174: ("UDS_RID_0202_sub1", "VECTOR_UDS_DCM_DEM_NVM", "UDS_RID", "Routine 0202 sub1 (On-Demand Self-Test start)"),
    0x00035210: ("UDS_RID_0202_sub2", "VECTOR_UDS_DCM_DEM_NVM", "UDS_RID", "Routine 0202 sub2"),
    0x00035264: ("UDS_RID_0202_sub3", "VECTOR_UDS_DCM_DEM_NVM", "UDS_RID", "Routine 0202 sub3 (results -> DID 0202)"),
    0x00035424: ("UDS_RID_0301", "VECTOR_UDS_DCM_DEM_NVM", "UDS_RID", "Routine 0301 SBL Flash Download Prep"),
    0x0003546C: ("UDS_RID_0304", "VECTOR_UDS_DCM_DEM_NVM", "UDS_RID", "Routine 0304 SBL Flash Download"),
    0x000354B4: ("UDS_RID_201B", "VECTOR_UDS_DCM_DEM_NVM", "UDS_RID", "Routine 201B Diagnostic Active State"),
    0x00035514: ("UDS_RID_204E", "VECTOR_UDS_DCM_DEM_NVM", "UDS_RID", "Routine 204E start"),
    0x000356E4: ("UDS_RID_204E_results", "VECTOR_UDS_DCM_DEM_NVM", "UDS_RID", "Routine 204E results (exact=3)"),
    0x0003596C: ("UDS_RID_204F", "VECTOR_UDS_DCM_DEM_NVM", "UDS_RID", "Routine 204F Reset Camera Alignment"),
    0x00035CA8: ("UDS_RID_2050", "VECTOR_UDS_DCM_DEM_NVM", "UDS_RID", "Routine 2050 Commit/Save Camera Calibration"),
    0x00035D88: ("UDS_RID_DC00", "VECTOR_UDS_DCM_DEM_NVM", "UDS_RID", "Routine DC00 Camera/Alignment Mode"),
    0x00035DE0: ("UDS_RID_DC01", "VECTOR_UDS_DCM_DEM_NVM", "UDS_RID", "Routine DC01 Hardware Subsystem Self-Test"),
    0x00035ED4: ("UDS_RID_F002", "VECTOR_UDS_DCM_DEM_NVM", "UDS_RID", "Routine F002 Reset Internal Trace/Error Log (calls 0x86A44+0x86A74)"),
    0x00035F20: ("UDS_RID_F003", "VECTOR_UDS_DCM_DEM_NVM", "UDS_RID", "Routine F003 Reset Camera/Alignment Runtime State (calls 0x12FA4)"),
    0x00035F5C: ("UDS_RID_F004", "VECTOR_UDS_DCM_DEM_NVM", "UDS_RID", "Routine F004 Reset FD02 Counters (calls 0x1539C)"),
    0x00035FFC: ("UDS_RID_F005", "VECTOR_UDS_DCM_DEM_NVM", "UDS_RID", "Routine F005 Reset FD03 Counters"),
    0x00036084: ("UDS_RID_F006", "VECTOR_UDS_DCM_DEM_NVM", "UDS_RID", "Routine F006 Reset FD04 Counters"),
    0x0003610C: ("UDS_RID_F007", "VECTOR_UDS_DCM_DEM_NVM", "UDS_RID", "Routine F007 Diagnostic No-Op Stub"),
    0x0003613C: ("UDS_RID_F008_start", "VECTOR_UDS_DCM_DEM_NVM", "UDS_RID", "Routine F008 EOL Static Target Cal Start (calls 0xACF14/0xACE20/0xACFE4/0x38644(2))"),
    0x00036370: ("UDS_RID_F008_results", "VECTOR_UDS_DCM_DEM_NVM", "UDS_RID", "Routine F008 EOL Cal Results (exact=3) via 0xAD018"),
    0x000359C0: ("UDS_RID_F009", "VECTOR_UDS_DCM_DEM_NVM", "UDS_RID", "Routine F009 EOL Calibration Commit & NVM Write (0xACE94 + 0x8A1DC Blks 284/285)"),
    0x00036574: ("UDS_RID_FF00", "VECTOR_UDS_DCM_DEM_NVM", "UDS_RID", "Routine FF00 Erase Memory (SBL stub; real in SBL)"),
    0x000365D4: ("UDS_RID_FF01", "VECTOR_UDS_DCM_DEM_NVM", "UDS_RID", "Routine FF01 Check Programming Dependencies (SBL stub)"),
    # ---- DEM / DTC event manager
    0x0002CD04: ("Dem_SetEventStatus", "VECTOR_UDS_DCM_DEM_NVM", "DEM", "event setter (r4=event_id, r5=status); 263 call sites; groups 0xD6574, DTC 0xD97A4, props 0xD98AC"),
    0x0002C664: ("Dem_event_lookup", "VECTOR_UDS_DCM_DEM_NVM", "DEM", "DEM lookup helper in 0x2C548..0x2D0B0"),
    0x00038B34: ("DEM_0x19_formatter", "VECTOR_UDS_DCM_DEM_NVM", "DEM", "0x19 DTC formatter block 0x38B34..0x38D50"),
    # ---- NVM / EEPROM manager (block table 0xE2448, 287 blocks)
    0x0008904C: ("NVM_Read", "VECTOR_UDS_DCM_DEM_NVM", "NVM", "NVM Read entry"),
    0x000896A4: ("NVM_Read_worker", "VECTOR_UDS_DCM_DEM_NVM", "NVM", "Read worker; bounds cmpui r12,#287"),
    0x00089124: ("NVM_ReadEx_flash_cal", "VECTOR_UDS_DCM_DEM_NVM", "NVM", "ReadEx incl. special flash cal block 0x2000 @0x902000"),
    0x0008A1DC: ("NVM_Write", "VECTOR_UDS_DCM_DEM_NVM", "NVM", "NVM Write entry"),
    0x0008904C + 0x54: ("NVM_defaults_copy", "VECTOR_UDS_DCM_DEM_NVM", "NVM", "ROM-default copy on uninit/corrupt EEPROM (0x890A0..0x890B4)"),
    0x00089300: ("NVM_crc16_append", "VECTOR_UDS_DCM_DEM_NVM", "NVM", "16-bit CRC append (attr bit 0x0200)"),
    0x00089324: ("NVM_checksum8_append", "VECTOR_UDS_DCM_DEM_NVM", "NVM", "8-bit checksum append (attr bit 0x0020)"),
    # ---- HS-CAN CanIf/PduR/COM RX (m32r_uds_did_dtc_can.md §6)
    0x0002A888: ("PduR_CanIfRxIndication", "VECTOR_CAN_COM", "PduR_RX", "PduR RX indication; CanIf RX tables 0xD4C66/0xD4CC6"),
    0x00029DCC: ("Com_ReceiveSignal", "VECTOR_CAN_COM", "CAN_RX", "COM RX signal unpack"),
    0x00025AF4: ("COM_cyclic_rx", "VECTOR_CAN_COM", "CAN_RX", "COM cyclic RX main function"),
    # ---- XCP-on-CAN + MEAS (m32r_xcp_meas_debug.md)
    0x000CF460: ("XCP_active_at_boot", "APP_XCP_MEAS", "XCP", "XCP Basic on HS-CAN RX 0x63F/TX 0x63E; active at boot"),
    0x000CFA58: ("CanXcp_RxMainFunction", "APP_XCP_MEAS", "XCP", "CanXcp RX main; loops XcpCommand 0xD07A4; OSEK locks 0x8BED4/0x8BF44"),
    0x000CFAF8: ("CanXcp_TxMainFunction", "APP_XCP_MEAS", "XCP", "CanXcp TX main; invokes XcpSendCallBack 0xD1224 when txPending"),
    0x000CFB18: ("CanXcp_TxConfirmation", "APP_XCP_MEAS", "XCP", "CanXcp TX confirmation (CanIf TX conf table 0xD4A70=0x25650)"),
    0x000D07A4: ("XcpCommand", "APP_XCP_MEAS", "XCP", "XCP command processor XcpCommand(&buf[readIdx])"),
    0x000D1224: ("XcpSendCallBack", "APP_XCP_MEAS", "XCP", "XcpSendCallBack (drives TX)"),
    0x000D06E0: ("XcpBackground", "APP_XCP_MEAS", "XCP", "XcpBackground; incremental CRC-16 CCITT for BUILD_CHECKSUM (task 13)"),
    0x000D11D4: ("XCP_USER_CMD", "APP_XCP_MEAS", "XCP", "USER_CMD 0xF1 -> ApplXcpUserService 0xCF904"),
    0x000CF904: ("ApplXcpUserService", "APP_XCP_MEAS", "XCP", "ApplXcpUserService; asserts b0==0xF1; sub-cmd 0 at 0xCFB94"),
    0x000CFB94: ("XCP_user_subcmd0", "APP_XCP_MEAS", "XCP", "XCP USER_CMD sub-cmd 0"),
    0x00025650: ("CanXcp_TxConfirm_dispatch", "APP_XCP_MEAS", "XCP", "CanIf TX confirmation table entry -> CanXcp_TxConfirmation(0)"),
    0x0002565C: ("CanIf_RX_indication_XCP", "APP_XCP_MEAS", "XCP", "CanIf RX indication table entry 0xD4A94=0x2565C (XCP RX 0x63F)"),
    0x0008301C: ("MEAS_vaddr_check", "APP_XCP_MEAS", "MEAS", "MEAS VA filter check (28-entry table 0xE2158 vs RAM bitmask 0x805124)"),
    0x00083088: ("MEASFreezeData", "APP_XCP_MEAS", "MEAS", "MEASFreezeData; 169 bl sites; SIO1 4 Mbps"),
    0x00082BD8: ("MEASFreezePriority", "APP_XCP_MEAS", "MEAS", "MEASFreezePriority"),
    0x00082DA8: ("MEAS_CycleStart", "APP_XCP_MEAS", "MEAS", "MEAS_CycleStart at frame sync 0x136F8/0x7D368; transitions 0x805230, signals task 3"),
    0x00082BA4: ("MEAS_stats_clear", "APP_XCP_MEAS", "MEAS", "clears MEAS_Stats_t counters (0x82162C+idx*4)"),
    0x0008287C: ("MEASFreezeDataById", "APP_XCP_MEAS", "MEAS", "17-entry table 0xE20D0; canonical VDY VA map"),
    0x000A9560: ("MEAS_dynamic_lookup_search", "APP_XCP_MEAS", "MEAS", "searches 5-entry dynamic lookup 0x805C4C (ROM .data 0x11EC0)"),
    0x00008BED4: ("OSEK_lock_xcp", "APP_XCP_MEAS", "XCP", "OSEK lock used by CanXcp RX (0x82635A)"),
    0x000136F8: ("FrameSync", "APP_HPI_DSP_BOOT", "HPI", "camera frame sync IRQ; calls MEAS_CycleStart 0x82DA8"),
    0x0007D368: ("FrameSync_b", "APP_HPI_DSP_BOOT", "HPI", "frame sync second site"),
    # ---- VDY vehicle dynamics (m32r_lka_lca_ldw_vdy.md §5.2, stack 0xB5F08..0xCF200)
    0x000CED48: ("VDY_input_acquire", "APP_VDY", "VDY_IO", "gathers raw CAN signals from 0x82C6C8 (yaw/steer/latacc/wheels)"),
    0x000CE984: ("VDY_geometry_load", "APP_VDY", "VDY_IO", "loads vehicle geometry from DID/NVM 0xB408C..0xB4330"),
    0x000CE8B0: ("VDY_nvm_restore", "APP_VDY", "VDY_NVM", "restores learned NVM states via 0x8904C"),
    0x000CE398: ("VDY_nvm_persist", "APP_VDY", "VDY_NVM", "writes updated NVM states via 0x8A1DC"),
    0x000C48E8: ("vdy_ve", "APP_VDY", "VDY_SENSOR", "velocity & longitudinal accel conditioning"),
    0x000CD170: ("vdy_whs", "APP_VDY", "VDY_SENSOR", "wheel speed & pulse-counter conditioning"),
    0x000B5F08: ("vdy_aye_sensor", "APP_VDY", "VDY_SENSOR", "lateral acceleration sensor conditioning"),
    0x000B9784: ("vdy_gye_sensor", "APP_VDY", "VDY_SENSOR", "yaw-rate gyro sensor conditioning"),
    0x000C3BD0: ("vdy_sye_sensor", "APP_VDY", "VDY_SENSOR", "steering-wheel angle sensor conditioning"),
    0x000BAD88: ("VDY_input_validate", "APP_VDY", "VDY_SENSOR", "input validation"),
    0x000BAE20: ("VDY_cov_init", "APP_VDY", "VDY_SENSOR", "covariance initialization"),
    0x000BA39C: ("VDY_sensor_preproc", "APP_VDY", "VDY_SENSOR", "sensor pre-processing block 0xBA39C..0xBA3DC"),
    0x000C6F44: ("VDY_est_vel", "APP_VDY", "VDY_EST", "estimator 1: longitudinal velocity/accel Kalman (vdy_vel) 0x82E088/0x82E0C8"),
    0x000C3108: ("VDY_est_velcor", "APP_VDY", "VDY_EST", "estimator 2: wheel-velocity correlation & circumference ratio (vdy_velcor)"),
    0x000CAD90: ("VDY_est_mot_st", "APP_VDY", "VDY_EST", "estimator 3: motion state & standstill detector (vdy_mot_st)"),
    0x000B96D4: ("VDY_est_gye_offset", "APP_VDY", "VDY_EST", "estimator 4: gyro yaw-rate standstill offset compensator (vdy_gye)"),
    0x000B7E0C: ("VDY_est_aye_offset", "APP_VDY", "VDY_EST", "estimator 5: lateral accel offset compensator (vdy_aye)"),
    0x000C1F8C: ("VDY_est_sye", "APP_VDY", "VDY_EST", "estimator 6: steering-angle yaw-rate & offset (vdy_sye)"),
    0x000CCE8C: ("VDY_est_wye", "APP_VDY", "VDY_EST", "estimator 7: wheel-speed-diff yaw-rate (vdy_wye)"),
    0x000BE91C: ("VDY_est_ye_fusion", "APP_VDY", "VDY_EST", "estimator 8: master yaw-rate & curvature fusion Kalman (vdy_ye) -> 0x82DE74"),
    0x000BAE38: ("VDY_pack_output", "APP_VDY", "VDY_IO", "packs final VDY_VehDyn_t struct (r9)"),
    0x000CE284: ("VDY_output_publish", "APP_VDY", "VDY_IO", "output publication 0xCE284..0xCE394 -> 0x82C6C8"),
    0x000CE18C: ("VDY_cycle_entry", "APP_VDY", "VDY", "VDY architecture entry 0xCE18C -> 0xBA370"),
    0x000BA370: ("VDY_arch", "APP_VDY", "VDY", "VDY stack arch node"),
    0x000CDC9C: ("VDY_estimator_cycle", "APP_VDY", "VDY", "VDY 20 ms cycle entry (MEAS idx1)"),
    0x000CE6BC: ("VDY_estimator_b", "APP_VDY", "VDY", "VDY estimator helper b"),
    0x000AE9E8: ("VDY_set_telemetry", "APP_VDY", "VDY_OUT", "VDY composite motion/velocity telemetry setter -> 0x82C6C8+0xE8"),
    0x000AE594: ("VDY_set_velocity", "APP_VDY", "VDY_OUT", "VDY Velocity (m/s) setter -> 0x82C73C"),
    0x000AE5C8: ("VDY_get_velocity", "APP_VDY", "VDY_IN", "VDY Velocity getter (consumed by DAS/LKA/AHB/TSR/HPI)"),
    0x000AEAC4: ("VDY_set_yawrate", "APP_VDY", "VDY_OUT", "VDY compensated yaw rate + variance setter -> 0x82C6C8+0xFC"),
    0x000AEB08: ("VDY_get_yawrate", "APP_VDY", "VDY_IN", "VDY yaw rate getter"),
    0x000AE5F8: ("VDY_set_longaccel", "APP_VDY", "VDY_OUT", "VDY longitudinal accel setter -> 0x82C740"),
    0x000AE62C: ("VDY_get_longaccel", "APP_VDY", "VDY_IN", "VDY long accel getter"),
    0x000AE48C: ("VDY_set_curvature", "APP_VDY", "VDY_OUT", "VDY path curvature setter -> 0x82C730"),
    0x000AE4C0: ("VDY_get_curvature", "APP_VDY", "VDY_IN", "VDY path curvature getter"),
    0x000AEB4C: ("VDY_set_lateral", "APP_VDY", "VDY_OUT", "VDY lateral dynamics/slip/curvature variance setter -> 0x82C7D0"),
    0x000AEB84: ("VDY_get_lateral", "APP_VDY", "VDY_IN", "VDY lateral getter"),
    0x000AF13C: ("VDY_set_motionstate", "APP_VDY", "VDY_OUT", "VDY motion state + quality setter"),
    0x000AF180: ("VDY_get_motionstate", "APP_VDY", "VDY_IN", "VDY motion state getter (units km/h-vs-mph consumer in LKA)"),
    0x000B0CE8: ("HPI_0x2008_map", "APP_VDY", "VDY_HPI", "HPI 0x2008 host->DSP frame map 0xB0CE8..0xB0E70 (0x2DC payload/0x300 frame)"),
    0x000B0D9C: ("HPI_0x2008_set_velocity", "APP_VDY", "VDY_HPI", "HPI 0x2008 +0x68 velocity"),
    0x000B0DAC: ("HPI_0x2008_set_yawrate", "APP_VDY", "VDY_HPI", "HPI 0x2008 +0x70..+0x78 yaw rate"),
    0x000B0DC4: ("HPI_0x2008_set_longaccel", "APP_VDY", "VDY_HPI", "HPI 0x2008 +0x60 long accel"),
    0x000B0DB8: ("HPI_0x2008_set_curvature", "APP_VDY", "VDY_HPI", "HPI 0x2008 +0x7C path curvature"),
    0x000B0E08: ("HPI_0x2008_set_motionstate", "APP_VDY", "VDY_HPI", "HPI 0x2008 +0x29C..+0x2A4 motion state"),
    0x000148A8: ("HPI_0x2008_frame_host", "APP_VDY", "VDY_HPI", "frames host side to 0x2008 (0x300 B, msg ID 0x2008)"),
    0x00014F3C: ("HPI_0x2008_frame_host_b", "APP_VDY", "VDY_HPI", "frame builder b; unpacked on DSP by 0x811F5600"),
    # ---- LKA / LCA / LDW control stack (m32r_lka_lca_ldw_vdy.md §3, 0x42544..0x4B4BC)
    0x00045A80: ("LKA_master_scheduler", "APP_LKA_LCA_LDW", "LKA_LCA_LDW", "12-stage master pipeline scheduler (normal mode *(u8*)0x8046EC==0)"),
    0x00044388: ("LKA_input_adapter", "APP_LKA_LCA_LDW", "LKA_LCA_LDW", "input adapter -> 0x80997C (DSP lane 0xB195C, PSCM 0x140, VDY, torque)"),
    0x00045238: ("LKA_pipeline_entry", "APP_LKA_LCA_LDW", "LKA_LCA_LDW", "pipeline entry -> 0x4ACB4(mode, state, in, mid, out)"),
    0x0004ACB4: ("LKA_stage_dispatch", "APP_LKA_LCA_LDW", "LKA_LCA_LDW", "stage dispatcher (mode, 0x809B20, 0x80997C, 0x8099D4, 0x809AC8)"),
    0x0004A370: ("LKA_stage1_feature_enable", "APP_LKA_LCA_LDW", "LKA_LCA_LDW", "stage 1 feature enable; 0x49B2C reads NVM & DID 0xB4F80"),
    0x00049B2C: ("LKA_nvm_did_read", "APP_LKA_LCA_LDW", "LKA_CAL", "reads NVM & DID 0xB4F80 for feature enable"),
    0x0004A1A8: ("LKA_override_precheck", "APP_LKA_LCA_LDW", "LKA_LCA_LDW", "steering/yaw override pre-checks"),
    0x00049A54: ("LKA_stage2_wheel_dist", "APP_LKA_LCA_LDW", "LKA_LCA_LDW", "stage 2: left/right wheel-to-line distances"),
    0x00047740: ("LKA_stage3_filter", "APP_LKA_LCA_LDW", "LKA_LCA_LDW", "stage 3: vehicle half-width + curvature/heading/lateral-velocity filter"),
    0x00047F68: ("LKA_halfwidth", "APP_LKA_LCA_LDW", "LKA_LCA_LDW", "vehicle half-width 0x80476E"),
    0x0004738C: ("LKA_curv_head_filter", "APP_LKA_LCA_LDW", "LKA_LCA_LDW", "curvature/heading/lateral-velocity filter"),
    0x00047638: ("LKA_stage3b", "APP_LKA_LCA_LDW", "LKA_LCA_LDW", "stage 3 helper"),
    0x00047780: ("LKA_stage4_ldw_boundary", "APP_LKA_LCA_LDW", "LDW", "stage 4: LDW departure boundary/DLC/TLC calculator"),
    0x000479BC: ("LKA_ldw_boundary_kernel", "APP_LKA_LCA_LDW", "LDW", "LDW boundary kernel (reused by stage 7)"),
    0x00045D94: ("LKA_stage5_arm_gates", "APP_LKA_LCA_LDW", "LKA_LCA_LDW", "stage 5: arm/suppression gate engines"),
    0x00045DD4: ("LKA_hysteresis_a", "APP_LKA_LCA_LDW", "LKA_GATE", "shared hysteresis primitive a"),
    0x00045E08: ("LKA_hysteresis_b", "APP_LKA_LCA_LDW", "LKA_GATE", "shared hysteresis primitive b"),
    0x00045E38: ("LKA_hysteresis_c", "APP_LKA_LCA_LDW", "LKA_GATE", "shared hysteresis primitive c"),
    0x00045E68: ("LKA_debounce5", "APP_LKA_LCA_LDW", "LKA_GATE", "5-tick debounce"),
    0x00046CE8: ("LDW_gates", "APP_LKA_LCA_LDW", "LDW", "5a LDW gates (SB2: speed/width/conf/curvature/turn/blockage)"),
    0x00046538: ("LKA_gates", "APP_LKA_LCA_LDW", "LKA_LCA_LDW", "5b LKA gates (SB3)"),
    0x00045F34: ("LCA_gates", "APP_LKA_LCA_LDW", "LKA_LCA_LDW", "5c LCA gates (SB4: 80..180 km/h)"),
    0x0004A94C: ("LDW_haptic_FSM", "APP_LKA_LCA_LDW", "LDW", "stage 6: LDW haptic warning state machine"),
    0x0004A85C: ("LDW_zone_eval", "APP_LKA_LCA_LDW", "LDW", "evaluates departure zone r5+0x70 (0..4)"),
    0x0004A6C8: ("LDW_state_update", "APP_LKA_LCA_LDW", "LDW", "updates LDW warning state 0x809ACD"),
    0x0004A7E0: ("LDW_warn_timer", "APP_LKA_LCA_LDW", "LDW", "warning duration + re-arm cooldown timer"),
    0x000478AC: ("LKA_stage7_trigger", "APP_LKA_LCA_LDW", "LKA_LCA_LDW", "stage 7: LKA intervention trigger boundary"),
    0x000484FC: ("LKA_stage8_master_FSM", "APP_LKA_LCA_LDW", "LKA_LCA_LDW", "stage 8: LKA/LCA master intervention FSM & driver supervision"),
    0x00049964: ("LKA_arbitration", "APP_LKA_LCA_LDW", "LKA_LCA_LDW", "arbitration pre-check"),
    0x00049790: ("LKA_hands_on_detect", "APP_LKA_LCA_LDW", "LKA_LCA_LDW", "hands-on/driver override detection (torque 0x8099CE vs cal)"),
    0x000493C8: ("LKA_mode_FSM", "APP_LKA_LCA_LDW", "LKA_LCA_LDW", "LKA/LCA master mode FSM at 0x809B0C (0..4 incl. LCA=4)"),
    0x000495E0: ("LKA_intervention", "APP_LKA_LCA_LDW", "LKA_LCA_LDW", "LKA Left/Right intervention (mode 1/2)"),
    0x0004941C: ("LKA_suppressed", "APP_LKA_LCA_LDW", "LKA_LCA_LDW", "suppressed/override/cooldown (mode 3)"),
    0x0004969C: ("LCA_intervention", "APP_LKA_LCA_LDW", "LKA_LCA_LDW", "LCA continuous lane centering (mode 4)"),
    0x000493DC: ("LKA_hold_timer", "APP_LKA_LCA_LDW", "LKA_LCA_LDW", "intervention hold timer (rec+0x4AC=6.0s)"),
    0x0004976C: ("LKA_hold_timer_b", "APP_LKA_LCA_LDW", "LKA_LCA_LDW", "hold timer transition/cooldown"),
    0x00048540: ("LKA_stage9_handsoff", "APP_LKA_LCA_LDW", "LKA_LCA_LDW", "stage 9: LKA hands-off escalation level 0..3 (60s window)"),
    0x00048690: ("LKA_stage10_handsoff", "APP_LKA_LCA_LDW", "LKA_LCA_LDW", "stage 10: LCA hands-off escalation (2/4/6 s)"),
    0x000452AC: ("LKA_handsoff_publish", "APP_LKA_LCA_LDW", "LKA_LCA_LDW", "publishes max(0x809B0D,0x809B0E) hands-off level 0x452AC..0x452F8"),
    0x00048770: ("LKA_stage11_lateral_control", "APP_LKA_LCA_LDW", "LKA_CTRL", "stage 11: exact lateral control law LaRefAng (0x49310->0x48E70)"),
    0x00049310: ("LKA_lateral_law_a", "APP_LKA_LCA_LDW", "LKA_CTRL", "lateral control law part a"),
    0x00048E70: ("LKA_lateral_law_b", "APP_LKA_LCA_LDW", "LKA_CTRL", "lateral control law part b"),
    0x0004AD78: ("LKA_stage12_persist", "APP_LKA_LCA_LDW", "LKA_NVM", "stage 12: persists LDW/LKA/LCA counters to NVM (cap 100000)"),
    0x0004B2CC: ("LKA_persist_a", "APP_LKA_LCA_LDW", "LKA_NVM", "persist helper a"),
    0x0004B0D0: ("LKA_persist_b", "APP_LKA_LCA_LDW", "LKA_NVM", "persist helper b"),
    0x0004AEC4: ("LKA_persist_c", "APP_LKA_LCA_LDW", "LKA_NVM", "persist helper c"),
    0x00045268: ("LKA_output_publish", "APP_LKA_LCA_LDW", "LKA_LCA_LDW", "output publisher; 0x47FA4 IPC/PSCM status encoder; commit via 0xB13D4 -> 0x82CF50"),
    0x00047FA4: ("LKA_ipc_status_encode", "APP_LKA_LCA_LDW", "LKA_OUT", "IPC/PSCM status state encoder with debounce (LdwActvStats/LkaActvStats)"),
    0x000B13D4: ("LKA_output_commit", "APP_LKA_LCA_LDW", "LKA_OUT", "commits 56-byte LKA output -> 0x82CF50"),
    0x000AD31C: ("LKA_cal_split", "APP_LKA_LCA_LDW", "LKA_CAL", "splits Rec5 0x624B into 4 sub-block pointers (0xAD31C..0xAD404)"),
    0x00042544: ("LKA_float_to_fixed", "APP_LKA_LCA_LDW", "LKA_CAL", "converts IEEE-754 floats to scaled fixed-point RAM 0x804708..0x804A32"),
    0x000A5B94: ("TSR_lane_adapter", "APP_TSR", "TSR_IN", "TSR lane-model input adapter -> 0x82A464"),
    # ---- DAS / driver alert (m32r_das_fcw_deep.md code map)
    0x00039CC8: ("DAS_cal_unpacker", "APP_LKA_LCA_LDW", "DAS", "DAS cal unpacker 0x39CC8..0x3A81C; Rec14-16 -> 0x8041B0..0x80467F"),
    0x0003A81C: ("DAS_speed_gate_unpacker", "APP_LKA_LCA_LDW", "DAS", "speed-gate unpacker 0x3A81C..0x3A854"),
    0x0003A854: ("DAS_state_reset", "APP_LKA_LCA_LDW", "DAS", "state/IO reset when enable latch 0"),
    0x0003A948: ("DAS_input_prep", "APP_LKA_LCA_LDW", "DAS", "DAS input preparation (820 B); builds inputs of 0x3C0B0"),
    0x0003AC7C: ("DAS_step_caller", "APP_LKA_LCA_LDW", "DAS", "pushes 16 args, bl 0x3C0B0, [0x8041B4]++"),
    0x0003B184: ("DAS_trip_stats", "APP_LKA_LCA_LDW", "DAS", "trip statistics + NVM block 0xC4 writer/reader"),
    0x0003AD44: ("DAS_output_publisher", "APP_LKA_LCA_LDW", "DAS", "output publisher 0x3ADEC->0xADB20; 0x3AE10->0xADD24 stats"),
    0x0003AE20: ("DAS_latch_dispatch", "APP_LKA_LCA_LDW", "DAS", "enable latch [0x8041B8], dispatch, 9 MEAS capture-block registrations via 0x83088"),
    0x0003B08C: ("DAS_stats_reset", "APP_LKA_LCA_LDW", "DAS", "statistics reset + NVM write block 0xC4 via 0x8A1DC"),
    0x0003B104: ("DAS_readiness_write", "APP_LKA_LCA_LDW", "DAS", "writes readiness flags 0x8098D1/0x8098E5"),
    0x0003B40C: ("DAS_timer_tick", "APP_LKA_LCA_LDW", "DAS", "retriggerable off-delay timer_tick(cond,limit,&flag,&cnt)"),
    0x0003B550: ("DAS_persistence_acc", "APP_LKA_LCA_LDW", "DAS", "speed-weighted persistence accumulator (P5)"),
    0x0003B610: ("DAS_eps_guard", "APP_LKA_LCA_LDW", "DAS", "epsilon-guard (eps=2^-20)"),
    0x0003B3E8: ("DAS_lpf1", "APP_LKA_LCA_LDW", "DAS", "1st-order LPF y=ax+(1-a)y_prev"),
    0x0003BB78: ("DAS_top_FSM", "APP_LKA_LCA_LDW", "DAS_FSM", "top-level DAS FSM"),
    0x0003B78C: ("DAS_classify_FSM", "APP_LKA_LCA_LDW", "DAS_FSM", "nested classification FSM (0x41AB0..0x41D60 warn stages)"),
    0x00041AB0: ("DAS_warn_FSM", "APP_LKA_LCA_LDW", "DAS_FSM", "warning-stage FSM 0x41AB0..0x41D60 (Idle/Amber/Red)"),
    0x00041D2C: ("DAS_writeback", "APP_LKA_LCA_LDW", "DAS", "P17 write-back 0x41D2C..0x41E00"),
    0x00009A280: ("LaneModel_LDW_cycle", "APP_LKA_LCA_LDW", "LDW", "Lane Model / LDW 60 ms cycle (MEAS idx4, incl. 0x82A464)"),
    # ---- AHB vision/tracker/3D (m32r_ahb_tracker_full.md)
    0x0006C5C0: ("AHB_frame_entry", "APP_AHB", "AHB_PIPE", "per-frame AHB entry (30-40 ms tick) -> DRI pipeline"),
    0x0007368C: ("AHB_first_frame_init", "APP_AHB", "AHB_PIPE", "first-frame ROI init (roi_y, roi_x)"),
    0x00072A00: ("AHB_row_limits", "APP_AHB", "AHB_PIPE", "row limits init"),
    0x00072C14: ("DRI_debug_log", "APP_MEAS", "DRI_PIPE", "DRI debug-log flags 0x80CDBC"),
    0x00072394: ("DRI_light_source_a", "APP_MEAS", "DRI_PIPE", "DRI/HLA light-source & bright-spot pipeline (MEAS idx0)"),
    0x00072A48: ("DRI_light_source_b", "APP_MEAS", "DRI_PIPE", "DRI light-source helper b"),
    0x00073D70: ("AHB_blob_cluster", "APP_AHB", "AHB_PIPE", "clustering -> 20-byte spot records [0x80CD58] (0x73D70..0x742D4)"),
    0x00072C68: ("AHB_sensor_LUT_a", "APP_AHB", "AHB_PIPE", "sensor-LUT search in flash 0xE0938 (220x12B)"),
    0x000731C8: ("AHB_sensor_LUT_b", "APP_AHB", "AHB_PIPE", "sensor-LUT search b"),
    0x00072A88: ("AHB_blob_set", "APP_AHB", "AHB_PIPE", "sets blob record base [0x810A9C]=frame_buf+0x1400"),
    0x00072A94: ("AHB_post_DRI", "APP_AHB", "AHB_PIPE", "after DRI: 0x5CD5C classifier pipeline then 0x6C738 state machine"),
    0x0007899C: ("AHB_tracker_init", "APP_AHB", "AHB_TRACK", "tracker pool init (nodes 0x811260, 200x0xA0B)"),
    0x000761AC: ("AHB_association", "APP_AHB", "AHB_TRACK", "spot->node association 0x761AC..0x764D8 (entry 0x7638C)"),
    0x00076A50: ("AHB_assoc_cost", "APP_AHB", "AHB_TRACK", "association cost 0x76A50..0x772C8"),
    0x000772C8: ("AHB_assoc_update", "APP_AHB", "AHB_TRACK", "association update end"),
    0x00078FE8: ("AHB_kinematics", "APP_AHB", "AHB_TRACK", "per-frame kinematics 0x78FE8.."),
    0x00075740: ("AHB_reaper", "APP_AHB", "AHB_TRACK", "reaper 0x75740 (removes stale nodes)"),
    0x000208A8: ("AHB_world_to_cam", "APP_AHB", "AHB_3D", "world->camera R_wc*(P-t) projection helper"),
    0x000207D0: ("AHB_proj_u", "APP_AHB", "AHB_3D", "u = cx + fx*cam_x/cam_z"),
    0x0002083C: ("AHB_proj_v", "APP_AHB", "AHB_3D", "v = cy + fy*cam_y/cam_z"),
    0x00020724: ("AHB_pinhole_proj", "APP_AHB", "AHB_3D", "full pinhole projection = 0x208A8+0x207D0/0x2083C"),
    0x0006BB14: ("AHB_horizon_calc", "APP_AHB", "AHB_3D", "horizon u/v 0x6BB14..0x6BB44 -> 0x80CDC4/0x80CDC8"),
    0x0005CD5C: ("AHB_classifier_pipeline", "APP_AHB", "AHB_CLASS", "per-frame light classifier pipeline (40 submodules, Haar/AdaBoost)"),
    0x0006E0B4: ("AHB_node_scan", "APP_AHB", "AHB_TRACK", "node scan/azimuth 0x6E0B4..0x6E8B0"),
    0x0006C738: ("AHB_state_machine", "APP_AHB", "AHB_STATE", "AHB top-level state machine & env adaptation 0x6C738..0x6D4FC"),
    0x0006DB0C: ("AHB_class_pick_start", "APP_AHB", "AHB_CLASS", "per-class target pick 0x6DB0C..0x6DB9C"),
    0x0007AF30: ("AHB_optical_selftest", "APP_AHB", "AHB_SELFTEST", "AHB optical self-test & function state (MEAS idx27)"),
    # ---- Imager MT9V024 (m32r_xcp_meas_debug.md idx5)
    0x0007CBF0: ("IC_exposure_ctrl", "APP_IC_MT9V024", "IC_MT9V024", "MT9V024 exposure/histogram/register ctrl (MEAS idx5)"),
    0x0007F238: ("IC_histogram_ctrl", "APP_IC_MT9V024", "IC_MT9V024", "MT9V024 histogram ctrl helper"),
    # ---- RTE output blocks (m32r_xcp_meas_debug.md idx15-25)
    0x000B4A70: ("RTE_shared_block0", "APP_RTE", "RTE_OUT", "RTE Shared Block 0 (0x82D768, 4x216B rolling chunks)"),
    0x000B0B44: ("RTE_AHB_sysout", "APP_RTE", "RTE_OUT", "RTE AHB/System Output (0x82CAFC, 112 B)"),
    0x000ACCCC: ("RTE_lane_vdy_out", "APP_RTE", "RTE_OUT", "RTE Lane Output/VDY (0x82C0DC, 156 B)"),
    0x000AD1A0: ("RTE_cam_align_cali", "APP_RTE", "RTE_OUT", "RTE Camera Alignment/CALI (0x82C178, 152 B)"),
    0x000AF3EC: ("RTE_vehicle_can_vdy_in", "APP_RTE", "RTE_IN", "RTE Vehicle CAN/VDY Inputs (0x82C6C8, 452 B)"),
    0x000B0344: ("RTE_AHB_headlight", "APP_RTE", "RTE_OUT", "RTE AHB/Headlight State (0x82C88C, 564 B)"),
    0x000B0F80: ("RTE_HPI_dsp_status", "APP_RTE", "RTE_OUT", "RTE HPI/DSP Status (0x82CE44, 20 B)"),
    0x000B1E18: ("RTE_HPI_lane_align_staging", "APP_RTE", "RTE_OUT", "RTE HPI Lane/Alignment Staging (0x82D0F0, 392 B)"),
    0x000B2464: ("RTE_nav_tsr_in", "APP_RTE", "RTE_IN", "RTE Navigation/TSR Input (0x82D2B0, 248 B)"),
    0x000B29D8: ("RTE_TSR_result_consumer", "APP_RTE", "RTE_IN", "RTE TSR Result Consumer (0x82D3A8, 4 B)"),
    # ---- System / power / cal mirror / version / telemetry (m32r_xcp_meas_debug.md idx2,7,8,11,13)
    0x00045954: ("System_supervisor", "APP_SYSTEM_MAIN", "SYS", "System/Power/Driver-Assist supervisor (MEAS idx2)"),
    0x00084694: ("Power_ADC", "APP_SYSTEM_MAIN", "POWER", "Power/Supply/ADC (0x821800) & App Mode (0x8064CC) (MEAS idx11)"),
    0x00013EC4: ("AppMode_power", "APP_SYSTEM_MAIN", "POWER", "app mode / power helper b"),
    0x00087AD8: ("Watchdog_reset", "APP_SYSTEM_MAIN", "WATCHDOG", "watchdog/reset/error trace (MEAS idx13)"),
    0x000A7928: ("Cal_NVM_status_mirror", "APP_CAL_LOADER", "CAL_MIRROR", "calibration/NVM status mirror 0x82BBFC (MEAS idx8)"),
    0x000ABC6C: ("SW_version_table", "APP_SYSTEM_MAIN", "SYS", "component SW version table (27 components @0xE85AC) (MEAS idx7)"),
    0x000ABCAC: ("OS_telemetry", "RTOS_OSEK", "OSEK_TELEM", "OS/scheduler/task runtime telemetry (MEAS idx6)"),
    0x000A9AD4: ("OS_telemetry_b", "RTOS_OSEK", "OSEK_TELEM", "OS telemetry helper b (system/task heartbeat)"),
    0x00017E28: ("CamAlign_pipeline", "APP_VDY", "CAM_ALIGN", "camera alignment/calibration/TSR-adjacent pipeline (MEAS idx3)"),
    # ---- HPI / DSP IPC frame driver (m32r_xcp_meas_debug.md idx14)
    0x0008E7B8: ("HPI_IPC_frame_driver", "APP_HPI_DSP_BOOT", "HPI", "HPI/DSP IPC/frame sync driver (MEAS idx14)"),
    0x0008F40C: ("HPI_frame_sync_b", "APP_HPI_DSP_BOOT", "HPI", "HPI frame sync helper b"),
}
for _k, _v in WAVE1_ANCHORS.items():
    ANCHORS.setdefault(_k, _v)


# ---------------------------------------------------------------------------
# Wave 1 enrichment: every address below is cited as a function entry / call
# target / table-pointer target in a [VERIFIED] statement of
#   docs/re/m32r_rtos_hw_sbl_stage1.md   (RTOS/OSEK, reset, IRQ, HPI boot)
#   docs/re/m32r_uds_did_dtc_can.md      (+ m32r_uds_tables.json, loaded below)
#   docs/re/m32r_lka_lca_ldw_vdy.md      (LKA/LCA/LDW stack, VDY)
#   docs/re/m32r_das_fcw_deep.md         (Driver Alert System)
#   docs/re/m32r_ahb_tracker_full.md     (AHB vision / tracker / 3D)
#   docs/re/m32r_xcp_meas_debug.md       (XCP-on-CAN, MEAS)
#   docs/re/cal_100pct_field_map.md      (cal loader / unpackers)
# and read-only cross-reference docs/re/m32r_tsr_ic_hpi.md.
# Rows: (addr, name, note).  Added to ANCHORS (existing anchors win) and
# registered as forced function entries (FORCE_ENTRIES) unless the group says
# entry=False (documented mid-function site -> note only).
# ---------------------------------------------------------------------------
WAVE1_GROUPS = [
    # ---- OSEK-like RTOS, reset, IRQ, scheduler (m32r_rtos_hw_sbl_stage1.md 1-3) ----
    ("RTOS_OSEK", "OSEK_BOOT", True, [
        (0x000D2340, "OSEK_reset_handler", "real reset handler: SPU=0x810000, SPI=0x8064C8, BSS zero 0x8064CC..0x82F688, .data copy 0x1027C->0x804008, OS start"),
        (0x00083888, "OSEK_early_hw_init", "bra.l from reset: writes 90 to 0x82FEEC, clears port bits 0x800707/27"),
        (0x00084C84, "OSEK_early_hw_init_b", "called by 0x83888"),
        (0x000AA1B8, "OSEK_mmio_port_init", "zeroes port data regs 0x800720..0x800736"),
        (0x000AB4E0, "OSEK_noop_hook", "no-op (jmp lr) called from reset"),
        (0x000AC2C0, "OSEK_os_start", "OS start: ActivateTask 1, 2, 5"),
        (0x000AB6EC, "OSEK_ActivateTask", "reads 0x805DFC, task-id table 0xE71F8, big switch 0xAB4E4; case 5 -> 0xAB5B8 -> 0xD27F0"),
        (0x000D27F0, "OSEK_task5_stack_canary_start", "fills 0x8064C8..0x806130 with 0xAAAA then bra.l StartOS 0x8BBA4"),
        (0x0008BBA4, "OSEK_StartOS", "inits OS state 0x826350..0x826362, task states 0x826302[i]=4, alarms, sets PSW IE"),
        (0x0008BFB8, "OSEK_startos_helper", "called from StartOS"),
        (0x0008C58C, "OSEK_error_hook", "stores 0x6601 error via 0x826348"),
        (0x0008C564, "OSEK_report_error", "exception vector 4 handler reports 0x2801 here"),
        (0x0008C5C8, "OSEK_error_code_store", "kernel API error codes (0x4404/0x4301/0x4201/0x1204)"),
        (0x0008BF44, "OSEK_error_helper", "kernel API wrapper error path"),
        (0x0008D5A4, "OSEK_task_wake", "ActivateTask-style wake (alarm action / StartOS per task)"),
        (0x0008DE4C, "OSEK_init_alarm_countdowns", "0x8262CA[i] from 0xE3B7E[i], event masks 0x8262E6[i] from 0xE3B9A[i]"),
        (0x000AC2AC, "OSEK_startos_post", "called after alarm init in StartOS"),
        (0x0008CC38, "OSEK_WaitEvent", "kernel API WaitEvent (err 0x4404)"),
        (0x0008CB6C, "OSEK_GetSetEvent", "kernel API Get/SetEvent-ish (err 0x4301)"),
        (0x0008CA74, "OSEK_call_runnable", "calls runnable/callback r4 (err 0x4201/0x4202)"),
        (0x0008D724, "OSEK_TerminateTask", "TerminateTask/ChainTask (err 0x1204), prio table 0xE3AAE"),
        (0x0008C180, "OSEK_SetAlarm_core", "SetRelAlarm core (alarm, start, cycle)"),
        (0x0008C8C0, "OSEK_SetEvent_core", "SetEvent core"),
        (0x000AB3F4, "OSEK_SetRelAlarm", "alarm config table 0xE83EC (24 B records) -> 0x8C180"),
        (0x0008AB94, "OSEK_alarm_tick", "walks 14 countdowns 0x8262CA[i], fires 0x8C8C0 / 0x8D5A4"),
        (0x0008DEE4, "OSEK_tick_handler", "OS tick (ICU offset 0xBC): MMIO 0x800230 bit6, 0x826344++, alarm tick, reschedule"),
        (0x000AC298, "OSEK_reschedule_trigger", "performs the reschedule after tick"),
        (0x000D25E4, "OSEK_reschedule_context_switch", "pseudo-vector 0xF0: saves context on task stack, picks 0x826354, starts/resumes task"),
        (0x000D27D4, "OSEK_irq_state_read", "reads PSW bit6 for IRQ lock"),
        (0x0008BE2C, "OSEK_sched_post_hook", "called from dispatcher epilogue if [0x806130]!=0xAAAA"),
        (0x000AAE0C, "OSEK_event_dispatch", "event dispatcher (event table 0xE8384, 9 B records); IRQ stubs raise events 79..94; also ECU reset (event 5/6/7)"),
        (0x000AAB5C, "OSEK_SetEvent_core2", "SetEvent core called from event dispatcher"),
        (0x000AA9A0, "OSEK_event_wake_task", "wakes task from event table byte[3]"),
        (0x000D14CC, "OSEK_event_pre_hook", "called by event dispatcher"),
        (0x000A9464, "OSEK_vec36_second_level", "called from vector 0x90 entry"),
        (0x000A7518, "OSEK_vec8_event12", "vector 8 -> event 12 via 0xAAE0C"),
        (0x000A7524, "OSEK_vec12_event11", "vector 12 -> event 11 via 0xAAE0C"),
        (0x000D2500, "OSEK_default_exc_handler_a", "[0x82FFFC] default exception handler"),
        (0x000D2840, "OSEK_default_exc_handler_b", "[0x82FFF4] default exception handler"),
    ]),
    # 14 OSEK tasks, entry table 0xE3A54[14] (stack-top table 0xE39E4, priority table 0xE3A92)
    ("RTOS_OSEK", "OSEK_TASK", True, [
        (0x000A8058, "OSEK_TASK00_main_init", "task 0 (prio bit 13, SPU 0x821E10): bl 0x8F058 main init then TerminateTask"),
        (0x000A7FBC, "OSEK_TASK01_init_134F8", "task 1 (prio bit 3, SPU 0x822180): bl 0x134F8 then TerminateTask"),
        (0x000ABDC0, "OSEK_TASK02_waitevent1", "task 2 (prio bit 1, SPU 0x822780): WaitEvent(1) loop, runnable 2, 0xA9470"),
        (0x000A7FCC, "OSEK_TASK03_meas_transport", "task 3 (prio bit 0, SPU 0x8229B0): MEAS/MeasFreeze transport (SIO1/SIO3), WaitEvent(13)"),
        (0x000ABD04, "OSEK_TASK04_waitevent1", "task 4 (prio bit 13, SPU 0x822E60): WaitEvent(1) -> runnable 1"),
        (0x000A8638, "OSEK_TASK05_waitevent105", "task 5 (prio bit 12, SPU 0x823040): WaitEvent(105) -> runnable 1"),
        (0x000A8068, "OSEK_TASK06_init_8EF14", "task 6 (prio bit 11, SPU 0x823568): bl 0x8EF14 then TerminateTask"),
        (0x000ABE2C, "OSEK_TASK07_waitevent1", "task 7 (prio bit 10, SPU 0x823968): WaitEvent(1) -> runnable 7, 0xCF488(10)"),
        (0x000A88DC, "OSEK_TASK08_dsp_hpi_boot", "task 8 (prio bit 9, SPU 0x823B68): DSP/HPI boot state machine (WaitEvent(6) -> 0x90F44)"),
        (0x000A82F8, "OSEK_TASK09_table_loop", "task 9 (prio bit 8, SPU 0x824F68): loop over table 0x82BE74"),
        (0x000A8078, "OSEK_TASK10_tsr_result_chain", "task 10 (prio bit 7, SPU 0x825AD0): 0x82BC7C, 0xD3448 (TSR result consumer chain), event 0xF9"),
        (0x000ABE78, "OSEK_TASK11_startup_activation", "task 11 (prio bit 6, SPU 0x825D00): 0x8B9E0 then ActivateTask(6,7,8,9..)"),
        (0x000ABE68, "OSEK_TASK12_init_87274", "task 12 (prio bit 5, SPU 0x825F80): bl 0x87274 then TerminateTask"),
        (0x000ABFB4, "OSEK_TASK13_background", "task 13 (prio bit 4, SPU 0x8261D8): background loop 0x8CB6C(13), 0xA9510; CanXcp sync task"),
        (0x0008F058, "SYS_main_init", "called by task 0"),
        (0x000134F8, "SYS_task1_init", "called by task 1"),
        (0x0008EF14, "SYS_task6_init", "called by task 6"),
        (0x00087274, "SYS_task12_init", "called by task 12"),
        (0x0008B9E0, "SYS_startup_hook", "called by task 11 before ActivateTask chain"),
        (0x000A9470, "SYS_task2_runnable", "called by task 2"),
        (0x000A9510, "SYS_task13_runnable", "called by task 13"),
        (0x00082820, "SYS_task3_init", "task 3 init"),
    ]),
    # ---- DSP / HPI boot (m32r_rtos_hw_sbl_stage1.md 6, m32r_tsr_ic_hpi.md 3) ----
    ("APP_HPI_DSP_BOOT", "HPI_BOOT", True, [
        (0x00090F44, "HPI_dsp_boot", "DSP stage-1 load: r4=0x100000 r5=0x02020202; events 0x2E00/0x2E01/0x2E05/0x2E06"),
        (0x00090C4C, "HPI_write_entry_point", "writes stage-1 entry via HPIA 0x1C40008"),
        (0x00090CA0, "HPI_walk_boot_table", "walks TI boot table at 0xEC40C, HPI block write each section"),
        (0x0004F528, "HPI_block_write", "HPIA=addr, HPID auto-increment [0x10001C]"),
        (0x00090E24, "HPI_poll_dsp_ready", "waits DSP L2 0x10800008 error != 0 or 0x10800004 == 0x12345670 (4000 polls)"),
        (0x0009039C, "HPI_init_a", "HPI init (stage-1 loader)"),
        (0x000903C8, "HPI_init_b", "HPI init (stage-1 loader)"),
        (0x00090444, "HPI_dsp_reset_assert", "DSP reset control (MMIO 0x800180)"),
        (0x00090464, "HPI_dsp_reset_release", "DSP reset control (MMIO 0x800180)"),
        (0x000145FC, "HPI_msg_0x2010_handler", "DSP->host 0x2010 handler (len 0x49C) -> parser 0xB0E74"),
        (0x000B0CE8, "HPI_0x2008_build_payload", "builds the 0x2DC B payload from RAM getters"),
        (0x000B0B6C, "HPI_0x2008_cfg_snapshot", "ambient/calibration/alignment/NVM snapshot getter"),
        (0x000B1920, "HPI_lane_block_copy", "copies DSP lane block into 0x82D040 (0x8C B) + valid 0x82D0CC"),
        (0x000B195C, "HPI_lane_block_read", "atomic read of 0x82D040 under critical section 21"),
        (0x000A8B40, "CRC32C_core", "CRC-32C core over HPI frames (table 0xE7278)"),
    ]),
    # ---- UDS (CANdesc) core engine (m32r_uds_did_dtc_can.md 1) ----
    ("VECTOR_UDS_DCM_DEM_NVM", "UDS_CORE", True, [
        (0x00037060, "UDS_sid_to_slot", "SID -> slot lookup via 0xDA829 (slot 15 = NRC 0x11)"),
        (0x00037090, "UDS_service_dispatch", "main service dispatcher: 8 B descriptors @0xD9FA8, NRC priority order"),
        (0x00036D68, "UDS_state_check", "instance session/security check (NRC 0x7E/0x33)"),
        (0x00036F10, "UDS_send_nrc", "negative response builder"),
        (0x000372F8, "UDS_finish_response", "service completion"),
        (0x00036CF0, "UDS_set_session", "session bits [7:4] of 0x808E84"),
        (0x00036D38, "UDS_set_security", "security bits [3:1] of 0x808E84"),
        (0x00036DA0, "UDS_apply_transition", "state transition table 0xD9F80"),
        (0x00036EE0, "UDS_get_session_timing", "P2/P2* from 0xDA7E0/0xDA7F0"),
        (0x00036FB8, "UDS_match_subfunction", "subfunction/ID match (>=32 = no match)"),
        (0x000378B8, "UDS_did_state_check", "DID session/security check"),
        (0x00037AB8, "UDS_rid_lookup", "RoutineControl RID lookup (0xDA800)"),
        (0x0003799C, "UDS_subfunc_lookup", "RoutineControl subfunction lookup (matrix 0xDA8A3)"),
        (0x00037F78, "UDS_session_response_with_timing", "0x10 response: appends P2/P2* from 0xDA7F0, calls 0x32EE4"),
        (0x00037F28, "UDS_secacc_request_seed", "0x27 RequestSeed path (state machine only)"),
        (0x00037ED4, "UDS_secacc_send_key", "0x27 SendKey path (state machine only)"),
        (0x00032F2C, "UDS_secacc_seed_core", "called by RequestSeed"),
        (0x00032FE0, "UDS_secacc_key_validate", "called by SendKey"),
        (0x00032EE4, "UDS_app_session_callback", "application callback from 0x37F78"),
        (0x00031E50, "UDS_session_change_cb", "resets routine flags 0x804196..0x8041A5 on return to default"),
        (0x00032ED0, "UDS_post_reset_cb", "post-response callback of ECUReset 0x11 01 -> 0xAAE0C(7)"),
        (0x00038674, "UDS_set_dtc_setting", "0x85 ControlDTCSetting 01/02"),
        (0x00038644, "UDS_routine_cmd_bitmask", "routine command bitmask 0x8041A8"),
        (0x00038B34, "DEM_report_dtc_formatters", "0x19 formatters 0x38B34..0x38D50"),
    ]),
    # ---- DEM / NVM (m32r_uds_did_dtc_can.md 4,5) ----
    ("VECTOR_UDS_DCM_DEM_NVM", "DEM_NVM", True, [
        (0x0002CD04, "Dem_SetEventStatus", "DEM event setter (also used for 0x1E1E blockage, HPI 0x2E0x events)"),
        (0x0002C664, "Dem_event_lookup", "DEM event lookup"),
        (0x0002B2B8, "Dem_clear_a", "0x14 ClearDiagnosticInformation helper"),
        (0x0002FB30, "Dem_clear_b", "0x14 clear: DEM clear (5, 1)"),
        (0x000123E0, "Dem_clear_c", "0x14 clear helper"),
        (0x0008904C, "NVM_Read", "NVM/EEPROM block read (287 blocks @0xE2448)"),
        (0x000896A4, "NVM_read_worker", "NVM read worker"),
        (0x00089124, "NVM_ReadEx_flash", "ReadEx / 128 B chunked flash read (cal loader)"),
        (0x0008A1DC, "NVM_Write", "NVM/EEPROM block write"),
        (0x000891E0, "NVM_subblock_validate", "validates TSR trailing sub-blocks (returns 0/9)"),
    ]),
    # ---- CAN / COM / PduR (m32r_uds_did_dtc_can.md 6, m32r_lka_lca_ldw_vdy.md 3.4) ----
    ("VECTOR_CAN_COM", "CAN_COM", True, [
        (0x0002A888, "PduR_CanIfRxIndication", "CanIf RX -> PduR -> COM"),
        (0x00029DCC, "Com_ReceiveSignal", "COM RX signal read (52 RX callbacks)"),
        (0x00025AF4, "Com_cyclic", "COM cyclic TX scheduler"),
        (0x00024660, "COM_TX_callout_PDU2_0x0A5", "TX callout PDU 2 -> packer 0x24D98"),
        (0x00024670, "COM_TX_callout_PDU1_0x1B5", "TX callout PDU 1 (builder 0x24698)"),
        (0x00024D98, "COM_HS_0x0A5_TX_packer", "packs 9 LKA/LCA/LDW signals into HS 0x0A5 (checksums, LaRefAng, curvature)"),
    ]),
    # ---- DAS (Block B) (m32r_das_fcw_deep.md 1) ----
    ("APP_DAS", "DAS", True, [
        (0x00039CC8, "DAS_cal_unpack_blockB", "unpacks Rec 14..16 (0x3F8 B) into 0x8041B0..0x80467F; contains former LANE_blockB_a site 0x3A018"),
        (0x0003A81C, "DAS_cal_unpack_speedgates", "unpacks Rec 17..25 (16 B) into 0x80464C/50/58/5C"),
        (0x0003A854, "DAS_state_io_reset", "clears 0x8098C4 block, seeds [0x8098D4]=[0x8041B0], then 0x41E00"),
        (0x00041E00, "DAS_state_init", "Simulink state init (end of step function)"),
        (0x0003A948, "DAS_input_prep", "builds 0x3C0B0 inputs at 0x8098C4 (36 B) from lane block, VDY, turn signals"),
        (0x0003AC7C, "DAS_step_call", "pushes 16 args, bl 0x3C0B0, [0x8041B4]++"),
        (0x0003AD44, "DAS_output_publish", "0x3ADEC -> 0xADB20 (-> 0x82C6A4), 0x3AE10 -> 0xADD24 stats"),
        (0x0003AE20, "DAS_task_main", "enable latch [0x8041B8], dispatch, 9 MeasFreeze registrations"),
        (0x0003B08C, "DAS_stats_reset", "zero + NVM write block 0xC4"),
        (0x0003B104, "DAS_ready_flags", "writes [0x8098D1]/[0x8098E5]"),
        (0x0003B184, "DAS_trip_stats_nvm", "trip statistics + NVM block 0xC4 (DID FD1B)"),
        (0x0003B3E8, "DAS_lpf1", "1st-order LPF y = a*x + (1-a)*y_prev"),
        (0x0003B40C, "DAS_timer_tick", "retriggerable off-delay timer"),
        (0x0003B550, "DAS_speed_persist_accum", "speed-weighted persistence accumulator"),
        (0x0003B610, "DAS_epsilon_guard", "epsilon (2^-20) guard"),
        (0x0003B78C, "DAS_classify_fsm", "nested classification FSM"),
        (0x0003BB78, "DAS_top_fsm", "top-level DAS FSM (T.3D8[4:3])"),
        (0x0008FAE8, "MATH_interp1_a", "interp1 (binary search + linear interpolation, clamped)"),
        (0x0008FB48, "MATH_interp1_b", "interp1 variant"),
        (0x0008FD48, "MATH_interp1_c", "interp1 variant"),
    ]),
    ("CRT_MATH_LIB", "LIBM", True, [
        (0x000D3160, "LIBM_fabsf", "libm fabsf"),
        (0x000D31A0, "LIBM_floorf", "libm floorf"),
        (0x000D28D0, "LIBM_ftoi", "float -> int (round helper)"),
        (0x000D2BC4, "LIBM_sincos", "sin/cos-class helper"),
        (0x000902C4, "LIBM_roundf", "libm roundf"),
        (0x000D3448, "LIBC_memset", "memset (TSR table clear, 0x3C0 B)"),
        (0x000D3408, "LIBC_memcmp", "memcmp (TSR sign key lookup)"),
    ]),
    # ---- LKA / LCA / LDW stack (m32r_lka_lca_ldw_vdy.md 3) ----
    ("APP_LKA_LCA_LDW", "LKA_STACK", True, [
        (0x00042544, "LKA_cal_unpack", "converts Rec 0..12 (0x624 B, 4 sub-blocks) into fixed-point 0x804708..0x804A32"),
        (0x00044388, "LKA_input_adapter", "DSP lane block + PSCM 0x140 + VDY + turn signals -> input struct 0x80997C"),
        (0x00045238, "LKA_run_stack", "calls 0x4ACB4 (12-stage stack)"),
        (0x0004ACB4, "LKA_stack_main", "12-stage LDW/LKA/LCA stack: mode, state=0x809B20, in=0x80997C, mid=0x8099D4, out=0x809AC8"),
        (0x00045268, "LKA_output_publish", "runs 0x47FA4 twice, commits 56 B output via 0xB13D4 -> 0x82CF50"),
        (0x00045A80, "LKA_main_scheduler", "normal-mode scheduler (*(u8*)0x8046EC == 0)"),
        (0x0004A370, "LKA_stage1_feature_enable", "stage 1: feature enable (NVM + DID B4F80), override pre-checks"),
        (0x00049A54, "LKA_stage2_edge_distances", "stage 2: left/right wheel-to-line distances"),
        (0x00047740, "LKA_stage3_filters", "stage 3: curvature/heading/lateral-velocity filters"),
        (0x00047780, "LDW_stage4_boundary_calc", "stage 4: LDW departure boundary / DLC / TLC, 4 sensitivity profiles"),
        (0x000479BC, "LKA_boundary_kernel", "shared boundary calculator (LDW and LKA trigger)"),
        (0x00045D94, "LKA_stage5_arm_gates", "stage 5: arm/suppression gate engines"),
        (0x00046CE8, "LDW_gates", "5a: LDW gates (SB2)"),
        (0x00046538, "LKA_gates", "5b: LKA gates (SB3)"),
        (0x00045F34, "LCA_gates", "5c: LCA gates (SB4)"),
        (0x0004A94C, "LDW_stage6_haptic_fsm", "stage 6: LDW haptic warning state machine"),
        (0x0004A85C, "LDW_departure_zone", "evaluates departure zone r5+0x70"),
        (0x0004A6C8, "LDW_warning_state_update", "updates 0x809ACD (out+0x05)"),
        (0x0004A7E0, "LDW_warning_timers", "warning duration + re-arm cooldown timers"),
        (0x000478AC, "LKA_stage7_trigger_boundary", "stage 7: LKA intervention trigger boundary (kernel 0x479BC)"),
        (0x000484FC, "LKA_stage8_master_fsm", "stage 8: LKA/LCA master intervention FSM and driver supervision"),
        (0x00049964, "LKA_arbitration_precheck", "arbitration pre-check"),
        (0x00049790, "LKA_hands_on_detect", "hands-on / driver-override detection"),
        (0x000493C8, "LKA_mode_fsm", "LKA/LCA master mode FSM -> 0x809B0C (0..4)"),
        (0x00048540, "LKA_stage9_handsoff_lka", "stage 9: LKA hands-off escalation level 0..3"),
        (0x00048690, "LCA_stage10_handsoff_lca", "stage 10: LCA hands-off escalation level (2/4/6 s)"),
        (0x00048770, "LKA_stage11_lateral_law", "stage 11: lateral control law (LaRefAng) via 0x49310 -> 0x48E70"),
        (0x00049310, "LKA_target_margin_lut", "5-point lane-width -> margin LUT (0x804988), curvature shift"),
        (0x00048E70, "LKA_la_ref_ang_law", "final LaRefAng 3-term law -> 0x809B10"),
        (0x00049258, "LKA_blend_y_ramp", "blend_y ramp (mid+0xDC)"),
        (0x000490F4, "LKA_blend_L_ramp", "blend_L ramp (mid+0xE4)"),
        (0x00048F98, "LKA_blend_lca_ramp", "blend_lca ramp (mid+0xEC)"),
        (0x0004AD78, "LKA_stage12_nvm_persist", "stage 12: persist LDW/LKA/LCA counters to NVM"),
        (0x0004B2CC, "LKA_nvm_counter_a", "NVM counter writer (stage 12)"),
        (0x0004B0D0, "LKA_nvm_counter_b", "NVM counter writer (stage 12)"),
        (0x0004AEC4, "LKA_nvm_counter_c", "NVM counter writer (stage 12)"),
        (0x00047FA4, "LKA_status_state_encoder", "LdwActvStats/LkaActvStats encoder with debounce"),
        (0x0004B4BC, "LKA_interp_lut", "LUT interpolation helper"),
        (0x00049B2C, "LKA_feature_enable_read", "reads NVM and DID B4F80"),
        (0x0004A1A8, "LKA_override_prechecks", "steering/yaw override pre-checks"),
        (0x00047F68, "LKA_vehicle_half_width", "vehicle half-width (0x80476E)"),
        (0x0004738C, "LKA_curv_heading_filter", "curvature/heading/lat-velocity filter"),
        (0x00045DD4, "LKA_hysteresis_a", "shared hysteresis primitive"),
        (0x00045E08, "LKA_hysteresis_b", "shared hysteresis primitive"),
        (0x00045E38, "LKA_hysteresis_c", "shared hysteresis primitive"),
        (0x00045E68, "LKA_debounce5", "5-tick debounce"),
        (0x00096310, "TSR_motorway_fusion", "TSR motorway/overtaking context fusion"),
        (0x0009A280, "LANE_meas_freeze", "lane model MeasFreeze 0x20041500 (called from 0x9A150)"),
        (0x000A5B94, "TSR_lane_model_adapter", "copies/sanitizes 18 fields from 0x82D040 into 0x82A464"),
        (0x000B13D4, "LKA_output_commit", "commits 56 B LKA output to 0x82CF50"),
        (0x000B137C, "LKA_output_read", "reads 56 B LKA output (HS 0x0A5 packer)"),
        (0x000B1028, "PSCM_0x140_write", "RX callbacks store 0x140 signals"),
        (0x000B0FD8, "PSCM_0x140_read", "reads PSCM 0x140 struct"),
        (0x000B0FB0, "PSCM_0x140_read_prev", "reads back current struct before update"),
    ]),
    # ---- VDY (m32r_lka_lca_ldw_vdy.md 5) ----
    ("APP_VDY", "VDY", True, [
        (0x000CE18C, "VDY_main", "VDY task body (20 ms), calls core 0xBA370"),
        (0x000BA370, "VDY_core", "Continental VDY core: preprocessing, 8 estimators, pack"),
        (0x000CED48, "VDY_input_gather", "gathers raw CAN signals from 0x82C6C8"),
        (0x000CE984, "VDY_geometry_load", "wheelbase/track/circumference/steer ratio from DID/NVM"),
        (0x000CE8B0, "VDY_nvm_restore", "restores learned zero-offset and wheel-circumference factors"),
        (0x000CE398, "VDY_nvm_write", "persists updated VDY states"),
        (0x000C48E8, "VDY_ve_conditioning", "vdy_ve: velocity/longitudinal accel conditioning"),
        (0x000CD170, "VDY_whs_conditioning", "vdy_whs: wheel speed / pulse counter conditioning"),
        (0x000B5F08, "VDY_aye_conditioning", "vdy_aye: lateral accel sensor conditioning"),
        (0x000B9784, "VDY_gye_conditioning", "vdy_gye: yaw-rate gyro conditioning"),
        (0x000C3BD0, "VDY_sye_conditioning", "vdy_sye: steering-wheel angle conditioning"),
        (0x000BAD88, "VDY_input_validation", "input validation"),
        (0x000BAE20, "VDY_covariance_init", "covariance initialization"),
        (0x000C6F44, "VDY_est1_vel_kalman", "estimator 1 vdy_vel: longitudinal velocity/accel Kalman (4 wheels + Veh_V_ActlBrk)"),
        (0x000C3108, "VDY_est2_velcor", "estimator 2 vdy_velcor: wheel-velocity correlation / circumference ratio"),
        (0x000CAD90, "VDY_est3_motion_state", "estimator 3 vdy_mot_st: forward/reverse/standstill detector"),
        (0x000B96D4, "VDY_est4_gyro_offset", "estimator 4: gyro yaw-rate standstill offset compensator"),
        (0x000B7E0C, "VDY_est5_lat_accel_offset", "estimator 5: lateral acceleration offset compensator"),
        (0x000C1F8C, "VDY_est6_steer_yaw", "estimator 6 vdy_sye: steering-angle yaw-rate / offset estimator"),
        (0x000CCE8C, "VDY_est7_wheel_diff_yaw", "estimator 7 vdy_wye: wheel-speed-differential yaw-rate estimator"),
        (0x000BE91C, "VDY_est8_master_yaw_fusion", "estimator 8 vdy_ye: master yaw-rate and curvature fusion Kalman"),
        (0x000BAE38, "VDY_pack_vehdyn", "packs VDY_VehDyn_t"),
        (0x000CE284, "VDY_publish", "VDY output publication to 0x82C6C8 block"),
        (0x000CDC9C, "VDY_meas_a", "VDY MeasFreeze registration (0x2001xxxx)"),
        (0x000CE6BC, "VDY_meas_b", "VDY MeasFreeze registration (0x2001xxxx)"),
        (0x000AE9E8, "VDY_set_motion_telemetry", "setter VDY_VehDyn +0x04/+0x0C/+0x10"),
        (0x000AE594, "VDY_set_velocity", "setter -> 0x82C73C (getter 0xAE5C8)"),
        (0x000AE5C8, "VDY_get_velocity", "getter VDY velocity (m/s): DAS, LKA, AHB, TSR, HPI 0x2008"),
        (0x000AEAC4, "VDY_set_yaw_rate", "setter compensated yaw rate (+0xFC/+0x100)"),
        (0x000AEB08, "VDY_get_yaw_rate", "getter compensated yaw rate (rad/s)"),
        (0x000AE5F8, "VDY_set_long_accel", "setter -> 0x82C740"),
        (0x000AE62C, "VDY_get_long_accel", "getter VDY longitudinal acceleration"),
        (0x000AE48C, "VDY_set_curvature", "setter path curvature -> 0x82C730"),
        (0x000AE4C0, "VDY_get_curvature", "getter path curvature (1/m)"),
        (0x000AEB4C, "VDY_set_lat_dynamics", "setter lateral dynamics -> 0x82C7D0..0x82C7E0"),
        (0x000AEB84, "VDY_get_lat_dynamics", "getter lateral dynamics"),
        (0x000AF13C, "VDY_set_motion_state", "setter motion state"),
        (0x000AF180, "VDY_get_motion_state", "getter motion state / display units (0x8099B6)"),
        (0x000AE188, "VDY_set_steer_angle", "HS 0x010 sig45 steering angle -> 0x82C718"),
        (0x000AE214, "VDY_get_steer_angle", "getter steering angle (HPI 0x2008 +0x28)"),
        (0x000AE244, "VDY_set_steer_rate", "steering rate -> 0x82C720"),
        (0x000AE30C, "VDY_set_lat_accel", "HS 0x180 sig52 -> 0x82C728"),
        (0x000AE39C, "VDY_get_lat_accel", "raw lateral acceleration getter"),
        (0x000AE3CC, "VDY_set_yaw_raw", "HS 0x208 sig56 -> 0x82C72C"),
        (0x000AE450, "VDY_get_yaw_raw", "raw yaw rate getter"),
        (0x000ADF00, "VDY_set_wheel_speeds_front", "HS 0x190 FL/FR wheel speeds"),
        (0x000ADFA8, "VDY_set_wheel_speeds_rear", "HS 0x190 RL/RR wheel speeds"),
        (0x000ADF68, "VDY_get_wheel_speeds_front", "wheel speed getter"),
        (0x000AE010, "VDY_get_wheel_speeds_rear", "wheel speed getter"),
        (0x000ADDC0, "VDY_set_speed_kmh", "HS 0x1E0 sig57 Veh_V_ActlBrk km/h"),
        (0x000AE4F0, "VDY_set_speed_ms", "HS 0x1E0 sig57 m/s -> 0x82C734"),
        (0x000AE564, "VDY_get_speed_brk", "Veh_V_ActlBrk getter"),
        (0x000AE884, "VDY_set_wheel_pulses_a", "HS 0x1E0 wheel pulse counters"),
        (0x000AE904, "VDY_set_wheel_pulses_b", "HS 0x1E0 wheel pulse counters"),
        (0x000AE0EC, "VDY_set_wheel_direction", "HS 0x080/0x218 wheel directions"),
        (0x000AE72C, "VDY_set_turn_indicators", "HS 0x260 sig13/14 -> 0x82C798"),
        (0x000AE760, "VDY_get_turn_indicators", "turn indicator getter (DAS/LKA)"),
        (0x000AF388, "VDY_set_driver_torque", "HS 0x180 sig69 driver steering torque"),
        (0x000AF3BC, "VDY_get_driver_torque", "driver steering torque getter"),
        (0x000ADBEC, "DAS_get_ign_flag", "ignition/reset flag getter used by DAS input prep"),
        (0x000ADC50, "DAS_get_user_switch", "DAS user switch (HS 0x0C8 sig12) getter"),
        (0x000ADC80, "DAS_set_user_switch", "DAS user switch setter"),
        (0x000ADD24, "DAS_publish_stats", "DAS statistics publisher"),
        (0x000B4F80, "DID_feature_bit_get", "DID feature-bit getter used by DAS/LKA/AHB"),
    ]),
    # ---- AHB vision / tracker / 3D (m32r_ahb_tracker_full.md) ----
    ("APP_AHB", "AHB_VISION", True, [
        (0x0006C5C0, "AHB_frame_entry", "per-frame entry (30-40 ms): ROI check, vision task dispatch via 0x8E4D4"),
        (0x0006BCAC, "AHB_roi_release_check", "ROI release/check"),
        (0x0007368C, "AHB_first_frame_init", "first-frame init (roi_y, roi_x)"),
        (0x00072A00, "AHB_roi_row_limits", "derives row limits [0x80CD42/44]"),
        (0x00072C14, "AHB_debug_flags", "debug-log flags 0x80CDBC"),
        (0x00072C68, "AHB_sensor_lut_search_a", "sensor-LUT search in flash table 0xE0938 (220 x 12 B)"),
        (0x000731C8, "AHB_sensor_lut_search_b", "sensor-LUT search"),
        (0x00073D70, "AHB_spot_clustering", "clustering -> 20 B spot records at [0x80CD58]"),
        (0x000761AC, "AHB_assoc_spot_to_node", "spot -> node association part 1 (entry 0x7638C)"),
        (0x00076A50, "AHB_assoc_cost_update", "association cost / update (0x76A50..0x772C8)"),
        (0x00078FE8, "AHB_node_kinematics", "per-frame node kinematics (EMA of bbox corners)"),
        (0x00075740, "AHB_tracker_reaper", "reaper: unlinks expired nodes, pair unlink, push to free list"),
        (0x00020724, "AHB_project_world_point", "full pinhole projection (0x208A8 + 0x207D0/0x2083C)"),
        (0x000207D0, "AHB_project_u", "u = cx + fx*cam_x/cam_z"),
        (0x0002083C, "AHB_project_v", "v = cy + fy*cam_y/cam_z"),
        (0x000208A8, "AHB_world_to_camera", "cam = R_wc * (P - t)"),
        (0x00020B40, "AHB_azimuth", "azimuth of best node"),
        (0x0005CD5C, "AHB_classifier_pipeline", "per-frame classifier, 40 submodules"),
        (0x000526FC, "AHB_cls_slot0_haar", "slot 0: 24x25 integral image + Haar cascade"),
        (0x00061F4C, "AHB_haar_cascade5", "5-stage Viola-Jones Haar cascade"),
        (0x00052BDC, "AHB_cls_slot1_haar", "slot 1 Haar"),
        (0x00061BA0, "AHB_haar_slot12", "slot 1/2 classifier"),
        (0x00052B84, "AHB_cls_slot2_linear", "slot 2: 10-weight linear icon classifier"),
        (0x00053490, "AHB_adaboost364", "364-stump AdaBoost (table 0xDD0C0)"),
        (0x00052EEC, "AHB_color_lut_classify", "color LUT 0xE1538"),
        (0x00054388, "AHB_highway_divider_gate", "highway divider gate -> node+0x0D bit7"),
        (0x00058AB4, "AHB_hb_self_glare_filter", "HB self-glare filter -> node+0x0E bit7"),
        (0x00058288, "AHB_roadside_sign_filter", "roadside sign/reflector -> node+0x0E bit6"),
        (0x00056590, "AHB_streetlight_height_filter", "upper streetlight/sign height filter -> node+0x0E bit5"),
        (0x0005ADD0, "AHB_vehicle_acceptor_a", "vehicle acceptor (color path) -> node+0x0F bit6"),
        (0x0005B678, "AHB_vehicle_acceptor_b", "vehicle acceptor (mono path)"),
        (0x0005C0E8, "AHB_single_light_accept", "single-light accept -> node+0x0F bit7"),
        (0x0006C738, "AHB_state_machine", "AHB top-level state machine (r9=0x80CBE4, r10=0x80C860, r11=0x80BCC0)"),
        (0x0006E0B4, "AHB_node_scan_azimuth", "node scan / azimuth (0x6E0B4..0x6E8B0)"),
        (0x00064064, "AHB_imager_buf_lock", "locks imager buffer (0x804E9C)"),
        (0x000AFBA0, "AHB_cal_loader_a", "AHB_HLA cal loader (8 loaders 0xAFBA0..0xB00D4)"),
        (0x0006DB0C, "AHB_class_pick_walk", "per-class target pick walk (0x6DB0C..0x6DB9C)"),
    ]),
    # ---- XCP-on-CAN (m32r_xcp_meas_debug.md 1) ----
    ("APP_MEAS", "XCP_ON_CAN", True, [
        (0x000CF460, "XCP_boot_init", "unconditional XCP activation at boot"),
        (0x000CF488, "XCP_v_Main", "XCP main (OSEK task wrapper)"),
        (0x000D07A4, "XcpCommand", "XCP command dispatcher (39 PIDs); handler entries are mid-function sites"),
        (0x000D04D0, "XcpEvent", "DAQ event trigger"),
        (0x000D06E0, "XcpBackground", "background: BUILD_CHECKSUM CRC-16 CCITT (table 0xE9EEC)"),
        (0x000D01D8, "XcpAllocMemory", "dynamic DAQ/ODT pool (256 B) sizing"),
        (0x000D12A4, "XcpInit", "zeroes tXcpData 0x82F4F4..0x82F62F"),
        (0x000D0130, "Xcp_read_memory", "reads Mta (virtual EEPROM 0x900000..0x902000 or direct)"),
        (0x000D00D8, "Xcp_write_memory", "writes Mta (virtual EEPROM or direct RAM)"),
        (0x000D0188, "XcpFreeDaq", "clears SS_DAQ, zeroes pool 0x82F512"),
        (0x000D0280, "XcpAllocDaq", "ALLOC_DAQ"),
        (0x000D02AC, "XcpAllocOdt", "ALLOC_ODT"),
        (0x000D0308, "XcpAllocOdtEntry", "ALLOC_ODT_ENTRY"),
        (0x000D0784, "XcpDisconnect", "clears SS_CONNECTED, stops DAQ"),
        (0x000D0494, "XcpStopAllDaq", "START_STOP_SYNCH mode 0"),
        (0x000D0398, "XcpStartAllSelectedDaq", "START_STOP_SYNCH mode 1"),
        (0x000D0440, "XcpStopAllSelectedDaq", "START_STOP_SYNCH mode 2"),
        (0x000D03EC, "XcpStopDaqList", "START_STOP_DAQ_LIST stop"),
        (0x000D135C, "Xcp_session_snapshot", "saves 18 B XCP session snapshot (PROGRAM_PREPARE)"),
        (0x000CF834, "ApplXcpGetSeed", "XCP GET_SEED application hook (4 B seed)"),
        (0x000CF874, "ApplXcpUnlock", "XCP UNLOCK application hook"),
        (0x000CF664, "ApplXcpGetPointer", "MTA pointer resolver"),
        (0x000CF60C, "ApplXcpSetCalPage", "SET_CAL_PAGE (seg 0, page 0/1 -> 0x82F498)"),
        (0x000CF5E4, "ApplXcpGetCalPage", "GET_CAL_PAGE"),
        (0x000CF904, "ApplXcpUserService", "Continental USER_CMD service (sub 0/1/2)"),
        (0x000CFB94, "ApplXcpUser_range", "USER_CMD sub 0: set/validate memory range"),
        (0x000CFC08, "ApplXcpUser_bootnfo_lookup", "USER_CMD sub 1: BootNfo block lookup"),
        (0x000CFD28, "ApplXcpUser_bootnfo_query", "USER_CMD sub 2: BootNfo metadata queries 0..5"),
        (0x000CF694, "ApplXcpProgramPrepare", "saves session snapshot then resets into bootloader via 0xAAE0C(6)"),
        (0x000CF658, "ApplXcpProgramReset", "-> 0xAAE0C(5) ECU reset"),
        (0x000CF6D0, "ApplXcpProgramStart", "returns 0 in APP"),
        (0x000CF648, "ApplXcpProgramClear", "returns 0xFF in APP"),
        (0x000CF650, "ApplXcpProgram", "returns 0xFF in APP"),
        (0x000CF9D8, "CanXcp_lock_reset", "lock reset (CONNECT)"),
        (0x000CF9CC, "CanXcp_disconnect_hook", "called by XcpDisconnect"),
        (0x000CF9E4, "CanXcp_a", "CanXcp transport"),
        (0x000CFA58, "CanXcp_b", "CanXcp transport"),
        (0x000CFAF8, "CanXcp_c", "CanXcp transport"),
        (0x000CFB28, "CanXcp_d", "CanXcp transport"),
        (0x000A8A54, "XCP_unlock_validate", "validates UNLOCK key request (state machine only)"),
    ]),
    # ---- MEAS / MeasFreeze (m32r_xcp_meas_debug.md 2) ----
    ("APP_MEAS", "MEAS_FREEZE", True, [
        (0x00083088, "MEASFreezeData", "MeasFreeze entry (169 call sites) -> 0x828D4"),
        (0x000828D4, "MEASFreeze_core", "MEASInfo_t handler, packet into 0x81EE68 ring"),
        (0x0008287C, "MEASFreezeDataById", "17-entry ID table 0xE20D0"),
        (0x00082BD8, "MEASFreezePriority", "priority variant"),
        (0x0008301C, "MEAS_va_filter", "28-entry VA filter 0xE2158"),
        (0x0008326C, "MEAS_sio1_tx_a", "SIO1 TX"),
        (0x00083360, "MEAS_sio1_tx_b", "SIO1 TX"),
        (0x000835C0, "MEAS_sio3_rx", "SIO3 RX 40 B CRC-16 query"),
        (0x000A9560, "MEAS_dynlookup_search", "5-entry dynamic lookup table 0x805C4C"),
        (0x000ABC6C, "SYS_sw_version_table", "component software version table (27 components @0xE85AC)"),
        (0x0008B9EC, "OSEK_critical_enter", "critical section enter (id 21 for lane block)"),
        (0x0008BA0C, "OSEK_critical_exit", "critical section exit"),
    ]),
    # ---- calibration loader (cal_100pct_field_map.md 2.1) ----
    ("APP_CAL_LOADER", "CAL_LOAD", True, [
        (0x000AD954, "CAL_legacy_rom_ptr_stub", "unreferenced legacy/ROM-pointer stub (0 callers)"),
        (0x00015B54, "BootNfo_block_lookup_a", "BootNfo block lookup (XCP USER_CMD sub 1)"),
        (0x000160E4, "BootNfo_block_lookup_b", "BootNfo block lookup (XCP USER_CMD sub 1)"),
    ]),
    # ---- TSR host / IC / HPI ingest (m32r_tsr_ic_hpi.md, read-only cross reference) ----
    ("APP_TSR", "TSR_HOST", True, [
        (0x000B0E74, "HPI_0x2010_parser", "DSP->host 0x2010 parser: 0x49C B -> RAM blocks"),
        (0x000B28A4, "TSR_table_ingest", "copies 0x36C B TSR result table to 0x82D3A8"),
        (0x000B2810, "TSR_recv_prepare", "memsets 0x82D3A8..0x82D768, validates trailing sub-blocks"),
        (0x000B29EC, "TSR_supp_block_0x25", "supplementary TSR block provider 0x25 -> 0x82D718"),
        (0x000B2A5C, "TSR_supp_block_0x26", "supplementary TSR block provider 0x26 -> 0x82D728"),
        (0x000B2ACC, "TSR_supp_block_0x27", "supplementary TSR block provider 0x27 -> 0x82D748"),
        (0x000B3994, "TSR_working_state_builder", "0x2010 -> working state 0x82D768"),
        (0x000A40DC, "TSR_table_reader", "reads TSR table 0x82B888"),
        (0x000B256C, "TSR_supp_copy", "0x3C B copy of 0x82D34C..0x82D388"),
    ]),
    ("APP_IC_MT9V024", "IC_I2C", True, [
        (0x00080274, "MT9V024_reg_rmw_write", "OEM RMW writer (RO mask 0xE1DC4)"),
        (0x0004DC4C, "I2C_master_write", "I2C write (addr 0x98)"),
        (0x00080E78, "MT9V024_read_chip_version", "reads R0x00 (version 0x1324)"),
    ]),
    # ---- documented mid-function sites / call-site addresses (note only, never forced as entries) ----
    ("APP_SYSTEM_MAIN", "WAVE1_SITE", False, [
        (0x000D236C, "OSEK_exc_handler_vec01", "installed at reset (vector number 1)"),
        (0x000D2380, "OSEK_exc_handler_vec02", "installed at reset (vector number 2)"),
        (0x000D23A4, "OSEK_exc_handler_vec04", "installed at reset (vector number 4)"),
        (0x000D23CC, "OSEK_exc_handler_vec08", "installed at reset (vector number 8)"),
        (0x000D23EC, "OSEK_exc_handler_vec16", "installed at reset (vector number 16)"),
        (0x000D2414, "OSEK_exc_handler_vec32", "installed at reset (vector number 32)"),
        (0x000D243C, "OSEK_exc_handler_vec64", "installed at reset (vector number 64)"),
        (0x000148A8, "HPI_frame_0x2008_a", "frames host->DSP 0x2008 message (0x300 B)"),
        (0x00014F3C, "HPI_frame_0x2008_b", "frames host->DSP 0x2008 message (0x300 B)"),
        (0x000235F4, "COM_rx_steer_angle_parse", "HS 0x010 sig45 -> 0xAE188 -> 0x82C718"),
        (0x000468FC, "LKA_units_threshold_switch", "km/h vs mph speed-gate selection (0x8099B6)"),
        (0x00099DC0, "TSR_host_task", "TSR host task (lane-model adapter 0xA5B94, fusion 0x96310)"),
        (0x0007899C, "AHB_tracker_init", "200 x 0xA0 B node pool + free/active lists"),
        (0x000AF75C, "AHB_pub_writer_init", "AHB_PUB_OUT writers (0xAF75C..0xB0400)"),
        (0x000D1274, "XcpSendCallBack", "slave-block continuation"),
    ]),
]

# Corrections of earlier labels, superseded by Wave 1 evidence (same address, better name):
#   0x32410 is the 0x19 02-subfunction-0x0A handler (m32r_uds_tables.json instance 8), not a 0x22 helper;
#   0x37904 is the DID binary search (m32r_uds_did_dtc_can.md exec. summary), the SID dispatcher is 0x37090;
#   0xAAE0C is the OSEK event dispatcher (called by every IRQ stub and by ECU reset), not a cal consumer.
ANCHOR_CORRECTIONS = {
    0x00032410: ("UDS_0x19_0A_ReportSupportedDTC", "VECTOR_UDS_DCM_DEM_NVM", "UDS_SVC19",
                 "0x19 sub 0x0A reportSupportedDTC handler (corrects earlier 'UDS_0x22_RDBI_helper'; frame-grabber cave context)"),
    0x00037904: ("UDS_did_binary_search", "VECTOR_UDS_DCM_DEM_NVM", "UDS_DISPATCH",
                 "binary search over DID table 0xDA238..0xDA5D8 (corrects earlier 'UDS_dispatch'; SID dispatcher = 0x37090)"),
    0x000AAE0C: ("OSEK_event_dispatch", "RTOS_OSEK", "OSEK_EVENT",
                 "event dispatcher (event table 0xE8384); IRQ stubs raise events 79..94; ECU reset events 5/6/7 (corrects earlier 'CAL_consumer_a')"),
}
# the emulator integration tests pin these two function extents; never split them with a forced entry
PROTECTED_RANGES = ((0x000AD1B4, 0x000AD954), (0x000250D0, 0x00025498))

FORCE_ENTRIES = set()
_ORIG_ANCHOR_COUNT = len(ANCHORS)
ANCHORS.update(ANCHOR_CORRECTIONS)
for _layer, _sub, _force, _rows in WAVE1_GROUPS:
    for _a, _n, _note in _rows:
        ANCHORS.setdefault(_a, (_n, _layer, _sub, _note))
        if _force:
            FORCE_ENTRIES.add(_a)
FORCE_ENTRIES.update(ANCHOR_CORRECTIONS)

JSON_PATH = ROOT / "docs" / "re" / "m32r_uds_tables.json"


def _slug(text, limit=24):
    out = re.sub(r"[^A-Za-z0-9]+", "_", text).strip("_")
    return out[:limit].rstrip("_")


def harvest_json_anchors():
    """Add every table-referenced handler/callback of docs/re/m32r_uds_tables.json as a
    VERIFIED anchor (UDS services/DIDs/RIDs, COM TX callouts+builders, COM RX
    notification callbacks, RX-store setters).  Hand-curated anchors win; returns count added."""
    import json
    if not JSON_PATH.exists():
        print(f"warning: {JSON_PATH} missing, JSON anchors skipped", file=sys.stderr)
        return 0
    d = json.loads(JSON_PATH.read_text(encoding="utf-8"))
    added = 0

    def put(addr_s, name, layer, sub, note):
        nonlocal added
        if not addr_s:
            return
        a = int(addr_s, 16)
        if a not in ANCHORS:
            ANCHORS[a] = (name, layer, sub, note)
            added += 1
        FORCE_ENTRIES.add(a)

    uds = "VECTOR_UDS_DCM_DEM_NVM"
    for svc in d["uds_dispatch"]["services"]:
        sid = svc["sid"][2:].upper()
        for inst in svc["instances"]:
            sub = inst["subfunction_or_id_hex"]
            if svc["name"] == "WriteDataByIdentifier":
                nm = f"UDS_WDBI_DID_{sub}"
            elif sub in ("?", ""):
                nm = f"UDS_SID{sid}_{svc['name']}"
            else:
                nm = f"UDS_SID{sid}_{svc['name']}_{sub}"
            put(inst.get("handler"), nm, uds, f"UDS_SVC{sid}",
                f"SID 0x{sid} {svc['name']} instance {inst['instance_index']} (0xDA038 row {inst['rom_addr']})")
    for e in d["dids"]["entries"]:
        put(e.get("read_handler"), f"UDS_RDBI_DID_{e['did'][2:].upper()}_{_slug(e['name'])}", uds, "UDS_DID",
            f"DID {e['did']} read handler (len {e['length']}): {e['name'][:50]}")
    for e in d["routines"]["entries"]:
        for k, sub in e["subfunctions"].items():
            kind = "start" if k.startswith("start") else "stop" if k.startswith("stop") else "results"
            put(sub.get("handler"), f"UDS_RID_{e['rid'][2:].upper()}_{kind}_{_slug(e['name'], 18)}", uds, "UDS_RID",
                f"RID {e['rid']} {k}: {e['name'][:50]}")
    cm = d["can_matrix"]
    for p in cm["com_tx_pdus"]:
        can = p["can_id"][2:].upper()
        put(p.get("callout_handler"), f"COM_TX_callout_PDU{p['com_tx_pdu_id']}_0x{can}", "VECTOR_CAN_COM", "CAN_TX",
            f"TX callout PDU {p['com_tx_pdu_id']} (CAN 0x{can})")
        put(p.get("builder_handler"), f"COM_TX_builder_0x{can}", "VECTOR_CAN_COM", "CAN_TX",
            f"TX builder CAN 0x{can}")
    cb, rte = {}, {}
    for s in cm["com_signals"]:
        can = s["can_id"][2:].upper()
        if s.get("callback"):
            cb.setdefault(s["callback"], []).append((can, s["signal_id"]))
        for r in s.get("rte_funcs") or []:
            rte.setdefault(r, []).append((can, s["signal_id"]))

    def label(prefix, items):
        cans = sorted({c for c, _ in items})
        sigs = sorted({i for _, i in items})
        sg = "_".join(str(i) for i in sigs[:4]) + ("_etc" if len(sigs) > 4 else "")
        return f"{prefix}_0x{'_'.join(cans[:2])}_sig{sg}"

    for a_s in sorted(cb, key=lambda x: int(x, 16)):
        put(a_s, label("COM_RXcb", cb[a_s]), "VECTOR_CAN_COM", "CAN_RX", "COM RX notification callback")
    for a_s in sorted(rte, key=lambda x: int(x, 16)):
        put(a_s, label("RTE_store", rte[a_s]), "VECTOR_CAN_COM", "CAN_RX", "RTE/shared-RAM signal store/get used by COM signals")
    return added


# RAM data symbols (non-overlapping, [VERIFIED] sizes from the Wave 1 reports); written after the
# function rows with the same TSV columns.  (addr, size, name, layer, subsystem, note)
RAM_SYMBOLS = [
    (0x00805124, 4, "g_MEAS_va_enable_mask", "APP_MEAS", "MEAS_FREEZE", "32-bit VA enable mask from NVM block 38 (default 0 = MeasFreeze disabled)"),
    (0x00807B9C, 0xC0, "g_COM_pdu_buffers", "VECTOR_CAN_COM", "CAN_COM", "COM RX/TX PDU buffers 0x807B9C..0x807C5B"),
    (0x00807DB0, 8, "g_XCP_tx_buf", "APP_MEAS", "XCP_ON_CAN", "XCP 8 B TX buffer"),
    (0x00807E74, 4, "g_COM_cfg_ptr", "VECTOR_CAN_COM", "CAN_COM", "RAM pointer -> COM config 0xD5058"),
    (0x008041B0, 0x4D0, "g_DAS_cal_copy", "APP_DAS", "DAS", "Block B cal RAM copy 0x8041B0..0x80467F (0x8041B0=3.5f lane width, 0x8041B4 cycle counter, 0x8041B8 enable latch)"),
    (0x00804708, 0x32C, "g_LKA_cal_fixedpoint", "APP_LKA_LCA_LDW", "LKA_STACK", "Rec 0..12 fixed-point RAM copy 0x804708..0x804A33"),
    (0x00808E84, 1, "g_UDS_state_byte", "VECTOR_UDS_DCM_DEM_NVM", "UDS_CORE", "CANdesc state: session bits [7:4], security bits [3:1]"),
    (0x00808EE6, 160, "g_UDS_candesc_shared_buffer", "VECTOR_UDS_DCM_DEM_NVM", "UDS_CORE", "shared UDS request/response buffer 0x808EE6..0x808F85"),
    (0x00808F8C, 1, "g_UDS_nrc_byte", "VECTOR_UDS_DCM_DEM_NVM", "UDS_CORE", "g_descNegResCode (NRC RAM byte)"),
    (0x00808FF8, 0x468, "g_DAS_state_S", "APP_DAS", "DAS", "DAS current-step state/outputs (S)"),
    (0x00809460, 0x464, "g_DAS_state_T", "APP_DAS", "DAS", "DAS previous-step state (T)"),
    (0x008098C4, 0x24, "g_DAS_input_block", "APP_DAS", "DAS", "DAS step inputs (36 B) built by 0x3A948"),
    (0x008098E8, 0x28, "g_DAS_output_block", "APP_DAS", "DAS", "DAS outputs (40 B) -> 0xADB20 -> 0x82C6A4"),
    (0x00809910, 0x0C, "g_DAS_U_counters", "APP_DAS", "DAS", "U block: call counter, ring index"),
    (0x0080991C, 0x20, "g_DAS_V_stats", "APP_DAS", "DAS", "V block: DAS statistics"),
    (0x00811260, 0x7D00, "g_AHB_tracker_nodes", "APP_AHB", "AHB_TRACK", "200 x 0xA0 B tracker nodes; free-list head 0x80509C, active head 0x8050A0"),
    (0x00821AD8, 56, "g_OSEK_saved_spu", "RTOS_OSEK", "OSEK_TASK", "saved SPU per task (14 x u32)"),
    (0x008262CA, 28, "g_OSEK_alarm_countdown", "RTOS_OSEK", "OSEK_ALARM", "14 alarm countdowns (u16)"),
    (0x008262E6, 28, "g_OSEK_alarm_action", "RTOS_OSEK", "OSEK_ALARM", "14 alarm event/action ids (u16)"),
    (0x00826302, 14, "g_OSEK_task_state", "RTOS_OSEK", "OSEK_TASK", "14 task state bytes (0 never started, 1 running/ready, 3 waiting, 4 init)"),
    (0x00826344, 2, "g_OSEK_tick_counter", "RTOS_OSEK", "OSEK_ALARM", "OS tick counter (u16), incremented by 0x8DEE4"),
    (0x0082634E, 2, "g_OSEK_current_task", "RTOS_OSEK", "OSEK_TASK", "current task id (0xFFFF = none)"),
    (0x00826354, 2, "g_OSEK_next_task", "RTOS_OSEK", "OSEK_TASK", "next task id picked by scheduler"),
    (0x0082C210, 0x30, "g_CAL_family_ptrs_valid", "APP_CAL_LOADER", "CAL_LOAD", "cal family pointer + validity-flag table 0x82C210..0x82C23C"),
    (0x0082C240, 0x35C, "g_CAL_tsr_host", "APP_TSR", "TSR_HOST", "Rec 13 TSR host fusion parameters (permanent copy)"),
    (0x0082C59C, 0x30, "g_CAL_ic_thermal", "APP_IC_MT9V024", "IC_I2C", "Rec 26 camera/blockage/IC thermal thresholds"),
    (0x0082C5CC, 0xC8, "g_CAL_ahb_hla", "APP_AHB", "AHB_CAL", "Rec 27-29 AHB/HLA parameters (permanent copy)"),
    (0x0082C88C, 0x34, "g_AHB_PUB_OUT", "APP_AHB", "AHB_PUB", "AHB_PUB_OUT 52 B (+0x10 req, +0x24 range f32, +0x28 state, +0x2C class)"),
    (0x0082D040, 0x8C, "g_HPI_lane_block", "APP_LKA_LCA_LDW", "HPI_IN", "DSP lane output (35 words) copied by 0xB1920; valid word at 0x82D0CC"),
    (0x0082D3A8, 0x36C, "g_TSR_result_table", "APP_TSR", "TSR_HOST", "TSR result table (count + 8 x 0x6C records)"),
    (0x0082F388, 0x110, "g_XCP_async_nvm_buf", "APP_MEAS", "XCP_ON_CAN", "272 B async NVM buffer"),
    (0x0082F498, 1, "g_XCP_cal_page", "APP_MEAS", "XCP_ON_CAN", "0 = working RAM, 1 = reference ROM remap"),
    (0x0082F49C, 64, "g_XCP_rx_fifo", "APP_MEAS", "XCP_ON_CAN", "8 x 8 B CanXcp RX FIFO"),
    (0x0082F4F4, 0x13C, "g_XCP_tXcpData", "APP_MEAS", "XCP_ON_CAN", "Vector XcpBasic state incl. 256 B DAQ/ODT pool (0x82F512)"),
    (0x0081EE68, 0x2740, "g_MEAS_buffered_ring", "APP_MEAS", "MEAS_FREEZE", "8 x 1256 B MeasFreeze buffered ring"),
    (0x008215A8, 0x70, "g_MEAS_zero_copy_ring", "APP_MEAS", "MEAS_FREEZE", "4 x 28 B zero-copy ring"),
    (0x00821620, 0x7C, "g_MEAS_stats", "APP_MEAS", "MEAS_FREEZE", "MEAS_Stats_t (124 B)"),
]

# Flash data anchors: (start, end_exclusive, name, layer, verified, note)
DATA_ANCHORS = [
    (0x00010000, 0x00010094, "CPU vector table (23 bra.l slots)", "RTOS_OSEK", True, "reset @0x10000 -> 0xAB750; IRQ slots 0x40..0x7C -> 0xA7620..0xA76D4"),
    (0x00010094, 0x0001013C, "boot parameter table (u16 array)", "RTOS_OSEK", False, "decoded as data words 0x0EE5..0x7729 etc."),
    (0x0001013C, 0x00010200, "free flash (all 0xFF) - Tier-0 patch cave", "FREE", True, "196 B; hook stub lives here"),
    (0x00010200, 0x00010228, "BootNfo (0x28 B)", "BOOT_INFO", True, "'BootNfo', 'A.D.C._CRCst', 'APP_release', '#@M32192', 'F1FT14F397AG'; CRC32 @0x10224 = 0x0CBC60C1"),
    (0x000D4F24, 0x000D4F30, "CAN TX callout index table", "VECTOR_CAN_COM", True, "[1] = 0x00024650 (0x298 TX callout)"),
    (0x000D5058, 0x000D6100, "Vector CAN COM config struct", "VECTOR_CAN_COM", True, "RAM ptr [0x807E74] = 0xD5058; +0x30 sig tbl 0xD521A, +0xA8 PDU tbl 0xD5C24, +0xEC callout 0xD5CEC, +0xE8 mask 0xD6050"),
    (0x000D521A, 0x000D5C24, "COM signal descriptor table (70 sigs x 10 B)", "VECTOR_CAN_COM", True, "PDU0 0x298 signal map (sig 70..81)"),
    (0x000D5C24, 0x000D5CEC, "TX PDU table", "VECTOR_CAN_COM", True, "PDU0 = 0x298 len 8 buf_off 0xA8 -> 0x807C44"),
    (0x000D5CEC, 0x000D6050, "TX callout index table", "VECTOR_CAN_COM", True, ""),
    (0x000D6050, 0x000D6058, "post-TX update-bit mask PDU0", "VECTOR_CAN_COM", True, "FF FF FF E6 BF FF FF FF"),
    (0x000D4574, 0x000D4700, "DSP provider table (44 entries)", "APP_HPI_DSP_BOOT", True, "idx 0x2B = 0xAD110 NVM cal; 0x3012/0x3010 pull"),
    (0x000D9FA8, 0x000DA210, "UDS service dispatch table", "VECTOR_UDS_DCM_DEM_NVM", True, "0x35/0x36/0x37 slots @0xD9FFB..0xDA207"),
    (0x000DA238, 0x000DA5D8, "UDS DID table (16 B rows: did,len,mode,access,handler)", "VECTOR_UDS_DCM_DEM_NVM", True, "FD05/FD06/FD07/41BB/FD22 etc."),
    (0x00081100, 0x00081590, "MT9V024 shadow-init table", "APP_IC_MT9V024", True, "I2C 0x98/0x99 via 0x4DFB8"),
    (0x000EC40C, 0x000F4E18, "DSP Stage-1 loader (boots DM6437 image @flash 0x200000)", "APP_HPI_DSP_BOOT", True, "zlib BE image; HPI 0x100000; CRC-32C poly 0x82F63B78"),
    (0x000F4E18, 0x000F4E38, "tail: CRC32C 0x46C3AE4E @0xF4E30 between B0F0FFFF sentinels", "INTEGRITY", True, "checked at runtime by 0x840A4..0x840B4"),
]

# RAM anchors: addr -> (name, subsystem, verified)
RAM_ANCHORS = {
    0x00802010: ("DRI peripheral regs (0x802010/20/28)", "M32R_HAL_DRV", True),
    0x008079C4: ("COM signal staging word (4 B)", "VECTOR_CAN_COM", True),
    0x00807B9C: ("Vector COM RAM base (TX PDU buffers at +0xA8)", "VECTOR_CAN_COM", True),
    0x00807C44: ("CAN 0x298 TX PDU buffer (8 B, ..0x807C4B)", "VECTOR_CAN_COM", True),
    0x00807C4C: ("CAN 0x1B5 TX PDU buffer (TSR display)", "APP_TSR", True),
    0x00807C54: ("CAN 0x0A5 TX PDU buffer", "VECTOR_CAN_COM", True),
    0x00807E74: ("RAM ptr -> COM config 0xD5058", "VECTOR_CAN_COM", True),
    0x0080BCC0: ("AHB cal-apply target (Rec 27-29)", "APP_AHB", True),
    0x0080C8C0: ("camera luma (mlux) + AHB hysteresis", "APP_AHB", True),
    0x0080CC34: ("AHB class 2 params (<=450 m, b6=0x06)", "APP_AHB", True),
    0x0080CC58: ("AHB class 1 params (<=150 m, b6=0x02)", "APP_AHB", True),
    0x0080CC7C: ("AHB class 3 fallback (<=300 m)", "APP_AHB", True),
    0x0080C930: ("frame base u16 [+0x54/+0x5A]", "APP_MEAS", True),
    0x00811260: ("AHB tracker nodes 200 x 0xA0 B (..0x81D460)", "APP_AHB", True),
    0x0081EB3C: ("MT9V024 IC state/shadow", "APP_IC_MT9V024", True),
    0x0082A464: ("VDY input block", "APP_VDY", False),
    0x0082C124: ("meas/lane scratch", "APP_LKA_LCA_LDW", False),
    0x0082C230: ("AHB scratch", "APP_AHB", False),
    0x0082C6A4: ("lane-assist bits 78-81 (HS 0x298 b5)", "APP_LKA_LCA_LDW", True),
    0x0082C88C: ("AHB_PUB_OUT (52 B; HS 0x298 b4 source)", "APP_AHB", True),
    0x0082C8B0: ("target range float (b7 = round/2.5)", "APP_AHB", True),
    0x0082C8B4: ("host state qualifier (b6[1:0])", "APP_AHB", True),
    0x0082C8B8: ("target class (b6[3:2])", "APP_AHB", True),
    0x0082C8FC: ("sig 71 value (b4[7])", "APP_AHB", True),
    0x0082C900: ("sig 71 valid flag 0/1/3", "APP_AHB", True),
    0x0082CAB8: ("signal 72 (b3[2:1])", "APP_AHB", True),
    0x0082C938: ("sys_mode", "APP_SYSTEM_MAIN", True),
    0x0082D040: ("lane detection output (0x8C B)", "APP_LKA_LCA_LDW", True),
    0x0082D0CC: ("cam alignment (0x82D0D0/0x82D0E4, DID 41BB)", "APP_VDY", True),
    0x0082D3A8: ("TSR result table (0x36C B, 8 x 0x6C recs)", "APP_TSR", True),
    0x0082F688: ("BSS end", "APP_SYSTEM_MAIN", True),
    0x0082FEE0: ("boot RAM top", "APP_SYSTEM_MAIN", True),
    # UDS RAM state anchors (m32r_uds_tables.json metadata; also in RAM_SYMBOLS so the
    # export_ghidra_a2l cross-check resolves them to 0 unresolved UDS anchors)
    0x00808E84: ("UDS session/state RAM byte", "VECTOR_UDS_DCM_DEM_NVM", True),
    0x00808EE6: ("UDS CANdesc shared RX/TX buffer (160 B ..0x808F85)", "VECTOR_UDS_DCM_DEM_NVM", True),
    0x00808F8C: ("UDS NRC RAM byte", "VECTOR_UDS_DCM_DEM_NVM", True),
}


def is_meaningful_string(sb):
    """Heuristic filter for curated strings: >=6 chars, mostly clean alnum/punct,
    at least 3 letters, no obvious binary-noise punctuation."""
    if len(sb) < 6:
        return False
    if re.search(rb"[?&\\^`|{}<>[\]]", sb):
        return False
    if sum(1 for c in sb if chr(c).isalnum() or chr(c) in "._+/#@:- ") < len(sb) * 0.9:
        return False
    return len(re.findall(rb"[A-Za-z]", sb)) >= 3


def classify_value(v):
    """Classify a hex operand value as flash/cal/ram/periph."""
    if FLASH_BASE <= v < FLASH_END:
        return "flash"
    if CAL_BASE <= v < CAL_END:
        return "cal"
    if RAM_BASE <= v < RAM_END:
        return "ram"
    if v == HPI_WINDOW or 0x00100000 <= v <= 0x001FFFFF:
        return "periph"
    return None


def main():
    json_added = harvest_json_anchors()
    # ---------------- load inputs ----------------
    bin_data = BIN_PATH.read_bytes()
    assert len(bin_data) % 4 == 0
    n_words = len(bin_data) // 4

    insns = []          # (addr, text)
    addr2idx = {}
    bad = 0
    with LST_PATH.open("r", encoding="utf-8", errors="replace") as fh:
        for i, line in enumerate(fh):
            line = line.rstrip("\r\n")
            if not line:
                continue
            m = LINE_RE.match(line)
            if not m:
                bad += 1
                continue
            addr = int(m.group(1), 16)
            if addr != FLASH_BASE + 4 * i:
                # tolerate gaps: fall back to sequential assignment
                addr = FLASH_BASE + 4 * len(insns)
            addr2idx[addr] = len(insns)
            insns.append((addr, m.group(3)))
    if bad:
        print(f"warning: {bad} lst lines did not match the expected format", file=sys.stderr)
    assert len(insns) == n_words, f"lst/bin mismatch: {len(insns)} insns vs {n_words} words"

    # strings in the raw image: (addr, bytes)
    strings = [(FLASH_BASE + m.start(), m.group()) for m in STR_RE.finditer(bin_data)]

    # AG_strings.txt (file offsets) -> addr
    doc_strings = []
    if STR_PATH.exists():
        for line in STR_PATH.read_text(encoding="utf-8", errors="replace").splitlines():
            parts = line.split(None, 1)
            if len(parts) == 2 and re.fullmatch(r"[0-9A-Fa-f]+", parts[0]):
                doc_strings.append((FLASH_BASE + int(parts[0], 16), parts[1].strip().encode("ascii", "replace")))

    # ---------------- pass 1: per-instruction features ----------------
    call_edges = defaultdict(set)       # caller addr -> {callee addr}
    bl_targets = set()
    rets = set()
    indirect = set()
    pushes = set()
    add3neg = set()
    bra_targets = {}                    # addr -> target (unconditional)
    refs = []                           # per insn: list of (kind, value)
    for addr, text in insns:
        for m in CALL_RE.finditer(text):
            t = int(m.group(1), 16)
            if FLASH_BASE <= t < FLASH_END:
                call_edges[addr].add(t)
                bl_targets.add(t)
        if JL_RE.search(text):
            mm = JL_RE.search(text)
            (rets if mm.group(1) == "lr" else indirect).add(addr)
        if JMP_RE.search(text):
            mm = JMP_RE.search(text)
            (rets if mm.group(1) == "lr" else indirect).add(addr)
        if PUSH_RE.search(text):
            pushes.add(addr)
        if ADD3NEG_RE.search(text):
            add3neg.add(addr)
        bm = BRA_RE.search(text)
        if bm:
            bra_targets[addr] = int(bm.group(1), 16)
        rr = []
        for m in HEX_RE.finditer(text):
            v = int(m.group(1), 16)
            k = classify_value(v)
            if k:
                rr.append((k, v))
        refs.append(rr)

    def prologue_at(a):
        idx = addr2idx.get(a)
        if idx is None:
            return False
        t = insns[idx][1]
        return bool(PUSH_RE.search(t) or ADD3NEG_RE.search(t))

    # ---------------- pass 2: function entries ----------------
    entries = set(bl_targets)
    # CPU vector slots in the header (skip self-loops / 0xFF filler words)
    for a, t in bra_targets.items():
        if FLASH_BASE <= a < 0x00010400 and FLASH_BASE <= t < FLASH_END:
            if t == a:
                continue
            off = a - FLASH_BASE
            if bin_data[off:off + 4] == b"\xff\xff\xff\xff":
                continue
            entries.add(t)
    # anchors that behave like entries (skip anchors sitting in erased 0xFF flash,
    # e.g. the Tier-0 patch stub 0x1013C which does not exist in the stock image)
    for a in ANCHORS:
        if bin_data[a - FLASH_BASE:a - FLASH_BASE + 4] == b"\xff\xff\xff\xff":
            continue
        if a in bl_targets or prologue_at(a) or (FLASH_BASE <= a < 0x00010400):
            entries.add(a)
    # Wave 1: verified function entries reached through tables/pointers (no bl target / prologue)
    forced, forced_site = 0, []
    for a in sorted(FORCE_ENTRIES):
        if a in entries:
            continue
        if a % 4 or a not in addr2idx or not (0x00010228 <= a < LOADER_START):
            forced_site.append(a)
            continue
        if bin_data[a - FLASH_BASE:a - FLASH_BASE + 4] == b"\xff\xff\xff\xff":
            forced_site.append(a)
            continue
        if any(lo < a < hi for lo, hi in PROTECTED_RANGES):
            forced_site.append(a)
            continue
        entries.add(a)
        forced += 1
    # prologue starts after a return / unconditional branch / tail call
    for a in pushes | add3neg:
        if a in entries:
            continue
        p = a - 4
        if p in rets or p in bra_targets or p in indirect or p not in addr2idx:
            entries.add(a)
    # pointer-table targets: aligned u32 in flash, outside current ranges, with a prologue
    for _ in range(2):
        es = sorted(entries)
        ends = es[1:] + [FLASH_END]
        for off in range(0, len(bin_data) - 3, 4):
            w = int.from_bytes(bin_data[off:off + 4], "big")
            if not (FLASH_BASE <= w < FLASH_END):
                continue
            a = FLASH_BASE + off
            i = bisect_right(es, w) - 1
            if i >= 0 and es[i] <= w < ends[i]:
                continue  # inside an already-known function
            if prologue_at(w) or w in bl_targets:
                entries.add(w)
    entries = sorted(entries)
    ends = entries[1:] + [FLASH_END]

    # ---------------- pass 3: per-function stats ----------------
    funcs = {}
    for i, start in enumerate(entries):
        end = ends[i]
        lo = addr2idx[start]
        hi = len(insns) if end == FLASH_END else addr2idx.get(end, len(insns))
        callees = set()
        n_ind = n_ret = 0
        flash_refs, ram_refs, cal_refs, periph_refs = set(), set(), set(), set()
        for j in range(lo, hi):
            a, text = insns[j]
            callees.update(call_edges.get(a, ()))
            if a in indirect:
                n_ind += 1
            if a in rets:
                n_ret += 1
            for k, v in refs[j]:
                if k == "flash":
                    flash_refs.add(v)
                elif k == "ram":
                    ram_refs.add(v)
                elif k == "cal":
                    cal_refs.add(v)
                else:
                    periph_refs.add(v)
        fstrings = [(sa, sb) for sa, sb in strings if start <= sa < end]
        funcs[start] = dict(addr=start, end=end, size=end - start, lo=lo, hi=hi,
                            callees=callees, n_indirect=n_ind, n_ret=n_ret,
                            flash_refs=flash_refs, ram_refs=ram_refs,
                            cal_refs=cal_refs, periph_refs=periph_refs,
                            strings=fstrings)
    callers = defaultdict(set)
    for f, d in funcs.items():
        for c in d["callees"]:
            callers[c].add(f)

    # ---------------- pass 4: classification ----------------
    data_names = {}
    for s, e, name, layer, ver, note in DATA_ANCHORS:
        for a in range(s, e, 4):
            data_names[a] = name

    def in_data_anchor(a):
        return data_names.get((a // 4) * 4)

    # address clusters over all entries: a new cluster starts when consecutive
    # entries are more than 0x800 apart (i.e. across a data/rodata island);
    # clusters are labelled by the VERIFIED anchors inside them
    clusters = []
    cur = []
    prev = None
    for a in entries:
        if cur and prev is not None and a - prev > 0x800:
            clusters.append(cur)
            cur = []
        cur.append(a)
        prev = a
    if cur:
        clusters.append(cur)
    cluster_of = {}
    cluster_anchors = {}
    for ci, cl in enumerate(clusters):
        cluster_of.update({a: ci for a in cl})
        cluster_anchors[ci] = [(a, ANCHORS[a][1], ANCHORS[a][2]) for a in cl if a in ANCHORS]

    def nearest_anchor_label(a, max_dist=0x4000):
        ci = cluster_of.get(a)
        if ci is None:
            return None
        best = None
        for aa, layer, sub in cluster_anchors.get(ci, ()):
            dist = abs(aa - a)
            if best is None or dist < best[0]:
                best = (dist, layer, sub)
        if best and best[0] <= max_dist:
            return best[1], best[2]
        return None

    for a, d in funcs.items():
        if a in ANCHORS:
            name, layer, sub, note = ANCHORS[a]
            conf = "VERIFIED"
        elif LOADER_START <= a < LOADER_END:
            name, layer, sub, conf = f"dsp_loader_{a:08X}", "APP_HPI_DSP_BOOT", "DSP_STAGE1_LOADER", "INFERRED"
            note = "inside verified DSP Stage-1 loader region 0xEC40C..0xF4E17"
        elif FLASH_BASE <= a < 0x00010228:
            name, layer, sub, conf = f"boot_hdr_{a:08X}", "RTOS_OSEK", "BOOT_HEADER", "INFERRED"
            note = "boot header / vector area"
        else:
            near = nearest_anchor_label(a)
            if near:
                layer, sub = near
                note = "proximity to verified anchor in same cluster (<=0x4000)"
            else:
                layer, sub, note = "UNKNOWN", "AUTO_CLUSTER", ""
            name, conf = f"sub_{a:08X}", "AUTO_CLUSTER"
        d.update(name=name, layer=layer, subsystem=sub, confidence=conf, note=note)

    # leaf math-helper heuristic for still-UNKNOWN functions (before propagation,
    # so leaves keep their label)
    for a, d in funcs.items():
        if d["layer"] != "UNKNOWN":
            continue
        if (d["size"] <= 0x18 and not d["callees"] and d["n_indirect"] == 0
                and not any(MEM_RE.search(insns[j][1]) for j in range(d["lo"], d["hi"]))):
            d["layer"], d["subsystem"], d["confidence"] = "CRT_MATH_LIB", "MATH_LEAF", "INFERRED"
            d["note"] = "leaf helper: <=6 insns, no calls, no memory access"

    # one-hop call-graph propagation from VERIFIED anchors / loader region only:
    # still-UNKNOWN functions adopt the majority layer of their seeded neighbours
    def is_seed(d):
        return d["confidence"] == "VERIFIED" or (LOADER_START <= d["addr"] < LOADER_END)
    changed = 0
    for a, d in funcs.items():
        if d["layer"] != "UNKNOWN":
            continue
        neigh = [funcs[c] for c in d["callees"] if c in funcs]
        neigh += [funcs[c] for c in callers.get(a, ()) if c in funcs]
        labs = [n for n in neigh if is_seed(n)]
        if not labs:
            continue
        lc = Counter(n["layer"] for n in labs)
        layer, n = lc.most_common(1)[0]
        if n * 2 < len(labs):
            continue
        sc = Counter(x["subsystem"] for x in labs if x["layer"] == layer)
        d["layer"], d["subsystem"] = layer, sc.most_common(1)[0][0]
        d["note"] = (d["note"] + "; " if d["note"] else "") + f"label propagated from {layer} verified neighbours"
        changed += 1

    # attach documented mid-function sites as notes
    for a, (nm, layer, sub, note) in ANCHORS.items():
        if a in funcs:
            continue
        i = bisect_right(entries, a) - 1
        if 0 <= i < len(entries) and entries[i] <= a < ends[i]:
            d = funcs[entries[i]]
            d["note"] = (d["note"] + "; " if d["note"] else "") + f"site {nm} @{a:08X} ({note})"

    # ---------------- code-area block classification (0x100 blocks) ----------------
    BLOCK = 0x100
    fn_starts = set(entries)
    block_kinds = []
    for s in range(0x00010228, TAIL_START, BLOCK):
        e = min(s + BLOCK, TAIL_START)
        seg = bin_data[s - FLASH_BASE:e - FLASH_BASE]
        if set(seg) == {0xFF}:
            kind = "free (0xFF)"
        else:
            n_ptr = sum(1 for off in range(0, len(seg) - 3, 4)
                        if FLASH_BASE <= int.from_bytes(seg[off:off + 4], "big") < FLASH_END
                        or RAM_BASE <= int.from_bytes(seg[off:off + 4], "big") < RAM_END)
            n_str = sum(1 for sa, sb in strings if s <= sa < e and len(sb) >= 8)
            has_fn = any(s <= x < e for x in fn_starts)
            if n_str >= 2:
                kind = "rodata: strings"
            elif not has_fn and n_ptr * 4 >= len(seg) * 0.5:
                kind = "const/pointer table"
            elif has_fn:
                kind = "code"
            else:
                kind = "data/const"
        block_kinds.append((s, e, kind))
    block_starts = [b[0] for b in block_kinds]

    def spans_tables(a, e):
        i = bisect_right(block_starts, a) - 1
        if i < 0:
            i = 0
        while i < len(block_kinds) and block_kinds[i][0] < e:
            if block_kinds[i][2] in ("const/pointer table", "rodata: strings", "free (0xFF)"):
                return True
            i += 1
        return False

    # ---------------- notes ----------------
    for a, d in funcs.items():
        parts = []
        if d["note"]:
            parts.append(d["note"])
        if spans_tables(a, d["end"]):
            parts.append("range spans rodata/table/free blocks")
        if d["n_indirect"]:
            parts.append(f"indirect_call x{d['n_indirect']}")
        if d["n_ret"] == 0 and d["callees"]:
            parts.append("no direct ret (tail-call?)")
        dn = sorted({in_data_anchor(r) for r in d["flash_refs"] if in_data_anchor(r)} - {None})
        if dn:
            parts.append("refs table: " + ", ".join(dn[:3]))
        if d["cal_refs"]:
            parts.append(f"cal flash refs {len(d['cal_refs'])}")
        if d["periph_refs"]:
            parts.append("HPI 0x100000" if any(p == HPI_WINDOW for p in d["periph_refs"]) else f"periph refs {len(d['periph_refs'])}")
        ram_top = sorted(d["ram_refs"])[:3]
        if ram_top:
            parts.append("ram: " + ",".join(f"0x{v:08X}" for v in ram_top))
        strs = [sb.decode("ascii", "replace") for sa, sb in doc_strings
                if d["addr"] <= sa < d["end"] and is_meaningful_string(sb)][:2]
        if strs:
            parts.append("str: " + " | ".join(s[:40] for s in strs))
        d["notes"] = "; ".join(parts)

    # ---------------- write TSV ----------------
    OUT_TSV.parent.mkdir(parents=True, exist_ok=True)
    rows = sorted(funcs.values(), key=lambda d: d["addr"])
    seen_names = Counter(d["name"] for d in rows) + Counter(r[2] for r in RAM_SYMBOLS)
    for d in rows:
        if seen_names[d["name"]] > 1:
            d["name"] = f"{d['name']}_{d['addr']:08X}"
    assert len({d["name"] for d in rows}) == len(rows), "symbol names must be unique"
    with OUT_TSV.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write("addr\tend_addr\tsize\tname\tlayer\tsubsystem\tcallers_count\tcallees_count\tconfidence\tnotes\n")
        for d in rows:
            fh.write("\t".join([
                f"0x{d['addr']:08X}", f"0x{d['end']:08X}", str(d["size"]),
                d["name"], d["layer"], d["subsystem"],
                str(len(callers.get(d["addr"], ()))), str(len(d["callees"])),
                d["confidence"], d["notes"].replace("\t", " "),
            ]) + "\n")

    ram_rows = sorted(RAM_SYMBOLS)
    for i, (a, sz, nm, ly, sb, nt) in enumerate(ram_rows):
        assert RAM_BASE <= a and a + sz <= RAM_END, nm
        assert i == 0 or ram_rows[i - 1][0] + ram_rows[i - 1][1] <= a, f"RAM symbol overlap at {nm}"
    with OUT_TSV.open("a", encoding="utf-8", newline="\n") as fh:
        for a, sz, nm, ly, sb, nt in ram_rows:
            fh.write("\t".join([f"0x{a:08X}", f"0x{a + sz:08X}", str(sz), nm, ly, sb, "0", "0", "VERIFIED", nt]) + "\n")

    # ---------------- validation ----------------
    assert len(rows) > 500, "too few functions detected"
    addrs = [d["addr"] for d in rows]
    assert addrs == sorted(addrs) and len(set(addrs)) == len(addrs)
    assert all(FLASH_BASE <= a < FLASH_END for a in addrs)
    covered = sum(d["size"] for d in rows)
    assert 0 < covered <= FLASH_END - FLASH_BASE

    # ---------------- write summary MD ----------------
    write_summary(rows, funcs, callers, bin_data, strings, doc_strings, covered, block_kinds)

    # ---------------- stdout ----------------
    by_layer = Counter(d["layer"] for d in rows)
    by_conf = Counter(d["confidence"] for d in rows)
    print(f"OK: {len(rows)} functions, {covered} / {FLASH_END - FLASH_BASE} flash bytes covered "
          f"({100.0 * covered / (FLASH_END - FLASH_BASE):.1f}%)")
    print("by layer:", dict(by_layer.most_common()))
    print("by confidence:", dict(by_conf.most_common()))
    print(f"address clusters: {len(clusters)}, one-hop propagated: {changed}")
    print(f"wave1: {len(ANCHORS)} anchors ({_ORIG_ANCHOR_COUNT} original, {json_added} from JSON), "
          f"{forced} forced entries, {len(forced_site)} kept as mid-function sites, {len(RAM_SYMBOLS)} RAM symbols")
    print(f"wrote {OUT_TSV}")
    print(f"wrote {OUT_MD}")
    return 0


def write_summary(rows, funcs, callers, bin_data, strings, doc_strings, covered, block_kinds):
    by_layer = Counter(d["layer"] for d in rows)
    by_sub = Counter(d["subsystem"] for d in rows)
    by_conf = Counter(d["confidence"] for d in rows)
    hubs = sorted(rows, key=lambda d: (-len(callers.get(d["addr"], ())), -d["size"]))[:25]
    # table-referenced entries (in flash pointer words but not bl targets) - recompute
    blt = set()
    for d in rows:
        blt |= d["callees"]
    ptr_entries = [d for d in rows if d["addr"] not in blt and d["confidence"] != "VERIFIED"]

    # merge the pre-classified 0x100-byte blocks into regions
    data_regions = []
    for s, e, k in block_kinds:
        if data_regions and data_regions[-1][2] == k and data_regions[-1][1] == s:
            data_regions[-1] = (data_regions[-1][0], e, k)
        else:
            data_regions.append((s, e, k))

    # RAM map
    ram_owner = defaultdict(Counter)
    for d in rows:
        for v in d["ram_refs"]:
            ram_owner[(v // 0x40) * 0x40][d["subsystem"]] += 1
    ram_blocks = []
    for base in sorted(ram_owner):
        ram_blocks.append((base, base + 0x40, ram_owner[base].most_common(1)[0][0], sum(ram_owner[base].values())))
    # merge adjacent 0x40 blocks
    merged = []
    for b in ram_blocks:
        if merged and b[0] - merged[-1][1] <= 0x40:
            merged[-1] = (merged[-1][0], b[1], b[2], merged[-1][3] + b[3])
        else:
            merged.append(b)

    L = []
    A = L.append
    A("# M32R host firmware symbol table & call-graph summary — F1FT-14F397-AG")
    A("")
    A(f"Image: `F1FT-14F397-AG.block00.0x00010000.bin` ({len(bin_data)} B), flash `0x{FLASH_BASE:08X}..0x{FLASH_END - 1:08X}` "
      "(Renesas M32192, big-endian, Continental CSF2F0 / Focus Mk3.5 IPMA, ECU 0x706, SW 4.93.06).")
    A("")
    A("Generated reproducibly by `python -B tools/re/build_m32r_symbols.py` from "
      "`tools/dsp_work/WS5/host.lst` (234,382 words = whole image, addr = 0x10000 + 4*line), the raw `.bin`, "
      "`AG_strings.txt` and the VERIFIED anchors in `docs/architecture/*.md`, `docs/m32r/*.md`, `docs/dsp/WS5_m32r_consumers_canny.md`. "
      "Companion table: [m32r_symbols.tsv](m32r_symbols.tsv).")
    A("")
    A("Confidence labels: `[VERIFIED]` = byte-exact anchor proven in docs/emulator; `[INFERRED]` = range/heuristic; "
      "`AUTO_CLUSTER` = address-cluster inference (hypothesis).")
    A("")
    A("## 1. Flash address map `0x00010000..0x000F4E37`")
    A("")
    A("| range | size | content | label |")
    A("|---|---|---|---|")
    for s, e, name, layer, ver, note in DATA_ANCHORS:
        A(f"| `0x{s:08X}..0x{e - 1:08X}` | {e - s} | {name} ({layer}) {('— ' + note) if note else ''} | {'[VERIFIED]' if ver else '[HYPOTHESIS]'} |")
    A(f"| `0x00010228..0x{LOADER_START - 1:08X}` | {LOADER_START - 0x10228} | application code + rodata (see clusters below) | mixed |")
    n_code = sum(1 for d in rows if d["addr"] < LOADER_START)
    A("")
    A(f"Application code+rodata occupies `0x00010228..0x{LOADER_START - 1:08X}` with **{n_code}** detected function entries.")
    A("")
    A("### 1.1 Code-area region map (0x100-byte blocks, merged; kind = dominant content)")
    A("")
    kind_tot = Counter()
    kind_bytes = Counter()
    for s, e, k in data_regions:
        kind_tot[k] += 1
        kind_bytes[k] += e - s
    A("")
    A("Region kind totals: " + ", ".join(f"{k}: {kind_tot[k]} regions / {kind_bytes[k]} B" for k in sorted(kind_tot)))
    A("")
    A("| range | size | kind |")
    A("|---|---|---|")
    big = [r for r in data_regions if r[1] - r[0] >= 0x400]
    for s, e, kind in sorted(big)[:60]:
        A(f"| `0x{s:08X}..0x{e - 1:08X}` | {e - s} | {kind} |")
    A(f"| ... | | {len(big)} regions >= 0x400 B listed (of {len(data_regions)} merged regions) |")
    A("")
    notable = [(sa, sb) for sa, sb in doc_strings
               if sa < LOADER_START and is_meaningful_string(sb)]
    A("### 1.2 Notable rodata strings (from `AG_strings.txt`, file offset + 0x10000, noise-filtered)")
    A("")
    for sa, sb in notable[:40]:
        s_txt = sb.decode("ascii", "replace")
        A(f"- `0x{sa:08X}`  `{s_txt}`")
    A("")
    A("## 2. RAM map `0x00800000..0x0083FFFF` (referenced addresses, grouped in 0x40 B blocks)")
    A("")
    A("On-chip window: `0x00802010..0x00802028` = M32192 DRI peripheral regs [VERIFIED]; data RAM starts ~`0x00807xxx`. "
      "`0x0082F688` = BSS end, `0x0082FEE0` = boot RAM top [VERIFIED]. HPI window to DSP = `0x00100000` (peripheral, not RAM).")
    A("")
    A("| range | approx size | owner subsystem (majority of referencing functions) | refs |")
    A("|---|---|---|---|")
    for s, e, sub, n in merged:
        if e - s < 0x20:
            continue
        anchor = next((v for a, v in RAM_ANCHORS.items() if s <= a < e), None)
        label = f"{anchor[0]} — {anchor[1]} {'[VERIFIED]' if anchor[2] else '[HYPOTHESIS]'}" if anchor else sub
        A(f"| `0x{s:08X}..0x{e - 1:08X}` | {e - s} | {label} | {n} |")
    A("")
    A("### 2.1 Verified RAM anchors")
    A("")
    A("| addr | name | subsystem |")
    A("|---|---|---|")
    for a in sorted(RAM_ANCHORS):
        nm, sub, ver = RAM_ANCHORS[a]
        A(f"| `0x{a:08X}` | {nm} | {sub} {'[VERIFIED]' if ver else '[HYPOTHESIS]'} |")
    A("")
    A("## 3. Quantitative coverage")
    A("")
    A(f"- Functions detected: **{len(rows)}** (bl-target entries + prologue entries + vector/pointer-table entries + anchors)")
    A(f"- Flash bytes inside function ranges: **{covered} / {FLASH_END - FLASH_BASE}** ({100.0 * covered / (FLASH_END - FLASH_BASE):.1f}% of image)")
    A(f"- Direct call edges (bl/bl.s): **{sum(len(d['callees']) for d in rows)}**; functions with indirect calls (`jl rX`): "
      f"**{sum(1 for d in rows if d['n_indirect'])}**")
    A(f"- Entries referenced only via pointer/dispatch tables (not bl targets): **{len(ptr_entries)}** [HYPOTHESIS entry points]")
    A(f"- Confidence: " + ", ".join(f"{k}={v}" for k, v in by_conf.most_common()))
    A("")
    A("### 3.1 By layer")
    A("")
    A("| layer | functions | bytes |")
    A("|---|---|---|")
    for layer, n in by_layer.most_common():
        b = sum(d["size"] for d in rows if d["layer"] == layer)
        A(f"| {layer} | {n} | {b} |")
    A("")
    A("### 3.2 By subsystem (top 30)")
    A("")
    A("| subsystem | functions | bytes |")
    A("|---|---|---|")
    for sub, n in by_sub.most_common(30):
        b = sum(d["size"] for d in rows if d["subsystem"] == sub)
        A(f"| {sub} | {n} | {b} |")
    A("")
    A("## 4. Hub functions (top 25 by in-degree)")
    A("")
    A("| addr | name | layer | subsystem | callers | callees | size | confidence |")
    A("|---|---|---|---|---|---|---|---|")
    for d in hubs:
        A(f"| `0x{d['addr']:08X}` | {d['name']} | {d['layer']} | {d['subsystem']} | {len(callers.get(d['addr'], ()))} | {len(d['callees'])} | {d['size']} | {d['confidence']} |")
    A("")
    A("### 4.1 Largest detected functions (may span embedded literal pools / small tables)")
    A("")
    A("| addr | end | size | name | layer | confidence |")
    A("|---|---|---|---|---|---|")
    for d in sorted(rows, key=lambda x: -x["size"])[:15]:
        A(f"| `0x{d['addr']:08X}` | `0x{d['end']:08X}` | {d['size']} | {d['name']} | {d['layer']} | {d['confidence']} |")
    A("")
    A("## 5. Vector / dispatch / task entry points")
    A("")
    A("- CPU vector table `0x10000..0x10093` [VERIFIED]: reset `0x10000 -> 0xAB750`; slots `0x10/0x20/0x30 -> 0x8C5B0/0xA944C/0xA9458`; "
      "IRQ slots `0x40..0x7C -> 0xA7620..0xA76D4` (16 handlers); `0x80 -> 0xD24FC`, `0x90 -> 0xD2880`.")
    A("- Vector CAN COM config `0xD5058` [VERIFIED] (RAM ptr `[0x807E74]`); TX chain `Com_TriggerTransmit 0x2A08C -> Com_TxTransmit 0x28DF4 -> "
      "callout 0x24650 -> 0x250D0 (HS 0x298 builder, hook `0x2548C`) -> bit-pack `0x285F8` -> `0x807C44`; HW memcpy via `0x39BB8` under IRQ lock `0x39C40`.")
    A("- UDS/DCM/DEM/NVM: service dispatch table `0xD9FA8..0xDA207`, DID table `0xDA238..0xDA5D8` (16 B rows, `jl r0` @`0x38090`) [VERIFIED]; "
      "0x35/0x36/0x37 handlers `0x32E40/0x32E50/0x32E98`; NVM cal loader `0xAD110` (provider table `0xD4574` idx 0x2B).")
    A("- OSEK/RTOS: reset `0xAB750`, exception/IRQ handlers above, IRQ lock/unlock `0x39C40/0x39C74`, dead OSEK lib fn `0x8BFF8..0x8C17F` (patch cave).")
    A("- DSP boot/HPI: Stage-1 loader `0xEC40C..0xF4E17` [VERIFIED region], HPI read `0x4F3EC`, HPI window `0x100000`, 0x2010 producer `0xB0E74`.")
    A("- Task/scheduler entries are reached via OS tables in rodata; the pointer-table scan marks them as AUTO_CLUSTER entries "
      "(see `layer=RTOS_OSEK` rows and `callers_count==0` rows in the TSV).")
    A("")
    A("## 6. Key discoveries encoded in the symbol table")
    A("")
    A("- `0x250D0` COM 0x298 TX builder contains the Tier-0 hook site `0x2548C` (patched to `0x1013C`); bytes `b0[1:0]:b1` are 100% free in stock. [VERIFIED]")
    A("- Cal loader chain `0x15D94 -> 0xAA110` (bounds), consumer chain `0xB36C0 -> 0xB5AD8 -> 0xAD7FC -> 0xAD1B4`; JAMCRC L1 `0xA8C2C/0xA8B30`, L2 `0xAD8E4..0xAD910`. [VERIFIED]")
    A("- Integrity: EXE CRC-32C tail `0x46C3AE4E` @`0xF4E30` checked at runtime by `0x840A4..0x840B4`; BootNfo CRC32 `0x0CBC60C1` @`0x10224`. [VERIFIED]")
    A("- AHB DRI pipeline `0x72B60 -> 0x73828 / 0x72BB8 -> 0x742D4 -> 0x7638C -> 0x75428 -> tracker 0x8050A0` (nodes `0x811260`, 200 x 0xA0 B); "
      "class select `0x6D754/0x6DB34..0x6DB9C`; 3D projection `0x20F14`; AHB request `0x6C754` -> HS 0x298 `b4`. [VERIFIED]")
    A("- Free flash: exactly `0x1013C..0x101FF` (196 B, all 0xFF) — only free area before the tail. [VERIFIED]")
    A("")
    OUT_MD.parent.mkdir(parents=True, exist_ok=True)
    OUT_MD.write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
