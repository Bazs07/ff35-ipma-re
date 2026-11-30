import re, struct
from pathlib import Path

BASE = Path(r"D:\FF3.5 firmware mods\_github_staging\IPMA\dsp_re")
DIS = (BASE / "dsp_full.dis").read_text(encoding="utf-8", errors="ignore").splitlines()
BIN = Path(r"D:\FF3.5 firmware mods\_github_staging\IPMA\extracted\F1FT-14F397-BE.dsp_inflated.bin").read_bytes()

# Build address -> line index
addr_re = re.compile(r"^([0-9a-f]{8})\s+")
addr_to_idx = {}
for i, ln in enumerate(DIS):
    m = addr_re.match(ln)
    if m:
        addr_to_idx[int(m.group(1), 16)] = i

def dump_range(start, end, title):
    print(f"\n=== {title} (0x{start:08X}..0x{end:08X}) ===")
    for i, ln in enumerate(DIS):
        m = addr_re.match(ln)
        if not m:
            continue
        a = int(m.group(1), 16)
        if start <= a <= end:
            print(ln)

dump_range(0x811EEF60, 0x811EF090, "1. LaneDetectionInput::SetImage (0x811EEF60)")
dump_range(0x811FB954, 0x811FBA20, "2. HPI Transport Init (0x811FB954)")
dump_range(0x8121B8A0, 0x8121B970, "3. _BCACHE_block ABI (0x8121B8A0)")

print("\n=== 4. LANE WIDTH 1.8f / 5.5f & MARKER TYPE 6 SEARCH ===")
for pat_name, pat in [
    ("MVK 6 / MarkerType 6 (near 0x1810 or +15/+12)", re.compile(r"MVK\.\w+\s+(?:6|0x0006),")),
    ("CMPEQ 6", re.compile(r"CMPEQ\.\w+\s+6,")),
    ("0x3fe6 / 1.8f", re.compile(r"0x3fe60000")),
    ("0x40b0 / 5.5f", re.compile(r"0x40b00000")),
]:
    hits = []
    for i, ln in enumerate(DIS):
        m = addr_re.match(ln)
        if not m:
            continue
        a = int(m.group(1), 16)
        if 0x81110220 <= a <= 0x811B5000 or 0x811E5000 <= a <= 0x811E6500:
            if pat.search(ln):
                hits.append((a, ln))
    print(f"-- {pat_name}: {len(hits)} hits --")
    for a, ln in hits[:25]:
        # for MVK 6, filter to ones near marker type functions (0x8112F000..0x81131000, 0x8113A000..0x81140000, 0x81150000..0x81170000)
        if pat_name.startswith("MVK 6"):
            ctx = "\n".join(DIS[max(0, addr_to_idx[a]-2):addr_to_idx[a]+6])
            if any(k in ctx for k in ["1810", "180c", "1814", "1818", "0x0060", "*+A", "*+B"]) and (0x8112E000 <= a <= 0x81141000 or 0x8116B000 <= a <= 0x8116F000):
                print(f"  0x{a:08X}: {ln.strip()}")
        else:
            print(f"  0x{a:08X}: {ln.strip()}")

print("\n=== 5. TSR 0x6C RECORD FIELD WRITES IN 0x811B52C0..0x811B5940 ===")
tsr_lines = []
for i, ln in enumerate(DIS):
    m = addr_re.match(ln)
    if not m:
        continue
    a = int(m.group(1), 16)
    if 0x811B52C0 <= a <= 0x811B5948:
        tsr_lines.append(ln)
(BASE / "work/WS7/tsr_fields_811b52c0.dis").write_text("\n".join(tsr_lines), encoding="utf-8")
# Print ST* into B10 (record base!)
for ln in tsr_lines:
    if "B10" in ln and ("STW" in ln or "STB" in ln or "STH" in ln or "STNDW" in ln or "STDW" in ln):
        print(" ", ln)

print("\n=== 6. RAW BYTES CHECK FOR T3.0 SMOKE TEST & VBF CODE SEG MAP ===")
# Parse section headers in BIN (DSP boot table)
off = 0
sec = 0
entry = struct.unpack_from("<I", BIN, 0)[0]
print(f"Boot table entry point: 0x{entry:08X}")
off = 4
secs = []
while off + 8 <= len(BIN):
    sz, addr = struct.unpack_from("<II", BIN, off)
    off += 8
    if sz == 0:
        print(f"Boot table terminator at file offset 0x{off-8:X}")
        break
    secs.append((sec, addr, sz, off))
    if addr <= 0x811E5EB8 < addr + sz:
        fo = off + (0x811E5EB8 - addr)
        print(f"0x811E5EB8 in sec {sec} (addr=0x{addr:08X}, sz=0x{sz:X}) -> file_off=0x{fo:X}, word=0x{struct.unpack_from('<I', BIN, fo)[0]:08X}")
        for k in range(-4, 8):
            a = 0x811E5EB8 + k*4
            w = struct.unpack_from("<I", BIN, fo + k*4)[0]
            print(f"  0x{a:08X} (fo 0x{fo+k*4:X}): 0x{w:08X}")
    if addr <= 0x8110F238 < addr + sz:
        fo = off + (0x8110F238 - addr)
        print(f"0x8110F238 in sec {sec} -> file_off=0x{fo:X}, bytes={BIN[fo:fo+20]!r}")
    if addr <= 0x81160D54 < addr + sz:
        fo = off + (0x81160D54 - addr)
        print(f"0x81160D54 (3.0f gain) in sec {sec} -> file_off=0x{fo:X}, word=0x{struct.unpack_from('<I', BIN, fo)[0]:08X}")
    off += sz
    sec += 1
print(f"Total sections: {len(secs)}, last sec: {secs[-1]}")
