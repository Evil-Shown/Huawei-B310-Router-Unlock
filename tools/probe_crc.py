#!/usr/bin/env python3
"""Probe the checksum table in a Balong section header."""
import struct, sys, binascii

def crc16(data, poly, init, refin=False, refout=False, xorout=0):
    def rev(x, bits):
        r = 0
        for i in range(bits):
            r = (r << 1) | ((x >> i) & 1)
        return r
    crc = init
    for b in data:
        if refin:
            b = rev(b, 8)
        crc ^= b << 8
        for _ in range(8):
            crc = ((crc << 1) ^ poly) & 0xFFFF if crc & 0x8000 else (crc << 1) & 0xFFFF
    if refout:
        crc = rev(crc, 16)
    return crc ^ xorout

# classic variants over "123456789": CCITT-FALSE 0x29B1, XMODEM 0x31C3, MODBUS 0x4B37, X25 0x906E, ARC 0xBB3D
ALGOS = {
    "ccitt-false": (0x1021, 0xFFFF, False, False, 0),
    "xmodem":      (0x1021, 0x0000, False, False, 0),
    "modbus":      (0x8005, 0xFFFF, True,  True,  0),
    "x25":         (0x1021, 0xFFFF, True,  True,  0xFFFF),
    "arc":         (0x8005, 0x0000, True,  True,  0),
    "kermit":      (0x1021, 0x0000, True,  True,  0),
}
for n,(p,i,ri,ro,x) in ALGOS.items():
    print(n, hex(crc16(b"123456789", p, i, ri, ro, x)))

def main(path, soff):
    d = open(path, "rb").read()
    hdrlen, = struct.unpack_from("<I", d, soff+4)
    dlen, = struct.unpack_from("<I", d, soff+0x18)
    stype, = struct.unpack_from("<I", d, soff+0x14)
    nblk = (dlen + 4095)//4096
    table = d[soff+0x60:soff+hdrlen]
    print(f"type=0x{stype:x} dlen=0x{dlen:x} blocks={nblk} hdrlen=0x{hdrlen:x} table={len(table)} extra={(len(table)-2*nblk)}")
    pre = d[soff+0x5c:soff+0x60]
    print("bytes@0x5c:", pre.hex(" "), "LE u32", hex(struct.unpack("<I",pre)[0]))
    tab = [struct.unpack_from("<H", table, 2*i)[0] for i in range(nblk)]
    tail = table[2*nblk:]
    print("first table entries:", [hex(x) for x in tab[:8]])
    print("tail:", tail.hex(" "))
    data = d[soff+hdrlen: soff+hdrlen+dlen]
    blk = data[:4096]
    for n,(p,i,ri,ro,x) in ALGOS.items():
        v = crc16(blk, p, i, ri, ro, x)
        print(f"  {n}: {v:#06x}  match={v in tab[:8]} le_bytes={struct.pack('<H',v).hex()}")
    print("  table[0] le bytes:", struct.pack("<H", tab[0]).hex())
    # check zlib crc32 of block
    print("  crc32 blk:", hex(binascii.crc32(blk) & 0xffffffff))
    print("  crc32 all:", hex(binascii.crc32(data) & 0xffffffff))

if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2], 0) if len(sys.argv) > 2 else 0x5C)
