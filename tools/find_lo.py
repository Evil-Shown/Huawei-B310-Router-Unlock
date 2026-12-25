#!/usr/bin/env python3
"""Brute-force what the u16 at header+0x5C is."""
import struct, sys, zlib, itertools

def rev(x, bits):
    r = 0
    for i in range(bits):
        r = (r << 1) | ((x >> i) & 1)
    return r

def crc16(data, poly, init, refin, refout, xorout):
    if refin:
        poly = rev(poly, 16)
        def upd(crc, b):
            crc ^= b
            for _ in range(8):
                crc = (crc >> 1) ^ poly if crc & 1 else crc >> 1
            return crc
    else:
        def upd(crc, b):
            crc ^= b << 8
            for _ in range(8):
                crc = ((crc << 1) ^ poly) & 0xFFFF if crc & 0x8000 else (crc << 1) & 0xFFFF
            return crc
    c = init
    for b in data:
        c = upd(c, b)
    if refin != refout:
        c = rev(c, 16)
    return c ^ xorout

# catalogue of common CRC-16
CAT = {
 "arc": (0x8005,0,1,1,0), "cdma2000": (0xC867,0xFFFF,0,0,0), "dds110": (0x8005,0x800D,0,0,0),
 "dect-r": (0x0589,0,0,0,1), "dect-x": (0x0589,0,0,0,0), "dicom": (0x1021,0xFFFF,0,0,0xFFFF),
 "en13757": (0x3D65,0,0,0,0xFFFF), "genibus": (0x1021,0xFFFF,0,0,0xFFFF),
 "kermit": (0x1021,0,1,1,0), "maxim": (0x8005,0,1,1,0xFFFF), "mcrf4xx": (0x1021,0xFFFF,1,1,0),
 "riello": (0x1021,0xB2AA,1,1,0), "t10-dif": (0x8BB7,0,0,0,0), "teledisk": (0xA097,0,0,0,0),
 "tms37157": (0x1021,0x89EC,1,1,0), "usb": (0x8005,0xFFFF,1,1,0xFFFF), "a": (0x1021,0xC6C6,1,1,0),
 "modbus": (0x8005,0xFFFF,1,1,0), "x25": (0x1021,0xFFFF,1,1,0xFFFF), "xmodem": (0x1021,0,0,0,0),
 "ccitt": (0x1021,0xFFFF,0,0,0), "aug": (0x1021,0x1D0F,0,0,0),
}

def variants(data):
    out = {}
    for n,(p,i,ri,ro,x) in CAT.items():
        out[n] = crc16(data, p, i, ri, ro, x)
    # also with init/xorout permutations of main polys
    for p in (0x1021, 0x8005, 0x3D65, 0xA097):
        for i in (0, 0xFFFF):
            for ri in (True,):
                for xo in (0, 0xFFFF):
                    v = crc16(data, p, i, ri, ri, xo)
                    out[f"p{p:x}_i{i:x}_{int(ri)}_{xo:x}"] = v
    return out

def main(path):
    d = open(path, "rb").read()
    off = 0x5C
    for _ in range(10):
        hdrlen, = struct.unpack_from("<I", d, off+4)
        stype, dlen = struct.unpack_from("<II", d, off+0x14)
        lo, hi = struct.unpack_from("<HH", d, off+0x5c)
        h = d[off:off+hdrlen]
        data = d[off+hdrlen:off+hdrlen+dlen]
        hits = []
        ranges = {"data": data, "hdr0:5c": h[:0x5c], "hdr0:60": h[:0x60], "hdr4:5c": h[4:0x5c], "hdr8:5c": h[8:0x5c], "hdr0c:5c": h[0x0c:0x5c], "hdr0:5c+data": h[:0x5c]+data, "data+hdr": data+h[:0x5c]}
        for rn, rd in ranges.items():
            for vn, v in variants(rd).items():
                if v == lo: hits.append(f"{vn}({rn})")
        # zlib crc32 over things
        for rn, rd in ranges.items():
            c = zlib.crc32(rd) & 0xffffffff
            if (c & 0xFFFF) == lo or (c >> 16) == lo: hits.append(f"crc32({rn})=0x{c:08x}")
        print(f"type=0x{stype:x} lo=0x{lo:04x} hits={hits}")
        off = (off + hdrlen + dlen + 3) & ~3

if __name__ == "__main__":
    main(sys.argv[1])
