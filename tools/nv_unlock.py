#!/usr/bin/env python3
"""After the signed Option-A firmware is running: connect over the router's telnet,
log in as root, BACK UP NV item 8268 (simlock), then (after explicit confirmation)
clear it and read it back.

Usage:
    python -I tools/nv_unlock.py                # interactive: read + backup, ask before write
    python -I tools/nv_unlock.py --read-only    # only read ATI and NV 8268 (no write)
    python -I tools/nv_unlock.py --reboot       # after successful write, issue sync; reboot

Telnet root password is read from build/sign/FLASH_CREDENTIALS.txt when present
(otherwise prompted, hidden). Nothing is written to NV until the backup has been
printed/saved AND you type UNLOCK at the prompt.
"""
import getpass
import os
import re
import socket
import sys
import time

HOST = "192.168.8.1"
PORT = 23
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CRED = os.path.join(ROOT, "build", "sign", "FLASH_CREDENTIALS.txt")
BACKUP_DIR = os.path.join(ROOT, "backup")
ATC = "/tmp/atc"  # /system/xbin/atc is mode 0600 in the stock cpio; copy to /tmp and chmod 755
NV_READ = "at^nvrdex=8268,0,12"
NV_WRITE = "at^nvwrex=8268,0,12,1,0,0,0,2,0,0,0,a,0,0,0"
DONE = b"__B310_DONE__"
IAC = 0xFF


class Telnet:
    def __init__(self, host, port, timeout=8):
        self.sock = socket.create_connection((host, port), timeout=timeout)
        self.buf = bytearray()
        self.text = ""
        self._raw = bytearray()
        self._state = 0  # 0 normal, 1 saw IAC, 2 saw IAC+cmd, 3 in SB, 4 SB+IAC

    def close(self):
        try:
            self.sock.close()
        except OSError:
            pass

    def _send_iac(self, cmd, opt):
        try:
            self.sock.sendall(bytes([IAC, cmd, opt]))
        except OSError:
            pass

    def _feed(self, data):
        self._raw += data
        for b in data:
            st = self._state
            if st == 0:
                if b == IAC:
                    self._state = 1
                else:
                    self.buf.append(b)
            elif st == 1:
                if b == IAC:
                    self.buf.append(IAC)
                    self._state = 0
                elif b in (251, 252, 253, 254):  # WILL WONT DO DONT
                    self._state = 2
                    self._cmd = b
                elif b == 250:  # SB
                    self._state = 3
                else:
                    self._state = 0
            elif st == 2:
                if self._cmd == 251:      # server WILL opt -> we DO opt
                    self._send_iac(253, b)
                elif self._cmd == 253:    # server DO opt -> we WONT opt
                    self._send_iac(252, b)
                self._state = 0
            elif st == 3:
                if b == IAC:
                    self._state = 4
            elif st == 4:
                self._state = 0 if b == 240 else 3
        txt = self.buf.decode("latin1", "replace").replace("\r", "")
        self.text = txt

    def pump(self, timeout=1.0):
        self.sock.settimeout(timeout)
        try:
            data = self.sock.recv(4096)
        except socket.timeout:
            return False
        if not data:
            raise EOFError("connection closed by router")
        self._feed(data)
        return True

    def read_until(self, needles, timeout=12.0):
        if isinstance(needles, (bytes, str)):
            needles = [needles]
        needles = [n.encode() if isinstance(n, str) else n for n in needles]
        deadline = time.time() + timeout
        while time.time() < deadline:
            for n in needles:
                if n in self.buf:
                    return True
            try:
                if not self.pump(0.4):
                    continue
            except EOFError:
                break
        return any(n in self.buf for n in needles)

    def send(self, s):
        self.sock.sendall(s.encode() if isinstance(s, str) else s)

    def run(self, cmd, timeout=20.0):
        """Run a shell command with a unique end marker; returns the new output text."""
        start = len(self.buf)
        self.send(cmd + "; echo " + DONE.decode() + "\r\n")
        deadline = time.time() + timeout
        marker = b"\n" + DONE
        idx = -1
        while time.time() < deadline:
            idx = self.buf.find(marker, start)
            if idx >= 0:
                idx += 1  # point at the marker itself
                break
            try:
                self.pump(0.4)
            except EOFError:
                break
        if idx < 0:
            idx = len(self.buf)
        out = self.buf[start:idx].decode("latin1", "replace")
        # one more short pump to consume the marker line + prompt
        t_end = time.time() + 1.0
        while time.time() < t_end:
            try:
                if not self.pump(0.3):
                    break
            except EOFError:
                break
        # drop the echoed command line and marker remnants
        lines = out.replace("\r", "").split("\n")
        clean = []
        for ln in lines:
            if DONE.decode() in ln and "echo" in ln:
                continue
            clean.append(ln)
        return "\n".join(clean).strip("\n")


