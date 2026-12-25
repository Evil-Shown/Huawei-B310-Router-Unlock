#!/system/bin/busybox sh
# ===========================================================================
# Option-A minimal-root boot script for B310s-927  (replaces /system/etc/autorun.sh)
#
# Purpose: bring up a PASSWORD-PROTECTED telnet so the owner can run
#   atc at^nvrdex=8268,0,12         (back up the simlock NV item)
#   atc at^nvwrex=8268,0,12,...     (clear the simlock)
# to unlock their own router.
#
# Deliberately NOT included (vs the vendor "unlock" autorun):
#   * NO /dev/kmem kernel patches. DeepSeek's (a) proved the vendor offsets are
#     WRONG for this kernel (nv_writeEx+0x54 lands in Tbsp_nvm_get_nv_num ->
#     NOPing it risks kernel memory corruption; nv_readEx+0x154 mis-branches).
#     They must be re-derived for the exact on-device kernel before use.
#   * NO passwordless `telnetd -l /bin/sh`.   * NO adbd.   * NO custom UI.
#
# CREDENTIALS: /etc/passwd and /etc/shadow are shipped INSIDE the image
# (system section, surfacing at /etc via the init.rc `symlink /system/etc /etc`).
# They are NOT written here at boot, because init.rc remounts /system read-only
# (line 169) before this script runs (class_start default, line 374), so /etc is
# read-only and boot-time writes would fail. See mod/optiona_shadow to set the pw.
#
# OPEN QUESTION (on-device test): with the kmem patches removed, the AT/NV
# datalock may still gate `atc at^nvwrex`, so the NV write may be refused. This
# image is the clean, safe vehicle to test that without the risky patch.
# ===========================================================================

BB=/system/bin/busybox

# ---- stock boot actions (verbatim from genuine stock 21.311/21.316 autorun) ----
mkdir bin
ln -s /system/bin/sh /bin/sh
/system/sbin/NwInquire &
$BB echo 0 > /proc/sys/net/netfilter/nf_conntrack_checksum
/etc/huawei_process_start

# ---- keep the existing (already-on-device) webui partition booting ----
[ -x /app/webroot/webui_init.sh ] && /app/webroot/webui_init.sh

# ---- password-protected telnet ----
# / (rootfs) is remounted rw by init.rc (line 185), so the symlink is fine.
# busybox `login` reads the shipped /etc/passwd + /etc/shadow (read-only is ok).
$BB ln -sf /system/bin/busybox /bin/login
# FAIL CLOSED: only start telnet if a root hash is actually present in shadow.
# (No -b: upstream busybox telnetd has no -b option. LAN only by firewall; WAN
#  admin is blocked by the device's own firewall rules.)
if $BB grep -q '^root:\$' /etc/shadow 2>/dev/null ; then
    $BB telnetd -l /bin/login
fi
