#!/usr/bin/env bash
cd /mnt/c/Users/TUF/Desktop/Temp/b310-firmware
rm -rf unpacked/u2018_initrd unpacked/u2018_root2
python3 tools/cpio_extract.py unpacked/u2018_kernel_gz/gz_01_404080_cpio.bin unpacked/u2018_initrd
python3 tools/cpio_extract.py unpacked/u2018_kernel_gz/gz_02_436080_cpio.bin unpacked/u2018_root2
echo "--- initrd list ---"; find unpacked/u2018_initrd -maxdepth 2 | head -60
echo "--- root2 list ---"; find unpacked/u2018_root2 -maxdepth 2 | head -60
