# B310s-927 unlock project — index

Device: Huawei B310s-927, HW WL1B310TM, stock SW 21.333.01.00.393, web UI 17.100.09.00.03.
Goal: **SIM/network unlock ("any provider")**. The custom web UI is parked; unlock is the priority.

> Status: all read-only research, both firmware images, and all paperwork are DONE and cross-verified.
> **UART is NOT required** (owner declined wiring; the reference flashed over WebUI without it). Next
> step is the no-wire **WPS + Ethernet multicast recovery test**; nothing is flashed until a recovery
> route is tested (or the owner accepts no safety net) and the approval block is signed. FLASH_RUNBOOK.md §0.
>
> Note: a WebUI update writes the **whole 21.321 stack** over 21.333 — on success you land on 21.321
> (a downgrade), and **21.333 is not recoverable** (OTA-only). Rollback (a) → clean 21.321, not 21.333.

## Documents (read in this order)
| Doc | What it covers |
|---|---|
| [UNLOCK_PLAN.md](UNLOCK_PLAN.md) | The two unlock meanings; why the code route is a dead end (new-algo NCK) → NV route |
| [NV_UNLOCK_PROCEDURE.md](NV_UNLOCK_PROCEDURE.md) | The NV simlock-clear itself: `atc at^nvrdex/nvwrex=8268`, backup-first |
| [OPTION_A_SPEC.md](OPTION_A_SPEC.md) | Corrected Option-A definition: minimal root image, not "telnet-only / decode checksum" |
| [OPTION_A_RESEARCH_AB.md](OPTION_A_RESEARCH_AB.md) | **(DeepSeek)** (a) kernel-patch offsets wrong for this kernel; (b) signing likely not enforced; datalock trace |
| [OPTION_A_RESEARCH_C.md](OPTION_A_RESEARCH_C.md) | Stock sourcing + section/signature/WEBUI layout; stock 927 is unsigned & 11-section w/ WEBUI |
| [OPTION_A_BUILD.md](OPTION_A_BUILD.md) | How the Option-A image is built + the read-only-/etc fix (shipped creds) |
| [ROLLBACK_PLAN.md](ROLLBACK_PLAN.md) | Three rollback candidates + failure-mode decision tree; rollback (a) built |
| [UART_RECOVERY.md](UART_RECOVERY.md) | Serial params, finding pads (UNCONFIRMED), boot log, recovery routes, pre-flash checklist |
| [FLASH_RUNBOOK.md](FLASH_RUNBOOK.md) | The gated WebUI flash + verification + owner-approval block |
| [ANALYSIS.md](ANALYSIS.md) | Original package reverse-engineering (sections, CRC, autorun hack) |
| [ADMIN_FEATURES.md](ADMIN_FEATURES.md) | WebUI endpoints/features (parked UI work) |

## Build images
| Image | Role | Size | SHA-256 |
|---|---|---|---|
| `build/B310-927_OPTIONA_21.321.03.00.306.bin` | **Flash candidate** (minimal root → unlock) | 57,871,216 | `9e8cf3ad46c400a7156deb7c2a7912a7e0bafadf27c6c46450db8d672b0aee4f` |
| `build/B310-927_ROLLBACK_21.321.03.00.306.bin` | **Rollback** (AT_01 + stock autorun, no creds) | 57,868,560 | `8523414f8d23746a38870b74853f77d660fcc7d6b8b8a6797b29bed7f363c13b` |
| `build/B310-927_CUSTOM_21.321.03.00.306_v1.bin` | old UI build (superseded, parked) | — | — |

Both active images are **unsigned** and **21.321.03.00.306-based** (installed unit is 21.333 → a
downgrade). Builder: `python -I tools/build_firmware.py` with `--option-a` / `--autorun-only`
(`--version` spoof available but OFF). Reproduce commands in OPTION_A_BUILD.md / ROLLBACK_PLAN.md.

## Where it stands
- **Done:** checksum/CRC solved (round-trips byte-exact); unlock strategy corrected; Option-A v2 built &
  independently verified; rollback (a) built & verified; stock images sourced; UART + flash + rollback
  runbooks written.
- **Key finding:** the SIM lock is NV item **8268**; the real unlock is one `at^nvwrex` after root.
- **Open (resolved only on hardware):**
  1. **Datalock** — does `atc at^nvwrex=8268` work with NO kernel patch? Static trace is timeboxed/
     unproven; the live `ATC ATI` → `at^nvrdex=8268,0,12` test on the Option-A image decides it. The
     vendor kmem patch is NOT used (its offsets are wrong for this kernel — OPTION_A_RESEARCH_AB.md).
  2. **Downgrade 393→306 acceptance** — unverified; `--version` spoof is the lever if it's rejected.
  3. **Ethernet multicast recovery on the 927** — unverified (entry chord, bootloader loader, tool).

## Next steps (owner — no wiring)
1. Take the WebUI settings backup (System → Backup; Control=3 → `/nvram.bak`). Zero risk.
2. Test the **WPS + Ethernet multicast recovery** (no case-opening): power off → hold WPS → power on
   with the multicast tool listening. If the router shows up in recovery mode, you have a no-solder
   safety net. (UART in UART_RECOVERY.md is optional extra insurance only.)
3. If that works (or you accept no safety net): FLASH_RUNBOOK.md §7 approval signed → single WebUI
   upload of Option-A v2 → the `atc at^nvrdex=8268` test. The live result settles the datalock question.

## Hard rules
Only System/APP/WEBUI-class content is ever flashed — never NVRAM/IMEI/RF-calibration via flash. Never
restore `nvram.bak` / call `api/nvramul.cgi`. One owner-approved attempt at a time, no retry loops. No
flashing before UART recovery is wired and tested.
