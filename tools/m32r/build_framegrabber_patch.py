#!/usr/bin/env python3
"""
Build M32R machine-code patches for the Focus Mk3.5 IPMA (F1FT-14F397-AG)
Raw Frame Grabber (UDS 0x35 RequestUpload + 0x36 TransferData + 0x37 RequestTransferExit).

Outputs:
  1) firmware/patched/m32r_exe/patches/exe_raw_frame_grabber.patch
  2) firmware/patched/m32r_exe/patches/exe_tier0_plus_framegrabber.patch  (combined with exe_298_hook_tier0.patch)

Flash layout (ZERO overlap with Tier 0 0x1013C..0x101D7 & 0x2548C):
  - Cave 1: 0x00032E40..0x00032EAF (112 B, stock 0x35/0x36/0x37 stubs)
      * handler_37       (RequestTransferExit)
      * read_be32        (byte-wise alignment-safe BE32 reader)
      * hpi_read_locked  (IRQ lock + 0x4F3EC HPI read + OEM HPIA=0 flush + IRQ unlock)
  - Cave 2: 0x0008BFF8..0x0008C17F (392 B, dead unreferenced OSEK library function)
      * handler_35       (RequestUpload: DFI=0x01 M32R RAM/Flash, DFI=0x02 DSP DDR2/L2)
      * handler_36       (TransferData: 156 B 4-byte-aligned chunks, mod-256 BSC)
  - Vector CANdesc dispatch table patches:
      * 0x000D9FFB: 0x20 -> 0xF0 (0x36 slot 10 sessions: Default + Extended + Prog)
      * 0x000DA003: 0x20 -> 0xF0 (0x37 slot 11 sessions: Default + Extended + Prog)
      * 0x000DA1E4: 0x00032E40 -> handler_35
      * 0x000DA1EC: 0x2E -> 0xFE (0x36 hIdx 27 session+security)
      * 0x000DA1F4: 0x00032E50 -> handler_36
      * 0x000DA1FC: 0x2E -> 0xFE (0x37 hIdx 28 session+security)
      * 0x000DA204: 0x00032E98 -> handler_37

RAM state block (16 B, above BSS end 0x82F688, below boot RAM 0x82FEE0):
  0x0082F800 +0x00 u8  active       (0=idle, 1=active)
             +0x01 u8  mode         (0x01=M32R direct, 0x02=DSP HPI)
             +0x02 u8  expected_seq (starts at 1, wraps mod 256)
             +0x03 u8  pad          (0)
             +0x04 u32 cur_addr
             +0x08 u32 remaining
             +0x0C u32 total_size
"""

from __future__ import annotations

import pathlib
import struct
from typing import Callable, Dict, List, Tuple

ROOT = pathlib.Path(__file__).resolve().parents[2]
EXE_BIN = ROOT / "firmware" / "stock" / "extracted" / "F1FT-14F397-AG.block00.0x00010000.bin"
EXE_PATCHES_DIR = ROOT / "firmware" / "patched" / "m32r_exe" / "patches"
TIER0_PATCH = EXE_PATCHES_DIR / "exe_298_hook_tier0.patch"
OUT_STANDALONE = EXE_PATCHES_DIR / "exe_raw_frame_grabber.patch"
OUT_COMBINED = EXE_PATCHES_DIR / "exe_tier0_plus_framegrabber.patch"

# Firmware symbol addresses (F1FT-14F397-AG, base 0x00010000)
SYM_DESC_SET_NEG_RES = 0x00036F10
SYM_DESC_PROC_DONE = 0x000372F8
SYM_IRQ_LOCK = 0x00039C40
SYM_IRQ_UNLOCK = 0x00039C74
SYM_HPI_READ_ALIGNED = 0x0004F3EC

STATE_ADDR = 0x0082F800
HPI_BASE = 0x00100000

CAVE1_START = 0x00032E40
CAVE1_SIZE = 112  # 0x032E40..0x032EAF
CAVE2_START = 0x0008BFF8
CAVE2_SIZE = 392  # 0x08BFF8..0x08C17F

# Register numbers
R0, R1, R2, R3, R4, R5, R6, R7 = 0, 1, 2, 3, 4, 5, 6, 7
R8, R9, R10, R11, R12, FP, LR, SP = 8, 9, 10, 11, 12, 13, 14, 15


# ---------------------------------------------------------------------------
# M32R big-endian instruction encoders (verified against ipma_fl_m32r.lst & cpu.rs)
# ---------------------------------------------------------------------------

def _chk_reg(r: int) -> int:
    assert 0 <= r <= 15, f"bad reg {r}"
    return r


def _chk_simm(val: int, bits: int) -> int:
    lo = -(1 << (bits - 1))
    hi = (1 << (bits - 1)) - 1
    assert lo <= val <= hi, f"simm{bits} out of range: {val}"
    return val & ((1 << bits) - 1)


def _chk_uimm(val: int, bits: int) -> int:
    assert 0 <= val < (1 << bits), f"uimm{bits} out of range: {val:#x}"
    return val


