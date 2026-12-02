# Usage: python can_map_display_runs.py "<CAN logs dir>"  (HS1 = 6/14; timestamps in ms)
import sys,glob,os
MAP=[0,5,7,10,15,20,25,30,35,40,45,50,55,60,65,70,75,80,85,90,95,100,105,110,115,120,130,140,150,160]
for f in sorted(glob.glob(sys.argv[1]+'/Can_bus_logger_*')):
    if os.path.isdir(f): continue
    code=None; run=None; spd=None
    out=[]
    for line in open(f,errors='ignore'):
        p=line.split('\t')
        if len(p)<5 or not p[0].startswith('6/14'): continue
        try: t=float(p[4])
        except: continue
        if p[1]=='17E':
            b=bytes.fromhex(p[2].replace(' ','')); code=(b[6]>>2)&0x1F
        elif p[1]=='1B5' and code is not None:
            b=bytes.fromhex(p[2].replace(' ',''))
            mv=MAP[code] if code<30 else 255
            key=(mv,b[6])
            if run and run[0]==key: run[2]=t
            else:
                if run: out.append(run)
                run=[key,t,t]
    if run: out.append(run)
    for (mv,d),t0,t1 in out:
        if t1-t0>=3000 and mv in (30,40,50,60,70) and d!=mv:
            print(os.path.basename(f)[:30], 'map',mv,'disp',d if d<0xFB else hex(d), f'{t0:.1f}-{t1:.1f} ({(t1-t0)/1000:.1f} s; timestamps ms)')
