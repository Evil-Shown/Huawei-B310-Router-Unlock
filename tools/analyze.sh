#!/usr/bin/env bash
# Step 1 of the B310 workflow: look inside a firmware image WITHOUT modifying anything.
# Usage (inside WSL):  ./analyze.sh /path/to/firmware.bin
set -euo pipefail
FW="${1:?usage: analyze.sh firmware.bin}"
HERE="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$HERE/unpacked/$(basename "$FW").extracted"
mkdir -p "$OUT"

echo "== file / size / hashes =="
file "$FW"; ls -l "$FW"; sha256sum "$FW"

echo "== header (first 128 bytes) =="
xxd -l 128 "$FW"

echo "== binwalk signature scan =="
binwalk "$FW" | tee "$OUT/binwalk-scan.txt"

echo "== extracting (into $OUT) =="
( cd "$OUT" && binwalk -e -M "$FW" ) || true
echo "Done. Look for squashfs-root / ubifs content under $OUT"
