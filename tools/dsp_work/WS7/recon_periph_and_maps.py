import os, re, sys, struct
sys.path.insert(0, r"D:\FF3.5 firmware mods\_github_staging\IPMA\dsp_re")
from dsp_mem import DSPImage

DIS_PATH = r"D:\FF3.5 firmware mods\_github_staging\IPMA\dsp_re\dsp_full.dis"
REFS_PATH = r"D:\FF3.5 firmware mods\_github_staging\IPMA\dsp_re\refs.tsv"

img = DSPImage()

print("=== 1. SECTIONS IN INFLATED BIN ===")
for s in img.sections:
    print(f"Sec {s['idx']:2d}: 0x{s['addr']:08X}..0x{s['end']:08X} size=0x{s['size']:X} (file_off=0x{s['file_off']:X})")

print("\n=== 2. PERIPHERAL / I2C / HPI / CCDC / EDMA REFS IN refs.tsv ===")
periph_hits = []
with open(REFS_PATH, "r", encoding="utf-8", errors="ignore") as f:
    for line in f:
        parts = line.rstrip("\r\n").split("\t")
        if len(parts) < 3:
            continue
        try:
            tgt = int(parts[1], 16)
        except ValueError:
            continue
        # Check DM6437 peripheral space 0x01C00000..0x01E00000 and 0x01800000..0x01850000
        if 0x01C00000 <= tgt < 0x01E00000:
            periph_hits.append((tgt, parts[0], parts[2] if len(parts) > 2 else ""))

from collections import defaultdict
by_block = defaultdict(list)
for tgt, src, kind in periph_hits:
    blk = tgt & 0xFFFFFC00
    by_block[blk].append((tgt, src, kind))

for blk in sorted(by_block):
    uniq_tgts = sorted(set(x[0] for x in by_block[blk]))
    print(f"Periph block 0x{blk:08X}: {len(by_block[blk])} refs, targets={[hex(x) for x in uniq_tgts[:10]]}")
    if blk in (0x01C21000, 0x01C21400, 0x01C67800, 0x01C70400, 0x01C67000):
        for tgt, src, kind in by_block[blk][:25]:
            print(f"    src={src} -> 0x{tgt:08X} ({kind})")

print("\n=== 3. SEARCH RAW U32 FOR I2C BASE 0x01C21000 & SIMILAR IN DDR/L2 ===")
for val, name in [
    (0x01C21000, "I2C0_BASE"),
    (0x01C21004, "I2C0_IMR"),
    (0x01C2101C, "I2C0_SAR"),
    (0x01C21024, "I2C0_MDR"),
    (0x01C67800, "HPI_BASE"),
    (0x01C67830, "HPICTL"),
    (0x01C67000, "GPIO_BASE"),
    (0x01C70400, "CCDC_BASE"),
    (0x80000E00, "BUF_80000E00"),
    (0x800B1200, "BUF_800B1200"),
    (0x80A528F4, "PROV5_AHB"),
    (0x80A527F0, "PROV9_NIGHT"),
    (0x80A52B3C, "TSR_OUT"),
]:
    pat = struct.pack("<I", val)
    hits = []
    for base, buf in [(0x80000000, img.ddr), (0x10800000, img.l2)]:
        idx = 0
        while True:
            i = buf.find(pat, idx)
            if i == -1:
                break
            hits.append(f"0x{base+i:08X}")
            idx = i + 4
    print(f"{name:14s} (0x{val:08X}): u32 hits = {hits[:15]}")

print("\n=== 4. CHECK REFS TO 0x81221200..0x82000000 & 0x80A6A4A0..0x80E00000 & 0x80F2B744..0x81000000 ===")
ranges = [
    ("CODE_CAVE_81221200_81400000", 0x81221200, 0x81400000),
    ("UPPER_DDR_81400000_82000000", 0x81400000, 0x82000000),
    ("FREE_RAM1_80A6A4A0_80E00000", 0x80A6A4A0, 0x80E00000),
    ("FREE_RAM2_80F2B744_81000000", 0x80F2B744, 0x81000000),
    ("L2_FREE_10809000_10810000",   0x10809000, 0x10810000),
]
rhits = defaultdict(list)
with open(REFS_PATH, "r", encoding="utf-8", errors="ignore") as f:
    for line in f:
        parts = line.rstrip("\r\n").split("\t")
        if len(parts) < 2: continue
        try:
            tgt = int(parts[1], 16)
        except ValueError:
            continue
        for rname, lo, hi in ranges:
            if lo <= tgt < hi:
                rhits[rname].append((parts[0], hex(tgt), parts[2] if len(parts)>2 else ""))

for rname, lo, hi in ranges:
    print(f"{rname} [0x{lo:08X}..0x{hi:08X}): {len(rhits[rname])} refs -> {rhits[rname][:10]}")

# Also scan raw u32 words in loaded image (excl. zeroed regions) for pointers into CODE_CAVE
cave_u32 = []
for s in img.sections:
    d = s["data"]
    for off in range(0, len(d) - 3, 4):
        w = struct.unpack_from("<I", d, off)[0]
        if 0x81221200 <= w < 0x82000000:
            cave_u32.append((hex(s["addr"] + off), hex(w)))
print(f"Raw u32 in sections pointing into 0x81221200..0x81FFFFFF: {len(cave_u32)} -> {cave_u32[:15]}")
