#!/usr/bin/env python3
"""Diagnostic single upload to the B310s-927 WebUI local-update endpoint.

Reuses an authenticated browser session (cookie + CSRF token read from the
logged-in page), uploads the firmware ONCE via POST /api/filemanager/upload,
and prints the FULL raw response (status, headers, body) plus a short
OnlineUpdateStatus poll. No retry. Reads creds from a json file so the session
cookie never lands on the command line.

creds json: {"cookie": "SessionID=...", "token": "<TokInfo>"}
"""
import json, sys, time, urllib.request, urllib.error, os, uuid, re, hashlib, base64, getpass

BASE = "http://192.168.8.1"

def multipart(fields, fpath, filefield="uploadfile"):
    boundary = "----b310diag" + uuid.uuid4().hex
    nl = b"\r\n"
    buf = bytearray()
    for k, v in fields.items():
        buf += b"--" + boundary.encode() + nl
        buf += f'Content-Disposition: form-data; name="{k}"'.encode() + nl + nl
        buf += str(v).encode() + nl
    fname = os.path.basename(fpath)
    buf += b"--" + boundary.encode() + nl
    buf += f'Content-Disposition: form-data; name="{filefield}"; filename="{fname}"'.encode() + nl
    buf += b"Content-Type: application/octet-stream" + nl + nl
    with open(fpath, "rb") as f:
        buf += f.read()
    buf += nl + b"--" + boundary.encode() + b"--" + nl
    return bytes(buf), boundary

def _tag(xml_text, name):
    m = re.search(rf"<{name}>(.*?)</{name}>", xml_text, re.S)
    return m.group(1) if m else ""

def _b64_sha256(text):
    h = hashlib.sha256(text.encode("utf-8")).hexdigest()
    return base64.b64encode(h.encode("ascii")).decode("ascii")

def login_session(user="admin"):
    r = urllib.request.urlopen(BASE + "/api/webserver/SesTokInfo", timeout=10)
    xml = r.read().decode("utf-8", "replace")
    ses = _tag(xml, "SesInfo")
    tok = _tag(xml, "TokInfo")
    if not ses or not tok:
        raise RuntimeError(f"Failed to get SesTokInfo: {xml}")
    pw = getpass.getpass(f"Router password for '{user}': ")
    pw_hash = _b64_sha256(user + _b64_sha256(pw) + tok)
    body = (
        f'<?xml version="1.0" encoding="UTF-8"?>'
        f"<request><Username>{user}</Username><Password>{pw_hash}</Password>"
        f"<password_type>4</password_type></request>"
    ).encode("utf-8")
    req = urllib.request.Request(BASE + "/api/user/login", data=body, method="POST")
    req.add_header("Cookie", ses)
    req.add_header("__RequestVerificationToken", tok)
    req.add_header("Content-Type", "application/x-www-form-urlencoded; charset=UTF-8")
    resp = urllib.request.urlopen(req, timeout=10)
    resp_xml = resp.read().decode("utf-8", "replace")
    if "<response>OK</response>" not in resp_xml:
        raise RuntimeError(f"Login failed: {resp_xml}")
    set_cookie = resp.headers.get("Set-Cookie", "")
    m = re.search(r"(SessionID=[^;]+)", set_cookie)
    cookie = m.group(1) if m else ses
    new_tok = resp.headers.get("__RequestVerificationToken")
    if not new_tok:
        tr = urllib.request.Request(BASE + "/api/webserver/token")
        tr.add_header("Cookie", cookie)
        txml = urllib.request.urlopen(tr, timeout=10).read().decode("utf-8", "replace")
        new_tok = _tag(txml, "token") or tok
    sr = urllib.request.Request(BASE + "/api/user/state-login")
    sr.add_header("Cookie", cookie)
    sxml = urllib.request.urlopen(sr, timeout=10).read().decode("utf-8", "replace")
    if _tag(sxml, "State") != "0":
        raise RuntimeError(f"Not authenticated after login (State != 0): {sxml}")
    ur = urllib.request.Request(BASE + "/html/update_local.html")
    ur.add_header("Cookie", cookie)
    uhtml = urllib.request.urlopen(ur, timeout=10).read().decode("utf-8", "replace")
    cm = re.search(r'<meta\s+name=["\']csrf_token["\']\s+content=["\']([^"\']+)["\']', uhtml, re.I)
    if cm:
        new_tok = cm.group(1)
    elif "#" in new_tok:
        new_tok = new_tok.split("#", 1)[0]
    print("Login verified (State=0).")
    return cookie, new_tok

def main():
    args = sys.argv[1:]
    if len(args) >= 2 and args[0] == "--login":
        user = "admin"
        if len(args) >= 4 and args[1] == "--user":
            user = args[2]
            fpath = args[3]
        else:
            fpath = args[1]
        cookie, token = login_session(user)
    elif len(args) >= 2:
        creds = json.load(open(args[0]))
        fpath = args[1]
        cookie, token = creds["cookie"], creds["token"]
    else:
        print("Usage: upload_diag.py <creds.json> <firmware.bin> | --login [--user admin] <firmware.bin>")
        sys.exit(2)
    fname = os.path.basename(fpath)
    body, boundary = multipart(
        {"csrf_token": "csrf:" + token, "cur_path": "OU:" + fname}, fpath)
    req = urllib.request.Request(BASE + "/api/filemanager/upload", data=body, method="POST")
    req.add_header("Content-Type", f"multipart/form-data; boundary={boundary}")
    req.add_header("Cookie", cookie)
    req.add_header("__RequestVerificationToken", token)
    req.add_header("Referer", BASE + "/html/update_local.html")
    print(f"== uploading {fname} ({len(body):,} bytes incl. multipart) — single attempt ==")
    try:
        r = urllib.request.urlopen(req, timeout=180)
        status = r.status
        hdrs = dict(r.getheaders())
        text = r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        status = e.code
        hdrs = dict(e.headers.items())
        text = e.read().decode("utf-8", "replace")
    print("HTTP status:", status)
    print("Response headers:")
    for k, v in hdrs.items():
        print(f"  {k}: {v}")
    print("Response body (verbatim):")
    print(text)
    # poll OnlineUpdateStatus a few times
    print("\n== OnlineUpdateStatus poll (10x, 3s) ==")
    for i in range(10):
        try:
            pr = urllib.request.Request(BASE + "/api/monitoring/check-notifications")
            pr.add_header("Cookie", cookie)
            t = urllib.request.urlopen(pr, timeout=10).read().decode("utf-8", "replace")
            import re
            st = (re.search(r"<OnlineUpdateStatus>(.*?)</OnlineUpdateStatus>", t) or [None, "?"])[1]
            print(f"  t+{i*3:2d}s OnlineUpdateStatus={st}")
        except Exception as e:
            print(f"  t+{i*3:2d}s poll error: {e}")
        time.sleep(3)

if __name__ == "__main__":
    main()
