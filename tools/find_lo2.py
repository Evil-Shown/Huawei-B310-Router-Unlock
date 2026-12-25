#!/usr/bin/env python3
"""Efficient search for what u16 @ hdr+0x5c might be, using the 2KB ptable section."""
import struct, sys, zlib, hashlib

REV = [int('{:08b}'.format(i)[::-1], 2) for i in range(256)]

def crc16_tab(poly, refin):
    p = poly
    if refin:
        p = int('{:016b}'.format(poly)[::-1], 2)
        tab = []
        for i in range(256):
            c = i
            for _ in range(8):
                c = (c >> 1) ^ p if c & 1 else c >> 1
            tab.append(c)
        return ('r', tab, p)
    tab = []
    for i in range(256):
        c = i << 8
        for _ in range(8):
            c = ((c << 1) ^ p) & 0xFFFF if c & 0x8000 else (c << 1) & 0xFFFF
        tab.append(c)
    return ('f', tab, p)

def crc(data, tabinfo, init, xorout=0):
    kind, tab, p = tabinfo
    c = init
    if kind == 'r':
        for b in data:
            c = (c >> 8) ^ tab[(c ^ b) & 0xFF]
    else:
        for b in data:
            c = ((c << 8) & 0xFFFF) ^ tab[((c >> 8) ^ b) & 0xFF]
    return c ^ xorout

CAT = {
 "arc": (0x8005,0,True,True,0), "cdma2000": (0xC867,0xFFFF,False,False,0), "dds110": (0x8005,0x800D,False,False,0),
 "dect-r": (0x0589,0,False,False,1), "dect-x": (0x0589,0,False,False,0), "dicom": (0x1021,0xFFFF,False,False,0xFFFF),
 "en13757": (0x3D65,0,False,False,0xFFFF), "genibus": (0x1021,0xFFFF,False,False,0xFFFF),
 "kermit": (0x1021,0,True,True,0), "maxim": (0x8005,0,True,True,0xFFFF), "mcrf4xx": (0x1021,0xFFFF,True,True,0),
 "riello": (0x1021,0xB2AA,True,True,0), "t10-dif": (0x8BB7,0,False,False,0), "teledisk": (0xA097,0,False,False,0),
 "usb": (0x8005,0xFFFF,True,True,0xFFFF), "modbus": (0x8005,0xFFFF,True,True,0), "x25": (0x1021,0xFFFF,True,True,0xFFFF),
 "xmodem": (0x1021,0,False,False,0), "ccitt": (0x1021,0xFFFF,False,False,0), "aug": (0x1021,0x1D0F,False,False,0),
}

def try_all(name, buf, targets):
    hits = []
    for cn, (poly, init, ri, ro, xo) in CAT.items():
        ti = crc16_tab(poly, ri)
        v = crc(buf, ti, init, xo)
        if v in targets:
            hits.append(f"{cn}=0x{v:04x}")
    # crc32 low/high
    c32 = zlib.crc32(buf) & 0xffffffff
    if (c32 & 0xffff) in targets: hits.append(f"crc32lo({c32:#x})")
    if (c32 >> 16) in targets: hits.append(f"crc32hi({c32:#x})")
    for h in ("md5", "sha1", "sha256"):
        dig = hashlib.new(h, buf).digest()
        if struct.unpack("<H", dig[:2])[0] in targets: hits.append(f"{h}[:2]")
        if struct.unpack(">H", dig[:2])[0] in targets: hits.append(f"{h}[:2]be")
    if hits:
        print(f"  {name}: {hits}")

def run(path):
    d = open(path, "rb").read()
    # find the 0x10000 section (ptable)
    i = d.find(b"\x55\xaa\x5a\xa5")
    while i > 0:
        stype, = struct.unpack_from("<I", d, i+0x14)
        if stype == 0x10000:
            break
        i = d.find(b"\x55\xaa\x5a\xa5", i+1)
    off = i
    hdrlen, = struct.unpack_from("<I", d, off+4)
    dlen, = struct.unpack_from("<I", d, off+0x18)
    lo, hi = struct.unpack_from("<HH", d, off+0x5c)
    h = bytearray(d[off:off+hdrlen])
    data = d[off+hdrlen:off+hdrlen+dlen]
    targets = {lo}
    print(f"ptable section @0x{off:x} lo=0x{lo:04x} dlen={dlen}")
    try_all("data", data, targets)
    try_all("hdr[0:0x5c]", h[:0x5c], targets)
    try_all("hdr[0:0x60]", h[:0x60], targets)
    hz = bytearray(h); hz[0x5c:0x60] = b"\0\0\0\0"
    try_all("hdr[0:0x60] with 5c zeroed", bytes(hz[:0x60]), targets)
    try_all("hdr[0:0x5c] + hdr[0x60:]", bytes(hz[:0x5c]) + bytes(hz[0x60:]), targets)
    try_all("hdr[4:0x5c]", h[4:0x5c], targets)
    try_all("hdr[0x3c:0x5c]", h[0x3c:0x5c], targets)
    try_all("hdr[0x5c:0x60]", h[0x5c:0x60], targets)
    # sum variants
    print("  sum(data)=0x%04x sum(bytes)16=0x%04x" % (sum(data) & 0xffff, sum(h) & 0xffff))
    for k in range(0, 0x60+1):
        v = zlib.crc32(bytes(h[:k])) & 0xffffffff
        if (v & 0xffff) == lo or (v >> 16) == lo:
            print("  crc32 prefix hit k=", k, hex(v))

if __name__ == "__main__":
    run(sys.argv[1])
