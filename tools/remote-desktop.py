#!/usr/bin/env python3
"""Flamingo Settings › System › Remote Desktop, over `pleamar-wm remote`
(this desktop in a web browser elsewhere) instead of gnome-remote-desktop's
RDP: the page is GNOME 51's Desktop Sharing (cc-desktop-sharing-page.blp),
with what pleamar-wm remote has.

It runs as a user service, ~/.config/systemd/user/pleamar-remote.service
(this file is Flamingo's own), started with the graphical session.

  remote-desktop.py state           JSON {configured, enabled, active, control, port, host}
  remote-desktop.py enable 0|1      the service on (enable --now) or off (disable --now)
  remote-desktop.py control 0|1     Remote Control: off is --view-only (the service restarts)
  remote-desktop.py generate        `pleamar-wm remote setup`: JSON {password, key, uri}, shown once
                                    (a running service is restarted to read them)
"""
import json
import os
import re
import socket
import subprocess
import sys

HOME = os.path.expanduser("~")
CFG = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.join(HOME, ".config"), "pleamar")
CONF = os.path.join(CFG, "remote.conf")
UNIT_DIR = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.join(HOME, ".config"), "systemd", "user")
UNIT = "pleamar-remote.service"
UNIT_PATH = os.path.join(UNIT_DIR, UNIT)


def sysctl(*a):
    return subprocess.run(["systemctl", "--user", *a], capture_output=True, text=True)


def port():
    try:
        for l in open(CONF):
            m = re.match(r"\s*port\s+(\d+)", l)
            if m:
                return int(m.group(1))
    except OSError:
        pass
    return 8765


def view_only():
    try:
        return "--view-only" in open(UNIT_PATH).read()
    except OSError:
        return False


def write_unit(view):
    os.makedirs(UNIT_DIR, exist_ok=True)
    exe = subprocess.run(["sh", "-c", "command -v pleamar-wm"], capture_output=True, text=True).stdout.strip() or "pleamar-wm"
    body = ("# Flamingo Settings › System › Remote Desktop (tools/remote-desktop.py): this file is Flamingo's.\n"
            "[Unit]\nDescription=This desktop in a web browser elsewhere (pleamar-wm remote)\n"
            "PartOf=graphical-session.target\nAfter=graphical-session.target\n\n"
            "[Service]\nExecStart=%s remote%s\nRestart=on-failure\nRestartSec=3\n\n"
            "[Install]\nWantedBy=graphical-session.target\n") % (exe, " --view-only" if view else "")
    with open(UNIT_PATH + ".tmp", "w") as f:
        f.write(body)
    os.replace(UNIT_PATH + ".tmp", UNIT_PATH)
    sysctl("daemon-reload")


def state():
    en = sysctl("is-enabled", UNIT).stdout.strip() == "enabled"
    ac = sysctl("is-active", UNIT).stdout.strip() == "active"
    return {"configured": os.path.isfile(CONF), "enabled": en, "active": ac, "control": not view_only(),
            "port": port(), "host": socket.gethostname()}


def generate():
    r = subprocess.run(["pleamar-wm", "remote", "setup"], capture_output=True, text=True, stdin=subprocess.DEVNULL)
    out = r.stdout + r.stderr
    pw = re.search(r"password\s+(\S+)", out)
    key = re.search(r"code key\s+(\S+)", out)
    uri = re.search(r"(otpauth://\S+)", out)
    if sysctl("is-active", UNIT).stdout.strip() == "active":
        sysctl("restart", UNIT)
    return {"ok": r.returncode == 0 and bool(pw), "password": pw.group(1) if pw else "", "key": key.group(1) if key else "",
            "uri": uri.group(1) if uri else "", "error": "" if r.returncode == 0 else out.strip()}


def main(a):
    if not a:
        print(__doc__, file=sys.stderr)
        return 2
    if a[0] == "state":
        print(json.dumps(state()))
    elif a[0] == "enable":
        if a[1] == "1":
            if not os.path.isfile(UNIT_PATH):
                write_unit(False)
            r = sysctl("enable", "--now", UNIT)
        else:
            r = sysctl("disable", "--now", UNIT)
        if r.returncode != 0:
            print(r.stderr.strip())
            return 1
    elif a[0] == "control":
        write_unit(a[1] != "1")
        if sysctl("is-active", UNIT).stdout.strip() == "active":
            sysctl("restart", UNIT)
    elif a[0] == "generate":
        print(json.dumps(generate()))
    else:
        print(__doc__, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
