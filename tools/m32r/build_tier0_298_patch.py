#!/usr/bin/env python3
"""
Reproducible builder for the Focus Mk3.5 IPMA (F1FT-14F397-AG) Tier 0 HS 0x298 Hook.

Assembles the M32R + M32192 FPU hook stub cleanly from source (two-pass assembler),
verifies stock firmware bytes, checks ZERO address overlap with the Raw Frame Grabber
patch, emits:
  - firmware/patched/m32r_exe/patches/exe_298_hook_tier0.patch
  - firmware/patched/m32r_exe/patches/exe_tier0_plus_framegrabber.patch
and (unless --no-reseal is passed) invokes m32r_emu reseal-exe + verify-exe to
regenerate and verify:
  - firmware/patched/m32r_exe/F1FT-14F397-AG_298HOOK_TIER0.VBF
  - firmware/patched/m32r_exe/F1FT-14F397-AG_TIER0_FRAMEGRABBER.VBF
  - firmware/patched/m32r_exe/F1FT-14F397-AG_FRAMEGRABBER.VBF (verified untouched, 4/4 PASS)

Disassembly-proven architecture (F1FT-14F397-AG):
  - Hook point: 0x0002548C (epilogue of 0x000250D0, HS 0x298 COM TX builder,
    invoked by COM TX callout 0x00024650 registered at 0x000D4F24[1] for TX PDU 0).
    Replaces `2EEF 28EF` (`ld lr,@sp+ -> ld r8,@sp+`) with `bl.l 0x0001013C`.
  - Free flash cave: 0x0001013C..0x000101FF (196 bytes of 0xFF before BootNfo @ 0x10200).
  - Target selection (ZERO pointer dereferences!):
      0x000250D0 snapshots [0x82C938] (sys_mode) at @(0xB0,sp) via 0x000B0314 and
      0x0082C88C..0x0082C8BF (AHB_PUB_OUT, 52 B) at sp+0x60..sp+0x93 via 0x000AF9A4:
        @(0xB0,sp) == 1  (sys_mode active)
        @(0x90,sp) == 1  (AHB_PUB_OUT.valid == 1, [0x82C8BC])
        @(0x88,sp) == 2  (AHB_PUB_OUT.state == 2 active target, [0x82C8B4])
        @(0x8C,sp) <  3  (AHB_PUB_OUT.class in {0=C3, 1=C1, 2=C2}, [0x82C8B8])
      Static 36-byte (0x24) AHB selected-target structs populated by 0x0006DB0C/0x0006D4FC:
        cls=0 (Class 3 other)     -> 0x0080CC7C (node_ptr @+0x00, y_px s32 @+0x08)
        cls=1 (Class 1 preceding) -> 0x0080CC58 (node_ptr @+0x00, y_px s32 @+0x08)
        cls=2 (Class 2 oncoming)  -> 0x0080CC34 (node_ptr @+0x00, y_px s32 @+0x08)
      Formula: struct_addr = 0x0080CC7C - cls * 36.
      node_ptr is tested != 0 ONLY and NEVER dereferenced (eliminating M32R Address Error).
  - Vertical elevation angle (M32192 hardware FPU):
      fy        = f32[0x0080E398] (0x80E268+0x130, ~1167.0 px)
      v_horizon = f32[0x0080CDC8] (pitch/roll/yaw-compensated horizon row from 0x0006BB40)
      Both validated finite & > 0.0f via quiet `fcmp` == +1 (rejects <= 0 and NaN).
      alpha_deg = ((v_horizon - itof(y_px)) / fy) * (180 / pi)
      q = clamp(trunc(alpha_deg * 100.0 + 512.5), 1, 1022)
        (5729.578125f = 0x45B30CA0, 512.5f = 0x44002000)
      Fallback (no active target / uncalibrated / NaN): q = 512 (0.00 deg, NEVER 0 so
      HCM stays in Stage 2 and preserves oncoming hold & dark empty_boost).
  - Real 0x298 TX PDU buffer (0x00807C44..0x00807C4B, TX PDU 0 @ 0x807B9C + 0xA8):
      b0:b1 (0x00807C44, BE16): read-modify-write `(old & 0xFC00) | q` (preserves b0[7:2]).
      b2    (0x00807C46, u8)  : `b2[7:6] = 0`, `b2[5:0] = min(u32[0x0080C8C0] >> 10, 63)`
                                (unsigned saturation prevents daylight modulo-64 wraparound).
      b3..b7 (0x00807C47..0x00807C4B): untouched (factory sig 70..81 intact).
"""

