#!/usr/bin/env python3
"""List files in a GitHub repo (default branch) with sizes."""
import json, sys, urllib.request, urllib.parse
UA = "Mozilla/5.0"
repo = sys.argv[1]
req = urllib.request.Request(f"https://api.github.com/repos/{repo}", headers={"User-Agent": UA})
meta = json.loads(urllib.request.urlopen(req, timeout=25).read())
branch = meta.get("default_branch", "master")
req = urllib.request.Request(f"https://api.github.com/repos/{repo}/git/trees/{branch}?recursive=1", headers={"User-Agent": UA})
tree = json.loads(urllib.request.urlopen(req, timeout=25).read())
print(f"== {repo} ({branch}) files: {len(tree.get('tree', []))} truncated={tree.get('truncated')}")
for t in tree.get("tree", []):
    if t["type"] == "blob":
        print(f"  {t.get('size', 0):>9}  {t['path']}")
