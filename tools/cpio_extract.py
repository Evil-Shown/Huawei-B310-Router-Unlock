#!/usr/bin/env python3
"""Minimal newc cpio extractor (no external binaries). Writes files, symlinks as .SYMLINK.txt."""
import sys, os, pathlib

def parse_hex(b):
    return int(b.decode("ascii"), 16)

def read_cpio(data, outdir, skip=0, max_entries=20000):
    out = pathlib.Path(outdir); out.mkdir(parents=True, exist_ok=True)
    off = skip; n = 0
    while off + 110 <= len(data):
        if data[off:off+6] != b"070701":
            print("  [stop] bad magic at", off); break
        h = data[off+6:off+110]
        ino = parse_hex(h[0:8]); mode = parse_hex(h[8:16]); uid = parse_hex(h[16:24]); gid = parse_hex(h[24:32])
        nlink = parse_hex(h[32:40]); mtime = parse_hex(h[40:48]); fsize = parse_hex(h[48:56])
        dmaj = parse_hex(h[56:64]); dmin = parse_hex(h[64:72]); rdevmaj = parse_hex(h[72:80]); rdevmin = parse_hex(h[80:88])
        namesize = parse_hex(h[88:96]); chksum = parse_hex(h[96:104])
        name = data[off+110:off+110+namesize-1].decode("utf-8", "replace")
        off += 110 + namesize
        off = (off + 3) & ~3
        body = data[off:off+fsize]
        off += fsize
        off = (off + 3) & ~3
        if name == "TRAILER!!!":
            break
        p = out / name.lstrip("/")
        ftype = mode & 0o170000
        if ftype == 0o040000:
            p.mkdir(parents=True, exist_ok=True)
        elif ftype == 0o120000:
            link = body.decode("utf-8", "replace")
            p.parent.mkdir(parents=True, exist_ok=True)
            (p.parent / (p.name + ".SYMLINK.txt")).write_text(link)
        elif ftype == 0o100000:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(body)
            os.chmod(p, mode & 0o777)
        elif ftype == 0o020000:
            p.parent.mkdir(parents=True, exist_ok=True)
            (p.parent / (p.name + ".DEV.txt")).write_text(f"char {dmaj}:{dmin} mode {oct(mode)}")
        elif ftype == 0o060000:
            p.parent.mkdir(parents=True, exist_ok=True)
            (p.parent / (p.name + ".DEV.txt")).write_text(f"blk {dmaj}:{dmin} mode {oct(mode)}")
        else:
            p.parent.mkdir(parents=True, exist_ok=True)
            (p.parent / (p.name + ".OTHER.txt")).write_text(f"mode {oct(mode)}")
        n += 1
        if n >= max_entries: break
    print(f"  extracted {n} entries to {outdir}; consumed {off}/{len(data)} bytes")

if __name__ == "__main__":
    data = open(sys.argv[1], "rb").read()
    read_cpio(data, sys.argv[2])
