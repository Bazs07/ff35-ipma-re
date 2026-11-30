#!/usr/bin/env python3
"""F1FT-14F398-AG AHB Road-Sign False-Dip (SIGNFIX) calibration builder.

Applies Option A2 road-sign / retroreflector suppression parameters (and the
Night Vision R0x35 1.5x saturation-compensated variant A2-NV) to AHB records
Rec 27-29 (0xC8 bytes each @ cal+0x61B4 / 0x627C / 0x6344) and re-closes all
four calibration integrity layers:
  L1: Per-record JAMCRC-32  (cal+0x74 + r*12 + 8)
  L2: BootNfo+0x1C JAMCRC-32 (cal[0x00:0x10] + cal[0x28:0x1DC])
  L3: VBF block CRC16-CCITT  (init 0xFFFF)
  L4: VBF header file_checksum (IEEE CRC-32 over binary body)

Refuses to write unless the base VBF verifies on all four layers and every
edited field in each targeted AHB record matches its verified stock value.

Verified Rec 27-29 field map (docs/m32r/ahb_road_sign_false_dip.md):
  +0x44  f32 (BE)  RAM 0x80BF4C  luma weight for node+0x80 (R27:-1.6 R28:-0.1 R29:-0.4) -> -0.5
  +0x4D  u8        RAM 0x80C51E  min node+0x80 frames      (R27:24   R28:36   R29:42  ) -> 32
  +0x4E  u16 (BE)  RAM 0x80BC80  saturation bypass offset  (R27:4    R28:6    R29:14  ) -> 10 (A2) / 14 (A2-NV)
  +0x50  u32 (BE)  RAM 0x80C01C  color/AdaBoost min luma   (R27:120  R28:130  R29:170 ) -> 140 (A2) / 155 (A2-NV)
  +0x5C  s16 (BE)  RAM 0x80C362  roadside filter v_hor off (R27:0    R28:-100 R29:0   ) -> -100
  +0x5F  u8        RAM 0x80C366  roadside filter delay frm (R27:20   R28:0    R29:20  ) -> 0
  +0x60  f32 (BE)  RAM 0x80C370  roadside right-edge X [m] (R27:20.0 R28:35.0 R29:20.0) -> 35.0
  +0x6C  f32 (BE)  RAM 0x80C530  upper height Z @ 250m [m] (R27:6.0  R28:4.5  R29:6.0 ) -> 4.5
  (+0x64 f32 RAM 0x80C374 lateral Y is intentionally preserved at stock -1.5/-1.0/-1.5 m)

Usage:
  python -B tools/m32r/build_ahb_signfix_cal.py
      Reproducibly builds all 3 verified SIGNFIX CAL VBFs in firmware/patched/cal/.

  python -B tools/m32r/build_ahb_signfix_cal.py build <base.vbf> <out.vbf>
      [--profile a2|a2-nv] [--recs 27,28,29]
      [--luma-weight F] [--min-frames U8] [--sat-offset U16] [--min-luma U32]
      [--vhor-off S16] [--delay-frames U8] [--edge-x F] [--upper-z F]
"""
from __future__ import annotations

import argparse
import os
import struct
import sys
import zlib
from pathlib import Path

LOAD = 0x00902000
IDX = 0x74
FLAGS = 0x000C0100
AHB_RECS = (27, 28, 29)
AHB_REC_SIZE = 0xC8

# key -> (label, offset, struct_fmt, {rec_id: expected_stock_value})
FIELD_DEFS = {
    "luma_weight":  ("Rec+0x44 luma_wt [f32]", 0x44, ">f", {27: -1.6, 28: -0.1, 29: -0.4}),
    "min_frames":   ("Rec+0x4D min_frm [u8] ", 0x4D, ">B", {27: 24,   28: 36,   29: 42}),
    "sat_offset":   ("Rec+0x4E sat_off [u16]", 0x4E, ">H", {27: 4,    28: 6,    29: 14}),
    "min_luma":     ("Rec+0x50 min_lum [u32]", 0x50, ">I", {27: 120,  28: 130,  29: 170}),
    "vhor_off":     ("Rec+0x5C vhor_dy [s16]", 0x5C, ">h", {27: 0,    28: -100, 29: 0}),
    "delay_frames": ("Rec+0x5F dly_frm [u8] ", 0x5F, ">B", {27: 20,   28: 0,    29: 20}),
    "edge_x":       ("Rec+0x60 edge_X  [f32]", 0x60, ">f", {27: 20.0, 28: 35.0, 29: 20.0}),
    "upper_z":      ("Rec+0x6C upper_Z [f32]", 0x6C, ">f", {27: 6.0,  28: 4.5,  29: 6.0}),
}