from __future__ import annotations

import argparse
import re
import struct
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Union

ROOT = Path(__file__).resolve().parents[2]
STOCK_EXE_BIN = ROOT / "firmware" / "stock" / "extracted" / "F1FT-14F397-AG.block00.0x00010000.bin"
STOCK_EXE_VBF = ROOT / "firmware" / "stock" / "F1FT-14F397-AG.VBF"
EXE_OUT_DIR = ROOT / "firmware" / "patched" / "m32r_exe"
EXE_PATCHES_DIR = EXE_OUT_DIR / "patches"
FG_PATCH = EXE_PATCHES_DIR / "exe_raw_frame_grabber.patch"
OUT_TIER0 = EXE_PATCHES_DIR / "exe_298_hook_tier0.patch"
OUT_COMBINED = EXE_PATCHES_DIR / "exe_tier0_plus_framegrabber.patch"
OUT_TIER0_VBF = EXE_OUT_DIR / "F1FT-14F397-AG_298HOOK_TIER0.VBF"
OUT_COMBINED_VBF = EXE_OUT_DIR / "F1FT-14F397-AG_TIER0_FRAMEGRABBER.VBF"
FG_ONLY_VBF = EXE_OUT_DIR / "F1FT-14F397-AG_FRAMEGRABBER.VBF"
M32R_EMU_EXE = ROOT / "emulator" / "m32r_emu" / "target" / "release" / "m32r_emu.exe"

FLASH_BASE = 0x00010000
HOOK_ADDR = 0x0002548C
STUB_START = 0x0001013C
STUB_END = 0x00010200  # BootNfo starts at 0x00010200
STUB_BUDGET = STUB_END - STUB_START  # 196 bytes (49 words)

# Register constants
R0, R1, R2, R3, R4, R5, R6, R7 = range(8)
R8, R9, R10, R11, R12, FP, LR, SP = range(8, 16)

# Proven M32R RAM addresses (F1FT-14F397-AG)
RAM_TX_PDU_298 = 0x00807C44   # Real 0x298 TX PDU buffer (b0..b7; b2 = 0x807C46)
RAM_AMBIENT_LUX = 0x0080C8C0  # u32 ambient light in millilux (0..15,000,000)
RAM_AHB_SEL_C3 = 0x0080CC7C   # Static 36 B target struct base (C3=CC7C, C1=CC58, C2=CC34)
RAM_V_HORIZON = 0x0080CDC8    # f32 calibrated horizon Y row (px) from 0x6BB40
RAM_CAM_FY = 0x0080E398       # f32 camera vertical focal length fy (0x80E268 + 0x130)

# IEEE-754 f32 constants
F32_18000_OVER_PI = 0x45B30CA0  # 5729.578125f == (180.0 / pi) * 100.0
F32_512_POINT_5 = 0x44002000    # 512.5f (offset + nearest-int rounding bias for q >= 0)


# =============================================================================
# 16-bit M32R instruction encoders
# =============================================================================
def nop16() -> int:
    return 0x7000

def mv(dr: int, sr: int) -> int:
    return 0x1080 | (dr << 8) | sr

def sub(dr: int, sr: int) -> int:
    return 0x0020 | (dr << 8) | sr

def or_r(dr: int, sr: int) -> int:
    return 0x00E0 | (dr << 8) | sr

def cmp_r(sr1: int, sr2: int) -> int:
    # C = ((i32)sr1 < (i32)sr2)
    return 0x0040 | (sr1 << 8) | sr2

def mul(dr: int, sr: int) -> int:
    return 0x1060 | (dr << 8) | sr

def ldi8(dr: int, imm: int) -> int:
    assert -128 <= imm <= 127
    return 0x6000 | (dr << 8) | (imm & 0xFF)

def addi(dr: int, imm: int) -> int:
    assert -128 <= imm <= 127
    return 0x4000 | (dr << 8) | (imm & 0xFF)

def srli(dr: int, sh: int) -> int:
    assert 0 <= sh <= 31
    return 0x5000 | (dr << 8) | sh

def ld_ind(dr: int, sr: int) -> int:
    return 0x20C0 | (dr << 8) | sr

def lduh_ind(dr: int, sr: int) -> int:
    return 0x20B0 | (dr << 8) | sr

