# Option A — corrected spec: "minimal root image" for SIM unlock

Supersedes the "telnet-only, decode the checksum" framing in NV_UNLOCK_PROCEDURE.md.
Reconciled against the Build/DeepSeek review and ref/b310s-root/docs (research.md, firmware-build.md).

## What was wrong in my earlier description (conceded)
1. **"Telnet-only, no kmem patch" would NOT unlock.** `atc at^nvrdex/nvwrex` is gated by the AT/NV
   datalock. The vendor autorun zeroes `g_bAtDataLocked` and patches `nv_readEx`/`nv_writeEx`
   precisely to open that path. Drop them and the NV write is refused. Correct Option A keeps a
   **guarded, verified** version of those three patches.
2. **The blocker is NOT the checksum.** Verified: balong.py round-trips the stock image byte-for-byte
   (`rebuild == original: True`), all 14,208 CRC-16/X25 blocks pass. The real gate is the **RSA
   signature** (3222 bytes, leaked Huawei keypair, key hash 778a8d17…, signed with
   `make_pkg_secure_v1_3`) plus **WEBUI version binding** and **downgrade/version checks**. Not to be
   "decoded" from binaries — use the community sign tool + version spoof, as ref/firmware-build.md did.
3. **The AT_01 base is the wrong base.** It is a community "unlock" repack with 10 sections and
   **no WEBUI** section; the proven reference built from a **pristine stock** image (11 partitions
   incl. WEBUI) and spoofed versions. Build from clean stock, not from AT_01.
4. **Version gap is real:** unit runs 21.333.01.00.393; AT_01 base is 21.321.03.00.306 (older).
   Must spoof header version strings up, or the WebUI local-update treats it as a downgrade.
5. **LAN recovery is unproven on the 927.** Reference calls Ethernet multicast community-documented,
   not verified on-unit. Our own README still says: get UART serial recovery first. Treat multicast
   as a hope, not a safety net, until proven.
6. **NV 8268 must be read-verified first.** Read it, confirm it matches the known *locked* pattern.
   If this unit is a datalock/carrier-policy lock rather than the simlock item, 8268 alone may be
   the wrong target.

## Corrected Option A definition
A **minimal root image**, built as:
- Base: **clean stock** B310s-9xx image (NOT the AT_01 repack). Needs sourcing.
- Add: **password-protected** telnet (not the vendor's passwordless telnetd).
- Add: **guarded** AT/NV unlock patches — `g_bAtDataLocked`=0 and the `nv_readEx+0x154` /
  `nv_writeEx+0x54` patches, but with a kallsyms/symbol check and offsets verified against the
  21.321 kernel (not blindly copied from B315s-22).
- Set header version strings to the installed 21.333 version (anti-downgrade spoof).
- Sign with the leaked keypair via `make_pkg_secure_v1_3`, with correct WEBUI sign suffix.
- Stage a verified **stock rollback image** before any flash. UART recovery wired first.
- **No UI work** in this step — irrelevant to unlocking.
Then, once booted with root: `atc at^nvrdex=8268,0,12` (backup+verify) → `at^nvwrex=8268,...` → verify.

## Known gaps in current v1 build (from review)
- v1 has no telnet; UI bundle stale; install.sh asset-path bug; kernel patch has no guard.
- Unproven: whether a signed 10-section (no-WEBUI) 927 package is accepted by the 927 update path.

## Go / no-go questions that decide viability (must answer before building)
- A. Do the three kernel patch targets/symbols exist at the expected offsets in the **21.321 kernel**?
- B. What does the **927 update validator** actually require — signature? WEBUI section? version match?
- C. Is there a clean **stock 927 base image** available to build from?
- D. Is a **UART/serial** recovery path wired and tested? (hard gate before any flash)
