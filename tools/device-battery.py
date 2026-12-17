#!/usr/bin/env python3
"""Flamingo: the batteries of the game controllers that are connected
(DualSense, DualShock, Switch, Xbox, Steam…), for the bar and Quick Settings
(logic/devicebattery.luau).

The kernel's drivers say them in /sys/class/power_supply, one each, with
scope "Device"; BlueZ, which headphones are read from, has them only for some.
A battery is a controller's when one of its input devices has a gamepad's
buttons (BTN_GAMEPAD), so mice and keyboards are passed over. One that gives
no percentage (only "high" or "low") is too: no number is made up for it.

  python3 device-battery.py          prints a JSON list now, and again when it
                                     changes, until it is stopped
  python3 device-battery.py once     prints it once

Each: {"id": its Bluetooth address or name, "name", "percent", "charging"}.
A device coming or going is heard from the kernel (uevents); its level, which
nothing announces, is read once a minute, and only while there is one.
"""
import glob
import json
import os
import select
import socket
import sys
import time

BASE = os.environ.get("FLAMINGO_POWER_SUPPLY", "/sys/class/power_supply")
BTN_GAMEPAD = 0x130


def read(*path):
    try:
        with open(os.path.join(*path)) as f:
            return f.read().strip()
    except (OSError, UnicodeDecodeError):
        return ""


def has_gamepad(dev):
    for caps in glob.glob(os.path.join(dev, "input", "input*", "capabilities", "key")) \
            + glob.glob(os.path.join(dev, "input*", "capabilities", "key")):
        # words of 64 bits (32 on a 32-bit kernel), the highest first
        words = read(caps).split()
        bits = 64 if sys.maxsize > 2 ** 32 else 32
        n = len(words) - 1 - BTN_GAMEPAD // bits
        try:
            if n >= 0 and int(words[n], 16) >> (BTN_GAMEPAD % bits) & 1:
                return True
        except ValueError:
            pass
    return False


def batteries():
    out = []
    for path in sorted(glob.glob(os.path.join(BASE, "*"))):
        if read(path, "type") != "Battery" or read(path, "scope") != "Device" or read(path, "present") == "0":
            continue
        level = read(path, "capacity")
        dev = os.path.join(path, "device")
        if not level.isdigit() or not has_gamepad(dev):
            continue
        about = dict(line.split("=", 1) for line in read(dev, "uevent").splitlines() if "=" in line)
        name = about.get("HID_NAME") or read(path, "model_name") or "Controller"
        # ("Sony Interactive Entertainment DualSense Wireless Controller")
        for maker in ("Sony Interactive Entertainment ", "Sony Computer Entertainment ", "Nintendo Co., Ltd. ", "Microsoft "):
            if name.startswith(maker) and len(name) > len(maker):
                name = name[len(maker):]
        out.append({
            "id": (about.get("HID_UNIQ") or os.path.basename(path)).upper(),
            "name": name.strip(),
            "percent": min(int(level), 100),
            "charging": read(path, "status") in ("Charging", "Full"),
        })
    return out


def main():
    if sys.argv[1:] == ["once"]:
        print(json.dumps(batteries()), flush=True)
        return
    try:
        s = socket.socket(socket.AF_NETLINK, socket.SOCK_DGRAM, 15)      # NETLINK_KOBJECT_UEVENT
        s.bind((0, 1))
    except OSError:
        s = None
    last = None
    while True:
        now = batteries()
        if now != last and (now or last is not None):
            print(json.dumps(now), flush=True)
        last = now
        until = time.monotonic() + (60 if now else 600 if s else 30)
        while True:
            left = until - time.monotonic()
            if left <= 0:
                break
            if s is None:
                time.sleep(left)
                break
            if select.select([s], [], [], left)[0]:
                try:
                    said = s.recv(65536)
                except OSError:
                    continue
                if b"SUBSYSTEM=power_supply" in said:
                    # (added before its buttons are: a moment for those)
                    time.sleep(0.8)
                    s.setblocking(False)
                    try:
                        while s.recv(65536):
                            pass
                    except OSError:
                        pass
                    s.setblocking(True)
                    break


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, BrokenPipeError):
        pass