# 16-bit instructions
def nop() -> int:
    return 0x7000


def ldi8(dr: int, simm8: int) -> int:
    return 0x6000 | (_chk_reg(dr) << 8) | _chk_simm(simm8, 8)


def mv(dr: int, sr: int) -> int:
    return 0x1080 | (_chk_reg(dr) << 8) | _chk_reg(sr)


def add(dr: int, sr: int) -> int:
    return 0x00A0 | (_chk_reg(dr) << 8) | _chk_reg(sr)


def sub(dr: int, sr: int) -> int:
    return 0x0020 | (_chk_reg(dr) << 8) | _chk_reg(sr)


def or_(dr: int, sr: int) -> int:
    return 0x00E0 | (_chk_reg(dr) << 8) | _chk_reg(sr)


def addi(dr: int, simm8: int) -> int:
    return 0x4000 | (_chk_reg(dr) << 8) | _chk_simm(simm8, 8)


def slli(dr: int, sh: int) -> int:
    return 0x5040 | (_chk_reg(dr) << 8) | _chk_uimm(sh, 5)


def srli(dr: int, sh: int) -> int:
    return 0x5000 | (_chk_reg(dr) << 8) | _chk_uimm(sh, 5)


def cmpu(dr: int, sr: int) -> int:
    return 0x0050 | (_chk_reg(dr) << 8) | _chk_reg(sr)


def ld_ind(dr: int, sr: int) -> int:
    return 0x20C0 | (_chk_reg(dr) << 8) | _chk_reg(sr)


def ld_postinc(dr: int, sr: int) -> int:
    return 0x20E0 | (_chk_reg(dr) << 8) | _chk_reg(sr)


def ldub_ind(dr: int, sr: int) -> int:
    return 0x2090 | (_chk_reg(dr) << 8) | _chk_reg(sr)


def st_ind(src1: int, src2: int) -> int:
    return 0x2040 | (_chk_reg(src1) << 8) | _chk_reg(src2)


def st_predec(src1: int, src2: int) -> int:
    return 0x2070 | (_chk_reg(src1) << 8) | _chk_reg(src2)


def stb_ind(src1: int, src2: int) -> int:
    return 0x2000 | (_chk_reg(src1) << 8) | _chk_reg(src2)


def jmp(sr: int) -> int:
    return 0x1FC0 | _chk_reg(sr)


def bc_s(disp8: int) -> int:
    return 0x7C00 | _chk_simm(disp8, 8)


def bnc_s(disp8: int) -> int:
    return 0x7D00 | _chk_simm(disp8, 8)


def bra_s(disp8: int) -> int:
    return 0x7F00 | _chk_simm(disp8, 8)


def pair(left16: int, right16: int, parallel: bool = False) -> int:
    assert 0 <= left16 <= 0x7FFF and 0 <= right16 <= 0x7FFF
    r = (right16 | 0x8000) if parallel else right16
    return (left16 << 16) | r


def single16(left16: int) -> int:
    return pair(left16, nop(), parallel=True)


# 32-bit instructions
def ld24(dr: int, uimm24: int) -> int:
    return 0xE0000000 | (_chk_reg(dr) << 24) | _chk_uimm(uimm24, 24)


def seth(dr: int, hi16: int) -> int:
    return 0xD0C00000 | (_chk_reg(dr) << 24) | _chk_uimm(hi16, 16)


def ldi16(dr: int, simm16: int) -> int:
    return 0x90F00000 | (_chk_reg(dr) << 24) | _chk_simm(simm16, 16)


def and3(dr: int, sr: int, uimm16: int) -> int:
    return 0x80C00000 | (_chk_reg(dr) << 24) | (_chk_reg(sr) << 16) | _chk_uimm(uimm16, 16)


def or3(dr: int, sr: int, uimm16: int) -> int:
    return 0x80E00000 | (_chk_reg(dr) << 24) | (_chk_reg(sr) << 16) | _chk_uimm(uimm16, 16)


def ld_disp(dr: int, disp16: int, sr: int) -> int:
    return 0xA0C00000 | (_chk_reg(dr) << 24) | (_chk_reg(sr) << 16) | _chk_simm(disp16, 16)


def lduh_disp(dr: int, disp16: int, sr: int) -> int:
    return 0xA0B00000 | (_chk_reg(dr) << 24) | (_chk_reg(sr) << 16) | _chk_simm(disp16, 16)


def ldub_disp(dr: int, disp16: int, sr: int) -> int:
    return 0xA0900000 | (_chk_reg(dr) << 24) | (_chk_reg(sr) << 16) | _chk_simm(disp16, 16)


def st_disp(src1: int, disp16: int, src2: int) -> int:
    return 0xA0400000 | (_chk_reg(src1) << 24) | (_chk_reg(src2) << 16) | _chk_simm(disp16, 16)


