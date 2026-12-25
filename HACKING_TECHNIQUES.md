# Huawei B310s-927 — full technical write-up: root telnet, signed firmware, and carrier unlock

> Scope: this document describes work performed on the owner's own Huawei B310s-927
> (`WL1B310TM`, HiSilicon hi6930 / Balong V7R11). It is a complete record of the
> techniques, offsets, formats, failure modes and commands used to:
> 1. enable a root telnet shell on stock firmware (via a re-signed local-update image),
> 2. bypass the kernel AT datalock check, and
> 3. clear NV item 8268 so the router accepts any carrier's SIM.
>
> Only ever do this on hardware you own. Carrier unlocking may violate contract terms
> and local law; modifying signed firmware can brick a device with no wire-free rescue.

---

## 0. Target, tools and result at a glance

| Item | Value |
|---|---|
| Device | Huawei B310s-927, HW `WL1B310TM`, HiSilicon hi6930 (Balong V7R11), Linux 3.4.5 |
| Stock at start | `21.333.01.00.393`, WebUI `17.100.09.00.03`, carrier-locked (Mobitel) |
| Baseline identifiers | Serial `F5S8W17617006494`, IMEI `869242022876245`, Wi-Fi MAC `50:04:B8:2F:51:D5` |
| Base image used | `original/B310-927_U_UPDATE_21.321.03.00.306_AT_01.bin` (10 sections, signed) |
| Final image | `build/sign/B310-927_OPTIONA_SIGNED_393_v2.bin` (57,871,284 bytes) |
| Final SHA-256 | `f4d8a96e5a42aff18b9c855e852c93632c3ab4c2474ab0d6b89d5ff0d28fa116` |
| Signing key | Leaked Huawei v1.3 key pair; public key SHA-256 `778a8d175e602b7b779d9e05c330b5279b0661bf2eed99a20445b366d63dd697` |
| Signing tool | `tools/signkit/s.exe` (Win32 `sign` v1.3 from a community kit), keys in `keys/` / `tools/signkit/` |
| Flash result | `OnlineUpdateStatus=90`, `SoftwareVersion=21.321.03.00.00`, WebUI `17.100.09.00.03`, TCP 23 open |
| NV simlock | item `8268`: `01 00 00 00 01 00 00 00 04 00 00 00` → `01 00 00 00 02 00 00 00 0A 00 00 00` |
| Post-unlock | `AT+COPS?` → HUTCH (LTE B3), `AT^CARDLOCK?` → `^CARDLOCK: 2,10,0`; original IMEI/serial unchanged |

Reproduction scripts in `tools/`:

- `flash_signed.py` — one-shot WebUI upload with identity guard + status polling.
- `verify_signed.py` — offline container/CRC/RSA/wrapper verifier.
- `nv_unlock.py` — telnet login, datalock RAM bypass, NV 8268 backup/clear/read-back.
- `diag_logs.py` — read-only update/syslog diagnostics.
- `fast_build.py`, `build_firmware.py`, `balong.py` — image builder/parser.
- `signkit/s.exe`, `keys/private.key`, `keys/public.key` — signing kit.

Privacy note: the telnet root password is **not** in this document; it is in
`build/sign/FLASH_CREDENTIALS.txt` (unique random password per build). The signing
private key is in `keys/private.key` and `tools/signkit/private.key`; keep those private.

---

## 1. Reconnaissance

### 1.1 Hardware / software

- `cat /proc/cpuinfo`: single-core ARMv7 (Cortex-A9 class), HiSilicon **hi6930**, BogoMIPS ~1197.
- Kernel: `Linux version 3.4.5 ... #3 PREEMPT Sat Sep 17 14:05:16 CST 2016`.
- Partitions (`/proc/mounts`, `ip addr`): `/system` on `mtdblock19` (yaffs2, ro), `/data` on
  `mtdblock20` (yaffs2, rw); `br0` + `wl0*` Wi-Fi; WAN is `wan0` (peer `eth_x`), a LAN-style
  link to the Balong modem, default gateway `10.64.64.1`.
- LTE capable bands reported by the modem (`AT^SYSCFGEX=?`):
  `(8000000004,"LTE BC3/LTE BC40")` → only **B3 (1800)** and **B40 (2300 TDD)** in this
  firmware; `AT^SYSCFGEX?` showed `"00",3FFFFFFF,1,2,7FFFFFFFFFFFFFFF` (auto RAT, all bands).
