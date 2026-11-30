import re, struct, sys
sys.path.insert(0, r"D:\FF3.5 firmware mods\_github_staging\IPMA\dsp_re")
from dsp_mem import DSPImage

DIS_PATH = r"D:\FF3.5 firmware mods\_github_staging\IPMA\dsp_re\dsp_full.dis"
REFS_PATH = r"D:\FF3.5 firmware mods\_github_staging\IPMA\dsp_re\refs.tsv"

# 1. Find caller of 0x811E5C8C!
print("=== Callers of 0x811E5C8C ===")
with open(REFS_PATH) as f:
    for line in f:
        if "811E5C8C" in line.upper():
            print(" ", line.rstrip())

# 2. Exact algebraic trace of ALL 11 gates!
# Step A: 0x811E8940 (LaneDetectionParam::GetFlags):
#   param[15] (+0x3C) -> ctx+0x87C
#   param[16] (+0x40) -> ctx+0x880 (AutoCalibrate / ConfCalc / UpdateLane)
#   param[17] (+0x44) -> ctx+0x888 (InitPreprocess)
#   param[18] (+0x48) -> ctx+0x88C (Init)
#   param[19] (+0x4C) -> ctx+0x890 (Extract 2nd pass + Preprocess)
#   param[20] (+0x50) -> ctx+0x884 (AutoCalibrate/ConfCalc sub-gate)
#   param[21] (+0x54) -> ctx+0x894 (FDLAlgo!)
#   param[22] (+0x58) -> ctx+0x898 (Blockage!)
#   param[23] (+0x5C) -> ctx+0x89C (TrackMarkerHeights!)
#   param[24] (+0x60) -> ctx+0x8A4 (Init flag)
#   param[25] (+0x64) -> ctx+0x8A0 (Init flag)
#
# Step B: In 0x811E83A8 (LaneDetectionParam::Set), stack args *+A15[1..18] are copied to *+B15[1..17] (offset -1? Wait: let's verify!).
#   At 0x811E83C4..0x811E84D0:
#     *+A15[2]  -> *+B15[1]  (A8)
#     *+A15[3]  -> *+B15[2]
#     ...
#     *+A15[18] -> *+B15[17]
#     (Note: at entry to 0x811E83A8, A15 = caller's SP! So *+A15[k] = caller's *+B15[k]!)
#   And 0x811E8520..0x811E8620 stores into param[15..25] (*+A13[15..25]):
#     param[15] <- *B15[8]  = caller_B15[9]
#     param[16] <- *B15[5]  = caller_B15[6]
#     param[17] <- *B15[6]  = caller_B15[7]
#     param[18] <- *B15[7]  = caller_B15[8]
#     param[19] <- *B15[11] = caller_B15[12]
#     param[20] <- *B15[14] = caller_B15[15]
#     param[21] <- *B15[15] = caller_B15[16]
#     param[22] <- *B15[17] = caller_B15[18]
#     param[23] <- A12 (= *+A15[19] = caller_B15[19]!)
#     param[24] <- A10 (= *+A15[20] = caller_B15[20]!)
#     param[25] <- *B15[16] = caller_B15[17]
#
# Step C: Caller of 0x811E83A8 is 0x811B0A90 (inside 0x811B0670)!
#   Look at 0x811B09E4..0x811B0A8C (what 0x811B0670 puts into caller_B15[6..20]):
#     caller_B15[6]  <- A29 <- B15[64] <- A21 <- LD_Init_A15[11] <- 0x811E5DD0: B20 <- *+A11[17]
#     caller_B15[7]  <- A28 <- B15[66] <- A23 <- LD_Init_A15[13] <- 0x811E5DD4: B23 <- *+A11[18]
#     caller_B15[8]  <- A27 <- B15[67] <- A24 <- LD_Init_A15[14] <- 0x811E5DD2: B16 <- *+A11[19]
#     caller_B15[9]  <- A26 <- B15[68] <- A25 <- LD_Init_A15[15] <- 0x811E5D74: B3  <- *+A11[20]
#     caller_B15[12] <- A23 <- B15[69] <- A26 <- LD_Init_A15[16] <- 0x811E5D84: B4  <- *+A11[23]
#     caller_B15[15] <- A20 <- B15[65] <- A22 <- LD_Init_A15[12] <- 0x811E5DD8: B24 <- *+A11[26]
#     caller_B15[16] <- A19 <- B15[70] <- A27 <- LD_Init_A15[17] <- 0x811E5D58: B3  <- CONST 1!!
#     caller_B15[17] <- A18 <- B15[71] <- A28 <- LD_Init_A15[18] <- 0x811E5D60: B4  <- CONST 2!!
#     caller_B15[18] <- A17 <- B15[72] <- A29 <- LD_Init_A15[19] <- 0x811E5D76: A3  <- CONST 1!!
#     caller_B15[19] <- A16 <- B15[73] <- A30 <- LD_Init_A15[20] <- 0x811E5DA0: A4  <- CONST 1!!
#     caller_B15[20] <- (let's verify 0x811B0A30..0x811B0A90!)

# Let's print 0x811B0A20..0x811B0A94 and also dump the caller of 0x811E5C8C!
def get_dis(start, end):
    out = []
    started = False
    with open(DIS_PATH, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            s = line.lstrip()
            if len(s)>=8 and all(c in "0123456789abcdef" for c in s[:8]) and (len(s)==8 or s[8] in " \t"):
                a = int(s[:8], 16)
                if start <= a < end:
                    started = True
                    out.append(line.rstrip())
                elif started and a >= end: break
    return out

print("\n=== 0x811B0A20..0x811B0A98 (args 19..21 to 0x811E83A8) ===")
for ln in get_dis(0x811B0A20, 0x811B0A98):
    print(" ", ln)

# Find caller address from refs.tsv and print its context!
callers = []
with open(REFS_PATH) as f:
    for line in f:
        p = line.rstrip().split("\t")
        if len(p)>=2 and p[1].upper() == "811E5C8C":
            callers.append(int(p[0], 16))
for c in callers:
    print(f"\n=== Caller of 0x811E5C8C around 0x{c:08X} ===")
    for ln in get_dis(c - 0x60, c + 0x20):
        print(" ", ln)
