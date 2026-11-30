"""Extract the DSP stage-1 loader embedded in the M32R image (flash 0xEC40C, BE words) and wrap it as ELF for dis6x.
Read-only on firmware; writes only into work/WS2."""
import struct, sys
AG = r"D:\FF3.5 firmware mods\_github_staging\IPMA\extracted\F1FT-14F397-AG.block00.0x00010000.bin"
ATTR = bytes.fromhex("412f000000544900012800000005417373656d626c65720008090a040c0d8002078202028402028e02029002039602011400000063367861626900010900000004070601")
b = open(AG, "rb").read()
at = lambda a, n: b[a-0x10000:a-0x10000+n]
nw = struct.unpack(">I", at(0xF4E1C, 4))[0]
raw = at(0xEC40C, nw*4)
le = b"".join(raw[i:i+4][::-1] for i in range(0, len(raw), 4))
entry = struct.unpack_from("<I", le, 0)[0]
p = 4; secs = []
while True:
    if p + 8 > len(le): break
    sz, addr = struct.unpack_from("<II", le, p)
    if sz == 0: break
    secs.append((addr, le[p+8:p+8+sz], p+8)); p += 8 + ((sz+3) & ~3)
CODE = {0x81000000, 0x81C02DE0}
shstr = b"\0"; names = []
for a, d, _ in secs:
    names.append(len(shstr)); shstr += (".s%08x_%s" % (a, "text" if a in CODE else "data")).encode() + b"\0"
an = len(shstr); shstr += b".c6xabi.attributes\0"; sn = len(shstr); shstr += b".shstrtab\0"
off = 52; offs = []
for a, d, _ in secs:
    off = (off+31) & ~31; offs.append(off); off += len(d)
ao = off; off += len(ATTR); so = off; off += len(shstr); off = (off+3) & ~3; shoff = off
nsec = len(secs)+3
o = bytearray(b"\x7fELF" + bytes([1,1,1,0]) + b"\0"*8 + struct.pack("<HHIIIIIHHHHHH", 2, 140, 1, entry, 0, shoff, 0, 52, 0, 0, 40, nsec, nsec-1))
for of, (a, d, _) in zip(offs, secs):
    o += b"\0"*(of-len(o)); o += d
o += ATTR; o += shstr; o += b"\0"*(shoff-len(o)); o += b"\0"*40
for (a, d, _), ni, of in zip(secs, names, offs):
    o += struct.pack("<IIIIIIIIII", ni, 1, 0x2 | (0x4 if a in CODE else 0x1), a, of, len(d), 0, 0, 32, 0)
o += struct.pack("<IIIIIIIIII", an, 0x70000003, 0, 0, ao, len(ATTR), 0, 0, 1, 0)
o += struct.pack("<IIIIIIIIII", sn, 3, 0, 0, so, len(shstr), 0, 0, 1, 0)
open("stage1.elf", "wb").write(o)
print("entry %08X" % entry)
for a, d, fo in secs: print("sec %08X size 0x%X  M32R flash 0x%X" % (a, len(d), 0xEC40C+fo))
