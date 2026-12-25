#!/usr/bin/env python3
import struct, sys

MAGIC = b"\x55\xaa\x5a\xa5"
for p in sys.argv[1:]:
    d = open(p, "rb").read()
    print("==", p.split("/")[-1], hex(len(d)))
    off = 0x5C
    while off + 0x60 <= len(d) and d[off:off+4] == MAGIC:
        hdrlen, = struct.unpack_from("<I", d, off+4)
        stype, dlen = struct.unpack_from("<II", d, off+0x14)
        lo, hi = struct.unpack_from("<HH", d, off+0x5c)
        date = d[off+0x1c:off+0x2c].rstrip(b"\0")
        ver = d[off+0x3c:off+0x5c].rstrip(b"\0")
        print(f"  off=0x{off:x} type=0x{stype:06x} dlen=0x{dlen:x} lo=0x{lo:04x} hi=0x{hi:04x} date={date} ver={ver}")
        off = (off + hdrlen + dlen + 3) & ~3
