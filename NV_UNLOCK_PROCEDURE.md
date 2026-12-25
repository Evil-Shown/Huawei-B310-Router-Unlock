# NV SIMlock-clear procedure — B310s-927

Source: documented, consistent method for the near-identical Dialog/Mobitel Sri Lanka B310s-925/927
Balong CPE. Same NV layout. Your carrier build (21.333.01.00.393) is the same family.

## IMPORTANT correction to earlier advice
The NV clear is NOT flash-free. On stock firmware there is NO telnet. To run the NV command you must
FIRST flash a **telnet-enabling firmware**, then telnet in and clear the simlock NV item. So:

    flash telnet firmware  ->  telnet in  ->  BACK UP NV 8268  ->  write NV 8268  ->  verify

The actual unlock is a single NV write (item **8268**). No unlock code, no paid service, no USB dongle.

## Why this is lower-risk than a classic brick
- Recovery is **LAN-based**, not serial: Huawei's **Multicast/"Force Upgrade" tool** can re-push a
  firmware over the Ethernet cable even if a web-UI flash fails. You do NOT have to open the case or
  do the "boot shot"/test-point method. (Serial still worth wiring as a last resort — see UNLOCK_PLAN.md.)
- The NV write itself is reversible IF you back up item 8268 first (step 4 below).

---

## Prerequisites
- [ ] A telnet-enabling firmware for this model. Two options:
  - (A) **Minimal, preferred:** a repack that ONLY runs `busybox telnetd` — no /dev/kmem patch, no
        NV autopatch. Needs the checksum/signature decode from ANALYSIS.md §2/§4 done first.
  - (B) The package already in `original/` DOES open telnet, but it ALSO live-patches kernel memory
        with a patch copied from the wrong model (B315s-22) and runs un-audited binaries. Higher
        brick risk. Only as a fallback if (A) isn't ready.
- [ ] `Multicast Upgrade Tool` (Huawei multicast/force-download) on the PC, for recovery.
- [ ] PuTTY (telnet mode).
- [ ] Wired Ethernet PC <-> router. Note the router LAN IP (usually 192.168.8.1).

## Procedure

### 1. Flash the telnet firmware
- Web UI route: Settings -> Local Update -> pick the .bin -> wait for reboot.
  (config.xml confirms `localupdate_enabled=1`, so this path is open — see ANALYSIS.md §4.)
- If Local Update is missing/refuses: power off, run Multicast Upgrade Tool, pick your NIC, tick
  **Force Upgrade**, select the .bin, Start, power on, wait for GREEN network LED, Stop, reboot.
- If anything goes wrong: re-run the Multicast tool with Force Upgrade to re-flash stock. This is your
  safety net.

### 2. Open telnet
- PuTTY -> Connection type **Telnet**, Host = router IP (192.168.8.1), Port 23 -> Open.
- You should land in a root shell (`/ #`). The `atc` binary used below lives in the firmware's
  xbin/ (confirmed present in section #9 of the image).

### 3. Confirm the AT channel
    ATC ATI
- Expect a normal AT identity reply (manufacturer/model/IMEI). If `atc` errors, the AT/NV data
  channel is still locked — the telnet firmware's job is to have unlocked it. Do not proceed until
  `ATC ATI` returns a clean reply.

### 4. *** BACK UP NV 8268 FIRST (do not skip) ***
    atc at^nvrdex=8268,0,12
- This reads the current 12-byte simlock item. **Copy the full output into a file**
  (e.g. nv-8268-backup.txt) and keep it. This is your restore value if anything misbehaves.
- Optional wider backup: also read neighbouring lock items if the firmware exposes an NV dump; save
  whatever it returns.

### 5. Clear the simlock
    atc at^nvwrex=8268,0,12,1,0,0,0,2,0,0,0,a,0,0,0
- Writes item 8268 to the unlocked state (12 bytes: 01 00 00 00 02 00 00 00 0a 00 00 00).
- Reboot the router.

### 6. Verify
- Read it back: `atc at^nvrdex=8268,0,12` — should now show the written value.
- Insert a different carrier's SIM, reboot, check the web UI registers and gets data on the new network.

### 7. Restore (if ever needed)
    atc at^nvwrex=8268,0,12,<the 12 bytes you saved in step 4>
- Writes your original simlock item back.

---

## What I can and can't do
- CAN: help build the minimal telnet-only firmware (option A) once we decode the checksum/signature;
  read/interpret the `ATC ATI` and `at^nvrdex` output with you; confirm the write value and the
  byte count; walk the Multicast recovery if a flash fails.
- CAN'T / won't: flash the router or run the telnet session for you, and I won't have you enter any
  guessed value. You run the device-side steps; I verify and guide.

## Open items to nail down before step 1
- Decode checksum/signature path so we can build the SAFE minimal telnet firmware (option A) instead
  of flashing the risky package (option B). This is the Phase-2 work in ANALYSIS.md.
- Confirm `at^nvrdex` is available in whichever telnet firmware we use (needed for the step-4 backup).
