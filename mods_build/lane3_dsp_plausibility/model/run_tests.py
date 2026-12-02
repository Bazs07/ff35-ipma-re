"""
run_tests.py -- three-way bit-exact verification of the TSR plausibility filter.

  (1) model/tpf_model.py            Python reference (normative)
  (2) host/tpf_host.dll             src/tpf_core.h compiled by gcc (ctypes)
  (3) build/tpf_dsp.out             the actual C64x+ cave binary, executed
                                    instruction-by-instruction by c64sim.py
                                    through the real hook entry 0x81300000

For every frame of every scenario the published table, the 272-B state and
the 64-B telemetry must be identical in (1),(2),(3). On top, scenario-level
semantic assertions check the intended behaviour, and the simulator checks
ABI/memory safety (callee-saved registers, SP, no write outside the 3 DDR
buffers + own stack, stock table read-only, publisher always called once).

Usage: python -B run_tests.py [--log ../logs/test_report.txt] [--vectors ../logs/vectors.jsonl]
"""
from __future__ import annotations

import argparse
import ctypes
import json
import os
import pathlib
import random
import struct
import sys
from typing import Dict, List, Optional, Tuple

HERE = pathlib.Path(__file__).resolve().parent
LANE = HERE.parent
BUILD_DIR = pathlib.Path(os.environ.get("TPF_BUILD_DIR", str(LANE / "build")))
HOST_DLL = pathlib.Path(os.environ.get("TPF_HOST_DLL", str(LANE / "host" / "tpf_host.dll")))
sys.path.insert(0, str(HERE))

import tpf_model as M  # noqa: E402
from c64sim import Cpu, Memory, MemoryFault, SimError, parse_listing  # noqa: E402

U32 = 0xFFFFFFFF
STOCK_TBL = 0x8080E820
TS_PTR = 0x8080EB8C
AUX_PTR = 0x8080EB90
OUT_TBL = 0x80C80000
STATE = 0x80C80400
TELEM = 0x80C80800
VEGO = 0x80A54B94
VEGO_VALID = 0x80A54BB0
PUBLISH = 0x811BDCC0
BCACHE = 0x8121BA10
HOOK = 0x81300000
EXIT = 0xC0DE0000
SP0 = 0x10808000
CALLEE_SAVED = [f"A{i}" for i in range(10, 16)] + [f"B{i}" for i in range(10, 15)]

LOG: List[str] = []


def log(s: str = "") -> None:
    print(s)
    LOG.append(s)


def kmh(v: float) -> int:
    return M.f32_bits(v / 3.6)


# ------------------------------------------------------------------ host DLL
class Host:
    def __init__(self) -> None:
        self.dll = ctypes.CDLL(str(HOST_DLL))
        self.dll.tpf_host_filter.restype = ctypes.c_uint32
        self.dll.tpf_host_sizes.restype = ctypes.c_uint32
        sizes = self.dll.tpf_host_sizes()
        assert sizes == (272 << 16) | 64, hex(sizes)
        self.state = (ctypes.c_uint32 * 68)()
        self.telem = (ctypes.c_uint32 * 16)()

    def load(self, st_words: List[int], tm_words: List[int]) -> None:
        for i, w in enumerate(st_words):
            self.state[i] = w
        for i, w in enumerate(tm_words):
            self.telem[i] = w

    def step(self, tbl: List[int], v_bits: int, v_valid: int) -> List[int]:
        inp = (ctypes.c_uint32 * 219)(*tbl)
        out = (ctypes.c_uint32 * 219)()
        self.dll.tpf_host_filter(inp, out, self.state, self.telem, v_bits, v_valid)
        return list(out)


