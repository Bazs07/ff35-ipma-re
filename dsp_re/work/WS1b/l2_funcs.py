from common import *
refs=load_refs()
LO,HI=0x10804A00,0x10807800
inref=collections.defaultdict(list)
for i,t,k,n in refs:
    if LO<=t<HI and not (LO<=i<HI and k=='B'):
        inref[t].append((i,k))
CODE={0,4,5,7,8,9,10,13,14}
rng=[(s['addr'],s['end']) for s in img.sections if s['idx'] not in CODE]+[(a,a+n) for a,n,d in img.cinit_records]
seen=set()
for a0,a1 in rng:
    for a in range((a0+3)&~3,a1&~3,4):
        if a in seen: continue
        seen.add(a)
        v=img.u32(a)
        if LO<=v<HI: inref[v].append((a,'DATA'))
for t in sorted(inref):
    print(f"{t:08X}: "+", ".join(f"{i:08X}:{k}" for i,k in inref[t][:14])+(f" ... (+{len(inref[t])-14})" if len(inref[t])>14 else ""))
print(len(inref))
