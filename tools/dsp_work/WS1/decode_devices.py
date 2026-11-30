import struct
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from dsp_mem import DSPImage
img=DSPImage(apply_cinit=True)
lines=[]
def dump(a,n):
    lines.append(f'DUMP {a:08X}-{a+n:08X}')
    for p in range(a,a+n,16):
        b=img.read_bytes(p,min(16,a+n-p))
        vals=' '.join(f'{struct.unpack_from("<I",b,i)[0]:08X}' for i in range(0,len(b)//4*4,4))
        lines.append(f'{p:08X}: {vals}')
for obj in (0x80000040,0x80000064,0x80000088,0x800000AC):
    dump(obj,0x24)
    fx=img.u32(obj+0x10); par=img.u32(obj+0x18); inst=img.u32(obj+0x20)
    lines.append(f'DEV {obj:08X} {img.cstr(img.u32(obj+0x0c))} fxns={fx:08X} params={par:08X} instance={inst:08X}')
    dump(fx,0x20)
    if par: dump(par,0x40)
    dump(inst,0x40)
for a in (0x80A56430,0x80A56DEC,0x80A56DF0,0x80A56DF4,0x80A56DF8,0x80A551C0,0x80A551C4):
    dump(a,0x40)
(Path(__file__).parent/'devices.txt').write_text('\n'.join(lines)+'\n')
print('\n'.join(lines))