def bypass_datalock(t):
    """Zero the kernel's g_bAtDataLocked flag in RAM via /dev/kmem (safe data flag; resets on reboot).
    No code patch. Needed for AT^NVRDEX/AT^NVWREX to be accepted after a fresh boot."""
    out = t.run("grep ' g_bAtDataLocked$' /proc/kallsyms")
    m = re.search(r"^([0-9a-fA-F]{8})\s+[A-Za-z]\s+g_bAtDataLocked", out, re.M)
    if not m:
        print("WARNING: g_bAtDataLocked not found in /proc/kallsyms; AT NV commands may return ERROR.")
        return False
    addr = int(m.group(1), 16)
    raw = t.run(f"dd if=/dev/kmem bs=1 skip={addr} count=4 2>/dev/null | busybox od -An -tx1")
    print(f"g_bAtDataLocked @0x{addr:08x} before: {raw.strip()}")
    if raw.split() and raw.split()[0] != "00":
        t.run(f'busybox echo -en "\\x00" | dd of=/dev/kmem bs=1 seek={addr} count=1 conv=notrunc 2>/dev/null')
        raw2 = t.run(f"dd if=/dev/kmem bs=1 skip={addr} count=4 2>/dev/null | busybox od -An -tx1")
        print(f"g_bAtDataLocked @0x{addr:08x} after:  {raw2.strip()}")
        return bool(raw2.split()) and raw2.split()[0] == "00"
    return True


def read_password():
    if os.path.isfile(CRED):
        txt = open(CRED, "r", encoding="utf-8", errors="replace").read()
        m = re.search(r"^password:\s*(\S+)", txt, re.M)
        if m:
            print(f"Using telnet root password from {CRED}")
            return m.group(1)
    return getpass.getpass("Telnet root password (input hidden): ")


def save_backup(name, content):
    os.makedirs(BACKUP_DIR, exist_ok=True)
    ts = time.strftime("%Y%m%d_%H%M%S")
    path = os.path.join(BACKUP_DIR, f"{name}_{ts}.txt")
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    return path


def main():
    read_only = "--read-only" in sys.argv[1:]
    do_reboot = "--reboot" in sys.argv[1:]
    pw = read_password()
    print(f"Connecting to telnet {HOST}:{PORT} ...")
    try:
        t = Telnet(HOST, PORT)
    except OSError as e:
        print(f"ERROR: cannot connect to {HOST}:{PORT}: {e}")
        print("(telnet only exists after the signed Option-A firmware has booted)")
        sys.exit(2)
    try:
        if not t.read_until([b"login:", b"Login:"], 10):
            print("\nERROR: no login prompt seen. Output so far:", t.text[-300:])
            sys.exit(2)
        t.send("root\r\n")
        if not t.read_until([b"Password:", b"password:"], 10):
            print("\nERROR: no Password prompt seen.")
            sys.exit(2)
        t.send(pw + "\r\n")
        if not t.read_until([b"# ", b"$ "], 12):
            print("\nERROR: root login failed (no shell prompt). Check the password / output above.")
            sys.exit(2)
        print()  # newline after prompt

        # busybox login starts with a minimal PATH; add the firmware's bin dirs for this shell session
        t.run("export PATH=/system/bin:/system/xbin:/bin:/sbin:/usr/bin:/usr/sbin:$PATH")
        prep = t.run("cp /system/xbin/atc /tmp/atc; chmod 755 /tmp/atc; ls -l /tmp/atc")
        print("=== atc setup ===\n" + prep)
        bypass_datalock(t)
        who = t.run("id; cat /proc/version")
        print("=== id ===\n" + who)
        if "uid=0" not in who:
            print("ERROR: not root (uid=0 missing). Stopping.")
            sys.exit(2)

        print("\n=== ATI ===")
        ati = t.run(f"{ATC} ATI")
        print(ati)
        if not ati.strip():
            print("WARNING: empty reply from ATC ATI (AT channel may be locked/refused).")

        print("\n=== BACKUP: read NV 8268 ===")
        before = t.run(f"{ATC} {NV_READ}")
        print(before)
        bpath = save_backup("nv8268_before", f"$ {ATC} {NV_READ}\n{before}\n")
        print(f"Saved backup to: {bpath}")
        if not before.strip():
            print("ERROR: empty NV read output; refusing to write anything.")
            sys.exit(3)

        if read_only:
            print("\n--read-only: done. Nothing was written.")
            return

        print("\n" + "=" * 68)
        print("About to WRITE NV 8268 (simlock clear):")
        print(f"  {ATC} {NV_WRITE}")
        print("Only continue if the backup above looks valid and was saved.")
        ans = input("Type UNLOCK to write NV 8268 (anything else aborts): ").strip()
        if ans != "UNLOCK":
            print("Aborted. Nothing was written.")
            return

        print("\n=== WRITE NV 8268 ===")
        out = t.run(f"{ATC} {NV_WRITE}")
        print(out)
        wpath = save_backup("nv8268_write", f"$ {ATC} {NV_WRITE}\n{out}\n")

        print("\n=== READ BACK NV 8268 ===")
        after = t.run(f"{ATC} {NV_READ}")
        print(after)
        apath = save_backup("nv8268_after", f"$ {ATC} {NV_READ}\n{after}\n")
        print(f"Saved read-back to: {apath}")

        print("\n" + "=" * 68)
        print("If the read-back changed to the unlocked value (01 00 00 00 02 00 00 00 0a 00 00 00),")
        print("reboot the router, then insert the Hutch SIM and check registration/data.")
        if do_reboot:
            ans2 = input("Type REBOOT to reboot the router now (anything else leaves it running): ").strip()
            if ans2 == "REBOOT":
                print("Rebooting...")
                try:
                    t.send("sync; reboot\r\n")
                    time.sleep(3)
                except Exception:
                    pass
                print("Reboot command sent. Wait ~1-2 minutes for the router to come back.")
            else:
                print("Not rebooting.")
    finally:
        t.close()


if __name__ == "__main__":
    main()
