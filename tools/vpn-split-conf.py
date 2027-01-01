#!/usr/bin/env python3
"""Settings' side of VPN split tunneling (tools/vpn-split.py is the root
helper that does it): the choices for each VPN, in
~/.config/flamingo/vpn-split.json, and whether the helper is there.

  vpn-split-conf.py get UUID              {"mode", "apps", "helper", "kill"} as JSON
  vpn-split-conf.py set UUID MODE [APP…]  MODE: off, exclude or include;
                                          APP: a desktop id (firefox.desktop)
  vpn-split-conf.py kill UUID on|off      the kill switch

helper: "running" (flamingo-vpn-split@USER.service is active), "stopped"
(installed, not running), "old" (running, from before the kill switch) or
"missing" (the installer puts it in place).
"""
import getpass
import json
import os
import re
import subprocess
import sys
import tempfile

HOME = os.path.expanduser("~")
DIR = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.join(HOME, ".config"), "flamingo")
PATH = os.path.join(DIR, "vpn-split.json")
HELPER = "/usr/local/libexec/flamingo/vpn-split.py"
ID_RE = re.compile(r"^[A-Za-z0-9._+-]{1,128}$")
UUID_RE = re.compile(r"^[0-9a-fA-F-]{8,64}$")


def read():
    try:
        with open(PATH) as f:
            v = json.load(f)
        if isinstance(v, dict) and isinstance(v.get("connections"), dict):
            return v
    except (OSError, ValueError):
        pass
    return {"connections": {}}


def write(conf):
    os.makedirs(DIR, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=DIR)
    with os.fdopen(fd, "w") as f:
        json.dump(conf, f, indent=1, sort_keys=True)
        f.write("\n")
    os.replace(tmp, PATH)


def helper():
    unit = f"flamingo-vpn-split@{getpass.getuser()}.service"
    try:
        if subprocess.run(["systemctl", "is-active", "-q", unit]).returncode == 0:
            try:
                with open(HELPER) as f:
                    return "running" if "class KillSwitch" in f.read() else "old"
            except OSError:
                return "running"
    except OSError:
        pass
    return "stopped" if os.path.exists(HELPER) else "missing"


def main(a):
    if len(a) == 3 and a[1] == "get" and UUID_RE.match(a[2]):
        c = read()["connections"].get(a[2].lower(), {})
        mode = c.get("mode") if c.get("mode") in ("exclude", "include") else "off"
        apps = [x for x in c.get("apps", []) if isinstance(x, str) and ID_RE.match(x)]
        print(json.dumps({"mode": mode, "apps": apps, "helper": helper(), "kill": c.get("kill") is True}))
        return 0
    if len(a) == 4 and a[1] == "kill" and UUID_RE.match(a[2]) and a[3] in ("on", "off"):
        conf = read()
        c = conf["connections"].setdefault(a[2].lower(), {"mode": "off", "apps": []})
        c.pop("kill", None)
        if a[3] == "on":
            c["kill"] = True
        elif c.get("mode", "off") == "off" and not c.get("apps"):
            conf["connections"].pop(a[2].lower())
        write(conf)
        return 0
    if len(a) >= 4 and a[1] == "set" and UUID_RE.match(a[2]) and a[3] in ("off", "exclude", "include"):
        apps = [x for x in a[4:] if ID_RE.match(x)]
        conf = read()
        conns = conf["connections"]
        kill = conns.get(a[2].lower(), {}).get("kill") is True
        if a[3] == "off" and not apps and not kill:
            conns.pop(a[2].lower(), None)
        else:
            conns[a[2].lower()] = {"mode": a[3], "apps": sorted(set(apps)), **({"kill": True} if kill else {})}
        write(conf)
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
