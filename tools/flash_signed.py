#!/usr/bin/env python3
"""ONE-SHOT flash of the signed B310s-927 Option-A firmware via the WebUI local-update API.

Usage (run on the PC connected to the router; prompts for the router admin password once, hidden):
    python -I tools/flash_signed.py
    python -I tools/flash_signed.py --image release\\B310-927_OPTIONA_UNLOCK_21.333.01.00.393.bin --sha256 <sha256>

Options:
    --image PATH     firmware image to flash (default: the personal Option-A v2 image)
    --sha256 HEX     expected SHA-256 of that image (default: matches the personal v2 image)

What it does
  1. Verifies the staged image's SHA-256 (aborts if changed).
  2. Logs in to http://192.168.8.1 (admin, password_type=4) and checks device identity:
     HardwareVersion must be WL1B310TM and DeviceName must contain B310 (refuses other routers).
  3. Uploads the image ONCE via POST /api/filemanager/upload
     (multipart fields csrf_token=csrf:<TokInfo>, cur_path=OU:<filename>, uploadfile=<image>,
      no __RequestVerificationToken header on the form POST -- the combination verified on this WebUI).
  4. Polls OnlineUpdateStatus / CurrentComponentStatus, waits through the reboot, then reports:
     final status, SoftwareVersion, WebUIVersion and whether TCP 23 (telnet) is open.
  5. NEVER retries an upload. On any failure it stops and reports what the device said.

Exit codes: 0 = flashed + telnet reachable; 2 = preflight/identity/upload error (nothing flashed);
            3 = device rejected the image (status 70/80, still on stock); 4 = timed out / unknown.
"""
import base64
import getpass
import hashlib
import os
import re
import socket
import sys
import time
import urllib.error
import urllib.request
import uuid

BASE = os.environ.get("B310_BASE", "http://192.168.8.1")
HOST = os.environ.get("B310_HOST", "192.168.8.1")
TELNET_PORT = int(os.environ.get("B310_TELNET_PORT", "23"))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IMAGE = os.path.join(ROOT, "build", "sign", "B310-927_OPTIONA_SIGNED_393_v2.bin")
EXPECTED_SHA256 = "f4d8a96e5a42aff18b9c855e852c93632c3ab4c2474ab0d6b89d5ff0d28fa116"
EXPECTED_HW = "WL1B310TM"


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


def api_get(path, cookie, token=None):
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
        raise RuntimeError(f"login failed (HTTP {st}): {text.strip()[:200]}")
    sc = hdrs.get("Set-Cookie") or hdrs.get("set-cookie") or ""
    m = re.search(r"(SessionID=[^;]+)", sc)
    if m:
        cookie = m.group(1)
    return cookie


def is_authenticated(cookie):
    try:
        _, _, b = api_get("/api/user/state-login", cookie)
        return tag(b, "State") == "0"
    except Exception:
        return False


def device_info(cookie):
    st, _, b = api_get("/api/device/information", cookie)
    if st != 200:
        raise RuntimeError(f"device/information HTTP {st}")
    return {k: tag(b, k) for k in (
        "DeviceName", "HardwareVersion", "SoftwareVersion", "WebUIVersion",
        "SerialNumber", "Imei", "MacAddress1", "workmode")}


def get_notification_status(cookie):
    try:
        st, _, b = api_get("/api/monitoring/check-notifications", cookie)
        if st == 200:
            return tag(b, "OnlineUpdateStatus") or "?"
        return "HTTP" + str(st)
    except Exception as e:
        return "UNREACHABLE"


def get_update_status():
    try:
        _, tok = fetch_tok(None)
        st, _, b = api_get("/api/online-update/status", None, tok)
        if st == 200 and "<response>" in b:
            return tag(b, "CurrentComponentStatus") or "?", tag(b, "TotalComponents"), tag(b, "DownloadProgress")
        return "HTTP" + str(st), "", ""
    except Exception as e:
        return "UNREACHABLE", type(e).__name__, ""


def tcp_port_open(host, port, timeout=3):
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def multipart(fields, data_bytes, fname):
    boundary = "----B310Flash" + uuid.uuid4().hex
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


def upload_once(cookie, fpath):
    fname = os.path.basename(fpath)
    with open(fpath, "rb") as f:
        data = f.read()
    _, tok = fetch_tok(cookie)
    body, bnd = multipart({"csrf_token": "csrf:" + tok, "cur_path": "OU:" + fname}, data, fname)
    req = urllib.request.Request(BASE + "/api/filemanager/upload", data=body, method="POST")
    req.add_header("Content-Type", f"multipart/form-data; boundary={bnd}")
    req.add_header("Cookie", cookie)
    req.add_header("Referer", BASE + "/html/update_local.html")
    print(f"Uploading {fname} ({len(data):,} bytes; request {len(body):,} bytes)...", flush=True)
    t0 = time.time()
    st, hdrs, text = http(req, timeout=420)
    print(f"Upload HTTP {st} after {time.time()-t0:.1f}s; body: {text.strip()[:200]}", flush=True)
    return st, text


