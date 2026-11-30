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

print("=== 1. MONITOR TABLE ROWS 0..45 ===")
for idx in range(46):
    base = 0x81104D40 + idx * 0x30
    name_ptr = img.u32(base)
    name = img.cstr(name_ptr) if name_ptr else "?"
    min_u, def_u, max_u, tout = [img.u32(base + o) for o in (4, 8, 12, 16)]
    min_f, def_f, max_f = [img.f32(base + o) for o in (4, 8, 12)]
    d0, d1, d2, d3 = [img.u16(base + o) for o in (20, 22, 24, 26)]
    print(f"Row {idx:2d} (+0x{idx*0x30:03X}, live 0x{0x8081DF1C+idx*0x30:08X}): {str(name):22s} min={min_u:08X}({min_f:.3g}) def={def_u:08X} max={max_u:08X}({max_f:.3g}) t={tout} dtc={d0:04X}/{d1:04X}/{d2:04X}/{d3:04X}")

print("\n=== 2. CHECK 0x811F2100..0x811F2600 (GPIO15 & 0x20070104) ===")
dump_dis(0x811F2140, 0x811F2580, r"D:\FF3.5 firmware mods\_github_staging\IPMA\dsp_re\work\WS7\gpio15_func.dis")
print("Wrote gpio15_func.dis")

print("\n=== 3. REFS TO 0x811F2100..0x811F2550 ===")
with open(REFS_PATH, "r", encoding="utf-8", errors="ignore") as f:
    for line in f:
        p = line.rstrip("\r\n").split("\t")
        if len(p) < 2: continue
        try: t = int(p[1], 16)
        except ValueError: continue
        if 0x811F2140 <= t <= 0x811F2550:
            print(" ", p[0], "->", hex(t), p[2] if len(p)>2 else "")

print("\n=== 4. DUMP SIGNAL MONITOR FEEDER 0x811BF000..0x811BF600 ===")
dump_dis(0x811BF000, 0x811BF600, r"D:\FF3.5 firmware mods\_github_staging\IPMA\dsp_re\work\WS7\monitor_feed.dis")
print("Wrote monitor_feed.dis")

print("\n=== 5. DUMP CCDC TASK TAIL 0x811CA6C0..0x811CAB50 ===")
dump_dis(0x811CA6C0, 0x811CAB50, r"D:\FF3.5 firmware mods\_github_staging\IPMA\dsp_re\work\WS7\ccdc_task_tail.dis")
print("Wrote ccdc_task_tail.dis")

print("\n=== 6. DUMP CCDC STATIC RAM 0x80000B00..0x80000E00 ===")
for off in range(0xB00, 0xE00, 16):
    ws = [img.u32(0x80000000 + off + k) for k in range(0, 16, 4)]
    if any(w != 0 for w in ws):
        print(f"  8000{off:04X}: " + " ".join(f"{w:08X}" for w in ws))

print("\n=== 7. CHECK CALLERS OF ALL 0x3010 GETTERS 0x811E904C..0x811E93DC (INCL INDIRECT TABLES) ===")
# Check raw u32 pointers to 0x811E8B00..0x811E9400 in entire image!
fn_ptrs = []
for s in img.sections:
    d = s["data"]
    for off in range(0, len(d)-3, 4):
        w = struct.unpack_from("<I", d, off)[0]
        if 0x811E8B00 <= w <= 0x811E9400:
            fn_ptrs.append((hex(s["addr"]+off), hex(w)))
print(f"Raw u32 pointers into 0x811E8B00..0x811E9400 ({len(fn_ptrs)}): {fn_ptrs[:30]}")

# Also check refs to 0x811E8B00..0x811E904B
with open(REFS_PATH, "r", encoding="utf-8", errors="ignore") as f:
    for line in f:
        p = line.rstrip("\r\n").split("\t")
        if len(p) < 2: continue
        try: t = int(p[1], 16)
        except ValueError: continue
        if 0x811E8B00 <= t <= 0x811E904B:
            print("  ref:", p[0], "->", hex(t), p[2] if len(p)>2 else "")

print("\n=== 8. CHECK HPI TRANSPORT & MSGQ REMOTE TABLE ===")
# Find refs to 0x10800000..0x10800080 and 0x10807C00..0x10807D10
with open(REFS_PATH, "r", encoding="utf-8", errors="ignore") as f:
    for line in f:
        p = line.rstrip("\r\n").split("\t")
        if len(p) < 2: continue
        try: t = int(p[1], 16)
        except ValueError: continue
        if (0x10800000 <= t <= 0x1080007F) or (0x10807C00 <= t <= 0x10807D10):
            print("  L2 ref:", p[0], "->", hex(t), p[2] if len(p)>2 else "")