# ------------------------------------------------------------------ DSP sim
def elf_sections(path: pathlib.Path) -> List[Tuple[str, int, bytes]]:
    blob = path.read_bytes()
    e_shoff = struct.unpack_from("<I", blob, 32)[0]
    e_shentsize, e_shnum, e_shstrndx = struct.unpack_from("<HHH", blob, 46)
    so = e_shoff + e_shstrndx * e_shentsize
    stroff, strsz = struct.unpack_from("<II", blob, so + 16)
    out = []
    for i in range(e_shnum):
        nm, typ, flg, addr, off, sz = struct.unpack_from("<6I", blob, e_shoff + i * e_shentsize)
        name = blob[stroff + nm: blob.index(b"\0", stroff + nm)].decode()
        if typ == 1 and (flg & 2) and sz:
            out.append((name, addr, blob[off:off + sz]))
    return out


class Dsp:
    def __init__(self, seed: int) -> None:
        self.insns = parse_listing(str(BUILD_DIR / "tpf_dsp.dis"))
        self.mem = Memory()
        secs = elf_sections(BUILD_DIR / "tpf_dsp.out")
        lo = min(a for _, a, _ in secs)
        hi = max(a + len(d) for _, a, d in secs)
        img = bytearray(hi - lo)
        for _, a, d in secs:
            img[a - lo:a - lo + len(d)] = d
        self.mem.add(lo, len(img), False, "cave_image", bytes(img))
        self.tbl = self.mem.add(STOCK_TBL, 0x36C, False, "stock_table")
        self.ts = self.mem.add(TS_PTR, 4, False, "ts")
        self.aux = self.mem.add(AUX_PTR, 0x40, False, "aux")
        self.vego = self.mem.add(0x80A54B80, 0x40, False, "vego")
        self.out = self.mem.add(OUT_TBL, 0x36C, True, "out_table")
        self.state = self.mem.add(STATE, 272, True, "state")
        self.telem = self.mem.add(TELEM, 64, True, "telem")
        self.stack = self.mem.add(SP0 - 0x800, 0x808, True, "stack")
        self.alt = self.mem.add(0x80B00000, 0x36C, False, "alt_table")
        self.rng = random.Random(seed)
        self.calls: List[dict] = []
        self.max_cycles = 0

    def _publish(self, cpu: Cpu) -> None:
        a4 = cpu.r["A4"]
        snap = None
        try:
            snap = list(struct.unpack("<219I", self.mem.read(a4, 0x36C)))
        except MemoryFault:
            pass
        self.calls.append({"fn": "publish", "A4": a4, "B4": cpu.r["B4"], "A6": cpu.r["A6"], "tbl": snap})

    def _bcache(self, cpu: Cpu) -> None:
        self.calls.append({"fn": "bcache", "A4": cpu.r["A4"], "B4": cpu.r["B4"], "A6": cpu.r["A6"]})

    @staticmethod
    def _put(region, words: List[int]) -> None:
        region.data[:4 * len(words)] = struct.pack(f"<{len(words)}I", *[w & U32 for w in words])

    def load(self, st_words: List[int], tm_words: List[int]) -> None:
        self._put(self.state, st_words)
        self._put(self.telem, tm_words)

    def step(self, tbl: List[int], v_bits: int, v_valid: int, ts: int, use_alt: bool = False):
        self._put(self.alt if use_alt else self.tbl, tbl)
        self._put(self.ts, [ts])
        self.vego.data[0x14:0x18] = struct.pack("<I", v_bits)
        self.vego.data[0x30:0x34] = struct.pack("<I", v_valid)
        before_tbl = bytes(self.tbl.data)
        cpu = Cpu(self.insns, self.mem, {PUBLISH: self._publish, BCACHE: self._bcache}, seed=self.rng.getrandbits(32))
        for rg in cpu.r:
            cpu.r[rg] = self.rng.getrandbits(32)
        saved = {rg: cpu.r[rg] for rg in CALLEE_SAVED}
        cpu.r.update({"A4": 0x80B00000 if use_alt else STOCK_TBL, "B4": TS_PTR, "A6": AUX_PTR,
                      "B3": EXIT, "B15": SP0})
        self.calls = []
        cyc = cpu.run(HOOK, EXIT)
        self.max_cycles = max(self.max_cycles, cyc)
        for rg, v in saved.items():
            if cpu.r[rg] != v:
                raise SimError(f"callee-saved {rg} not preserved")
        if cpu.r["B15"] != SP0:
            raise SimError("SP not restored")
        if bytes(self.tbl.data) != before_tbl:
            raise SimError("stock table modified")
        pubs = [c for c in self.calls if c["fn"] == "publish"]
        if len(pubs) != 1 or pubs[0]["B4"] != TS_PTR or pubs[0]["A6"] != AUX_PTR:
            raise SimError(f"publisher call contract broken: {pubs}")
        return pubs[0], [c for c in self.calls if c["fn"] == "bcache"], cyc, cpu.trace_ops

    def words(self, region, n: int) -> List[int]:
        return list(struct.unpack(f"<{n}I", bytes(region.data[:4 * n])))


