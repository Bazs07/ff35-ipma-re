from common import *
refs=load_refs()
starts=set(t for i,t,k,n in refs if k=='CALL')
# code pointers in data and K refs into code
for i,t,k,n in refs:
    if k=='K' and (0x81110220<=t<0x81201040 or 0x81217A80<=t<0x81220820 or 0x10804A00<=t<0x10807800): starts.add(t)
CODE={0,4,5,7,8,9,10,13,14}
rng=[(s['addr'],s['end']) for s in img.sections if s['idx'] not in CODE]+[(a,a+n) for a,n,d in img.cinit_records]
dptr=collections.defaultdict(list)
for a0,a1 in rng:
    for a in range((a0+3)&~3,a1&~3,4):
        v=img.u32(a)
        if 0x81110220<=v<0x81201040 or 0x81217A80<=v<0x81220820 or 0x10804A00<=v<0x10807800:
            starts.add(v); dptr[v].append(a)
ss=sorted(starts)
def fstart(a):
    i=bisect.bisect_right(ss,a)-1
    return ss[i]
callers=collections.defaultdict(list)
for i,t,k,n in refs:
    if k in('CALL','B','K'): callers[t].append((i,k))
if __name__=="__main__":
    depth=int(sys.argv[2]) if len(sys.argv)>2 else 2
    def show(a,d,ind):
        f=fstart(a)
        cs=[(i,k) for i,k in callers.get(f,[]) if not (k=='B' and fstart(i)==f)]
        print(f"{ind}{a:08X} in func {f:08X}: callers "+", ".join(f"{i:08X}:{k}" for i,k in cs[:12])+(" ..." if len(cs)>12 else "")+("  dataptr@"+",".join("%08X"%x for x in dptr[f][:4]) if dptr.get(f) else ""))
        if d>0:
            for i,k in cs[:6]:
                show(i,d-1,ind+"  ")
    show(int(sys.argv[1],16),depth,"")
