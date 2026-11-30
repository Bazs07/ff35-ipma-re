import re, sys, struct
sys.path.insert(0, r"D:\FF3.5 firmware mods\_github_staging\IPMA\dsp_re")
from dsp_mem import DSPImage

DIS_PATH = r"D:\FF3.5 firmware mods\_github_staging\IPMA\dsp_re\dsp_full.dis"
REFS_PATH = r"D:\FF3.5 firmware mods\_github_staging\IPMA\dsp_re\refs.tsv"

img = DSPImage()

# Build fast line index for dsp_full.dis
dis_lines = []
addr_to_idx = {}
with open(DIS_PATH, "r", encoding="utf-8", errors="ignore") as f:
    for i, line in enumerate(f):
        dis_lines.append(line.rstrip("\r\n"))
        if len(line) >= 8:
            h = line[:8]
            if all(c in "0123456789abcdef" for c in h):
                addr_to_idx[int(h, 16)] = i

def dump_dis(start, end, out_path=None):
    out = []
    # find first index >= start
    for a in range(start, end, 2):
        if a in addr_to_idx:
            idx = addr_to_idx[a]
            while idx < len(dis_lines):
                l = dis_lines[idx]
                if len(l) >= 8 and all(c in "0123456789abcdef" for c in l[:8]):
                    cur = int(l[:8], 16)
                    if cur >= end:
                        break
                out.append(l)
                idx += 1
            break
    txt = "\n".join(out)
    if out_path:
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(txt + "\n")
    return txt

# 1. Dump CCDC open/task/driver
dump_dis(0x811C99E0, 0x811CA960, r"D:\FF3.5 firmware mods\_github_staging\IPMA\dsp_re\work\WS7\ccdc_task.dis")
dump_dis(0x811D2340, 0x811D2BC0, r"D:\FF3.5 firmware mods\_github_staging\IPMA\dsp_re\work\WS7\ccdc_driver.dis")

# 2. Check ALL occurrences of 0x1c2, 0x01c2, SHL by 17/16/12 near 225, and I2C / MT9V024 hints
print("=== SEARCH FOR I2C / 0x01C2xxxx / GPIO / IC MONITOR ===")
for i, l in enumerate(dis_lines):
    if "1c2" in l.lower() or "01c2" in l.lower():
        print("  1c2:", l)
    if "225," in l and "MVK" in l:
        print("  mvk225:", l, "|", dis_lines[i+1] if i+1<len(dis_lines) else "")

# 3. Dump GPIO accesses (0x01C67000..0x01C67080)
print("\n=== GPIO ACCESS CONTEXTS ===")
for a in [0x811CA9D0, 0x811CAAC4, 0x811CAAF4, 0x811EE74C, 0x811F2174, 0x811F2410, 0x811F24D4, 0x81200340]:
    print(f"--- around 0x{a:08X} ---")
    print(dump_dis(a - 0x20, a + 0x40))

# 4. Dump monitor table rows (0x81104D40, 46 rows x 0x30) especially IC rows
print("\n=== MONITOR TABLE ROWS (0x81104D40, 46 x 0x30) ===")
for idx in range(46):
    base = 0x81104D40 + idx * 0x30
    name_ptr = img.u32(base)
    name = img.cstr(name_ptr) if name_ptr else "?"
    min_u, def_u, max_u, tout = [img.u32(base + o) for o in (4, 8, 12, 16)]
    min_f, def_f, max_f = [img.f32(base + o) for o in (4, 8, 12)]
    d0, d1, d2, d3 = [img.u16(base + o) for o in (20, 22, 24, 26)]
    if idx < 18 or "IC " in str(name) or "LR " in str(name):
        print(f"Row {idx:2d} (+0x{idx*0x30:03X}, live 0x{0x8081DF1C+idx*0x30:08X}): {str(name):22s} min={min_u:08X}({min_f:.3g}) def={def_u:08X} max={max_u:08X}({max_f:.3g}) t={tout} dtc={d0:04X}/{d1:04X}/{d2:04X}/{d3:04X}")

# 5. Find refs to 0x80A526C0..0x80A52B3B (0x3010 live mirror, incl Provider 5/9) and 0x80A52B3C (TSR) and 0x80A52EAC..EF8
print("\n=== REFS TO 0x80A52600..0x80A52F00 ===")
with open(REFS_PATH, "r", encoding="utf-8", errors="ignore") as f:
    for line in f:
        parts = line.rstrip("\r\n").split("\t")
        if len(parts) < 2: continue
        try: tgt = int(parts[1], 16)
        except ValueError: continue
        if 0x80A52600 <= tgt <= 0x80A52F00:
            print(f"  {parts[0]} -> 0x{tgt:08X} ({parts[2] if len(parts)>2 else ''})")

# 6. Check refs to 0x811E90D0, 0x811E91C0, and all getters in 0x811E8F00..0x811E9500
print("\n=== REFS TO 0x811E8F00..0x811E9500 ===")
with open(REFS_PATH, "r", encoding="utf-8", errors="ignore") as f:
    for line in f:
        parts = line.rstrip("\r\n").split("\t")
        if len(parts) < 2: continue
        try: tgt = int(parts[1], 16)
        except ValueError: continue
        if 0x811E8F00 <= tgt <= 0x811E9500:
            print(f"  {parts[0]} -> 0x{tgt:08X} ({parts[2] if len(parts)>2 else ''})")

# 7. Dump L2 0x10800000..0x10800080 and 0x10807C00..0x10807D0C
print("\n=== L2 0x10800000..0x10800080 ===")
for off in range(0, 0x80, 16):
    ws = [img.u32(0x10800000 + off + k) for k in range(0, 16, 4)]
    print(f"  1080{off:04X}: " + " ".join(f"{w:08X}" for w in ws))
print("\n=== L2 0x10807C00..0x10807D0C ===")
for off in range(0, 0x10C, 16):
    ws = [img.u32(0x10807C00 + off + k) for k in range(0, 16, 4)]
    print(f"  1080{0x7C00+off:04X}: " + " ".join(f"{w:08X}" for w in ws))
