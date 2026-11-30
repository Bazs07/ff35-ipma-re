import re, sys
from pathlib import Path
root = Path(__file__).resolve().parents[2]
repo = root.parent
if sys.argv[1] == 'dis':
    params = [tuple(int(v,16) for v in s.split('-')) for s in sys.argv[2:] if not s.startswith('@')]
    filt = next((s[1:] for s in sys.argv[2:] if s.startswith('@')), None)
    with (root/'dsp_full.dis').open() as f:
        for line in f:
            try: addr = int(line[:8],16)
            except ValueError: continue
            if any(a <= addr <= b for a,b in params) and (not filt or re.search(filt,line,re.I)):
                print(line,end='')
if sys.argv[1] in ('mem','ci','ptr','mon'):
    sys.path.insert(0,str(root))
    from dsp_mem import DSPImage
    import struct
    d = DSPImage()
    if sys.argv[1] == 'mem':
        for region in sys.argv[2:]:
            a,b = (int(v,16) for v in region.split('-'))
            for p in range(a,b,16):
                x=d.read_bytes(p,min(16,b-p))
                print(f'{p:08X} {x.hex(" "):47} {x.decode("ascii", "replace")}')
    elif sys.argv[1] == 'ci':
        c=0x81201040
        queries = [int(s,16) for s in sys.argv[2:]]
        for a,n,bb in d.cinit_records:
            if any(a <= q < a+n for q in queries):
                print(f'.cinit hdr=0x{c:08x} dest=0x{a:08x} len=0x{n:x}')
                for q in queries:
                    if a <= q < a+n:
                        print(f'  {q:08x} data=0x{c+8+q-a:08x}',bb[q-a:q-a+16].hex(' '))
            c+=8+((n+7)&~7)
    elif sys.argv[1] == 'mon':
        for i in range(46):
            a=0x81104d40+i*48
            vals=[d.u32(a+4*j) for j in range(12)]
            print(f'{i:2} {a:08x} {d.cstr(vals[0]):20}', ' '.join(f'{v:08x}' for v in vals[1:]))
    else:
        for q in sys.argv[2:]:
            v=int(q,16)
            print(q, [hex(a) for a in d.find_str(struct.pack('<I',v))[:36]])