# ------------------------------------------------------------------ scenarios
R = M.make_record
T = M.make_table
V50, V60, V90, V100, V115, V130 = (kmh(x) for x in (50, 60, 90, 100, 115, 130))


def frames(*items):
    """items: (table, v_bits, v_valid)"""
    return list(items)


def scen_basic() -> Dict[str, dict]:
    S: Dict[str, dict] = {}
    S["empty_tables"] = dict(init="zero", frames=[(T([]), V50, 1)] * 4,
                             expect=lambda o: all(x[0] == 0 for x in o))
    S["stable_50_unknown_prev"] = dict(init="zero", frames=[(T([R(7, 274550)]), V60, 1)] * 6,
                                       expect=lambda o: [x[0] for x in o] == [0, 0, 1, 1, 1, 1])
    seq = [(T([R(3, 274590)]), V90, 1)] * 4 + [(T([R(4, 274550)]), V90, 1)] * 4
    S["decrease_90_to_50_needs_2"] = dict(init="zero", frames=seq,
                                          expect=lambda o: [x[0] for x in o] == [0, 0, 1, 1, 0, 1, 1, 1])
    seq = [(T([R(3, 274550)]), V50, 1)] * 4 + [(T([R(4, 274590)]), V50, 1)] * 4
    S["increase_50_to_90_needs_3"] = dict(init="zero", frames=seq,
                                          expect=lambda o: [x[0] for x in o] == [0, 0, 1, 1, 0, 0, 1, 1])
    seq = [(T([R(3, 274550)]), V50, 1)] * 3 + [(T([R(3, 274550)]), V50, 1)] + [(T([R(5, 274550)]), V50, 1)] * 2
    S["repeat_same_limit_is_restrictive"] = dict(init="zero", frames=seq,
                                                 expect=lambda o: [x[0] for x in o] == [0, 0, 1, 1, 0, 1])
    # flicker 80/30 on one track (digit confusion) -> 80 never stabilises
    fl = [(T([R(9, 274580 if i % 2 == 0 else 274530)]), V60, 1) for i in range(10)]
    S["flicker_80_30_same_track"] = dict(
        init="zero", frames=fl,
        expect=lambda o: all(x[0] == 0 or x[9] == 274530 for x in o) and all(x[0] == 0 for x in o))
    # R1: 30 on motorway at 115 km/h dropped forever, passes when v invalid
    S["r1_low_limit_high_speed"] = dict(init="zero", frames=[(T([R(11, 274530)]), V115, 1)] * 6,
                                        expect=lambda o: all(x[0] == 0 for x in o))
    S["r1_skipped_when_v_invalid"] = dict(init="zero", frames=[(T([R(11, 274530)]), V115, 0)] * 4,
                                          expect=lambda o: [x[0] for x in o] == [0, 0, 1, 1])
    thr30 = M.R1_THR[5]
    S["r1_boundary_exact_threshold_passes"] = dict(init="zero", frames=[(T([R(12, 274530)]), thr30, 1)] * 4,
                                                   expect=lambda o: [x[0] for x in o] == [0, 0, 1, 1])
    S["r1_boundary_plus_1ulp_drops"] = dict(init="zero", frames=[(T([R(12, 274530)]), thr30 + 1, 1)] * 4,
                                            expect=lambda o: all(x[0] == 0 for x in o))
    S["r1_not_for_45_and_up"] = dict(init="zero", frames=[(T([R(13, 274545)]), V130, 1)] * 4,
                                     expect=lambda o: [x[0] for x in o] == [0, 0, 1, 1])
    S["r1_vms_variant_274531"] = dict(init="zero", frames=[(T([R(14, 274531)]), V115, 1)] * 4,
                                      expect=lambda o: all(x[0] == 0 for x in o))
    bad_v = [0x7FC00000, 0xFF800000, 0x80000000, M.f32_bits(-5.0), M.f32_bits(83.4), 0x7F800000]
    S["r1_failopen_on_bad_v_values"] = dict(
        init="zero", frames=[(T([R(15, 274510)]), bad_v[i % len(bad_v)], 1) for i in range(8)],
        expect=lambda o: [x[0] for x in o] == [0, 0, 1, 1, 1, 1, 1, 1])
    # end signs
    seq = [(T([R(3, 274570)]), V60, 1)] * 3 + [(T([R(4, 282000)]), V60, 1)] * 4 + [(T([R(5, 274590)]), V60, 1)] * 4
    S["end_all_restrictions_resets_limit"] = dict(
        init="zero", frames=seq,
        expect=lambda o: [x[0] for x in o] == [0, 0, 1, 0, 0, 1, 1, 0, 0, 1, 1])
    S["end_all_at_motorway_speed_not_r1"] = dict(init="zero", frames=[(T([R(6, 282001)]), V130, 1)] * 4,
                                                 expect=lambda o: [x[0] for x in o] == [0, 0, 1, 1])
    S["end_of_limit_278550"] = dict(init="zero", frames=[(T([R(6, 278550)]), V50, 1)] * 4,
                                    expect=lambda o: [x[0] for x in o] == [0, 0, 1, 1])
    S["no_overtaking_restrictive_2"] = dict(init="zero", frames=[(T([R(6, 276000)]), V90, 1)] * 3,
                                            expect=lambda o: [x[0] for x in o] == [0, 1, 1])
    S["end_no_overtaking_permissive_3"] = dict(init="zero", frames=[(T([R(6, 280000)]), V90, 1)] * 3,
                                               expect=lambda o: [x[0] for x in o] == [0, 0, 1])
    # conditional (supplementary plate) limit does not update last_limit
    seq = [(T([R(3, 274530, suppl=100000)]), V60, 1)] * 3 + [(T([R(4, 274530)]), V60, 1)] * 3
    S["conditional_limit_no_state_update"] = dict(
        init="zero", frames=seq, expect=lambda o: [x[0] for x in o] == [0, 0, 1, 0, 0, 1])
    # unhandled classes and bad ids pass untouched, immediately
    others = [209100, 270100, 999990, 274990, 278991, 801000, 800990, 0, -1, 274507, 278508]
    S["other_classes_pass_untouched"] = dict(
        init="zero", frames=[(T([R(20 + i, c) for i, c in enumerate(others[:8])]), V130, 1),
                             (T([R(30 + i, c) for i, c in enumerate(others[8:])]), V130, 1)],
        expect=lambda o: o[0][0] == 8 and o[1][0] == 3)
    S["id_nonpositive_pass"] = dict(init="zero", frames=[(T([R(0, 274530), R(-5, 274580)]), V130, 1)],
                                    expect=lambda o: o[0][0] == 2)
    # fail-open counts
    for cnt in (9, 0x80000000, 0xFFFFFFFF):
        S[f"failopen_count_{cnt:#x}"] = dict(
            init="zero", frames=[(T([R(1, 274530)] * 8, count=cnt, filler=0x5A5A5A5A), V50, 1)],
            expect=(lambda c: (lambda o: o[0][0] == c))(cnt))
    # compaction order, trailing words, garbage beyond count preserved
    recs = [R(1, 274530), R(2, 209100), R(3, 274580), R(4, 999990), R(5, 276000)]
    seq = [(T(recs, tail=(0x11223344, 2), filler=0xA5A5A5A5), V50, 1)] * 3
    S["compaction_and_tail"] = dict(init="zero", frames=seq,
                                    expect=lambda o: o[0][0] == 2 and o[1][0] == 3 and o[2][0] == 5
                                    and o[0][217] == 0x11223344 and o[0][218] == 2)
    # history overflow: 20 distinct tracks, 8 per frame
    seq = [(T([R(100 + 8 * f + k, 274550) for k in range(8)]), V50, 1) for f in range(6)]
    S["history_overflow_eviction"] = dict(init="zero", frames=seq, expect=lambda o: all(x[0] == 0 for x in o))
    # gap tolerance: absent 3 calls keeps streak, 4 calls restarts
    seq = [(T([R(8, 274550)]), V50, 1)] + [(T([]), V50, 1)] * 2 + [(T([R(8, 274550)]), V50, 1)] * 2 + \
          [(T([]), V50, 1)] * 3 + [(T([R(8, 274550)]), V50, 1)] * 3
    S["gap_tolerance"] = dict(init="zero", frames=seq,
                              # f8: age 4 > GAP_MAX -> streak restarts (dropped); 50 <= last 50 -> needs 2
                              expect=lambda o: [x[0] for x in o] == [0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 1])
    # duplicate id in one table counts once per call
    S["duplicate_id_same_call"] = dict(init="zero", frames=[(T([R(9, 274550), R(9, 274550)]), V50, 1)] * 3,
                                       expect=lambda o: [x[0] for x in o] == [0, 0, 2])
    # id reuse with another code restarts the streak
    seq = [(T([R(9, 274550)]), V50, 1)] * 3 + [(T([R(9, 274570)]), V50, 1)] * 3
    S["id_reuse_new_code"] = dict(init="zero", frames=seq, expect=lambda o: [x[0] for x in o] == [0, 0, 1, 0, 0, 1])
    # two limits in one frame: last_limit = min of passed unconditional ones
    seq = [(T([R(1, 274590), R(2, 274570)]), V60, 1)] * 3 + [(T([R(3, 274580)]), V60, 1)] * 3
    S["two_limits_min_state"] = dict(init="zero", frames=seq, expect=lambda o: [x[0] for x in o] == [0, 0, 2, 0, 0, 1])
    return S