def ld_postinc(dr: int, sr: int) -> int:
    return 0x20E0 | (dr << 8) | sr

def stb_ind(src: int, addr: int) -> int:
    return 0x2000 | (src << 8) | addr

def sth_ind(src: int, addr: int) -> int:
    return 0x2020 | (src << 8) | addr

def jmp(sr: int) -> int:
    return 0x1FC0 | sr

def bc_s(disp_words: int) -> int:
    assert -128 <= disp_words <= 127
    return 0x7C00 | (disp_words & 0xFF)

def bnc_s(disp_words: int) -> int:
    assert -128 <= disp_words <= 127
    return 0x7D00 | (disp_words & 0xFF)

def bra_s(disp_words: int) -> int:
    assert -128 <= disp_words <= 127
    return 0x7F00 | (disp_words & 0xFF)

def pair(left: int, right: int = 0x7000) -> int:
    """Sequential 32-bit packet: left -> right (bit 15 of right = 0)."""
    assert (left & 0x8000) == 0 and (right & 0x8000) == 0
    return (left << 16) | right


# =============================================================================
# 32-bit M32R & M32192 FPU instruction encoders
# =============================================================================
def ld24(dr: int, uimm24: int) -> int:
    assert 0 <= uimm24 <= 0xFFFFFF
    return 0xE0000000 | (dr << 24) | uimm24

def ldi16(dr: int, simm16: int) -> int:
    assert -32768 <= simm16 <= 32767
    return 0x90F00000 | (dr << 24) | (simm16 & 0xFFFF)

def seth(dr: int, hi16: int) -> int:
    return 0xD0C00000 | (dr << 24) | (hi16 & 0xFFFF)

def or3(dr: int, sr: int, uimm16: int) -> int:
    return 0x80E00000 | (dr << 24) | (sr << 16) | (uimm16 & 0xFFFF)

def and3(dr: int, sr: int, uimm16: int) -> int:
    return 0x80C00000 | (dr << 24) | (sr << 16) | (uimm16 & 0xFFFF)

def add3(dr: int, sr: int, simm16: int) -> int:
    assert -32768 <= simm16 <= 32767
    return 0x80A00000 | (dr << 24) | (sr << 16) | (simm16 & 0xFFFF)

def cmpi(sr: int, simm16: int) -> int:
    # C = ((i32)sr < simm16)
    assert -32768 <= simm16 <= 32767
    return 0x80400000 | (sr << 16) | (simm16 & 0xFFFF)

def cmpui(sr: int, simm16: int) -> int:
    # C = ((u32)sr < (u32)(i32)simm16)
    assert -32768 <= simm16 <= 32767
    return 0x80500000 | (sr << 16) | (simm16 & 0xFFFF)

def ld_disp(dr: int, sr: int, disp16: int) -> int:
    assert -32768 <= disp16 <= 32767
    return 0xA0C00000 | (dr << 24) | (sr << 16) | (disp16 & 0xFFFF)

def bl_l(pc: int, target: int) -> int:
    assert (pc & 3) == 0 and (target & 3) == 0
    disp = (target - pc) >> 2
    assert -0x800000 <= disp <= 0x7FFFFF
    return 0xFE000000 | (disp & 0xFFFFFF)

def bne_w(r1: int, r2: int, disp_words: int) -> int:
    assert -32768 <= disp_words <= 32767
    return 0xB0100000 | (r1 << 24) | (r2 << 16) | (disp_words & 0xFFFF)

def beqz_w(sr: int, disp_words: int) -> int:
    assert -32768 <= disp_words <= 32767
    return 0xB0800000 | (sr << 16) | (disp_words & 0xFFFF)

# M32192 hardware FPU opcodes:
#   31..28=0xD | 27..24=src1 | 23..20=0 | 19..16=src2 | 15..12=op_hi | 11..8=dst | 7..0=op_lo
def fadd(dst: int, src1: int, src2: int) -> int:
    return 0xD0000000 | (src1 << 24) | (src2 << 16) | (dst << 8) | 0x00

def fsub(dst: int, src1: int, src2: int) -> int:
    return 0xD0000000 | (src1 << 24) | (src2 << 16) | (dst << 8) | 0x40

def fmul(dst: int, src1: int, src2: int) -> int:
    return 0xD0001000 | (src1 << 24) | (src2 << 16) | (dst << 8) | 0x00

def fdiv(dst: int, src1: int, src2: int) -> int:
    return 0xD0002000 | (src1 << 24) | (src2 << 16) | (dst << 8) | 0x00

