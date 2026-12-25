#!/usr/bin/env python3
"""Check if header u16@0x5c appears anywhere in hashes/checksums of data or header."""
import struct, sys, hashlib, zlib

def sections(d):
    off = 0x5C
    while off + 0x60 <= len(d) and d[off:off+4] == b"\x55\xaa\x5a\xa5":
        hdrlen, = struct.unpack_from("<I", d, off+4)
        stype, dlen = struct.unpack_from("<II", d, off+0x14)
        yield off, hdrlen, stype, dlen
        off = (off + hdrlen + dlen + 3) & ~3

def windows(b, tgt):
    for i in range(len(b)-1):
        if struct.unpack_from("<H", b, i)[0] == tgt or struct.unpack_from(">H", b, i)[0] == tgt:
            return i
    return None

for p in sys.argv[1:]:
    d = open(p, "rb").read()
    print("==", p.split("/")[-1])
    for off, hdrlen, stype, dlen in sections(d):
        lo, hi = struct.unpack_from("<HH", d, off+0x5c)
        h = d[off:off+hdrlen]
        data = d[off+hdrlen:off+hdrlen+dlen]
        hits = []
        for name, buf in (("data", data), ("hdr", h), ("hdr0:5c", h[:0x5c])):
            for hn in ("md5", "sha1", "sha256"):
                dg = hashlib.new(hn, buf).digest()
                w = windows(dg, lo)
                if w is not None: hits.append(f"{hn}({name})@win{w}")
            c = zlib.crc32(buf) & 0xffffffff
            for form, v in (("c32le", struct.pack("<I", c)), ("c32be", struct.pack(">I", c))):
                w = windows(v, lo)
                if w is not None: hits.append(f"{form}({name})@{w}")
        print(f"  type=0x{stype:06x} dlen=0x{dlen:x} lo=0x{lo:04x} hits={hits}")
