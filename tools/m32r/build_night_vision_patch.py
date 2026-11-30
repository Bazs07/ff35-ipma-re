#!/usr/bin/env python3
"""
Reproducible builder for the Focus Mk3.5 IPMA (F1FT-14F397-AG) M32R Night Vision Boost
(MT9V024 R0x35 Analog Gain in State 2 + anti-oscillation hysteresis + ambient_lux compensation).

Generates and (unless --no-reseal is passed) seals + verifies 4/4 CRC via m32r_emu:
  1) firmware/patched/m32r_exe/patches/exe_night_vision_1p5x.patch   -> firmware/patched/m32r_exe/F1FT-14F397-AG_NIGHTVISION_1p5x.VBF
  2) firmware/patched/m32r_exe/patches/exe_night_vision_2p0x.patch   -> firmware/patched/m32r_exe/F1FT-14F397-AG_NIGHTVISION_2p0x.VBF
  3) firmware/patched/m32r_exe/patches/exe_tier0_fg_nv1p5x.patch     -> firmware/patched/m32r_exe/F1FT-14F397-AG_TIER0_FG_NV1p5x.VBF
     (All-in-one: Tier 0 HS 0x298 + Raw Frame Grabber + 1.5x Night Vision, verified 0 overlaps)

Disassembly-proven M32R architecture (F1FT-14F397-AG, base 0x00010000):
  - MT9V024 R0x35 (Global Analog Gain, shadow u16 BE @ 0x008195A6, RO mask @ 0x000E1E2E == 0x0000):
      * Stock boot init @ 0x00081210: R0x35 = 0x0012 (18/16 = 1.125x), uploaded @ 0x0008185C.
      * Periodic HW register self-check @ 0x00080A44 -> 0x00080538(0x35, *(u16*)0x8195A6) compares
        live I2C R0x35 against shadow 0x8195A6; mismatch increments fault counter [0x81EAEC]!
      * Runtime I2C register writer: 0x00080274(r4=reg, r5=u16_val) -> RMW via 0x0004DFB8 (I2C read)
        + 0x0004DC4C (I2C write, slave 0x98 = 7-bit 0x4C), skips write if sensor already matches,
        logs to 0x81EAF4, returns 0 on success (preserves r8..r12, fp, lr, sp).
  - Runtime IC State Machine @ 0x0007ECC8..0x0007F054 (state u32 @ 0x0081EB3C: 0=day, 1=twilight, 2=night):
      * State 1 -> 2 entry: shutter (r10) >= 590 (0x7EFD8) && avg_luma (r9) < 25 (0x7EFE0).
      * State 2 -> 1 exit:  shutter (r10) <  577 (0x7F028) || avg_luma (r9) >= 31 (0x7F030).
      * Anti-oscillation hysteresis patch @ 0x0007F030 (`cmpui r9, #31` -> `#41` for 1.5x, `#55` for 2.0x):
          31 * (24 / 18) = 41.33 -> 41 (1.5x); worst-case entry luma 24 -> 32 < 41 (9 counts margin).
          31 * (32 / 18) = 55.11 -> 55 (2.0x); worst-case entry luma 24 -> 43 < 55 (12 counts margin).
      * Unified epilogue hook @ 0x0007F048 (`mv r0, r8 -> ld lr, @sp+` -> `bra.l nv_gain_sync`):
          desired = ([0x81EB3C] == 2) ? BOOST_GAIN : 0x0012;
          if (r8 == 0 && *(u16*)0x8195A6 != desired) {
              r0 = MT9V024_WriteReg(0x35, desired); // 0x00080274
              r8 = r0;
              if (r0 == 0) *(u16*)0x8195A6 = desired; // keep shadow 100% in sync with HW (0 DTC!)
          }
          Zero I2C spam (writes exactly 1x on State 1->2 and 1x on State 2->1/0), auto-retries on
          transient I2C NACK, and preserves full register/stack frame integrity.
  - ambient_lux gain compensation @ 0x0007FDA4 (inside 0x0007FCCC, dark LUT @ 0x000E1B70):
      * Replaces `beqz r4, 0x0007FE3C` with `bra.l nv_lux_comp`.
      * Only active when `*(u16*)0x8195A6 == BOOST_GAIN` (boosted State 2):
          1.5x (18/24 = 3/4):  r4 = max((r4 * 3 + 2) >> 2, 1)
          2.0x (18/32 = 9/16): r4 = max((r4 * 9 + 8) >> 4, 1)
      * Keeps AHB dark/urban thresholds ([0x80C8C0] 4,000 / 10,000 mlux) and HCM Stage 2 lux6
        (0x298 b2[5:0]) 100% physically accurate with zero LUT dropout at r4 >= 32!
  - Free code cave: 0x0008C2C0..0x0008C427 (360 B, dead unreferenced OSEK OSServiceId_SetAbsAlarm #51;
    verified 0 ptr32 hits, 0 ld24 hits, 0 external branch/call refs; 0 overlap with Tier 0 0x1013C..0x101FF,
    Frame Grabber 0x32E40/0x8BFF8..0x8C17F, and reserved 0x299..0x29B cave 0x8D8CC+).
"""

