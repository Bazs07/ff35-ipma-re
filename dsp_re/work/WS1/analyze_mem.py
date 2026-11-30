import bisect
import collections
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dsp_mem import DSPImage

OUT = Path(__file__).resolve().parent
img = DSPImage(apply_cinit=True)
raw = DSPImage(apply_cinit=False)
loaded = [(s['addr'], s['end'], f"sec{s['idx']}") for s in img.sections]
inited = loaded + [(a, a + n, 'cinit') for a, n, d in img.cinit_records]
merged = []
for lo, hi, name in sorted(inited):
    if merged and lo <= merged[-1][1]:
        merged[-1][1] = max(merged[-1][1], hi)
    else:
        merged.append([lo, hi])
merged_lo = [x[0] for x in merged]

def region(a):
    i = bisect.bisect_right(merged_lo, a) - 1
    return 'initialized' if i >= 0 and a < merged[i][1] else None

CODE = {0,4,5,7,8,9,10,13,14}
ptrranges = [(s['addr'],s['end']) for s in img.sections if s['idx'] not in CODE]
ptrranges += [(a,a+n) for a,n,d in img.cinit_records]
ptrmerged = []
for lo,hi in sorted(ptrranges):
    if ptrmerged and lo <= ptrmerged[-1][1]:
        ptrmerged[-1][1] = max(ptrmerged[-1][1],hi)
    else:
        ptrmerged.append([lo,hi])

def initialized_words():
    for lo, hi in ptrmerged:
        lo = (lo + 3) & ~3
        hi &= ~3
        if hi <= lo:
            continue
        for a in range(lo, hi, 4):
            b = img.read_bytes(a, 4)
            if b is not None:
                yield a, struct.unpack('<I', b)[0]

def read_u32(buf, off):
    return struct.unpack_from('<I', buf, off)[0]

lines = []
def emit(s=''):
    lines.append(s)

emit('SECTIONS')
for s in img.sections:
    emit(f"{s['idx']:2d} {s['addr']:08X}-{s['end']:08X} {s['size']:8d}")

emit('\nCINIT SUMMARY')
recs = sorted(img.cinit_records)
emit(f"records={len(recs)} total_payload={sum(n for a,n,d in recs)} min={min(a for a,n,d in recs):08X} max={max(a+n for a,n,d in recs):08X}")
for pagesize in (0x1000, 0x10000):
    emit(f'CINIT BY PAGE {pagesize:X}')
    groups = collections.defaultdict(lambda: [0,0,0,None,None])
    for a,n,d in recs:
        k = a // pagesize * pagesize
        g = groups[k]
        g[0] += 1
        g[1] += n
        g[2] += sum(x != 0 for x in d)
        g[3] = a if g[3] is None else min(g[3], a)
        g[4] = a+n if g[4] is None else max(g[4], a+n)
    for k,g in sorted(groups.items()):
        emit(f"{k:08X}-{k+pagesize:08X} records={g[0]:4d} bytes={g[1]:7d} nonzero={g[2]:7d} actual={g[3]:08X}-{g[4]:08X}")

emit('\nCINIT RECORDS')
for i,(a,n,d) in enumerate(recs):
    emit(f"{i:4d} {a:08X}-{a+n:08X} size={n:5d} nonzero={sum(x != 0 for x in d):5d} data={d[:32].hex()}")

refs = []
for line in (ROOT/'refs.tsv').read_text().splitlines()[1:]:
    p = line.split('\t')
    if len(p) >= 3:
        refs.append((int(p[0],16), int(p[1],16), p[2], p[3] if len(p)>3 else ''))

emit('\nSTATIC CODE REFERENCE HISTOGRAM (K and DP only, 64KiB bins)')
hist = collections.defaultdict(collections.Counter)
for insn,t,k,note in refs:
    if k == 'K' or k.startswith('DP:'):
        hist[t & 0xFFFF0000][k.split(':')[0]] += 1
for base,c in sorted(hist.items()):
    if 0x80000000 <= base < 0x82000000 or 0x10800000 <= base < 0x10820000:
        emit(f"{base:08X}-{base+0x10000:08X} {dict(c)}")

emit('\nSTATIC CODE REFS >= 81221200 (K/DP/CALL/B)')
for insn,t,k,note in refs:
    if 0x81221200 <= t < 0x82000000:
        emit(f"{insn:08X} -> {t:08X} {k} {note}")

emit('\nK/DP REFS TO DDR NOT IN LOADED/CINIT RANGES')
for insn,t,k,note in refs:
    if (k == 'K' or k.startswith('DP:')) and 0x80000000 <= t < 0x82000000 and region(t) is None:
        emit(f"{insn:08X} -> {t:08X} {k} {note}")

emit('\nALIGNED U32 POINTERS IN INITIALIZED IMAGE TO DDR >=81221200')
for a,v in initialized_words():
    if 0x81221200 <= v < 0x82000000:
        emit(f"{a:08X} -> {v:08X} ({region(a)})")

emit('\nALIGNED U32 POINTERS IN INITIALIZED IMAGE TO UNINITIALIZED DDR')
ptrhist = collections.Counter()
for a,v in initialized_words():
    if 0x80000000 <= v < 0x82000000 and region(v) is None:
        ptrhist[v & 0xFFFF0000] += 1
        emit(f"{a:08X} -> {v:08X} ({region(a)})")
emit('POINTER HISTOGRAM')
for k,v in sorted(ptrhist.items()):
    emit(f"{k:08X}-{k+0x10000:08X} {v}")

(OUT/'mem_analysis.txt').write_text('\n'.join(lines)+'\n')
print(f"wrote {OUT/'mem_analysis.txt'} ({len(lines)} lines)")
