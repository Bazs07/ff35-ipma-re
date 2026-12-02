"""
c64sim.py -- minimal cycle-level TMS320C64x+ interpreter for the TPF cave code.

Scope: exactly the instruction subset that TI cl6x 8.3.12 emitted for
src/tpf_dsp.c (built with --no_compress --disable_software_pipeline). Any
other opcode / operand form raises NotImplementedError, so an unexpected
compiler output can never be silently "simulated".

Input is the TI dis6x listing of the linked .out (so decoding is done by TI's
own disassembler; this module only implements execution semantics):
  * execute packets via the '||' parallel marker, all sources read at the
    start of the cycle, results written at the end of their latency
    (1-cycle ops: 0 delay slots, LD*: 4, MPY32/MPYLI: 3, branch: 5),
  * multi-cycle NOP / BNOP / ADDKPC NOP counts, terminated early by a
    landing branch,
  * nested branches in delay slots,
  * conditional execution on A0/A1/A2/B0/B1/B2,
  * strict memory map: every load/store must fall inside a declared region
    and stores only inside writable regions, otherwise MemoryFault.
External functions are Python stubs entered when the PC reaches their
address; on return all caller-saved registers are scrambled so the cave code
cannot rely on them (C6000 EABI).
"""
from __future__ import annotations

import random
import re
import struct
from dataclasses import dataclass
from typing import Callable, Dict, List, Optional, Tuple

U32 = 0xFFFFFFFF


class MemoryFault(Exception):
    pass


class SimError(Exception):
    pass


def s32(x: int) -> int:
    x &= U32
    return x - (1 << 32) if x & 0x80000000 else x


def s16(x: int) -> int:
    x &= 0xFFFF
    return x - 0x10000 if x & 0x8000 else x


@dataclass
class Region:
    base: int
    size: int
    data: bytearray
    writable: bool
    name: str


class Memory:
    def __init__(self) -> None:
        self.regions: List[Region] = []
        self.writes: Dict[str, int] = {}

    def add(self, base: int, size: int, writable: bool, name: str, init: Optional[bytes] = None) -> Region:
        data = bytearray(size) if init is None else bytearray(init.ljust(size, b"\0"))
        r = Region(base, size, data, writable, name)
        self.regions.append(r)
        return r

    def _find(self, addr: int, n: int) -> Region:
        for r in self.regions:
            if r.base <= addr and addr + n <= r.base + r.size:
                return r
        raise MemoryFault(f"access 0x{addr:08X}+{n} outside every mapped region")

    def read(self, addr: int, n: int) -> bytes:
        r = self._find(addr, n)
        o = addr - r.base
        return bytes(r.data[o:o + n])

    def write(self, addr: int, b: bytes) -> None:
        r = self._find(addr, len(b))
        if not r.writable:
            raise MemoryFault(f"store to read-only region {r.name} @0x{addr:08X}")
        o = addr - r.base
        r.data[o:o + len(b)] = b
        self.writes[r.name] = self.writes.get(r.name, 0) + 1

    def rd32(self, a: int) -> int:
        return struct.unpack("<I", self.read(a, 4))[0]

    def wr32(self, a: int, v: int) -> None:
        self.write(a, struct.pack("<I", v & U32))


@dataclass
class Insn:
    addr: int
    word: int
    par: bool
    cond: Optional[Tuple[bool, str]]
    op: str        # base mnemonic
    unit: str
    args: List[str]
    text: str


LINE_RE = re.compile(
    r"^([0-9a-f]{8})\s+([0-9a-f]{8})\s+(\|\|)?\s*(?:\[\s*(!?)\s*([AB][0-2])\s*\])?\s*([A-Z][A-Z0-9]*)(?:\.(\S+))?\s*(.*)$")


