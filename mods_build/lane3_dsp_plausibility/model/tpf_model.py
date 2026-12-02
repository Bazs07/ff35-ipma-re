"""
tpf_model.py -- Python reference model of the TSR plausibility filter (TPF).

Pure Python, no dependency on the C sources. Semantics are the normative
specification documented in ../DESIGN.md; the C core (src/tpf_core.h) and
the C64x+ cave binary are verified against this model bit-exactly.
"""
from __future__ import annotations

import struct
from dataclasses import dataclass, field
from typing import List, Tuple

TBL_WORDS = 219
REC_WORDS = 27
MAX_RECS = 8
W_ID, W_CONF, W_CODE, W_SUPPL = 0, 1, 8, 12
SUPPL_PRESENT = 100000
HIST_N = 16
GAP_MAX = 3
N_RESTRICT = 2
N_PERMISSIVE = 3
R1_MAX_LIMIT = 40
MAGIC = 0x54504631
VERSION = 0x00010000
U32 = 0xFFFFFFFF

OTHER, SPEED, END_SPEED, END_ALL, NO_OVT, END_OVT = range(6)


def f32_bits(x: float) -> int:
    return struct.unpack("<I", struct.pack("<f", x))[0]


VEGO_MAX_BITS = f32_bits(83.3)


def r1_table() -> List[int]:
    """v_ego threshold bits (m/s) for limits 5..40: v_kmh > 2L + 50."""
    return [f32_bits((2 * L + 50) / 3.6) for L in range(5, 45, 5)]


R1_THR = r1_table()


def s32(x: int) -> int:
    x &= U32
    return x - (1 << 32) if x & 0x80000000 else x


def classify(code: int) -> Tuple[int, int]:
    if 274505 <= code <= 274691:
        d = code - 274500
        if d % 5 == 0:
            return SPEED, d
        if d % 5 == 1:
            return SPEED, d - 1
        return OTHER, 0
    if 278505 <= code <= 278691:
        return (END_SPEED, 0) if (code - 278500) % 5 in (0, 1) else (OTHER, 0)
    if code in (278200, 278201, 278300, 278301):
        return END_SPEED, 0
    if code in (282000, 282001):
        return END_ALL, 0
    if code in (276000, 276001, 277000, 277001):
        return NO_OVT, 0
    if code in (280000, 280001, 280100, 280101, 281000, 281001):
        return END_OVT, 0
    return OTHER, 0


@dataclass
class Hist:
    id: int = 0
    code: int = 0
    last: int = 0
    streak: int = 0


@dataclass
class State:
    magic: int = 0
    magic_inv: int = 0
    now: int = 0
    last_limit: int = 0
    hist: List[Hist] = field(default_factory=lambda: [Hist() for _ in range(HIST_N)])

    # --- raw (de)serialisation, layout identical to tpf_state_t (272 B) ---
    def to_words(self) -> List[int]:
        w = [self.magic & U32, self.magic_inv & U32, self.now & U32, self.last_limit & U32]
        for h in self.hist:
            w += [h.id & U32, h.code & U32, h.last & U32, h.streak & U32]
        return w

    @classmethod
    def from_words(cls, w: List[int]) -> "State":
        st = cls(w[0], w[1], w[2], s32(w[3]))
        st.hist = [Hist(s32(w[4 + 4 * i]), s32(w[5 + 4 * i]), w[6 + 4 * i], w[7 + 4 * i]) for i in range(HIST_N)]
        return st


TELEM_FIELDS = ["magic", "calls", "in_recs", "out_recs", "drop_r1", "drop_r2", "failopen",
                "last_limit", "v_bits", "v_valid", "last_in", "last_out", "last_drop_code",
                "unconfirmed", "version", "ts"]


@dataclass
class Telem:
    w: List[int] = field(default_factory=lambda: [0] * 16)

    def __getattr__(self, k):
        if k in TELEM_FIELDS:
            return self.w[TELEM_FIELDS.index(k)]
        raise AttributeError(k)

    def set(self, k, v):
        self.w[TELEM_FIELDS.index(k)] = v & U32

    def add(self, k, v=1):
        i = TELEM_FIELDS.index(k)
        self.w[i] = (self.w[i] + v) & U32


def _init_if_needed(st: State, tm: Telem) -> None:
    if st.magic != MAGIC or st.magic_inv != (~MAGIC & U32):
        st.magic, st.magic_inv, st.now, st.last_limit = MAGIC, ~MAGIC & U32, 0, 0
        st.hist = [Hist() for _ in range(HIST_N)]
    if tm.w[0] != MAGIC or tm.w[14] != VERSION:
        tm.w = [0] * 16
        tm.set("magic", MAGIC)
        tm.set("version", VERSION)