- RF performance observed on the target with Hutch B3: RSRP ≈ −110…−114 dBm, RSRQ ≈ −13…−15 dB,
  SINR ≈ 3–6 dB (one bar); EARFCN reported as `18400, 17450` (== DL 1840.0 MHz / UL 1745.0 MHz).
  Measured WAN speed ~9 Mbps under good conditions.
- `AT^HCSQ?` format is `"LTE",<rssi>,<rsrp>,<sinr>,<rsrq>`:
  RSSI ≈ x−121 dBm, RSRP ≈ y−141 dBm, SINR ≈ 0.2·z−20 dB, RSRQ ≈ t/2−20 dB.
- `AT^LTERSRP?` returns `rsrp,rssi`-style values; `AT^MCS?` gives DL/UL MCS.
- `AT^CARDLOCK?` returned `^CARDLOCK: 2,10,0` (no remaining code attempts; unlocked).

### 1.2 Firmware container format (Balong UPDATE package)

A package is:

```
prefix[0x5c]                  first u32 = file type (0x09 repack / 0x0d stock 11-section)
                              bit 0x08 = "signed" flag; low 3 bits = dload id & 7
sections[]:
  fixed_header[0x60]          magic 0x55AA5AA5 at 0
    +0x04  u32 hdrlen = 0x60 + 2 + 2*nblk
    +0x08  u32 1
    +0x0c  char[8]  "HWEW11.1"
    +0x14  u32 section type   (0x110000 fastboot, 0x200000 oeminfo, 0x010000 ptable,
                               0x090000 kernel, 0x220000 vxworks, 0x230000 m3image,
                               0x240000 dsp, 0x250000 nv defaults, 0x590000 system,
                               0x5a0000 app, 0x5b0000 webui)
    +0x18  u32 data length
    +0x1c  date "YYYY.MM.DD", +0x2c time "HH:MM:SS"
    +0x3c  char[32] version string, e.g. ":BV7R11C:21.333.01.00.393"
    +0x5c  u16 header CRC-16/X25 over hdr[0..0x62) with bytes 0x5c..0x5e zeroed
    +0x5e  u16 0x1000 (block size)
  crc_table: u16 0x0000 + u16[nblk] CRC-16/X25 of every 4096-byte block of data
  data[dlen], padded to 4-byte alignment
```

CRC-16/X25 = poly 0x1021 reflected (0x8408), init 0xFFFF, xorout 0xFFFF.

`tools/balong.py` parses, rebuilds and verifies this container.

The WebUI local-update packages for this model (stock and the vendor repack) contain 10
sections (types above, no 0x5b0000). The vendor repack also changed the prefix dword from
`0x0d` to `0x09`.

### 1.3 Filesystems inside the sections

- Section `0x590000` (system) is a **newc cpio** (magic `070701`), mounted at `/system`.
  The init scripts symlink `/etc` → `/system/etc`; `/system` is mounted read-only before
  `autorun.sh` runs.
- Section `0x5a0000` (app) is also newc cpio, mounted at `/app` (contains `bin/`,
  `config/`, `lib/`, `webroot/`).
- `etc/autorun.sh` in the system cpio is the boot hook. Stock autorun does:
  `mkdir bin; ln -s /system/bin/sh /bin/sh; /system/sbin/NwInquire &;
  busybox echo 0 > /proc/sys/net/netfilter/nf_conntrack_checksum;
  /etc/huawei_process_start`.
- The vendor "unlock" repack (AT_01) had replaced autorun with a script that also:
  - writes 0 to kernel `g_bAtDataLocked` via `/dev/kmem`,
  - patches `nv_readEx+0x154` and `nv_writeEx+0x54` via `/dev/kmem`,
  - starts `busybox telnetd -l /bin/sh` (passwordless root!) and `/system/xbin/adbd &`,
  - calls `/app/webroot/webui_init.sh`.
  The kernel-patch offsets in that script were mis-derived for this 927 kernel and were
  **not** reused (see §5.2).

### 1.4 How the local update works (WebUI side)

Verified browser flow (from `update_local.js` and live tests):

1. `GET /api/webserver/SesTokInfo` → `<SesInfo>SessionID=…</SesInfo><TokInfo>…</TokInfo>`
2. `POST /api/user/login` with XML:
   `<request><Username>admin</Username><Password>…</Password><password_type>4</password_type></request>`
   where `Password = base64(sha256("admin" + base64(sha256(password)) + TokInfo))`;
   `__RequestVerificationToken: <TokInfo>` header; `Set-Cookie: SessionID=…`.