def adversarial_inits() -> Dict[str, dict]:
    rng = random.Random(4242)
    S = {}
    garbage = [rng.getrandbits(32) for _ in range(68)]
    S["init_random_garbage_state"] = dict(init=("words", garbage, [rng.getrandbits(32) for _ in range(16)]),
                                          frames=[(T([R(7, 274550)]), V60, 1)] * 4,
                                          expect=lambda o: [x[0] for x in o] == [0, 0, 1, 1])
    st = [M.MAGIC, (~M.MAGIC) & U32, 0xFFFFFFFE, 0x7FFFFFFF] + [rng.getrandbits(32) for _ in range(64)]
    S["init_valid_magic_corrupt_body"] = dict(init=("words", st, [0] * 16),
                                              frames=[(T([R(rng.randint(1, 50), 274530)]), V60, 1) for _ in range(12)],
                                              expect=None)
    st = [M.MAGIC, (~M.MAGIC) & U32, 0xFFFFFFFF, 50] + [0] * 64   # 'now' wraps on first call
    S["now_counter_wrap"] = dict(init=("words", st, [0] * 16),
                                 frames=[(T([R(5, 274550)]), V50, 1)] * 4,
                                 expect=lambda o: [x[0] for x in o] == [0, 1, 1, 1])
    return S


