from pathlib import Path
import argparse
import re
import struct

ROOT = Path(__file__).resolve().parents[3]
BASE = 0x10000
LANE = 0x82D040
IMAGE = ROOT / 'extracted/F1FT-14F397-AG.block00.0x00010000.bin'
data = IMAGE.read_bytes()

def read(addr, size):
    return data[addr - BASE:addr - BASE + size]

def lane_refs():
    for i in range(len(data) - 3):
        address = BASE + i
        word = int.from_bytes(data[i:i+4], 'big')
        if LANE - 0x40 <= word <= LANE + 0x90:
            print(f'{address:08X} BE data {word:08X} {"aligned" if i % 4 == 0 else "unaligned"}')
        if i % 4:
            continue
        if word >> 28 == 0xe and LANE - 0x200 <= word & 0xffffff <= LANE + 0x90:
            print(f'{address:08X} LD24 r{word >> 24 & 15},#{word & 0xffffff:06X}')
        if word & 0xf0ffffff in (0xd0c00082, 0xd0c00083):
            print(f'{address:08X} SETH r{word >> 24 & 15},#{word & 0xffff:04X}')

def dids():
    for address in range(0xDA238, 0xDA5D8, 16):
        row = read(address, 16)
        did, length, mode, access, handler = struct.unpack('>HHIII', row)
        print(f'{address:08X} {did:04X} {length:3} {mode:08X} {access:08X} {handler:08X}')

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=('refs', 'dids', 'hex', 'find'))
    parser.add_argument('ranges', nargs='*', help='inclusive hexadecimal address ranges, start-end')
    args = parser.parse_args()
    if args.mode == 'refs':
        lane_refs()
    elif args.mode == 'dids':
        dids()
    elif args.mode == 'find':
        for item in args.ranges:
            pattern = bytes.fromhex(item)
            matches = [i + BASE for i in range(len(data)) if data.startswith(pattern, i)]
            print(item, 'total', len(matches), ' '.join(f'{i:08X}' for i in matches[:100]))
    else:
        for region in args.ranges:
            a, b = (int(v, 16) for v in region.split('-'))
            for pos in range(a, b + 1, 16):
                print(f'{pos:08X} {read(pos, min(16, b + 1 - pos)).hex(" ")}')


