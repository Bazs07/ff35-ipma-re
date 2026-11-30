import re

DIS_PATH = r"D:\FF3.5 firmware mods\_github_staging\IPMA\dsp_re\dsp_full.dis"
REFS_PATH = r"D:\FF3.5 firmware mods\_github_staging\IPMA\dsp_re\refs.tsv"

# Read all lines once with address index
def get_dis(start, end):
    out = []
    with open(DIS_PATH, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            s = line.lstrip()
            if len(s) >= 8 and all(c in "0123456789abcdef" for c in s[:8]) and (len(s) == 8 or s[8] in " \t"):
                a = int(s[:8], 16)
                if start <= a < end:
                    out.append(line.rstrip("\n"))
                elif a >= end and out:
                    break
    return out

# 1. Check callees of stages 8..19 to confirm 100% stage-to-function alignment!
# Build call graph from refs.tsv (kind == 'B' or CALLP)
calls = []
with open(REFS_PATH, "r", encoding="utf-8", errors="replace") as f:
    for line in f:
        p = line.rstrip("\n").split("\t")
        if len(p) >= 3 and p[2] in ("B", "C", "CALL"):
            try:
                calls.append((int(p[0], 16), int(p[1], 16)))
            except ValueError:
                pass
calls.sort()

def callees_in(start, end):
    return sorted(set(t for pc, t in calls if start <= pc < end and not (start <= t < end)))

# Known TU spans
tus = [
    (0x81110618, 0x81131C00, "LaneDetectionAlgoTLB.cpp"),
    (0x81131C00, 0x81150350, "LaneDetectionAlgo.cpp"),
    (0x811554CC, 0x8115A800, "LaneDetectionAlgoInit.cpp"),
    (0x8115A800, 0x81163000, "LaneDetectionAlgoFeatures.cpp"),
    (0x81163000, 0x8116B000, "LDLaneSensor.cpp"),
    (0x8116D000, 0x81171000, "FDLAlgo.cpp"),
    (0x81172000, 0x81176F00, "LDPreprocess_DM6437.cpp"),
    (0x81176F00, 0x8117C700, "LDObstacleTracker.cpp"),
    (0x8117C700, 0x81181C00, "LDUDUtMatrix.cpp"),
    (0x81181C00, 0x81186800, "LDLaneTracker.cpp"),
    (0x81186800, 0x8118B000, "LDBoundaryTracker.cpp"),
    (0x8119D900, 0x811A1000, "LDPreprocess.cpp"),
    (0x811A6C00, 0x811A9800, "LDYawRateEstimator.cpp"),
    (0x811AAB00, 0x811AC000, "LDLaneSensorFlow.cpp"),
    (0x811B8500, 0x811BA000, "LaneDetectionAlgoBlockage.cpp"),
    (0x811BA000, 0x811BBE00, "LDDashedSegmentTracker.cpp"),
    (0x811BBE00, 0x811BE000, "LDUDUtKalman.cpp"),
    (0x811C5800, 0x811C6800, "clothoidtracker.cpp"),
    (0x811D6A00, 0x811D7600, "Lane.cpp"),
    (0x811E3E00, 0x811E4B00, "LDSpeedSensor.cpp"),
    (0x811E8300, 0x811E8C00, "LaneDetectionParam.cpp"),
    (0x811EB900, 0x811EC100, "LDHistogram.cpp"),
    (0x811EC100, 0x811EC900, "LaneDetectionOutput.cpp"),
    (0x811EEF00, 0x811EF600, "LaneDetectionInput.cpp"),
]
def tu_of(a):
    for lo, hi, nm in tus:
        if lo <= a < hi: return nm
    return None

print("=== Callee TU check for stages 8..24 ===")
check_fns = [
    ("Group?",          0x8115BA90, 0x8115C220),
    ("TrackLB?",        0x81122878, 0x81128BE0),
    ("TrackObstacles?", 0x811161A4, 0x81117ED4),
    ("MarkerType?",     0x8112F12C, 0x8113004C),
    ("MarkerConf?",     0x8113004C, 0x81131C04),
    ("FindLaneBounds?", 0x8115C224, 0x8115CAA0),
    ("LaneTracker?",    0x8113A298, 0x8113D240),
    ("TrackMkrHgt?",    0x81117ED4, 0x81122878),
    ("YawRateEst?",     0x81131C04, 0x8113A298),
    ("Ambiguous?",      0x811456D8, 0x8114708C),
    ("ConfCalc?",       0x8114708C, 0x8114B430),
    ("AutoCal?",        0x8114B430, 0x8114D084),
    ("Blockage?",       0x811B8560, 0x811B9A00),
    ("NewLBTracks?",    0x81128BE0, 0x8112F12C),
    ("ApplyPitch?",     0x8114D084, 0x8114DED0),
    ("FDLAlgo?",        0x8116F040, 0x81170874),
    ("UpdateLane?",     0x8113D240, 0x8113E284),
]
for lbl, s, e in check_fns:
    cs = callees_in(s, e)
    ctus = sorted(set(tu_of(c) for c in cs if tu_of(c)))
    print(f"  {lbl:16s} 0x{s:08X}..0x{e:08X} -> calls into TUs: {ctus}")

# 2. Dump LaneDetectionAlgoInit around 0x811566D0..0x811568B0 (where ctx+0x880..0x8A0 are written!)
print("\n=== LaneDetectionAlgoInit (0x811566F0..0x811568A0) ===")
for ln in get_dis(0x811566F0, 0x811568A0):
    print(ln)

# 3. Also check ALL other writers of +0x880, +0x884, +0x888, +0x88C, +0x890, +0x894, +0x898, +0x89C!
print("\n=== Gate writers check ===")
for lbl, s, e in [
    ("0x8115C9D0 (+0x890 writer)", 0x8115C9D0, 0x8115CA20),
    ("0x81148240 (+0x880/+0x884)", 0x81148240, 0x811482B0),
    ("0x8114F480 (+0x898 check)",  0x8114F480, 0x8114F4E0),
    ("0x8114F7A0 (+0x894 check)",  0x8114F7A0, 0x8114F7E0),
    ("0x811AF480 (+0x888 writer)", 0x811AF470, 0x811AF4B0),
]:
    print(f"\n--- {lbl} ---")
    for ln in get_dis(s, e):
        print(ln)