def split_args(s: str) -> List[str]:
    out, depth, cur = [], 0, ""
    for ch in s:
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth -= 1
        if ch == "," and depth == 0:
            out.append(cur.strip())
            cur = ""
        else:
            cur += ch
    if cur.strip():
        out.append(cur.strip())
    return out


def parse_listing(path: str) -> Dict[int, Insn]:
    insns: Dict[int, Insn] = {}
    for line in open(path, encoding="utf-8", errors="replace"):
        m = LINE_RE.match(line.rstrip())
        if not m:
            continue
        addr = int(m.group(1), 16)
        cond = (m.group(4) == "!", m.group(5)) if m.group(5) else None
        insns[addr] = Insn(addr, int(m.group(2), 16), bool(m.group(3)), cond, m.group(6),
                           m.group(7) or "", split_args(m.group(8)), line.rstrip())
    return insns


REG_RE = re.compile(r"^[AB]([0-9]|[12][0-9]|3[01])$")
TARGET_RE = re.compile(r"= 0x([0-9a-f]+)\)")
MEM_RE = re.compile(r"^\*(\+\+|--|\+|-)?([AB]\d+)(\+\+|--)?(?:\[([^\]]+)\]|\(([^)]+)\))?$")


def is_reg(t: str) -> bool:
    return bool(REG_RE.match(t))


def imm(t: str) -> int:
    t = t.strip()
    if t.startswith("0x") or t.startswith("-0x"):
        return int(t, 16) & U32
    return int(t, 10) & U32


