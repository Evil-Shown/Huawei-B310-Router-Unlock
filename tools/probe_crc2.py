#!/usr/bin/env python3
import struct, sys

def crc16(data, poly, init, refin, refout, xorout):
    def rev(x, bits):
        r = 0
        for i in range(bits):
            r = (r << 1) | ((x >> i) & 1)
        return r
    crc = init
    for b in data:
        if refin: b = rev(b, 8)
        crc ^= b << 8
        for _ in range(8):
            crc = ((crc << 1) ^ poly) & 0xFFFF if crc & 0x8000 else (crc << 1) & 0xFFFF
    if refout: crc = rev(crc, 16)
    return crc ^ xorout

P = 0x1021
ALGOS = {
    "ccitt-false": (P, 0xFFFF, False, False, 0),
    "xmodem": (P, 0, False, False, 0),
    "aug-ccitt": (P, 0x1D0F, False, False, 0),
    "kermit": (P, 0, True, True, 0),
    "x25": (P, 0xFFFF, True, True, 0xFFFF),
    "modbus": (0x8005, 0xFFFF, True, True, 0),
    "arc": (0x8005, 0, True, True, 0),
    "usb": (0x8005, 0xFFFF, True, True, 0xFFFF),
    "buypass": (0x8005, 0, False, False, 0),
    "dds110": (0x8005, 0x800D, False, False, 0),
    "maxim": (0x8005, 0, True, True, 0xFFFF),
}

p = sys.argv[1]
d = open(p, "rb").read()
off = 0x5C
hdrlen, = struct.unpack_from("<I", d, off+4)
dlen, = struct.unpack_from("<I", d, off+0x18)
nblk = (dlen + 4095)//4096
table = d[off+0x60:off+hdrlen]
tab = [struct.unpack_from("<H", table, 2*i)[0] for i in range(nblk)]
tail = struct.unpack_from("<H", table, 2*nblk)[0]
data = d[off+hdrlen: off+hdrlen+dlen]
print("nblk", nblk, "table[:12]", [hex(x) for x in tab[:12]], "tail", hex(tail))
for blk_i in range(3):
    blk = data[blk_i*4096:(blk_i+1)*4096]
    print("block", blk_i, "target", hex(tab[blk_i]))
    for n, (poly, init, ri, ro, xo) in ALGOS.items():
        v = crc16(blk, poly, init, ri, ro, xo)
        if v == tab[blk_i]:
            print("   MATCH", n)
        else:
            print("   ", n, hex(v))
    # try variants: block with index prefix, skip first bytes, etc
print("data[:32]", data[:32].hex(" "))
# how about crc over whole data x25 vs tail? for sec1 earlier didn't match
print("crc16 x25(data)", hex(crc16(data, P, 0xFFFF, True, True, 0xFFFF)))
print("tail", hex(tail))
# how about tail == crc16 over table?
tb = table[:2*nblk]
print("crc16 x25(table)", hex(crc16(tb, P, 0xFFFF, True, True, 0xFFFF)))
