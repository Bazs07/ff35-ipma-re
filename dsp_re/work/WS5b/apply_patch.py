"""Apply a '0xADDR hexbytes' patch file to the stock AG raw block -> output .bin (WS5b scratch only)."""
import sys, re
STOCK = r"extracted/F1FT-14F397-AG.block00.0x00010000.bin"
def parse(path):
    out = []
    for ln in open(path):
        ln = ln.split('#')[0].split('//')[0].strip()
        if not ln: continue
        a, *h = ln.split()
        out.append((int(a, 16), bytes.fromhex(''.join(h))))
    return out
if __name__ == '__main__':
    outp = sys.argv[1]; pf = sys.argv[2:]
    b = bytearray(open(STOCK, 'rb').read())
    for p in pf:
        for a, d in parse(p):
            o = a - 0x10000
            print(f"{p}: 0x{a:05X} len {len(d)} old {b[o:o+len(d)].hex()} new {d.hex()}")
            b[o:o+len(d)] = d
    open(outp, 'wb').write(b)
