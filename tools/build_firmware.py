#!/usr/bin/env python3
"""Build the custom B310s-927 firmware image.

Takes the vendor 21.321.03.00.306 package as the base (so bootloader, kernel, modem,
DSP, NV and partition table stay 100% stock), and rewrites only two sections:

  * 0x590000  /system  (app section):
        etc/autorun.sh  -> mod/custom_autorun.sh
           (removes the passwordless telnetd + adbd from the unlock package,
            keeps the AT/NV-lock patches, adds the web-UI install call)

  * 0x5a0000  /app     (om section):
        custom-ui/      -> the built React dashboard + mod/install.sh
           (copied into /app/webroot at boot by install.sh)

All section lengths and the per-4KiB CRC-16/X25 tables are regenerated.
"""
import argparse, hashlib, os, pathlib, sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

from balong import parse, Package, Section, U32  # noqa: E402
from cpio_info import parse_cpio, build_cpio      # noqa: E402

DEFAULT_BASE = ROOT.parent / "Huawei_B310S-927_21.321.03.00.306_Without_Open" / "Firmwares" / "B310-927_U_UPDATE_21.321.03.00.306_AT_01.bin"
DEFAULT_OUT = ROOT / "build" / "B310-927_CUSTOM_21.321.03.00.306_v1.bin"
DEFAULT_OPTIONA_OUT = ROOT / "build" / "B310-927_OPTIONA_21.321.03.00.306.bin"
DEFAULT_OPTIONA_AUTORUN = ROOT / "mod" / "optiona_autorun.sh"
DEFAULT_ROLLBACK_OUT = ROOT / "build" / "B310-927_ROLLBACK_21.321.03.00.306.bin"
DEFAULT_STOCK_AUTORUN = ROOT / "mod" / "stock_autorun.sh"


def patch_version(hdr: bytes, ver: str) -> bytes:
    """Return a copy of the 0x60-byte fixed header with the version string
    (hdr[0x3C:0x5C], 32 bytes, NUL-padded) replaced. Used by --version."""
    vb = ver.encode("ascii")
    if len(vb) > 0x20:
        raise SystemExit(f"version string too long ({len(vb)} > 32): {ver!r}")
    h = bytearray(hdr)
    h[0x3C:0x5C] = vb + b"\0" * (0x20 - len(vb))
    return bytes(h)

# upper bounds from the partition table (section data must fit the partition)
PART_LIMIT = {0x590000: 0x1900000, 0x5A0000: 0xC00000}

SYSTEM_TYPE = 0x590000
APP_TYPE = 0x5A0000


def new_entry(name, mode, body, ino, mtime, uid, gid, nlink=1):
    return dict(name=name, ino=ino, mode=mode, uid=uid, gid=gid, nlink=nlink, mtime=mtime,
                fsize=len(body), dmaj=0, dmin=0, rdevmaj=0, rdevmin=0, namesize=len(name) + 1,
                chksum=0, body=body)


def build_cpio_aligned(entries):
    """Rebuild newc cpio and zero-pad to a 512-byte block boundary, as vendor packages do."""
    raw = build_cpio(entries, b"")
    pad = (-len(raw)) % 512
    return raw + b"\x00" * pad


def modify_system(section: Section, autorun: bytes, extra=None):
    """Replace etc/autorun.sh; optionally add/replace extra files [(name, mode, body)]."""
    entries, end = parse_cpio(section.data)
    tail = section.data[end:]
    hits = [e for e in entries if e["name"] == "etc/autorun.sh"]
    if len(hits) != 1:
        raise SystemExit("etc/autorun.sh not found exactly once")
    e = hits[0]
    old = len(e["body"])
    e["body"] = autorun
    e["fsize"] = len(autorun)
    print(f"  [system] etc/autorun.sh: {old} -> {len(autorun)} bytes (mode {oct(e['mode'])}, owner {e['uid']}:{e['gid']})")

    for name, mode, body in (extra or []):
        existing = [x for x in entries if x["name"] == name]
        if existing:
            x = existing[0]; x["body"] = body; x["fsize"] = len(body); x["mode"] = mode
            print(f"  [system] {name}: replaced -> {len(body)} bytes (mode {oct(mode)})")
        else:
            mtime = max(x["mtime"] for x in entries if x["name"] != "TRAILER!!!")
            ino = max(x["ino"] for x in entries) + 1
            ent = new_entry(name, mode, body, ino, mtime, 0, 0)
            trailer_idx = next(i for i, x in enumerate(entries) if x["name"] == "TRAILER!!!")
            entries.insert(trailer_idx, ent)
            print(f"  [system] {name}: added -> {len(body)} bytes (mode {oct(mode)}, owner 0:0)")

    return build_cpio_aligned(entries)