MASTER = [274505, 274510, 274515, 274520, 274525, 274530, 274535, 274540, 274545, 274550, 274555, 274560,
          274565, 274570, 274575, 274580, 274585, 274590, 274595, 274600, 274610, 274620, 274630, 274640,
          274650, 274660, 274670, 274680, 274690, 276000, 277000, 274990, 274506, 274531, 274561, 274601,
          274691, 276001, 277001, 274991, 278505, 278530, 278550, 278600, 278690, 280000, 281000, 282000,
          278990, 278551, 280001, 281001, 282001, 278991, 278200, 278300, 280100, 278201, 278301, 280101,
          209100, 209200, 209300, 211100, 211200, 214100, 214200, 215000, 222100, 222200, 209990, 270100,
          270200, 999990, 801000, 802000, 803000, 804000, 805000, 806000, 807000, 800990]


def fuzz(seed: int, nframes: int) -> dict:
    rng = random.Random(seed)
    fr = []
    for _ in range(nframes):
        n = rng.choice([0, 1, 1, 2, 2, 3, 4, 5, 8]) if rng.random() > 0.01 else rng.choice([9, 12, 0xFFFFFFFF])
        recs = []
        for _ in range(min(n, 8)):
            code = rng.choice(MASTER) if rng.random() > 0.05 else rng.randint(-5, 999999)
            recs.append(R(rng.choice([rng.randint(1, 24), rng.randint(-2, 0), rng.getrandbits(31)]) if rng.random() < 0.1
                          else rng.randint(1, 24), code,
                          suppl=rng.choice([-1, 0, 100000, 100990]), confirmed=rng.choice([0, 1, 1, 2]),
                          fill=rng.getrandbits(32)))
        v = rng.choice([kmh(rng.uniform(0, 200)), rng.getrandbits(32), M.R1_THR[rng.randint(0, 7)],
                        M.R1_THR[rng.randint(0, 7)] + 1, 0, 0x80000000])
        fr.append((T(recs, count=n, tail=(rng.getrandbits(32), rng.getrandbits(32)), filler=rng.getrandbits(32)),
                   v, rng.choice([1, 1, 1, 0, 2])))
    return dict(init="zero", frames=fr, expect=None)