def _touch(st: State, tid: int, code: int) -> int:
    idx = next((i for i, h in enumerate(st.hist) if h.id == tid), None)
    if idx is None:
        idx = next((i for i, h in enumerate(st.hist) if h.id == 0), None)
    if idx is None:
        ages = [(st.now - h.last) & U32 for h in st.hist]
        best = max(ages)
        idx = ages.index(best) if best > 0 else 0
        st.hist[idx].id = 0
    h = st.hist[idx]
    if h.id != tid or h.code != code or ((st.now - h.last) & U32) > GAP_MAX:
        h.id, h.code, h.streak = tid, code, 1
    elif h.last != st.now:
        if h.streak < 0xFFFF:
            h.streak += 1
    h.last = st.now
    return h.streak


def tpf_filter(tbl: List[int], st: State, tm: Telem, v_bits: int, v_valid: int) -> List[int]:
    """Returns the published 219-word table; mutates st/tm."""
    assert len(tbl) == TBL_WORDS
    _init_if_needed(st, tm)
    tm.add("calls")
    tm.set("v_bits", v_bits)
    tm.set("v_valid", v_valid)
    out = list(tbl)
    n = tbl[0]
    if n > MAX_RECS:
        tm.add("failopen")
        tm.set("last_in", n)
        tm.set("last_out", n)
        return out

    st.now = (st.now + 1) & U32
    snap = st.last_limit
    v_ok = v_valid == 1 and not (v_bits & 0x80000000) and v_bits <= VEGO_MAX_BITS
    keep: List[int] = []
    new_min, reset, unconf = 0, False, 0

    for i in range(n):
        rec = tbl[1 + REC_WORDS * i: 1 + REC_WORDS * (i + 1)]
        tid, code, suppl = s32(rec[W_ID]), s32(rec[W_CODE]), s32(rec[W_SUPPL])
        if rec[W_CONF] != 1:
            unconf += 1
        cls, limit = classify(code)
        if cls == OTHER or tid <= 0:
            keep.append(i)
            continue
        streak = _touch(st, tid, code)
        if cls == SPEED and v_ok and limit <= R1_MAX_LIMIT and v_bits > R1_THR[limit // 5 - 1]:
            tm.add("drop_r1")
            tm.set("last_drop_code", code)
            continue
        restrictive = cls == NO_OVT or (cls == SPEED and snap > 0 and limit <= snap)
        need = N_RESTRICT if restrictive else N_PERMISSIVE
        if streak < need:
            tm.add("drop_r2")
            tm.set("last_drop_code", code)
            continue
        keep.append(i)
        if cls == SPEED and suppl != SUPPL_PRESENT:
            new_min = limit if new_min == 0 else min(new_min, limit)
        if cls in (END_SPEED, END_ALL):
            reset = True

    for j, i in enumerate(keep):
        out[1 + REC_WORDS * j: 1 + REC_WORDS * (j + 1)] = tbl[1 + REC_WORDS * i: 1 + REC_WORDS * (i + 1)]
    for j in range(len(keep), n):
        out[1 + REC_WORDS * j: 1 + REC_WORDS * (j + 1)] = [0] * REC_WORDS
    out[0] = len(keep)

    if new_min:
        st.last_limit = new_min
    elif reset:
        st.last_limit = 0
    tm.add("in_recs", n)
    tm.add("out_recs", len(keep))
    tm.set("last_in", n)
    tm.set("last_out", len(keep))
    tm.add("unconfirmed", unconf)
    tm.set("last_limit", st.last_limit)
    return out


# --- convenience builders for vectors -------------------------------------------------
def make_record(tid: int, code: int, suppl: int = -1, confirmed: int = 1, conf_f: float = 0.9,
                fill: int = 0) -> List[int]:
    r = [fill & U32] * REC_WORDS
    r[W_ID] = tid & U32
    r[W_CONF] = confirmed & U32
    r[2] = 0
    r[W_CODE] = code & U32
    r[11] = f32_bits(conf_f)          # E+0x2C confidence (not used by the filter)
    r[W_SUPPL] = suppl & U32
    return r


def make_table(recs: List[List[int]], count: int | None = None, tail=(0, 0), filler: int = 0) -> List[int]:
    t = [filler & U32] * TBL_WORDS
    for i in range(MAX_RECS):
        t[1 + REC_WORDS * i: 1 + REC_WORDS * (i + 1)] = recs[i] if i < len(recs) else [filler & U32] * REC_WORDS
    t[0] = (len(recs) if count is None else count) & U32
    t[217], t[218] = tail[0] & U32, tail[1] & U32
    return t