from __future__ import annotations

import argparse
import re
import struct
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, List, Tuple

ROOT = Path(__file__).resolve().parents[2]
STOCK_EXE_BIN = ROOT / "firmware" / "stock" / "extracted" / "F1FT-14F397-AG.block00.0x00010000.bin"
STOCK_EXE_VBF = ROOT / "firmware" / "stock" / "F1FT-14F397-AG.VBF"
EXE_OUT_DIR = ROOT / "firmware" / "patched" / "m32r_exe"
EXE_PATCHES_DIR = EXE_OUT_DIR / "patches"
TIER0_PATCH = EXE_PATCHES_DIR / "exe_298_hook_tier0.patch"
FG_PATCH = EXE_PATCHES_DIR / "exe_raw_frame_grabber.patch"
M32R_EMU_EXE = ROOT / "emulator" / "m32r_emu" / "target" / "release" / "m32r_emu.exe"

OUT_NV_1P5X_PATCH = EXE_PATCHES_DIR / "exe_night_vision_1p5x.patch"
OUT_NV_2P0X_PATCH = EXE_PATCHES_DIR / "exe_night_vision_2p0x.patch"
OUT_COMBINED_PATCH = EXE_PATCHES_DIR / "exe_tier0_fg_nv1p5x.patch"

OUT_NV_1P5X_VBF = EXE_OUT_DIR / "F1FT-14F397-AG_NIGHTVISION_1p5x.VBF"
OUT_NV_2P0X_VBF = EXE_OUT_DIR / "F1FT-14F397-AG_NIGHTVISION_2p0x.VBF"
OUT_COMBINED_VBF = EXE_OUT_DIR / "F1FT-14F397-AG_TIER0_FG_NV1p5x.VBF"

FLASH_BASE = 0x00010000

# Verified firmware addresses (F1FT-14F397-AG)
ADDR_EXIT_THRESH = 0x0007F030       # stock: 80 59 00 1F (cmpui r9, #31)
ADDR_IC_EPILOGUE = 0x0007F048       # stock: 10 88 2E EF (mv r0,r8 -> ld lr,@sp+)
ADDR_IC_EPILOGUE_NEXT = 0x0007F04C  # resume point after displaced 0x7F048
ADDR_LUX_DARK_HOOK = 0x0007FDA4     # stock: B0 84 00 26 (beqz r4, 0x0007FE3C)
ADDR_LUX_DARK_NEXT = 0x0007FDA8     # resume point (`cmpui r4, #32`)
ADDR_LUX_RET_ZERO = 0x0007FE3C      # original `beqz r4` target in 0x0007FCCC
SYM_MT9V024_WRITE_REG = 0x00080274  # MT9V024_WriteReg(r4=reg, r5=u16_val) -> r0 status
ADDR_BOOT_R0x35_OR3 = 0x00081210    # stock: 88 E5 00 12 (or3 r8, r5, #0x12) — UNTOUCHED!
ADDR_R0x35_RO_MASK = 0x000E1E2E     # u16 BE RO mask for R0x35 (stock: 0x0000)