def poll_after_upload(cookie, seconds=150):
    """Watch update status. Returns one of: PROGRESS, REJECTED, UNREACHABLE, UNKNOWN."""
    deadline = time.time() + seconds
    last_n = last_c = None
    started = time.time()
    progress_codes = {"60", "90", "100"}
    reject_codes = {"70", "80"}
    while time.time() < deadline:
        ns = get_notification_status(cookie)
        cs, tc, dp = get_update_status()
        if (ns, cs, tc, dp) != (last_n, last_c, tc, dp):
            print(f"  t+{int(time.time()-started):3d}s  OnlineUpdateStatus={ns}  CurrentComponentStatus={cs} "
                  f"TotalComponents={tc} DownloadProgress={dp}", flush=True)
            last_n, last_c = ns, cs
        if ns == "UNREACHABLE" or cs == "UNREACHABLE":
            return "PROGRESS"  # upload ack'd, router went away -> rebooting
        if ns in progress_codes or cs in progress_codes:
            return "PROGRESS"
        if ns in reject_codes or cs in reject_codes:
            return "REJECTED"
        time.sleep(2)
    return "UNKNOWN"


def wait_for_reboot(cookie, password, timeout=480):
    """Wait until the router drops (or finishes) and comes back; returns final cookie/status info."""
    t0 = time.time()
    went_down = False
    time.sleep(8)
    while time.time() - t0 < timeout:
        try:
            _, tok = fetch_tok(None)
            up = True
        except Exception:
            up = False
        if not up:
            if not went_down:
                print(f"  t+{int(time.time()-t0):3d}s  router unreachable (rebooting...)", flush=True)
            went_down = True
        else:
            status = get_notification_status(cookie)
            cs, _, _ = get_update_status()
            print(f"  t+{int(time.time()-t0):3d}s  reachable  OnlineUpdateStatus={status} CurrentComponentStatus={cs}", flush=True)
            # Give the post-boot services a few seconds after the first sign of life.
            if went_down or time.time() - t0 > 60:
                if status not in ("60",) and cs not in ("60",):
                    res = ck_after_reboot(password, status)
                    if res:
                        return res
        time.sleep(5)
    return None


def ck_after_reboot(password, last_status):
    for attempt in range(6):
        try:
            ck = login(password)
            if is_authenticated(ck):
                return ck, get_notification_status(ck)
        except Exception as e:
            print(f"  post-reboot login attempt {attempt+1}: {type(e).__name__}: {e}", flush=True)
        time.sleep(5)
    return None


def _parse_cli():
    image_path, expected_sha = IMAGE, EXPECTED_SHA256.lower()
    args = sys.argv[1:]
    i = 0
    while i < len(args):
        if args[i] == "--image" and i + 1 < len(args):
            image_path = os.path.abspath(args[i + 1]); i += 2
        elif args[i] == "--sha256" and i + 1 < len(args):
            expected_sha = args[i + 1].strip().lower(); i += 2
        else:
            i += 1
    return image_path, expected_sha


