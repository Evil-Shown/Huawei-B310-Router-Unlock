# Option A — (a) kernel-patch verification and (b) validator notes

Read-only static analysis. No device was contacted, nothing was flashed or executed.
Scope: the `AT_01` package `B310-927_U_UPDATE_21.321.03.00.306_AT_01.bin` (original/),
its kernel section (type `0x090000`), and the om-section binaries `update`, `multiupg`,
`webserver`, `libwebsdk.so`.

## (a) Do the three kmem patches in autorun.sh match the 21.321 927 kernel?

### Kernel image and symbol table

- Kernel blob: carved gzip member `unpacked/u2018_kernel_gz/gz_00_579c_raw.bin`
  (8,766,444 bytes, raw base `0xc0008000`, `Linux version 3.4.5 ... #3 PREEMPT Sat Sep 17 2016`,
  build paths `/usr1/code/B310s_927/...` — genuinely a B310s_927 build).
- kallsyms parsed: 49,827 symbols, addresses at file `0x5ca8e4`, names at `0x5fb380`,
  markers `0x68cb9c`, token table `0x68ceb0`, token index `0x68d250`.
- Address → file offset mapping is linear: `file_off = va - 0xc0008000`.

### Symbols found (21.321 / 21.333-line kernel in AT_01)

| Symbol | VA | File off | Size / next symbol |
|---|---|---|---|
| `g_bAtDataLocked` | `0xc0802cc4` | `0x7facc4` | data byte (after `g_astAdsTmrPrecisionTbl` @`0xc0802cc0`) |
| `nv_readEx` | `0xc022ff00` | `0x227f00` | `0x358` bytes, ends at `nv_writeEx` |
| `nv_writeEx` | `0xc0230258` | `0x228258` | **16 bytes only** (`0xc0230258..0xc0230268`), next is `Tbsp_nvm_get_nv_num` @`0xc0230268` |

For comparison, the 2014 kernel (21.110.99.02.00, carved from `unpacked/u2014/03_090000.bin`):

| Symbol | VA |
|---|---|
| `g_bAtDataLocked` | `0xc082eaa4` |
| `nv_readEx` | `0xc022cd0c` |
| `nv_writeEx` | `0xc022cf3c` (full function, ends at `Tbsp_nvm_get_nv_num` @`0xc022d1ac`) |

### What the vendor autorun patching does on the 21.321 927 kernel

Autorun (from `AT_01`, `/system/etc/autorun.sh`):

```
addr=3$((0x${sym:0:8}-0xB2D05E00))   # "3" prefix + decimal → reconstructs 0xc0xxxxxx VA
nv_readEx+0x154  ← BF FF FF EA   (B 0xc022ff58)
nv_writeEx+0x54  ← 00 00 A0 E1   (NOP)
g_bAtDataLocked  ← 00            (1-byte write)
```

1. `nv_readEx + 0x154` = `0xc0230054`: original instruction is `mov r1, r5`
   (the argument setup before `bl nv_readFromMem` at `0xc0230060`; `nv_read_from_mem` is at
   `0xc022d058`, confirmed). The patched `B` jumps back to `0xc022ff58`, which is the top of
   the `bl nv_read_from_file(r4, 0xF5466BA0, sp+0xc, sp+0x1c)` block with the same register
   state. From there execution runs forward to `0xc0230054` again → the `nv_read_from_mem`
   call is never reached and the success path re-enters the same block
   (an unbounded loop; only an error return from the repeated `nv_read_from_file` would exit it).
   It is **not** a clean "skip the lock check" on this kernel.

2. `nv_writeEx + 0x54` = `0xc02302ac`: `nv_writeEx` is a 16-byte accessor
   (`movw/movt r3,#0xF5466FFF; ldr r0,[r3,#-0x443]; bx lr`) so `+0x54` is **inside the next
   function**, `Tbsp_nvm_get_nv_num+0x44`. There the instruction is `mov ip, r4`
   (0xE1A0C004) — the loop counter initialisation. Replacing it with a NOP leaves `ip`
   uninitialised; the loop at `0xc02302b0..0xc02302d8` uses `ip` in `cmp r1, ip; bhi`, while
   `r4` increments as byte offset — runaway writes. This is the dangerous one.

