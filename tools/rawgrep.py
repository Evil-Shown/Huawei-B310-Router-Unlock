#!/usr/bin/env python3
"""Grep raw bytes for keywords in extracted sections and list hits with context."""
import sys, re, os

def find(path, patterns, ctx=60, limit=40):
    d = open(path, "rb").read()
    n = 0
    for pat in patterns:
        for m in re.finditer(pat, d, re.I):
            s = max(0, m.start()-ctx); e = min(len(d), m.end()+ctx)
            chunk = d[s:e]
            txt = "".join(chr(c) if 32 <= c < 127 else "." for c in chunk)
            print(f"  [{os.path.basename(path)}@{m.start():#x}] {txt}")
            n += 1
            if n >= limit: return

if __name__ == "__main__":
    pats = [p.encode() for p in sys.argv[2:]]
    find(sys.argv[1], pats)
