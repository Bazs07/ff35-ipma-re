import re, os, struct

DIS_PATH = r"D:\FF3.5 firmware mods\_github_staging\IPMA\dsp_re\dsp_full.dis"
REFS_PATH = r"D:\FF3.5 firmware mods\_github_staging\IPMA\dsp_re\refs.tsv"
STR_PATH = r"D:\FF3.5 firmware mods\_github_staging\IPMA\dsp_re\strings.tsv"

# Load strings map: addr -> string
strs = {}
with open(STR_PATH, "r", encoding="utf-8", errors="replace") as f:
    for line in f:
        parts = line.rstrip("\n").split("\t", 1)
        if len(parts) == 2:
            try:
                strs[int(parts[0], 16)] = parts[1]
            except ValueError:
                pass

# Helper to slice dsp_full.dis by address range
def read_dis_range(start_addr, end_addr):
    out = []
    pat = re.compile(r"^([0-9a-f]{8})\s+")
    with open(DIS_PATH, "r", encoding="utf-8", errors="replace") as f:
        in_range = False
        for line in f:
            m = pat.match(line)
            if m:
                a = int(m.group(1), 16)
                if a >= start_addr and a < end_addr:
                    in_range = True
                    out.append(line.rstrip("\n"))
                elif a >= end_addr and in_range:
                    break
    return out

# 1. Inspect the ENTIRE LaneDetectionAlgo function (0x8114DED0 .. 0x81150350)
# Extract every profiler string load, every CALLP/B, and every ctx+0x880..0x8FF check!
lines = read_dis_range(0x8114DED0, 0x81150350)
print(f"Loaded {len(lines)} disasm lines for LaneDetectionAlgo (0x8114DED0..0x81150350)")

# Track MVK/MVKH pairs and CALLP/B instructions!
reg_lo = {}
reg_hi = {}
events = []
for ln in lines:
    m = re.match(r"^([0-9a-f]{8})\s+([0-9a-f]+)\s+(.*)$", ln)
    if not m: continue
    pc = int(m.group(1), 16)
    rest = m.group(3)
    # Check MVK / MVKH
    mm = re.search(r"\b(MVK|MVKL)\.[A-Z0-9]+\s+(-?0x[0-9a-f]+|-?\d+),([AB]\d+)", rest)
    if mm:
        val = int(mm.group(2), 0) & 0xFFFF
        reg = mm.group(3)
        reg_lo[reg] = val
        if 0x880 <= val <= 0x8FC:
            events.append((pc, f"GATE_OFF {reg}=0x{val:04X} | {rest.strip()}"))
    mh = re.search(r"\bMVKH\.[A-Z0-9]+\s+(-?0x[0-9a-f]+|-?\d+),([AB]\d+)", rest)
    if mh:
        hi = int(mh.group(1), 0) & 0xFFFF0000
        if hi == 0 and (int(mh.group(1), 0) & 0xFFFF) != 0:
            hi = (int(mh.group(1), 0) & 0xFFFF) << 16
        reg = mh.group(2)
        if reg in reg_lo:
            full = hi | reg_lo[reg]
            if full in strs:
                events.append((pc, f"STR {reg}=0x{full:08X} '{strs[full]}'"))
    mc = re.search(r"\b(CALLP|B|BNOP)\.[A-Z0-9]+\s+0x([0-9a-f]+)", rest)
    if mc:
        op = mc.group(1)
        tgt = int(mc.group(2), 16)
        if op == "CALLP" or tgt < 0x8114DED0 or tgt >= 0x81150350:
            events.append((pc, f"{op} -> 0x{tgt:08X} | {rest.strip()}"))

print("\n=== Chronological trace of LaneDetectionAlgo (STR, CALLP/ext-B, GATE_OFF) ===")
for pc, ev in events:
    print(f"  0x{pc:08X}: {ev}")