def sth_disp(src1: int, disp16: int, src2: int) -> int:
    return 0xA0200000 | (_chk_reg(src1) << 24) | (_chk_reg(src2) << 16) | _chk_simm(disp16, 16)


def stb_disp(src1: int, disp16: int, src2: int) -> int:
    return 0xA0000000 | (_chk_reg(src1) << 24) | (_chk_reg(src2) << 16) | _chk_simm(disp16, 16)


def bne_w(r1: int, r2: int, disp16: int) -> int:
    return 0xB0100000 | (_chk_reg(r1) << 24) | (_chk_reg(r2) << 16) | _chk_simm(disp16, 16)


def beqz_w(sr: int, disp16: int) -> int:
    return 0xB0800000 | (_chk_reg(sr) << 16) | _chk_simm(disp16, 16)


def bnez_w(sr: int, disp16: int) -> int:
    return 0xB0900000 | (_chk_reg(sr) << 16) | _chk_simm(disp16, 16)


def bl_l(disp24: int) -> int:
    return 0xFE000000 | _chk_simm(disp24, 24)


def bra_l(disp24: int) -> int:
    return 0xFF000000 | _chk_simm(disp24, 24)


# ---------------------------------------------------------------------------
# Two-pass mini-assembler (emits 4-byte-aligned M32R packets with label fixups)
# ---------------------------------------------------------------------------

class Asm:
    def __init__(self, origin: int, max_bytes: int, externs: Dict[str, int] | None = None):
        self.origin = origin
        self.max_bytes = max_bytes
        self.labels: Dict[str, int] = dict(externs or {})
        self.items: List[Tuple[int, Callable[[int, Dict[str, int]], int], str]] = []
        self.pc = origin

    def label(self, name: str) -> None:
        assert name not in self.labels, f"duplicate label {name}"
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
        assert diff % 4 == 0, f"unaligned branch target {target:#x} from {pc:#x}"
        return diff // 4

    def bl(self, target: str | int, note: str = "") -> None:
        def _enc(pc: int, lbl: Dict[str, int]) -> int:
            t = target if isinstance(target, int) else lbl[target]
            return bl_l(self._disp(pc, t))
        self.emit_fn(_enc, note or f"bl.l {target}")

    def bra_long(self, target: str | int, note: str = "") -> None:
        def _enc(pc: int, lbl: Dict[str, int]) -> int:
            t = target if isinstance(target, int) else lbl[target]
            return bra_l(self._disp(pc, t))
        self.emit_fn(_enc, note or f"bra.l {target}")

    def bra_short(self, target: str, note: str = "") -> None:
        def _enc(pc: int, lbl: Dict[str, int]) -> int:
            return single16(bra_s(self._disp(pc, lbl[target])))
        self.emit_fn(_enc, note or f"bra.s {target} || nop")

    def pair_left_bra(self, left16: int, target: str, note: str = "") -> None:
        def _enc(pc: int, lbl: Dict[str, int]) -> int:
            return pair(left16, bra_s(self._disp(pc, lbl[target])))
        self.emit_fn(_enc, note)

    def pair_left_bc(self, left16: int, target: str, note: str = "") -> None:
        def _enc(pc: int, lbl: Dict[str, int]) -> int:
            return pair(left16, bc_s(self._disp(pc, lbl[target])))
        self.emit_fn(_enc, note)

    def pair_left_bnc(self, left16: int, target: str, note: str = "") -> None:
        def _enc(pc: int, lbl: Dict[str, int]) -> int:
            return pair(left16, bnc_s(self._disp(pc, lbl[target])))
        self.emit_fn(_enc, note)

    def bne(self, r1: int, r2: int, target: str, note: str = "") -> None:
        def _enc(pc: int, lbl: Dict[str, int]) -> int:
            return bne_w(r1, r2, self._disp(pc, lbl[target]))
        self.emit_fn(_enc, note or f"bne r{r1}, r{r2}, {target}")

    def beqz(self, sr: int, target: str, note: str = "") -> None:
        def _enc(pc: int, lbl: Dict[str, int]) -> int:
            return beqz_w(sr, self._disp(pc, lbl[target]))
        self.emit_fn(_enc, note or f"beqz r{sr}, {target}")

    def bnez(self, sr: int, target: str, note: str = "") -> None:
        def _enc(pc: int, lbl: Dict[str, int]) -> int:
            return bnez_w(sr, self._disp(pc, lbl[target]))
        self.emit_fn(_enc, note or f"bnez r{sr}, {target}")

    def assemble(self) -> Tuple[bytes, List[Tuple[int, int, str]]]:
        size = self.pc - self.origin
        assert size <= self.max_bytes, (
            f"cave overflow at 0x{self.origin:08X}: {size} B > {self.max_bytes} B"
        )
        out = bytearray()
        listing: List[Tuple[int, int, str]] = []
        for pc, fn, note in self.items:
            w = fn(pc, self.labels)
            assert 0 <= w <= 0xFFFFFFFF
            out.extend(struct.pack(">I", w))
            listing.append((pc, w, note))
        return bytes(out), listing


