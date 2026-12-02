#!/usr/bin/env python3
"""Lane 1 - TSR host-side (M32R, Rec 13) calibration tweaks for F1FT-14F398-AG.

OFFLINE build only. Produces one CAL VBF per tweak (R1, R1U, R2, R3) plus a
combined variant, each re-sealed on all four integrity layers by reusing the
existing, unmodified recipe in tools/m32r/build_ahb_signfix_cal.py:

  L1 per-record JAMCRC-32 (cal+0x74 + r*12 + 8)
  L2 BootNfo+0x1C JAMCRC-32 (cal[0:0x10] + cal[0x28:idx_end])
  L3 VBF block CRC16-CCITT (init 0xFFFF)
  L4 VBF header file_checksum (CRC-32 of the binary body)

Rec 13 (TSR_HOST, 0x35C B) sits at cal+0x51B0 (flash 0x009071B0). All field
offsets below are Rec-13-relative and were re-verified against host.lst:

  +0x000 f32[34]  conf threshold  -> P+0x8C  (copy loop 0x9A5EC, gate 0x9AE88)
  +0x09E u16[4]   timers [ms]     -> P+0x27C (loop 0x9A89C); [0] also fusion
                                     cfg+0x16 (0x9363C), read at 0x93284
  +0x0A8 f32[37][2] persist km/h  -> P+0x284 (loop 0x9A8C8, lookup 0x9AF84)
  +0x1D0 f32[37][2] persist mph   -> P+0x3AC (loop 0x9A910, lookup 0x9AF84)

Usage:
  python -B build_tsr_host_cal.py                 # build all default variants (stock base)
  python -B build_tsr_host_cal.py --base X.VBF --variant COMBINED --out Y.VBF
"""
from __future__ import annotations

import argparse
import copy
import json
import struct
import sys
from pathlib import Path

LANE = Path(__file__).resolve().parent
REPO = LANE.parents[1]  # .../_github_staging/IPMA
sys.path.insert(0, str(REPO / "tools" / "m32r"))
import build_ahb_signfix_cal as sig  # noqa: E402  (reused, not modified)

STOCK_VBF = REPO / "firmware" / "stock" / "F1FT-14F398-AG.VBF"
SCHEMA = REPO / "docs" / "re" / "cal_schema.json"
OUT = LANE / "out"

REC = 13
REC_OFF = 0x51B0
REC_SIZE = 0x35C

F06 = 0.6
F045 = 0.45

# ---- R1: confidence thresholds (index k -> speed 10+5k for k=0..26) --------
# Selective profile: only the Hungarian-relevant multiples of ten 30..130 km/h
# except 120 (not a standard HU limit). 10/15/20/25.., 120, 140, the end signs,
# overtaking signs and the odd-ID (+1 variant) class stay at 0.6.
R1_SEL_IDX = [4, 6, 8, 10, 12, 14, 16, 18, 20, 24]  # 30,40,50,60,70,80,90,100,110,130
R1_ALL_IDX = list(range(33))  # 0..32; index 33 is never read by 0x9AE88

# ---- R2: new-sign phase timer, only cal+0x09E[0] -----------------------------
R2_NEW_MS = 1000

# ---- R3: persistence max distance (col 1), min column untouched -------------
# new_max = max(stock_max, target) for the row of sign value v=5+5*row.
def r3_target(v: int) -> float | None:
    if 20 <= v <= 45:
        return 2000.0
    if 50 <= v <= 75:
        return 3000.0
    if 80 <= v <= 95:
        return 4000.0
    return None  # 5..15 and >=100 and row 36 (overtaking) unchanged


def f32_bytes(x: float) -> bytes:
    return struct.pack(">f", x)


