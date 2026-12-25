# B310s-927 — gated flash & verification runbook

Read-only draft. No device contact, nothing flashed. Adapted from the reference runbook
(`ref/b310s-root/docs/flash-and-rollback.md`) to OUR artifacts. Pairs with UART_RECOVERY.md,
ROLLBACK_PLAN.md, OPTION_A_BUILD.md, OPTION_A_RESEARCH_C.md.

## 0. Gate (read this first)
UART is **NOT** a prerequisite (corrected 2026-12-25): the reference B310s-22 project flashed over
WebUI with no UART; serial was only a "last resort, never used" note. Owner does not want UART wiring,
so it is a risk footnote here, not a gate.

**There is NO no-wire rescue for a non-booting flash** (corrected 2026-12-25). DeepSeek checked the
firmware: `multiupg` is a userspace daemon (only runs if the OS boots), and fastboot has only USB
recovery (no network/WPS/multicast, and the 927 has no USB port). So the WPS+Ethernet "multicast
recovery" is NOT a bootloader rescue — it can only re-flash a system that still boots, i.e. the same
thing WebUI already does. The only out-of-band rescue is UART (owner declined).

**Do not flash until BOTH are true:** (1) the owner **explicitly accepts** that if the flash leaves a
non-booting system there is **no rescue without opening the case (UART)**; and (2) a written owner
approval (§7) exists. Every live action is a **single attempt, no retry loops**. If anything is off,
STOP and ask.

Risk calibration (DeepSeek): the diff vs AT_01 is tiny (autorun + passwd/shadow); the rest is the
vendor's working 21.321 package for this exact model, so a "boots but misbehaves" outcome is unlikely.
The accepted tail risk is "doesn't boot at all" → unrecoverable without UART.

### What a WebUI update actually writes (correction)
A WebUI firmware update writes the **whole 10-section 21.321.03.00.306 stack** — bootloader, kernel,
VxWorks modem, DSP, nv-defaults, /system, /app — over the current 21.333.01.00.393. "Only autorun
changed" means our image differs from AT_01 by one file; it does **not** mean only /system is written
to the device. So:
- hard-brick risk is real (boot/kernel/modem are rewritten), not limited to /system;
- on success you are on **21.321** (clean autorun + passworded telnet), a **downgrade** from 21.333;
- **there is no way back to 21.333** — it is OTA-only and we have no image of it. Rollback (a) returns
  you to clean-autorun **21.321**, not 21.333;
- if the tool rejects the older version it should fail cleanly (status 70/80) with nothing written.

Still OPEN (go/no-go unknowns — see §6); resolving them is part of the gate, not a formality.

## 1. Artifacts
| Role | File | Version (header) | Size | SHA-256 |
|---|---|---|---|---|
| Flash candidate (unlock vehicle) | `build/B310-927_OPTIONA_21.321.03.00.306.bin` | :BV7R11C:21.321.03.00.306 | 57,871,216 | `9e8cf3ad46c400a7156deb7c2a7912a7e0bafadf27c6c46450db8d672b0aee4f` |
| Rollback | `build/B310-927_ROLLBACK_21.321.03.00.306.bin` | :BV7R11C:21.321.03.00.306 | 57,868,560 | `8523414f8d23746a38870b74853f77d660fcc7d6b8b8a6797b29bed7f363c13b` |
| Install base (reference) | `original/...AT_01.bin` | :BV7R11C:21.321.03.00.306 | 57,869,236 | `1411368112274edf…c24ffd9` |

Both built images are **unsigned** and **21.321.03.00.306-based** (the installed unit is 21.333.01.00.393
— this is a downgrade; see §6). The builder's `--version` spoof exists but is **OFF**; do not apply it
unless §6's downgrade/"C version" check proves it necessary. Verify each file's SHA-256 offline before
any live action.

