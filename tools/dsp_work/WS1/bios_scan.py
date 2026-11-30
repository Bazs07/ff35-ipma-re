import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dsp_mem import DSPImage

img = DSPImage(apply_cinit=True)
OUT = Path(__file__).resolve().parent

names = [
    0x8110E1AA,0x8110E1B2,0x8110E1BB,0x8110E1C9,0x8110E1D6,0x8110E1E2,
    0x8110E1EE,0x8110E204,0x8110E219,0x8110E222,0x8110E22A,0x8110E237,0x8110E243,
    0x8110D9D2,0x8110D9E0,0x8110D9E9,0x8110D9F6,0x8110D9FE,0x8110DA13,0x8110DA29,0x8110DA35,
    0x8110E190,0x8110E197,0x8110E19E,0x8110E1A4,0x81109F91,0x8110F043,0x811101F8,
]

def dump(a,n):
    out = [f'DUMP {a:08X}-{a+n:08X}']
    for p in range(a,a+n,16):
        b = img.read_bytes(p,min(16,a+n-p))
        vals = ' '.join(f'{struct.unpack_from("<I",b,i)[0]:08X}' for i in range(0,len(b)//4*4,4))
        out.append(f'{p:08X}: {b.hex(" "):<47} | {vals}')
    return out

lines=[]
for a in names:
    hits=img.find_u32_refs(a)
    lines.append(f'NAME {a:08X} {img.cstr(a)} PTRS '+', '.join(f'{x:08X}' for x in hits))
    for h in hits:
        lines += dump(h & ~0xF,0x40)
for a,n in [(0x8110E180,0xD0),(0x8110D9B0,0xC0),(0x80A56F00,0x200),(0x80A57000,0x200),(0x80A57800,0x200),(0x80A57E00,0x200),(0x80A6A000,0x4A0)]:
    lines += dump(a,n)
(OUT/'bios_scan.txt').write_text('\n'.join(lines)+'\n')
print(f'wrote {OUT/"bios_scan.txt"} ({len(lines)} lines)')
