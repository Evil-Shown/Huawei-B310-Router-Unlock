#!/usr/bin/env python3
"""Try multiple search endpoints and show whether results parse."""
import sys, urllib.request, urllib.parse, re, html, json

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9"})
    try:
        r = urllib.request.urlopen(req, timeout=25)
        return r.status, r.read().decode("utf-8", "replace")
    except Exception as e:
        return None, repr(e)

def ddg_lite(q):
    st, t = get("https://lite.duckduckgo.com/lite/?q=" + urllib.parse.quote(q))
    print("ddg lite status", st, len(t))
    links = re.findall(r'<a[^>]*class="result-link"[^>]*href="([^"]+)"[^>]*>(.*?)</a>', t)
    if not links:
        links = re.findall(r'<a rel="nofollow" href="([^"]+)"[^>]*>(.*?)</a>', t)
    for u, ti in links[:15]:
        print("  -", html.unescape(re.sub("<.*?>", "", ti))[:100], "|", u[:160])

def bing(q):
    st, t = get("https://www.bing.com/search?q=" + urllib.parse.quote(q) + "&count=20")
    print("bing status", st, len(t))
    items = re.findall(r'<li class="b_algo".*?<h2[^>]*><a[^>]*href="([^"]+)"[^>]*>(.*?)</a>', t, re.S)
    for u, ti in items[:15]:
        print("  -", html.unescape(re.sub("<.*?>", "", ti))[:100], "|", u[:160])

def gh_repos(q):
    st, t = get("https://api.github.com/search/repositories?q=" + urllib.parse.quote(q) + "&per_page=15")
    print("gh status", st)
    try:
        j = json.loads(t)
        for r in j.get("items", []):
            print("  -", r["full_name"], "|", (r.get("description") or "")[:110])
    except Exception as e:
        print("   parse err", t[:200])

if __name__ == "__main__":
    q = sys.argv[1]
    for fn in (ddg_lite, bing, gh_repos):
        try: fn(q)
        except Exception as e: print(fn.__name__, "fail", e)
