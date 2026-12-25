#!/usr/bin/env python3
"""Inspect the header region of a Huawei Balong update package (B310)."""
import struct, sys

MAGIC = b"\x55\xaa\x5a\xa5"

def dump_header(d, off):
    print(f"--- header at 0x{off:x} ---")
    raw = d[off:off+0x100]
    print(raw.hex(" "))
    for i in range(0, 0x100, 16):
        chunk = d[off+i:off+i+16]
        asc = "".join(chr(c) if 32 <= c < 127 else "." for c in chunk)
        print(f"{off+i:08x}  {chunk.hex(' '):47s}  {asc}")

def fields(d, off):
    hdrlen, = struct.unpack_from("<I", d, off+4)
    f5, = struct.unpack_from("<I", d, off+8)
    hwid = d[off+12:off+20]
    stype, dlen = struct.unpack_from("<II", d, off+20)
    date = d[off+28:off+38]
    time = d[off+38:off+46]
    ver = d[off+46:off+66]
    print(f"off=0x{off:x} hdrlen=0x{hdrlen:x} f5=0x{f5:x} hwid={hwid!r} type=0x{stype:x} dlen=0x{dlen:x} date={date!r} time={time!r} ver={ver!r}")
    return hdrlen, dlen, stype

def scan(d):
    i = 0
    hits = []
    while True:
        j = d.find(MAGIC, i)
        if j < 0:
            break
        hits.append(j)
        i = j + 4
    return hits

if __name__ == "__main__":
    p = sys.argv[1]
    d = open(p, "rb").read()
    print("size", len(d))
    hits = scan(d)
    print(f"{len(hits)} magic hits; first 40:", [hex(x) for x in hits[:40]])
    off = 0x5C
    n = 0
    while off + 0x40 < len(d) and n < 20:
        if d[off:off+4] != MAGIC:
            print(f"no magic at 0x{off:x}; stop")
            break
        hdrlen, dlen, stype = fields(d, off)
        if hdrlen <= 0 or hdrlen > 0x1000000 or dlen > len(d):
            print("implausible; stop")
            break
        # data starts where header ends (aligned?)
        data_off = off + hdrlen
        print(f"  data_off=0x{data_off:x} (aligned {data_off%4}) data len=0x{dlen:x}")
        off = (data_off + dlen + 3) & ~3
        n += 1
        if n == 1:
            dump_header(d, 0x5C)
    print("next off", hex(off), "of", hex(len(d)))