# ---------------------------------------------------------------------------
# Assemble Cave 1 (0x032E40..0x032EAF, 112 B):
#   handler_37 + read_be32 + hpi_read_locked
# ---------------------------------------------------------------------------

def build_cave1() -> Tuple[bytes, Dict[str, int], List[Tuple[int, int, str]]]:
    a = Asm(CAVE1_START, CAVE1_SIZE)

    # --- handler_37: UDS 0x37 RequestTransferExit (r4 = DescMsgContext) ---
    a.label("handler_37")
    a.emit(pair(st_predec(LR, SP), ldi8(R2, 1)), "st lr,@-sp -> ldi8 r2,#1")
    a.emit(ld24(R1, STATE_ADDR), "ld24 r1,#0x82F800")
    a.emit(pair(ldub_ind(R0, R1), ldi8(R3, 0)), "ldub r0,@r1 -> ldi8 r3,#0")
    a.bne(R0, R2, "e_nrc24", "bne r0,r2,e_nrc24")
    a.emit(single16(stb_ind(R3, R1)), "stb r3,@r1 || nop  ; active=0")
    a.emit(st_disp(R3, 0x8, R1), "st r3,@(0x8,r1)    ; remaining=0")
    a.emit(sth_disp(R3, 0xC, R4), "sth r3,@(0xC,r4)   ; resDataLen=0")
    a.bra_short("e_done", "bra.s e_done || nop")
    a.label("e_nrc24")
    a.emit(single16(ldi8(R4, 0x24)), "ldi8 r4,#0x24 || nop")
    a.bl(SYM_DESC_SET_NEG_RES, "bl.l DescSetNegResponse")
    a.label("e_done")
    a.emit(single16(ld_postinc(LR, SP)), "ld lr,@sp+ || nop")
    a.bra_long(SYM_DESC_PROC_DONE, "bra.l DescProcessingDone")

    # --- read_be32: byte-wise BE32 load from @r5 (advances r5 by 4, returns r0; clobbers r1,r4) ---
    a.label("read_be32")
    a.emit(pair(ldub_ind(R0, R5), ldi8(R1, 3)), "ldub r0,@r5 -> ldi8 r1,#3")
    a.label("r_loop")
    a.emit(pair(addi(R5, 1), slli(R0, 8)), "addi r5,#1 -> slli r0,#8")
    a.emit(pair(ldub_ind(R4, R5), addi(R1, -1)), "ldub r4,@r5 -> addi r1,#-1")
    a.emit(single16(or_(R0, R4)), "or r0,r4 || nop")
    a.bnez(R1, "r_loop", "bnez r1,r_loop")
    a.emit(pair(addi(R5, 1), jmp(LR)), "addi r5,#1 -> jmp lr")

    # --- hpi_read_locked: IRQ lock + 0x4F3EC(0x100000, r5=dst, r6=dsp_src, r7=r10) + flush + unlock ---
    # Relies on verified ROM behavior: 0x39C40 preserves r5,r6,r7; 0x4F3EC preserves r4.
    a.label("hpi_read_locked")
    a.emit(pair(st_predec(LR, SP), mv(R7, R10)), "st lr,@-sp -> mv r7,r10")
    a.bl(SYM_IRQ_LOCK, "bl.l IRQ_lock (0x39C40)")
    a.emit(ld24(R4, HPI_BASE), "ld24 r4,#0x100000")
    a.bl(SYM_HPI_READ_ALIGNED, "bl.l hpi_read_aligned (0x4F3EC)")
    a.emit(single16(ldi8(R0, 0)), "ldi8 r0,#0 || nop")
    a.emit(st_disp(R0, 0x8, R4), "st r0,@(0x8,r4)    ; HPIA=0")
    a.emit(ld_disp(R0, 0x1C, R4), "ld r0,@(0x1C,r4)   ; HPID fixed read flush")
    a.bl(SYM_IRQ_UNLOCK, "bl.l IRQ_unlock (0x39C74)")
    a.emit(pair(ld_postinc(LR, SP), jmp(LR)), "ld lr,@sp+ -> jmp lr")

    raw, listing = a.assemble()
    return raw, a.labels, listing


# ---------------------------------------------------------------------------
# Assemble Cave 2 (0x08BFF8..0x08C17F, 392 B):
#   handler_35 (RequestUpload) + handler_36 (TransferData)
# ---------------------------------------------------------------------------

