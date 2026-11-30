M = 0xFFFFFFFF
def u32(x): return x & M
# params struct at 0x80000BAC (post-cinit)
p = [0,0,6,0,0,0,0,0,0x32,4,0x320,0x3E8,0,0x2F0,0,0x1E0,0x32]
p0,p1,p2,p3,p4,p5,p6,p7,p8,p9,p10,p11,p12,p13,p14,p15,p16 = p
def EXTU(src, a, b):
    # C64x EXTU src,csta,cstb: dst = (src >> ((b-a)&31)) & ((1<<(32-b))-1)  [field MSB=31-a, LSB=b-a]
    sh = (b - a) & 31
    return (src >> sh) & ((1 << (32 - b)) - 1) & M
def SET(src, a, b):  # set bits a..b
    return u32(src | (((1 << (b - a + 1)) - 1) << a))
def SHL(x, n): return u32(x << n)
def CMPLTU(c, r): return 1 if (r & M) < (c & M) else 0   # printed CMPLTU cst,reg -> reg < cst
def CMPGTU(r, c): return 1 if (r & M) > (c & M) else 0   # printed CMPGTU reg,cst? careful
# note: printed "CMPGTU.L2 B8,B6,B1" both regs: dst = (B8 > B6)? printed order (src2,src1,dst)-> src1=B6? 
# From assembler test: source CMPLTU B0,0x7,B7 prints as CMPGTU 0x7,B0,B7 => printed (cst,reg,dst) means reg<cst... 
# => printed "CMPGTU B8,B6,B1" (both reg) means src1=B6? no: printed order is (src2,src1,dst) => B1 = (B6 > B8)
# We'll compute both ways where ambiguous.

# --- SYN_MODE (+0x08), value in B1 at 0x811d1bb8 ---
B2 = u32(p1 + p1)                      # 0x811d1b20 ADD B1,B1,B2
B7 = u32(p3 | B2)                      # 0x811d1b28
A0 = 1 if p3 == 1 else 0               # CMPEQ 1,B9
B6 = SHL(B7, 3)                        # 0x811d1b34
A1 = 1 if p2 == 7 else 0               # CMPEQ 7,B0
B7 = u32(p2 | B6)                      # 0x811d1b40
B6 = p15                               # 0x811d1b44 LDW B11[15]
A0 = A0 & A1                           # 0x811d1b48
B7 = SHL(B7, 2)                        # 0x811d1b4a
B1 = u32(p1 | p0)                      # 0x811d1b50
B5 = u32(p4 | B7)                      # 0x811d1b54
B7 = CMPLTU(7, p2)                     # 0x811d1b58 printed CMPLTU 0x7,B0 -> B0<7
B1 = u32(B7 | B1)                      # 0x811d1b60
B7 = CMPLTU(1, p3)                     # 0x811d1b64
B5 = SHL(B5, 3)                        # 0x811d1b68
B1 = u32(B7 | B1)                      # 0x811d1b6c
B7 = CMPLTU(1, p4)                     # 0x811d1b70
B4 = u32(p6 | B5)                      # 0x811d1b74
B1 = u32(B7 | B1)                      # 0x811d1b78
B7 = CMPLTU(1, B2)                     # 0x811d1b7c (B2=2*p1)
B4 = u32(B4 + B4)                      # 0x811d1b80
A2 = u32(B6 - 1)                       # 0x811d1b82
B0 = u32(B7 | B1)                      # 0x811d1b84
A5 = EXTU(A2, 17, 17)                  # 0x811d1b88
B7 = u32(B2 | B4)                      # 0x811d1b8c
B1 = CMPLTU(1, p6)                     # 0x811d1b90
B2 = SHL(B7, 2)                        # 0x811d1b92
B0 = u32(B1 | B0)                      # 0x811d1b94
B1 = CMPLTU(1, p7)                     # 0x811d1b98
B6 = u32(B1 | B0)                      # 0x811d1ba0
B1 = 1 if B6 > p16 else 0              # 0x811d1ba4 printed CMPGTU B8,B6 -> (B6>B8)
B0 = u32(p7 | B2)                      # 0x811d1ba8
B1 = SET(B0, 16, 17)                   # 0x811d1bac
B0 = u32(B1 | B6)                      # 0x811d1bb0
SYN_MODE = B1                          # stored at 0x811d1bb8

# --- HD_VD_WID (+0x0C), B0 at 0x811d1bec ---
B1 = SHL(p8, 16)                       # 0x811d1bd4
B0 = u32(p9 - 1)                       # 0x811d1bd6
B5 = SET(0, 16, 27)                    # 0x811d1bd0
B1 = EXTU(B0, 20, 20)                  # 0x811d1bd8  (clobbers B1)
B0 = u32(B5 + B1)                      # 0x811d1be0
B0 = EXTU(B0, 4, 4)                    # 0x811d1be4
B0 = u32(B0 | B1)                      # 0x811d1be8
HD_VD_WID = B0
# alt: if EXTU didn't clobber (i.e. HD_VD_WID=(p8<<16)|(p9-1)):
HD_VD_WID_alt = u32(SHL(p8,16) | (p9-1))

