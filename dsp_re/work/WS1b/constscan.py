"""Heuristic constant propagation over dsp_full.dis: every value a register can statically take via
MVK/MVKH/MVKL/MVKLH/ZERO/SET/CLR/SHL/SHRU/ADDK/ADD imm/SUB imm/ADDA*/MV chains. Writes consts.tsv (insn, reg, value, how)."""
from common import *
LINE = re.compile(r"^([0-9a-f]{8})\s+([0-9a-f]{4,8})\s+(\|\|)?\s*(\[[ !AB0-9]+\])?\s*([A-Z0-9]+)(\.[A-Z0-9]+)?\s*(.*)$")
REG=re.compile(r"^[AB]\d+$")
def num(s):
    try: return int(s,0)&0xFFFFFFFF
    except: return None
st={}   # reg -> value
out=[]
mvkh_all=[]
def setr(addr,reg,val,how):
    st[reg]=val&0xFFFFFFFF
    out.append((addr,reg,val&0xFFFFFFFF,how))
for line in open(ROOT+r"\dsp_full.dis",encoding="latin-1"):
    m=LINE.match(line.rstrip("\n"))
    if not m: continue
    addr=int(m.group(1),16); mn=m.group(5); ops=[o.strip() for o in m.group(7).split(",")] if m.group(7) else []
    if mn in (".fphead",".word",".short","NOP"): continue
    dst=ops[-1] if ops else None
    try:
        if mn in ("MVK","MVKL") and len(ops)==2 and REG.match(ops[1]):
            v=num(ops[0])
            if v is not None: setr(addr,ops[1],v,mn); continue
        if mn=="MVKH" and len(ops)==2 and REG.match(ops[1]):
            v=num(ops[0]); 
            mvkh_all.append((addr,ops[1],v))
            lo=st.get(ops[1])
            setr(addr,ops[1],(v&0xFFFF0000)|((lo or 0)&0xFFFF),"MVKH" if lo is not None else "MVKH?lo"); continue
        if mn=="MVKLH" and len(ops)==2 and REG.match(ops[1]):
            v=num(ops[0]); lo=st.get(ops[1])
            mvkh_all.append((addr,ops[1],(v<<16)&0xFFFFFFFF))
            setr(addr,ops[1],((v&0xFFFF)<<16)|((lo or 0)&0xFFFF),"MVKLH" if lo is not None else "MVKLH?lo"); continue
        if mn=="ZERO" and REG.match(dst or ""):
            setr(addr,dst,0,"ZERO"); continue
        if mn in ("SET","CLR") and len(ops)==4 and ops[0] in st and REG.match(ops[3]):
            a=num(ops[1]); b=num(ops[2])
            if a is not None and b is not None and a<=b<32:
                mask=((1<<(b-a+1))-1)<<a
                v=st[ops[0]]|mask if mn=="SET" else st[ops[0]]&~mask
                setr(addr,ops[3],v,mn); continue
        if mn in ("SHL","SHRU") and len(ops)==3 and ops[0] in st and REG.match(ops[2]):
            k=num(ops[1])
            if k is not None and k<32:
                v=(st[ops[0]]<<k) if mn=="SHL" else (st[ops[0]]>>k)
                setr(addr,ops[2],v,mn); continue
        if mn=="ADDK" and len(ops)==2 and ops[1] in st:
            k=num(ops[0])
            if k is not None: setr(addr,ops[1],st[ops[1]]+k,"ADDK"); continue
        if mn in ("ADD","SUB","ADDAB","ADDAH","ADDAW","ADDAD","SUBAB","SUBAH","SUBAW","OR","AND","XOR") and len(ops)==3 and REG.match(ops[2]):
            a,b=ops[0],ops[1]
            va=st.get(a) if REG.match(a) else num(a)
            vb=st.get(b) if REG.match(b) else num(b)
            if va is not None and vb is not None and (REG.match(a) or REG.match(b)):
                sc={"ADDAH":2,"ADDAW":4,"ADDAD":8,"SUBAH":2,"SUBAW":4}.get(mn,1)
                if mn.startswith("ADDA"): v=va+vb*sc
                elif mn.startswith("SUBA"): v=va-vb*sc
                elif mn=="ADD": v=va+vb
                elif mn=="SUB": v=va-vb
                elif mn=="OR": v=va|vb
                elif mn=="AND": v=va&vb
                else: v=va^vb
                setr(addr,ops[2],v,mn); continue
        if mn=="MV" and len(ops)==2 and ops[0] in st and REG.match(ops[1]):
            st[ops[1]]=st[ops[0]]; continue   # propagate silently
    except Exception as e:
        pass
    # kill destination(s)
    if mn in ("STW","STH","STB","STDW","STNW","STNDW","B","BNOP","CALLP","CMPEQ","CMPGT","CMPLT","CMPGTU","CMPLTU") and mn.startswith(("ST","B","CALLP")):
        if mn=="CALLP":
            for r in ("A0","A1","A2","A3","A4","A5","A6","A7","A8","A9","B0","B1","B2","B3","B4","B5","B6","B7","B8","B9",
                      "A16","A17","A18","A19","A20","A21","A22","A23","A24","A25","A26","A27","A28","A29","A30","A31",
                      "B16","B17","B18","B19","B20","B21","B22","B23","B24","B25","B26","B27","B28","B29","B30","B31"):
                st.pop(r,None)
        continue
    if dst:
        for r in dst.split(":"):
            st.pop(r,None)
        # post/pre-modified base registers in memory operands
        for o in ops:
            mm=re.search(r"\*[+-]{0,2}([AB]\d+)(\+\+|--)|\*(\+\+|--)([AB]\d+)",o)
            if mm: st.pop(mm.group(1) or mm.group(4),None)
with open("consts.tsv","w") as f:
    for a,r,v,h in out: f.write(f"{a:08X}\t{r}\t{v:08X}\t{h}\n")
with open("mvkh_all.tsv","w") as f:
    for a,r,v in mvkh_all: f.write(f"{a:08X}\t{r}\t{v:08X}\n")
print(len(out),"const events;",len(mvkh_all),"MVKH/MVKLH")
