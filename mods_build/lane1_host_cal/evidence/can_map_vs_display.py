import sys,glob,collections,os
MAP=[0,5,7,10,15,20,25,30,35,40,45,50,55,60,65,70,75,80,85,90,95,100,105,110,115,120,130,140,150,160]
pairs=collections.Counter(); codes=collections.Counter(); b2s=collections.Counter()
files=sorted(glob.glob(sys.argv[1]+'/Can_bus_logger_*'))
for f in files:
    if os.path.isdir(f): continue
    code=None
    for line in open(f,errors='ignore'):
        p=line.split('\t')
        if len(p)<3 or not p[0].startswith('6/14'): continue
        if p[1]=='17E':
            b=bytes.fromhex(p[2].replace(' ',''))
            code=(b[6]>>2)&0x1F; codes[(b[5],b[6])]+=1
        elif p[1]=='1B5' and code is not None:
            b=bytes.fromhex(p[2].replace(' ',''))
            mv = MAP[code] if code<30 else 'FF'
            pairs[(mv,b[6])]+=1; b2s[b[2]&7]+=1
print('files',len(files)); print('status b2[2:0]',dict(b2s))
print('top 17E b5/b6', codes.most_common(25))
for (mv,v),n in sorted(pairs.items(), key=lambda x:(str(x[0][0]),x[0][1])): print('map',mv,'disp',v if v<0xFB else hex(v),n)
