#!/usr/bin/env python3
"""Compute cl_CRC16 (libwebsdk) and cl_crc32 over sample buffers, compare with header lo field."""
import struct, sys
from elftools.elf.elffile import ELFFile

_map = []
def elf_read(path, addr, n):
    if not _map:
        elf = ELFFile(open(path, "rb"))
        for seg in elf.iter_segments():
            if seg["p_type"] == "PT_LOAD":
                _map.append((seg["p_vaddr"], seg["p_filesz"], seg.data()))
    out = bytearray()
    for i in range(n):
        a = addr + i
        for va, sz, data in _map:
            if va <= a < va + sz:
                out.append(data[a - va]); break
        else:
            out.append(0)
    return bytes(out)

def cl_crc16_table(so):
    # table base computed from disasm: r4 = (0x1c2cc+4)+0x312ad
    base = (0x1c2cc + 4) + 0x312ad
    raw = elf_read(so, base, 65536*4)
    return [struct.unpack_from("<H", raw, 4*i)[0] for i in range(65536)]

def cl_crc16(data, tab):
    crc = 0
    for b in data:
        r5 = (crc << 8) & 0xffff
        crc = tab[b ^ (crc >> 8)] ^ r5
    return crc

def main(so, binpath):
    tab = cl_crc16_table(so)
    d = open(binpath, "rb").read()
    off = 0x5C
    while off + 0x60 <= len(d) and d[off:off+4] == b"\x55\xaa\x5a\xa5":
        hdrlen, = struct.unpack_from("<I", d, off+4)
        stype, dlen = struct.unpack_from("<II", d, off+0x14)
        lo, hi = struct.unpack_from("<HH", d, off+0x5c)
        data = d[off+hdrlen:off+hdrlen+dlen]
        v = cl_crc16(data, tab)
        print(f"type=0x{stype:x} dlen=0x{dlen:x} lo=0x{lo:04x} cl_crc16(data)=0x{v:04x} match={v==lo}")
        off = (off + hdrlen + dlen + 3) & ~3

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
