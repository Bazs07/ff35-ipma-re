#!/usr/bin/env python3
"""Validate and inspect Ford Focus Mk3.5 IPMA (F1FT-14F398-AG) calibration schema.

Loads:
  - firmware/stock/extracted/F1FT-14F398-AG.block00.0x00902000.bin
  - docs/re/cal_schema.json

Validates:
  1. Container size (25,613 B / 0x640D), BootNfo magic (0xAA5AA555), algo tag
     (0x340BC6D9), and L2 metadata JAMCRC-32 at BootNfo+0x1C (0xBFEB7F98).
  2. All 30 record descriptors (cal+0x74..0x1DB): exact offset, end, size, flags
     (0x000C0100), contiguity (0 gaps / 0 overlaps), and L1 per-record JAMCRC-32.
  3. All 6 record families: 0 overlapping field bytes, 0 out-of-bounds fields,
     0 unmapped gaps, exact endian/type/count size consistency, and exact binary
     value match for every field across every record in the family.
  4. Coverage statistics per family, per payload, and across the full container.

Usage:
  python -B tools/re/parse_cal_schema.py
  python -B tools/re/parse_cal_schema.py --family AHB_HLA --rec 27
  python -B tools/re/parse_cal_schema.py --diff LKS_LDW_LKA_LCA
"""
from __future__ import annotations

import argparse
import json
import math
import struct
import sys
import zlib
from pathlib import Path

LOAD_ADDR = 0x00902000
DESC_OFFSET = 0x74
DESC_END = 0x1DC
DESC_FLAGS = 0x000C0100

ELEM_SIZES = {
    "f32": 4,
    "u32": 4,
    "s32": 4,
    "u16": 2,
    "s16": 2,
    "u8": 1,
    "s8": 1,
    "pad": 1,
    "bytes": 1,
}


def jamcrc32(data: bytes) -> int:
    return ~zlib.crc32(data) & 0xFFFFFFFF


def unpack_elem(raw: bytes, elem_type: str, endian: str):
    pfx = ">" if endian == "big" else "<"
    if elem_type == "f32":
        return struct.unpack(pfx + "f", raw)[0]
    if elem_type == "u32":
        return struct.unpack(pfx + "I", raw)[0]
    if elem_type == "s32":
        return struct.unpack(pfx + "i", raw)[0]
    if elem_type == "u16":
        return struct.unpack(pfx + "H", raw)[0]
    if elem_type == "s16":
        return struct.unpack(pfx + "h", raw)[0]
    if elem_type == "u8":
        return raw[0]
    if elem_type == "s8":
        return struct.unpack(pfx + "b", raw)[0]
    raise ValueError(f"Unsupported elem_type: {elem_type}")


def unpack_field(cal: bytes, rec_start: int, field: dict):
    off = rec_start + field["offset"]
    sz = field["size"]
    et = field["elem_type"]
    cnt = field["count"]
    endian = field.get("endian", "big")
    if et in ("pad", "bytes"):
        return cal[off : off + sz].hex(" ").upper()
    es = ELEM_SIZES[et]
    if cnt == 1:
        return unpack_elem(cal[off : off + es], et, endian)
    return [unpack_elem(cal[off + k * es : off + (k + 1) * es], et, endian) for k in range(cnt)]


def values_match(actual, expected, elem_type: str) -> bool:
    if isinstance(actual, list) and isinstance(expected, list):
        if len(actual) != len(expected):
            return False
        return all(values_match(a, e, elem_type) for a, e in zip(actual, expected))
    if elem_type == "f32":
        return math.isclose(float(actual), float(expected), rel_tol=1e-5, abs_tol=1e-6)
    return actual == expected