3. `POST /api/filemanager/upload` multipart form with:
   - `csrf_token=csrf:<fresh TokInfo>` (form field, **not** the header)
   - `cur_path=OU:<filename>`
   - `uploadfile=<the .bin>`
   (sending the token both as header and field breaks it — token is single-use).
4. Poll `GET /api/monitoring/check-notifications` → `OnlineUpdateStatus`:
   `14` idle, `20` download/stage failed, `30` download progressing, `51` battery low,
   `60` update progressing (reboot follows), `70` failed with data (post-reboot check),
   `80` failed without data, `90` success with data, `100` success without data.
   `/api/online-update/status` gives `CurrentComponentStatus` / `TotalComponents`.
5. After an accepted image the router goes offline ~60–140 s and returns on the new image;
   with a bad post-boot verification it returns to the old firmware with status `70`.

`tools/flash_signed.py` implements this with a hard identity guard before upload:
`HardwareVersion == WL1B310TM` and `DeviceName` contains `B310` (and it refuses if another
router — e.g. a V3E/Hutch unit on the same `192.168.8.1` — answers).

Note: other Huawei routers can share the default `192.168.8.1` LAN; when this PC roamed to
a neighbour's Wi-Fi we hit exactly that. Always confirm the gateway MAC/SSID before acting.

---

## 2. The signing system (why modification alone fails)

### 2.1 Discovery

Every genuine package examined (stock 21.311, stock 21.316, AT_01 21.321) carries a
signature blob at the end of **section 0's payload** (`0x110000`), marked by the little-endian
word `0xFFAAAFFA` (bytes `FA AF AA FF`) at the very end, preceded by `signlen` at −12 and `0` at −8.

Earlier searches for the *big-endian* bytes `FF AA AA FF` missed it; the marker is
`0xFFAAAFFA` little-endian. The key hash in the blob is
`778a8d17…` — the same public key is embedded in the update installer
`huaweidload` as `pubkeybuf2` (DER SPKI, SHA-256 `778a8d17…`; `pubkeybuf1` has SHA-256
`e89d918c…`).

### 2.2 Signature blob layout (v1.3)

Let `d0` be section 0's data. `signlen = u32(d0[-12])`, `n = u32(d0[-16])`,
`body = d0[-signlen:]`, `payload = d0[:-signlen]`.

```
payload = prefix-part + 0x904-byte wrapper
wrapper (904 bytes):
  +0x000  reserved zeros
  +0x100  base64 WebUIVersion (optional; e.g. "WEBUI_17.100.09.00.03_CPE"), 0 if absent
  +0x240  u32 type (copied from package prefix, e.g. 9 or 13)
  +0x244  base64 package version, e.g. "21.333.01.00.393"
  +0x340  base64 product id, e.g. "BV7R11C"
  +0x384  marker 0xA0ABACAE (at wrapper[900:904])

body (signlen bytes):
  [0:2]    u16 CRC-16/X25 over body with bytes [0:2] zeroed
  [2:6]    u32 0
  [6:38]   u32 key hash (SHA-256 of the signer public key)
  [38 : 38+264*n]  n records, each 0x108 = 264 bytes:
             [0:256]  RSA-2048 signature
             [0x100:0x104] u32 flag (0x100 = signed)
             [0x104:0x108] u32 value:
                   section records: section type (e.g. 0x00110000)
                   attachment record: 0xF1F2F3F4 (special, one per blob)
  [signlen-16 : -12] u32 n
  [signlen-12 : -8]  u32 signlen
  [signlen-8  : -4]  u32 0
  [signlen-4  :    ] u32 0xFFAAAFFA
```

Record order in the file: the first record after the 38-byte header is the attachment
record (`0xF1F2F3F4`) and the last record is section 0 (`0x00110000`); `huaweidload`'s
`dload_get_sign_body` loads them from the end. Each section record signs the **raw 32-byte
SHA-256** of that section's data using RSASSA-PKCS1-v1_5 (type-1 padding, **no DigestInfo**),
2048-bit modulus, e=65537:

- sections 1..N: `SHA256(section.data)`
- section 0: `SHA256(d0[:-signlen])` (payload **including** the 904-byte wrapper, excluding
  the signature blob)
- attachment record: signature over a hash of constructed body material (generated by the
  signing tool; verified structurally by `tools/verify_signed.py`).

`dload_check_sign_component_num` requires every component record to verify exactly once
(the attachment record is removed from the count after it verifies).

### 2.3 Signing key and tool

