import collections
import re
import struct
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from dsp_mem import DSPImage
START,END=0x10804A00,0x10807800
LINE=re.compile(r'^([0-9a-f]{8})\s+(.*)$')
lines=[]
byaddr={}
for line in (ROOT/'dsp_full.dis').read_text(encoding='latin-1').splitlines():
    m=LINE.match(line)
    if m:
        a=int(m.group(1),16)
        if START<=a<END:
            lines.append(line)
            byaddr[a]=line
(ROOT/'work/WS1/l2.dis').write_text('\n'.join(lines)+'\n')
refs=collections.defaultdict(list)
for line in (ROOT/'refs.tsv').read_text().splitlines()[1:]:
    p=line.split('\t')
    if len(p)<3: continue
    insn,t=int(p[0],16),int(p[1],16)
    if START<=t<END:
        refs[t].append((insn,p[2]))
img=DSPImage(apply_cinit=True)
CODE={0,4,5,7,8,9,10,13,14}
for s in img.sections:
    if s['idx'] in CODE: continue
    for a in range((s['addr']+3)&~3,s['end']&~3,4):
        v=img.u32(a)
        if v is not None and START<=v<END:
            refs[v].append((a,'DATA'))
for a,n,d in img.cinit_records:
    for off in range(0,n//4*4,4):
        v=struct.unpack_from('<I',d,off)[0]
        if START<=v<END:
            refs[v].append((a+off,'DATA'))
out=[]
for t in sorted(refs):
    out.append(f'{t:08X} '+', '.join(f'{a:08X}:{k}' for a,k in refs[t]))
(ROOT/'work/WS1/l2_refs.txt').write_text('\n'.join(out)+'\n')
print(f'{len(lines)} dis lines; {len(refs)} referenced addresses')
print('\n'.join(out))