# --- PIX_LINES (+0x10), A3 at 0x811d1c0c ---
B0 = u32(p10 - 1)                      # 0x811d1bfa
B0 = EXTU(B0, 16, 16)                  # 0x811d1c00
A6 = SET(0, 16, 16)                    # 0x811d1b04
A3 = SHL(p11, 16)                      # 0x811d1c02
A3 = u32(A3 - A6)                      # 0x811d1c04
A3 = u32(A3 | B0)                      # 0x811d1c08
PIX_LINES = A3

# --- HORZ_INFO (+0x14), A4 at 0x811d1c2c ---
A4 = u32(p13 - 1)                      # 0x811d1c1a
A6 = EXTU(A4, 17, 1)                   # 0x811d1c20
A4 = EXTU(A4, 17, 17)                  # 0x811d1c24
A4 = u32(A6 | A4)                      # 0x811d1c28
HORZ_INFO = A4

# --- VERT_START (+0x18), A4 at 0x811d1c38 ---
A4 = p14
A4 = EXTU(A4, 17, 1)                   # 0x811d1c34
VERT_START = A4

# --- VERT_LINES (+0x1C), A5 at 0x811d1c40 ---
VERT_LINES = A5

# --- CULLING (+0x20) ---
B7 = u32(0x00ff | (0xffff0000))        # MVK 0x00ff + MVKH 0xffff0000
CULLING = B7

# --- HSIZE_OFF (+0x24), A3 at 0x811d1c50 ---
A3 = p13                               # 0x811d1c14
A4 = u32(A3 + A3)                      # 0x811d1c44
A3 = A4 if (A0 == 0) else A3           # [!A0] MV A4,A3 ; A0=(p3==1)&(p2==7)=0
HSIZE_OFF = A3

# --- SDOFST,SDR_ADDR,CLAMP,DCSUB,COLPTN,BLKCMP ---
SDOFST = 0; SDR_ADDR = 0
A0 = 16                                # MVK 16 at 0x811d1c6c
CLAMP = A0
DCSUB = 0; COLPTN = 0; BLKCMP = 0

# --- VDINT (+0x48), A0 at 0x811d1c8c ---
B1 = SHL(p16, 16)                      # 0x811d1c58
B7 = SET(0, 16, 30)                    # 0x811d1c64
B1 = u32(B7 + B1)                      # 0x811d1c6e
B1 = EXTU(B1, 1, 1)                    # 0x811d1c78
A0 = u32(A5 | B1)                      # 0x811d1c88
VDINT = A0

ALAW = 4                               # MVK 4 at 0x811d1c8a
REC656IF = 0
A1 = SET(0, 15, 15)                    # 0x811d1c9a
CCDCFG = A1
B1 = SET(0, 14, 14)                    # 0x811d1ca8
FMTCFG = B1
VP_OUT = 0                             # 0x811d1cb4

for name, val in [("SYN_MODE(+0x08)",SYN_MODE),("HD_VD_WID(+0x0C)",HD_VD_WID),("HD_VD_WID_alt",HD_VD_WID_alt),
                  ("PIX_LINES(+0x10)",PIX_LINES),("HORZ_INFO(+0x14)",HORZ_INFO),("VERT_START(+0x18)",VERT_START),
                  ("VERT_LINES(+0x1C)",VERT_LINES),("CULLING(+0x20)",CULLING),("HSIZE_OFF(+0x24)",HSIZE_OFF),
                  ("SDOFST(+0x28)",SDOFST),("SDR_ADDR(+0x2C)",SDR_ADDR),("CLAMP(+0x30)",CLAMP),
                  ("DCSUB(+0x34)",DCSUB),("COLPTN(+0x38)",COLPTN),("BLKCMP(+0x3C)",BLKCMP),
                  ("VDINT(+0x48)",VDINT),("ALAW(+0x4C)",ALAW),("REC656IF(+0x50)",REC656IF),
                  ("CCDCFG(+0x54)",CCDCFG),("FMTCFG(+0x58)",FMTCFG),("VP_OUT(+0x94)",VP_OUT)]:
    print(f"{name:18s} = 0x{val:08X}  ({val})")
print()
print("flag B6 at guard =", hex(B6), " B0@bb0 =", hex(B0), " A5(VERT_LINES) =", hex(A5), " A0(guard AND) =", A0)
print("frame size check: p13*p15*2 =", hex(p13*p15*2))
