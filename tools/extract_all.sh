#!/usr/bin/env bash
set -e
cd /mnt/c/Users/TUF/Desktop/Temp/b310-firmware
rm -rf tools/unpacked
FW_BASE=/mnt/c/Users/TUF/Desktop/Temp/Huawei_B310S-927_21.321.03.00.306_Without_Open/Firmwares
PYTHONPATH=tools python3 tools/extract_sections.py "$FW_BASE/B310-927_U_UPDATE_21.321.03.00.306_AT_01.bin" u2018
PYTHONPATH=tools python3 tools/extract_sections.py "$FW_BASE/B310s-927_Update_21.110.99.02.00_Universal.BIN" u2014
rm -rf unpacked/u2018_app unpacked/u2018_om unpacked/u2014_app unpacked/u2014_om
for tag in u2018 u2014; do
  python3 tools/cpio_extract.py "unpacked/$tag/08_590000.bin" "unpacked/${tag}_app"
  python3 tools/cpio_extract.py "unpacked/$tag/09_5a0000.bin" "unpacked/${tag}_om"
done
echo "=== 2014 app etc ==="; ls "unpacked/u2014_app/etc" 2>/dev/null || true
echo "=== 2014 om webroot ==="; find "unpacked/u2014_om" -maxdepth 3 -name "webroot" -o -maxdepth 3 -name "WebApp" | head