def validate(cal: bytes, schema: dict) -> tuple[bool, list[str], dict]:
    errors: list[str] = []

    # 1. Container-level checks
    exp_len = schema["target"]["total_size_bytes"]
    if len(cal) != exp_len:
        errors.append(f"Container size mismatch: binary={len(cal)}, schema={exp_len}")

    magic = struct.unpack_from(">I", cal, 0x0C)[0]
    if magic != 0xAA5AA555:
        errors.append(f"BootNfo magic mismatch: 0x{magic:08X} != 0xAA5AA555")

    tag = struct.unpack_from(">I", cal, 0x18)[0]
    if tag != 0x340BC6D9:
        errors.append(f"BootNfo+0x18 tag mismatch: 0x{tag:08X} != 0x340BC6D9")

    meta_stored = struct.unpack_from(">I", cal, 0x1C)[0]
    meta_calc = jamcrc32(cal[0x00:0x10] + cal[0x28:DESC_END])
    if meta_stored != meta_calc:
        errors.append(f"L2 BootNfo+0x1C JAMCRC mismatch: stored=0x{meta_stored:08X} calc=0x{meta_calc:08X}")

    end_off = struct.unpack_from(">I", cal, 0x14)[0] - LOAD_ADDR
    if end_off != 0x640C:
        errors.append(f"Header end offset mismatch: 0x{end_off:X} != 0x640C")

    # 2. All 30 record descriptors
    recs = schema["records"]
    if len(recs) != 30:
        errors.append(f"Expected 30 records in schema, got {len(recs)}")

    prev_end = DESC_END
    rec_by_idx: dict[int, dict] = {}
    for idx, rec in enumerate(recs):
        rec_by_idx[rec["index"]] = rec
        if rec["index"] != idx:
            errors.append(f"Record index out of order: expected {idx}, got {rec['index']}")
        ro = DESC_OFFSET + idx * 12
        bin_off, bin_flg, bin_crc = struct.unpack_from(">III", cal, ro)
        if bin_flg != DESC_FLAGS:
            errors.append(f"Rec {idx}: flags 0x{bin_flg:08X} != 0x{DESC_FLAGS:08X}")
        if bin_off != rec["offset"]:
            errors.append(f"Rec {idx}: offset mismatch binary=0x{bin_off:X} schema=0x{rec['offset']:X}")
        if rec["offset"] != prev_end:
            errors.append(f"Rec {idx}: non-contiguous offset 0x{rec['offset']:X} != prev_end 0x{prev_end:X}")
        if rec["end_offset"] - rec["offset"] != rec["size"]:
            errors.append(f"Rec {idx}: size mismatch end-start != size")
        calc_crc = jamcrc32(cal[rec["offset"] : rec["end_offset"]])
        if calc_crc != bin_crc or f"0x{calc_crc:08X}" != rec["jamcrc32"]:
            errors.append(
                f"Rec {idx}: L1 JAMCRC mismatch bin=0x{bin_crc:08X} calc=0x{calc_crc:08X} schema={rec['jamcrc32']}"
            )
        prev_end = rec["end_offset"]

    if prev_end != end_off:
        errors.append(f"Last record end 0x{prev_end:X} != block end 0x{end_off:X}")

    # 3. Validate all families: 0 overlaps, bounds, type sizes, binary values
    stats: dict[str, dict] = {}
    fam_rec_seen: set[int] = set()

    for fname, fobj in schema["families"].items():
        rsz = fobj["record_size"]
        ridxs = fobj["record_indices"]
        for r in ridxs:
            if r in fam_rec_seen:
                errors.append(f"Record {r} assigned to multiple families")
            fam_rec_seen.add(r)
            if rec_by_idx[r]["size"] != rsz:
                errors.append(f"Family {fname} Rec {r}: size {rec_by_idx[r]['size']} != {rsz}")

        byte_owner: list[str | None] = [None] * rsz
        verified_b = 0
        partial_b = 0
        unused_pad_b = 0
        unused_dead_b = 0
        unknown_b = 0
        checked_fields = 0

        for field in fobj["fields"]:
            off = field["offset"]
            sz = field["size"]
            et = field["elem_type"]
            cnt = field["count"]
            st = field["status"]
            name = field["name"]

            if et not in ELEM_SIZES:
                errors.append(f"{fname}.{name}: unknown elem_type {et!r}")
                continue
            if sz != ELEM_SIZES[et] * cnt:
                errors.append(f"{fname}.{name}: size {sz} != elem_size({ELEM_SIZES[et]}) * count({cnt})")
            if off < 0 or off + sz > rsz:
                errors.append(f"{fname}.{name}: out of bounds [0x{off:X}..0x{off+sz:X}) > 0x{rsz:X}")
                continue
            for b in range(off, off + sz):
                if byte_owner[b] is not None:
                    errors.append(f"{fname}: byte overlap at +0x{b:03X} between {byte_owner[b]} and {name}")
                byte_owner[b] = name

            if st == "VERIFIED":
                verified_b += sz
            elif st == "PARTIAL":
                partial_b += sz
            elif st == "UNUSED":
                if et == "pad":
                    unused_pad_b += sz
                else:
                    unused_dead_b += sz
            else:
                unknown_b += sz

            # Verify binary values against stock_rec_values across ALL records in family
            sv = field["stock_rec_values"]
            actual_per_rec = {}
            for r in ridxs:
                act = unpack_field(cal, rec_by_idx[r]["offset"], field)
                actual_per_rec[str(r)] = act
                if "all" in sv:
                    exp = sv["all"]
                elif str(r) in sv:
                    exp = sv[str(r)]
                else:
                    errors.append(f"{fname}.{name}: missing stock_rec_values entry for Rec {r}")
                    continue
                if not values_match(act, exp, et):
                    errors.append(f"{fname}.{name} Rec {r}: binary={act!r} != schema={exp!r}")
            # Verify pad bytes are genuinely all 0x00 across all records
            if et == "pad":
                for r in ridxs:
                    raw_pad = cal[rec_by_idx[r]["offset"] + off : rec_by_idx[r]["offset"] + off + sz]
                    if any(x != 0 for x in raw_pad):
                        errors.append(f"{fname}.{name} Rec {r}: pad byte is non-zero ({raw_pad.hex().upper()})")
            checked_fields += 1

        unmapped = [i for i, owner in enumerate(byte_owner) if owner is None]
        if unmapped:
            errors.append(f"{fname}: {len(unmapped)} unmapped bytes: {[hex(x) for x in unmapped[:16]]}")
            unknown_b += len(unmapped)

        stats[fname] = {
            "records": len(ridxs),
            "record_size": rsz,
            "total_bytes": rsz * len(ridxs),
            "fields": checked_fields,
            "verified_per_rec": verified_b,
            "partial_per_rec": partial_b,
            "unused_pad_per_rec": unused_pad_b,
            "unused_dead_per_rec": unused_dead_b,
            "unknown_per_rec": unknown_b,
        }

    missing_recs = sorted(set(range(30)) - fam_rec_seen)
    if missing_recs:
        errors.append(f"Records missing from families: {missing_recs}")

    return len(errors) == 0, errors, stats