def plan_r1(rec: bytes, idx: list[int]) -> list[tuple[int, bytes, bytes, str]]:
    out = []
    for k in idx:
        off = 0x000 + 4 * k
        old = rec[off:off + 4]
        if old != f32_bytes(F06):
            raise SystemExit(f"R1: +0x{off:03X} expected 0.6 (3F19999A), found {old.hex().upper()}")
        label = f"conf_thr[{k}] " + (f"{10 + 5 * k} km/h" if k <= 26 else {27: "278200", 28: "end-of-limit", 29: "276000 no-overtake", 30: "end no-overtake", 31: "282000 end-all", 32: "odd-ID +1 variants"}[k])
        out.append((off, old, f32_bytes(F045), label))
    return out


def plan_r2(rec: bytes) -> list[tuple[int, bytes, bytes, str]]:
    off = 0x09E
    old = rec[off:off + 2]
    if old != struct.pack(">H", 5000):
        raise SystemExit(f"R2: +0x09E expected 5000 (1388), found {old.hex().upper()}")
    return [(off, old, struct.pack(">H", R2_NEW_MS), "timer_grp2[0] P+0x27C mode-0 'new' phase + fusion cfg+0x16")]


def plan_r3(rec: bytes) -> list[tuple[int, bytes, bytes, str]]:
    out = []
    for base, tag in ((0x0A8, "kph"), (0x1D0, "mph")):
        for row in range(36):
            v = 5 + 5 * row
            tgt = r3_target(v)
            if tgt is None:
                continue
            off = base + row * 8 + 4  # col 1 = max
            old = rec[off:off + 4]
            mn = struct.unpack(">f", rec[off - 4:off])[0]
            mx = struct.unpack(">f", old)[0]
            if not (0 < mn <= mx <= 8400.0):
                raise SystemExit(f"R3: implausible stock row {tag} v={v}: {mn}/{mx}")
            new = max(mx, tgt)
            if new == mx:
                continue
            out.append((off, old, f32_bytes(new), f"persist_{tag}[v={v}] max {mx:.0f}->{new:.0f} m (min {mn:.0f})"))
    return out


VARIANTS = {
    "R1": ("TSR_R1_CONF045_SEL", lambda r: plan_r1(r, R1_SEL_IDX)),
    "R1U": ("TSR_R1U_CONF045_ALL", lambda r: plan_r1(r, R1_ALL_IDX)),
    "R2": ("TSR_R2_NEWPHASE1000MS", plan_r2),
    "R3": ("TSR_R3_PERSIST_MAX", plan_r3),
    "COMBINED": ("TSR_COMBINED_R1_R2_R3", lambda r: plan_r1(r, R1_SEL_IDX) + plan_r2(r) + plan_r3(r)),
}


