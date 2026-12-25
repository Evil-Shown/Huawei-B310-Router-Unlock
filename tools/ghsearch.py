#!/usr/bin/env python3
import json, sys, urllib.request, urllib.parse
UA = "Mozilla/5.0"
for q in sys.argv[1:]:
    url = "https://api.github.com/search/repositories?q=" + urllib.parse.quote(q) + "&per_page=10"
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/vnd.github+json"})
    try:
        d = json.loads(urllib.request.urlopen(req, timeout=25).read())
        print(f"== {q}: total {d.get('total_count')}")
        for r in d.get("items", [])[:10]:
            print("  -", r["full_name"], "|", (r.get("description") or "")[:100], "|", r.get("size"), "KB")
    except Exception as e:
        print("ERR", q, e)
