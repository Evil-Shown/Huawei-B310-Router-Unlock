#!/usr/bin/env python3
"""Carve gzip members from a blob, decompress, report whether cpio and save to files."""
import sys, zlib, pathlib

def carve(path, outdir):
    d = open(path, "rb").read()
    out = pathlib.Path(outdir); out.mkdir(parents=True, exist_ok=True)
    i = 0; n = 0
    while True:
        j = d.find(b"\x1f\x8b\x08", i)
        if j < 0: break
        try:
            dec = zlib.decompressobj(16 + zlib.MAX_WBITS)
            data = dec.decompress(d[j:])
            consumed = len(d[j:]) - len(dec.unused_data)
            if len(data) > 16:
                tag = "cpio" if data[:6] == b"070701" else ("gzip" if data[:2] == b"\x1f\x8b" else "raw")
                fn = out / f"gz_{n:02d}_{j:x}_{tag}.bin"
                fn.write_bytes(data)
                print(f"{fn.name}: comp {consumed} -> {len(data)} {tag} first16={data[:16].hex()}")
                n += 1
            i = j + max(consumed, 3)
        except Exception as e:
            i = j + 3
    print("carved", n)

if __name__ == "__main__":
    carve(sys.argv[1], sys.argv[2])
