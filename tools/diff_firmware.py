#!/usr/bin/env python3
"""Deep-verify the built firmware: re-extract sections and diff against base."""
import pathlib, sys, hashlib
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from balong import parse, crc16_x25
from cpio_info import parse_cpio

base = pathlib.Path(sys.argv[1]).read_bytes()
out = pathlib.Path(sys.argv[2]).read_bytes()
bp, op = parse(base), parse(out)
print("section count", len(bp.sections), len(op.sections))
for i, (a, b) in enumerate(zip(bp.sections, op.sections)):
    same = a.data == b.data
    print(f"#{i} type=0x{a.stype:06x} len {len(a.data):,} -> {len(b.data):,} same={same} header_same={a.hdr == b.hdr}")

# cpio-level diffs for the two changed sections
def cpio_map(data):
    ents, end = parse_cpio(data)
    return {e["name"]: e for e in ents}, data[end:]

for i in (8, 9):
    am, at = cpio_map(bp.sections[i].data)
    bm, bt = cpio_map(op.sections[i].data)
    added = [n for n in bm if n not in am]
    removed = [n for n in am if n not in bm]
    changed = [n for n in am if n in bm and am[n]["body"] != bm[n]["body"]]
    print(f"\nsection #{i}: entries {len(am)} -> {len(bm)}; added={added}; removed={removed}; changed={changed}")
    for n in changed:
        print(f"  changed {n}: {len(am[n]['body'])} -> {len(bm[n]['body'])} bytes; mode {oct(am[n]['mode'])} -> {oct(bm[n]['mode'])}")
    for n in added:
        print(f"  added {n}: {len(bm[n]['body'])} bytes mode {oct(bm[n]['mode'])} ino {bm[n]['ino']}")

# byte-level CRC recomputation against the raw output (independent)
off = 0x5C
import struct
for idx, s in enumerate(op.sections):
    hl = struct.unpack_from("<I", out, off+4)[0]
    dl = struct.unpack_from("<I", out, off+0x18)[0]
    tab = out[off+0x60:off+hl]
    data = out[off+hl:off+hl+dl]
    ok = all(struct.unpack_from("<H", tab, 2+2*k)[0] == crc16_x25(data[k*4096:(k+1)*4096]) for k in range((dl+4095)//4096))
    print(f"raw section {idx}: hdrlen=0x{hl:x} dlen=0x{dl:x} blocks_ok={ok}")
    off = (off + hl + dl + 3) & ~3
print("end off == file len:", off == len(out), hex(off), hex(len(out)))