def print_report(cal: bytes, schema: dict, ok: bool, errors: list[str], stats: dict) -> None:
    print("=" * 94)
    print("Ford Focus Mk3.5 IPMA (F1FT-14F398-AG) Calibration Schema Validation Report")
    print("=" * 94)
    print(f"Binary size       : {len(cal):,} B (0x{len(cal):04X}) | Load: {schema['target']['load_address']}..{schema['target']['end_address']}")
    print(f"BootNfo+0x1C CRC  : 0x{struct.unpack_from('>I', cal, 0x1C)[0]:08X} (computed 0x{jamcrc32(cal[0x00:0x10]+cal[0x28:DESC_END]):08X})")
    print(f"Records validated : {len(schema['records'])}/30 (L1 per-record JAMCRC + contiguity + bounds)")
    print("-" * 94)
    print(f"{'Family':<18} {'Recs':>4} {'Sz/Rec':>7} {'Total B':>8} {'Fields':>6} {'VERIFIED':>14} {'PAD(00)':>9} {'DEAD':>7} {'UNKNOWN':>8}")
    print("-" * 94)

    tot_b = tot_v = tot_p = tot_d = tot_u = tot_f = 0
    for fname, st in stats.items():
        n = st["records"]
        rsz = st["record_size"]
        tb = st["total_bytes"]
        vb = st["verified_per_rec"] * n
        pb = st["unused_pad_per_rec"] * n
        db = st["unused_dead_per_rec"] * n
        ub = st["unknown_per_rec"] * n
        tot_b += tb
        tot_v += vb
        tot_p += pb
        tot_d += db
        tot_u += ub
        tot_f += st["fields"]
        pct_v = 100.0 * st["verified_per_rec"] / rsz
        print(f"{fname:<18} {n:>4} {rsz:>7} {tb:>8,} {st['fields']:>6} {vb:>7,} ({pct_v:5.1f}%) {pb:>9,} {db:>7,} {ub:>8,}")

    print("-" * 94)
    pct_pv = 100.0 * tot_v / tot_b
    pct_pa = 100.0 * (tot_v + tot_p + tot_d) / tot_b
    print(f"{'PAYLOAD TOTAL':<18} {30:>4} {'-':>7} {tot_b:>8,} {tot_f:>6} {tot_v:>7,} ({pct_pv:5.1f}%) {tot_p:>9,} {tot_d:>7,} {tot_u:>8,}")
    hdr_trailer = DESC_END + 1  # 476 B header+desc + 1 B trailing 0xFF
    full_v = tot_v + hdr_trailer
    full_a = full_v + tot_p + tot_d
    print(f"{'CONTAINER TOTAL':<18} {'ALL':>4} {'-':>7} {len(cal):>8,} {tot_f:>6} {full_v:>7,} ({100.0*full_v/len(cal):5.1f}%) {tot_p:>9,} {tot_d:>7,} {tot_u:>8,}")
    print("=" * 94)
    print(f"Accounted payload bytes   : {tot_v + tot_p + tot_d:,} / {tot_b:,} ({pct_pa:.2f}%) | Active VERIFIED: {pct_pv:.2f}% | UNKNOWN: {tot_u}")
    print(f"Accounted container bytes : {full_a:,} / {len(cal):,} ({100.0*full_a/len(cal):.2f}%) | 0 overlaps | 0 gaps")
    if ok:
        print("VALIDATION RESULT: PASS (0 errors)")
    else:
        print(f"VALIDATION RESULT: FAIL ({len(errors)} errors)")
        for e in errors[:50]:
            print("  ERROR:", e)