# Verified M32R RAM addresses
RAM_IC_STATE = 0x0081EB3C           # u32 IC state (0=day, 1=twilight, 2=night)
RAM_SHADOW_R0x35 = 0x008195A6       # u16 BE shadow[R0x35] (verified by 0x00080A44->0x00080538)

# Code cave: dead unreferenced OSEK OSServiceId_SetAbsAlarm (#51)
CAVE_START = 0x0008C2C0
CAVE_SIZE = 360  # 0x0008C2C0..0x0008C427

STOCK_GAIN_R0x35 = 0x12  # 18/16 = 1.125x
MT9V024_REG_GAIN = 0x35  # 53

# Registers
R0, R1, R2, R3, R4, R5, R6, R7 = range(8)
R8, R9, R10, R11, R12, FP, LR, SP = range(8, 16)


@dataclass(frozen=True)
class NightVisionProfile:
    name: str
    gain_label: str
    boost_r0x35: int       # R0x35 register value in State 2 (0x18=1.50x, 0x20=2.00x)
    exit_luma_thresh: int  # State 2->1 cmpui r9 threshold (41 for 1.5x, 55 for 2.0x)
    lux_num: int           # Inverse-gain numerator: 18/24 = 3/4 -> 3; 18/32 = 9/16 -> 9
    lux_round: int         # Rounding bias before right shift: 2 for >>2, 8 for >>4
    lux_shift: int         # Right shift count: 2 (/4), 4 (/16)
    patch_path: Path
    vbf_path: Path


PROFILES = [
    NightVisionProfile(
        name="1p5x",
        gain_label="1.50x (24/16, +33.3% vs stock 1.125x)",
        boost_r0x35=0x18,
        exit_luma_thresh=41,
        lux_num=3,
        lux_round=2,
        lux_shift=2,
        patch_path=OUT_NV_1P5X_PATCH,
        vbf_path=OUT_NV_1P5X_VBF,
    ),
    NightVisionProfile(
        name="2p0x",
        gain_label="2.00x (32/16, +77.8% vs stock 1.125x)",
        boost_r0x35=0x20,
        exit_luma_thresh=55,
        lux_num=9,
        lux_round=8,
        lux_shift=4,
        patch_path=OUT_NV_2P0X_PATCH,
        vbf_path=OUT_NV_2P0X_VBF,
    ),
]


# =============================================================================
# M32R Big-Endian Instruction Encoders (verified against ipma_fl_m32r.lst & cpu.rs)
# =============================================================================
def nop16() -> int:
    return 0x7000


def mv(dr: int, sr: int) -> int:
    return 0x1080 | (dr << 8) | sr


def mul(dr: int, sr: int) -> int:
    return 0x1060 | (dr << 8) | sr


def ldi8(dr: int, simm8: int) -> int:
    assert -128 <= simm8 <= 127
    return 0x6000 | (dr << 8) | (simm8 & 0xFF)


def addi(dr: int, simm8: int) -> int:
    assert -128 <= simm8 <= 127
    return 0x4000 | (dr << 8) | (simm8 & 0xFF)


def srli(dr: int, sh: int) -> int:
    assert 0 <= sh <= 31
    return 0x5000 | (dr << 8) | sh


def ld_ind(dr: int, sr: int) -> int:
    return 0x20C0 | (dr << 8) | sr


def lduh_ind(dr: int, sr: int) -> int:
    return 0x20B0 | (dr << 8) | sr


def ld_postinc(dr: int, sr: int) -> int:
    return 0x20E0 | (dr << 8) | sr


def sth_ind(src: int, addr: int) -> int:
    return 0x2020 | (src << 8) | addr


def pair(left: int, right: int = 0x7000, parallel: bool = False) -> int:
    assert 0 <= left <= 0x7FFF and 0 <= right <= 0x7FFF
    r = (right | 0x8000) if parallel else right
    return (left << 16) | r


