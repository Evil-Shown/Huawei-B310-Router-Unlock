# B310s-927 — flash + SIM unlock record (2026-12-25)

## Result: SUCCESS

- Flashed signed Option-A image `build/sign/B310-927_OPTIONA_SIGNED_393_v2.bin`
  (SHA-256 `f4d8a96e5a42aff18b9c855e852c93632c3ab4c2474ab0d6b89d5ff0d28fa116`)
  via WebUI local update: `OnlineUpdateStatus=90`, router rebooted (~136 s), came back with:
  - `SoftwareVersion=21.321.03.00.00`, `WebUIVersion=17.100.09.00.03`
  - `DeviceName=B310s-927`, `HardwareVersion=WL1B310TM`
  - SerialNumber / IMEI / MAC unchanged (`F5S8W17617006494` / `869242022876245` / `50:04:B8:2F:51:D5`)
  - TCP 23 (telnet) open.
- Note: `SoftwareVersion` now reports `21.321.03.00.00` (payload version) while the partition headers carry
  the anti-downgrade `21.333.01.00.393` string. The device runs the 21.321 stack (downgrade from 21.333).

## Why v1 (CPE WebUI sign) was rejected (status 70)

`dload_check_component_type` sets the "has WebUI version" flag only when the package contains a
`0x5b0000` WEBUI component. The 10-section AT_01-based image has no WEBUI component, and genuine AT_01's
signature wrapper has **no** WebUIVersion field. Passing `-i WEBUI:WEBUI_17.100.09.00.03_CPE` made the
wrapper claim a WebUI version while the flag stayed 0, so `dload_verify_webui_ver` rejected it
("webui img or version is not corresponding"). Re-signing **without** `-i WEBUI` fixed it (v2).

## Telnet root access

- `root` / password in `build/sign/FLASH_CREDENTIALS.txt`.
- `/etc/passwd` and `/etc/shadow` are shipped in the system cpio; `autorun.sh` starts
  `busybox telnetd -l /bin/login` only if a root hash is present.
- `/system/xbin/atc` is mode `0600` (not executable) in the stock cpio; as root copy it to a writable
  place and chmod it: `cp /system/xbin/atc /tmp/atc; chmod 755 /tmp/atc`.

## Datalock handling (no code patches)

- `AT^NVRDEX`/`AT^NVWREX` return `ERROR` while the kernel flag `g_bAtDataLocked` is 1.
- Runtime address comes from `/proc/kallsyms` (`g_bAtDataLocked` = `0xc0802cc0`, int value `1`; verified
  against the flashed AT_01 kernel image).
- Safe bypass done at runtime: zero only that 1-byte flag via `/dev/kmem`
  (`busybox echo -en "\x00" | dd of=/dev/kmem bs=1 seek=3229625536 count=1 conv=notrunc`). RAM-only;
  resets on reboot; no kernel code is modified. `tools/nv_unlock.py` does this automatically now.
- `tools/nv_unlock.py` also copies `atc` to `/tmp/atc`, exports PATH, runs `ATI`, reads/backs up
  NV 8268, asks `UNLOCK` before writing, reads back, and can reboot.

## NV item 8268 (simlock)

- Before: `01 00 00 00 01 00 00 00 04 00 00 00` (backup:
  `backup/nv8268_before_unlock_20261225_170716.txt`)
- Write: `AT^NVWREX=8268,0,12,1,0,0,0,2,0,0,0,a,0,0,0` -> `OK`
- Read back: `01 00 00 00 02 00 00 00 0A 00 00 00`
  (`backup/nv8268_after_unlock_20261225_170716.txt`)
- Rebooted with `sync; reboot`; router came back in ~41 s. After reboot the datalock flag resets to 1,
  `nv_unlock.py --read-only` zeroes it in RAM again and re-reads NV 8268:
  `01 00 00 00 02 00 00 00 0A 00 00 00` -> unlocked value persisted
  (`backup/nv8268_before_20261225_171410.txt` is that post-reboot read).
- Restore value if ever needed: `AT^NVWREX=8268,0,12,1,0,0,0,1,0,0,0,4,0,0,0` (after datalock zero).

## After the unlock (current state)

- At the time of the last check the inserted SIM was still the Mobitel SIM:
  `AT+CIMI` = `413014620243341`, `AT+COPS?` = `Mobitel`, `AT+CREG?` = registered.
- Swap in the Hutch SIM and let the router boot; it should register on Hutch and pass data.
- Optional post-swap read-only check from the PC: `python -I tools\nv_unlock.py --read-only` (or telnet
  and run `/tmp/atc AT+CIMI`, `/tmp/atc AT+COPS?`, `/tmp/atc AT+CREG?`).
- Root telnet remains enabled with the unique password; `g_bAtDataLocked` zeroing is RAM-only and does
  not persist after reboot (the NV unlock does).
