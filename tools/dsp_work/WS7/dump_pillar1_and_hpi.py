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

print("=== 1. HPI TRANSPORT OBJECT 0x800000D0..0x80000100 & REFS ===")
for off in range(0xC8, 0x104, 4):
    print(f"  0x{0x80000000+off:08X} = 0x{img.u32(0x80000000+off):08X}")
with open(REFS_PATH, "r", encoding="utf-8", errors="ignore") as f:
    for line in f:
        p = line.rstrip("\r\n").split("\t")
        if len(p) >= 2 and p[1].lower() in ("800000d0", "800000d4", "800000d8", "800000dc", "800000e0"):
            print("  ref:", p[0], "->", p[1], p[2] if len(p)>2 else "")

print("\n=== 2. CHECK ALL ROI REGISTRATIONS (WHO REGISTERS VISION CALLBACKS?) ===")
# Search refs to 0x8110E44B, 0x8110E47D, 0x8110F9E1, 0x8110F9F2
for s_addr in ["8110e44b", "8110e47d", "8110f9e1", "8110f9f2", "8110a6eb", "8110cfc4", "8110cfd4", "8110cfe0", "8110cfec"]:
    with open(REFS_PATH, "r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            p = line.rstrip("\r\n").split("\t")
            if len(p) >= 2 and p[1].lower() == s_addr:
                print(f"  str 0x{s_addr} ref @ {p[0]} ({p[2] if len(p)>2 else ''})")

# Dump 0x811E5E00..0x811E6000 and 0x811FA000..0x811FA400 (all vision tasks)
dump_dis(0x811E5E00, 0x811E6020, r"D:\FF3.5 firmware mods\_github_staging\IPMA\dsp_re\work\WS7\ld_wrapper_callsite.dis")
dump_dis(0x811F9E80, 0x811FA120, r"D:\FF3.5 firmware mods\_github_staging\IPMA\dsp_re\work\WS7\sr_task_caller.dis")
dump_dis(0x811B35A0, 0x811B3C00, r"D:\FF3.5 firmware mods\_github_staging\IPMA\dsp_re\work\WS7\tsr_fill_811b35a0.dis")

print("\n=== 3. DUMP KEY PILLAR 1 LANE DETECTION FUNCTIONS ===")
# Threshold (81160D00..8116150C), Canny (8116150C..81162300), Extract/Width (8115D304..8115DD00, 8115FB24..81160300)
# MarkerTypeDetermination (8112F12C..8113004C), MarkerConfidence (8113004C..81131000)
# TrackMarkerHeights / LDDashedSegmentTracker (81117ED4..81118400)
# FindLaneBounds (8115C224..8115C900)
# LDLaneTracker (8113A298..8113B000), Ambiguous (811456D8..81146200), ConfidenceCalculation (8114708C..81147E00)
# UpdateLane (8113D240..8113DA00), LDObstacleTracker (811161A4..81116700, 81176F54..81177500)
dumps = [
    ("p1_threshold_81160d00.dis", 0x81160D00, 0x8116150C),
    ("p1_canny_81161f80.dis",     0x81161F80, 0x81162340),
    ("p1_marker_type_8112f12c.dis", 0x8112F12C, 0x8113004C),
    ("p1_marker_conf_8113004c.dis", 0x8113004C, 0x81130C00),
    ("p1_dashed_81117ed4.dis",    0x81117ED4, 0x81118500),
    ("p1_conf_calc_8114708c.dis", 0x8114708C, 0x81147C00),
    ("p1_lanetracker_8113a298.dis", 0x8113A298, 0x8113AE00),
    ("p1_updatelane_8113d240.dis", 0x8113D240, 0x8113DA00),
    ("p1_obstacle_811161a4.dis",  0x811161A4, 0x81116800),
    ("p1_findbounds_8115c224.dis", 0x8115C224, 0x8115CA00),
]
for fn, s, e in dumps:
    dump_dis(s, e, rf"D:\FF3.5 firmware mods\_github_staging\IPMA\dsp_re\work\WS7\{fn}")
    print(f"  Wrote {fn}")

print("\n=== 4. CHECK 0x811E5514 PACKER MARKER TYPE (7 = ROAD EDGE/BOTTS) ===")
# Check how 0x811E5514 maps type_left / type_right (words 28 & 29)
dump_dis(0x811E59C0, 0x811E5BF0, r"D:\FF3.5 firmware mods\_github_staging\IPMA\dsp_re\work\WS7\packer_markertypes.dis")
print("  Wrote packer_markertypes.dis")

print("\n=== 5. CHECK BIOS MEM SEGMENTS & HEAP / CACHE MAR INIT ===")
# Look at 0x8121FE20..0x81220300 (BIOS_init) for MAR128..159 and heap bounds
dump_dis(0x8121FE20, 0x81220260, r"D:\FF3.5 firmware mods\_github_staging\IPMA\dsp_re\work\WS7\bios_init.dis")
print("  Wrote bios_init.dis")
