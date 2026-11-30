import re

DIS_PATH = r"D:\FF3.5 firmware mods\_github_staging\IPMA\dsp_re\dsp_full.dis"
STR_PATH = r"D:\FF3.5 firmware mods\_github_staging\IPMA\dsp_re\strings.tsv"
REFS_PATH = r"D:\FF3.5 firmware mods\_github_staging\IPMA\dsp_re\refs.tsv"

# Check first 5 lines of strings.tsv and refs.tsv
print("=== strings.tsv head ===")
with open(STR_PATH, "r", encoding="utf-8", errors="replace") as f:
    for _ in range(5): print(" ", f.readline().rstrip())
print("=== refs.tsv head ===")
with open(REFS_PATH, "r", encoding="utf-8", errors="replace") as f:
    for _ in range(5): print(" ", f.readline().rstrip())

# Load strings.tsv properly
strs = {}
with open(STR_PATH, "r", encoding="utf-8", errors="replace") as f:
    for line in f:
        p = line.rstrip("\n").split("\t")
        for i in range(len(p)-1):
            if re.match(r"^(0x)?[0-9a-fA-F]{8}$", p[i]):
                strs[int(p[i], 16)] = p[i+1]
                break

cpp_addrs = {a: s for a, s in strs.items() if ".cpp" in s}
print(f"\nFound {len(cpp_addrs)} .cpp strings:")
for a, s in sorted(cpp_addrs.items()):
    print(f"  0x{a:08X}: {s}")

# Map all references to those .cpp strings in refs.tsv!
cpp_ranges = {}  # cpp_name -> list of code pcs
with open(REFS_PATH, "r", encoding="utf-8", errors="replace") as f:
    for line in f:
        p = line.rstrip("\n").split("\t")
        if len(p) >= 2:
            try:
                pc = int(p[0], 16)
                tgt = int(p[1], 16)
                if tgt in cpp_addrs:
                    cpp_ranges.setdefault(cpp_addrs[tgt], []).append(pc)
            except ValueError:
                pass

print("\n=== Code address ranges of every .cpp translation unit ===")
tu_list = []
for nm, pcs in sorted(cpp_ranges.items(), key=lambda kv: min(kv[1])):
    lo, hi = min(pcs), max(pcs)
    tu_list.append((lo, hi, nm, len(pcs)))
    print(f"  0x{lo:08X}..0x{hi:08X} ({len(pcs):3d} asserts) : {nm}")

# Now match every single one of the 25 pipeline stage functions to its translation unit!
stages = [
    ("1. Init",                    0x8114DED0),
    ("2. PixelPerMeter",           0x8113E284),
    ("3. InitPreprocess",          0x8115CAA0),
    ("4. Preprocess",              0x811A0024),
    ("5. Threshold",               0x81160D00),
    ("6. Canny",                   0x81161F80),
    ("7. Extract",                 0x8115FB24),
    ("7b. Extract (ctx+890)",      0x8115FE24),
    ("8. Group",                   0x8115BA90),
    ("9. TrackLB",                 0x81122878),
    ("10. TrackObstacles",         0x811161A4),
    ("11. MarkerTypeDetermination",0x8112F12C),
    ("12. MarkerConfidence",       0x8113004C),
    ("13. FindLaneBounds",         0x8115C224),
    ("13b. FindLaneBounds (alt)",  0x8115B770),
    ("14. LaneTracker",            0x8113A298),
    ("15. TrackMarkerHeights",     0x81117ED4),
    ("16. YawRateEstimation",      0x81131C04),
    ("17. Ambiguous Situations",   0x811456D8),
    ("18. ConfidenceCalculation",  0x8114708C),
    ("19. AutoCalibrate",          0x8114B430),
    ("19b. AutoCalibrate (alt)",   0x8114CEF4),
    ("20. Blockage (ctx+898)",     0x811B8560),
    ("21. NewLBTracks",            0x81128BE0),
    ("22. ApplyTrackedPitch",      0x8114D084),
    ("22b. ApplyTrackedPitch(alt)",0x8114DA14),
    ("23. FDLAlgo (ctx+894)",      0x8116F040),
    ("24. UpdateLane",             0x8113D240),
    ("25. Finish (Output)",        0x811EC160),
]

print("\n=== 1-STEP-CORRECTED PIPELINE STAGE -> TRANSLATION UNIT VERIFICATION ===")
for st, fn in stages:
    # find TU containing fn or closest
    inside = [nm for lo, hi, nm, _ in tu_list if lo - 0x400 <= fn <= hi + 0x400]
    if not inside:
        # closest by distance to [lo, hi]
        best = min(tu_list, key=lambda t: 0 if t[0] <= fn <= t[1] else min(abs(fn - t[0]), abs(fn - t[1])))
        inside = [f"closest: {best[2]} (0x{best[0]:08X}..0x{best[1]:08X})"]
    print(f"  {st:28s} 0x{fn:08X} -> {', '.join(inside)}")

# PART 2: Dump LaneDetectionAlgoInit around 0x811566D0..0x811568B0 (where ctx+0x880..0x8A0 are initialized!)
print("\n=== LaneDetectionAlgoInit (0x811566E0..0x811568A0) ===")
pat = re.compile(r"^([0-9a-f]{8})\s+")
with open(DIS_PATH, "r", encoding="utf-8", errors="replace") as f:
    for line in f:
        m = pat.match(line)
        if m:
            a = int(m.group(1), 16)
            if 0x811566E0 <= a < 0x811568A0:
                print(" ", line.rstrip())
            elif a >= 0x811568A0:
                break
