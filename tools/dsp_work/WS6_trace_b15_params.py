import re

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

# 1. Inspect 0x811B0000..0x811B08A0 for ALL stores to *+B15[54..80] and ALL calls / memory bases!
lines = get_dis(0x811B0000, 0x811B08B0)
print(f"Loaded {len(lines)} lines for 0x811B0000..0x811B08B0")
print("\n=== Key loads/stores/calls in 0x811B0000..0x811B08A0 ===")
for ln in lines:
    if any(k in ln for k in ["*+B15[5", "*+B15[6", "*+B15[7", "*B15[5", "*B15[6", "*B15[7", "CALLP", "MVKH", "B.S", "0x80a5", "0x80a4", "0x8081"]):
        print(" ", ln)

# 2. Also inspect 0x811E83A8..0x811E8640 (LaneDetectionParam::Set) to map arg index -> param[15..25]!
print("\n=== LaneDetectionParam::Set (0x811E83A8..0x811E8640) stores to *+A13[...] ===")
for ln in get_dis(0x811E83A8, 0x811E8640):
    if any(k in ln for k in ["A13[", "B15[", "CALLP", "STW", "LDW"]):
        print(" ", ln)