# ------------------------------------------------------------------ runner
def initial_words(init) -> Tuple[List[int], List[int]]:
    if init == "zero":
        return [0] * 68, [0] * 16
    _, st, tm = init
    return list(st), list(tm)


def run_scenario(name: str, sc: dict, host: Host, dsp: Dsp, vec_fh) -> Tuple[bool, str]:
    st_w, tm_w = initial_words(sc["init"])
    mst, mtm = M.State.from_words(st_w), M.Telem(list(tm_w))
    host.load(st_w, tm_w)
    dsp.load(st_w, tm_w)
    outs = []
    for fi, (tbl, v_bits, v_valid) in enumerate(sc["frames"]):
        ts = 0x1000 + fi * 66
        exp = M.tpf_filter(tbl, mst, mtm, v_bits, v_valid)
        h_out = host.step(tbl, v_bits, v_valid)
        pub, bc, cyc, _ = dsp.step(tbl, v_bits, v_valid, ts)
        d_out = pub["tbl"]
        ref_st, ref_tm = mst.to_words(), list(mtm.w)
        h_st, h_tm = list(host.state), list(host.telem)
        d_st, d_tm = dsp.words(dsp.state, 68), dsp.words(dsp.telem, 16)
        errs = []
        if pub["A4"] != OUT_TBL:
            errs.append(f"publisher got A4=0x{pub['A4']:08X}")
        if h_out != exp:
            errs.append("host table != model")
        if d_out != exp:
            errs.append("dsp table != model")
        if h_st != ref_st:
            errs.append("host state != model")
        if d_st != ref_st:
            errs.append("dsp state != model")
        if h_tm != ref_tm:
            errs.append("host telem != model")
        if d_tm[:15] != ref_tm[:15] or d_tm[15] != ts:
            errs.append(f"dsp telem != model (ts {d_tm[15]:#x})")
        if len(bc) != 1 or (bc[0]["A4"], bc[0]["B4"], bc[0]["A6"]) != (TELEM, 64, 1):
            errs.append(f"bcache contract {bc}")
        if vec_fh:
            vec_fh.write(json.dumps({"scenario": name, "frame": fi, "v_bits": v_bits, "v_valid": v_valid,
                                     "in": tbl, "out": exp, "state": ref_st, "telem": ref_tm}) + "\n")
        if errs:
            return False, f"frame {fi}: " + "; ".join(errs)
        outs.append(exp)
    if sc.get("expect") and not sc["expect"](outs):
        return False, f"semantic expectation failed: counts={[o[0] for o in outs]}"
    return True, f"{len(outs)} frames"


