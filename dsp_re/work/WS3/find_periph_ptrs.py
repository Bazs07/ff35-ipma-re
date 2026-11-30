import sys
sys.path.insert(0, r"D:\FF3.5 firmware mods\_github_staging\IPMA\dsp_re")
from dsp_mem import DSPImage

img = DSPImage(apply_cinit=True)
cands = [0x01C70000, 0x01C70400, 0x01C72400, 0x01C72600, 0x01C72780, 0x01C72784,
         0x01D01000, 0x01D02000, 0x01C20000, 0x01C20400, 0x01C20800, 0x01C67800,
         0x01C21000, 0x01C00000, 0x01C41000, 0x01800000, 0x01C21400]
for c in cands:
    hits = img.find_u32_refs(c)
    print(f"0x{c:08X}: {[f'{h:08X}' for h in hits]}")
