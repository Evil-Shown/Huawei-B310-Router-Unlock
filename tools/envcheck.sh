#!/usr/bin/env bash
echo "--- tools ---"
for t in objdump readelf r2 radare2 gdb arm-linux-gnueabi-objdump arm-none-eabi-objdump qemu-arm file strings xxd unzip cpio mksquashfs unsquashfs fakeroot mkfs.cramfs genext2fs; do
  command -v $t >/dev/null 2>&1 && echo "yes $t" || echo "no  $t"
done
echo "--- objdump arch ---"
objdump --info 2>/dev/null | head -5
echo "--- network ---"
timeout 8 curl -sI https://github.com 2>&1 | head -3 || echo "curl failed"
timeout 8 python3 -c "import urllib.request;print(urllib.request.urlopen('https://pypi.org', timeout=5).status)" 2>&1 | tail -1
echo "--- python packages ---"
python3 -c "import capstone" 2>&1 | tail -1
python3 -c "import lief" 2>&1 | tail -1
