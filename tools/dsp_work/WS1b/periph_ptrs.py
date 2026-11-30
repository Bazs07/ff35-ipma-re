from common import *
CODE={0,4,5,7,8,9,10,13,14}
rng=[(s['addr'],s['end'],'sec%d'%s['idx']) for s in img.sections if s['idx'] not in CODE]
rng+=[(a,a+n,'cinit') for a,n,d in img.cinit_records]
seen=set()
for a0,a1,name in sorted(rng):
    for a in range((a0+3)&~3,a1&~3,4):
        if a in seen: continue
        seen.add(a)
        v=img.u32(a)
        if 0x01800000<=v<0x01850000 or 0x01C00000<=v<0x01C10800 or 0x01C70000<=v<0x01C74000:
            print(f"{a:08X} ({name}) -> {v:08X}")
