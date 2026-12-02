import sys,glob,os,collections
seqs=collections.Counter(); lcd=collections.defaultdict(list)
for f in sorted(glob.glob(sys.argv[1]+'/Can_bus_logger_*')):
    if os.path.isdir(f): continue
    prev=None; seg=None; segs=[]
    for line in open(f,errors='ignore'):
        p=line.split('\t')
        if len(p)<5 or not p[0].startswith('6/14') or p[1]!='1B5': continue
        t=float(p[4]); b=bytes.fromhex(p[2].replace(' ',''))
        v=b[6]; lc=(b[5]>>5)&3
        if seg and seg[0]==v:
            if seg[-1][0]!=lc: seg.append([lc,t,t])
            else: seg[-1][2]=t
        else:
            if seg: segs.append(seg)
            seg=[v,[lc,t,t]]
    if seg: segs.append(seg)
    for s in segs[1:-1]:
        v=s[0]; seqs[(v if v<0xFB else hex(v), tuple(x[0] for x in s[1:]))]+=1
        for x in s[1:]: lcd[(v if v<0xFB else hex(v),x[0])].append(x[2]-x[1])
for k,n in seqs.most_common(25): print(n,k)
print()
for k in sorted(lcd, key=str):
    L=sorted(lcd[k]); print(k, 'n',len(L),'median %.0f ms'%L[len(L)//2], 'max %.0f'%L[-1])
