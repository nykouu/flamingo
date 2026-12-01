#!/usr/bin/env python3
"""Flamingo: is the machine on AC power? Prints 1 (plugged in, or a
desktop) or 0 (on battery), from /sys/class/power_supply, as UPower's
on-battery. pleamar's battery service says only whether it is charging,
and a full battery on AC is not charging."""
import os

BASE = "/sys/class/power_supply"


def read(path):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return ""


def main():
    mains, batteries = False, False
    for name in os.listdir(BASE) if os.path.isdir(BASE) else []:
        kind = read(os.path.join(BASE, name, "type"))
        if kind == "Mains":
            if read(os.path.join(BASE, name, "online")) == "1":
                mains = True
        elif kind == "Battery" and read(os.path.join(BASE, name, "scope")) != "Device":
            batteries = True
            status = read(os.path.join(BASE, name, "status"))
            if status in ("Charging", "Full", "Not charging"):
                mains = True
    # a desktop (no battery) is always on AC
    print("1" if mains or not batteries else "0")


if __name__ == "__main__":
    main()
