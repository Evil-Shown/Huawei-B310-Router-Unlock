#!/usr/bin/env python3
"""HEAD-check all B310s-927 URLs from the ValdikSS gist, and variants."""
import sys, urllib.request, re
gist = "https://gist.githubusercontent.com/ValdikSS/f0f0d5ab9444b74ffedb7a41572bbbb5/raw"
txt = urllib.request.urlopen(urllib.request.Request(gist, headers={"User-Agent":"Mozilla/5.0"}), timeout=30).read().decode("utf-8","replace")
urls = [l.strip() for l in txt.splitlines() if "B310s-927" in l and l.strip().startswith("http")]

def head(u):
    for variant in (u, u.replace(":8180", ""), u.replace("http://", "https://")):
        req = urllib.request.Request(variant, method="HEAD", headers={"User-Agent":"Mozilla/5.0"})
        try:
            r = urllib.request.urlopen(req, timeout=20)
            return f"{r.status} {variant} len={r.headers.get('Content-Length')}"
        except Exception as e:
            last = str(e)
    return "FAIL " + last

for u in urls:
    print(head(u), "|", u.split("/")[-1])
