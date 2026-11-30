#!/usr/bin/env python3
"""F1FT-14F398-AG LCA calibration builder (parameterized, read-safe).

Edits big-endian float32 fields of ONE 0x624 LKA/LCA record and re-closes all
four integrity layers (per-record JAMCRC, BootNfo+0x1C, VBF block CRC16, VBF
header file_checksum). Refuses to write unless the base file verifies on all
four layers and each edited field holds its expected old value.

Field offsets within the 0x624 record (verified on stock Rec 5):
  T_LA    rec+0x5FC   (RAM 0x804A0E)   stock 0.5 s
  L_max   rec+0x600   (RAM 0x804A10)   stock 60.0 m
  K_head0 rec+0x614   (RAM 0x804A1A/1C) stock 0.4   [THE live heading gain]
  K_head1 rec+0x618   -- DEAD (never read); do NOT rely on it
  K_curv  rec+0x620   (RAM 0x804A20)   stock 0.8   [left untouched here]

usage: build_lca_cal.py <base.vbf> <out.vbf> --rec N
                        [--t-la S] [--l-max M] [--k-head0 K]
Only the options you pass are changed; each must match its stock old value.
"""
import argparse
import struct
import sys
import zlib

LOAD = 0x00902000
IDX = 0x74
FLAGS = 0x000C0100
REC_SIZE = 0x624

# name -> (offset, expected_old_on_stock_rec5)
FIELD_DEFS = {
    "t_la": ("T_LA    [s]", 0x5FC, 0.5),
    "l_max": ("L_max   [m]", 0x600, 60.0),
    "k_head0": ("K_head0 [-]", 0x614, 0.4),
}


def crc16_ccitt(data):
    c = 0xFFFF
    for x in data:
        c ^= x << 8
        for _ in range(8):
            c = ((c << 1) ^ 0x1021) & 0xFFFF if c & 0x8000 else (c << 1) & 0xFFFF
    return c


def jam(data):
    return ~zlib.crc32(data) & 0xFFFFFFFF


def split_vbf(raw):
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


def index_rows(cal):
    rows, o = [], IDX
    while struct.unpack_from(">I", cal, o + 4)[0] == FLAGS:
        rows.append((o, struct.unpack_from(">I", cal, o)[0], struct.unpack_from(">I", cal, o + 8)[0]))
        o += 12
    return rows, o


def regions(cal):
    rows, idx_end = index_rows(cal)
    end = struct.unpack_from(">I", cal, 0x14)[0] - LOAD
    out = []
    for n, (row_off, off, stored) in enumerate(rows):
        nxt = rows[n + 1][1] if n + 1 < len(rows) else end
        out.append((row_off, off, nxt, stored))
    return out, idx_end


def meta_digest(cal, idx_end):
    return jam(cal[0x00:0x10] + cal[0x28:idx_end])


def verify(raw, label):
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
    lines.append(f"  L1 per-record JAMCRC: {len(regs) - len(bad)}/{len(regs)} match  {'OK' if not bad else 'BAD ' + str(bad)}")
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
    return ok, lines, (hdr, body, cal, regs, idx_end, p)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("base")
    ap.add_argument("out")
    ap.add_argument("--rec", type=int, required=True)
    ap.add_argument("--t-la", type=float)
    ap.add_argument("--l-max", type=float)
    ap.add_argument("--k-head0", type=float)
    a = ap.parse_args()
    edits = {k: v for k, v in (("t_la", a.t_la), ("l_max", a.l_max), ("k_head0", a.k_head0)) if v is not None}
    if not edits:
        sys.exit("nothing to change: pass at least one of --t-la/--l-max/--k-head0")

    raw = open(a.base, "rb").read()
    ok, lines, (hdr, body, cal, regs, idx_end, fpos) = verify(raw, "BASE " + a.base)
    print("\n".join(lines))
    if not ok:
        sys.exit("base file does not verify - refusing to build")

    row_off, lo, hi, _ = regs[a.rec]
    if hi - lo != REC_SIZE:
        sys.exit(f"record {a.rec} is not a 0x624 LKA/LCA record")
    new = bytearray(cal)
    print(f"-- patch Rec {a.rec} @ cal 0x{lo:04X} (flash 0x{LOAD + lo:08X})")
    for key, val in edits.items():
        name, off, old = FIELD_DEFS[key]
        cur = struct.unpack_from(">f", new, lo + off)[0]
        if struct.pack(">f", cur) != struct.pack(">f", old):
            sys.exit(f"{name}: expected stock {old}, found {cur} - refusing")
        struct.pack_into(">f", new, lo + off, val)
        print(f"   {name} rec+0x{off:03X} cal 0x{lo + off:04X}: {old} -> {val}")
    struct.pack_into(">I", new, row_off + 8, jam(bytes(new[lo:hi])))
    struct.pack_into(">I", new, 0x1C, meta_digest(bytes(new), idx_end))
    new = bytes(new)

    nbody = body[:8] + new + struct.pack(">H", crc16_ccitt(new))
    nhdr = hdr[:fpos] + b"%08X" % (zlib.crc32(nbody) & 0xFFFFFFFF) + hdr[fpos + 8:]
    out = nhdr + nbody
    assert len(out) == len(raw)
    open(a.out, "wb").write(out)

    ok2, lines2, _ = verify(open(a.out, "rb").read(), "OUT  " + a.out)
    print("\n".join(lines2))
    if not ok2:
        sys.exit("output failed verification")


if __name__ == "__main__":
    main()
