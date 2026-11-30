import sys
sys.path.insert(0, r"D:\FF3.5 firmware mods\_github_staging\IPMA\dsp_re")
from dsp_mem import DSPImage
img = DSPImage(apply_cinit=True)
addr = int(sys.argv[1], 16); n = int(sys.argv[2], 0)
b = img.read_bytes(addr, n)
for i in range(0, len(b), 4):
    w = int.from_bytes(b[i:i+4], "little")
    s = img.cstr(addr+i, 48) if 0x81000000 <= addr+i < 0x81110207 or 0x80000000 <= addr+i < 0x81000000 else None
    print(f"{addr+i:08X}: {w:08X}" + (f'  "{s}"' if s else ""))
