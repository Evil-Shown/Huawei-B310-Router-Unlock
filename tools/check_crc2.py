#!/usr/bin/env python3
import struct, sys

def crc16_x25(data, init=0xFFFF, xorout=0xFFFF):
    crc = init
    for b in data:
        crc ^= b
        for _ in range(8):
            crc = (crc >> 1) ^ 0x8408 if crc & 1 else crc >> 1
    return crc ^ xorout

def crc16_ccitt(data, init=0xFFFF):
    crc = init
    for b in data:
        crc ^= b << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) & 0xFFFF if crc & 0x8000 else (crc << 1) & 0xFFFF
    return crc

def main(path):
    d = open(path, "rb").read()
    off = 0x5C
    print("pkg header [0:0x5c]:", d[:0x5c].hex(" "))
    while off + 0x60 <= len(d) and d[off:off+4] == b"\x55\xaa\x5a\xa5":
        hdrlen, = struct.unpack_from("<I", d, off+4)
        stype, dlen = struct.unpack_from("<II", d, off+0x14)
        nblk = (dlen + 4095)//4096
        table = d[off+0x60:off+hdrlen]
        tab = [struct.unpack_from("<H", table, 2*i)[0] for i in range(nblk+1)]
        data = d[off+hdrlen: off+hdrlen+dlen]
        ok = True
        bad = []
        for i in range(nblk):
            blk = data[i*4096:(i+1)*4096]
            c = crc16_x25(blk)
            if c != tab[i+1]:
                ok = False
                bad.append((i, hex(c), hex(tab[i+1])))
        lo, hi = struct.unpack_from("<HH", d, off+0x5c)
        h = d[off:off+hdrlen]
        cands = {
            "crc(0..0x5c)": crc16_x25(h[:0x5c]),
            "crc(0..0x60)": crc16_x25(h[:0x60]),
            "crc(0x62..end)": crc16_x25(h[0x62:]),
            "crc(0x60..end)": crc16_x25(h[0x60:]),
            "crc(0x04..0x5c)": crc16_x25(h[4:0x5c]),
            "ccitt(0..0x5c)": crc16_ccitt(h[:0x5c]),
            "ccitt(0x62..)": crc16_ccitt(h[0x62:]),
        }
        match = [k for k,v in cands.items() if v == lo]
        print(f"type=0x{stype:x} dlen=0x{dlen:x} nblk={nblk} tab0=0x{tab[0]:04x} lo=0x{lo:04x} hi=0x{hi:04x} blocks_ok={ok} bad={bad[:3]} match={match}")
        if not ok:
            print("   cands:", {k: hex(v) for k,v in cands.items()})
        off = (off + hdrlen + dlen + 3) & ~3

if __name__ == "__main__":
    main(sys.argv[1])
