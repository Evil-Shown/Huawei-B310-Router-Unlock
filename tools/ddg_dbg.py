#!/usr/bin/env python3
import sys, urllib.request, urllib.parse
q = "huawei balong b310 firmware bin format"
url = "https://html.duckduckgo.com/html/?q=" + urllib.parse.quote(q)
req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120 Safari/537.36"})
try:
    r = urllib.request.urlopen(req, timeout=25)
    t = r.read().decode("utf-8", "replace")
    print("status", r.status, "len", len(t))
    print(t[:1500])
except Exception as e:
    print("ERR", repr(e))
