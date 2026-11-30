from common import *
recs=sorted((a,n) for a,n,d in img.cinit_records)
gap=int(sys.argv[1],16) if len(sys.argv)>1 else 0
out=[]
for a,n in recs:
    if out and a-out[-1][1]<=gap:
        out[-1][1]=max(out[-1][1],a+n); out[-1][2]+=1; out[-1][3]+=n
    else: out.append([a,a+n,1,n])
for lo,hi,c,b in out:
    print(f"{lo:08X}-{hi:08X} span={hi-lo:6X} recs={c:4d} bytes={b}")
print(len(out))
