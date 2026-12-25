# Option A — Task (c) research: clean stock base, section diff, signature/WEBUI layout

Read-only. No firmware files / tools/ / mod/ / build/ / ui-app/ / balong.py edited. Router not
contacted, nothing flashed, no downloaded file executed. 2026-12-25. Updated after downloading two
genuine stock images. Incorporates DeepSeek's (a)/(b) findings.

## HEADLINE (hypothesis, not conclusion)
**No RSA signature trailer is present in ANY of the four 927 images examined** (2 genuine stock, the
AT_01 unlock repack, the 2014 Universal). The vendor note flashes the unsigned AT_01 via plain WebUI
Local Update. This is *consistent* with the 927 update path not enforcing an RSA signature — but it
is **a hypothesis, pending the other agent's (b)**. Counter-evidence is real: the binaries carry
verify machinery (`libwebsdk`: `RsaSSL_Verify`, `Sha256*`, `RsaPublicKeyDecode`; `update`:
`<sign>%s</sign>`, `.hash`, "check bin C version failed"; `multiupg`: `VerifyOneKeyPacket failed`,
"full pkt crc check"). A verification code path exists; whether the 927 local-update route actually
invokes it is unproven. A vendor note is not a validator. **Do not drop signing/version-spoof work
until (b) confirms.**

## 1. Images examined (all parse; CRC round-trips clean)
| image | version | size | sha256 | prefix dword | sections | WEBUI (0x5b0000) | sig trailer |
|---|---|---|---|---|---|---|---|
| AT_01 (unlock repack) | 21.321.03.00.306 | 57,869,236 | 1411368112274edf8d077b03820734c7d49753e2473142e6f31d89915c24ffd9 | 0x09 | 10 | **NO (stripped)** | none |
| Universal (local) | 21.110.99.02.00 (2014) | 54,759,284 | 081a0668cded51eee95126c2e286624bb0cf3fc12269d9fd955cdbfe6cad9fa0 | 0x09 | 10 | no | none |
| STOCK STC (dl) | 21.316.01.20.1304 (2017) | 65,252,072 | d401d374281548b93876dcc3a2b4feb282789c023304869469f1a1ecfd475469 | 0x0d | **11** | **YES ~9.3MB** | none |
| STOCK India (dl) | 21.311.03.00.284 (2015) | 67,663,456 | 261cf5ca2c869fed6b73b151b582b86cd8b0709f3948bbfeb844066fc07abff3 | 0x0d | **11** | **YES ~9.5MB** | none |

Section order (stock, 11): fastboot 0x110000, oeminfo? 0x200000, ptable 0x010000, kernel 0x090000,
vxworks 0x220000, m3image 0x230000, dsp 0x240000, nv 0x250000, system 0x590000, app 0x5a0000,
**webui 0x5b0000**. Repacks drop the last one (and set the prefix dword 0x0d->0x09).

## 2. CORRECTION to my earlier note: stock 927 DOES have WEBUI
My first pass said "no WEBUI is normal for the 927." **Wrong.** Genuine stock 927 images are 11-section
and **include a ~9 MB WEBUI (0x5b0000)**. The AT_01 unlock repack **removed** WEBUI (10 sections) and
changed the leading prefix dword from 0x0d to 0x09. So:
- A proper clean Option-A base must be an 11-section image **with WEBUI** (matters for the WEBUI
  version-binding the (b) validator may check).
- The prefix dword (0x0d stock vs 0x09 repack) is an unexplained field — **flag for (b)**: a validator
  that reads it could reject a repack. Meaning unknown (not the section count: 11!=13, 10!=9).

## 3. Signature / WEBUI layout — evidence
- **No appended signature block on any image.** `FFAAAFFA` marker count = 0 in all four; files end in
  cpio-trailer/zero padding; the structure is fully accounted for by prefix + sections + per-4KiB
  CRC-16/X25 tables with zero trailing bytes. This is NOT like the B310s-22 stock image (3222-byte
  signature trailer, key hash 778a8d17...). The 927 line, even genuine stock, ships without that trailer.
- **"Can a 927 package be signed at all":** no signed 927 UPDATE.APP was found; every 927 image in hand
  is unsigned-container style, so we have no 927 sample from which to extract a key hash / sign string.
  If (b) finds the validator requires a signature, the signing route is unproven for the 927 and would
  need a signed 927 sample we don't have.

