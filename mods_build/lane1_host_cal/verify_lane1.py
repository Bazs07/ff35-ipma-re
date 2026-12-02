#!/usr/bin/env python3
"""Independent verifier for lane 1 outputs. Shares NO code with the builder or
with build_ahb_signfix_cal.py: own VBF parser, CRC16 via binascii.crc_hqx,
JAMCRC via zlib, expected byte diff derived from the spec, not from manifests.
Writes VERIFY_LOG.md next to this file."""
from __future__ import annotations

import binascii
import re
import struct
import subprocess
import sys
import zlib
from pathlib import Path

LANE = Path(__file__).resolve().parent
REPO = LANE.parents[1]
STOCK_VBF = REPO / "firmware" / "stock" / "F1FT-14F398-AG.VBF"
STOCK_BIN = REPO / "firmware" / "stock" / "extracted" / "F1FT-14F398-AG.block00.0x00902000.bin"
VALIDATOR = REPO / "tools" / "re" / "parse_cal_schema.py"
OUT = LANE / "out"
R13 = 0x51B0
LOG: list[str] = []


def log(s: str = "") -> None:
    print(s)
    LOG.append(s)


def parse_vbf(raw: bytes):
    m = re.search(rb"header\s*\{", raw)
    i, depth = m.end() - 1, 0
    for j in range(i, len(raw)):
        if raw[j] == 0x7B:
            depth += 1
        elif raw[j] == 0x7D:
            depth -= 1
            if depth == 0:
                break
    hdr, body = raw[:j + 1], raw[j + 1:]
    blocks, p = [], 0
    while p < len(body):
        a, n = struct.unpack_from(">II", body, p)
        data = body[p + 8:p + 8 + n]
        c = struct.unpack_from(">H", body, p + 8 + n)[0]
        blocks.append((a, data, c))
        p += 8 + n + 2
    fck = int(re.search(rb"file_checksum\s*=\s*0x([0-9A-Fa-f]{8})", hdr).group(1), 16)
    return hdr, body, blocks, fck


def jam(b: bytes) -> int:
    return zlib.crc32(b) ^ 0xFFFFFFFF


def layers(cal: bytes, blk_crc: int, body: bytes, fck: int) -> list[tuple[str, bool, str]]:
    res = []
    rows, o = [], 0x74
    while struct.unpack_from(">I", cal, o + 4)[0] == 0x000C0100:
        rows.append(struct.unpack_from(">III", cal, o))
        o += 12
    end = struct.unpack_from(">I", cal, 0x14)[0] - 0x902000
    bad = []
    for n, (off, _, st) in enumerate(rows):
        nxt = rows[n + 1][0] if n + 1 < len(rows) else end
        if jam(cal[off:nxt]) != st:
            bad.append(n)
    res.append(("L1 per-record JAMCRC-32", not bad and len(rows) == 30, f"{30 - len(bad)}/{len(rows)} ok"))
    m_st = struct.unpack_from(">I", cal, 0x1C)[0]
    m_c = jam(cal[0:0x10] + cal[0x28:o])
    res.append(("L2 BootNfo+0x1C JAMCRC-32", m_st == m_c, f"stored {m_st:08X} calc {m_c:08X}"))
    c16 = binascii.crc_hqx(cal, 0xFFFF)
    res.append(("L3 VBF block CRC16-CCITT", c16 == blk_crc, f"stored {blk_crc:04X} calc {c16:04X}"))
    f = zlib.crc32(body)
    res.append(("L4 VBF file_checksum CRC-32", f == fck, f"stored {fck:08X} calc {f:08X}"))
    return res


# expected changed byte ranges inside Rec 13 per variant (derived from the spec)
def exp_r1(idx):
    return {R13 + 4 * k + i for k in idx for i in range(4)}, {R13 + 4 * k: 0.45 for k in idx}