def single16(left: int) -> int:
    return pair(left, nop16(), parallel=True)


def ld24(dr: int, uimm24: int) -> int:
    assert 0 <= uimm24 <= 0xFFFFFF
    return 0xE0000000 | (dr << 24) | uimm24


def cmpui(sr: int, simm16: int) -> int:
    assert -32768 <= simm16 <= 32767
    return 0x80500000 | (sr << 16) | (simm16 & 0xFFFF)


def beq_w(r1: int, r2: int, disp16: int) -> int:
    assert -32768 <= disp16 <= 32767
    return 0xB0000000 | (r1 << 24) | (r2 << 16) | (disp16 & 0xFFFF)


def bne_w(r1: int, r2: int, disp16: int) -> int:
    assert -32768 <= disp16 <= 32767
    return 0xB0100000 | (r1 << 24) | (r2 << 16) | (disp16 & 0xFFFF)


def beqz_w(sr: int, disp16: int) -> int:
    assert -32768 <= disp16 <= 32767
    return 0xB0800000 | (sr << 16) | (disp16 & 0xFFFF)


def bnez_w(sr: int, disp16: int) -> int:
    assert -32768 <= disp16 <= 32767
    return 0xB0900000 | (sr << 16) | (disp16 & 0xFFFF)


def bl_l(pc: int, target: int) -> int:
    assert (pc & 3) == 0 and (target & 3) == 0
    disp = (target - pc) >> 2
    assert -0x800000 <= disp <= 0x7FFFFF
    return 0xFE000000 | (disp & 0xFFFFFF)


def bra_l(pc: int, target: int) -> int:
    assert (pc & 3) == 0 and (target & 3) == 0
    disp = (target - pc) >> 2
    assert -0x800000 <= disp <= 0x7FFFFF
    return 0xFF000000 | (disp & 0xFFFFFF)


# =============================================================================
# Two-pass M32R assembler
# =============================================================================
class Asm:
    def __init__(self, origin: int, max_bytes: int) -> None:
        self.origin = origin
        self.max_bytes = max_bytes
        self.labels: Dict[str, int] = {}
        self.items: List[Tuple[int, Callable[[int, Dict[str, int]], int], str]] = []
        self.pc = origin

    def label(self, name: str) -> None:
        assert name not in self.labels, f"duplicate label: {name}"
        self.labels[name] = self.pc

    def emit(self, word: int, note: str = "") -> None:
        self.items.append((self.pc, lambda _pc, _lbl, w=word: w, note))
        self.pc += 4

    def emit_fn(self, fn: Callable[[int, Dict[str, int]], int], note: str = "") -> None:
        self.items.append((self.pc, fn, note))
        self.pc += 4

    @staticmethod
    def _disp(pc: int, target: int) -> int:
        diff = target - pc
        assert diff % 4 == 0, f"unaligned target 0x{target:08X} from 0x{pc:08X}"
        return diff >> 2

    def beq(self, r1: int, r2: int, target: str, note: str = "") -> None:
        self.emit_fn(lambda pc, lbl: beq_w(r1, r2, self._disp(pc, lbl[target])), note)

    def bne(self, r1: int, r2: int, target: str, note: str = "") -> None:
        self.emit_fn(lambda pc, lbl: bne_w(r1, r2, self._disp(pc, lbl[target])), note)

    def beqz(self, sr: int, target: str, note: str = "") -> None:
        self.emit_fn(lambda pc, lbl: beqz_w(sr, self._disp(pc, lbl[target])), note)

    def bnez(self, sr: int, target: str, note: str = "") -> None:
        self.emit_fn(lambda pc, lbl: bnez_w(sr, self._disp(pc, lbl[target])), note)

    def bl_abs(self, target: int, note: str = "") -> None:
        self.emit_fn(lambda pc, _lbl: bl_l(pc, target), note)

    def bra_abs(self, target: int, note: str = "") -> None:
        self.emit_fn(lambda pc, _lbl: bra_l(pc, target), note)

    def assemble(self) -> Tuple[bytes, Dict[str, int], List[Tuple[int, int, str]]]:
        size = self.pc - self.origin
        assert size <= self.max_bytes, (
            f"cave overflow at 0x{self.origin:08X}: {size} B > {self.max_bytes} B"
        )
        out = bytearray()
        listing: List[Tuple[int, int, str]] = []
        for pc, fn, note in self.items:
            w = fn(pc, self.labels)
            assert 0 <= w <= 0xFFFFFFFF
            out += struct.pack(">I", w)
            listing.append((pc, w, note))
        return bytes(out), dict(self.labels), listing