class Cpu:
    LAT = {"LDW": 4, "LDNDW": 4, "LDDW": 4, "MPY32": 3, "MPYLI": 3}
    CALLER_SAVED = [f"A{i}" for i in list(range(0, 10)) + list(range(16, 32))] + \
                   [f"B{i}" for i in list(range(0, 10)) + list(range(16, 32))]

    def __init__(self, insns: Dict[int, Insn], mem: Memory, stubs: Dict[int, Callable[["Cpu"], None]],
                 seed: int = 1) -> None:
        self.insns, self.mem, self.stubs = insns, mem, stubs
        self.r: Dict[str, int] = {f"{s}{i}": 0 for s in "AB" for i in range(32)}
        self.pending: List[Tuple[int, str, int]] = []   # (due_cycle, reg, value)
        self.branches: List[Tuple[int, int]] = []       # (due_cycle, target)
        self.landed_target: Optional[int] = None
        self.cycle = 0
        self.rng = random.Random(seed)
        self.trace_ops: Dict[str, int] = {}

    # ---------------------------------------------------------------- helpers
    def val(self, t: str) -> int:
        return self.r[t] if is_reg(t) else imm(t)

    def sched(self, reg: str, value: int, lat: int) -> None:
        due = self.cycle + lat
        for d, rg, _ in self.pending:
            if d == due and rg == reg:
                raise SimError(f"double write of {reg} in cycle {due}")
        self.pending.append((due, reg, value & U32))

    def end_cycle(self) -> bool:
        """Apply writes due now; return True if a branch lands now."""
        still = []
        for d, rg, v in self.pending:
            if d <= self.cycle:
                self.r[rg] = v
            else:
                still.append((d, rg, v))
        self.pending = still
        self.cycle += 1
        due = [b for b in self.branches if b[0] < self.cycle]
        if len(due) > 1:
            raise SimError("two branches land in the same cycle")
        if due:
            self.branches.remove(due[0])
            self.landed_target = due[0][1]
            return True
        return False

    def flush(self) -> None:
        for _, rg, v in sorted(self.pending):
            self.r[rg] = v
        self.pending = []

    def cond_ok(self, ins: Insn) -> bool:
        if ins.cond is None:
            return True
        neg, rg = ins.cond
        nz = self.r[rg] != 0
        return (not nz) if neg else nz

    def ea(self, operand: str, size: int, upd: List[Tuple[str, int]]) -> int:
        m = MEM_RE.match(operand)
        if not m:
            raise NotImplementedError(f"addressing mode {operand}")
        pre, base, post, idx, boff = m.groups()
        b = self.r[base]
        if idx is not None:
            off = (self.r[idx] if is_reg(idx) else imm(idx)) * size
        elif boff is not None:
            off = imm(boff)
        else:
            off = 0
        off &= U32
        if pre == "+":
            return (b + off) & U32
        if pre == "-":
            return (b - off) & U32
        if pre == "++":
            nb = (b + off) & U32
            upd.append((base, nb))
            return nb
        if pre == "--":
            nb = (b - off) & U32
            upd.append((base, nb))
            return nb
        if post == "++":
            upd.append((base, (b + off) & U32))
            return b
        if post == "--":
            upd.append((base, (b - off) & U32))
            return b
        if pre is None and post is None:
            return (b + off) & U32
        raise NotImplementedError(operand)

    @staticmethod
    def pair(t: str) -> Tuple[str, str]:
        hi, lo = t.split(":")
        return hi, lo

    # ---------------------------------------------------------------- execute
    def exec_insn(self, ins: Insn, upd: List[Tuple[str, int]]) -> int:
        """Execute one instruction (sources = start-of-cycle values). Returns NOP cycles requested."""
        op, a = ins.op, ins.args
        self.trace_ops[op] = self.trace_ops.get(op, 0) + 1
        if op == "NOP":
            return (imm(a[0]) if a else 1) - 1
        if not self.cond_ok(ins):
            return imm(a[-1]) if op in ("BNOP", "ADDKPC") else 0
        V = self.val
        if op == "MVK":
            self.sched(a[1], imm(a[0]), 0)
        elif op == "MVKH":
            self.sched(a[1], (self.r[a[1]] & 0xFFFF) | (imm(a[0]) & 0xFFFF0000), 0)
        elif op == "MV":
            self.sched(a[1], V(a[0]), 0)
        elif op == "ADD":
            self.sched(a[2], V(a[0]) + V(a[1]), 0)
        elif op == "SUB":
            self.sched(a[2], V(a[0]) - V(a[1]), 0)
        elif op == "ADDK":
            self.sched(a[1], self.r[a[1]] + imm(a[0]), 0)
        elif op == "ADDAW":
            self.sched(a[2], V(a[0]) + (V(a[1]) << 2), 0)
        elif op in ("AND", "OR", "XOR"):
            x, y = V(a[0]), V(a[1])
            self.sched(a[2], x & y if op == "AND" else (x | y if op == "OR" else x ^ y), 0)
        elif op in ("CMPEQ", "CMPLT", "CMPGT", "CMPLTU", "CMPGTU"):
            x, y = V(a[0]), V(a[1])
            if op == "CMPEQ":
                res = x == y
            elif op == "CMPLT":
                res = s32(x) < s32(y)
            elif op == "CMPGT":
                res = s32(x) > s32(y)
            elif op == "CMPLTU":
                res = x < y
            else:
                res = x > y
            self.sched(a[2], int(res), 0)
        elif op == "SHL":
            n = V(a[1]) & 0x3F
            self.sched(a[2], 0 if n >= 32 else (V(a[0]) << n), 0)
        elif op == "SHR":
            n = min(V(a[1]) & 0x3F, 31)
            self.sched(a[2], s32(V(a[0])) >> n, 0)
        elif op == "SHRU":
            n = V(a[1]) & 0x3F
            self.sched(a[2], 0 if n >= 32 else (V(a[0]) >> n), 0)
        elif op == "SET":
            lo, hi = imm(a[1]), imm(a[2])
            mask = 0
            for bit in range(lo, hi + 1):
                mask |= 1 << bit
            self.sched(a[3], V(a[0]) | mask, 0)
        elif op == "MPY32":
            if ":" in a[2]:
                raise NotImplementedError("MPY32 pair form")
            self.sched(a[2], s32(V(a[0])) * s32(V(a[1])), self.LAT[op])
        elif op == "MPYLI":
            hi, lo = self.pair(a[2])
            p = (s16(V(a[0])) * s32(V(a[1]))) & 0xFFFFFFFFFFFFFFFF
            self.sched(lo, p & U32, self.LAT[op])
            self.sched(hi, (p >> 32) & U32, self.LAT[op])
        elif op in ("LDW", "LDNDW", "LDDW"):
            size = 4 if op == "LDW" else 8
            addr = self.ea(a[0], size, upd)
            if op in ("LDW", "LDDW") and addr % size:
                raise MemoryFault(f"misaligned {op} 0x{addr:08X}")
            raw = self.mem.read(addr, size)
            if size == 4:
                self.sched(a[1], struct.unpack("<I", raw)[0], self.LAT[op])
            else:
                hi, lo = self.pair(a[1])
                l, h = struct.unpack("<II", raw)
                self.sched(lo, l, self.LAT[op])
                self.sched(hi, h, self.LAT[op])
        elif op in ("STW", "STNDW", "STDW"):
            size = 4 if op == "STW" else 8
            addr = self.ea(a[1], size, upd)
            if op in ("STW", "STDW") and addr % size:
                raise MemoryFault(f"misaligned {op} 0x{addr:08X}")
            if size == 4:
                data = struct.pack("<I", self.r[a[0]])
            else:
                hi, lo = self.pair(a[0])
                data = struct.pack("<II", self.r[lo], self.r[hi])
            self._stores.append((addr, data))
        elif op in ("B", "BNOP"):
            tgt = a[0]
            if is_reg(tgt):
                target = self.r[tgt]
            else:
                m = TARGET_RE.search(tgt)
                if not m:
                    raise NotImplementedError(f"branch target {tgt}")
                target = int(m.group(1), 16)
            self.branches.append((self.cycle + 5, target))
            return imm(a[1]) if op == "BNOP" else 0
        elif op == "ADDKPC":
            m = TARGET_RE.search(a[0])
            self.sched(a[1], int(m.group(1), 16), 0)
            return imm(a[2])
        else:
            raise NotImplementedError(f"opcode {op}: {ins.text}")
        return 0

    def packet_at(self, pc: int) -> List[Insn]:
        if pc not in self.insns:
            raise SimError(f"no instruction at 0x{pc:08X}")
        pk = [self.insns[pc]]
        a = pc + 4
        while a in self.insns and self.insns[a].par:
            pk.append(self.insns[a])
            a += 4
        return pk

    def run(self, entry: int, exit_pc: int, max_cycles: int = 200000) -> int:
        pc = entry
        start = self.cycle
        while True:
            if pc == exit_pc:
                if self.branches:
                    raise SimError("returned with a pending branch")
                self.flush()
                return self.cycle - start
            if pc in self.stubs:
                if self.branches:
                    raise SimError("stub entered with a pending branch")
                self.flush()
                ret = self.r["B3"]
                self.stubs[pc](self)
                for rg in self.CALLER_SAVED:       # EABI: callee may clobber these
                    self.r[rg] = self.rng.getrandbits(32)
                self.cycle += 20
                pc = ret
                continue
            if self.cycle - start > max_cycles:
                raise SimError("cycle limit exceeded")
            pk = self.packet_at(pc)
            nxt = pk[-1].addr + 4
            upd: List[Tuple[str, int]] = []
            self._stores: List[Tuple[int, bytes]] = []
            nops = 0
            for ins in pk:
                nops = max(nops, self.exec_insn(ins, upd))
            for addr, data in self._stores:
                self.mem.write(addr, data)
            for rg, v in upd:
                self.sched(rg, v, 0)
            landed = self.end_cycle()
            for _ in range(nops):
                if landed:
                    break
                landed = self.end_cycle()
            if landed:
                pc = self.landed_target
                self.landed_target = None
            else:
                pc = nxt