def build(base: Path, out: Path, variant: str) -> dict:
    raw = base.read_bytes()
    ok, lines, (hdr, body, cal, regs, idx_end, fpos, _) = sig.verify(raw, f"BASE {base.name}")
    print("\n".join(lines))
    if not ok:
        raise SystemExit("base VBF does not verify on all 4 layers - refusing")
    row_off, lo, hi, _ = regs[REC]
    if (lo, hi - lo) != (REC_OFF, REC_SIZE):
        raise SystemExit(f"Rec 13 at cal+0x{lo:X} size 0x{hi - lo:X}, expected 0x51B0/0x35C")
    rec = bytes(cal[lo:hi])
    plan = VARIANTS[variant][1](rec)
    new = bytearray(cal)
    for off, old, nb, label in plan:
        assert new[lo + off:lo + off + len(old)] == old
        new[lo + off:lo + off + len(nb)] = nb
    rec_crc = sig.jam(bytes(new[lo:hi]))
    struct.pack_into(">I", new, row_off + 8, rec_crc)
    struct.pack_into(">I", new, 0x1C, sig.meta_digest(bytes(new), idx_end))
    nb_all = bytes(new)
    nbody = body[:8] + nb_all + struct.pack(">H", sig.crc16_ccitt(nb_all))
    nhdr = hdr[:fpos] + (b"%08X" % (sig.zlib.crc32(nbody) & 0xFFFFFFFF)) + hdr[fpos + 8:]
    outb = nhdr + nbody
    assert len(outb) == len(raw)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(outb)
    ok2, lines2, (_, _, _, _, _, _, summ) = sig.verify(out.read_bytes(), f"OUT  {out.name}")
    print("\n".join(lines2))
    if not ok2:
        raise SystemExit("output failed verification")
    # side products for the independent verifier
    out.with_suffix(".block00.0x00902000.bin").write_bytes(nb_all)
    manifest = {
        "variant": variant,
        "base": str(base.relative_to(REPO)) if base.is_relative_to(REPO) else str(base),
        "rec13_jamcrc32": f"0x{rec_crc:08X}",
        "bootnfo_1c": f"0x{summ['bootnfo_1c']:08X}",
        "crc16": f"0x{summ['crc16']:04X}",
        "file_crc32": f"0x{summ['file_crc32']:08X}",
        "patches": [
            {"rec13_off": f"0x{off:03X}", "cal_off": f"0x{REC_OFF + off:04X}",
             "flash": f"0x{0x902000 + REC_OFF + off:08X}", "stock": old.hex().upper(),
             "new": nb.hex().upper(), "what": label}
            for off, old, nb, label in plan
        ],
    }
    out.with_suffix(".manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    write_schema(out.with_suffix(".schema.json"), nb_all, rec_crc)
    print(f"-- {variant}: {len(plan)} field patches, Rec13 JAMCRC 0x{rec_crc:08X}")
    for p in manifest["patches"]:
        print(f"   Rec13+{p['rec13_off']} ({p['flash']}): {p['stock']} -> {p['new']}  {p['what']}")
    return manifest


def write_schema(path: Path, cal: bytes, rec_crc: int) -> None:
    """Copy of cal_schema.json whose Rec 13 expected values are re-read from the
    patched block ONLY for the 3 fields a tweak may touch; every other field and
    record keeps its stock expectation, so the validator proves nothing else moved."""
    sch = json.loads(SCHEMA.read_text(encoding="utf-8"))
    sch = copy.deepcopy(sch)
    for r in sch["records"]:
        if r["index"] == REC:
            r["jamcrc32"] = f"0x{rec_crc:08X}"
    allowed = {0x000: "tsr_sign_conf_thresh", 0x09E: "tsr_new_sign_timer_grp2_ms",
               0x0A8: "tsr_persist_dist_tbl_kph_m", 0x1D0: "tsr_persist_dist_tbl_mph_m"}
    for f in sch["families"]["TSR_HOST"]["fields"]:
        if f["offset"] in allowed:
            assert f["name"] == allowed[f["offset"]], f["name"]
            n, t = f["count"], f["elem_type"]
            fmt = ">" + {"f32": "f", "u16": "H"}[t] * n
            vals = list(struct.unpack_from(fmt, cal, REC_OFF + f["offset"]))
            vals = [round(v, 6) for v in vals] if t == "f32" else vals
            f["stock_rec_values"] = {"all": vals if n > 1 else vals[0]}
    path.write_text(json.dumps(sch, indent=1), encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", type=Path, default=STOCK_VBF)
    ap.add_argument("--variant", choices=sorted(VARIANTS))
    ap.add_argument("--out", type=Path)
    a = ap.parse_args()
    if a.variant:
        out = a.out or OUT / f"F1FT-14F398-AG_{VARIANTS[a.variant][0]}.VBF"
        build(a.base, out, a.variant)
        return
    res = {}
    for v, (name, _) in VARIANTS.items():
        print("=" * 78)
        res[v] = build(a.base, OUT / f"F1FT-14F398-AG_{name}.VBF", v)
    print("=" * 78)
    for v, m in res.items():
        print(f"{v:9s} patches={len(m['patches']):3d} Rec13={m['rec13_jamcrc32']} L2={m['bootnfo_1c']} "
              f"CRC16={m['crc16']} FILE={m['file_crc32']}")


if __name__ == "__main__":
    main()