- The leaked Huawei v1.3 RSA key pair was found inside a community Windows signing tool
  (`s.exe`, compiled Jan 26 2015, "For Huawei binary file signing, algorithm ver: 0").
  The tool embeds the 294-byte DER public key (SHA-256 `778a8d17…`) and a 1192-byte PKCS#1
  RSA private key right before it. They were extracted verbatim into
  `keys/private.key` and `keys/public.key`.
- Validation: `s.exe -r` (strip) followed by `s.exe -s … -sv 1.3` on genuine AT_01 reproduced
  the vendor-signed file **byte-for-byte** (SHA-256
  `1411368112274edf8d077b03820734c7d49753e2473142e6f31d89915c24ffd9`).
- Command form used (`s.exe` is a Win32 CLI; runs from PowerShell/cmd):

```
s.exe -r <signed_in.bin> <unsigned_out.bin>
s.exe -s <unsigned_in.bin> <signed_out.bin> private.key public.key -sv 1.3
```

- `s.exe` embeds the signing profile; the `-i` option injects a WebUI version string.
  **Do not pass `-i WEBUI:…` for a 10-section AT_01-style image** — see §2.4.

### 2.4 Failure mode: `OnlineUpdateStatus=70` with `-i WEBUI:…_CPE` on a 10-section image

First signed attempt (`B310-927_OPTIONA_SIGNED_393.bin`, sha `d9d6c2e1…`) was created with
`s.exe -s … -sv 1.3 -i WEBUI:WEBUI_17.100.09.00.03_CPE` (the string used successfully on
the B310s-22 reference). Staging accepted it, the router rebooted, then returned status **70**
on the old firmware.

Root cause (from `huaweidload`, `dload_check_component_type`, `dload_verify_webui_ver`):

- `g_auth_info[5]` ("has WebUI version") is set to 1 only when the package contains a
  **WebUI component (`0x5b0000`)** (or 0x55/0x56/0x5d).
- The AT_01-derived package has only 10 sections: **no 0x5b0000 component**, so the flag
  stays 0.
- With `-i WEBUI:…`, the wrapper's WebUIVersion field is non-empty. `dload_verify_webui_ver`
  sees image-claims-WebUI but flag=0 → logs "webui img or version is not corresponding" →
  returns 0 → `dload_verify_c_ver` fails → status 70.
- Genuine AT_01 has an **empty** WebUIVersion field and passes. Stock 11-section 927 images
  (21.311/21.316) *do* have a 0x5b0000 WEBUI section and their wrappers carry
  `WEBUI_17.100.09.00.03_CPE`.

Fix: re-sign the same unsigned image **without** `-i`:

```
s.exe -s optiona_v2_unsigned.bin B310-927_OPTIONA_SIGNED_393_v2.bin private.key public.key -sv 1.3
```

Resulting v2 wrapper contains only `type=9`, version `21.333.01.00.393`, product `BV7R11C`
(no WebUI field) — matching genuine AT_01's wrapper layout. Final image sha
`f4d8a96e…` flashed with `OnlineUpdateStatus=90`.

Other verifier facts (from `dload_verify_software_ver` / `dload_verify_webui_ver`):

- Software check compares only the **last numeric component** of the current software
  version (read from the flash "share partition info" block 4) with the image target's last
  component; target must also be ≥ `21.313`. Spoofing every section header version to
  `21.333.01.00.393` made both match (device was on `21.333.01.00.393`).
- WebUI check requires the wrapper WebUIVersion's feature suffix (after the last `_`) to be
  one of `MRE5, ER5, NE5, HILINK, CPE, NK`, matching the current `WEBUI_…` value, and the
  numeric `NN` before `_` to match (`03`). A version ending `.03…` has a shortcut pass.
  When the image has no WebUI claim (our case) the check is skipped.
- `dload_verify_dload_id` extracts update_id between the first two `:` of the section
  version string (`BV7R11C`) and compares with the board — unchanged.
- The package `0x0d`↔`0x09` prefix difference (stock 11-section vs AT01 repack) did not
  block the update on this unit.

---

## 3. Building the Option-A (minimal-root) image

Source: `original/B310-927_U_UPDATE_21.321.03.00.306_AT_01.bin`
(10 sections, genuine vendor-signed, sha256 `1411368112…`).

### 3.1 What was changed

Only system section `0x590000` payload:

1. `etc/autorun.sh` replaced with a minimal script:
   - keeps stock boot actions (`mkdir bin`, `/system/bin/sh` symlink, `/system/sbin/NwInquire &`,
     `nf_conntrack_checksum` write, `/etc/huawei_process_start`),
   - keeps guarded `[ -x /app/webroot/webui_init.sh ] && /app/webroot/webui_init.sh`,
   - creates `/bin/login` → busybox,
   - starts password-protected telnet **only if** `/etc/shadow` has a root hash:
     `busybox telnetd -l /bin/login`,
   - contains **no** `/dev/kmem` patches, **no** `adbd`, **no** passwordless
     `telnetd -l /bin/sh`, **no** custom UI.
