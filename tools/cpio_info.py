#!/usr/bin/env python3
"""Inspect newc cpio: list entries, types, trailing data; also verify a rebuild is byte-identical."""
import sys, struct, pathlib

HDR = 110

def parse_cpio(data, start=0):
    off = start
    entries = []
    while off + HDR <= len(data):
        magic = data[off:off+6]
        if magic != b"070701":
            raise ValueError(f"bad magic at {off:#x}: {magic!r}")
        f = [int(data[off+6+8*i:off+6+8*(i+1)], 16) for i in range(13)]
        (ino, mode, uid, gid, nlink, mtime, fsize, dmaj, dmin, rdevmaj, rdevmin, namesize, chksum) = f
        name = data[off+HDR:off+HDR+namesize-1].decode("utf-8", "replace")
        p = off + HDR + namesize
        p = (p + 3) & ~3
        body = data[p:p+fsize]
        p2 = (p + fsize + 3) & ~3
        entries.append(dict(off=off, hdr=data[off:off+HDR], name=name, ino=ino, mode=mode, uid=uid, gid=gid, nlink=nlink,
                            mtime=mtime, fsize=fsize, dmaj=dmaj, dmin=dmin, rdevmaj=rdevmaj, rdevmin=rdevmin,
                            namesize=namesize, chksum=chksum, body=body, pad=data[p+fsize:p2]))
        off = p2
        if name == "TRAILER!!!":
            break
    return entries, off

def build_cpio(entries, tail=b""):
    out = bytearray()
    for e in entries:
        name = e["name"].encode() + b"\0"
        hdr = b"070701" + b"".join(f"{x:08X}".encode() for x in (
            e["ino"], e["mode"], e["uid"], e["gid"], e["nlink"], e["mtime"], len(e["body"]),
            e.get("dmaj", 0), e.get("dmin", 0), e.get("rdevmaj", 0), e.get("rdevmin", 0), len(name), e.get("chksum", 0)))
        out += hdr + name
        while len(out) % 4: out += b"\0"
        out += e["body"]
        while len(out) % 4: out += b"\0"
    out += tail
    return bytes(out)

def inspect(path):
    d = open(path, "rb").read()
    entries, end = parse_cpio(d)
    print(f"{path}: {len(entries)} entries, parsed {end} of {len(d)} bytes; tail {len(d)-end} bytes")
    for e in entries:
        t = e["mode"] & 0o170000
        if t not in (0o040000, 0o100000, 0o120000):
            print("  special:", e["name"], oct(e["mode"]), "dev", e["dmaj"], e["dmin"], e["rdevmaj"], e["rdevmin"], "size", e["fsize"])
    # roundtrip test: rebuild and compare
    rebuilt = build_cpio(entries, d[end:])
    print("  roundtrip identical:", rebuilt == d, "rebuilt len", len(rebuilt), "orig", len(d))
    first = entries[0]
    print("  first entry:", first["name"], oct(first["mode"]), "size", first["fsize"], "ino", first["ino"])
    tr = entries[-1]
    print("  trailer:", tr["name"], oct(tr["mode"]), "ino", tr["ino"], "tail len", len(d)-end, "tail bytes", d[end:end+32].hex())

if __name__ == "__main__":
    for p in sys.argv[1:]:
        inspect(p)
