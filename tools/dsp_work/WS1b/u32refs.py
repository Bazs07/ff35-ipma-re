from common import *
for s in sys.argv[1:]:
    v=int(s,16)
    print(s, [hex(x) for x in img.find_u32_refs(v)])
