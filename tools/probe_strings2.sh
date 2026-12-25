#!/usr/bin/env bash
cd /mnt/c/Users/TUF/Desktop/Temp/b310-firmware
for f in unpacked/webui/bin/update unpacked/webui/bin/multiupg unpacked/webui/bin/device unpacked/webui/bin/webserver unpacked/app/bin/toolbox; do
  echo "=== $f ==="
  strings -a -n 4 "$f" | grep -iE 'webui|webroot|\.img|mtd|flash|upgrade|update|partition|yaffs|cram|squash|jffs|nand|filesystem|format' | head -50
done
echo
echo "=== fastboot webui context strings ==="
strings -a -n 4 unpacked/sections/sec_0000005c_type110000.bin | grep -iE 'webui|cram|squash|yaffs|jffs|ubifs|ext2|vfat|mount|part' | head -80