PROFILES = {
    "a2": {
        "luma_weight": -0.5,
        "min_frames": 32,
        "sat_offset": 10,
        "min_luma": 140,
        "vhor_off": -100,
        "delay_frames": 0,
        "edge_x": 35.0,
        "upper_z": 4.5,
    },
    "a2-nv": {
        "luma_weight": -0.5,
        "min_frames": 32,
        "sat_offset": 14,
        "min_luma": 155,
        "vhor_off": -100,
        "delay_frames": 0,
        "edge_x": 35.0,
        "upper_z": 4.5,
    },
}


def crc16_ccitt(data: bytes) -> int:
    c = 0xFFFF
    for x in data:
        c ^= x << 8
        for _ in range(8):
            c = ((c << 1) ^ 0x1021) & 0xFFFF if c & 0x8000 else (c << 1) & 0xFFFF
    return c


def jam(data: bytes) -> int:
    return ~zlib.crc32(data) & 0xFFFFFFFF


def split_vbf(raw: bytes) -> tuple[bytes, bytes]:
    i = raw.index(b"{", raw.index(b"header"))
    depth, j = 0, i
    while True:
        ch = raw[j:j + 1]
        if ch == b"{":
            depth += 1
        elif ch == b"}":
            depth -= 1
            if depth == 0:
                break
        j += 1
    return raw[:j + 1], raw[j + 1:]


def index_rows(cal: bytes) -> tuple[list[tuple[int, int, int]], int]:
    rows, o = [], IDX
    while struct.unpack_from(">I", cal, o + 4)[0] == FLAGS:
        rows.append((o, struct.unpack_from(">I", cal, o)[0], struct.unpack_from(">I", cal, o + 8)[0]))
        o += 12
    return rows, o


def regions(cal: bytes) -> tuple[list[tuple[int, int, int, int]], int]:
    rows, idx_end = index_rows(cal)
    end = struct.unpack_from(">I", cal, 0x14)[0] - LOAD
    out = []
    for n, (row_off, off, stored) in enumerate(rows):
        nxt = rows[n + 1][1] if n + 1 < len(rows) else end
        out.append((row_off, off, nxt, stored))
    return out, idx_end


def meta_digest(cal: bytes, idx_end: int) -> int:
    return jam(cal[0x00:0x10] + cal[0x28:idx_end])


def verify(raw: bytes, label: str):
    hdr, body = split_vbf(raw)
    addr, length = struct.unpack_from(">II", body, 0)
    cal = body[8:8 + length]
    blk_crc = struct.unpack_from(">H", body, 8 + length)[0]
    ok = True
    lines = [f"== {label}"]
    tail = len(body) - (8 + length + 2)
    good = addr == LOAD and length == 0x640D and tail == 0
    ok &= good
    lines.append(f"  block addr=0x{addr:08X} len=0x{length:X} trailing={tail}  {'OK' if good else 'BAD'}")
    regs, idx_end = regions(cal)
    bad = [n for n, (_, a, b, st) in enumerate(regs) if jam(cal[a:b]) != st]
    ok &= not bad
    lines.append(
        f"  L1 per-record JAMCRC: {len(regs) - len(bad)}/{len(regs)} match  "
        f"{'OK' if not bad else 'BAD ' + str(bad)}"
    )
    m_st = struct.unpack_from(">I", cal, 0x1C)[0]
    m_c = meta_digest(cal, idx_end)
    ok &= m_st == m_c
    lines.append(f"  L2 BootNfo+0x1C: stored {m_st:08X} computed {m_c:08X}  {'OK' if m_st == m_c else 'BAD'}")
    tag = struct.unpack_from(">I", cal, 0x18)[0]
    ok &= tag == 0x340BC6D9
    lines.append(f"     BootNfo+0x18 tag {tag:08X}  {'OK' if tag == 0x340BC6D9 else 'BAD'}")
    c16 = crc16_ccitt(cal)
    ok &= c16 == blk_crc
    lines.append(f"  L3 VBF block CRC16: stored {blk_crc:04X} computed {c16:04X}  {'OK' if c16 == blk_crc else 'BAD'}")
    key = b"file_checksum = 0x"
    p = hdr.index(key) + len(key)
    f_st = int(hdr[p:p + 8], 16)
    f_c = zlib.crc32(body) & 0xFFFFFFFF
    ok &= f_st == f_c
    lines.append(f"  L4 VBF file_checksum: stored {f_st:08X} computed {f_c:08X}  {'OK' if f_st == f_c else 'BAD'}")
    summary = {
        "bootnfo_1c": m_st,
        "crc16": blk_crc,
        "file_crc32": f_st,
        "rec_crcs": {r: regs[r][3] for r in AHB_RECS},
    }
    return ok, lines, (hdr, body, cal, regs, idx_end, p, summary)