3. `g_bAtDataLocked` zeroing lands on a real data symbol; plausible and comparatively harmless.

### Conclusion (a)

- The symbols exist and the grep/address arithmetic in autorun would find them.
- The **instruction offsets do not match** the 927's 21.321 kernel. They match the
  B315s-22 `21.321.03.00.00` build the comment names, not this one. The 2014 kernel is not a
  match either (`nv_writeEx` is a real function there; `+0x54` is `mov ip, #0`,
  `nv_readEx+0x154` is `mov r0, #4`).
- **Do not flash `/ build` an image whose autorun applies these raw offsets to the 927 kernel**
  (this includes the current `build/B310-927_CUSTOM_*.bin` v1, which keeps the patch).
- If an AT/NV patch is needed it must be re-derived against the exact on-device kernel, or
  dropped and `atc at^nvwrex=8268` tested without it (unproven — likely datalock-gated).

## (b) What does the 927 update path enforce? — status: open, partial

Evidence so far (strings / imports only; no full decompilation yet):

- `update` imports `RSA_public_encrypt`, `PEM_read_RSA_PUBKEY`, `RSA_size`, `sha256`,
  `cl_md5File`, `cl_md5Flash`, `cl_md5Stream`, `g_update_file`; strings: `webui`, `webuiiso`,
  `WEBUI`, `/online/iso.bin`, `/online/web_ui.bin`, `/online/firmware1.bin`,
  `Online updata Begin to download from UI(WebUI/MC)`, `check bin C version failed`,
  `downlod new version failed`, `<sign>%s</sign>`, `.hash`.
  The RSA import is **public-encrypt** (outbound request encryption to the update server),
  not signature verification. `sha256` is used for downloads.
- `multiupg` (multicast/force-upgrade path) imports **no** crypto functions. Strings:
  `VerifyIsValidPacketLenth failed`, `VerifyOneKeyPacket failed`, `full pkt crc check`,
  `the full packet verify invalid`, `Error:It seems like bad Multi-upgrade package by CRC32`.
  This is a separate "multi-upgrade package" format + full-file CRC32 check; not shown to be
  the WebUI upload path.
- `webserver` handles `/api/filemanager/upload` (route strings present, plus
  `localupdate_enabled`); imports RSA private-decrypt/SHA256 — consistent with web session /
  password encryption, not package verification.
- `libwebsdk.so` exports `RsaSSL_Verify`, `Sha256*`, `RsaPublicKeyDecode` — typical of the
  wolfSSL/CyaSSL-derived crypto blob used across the firmware (also present in the 2014 om),
  so it is **not** proof that the package signature is enforced.
- False lead: the `incompatible version` / `header crc mismatch` strings near `libwebsdk`
  are zlib messages (gzip errors), not firmware checks.

Contradiction to resolve:
- B310s-22 reference: wrong sign suffix (`_MRE5` vs `_CPE`) rejected with `OnlineUpdateStatus=70`
  → the update path parses the signature block and checks the `WEBUI:<version>` binding.
- `AT_01` package: no signature trailer at all (10 sections, zero-padded tail,
  no `FFAAAFFA`, per (c)). Vendor install note says it flashes via WebUI Local Update.

### (b) conclusion after comparing with genuine stock 21.316 (STC)

Extracted `B310s-927_UPDATE_21.316.01.20.1304.BIN` (11 sections, prefix 0x0d, WEBUI incl.) to temp and
compared with AT_01's om/system binaries.