# =============================================================================
# Assemble Night Vision Cave (0x0008C2C0, 104 bytes / 360 bytes budget)
#   1) nv_gain_sync: State 2 R0x35 boost & instant restore (0 I2C spam, shadow-synced)
#   2) nv_lux_comp : exact inverse-gain avg_luma rescaling for 0x0007FCCC dark LUT
# =============================================================================
def build_nv_cave(prof: NightVisionProfile) -> Tuple[bytes, Dict[str, int], List[Tuple[int, int, str]]]:
    a = Asm(CAVE_START, CAVE_SIZE)

    # -------------------------------------------------------------------------
    # Routine 1: nv_gain_sync (hooked from 0x0007F048 unified IC SM epilogue)
    #   Live on entry: r8 = I2C error status; r9/r10/r11/lr saved on stack.
    #   0x00080274 preserves r8..r12, fp, lr, sp -> r9 & r10 survive bl.l!
    # -------------------------------------------------------------------------
    a.label("nv_gain_sync")
    a.bnez(R8, "nv_epilogue", "bnez r8,nv_epilogue  ; skip if earlier I2C error this tick")
    a.emit(ld24(R0, RAM_IC_STATE), f"ld24 r0,#0x{RAM_IC_STATE:06X}  ; &IC_state")
    a.emit(pair(ld_ind(R0, R0), ldi8(R1, 2)), "ld r0,@r0 -> ldi8 r1,#2  ; r0=state, r1=2")
    a.emit(single16(ldi8(R5, STOCK_GAIN_R0x35)), f"ldi8 r5,#0x{STOCK_GAIN_R0x35:02X} || nop  ; default stock 1.125x")
    a.bne(R0, R1, "nv_check_shadow", "bne r0,r1,nv_check_shadow  ; State 0 or 1 -> restore 0x12")
    a.emit(single16(ldi8(R5, prof.boost_r0x35)), f"ldi8 r5,#0x{prof.boost_r0x35:02X} || nop  ; State 2 -> boost {prof.name}")

    a.label("nv_check_shadow")
    a.emit(ld24(R2, RAM_SHADOW_R0x35), f"ld24 r2,#0x{RAM_SHADOW_R0x35:06X}  ; &shadow[R0x35]")
    a.emit(single16(lduh_ind(R1, R2)), "lduh r1,@r2 || nop  ; r1 = current shadow[R0x35]")
    a.beq(R1, R5, "nv_epilogue", "beq r1,r5,nv_epilogue  ; unchanged -> 0 I2C writes (no spam!)")

    a.emit(pair(mv(R9, R5), mv(R10, R2)), "mv r9,r5 -> mv r10,r2  ; save desired_gain & &shadow across call")
    a.emit(single16(ldi8(R4, MT9V024_REG_GAIN)), "ldi8 r4,#0x35 || nop  ; MT9V024 R0x35 Analog Gain")
    a.bl_abs(SYM_MT9V024_WRITE_REG, "bl.l 0x00080274  ; OEM I2C RMW writer (slave 0x98)")
    a.emit(single16(mv(R8, R0)), "mv r8,r0 || nop  ; propagate I2C status to return value")
    a.bnez(R0, "nv_epilogue", "bnez r0,nv_epilogue  ; I2C failed -> keep old shadow for retry next frame")
    a.emit(single16(sth_ind(R9, R10)), "sth r9,@r10 || nop  ; commit shadow[R0x35] = desired_gain (0 DTC!)")

    a.label("nv_epilogue")
    a.emit(pair(mv(R0, R8), ld_postinc(LR, SP)), "mv r0,r8 -> ld lr,@sp+  ; displaced @ 0x0007F048")
    a.bra_abs(ADDR_IC_EPILOGUE_NEXT, "bra.l 0x0007F04C  ; resume IC SM epilogue (pop r11..r8, jmp lr)")

    # -------------------------------------------------------------------------
    # Routine 2: nv_lux_comp (hooked from 0x0007FDA4 inside 0x0007FCCC ambient_lux)
    #   Live on entry: r0=0, r4=avg_luma, r8=1, lr=caller; r1,r2 scratch.
    #   Only rescales r4 when shadow[R0x35] == BOOST_GAIN (State 2 boost active).
    # -------------------------------------------------------------------------
    a.label("nv_lux_comp")
    a.beqz(R4, "lux_ret_zero", "beqz r4,lux_ret_zero  ; displaced @ 0x0007FDA4 (luma==0 -> return 0)")
    a.emit(ld24(R1, RAM_SHADOW_R0x35), f"ld24 r1,#0x{RAM_SHADOW_R0x35:06X}  ; &shadow[R0x35]")
    a.emit(pair(lduh_ind(R1, R1), ldi8(R2, prof.boost_r0x35)),
           f"lduh r1,@r1 -> ldi8 r2,#0x{prof.boost_r0x35:02X}  ; check if boost active")
    a.bne(R1, R2, "lux_done", "bne r1,r2,lux_done  ; stock gain -> leave avg_luma untouched")
    a.emit(single16(ldi8(R2, prof.lux_num)),
           f"ldi8 r2,#{prof.lux_num} || nop  ; inverse gain ratio {prof.lux_num}/{1 << prof.lux_shift}")
    a.emit(pair(mul(R4, R2), addi(R4, prof.lux_round)),
           f"mul r4,r2 -> addi r4,#{prof.lux_round}  ; r4 * {prof.lux_num} + {prof.lux_round}")
    a.emit(single16(srli(R4, prof.lux_shift)),
           f"srli r4,#{prof.lux_shift} || nop  ; rounded equivalent stock avg_luma")
    a.bnez(R4, "lux_done", "bnez r4,lux_done  ; clamp non-zero luma to >= 1")
    a.emit(single16(ldi8(R4, 1)), "ldi8 r4,#1 || nop")

    a.label("lux_done")
    a.bra_abs(ADDR_LUX_DARK_NEXT, "bra.l 0x0007FDA8  ; resume cmpui r4,#32 -> 0xE1B70 LUT")

    a.label("lux_ret_zero")
    a.bra_abs(ADDR_LUX_RET_ZERO, "bra.l 0x0007FE3C  ; original beqz target (r0==0)")

    return a.assemble()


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
        line = raw_line.split("#", 1)[0].split("//", 1)[0].strip()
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