def build_cave2(cave1_syms: Dict[str, int]) -> Tuple[bytes, Dict[str, int], List[Tuple[int, int, str]]]:
    a = Asm(CAVE2_START, CAVE2_SIZE, externs=cave1_syms)

    # --- handler_35: UDS 0x35 RequestUpload (r4 = DescMsgContext) ---
    a.label("handler_35")
    a.emit(pair(st_predec(R8, SP), st_predec(LR, SP)), "st r8,@-sp -> st lr,@-sp")
    a.emit(pair(mv(R8, R4), ld_ind(R5, R4)), "mv r8,r4 -> ld r5,@r4  ; r5=reqData")
    a.emit(lduh_disp(R0, 0x4, R8), "lduh r0,@(0x4,r8)  ; reqDataLen")
    a.emit(pair(ldi8(R1, 10), ldub_ind(R2, R5)), "ldi8 r1,#10 -> ldub r2,@r5 ; r2=dfi")
    a.bne(R0, R1, "u_nrc13", "bne r0,r1,u_nrc13")
    a.emit(pair(addi(R5, 1), ldub_ind(R0, R5)), "addi r5,#1 -> ldub r0,@r5  ; r0=alfi")
    a.emit(pair(addi(R5, 1), ldi8(R1, 0x44)), "addi r5,#1 -> ldi8 r1,#0x44")
    a.bne(R0, R1, "u_nrc31", "bne r0,r1,u_nrc31")
    a.bl("read_be32", "bl.l read_be32 ; r0=addr")
    a.emit(single16(mv(R3, R0)), "mv r3,r0 || nop")
    a.bl("read_be32", "bl.l read_be32 ; r0=size")
    a.emit(pair(mv(R6, R0), or_(R0, R3)), "mv r6,r0 -> or r0,r3")
    a.emit(and3(R0, R0, 3), "and3 r0,r0,#3")
    a.bnez(R0, "u_nrc31", "bnez r0,u_nrc31 ; require 4B align addr & size")
    a.emit(pair(mv(R7, R3), add(R7, R6)), "mv r7,r3 -> add r7,r6 ; r7=end")
    a.pair_left_bnc(cmpu(R3, R7), "u_nrc31", "cmpu r3,r7 -> bnc.s u_nrc31 ; size!=0 & no wrap")
    a.emit(pair(ldi8(R0, 1), ldi8(R1, 2)), "ldi8 r0,#1 -> ldi8 r1,#2")
    a.bne(R2, R0, "u_dfi2", "bne r2,r0,u_dfi2")
    # DFI == 0x01: M32R RAM [0x00800000, 0x00830000] OR Flash [0x00010000, 0x000F4E38]
    a.emit(ld24(R0, 0x800000), "ld24 r0,#0x800000")
    a.pair_left_bc(cmpu(R3, R0), "u_flash", "cmpu r3,r0 -> bc.s u_flash")
    a.emit(ld24(R0, 0x830000), "ld24 r0,#0x830000")
    a.pair_left_bnc(cmpu(R0, R7), "u_ok", "cmpu r0,r7 -> bnc.s u_ok")
    a.label("u_flash")
    a.emit(ld24(R0, 0x010000), "ld24 r0,#0x010000")
    a.pair_left_bc(cmpu(R3, R0), "u_nrc31", "cmpu r3,r0 -> bc.s u_nrc31")
    a.emit(ld24(R0, 0x0F4E38), "ld24 r0,#0x0F4E38")
    a.pair_left_bc(cmpu(R0, R7), "u_nrc31", "cmpu r0,r7 -> bc.s u_nrc31")
    a.bra_short("u_ok", "bra.s u_ok || nop")
    # DFI == 0x02: DSP DDR2 [0x80000000, 0x82000000] OR L2 [0x10800000, 0x10820000]
    a.label("u_dfi2")
    a.bne(R2, R1, "u_nrc31", "bne r2,r1,u_nrc31")
    a.emit(seth(R0, 0x8000), "seth r0,#0x8000")
    a.pair_left_bc(cmpu(R3, R0), "u_l2", "cmpu r3,r0 -> bc.s u_l2")
    a.emit(seth(R0, 0x8200), "seth r0,#0x8200")
    a.pair_left_bnc(cmpu(R0, R7), "u_ok", "cmpu r0,r7 -> bnc.s u_ok")
    a.label("u_l2")
    a.emit(seth(R0, 0x1080), "seth r0,#0x1080")
    a.pair_left_bc(cmpu(R3, R0), "u_nrc31", "cmpu r3,r0 -> bc.s u_nrc31")
    a.emit(seth(R0, 0x1082), "seth r0,#0x1082")
    a.pair_left_bc(cmpu(R0, R7), "u_nrc31", "cmpu r0,r7 -> bc.s u_nrc31")
    # Store state at 0x0082F800 & build positive response [0x20, 0x00, 0x9E]
    a.label("u_ok")
    a.emit(ld24(R1, STATE_ADDR), "ld24 r1,#0x82F800")
    a.emit(seth(R0, 0x0100), "seth r0,#0x0100")
    a.emit(or3(R0, R0, 0x0100), "or3 r0,r0,#0x0100  ; 0x01_00_01_00")
    a.emit(pair(slli(R2, 16), or_(R0, R2)), "slli r2,#16 -> or r0,r2 ; [1,dfi,1,0]")
    a.emit(pair(st_ind(R0, R1), ldi8(R2, 0x20)), "st r0,@r1 -> ldi8 r2,#0x20")
    a.emit(st_disp(R3, 0x4, R1), "st r3,@(0x4,r1)    ; cur_addr")
    a.emit(st_disp(R6, 0x8, R1), "st r6,@(0x8,r1)    ; remaining")
    a.emit(st_disp(R6, 0xC, R1), "st r6,@(0xC,r1)    ; total_size")
    a.emit(ld_disp(R5, 0x8, R8), "ld r5,@(0x8,r8)    ; resData=0x808EE7")
    a.emit(pair(stb_ind(R2, R5), ldi8(R2, 3)), "stb r2,@r5 -> ldi8 r2,#3")
    a.emit(ldi16(R0, 0x009E), "ldi16 r0,#0x009E   ; maxBlockLen=158")
    a.emit(sth_disp(R0, 0x1, R5), "sth r0,@(0x1,r5)   ; 0x808EE8 (aligned)")
    a.emit(sth_disp(R2, 0xC, R8), "sth r2,@(0xC,r8)   ; resDataLen=3")
    a.bra_short("u_done", "bra.s u_done || nop")
    a.label("u_nrc13")
    a.pair_left_bra(ldi8(R4, 0x13), "u_err", "ldi8 r4,#0x13 -> bra.s u_err")
    a.label("u_nrc31")
    a.emit(single16(ldi8(R4, 0x31)), "ldi8 r4,#0x31 || nop")
    a.label("u_err")
    a.bl(SYM_DESC_SET_NEG_RES, "bl.l DescSetNegResponse")
    a.label("u_done")
    a.emit(pair(ld_postinc(LR, SP), ld_postinc(R8, SP)), "ld lr,@sp+ -> ld r8,@sp+")
    a.bra_long(SYM_DESC_PROC_DONE, "bra.l DescProcessingDone")

    # --- handler_36: UDS 0x36 TransferData (r4 = DescMsgContext) ---
    a.label("handler_36")
    a.emit(pair(st_predec(R8, SP), st_predec(R9, SP)), "st r8,@-sp -> st r9,@-sp")
    a.emit(pair(st_predec(R10, SP), st_predec(LR, SP)), "st r10,@-sp -> st lr,@-sp")
    a.emit(pair(mv(R8, R4), ld_ind(R5, R4)), "mv r8,r4 -> ld r5,@r4  ; r5=reqData")
    a.emit(lduh_disp(R0, 0x4, R8), "lduh r0,@(0x4,r8)  ; reqDataLen")
    a.emit(pair(ldi8(R1, 1), ldub_ind(R3, R5)), "ldi8 r1,#1 -> ldub r3,@r5 ; r3=seq")
    a.bne(R0, R1, "t_nrc13", "bne r0,r1,t_nrc13")
    a.emit(ld24(R9, STATE_ADDR), "ld24 r9,#0x82F800")
    a.emit(ld_disp(R2, 0x8, R9), "ld r2,@(0x8,r9)    ; remaining")
    a.beqz(R2, "t_nrc24", "beqz r2,t_nrc24")
    a.emit(ldi16(R10, 156), "ldi16 r10,#156     ; max chunk 0x9C")
    a.emit(pair(ldub_ind(R0, R9), cmpu(R2, R10)), "ldub r0,@r9 -> cmpu r2,r10 ; C=(rem<156)")
    a.bne(R0, R1, "t_nrc24", "bne r0,r1,t_nrc24  ; active!=1")
    a.emit(ldub_disp(R0, 0x2, R9), "ldub r0,@(0x2,r9)  ; expected_seq")
    a.bne(R3, R0, "t_nrc73", "bne r3,r0,t_nrc73")
    # C flag is intact from cmpu r2, r10: if rem >= 156 (!C), skip mv r10, r2
    a.emit(pair(bnc_s(1), mv(R10, R2)), "bnc.s +4 -> mv r10,r2 ; r10=min(rem,156)")
    a.emit(ld_disp(R5, 0x8, R8), "ld r5,@(0x8,r8)    ; resData=0x808EE7")
    a.emit(pair(stb_ind(R3, R5), addi(R5, 1)), "stb r3,@r5 -> addi r5,#1 ; dst=0x808EE8")
    a.emit(ld_disp(R6, 0x4, R9), "ld r6,@(0x4,r9)    ; cur_addr")
    a.emit(ldub_disp(R0, 0x1, R9), "ldub r0,@(0x1,r9)  ; mode")
    a.bne(R0, R1, "t_hpi", "bne r0,r1,t_hpi    ; mode!=1 -> HPI")
    # Mode 1: M32R RAM/Flash direct 32-bit copy
    a.emit(pair(mv(R7, R10), srli(R7, 2)), "mv r7,r10 -> srli r7,#2 ; words")
    a.label("t_loop")
    a.emit(pair(ld_postinc(R0, R6), st_ind(R0, R5)), "ld r0,@r6+ -> st r0,@r5")
    a.emit(pair(addi(R5, 4), addi(R7, -1)), "addi r5,#4 -> addi r7,#-1")
    a.bnez(R7, "t_loop", "bnez r7,t_loop")
    a.bra_short("t_upd", "bra.s t_upd || nop")
    # Mode 2: DSP DDR2/L2 HPI block read (IRQ-locked + OEM HPIA=0 flush)
    a.label("t_hpi")
    a.bl("hpi_read_locked", "bl.l hpi_read_locked")
    # Update state & resDataLen = 1 + chunk
    a.label("t_upd")
    a.emit(ld_disp(R0, 0x4, R9), "ld r0,@(0x4,r9)    ; cur_addr")
    a.emit(ld_disp(R1, 0x8, R9), "ld r1,@(0x8,r9)    ; remaining")
    a.emit(ldub_disp(R2, 0x2, R9), "ldub r2,@(0x2,r9)  ; expected_seq")
    a.emit(pair(add(R0, R10), sub(R1, R10)), "add r0,r10 -> sub r1,r10")
    a.emit(pair(addi(R2, 1), addi(R10, 1)), "addi r2,#1 -> addi r10,#1")
    a.emit(st_disp(R0, 0x4, R9), "st r0,@(0x4,r9)")
    a.emit(st_disp(R1, 0x8, R9), "st r1,@(0x8,r9)")
    a.emit(stb_disp(R2, 0x2, R9), "stb r2,@(0x2,r9)   ; (seq+1)&0xFF")
    a.emit(sth_disp(R10, 0xC, R8), "sth r10,@(0xC,r8)  ; resDataLen=1+chunk")
    a.bra_short("t_done", "bra.s t_done || nop")
    a.label("t_nrc13")
    a.pair_left_bra(ldi8(R4, 0x13), "t_err", "ldi8 r4,#0x13 -> bra.s t_err")
    a.label("t_nrc24")
    a.pair_left_bra(ldi8(R4, 0x24), "t_err", "ldi8 r4,#0x24 -> bra.s t_err")
    a.label("t_nrc73")
    a.emit(single16(ldi8(R4, 0x73)), "ldi8 r4,#0x73 || nop")
    a.label("t_err")
    a.bl(SYM_DESC_SET_NEG_RES, "bl.l DescSetNegResponse")
    a.label("t_done")
    a.emit(pair(ld_postinc(LR, SP), ld_postinc(R10, SP)), "ld lr,@sp+ -> ld r10,@sp+")
    a.emit(pair(ld_postinc(R9, SP), ld_postinc(R8, SP)), "ld r9,@sp+ -> ld r8,@sp+")
    a.bra_long(SYM_DESC_PROC_DONE, "bra.l DescProcessingDone")

    raw, listing = a.assemble()
    return raw, a.labels, listing


