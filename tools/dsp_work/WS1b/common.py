import sys, struct, re, collections, bisect
ROOT = r"D:\FF3.5 firmware mods\_github_staging\IPMA\dsp_re"
sys.path.insert(0, ROOT)
from dsp_mem import DSPImage
img = DSPImage(apply_cinit=True)
raw = DSPImage(apply_cinit=False)
def load_refs():
    refs=[]
    for line in open(ROOT+r"\refs.tsv",encoding="utf-8").read().splitlines()[1:]:
        p=line.split("\t")
        refs.append((int(p[0],16),int(p[1],16),p[2],p[3] if len(p)>3 else ""))
    return refs
def hd(a,n,width=16):
    out=[]
    for o in range(0,n,width):
        ws=[]
        for k in range(0,width,4):
            v=img.u32(a+o+k)
            ws.append("%08X"%v if v is not None else "????????")
        out.append("%08X: %s"%(a+o," ".join(ws)))
    return "\n".join(out)
