# B310s-927 Unlock Plan

Device: Huawei B310s-927, HW WL1B310TM, SW 21.333.01.00.393 (carrier-locked stock).
Two separate goals, done in order. Phase 1 is safe and reversible. Phase 2 is risky and gated.

---

## Phase 1 — SIM / network unlock (use any provider). SAFE. Do this first.

Goal: router accepts any carrier's SIM. No firmware flashing. Uses the device's own unlock mechanism.

### How the lock works
- The router has a SIMlock tied to its IMEI. Insert a non-accepted SIM and the web UI shows an
  "Enter unlock/NCK code" field. Enter the correct code once -> permanently unlocked.
- There is a **wrong-attempt counter** (typically 10). Burn through it with guesses and the UI
  stops accepting codes -> then only the USB tool route (dc-unlocker) can recover it.
  **RULE: never type a guessed code. Only enter a code from a real source.**

### Code source (this 2018 build uses Huawei's NEW algorithm)
- Free/old calculators do NOT work on this build. The code must come from a paid service:
  - **dc-unlocker.com** (USB method, ~a few EUR): detects the modem over USB, reads IMEI, and can
    unlock even if the attempt counter is already exhausted. Most reliable for B310.
  - Or an IMEI-based NCK service (unlockunit / directunlocks etc.) — cheaper but code-entry only,
    so it fails if the counter is already burned.

### Your steps
1. Read the **IMEI** (dial *#06# is phone-only; for the router use the web UI device-info page, or
   the label on the underside). Record it.
2. Insert a **different carrier's SIM**, reboot, open the web UI. Confirm it shows an
   unlock-code prompt (not just "no service"). Note the **remaining attempts** if shown.
3. Pick a code source above and obtain the NCK for that IMEI.
   - Entering payment details / codes is yours to do, not mine.
4. Enter the code **once** in the web UI prompt. Done = any SIM works.

### What I can do for you here
- Walk through the dc-unlocker USB steps once the router is in USB/modem mode.
- Check the web UI's unlock page and read the lock status / attempt counter with you.
- Verify success afterward (band/registration on the new SIM).

> Note: the firmware "unlock" package in `original/` is the *bypass-without-code* route (it NV-patches
> the lock). It is NOT needed for Phase 1 and is dangerous — see Phase 2. Do the code route first.

---

## Phase 2 — Firmware unlock / modding (root, telnet, custom UI). RISKY. Plan only.

Gated: do NOT flash anything until all prerequisites below are met.

### Prerequisites (hard gates)
- [ ] USB-UART serial console wired to the board's TX/RX/GND (3.3V) and a fastboot/serial recovery
      path proven to work — so a bad flash can be recovered.
- [ ] Official **stock** package for *this exact* model + the matching **webui** image, kept as the
      known-good restore image.
- [ ] Checksum + signature path decoded (see ANALYSIS.md §2, §4): confirm whether fastboot enforces
      RSA/hash on a flashed image before trusting any repack.

### Known hazards (from ANALYSIS.md)
- The huaweistockrom package's `autorun.sh` opens an **unauthenticated root telnet** shell, starts
  adb, and patches kernel memory via /dev/kmem. The patch comment is from a *different* model
  (B315s-22). Its compiled binaries are un-audited. **Do not flash it as-is.**
- The package contains **no web UI** (webroot/ is empty); the UI lives in a separate `webui`
  partition this image never writes. A custom UI needs its own webui image.

### Intended safe approach (once gated)
1. Get root the least-destructive way first (e.g. a controlled telnet/adb enable) rather than a full
   NV-patch flash, confirm over serial, and read back NV/lock state.
2. Build a clean repack: reuse the 55AA5AA5 section layout, recompute header checksums, stay within
   ptable sizes, keep the stock autorun (drop the telnet/kmem hack).
3. Flash the webui partition separately with the custom UI (see ADMIN_FEATURES.md).
4. Every step: verify over serial, keep the stock restore image ready.

---

## Status
- Phase 1: not started — waiting on IMEI + foreign-SIM lock-prompt check.
- Phase 2: blocked on serial recovery + stock/webui images + signature decode.
