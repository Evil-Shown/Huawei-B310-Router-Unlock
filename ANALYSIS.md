# B310-927 UPDATE 21.321.03.00.306 (huaweistockrom.com "unlock" package) - read-only analysis

Nothing from the image was executed or flashed. The original .bin was not modified.
Extraction used only a Python newc-cpio parser (`-I`, symlinks written as `*.SYMLINK.txt`, devices skipped).

## 1. File
- `original/B310-927_U_UPDATE_21.321.03.00.306_AT_01.bin`, 57,869,236 bytes (0x37303B4)
- sha256 `1411368112274edf8d077b03820734c7d49753e2473142e6f31d89915c24ffd9`
- The copy under `Huawei_B310S-927_21.321.03.00.306_Without_Open\Firmware\` has the same size.
  The .url file was not opened.

## 2. Package format (Huawei/Balong "UPDATE.APP" style, platform HI6921_V711_CPE)
- 0x00-0x5B: a leading dword `09 00 00 00`, then zeros (package prolog).
- At 0x5C, and again at each section, there is a section header:
  `55 AA 5A A5` magic, header length (u32, LE), `01 00 00 00`, hw id `"HWEW11.1"`,
  section type (u32, e.g. 0x110000), data length (u32), build date `2018.09.15`, time `11:39:04`,
  `":BV7R11C:21.321.03.00.306"`, then checksum material.
- Header length grows with data size (0xB8 for 176 KB, 0x322C for 26 MB). That fits a 2-byte CRC16 per
  4 KiB block after a fixed part. This is inferred, not fully reverse-engineered.
- Data follows each header directly. Sections are 4-byte aligned. The 10 sections cover the whole file with no gaps.
- No stand-alone RSA signature block was seen in the package header.
  The fastboot string table does contain "rsa calc error" and "hash calc error".
  Whether the bootloader enforces a signature on this image was not determined.
- The header checksum scheme must be recomputed after any edit.

## 3. Sections
Section header offsets are listed with the data start (hdr end) and length.

| # | hdr off | data off | len | type id | content |
|---|---------|----------|-----|---------|---------|
| 1 | 0x5C | 0x114 | 0x2AF4A (175,946) | 0x110000 | ARM bootloader "fastboot" (starts `0a0000ea`). Strings: nvdload, ramdisk_dload, "webui", rsa/hash calc error |
| 2 | 0x2B060 | 0x2B0C6 | 0x1414 | 0x200000 | small blob, 5,140 bytes. Not identified (possibly m3boot or oeminfo) |
| 3 | 0x2C4DC | 0x2C540 | 0x800 | 0x010000 | partition table `pTableHead`, "ptable 1.00", HI6921_V711_CPE |
| 4 | 0x2CD40 | 0x2D834 | 0x5484F6 (5.5 MB) | 0x090000 | "KERNEL": zImage plus initramfs. Cmdline `root=/dev/ram0 rw console=ttyAMA0 rdinit=/init mem=0x9200000` |
| 5 | 0x575D2C | 0x5771CA | 0xA1DF23 (10.6 MB) | 0x220000 | "VXWORKS" (modem/baseband RTOS image) |
| 6 | 0xF950F0 | 0xF9516A | 0xB8BC | 0x230000 | "M3IMAGE" (Cortex-M3 firmware) |
| 7 | 0xFA0A28 | 0xFA0F16 | 0x24528C | 0x240000 | "DSP" |
| 8 | 0x11E61A4 | 0x11E6686 | 0x23F459 | 0x250000 | "nv" (NV defaults / nvdload) |
| 9 | 0x1425AE0 | 0x1428D0C | 0x18E4400 (26.1 MB) | 0x590000 | cpio newc, Android 4.4.1 style /system: `bin` (toolbox + symlinks, ctf.ko, busybox), `etc`, `lib`, `xbin` (adbd, atc), `build.prop` (p711, KOT49E test-keys), 192 entries. Size matches ptable "app" (0x1900000) |
| 10 | 0x2D0D10C | 0x2D0E5B2 | 0xA21E00 (10.6 MB) | 0x5A0000 | cpio newc, 121 entries: `bin` (webserver, update, multiupg, device, router...), `lib` (libwebsdk etc.), `config` (xml, certs), and an EMPTY `webroot/` dir. Size fits ptable "om" (0xC00000) |

Section-to-partition mapping for #9 and #10 is inferred from size and content only.
The section-type to ptable-id mapping was not decoded.

Partition table entries (name, offset, size, as decoded):
- m3boot 0x0 / 0x40000
- fastboot 0x40000 / 0x1C0000
- nvbacklte 0x200000 / 0x200000
- nvdefault 0x400000 / 0x200000
- nvimg 0x600000 / 0x400000
- nvdload 0xA00000 / 0x400000
- oeminfo 0xE00000 / 0x400000
- kernel 0x1200000 / 0x800000
- kernelbk 0x1A00000 / 0x800000
- m3image 0x2200000 / 0x200000
- dsp 0x2400000 / 0x600000
- misc 0x2A00000 / 0x200000
- vxworks 0x2C00000 / 0x2800000
- wbdata 0x5400000 / 0x100000
- reserve2 0x5500000 / 0x100000
- reserve3 0x5600000 / 0x300000
- om 0x5900000 / 0xC00000
- app 0x6500000 / 0x1900000
- webui 0x7E00000 / 0x3000000

These offsets and sizes are read from the raw ptable bytes and were not cross-checked.

## 4. Web UI
- This package contains NO web UI section. `webroot/` in the om/app cpio is an empty directory.
- `etc/autorun.sh` calls `/app/webroot/webui_init.sh`. That script is not in the package.
- The device has a separate `webui` partition (0x7E00000, 48 MB) that this image never writes.
- Flashing this image leaves the existing webui partition in place. Whatever webui_init.sh is already there will still be run.
- The web UI is therefore stored and flashed as its own partition image (usually `WEBUI_*.bin` / a webui section).
  Repacking it requires a webui image, which is not in this package.
- `webui/config/update/config.xml`: `localupdate_enabled=1` and `force_update_enabled=1`.
  Local-file update from the UI is allowed and a forced update is allowed.
- `bin/update` and `bin/multiupg` contain strings for sha256, `.hash`, RSA_public_encrypt, PEM_read_RSA_PUBKEY,
  CRC32 and "full packet verify". `libwebsdk.so` has RsaSSL_Verify and Sha256 (wolfSSL/CyaSSL-style).
  The device-side update logic does hash and CRC checks, and likely RSA, in some form.
  Which of these is enforced for local updates was not confirmed. That needs disassembly.

## 5. Suspicious / vendor-modified content
`/system/etc/autorun.sh` (section #9, mode 0777, 859 bytes) is the key finding:
1. `busybox telnetd -l /bin/sh` starts an UNAUTHENTICATED root telnet shell, reachable from the LAN.
2. `/system/xbin/adbd &` starts adb. `xbin/adbd` and `xbin/atc` are in the image, and both are mode 0600/0777.
3. It live-patches the kernel through `/dev/kmem` at boot:
   - zeroes `g_bAtDataLocked` (unlocks AT data commands)
   - patches the instruction at `nv_readEx+0x154` to `BF FF FF EA` (an unconditional branch)
   - patches `nv_writeEx+0x54` to a NOP (`00 00 A0 E1`).
   A comment says `# B315s-22_21.321.03.00.00`, so it was copied from another model's patch.
   This is the typical "NV/IMEI/lock bypass" hack and is what makes it an "unlock" package.
