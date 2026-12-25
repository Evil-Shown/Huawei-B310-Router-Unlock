#!/usr/bin/env python3
"""Tiny DuckDuckGo HTML search helper: python3 ddg.py "query" [n]"""
import sys, urllib.request, urllib.parse, re, html

def search(q, n=10):
    url = "https://html.duckduckgo.com/html/?q=" + urllib.parse.quote(q)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"})
    try:
        t = urllib.request.urlopen(req, timeout=25).read().decode("utf-8", "replace")
    except Exception as e:
        print("ERR", e); return
    links = re.findall(r'class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>', t)
    snips = re.findall(r'class="result__snippet"[^>]*>(.*?)</a>', t)
    for i, (u, ti) in enumerate(links[:n]):
        title = html.unescape(re.sub("<.*?>", "", ti))
        u = html.unescape(u)
        m = re.search(r"uddg=([^&]+)", u)
        if m: u = urllib.parse.unquote(m.group(1))
        sn = html.unescape(re.sub("<.*?>", "", snips[i])) if i < len(snips) else ""
        print(f"{i+1}. {title}\n   {u}\n   {sn[:240]}")

if __name__ == "__main__":
    search(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 10)
