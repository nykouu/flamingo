#!/usr/bin/env python3
"""Flamingo: set the screen's backlight, 0 to 1, without root.

Usage: python3 backlight.py LEVEL

pleamar's brightness service sets it with brightnessctl; where that is not
installed, this asks logind, as gnome-settings-daemon does
(org.freedesktop.login1.Session.SetBrightness, allowed to the active
session's own user). The backlight is chosen as gsd-backlight chooses it:
firmware, then platform, then raw.
"""
import os
import subprocess
import sys

BASE = "/sys/class/backlight"
ORDER = {"firmware": 0, "platform": 1, "raw": 2}


def kind(name):
    try:
        with open(os.path.join(BASE, name, "type")) as f:
            return f.read().strip()
    except OSError:
        return "raw"


def main():
    level = max(0.0, min(1.0, float(sys.argv[1])))
    names = sorted(os.listdir(BASE)) if os.path.isdir(BASE) else []
    if not names:
        print("no backlight in " + BASE, file=sys.stderr)
        return 1
    name = min(names, key=lambda n: (ORDER.get(kind(n), 3), n))
    with open(os.path.join(BASE, name, "max_brightness")) as f:
        top = int(f.read().strip())
    value = max(1, round(level * top))
    r = subprocess.run(
        ["busctl", "call", "org.freedesktop.login1",
         "/org/freedesktop/login1/session/auto",
         "org.freedesktop.login1.Session", "SetBrightness",
         "ssu", "backlight", name, str(value)],
        capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stderr.strip() or "busctl failed", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