def add_custom_ui(section: Section, dist: pathlib.Path, install_sh: bytes):
    entries, end = parse_cpio(section.data)
    tail = section.data[end:]
    names = {e["name"] for e in entries}
    if "custom-ui" in names:
        raise SystemExit("base image already has custom-ui")

    mtime = max(e["mtime"] for e in entries if e["name"] != "TRAILER!!!")
    ino = max(e["ino"] for e in entries) + 1
    body_entries = [e for e in entries if e["name"] != "TRAILER!!!"]
    trailer = [e for e in entries if e["name"] == "TRAILER!!!"]

    def take():
        nonlocal ino
        ino += 1
        return ino - 1

    added = []
    added.append(new_entry("custom-ui", 0o040755, b"", take(), mtime, 0, 0, nlink=3))
    added.append(new_entry("custom-ui/install.sh", 0o100755, install_sh, take(), mtime, 0, 0))
    added.append(new_entry("custom-ui/index.html", 0o100644, (dist / "index.html").read_bytes(), take(), mtime, 0, 0))
    for svg in sorted(dist.glob("*.svg")):
        added.append(new_entry("custom-ui/" + svg.name, 0o100644, svg.read_bytes(), take(), mtime, 0, 0))
    assets = sorted((dist / "assets").glob("*"))
    if not assets:
        raise SystemExit("no built assets in dist/assets - run npm run build first")
    added.append(new_entry("custom-ui/assets", 0o040755, b"", take(), mtime, 0, 0, nlink=2))
    for f in assets:
        if f.is_file():
            added.append(new_entry("custom-ui/assets/" + f.name, 0o100644, f.read_bytes(), take(), mtime, 0, 0))

    total = sum(len(e["body"]) for e in added)
    entries = body_entries + added + trailer
    data = build_cpio_aligned(entries)
    print(f"  [app]    added {len(added)} entries, {total:,} bytes of UI payload")
    return data


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=str(DEFAULT_BASE))
    ap.add_argument("--dist", default=str(ROOT / "ui-app" / "dist"))
    ap.add_argument("--autorun", default=str(ROOT / "mod" / "custom_autorun.sh"))
    ap.add_argument("--install", default=str(ROOT / "mod" / "install.sh"))
    ap.add_argument("--passwd", default=str(ROOT / "mod" / "optiona_passwd"))
    ap.add_argument("--shadow", default=str(ROOT / "mod" / "optiona_shadow"))
    ap.add_argument("--out", default=None)
    ap.add_argument("--option-a", action="store_true",
                    help="minimal root image: replace /system/etc/autorun.sh + add passwd/shadow, no UI")
    ap.add_argument("--autorun-only", action="store_true",
                    help="replace ONLY /system/etc/autorun.sh (no UI, no creds); for the rollback image")
    ap.add_argument("--version", default=None,
                    help="rewrite every section header version string, e.g. :BV7R11C:21.333.01.00.393 "
                         "(anti-downgrade spoof; off by default)")
    a = ap.parse_args()

    option_a = a.option_a
    autorun_only = a.autorun_only
    if option_a and autorun_only:
        raise SystemExit("--option-a and --autorun-only are mutually exclusive")
    minimal = option_a or autorun_only       # system autorun replaced, no UI added
    if a.autorun == str(ROOT / "mod" / "custom_autorun.sh"):
        if option_a:
            a.autorun = str(DEFAULT_OPTIONA_AUTORUN)
        elif autorun_only:
            a.autorun = str(DEFAULT_STOCK_AUTORUN)
    if a.out is None:
        a.out = str(DEFAULT_ROLLBACK_OUT if autorun_only else
                    DEFAULT_OPTIONA_OUT if option_a else DEFAULT_OUT)

    raw = pathlib.Path(a.base).read_bytes()
    pkg = parse(raw)
    probs = pkg.verify(raw)
    if probs:
        raise SystemExit("base image fails verification: " + "; ".join(probs[:5]))
    mode = ("ROLLBACK (stock autorun, no creds)" if autorun_only else
            "OPTION-A (minimal root)" if option_a else "CUSTOM (with UI)")
    print(f"mode: {mode}")
    print(f"base: {pathlib.Path(a.base).name} ({len(raw):,} bytes, CRC OK)")

    autorun = pathlib.Path(a.autorun).read_bytes()
    install_sh = None if minimal else pathlib.Path(a.install).read_bytes()
    dist = pathlib.Path(a.dist)

    extra_system = None
    if option_a:
        # Ship credentials inside the (read-only at boot) /system/etc, surfaced at
        # /etc via init.rc's `symlink /system/etc /etc`. mode 0644 / 0600.
        pw = pathlib.Path(a.passwd).read_bytes()
        sh = pathlib.Path(a.shadow).read_bytes()
        extra_system = [("etc/passwd", 0o100644, pw), ("etc/shadow", 0o100600, sh)]

    new_sections = []
    for idx, s in enumerate(pkg.sections):
        if s.stype == SYSTEM_TYPE:
            data = modify_system(s, autorun, extra_system)
        elif s.stype == APP_TYPE and not minimal:
            data = add_custom_ui(s, dist, install_sh)
        else:
            data = s.data
        lim = PART_LIMIT.get(s.stype)
        if lim is not None and len(data) > lim:
            raise SystemExit(f"section 0x{s.stype:x} is {len(data):,} bytes, partition limit is {lim:,}")
        hdr = patch_version(s.hdr, a.version) if a.version else s.hdr
        ns = Section(hdr, data)
        new_sections.append(ns)
    if a.version:
        print(f"  version strings rewritten -> {a.version!r} (all {len(new_sections)} sections)")

    out_pkg = Package(pkg.prefix, new_sections)
    out_raw = out_pkg.to_bytes()

    # ---- verify the result from scratch -------------------------------------
    check = parse(out_raw)
    probs = check.verify(out_raw)
    if probs:
        raise SystemExit("BUILD FAILED verification: " + "; ".join(probs[:5]))
    # unchanged sections must be byte-identical to the base
    changed = {SYSTEM_TYPE} if minimal else {SYSTEM_TYPE, APP_TYPE}
    for i, (a_, b_) in enumerate(zip(pkg.sections, check.sections)):
        if a_.stype not in changed and a_.data != b_.data:
            raise SystemExit(f"section {i} (0x{a_.stype:06x}) data changed unexpectedly")
    # structural invariants: same section count, order, and package prefix
    if len(check.sections) != len(pkg.sections):
        raise SystemExit("section count changed")
    if [s.stype for s in check.sections] != [s.stype for s in pkg.sections]:
        raise SystemExit("section order/types changed")
    if check.prefix != pkg.prefix:
        raise SystemExit("package prefix changed")
    out = pathlib.Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(out_raw)

    print("\nbuilt:", out)
    print("  size:", f"{len(out_raw):,} bytes")
    print("  sha256:", hashlib.sha256(out_raw).hexdigest())
    print(check.summary())
    print("  CRC verify: OK (all sections)")
    print(f"  prefix preserved: {check.prefix == pkg.prefix}  sections: {len(check.sections)}  "
          f"types match: {[s.stype for s in check.sections] == [s.stype for s in pkg.sections]}")
    if minimal:
        app_same = next((b.data == a_.data for a_, b in zip(pkg.sections, check.sections)
                         if a_.stype == APP_TYPE), None)
        tag = "autorun-only" if autorun_only else "option-a"
        print(f"  [{tag}] /app (0x5a0000) byte-identical to base: {app_same}")
        note = ("only /system/etc/autorun.sh changed; no creds, no UI" if autorun_only
                else "only /system/etc/autorun.sh changed; no custom UI added")
        print(f"  [{tag}] {note}")
    print("  unchanged sections are byte-identical to base")


if __name__ == "__main__":
    main()
