#!/usr/bin/env bash
cd /mnt/c/Users/TUF/Desktop/Temp/b310-firmware/unpacked
for f in webui/bin/update webui/bin/multiupg webui/bin/webserver webui/bin/device webui/bin/router app/bin/update; do
  [ -f "$f" ] || continue
  echo "=== $f ==="
  strings -a "$f" | grep -iE 'webui|webroot|mtd|mount|cram|squash|jffs|yaffs|ubifs|partition' | head -40
done
echo "=== app/bin files (update?) ==="
ls app/bin | grep -iE 'update|upg|flash|upgrade'
