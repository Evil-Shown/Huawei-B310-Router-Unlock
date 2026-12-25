<div align="center">

<img src="assets/banner.svg" alt="Huawei B310s-927 Unlock Toolkit banner" width="100%">

# Huawei B310s-927 — Root Telnet & SIM Unlock Toolkit

### Unlock any-carrier SIM support on a carrier-locked Huawei B310s-927 — one PowerShell command.

[![Device](https://img.shields.io/badge/Device-Huawei%20B310s--927%20(WL1B310TM)-0b7285?style=for-the-badge)](https://github.com/Evil-Shown/Huawei-B310-Router-Unlock)
[![Firmware](https://img.shields.io/badge/Firmware-21.321%20Option--A%20signed-1971c2?style=for-the-badge)](#-release-image)
[![Tested](https://img.shields.io/badge/Tested-Live%20on%20real%20unit-2f9e44?style=for-the-badge)](#-what-was-tested)
[![Python](https://img.shields.io/badge/Python-3.x-3776ab?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![PowerShell](https://img.shields.io/badge/PowerShell-5.1%2B-5391fe?style=flat-square&logo=powershell&logoColor=white)](#-quick-start)

**Mobitel-locked 21.333.01.00.393 → unlocked, Hutch LTE registered, IMEI / serial unchanged.**

</div>

---

> [!WARNING]
> **Read this before you run anything**
>
> - Use this **only on a Huawei B310s-927 (`HardwareVersion: WL1B310TM`) that you own**.
> - The flash writes the **whole 21.321 firmware stack over the installed 21.333**. There is **no way back to 21.333** (OTA only). The router reports `21.321.03.00.00`.
> - If a flash leaves the router unbootable there is **no wire-free rescue** — opening the case / UART is the only recovery.
> - **One upload only.** Never unplug power while the update runs (1–3 minutes).
> - Carrier unlocking may violate your contract terms or local law. You proceed at your own risk.

---

## 📑 Table of Contents

- [✨ Features](#-features)
- [✅ Requirements](#-requirements)
- [🚀 Quick Start (one command)](#-quick-start-one-command)
- [🧰 Manual Steps](#-manual-steps)
- [📦 Release Image](#-release-image)
- [🔬 What Was Tested](#-what-was-tested)
- [⚙️ How It Works](#️-how-it-works)
- [🔐 Telnet & Credentials](#-telnet--credentials)
- [🗂️ Repository Layout](#️-repository-layout)
- [❓ FAQ & Troubleshooting](#-faq--troubleshooting)
- [🛡️ Safety, Privacy & Legal](#️-safety-privacy--legal)
- [📚 Documentation Index](#-documentation-index)
- [🙏 Credits](#-credits)

---

## ✨ Features

| | |
|---|---|
| 🔓 **SIM unlock for all providers** | Clears simlock NV item `8268` (`01 00 00 00 01 00 00 00 04 00 00 00` → `01 00 00 00 02 00 00 00 0A 00 00 00`). Works for any carrier SIM. |
| 🖥️ **Root telnet** | Password-protected `busybox telnetd -l /bin/login` started from `autorun.sh` (no passwordless shell, no `adbd`, no risky kernel code patches). |
| ✍️ **Properly signed firmware** | 10-section image re-signed with the leaked Huawei v1.3 key (`key hash 778a8d17…`), all CRC-16/X25 header/block CRCs valid, all 10 section RSA signatures valid. |
| 🛡️ **Identity guard** | Refuses to upload unless the device answers as `B310…` / `WL1B310TM` — protects against flashing another router that happens to use `192.168.8.1`. |
| 🔁 **Reversible NV change** | NV 8268 is read and backed up to `backup/` **before** anything is written; read back afterwards; restore command documented. |
| 🧯 **Datalock bypass without code patches** | Only the single kernel data byte `g_bAtDataLocked` is zeroed in RAM via `/dev/kmem` (resets on reboot; no kernel text is modified). |
| 🧪 **Offline verification** | `tools/verify_signed.py` checks container CRCs, wrapper, key hash and every RSA signature before flashing. |
| 🪟 **Windows-first** | One PowerShell command; hidden password prompts; clear status reporting and stop conditions. |
| 📵 **No phone-home** | Scripts talk only to the router at `192.168.8.1`. No external server, no telemetry. |

---

## ✅ Requirements

| Item | Details |
|---|---|
| Router | **Huawei B310s-927**, hardware **WL1B310TM**, tested on firmware `21.333.01.00.393`, WebUI `17.100.09.00.03` |
| PC | Windows 10/11 with **PowerShell 5.1+** and **Python 3.8+** in `PATH` (tested on Python 3.12) |
| Connection | PC connected to the router's Wi-Fi (`HUAWEI-B310-xxxx`) or LAN port; disconnect VPNs |
| Access | Router **admin** password (the WebUI login password) — prompted hidden |
| Not required | UART, soldering, case opening, USB dongles, paid unlock services |

> [!TIP]
> If another router nearby also uses `192.168.8.1` (common on Huawei/HiLink defaults), make sure your PC is on **your** B310 Wi-Fi. The script checks the gateway's model/hardware and aborts on the wrong device, but your PC still needs to reach the right IP.

---

## 🚀 Quick Start (one command)

```powershell
git clone https://github.com/Evil-Shown/Huawei-B310-Router-Unlock.git
cd Huawei-B310-Router-Unlock

powershell -ExecutionPolicy Bypass -File .\Unlock-B310.ps1
```

The script runs three stages:

1. **Verify** the release image offline (SHA-256 + CRCs + RSA signatures + wrapper).
2. **Flash** it once through the WebUI local-update API (asks for the router **admin** password; waits for reboot, checks status `90/100` and telnet port 23).
3. **Unlock** via root telnet: shows `ATI`, reads & backs up NV 8268, asks you to type `UNLOCK`, writes the unlocked value, reads it back, asks you to type `REBOOT`, then reboot the router.

After it finishes, **insert the SIM of any carrier** and wait 1–2 minutes for registration.

> [!NOTE]
> - Telnet login of the **release image**: `root` / `changeme-b310` (LAN side only).
> - Because both routers in the test location used `192.168.8.1`, Wi-Fi may auto-switch to a neighbour's network while the B310 reboots. If that happens run `netsh wlan connect name="HUAWEI-B310-51D5"` (use your own SSID) and re-run `.\Unlock-B310.ps1 -Step ReadOnly`.

### Script options

| Command | What it does |
|---|---|
| `.\Unlock-B310.ps1` | Full flow: Verify → Flash → telnet NV 8268 unlock |
| `.\Unlock-B310.ps1 -Step Verify` | Offline image check only (nothing sent to the router) |
| `.\Unlock-B310.ps1 -Step Flash` | Flash only (no NV unlock) |
| `.\Unlock-B310.ps1 -Step Unlock` | Telnet NV 8268 backup → `UNLOCK` → read-back → `REBOOT` |
| `.\Unlock-B310.ps1 -Step ReadOnly` | Telnet: `ATI` + read NV 8268 only (no write) |
| `.\Unlock-B310.ps1 -Image <path> -Sha256 <hex>` | Use a different signed image (e.g. one built with your own telnet password) |

**Update status codes you may see during flash**

| Code | Meaning |
|---|---|
| `14` | Idle / up to date |
| `30` | Staging / download progressing |
| `60` | Update progressing — router reboots next (waits ~1–3 min) |
| `70` / `80` | Rejected (old firmware stays; `70` = post-reboot verification failed) |
| `90` / `100` | ✅ Success — router returns on the new image |

---

## 🧰 Manual Steps

Prefer running pieces separately? The PowerShell script is just a wrapper around these Python tools.

```powershell
# 1) verify the signed release image offline
python -I tools\verify_signed.py release\B310-927_OPTIONA_UNLOCK_21.333.01.00.393.bin

# 2) flash through WebUI (prompts router admin password hidden; single attempt)
python -I tools\flash_signed.py --image release\B310-927_OPTIONA_UNLOCK_21.333.01.00.393.bin --sha256 f158fd804235053a54257435ea997654e0042792f29b65c424aae8f20d5331bc

# 3a) read-only telnet check: ATI + NV 8268 read
python -I tools\nv_unlock.py --read-only

# 3b) full telnet unlock: backup -> type UNLOCK -> write -> read-back -> REBOOT
python -I tools\nv_unlock.py --reboot

# optional: read-only update/syslog diagnostics (after a rejected flash, etc.)
python -I tools\diag_logs.py
```

Manual telnet (PuTTY / raw `telnet 192.168.8.1`):

```text
login: root
Password: changeme-b310          (default for the public release image)
export PATH=/system/bin:/system/xbin:/bin:/sbin:/usr/bin:/usr/sbin:$PATH
cp /system/xbin/atc /tmp/atc ; chmod 755 /tmp/atc      # stock atc is mode 0600
/tmp/atc ATI
/tmp/atc AT^NVRDEX=8268,0,12                            # backup value first!
```

`AT^NVRDEX` / `AT^NVWREX` need the RAM-only datalock zero that `nv_unlock.py` applies automatically (`g_bAtDataLocked` at the address shown in `/proc/kallsyms`, currently `0xc0802cc0`, zeroed through `/dev/kmem`; reboot resets it). If you do it manually, see [HACKING_TECHNIQUES.md](HACKING_TECHNIQUES.md#51-datalock-what-blocks-atnvrdex--atnvwrex).

**Restore the original simlock value** (only if ever needed, after the RAM datalock zero):

```text
/tmp/atc AT^NVWREX=8268,0,12,1,0,0,0,1,0,0,0,4,0,0,0
```

---

## 📦 Release Image

| Property | Value |
|---|---|
| File | [`release/B310-927_OPTIONA_UNLOCK_21.333.01.00.393.bin`](release/B310-927_OPTIONA_UNLOCK_21.333.01.00.393.bin) |
| Size | 57,871,284 bytes |
| SHA-256 | `f158fd804235053a54257435ea997654e0042792f29b65c424aae8f20d5331bc` |
| Base | Genuine `B310-927_U_UPDATE_21.321.03.00.306_AT_01.bin` (10 sections) |
| Changing section | Only `0x590000` (system cpio): `etc/autorun.sh` + `etc/passwd` + `etc/shadow` |
| All section header versions | `:BV7R11C:21.333.01.00.393` (anti-downgrade match for `21.333.01.00.393`) |
| Signature | v1.3, 10 section records + attachment, key hash `778a8d175e602b7b779d9e05c330b5279b0661bf2eed99a20445b366d63dd697`, wrapper fields `21.333.01.00.393` + `BV7R11C` (no WebUI claim) |
| Telnet login | `root` / `changeme-b310` |
| Behaviour | Stock boot actions + guarded `/app/webroot/webui_init.sh` + passworded `busybox telnetd -l /bin/login` (fail-closed if no shadow hash). No `/dev/kmem` patches in autorun, no `adbd`, no passwordless shell, no UI changes. |

`release/SHA256SUMS.txt` contains the checksum for `sha256sum -c`.

The personal build (`build/sign/B310-927_OPTIONA_SIGNED_393_v2.bin`, SHA-256 `f4d8a96e…`) is identical except it uses a unique random telnet password (stored locally in `build/sign/FLASH_CREDENTIALS.txt`) and is **not** committed.

---

## 🔬 What Was Tested

| Check | Result |
|---|---|
| Flash via WebUI local update | `HTTP 200 <response>OK</response>`, `OnlineUpdateStatus=60` → reboot → **`90`** (~136 s) |
| New firmware reported | `SoftwareVersion=21.321.03.00.00`, `WebUIVersion=17.100.09.00.03`, `DeviceName=B310s-927`, `HardwareVersion=WL1B310TM` |
| Identity preserved | Serial `F5S8W17617006494`, IMEI `869242022876245`, MAC `50:04:B8:2F:51:D5` unchanged |
| Root telnet | TCP 23 open; `id` → `uid=0(root) gid=0(root)` |
| AT channel | `/tmp/atc ATI` → `Manufacturer: huawei`, `Model: B310s-927`, `Revision: 21.321.03.00.00`, IMEI matches |
| NV 8268 before | `01 00 00 00 01 00 00 00 04 00 00 00` |
| NV 8268 after write | `01 00 00 00 02 00 00 00 0A 00 00 00` (`OK`), persisted across reboot |
| Carrier test | Hutch SIM (`IMSI 41308…`) registered on LTE Band 3, `AT+COPS?` → `HUTCH`, `AT^CARDLOCK?` → `2,10,0` |
| Failed variant (for reference) | Signing with `-i WEBUI:…_CPE` on this 10-section base → status `70` after reboot, device unchanged (see HACKING_TECHNIQUES §2.4) |

---

## ⚙️ How It Works

<p align="center"><img src="assets/how-it-works.svg" alt="Verify, Flash, Unlock three-step flow" width="100%"></p>

```text
┌───────────────────────────────┐        ┌──────────────────────────────────────────────┐
│  release signed image (10)    │        │  Huawei B310s-927 boot                       │
│  ── stock AT_01 21.321 base   │        │  ── system cpio autorun.sh: stock boot +     │
│  ── + root telnet autorun     │  WebUI │     webui_init + passworded telnetd          │
│  ── + passwd / shadow         │ ─────▶ │  ── /etc = /system/etc (ro) shipped creds    │
│  ── header ver 21.333.01.…393 │ upload │  ── verify signed sections (RSA-2048, SHA-256)│
│  ── RSA-2048 v1.3 signatures  │        │  ── install whole 21.321 stack → reboot      │
└───────────────────────────────┘        └───────────────────────┬──────────────────────┘
                                                                 │
        ┌────────────────────────────────────────────────────────▼─────────────────────┐
        │  root over telnet (port 23)                                                   │
        │  1. copy /system/xbin/atc (mode 0600) → /tmp/atc ; chmod 755                  │
        │  2. zero g_bAtDataLocked (1 byte, /dev/kmem, RAM only) → AT^NVRDEX/NVWREX work│
        │  3. back up NV 8268 → write unlock value → read back → reboot                 │
        │  4. insert any carrier SIM → registered!                                      │
        └───────────────────────────────────────────────────────────────────────────────┘
```

Key technical points (full details, offsets, structures and failure analysis in **[HACKING_TECHNIQUES.md](HACKING_TECHNIQUES.md)**):

- **Package format**: `prefix[0x5c]` + sections; each section has a 0x60 header, a **header CRC-16/X25 at 0x5c** (`hdr[0:0x62]` with `0x5c:0x5e` zeroed) and a table of **per-4 KiB CRC-16/X25** block CRCs.
- **Signature (v1.3)**: appended at the end of section 0's payload, `0xFFAAAFFA` marker, `signlen` at −12; 904-byte wrapper (version + product ID base64, `0xA0ABACAE` marker) + signature body with one 264-byte RSA record per component (`256-byte sig + flag + component type`) + one attachment record (`0xF1F2F3F4`). Signatures are **RSASSA-PKCS1-v1_5 over the raw 32-byte SHA-256** (no DigestInfo), 2048-bit key, e=65537.
- **The leaked key**: public key SHA-256 `778a8d17…` (also embedded as `pubkeybuf2` in the router's `huaweidload` installer). The matching private key was extracted from a community signing tool (`tools/signkit/s.exe`, embedded in the tool's data). Strip/re-sign of the genuine stock image with this kit reproduces the vendor-signed file byte-for-byte.
- **Why no `-i WEBUI:…`**: the 10-section AT_01 base has no `0x5b0000` WebUI component; `huaweidload` only sets the "has WebUI version" flag when a WebUI component exists, so a wrapper WebUI claim is rejected (status 70). Signing without `-i` mirrors genuine AT_01 and passes.
- **Datalock**: `AT^NVRDEX`/`AT^NVWREX` are built into the kernel AT module and are gated by `g_bAtDataLocked` (int, 1 = locked). Zeroing its single byte in RAM via `/dev/kmem` is enough; the vendor AT_01 `autorun.sh` code patches at `nv_readEx+0x154` / `nv_writeEx+0x54` are mis-derived for this kernel and are **not** used.
- **NV 8268**: 12-byte simlock item; locked `01 00 00 00 01 00 00 00 04 00 00 00` → unlocked `01 00 00 00 02 00 00 00 0A 00 00 00` via `AT^NVWREX=8268,0,12,1,0,0,0,2,0,0,0,a,0,0,0`.

---

## 🔐 Telnet & Credentials

- **Release image default**: `root` / `changeme-b310` (stored as `$1$b310salt$…` MD5-crypt in `/etc/shadow` inside the system cpio).
- Telnet is **LAN side only**; the router's firewall blocks WAN admin access. Keep the router behind its NAT and change the WebUI admin password as usual.
- Want a private password? Rebuild the image with your own `$1$` hash (see [HACKING_TECHNIQUES.md](HACKING_TECHNIQUES.md#3-building-the-option-a-minimal-root-image)) or change `/etc/shadow` from root after remounting `/system` rw.
- Signing keys (`keys/private.key`, `tools/signkit/private.key`) and live credentials (`build/sign/FLASH_CREDENTIALS.txt`) are gitignored. **Never publish your private key or live password.** (`tools/signkit/s.exe` is the community signing binary and already embeds the publicly leaked key.)

---

## 🗂️ Repository Layout

```text
.
├── Unlock-B310.ps1                 # One-command Windows unlocker (Verify → Flash → NV unlock)
├── README.md                       # This file
├── HACKING_TECHNIQUES.md           # Full technical write-up (formats, offsets, signing, failures)
├── FLASH_NOW.md / UNLOCK_DONE.md   # Runbook + live result record
├── release/
│   ├── B310-927_OPTIONA_UNLOCK_21.333.01.00.393.bin   # Signed public release image (57.9 MB)
│   └── SHA256SUMS.txt
├── tools/
│   ├── verify_signed.py            # Offline CRC + RSA + wrapper verifier
│   ├── flash_signed.py             # Guarded one-shot WebUI local-update upload
│   ├── nv_unlock.py                # Telnet: atc setup, datalock RAM bypass, NV 8268 backup/clear
│   ├── diag_logs.py                # Read-only update/syslog diagnostics
│   ├── balong.py / build_firmware.py / fast_build.py  # Package parser + Option-A builder
│   ├── signkit/                    # s.exe signing kit + public.key (private key gitignored)
│   └── ...                         # Recon / research helper scripts
├── mod/
│   ├── optiona_autorun.sh          # Minimal root autorun (stock actions + passworded telnet)
│   ├── optiona_passwd / optiona_shadow.default.bak
│   └── ...
├── backup/                         # NV 8268 before/after backups (no secrets)
├── keys/public.key                 # Signer public key (SHA-256 778a8d17…)
├── ref/                            # Reference notes from the B310s-22 community project
├── ui-app/                         # Parked admin dashboard sources
└── *.md                            # Research archive (see Documentation Index)
```

**Excluded from git (gitignored):** `unpacked/` (extracted firmware tree), `original/` (vendor base images), `diagnostics/`, intermediate/rejected build images, private keys, live telnet credentials, NVRAM backup, `build/sign/`.

---

## ❓ FAQ & Troubleshooting

<details>
<summary><b>Flash ends with OnlineUpdateStatus=70 or 80 — did I brick it?</b></summary>

No. The router stays on its previous firmware (status 70/80 = rejected, nothing installed).
The release image targets the section-header version `21.333.01.00.393`; a unit running a different
version may fail the software C-version check. Rebuild with the correct `--version ":BV7R11C:<installed version>"`
(see HACKING_TECHNIQUES §2.4 / §3) or run `python -I tools\diag_logs.py` to pull the verifier log if the
unit still boots.
</details>

<details>
<summary><b>"WRONG DEVICE" — expected B310* / WL1B310TM</b></summary>

The script logged in to a different router at `192.168.8.1` (e.g. a Huawei V3E or a neighbour's
router on the same default LAN IP). Connect the PC to **your** B310s-927 Wi-Fi/LAN and retry.
</details>

<details>
<summary><b>My PC keeps switching to another Wi-Fi / "HOME WIFI"</b></summary>

Many Huawei routers default to `192.168.8.1`; a nearby router with the same subnet can confuse
things while your B310 reboots. Run `netsh wlan show interfaces` to check the SSID/BSSID, then
`netsh wlan connect name="<your B310 SSID>"` (the profile is saved). Confirm `arp -a 192.168.8.1`
shows your router's MAC before continuing.
</details>

<details>
<summary><b>Telnet says "atc: can't execute: Permission denied"</b></summary>

`/system/xbin/atc` is mode `0600` in the stock system cpio. As root:
`cp /system/xbin/atc /tmp/atc && chmod 755 /tmp/atc`, then use `/tmp/atc AT…`.
`tools/nv_unlock.py` does this automatically.
</details>

<details>
<summary><b>AT^NVRDEX / AT^NVWREX return ERROR</b></summary>

The kernel AT datalock is still set (`g_bAtDataLocked = 1`). `nv_unlock.py` zeroes that one byte
in RAM via `/dev/kmem` on every run (it resets on reboot). If doing it manually, see
[HACKING_TECHNIQUES §5.1](HACKING_TECHNIQUES.md#51-datalock-what-blocks-atnvrdex--atnvwrex).
</details>

<details>
<summary><b>The router is online but slow after the unlock</b></summary>

This is usually radio signal, not software: one-bar LTE shows RSRP ≈ −110…−114 dBm / SINR ≈ 3–6 dB
and ~9 Mbps when the cell is good, flapping at times. Tips:
- The B310s-927 has **two external SMA LTE antenna ports** (bottom); use outdoor/indoor antennas aimed at the tower, or move the router near a window.
- The modem supports LTE **B3 (1800) and B40 (2300 TDD)** only; Hutch uses B3 (B8 900 MHz is not supported by this variant).
- Wi-Fi: prefer channel 11 / 20 MHz if a neighbour overlaps channel 5–9 (WebUI → Wi-Fi → Advanced).
- Keep the router cool and powered cleanly; test speed from a device close to the AP.
</details>

<details>
<summary><b>How do I restore or re-check?</b></summary>

Check: `.\Unlock-B310.ps1 -Step ReadOnly` (or `python -I tools\nv_unlock.py --read-only`).
NV 8268 backup files are written to `backup/nv8268_before_unlock_*.txt`.
Restore value (after the RAM datalock zero): `/tmp/atc AT^NVWREX=8268,0,12,1,0,0,0,1,0,0,0,4,0,0,0`.
The original full NVRAM backup is not restored via `nvramul.cgi` — never use that endpoint.
</details>

<details>
<summary><b>Does this change my IMEI, serial number or MAC?</b></summary>

No. Only system files (autorun + passwd/shadow), section header version strings, and NV item 8268
are touched. IMEI/serial/MAC were verified unchanged after flashing and unlocking.
</details>

<details>
<summary><b>Can I go back to 21.333.01.00.393?</b></summary>

Not through this toolkit. 21.333 is OTA-only and no public standalone image exists. The router runs
the 21.321 stack from AT_01 (the same hardware family) and reports `21.321.03.00.00`.
</details>

---

## 🛡️ Safety, Privacy & Legal

- **Only flash your own device.** This software is provided for educational and personal device-unlocking purposes, without warranty of any kind.
- **No secrets in git.** Private signing keys, the live telnet password, full NVRAM backups and personal captures are gitignored. The release image uses a documented default telnet password — change it if your LAN is not trusted.
- **No phone-home.** All scripts operate locally against `192.168.8.1`; nothing is uploaded to third parties.
- **Firmware provenance.** Release image is built from the genuine `AT_01` 21.321 package with minimal modifications and re-signed with the publicly leaked Huawei v1.3 key. See `HACKING_TECHNIQUES.md` for the complete audit trail.
- **Legal.** Unlocking may breach your carrier agreement or local regulations; you accept full responsibility.

---

## 📚 Documentation Index

| Document | Description |
|---|---|
| **[HACKING_TECHNIQUES.md](HACKING_TECHNIQUES.md)** | ⭐ Complete technical write-up: recon, container/CRC format, signature v1.3 layout, key extraction, telnet activation, datalock bypass, NV 8268 unlock, failure analysis, attack chain & defensive notes |
| [FLASH_NOW.md](FLASH_NOW.md) | Flash runbook (image, commands, expected results) |
| [UNLOCK_DONE.md](UNLOCK_DONE.md) | Live result record of the unlock session |
| [NV_UNLOCK_PROCEDURE.md](NV_UNLOCK_PROCEDURE.md) | NV item 8268 procedure (original notes) |
| [ANALYSIS.md](ANALYSIS.md) · [OPTION_A_SPEC.md](OPTION_A_SPEC.md) · [OPTION_A_BUILD.md](OPTION_A_BUILD.md) | Early container reverse-engineering & Option-A build notes |
| [OPTION_A_RESEARCH_AB.md](OPTION_A_RESEARCH_AB.md) · [OPTION_A_RESEARCH_C.md](OPTION_A_RESEARCH_C.md) | Kernel-patch disproval & stock-image research (historical — some conclusions superseded by HACKING_TECHNIQUES) |
| [FLASH_RUNBOOK.md](FLASH_RUNBOOK.md) · [ROLLBACK_PLAN.md](ROLLBACK_PLAN.md) · [UART_RECOVERY.md](UART_RECOVERY.md) · [UNLOCK_PLAN.md](UNLOCK_PLAN.md) | Planning & recovery notes (historical) |
| [ADMIN_FEATURES.md](ADMIN_FEATURES.md) | WebUI API/feature inventory |
| `ref/` | Reference material from the B310s-22 root project |

---

## 🙏 Credits

- The **Balong / Huawei-LTE-routers-mods** community (ValdikSS, Forth32, roberto75015, WunderWungiel and others) for qhuaweiflash, balongflash, balong-nvtool, the shared signing kit, and the B310s-22 root research this work builds on.
- Everyone who documented NV item 8268 across the Dialog/Mobitel B310s-925/927 family.

<div align="center">

**⭐ If this unlocked your router, consider starring the repo — and buy yourself a proper LTE antenna if you're on one bar 🙂**

</div>
