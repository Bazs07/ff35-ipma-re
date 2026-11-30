import re, struct, sys
sys.path.insert(0, r"D:\FF3.5 firmware mods\_github_staging\IPMA\dsp_re")
from dsp_mem import DSPImage

DIS_PATH = r"D:\FF3.5 firmware mods\_github_staging\IPMA\dsp_re\dsp_full.dis"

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

# Check who writes to ctx+0x880..0x8A4 in LaneDetectionAlgoInit (0x81156770..0x81156920) AND who calls 0x811554CC!
print("=== LaneDetectionAlgoInit 0x81156780..0x81156920 ===")
for ln in get_dis(0x81156780, 0x81156920):
    print(ln)

# Also check 0x811554CC prologue (0x811554CC..0x81155560) and caller 0x811B0A40..0x811B0AF0!
print("\n=== Caller of LaneDetectionAlgoInit (0x811B0A40..0x811B0B00) ===")
for ln in get_dis(0x811B0A40, 0x811B0B00):
    print(ln)

# Also check 0x811AF470..0x811AF540 (where ctx+0x888 was written!)
print("\n=== 0x811AF490..0x811AF560 (ctx+0x888 / other ctx init?) ===")
for ln in get_dis(0x811AF490, 0x811AF560):
    print(ln)
