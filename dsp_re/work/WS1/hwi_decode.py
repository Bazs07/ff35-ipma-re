import struct
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from dsp_mem import DSPImage
img=DSPImage(apply_cinit=True)
lines=[]
for i in range(16):
    a=0x80A571A8+i*16
    vals=[img.u32(a+j) for j in (0,4,8,12)]
    lines.append(f'{i:2d} table={a:08X} fxn={vals[0]:08X} arg0={vals[1]:08X} arg1={vals[2]:08X} extra={vals[3]:08X}')
for a,n in [(0x80A571A8,0x100),(0x80A572A0,0x20),(0x80A578E0,0x20),(0x80F2B6C8,0x38)]:
    lines.append(f'DUMP {a:08X}')
    for p in range(a,a+n,16):
        lines.append(f'{p:08X}: '+' '.join(f'{img.u32(p+j):08X}' for j in (0,4,8,12)))
(Path(__file__).parent/'hwi.txt').write_text('\n'.join(lines)+'\n')
print('\n'.join(lines))
