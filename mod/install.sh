#!/system/bin/busybox sh
# ---------------------------------------------------------------------------
# Install / refresh the custom web dashboard inside the router's webroot.
# Runs at boot from /system/etc/autorun.sh (root, before webui_init.sh).
#
#   source files : /app/custom-ui/         (flashed as part of the om section)
#   webroot      : /app/webroot            (yaffs2, normally mounted read-only)
#
# What it does:
#   1. remounts /app/webroot read-write
#   2. copies our SPA to <site>/html/custom/
#   3. backs up the stock index.html to index.stock.html (once)
#      and makes our page the site index
#   4. remounts read-only again and writes a log to /data/custom-ui.log
# ---------------------------------------------------------------------------

SRC=/app/custom-ui
LOG=/data/custom-ui.log

[ -f "$SRC/index.html" ] || exit 0

echo "custom-ui: installing $(date)" >> "$LOG"

mount -o remount,rw /app/webroot 2>> "$LOG" || echo "custom-ui: remount rw failed" >> "$LOG"

deploy() {
    root="$1"
    [ -d "$root" ] || return 0

    dest="$root/html/custom"
    mkdir -p "$dest/assets" 2>> "$LOG"
    cp -f "$SRC/index.html" "$dest/index.html" 2>> "$LOG"
    cp -f "$SRC"/assets/* "$dest/assets/" 2>> "$LOG"
    cp -f "$SRC"/*.svg "$dest/" 2>> "$LOG"

    # Publish as the site index. The stock index is kept next to it.
    if [ -f "$root/html/index.html" ]; then
        if [ ! -f "$root/html/index.stock.html" ]; then
            cp -f "$root/html/index.html" "$root/html/index.stock.html" 2>> "$LOG"
        fi
        cp -f "$SRC/index.html" "$root/html/index.html" 2>> "$LOG"
    fi
    echo "custom-ui: deployed to $dest" >> "$LOG"
}

# The webserver's document root is /app/webroot/WebApp on this firmware family
# (strings: /html, /WebApp, /app/webroot/WebApp/common/autorun).  Deploy to the
# second candidate as well so it works regardless of which directory is the root.
deploy /app/webroot/WebApp
deploy /app/webroot

sync
mount -o remount,ro /app/webroot 2>> "$LOG" || true
echo "custom-ui: done" >> "$LOG"
