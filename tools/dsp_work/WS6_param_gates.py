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

# 1. Disassemble 0x811E8940..0x811E8AC0 (LaneDetectionParam.cpp getter of ctx+0x87C..0x8A4!)
print("=== 0x811E8940..0x811E8AC0 (LaneDetectionParam.cpp gate getter!) ===")
for ln in get_dis(0x811E8940, 0x811E8AC0):
    print(ln)

# 2. Disassemble 0x811B0800..0x811B0AA8 (who builds LaneDetectionParam at sp+23*4 and calls 0x811554CC!)
print("\n=== 0x811B08A0..0x811B0AA8 (builds LaneDetectionParam before calling LaneDetectionAlgoInit!) ===")
for ln in get_dis(0x811B08A0, 0x811B0AA8):
    print(ln)

# 3. Also inspect the .cinit param bank 0x80A4E388 (0x824 B) and 0x80A526C0 / 0x80A4DCC8!
img = DSPImage()
print("\n=== .cinit Param Bank 0x80A4E388 (first 0x100 bytes as u32 & float) ===")
for off in range(0, 0x100, 4):
    a = 0x80A4E388 + off
    u = img.u32(a)
    fl = struct.unpack("<f", struct.pack("<I", u))[0]
    s_fl = f"{fl:12.5g}" if (abs(fl) > 1e-6 and abs(fl) < 1e7) else f"{u:12d}"
    print(f"  +0x{off:03X} (0x{a:08X}): 0x{u:08X}  {s_fl}")