def build_one(base_path: Path, out_path: Path, values: dict, recs: tuple[int, ...] = AHB_RECS) -> dict:
    raw = base_path.read_bytes()
    ok, lines, (hdr, body, cal, regs, idx_end, fpos, _) = verify(raw, f"BASE {base_path}")
    print("\n".join(lines))
    if not ok:
        sys.exit(f"base file {base_path} does not verify - refusing to build")

    new = bytearray(cal)
    for rec in recs:
        if rec not in AHB_RECS:
            sys.exit(f"record {rec} is not an AHB record (expected one of {AHB_RECS})")
        row_off, lo, hi, _ = regs[rec]
        if hi - lo != AHB_REC_SIZE:
            sys.exit(f"record {rec} has size 0x{hi - lo:X}, expected 0x{AHB_REC_SIZE:X}")
        print(f"-- patch Rec {rec} @ cal+0x{lo:04X} (flash 0x{LOAD + lo:08X})")
        for key, new_val in values.items():
            label, off, fmt, expected_map = FIELD_DEFS[key]
            expected_old = expected_map[rec]
            cur_bytes = bytes(new[lo + off:lo + off + struct.calcsize(fmt)])
            exp_bytes = struct.pack(fmt, expected_old)
            if cur_bytes != exp_bytes:
                cur_val = struct.unpack(fmt, cur_bytes)[0]
                sys.exit(
                    f"Rec {rec} {label}: expected stock {expected_old!r} ({exp_bytes.hex().upper()}), "
                    f"found {cur_val!r} ({cur_bytes.hex().upper()}) - refusing"
                )
            new_bytes = struct.pack(fmt, new_val)
            struct.pack_into(fmt, new, lo + off, new_val)
            print(
                f"   {label} cal+0x{lo + off:04X} (0x{LOAD + lo + off:08X}): "
                f"{expected_old!r} ({exp_bytes.hex().upper()}) -> {new_val!r} ({new_bytes.hex().upper()})"
            )
        new_rec_crc = jam(bytes(new[lo:hi]))
        struct.pack_into(">I", new, row_off + 8, new_rec_crc)
        print(f"   L1 Rec {rec} JAMCRC -> 0x{new_rec_crc:08X}")

    struct.pack_into(">I", new, 0x1C, meta_digest(bytes(new), idx_end))
    new_bytes_all = bytes(new)

    nbody = body[:8] + new_bytes_all + struct.pack(">H", crc16_ccitt(new_bytes_all))
    nhdr = hdr[:fpos] + (b"%08X" % (zlib.crc32(nbody) & 0xFFFFFFFF)) + hdr[fpos + 8:]
    out = nhdr + nbody
    assert len(out) == len(raw), f"length mismatch: {len(out)} != {len(raw)}"
    out_path.write_bytes(out)

    ok2, lines2, (_, _, _, _, _, _, summary) = verify(out_path.read_bytes(), f"OUT  {out_path}")
    print("\n".join(lines2))
    if not ok2:
        sys.exit(f"output {out_path} failed verification")
    return summary


