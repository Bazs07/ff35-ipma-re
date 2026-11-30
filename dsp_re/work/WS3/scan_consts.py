"""Scan all code sections for MVK/MVKL/MVKH/MVKLH pairs per register (large window)
and report reconstructed 32-bit constants in a given range, with insn addresses."""
import re, sys
sys.path.insert(0, r"D:\FF3.5 firmware mods\_github_staging\IPMA\dsp_re")
from dsp_mem import DSPImage

img = DSPImage(apply_cinit=True)

CODE = [(0x10804A00, 0x10807800), (0x8121E4C0, 0x8121F1A0), (0x81221000, 0x81221200),
        (0x81217A80, 0x8121E4C0), (0x81110220, 0x81201040), (0x8121FE20, 0x81220820),
        (0x8121F1A0, 0x8121FE20)]

LINE = re.compile(r"^([0-9a-f]{8})\s+([0-9a-f]{4,8})\s+(\|\|)?\s*(\[[ !AB0-9]+\])?\s*([A-Z0-9]+)(\.[A-Z0-9]+)?\s*(.*)$")

lo_rng = int(sys.argv[1], 0)
hi_rng = int(sys.argv[2], 0)

regs = {}  # reg -> list of (addr, kind, val16)
results = []
for s, e in CODE:
    for line in open(r"D:\FF3.5 firmware mods\_github_staging\IPMA\dsp_re\dsp_full.dis", encoding="latin-1"):
        m = LINE.match(line.rstrip("\n"))
        if not m:
            continue
        addr = int(m.group(1), 16)
        if not (s <= addr < e):
            continue
        mn, ops = m.group(5), m.group(7)
        if mn in ("MVK", "MVKL", "MVKH", "MVKLH"):
            mm = re.match(r"(0x[0-9a-f]+|-?\d+),\s*([AB]\d+)", ops)
            if mm:
                v = int(mm.group(1), 0)
                reg = mm.group(2)
                if mn in ("MVKH", "MVKLH"):
                    hi = (v & 0xFFFF) << 16 if (v & 0xFFFF0000) == 0 else (v & 0xFFFF0000)
                    regs.setdefault(reg, []).append((addr, "hi", hi))
                else:
                    regs.setdefault(reg, []).append((addr, "lo", v & 0xFFFF))

# pair them: for each hi, find nearest lo within 0x400 bytes before/after
out = []
for reg, evs in regs.items():
    his = [x for x in evs if x[1] == "hi"]
    los = [x for x in evs if x[1] == "lo"]
    for ha, _, hv in his:
        best = None
        for la, _, lv in los:
            if abs(la - ha) < 0x400:
                d = abs(la - ha)
                if best is None or d < best[0]:
                    best = (d, la, lv)
        if best:
            val = (hv & 0xFFFF0000) | (best[2] & 0xFFFF)
            if lo_rng <= val < hi_rng:
                out.append((ha, best[1], val, reg))

out.sort()
for ha, la, val, reg in out:
    print(f"MVKH@{ha:08X} MVK@{la:08X} {reg} -> 0x{val:08X}")
