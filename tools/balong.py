#!/usr/bin/env python3
"""Huawei Balong UPDATE package (B310s-927) reader / builder.

Layout (as reverse-engineered from two vendor packages, both 2014 and 2018 builds):

  file  := prefix[0x5C] + section*
  prefix: u32 = 9 (then zero padding to 0x5C)

  section := fixed_header[0x60] + crc_table[2 + 2*nblk] + data[dlen] + pad(0..3 to 4-byte alignment)

  fixed_header (little endian):
    0x00  magic        0x55AA5AA5 ("55 aa 5a a5" on disk)
    0x04  u32          header length = 0x60 + 2 + 2*nblk
    0x08  u32          1
    0x0C  char[8]      hw id, "HWEW11.1"
    0x14  u32          section type (0x010000 ptable, 0x090000 kernel, 0x110000 fastboot,
                       0x220000 vxworks, 0x230000 m3image, 0x240000 dsp, 0x250000 nv,
                       0x590000 system(/system), 0x5a0000 app(/app), 0x200000 oeminfo?)
    0x18  u32          data length
    0x1C  char[16]     date  "YYYY.MM.DD"
    0x2C  char[16]     time  "HH:MM:SS"
    0x3C  char[32]     version string ":BV7R11C:xx.xxx.xx.xx.xxx"
    0x5C  u16          unknown (kept as-is from the vendor image)
    0x5E  u16          0x1000 (block size)
  crc_table:
    0x60  u16          0x0000 (reserved)
    0x62  u16[nblk]    CRC-16/X25 of each 4 KiB block of data (last block may be short)
                       X25 = poly 0x1021 reflected (0x8408), init 0xFFFF, xorout 0xFFFF
"""
import struct, sys

MAGIC = b"\x55\xaa\x5a\xa5"
PREFIX_LEN = 0x5C
U16 = struct.Struct("<H")
U32 = struct.Struct("<I")


def crc16_x25(data: bytes) -> int:
    crc = 0xFFFF
    for b in data:
        crc ^= b
        for _ in range(8):
            crc = (crc >> 1) ^ 0x8408 if crc & 1 else crc >> 1
    return crc ^ 0xFFFF


class Section:
    __slots__ = ("hdr", "data")

    def __init__(self, hdr: bytes, data: bytes):
        assert len(hdr) == 0x60, len(hdr)
        self.hdr = bytes(hdr)
        self.data = bytes(data)

    # -- fixed header accessors ------------------------------------------------
    @property
    def stype(self): return U32.unpack_from(self.hdr, 0x14)[0]

    @property
    def dlen(self): return U32.unpack_from(self.hdr, 0x18)[0]

    @property
    def version(self): return self.hdr[0x3C:0x5C].split(b"\0")[0].decode("ascii", "replace")

    @property
    def nblk(self): return (len(self.data) + 4095) // 4096

    @property
    def hdrlen(self): return 0x60 + 2 + 2 * self.nblk

    def header_bytes(self) -> bytes:
        """Rebuild the full header (fixed part + header CRC + block CRC table).

        The u16 at 0x5c is CRC-16/X25 over hdr[0:0x62] with hdr[0x5c:0x5e] zeroed
        (includes the two zero reserved bytes at 0x60..0x62). Verified against all
        vendor headers and against webserver/update validator (0xbbd4 in update).
        """
        h = bytearray(self.hdr)
        U32.pack_into(h, 0x04, self.hdrlen)
        U32.pack_into(h, 0x18, len(self.data))
        U16.pack_into(h, 0x5C, 0)
        hdr_crc = crc16_x25(bytes(h) + b"\0\0")
        U16.pack_into(h, 0x5C, hdr_crc)
        out = bytes(h) + b"\0\0"  # 0x60 u16 reserved
        d = self.data
        for i in range(0, len(d), 4096):
            out += U16.pack(crc16_x25(d[i:i + 4096]))
        return out

    def to_bytes(self) -> bytes:
        b = self.header_bytes() + self.data
        if len(b) % 4:
            b += b"\0" * (4 - len(b) % 4)
        return b

    def verify(self):
        """Return list of problems (empty == ok)."""
        probs = []
        if U32.unpack_from(self.hdr, 0x18)[0] != len(self.data):
            probs.append("dlen field != len(data)")
        if self.hdr[0:4] != MAGIC:
            probs.append("bad magic")
        table_ok = True
        for i in range(0, len(self.data), 4096):
            if (i + 4096) <= len(self.data):
                pass
        # full check done by Package.verify (needs raw table); here check regenerated header vs original size
        return probs