def main() -> None:
    repo_root = Path(__file__).resolve().parents[2]
    ap = argparse.ArgumentParser(description="Validate and inspect F1FT-14F398-AG calibration schema.")
    ap.add_argument(
        "--bin",
        type=Path,
        default=repo_root / "firmware" / "stock" / "extracted" / "F1FT-14F398-AG.block00.0x00902000.bin",
        help="Path to extracted calibration block binary",
    )
    ap.add_argument(
        "--schema",
        type=Path,
        default=repo_root / "docs" / "re" / "cal_schema.json",
        help="Path to cal_schema.json",
    )
    ap.add_argument("--family", help="Print all fields for one family")
    ap.add_argument("--rec", type=int, help="Record index to display with --family")
    ap.add_argument("--diff", help="Print only fields that vary across records for a family")
    args = ap.parse_args()

    cal = args.bin.read_bytes()
    schema = json.loads(args.schema.read_text(encoding="utf-8"))

    ok, errors, stats = validate(cal, schema)
    print_report(cal, schema, ok, errors, stats)

    rec_by_idx = {r["index"]: r for r in schema["records"]}

    if args.family:
        fobj = schema["families"][args.family]
        r = args.rec if args.rec is not None else fobj["record_indices"][0]
        print(f"\n--- Family {args.family} (Rec {r} @ cal+0x{rec_by_idx[r]['offset']:04X}) ---")
        for fld in fobj["fields"]:
            val = unpack_field(cal, rec_by_idx[r]["offset"], fld)
            print(f"  +0x{fld['offset']:03X} ({fld['size']:3d}B {fld['type']:<8s}) {fld['name']:<36s} = {val}  [{fld['status']}] -> {fld['ram_addr']}")

    if args.diff:
        fobj = schema["families"][args.diff]
        print(f"\n--- Varying fields in {args.diff} ({fobj['record_indices']}) ---")
        for fld in fobj["fields"]:
            if fld["varies_across_records"]:
                print(f"  +0x{fld['offset']:03X} {fld['name']:<36s}: {fld['stock_rec_values']}")

    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
