#!/usr/bin/env python3
import struct, sys

MAGIC = b"\x55\xaa\x5a\xa5"

def crc16_x25(data):
    crc = 0xFFFF
    for b in data:
        crc ^= b
        for _ in range(8):
            crc = (crc >> 1) ^ 0x8408 if crc & 1 else crc >> 1
    return crc ^ 0xFFFF

def sections(d):
    off = 0x5C
    out = []
    while off + 0x60 <= len(d) and d[off:off+4] == MAGIC:
        hdrlen, = struct.unpack_from("<I", d, off+4)
        stype, dlen = struct.unpack_from("<II", d, off+0x14)
        out.append((off, hdrlen, stype, dlen))
        data_off = off + hdrlen
        off = (data_off + dlen + 3) & ~3
    return out

def main(path):
    d = open(path, "rb").read()
    print("size", hex(len(d)))
    for (off, hdrlen, stype, dlen) in sections(d):
        table = d[off+0x60:off+hdrlen]
        nblk = (dlen + 4095)//4096
        tab = [struct.unpack_from("<H", table, 2*i)[0] for i in range(nblk)]
        tail = struct.unpack_from("<H", table, 2*nblk)[0]
        extra = table[2*nblk:]
        data = d[off+hdrlen: off+hdrlen+dlen]
        data_crc = crc16_x25(data)
        hdr_without_tail = d[off:off+hdrlen-2]
        hdr_crc = crc16_x25(hdr_without_tail)
        # block check
        blocks_ok = 0
        blocks_zero = 0
        for i in range(nblk):
            blk = data[i*4096:(i+1)*4096]
            if len(blk) == 4096:
                c = crc16_x25(blk)
                if c == tab[i]: blocks_ok += 1
            elif tab[i] == 0:
                blocks_zero += 1
        print(f"off=0x{off:x} type=0x{stype:x} dlen=0x{dlen:x} nblk={nblk} hdrlen=0x{hdrlen:x} hdr[5c:60]={d[off+0x5c:off+0x60].hex(' ')} tail=0x{tail:04x} extra={extra.hex(' ')} data_crc=0x{data_crc:04x} hdrcrc=0x{hdr_crc:04x} blocks_ok={blocks_ok}/{nblk-1} partial_zero={blocks_zero}")

if __name__ == "__main__":
    main(sys.argv[1])
