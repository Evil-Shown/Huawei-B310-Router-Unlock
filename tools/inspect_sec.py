#!/usr/bin/env python3
import sys, os
for p in sys.argv[1:]:
    try:
        d = open(p, "rb").read()
    except FileNotFoundError:
        print("missing", p); continue
    i = d.find(b"070701")
    print(f"== {p} len={len(d)} first070701={i} first32={d[:32].hex(' ')}")
