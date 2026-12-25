# B310s-927 — UART / serial recovery and pre-flash checklist

Read-only research. No device was contacted or opened. Everything about physical pad
locations on OUR board is **UNCONFIRMED** until probed on the actual unit. Sources: the local
reference project (`ref/b310s-root/docs/flash-and-rollback.md`), the Balong modding community
(`ref/lte-routers-mods/`), the kernel cmdline in `ANALYSIS.md` (`console=ttyAMA0`), and the
standard "find the UART" method (jcjc-dev; a B315s-22 sister-board UART thread exists but is
photo-based and board-revision-specific).

Why this matters: per the project README and the reference runbook, **nothing is flashed until a
serial recovery path is wired and tested.** The B310s-927 has **no USB socket** (only RJ45 + phone
+ power), so the only out-of-band recovery is UART + the bootloader's Ethernet download mode.

---

## 1. Serial parameters (high confidence)
- Levels: **3.3 V TTL** (NOT RS-232, NOT 5 V — 5 V can kill the SoC pin).
- Speed: **115200 8N1**, no flow control. Kernel console is `ttyAMA0` (ARM PL011 UART), the Balong
  default; the bootloader (fastboot) uses the same port/speed.
- Adapter: a 3.3 V USB-TTL dongle (CP2102/FT232 set to 3.3 V, or PL2303). Common GND with the router.
  Connect adapter **TX→router RX**, **adapter RX→router TX**, **GND→GND**. Do **not** connect the
  adapter's VCC — the board powers itself.

## 2. Finding the pads (UNCONFIRMED on our board — must verify)
Balong CPE boards expose a 4-pin UART, usually an unpopulated header or 4 test pads near the SoC/RAM.
Procedure (power OFF, board out of case; opening the case voids warranty and risks the antenna cables):
1. Look for a row of 4 pads/holes: order is typically `VCC  GND  TX  RX` or `GND TX RX VCC`, but
   **do not assume order** — identify each pad:
   - **GND**: continuity (multimeter) to the metal shield / PSU negative. 0 Ω to shield = GND.
   - **VCC**: steady ~3.3 V to GND at power-on (leave this pad unconnected).
   - **TX (router→PC)**: idles at ~3.3 V, drops/flickers during boot (scope or a logic probe shows
     activity a second or two after power-on). This is the pad you read from.
   - **RX (PC→router)**: usually quiet, often has a series resistor to the SoC.
2. Tack thin wires or use pogo pins. Confirm with a scope/logic analyzer at 115200 before trusting it.
3. If no 4-pad group is obvious, the SoC's UART lines can be traced from the Hi6921's known UART
   balls, but that needs the board schematic — treat as advanced.
> Record the verified pad map for THIS unit here once probed; until then treat §2 as a method, not a map.

## 3. What a normal boot log looks like (what to expect once connected)
At 115200 you should see, in order:
- the **fastboot/bootloader** banner (the section-#0 "fastboot" image; strings `nvdload`,
  `ramdisk_dload`, `webui`, `rsa calc error`, `hash calc error` live here) and a short
  countdown/prompt window;
- the **Linux 3.4.x** kernel boot (cmdline `root=/dev/ram0 rw console=ttyAMA0 ... rdinit=/init`),
  then initramfs `/init` running `init.rc`;
- partition mounts (`/system`, `/app`, `/app/webroot` = webui), `/system` remounted **ro** (init.rc
  line 169), `symlink /system/etc /etc` (line 27), rootfs remounted **rw** (line 185);
- `class_start default` (line 374) → our `autorun.sh` runs (telnetd should come up here);
- modem/VxWorks bring-up chatter.
A healthy boot reaching a shell/login confirms the flash booted. A loop that never reaches
`class_start` / mounts = bad flash → use the recovery routes below.

## 4. Recovery routes, best → last resort
These mirror the reference runbook's decision tree. **Each live action needs fresh owner approval;
no retry loops; single attempts only.**

### A. WebUI local update (soft, preferred) — no UART needed
`192.168.8.1 → Settings → Local Update`, upload the `.bin`, poll `OnlineUpdateStatus`
(60=progressing, 90/100=success, 70/80=failed). This is how the Option-A image is intended to flash.
If it fails cleanly and the device is unchanged, stop — do not jump straight to hardware.

