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

print("=== 1. CHECK 0x80A569A0..0x80A569C0 (McBSP0 SPI?) ===")
for off in range(0, 0x20, 4):
    print(f"  0x{0x80A569A0+off:08X} = 0x{img.u32(0x80A569A0+off):08X}")

print("\n=== 2. DUMP 0x811F3200..0x811F3640 (WHO CALLS McBSP SPI?) ===")
dump_dis(0x811F3200, 0x811F3640, r"D:\FF3.5 firmware mods\_github_staging\IPMA\dsp_re\work\WS7\mcbsp_callers.dis")
print("Wrote mcbsp_callers.dis")

print("\n=== 3. DUMP 0x811F7ED0..0x811F7F80 (IC GETTERS) & FIND WRITERS ===")
print(dump_dis(0x811F7EC0, 0x811F7F80))

print("\n=== 4. DUMP CCDC TASK RING WRITE 0x811CAB10..0x811CAD00 ===")
print(dump_dis(0x811CAB10, 0x811CAC60))

print("\n=== 5. CHECK ALL REFS TO 0x811F7EE0..0x811F7F7F AND 0x811F3200..0x811F3640 ===")
with open(REFS_PATH, "r", encoding="utf-8", errors="ignore") as f:
    for line in f:
        p = line.rstrip("\r\n").split("\t")
        if len(p) < 2: continue
        try: t = int(p[1], 16)
        except ValueError: continue
        if (0x811F7EC0 <= t <= 0x811F7F7F) or (0x811F3200 <= t <= 0x811F3640):
            print(" ", p[0], "->", hex(t), p[2] if len(p)>2 else "")

print("\n=== 6. CHECK 0x80000100..0x80000190 & DP[848..860] (0x80A57700..0x80A57730) REFS ===")
with open(REFS_PATH, "r", encoding="utf-8", errors="ignore") as f:
    for line in f:
        p = line.rstrip("\r\n").split("\t")
        if len(p) < 2: continue
        try: t = int(p[1], 16)
        except ValueError: continue
        if (0x80000100 <= t <= 0x80000190) or (0x80A57700 <= t <= 0x80A57730) or (0x80000B60 <= t <= 0x80000C10):
            print(" ", p[0], "->", hex(t), p[2] if len(p)>2 else "")

print("\n=== 7. CHECK HPI TRANSPORT VTABLE (MSGQ HostACTL) ===")
# Check 0x80A57750 (DP[868]) and 0x811F4A80..0x811F4EC0 (HPICTL.DSPINT callers)
dump_dis(0x811F4A80, 0x811F4EC0, r"D:\FF3.5 firmware mods\_github_staging\IPMA\dsp_re\work\WS7\hpi_transport.dis")
print("Wrote hpi_transport.dis")

print("\n=== 8. CHECK TSR WRITERS 0x811F1740..0x811F1BB0 AND CALLERS ===")
dump_dis(0x811F1740, 0x811F1BB0, r"D:\FF3.5 firmware mods\_github_staging\IPMA\dsp_re\work\WS7\tsr_io.dis")
with open(REFS_PATH, "r", encoding="utf-8", errors="ignore") as f:
    for line in f:
        p = line.rstrip("\r\n").split("\t")
        if len(p) < 2: continue
        try: t = int(p[1], 16)
        except ValueError: continue
        if 0x811F1740 <= t <= 0x811F1BB0:
            print("  tsr_ref:", p[0], "->", hex(t), p[2] if len(p)>2 else "")