def run_alt_pointer(dsp: Dsp) -> Tuple[bool, str]:
    """Hook called with a table pointer other than 0x8080E820 -> pure pass-through, no DDR writes."""
    before = {r: bytes(getattr(dsp, r).data) for r in ("out", "state", "telem")}
    tbl = T([R(1, 274530)] * 3)
    pub, bc, _, _ = dsp.step(tbl, V50, 1, 0x42, use_alt=True)
    after = {r: bytes(getattr(dsp, r).data) for r in ("out", "state", "telem")}
    ok = pub["A4"] == 0x80B00000 and pub["tbl"] == tbl and not bc and before == after
    return ok, "pass-through, no DDR write, no BCACHE" if ok else f"FAILED {pub['A4']:#x} bc={bc}"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--log", default=str(LANE / "logs" / "test_report.txt"))
    ap.add_argument("--vectors", default=str(LANE / "logs" / "vectors.jsonl"))
    ap.add_argument("--fuzz-frames", type=int, default=3000)
    args = ap.parse_args()

    # exhaustive classifier check host-C vs model over the whole plausible code range
    host = Host()
    lim = ctypes.c_int32()
    bad = 0
    for code in list(range(274400, 283100)) + [-1, 0, 100000, 999990, 801000, 0x7FFFFFFF, -0x80000000]:
        c = host.dll.tpf_host_classify(ctypes.c_int32(code), ctypes.byref(lim))
        mc, ml = M.classify(code)
        if (c, lim.value) != (mc, ml):
            bad += 1
    log(f"[classify] host C vs model over 8707 codes: {'PASS' if bad == 0 else f'FAIL ({bad})'}")
    r1_ok = M.r1_table() == [0x41855555, 0x419B8E39, 0x41B1C71C, 0x41C80000, 0x41DE38E4, 0x41F471C7,
                             0x42055555, 0x421071C7]
    log(f"[r1 table] model-generated bits == tpf_core.h constants: {'PASS' if r1_ok else 'FAIL'}")

    scen = {}
    scen.update(scen_basic())
    scen.update(adversarial_inits())
    scen["fuzz_seed1"] = fuzz(1, args.fuzz_frames)
    scen["fuzz_seed2_long"] = fuzz(2, args.fuzz_frames)
    dsp = Dsp(seed=7)
    total_ok = bad == 0 and r1_ok
    nframes = 0
    with open(args.vectors, "w", encoding="utf-8", newline="\n") as vf:
        for name, sc in scen.items():
            ok, msg = run_scenario(name, sc, host, dsp, vf if not name.startswith("fuzz") else None)
            nframes += len(sc["frames"])
            log(f"[{'PASS' if ok else 'FAIL'}] {name}: {msg}")
            total_ok &= ok
    ok, msg = run_alt_pointer(dsp)
    log(f"[{'PASS' if ok else 'FAIL'}] hook_non_stock_table_pointer: {msg}")
    total_ok &= ok
    log(f"\nframes executed on the C64x+ simulator: {nframes + 1}; max hook cycles (sim, no cache stalls): "
        f"{dsp.max_cycles}")
    log(f"OVERALL: {'PASS' if total_ok else 'FAIL'}")
    pathlib.Path(args.log).write_text("\n".join(LOG) + "\n", encoding="utf-8")
    return 0 if total_ok else 1


if __name__ == "__main__":
    sys.exit(main())