R1_SEL = [4, 6, 8, 10, 12, 14, 16, 18, 20, 24]
STOCK_KPH_MAX = {v: m for v, m in zip(range(5, 185, 5), [200, 200, 200, 400, 400, 400, 400, 600, 600, 1200, 1200, 1400, 1400, 1600, 1600, 2200, 2200, 2600, 2600, 4500, 4500, 6600, 6600, 7200, 7200, 7800, 7800] + [8400] * 9)}
STOCK_MPH_MAX = {v: m for v, m in zip(range(5, 185, 5), [200, 200, 400, 400, 600, 1200, 1200, 1400, 1600, 2600, 2600, 4500, 5100, 6000, 1600, 2200, 2200, 2600, 2600, 4500, 4500, 6600, 6600, 7200, 7200, 7800, 7800] + [8400] * 9)}


def exp_r3():
    rng, vals = set(), {}
    for base, tbl in ((0x0A8, STOCK_KPH_MAX), (0x1D0, STOCK_MPH_MAX)):
        for v, mx in tbl.items():
            tgt = 2000 if 20 <= v <= 45 else 3000 if 50 <= v <= 75 else 4000 if 80 <= v <= 95 else None
            if tgt is None or tgt <= mx:
                continue
            off = R13 + base + ((v - 5) // 5) * 8 + 4
            rng |= {off + i for i in range(4)}
            vals[off] = float(tgt)
    return rng, vals


def exp_r2():
    return {R13 + 0x9E, R13 + 0x9F}, {}


def union(*xs):
    r, v = set(), {}
    for a, b in xs:
        r |= a
        v.update(b)
    return r, v


EXPECT = {
    "F1FT-14F398-AG_TSR_R1_CONF045_SEL.VBF": exp_r1(R1_SEL),
    "F1FT-14F398-AG_TSR_R1U_CONF045_ALL.VBF": exp_r1(list(range(33))),
    "F1FT-14F398-AG_TSR_R2_NEWPHASE1000MS.VBF": exp_r2(),
    "F1FT-14F398-AG_TSR_R3_PERSIST_MAX.VBF": exp_r3(),
    "F1FT-14F398-AG_TSR_COMBINED_R1_R2_R3.VBF": union(exp_r1(R1_SEL), exp_r2(), exp_r3()),
}
CRC_BYTES = set(range(0x74 + 13 * 12 + 8, 0x74 + 13 * 12 + 12)) | set(range(0x1C, 0x20))


def run_validator(binp: Path, schema: Path | None) -> tuple[bool, str]:
    cmd = [sys.executable, "-B", str(VALIDATOR), "--bin", str(binp)]
    if schema:
        cmd += ["--schema", str(schema)]
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    tail = [l for l in p.stdout.splitlines() if "ERROR" in l or "PASS" in l.upper() or "FAIL" in l.upper()][:8]
    return p.returncode == 0, "; ".join(t.strip() for t in tail) or p.stdout.strip().splitlines()[-1]


def main() -> int:
    allok = True
    sraw = STOCK_VBF.read_bytes()
    shdr, sbody, sblocks, sfck = parse_vbf(sraw)
    scal = sblocks[0][1]
    log("# Lane 1 — független ellenőrzési napló (verify_lane1.py)\n")
    log("```")
    log(f"stock VBF: {STOCK_VBF.relative_to(REPO)}  size={len(sraw)}")
    assert scal == STOCK_BIN.read_bytes(), "stock VBF block != extracted stock bin"
    log("stock VBF block00 == firmware/stock/extracted/...block00.bin : OK")
    for name, ok, d in layers(scal, sblocks[0][2], sbody, sfck):
        log(f"  STOCK {name:30s} {'OK' if ok else 'BAD'}  {d}")
        allok &= ok
    ok, d = run_validator(STOCK_BIN, None)
    log(f"  STOCK parse_cal_schema.py: {'PASS' if ok else 'FAIL'}  {d}")
    allok &= ok
    log("```\n")

    for name, (rng, vals) in EXPECT.items():
        vbf = OUT / name
        log(f"## {name}\n")
        log("```")
        raw = vbf.read_bytes()
        hdr, body, blocks, fck = parse_vbf(raw)
        good = len(blocks) == 1 and blocks[0][0] == 0x902000 and len(blocks[0][1]) == 0x640D and len(raw) == len(sraw)
        log(f"VBF re-parse: blocks={len(blocks)} addr=0x{blocks[0][0]:08X} len=0x{len(blocks[0][1]):X} size={len(raw)}  {'OK' if good else 'BAD'}")
        allok &= good
        hdiff = [i for i in range(len(shdr)) if shdr[i] != hdr[i]] if len(shdr) == len(hdr) else ["len"]
        fpos = shdr.index(b"file_checksum")
        hok = all(isinstance(i, int) and fpos < i < fpos + 40 for i in hdiff)
        log(f"VBF header: {len(hdiff)} differing bytes, all inside file_checksum value: {'OK' if hok else 'BAD'}")
        allok &= hok
        cal = blocks[0][1]
        for lname, ok, d in layers(cal, blocks[0][2], body, fck):
            log(f"  {lname:30s} {'OK' if ok else 'BAD'}  {d}")
            allok &= ok
        diff = [i for i in range(len(scal)) if scal[i] != cal[i]]
        unexpected = [i for i in diff if i not in rng and i not in CRC_BYTES]
        missing_fields = [o for o in vals if cal[o:o + 4] == scal[o:o + 4]]
        log(f"byte diff vs stock: {len(diff)} bytes; outside (intended ∪ CRC fields): {len(unexpected)}  {'OK' if not unexpected else 'BAD ' + str([hex(x) for x in unexpected[:10]])}")
        allok &= not unexpected and not missing_fields
        # value check of every intended field
        vbad = []
        for o, v in vals.items():
            got = struct.unpack_from(">f", cal, o)[0]
            if abs(got - v) > 1e-6 * max(1, abs(v)):
                vbad.append((hex(o), got, v))
        if "R2" in name or "COMBINED" in name:
            t = struct.unpack_from(">4H", cal, R13 + 0x9E)
            t98 = struct.unpack_from(">3H", cal, R13 + 0x98)
            log(f"timers cal+0x098={t98} cal+0x09E={t}")
            if t != (1000, 5000, 5000, 5000) or t98 != (5000, 5000, 5000):
                vbad.append(("timers", t, t98))
        else:
            if struct.unpack_from(">4H", cal, R13 + 0x9E) != (5000,) * 4:
                vbad.append(("timer changed", 0, 0))
        log(f"intended field values ({len(vals)} f32 + timers): {'OK' if not vbad else 'BAD ' + str(vbad[:5])}")
        allok &= not vbad
        # list diff grouped by 4-byte words
        words = sorted({(i - (i - R13) % 2) if R13 + 0x98 <= i < R13 + 0xA6 else (i - (i - R13) % 4) if i >= R13 else (i - i % 4) for i in diff})
        for w in words:
            ln = 2 if R13 + 0x98 <= w < R13 + 0xA6 else 4
            log(f"   cal+0x{w:04X} flash 0x{0x902000 + w:08X}: {scal[w:w + ln].hex().upper()} -> {cal[w:w + ln].hex().upper()}")
        ok, d = run_validator(vbf.with_suffix(".block00.0x00902000.bin"), vbf.with_suffix(".schema.json"))
        log(f"parse_cal_schema.py (patched-expectation schema copy): {'PASS' if ok else 'FAIL'}  {d}")
        allok &= ok
        # validator against the UNMODIFIED schema must fail ONLY on the intended fields + Rec13 CRC
        p = subprocess.run([sys.executable, "-B", str(VALIDATOR), "--bin", str(vbf.with_suffix(".block00.0x00902000.bin"))],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        errs = [l.strip() for l in p.stdout.splitlines() if "ERROR:" in l]
        allowed_kw = ("Rec 13: L1 JAMCRC", "tsr_sign_conf_thresh", "tsr_new_sign_timer_grp2_ms", "tsr_persist_dist_tbl_kph_m", "tsr_persist_dist_tbl_mph_m")
        stray = [e for e in errs if not any(k in e for k in allowed_kw)]
        log(f"parse_cal_schema.py (stock schema) errors: {len(errs)}, all on intended fields/Rec13 CRC: {'OK' if not stray else 'BAD ' + str(stray[:3])}")
        allok &= not stray
        log("```\n")
    log(f"**ÖSSZESÍTÉS: {'MINDEN ELLENŐRZÉS OK' if allok else 'HIBA VAN'}**")
    (LANE / "VERIFY_LOG.md").write_text("\n".join(LOG) + "\n", encoding="utf-8")
    return 0 if allok else 1


if __name__ == "__main__":
    sys.exit(main())