def parse_patch_ranges(text: str) -> List[Tuple[int, bytes]]:
    out = []
    for line in text.splitlines():
        s = line.strip()
        if not s or s.startswith("#") or s.startswith("//"):
            continue
        parts = s.split()
        addr = int(parts[0], 16)
        data = bytes.fromhex("".join(parts[1:]))
        out.append((addr, data))
    return out


def verify_no_overlap(ranges: List[Tuple[int, bytes]]) -> None:
    covered = []
    for addr, data in ranges:
        lo, hi = addr, addr + len(data)
        for o_lo, o_hi in covered:
            assert hi <= o_lo or lo >= o_hi, (
                f"PATCH OVERLAP: [0x{lo:08X}..0x{hi:08X}) vs [0x{o_lo:08X}..0x{o_hi:08X})"
            )
        covered.append((lo, hi))


def fmt_hex_words(b: bytes) -> str:
    if len(b) % 4 == 0:
        return " ".join(b[i:i+4].hex() for i in range(0, len(b), 4))
    return b.hex()


def main() -> None:
    # Verify stock table bytes before patching
    exe = EXE_BIN.read_bytes()
    base = 0x10000
    expected_stock = {
        0x000D9FFB: b"\x20",
        0x000DA003: b"\x20",
        0x000DA1E4: bytes.fromhex("00032E40"),
        0x000DA1EC: b"\x2E",
        0x000DA1F4: bytes.fromhex("00032E50"),
        0x000DA1FC: b"\x2E",
        0x000DA204: bytes.fromhex("00032E98"),
    }
    for addr, exp in expected_stock.items():
        got = exe[addr - base : addr - base + len(exp)]
        assert got == exp, f"stock mismatch @ 0x{addr:08X}: got {got.hex()}, expected {exp.hex()}"

    cave1_bytes, cave1_syms, cave1_lst = build_cave1()
    cave2_bytes, cave2_syms, cave2_lst = build_cave2(cave1_syms)

    h35 = cave2_syms["handler_35"]
    h36 = cave2_syms["handler_36"]
    h37 = cave1_syms["handler_37"]

    print(f"Cave 1 (0x{CAVE1_START:08X}): {len(cave1_bytes)} / {CAVE1_SIZE} bytes")
    print(f"  handler_37      = 0x{h37:08X}")
    print(f"  read_be32       = 0x{cave1_syms['read_be32']:08X}")
    print(f"  hpi_read_locked = 0x{cave1_syms['hpi_read_locked']:08X}")
    print(f"Cave 2 (0x{CAVE2_START:08X}): {len(cave2_bytes)} / {CAVE2_SIZE} bytes")
    print(f"  handler_35      = 0x{h35:08X}")
    print(f"  handler_36      = 0x{h36:08X}")

    fg_entries: List[Tuple[int, bytes, str]] = [
        (0x000D9FFB, b"\xF0", "0x36 slot 10 session mask: 0x20 -> 0xF0 (Default+Extended+Prog)"),
        (0x000DA003, b"\xF0", "0x37 slot 11 session mask: 0x20 -> 0xF0 (Default+Extended+Prog)"),
        (0x000DA1E4, struct.pack(">I", h35), f"0x35 hIdx 26 handler ptr -> 0x{h35:08X} (was 0x00032E40)"),
        (0x000DA1EC, b"\xFE", "0x36 hIdx 27 session+sec mask: 0x2E -> 0xFE"),
        (0x000DA1F4, struct.pack(">I", h36), f"0x36 hIdx 27 handler ptr -> 0x{h36:08X} (was 0x00032E50)"),
        (0x000DA1FC, b"\xFE", "0x37 hIdx 28 session+sec mask: 0x2E -> 0xFE"),
        (0x000DA204, struct.pack(">I", h37), f"0x37 hIdx 28 handler ptr -> 0x{h37:08X} (was 0x00032E98)"),
        (CAVE1_START, cave1_bytes, f"Cave 1 (0x{CAVE1_START:08X}..0x{CAVE1_START+len(cave1_bytes)-1:08X}, {len(cave1_bytes)} B): handler_37 + read_be32 + hpi_read_locked"),
        (CAVE2_START, cave2_bytes, f"Cave 2 (0x{CAVE2_START:08X}..0x{CAVE2_START+len(cave2_bytes)-1:08X}, {len(cave2_bytes)} B): handler_35 + handler_36"),
    ]

    verify_no_overlap([(a, b) for a, b, _ in fg_entries])

    lines = [
        "# Focus Mk3.5 IPMA (F1FT-14F397-AG) Raw Frame Grabber Patch",
        "# Generated by tools/m32r/build_framegrabber_patch.py",
        "# UDS 0x35 RequestUpload + 0x36 TransferData (156 B/block) + 0x37 RequestTransferExit",
        "# Windows: DFI=0x01 M32R RAM/Flash direct; DFI=0x02 DSP DDR2/L2 via HPI 0x4F3EC (IRQ-locked + flush)",
        f"# Handlers: 0x35=0x{h35:08X}, 0x36=0x{h36:08X}, 0x37=0x{h37:08X} | RAM state: 0x{STATE_ADDR:08X} (16 B)",
    ]
    for addr, data, comment in fg_entries:
        lines.append(f"# {comment}")
        lines.append(f"0x{addr:08X}  {fmt_hex_words(data)}")
    fg_text = "\n".join(lines) + "\n"
    OUT_STANDALONE.write_text(fg_text, encoding="utf-8")
    print(f"Wrote {OUT_STANDALONE} ({sum(len(b) for _, b, _ in fg_entries)} patched bytes)")

    # Combined Tier 0 + Raw Frame Grabber patch (assert zero overlap!)
    tier0_text = TIER0_PATCH.read_text(encoding="utf-8")
    tier0_ranges = parse_patch_ranges(tier0_text)
    all_ranges = tier0_ranges + [(a, b) for a, b, _ in fg_entries]
    verify_no_overlap(all_ranges)

    combined_text = (
        "# Combined Focus Mk3.5 IPMA Patch: Tier 0 HS 0x298 Hook + Raw Frame Grabber (UDS 0x35/0x36/0x37)\n"
        "# Generated by tools/m32r/build_framegrabber_patch.py (verified ZERO address overlap)\n"
        "#\n"
        "# === Part 1: Tier 0 HS 0x298 Hook (0x2548C + 0x1013C..0x101D7) ===\n"
        + tier0_text.rstrip()
        + "\n#\n# === Part 2: Raw Frame Grabber (0x32E40 + 0x8BFF8 + Desc table) ===\n"
        + fg_text
    )
    OUT_COMBINED.write_text(combined_text, encoding="utf-8")
    print(
        f"Wrote {OUT_COMBINED} ({sum(len(b) for _, b in all_ranges)} patched bytes total, 0 overlaps)"
    )

    print("\n--- Disassembly Listing (Cave 1) ---")
    for pc, w, note in cave1_lst:
        print(f"  0x{pc:08X}: {w:08X}  {note}")
    print("\n--- Disassembly Listing (Cave 2) ---")
    for pc, w, note in cave2_lst:
        print(f"  0x{pc:08X}: {w:08X}  {note}")


if __name__ == "__main__":
    main()