- `bin/multiupg`: **byte-identical** stock 21.316 == AT_01 (sha equal, 25,880 bytes). Vendor did not
  touch it. It imports no crypto; its "full packet verify" is CRC32 + structure checks for the
  multicast (multi-upgrade) package format, not the WebUI upload path.
- `bin/update`: differs only by version drift (58,784 vs 62,884 bytes); same key strings in both stock
  and AT_01 (`WEBUI`, `<sign>%s</sign>`, `.hash`, `sha256`, `RSA_public_encrypt`, `webuiiso`,
  `update_status`, `check bin C version failed`). RSA imports are public-encrypt only (for online
  update server requests), not signature verification.
- Stock 21.316 WEBUI section extracted: `WebApp/common/js/update_local.js.gz` shows the same flow as
  reference: form POST to `../api/filemanager/upload` (+ csrf token, `cur_path`), then poll
  `api/monitoring/check-notifications` → `OnlineUpdateStatus` (20/30/51/60/70/80/90/100). Client-side
  check is only filename extension `.bin|.zip`. No signature/WEBUI-version logic in the JS.
- `webserver` upload handler: imports RSA private-decrypt/SHA256 (web session/auth), no package
  signature verification.
- Genuine stock 927 images themselves carry no signature trailer (Claude (c)); the vendor note says
  the unsigned AT_01 is flashed via WebUI Local Update.

**Verdict (b):** static evidence says the 927 WebUI local-update path does **not** enforce the
B310s-22-style RSA signature/WEBUI-sign binding. The gates it likely does apply are structural/CRC
(verified by balong.py) and possibly version/"C version" checks in `update` — unresolved. The
B310s-22 `sign -s ... -i WEBUI:...` step is probably unnecessary on 927; do not add signing work.
This is still not proof: only a live local-update attempt (owner-approved, rollback + UART ready)
proves acceptance. Version/downgrade behaviour (393 -> 306) remains open; the `--version` spoof flag
exists in the builder if needed.

Note: `balong.py` asserts prefix `b"\x09"`, true for AT_01/Universal, but stock images use `0x0d`.
Any future build based on an 11-section stock image needs the parser relaxed to accept both.

Next steps for (b): none blocking; if a live test is ever approved, watch `OnlineUpdateStatus` and
whether the upload is rejected before reboot (version/C-version check).

## In progress (a2): is `at^nvwrex` gated by `g_bAtDataLocked` (datalock trace)? — NOT SOLVED YET

Purpose: Option-A v2 ships WITHOUT the vendor kmem patch; need to know whether `atc at^nvrdex/nvwrex`
still works on this kernel, or which check must be patched for a correct per-kernel patch.

Findings so far (static, kernel `u2018_kernel_gz/gz_00_579c_raw.bin`):
- `g_bAtDataLocked` VA `0xc0802cc4`; its address 32-bit value occurs only twice in the whole kernel
  image outside kallsyms: once at file `0x1b7c` (inside a pointer table region `0x1300–0x1a40`,
  VA `0xc0009000`-range, next to other data/function pointers and strings like '/modem_log'), and once
  inside the kallsyms addresses array itself.
- That pointer-table pattern is why literal-pool and PC-relative scans find no direct code reference:
  code likely reaches these variables via a base pointer + offset (need to find refs to the table).
- Neighbouring AT globals (`gucAtEType`, `gucAtVType`, `g_enAtCstaNumType`, `gaucAtCrLf`, ...) are in the
  same pointer table cluster, suggesting a shared AT data-structure base.
- Method note: linear capstone disassembly from file offset 0 desyncs on in-text literal pools; use
  raw instruction-encoding scans (`md.skipdata=True` or direct word pattern checks).

Next: find who loads addresses of this pointer table (`ldr rX,[pc,#imm]` with pool values in the
`0xc00092xx–0xc00094xx` range via raw-encoding scan), then identify the consumer function(s) that
read/write the entry pointing at `g_bAtDataLocked` and the checks inside `nv_readEx`/`nv_writeEx`.
