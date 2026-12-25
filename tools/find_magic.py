#!/usr/bin/env python3
"""Find files containing the package magic or keywords in the extracted trees."""
import sys, pathlib

needles = {
    b"\x55\xaa\x5a\xa5": "magic",
    b"local update": "local update",
    b"Local Update": "Local Update",
    b"localupdate": "localupdate",
    b"LocalUpdate": "LocalUpdate",
}
roots = sys.argv[1:]
for root in roots:
    for p in pathlib.Path(root).rglob("*"):
        if not p.is_file(): continue
        try: d = p.read_bytes()
        except Exception: continue
        for nd, name in needles.items():
            if nd in d:
                print(f"{p}: {name} at {d.find(nd):#x}")