def fcmp(dst: int, src1: int, src2: int) -> int:
    # Quiet IEEE-754 compare: +1 if src1 > src2, 0 if ==, -1 if <, unordered if NaN
    return 0xD0000000 | (src1 << 24) | (src2 << 16) | (dst << 8) | 0xC0

def itof(dst: int, src1: int) -> int:
    return 0xD0004000 | (src1 << 24) | (dst << 8) | 0x00

def ftoi(dst: int, src1: int) -> int:
    return 0xD0004000 | (src1 << 24) | (dst << 8) | 0x80


# =============================================================================
# Two-pass M32R assembler (word-aligned, matching build_framegrabber_patch.py)
# =============================================================================
class Asm:
    def __init__(self, base: int) -> None:
        self.base = base
        self.items: List[Tuple[str, object, str]] = []

    def label(self, name: str) -> None:
        self.items.append(("label", name, ""))

    def word(self, val: int, note: str = "") -> None:
        self.items.append(("word", val & 0xFFFFFFFF, note))

    def bne(self, r1: int, r2: int, target: str, note: str = "") -> None:
        self.items.append(("bne", (r1, r2, target), note))

    def beqz(self, sr: int, target: str, note: str = "") -> None:
        self.items.append(("beqz", (sr, target), note))

    def pair_bnc_left(self, target: str, right16: int, note: str = "") -> None:
        self.items.append(("pair_bnc_left", (target, right16), note))

    def pair_bnc_right(self, left16: int, target: str, note: str = "") -> None:
        self.items.append(("pair_bnc_right", (left16, target), note))

    def pair_bra_right(self, left16: int, target: str, note: str = "") -> None:
        self.items.append(("pair_bra_right", (left16, target), note))

    def assemble(self) -> Tuple[bytes, Dict[str, int], List[Tuple[int, int, str]]]:
        syms: Dict[str, int] = {}
        pc = self.base
        for kind, arg, _ in self.items:
            if kind == "label":
                name = str(arg)
                assert name not in syms, f"duplicate label: {name}"
                syms[name] = pc
            else:
                pc += 4

        out = bytearray()
        listing: List[Tuple[int, int, str]] = []
        pc = self.base
        for kind, arg, note in self.items:
            if kind == "label":
                continue
            if kind == "word":
                w = int(arg)  # type: ignore[arg-type]
            elif kind == "bne":
                r1, r2, tgt = arg  # type: ignore[misc]
                disp = (syms[tgt] - pc) >> 2
                w = bne_w(r1, r2, disp)
            elif kind == "beqz":
                sr, tgt = arg  # type: ignore[misc]
                disp = (syms[tgt] - pc) >> 2
                w = beqz_w(sr, disp)
            elif kind == "pair_bnc_left":
                tgt, right16 = arg  # type: ignore[misc]
                disp = (syms[tgt] - pc) >> 2
                w = pair(bnc_s(disp), right16)
            elif kind == "pair_bnc_right":
                left16, tgt = arg  # type: ignore[misc]
                disp = (syms[tgt] - pc) >> 2
                w = pair(left16, bnc_s(disp))
            elif kind == "pair_bra_right":
                left16, tgt = arg  # type: ignore[misc]
                disp = (syms[tgt] - pc) >> 2
                w = pair(left16, bra_s(disp))
            else:
                raise ValueError(kind)
            out += struct.pack(">I", w)
            listing.append((pc, w, note))
            pc += 4
        return bytes(out), syms, listing


