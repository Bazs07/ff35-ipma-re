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

print("=== 1. SEARCH FOR ctx+0x6F4 / ctx+0x6F8 / ctx+0x70C INITIALIZERS & WRITERS ===")
for pat in ["0x06f4", "0x06f8", "0x070c", "0x06fc", "0x0700", "0x0704", "0x0708"]:
    hits = [l for l in dis_lines if pat in l.lower()]
    print(f"Pattern {pat}: {len(hits)} hits")
    for h in hits[:12]:
        print("  ", h)

print("\n=== 2. DUMP CONFIDENCE LUT 0x81110040 (20 floats) & 0x81109000 (first 32 words) ===")
for i in range(20):
    a = 0x81110040 + i*4
    print(f"  0x{a:08X} [{i:2d}]: u32=0x{img.u32(a):08X} f32={img.f32(a):.6g}")

print("\n=== 3. WHERE DOES MARKER TYPE (B15[53] / B15[54] IN 0x811E5514) COME FROM? ===")
# Check 0x811E5600..0x811E5720 and 0x811B0EE0..0x811B1100 and 0x811AE940..0x811AEF00
dump_dis(0x811E5580, 0x811E5740, r"D:\FF3.5 firmware mods\_github_staging\IPMA\dsp_re\work\WS7\packer_inputs.dis")
dump_dis(0x811AE940, 0x811AEE80, r"D:\FF3.5 firmware mods\_github_staging\IPMA\dsp_re\work\WS7\ld_step_811ae940.dis")
dump_dis(0x811554CC, 0x81155B00, r"D:\FF3.5 firmware mods\_github_staging\IPMA\dsp_re\work\WS7\ld_init_811554cc.dis")
dump_dis(0x81156D00, 0x81157600, r"D:\FF3.5 firmware mods\_github_staging\IPMA\dsp_re\work\WS7\ld_init_consts.dis")
print("Wrote packer_inputs.dis, ld_step_811ae940.dis, ld_init_811554cc.dis, ld_init_consts.dis")

print("\n=== 4. CHECK HPI INIT 0x811FCA80..0x811FCB80 ===")
print(dump_dis(0x811FCA80, 0x811FCB80))

print("\n=== 5. SEARCH FOR ROAD-EDGE / TYPE 6 IN LaneDetection* / Lane.cpp / FDLAlgo ===")
# Check where 0x811B0EEC (getter for 0x811E5514) reads B15[53], B15[54], B15[51], B15[52], B15[83], B15[87]
# Also search for "MVK.*6," in 0x81120000..0x81170000 near marker type / 0x180c / 0x1810
for pat in ["0x180c", "0x1810", "0x1814", "0x1818", "0x181c"]:
    hits = [l for l in dis_lines if pat in l.lower() and l[:8] >= "81110000" and l[:8] <= "811b5000"]
    print(f"Track offset {pat}: {len(hits)} hits")
    for h in hits[:15]:
        print("  ", h)

print("\n=== 6. CHECK 0x8116F040 (FDLAlgo) & 0x8113D240 (UpdateLane) CONSTANTS & CALLS ===")
for fn, s, e in [("FDLAlgo", 0x8116F040, 0x8116F600), ("UpdateLane", 0x8113D240, 0x8113DA00), ("LDLaneTracker", 0x8113A298, 0x8113B000)]:
    txt = dump_dis(s, e)
    calls = sorted(set(re.findall(r"CALLP\.\S+\s+(0x[0-9a-f]+)", txt) + re.findall(r"B\.\S+\s+(0x811[0-9a-f]+)", txt))) if 're' in globals() else []
import re
for fn, s, e in [
    ("FDLAlgo", 0x8116F040, 0x8116FA00),
    ("UpdateLane", 0x8113D240, 0x8113DF00),
    ("LDLaneTracker", 0x8113A298, 0x8113B200),
    ("TrackLB", 0x81122878, 0x81123400),
    ("TrackObstacles", 0x811161A4, 0x81116800),
]:
    txt = dump_dis(s, e)
    calls = sorted(set(re.findall(r"(?:CALLP|B)\.\S+\s+(0x81[0-9a-f]+)", txt)))
    # Also find MVKH of float constants (0x3c..0x44, 0xbc..0xc4)
    flts = re.findall(r"([0-9a-f]{8}).*MVKH\.\S+\s+0x([34bc][0-9a-f]{3}0000)", txt)
    print(f"{fn} (0x{s:08X}..): calls={calls[:12]}")
    if flts:
        print(f"  float MVKHs: {flts[:15]}")