2. Added `etc/passwd` (`root:x:0:0:root:/:/bin/sh`) and `etc/shadow`
   (`root:$1$<salt>$<hash>:0:0:99999:7:::`). The hash is `openssl passwd -1 -salt <salt> <pw>`;
   a fresh random 14-char password/salt was generated for this build and stored in
   `build/sign/FLASH_CREDENTIALS.txt` (the shipped default `changeme-b310` was replaced).
   Files are mode `0644` / `0600` inside cpio; `/etc` is a read-only symlink to `/system/etc`
   so the credentials must be in the image, not written at boot.
3. All 10 section header version strings rewritten to `:BV7R11C:21.333.01.00.393`
   (anti-downgrade evasion; device was on `21.333.01.00.393`). Section 8's header length/CRC
   updated for the larger cpio (+2048 bytes).
4. Everything else (bootloader/kernel/VxWorks/DSP/NV app section, etc.) left byte-identical
   to AT_01.
5. cpio rebuilt with 512-byte alignment (original had that; required for the container layout).

Build commands:

```
python -I tools/fast_build.py --option-a --version ":BV7R11C:21.333.01.00.393" \
    --out build/sign/optiona_v2_prestrip.bin
# -> pre-strip image still contains AT_01's old signature; strip + sign it:
tools/signkit/s.exe -r build/sign/optiona_v2_prestrip.bin build/sign/optiona_v2_unsigned.bin
tools/signkit/s.exe -s build/sign/optiona_v2_unsigned.bin \
    build/sign/B310-927_OPTIONA_SIGNED_393_v2.bin private.key public.key -sv 1.3
python -I tools/verify_signed.py build/sign/B310-927_OPTIONA_SIGNED_393_v2.bin
```

`tools/fast_build.py` is `build_firmware.py` with a table-driven CRC-16/X25 (identical
results, ~50× faster). `build_firmware.py --option-a` verifies all section CRCs, section
types/order/prefix preservation, and unchanged sections.

### 3.2 Offline validation (`verify_signed.py`)

- all header CRC-16/X25 at 0x5c and all 4 KiB block CRCs rebuild/verify,
- signature blob has `FFAAAFFA` marker, sane signlen, n = sections + 1, key hash = expected,
- wrapper has `A0ABACAE` marker and prints decoded fields
  (`['21.333.01.00.393', 'BV7R11C']` for v2),