# =============================================================================
# Tier 0 HS 0x298 Stub (0x0001013C..0x000101FF, 49 words = 196 bytes)
# =============================================================================
def build_tier0_stub() -> Tuple[bytes, Dict[str, int], List[Tuple[int, int, str]]]:
    a = Asm(STUB_START)

    # --- 1. Validate active AHB target from 0x000250D0 stack snapshot ---
    # Caller-saved scratch regs only: r0..r6 (r8..r13, sp preserved).
    a.label("tier0_298_stub")
    a.word(pair(ldi8(R0, 1), ldi8(R3, 2)), "ldi8 r0,#1 -> ldi8 r3,#2")
    a.word(ld_disp(R1, SP, 0xB0), "ld r1,@(0xB0,sp)  ; sys_mode ([0x82C938])")
    a.bne(R1, R0, "fallback", "bne r1,r0,fallback  ; require sys_mode == 1")
    a.word(ld_disp(R1, SP, 0x90), "ld r1,@(0x90,sp)  ; AHB_PUB_OUT.valid ([0x82C8BC])")
    a.bne(R1, R0, "fallback", "bne r1,r0,fallback  ; require valid == 1")
    a.word(ld_disp(R1, SP, 0x88), "ld r1,@(0x88,sp)  ; AHB_PUB_OUT.state ([0x82C8B4])")
    a.bne(R1, R3, "fallback", "bne r1,r3,fallback  ; require state == 2 (active target)")
    a.word(ld_disp(R1, SP, 0x8C), "ld r1,@(0x8C,sp)  ; AHB_PUB_OUT.class ([0x82C8B8])")
    a.word(cmpui(R1, 3), "cmpui r1,#3  ; C = (cls < 3) unsigned (0=C3,1=C1,2=C2)")
    a.pair_bnc_left("fallback", ldi8(R4, 0x24), "bnc.s fallback -> ldi8 r4,#0x24")
    a.word(ld24(R5, RAM_AHB_SEL_C3), f"ld24 r5,#0x{RAM_AHB_SEL_C3:06X}  ; Class 3 struct base")
    a.word(pair(mul(R1, R4), sub(R5, R1)), "mul r1,r4 -> sub r5,r1  ; r5 = 0x80CC7C - cls*36")
    a.word(pair(ld_ind(R4, R5), ldi8(R2, 0)), "ld r4,@r5 -> ldi8 r2,#0  ; r4=node_ptr (NO deref), r2=0.0f")
    a.beqz(R4, "fallback", "beqz r4,fallback  ; no selected node -> q=512")

    # --- 2. Load calibrated fy [0x80E398] and v_horizon [0x80CDC8], validate > 0.0f & non-NaN ---
    a.word(ld24(R3, RAM_CAM_FY), f"ld24 r3,#0x{RAM_CAM_FY:06X}  ; &fy")
    a.word(ld24(R6, RAM_V_HORIZON), f"ld24 r6,#0x{RAM_V_HORIZON:06X}  ; &v_horizon")
    a.word(pair(ld_ind(R3, R3), ld_ind(R6, R6)), "ld r3,@r3 -> ld r6,@r6  ; r3=fy, r6=v_horizon")
    a.word(fcmp(R1, R3, R2), "fcmp r1,r3,r2  ; r1 = (fy > 0.0f) ? +1 : <=0/NaN")
    a.bne(R1, R0, "fallback", "bne r1,r0,fallback  ; reject fy <= 0 or NaN")
    a.word(fcmp(R1, R6, R2), "fcmp r1,r6,r2  ; r1 = (v_horizon > 0.0f) ? +1 : <=0/NaN")
    a.bne(R1, R0, "fallback", "bne r1,r0,fallback  ; reject v_horizon <= 0 or NaN")

    # --- 3. Compute q = trunc(((v_horizon - itof(y_px)) / fy) * 5729.578125 + 512.5) ---
    a.word(ld_disp(R4, R5, 0x08), "ld r4,@(0x08,r5)  ; y_px (s32, static struct, ZERO deref)")
    a.word(itof(R4, R4), "itof r4,r4  ; (f32)y_px")
    a.word(fsub(R4, R6, R4), "fsub r4,r6,r4  ; v_horizon - y_px (>0 above horizon)")
    a.word(fdiv(R4, R4, R3), "fdiv r4,r4,r3  ; alpha_rad = (v_horizon - y_px) / fy")
    a.word(seth(R1, F32_18000_OVER_PI >> 16), f"seth r1,#0x{F32_18000_OVER_PI >> 16:04X}  ; 5729.578125f hi")
    a.word(or3(R1, R1, F32_18000_OVER_PI & 0xFFFF), f"or3 r1,r1,#0x{F32_18000_OVER_PI & 0xFFFF:04X}  ; 5729.578125f lo")
    a.word(fmul(R4, R4, R1), "fmul r4,r4,r1  ; alpha_deg * 100.0")
    a.word(seth(R1, F32_512_POINT_5 >> 16), f"seth r1,#0x{F32_512_POINT_5 >> 16:04X}  ; 512.5f hi")
    a.word(or3(R1, R1, F32_512_POINT_5 & 0xFFFF), f"or3 r1,r1,#0x{F32_512_POINT_5 & 0xFFFF:04X}  ; 512.5f lo")
    a.word(fadd(R4, R4, R1), "fadd r4,r4,r1  ; alpha_deg * 100.0 + 512.5")
    a.word(ftoi(R0, R4), "ftoi r0,r4  ; q = trunc(r4) as s32")

    # --- 4. Clamp q to [1, 1022] (NEVER 0, keeps HCM in Stage 2!) ---
    a.word(cmpi(R0, 1), "cmpi r0,#1  ; C = (q < 1) signed")
    a.word(pair(bnc_s(1), ldi8(R0, 1)), "bnc.s +4 -> ldi8 r0,#1  ; q = max(q, 1)")
    a.word(ldi16(R1, 1022), "ldi16 r1,#1022")
    a.pair_bnc_right(cmp_r(R1, R0), "write_pdu", "cmp r1,r0 -> bnc.s write_pdu  ; if q <= 1022 -> write_pdu")
    a.pair_bra_right(mv(R0, R1), "write_pdu", "mv r0,r1 -> bra.s write_pdu  ; q = 1022")

    a.label("fallback")
    a.word(ldi16(R0, 512), "ldi16 r0,#512  ; 0.00 deg neutral (q=512 != 0)")

    # --- 5. Write b0[1:0]:b1 (q) and b2 (0 | sat_lux6) to REAL 0x298 TX PDU 0x00807C44..46 ---
    a.label("write_pdu")
    a.word(ld24(R2, RAM_TX_PDU_298), f"ld24 r2,#0x{RAM_TX_PDU_298:06X}  ; REAL 0x298 TX PDU buf")
    a.word(ld24(R4, RAM_AMBIENT_LUX), f"ld24 r4,#0x{RAM_AMBIENT_LUX:06X}  ; ambient_lux (u32 mlux)")
    a.word(pair(lduh_ind(R3, R2), ld_ind(R4, R4)), "lduh r3,@r2 -> ld r4,@r4  ; r3=BE16[b0:b1], r4=mlux")
    a.word(and3(R3, R3, 0xFC00), "and3 r3,r3,#0xFC00  ; preserve b0[7:2]")
    a.word(pair(or_r(R3, R0), srli(R4, 10)), "or r3,r0 -> srli r4,#10  ; r3|=q; r4=mlux>>10")
    a.word(pair(sth_ind(R3, R2), addi(R2, 2)), "sth r3,@r2 -> addi r2,#2  ; write b0:b1; r2=0x807C46")
    a.word(cmpui(R4, 63), "cmpui r4,#63  ; C = (lux6 < 63) unsigned")
    a.word(pair(bc_s(1), ldi8(R4, 63)), "bc.s +4 -> ldi8 r4,#63  ; saturate lux6 <= 63; b2[7:6]=0")

    # --- 6. Displaced epilogue of 0x000250D0 + write b2 ---
    a.word(pair(ld_postinc(LR, SP), ld_postinc(R8, SP)), "ld lr,@sp+ -> ld r8,@sp+  ; displaced @ 0x2548C")
    a.word(add3(SP, SP, 0xAC), "add3 sp,sp,#0xAC  ; displaced @ 0x25490")
    a.word(pair(stb_ind(R4, R2), jmp(LR)), "stb r4,@r2 -> jmp lr  ; write b2 @ 0x807C46 & return")

    raw, syms, lst = a.assemble()
    assert len(raw) <= STUB_BUDGET, (
        f"Tier 0 stub overflow: {len(raw)} bytes > {STUB_BUDGET} bytes (0x{STUB_START:08X}..0x{STUB_END - 1:08X})"
    )
    return raw, syms, lst


