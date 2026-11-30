import struct
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from dsp_mem import DSPImage
img=DSPImage(apply_cinit=True)
sec10=img.sections[10]
recs=[]
pos=0
while pos+8<=len(sec10['data']):
    n,a=struct.unpack_from('<II',sec10['data'],pos)
    if not n: break
    src=sec10['addr']+pos+8
    recs.append((a,n,src,pos))
    pos += 8+((n+7)&~7)

def dump(a,n):
    out=[]
    for p in range(a,a+n,16):
        b=img.read_bytes(p,min(16,a+n-p))
        vals=' '.join(f'{struct.unpack_from("<I",b,i)[0]:08X}' for i in range(0,len(b)//4*4,4))
        out.append(f'{p:08X}: {vals}')
    return out

lines=[]
for a,n,src,pos in recs:
    if 0x80F2A800<=a<0x80F2B300 or 0x80A6A000<=a<0x80A6A4A0:
        lines.append(f'CREC dest={a:08X} size={n:X} src={src:08X}')
        lines+=dump(a,(n+15)&~15)
for base in range(0x80F2A8F8,0x80F2ADC9,0x60):
    name=img.cstr(img.u32(base+0x48))
    lines.append(f'TSK {base:08X} name={name} refs='+','.join(f'{x:08X}' for x in img.find_u32_refs(base)))
    lines+=dump(base,0x60)
lines.append('CINIT SOURCE MAP AROUND TASK CONFIG')
for a,n,src,pos in recs:
    if 0x81210F00<=src<0x81211E00:
        lines.append(f'src={src:08X} dest={a:08X} size={n:X}')
        lines+=dump(a,(n+15)&~15)
(Path(__file__).parent/'tsk_decode.txt').write_text('\n'.join(lines)+'\n')
print(len(lines))