def run_cmd(args: List[str]) -> str:
    print(f"$ {' '.join(args)}")
    res = subprocess.run(args, capture_output=True, text=True)
    if res.stdout:
        print(res.stdout.rstrip())
    if res.stderr:
        print(res.stderr.rstrip(), file=sys.stderr)
    if res.returncode != 0:
        raise RuntimeError(f"Command failed (exit {res.returncode}): {' '.join(args)}")
    return res.stdout


def build_profile_patch(prof: NightVisionProfile) -> Tuple[str, List[Tuple[int, bytes]], List[Tuple[int, int, str]]]:
    cave_bytes, syms, lst = build_nv_cave(prof)
    epilogue_hook = struct.pack(">I", bra_l(ADDR_IC_EPILOGUE, syms["nv_gain_sync"]))
    lux_hook = struct.pack(">I", bra_l(ADDR_LUX_DARK_HOOK, syms["nv_lux_comp"]))
    thresh_word = struct.pack(">I", cmpui(R9, prof.exit_luma_thresh))

    entries: List[Tuple[int, bytes, str]] = [
        (
            ADDR_EXIT_THRESH,
            thresh_word,
            f"State 2->1 anti-oscillation threshold: cmpui r9,#31 -> #{prof.exit_luma_thresh} (0x{prof.exit_luma_thresh:02X})",
        ),
        (
            ADDR_IC_EPILOGUE,
            epilogue_hook,
            f"IC SM unified epilogue hook -> bra.l nv_gain_sync (0x{syms['nv_gain_sync']:08X})",
        ),
        (
            ADDR_LUX_DARK_HOOK,
            lux_hook,
            f"ambient_lux dark-LUT gain compensation hook -> bra.l nv_lux_comp (0x{syms['nv_lux_comp']:08X})",
        ),
        (
            CAVE_START,
            cave_bytes,
            f"Dead OSEK cave (0x{CAVE_START:08X}..0x{CAVE_START + len(cave_bytes) - 1:08X}, "
            f"{len(cave_bytes)}/{CAVE_SIZE} B): nv_gain_sync + nv_lux_comp",
        ),
    ]
    plain_ranges = [(a, b) for a, b, _ in entries]
    verify_no_overlap(plain_ranges)

    lines = [
        f"# Focus Mk3.5 IPMA (F1FT-14F397-AG) Night Vision Boost ({prof.gain_label})",
        "# Generated by tools/m32r/build_night_vision_patch.py",
        "# Format: \"0xFLASH_ADDR  hexbytes\" (big-endian instruction words)",
        "#",
        f"# State 2 (dark, [0x81EB3C]==2, R0x0B=590): MT9V024 R0x35 = 0x{prof.boost_r0x35:04X}; State 0/1: 0x0012 (stock 1.125x).",
        f"# Anti-oscillation exit threshold @ 0x0007F030: cmpui r9, #{prof.exit_luma_thresh} (was #31).",
        f"# ambient_lux compensation @ 0x0007FDA4: r4 = max((r4 * {prof.lux_num} + {prof.lux_round}) >> {prof.lux_shift}, 1) when boosted.",
        "# Zero I2C spam (writes via 0x00080274 ONLY on gain change) + shadow 0x8195A6 locked to HW (0 DTC).",
        "#",
    ]
    for addr, data, comment in entries:
        lines.append(f"# {comment}")
        lines.append(f"0x{addr:08X}  {fmt_hex_words(data)}")

    text = "\n".join(lines) + "\n"
    return text, plain_ranges, lst