# =============================================================================
# Helpers
# =============================================================================
def fmt_hex_words(data: bytes) -> str:
    if len(data) % 4 == 0:
        return " ".join(data[i : i + 4].hex() for i in range(0, len(data), 4))
    return data.hex()


def parse_patch_ranges(text: str) -> List[Tuple[int, bytes]]:
    out: List[Tuple[int, bytes]] = []
    for raw_line in text.splitlines():
        line = raw_line.split("#", 1)[0].strip()
        if not line:
            continue
        m = re.match(r"^(?:0x)?([0-9a-fA-F]+)\s+(.+)$", line)
        assert m, f"cannot parse patch line: {raw_line!r}"
        addr = int(m.group(1), 16)
        data = bytes.fromhex(re.sub(r"\s+", "", m.group(2)))
        out.append((addr, data))
    return out


def verify_no_overlap(ranges: List[Tuple[int, bytes]]) -> None:
    spans = sorted((a, a + len(b)) for a, b in ranges)
    for (s1, e1), (s2, e2) in zip(spans, spans[1:]):
        assert e1 <= s2, f"PATCH OVERLAP: [0x{s1:08X}..0x{e1:08X}) vs [0x{s2:08X}..0x{e2:08X})"


def run_cmd(args: List[str]) -> None:
    print(f"$ {' '.join(args)}")
    res = subprocess.run(args, capture_output=True, text=True)
    if res.stdout:
        print(res.stdout.rstrip())
    if res.stderr:
        print(res.stderr.rstrip(), file=sys.stderr)
    if res.returncode != 0:
        raise RuntimeError(f"Command failed (exit {res.returncode}): {' '.join(args)}")


