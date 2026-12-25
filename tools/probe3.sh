#!/usr/bin/env bash
cd /mnt/c/Users/TUF/Desktop/Temp/b310-firmware
echo "--- u2018_app root ---"; ls -la unpacked/u2018_app | head -40
echo "--- u2018_om root ---"; ls -la unpacked/u2018_om | head -40
echo "--- u2014_om root ---"; ls -la unpacked/u2014_om | head -40
echo "--- om webroot ---"; find unpacked/u2018_om/webroot unpacked/u2014_om/webroot | head
echo "--- binwalk kernel section ---"
binwalk unpacked/u2018/03_090000.bin | head -40
