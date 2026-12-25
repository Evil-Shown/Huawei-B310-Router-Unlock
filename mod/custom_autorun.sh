#!/system/bin/busybox sh
# ---------------------------------------------------------------------------
# Custom B310s-927 boot script (replaces /system/etc/autorun.sh)
#
# Based on the vendor unlock package's autorun.sh, with the dangerous parts
# removed and our own web-UI deployment added:
#   * REMOVED: `busybox telnetd -l /bin/sh`  (passwordless root telnet shell)
#   * REMOVED: `/system/xbin/adbd &`         (Android debug daemon)
#   * KEPT:    the /dev/kmem SIM/AT-lock patches from the unlock package
#   * ADDED:   /app/custom-ui/install.sh     (deploys the custom web UI)
# ---------------------------------------------------------------------------

mkdir bin
ln -s /system/bin/sh /bin/sh

/system/sbin/NwInquire &

busybox echo 0 > /proc/sys/net/netfilter/nf_conntrack_checksum

# --- SIM / AT lock patch (same bytes/offsets as the vendor unlock package) ---
g_bAtDataLocked=`grep g_bAtDataLocked /proc/kallsyms`
addr=3$((0x${g_bAtDataLocked:0:8}-0xB2D05E00))
dd if=/dev/zero of=/dev/kmem bs=1 count=1 seek=$addr

nv_readEx=`grep "nv_readEx" /proc/kallsyms`
addr=0x${nv_readEx:0:8}
busybox echo -en "\xBF\xFF\xFF\xEA" | dd of=/dev/kmem seek=3$((addr+0x154-0xB2D05E00)) bs=1

nv_writeEx=`grep "nv_writeEx" /proc/kallsyms`
addr=0x${nv_writeEx:0:8}
busybox echo -en "\x00\x00\xA0\xE1" | dd of=/dev/kmem seek=3$((addr+0x54-0xB2D05E00)) bs=1
# ---------------------------------------------------------------------------

/etc/huawei_process_start

# --- our custom web UI: copies the dashboard into the router's webroot -------
busybox sh /app/custom-ui/install.sh

/app/webroot/webui_init.sh
