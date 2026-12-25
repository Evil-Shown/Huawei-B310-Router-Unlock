# B310s-927 — rollback plan (read-only planning)

Planning only. No images rebuilt, no `build/`/`mod/` changes, no device contact. Pairs with
UART_RECOVERY.md (recovery routes) and OPTION_A_RESEARCH_C.md (why no clean stock exists).

## 1. What a rollback must actually undo
The Option-A v2 image (`build/B310-927_OPTIONA_21.321.03.00.306.bin`, sha
`9e8cf3ad46c400a7156deb7c2a7912a7e0bafadf27c6c46450db8d672b0aee4f`) changes **only the /system
section**: `etc/autorun.sh` rewritten + `etc/passwd`/`etc/shadow` added. Everything else
(bootloader, kernel, modem/VxWorks, DSP, NV, ptable, /app) is byte-identical to AT_01. So a rollback
only has to **restore clean stock /system boot behavior** (no telnet/login/creds we added) and must be
**flashable by the same route we installed Option A with — WebUI Local Update** (per (b), the route
that needs no signing). A rollback that can only be applied by a different, unproven route is not a
safety net.

Caveat up front: there is **no genuine clean stock 21.321 or installed-21.333 BIN** (see
OPTION_A_RESEARCH_C.md). The unit shipped on 21.333 via OTA; Option A (21.321 base) is already a
downgrade. "Rollback" here means *return to a known-good, safe, bootable state*, not *return to
pristine 21.333* — that image is not obtainable.

## 2. Candidates

### (a) AT_01 with autorun reverted to the exact stock script  ← RECOMMENDED primary rollback
Build an image identical to AT_01 except `etc/autorun.sh` is replaced by the **genuine stock** 182-byte
script (sha `961a0e1eb8f59609`, extracted verbatim from stock 21.311/21.316 — no kmem, no telnetd, no
adbd). Optionally also remove the `etc/passwd`/`etc/shadow` we added (back to no-creds).
- Pros: same proven-flashable 21.321 container and WebUI route as Option A; returns the device to a
  **clean, safe, bootable** state with no open telnet and no kernel patch; we already hold the exact
  stock autorun bytes, so it's reproducible; 10-section/prefix-0x09 layout unchanged.
- Cons/honesty: it is **not** pristine stock — it inherits **all of AT_01's other binaries**. We have
  only proven AT_01's *autorun* differs from stock (the other 21.316/21.311 binaries are different
  versions, so a true 21.321 binary-level diff was never possible). Any non-autorun tampering
  huaweistockrom may have done would persist. It also lacks WEBUI (AT_01 stripped it) and relies on
  the device's existing webui partition — same as Option A, so no worse than the state we flashed from.
- Status: **BUILT + verified.** `build/B310-927_ROLLBACK_21.321.03.00.306.bin`
  - sha256 `8523414f8d23746a38870b74853f77d660fcc7d6b8b8a6797b29bed7f363c13b`, size 57,868,560 bytes.
  - Built via `python -I tools/build_firmware.py --autorun-only` (new builder mode: replaces only
    `/system/etc/autorun.sh`, adds no creds, no UI). `mod/stock_autorun.sh` is the exact stock script.
  - Independently verified: `/system` (0x590000) is the only changed section; the other 9 are
    **byte-identical to AT_01** (incl. /app); autorun inside the image = stock sha `961a0e1e…`; **no
    etc/passwd, no etc/shadow**; no kmem/telnetd/adbd; 10 sections, prefix 0x09 preserved.
  - **Unsigned**, like every image here, and shares Option-A's **21.321.03.00.306** base/version
    (so it carries the same downgrade-vs-installed-21.333 consideration; not a fix for that).

