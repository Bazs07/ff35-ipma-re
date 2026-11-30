"""Build cross-reference indexes from the dis6x listing (dsp_full.dis).

Outputs (same dir):
  refs.tsv     insn_addr  target  kind  note       (kind: K=MVK/MVKH 32-bit const, DP=B14-relative, CALL=B/CALLP target)
  strings.tsv  addr  string                        (printable C strings >= 4 chars in all non-code sections, post-.cinit image)
Usage: python xref.py
"""
import pathlib, re, struct
from dsp_mem import DSPImage

HERE = pathlib.Path(__file__).resolve().parent
DP = 0x80A569C0   # B14 set in c_int00 @0x81220580
img = DSPImage(apply_cinit=True)

LINE = re.compile(r"^([0-9a-f]{8})\s+([0-9a-f]{4,8})\s+(\|\|)?\s*(\[[ !AB0-9]+\])?\s*([A-Z0-9]+)(\.[A-Z0-9]+)?\s*(.*)$")
SCALE = {"LDW": 4, "STW": 4, "LDNW": 4, "STNW": 4, "LDH": 2, "LDHU": 2, "STH": 2, "LDB": 1, "LDBU": 1, "STB": 1,
         "LDDW": 8, "STDW": 8, "LDNDW": 8, "STNDW": 8}

def preview(a):
    s = img.cstr(a, 64)
    if s and len(s) >= 3:
        return '"' + s.replace("\t", " ").replace("\n", "\\n").replace("\r", "") + '"'
    v = img.u32(a)
    return f"[=0x{v:08X}]" if v is not None else ""

lo = {}
out = []
for line in open(HERE / "dsp_full.dis", encoding="latin-1"):
    m = LINE.match(line.rstrip("\n"))
    if not m:
        continue
    addr = int(m.group(1), 16)
    mn, ops = m.group(5), m.group(7)
    if mn in ("MVK", "MVKL"):
        mm = re.match(r"(0x[0-9a-f]+|-?\d+),([AB]\d+)", ops)
        if mm:
            lo[mm.group(2)] = (int(mm.group(1), 0) & 0xFFFF, addr)
    elif mn == "MVKH" or mn == "MVKLH":
        mm = re.match(r"(0x[0-9a-f]+|-?\d+),([AB]\d+)", ops)
        if mm:
            reg = mm.group(2); hi = int(mm.group(1), 0)
            if mn == "MVKLH":
                hi <<= 16
            if reg in lo and addr - lo[reg][1] < 0x100:
                val = (hi & 0xFFFF0000) | lo[reg][0]
                if 0x10800000 <= val < 0x10820000 or 0x80000000 <= val < 0x82000000 or 0x01C00000 <= val < 0x02000000 or 0x20000000 <= val < 0x60000000:
                    out.append((addr, val, "K", preview(val)))
    elif mn in ("B", "CALLP", "BNOP"):
        mm = re.match(r"(0x[0-9a-f]{8})", ops)
        if mm:
            out.append((addr, int(mm.group(1), 16), "CALL" if mn == "CALLP" else "B", ""))
    if "B14[" in ops and mn in SCALE:
        mm = re.search(r"\*\+B14\[(\d+)\]", ops)
        if mm:
            ea = DP + int(mm.group(1)) * SCALE[mn]
            out.append((addr, ea, "DP:" + mn, preview(ea)))
    elif mn.startswith("ADDA") and "B14" in ops:
        mm = re.match(r"B14,(0x[0-9a-f]+|\d+),", ops)
        if mm:
            sc = {"ADDAB": 1, "ADDAH": 2, "ADDAW": 4, "ADDAD": 8}.get(mn, 1)
            ea = DP + int(mm.group(1), 0) * sc
            out.append((addr, ea, "DP:" + mn, preview(ea)))

with open(HERE / "refs.tsv", "w", encoding="utf-8") as f:
    f.write("insn\ttarget\tkind\tnote\n")
    for a, t, k, n in out:
        f.write(f"{a:08X}\t{t:08X}\t{k}\t{n}\n")
print("refs:", len(out))

CODE = {0, 4, 5, 7, 8, 9, 13, 14}
cnt = 0
with open(HERE / "strings.tsv", "w", encoding="utf-8") as f:
    for s in img.sections:
        if s["idx"] in CODE:
            continue
        data = img.read_bytes(s["addr"], s["size"])
        for m in re.finditer(rb"[\x20-\x7e\t\n\r]{4,}", data):
            if data[m.end():m.end() + 1] in (b"\0", b""):
                f.write(f"{s['addr'] + m.start():08X}\t{m.group().decode('ascii').replace(chr(9), ' ').replace(chr(10), '|').replace(chr(13), '')}\n")
                cnt += 1
print("strings:", cnt)