class Package:
    def __init__(self, prefix: bytes, sections: list):
        assert len(prefix) == PREFIX_LEN
        self.prefix = bytes(prefix)
        self.sections = sections

    def to_bytes(self) -> bytes:
        return self.prefix + b"".join(s.to_bytes() for s in self.sections)

    def verify(self, raw: bytes = None) -> list:
        """Verify structure & CRCs against raw package bytes (if given) or self."""
        if raw is None:
            raw = self.to_bytes()
        probs = []
        if raw[:PREFIX_LEN] != self.prefix:
            probs.append("prefix mismatch")
        off = PREFIX_LEN
        for idx, s in enumerate(self.sections):
            if raw[off:off + 4] != MAGIC:
                probs.append(f"section {idx}: magic not at 0x{off:x}")
                break
            hdrlen = U32.unpack_from(raw, off + 4)[0]
            dlen = U32.unpack_from(raw, off + 0x18)[0]
            if hdrlen >= 0x62 and raw[off + 0x5E:off + 0x62]:
                hb = bytearray(raw[off:off + 0x62])
                stored_hc = U16.unpack_from(hb, 0x5C)[0]
                hb[0x5C:0x5E] = b"\0\0"
                if crc16_x25(bytes(hb)) != stored_hc:
                    probs.append(f"section {idx}: header crc at 0x5c mismatch (0x{stored_hc:04x})")
            nblk = (dlen + 4095) // 4096
            if hdrlen != 0x60 + 2 + 2 * nblk:
                probs.append(f"section {idx}: hdrlen 0x{hdrlen:x} != 0x{0x60 + 2 + 2 * nblk:x}")
            tab = raw[off + 0x60: off + hdrlen]
            if tab[:2] != b"\0\0":
                probs.append(f"section {idx}: table reserved u16 != 0 ({tab[:2].hex()})")
            data = raw[off + hdrlen: off + hdrlen + dlen]
            for bi, i in enumerate(range(0, dlen, 4096)):
                stored = U16.unpack_from(tab, 2 + 2 * bi)[0]
                calc = crc16_x25(data[i:i + 4096])
                if stored != calc:
                    probs.append(f"section {idx}: crc block {bi} stored 0x{stored:04x} calc 0x{calc:04x}")
                    if len(probs) > 8:
                        return probs
            off = (off + hdrlen + dlen + 3) & ~3
        if off != len(raw):
            probs.append(f"trailing bytes: parsed 0x{off:x}, file 0x{len(raw):x}")
        return probs

    def summary(self):
        lines = []
        names = {0x010000: "ptable", 0x020000: "?", 0x090000: "kernel", 0x110000: "fastboot",
                 0x200000: "oeminfo?", 0x220000: "vxworks", 0x230000: "m3image", 0x240000: "dsp",
                 0x250000: "nv", 0x590000: "system(app)", 0x5a0000: "app(om)"}
        for i, s in enumerate(self.sections):
            lines.append(f"  #{i} type=0x{s.stype:06x} {names.get(s.stype, '?'):12s} len=0x{len(s.data):x} ({len(s.data):,}) ver={s.version}")
        lines.append(f"  total size {len(self.prefix) + sum(len(s.to_bytes()) for s in self.sections):,}")
        return "\n".join(lines)


def parse(raw: bytes) -> Package:
    assert raw[:PREFIX_LEN] == b"\x09" + b"\0" * (PREFIX_LEN - 1), "unexpected package prefix"
    sections = []
    off = PREFIX_LEN
    while off + 0x60 <= len(raw):
        if raw[off:off + 4] != MAGIC:
            raise ValueError(f"expected magic at 0x{off:x}")
        hdrlen = U32.unpack_from(raw, off + 4)[0]
        dlen = U32.unpack_from(raw, off + 0x18)[0]
        hdr = raw[off:off + 0x60]
        data = raw[off + hdrlen: off + hdrlen + dlen]
        sections.append(Section(hdr, data))
        off = (off + hdrlen + dlen + 3) & ~3
    if off != len(raw):
        raise ValueError(f"trailing bytes at 0x{off:x} (file len 0x{len(raw):x})")
    return Package(raw[:PREFIX_LEN], sections)


if __name__ == "__main__":
    for p in sys.argv[1:]:
        raw = open(p, "rb").read()
        pkg = parse(raw)
        print(f"== {p} ({len(raw):,} bytes)")
        print(pkg.summary())
        probs = pkg.verify(raw)
        rt = pkg.to_bytes() == raw
        print(f"  CRC verify: {'OK' if not probs else probs[:5]}")
        print(f"  rebuild == original: {rt}")
