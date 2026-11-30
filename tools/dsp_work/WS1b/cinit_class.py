from common import *
refs=load_refs()
recs=sorted((a,n) for a,n,d in img.cinit_records)
gap=0x100
out=[]
for a,n in recs:
    if out and a-out[-1][1]<=gap:
        out[-1][1]=max(out[-1][1],a+n); out[-1][2]+=1; out[-1][3]+=n
    else: out.append([a,a+n,1,n])
kl=sorted((t,i) for i,t,k,nn in refs if k=='K' or k.startswith('DP'))
kt=[x[0] for x in kl]
for lo,hi,c,b in out:
    code=const=data=strp=0
    for a in range((lo+3)&~3,hi&~3,4):
        v=img.u32(a)
        if 0x81110220<=v<0x81221200 or 0x10804A00<=v<0x10807800: code+=1
        elif 0x81000000<=v<0x81110207:
            const+=1
            if img.cstr(v,40) and len(img.cstr(v,40))>=3: strp+=1
        elif 0x80000000<=v<0x81000000 or 0x10800000<=v<0x10820000: data+=1
    i0=bisect.bisect_left(kt,lo); i1=bisect.bisect_left(kt,hi)
    users=sorted(set(kl[j][1]&0xFFFFF000 for j in range(i0,i1)))
    us=",".join("%05X"%(u>>12) for u in users[:8])+("…" if len(users)>8 else "")
    print(f"{lo:08X}-{hi:08X} span={hi-lo:5X} recs={c:3d} bytes={b:5d} codeptr={code:3d} constptr={const:3d}(str {strp}) dataptr={data:3d} refs={i1-i0:4d} users[{us}]")
