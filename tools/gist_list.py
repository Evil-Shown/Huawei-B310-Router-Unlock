#!/usr/bin/env python3
"""List gist firmware URLs matching a pattern, and HEAD-check them."""
import sys, re, urllib.request
gist = "https://gist.githubusercontent.com/ValdikSS/f0f0d5ab9444b74ffedb7a41572bbbb5/raw"
txt = urllib.request.urlopen(urllib.request.Request(gist, headers={"User-Agent":"Mozilla/5.0"}), timeout=30).read().decode("utf-8","replace")
pat = sys.argv[1] if len(sys.argv) > 1 else "B310s-927"
for line in txt.splitlines():
    if pat in line:
        print(line.strip())
print("---- 21.333 lines ----")
for line in txt.splitlines():
    if "333" in line and "B310" in line:
        print(line.strip())
# head-check first B310s-927 url
urls = [l.strip() for l in txt.splitlines() if pat in l and l.strip().startswith("http")]
if urls:
    u = urls[-1]
    print("HEAD", u)
    req = urllib.request.Request(u, method="HEAD", headers={"User-Agent":"Mozilla/5.0"})
    try:
        r = urllib.request.urlopen(req, timeout=30)
        print(r.status, dict(r.headers))
    except Exception as e:
        print("ERR", e)
