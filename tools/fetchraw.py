#!/usr/bin/env python3
"""Fetch a text file from raw.githubusercontent.com and print it."""
import sys, urllib.request
url = sys.argv[1]
req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
try:
    print(urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "replace"))
except Exception as e:
    print("ERR", e)
