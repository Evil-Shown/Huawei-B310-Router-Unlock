#!/usr/bin/env python3
"""Read-only diagnostics: log in to the router, pull update/syslog logs and save them locally.

Usage: python -I tools/diag_logs.py

It prompts for the router admin password (hidden), refuses non-B310 devices, then:
  * saves device info + update status XML
  * calls GET /api/device/compresslogfile (WebUI "export logs" path) and downloads the returned LogPath
  * calls GET /api/syslog/querylog and POST /api/syslog/downlog, downloads syslog_export.log if served
  * extracts any zip/tar/gz log bundles and prints lines related to dload/update verification
Everything is saved under diagnostics/ (nothing is changed on the router).
"""
import base64
import getpass
import os
import re
import sys
import time
import urllib.error
import urllib.request
import uuid
import zipfile
import io
import gzip
import tarfile

BASE = os.environ.get("B310_BASE", "http://192.168.8.1")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "diagnostics")


def tag(xml, name):
    m = re.search(rf"<{name}>(.*?)</{name}>", xml, re.S)
    return m.group(1) if m else ""


def b64_sha256(s):
    return base64.b64encode(__import__("hashlib").sha256(s.encode()).hexdigest().encode()).decode()


def http(req, timeout=30):
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, dict(r.getheaders()), r.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers.items()), e.read()


def tok(cookie=None):
    req = urllib.request.Request(BASE + "/api/webserver/SesTokInfo")
    if cookie:
        req.add_header("Cookie", cookie)
    st, _, b = http(req, timeout=10)
    if st != 200:
        raise RuntimeError(f"SesTokInfo HTTP {st}")
    s = b.decode("utf-8", "replace")
    return tag(s, "SesInfo") or cookie, tag(s, "TokInfo")


def login(pw):
    cookie, t = tok()
    h = b64_sha256("admin" + b64_sha256(pw) + t)
    body = ('<?xml version="1.0" encoding="UTF-8"?><request><Username>admin</Username><Password>' + h +
            '</Password><password_type>4</password_type></request>').encode()
    req = urllib.request.Request(BASE + "/api/user/login", data=body, method="POST")
    req.add_header("Cookie", cookie)
    req.add_header("__RequestVerificationToken", t)
    req.add_header("Content-Type", "application/x-www-form-urlencoded; charset=UTF-8")
    st, hdrs, b = http(req, timeout=15)
    if st != 200 or b"<response>OK</response>" not in b:
        raise RuntimeError(f"login failed HTTP {st}: {b[:200]!r}")
    sc = hdrs.get("Set-Cookie") or hdrs.get("set-cookie") or ""
    m = re.search(r"(SessionID=[^;]+)", sc)
    if m:
        cookie = m.group(1)
    return cookie


def get_authed(cookie, path, timeout=20):
    _, t = tok(cookie)
    req = urllib.request.Request(BASE + path)
    req.add_header("Cookie", cookie)
    req.add_header("__RequestVerificationToken", t)
    return http(req, timeout=timeout)


def post_authed(cookie, path, xml_body, timeout=20):
    _, t = tok(cookie)
    req = urllib.request.Request(BASE + path, data=xml_body.encode(), method="POST")
    req.add_header("Cookie", cookie)
    req.add_header("__RequestVerificationToken", t)
    req.add_header("Content-Type", "application/x-www-form-urlencoded; charset=UTF-8")
    return http(req, timeout=timeout)


def save(name, data):
    os.makedirs(OUT, exist_ok=True)
    p = os.path.join(OUT, name)
    mode = "wb" if isinstance(data, (bytes, bytearray)) else "w"
    with open(p, mode) as f:
        f.write(data)
    print(f"  saved {name} ({len(data):,} bytes)")
    return p


KEYWORDS = re.compile(r"(dload|verify|webui|web feature|C ver|source ver|sign|signature|fail|error|"
                      r"current|target|update_state|update_info|hdrcrc|component|AUTH|auth)", re.I)


def scan_text(label, text):
    lines = [ln for ln in text.splitlines() if KEYWORDS.search(ln)]
    print(f"--- {label}: {len(text.splitlines())} lines, {len(lines)} matching keywords ---")
    for ln in lines[:120]:
        print("   ", ln[:300])