4. It runs `/system/sbin/NwInquire &`. That binary was not found in the extracted tree (not in `bin`; `sbin` is absent).
Nothing in the autorun or in `/etc` of either cpio contacts a remote host. No wget/curl calls or hard-coded URLs/IPs were found in scripts.
- `huawei_process_start` is stock-looking and links wget/tftp/ftpget busybox applets.
- `insmod_ctf_ko.sh` and `mass_boot.sh` look stock.
- I did not have an official image to diff against, so "modified" is judged from content only.
- Compiled binaries (webserver, router, device, update, atc, adbd, kernel, vxworks) were NOT reverse engineered.
  A backdoor or modified binary inside them is not ruled out.
- `config/netplatform/certs/server.key.unsecure` ships a private TLS key. It is the vendor's stock default and is shared by every unit.
- `build.prop` says `test-keys`, and the build user is `lwx352797`, an engineering build string.

## 6. To repack safely
- Do not flash this image unmodified on a device you care about: it opens root telnet and patches kernel memory.
- Reuse the 55AA5AA5 section layout. For each changed section, rewrite the data length and the CRC table in the header (inferred as CRC16 per 4 KiB, to be confirmed).
- Do not change section sizes beyond the ptable limits.
- Before editing, confirm the checksum algorithm and the bootloader RSA/hash path (disassemble fastboot sections #1 and `libwebsdk.so`/`update`).
- Obtain an official stock package for the same model (and the matching webui image) to diff against and as a recovery path.
- Keep a full backup and have the device's recovery method (fastboot/serial/USB dload) ready first.
