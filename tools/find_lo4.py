#!/usr/bin/env python3
"""Test simple checksum algorithms against header u16@0x5c across all sections/samples."""
import struct, sys

def sections(d):
    off = 0x5C
    while off + 0x60 <= len(d) and d[off:off+4] == b"\x55\xaa\x5a\xa5":
        hdrlen, = struct.unpack_from("<I", d, off+4)
        stype, dlen = struct.unpack_from("<II", d, off+0x14)
        yield off, hdrlen, stype, dlen
        off = (off + hdrlen + dlen + 3) & ~3

def sums(buf):
    out = {}
    out["sum8"] = sum(buf) & 0xffff
    out["sum8_neg"] = (-sum(buf)) & 0xffff
    out["xor8"] = 0
    x = 0
    for b in buf: x ^= b
    out["xor8"] = x
    n = len(buf) & ~1
    w = struct.unpack_from("<%dH" % (n//2), buf) if n else ()
    out["sum16"] = sum(w) & 0xffff
    # one's complement
    s = sum(w)
    while s >> 16: s = (s & 0xffff) + (s >> 16)
    out["sum16_ones"] = s & 0xffff
    out["xor16"] = 0
    x = 0
    for v in w: x ^= v
    out["xor16"] = x
    n4 = len(buf) & ~3
    d4 = struct.unpack_from("<%dI" % (n4//4), buf) if n4 else ()
    out["sum32_fold"] = (sum(d4) & 0xffff) ^ ((sum(d4) >> 16) & 0xffff)
    out["sum32_lo"] = sum(d4) & 0xffff
    return out

for p in sys.argv[1:]:
    d = open(p, "rb").read()
    ok = {}
    total = 0
    for off, hdrlen, stype, dlen in sections(d):
        lo, = struct.unpack_from("<H", d, off+0x5c)
        h = d[off:off+hdrlen]; data = d[off+hdrlen:off+hdrlen+dlen]
        total += 1
        for bn, b in (("data", data), ("hdr", h), ("hdr0:5c", h[:0x5c]), ("hdr60:", h[0x60:])):
            for k, v in sums(b).items():
                ok.setdefault(f"{bn}:{k}", 0)
                if v == lo: ok[f"{bn}:{k}"] += 1
    print(p.split("/")[-1], "sections", total)
    for k, v in ok.items():
        if v: print("   ", k, f"{v}/{total}")
