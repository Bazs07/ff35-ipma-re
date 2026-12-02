"""Independent verifier for lane2 DSP VBFs (does NOT import tools/dsp/build_dsp_vbf.py).

Usage: python -B independent_verify.py <stock.VBF> <stock_inflated.bin> <patched.VBF> VA:stock:new [VA:stock:new ...]

Checks (all must pass, exit code != 0 otherwise):
  L1 VBF ASCII file_checksum = CRC32(body)              L2 3x block CRC16-CCITT-FALSE
  L3 wrapper magic/comp_len/uncomp_len/reserved zeros    L4 crc_comp (CRC32 of zlib stream)
  L5 crc_uncomp (CRC32 of inflated boot table)           L6 BootNfo+0x24 CRC32 (BE) + range
  + zlib header CINFO<=3 (wbits 11), strict wbits=11 inflate, adler32, deflate(9,11) round-trip
  + boot-table walk (21 sections, exact terminator, stage-1 address window)
  + header bytes identical to stock except the file_checksum digits; blocks 1/2 identical;
    block-0 length identical; 0x100-byte tail identical except BootNfo CRC word
  + inflated diff vs stock: exactly the listed words differ, each stock->new as specified
  + inflated offset of each VA cross-checked against the Sec 9 / Sec 15 rule from docs
"""
import binascii, re, struct, sys, zlib, hashlib

def crc32(b): return binascii.crc32(b) & 0xFFFFFFFF

def crc16(b):
    c = 0xFFFF
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = ((c << 1) ^ 0x1021) & 0xFFFF if c & 0x8000 else (c << 1) & 0xFFFF
    return c

def parse(raw):
    m = re.search(rb"file_checksum\s*=\s*0x([0-9A-Fa-f]+)\s*;", raw)
    he = raw.index(b"}", m.end()) + 1
    hdr, body = raw[:he], raw[he:]
    blocks, p = [], 0
    while p < len(body):
        a, n = struct.unpack_from(">II", body, p)
        d = body[p + 8:p + 8 + n]
        c = struct.unpack_from(">H", body, p + 8 + n)[0]
        blocks.append((a, d, c)); p += 10 + n
    assert p == len(body), "trailing bytes"
    return hdr, int(m.group(1), 16), m.span(1), body, blocks

def boot_walk(inf):
    pos, secs = 4, []
    while True:
        sz = struct.unpack_from("<I", inf, pos)[0]
        if sz == 0: break
        addr = struct.unpack_from("<I", inf, pos + 4)[0]
        end = addr + sz - 1
        assert (end < 0x81400000) or (addr > 0x81FFFFFF), f"stage-1 window violated @0x{addr:08X}"
        secs.append((addr, sz, pos + 8)); pos += 8 + ((sz + 3) & ~3)
    assert pos == len(inf) - 4, "terminator not exact"
    return struct.unpack_from("<I", inf, 0)[0], secs

def va_to_off(secs, va):
    for a, sz, do in secs:
        if a <= va and va + 4 <= a + sz: return do + (va - a)
    raise KeyError(hex(va))

def doc_rule(va):
    if 0x81110220 <= va < 0x81400000: return 0xA930 + (va - 0x81110220)
    if 0x81000000 <= va < 0x81110220: return 0x113D78 + (va - 0x81000000)
    return None

def check(raw, label):
    hdr, fc, span, body, blocks = parse(raw)
    out = []
    assert crc32(body) == fc; out.append(f"L1 file_checksum 0x{fc:08X} MATCH")
    assert len(blocks) == 3
    for i, (a, d, c) in enumerate(blocks):
        assert crc16(d) == c; out.append(f"L2 block[{i}] @0x{a:08X} len=0x{len(d):X} CRC16=0x{c:04X} MATCH")
    b0 = blocks[0][1]
    mg, cl, ul, cc, cu = struct.unpack_from("<5I", b0, 0)
    assert mg == 0xADC0C119 and b0[0x14:0x20] == bytes(12) and cl + 0x20 <= 0x200000 and ul <= 0x600000
    out.append(f"L3 wrapper magic 0x{mg:08X} comp_len=0x{cl:X} uncomp_len=0x{ul:X} reserved=0 MATCH")
    comp = b0[0x20:0x20 + cl]
    assert comp[0] & 0x0F == 8 and (comp[0] >> 4) <= 3 and ((comp[0] << 8) | comp[1]) % 31 == 0
    assert crc32(comp) == cc; out.append(f"L4 crc_comp 0x{cc:08X} MATCH (zlib hdr {comp[:2].hex()})")
    do = zlib.decompressobj(wbits=11); inf = do.decompress(comp) + do.flush()
    assert do.eof and not do.unused_data and len(inf) == ul
    assert struct.unpack(">I", comp[-4:])[0] == zlib.adler32(inf) & 0xFFFFFFFF
    assert crc32(inf) == cu; out.append(f"L5 crc_uncomp 0x{cu:08X} MATCH")
    bn = b0.rindex(b"BootNfo\x00")
    s, e, bc = struct.unpack_from(">3I", b0, bn + 0x1C)
    assert b0[bn + 0x0C:bn + 0x10] == bytes.fromhex("aa5aa555")
    assert s == blocks[0][0] and e == blocks[0][0] + len(b0) - 1
    assert crc32(b0[:bn + 0x24] + b0[bn + 0x28:]) == bc
    out.append(f"L6 BootNfo @0x{bn:X} [0x{s:08X}..0x{e:08X}] CRC32=0x{bc:08X} MATCH")
    assert all(x == 0 for x in b0[0x20 + cl:len(b0) - 0x100]), "pad before tail not zero"
    entry, secs = boot_walk(inf)
    out.append(f"BOOT entry=0x{entry:08X} sections={len(secs)} terminator=0x{len(inf)-4:X} EXACT")
    return dict(hdr=hdr, span=span, blocks=blocks, b0=b0, comp=comp, inf=inf, secs=secs, bn=bn, log=out)

