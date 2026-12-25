#!/usr/bin/env python3
"""Brute header-CRC hypotheses across all sections of both packages."""
import struct, sys
sys.path.insert(0, "/mnt/c/Users/TUF/Desktop/Temp/b310-firmware/tools")
from balong import parse

def rev(x, bits):
    r = 0
    for i in range(bits): r = (r << 1) | ((x >> i) & 1)
    return r

def crc16(data, poly, init, refin, refout, xorout):
    if refin:
        p = rev(poly, 16)
        c = init
        for b in data:
            c ^= b
            for _ in range(8): c = (c >> 1) ^ p if c & 1 else c >> 1
    else:
        c = init
        for b in data:
            c ^= b << 8
            for _ in range(8): c = ((c << 1) ^ poly) & 0xFFFF if c & 0x8000 else (c << 1) & 0xFFFF
    if refin != refout: c = rev(c, 16)
    return c ^ xorout

ALGOS = {
 "x25": (0x1021, 0xFFFF, True, True, 0xFFFF),
 "ccitt-false": (0x1021, 0xFFFF, False, False, 0),
 "xmodem": (0x1021, 0, False, False, 0),
 "aug": (0x1021, 0x1D0F, False, False, 0),
 "kermit": (0x1021, 0, True, True, 0),
 "mcrf4xx": (0x1021, 0xFFFF, True, True, 0),
 "modbus": (0x8005, 0xFFFF, True, True, 0),
 "arc": (0x8005, 0, True, True, 0),
 "usb": (0x8005, 0xFFFF, True, True, 0xFFFF),
 "buypass": (0x8005, 0, False, False, 0),
 "maxim": (0x8005, 0, True, True, 0xFFFF),
}

def variants(hdr):
    """hdr = fixed 0x60 bytes (without block crcs), lo, hi"""
    out = {}
    def add(tag, b):
        out[tag] = b
    h0 = bytearray(hdr)
    add("h[:5c]", bytes(h0[:0x5c]))
    z = bytearray(h0); z[0x5c:0x5e] = b"\0\0"; add("h[:60]crc=0", bytes(z[:0x60]))
    z = bytearray(h0); z[0x5c:0x60] = b"\0\0\0\0"; add("h[:60]crc+bs=0", bytes(z[:0x60]))
    add("h[:5e]", bytes(h0[:0x5e]))
    z = bytearray(h0); z[0x5c:0x5e] = b"\0\0"; add("h[:5e]crc=0", bytes(z[:0x5e]))
    add("h[:5c]+b0", bytes(h0[:0x5c]) + b"\0\0")
    add("h[:5c]+bs", bytes(h0[:0x5c]) + bytes(h0[0x5e:0x60]))
    # with block crcs after 0x60
    return out

for p in sys.argv[1:]:
    d = open(p, "rb").read()
    pkg = parse(d)
    print("==", p.split("/")[-1])
    scores = {}
    for i, s in enumerate(pkg.sections):
        lo, hi = struct.unpack_from("<HH", s.hdr, 0x5c)
        hdr = s.hdr
        full = bytearray(s.header_bytes())  # 0x60 fixed + block crcs (starts with 00 00)
        cands = variants(hdr)
        # full header variants with lo zeroed
        for tag, arr in (("full crc=0", 0x5c), ("full crc+bs=0", None)):
            f = bytearray(full)
            if arr == 0x5c: f[0x5c:0x5e] = b"\0\0"
            else: f[0x5c:0x60] = b"\0\0\0\0"
            cands["hdrfull:" + tag] = bytes(f)
            cands["hdrfull[:0x60]:" + tag] = bytes(f[:0x60])
        for cn, (poly, init, ri, ro, xo) in ALGOS.items():
            for tag, buf in cands.items():
                if crc16(buf, poly, init, ri, ro, xo) == lo:
                    scores.setdefault((cn, tag), []).append(i)
    for k, v in sorted(scores.items(), key=lambda kv: -len(kv[1])):
        print(f"  {k}: matched sections {v}")
