import host_scan as h
from struct import unpack
def u32(a): return int.from_bytes(h.read(a, 4), 'big')
def u16(a): return int.from_bytes(h.read(a, 2), 'big')
c = 0xD5058
for x in (0x30,0xA8,0xEC):
    print(hex(x),hex(u32(c+x)))
for i in range(3):
    a = u32(c+0xA8)+6*i
    t = u32(c+0xEC)+2*i
    print(i, hex(a), h.read(a,6).hex(' '), hex(0x807b9c+u16(a+2)), hex(t), u16(t))
for i in range(70,82):
    a = u32(c+0x30)+10*i
    print(i, hex(a),h.read(a,10).hex(' '))