def main() -> None:
    ap = argparse.ArgumentParser(description="Build Focus Mk3.5 IPMA Night Vision Boost patches & VBFs.")
    ap.add_argument("--no-reseal", action="store_true", help="Only emit .patch files; skip m32r_emu reseal-exe/verify-exe.")
    ap.add_argument("--emu", type=Path, default=M32R_EMU_EXE, help="Path to m32r_emu binary.")
    args = ap.parse_args()

    # 1. Verify stock firmware bytes before generating anything
    exe = STOCK_EXE_BIN.read_bytes()
    expected_stock = {
        ADDR_EXIT_THRESH: bytes.fromhex("8059001f"),     # cmpui r9, #31
        ADDR_IC_EPILOGUE: bytes.fromhex("10882eef"),     # mv r0,r8 -> ld lr,@sp+
        ADDR_LUX_DARK_HOOK: bytes.fromhex("b0840026"),   # beqz r4, 0x0007FE3C
        ADDR_BOOT_R0x35_OR3: bytes.fromhex("88e50012"),  # or3 r8,r5,#0x12 (boot gain untouched)
        ADDR_R0x35_RO_MASK: bytes.fromhex("0000"),       # R0x35 RO mask == 0x0000 (writable)
        CAVE_START: bytes.fromhex("287f297f2a7f2b7f1b862c7f1c842e7f2d7f1d856033f000"),  # dead OSEK #51
    }
    for addr, exp in expected_stock.items():
        got = exe[addr - FLASH_BASE : addr - FLASH_BASE + len(exp)]
        assert got == exp, f"stock mismatch @ 0x{addr:08X}: got {got.hex()}, expected {exp.hex()}"

    # Parse existing Tier 0 + Frame Grabber patches for strict 0-overlap verification
    tier0_text = TIER0_PATCH.read_text(encoding="utf-8")
    fg_text = FG_PATCH.read_text(encoding="utf-8")
    tier0_ranges = parse_patch_ranges(tier0_text)
    fg_ranges = parse_patch_ranges(fg_text)

    nv1p5x_text = ""
    nv1p5x_ranges: List[Tuple[int, bytes]] = []

    for prof in PROFILES:
        text, ranges, lst = build_profile_patch(prof)
        # Verify ZERO overlap with BOTH Tier 0 AND Raw Frame Grabber!
        verify_no_overlap(tier0_ranges + fg_ranges + ranges)

        prof.patch_path.write_text(text, encoding="utf-8")
        total_b = sum(len(b) for _, b in ranges)
        print(f"Wrote {prof.patch_path} ({total_b} patched bytes, 0 overlaps with Tier0/FG)")
        print(f"--- Disassembly Listing (Night Vision {prof.name} @ 0x{CAVE_START:08X}) ---")
        for pc, w, note in lst:
            print(f"  0x{pc:08X}: {w:08X}  {note}")

        if prof.name == "1p5x":
            nv1p5x_text = text
            nv1p5x_ranges = ranges

    # 2. Emit all-in-one combined patch: Tier 0 0x298 + Raw Frame Grabber + Night Vision 1.5x
    all_ranges = tier0_ranges + fg_ranges + nv1p5x_ranges
    verify_no_overlap(all_ranges)

    combined_text = (
        "# Combined Focus Mk3.5 IPMA All-in-One Patch:\n"
        "#   Part 1: Tier 0 HS 0x298 Hook (0x2548C + 0x1013C..0x101D7)\n"
        "#   Part 2: Raw Frame Grabber UDS 0x35/0x36/0x37 (0x32E40 + 0x8BFF8 + Desc table)\n"
        "#   Part 3: Night Vision Boost 1.5x (0x7F030 + 0x7F048 + 0x7FDA4 + 0x8C2C0..0x8C327)\n"
        "# Generated by tools/m32r/build_night_vision_patch.py (verified ZERO address overlap across all 3 parts)\n"
        "#\n"
        "# === Part 1: Tier 0 HS 0x298 Hook ===\n"
        + tier0_text.rstrip()
        + "\n#\n# === Part 2: Raw Frame Grabber ===\n"
        + fg_text.rstrip()
        + "\n#\n# === Part 3: Night Vision Boost 1.5x ===\n"
        + nv1p5x_text
    )
    OUT_COMBINED_PATCH.write_text(combined_text, encoding="utf-8")
    print(
        f"Wrote {OUT_COMBINED_PATCH} ({sum(len(b) for _, b in all_ranges)} patched bytes total, 0 overlaps)"
    )

    # 3. Reseal & 4-layer verify all 3 new VBFs via m32r_emu
    if not args.no_reseal:
        emu = args.emu
        assert emu.exists(), f"m32r_emu not found at {emu}; build with `cargo build --release` or pass --no-reseal"
        jobs = [
            (OUT_NV_1P5X_PATCH, OUT_NV_1P5X_VBF),
            (OUT_NV_2P0X_PATCH, OUT_NV_2P0X_VBF),
            (OUT_COMBINED_PATCH, OUT_COMBINED_VBF),
        ]
        print("\n--- Resealing Night Vision VBFs (4-layer CRC) ---")
        for p_path, v_path in jobs:
            run_cmd([
                str(emu), "reseal-exe",
                "--vbf", str(STOCK_EXE_VBF),
                "--patch", str(p_path),
                "--out", str(v_path),
            ])
        print("\n--- Verifying Night Vision VBFs (4/4 PASS) ---")
        for _, v_path in jobs:
            run_cmd([str(emu), "verify-exe", "--vbf", str(v_path)])


if __name__ == "__main__":
    main()