def main():
    image_path, expected_sha = _parse_cli()
    print("=" * 72)
    print("B310s-927 Option-A signed firmware -- one-shot WebUI local update")
    print("=" * 72)
    if not os.path.isfile(image_path):
        print("ERROR: image not found:", image_path)
        sys.exit(2)
    with open(image_path, "rb") as f:
        image_bytes = f.read()
    sha = hashlib.sha256(image_bytes).hexdigest()
    print(f"Image : {image_path}\nSize  : {len(image_bytes):,} bytes\nSHA-256: {sha}")
    if sha != expected_sha:
        print(f"ERROR: image SHA-256 does not match expected {expected_sha}. Refusing to flash.")
        sys.exit(2)

    password = os.environ.get("B310_ADMIN_PW") or getpass.getpass("Router admin password (input hidden): ")

    print("\n[1/6] Contacting router and logging in...")
    try:
        cookie = login(password)
    except Exception as e:
        print("ERROR:", e)
        sys.exit(2)
    if not is_authenticated(cookie):
        print("ERROR: login did not produce an authenticated session.")
        sys.exit(2)

    print("[2/6] Device identity guard...")
    info = device_info(cookie)
    print(f"  DeviceName={info['DeviceName']!r} HardwareVersion={info['HardwareVersion']!r} "
          f"SoftwareVersion={info['SoftwareVersion']!r} WebUIVersion={info['WebUIVersion']!r}")
    model, hw = info["DeviceName"], info["HardwareVersion"]
    serial = info.get("SerialNumber", "")
    imei = info.get("Imei", "")
    print(f"  SerialNumber={serial!r} IMEI={imei!r} MAC={info.get('MacAddress1')!r}")
    if hw != EXPECTED_HW or "B310" not in model:
        print(f"ERROR: WRONG DEVICE (expected Huawei B310* / {EXPECTED_HW}, got {model!r} / {hw!r}). Refusing upload.")
        sys.exit(2)
    if info["WebUIVersion"] != "17.100.09.00.03":
        print(f"  WARNING: WebUIVersion is {info['WebUIVersion']!r}, signing profile used 17.100.09.00.03")

    print("[3/6] Checking local-update state...")
    _, mtok = fetch_tok(cookie)
    st, _, b = api_get("/api/global/module-switch", cookie, mtok)
    print(f"  module-switch HTTP {st}, localupdate_enabled={tag(b, 'localupdate_enabled')!r}")
    ns0 = get_notification_status(cookie)
    cs0, tc0, _ = get_update_status()
    print(f"  pre-upload: OnlineUpdateStatus={ns0} CurrentComponentStatus={cs0} TotalComponents={tc0}")
    if cs0 in ("30", "60"):
        print("ERROR: an update appears to be in progress already. Refusing to upload.")
        sys.exit(2)

    print("[4/6] Uploading ONCE (this can take 1-3 minutes; do NOT unplug power)...")
    try:
        st, text = upload_once(cookie, image_path)
    except Exception as e:
        print(f"ERROR during upload: {type(e).__name__}: {e}")
        print("No retry is attempted. Check the router before doing anything else.")
        sys.exit(4)
    if st != 200 or "<response>OK</response>" not in text:
        print("ERROR: upload was not accepted. NOT flashing anything; no retry attempted.")
        sys.exit(2)

    print("[5/6] Upload accepted. Watching update status...")
    result = poll_after_upload(cookie, seconds=150)
    if result == "REJECTED":
        print("\nDevice REJECTED the image during staging. Waiting 5s to confirm it is unchanged...")
        time.sleep(5)
        try:
            cookie = login(password)
            info = device_info(cookie)
            print(f"  Device still reachable: SoftwareVersion={info['SoftwareVersion']!r} "
                  f"DeviceName={info['DeviceName']!r} HW={info['HardwareVersion']!r}")
            print(f"  OnlineUpdateStatus={get_notification_status(cookie)}")
        except Exception as e:
            print("  (device not answering login now:", type(e).__name__, ")")
        sys.exit(3)
    if result == "UNKNOWN":
        print("ERROR: status did not settle within the window. Do NOT re-upload; check the router.")
        sys.exit(4)

    print("[6/6] Waiting for reboot and post-flash verification...")
    res = wait_for_reboot(cookie, password)
    if not res:
        print("ERROR: router did not come back within the wait window. Do NOT unplug immediately; "
              "check LEDs, then re-run this script's verification logic or report output.")
        sys.exit(4)
    ck, final_status = res
    print(f"\nRouter is back. Final OnlineUpdateStatus={final_status}")
    try:
        info = device_info(ck)
        print(f"  DeviceName={info['DeviceName']!r} HardwareVersion={info['HardwareVersion']!r}")
        print(f"  SoftwareVersion={info['SoftwareVersion']!r} WebUIVersion={info['WebUIVersion']!r}")
        print(f"  SerialNumber={info['SerialNumber']!r} IMEI={info['Imei']!r} MAC={info['MacAddress1']!r}")
    except Exception as e:
        print("  could not read device information:", e)
        info = {}

    telnet_open = False
    for _ in range(8):
        telnet_open = tcp_port_open(HOST, TELNET_PORT)
        if telnet_open:
            break
        time.sleep(3)
    print(f"  TCP 23 (telnet) reachable: {'YES' if telnet_open else 'NO'}")

    print("\n" + "=" * 72)
    if final_status in ("90", "100") or (telnet_open and info.get("SoftwareVersion", "").startswith("21.321")):
        print("FLASH SUCCEEDED (status 90/100 or new 21.321 image + telnet up).")
        cred = os.path.join(ROOT, "build", "sign", "FLASH_CREDENTIALS.txt")
        if os.path.isfile(cred) and "B310-927_OPTIONA_SIGNED_393_v2" in os.path.basename(image_path):
            print(f"Telnet credentials are in: {cred}")
        else:
            print("Telnet login: root / changeme-b310  (default password of the public release image)")
        print("NEXT STEP: run  python -I tools\\nv_unlock.py --reboot  (it will back up NV 8268 first;"
              " type UNLOCK to write and REBOOT when asked).")
        sys.exit(0)
    elif final_status in ("70", "80"):
        print("FLASH REJECTED AFTER REBOOT (OnlineUpdateStatus=%s). The device stayed on its previous "
              "firmware. Do NOT retry blindly." % final_status)
        sys.exit(3)
    else:
        print(f"UNEXPECTED POST-FLASH STATE (OnlineUpdateStatus={final_status}, telnet={'up' if telnet_open else 'down'}).")
        print("Report this output before doing anything else.")
        sys.exit(4)


if __name__ == "__main__":
    main()