## 2. Preflight — read-only only (no POST, no upload)
1. **Recovery reality acknowledged:** there is NO no-wire rescue for a non-booting flash (see §0). The
   WebUI/multicast daemon can only help a system that still boots. Owner accepts this before proceeding.
   (UART is the only out-of-band rescue and was declined.)
2. **Device reachable:** `GET http://192.168.8.1/` returns the WebUI.
3. **Baseline record** (save only locally/privately, never modify): firmware version, WebUI version,
   `boot_time`, LAN status, Wi-Fi status, SIM/LTE status (pre-existing state), and IMEI/serial/MAC
   (record only — never change).
4. **Config backup (read-only):** authenticated `POST api/device/control` `Control=3` writes
   `/nvram.bak`; download and keep it as a settings record ONLY. **Do NOT plan to restore it**
   (`api/nvramul.cgi` is an NVRAM write and is forbidden — ROLLBACK_PLAN.md (c)).
5. **Artifacts staged & hashed:** both §1 images present with matching SHA-256; rollback in hand.
6. **Local-update path confirmed present:** `/html/update_local.html` exists and `localupdate_enabled=1`
   in `api/global/module-switch` (base config.xml shows this enabled; confirm live, read-only).

## 3. WebUI local-update procedure (only after §7 approval)
This is the route the vendor AT_01 package uses, and the one (b) found needs no signature.
1. Open `/html/update_local.html` in an authenticated WebUI session.
2. Select `build/B310-927_OPTIONA_21.321.03.00.306.bin`. The page sets `cur_path=OU:<filename>` and
   enables upload for `.bin`/`.zip`.
3. It submits multipart `POST /api/filemanager/upload` with:
   - `csrf_token=csrf:<token>` (page CSRF token; authenticated session cookie required)
   - `cur_path=OU:B310-927_OPTIONA_21.321.03.00.306.bin`
   - `uploadfile=<the BIN>`
   A good upload response contains `ok` (case-insensitive).
4. Poll `GET /api/monitoring/check-notifications` every ~3 s and read **`OnlineUpdateStatus`**:
   - `10` download idle (if it persists after upload → treat as failure)
   - `20` download failed · `30` progressing · `51` battery warning
   - `60` update progressing · `70` failed (have data) · `80` failed (no data)
   - `90` success (have data) · `100` success (no data)
5. On success the device reboots, goes offline, and returns on the new image. **Do not** close the
   browser or cut power during upload/update. (Reference timing for scale: upload ack ~89 s; offline
   ~22 s in; back ~197 s with status 90. Our unit may differ.)
6. **No repeated retries.** If upload/status fails, first confirm the device is unchanged (reachable,
   same version, same `boot_time`), then STOP and ask the owner before any retry or the multicast route.

## 4. Post-flash verification (against the §2 baseline)
1. **Boot/reach:** `http://192.168.8.1/` reachable; `boot_time` changed; WebUI loads.
2. **LAN:** Ethernet LAN works; client keeps access.
3. **Wi-Fi:** SSID associates; Wi-Fi management works.
4. **SIM/LTE:** record status; note any change (do not modify SIM/NVRAM here).
5. **Telnet (the Option-A addition):** TCP 23 open; `telnet 192.168.8.1` → login; user `root`,
   password from `mod/optiona_shadow` (default `changeme-b310`); `id` → `uid=0(root)`.
6. **The unlock test (the whole point):** in the telnet shell —
   `ATC ATI` (expect a clean AT identity reply) → `atc at^nvrdex=8268,0,12` (back up + confirm the
   locked pattern) → only then `atc at^nvwrex=8268,0,12,1,0,0,0,2,0,0,0,a,0,0,0` → reboot → re-read
   8268 → test a foreign SIM. **If `atc` errors or the NV write is refused, STOP** — that is the open
   datalock question (§6); do not improvise kernel patches.
7. **Identity preserved:** IMEI/serial/MAC equal baseline; no NVRAM writes performed.