## 4. autorun.sh diff — CONFIRMED exactly what huaweistockrom added
Stock `etc/autorun.sh` is **identical across both stock builds** (182 bytes, sha 961a0e1eb8f59609):
```
#!/system/bin/busybox sh
mkdir bin ; ln -s /system/bin/sh /bin/sh
/system/sbin/NwInquire &
busybox echo 0 > /proc/sys/net/netfilter/nf_conntrack_checksum
/etc/huawei_process_start
```
No kmem, no telnetd, no adbd, no nv patches. AT_01's `etc/autorun.sh` (859 bytes, sha d36ae263...) =
the stock 182 bytes **plus** exactly: zero `g_bAtDataLocked` via /dev/kmem; `nv_readEx+0x154` ->
`B` patch; `nv_writeEx+0x54` -> NOP (with the `# B315s-22_21.321.03.00.00` comment); `busybox telnetd
-l /bin/sh`; `/system/xbin/adbd &`; `/app/webroot/webui_init.sh`. **This is precisely the hack block.**

Scope limit: this confirms the autorun delta is exactly the known hack. It does NOT prove "ONLY autorun
changed" across all of system/app — the stock samples are 21.311/21.316, older than AT_01's 21.321, so a
full byte-diff of every binary is version noise, not edit isolation. A definitive "nothing else changed"
proof still needs a genuine stock **21.321** image, which is not publicly available.

## 5. Are the MIRA builds a usable base? NO — older reference only
Both downloaded images are genuine stock **UPDATE.APP** (not a different format), but **older board/software
builds**: 21.311.03.00.284 (2015, India) and 21.316.01.20.1304 (2017, STC). AT_01 is 21.321 (2018); the
unit runs 21.333.01.00.393. Flashing shipped as Miracle Box / Volcano Box (per their How-to), i.e. a
box-tool/USB route, not WebUI local update. **Do not treat these as a clean flash base for 21.321/21.333.**
Value: (i) they give the authoritative **stock autorun.sh** (above) and (ii) they prove stock 927 =
11-section with WEBUI and no sig trailer. They are reference, not the base.

## 6. Install-note wording (exact)
From the AT_01 package's own `How to Install.txt` (the unsigned-WebUI claim):
> "3. In Device Settings > Local Update > Open this B310-927_U_UPDATE_21.321.03.00.306_AT_01.bin
>  4. Click Update and wait for Updating.  5. After updating your Router will be Unlocked."
It does **not** name a web UI version or any tool — just the WebUI Local Update page. The MIRA stock
packages instead say: "Use Miracle Box Software or Volcano Box Software to Flash this firmware."

## 7. Go/no-go status for Option A
- Clean base: **no public clean stock 21.321 or 21.333** found. Options narrow to (i) build on the
  installed 21.333 (we have no standalone image of it — OTA only), or (ii) accept AT_01 as near-stock
  and surgically revert its autorun (we can now reproduce a clean stock autorun exactly, 182 bytes),
  rebuilding with WEBUI concerns noted. Revert-autorun is now *more* feasible since we hold the exact
  stock autorun content — but AT_01 also lacks WEBUI, so it is not fully stock.
- Signing: **hypothesis** that 927 needs none; hold until (b).
- Kernel patches (DeepSeek (a)): offsets are **wrong for the 927 kernel** (nv_writeEx+0x54 lands in
  Tbsp_nvm_get_nv_num -> runaway writes). Must drop or re-derive against the exact on-device kernel.
- Downgrade 393->306 and UART recovery: still unverified / still required before any flash.

## Downloaded artifacts (isolated, not executed, not flashed)
Folder: `%LOCALAPPDATA%\Temp\claude\s\452504759888\scratchpad\mira_dl\`
- z1.zip 38,944,737 sha 4300a5eab7e4cd608c9902a5a69755077f4d7baec732351539d9057d5c681ebe
  <- https://androiddatahost.com/wp-content/uploads/Huawei_B310S-927_1082V200R001_B316D01SP20C1304_MIRA.zip
- z2.zip 38,988,756 sha ab8f83734064d8fc464eec34a13779cd0d93e80dc5a15bf76c2ab88711c4c077
  <- https://androiddatahost.com/wp-content/uploads/Huawei_B310S-927_TCPU-V200R001B311D03SP00C284_India_05013EWV_MIRA.zip
Landing pages via huaweistockrom.com/huawei-b310s-927 -> androiddatahost.com/hu9ft (Scribd doc 728388309
for the second). Vendor claims "officially released by Huawei Mobility LLC", ClamAV/Sophos-scanned —
unverified by us. These are scratch copies; say the word and I'll delete them.
