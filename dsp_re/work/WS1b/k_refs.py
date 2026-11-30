import sys, collections
sys.path.insert(0, r"D:\FF3.5 firmware mods\_github_staging\IPMA\dsp_re")
refs=[]
for line in open(r"..\..\refs.tsv",encoding="utf-8").read().splitlines()[1:]:
    p=line.split("\t")
    refs.append((int(p[0],16),int(p[1],16),p[2],p[3] if len(p)>3 else ""))
c=collections.Counter()
first={}
for i,t,k,n in refs:
    if k=="K" or k.startswith("DP"):
        c[t]+=1; first.setdefault(t,(i,k))
lo,hi=int(sys.argv[1],16),int(sys.argv[2],16)
for t in sorted(c):
    if lo<=t<hi:
        print(f"{t:08X} x{c[t]:<4d} first={first[t][0]:08X} {first[t][1]}")
