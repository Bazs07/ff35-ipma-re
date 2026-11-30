import collections
import struct
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from dsp_mem import DSPImage
img=DSPImage(apply_cinit=True)
CODE={0,4,5,7,8,9,10,13,14}
ranges=[(s['addr'],s['end']) for s in img.sections if s['idx'] not in CODE]
ranges += [(a,a+n) for a,n,d in img.cinit_records]
words=[]
for lo,hi in ranges:
    for a in range((lo+3)&~3,hi&~3,4):
        v=img.u32(a)
        if v is not None and 0xABC0<=v<=0xABCF:
            words.append((a,v))
lines=[]
for a,v in words:
    if a>=0x81200000: continue
    lines.append(f'TAG {a:08X}={v:08X}')
    base=a-8
    lines.append(' '.join(f'{p:08X}:{img.u32(p):08X}' for p in range(base,base+0x50,4)))
lines.append('COUNTS '+repr(collections.Counter(v for a,v in words if a<0x81200000)))
for name in (0x8110F959,0x8110F96A):
    lines.append(f'NAME {name:08X} {img.cstr(name)} refs='+','.join(f'{x:08X}' for x in img.find_u32_refs(name)))
for a,n in [(0x10807CAC,0x60),(0x800000F0,0x70),(0x81220820,0x450),(0x81220C70,0xF4),(0x80A57EE8,0x50)]:
    lines.append(f'DUMP {a:08X}')
    for p in range(a,a+n,16):
        b=img.read_bytes(p,min(16,a+n-p))
        vals=' '.join(f'{struct.unpack_from("<I",b,i)[0]:08X}' for i in range(0,len(b)//4*4,4))
        lines.append(f'{p:08X}: {vals}')
(Path(__file__).parent/'bios_objects.txt').write_text('\n'.join(lines)+'\n')
print(f'{len(words)} tags; {len(lines)} lines')
