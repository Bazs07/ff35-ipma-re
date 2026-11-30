from common import *
# aligned u32 words in initialised data (non-code sections + cinit destinations) that look like DDR2/L2 pointers
CODE={0,4,5,7,8,9,10,13,14}
rng=[(s['addr'],s['end'],'sec%d'%s['idx']) for s in img.sections if s['idx'] not in CODE]
rng+=[(a,a+n,'cinit') for a,n,d in img.cinit_records]
lo=int(sys.argv[1],16); hi=int(sys.argv[2],16)
skip15 = len(sys.argv)>3
seen=set()
for a0,a1,name in sorted(rng):
    for a in range((a0+3)&~3,a1&~3,4):
        if a in seen: continue
        seen.add(a)
        v=img.u32(a)
        if lo<=v<hi:
            if skip15 and name=='sec15': continue
            print(f"{a:08X} ({name}) -> {v:08X}")
