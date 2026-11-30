import re

DIS_PATH = r"D:\FF3.5 firmware mods\_github_staging\IPMA\dsp_re\dsp_full.dis"
STR_PATH = r"D:\FF3.5 firmware mods\_github_staging\IPMA\dsp_re\strings.tsv"
REFS_PATH = r"D:\FF3.5 firmware mods\_github_staging\IPMA\dsp_re\refs.tsv"

strs = {}
with open(STR_PATH, "r", encoding="utf-8", errors="replace") as f:
    for line in f:
        p = line.rstrip("\n").split("\t", 1)
        if len(p) == 2:
            try: strs[int(p[0], 16)] = p[1]
            except ValueError: pass

# Map all .cpp source string references from refs.tsv!
cpp_refs = []  # (pc, cpp_name)
with open(REFS_PATH, "r", encoding="utf-8", errors="replace") as f:
    for line in f:
        parts = line.rstrip("\n").split("\t")
        if len(parts) >= 3:
            try:
                pc = int(parts[0], 16)
                tgt = int(parts[2], 16)
                if tgt in strs and ".cpp" in strs[tgt]:
                    cpp_refs.append((pc, strs[tgt]))
            except ValueError:
                pass
cpp_refs.sort()

def find_nearest_cpp(fn_addr, window=0x1800):
    # Find cpp assert strings inside [fn_addr, fn_addr + window]
    hits = set()
    for pc, nm in cpp_refs:
        if fn_addr <= pc <= fn_addr + window:
            hits.add(nm)
    if hits:
        return ", ".join(sorted(hits))
    # fallback: closest preceding and following cpp ref
    prev_c = next_c = None
    for pc, nm in cpp_refs:
        if pc <= fn_addr: prev_c = (fn_addr - pc, nm)
        elif next_c is None: next_c = (pc - fn_addr, nm)
    ps = f"-{prev_c[0]:#x} {prev_c[1]}" if prev_c else "none"
    ns = f"+{next_c[0]:#x} {next_c[1]}" if next_c else "none"
    return f"(nearest: {ps} / {ns})"

# All 25 candidate stage functions (with exact 1-step-corrected mapping!)
stages = [
    ("1. Init",                    0x8114DED0, "inline prologue + 0x811F1C20"),
    ("2. PixelPerMeter",           0x8113E284, "calls 0x811EF1E8/350/188/120/0A8, 0x811A76A8, 0x8113E760"),
    ("3. InitPreprocess",          0x8115CAA0, "also 0x81137E20, 0x81200180 (gated +0x888)"),
    ("4. Preprocess",              0x811A0024, "after 0x811EF268/2E8, +0x890 check"),
    ("5. Threshold",               0x81160D00, "adaptive 3.0*sqrt(E) after 0x8115D304"),
    ("6. Canny",                   0x81161F80, "signed edge threshold + coord list"),
    ("7. Extract",                 0x8115FB24, "+ 0x8115FE24 if ctx+0x890"),
    ("8. Group",                   0x8115BA90, ""),
    ("9. TrackLB",                 0x81122878, ""),
    ("10. TrackObstacles",         0x811161A4, ""),
    ("11. MarkerTypeDetermination",0x8112F12C, ""),
    ("12. MarkerConfidence",       0x8113004C, ""),
    ("13. FindLaneBounds",         0x8115C224, "+ 0x8115B770"),
    ("14. LaneTracker",            0x8113A298, ""),
    ("15. TrackMarkerHeights",     0x81117ED4, "gated ctx+0x89C"),
    ("16. YawRateEstimation",      0x81131C04, ""),
    ("17. Ambiguous Situations",   0x811456D8, ""),
    ("18. ConfidenceCalculation",  0x8114708C, ""),
    ("19. AutoCalibrate",          0x8114B430, "+ 0x8114CEF4 (gated ctx+0x880)"),
    ("20. Blockage",               0x811B8560, "gated ctx+0x898!"),
    ("21. NewLBTracks",            0x81128BE0, ""),
    ("22. ApplyTrackedPitch",      0x8114D084, "+ 0x8114DA14"),
    ("23. FDLAlgo",                0x8116F040, "gated ctx+0x894!"),
    ("24. UpdateLane",             0x8113D240, ""),
    ("25. Finish",                 0x811EC160, "inline 0x8114FB10..0x8114FF88 + LaneDetectionOutput"),
]

print("=== VERIFYING ALL 25 PIPELINE STAGES AGAINST .CPP SOURCE ASSERTIONS ===")
for nm, fn, note in stages:
    cpp = find_nearest_cpp(fn, window=0x1600)
    print(f"  {nm:28s} 0x{fn:08X} -> {cpp}")

# PART 2: Find EVERY reference in the ENTIRE DSP binary to context gate offsets 0x880..0x8A4!
# Specifically search dsp_full.dis for MVK 0x0880/0x0884/0x0888/0x088c/0x0890/0x0894/0x0898/0x089c/0x08a0
# AND absolute addresses 0x8081FB18..0x8081FB3C (since ctx = 0x8081F298)!
# 0x8081F298 + 0x880 = 0x8081FB18
# 0x8081F298 + 0x884 = 0x8081FB1C
# 0x8081F298 + 0x888 = 0x8081FB20
# 0x8081F298 + 0x88C = 0x8081FB24
# 0x8081F298 + 0x890 = 0x8081FB28
# 0x8081F298 + 0x894 = 0x8081FB2C
# 0x8081F298 + 0x898 = 0x8081FB30
# 0x8081F298 + 0x89C = 0x8081FB34
# 0x8081F298 + 0x8A0 = 0x8081FB38
print("\n=== ALL REFERENCES TO ctx+0x880..0x8A0 IN dsp_full.dis ===")
target_offs = {f"0x{x:04x}" for x in range(0x880, 0x8A4, 4)}
gate_hits = []
with open(DIS_PATH, "r", encoding="utf-8", errors="replace") as f:
    all_lines = f.readlines()

for idx, line in enumerate(all_lines):
    lo = line.lower()
    for off_s in target_offs:
        if f"mvk." in lo and off_s in lo:
            # Show surrounding 6 lines to see if it's LDW or STW!
            ctx_blk = "".join(all_lines[max(0, idx-2):min(len(all_lines), idx+8)])
            rw = "WRITE" if "STW" in ctx_blk or "STB" in ctx_blk else ("READ" if "LDW" in ctx_blk or "LDB" in ctx_blk else "OTHER")
            gate_hits.append((off_s, line[:8], rw, line.strip()))

for off_s in sorted(target_offs):
    hs = [h for h in gate_hits if h[0] == off_s]
    print(f"\n--- Offset {off_s} (abs 0x{0x8081F298 + int(off_s,16):08X}): {len(hs)} hits ---")
    for _, pc, rw, ln in hs:
        print(f"  [{rw:5s}] {ln}")
