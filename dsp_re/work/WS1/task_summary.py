import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from dsp_mem import DSPImage
img=DSPImage(apply_cinit=True)
lines=['obj name pri mask sp stack size seg frame+08 frame+10 frame+50 frame+54 refs_to_frame50']
for base in range(0x80F2A8F8,0x80F2AD79,0x60):
    name=img.cstr(img.u32(base+0x50))
    pri=img.u32(base+0x28); mask=img.u32(base+0x2c); sp=img.u32(base+0x30)
    stack=img.u32(base+0x44); size=img.u32(base+0x48); seg=img.u32(base+0x4c)
    f8=img.u32(sp+0xc); f10=img.u32(sp+0x14); f50=img.u32(sp+0x54); f54=img.u32(sp+0x58)
    refs=img.find_u32_refs(f50) if f50 else []
    hx=lambda v: 'None' if v is None else f'{v:08X}'
    lines.append(f'{base:08X} {name} {pri} {hx(mask)} {hx(sp)} {hx(stack)} {hx(size)} {hx(seg)} {hx(f8)} {hx(f10)} {hx(f50)} {hx(f54)} '+','.join(f'{x:08X}' for x in refs))
    lines.append('FRAME '+' '.join(hx(img.u32(sp+4+i)) for i in range(0,0x60,4)))
(Path(__file__).parent/'task_summary.txt').write_text('\n'.join(lines)+'\n')
print('\n'.join(lines))