## 5. Rollback (if a §4 check fails) — see ROLLBACK_PLAN.md
Triggers: won't boot / WebUI unreachable after the reboot window; LAN or Wi-Fi broken; no telnet when
expected; IMEI/serial/MAC differ; any unexpected state change.
- Primary: flash `build/B310-927_ROLLBACK_21.321.03.00.306.bin` (sha `8523414f…c13b`) via the same
  §3 WebUI flow.
- If WebUI is unreachable AND the device still boots: the multicast daemon route may re-flash, but if
  the device does not boot at all there is no rescue without UART (owner declined) — case-open only.
- Rules: never restore `nvram.bak` / call `api/nvramul.cgi`; never NV/IMEI/RF writes; one approved
  attempt at a time; if both soft routes fail, STOP and ask — no deeper hardware route without approval.

## 6. Go / no-go unknowns (must be settled as part of the gate)
- **Datalock behaviour** (DeepSeek, in progress): does `atc at^nvwrex=8268` work on the Option-A image
  with NO kernel patch? If refused, the unlock does not complete and a per-kernel patch (not the wrong
  vendor offsets) is the next step. This image is the safe vehicle to test it; it is NOT yet answered.
- **Downgrade 393 → 306 acceptance** (unverified): the unit runs 21.333.01.00.393; both images are
  21.321.03.00.306. The WebUI update may reject it as a downgrade (status 70/80). The `--version` spoof
  to `:BV7R11C:21.333.01.00.393` is implemented but OFF — only turn it on if this check bites.
- **No out-of-band rescue** (CONFIRMED by firmware, not just unverified): `multiupg` is userspace and
  fastboot has no network/WPS recovery, so a non-booting flash cannot be rescued over Ethernet — only
  UART (declined) could. (Prior wording called this merely "unverified"; it's now settled.) The safety
  net is therefore not yet proven.

## 7. Owner approval block (fill in before any live action)
```
Approval: live WebUI flash — B310s-927
Target : http://192.168.8.1/html/update_local.html
Action : POST /api/filemanager/upload (csrf_token, cur_path=OU:<file>, uploadfile=<BIN>);
         poll GET /api/monitoring/check-notifications OnlineUpdateStatus.
Image  : build/B310-927_OPTIONA_21.321.03.00.306.bin
SHA-256: 9e8cf3ad46c400a7156deb7c2a7912a7e0bafadf27c6c46450db8d672b0aee4f
Rollback: build/B310-927_ROLLBACK_21.321.03.00.306.bin
SHA-256 : 8523414f8d23746a38870b74853f77d660fcc7d6b8b8a6797b29bed7f363c13b
Preflight done: NO out-of-band rescue accepted (non-booting flash = case-open/UART only) [  ]
                baseline recorded [  ]  nvram.bak taken (read-only) [  ]  both hashes verified [  ]
Acknowledged: writes whole 21.321 stack; lands on 21.321 (downgrade); NO path back to 21.333 [  ]
Unknowns acknowledged: datalock (at^nvwrex may be refused) [  ]  downgrade 393->306 may reject [  ]
Post-flash checks: boot/LAN/WiFi/LTE, telnet root login, NV unlock test, identity baseline.
Stop conditions: unexpected status, device unchanged after failure, any check fails, both
                 soft routes fail -> STOP and ask owner. Single attempt, no retry.
Owner decision: _______________________________   Date/time: ____________
```

## 8. Notes
- **Do not rebuild the image to "harden" it now** — that changes the hash for no functional gain.
  `optiona_autorun.sh` still calls `NwInquire` (binary not in the image; a harmless no-op) — note as a
  **future cleanup only**, not a reason to re-spin the artifact before the first real test.
- Change the telnet password before a real flash: `openssl passwd -1 "<pw>"` → `mod/optiona_shadow`,
  then rebuild (this intentionally changes the hash — re-record it in §1/§7).
