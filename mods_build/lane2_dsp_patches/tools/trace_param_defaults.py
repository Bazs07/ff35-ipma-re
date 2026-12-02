"""Packet-aware constant tracer for the SR default-parameter setter 0x811EF560..0x811EF9D0.
Reads tools/dsp/dsp_full.dis, groups execute packets (||), applies C64x+ semantics
(reads see pre-packet register state), records STW stores relative to A10 (struct base)."""
import re, sys, pathlib
DIS = pathlib.Path(sys.argv[1])
lo, hi = int(sys.argv[2], 16), int(sys.argv[3], 16)
base_reg = sys.argv[4] if len(sys.argv) > 4 else 'A10'
lines = []
for ln in DIS.open(encoding='utf-8', errors='replace'):
    m = re.match(r'^([0-9a-f]{8})\s+([0-9a-f]{4,8})\s+(\|\|)?\s*(\[!?[AB]\d+\])?\s*(\S+)\s*(.*)$', ln.rstrip())
    if not m: continue
    va = int(m.group(1), 16)
    if va < lo or va > hi: continue
    if m.group(5) == '.fphead': continue
    lines.append((va, bool(m.group(3)), m.group(4), m.group(5), m.group(6).strip()))
packets = []
for l in lines:
    if l[1] and packets: packets[-1].append(l)
    else: packets.append([l])
R = {}
stores = {}
def val(x):
    x = x.strip()
    if re.fullmatch(r'[AB]\d+', x): return R.get(x)
    try: return int(x, 0) & 0xffffffff
    except ValueError: return None
for p in packets:
    new = {}
    for va, par, cond, op, args in p:
        if cond: continue  # none expected in the setter
        a = [s.strip() for s in args.split(',')]
        o = op.split('.')[0]
        if o == 'MVK': new[a[1]] = int(a[0], 0) & 0xffffffff
        elif o == 'MVKH':
            old = R.get(a[1]); new[a[1]] = None if old is None else ((int(a[0], 0) & 0xffff0000) | (old & 0xffff))
        elif o == 'MV': new[a[1]] = R.get(a[0])
        elif o == 'SHL':
            s = R.get(a[0]); new[a[2]] = None if s is None else (s << int(a[1], 0)) & 0xffffffff
        elif o == 'SET':
            s = R.get(a[0]); lo_, hi_ = int(a[1]), int(a[2])
            new[a[3]] = None if s is None else s | (((1 << (hi_ - lo_ + 1)) - 1) << lo_)
        elif o == 'ADD' and len(a) == 3:
            x, y = val(a[0]), val(a[1]); new[a[2]] = None if x is None or y is None else (x + y) & 0xffffffff
        elif o == 'STW':
            m = re.match(r'([AB]\d+),\*\+?(A\d+|B\d+)\[(\w+)\]', args.replace(' ', ''))
            m2 = re.match(r'([AB]\d+),\*(A\d+|B\d+)\[(\w+)\]', args.replace(' ', ''))
            mm = m or m2
            if mm and mm.group(2) == base_reg:
                idx = mm.group(3)
                i = R.get(idx) if re.fullmatch(r'[AB]\d+', idx) else int(idx, 0)
                stores[i] = (R.get(mm.group(1)), va)
        elif o in ('NOP', 'BNOP', 'CALLP', 'B', 'LDW', 'LDNDW', 'STNDW', 'ADDAD', 'STB', 'LDBU', 'CMPEQ', 'CMPGT', 'CMPLT', 'SUB'):
            pass
    R.update(new)
for i in sorted(k for k in stores if k is not None):
    v, va = stores[i]
    print(f"word[{i:3d}] off 0x{i*4:03X} = {('0x%08X' % v) if v is not None else '?'}  (STW @0x{va:08X})")
