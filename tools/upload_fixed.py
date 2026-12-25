#!/usr/bin/env python3
"""Login + upload to the B310s-927 WebUI local-update endpoint using the exact browser token method.

Browser behavior on this firmware (verified from live /js/main.js and /js/update_local.js):
  * Form upload posts multipart fields: csrf_token='csrf:'+token, cur_path='OU:'+filename, uploadfile=<file>
  * It does NOT send the __RequestVerificationToken HTTP header on the form submit (tokens are single-use;
    sending both consumes the token twice -> server resets the connection).
  * Fresh tokens for an authenticated session come from GET /api/webserver/SesTokInfo (TokInfo) with the
    session cookie (same as main.js refreshToken()).

Usage (prompts for router password without echoing):
  python -I tools/upload_fixed.py <firmware.bin>            # tiny probe first, then real upload if probe passes CSRF
  python -I tools/upload_fixed.py --probe-only <firmware.bin>  # only the 2KB probe (never flashable)
"""
import base64
import getpass
import hashlib
import os
import re
import sys
import time
import urllib.error
import urllib.request
import uuid

BASE = "http://192.168.8.1"


def tag(xml_text, name):
    m = re.search(rf"<{name}>(.*?)</{name}>", xml_text, re.S)
    return m.group(1) if m else ""


def b64_sha256(text):
    h = hashlib.sha256(text.encode("utf-8")).hexdigest()
    return base64.b64encode(h.encode("ascii")).decode("ascii")


def http(req, timeout=30):
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, dict(r.getheaders()), r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers.items()), e.read().decode("utf-8", "replace")


def get_session_token(cookie):
    req = urllib.request.Request(BASE + "/api/webserver/SesTokInfo")
    if cookie:
        req.add_header("Cookie", cookie)
    st, hdrs, body = http(req, timeout=10)
    ses = tag(body, "SesInfo") or cookie
    tok = tag(body, "TokInfo")
    if not tok:
        raise RuntimeError(f"no TokInfo in SesTokInfo (HTTP {st}): {body}")
    return ses, tok


def multipart(fields, data_bytes, fname):
    boundary = "----B310Upload" + uuid.uuid4().hex
    nl = b"\r\n"
    buf = bytearray()
    for k, v in fields.items():
        buf += b"--" + boundary.encode() + nl
        buf += f'Content-Disposition: form-data; name="{k}"'.encode() + nl + nl
        buf += str(v).encode("utf-8") + nl
    buf += b"--" + boundary.encode() + nl
    buf += f'Content-Disposition: form-data; name="uploadfile"; filename="{fname}"'.encode() + nl
    buf += b"Content-Type: application/octet-stream" + nl + nl
    buf += data_bytes + nl
    buf += b"--" + boundary.encode() + b"--" + nl
    return bytes(buf), boundary


def do_upload(cookie, token, file_bytes, fname, label):
    body, boundary = multipart(
        {"csrf_token": "csrf:" + token, "cur_path": "OU:" + fname}, file_bytes, fname
    )
    req = urllib.request.Request(BASE + "/api/filemanager/upload", data=body, method="POST")
    req.add_header("Content-Type", f"multipart/form-data; boundary={boundary}")
    req.add_header("Cookie", cookie)
    req.add_header("Referer", BASE + "/html/update_local.html")
    print(f"\n[{label}] POST /api/filemanager/upload ({len(body):,} bytes, form csrf_token only)...", flush=True)
    try:
        st, hdrs, text = http(req, timeout=300)
        print(f"[{label}] HTTP {st}")
        for k, v in hdrs.items():
            if k.lower() in ("content-type", "content-length", "__requestverificationtoken", "connection"):
                print(f"  {k}: {v}")
        print(f"[{label}] body: {text.strip()}")
        return st, text
    except Exception as e:
        print(f"[{label}] EXCEPTION {type(e).__name__}: {e}")
        return -1, ""


