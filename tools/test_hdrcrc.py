#!/usr/bin/env python3
"""Test WunderWungiel's header-CRC field hypothesis on our packages."""
import struct, sys
sys.path.insert(0, "/mnt/c/Users/TUF/Desktop/Temp/b310-firmware/tools")
from balong import parse, crc16_x25

def hdrcrc(hdr, lo_off=0x5c, zero_len=4):
    h = bytearray(hdr)
    h[lo_off:lo_off+zero_len] = b"\0"*zero_len
    return crc16_x25(bytes(h))

for p in sys.argv[1:]:
    d = open(p, "rb").read()
    pkg = parse(d)
    print("==", p.split("/")[-1])
    for i, s in enumerate(pkg.sections):
        lo, hi = struct.unpack_from("<HH", s.hdr, 0x5c)
        v = hdrcrc(s.hdr[:0x60], 0x5c, 4)
        v2 = hdrcrc(s.hdr[:0x60], 0x5c, 2)
        print(f"  #{i} type=0x{s.stype:06x} lo=0x{lo:04x} crc16(hdr_with_crcfield_zeroed)=0x{v:04x} match={v==lo}  (only-lo-zeroed {v2:#06x} match={v2==lo})")