def main() -> None:
    ap = argparse.ArgumentParser(description="Build Focus Mk3.5 IPMA Tier 0 HS 0x298 hook patch & VBFs.")
    ap.add_argument("--no-reseal", action="store_true", help="Only emit .patch files; skip m32r_emu reseal-exe/verify-exe.")
    ap.add_argument("--emu", type=Path, default=M32R_EMU_EXE, help="Path to m32r_emu binary.")
    args = ap.parse_args()

    # 1. Verify stock flash bytes before emitting anything
    exe = STOCK_EXE_BIN.read_bytes()
    hook_off = HOOK_ADDR - FLASH_BASE
    stock_hook = exe[hook_off : hook_off + 4]
    assert stock_hook == bytes.fromhex("2eef28ef"), (
        f"stock mismatch @ 0x{HOOK_ADDR:08X}: got {stock_hook.hex()}, expected 2eef28ef"
    )
    cave_off = STUB_START - FLASH_BASE
    stock_cave = exe[cave_off : cave_off + STUB_BUDGET]
    assert all(b == 0xFF for b in stock_cave), (
        f"free flash cave 0x{STUB_START:08X}..0x{STUB_END - 1:08X} is not all 0xFF!"
    )
    bootnfo = exe[STUB_END - FLASH_BASE : STUB_END - FLASH_BASE + 8]
    assert bootnfo == b"BootNfo\x00", f"expected BootNfo @ 0x{STUB_END:08X}, got {bootnfo!r}"

    # 2. Assemble hook branch & Tier 0 stub
    hook_word = bl_l(HOOK_ADDR, STUB_START)
    hook_bytes = struct.pack(">I", hook_word)
    stub_bytes, syms, lst = build_tier0_stub()

    print(f"Hook @ 0x{HOOK_ADDR:08X}: {hook_bytes.hex()} (bl.l 0x{STUB_START:08X})")
    print(f"Stub @ 0x{STUB_START:08X}..0x{STUB_START + len(stub_bytes) - 1:08X}: "
          f"{len(stub_bytes)} / {STUB_BUDGET} bytes ({len(stub_bytes) // 4} / {STUB_BUDGET // 4} words)")
    for name, addr in syms.items():
        print(f"  {name:16s} = 0x{addr:08X}")

    tier0_entries: List[Tuple[int, bytes]] = [
        (HOOK_ADDR, hook_bytes),
        (STUB_START, stub_bytes),
    ]
    verify_no_overlap(tier0_entries)

    # 3. Emit firmware/patched/m32r_exe/patches/exe_298_hook_tier0.patch
    disp_words = (STUB_START - HOOK_ADDR) >> 2
    tier0_lines = [
        "# Focus Mk3.5 IPMA (F1FT-14F397-AG) Tier 0 HS 0x298 Hook Patch",
        "# Generated by tools/m32r/build_tier0_298_patch.py",
        "# Format: \"0xFLASH_ADDR  hexbytes\" (big-endian instruction words)",
        "#",
        f"# Hook: 0x{HOOK_ADDR:08X} (epilogue of 0x000250D0, HS 0x298 TX builder) -> bl.l 0x{STUB_START:08X}",
        f"#   disp = (0x{STUB_START:08X} - 0x{HOOK_ADDR:08X})/4 = {disp_words} -> 0x{disp_words & 0xFFFFFF:06X} -> word {hook_word:08X}",
        f"0x{HOOK_ADDR:08X}  {hook_bytes.hex()}",
        "#",
        f"# Stub at 0x{STUB_START:08X}..0x{STUB_START + len(stub_bytes) - 1:08X} "
        f"({len(stub_bytes)} / {STUB_BUDGET} bytes in free 0xFF cave before BootNfo @ 0x{STUB_END:08X}):",
        "#   - Validates 0x250D0 stack snapshot: sys_mode(@0xB0,sp)==1, valid(@0x90,sp)==1,",
        "#     state(@0x88,sp)==2, cls(@0x8C,sp)<3; selects static struct 0x80CC7C - cls*36",
        "#     (C3=0x80CC7C, C1=0x80CC58, C2=0x80CC34); checks node_ptr!=0 (NEVER dereferences!).",
        "#   - Reads calibrated fy=f32[0x80E398] and v_horizon=f32[0x80CDC8] (validated >0 & non-NaN),",
        "#     reads y_px=s32[struct+0x08], computes q=clamp(trunc(((v_horizon-y_px)/fy)*5729.578125+512.5),1,1022);",
        "#     fallback q=512 (0.00 deg, NEVER 0 so HCM remains in Stage 2).",
        "#   - Writes b0[1:0]:b1 via RMW (BE16[0x807C44]&0xFC00)|q to REAL 0x298 TX PDU buffer;",
        "#     writes b2 = min(u32[0x80C8C0]>>10, 63) (b2[7:6]=0, unsigned saturation) to 0x807C46.",
        "#   - Executes displaced 0x250D0 epilogue: ld lr,@sp+; ld r8,@sp+; add3 sp,sp,#0xAC; jmp lr.",
        f"0x{STUB_START:08X}  {fmt_hex_words(stub_bytes)}",
    ]
    tier0_text = "\n".join(tier0_lines) + "\n"
    OUT_TIER0.write_text(tier0_text, encoding="utf-8")
    print(f"Wrote {OUT_TIER0} ({sum(len(b) for _, b in tier0_entries)} patched bytes)")

    # 4. Verify ZERO overlap with Raw Frame Grabber & emit combined patch
    fg_text = FG_PATCH.read_text(encoding="utf-8")
    fg_ranges = parse_patch_ranges(fg_text)
    all_ranges = tier0_entries + fg_ranges
    verify_no_overlap(all_ranges)

    combined_text = (
        "# Combined Focus Mk3.5 IPMA Patch: Tier 0 HS 0x298 Hook + Raw Frame Grabber (UDS 0x35/0x36/0x37)\n"
        "# Generated by tools/m32r/build_tier0_298_patch.py (verified ZERO address overlap)\n"
        "#\n"
        f"# === Part 1: Tier 0 HS 0x298 Hook (0x{HOOK_ADDR:08X} + 0x{STUB_START:08X}..0x{STUB_START + len(stub_bytes) - 1:08X}) ===\n"
        + tier0_text.rstrip()
        + "\n#\n# === Part 2: Raw Frame Grabber (0x32E40 + 0x8BFF8 + Desc table) ===\n"
        + fg_text
    )
    OUT_COMBINED.write_text(combined_text, encoding="utf-8")
    print(
        f"Wrote {OUT_COMBINED} ({sum(len(b) for _, b in all_ranges)} patched bytes total, 0 overlaps)"
    )

    print("\n--- Disassembly Listing (Tier 0 Stub) ---")
    for pc, w, note in lst:
        print(f"  0x{pc:08X}: {w:08X}  {note}")

    # 5. Reseal & verify VBFs via m32r_emu
    if not args.no_reseal:
        emu = args.emu
        assert emu.exists(), f"m32r_emu not found at {emu}; build with `cargo build --release` or pass --no-reseal"
        print("\n--- Resealing VBFs ---")
        run_cmd([
            str(emu), "reseal-exe",
            "--vbf", str(STOCK_EXE_VBF),
            "--patch", str(OUT_TIER0),
            "--out", str(OUT_TIER0_VBF),
        ])
        run_cmd([
            str(emu), "reseal-exe",
            "--vbf", str(STOCK_EXE_VBF),
            "--patch", str(OUT_COMBINED),
            "--out", str(OUT_COMBINED_VBF),
        ])
        print("\n--- Verifying VBFs ---")
        run_cmd([str(emu), "verify-exe", "--vbf", str(OUT_TIER0_VBF)])
        run_cmd([str(emu), "verify-exe", "--vbf", str(OUT_COMBINED_VBF)])
        if FG_ONLY_VBF.exists():
            run_cmd([str(emu), "verify-exe", "--vbf", str(FG_ONLY_VBF)])


if __name__ == "__main__":
    main()
