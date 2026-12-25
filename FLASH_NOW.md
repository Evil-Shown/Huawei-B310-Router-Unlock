# B310s-927 — signed Option-A flash + NV unlock (runbook)

## Flash image (final v2, signed with leaked Huawei v1.3 key)

- Path: `build/sign/B310-927_OPTIONA_SIGNED_393_v2.bin`
- Size: 57,871,284 bytes
- SHA-256: `f4d8a96e5a42aff18b9c855e852c93632c3ab4c2474ab0d6b89d5ff0d28fa116`
- Base: genuine `original/B310-927_U_UPDATE_21.321.03.00.306_AT_01.bin` (10 sections)
- Changes vs AT_01: only section 8 (`0x590000` system cpio):
  - `etc/autorun.sh` replaced with minimal root script (stock boot actions + guarded
    `/app/webroot/webui_init.sh` + passworded `busybox telnetd -l /bin/login`; no kmem patch, no adbd,
    no passwordless shell, no UI overlay)
  - `etc/passwd` + `etc/shadow` added (root hash for the per-flash telnet password)
  - all 10 section header version strings set to `:BV7R11C:21.333.01.00.393` (anti-downgrade)
  - re-signed with `s.exe -s ... private.key public.key -sv 1.3` (**NO `-i WEBUI:...`**)
- Why no `-i WEBUI`: the 927 AT_01 base has **no 0x5b0000 WEBUI component** (the repack stripped it,
  like genuine AT_01 whose wrapper has no WebUIVersion field). In `huaweidload`,
  `dload_check_component_type` sets the "has WebUI version" flag only when a 0x5b/0x55/0x56/0x5d
  component is present. Passing `-i WEBUI:...` without that component makes `dload_verify_webui_ver`
  reject with "webui img or version is not corresponding" -> OnlineUpdateStatus=70 after reboot
  (that is what happened to v1 `d9d6c2e1…`). Re-signing without `-i` gives an empty WebUIVersion in the
  wrapper, exactly like the genuine vendor-signed AT_01; the WebUI check then passes.
- Validation: `python -I tools/verify_signed.py build/sign/B310-927_OPTIONA_SIGNED_393_v2.bin`
  → all 10 header CRCs + block CRCs valid; key hash `778a8d17…`; all 10 section RSA signatures valid
  against SHA-256 of each section payload; wrapper shows `21.333.01.00.393`, `BV7R11C` (no WebUI field;
  byte-identical wrapper layout to genuine AT_01 except the version string). Strip+re-sign of stock AT_01
  with the same key/tool was byte-identical to the vendor file.
- Signing keys/tool: `keys/private.key`, `keys/public.key` (extracted from the signing tool archive;
  public key SHA-256 = `778a8d17…`), signer = `s.exe` from Bhaijan's signing kit (v1.3, Win32).
  Do NOT upload the keys anywhere.

## Flash (single attempt, one PowerShell command)

```powershell
cd C:\Users\TUF\Desktop\Temp\b310-firmware
python -I tools\flash_signed.py
```

- Prompts for the router **admin** password once (hidden).
- Guards identity: `HardwareVersion == WL1B310TM` and `DeviceName` contains `B310` (refuses the
  Hutch/V3E router if it is the one answering at 192.168.8.1).
- Uploads ONCE via the verified WebUI flow (`/api/filemanager/upload`, form `csrf_token` only).
- Polls status, waits for the reboot, then reports final `OnlineUpdateStatus`, `SoftwareVersion`,
  `WebUIVersion` and whether TCP 23 is reachable.
- Exit codes: 0 success, 2 preflight/upload error (nothing flashed), 3 device rejected (70/80, stays
  on its current stock image), 4 timeout/unknown. No retry is ever attempted.

Expected on success: final status 90/100, `SoftwareVersion` 21.321.03.00.306, telnet port open.
Note: if the device rejects at status 70/80, the image is NOT installed and the device stays on
21.333.01.00.393; report the output, do not retry blindly.

## Telnet / NV unlock (after successful flash)

```powershell
python -I tools\nv_unlock.py --read-only   # only shows ATI + NV 8268 read (no write)
python -I tools\nv_unlock.py --reboot      # full flow: backup NV 8268, confirm UNLOCK, write, read back, reboot
```

- Connects to `192.168.8.1:23`, logs in as `root` with the password in
  `build/sign/FLASH_CREDENTIALS.txt` (unique random per build; the default `changeme-b310` was replaced).
- Shows `id` (must be uid=0), `/system/xbin/atc ATI`, then `/system/xbin/atc at^nvrdex=8268,0,12`
  and saves the output under `backup/nv8268_before_<timestamp>.txt`.
- Requires typing `UNLOCK` before issuing
  `/system/xbin/atc at^nvwrex=8268,0,12,1,0,0,0,2,0,0,0,a,0,0,0`.
- Reads NV 8268 back and saves `backup/nv8268_after_<timestamp>.txt`.
- If `atc` is refused (datalock), stop and report the exact output — no kernel patch is included.

Then insert the Hutch SIM, let it boot, and check registration/data in the WebUI.

## Important caveats

- Flashing writes the whole 10-section 21.321 stack over 21.333; there is no way back to 21.333
  (OTA-only). Rollback is the genuine AT_01 image or a signed clean-authorun 21.321 build.
- No no-wire rescue if the router stops booting (UART/case-open is the only out-of-band rescue).
- Do not restore `/nvram.bak` via `nvramul.cgi`; no NVRAM/IMEI writes except the intended NV 8268
  clear after the read backup.
