# Option-A build — first clean candidate image (minimal root, no UI)

Code work only. Nothing flashed, router not contacted. Build is offline and reproducible.
Owned here: `mod/optiona_autorun.sh` (new), `tools/build_firmware.py` (additive edits), this file.
NOT touched: `OPTION_A_RESEARCH_AB.md` (DeepSeek's), `ref/`, `build/B310-927_CUSTOM_*.bin`.

## Deviation from the brief (flagging)
The brief said "rewrite `mod/custom_autorun.sh`". I instead added a **new** `mod/optiona_autorun.sh`
and left `custom_autorun.sh` untouched, so the existing UI build stays reproducible. `--option-a`
uses the new file by default. If you'd rather I overwrite `custom_autorun.sh`, say so.

## v2 (current) — fixes DeepSeek's read-only-/etc bug
DeepSeek found the v1 candidate could not start telnet: init.rc **remounts /system read-only
(line 169) before autorun runs** (service `autorun`, started by `class_start default`, line 374), and
**`/etc` is a symlink to `/system/etc`** (init.rc line 27). So v1's boot-time writes to
`/etc/passwd` / `/etc/shadow` failed and the fail-closed guard then skipped telnetd — no shell at all.
Also `telnetd -b` is not a real busybox option. Both fixed:
- credentials are now **shipped inside the image** (`etc/passwd`, `etc/shadow` added to the system
  section), surfacing read-only at `/etc` — which is all `login` needs;
- `optiona_autorun.sh` no longer writes to `/etc`; it only creates the `/bin/login` symlink (rootfs is
  rw, init.rc line 185) and starts `telnetd -l /bin/login` (no `-b`), fail-closed on a missing root hash;
- `/etc/securetty` is intentionally NOT shipped: stock has none, and busybox `login` permits root when
  it is absent (verified stock `/system/etc` has no securetty/passwd/shadow).

## Artifact (v2)
- `build/B310-927_OPTIONA_21.321.03.00.306.bin`
- size 57,871,216 bytes
- sha256 `9e8cf3ad46c400a7156deb7c2a7912a7e0bafadf27c6c46450db8d672b0aee4f`
- base: `original/B310-927_U_UPDATE_21.321.03.00.306_AT_01.bin` (only 21.321 image we have)
- (v1 was sha `5ef83971…5728e8` — superseded; did not start telnet.)

## What changed vs AT_01 (system section only, 3 files)
- `/system/etc/autorun.sh`: 859 -> 2506 bytes, mode/owner preserved (0o100777, 1000:1000).
- `/system/etc/passwd` added (26 B, 0644, root:x:0:0): ensures a root account for login.
- `/system/etc/shadow` added (55 B, 0600, root:<$1$ hash>): the telnet password.
- Every other byte is identical. Verified by the builder:
  - all per-4KiB CRC-16/X25 tables regenerated and re-checked;
  - 8 non-system sections byte-identical to base;
  - `/app` (0x5a0000) byte-identical to base (no custom UI added);
  - 10-section layout, section order/types, and package prefix (0x09) all preserved.

## autorun.sh behaviour (the whole functional point)
Kept, from genuine stock (21.311/21.316) autorun: `mkdir bin` + `ln -s /system/bin/sh /bin/sh`,
`NwInquire &`, the `nf_conntrack_checksum` write, `/etc/huawei_process_start`. Also keeps a guarded
`/app/webroot/webui_init.sh` call so the device's existing webui partition still starts.

Removed vs the vendor unlock autorun:
- the entire `/dev/kmem` patch block (`g_bAtDataLocked`, `nv_readEx+0x154`, `nv_writeEx+0x54`) —
  DeepSeek's (a) proved those offsets are wrong for this kernel (runaway-write risk);
- `busybox telnetd -l /bin/sh` (passwordless root);
- `/system/xbin/adbd &`.

Added — **password-protected telnet, fail-closed** (busybox here has the `login`/`passwd`/`telnetd`/
`cryptpw` applets — confirmed by `strings` on `unpacked/u2018_app/bin/busybox`):
- `ln -sf /system/bin/busybox /bin/login` (rootfs `/` is rw per init.rc line 185);
- `busybox telnetd -l /bin/login` started **only if** `/etc/shadow` has a root hash — so if anything
  is off, telnet never starts (no open-shell fallback). No `-b` (not a busybox option).
- credentials come from the shipped `etc/passwd` + `etc/shadow`, read-only at `/etc`.

### The password
Default is `changeme-b310`, stored as a `$1$` MD5-crypt hash in **`mod/optiona_shadow`**
(`root:$1$b310salt$qCqrHqDcYXpaAc.rNqHZV1:0:0:99999:7:::`). Change it before a real build:
```
openssl passwd -1 "<your-password>"   # paste the $1$... into mod/optiona_shadow, then rebuild
```
`$1$` is the safe lowest common denominator for the device's old libcrypt.

## Builder changes (`tools/build_firmware.py`, additive)
- `--option-a`: replace `/system/etc/autorun.sh` and add `etc/passwd`+`etc/shadow` to the system
  section; add no UI; default autorun = `mod/optiona_autorun.sh`, creds = `mod/optiona_passwd` /
  `mod/optiona_shadow` (override with `--passwd` / `--shadow`); default out =
  `build/B310-927_OPTIONA_21.321.03.00.306.bin`.
- `--version ":BV7R11C:21.333.01.00.393"`: rewrites the 32-byte version string in every section
  header (anti-downgrade spoof). **Implemented, NOT applied by default** — smoke-tested, produces a
  CRC-clean image with identical payloads. Apply only if DeepSeek's (b) says the validator needs it.
- Added structural invariants to the post-build verify: section count, order/types, and package
  prefix must be unchanged.
Default (UI) build path is unchanged.

## Reproduce
```
python -I tools/build_firmware.py --option-a
# with version spoof (only if (b) requires it):
python -I tools/build_firmware.py --option-a --version ":BV7R11C:21.333.01.00.393"
```

## Risks / open points (do not flash yet)
1. **Datalock still untested.** With the kmem patches gone, `atc at^nvwrex=8268` may be refused by the
   AT/NV datalock. This image is the clean vehicle to test that; if it's refused, (a)'s re-derived
   per-kernel patch is the next step, not the wrong vendor offsets.
2. **/etc read-only — RESOLVED.** v1's boot-time /etc writes failed (/system ro, /etc symlink).
   v2 ships creds in-image. Remaining assumption: that the device honours the shipped `/etc/shadow`
   for busybox `login` with no securetty present. High confidence, but confirm on first boot.
3. **Signing/version — (b) says likely none needed.** DeepSeek's (b): `multiupg` is byte-identical in
   stock vs AT_01 and imports no crypto ("full packet verify" = CRC32/structure); `update`'s RSA is
   public-encrypt (online-update server), not image signature; the WEBUI local-update only checks the
   .bin/.zip extension client-side. So no RSA-signing/version-spoof is added by default (a possible
   "C version" check is still unresolved; only a live upload proves acceptance). The `--version` flag
   stays available if (b)'s version check turns out to bite.
4. **WEBUI.** Base AT_01 has no WEBUI section (stock has one). This image inherits that; it relies on
   the device's existing webui partition. Not a blocker for the unlock, but noted.
5. **UART recovery** must be wired before any flash regardless (per README).
6. **Note for later (not now):** `balong.py` `parse()` asserts prefix dword 0x09; genuine stock 927
   images are 0x0d. If we ever build from a stock base, that assert must be relaxed.

(b) is in (no signing by default). Next honest step is the hardware/UART recovery check, not an upload.