def poll_status(cookie, seconds=30):
    print("Polling OnlineUpdateStatus...")
    deadline = time.time() + seconds
    last = None
    while time.time() < deadline:
        try:
            req = urllib.request.Request(BASE + "/api/monitoring/check-notifications")
            req.add_header("Cookie", cookie)
            st, hdrs, body = http(req, timeout=10)
            val = tag(body, "OnlineUpdateStatus")
            if val != last:
                print(f"  OnlineUpdateStatus={val} (code in XML: {body.strip()[:200]})")
                last = val
        except Exception as e:
            print(f"  poll exception (router may be rebooting): {type(e).__name__}: {e}")
            return
        time.sleep(3)


def main():
    args = sys.argv[1:]
    probe_only = "--probe-only" in args
    args = [a for a in args if a != "--probe-only"]
    if not args:
        print(__doc__)
        sys.exit(2)
    fpath = args[0]
    fsize = os.path.getsize(fpath)
    print(f"Target file: {fpath} ({fsize:,} bytes)")

    # 1. Fresh session + login (password_type 4)
    cookie, tok = get_session_token(None)
    pw = getpass.getpass("Router admin password (input hidden): ")
    pw_hash = b64_sha256("admin" + b64_sha256(pw) + tok)
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        "<request><Username>admin</Username><Password>" + pw_hash + "</Password>"
        "<password_type>4</password_type></request>"
    ).encode("utf-8")
    req = urllib.request.Request(BASE + "/api/user/login", data=xml, method="POST")
    req.add_header("Cookie", cookie)
    req.add_header("__RequestVerificationToken", tok)
    req.add_header("Content-Type", "application/x-www-form-urlencoded; charset=UTF-8")
    st, hdrs, body = http(req, timeout=15)
    print("Login HTTP", st, body.strip())
    if "<response>OK</response>" not in body:
        print("LOGIN FAILED — stop.")
        sys.exit(1)
    sc = hdrs.get("Set-Cookie") or hdrs.get("set-cookie") or ""
    m = re.search(r"(SessionID=[^;]+)", sc)
    if m:
        cookie = m.group(1)
    del pw

    # verify authenticated
    req = urllib.request.Request(BASE + "/api/user/state-login")
    req.add_header("Cookie", cookie)
    st, hdrs, body = http(req, timeout=10)
    print("state-login:", body.strip())
    if tag(body, "State") != "0":
        print("Session not authenticated — stop.")
        sys.exit(1)

    # confirm localupdate_enabled via module-switch (fresh token for header GET)
    _, mtok = get_session_token(cookie)
    req = urllib.request.Request(BASE + "/api/global/module-switch")
    req.add_header("Cookie", cookie)
    req.add_header("__RequestVerificationToken", mtok)
    st, hdrs, body = http(req, timeout=10)
    print("module-switch localupdate_enabled:", tag(body, "localupdate_enabled"), "(module-switch status check code:", tag(body, "code"), ")")

    # 2. Safe 2KB dummy probe to verify CSRF token works on this endpoint
    _, ptok = get_session_token(cookie)
    st, resp = do_upload(cookie, ptok, b"\x00" * 2048, "probe_dummy.bin", "2KB PROBE")
    if st != 200 or "125003" in resp or "125002" in resp:
        print("\nProbe did NOT pass CSRF cleanly — STOPPING, real firmware NOT uploaded.")
        sys.exit(1)
    print("\nProbe reached the server and got a real XML reply (no CSRF reset).")
    if probe_only:
        poll_status(cookie, 15)
        return

    # 3. Real single upload with a fresh token
    _, rtok = get_session_token(cookie)
    with open(fpath, "rb") as f:
        fdata = f.read()
    fname = os.path.basename(fpath)
    st, resp = do_upload(cookie, rtok, fdata, fname, "REAL UPLOAD")
    poll_status(cookie, 60)


if __name__ == "__main__":
    main()
