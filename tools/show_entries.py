#!/usr/bin/env python3
import sys
sys.path.insert(0, "/mnt/c/Users/TUF/Desktop/Temp/b310-firmware/tools")
from cpio_info import parse_cpio

for path in sys.argv[1:]:
    d = open(path, "rb").read()
    ents, end = parse_cpio(d)
    print("==", path, "entries", len(ents))
    for e in ents[:6] + ents[-4:]:
        print(f"  {e['name']:30s} ino={e['ino']} mode={oct(e['mode'])} uid={e['uid']} gid={e['gid']} nlink={e['nlink']} mtime={e['mtime']} size={e['fsize']}")
    inos = [e["ino"] for e in ents]
    print("  max ino", max(inos), "mtime sample", ents[3]["mtime"], ents[4]["mtime"])
    for nm in ("etc/autorun.sh", "bin/webserver", "webroot", "config"):
        for e in ents:
            if e["name"] == nm:
                print(f"  >> {nm}: ino={e['ino']} mode={oct(e['mode'])} uid={e['uid']} gid={e['gid']} nlink={e['nlink']} mtime={e['mtime']} size={e['fsize']}")
