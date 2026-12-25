#!/usr/bin/env python3
"""Download a list of raw GitHub files into a local mirror dir (for reading/reference)."""
import sys, os, urllib.request, pathlib

base = sys.argv[1]  # e.g. https://raw.githubusercontent.com/WunderWungiel/huawei-b310s-root/main/
out = pathlib.Path(sys.argv[2])
paths = sys.argv[3:]
for p in paths:
    url = base + p
    dst = out / p
    dst.parent.mkdir(parents=True, exist_ok=True)
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        data = urllib.request.urlopen(req, timeout=40).read()
        dst.write_bytes(data)
        print(f"{len(data):>9}  {p}")
    except Exception as e:
        print("ERR", p, e)
