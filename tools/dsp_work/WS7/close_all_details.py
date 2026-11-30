import sys, struct, re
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

print("=== 1. LaneDetectionInput::SetImage (0x811EEF60) ===")
print(dump_dis(0x811EEF60, 0x811EF020))

print("\n=== 2. WHO WRITES ctx+0x70C (half-threshold flag)? ===")
for a in [0x8114DC0C, 0x8114DD8C, 0x8114DE94, 0x811588EC, 0x8115CBF8, 0x8115CE74]:
    print(f"--- around 0x{a:08X} ---")
    print(dump_dis(a - 0x20, a + 0x30))

print("\n=== 3. TRACE MARKER TYPE = 6 (ROAD EDGE / BOTTS DOTS / CURB) ===")
# First check 0x811B0BE4 around where B15[51..54] (arg stack[21..]) are filled, and 0x811D7014 / 0x811D6D8C (Lane::GetMarkerType)
print("--- 0x811D6D8C..0x811D6E10 ---")
print(dump_dis(0x811D6D8C, 0x811D6E10))
print("--- 0x811D7014..0x811D7090 ---")
print(dump_dis(0x811D7014, 0x811D7090))

# Search for constant 6 being stored or compared in 0x81110220..0x81190000 near 0x1810/0x180c or Lane/FDLAlgo
print("--- 0x8116CA80..0x8116CF40 (Track+0x1810 in FDLAlgo/LDLaneSensor) ---")
dump_dis(0x8116CA80, 0x8116CF40, r"D:\FF3.5 firmware mods\_github_staging\IPMA\dsp_re\work\WS7\fdl_markertype.dis")
# Check 0x8113D240..0x8113DE94 (UpdateLane) for marker type copy
dump_dis(0x8113D240, 0x8113DF00, r"D:\FF3.5 firmware mods\_github_staging\IPMA\dsp_re\work\WS7\updatelane_full.dis")
print("Wrote fdl_markertype.dis, updatelane_full.dis")

print("\n=== 4. HPI TRANSPORT OBJECT 0x800000D0 INIT (0x811FCAD0..0x811FCB80) ===")
print(dump_dis(0x811FCAC0, 0x811FCB90))

print("\n=== 5. BCACHE ROUTINES (0x8121BA10, 0x8121BA34, 0x8121C2E0..0x8121C440) ===")
print("--- 0x8121BA10..0x8121BA60 ---")
print(dump_dis(0x8121BA10, 0x8121BA60))
print("--- 0x8121C2E0..0x8121C420 ---")
print(dump_dis(0x8121C2E0, 0x8121C420))

print("\n=== 6. CHECK CCDC FRAME BUFFER IN TSK_ccdc vs 0x8091BAE8 ===")
# Check 0x811E3380..0x811E34C0 (MHLaneROIdefine) to see how LD gets its frame buffer
dump_dis(0x811E3380, 0x811E34D0, r"D:\FF3.5 firmware mods\_github_staging\IPMA\dsp_re\work\WS7\mh_lane_roi.dis")
print("Wrote mh_lane_roi.dis")

print("\n=== 7. CHECK LDObstacleTracker (0x811161A4..0x81116420) & TSR FILL (0x811B35A0) ===")
print("--- 0x811161A4..0x811162B0 ---")
print(dump_dis(0x811161A4, 0x811162B0))
print("--- 0x811B4FD8..0x811B5120 (TSR 0x6C record builder) ---")
dump_dis(0x811B4FD8, 0x811B5300, r"D:\FF3.5 firmware mods\_github_staging\IPMA\dsp_re\work\WS7\tsr_build_811b4fd8.dis")
print("Wrote tsr_build_811b4fd8.dis")