def build_all(repo_root: Path) -> None:
    cal_dir = repo_root / "firmware" / "patched" / "cal"
    targets = [
        (
            cal_dir / "F1FT-14F398-AG_AHB_35_25_2s.VBF",
            cal_dir / "F1FT-14F398-AG_AHB_35_25_2s_SIGNFIX.VBF",
            "a2",
        ),
        (
            cal_dir / "F1FT-14F398-AG_LKA35_LCA35_HOLD12_AHB30_25_1p5s_LCA_BALANCED_REC5.VBF",
            cal_dir / "F1FT-14F398-AG_LKA35_LCA35_HOLD12_AHB30_25_1p5s_LCA_BALANCED_REC5_SIGNFIX.VBF",
            "a2",
        ),
        (
            cal_dir / "F1FT-14F398-AG_LKA35_LCA35_HOLD12_AHB30_25_1p5s_LCA_BALANCED_REC5.VBF",
            cal_dir / "F1FT-14F398-AG_LKA35_LCA35_HOLD12_AHB30_25_1p5s_LCA_BALANCED_REC5_SIGNFIX_NV.VBF",
            "a2-nv",
        ),
    ]
    results = []
    for base, out, prof in targets:
        print("=" * 78)
        summary = build_one(base, out, PROFILES[prof], AHB_RECS)
        results.append((out.name, prof, summary))

    print("\n" + "=" * 78)
    print("SUMMARY — 3 SIGNFIX CAL VBFs (all 4/4 layers verified)")
    for name, prof, s in results:
        print(
            f"  {name} [{prof}]: BootNfo+0x1C=0x{s['bootnfo_1c']:08X}  "
            f"CRC16=0x{s['crc16']:04X}  FileCRC32=0x{s['file_crc32']:08X}  "
            f"R27={s['rec_crcs'][27]:08X} R28={s['rec_crcs'][28]:08X} R29={s['rec_crcs'][29]:08X}"
        )


def main() -> None:
    repo_root = Path(__file__).resolve().parents[2]
    if len(sys.argv) == 1 or (len(sys.argv) == 2 and sys.argv[1] == "--all"):
        build_all(repo_root)
        return

    ap = argparse.ArgumentParser(description="Build AHB Road-Sign False-Dip (SIGNFIX) CAL VBFs.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_build = sub.add_parser("build", help="Build a single custom SIGNFIX CAL VBF")
    p_build.add_argument("base", type=Path)
    p_build.add_argument("out", type=Path)
    p_build.add_argument("--profile", choices=sorted(PROFILES.keys()), default="a2")
    p_build.add_argument("--recs", default="27,28,29", help="Comma-separated AHB record IDs (default: 27,28,29)")
    p_build.add_argument("--luma-weight", type=float)
    p_build.add_argument("--min-frames", type=int)
    p_build.add_argument("--sat-offset", type=int)
    p_build.add_argument("--min-luma", type=int)
    p_build.add_argument("--vhor-off", type=int)
    p_build.add_argument("--delay-frames", type=int)
    p_build.add_argument("--edge-x", type=float)
    p_build.add_argument("--upper-z", type=float)

    p_ver = sub.add_parser("verify", help="Verify 4 integrity layers of a CAL VBF")
    p_ver.add_argument("vbf", type=Path)

    args = ap.parse_args()
    if args.cmd == "verify":
        ok, lines, _ = verify(args.vbf.read_bytes(), str(args.vbf))
        print("\n".join(lines))
        sys.exit(0 if ok else 1)

    vals = dict(PROFILES[args.profile])
    overrides = {
        "luma_weight": args.luma_weight,
        "min_frames": args.min_frames,
        "sat_offset": args.sat_offset,
        "min_luma": args.min_luma,
        "vhor_off": args.vhor_off,
        "delay_frames": args.delay_frames,
        "edge_x": args.edge_x,
        "upper_z": args.upper_z,
    }
    for k, v in overrides.items():
        if v is not None:
            vals[k] = v
    recs = tuple(int(x.strip()) for x in args.recs.split(",") if x.strip())
    build_one(args.base, args.out, vals, recs)


if __name__ == "__main__":
    main()