def scan_blob(name, blob):
    """Save, detect zip/tar/gz, extract text logs, scan keywords."""
    save(name, blob)
    texts = []
    try:
        if blob[:4] == b"PK\x03\x04":
            zf = zipfile.ZipFile(io.BytesIO(blob))
            print("  zip entries:", zf.namelist()[:30])
            for info in zf.infolist():
                if info.file_size < 4_000_000:
                    data = zf.read(info)
                    if data[:2] == b"\x1f\x8b":
                        try:
                            data = gzip.decompress(data)
                        except Exception:
                            pass
                    if b"\0" not in data[:4000]:
                        texts.append((info.filename, data.decode("utf-8", "replace")))
        elif blob[:2] == b"\x1f\x8b":
            texts.append((name, gzip.decompress(blob).decode("utf-8", "replace")))
        elif b"\0" not in blob[:4000]:
            texts.append((name, blob.decode("utf-8", "replace")))
        else:
            try:
                tf = tarfile.open(fileobj=io.BytesIO(blob))
                for m in tf.getmembers():
                    if m.isfile() and m.size < 4_000_000:
                        d = tf.extractfile(m).read()
                        if b"\0" not in d[:4000]:
                            texts.append((m.name, d.decode("utf-8", "replace")))
                print("  tar entries:", [m.name for m in tf.getmembers()][:30])
            except Exception:
                pass
    except Exception as e:
        print("  (bundle parse error:", type(e).__name__, e, ")")
    for nm, txt in texts:
        save(re.sub(r"[^A-Za-z0-9._-]", "_", os.path.basename(nm)) or "log.txt", txt)
        scan_text(nm, txt)


def main():
    print("=" * 72)
    print("B310s-927 read-only diagnostics (update/syslog logs)")
    print("=" * 72)
    print("Tip: also works after a status-70 rejection to show the dload verify lines.")
    pw = os.environ.get("B310_ADMIN_PW") or getpass.getpass("Router admin password (input hidden): ")
    cookie = login(pw)
    _, _, b = get_authed(cookie, "/api/device/information")
    info = b.decode("utf-8", "replace")
    save("device_information.xml", info)
    model, hw = tag(info, "DeviceName"), tag(info, "HardwareVersion")
    print(f"Device: {model!r} {hw!r} SW={tag(info,'SoftwareVersion')!r} WebUI={tag(info,'WebUIVersion')!r}")
    if hw != "WL1B310TM" or "B310" not in model:
        print("WRONG DEVICE - refusing to continue.")
        sys.exit(2)

    for path, name in [("/api/monitoring/check-notifications", "check_notifications.xml"),
                       ("/api/online-update/status", "online_update_status.xml"),
                       ("/api/syslog/querylog", "syslog_querylog.xml")]:
        try:
            st, _, d = get_authed(cookie, path)
            print(f"GET {path} -> HTTP {st}")
            save(name, d)
            txt = d.decode("utf-8", "replace")
            if "content" in txt and len(txt) > 500:
                scan_text("syslog querylog content", txt.replace(";", "\n"))
        except Exception as e:
            print(f"GET {path} failed: {e}")

    # 1) WebUI "export logs" path
    try:
        st, _, d = get_authed(cookie, "/api/device/compresslogfile", timeout=60)
        txt = d.decode("utf-8", "replace")
        print(f"GET /api/device/compresslogfile -> HTTP {st}: {txt[:300]!r}")
        save("compresslogfile.xml", txt)
        lp = tag(txt, "LogPath")
        if lp:
            url = lp if lp.startswith("http") else (BASE + ("" if lp.startswith("/") else "/") + lp)
            for with_tok in (False, True):
                req = urllib.request.Request(url)
                req.add_header("Cookie", cookie)
                if with_tok:
                    _, t = tok(cookie)
                    req.add_header("__RequestVerificationToken", t)
                st2, hdrs, blob = http(req, timeout=120)
                print(f"GET LogPath {url} -> HTTP {st2} ({len(blob)} bytes, {hdrs.get('Content-Type')})")
                if st2 == 200 and len(blob) > 100:
                    scan_blob("logbundle" + (os.path.splitext(lp)[1] or ".bin"), blob)
                    break
    except Exception as e:
        print("compresslogfile error:", type(e).__name__, e)

    # 2) syslog export
    try:
        st, _, d = post_authed(cookie, "/api/syslog/downlog",
                               "<request><language>en_us</language></request>")
        print(f"POST /api/syslog/downlog -> HTTP {st}: {d[:200]!r}")
        if st == 200 and b"OK" in d:
            for cand in ("/syslog_export.log", "/html/syslog_export.log", "/api/syslog/syslog_export.log"):
                req = urllib.request.Request(BASE + cand)
                req.add_header("Cookie", cookie)
                st2, hdrs, blob = http(req, timeout=60)
                print(f"GET {cand} -> HTTP {st2} ({len(blob)} bytes)")
                if st2 == 200 and len(blob) > 50 and not blob.lstrip().startswith(b"<"):
                    scan_blob("syslog_export.log", blob)
                    break
    except Exception as e:
        print("syslog downlog error:", type(e).__name__, e)

    print("\nDone. Diagnostics saved under:", OUT)
    print("Paste the keyword lines above (especially anything mentioning webui / c ver / sign / verify / fail).")


if __name__ == "__main__":
    main()
