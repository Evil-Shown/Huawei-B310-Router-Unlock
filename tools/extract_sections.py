#!/usr/bin/env python3
"""Extract all sections from a Balong update package into unpacked/<tag>/NN_type.bin."""
import struct, sys, pathlib
from parsefw import MAGIC  # same dir

def extract(fw, tag, root="unpacked"):
    d = open(fw, "rb").read()
    out = pathlib.Path(root) / tag
    out.mkdir(parents=True, exist_ok=True)
    off = 0x5C
    i = 0
    while off + 0x60 <= len(d) and d[off:off+4] == MAGIC:
        hdrlen, = struct.unpack_from("<I", d, off+4)
        stype, dlen = struct.unpack_from("<II", d, off+0x14)
        data = d[off+hdrlen:off+hdrlen+dlen]
        name = f"{i:02d}_{stype:06x}"
        (out / (name + ".bin")).write_bytes(data)
        print(f"sec {i} type=0x{stype:06x} len=0x{dlen:x} -> {name}.bin")
        off = (off + hdrlen + dlen + 3) & ~3
        i += 1

if __name__ == "__main__":
    extract(sys.argv[1], sys.argv[2])