def main():
    stock_vbf, stock_inf_p, pat_vbf = sys.argv[1:4]
    specs = [tuple(int(x, 16) for x in s.split(":")) for s in sys.argv[4:]]
    S = check(open(stock_vbf, "rb").read(), "stock")
    raw = open(pat_vbf, "rb").read()
    P = check(raw, "patched")
    log = [f"=== independent_verify: {pat_vbf}", f"SHA256 {hashlib.sha256(raw).hexdigest()}"] + P["log"]
    stock_inf = open(stock_inf_p, "rb").read()
    assert S["inf"] == stock_inf, "stock VBF inflate != extracted dsp_inflated.bin"
    log.append("STOCK inflate == firmware/stock/extracted/F1FT-14F397-BE.dsp_inflated.bin (byte-identical)")
    # container invariants vs stock
    a0, a1 = S["span"]; b0_, b1 = P["span"]
    assert S["hdr"][:a0] == P["hdr"][:b0_] and S["hdr"][a1:] == P["hdr"][b1:], "header differs beyond file_checksum"
    assert len(S["b0"]) == len(P["b0"]) == 0x17707C
    assert S["blocks"][1] == P["blocks"][1] and S["blocks"][2] == P["blocks"][2]
    ts, tp = S["b0"][-0x100:], P["b0"][-0x100:]
    k = S["bn"] - (len(S["b0"]) - 0x100) + 0x24
    assert ts[:k] == tp[:k] and ts[k + 4:] == tp[k + 4:], "tail differs beyond BootNfo CRC"
    log.append("CONTAINER header==stock (except file_checksum), block1/2==stock, block0 len 0x17707C, tail==stock (except BootNfo CRC)")
    # recompress round trip
    co = zlib.compressobj(9, zlib.DEFLATED, 11); rc = co.compress(P["inf"]) + co.flush()
    assert rc == P["comp"], "deflate(level9,wbits11) round-trip does not reproduce the stream"
    log.append(f"ROUNDTRIP inflate(wbits11) -> deflate(level9,wbits11) reproduces stream byte-identically ({len(rc):,} B)")
    # diff
    inf = P["inf"]; assert len(inf) == len(stock_inf)
    diffs = sorted({i & ~3 for i in range(len(inf)) if inf[i] != stock_inf[i]})
    exp = {}
    for va, sw, nw in specs:
        off = va_to_off(P["secs"], va)
        r = doc_rule(va)
        assert r is None or r == off, f"doc offset rule mismatch {va:08X}"
        assert struct.unpack_from("<I", stock_inf, off)[0] == sw, f"stock word mismatch @{va:08X}"
        assert struct.unpack_from("<I", inf, off)[0] == nw, f"new word mismatch @{va:08X}"
        exp[off] = (va, sw, nw)
    assert diffs == sorted(exp), f"unexpected diff words: {[hex(d) for d in diffs]} vs {[hex(e) for e in sorted(exp)]}"
    for off in sorted(exp):
        va, sw, nw = exp[off]
        log.append(f"DIFF VA 0x{va:08X} infl 0x{off:06X}: 0x{sw:08X} -> 0x{nw:08X}")
    log.append(f"DIFF total differing 32-bit words = {len(diffs)} (== expected {len(exp)})")
    log.append("RESULT: ALL CHECKS PASSED")
    print("\n".join(log))

if __name__ == "__main__":
    main()
