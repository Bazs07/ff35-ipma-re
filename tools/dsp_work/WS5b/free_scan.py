"""Scan stock AG raw block for runs of 0xFF / 0x00 (>= MIN bytes), word aligned report."""
import sys
b = open(r"extracted/F1FT-14F397-AG.block00.0x00010000.bin", 'rb').read()
MIN = int(sys.argv[1]) if len(sys.argv) > 1 else 64
for fill in (0xFF, 0x00):
    i = 0; n = len(b)
    while i < n:
        if b[i] == fill:
            j = i
            while j < n and b[j] == fill: j += 1
            if j - i >= MIN:
                a0 = 0x10000 + i; a1 = 0x10000 + j
                # aligned usable
                s = (a0 + 3) & ~3; e = a1 & ~3
                print(f"fill {fill:02X}: flash 0x{a0:05X}..0x{a1-1:05X} len {j-i:6d} (aligned usable 0x{s:05X}..0x{e-1:05X} = {e-s})")
            i = j
        else:
            i += 1
print("len", hex(len(b)), "tail", b[-16:].hex())
