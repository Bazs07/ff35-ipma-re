"""Wrap the inflated DM6437 hex6x boot table into a minimal ELF so TI dis6x can disassemble it.

Usage: python mkelf.py [out.elf] [--cinit]
  --cinit : apply the .cinit (Sec 10) records into the data sections first (RAM image after C init)
"""
import struct, sys
from dsp_mem import DSPImage

# .c6xabi.attributes copied from a cl6x -mv6400+ --abi=eabi object (Tag_ISA = C64x+)
ATTR = bytes.fromhex("412f000000544900012800000005417373656d626c65720008090a040c0d8002078202028402028e02029002039602011400000063367861626900010900000004070601")
CODE = {0, 4, 5, 7, 8, 9, 13, 14}

def build(out, apply_cinit=False):
    img = DSPImage(apply_cinit=apply_cinit)
    secs = []
    for s in img.sections:
        data = img.read_bytes(s["addr"], s["size"]) if apply_cinit else s["data"]
        name = f".sec{s['idx']:02d}_{'text' if s['idx'] in CODE else 'data'}"
        secs.append((name, s["addr"], data, s["idx"] in CODE))

    shstr = b"\0"
    names = []
    for n, *_ in secs:
        names.append(len(shstr)); shstr += n.encode() + b"\0"
    attr_name = len(shstr); shstr += b".c6xabi.attributes\0"
    shstr_name = len(shstr); shstr += b".shstrtab\0"

    # layout: ehdr(52) | section data... | shstrtab | shdrs
    off = 52
    blobs = []
    offs = []
    for _, _, d, _ in secs:
        off = (off + 31) & ~31
        offs.append(off); blobs.append(d); off += len(d)
    attr_off = off; off += len(ATTR)
    shstr_off = off; off += len(shstr)
    off = (off + 3) & ~3
    shoff = off
    nsec = len(secs) + 3

    ehdr = b"\x7fELF" + bytes([1, 1, 1, 0]) + b"\0" * 8
    ehdr += struct.pack("<HHIIIIIHHHHHH", 2, 140, 1, img.entry, 0, shoff, 0, 52, 0, 0, 40, nsec, nsec - 1)
    out_b = bytearray(ehdr)
    for o, d in zip(offs, blobs):
        out_b += b"\0" * (o - len(out_b)); out_b += d
    out_b += ATTR
    out_b += shstr
    out_b += b"\0" * (shoff - len(out_b))
    out_b += b"\0" * 40
    for (n, a, d, code), ni, o in zip(secs, names, offs):
        flags = 0x2 | (0x4 if code else 0x1)  # ALLOC | EXEC or WRITE
        out_b += struct.pack("<IIIIIIIIII", ni, 1, flags, a, o, len(d), 0, 0, 32, 0)
    out_b += struct.pack("<IIIIIIIIII", attr_name, 0x70000003, 0, 0, attr_off, len(ATTR), 0, 0, 1, 0)
    out_b += struct.pack("<IIIIIIIIII", shstr_name, 3, 0, 0, shstr_off, len(shstr), 0, 0, 1, 0)
    open(out, "wb").write(out_b)
    print(f"wrote {out}: {len(secs)} sections")

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    build(args[0] if args else "dsp.elf", "--cinit" in sys.argv)
