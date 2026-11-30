"""WS2 reproducibility check for F1FT-14F397-BE (DSP application container).

READ-ONLY: opens the stock VBF + extracted block, recomputes every checksum layer and
compares against the stored value. Also measures zlib recompression sizes.
Run:  python -I reseal_check.py
"""
import re, struct, sys, zlib

ROOT = r"D:\FF3.5 firmware mods\_github_staging\IPMA"
VBF = ROOT + r"\F1FT-14F397-BE.VBF"
BLK = ROOT + r"\extracted\F1FT-14F397-BE.block00.0x00200000.bin"
INFL = ROOT + r"\extracted\F1FT-14F397-BE.dsp_inflated.bin"


def crc16_ccitt_false(data, crc=0xFFFF):
    for b in data:
        crc ^= b << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) & 0xFFFF if crc & 0x8000 else (crc << 1) & 0xFFFF
    return crc


def ok(name, calc, stored, width=8):
    f = "%%0%dX" % width
    print("  %-34s calc=%s stored=%s  %s" % (name, f % calc, f % stored, "MATCH" if calc == stored else "*** MISMATCH ***"))
    return calc == stored


def main():
    allok = True
    vbf = open(VBF, "rb").read()
    # ---- VBF header: ends at the brace that closes "header {"
    m = re.search(rb"file_checksum\s*=\s*0x([0-9A-Fa-f]+)\s*;", vbf)
    stored_fc = int(m.group(1), 16)
    hdr_end = vbf.index(b"}", m.end()) + 1
    body = vbf[hdr_end:]
    print("[1] VBF container  (%s, %d bytes, header_end=0x%X)" % (VBF.split("\\")[-1], len(vbf), hdr_end))
    allok &= ok("header file_checksum = crc32(body)", zlib.crc32(body) & 0xFFFFFFFF, stored_fc)
    p = 0; blocks = []
    while p < len(body):
        addr, ln = struct.unpack_from(">II", body, p)
        data = body[p + 8:p + 8 + ln]
        crc = struct.unpack_from(">H", body, p + 8 + ln)[0]
        blocks.append((addr, ln, data, hdr_end + p))
        allok &= ok("block @0x%08X len 0x%X CRC16" % (addr, ln), crc16_ccitt_false(data), crc, 4)
        p += 8 + ln + 2
    em = re.search(rb"erase\s*=\s*\{\s*\{\s*0x([0-9A-Fa-f]+)\s*,\s*0x([0-9A-Fa-f]+)", vbf)
    print("  erase = {0x%s, 0x%s}" % (em.group(1).decode(), em.group(2).decode()))

    blk = blocks[0][2]
    assert blk == open(BLK, "rb").read(), "extracted block differs from VBF block 0"

    # ---- inner wrapper (little-endian, consumed by the DSP stage-1 loader)
    magic, clen, ulen, crc_c, crc_u = struct.unpack_from("<5I", blk, 0)
    print("[2] DSP wrapper @block+0x00: magic=%08X comp_len=0x%X uncomp_len=0x%X  bytes 0x14..0x1F=%s"
          % (magic, clen, ulen, blk[0x14:0x20].hex()))
    comp = blk[0x20:0x20 + clen]
    do = zlib.decompressobj(); raw = do.decompress(comp) + do.flush()
    assert do.eof and not do.unused_data and len(raw) == ulen
    assert raw == open(INFL, "rb").read()
    allok &= ok("crc_comp   = crc32(blk[0x20:0x20+clen])", zlib.crc32(comp) & 0xFFFFFFFF, crc_c)
    allok &= ok("crc_uncomp = crc32(inflated)", zlib.crc32(raw) & 0xFFFFFFFF, crc_u)
    print("  zlib header %s: CM=%d CINFO=%d (window %d B) FLEVEL=%d ; adler32 ok=%s"
          % (comp[:2].hex(), comp[0] & 15, comp[0] >> 4, 1 << ((comp[0] >> 4) + 8), comp[1] >> 6,
             struct.unpack(">I", comp[-4:])[0] == zlib.adler32(raw)))
    print("  stage-1 limits: comp_len+0x20 <= 0x200000 -> %s ; uncomp_len <= 0x600000 -> %s"
          % (clen + 0x20 <= 0x200000, ulen <= 0x600000))

    # ---- trailing BootNfo (big-endian)
    bn = blk.rindex(b"BootNfo\0")
    start, end, crc = struct.unpack_from(">3I", blk, bn + 0x1C)
    print("[3] trailing BootNfo @block+0x%X (flash 0x%X), struct len field=0x%X, magic=%s"
          % (bn, 0x200000 + bn, struct.unpack_from("<H", blk, bn + 8)[0], blk[bn + 0xC:bn + 0x10].hex()))
    print("  +0x1C start=0x%08X  +0x20 end=0x%08X (block_start+len-1=0x%08X)  pad between stream end 0x%X and BootNfo: %d bytes, values=%s"
          % (start, end, 0x200000 + len(blk) - 1, 0x20 + clen, bn - (0x20 + clen), sorted(set(blk[0x20 + clen:bn]))))
    allok &= ok("BootNfo+0x24 = crc32(block minus those 4 B)", zlib.crc32(blk[:bn + 0x24] + blk[bn + 0x28:]) & 0xFFFFFFFF, crc)

    # ---- code-segment CRC the stage-1 loader stores at DSP 0x10800018 (informative, NOT stored in the image)
    mem = bytearray(0x400000); pos = 4
    while pos + 8 <= len(raw):
        sz, addr = struct.unpack_from("<II", raw, pos)
        if sz == 0: break
        if 0x81000000 <= addr and addr + sz <= 0x81400000:
            mem[addr - 0x81000000:addr - 0x81000000 + sz] = raw[pos + 8:pos + 8 + sz]
        pos += 8 + ((sz + 3) & ~3)
    print("[4] runtime CODE SEG crc32(0x81000000..0x81400000), assuming gaps = 0x00: %08X  (computed by the DSP itself at boot; "
          "gap content is whatever DDR2 holds, so the real value may differ)" % (zlib.crc32(bytes(mem)) & 0xFFFFFFFF))

    # ---- recompression experiments
    print("[5] recompression of the 0x%X-byte boot table (stock comp_len = %d)" % (ulen, clen))
    for wbits in (11, 15):
        for level in (6, 9):
            co = zlib.compressobj(level, zlib.DEFLATED, wbits)
            out = co.compress(raw) + co.flush()
            assert zlib.decompress(out) == raw
            print("  level %d wbits %2d (hdr %s): %7d bytes  delta vs stock %+d  fits 0x1FFFE0=%s"
                  % (level, wbits, out[:2].hex(), len(out), len(out) - clen, len(out) + 0x20 <= 0x200000))
    print("\nALL STORED CHECKSUMS REPRODUCED" if allok else "\n*** SOME CHECKSUM DID NOT REPRODUCE ***")
    return 0 if allok else 1


if __name__ == "__main__":
    sys.exit(main())
