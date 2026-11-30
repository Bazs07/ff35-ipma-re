import sys, struct
sys.path.insert(0, r"D:\FF3.5 firmware mods\_github_staging\IPMA\dsp_re")
from dsp_mem import DSPImage

DIS_PATH = r"D:\FF3.5 firmware mods\_github_staging\IPMA\dsp_re\dsp_full.dis"
REFS_PATH = r"D:\FF3.5 firmware mods\_github_staging\IPMA\dsp_re\refs.tsv"
img = DSPImage()

dis_lines = []
addr_to_idx = {}
with open(DIS_PATH, "r", encoding="utf-8", errors="ignore") as f:
    for i, line in enumerate(f):
        dis_lines.append(line.rstrip("\r\n"))
        if len(line) >= 8 and all(c in "0123456789abcdef" for c in line[:8]):
            addr_to_idx[int(line[:8], 16)] = i

def dump_dis(start, end, out_path=None):
    out = []
    for a in range(start, end, 2):
        if a in addr_to_idx:
            idx = addr_to_idx[a]
            while idx < len(dis_lines):
                l = dis_lines[idx]
                if len(l) >= 8 and all(c in "0123456789abcdef" for c in l[:8]):
                    if int(l[:8], 16) >= end:
                        break
                out.append(l)
                idx += 1
            break
    txt = "\n".join(out)
    if out_path:
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(txt + "\n")
    return txt

print("=== 1. REFS TO IC STRUCTS (0x80A53B70..0x80A53EC0) & 0x811F7CC0..0x811F7F70 ===")
with open(REFS_PATH, "r", encoding="utf-8", errors="ignore") as f:
    for line in f:
        p = line.rstrip("\r\n").split("\t")
        if len(p) < 2: continue
        try: t = int(p[1], 16)
        except ValueError: continue
        if (0x80A53B70 <= t <= 0x80A53EC0) or (0x811F7C00 <= t <= 0x811F7F70):
            print(" ", p[0], "->", hex(t), p[2] if len(p)>2 else "")

print("\n=== 2. DUMP 0x811F5600..0x811F5894 (0x2008 UNPACKER) ===")
dump_dis(0x811F55E0, 0x811F5894, r"D:\FF3.5 firmware mods\_github_staging\IPMA\dsp_re\work\WS7\msg2008_unpack.dis")
print("Wrote msg2008_unpack.dis")

print("\n=== 3. DUMP 0x811BD900..0x811BDF20 (TSR OUTPUT PACKER CALLERS) ===")
dump_dis(0x811BD900, 0x811BDF20, r"D:\FF3.5 firmware mods\_github_staging\IPMA\dsp_re\work\WS7\tsr_packer.dis")
print("Wrote tsr_packer.dis")

print("\n=== 4. CHECK 0x811F4E00..0x811F5100 & REFS TO 0x811F4AD8 / 0x811F4CD8 (HPI TRANSPORT OBJ) ===")
with open(REFS_PATH, "r", encoding="utf-8", errors="ignore") as f:
    for line in f:
        p = line.rstrip("\r\n").split("\t")
        if len(p) < 2: continue
        try: t = int(p[1], 16)
        except ValueError: continue
        if 0x811F4AA0 <= t <= 0x811F5180:
            print("  hpi:", p[0], "->", hex(t), p[2] if len(p)>2 else "")
# Also check raw u32 pointers to 0x811F4AA0..0x811F5180
for s in img.sections:
    d = s["data"]
    for off in range(0, len(d)-3, 4):
        w = struct.unpack_from("<I", d, off)[0]
        if 0x811F4AA0 <= w <= 0x811F5180:
            print(f"  u32 ptr @ 0x{s['addr']+off:08X} -> 0x{w:08X}")

print("\n=== 5. CHECK BCACHE ROUTINES 0x8121BA00..0x8121BA70 & 0x81200830..0x81200880 ===")
print(dump_dis(0x81200830, 0x81200870))
print("---")
print(dump_dis(0x8121BA08, 0x8121BA68))

print("\n=== 6. CHECK 0x811FA520..0x811FA630 (CALLER OF McBSP SPI FLASH) ===")
print(dump_dis(0x811FA520, 0x811FA630))

print("\n=== 7. CHECK ALL 41 ENTRIES OF 0x8110CE60 (0x3010 PROVIDER TABLE) ===")
for i in range(42):
    a = 0x8110CE60 + i*8
    fn = img.u32(a)
    key = img.u32(a+4)
    print(f"  [{i:2d}] @0x{a:08X}: fn=0x{fn:08X} key=0x{key:02X} ({key})")