### (b) Stock 21.316 / 21.311 BINs (downloaded, genuine)
`B310s-927_UPDATE_21.316.01.20.1304.BIN` (sha d401d374…) and `..21.311.03.00.284.BIN` (sha 261cf5ca…).
- Not suitable as the primary WebUI rollback: they are **older board/software builds** (2017/2015 vs
  the unit's 21.333), their vendor packaging says **box-tool flash (Miracle/Volcano Box)**, and
  pushing an older version through WebUI Local Update risks **downgrade rejection** (status 70/80) —
  unverified on the 927, and version-gating behavior is exactly what's still open in (b)-research.
- Where they still help: they are **genuine 11-section stock images WITH WEBUI**, so (i) they are the
  authoritative reference for stock file content (already used to get the clean autorun), and (ii) in a
  deep-brick scenario recovered via the **box-tool / Ethernet-multicast** route, a full genuine stock
  image is the thing you'd want to write — if that route and version gating can be made to work. Treat
  as a **fallback recovery image for route B/box flashing**, not the WebUI rollback.

### (c) Config backup (Control=3 → /nvram.bak)
Per ADMIN_FEATURES.md (device/control Control=3) and reference research.md: an authenticated
`POST api/device/control` with `Control=3` writes `/nvram.bak`, downloadable for export (holds
settings **and secrets/passwords**).
- This is **settings backup, not firmware.** It restores configuration, not the /system image, so it
  **cannot undo an Option-A flash** and is not a firmware rollback.
- Restore path (`POST api/nvramul.cgi`) is an **NVRAM write and is prohibited** by the reference rules
  (never restore nvram.bak / never call nvramul.cgi). So: capture `/nvram.bak` read-only as a
  pre-flash record of settings, but **do not plan to restore it**. Keep it only to re-enter settings
  by hand if a factory reset is ever needed.

## 3. Rollback decision tree (Option-A flash outcomes → action)
Each live action: fresh owner approval, single attempt, no retry loops. UART log read throughout.

- **Flashes, boots, telnet up, NV unlock works** → success; no rollback. (Still verify LAN/Wi-Fi/LTE.)
- **Boots + web UI OK but no telnet** (e.g. login/creds issue) → device is usable and safe; this is a
  *soft* failure. Fix forward (rebuild Option A) rather than roll back; or roll back (a) if you want a
  clean baseline. No urgency.
- **Boots to web UI but NV write `at^nvwrex` refused** (datalock still gating) → not a brick; roll
  back (a) for cleanliness, and wait on the datalock trace / per-kernel patch before retrying.
- **Upgrade rejected at upload (status 70/80), device unchanged** → nothing flashed. Stop, confirm
  device unchanged (same version, `boot_time`, reachable), ask owner. Likely a version/"C version" or
  structural gate (open (b) item) — do **not** keep retrying.
- **No web UI / no LAN after the reboot window (bad boot)** → brick path:
  1. Confirm over **UART** whether it boots at all and where it stops (this is UART's main job; UART
     alone does not reflash — no USB socket).
  2. If the bootloader is alive, force **download mode** and use the **Ethernet multicast** route (B)
     with a recovery image — **UNPROVEN on the 927**: WPS/entry chord and whether the bootloader
     exposes the Ethernet loader must be confirmed on the UART log first. Stop if it doesn't engage.
  3. Recovery image for route B: prefer a genuine stock BIN (b) if version gating allows, else the
     reverted-autorun (a) image.
  4. If neither soft nor Ethernet route works → stop and ask the owner; no deeper hardware route
     without fresh approval.

## 4. Open gaps that block treating rollback as "ready"
- (a) is **built + verified** (sha `8523414f…c13b`). Remaining caveat: it is near-stock, **not
  pristine** — non-autorun AT_01 tampering is unruled-out (no genuine 21.321 binary diff available).
- Route B (Ethernet multicast) is **unverified on the 927** (entry chord, bootloader loader, tool
  provenance) — see UART_RECOVERY.md §4B.
- UART pad map for this board is **unconfirmed** (UART_RECOVERY.md §2).
- No pristine stock 21.333/21.321 WebUI-flashable image exists.
- The datalock make-or-break (does `at^nvwrex` need a kernel patch; is the lock in Linux or VxWorks)
  is still in progress — if the lock lives in the modem/VxWorks, no Linux-side rollback concern, but
  also no Linux patch can help the unlock.

## 5. Consistency note (UART doc)
UART_RECOVERY.md already states UART alone does not reflash (no USB socket) and marks pads + multicast
as unconfirmed — consistent with this plan; no change needed there.

## Recommendation
Rollback **(a)** (reverted-autorun AT_01, creds removed) is **built and hash-verified** and is the
primary WebUI rollback (sha `8523414f…c13b`). Keep genuine stock **(b)** as a route-B/box recovery image.
Capture `/nvram.bak` **(c)** read-only as a settings record only — never auto-restore it. And do not
flash anything until UART + route B are proven and the datalock question is answered.
