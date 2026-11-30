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

print("=== 1. HPI TRANSPORT OBJECT CALLERS (0x81200548, 0x81200BD4, 0x81200D48, 0x811F4E80) ===")
for a in [0x81200548, 0x81200BD4, 0x81200D48, 0x811F1E18, 0x811FEA88]:
    print(f"--- around 0x{a:08X} ---")
    print(dump_dis(a - 0x20, a + 0x20))

print("\n=== 2. DUMP 0x811F4E80..0x811F5050 (HPI TRANSPORT INIT) ===")
print(dump_dis(0x811F4E80, 0x811F5050))

print("\n=== 3. CHECK ALL ROI TASKS & VISION DISPATCHERS (0x811ECAAC..0x811ECF00) ===")
dump_dis(0x811ECAAC, 0x811ECF00, r"D:\FF3.5 firmware mods\_github_staging\IPMA\dsp_re\work\WS7\roi_tasks.dis")
# Check refs to 0x811ECAAC and find all function pointers in ROI pipeline
with open(REFS_PATH, "r", encoding="utf-8", errors="ignore") as f:
    for line in f:
        p = line.rstrip("\r\n").split("\t")
        if len(p) < 2: continue
        try: t = int(p[1], 16)
        except ValueError: continue
        if t in (0x811BDCC0, 0x811E5E40, 0x811E2A4C, 0x811ECAAC):
            print("  vision_ref:", p[0], "->", hex(t), p[2] if len(p)>2 else "")

print("\n=== 4. CHECK WHAT CALLS 0x811BDCC0 (TSR OUTPUT) ===")
for a in [0x811BDCC0]:
    with open(REFS_PATH, "r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            p = line.rstrip("\r\n").split("\t")
            if len(p) >= 2 and p[1].lower() == "811bdcc0":
                src = int(p[0], 16)
                print(f"Caller of 0x811BDCC0 at 0x{src:08X}:")
                print(dump_dis(src - 0x60, src + 0x20))

print("\n=== 5. CHECK IF ANY CODE READS 0x80A526C0..0x80A52B3B VIA BASE+OFFSET OR DIRECTLY ===")
# Already saw refs.tsv had ONLY 0x811E8Cxx (setters) and 0x811E90xx (getters)!
# Check if any pointer in data sections points to 0x80A526C0..0x80A52B3B or 0x811E9060..0x811E93AF
for s in img.sections:
    if s["idx"] in (5, 7, 8, 9, 11, 13, 14):  # skip code sections
        continue
    d = s["data"]
    for off in range(0, len(d)-3, 4):
        w = struct.unpack_from("<I", d, off)[0]
        if (0x80A526C0 <= w <= 0x80A52B3B) or (0x811E9060 <= w <= 0x811E93AF):
            print(f"  data sec {s['idx']} @0x{s['addr']+off:08X} -> 0x{w:08X}")

print("\n=== 6. CHECK ALL DATA SECTIONS FOR POINTERS INTO FREE RANGES ===")
# Check non-code sections (0,1,2,3,6,10,12,15,16,17,18,19,20) for pointers into 0x81221200..0x81FFFFFF or 0x80A6A4A0..0x80DFFFFF or 0x80F2B744..0x80FFFFFF
for s in img.sections:
    if s["idx"] in (4, 5, 7, 8, 9, 11, 13, 14):  # skip code sections
        continue
    d = s["data"]
    hits_cave = []
    hits_ram1 = []
    hits_ram2 = []
    for off in range(0, len(d)-3, 4):
        w = struct.unpack_from("<I", d, off)[0]
        if 0x81221200 <= w < 0x82000000:
            hits_cave.append((hex(s["addr"]+off), hex(w)))
        elif 0x80A6A4A0 <= w < 0x80E00000:
            hits_ram1.append((hex(s["addr"]+off), hex(w)))
        elif 0x80F2B744 <= w < 0x81000000:
            hits_ram2.append((hex(s["addr"]+off), hex(w)))
    if hits_cave or hits_ram1 or hits_ram2:
        print(f"  Sec {s['idx']:2d}: cave={hits_cave[:5]} ram1={hits_ram1[:5]} ram2={hits_ram2[:5]}")

print("\n=== 7. CHECK L2 MAR REGISTERS & BCACHE FUNCTIONS (0x8121C2E0..0x8121C580) ===")
# Search for MAR base 0x01848000 or 0x01848200 in refs.tsv or dis_lines
for i, l in enumerate(dis_lines):
    if "1848" in l.lower() or "1844" in l.lower() or "1845" in l.lower() or "1840" in l.lower():
        if "MVK" in l or "MVKH" in l:
            print("  cache_mmr:", l)
