#!/usr/bin/env python3
"""Apply our custom web UI branding to an extracted B310 rootfs.

Usage: python3 apply_webui_mod.py <path-to-extracted-webui-root>

Only touches text assets (css/html). Every changed file is backed up as *.orig
so the change is reversible. Run on an extracted COPY, never on the live device.
"""
import pathlib
import shutil
import sys

CUSTOM_CSS = """
/* --- custom firmware theme --- */
body { background: #10141c !important; color: #e6e9ef !important; }
#header, .header { background: #161c28 !important; }
a { color: #4cc2ff !important; }
"""
CUSTOM_TITLE = "My B310 Custom Firmware"


def backup(p: pathlib.Path):
    b = p.with_suffix(p.suffix + ".orig")
    if not b.exists():
        shutil.copy2(p, b)


def main(root: str):
    root = pathlib.Path(root)
    if not root.is_dir():
        sys.exit(f"not a directory: {root}")
    css = list(root.rglob("*.css"))
    html = list(root.rglob("*.html"))
    print(f"found {len(css)} css, {len(html)} html files")
    for f in css:
        backup(f)
        f.write_text(f.read_text(errors="ignore") + CUSTOM_CSS)
    for f in html:
        txt = f.read_text(errors="ignore")
        if "<title>" in txt:
            backup(f)
            start = txt.index("<title>") + 7
            end = txt.index("</title>", start)
            f.write_text(txt[:start] + CUSTOM_TITLE + txt[end:])
    print("done")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "")
