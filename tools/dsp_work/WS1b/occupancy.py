from common import *
refs=load_refs()
anch=collections.defaultdict(set)   # addr -> sources
for i,t,k,n in refs:
    if (k=='K' or k.startswith('DP')) and 0x80000000<=t<0x82000000:
        anch[t].add('K' if k=='K' else 'DP')
CODE={0,4,5,7,8,9,10,13,14}
rng=[(s['addr'],s['end'],'sec%d'%s['idx']) for s in img.sections if s['idx'] not in CODE and s['idx']!=15]
rng+=[(a,a+n,'cinit') for a,n,d in img.cinit_records]
for a0,a1,name in rng:
    for a in range((a0+3)&~3,a1&~3,4):
        v=img.u32(a)
        if 0x80000000<=v<0x82000000:
            anch[v].add('P')
for a,n,d in img.cinit_records:
    anch[a].add('C'); anch[a+n-1].add('C')
for s in img.sections:
    if 0x80000000<=s['addr']<0x81000000:
        anch[s['addr']].add('S'); anch[s['end']-1].add('S')
gap=int(sys.argv[1],16) if len(sys.argv)>1 else 0x1000
lo=int(sys.argv[2],16) if len(sys.argv)>2 else 0x80000000
hi=int(sys.argv[3],16) if len(sys.argv)>3 else 0x81000000
ks=sorted(a for a in anch if lo<=a<hi)
cl=[]
for a in ks:
    if cl and a-cl[-1][1]<=gap:
        cl[-1][1]=a; cl[-1][2]+=1; cl[-1][3]|=anch[a]
    else: cl.append([a,a,1,set(anch[a])])
prev=None
for a,b,c,s in cl:
    g = "" if prev is None else f" gap_before={a-prev:X}"
    print(f"{a:08X}..{b:08X} span={b-a:7X} anchors={c:5d} src={''.join(sorted(s))}{g}")
    prev=b
