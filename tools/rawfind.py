#!/usr/bin/env python3
"""Search extracted trees for byte patterns, print (file, offset)."""
import sys, pathlib

pat = sys.argv[1].encode()
roots = sys.argv[2:]
for root in roots:
    for p in pathlib.Path(root).rglob("*"):
        if not p.is_file(): continue
        try: d = p.read_bytes()
        except Exception: continue
        i = d.find(pat)
        if i >= 0:
            print(f"{p}: {i:#x} (x{d.count(pat)})")