- every record decrypts under the embedded public key (PKCS#1 v1.5, raw 32-byte SHA-256)
  and matches SHA-256 of the section payload (section 0 hashed over payload+904-byte
  wrapper; section 0's record and attachment record are verified structurally),
- exit 0 only when everything passes.

---

## 4. Flashing and getting the root shell

`tools/flash_signed.py` (single attempt, no retries):

1. checks image SHA-256 = `f4d8a96e…`;
2. login via the WebUI protocol (admin password via hidden prompt);
3. checks `DeviceName` contains `B310` and `HardwareVersion == WL1B310TM`;
4. prints `module-switch` `localupdate_enabled`, current `OnlineUpdateStatus`;
5. `POST /api/filemanager/upload` once (form `csrf_token` only, `cur_path=OU:<name>`,
   `uploadfile` = signed v2 BIN);
6. polls status: `60` → waits through reboot (router unreachable → back);
7. after boot reads final `OnlineUpdateStatus` (expects 90/100), `SoftwareVersion`,
   `WebUIVersion`, and tests TCP 23.

Observed live result:

```
Upload HTTP 200 after 72.7s: <response>OK</response>
OnlineUpdateStatus=60 -> router unreachable (t+13s) -> back at t+136s with
OnlineUpdateStatus=90
SoftwareVersion=21.321.03.00.00  WebUIVersion=17.100.09.00.03
TCP 23 (telnet) reachable: YES
```

`SoftwareVersion` reports `21.321.03.00.00` (payload version); partition headers still say
`21.333.01.00.393` (spoof). The device is now on the 21.321 stack — **there is no path back
to 21.333** (OTA-only) and no wire-free rescue if a flash makes the OS unbootable; only
UART/case-open recovery exists.

### 4.1 Telnet shell notes

- Busybox login prompt (`router login:` / `Password:`), logs in as `root`; the shell has a
  minimal PATH, so `export PATH=/system/bin:/system/xbin:/bin:/sbin:/usr/bin:/usr/sbin:$PATH`
  (or use `busybox <applet>` / full paths).
- `/system/xbin/atc` is mode **0600** in the stock cpio (not executable). As root copy it:
  `cp /system/xbin/atc /tmp/atc; chmod 755 /tmp/atc`, then run `/tmp/atc AT…`.
- `ATI` returned: Manufacturer huawei, Model B310s-927, Revision 21.321.03.00.00,
  IMEI 869242022876245 (+GCAP +CGSM,+DS,+ES).

---

## 5. Carrier unlock (NV item 8268)

### 5.1 Datalock: what blocks `AT^NVRDEX` / `AT^NVWREX`

- Huawei `AT^NVRDEX=<item>,<offset>,<len>` (read) and `AT^NVWREX=…` (write) are handled by
  the AT command module built into the Linux kernel; `AT^NVRDEX=?` and `AT^NVWREX=?` work
  even when locked, but reads/writes return `ERROR` while the data-lock flag is set.
- The flag is kernel global **`g_bAtDataLocked`** (int, value 1 = locked). Runtime address
  comes from `/proc/kallsyms` (`g_bAtDataLocked` = `0xc0802cc0` on the flashed 21.321 kernel;
  verified against the raw kernel image at `unpacked/u2018_kernel_gz`). `/dev/kmem` exists
  and is root-only (`crw------- root root 1,2`).
- Vendor AT_01 autorun's "hack block" tried three kmem writes from shell:
  - zero `g_bAtDataLocked`,
  - write `BF FF FF EA` at `nv_readEx + 0x154`,
  - write `00 00 A0 E1` (NOP) at `nv_writeEx + 0x54`.
  Static analysis showed the two code-patch offsets were copied from a different
  model/build and land on unrelated instructions on this kernel (e.g. `nv_writeEx` is only
  16 bytes; `+0x54` is inside `Tbsp_nvm_get_nv_num`). Those two code patches are unsafe and
  were **not** used.
- **Safe bypass used:** zero only the `g_bAtDataLocked` data byte in RAM via `/dev/kmem`:

```
# address resolved at runtime from /proc/kallsyms (0xc0802cc0 for this kernel)
busybox echo -en "\x00" | dd of=/dev/kmem bs=1 seek=3229625536 count=1 conv=notrunc 2>/dev/null
# verify:
dd if=/dev/kmem bs=1 skip=3229625536 count=4 2>/dev/null | busybox hexdump -C
#   01 00 00 00  ->  00 00 00 00
```

  This is RAM-only, resets to 1 on every reboot, modifies no code, and was enough to make
  `AT^NVRDEX`/`AT^NVWREX` work. `tools/nv_unlock.py` resolves the address from
  `/proc/kallsyms`, prints the before/after bytes, and only zeroes it when nonzero.

### 5.2 Procedure (executed and verified)

Backups: `backup/nv8268_before_unlock_*.txt`, `write`, `after_unlock`. Raw values:

| Stage | Command | Output |
|---|---|---|
| Read (locked state) | `/tmp/atc AT^NVRDEX=8268,0,12` | `^NVRDEX: 8268,0,12,01 00 00 00 01 00 00 00 04 00 00 00` |
| Write unlock value | `/tmp/atc AT^NVWREX=8268,0,12,1,0,0,0,2,0,0,0,a,0,0,0` | `OK` |
| Read back | `/tmp/atc AT^NVRDEX=8268,0,12` | `^NVRDEX: 8268,0,12,01 00 00 00 02 00 00 00 0A 00 00 00` |
| Reboot (`sync; reboot` with PATH exported) | — | router back in ~41 s; after reboot + datalock zero again: value persists (`…02 00 00 00 0A 00 00 00`) |
| Carrier check | `/tmp/atc AT+COPS?`, `AT+CIMI`, `AT+CEREG?` | `HUTCH`, IMSI `41308…` (Hutch, MCC 413 / MNC 08), registered LTE |

Restore value if ever needed (after applying the RAM datalock zero in that boot):
`/tmp/atc AT^NVWREX=8268,0,12,1,0,0,0,1,0,0,0,4,0,0,0`.

`tools/nv_unlock.py` automates everything:

```
python -I tools/nv_unlock.py --read-only   # login, PATH, atc->/tmp/atc, datalock zero, ATI, read/backup 8268
python -I tools/nv_unlock.py --reboot      # full: backup -> type UNLOCK -> write -> read-back -> optional REBOOT
```

Note the script's `--read-only` path still writes the kernel data-lock flag byte (RAM only)
so that NV reads are permitted; it does not write NV.

### 5.3 Why this unlocks all providers

NV item 8268 is the 12-byte SIM-lock record used across the Balong CPE family. The value
`01 00 00 00 01 00 00 00 04 00 00 00` encodes the carrier lock/network list; writing
`01 00 00 00 02 00 00 00 0A 00 00 00` clears the personalization (equivalent to
"unlocked"). It is not tied to a specific carrier — the same record works for any SIM.
IMEI, serial, MAC and RF calibration were not touched.

### 5.4 Post-unlock observations useful for future work

- The router then accepted the Hutch SIM and registered on LTE Band 3 (Hutch uses B3 1800 +
  B8 900; this 927 modem's LTE band mask only supports B3 and B40, so B8 isn't usable, and a
  B40-only lock found no service).
- One-bar signal at the test location: RSRP −110…−114 dBm, SINR ~3–6 dB, download ~9 Mbps
  when the cell is good. `AT^HCSQ?` = `"LTE",<rssi>,<rsrp>,<sinr>,<rsrq>`; `AT^LTERSRP?`,
  `AT^EARFCN?`, `AT^MCS?` are useful live metrics. `AT^SYSCFGEX` controls RAT/band lock
  (`"03"` = LTE only; LTE band bitmask: B3=0x4, B40=0x8000000000, all=0x7FFFFFFFFFFFFFFF).
  A WCDMA-only test (`"02"`) found no 3G service.
- After some reboots the modem exposed two PDP contexts in `AT+CGCONTRDP`
  (cid0 `internet.mnc008.mcc413.gprs`, cid1 `hutch3g.mnc008.mcc413.gprs`) and IPv4 TCP
  became flaky while IPv6 still worked; the dialup profile is stored in
  `/data/userdata/dialup/{config,profilelist}.xml` (`current_profile=1`, `Hutch 3g`,
  APN `hutch3g`, `ip_type=2`, `dns_is_static=0`). Hutch's current APN in public databases
  is `hutch3g` (older) / `internet` / `default`. Changing the profile APN / cycling the
  connection is a sensible next step if flakiness returns.
- Wi-Fi: default `acsd` auto selection put the AP on channel 5/7 with 40 MHz, overlapping
  a neighbour's AP; forcing channel 11 / 20 MHz gave a cleaner link. The WebUI exposes
  `api/wlan/basic-settings` and `api/device/antenna_settings` / `antenna_status`
  (antenna types: 3 auto, 0 built-in, 2 outer1, 1 outer2; status 0 built-in / 1 external).
  The unit has two SMA external LTE antenna ports (required to be detected only after
  reboot).
- DNS: `/var/dns/server4.conf` is generated with upstreams `10.4.4.4` and `8.8.8.8`
  (from the LTE PDP); the router's DNS proxy is `/app/bin/dns` (responds on 192.168.8.1).
- CPU: hi6930 single-core; `top` showed 50–70% idle during downloads. `ctf` kernel module
  is loaded; `/system/xbin/atc` and `/dev/kmem` availability are the key root enablers.

---

## 6. Complete attack chain (condensed)

1. **Recon** the 927: read stock firmware packages, confirm Balong container/CRC layout,
   cpio contents, `autorun.sh` hook, and WebUI upload protocol.
2. **Obtain signing material**: extract the leaked v1.3 RSA private key + public key from
   the community `s.exe` signer; verify public key SHA-256 `778a8d17…`.
3. **Build unsigned image**: take signed AT_01 (10 sections), replace `/system/etc/autorun.sh`
   with minimal non-destructive root script, add `/etc/passwd` + `/etc/shadow` (MD5-crypt
   unique password), rewrite all section header versions to the installed version
   (`21.333.01.00.393`), rebuild cpio (512-aligned), recompute every block CRC, header CRC
   (0x5c) and dlen.
4. **Sign correctly**: `sign -r` then `sign -s … -sv 1.3` **without** `-i WEBUI` (because
   the 10-section image has no 0x5b0000 component and the verifier rejects a WebUI claim
   without it). Validate all records with the public key and container CRCs.
5. **Flash once** through the WebUI local-update chain with real admin login, CSRF token,
   `cur_path=OU:<name>`, wait through status 60 → reboot → 90. Do **not** use `-i WEBUI` on
   this base; status 70 means the old firmware remains.
6. **Root over telnet**: log in as root; fix PATH; copy non-executable `/system/xbin/atc`
   (mode 0600) to `/tmp/atc` + `chmod 755`.
7. **Bypass the AT datalock in RAM only**: resolve `g_bAtDataLocked` from
   `/proc/kallsyms` (0xc0802cc0), zero its single byte through `/dev/kmem`. No kernel code
   is patched; vendor code-patch offsets are wrong and unsafe on this kernel.
8. **Clear simlock**: `AT^NVRDEX=8268,0,12` (save backup), verify value, then
   `AT^NVWREX=8268,0,12,1,0,0,0,2,0,0,0,a,0,0,0`; read back
   `01 00 00 00 02 00 00 00 0A 00 00 00`; reboot. The NV change persists; the datalock flag
   zero is per-boot and re-applied by the script when needed.
9. **Verify**: `AT+COPS?` / `AT+CIMI` / `AT+CEREG?` on a non-original SIM (Hutch registered
   on LTE), `AT^CARDLOCK?` → `2,10,0`.

---

## 7. Risks, limitations and defensive notes

- **Irreversible downgrade**: flashing the 21.321 section stack from 21.333 means 21.333
  cannot be restored (OTA only, no public 21.333 image). The 21.321 AT_01 payload is the
  same hardware family and ran; 21.316/21.311 stock 11-section images (with working WEBUI
  partition and CPE wrapper) are fallback bases if a future rebuild is needed.
- **No wire-free rescue** if the OS stops booting: `multiupg` is a userspace daemon and
  `fastboot` has USB-only recovery (the 927 has no USB port). Only UART/case-open recovery
  remains. The `flash_signed.py` identity guard (B310 / WL1B310TM) and SHA-256 check exist
  to prevent flashing another router or a wrong file.
- **Do not flash** `build/B310-927_CUSTOM_21.321.03.00.306_v1.bin` (old build with the
  vendor's wrong kmem code patches) or unmodified vendor `AT_01` (passwordless telnet, adbd,
  kmem patches). Keep `/nvram.bak` only as a settings record — never restore it via
  `api/nvramul.cgi`; no IMEI/NVRAM writes except the intended NV 8268 clear after backup.
- **Secrets**: `keys/private.key`, `tools/signkit/private.key`, and
  `build/sign/FLASH_CREDENTIALS.txt` (root telnet password) must not be published.
  The telnet password is unique per build and the root hash is inside `/etc/shadow` in the
  system cpio.
- **Why the carrier lock was weak (defensive takeaway)**: the vendor used a leaked signing
  key, and the update verifier trusts the signature blob inside section 0 without
  hardware-anchored key protection; the datalock is a single writable kernel global that
  root can zero via `/dev/kmem`; NV item 8268 clear is not bound to IMEI. A stronger design
  would keep signing keys offline/HSM, bind the lock to modem secure boot/permanent state,
  disable `/dev/kmem` (`CONFIG_DEVKMEM=n`, strict devmem) and disallow unsigned local
  updates entirely.

---

## 8. Artifact index

| Path | Purpose |
|---|---|
| `original/B310-927_U_UPDATE_21.321.03.00.306_AT_01.bin` | genuine vendor-signed 21.321 base (10 sections) |
| `keys/private.key`, `keys/public.key`, `tools/signkit/s.exe` | leaked v1.3 signing material/tool |
| `build/sign/optiona_v2_prestrip.bin` | Option-A built (old AT_01 signature still attached) |
| `build/sign/optiona_v2_unsigned.bin` | after `s.exe -r` strip |
| `build/sign/B310-927_OPTIONA_SIGNED_393_v2.bin` | **final signed flash image** (`f4d8a96e…`) |
| `build/sign/FLASH_CREDENTIALS.txt` | root telnet password for this build |
| `tools/verify_signed.py` | offline CRC/signature/wrapper verification |
| `tools/flash_signed.py` | guarded one-shot WebUI flash |
| `tools/nv_unlock.py` | telnet root → datalock RAM zero → NV 8268 backup/clear/read-back |
| `tools/diag_logs.py` | read-only logs (dload/syslog) fetch |
| `backup/nv8268_before_unlock_20261225_170716.txt` | original NV 8268 value |
| `backup/nv8268_after_unlock_20261225_170716.txt` | unlocked NV 8268 read-back |
| `backup/nv8268_before_20261225_171410.txt` | post-reboot read-back (value persisted) |
| `FLASH_NOW.md`, `UNLOCK_DONE.md`, `HACKING_TECHNIQUES.md` | runbook, result record, this write-up |
