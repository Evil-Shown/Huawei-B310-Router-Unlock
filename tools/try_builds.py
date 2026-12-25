#!/usr/bin/env python3
"""Test Option-A container variants through the verified working local-update upload flow.

- Prompts for router password once (or uses env B310_ADMIN_PW).
- Hard model/HW guard before every upload (must be B310s-927 / WL1B310TM).
- Upload uses form csrf_token=csrf:<TokInfo> ONLY (no __RequestVerificationToken header on form POST) --
  proven working: HTTP 200 <response>OK</response>.
- After each upload, polls /api/online-update/status every 2s and classifies:
    * status 60 / 90 / 100, or unreachable after progress => FLASHING/REBOOT -> STOP testing immediately
    * status 20 / 70 / 80 with TotalComponents=0 => rejected (nothing flashed) -> next candidate
- Maximum one pass per candidate, in a fixed order. Never retries.

Usage:
  python -I tools/try_builds.py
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
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

CANDIDATES = [
    ("HCRC A: header 0x5c CRC fixed + 512-aligned + version 21.333 headers",
     os.path.join(ROOT, "build", "B310-927_HCRC_393.bin")),
    ("HCRC B: header 0x5c CRC fixed + 512-aligned + version 21.321 headers",
     os.path.join(ROOT, "build", "B310-927_HCRC_321.bin")),
    ("HCRC C: header 0x5c CRC fixed + 512-aligned + version 21.333 + prefix 0d",
     os.path.join(ROOT, "build", "B310-927_HCRC_393_P0D.bin")),
]


def tag(xml_text, name):
    m = re.search(rf"<{name}>(.*?)</{name}>", xml_text, re.S)
    return m.group(1) if m else ""


def b64_sha256(text):
    h = hashlib.sha256(text.encode("utf-8")).hexdigest()
    return base64.b64encode(h.encode("ascii")).decode("ascii")


def http(req, timeout=20):
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, dict(r.getheaders()), r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers.items()), e.read().decode("utf-8", "replace")


def fetch_tok(cookie):
    req = urllib.request.Request(BASE + "/api/webserver/SesTokInfo")
    if cookie:
        req.add_header("Cookie", cookie)
    st, _, body = http(req, timeout=10)
    if st != 200:
        raise RuntimeError(f"SesTokInfo HTTP {st}")
    ses = tag(body, "SesInfo") or cookie
    tok = tag(body, "TokInfo")
    if not tok:
        raise RuntimeError("no TokInfo returned")
    return ses, tok


def api_get(path, cookie, token):
    req = urllib.request.Request(BASE + path)
    if cookie:
        req.add_header("Cookie", cookie)
    if token:
        req.add_header("__RequestVerificationToken", token)
    return http(req, timeout=10)


def login(password):
    cookie, tok = fetch_tok(None)
    pw_hash = b64_sha256("admin" + b64_sha256(password) + tok)
    body = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        "<request><Username>admin</Username><Password>" + pw_hash + "</Password>"
        "<password_type>4</password_type></request>"
    ).encode("utf-8")
    req = urllib.request.Request(BASE + "/api/user/login", data=body, method="POST")
    req.add_header("Cookie", cookie)
    req.add_header("__RequestVerificationToken", tok)
    req.add_header("Content-Type", "application/x-www-form-urlencoded; charset=UTF-8")
    st, hdrs, text = http(req, timeout=15)
    if st != 200 or "<response>OK</response>" not in text:
        raise RuntimeError(f"login failed (HTTP {st}): {text.strip()}")
    sc = hdrs.get("Set-Cookie") or hdrs.get("set-cookie") or ""
    m = re.search(r"(SessionID=[^;]+)", sc)
    if m:
        cookie = m.group(1)
    return cookie


def ensure_auth(cookie, password):
    try:
        _, _, b = api_get("/api/user/state-login", cookie, None)
        if tag(b, "State") == "0":
            return cookie
    except Exception:
        pass
    print("Session expired -> re-authenticating with saved password...")
    return login(password)


def check_device_identity(cookie):
    _, _, b = api_get("/api/device/information", cookie, None)
    model = tag(b, "DeviceName") or tag(b, "model") or tag(b, "Model")
    hw = tag(b, "HardwareVersion")
    sw = tag(b, "SoftwareVersion")
    print(f"  identity check: DeviceName={model!r} HardwareVersion={hw!r} SoftwareVersion={sw!r}")
    if hw != "WL1B310TM" or "B310" not in model:
        raise RuntimeError(f"WRONG DEVICE! Expected B310s-927 / WL1B310TM, got {model} / {hw}. Refusing upload.")


def multipart(fields, data_bytes, fname):
    boundary = "----B310Try" + uuid.uuid4().hex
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


def get_update_status():
    # token-only or cookie-only GET; use fresh SesTokInfo token like web UI
    try:
        _, tok = fetch_tok(None)
        st, _, b = api_get("/api/online-update/status", None, tok)
        if st == 200 and "<response>" in b:
            return tag(b, "CurrentComponentStatus"), tag(b, "TotalComponents"), tag(b, "DownloadProgress")
        return "HTTP" + str(st), "", ""
    except Exception as e:
        return "UNREACHABLE", type(e).__name__, str(e)[:60]


def upload_one(cookie, fpath):
    fname = os.path.basename(fpath)
    with open(fpath, "rb") as f:
        data = f.read()
    _, tok = fetch_tok(cookie)
    body, bnd = multipart({"csrf_token": "csrf:" + tok, "cur_path": "OU:" + fname}, data, fname)
    req = urllib.request.Request(BASE + "/api/filemanager/upload", data=body, method="POST")
    req.add_header("Content-Type", f"multipart/form-data; boundary={bnd}")
    req.add_header("Cookie", cookie)
    req.add_header("Referer", BASE + "/html/update_local.html")
    print(f"  uploading {fname} ({len(body):,} bytes)...", flush=True)
    st, hdrs, text = http(req, timeout=300)
    print(f"  upload HTTP {st}, body: {text.strip()}", flush=True)
    if st != 200 or "<response>OK</response>" not in text:
        return "UPLOAD_REJECTED"
    # poll up to 100s
    deadline = time.time() + 100
    fail_stable = 0
    last_sig = None
    saw_progress = False
    while time.time() < deadline:
        cs, tc, dp = get_update_status()
        sig = (cs, tc, dp)
        if sig != last_sig:
            print(f"    status: CurrentComponentStatus={cs} TotalComponents={tc} DownloadProgress={dp}", flush=True)
            last_sig = sig
        try:
            cs_i = int(cs)
        except ValueError:
            # Any loss of HTTP status response right after a valid upload: do NOT upload more.
            return "FLASHING_OR_REBOOT"
        if cs_i in (60, 90, 100):
            return "FLASHING_OR_SUCCESS"
        if cs_i == 30:
            saw_progress = True
        if cs_i in (10, 14, 20, 70, 80) and tc == "0":
            fail_stable += 1
            if fail_stable >= 6:
                return f"FAILED_OR_IDLE_STATUS_{cs_i}"
        else:
            fail_stable = 0
        time.sleep(1.5)
    return "TIMEOUT_STILL_30_OR_UNKNOWN"


def wait_for_reboot_back(timeout=420):
    print("\n*** Update appears to be PROGRESSING/FLASHING. Stopping all tests. ***")
    print("Waiting for router reboot (checking reachability every 15s, up to 7 min)...")
    t0 = time.time()
    went_down = False
    time.sleep(10)
    while time.time() - t0 < timeout:
        cs, _, _ = get_update_status()
        print(f"  t+{int(time.time()-t0)}s reachability/status: {cs}", flush=True)
        if cs == "UNREACHABLE":
            went_down = True
        elif went_down or time.time() - t0 > 60:
            # if back on HTTP and not stuck at 60
            if cs != "60":
                print("Router HTTP is answering again. Finish here; do NOT flash anything else.")
                return
        time.sleep(15)
    print("Router did not come back within window. Do NOT power off immediately; keep watching LEDs and report.")


def main():
    password = os.environ.get("B310_ADMIN_PW") or getpass.getpass("Router admin password (input hidden): ")
    for fpath in [c[1] for c in CANDIDATES]:
        if not os.path.isfile(fpath):
            print("MISSING FILE:", fpath)
            sys.exit(2)
        with open(fpath, "rb") as f:
            sha = hashlib.sha256(f.read()).hexdigest()
        print("Staged:", os.path.basename(fpath), f"sha256={sha}")

    cookie = login(password)
    print("Initial login OK.")

    for label, fpath in CANDIDATES:
        print("\n========================================")
        print("Testing", label)
        try:
            cookie = ensure_auth(cookie, password)
            check_device_identity(cookie)
        except Exception as e:
            print("ABORT:", e)
            sys.exit(1)
        res = upload_one(cookie, fpath)
        print(f"Result for {os.path.basename(fpath)}: {res}", flush=True)
        if res in ("FLASHING_OR_SUCCESS", "FLASHING_OR_REBOOT"):
            wait_for_reboot_back()
            return
        if res.startswith("TIMEOUT") or res == "UPLOAD_REJECTED" and False:
            # do not continue testing blind if state is unknown
            print("Stopping: status did not settle cleanly. Do not retry blindly; report this output.")
            return
        time.sleep(3)
        try:
            cookie = ensure_auth(cookie, password)
        except Exception as e:
            print("Post-failure session check failed (may be rebooting!):", e)
            wait_for_reboot_back()
            return

    print("\nAll three candidates were rejected by the update staging process.")
    print("Router left untouched on stock. Next step: decode why the update handler returns status 20 "
          "(package layout/C-version/11-section requirement), not transport.")


if __name__ == "__main__":
    main()