### B. Ethernet multicast — ONLY helps a still-booting OS (NOT a bootloader rescue on 927)
CORRECTION (2026-12-25, from firmware inspection): the multicast upgrade is a **userspace daemon**
(`multiupg` in /app, supervised by syswatch); it binds 224.0.0.119 only while the OS runs. The
bootloader (fastboot) has **only USB** recovery (strings: USB FastBoot, download:, flash:) — no
network/WPS/multicast, and the 927 has no USB port. So "power off → hold WPS → tool detects router"
is a procedure from OTHER Huawei models and does **not** work here for a non-booting device. This
route can only re-flash a system that still boots — the same thing WebUI already does.
Legacy steps (only relevant to a live-but-broken OS):
1. PC wired NIC static `192.168.8.100/24`; straight Ethernet to the LAN port.
2. Power off; **hold WPS while powering on** to enter recovery/multicast mode (exact chord
   unverified on our unit — confirm via the UART log that it entered download mode; stop if not).
3. Run the Multicast Upgrade Tool (Huawei "qflash"/`qhuaweiflash` by forth32, or the vendor tool),
   select the NIC + exact BIN, **confirm device discovery before sending**, send once, wait for reboot.
Caveats: unverified on this model/firmware; tool provenance must be checked; the bootloader must
actually expose the Ethernet loader (the UART log is how you confirm it does). This is the route a
bricked unit most likely needs, and UART is what tells you whether it engaged.

### C. UART/serial (last resort) — diagnosis + triggering download mode
UART by itself does not reflash a 58 MB image quickly, but it is essential to:
- read the boot log and see *why* a flash failed;
- interrupt the bootloader during its prompt window to force `dload`/download mode so route B can run;
- confirm the device is alive at all when it's dark on Ethernet.
Full serial reflash (xmodem/dload over UART) is slow and model-specific; prefer B once the bootloader
is in download mode. Opening the case + soldering is the reason this is last.

## 5. Pre-flash checklist (all must be YES before any flash)
- [ ] UART pads **verified on this unit** (§2) and a readable 115200 boot log captured at least once.
- [ ] Route B (Ethernet multicast) tool obtained, provenance checked, and the WPS/download entry
      **observed working on the UART log** (dry run, no send).
- [ ] A known-good **stock rollback image** staged and hash-verified. NOTE: we do **not** yet have a
      clean stock 21.321/21.333 BIN (see OPTION_A_RESEARCH_C.md); the only same-version image we hold
      is AT_01 itself. A rollback image is still an open gap — resolve before flashing.
- [ ] Candidate image hash matches: Option-A v2 = `9e8cf3ad46c400a7156deb7c2a7912a7e0bafadf27c6c46450db8d672b0aee4f`.
- [ ] Datalock question resolved (does `atc at^nvwrex=8268` work without the kmem patch?) — DeepSeek's
      open item. If unresolved, the flash still only *tests* that; accept that risk knowingly.
- [ ] Stable power for the router and PC (no battery; don't interrupt during update).
- [ ] Single-attempt plan with explicit stop conditions; owner approval for the specific action.
- [ ] Record baseline first: firmware/WebUI version, IMEI/serial/MAC (never modified), SIM/LTE state.

## 6. Hard rules (from the reference project)
- Only ever flash the **System/APP/WEBUI**-class content; never write NVRAM/IMEI/RF-calibration via a
  flash. (The Option-A image touches only the system section.)
- Never restore `nvram.bak` / call `api/nvramul.cgi`; never use `diagd` NV-write types.
- No automation, scheduler, or auto-upload. One human-approved attempt at a time.
- If both soft routes fail, stop and ask — no hardware route without fresh approval.

## 7. Open items specific to our 927 (not yet answered)
- Exact UART pad map for this board revision (§2 is a method, not a confirmed map).
- Whether the 927 bootloader exposes the Ethernet multicast loader (route B) — confirm on UART.
- A clean stock rollback BIN for 21.321/21.333 (none sourced yet).
- The datalock/`at^nvwrex` make-or-break (DeepSeek, in progress).
