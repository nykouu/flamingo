#!/usr/bin/env python3
"""Flamingo's Quick Settings: what gnome-settings-daemon and the shell's
D-Bus proxies do for Power Mode, Keyboard brightness and Airplane Mode.

  qs-system.py pp-get          "ACTIVE PROFILE,PROFILE,…" (power-profiles-daemon), or "none"
  qs-system.py pp-set NAME
  qs-system.py kbd-get         "LEVEL MAX" (UPower's KbdBacklight), or "none"
  qs-system.py kbd-set LEVEL
  qs-system.py air-get         "1" when every radio is soft-blocked (rfkill), "0", or "none"
  qs-system.py air-set on|off
"""
import json
import subprocess
import sys

import gi
gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib


def system():
    return Gio.bus_get_sync(Gio.BusType.SYSTEM, None)


def prop(bus, name, path, iface, p):
    r = bus.call_sync(name, path, "org.freedesktop.DBus.Properties", "Get", GLib.Variant("(ss)", (iface, p)),
                      GLib.VariantType("(v)"), Gio.DBusCallFlags.NONE, 2000, None)
    return r.unpack()[0]


PPD = [("org.freedesktop.UPower.PowerProfiles", "/org/freedesktop/UPower/PowerProfiles"),
       ("net.hadess.PowerProfiles", "/net/hadess/PowerProfiles")]


def pp_get():
    bus = system()
    for name, path in PPD:
        try:
            active = prop(bus, name, path, name, "ActiveProfile")
            profiles = [p["Profile"] for p in prop(bus, name, path, name, "Profiles")]
            return "%s %s" % (active, ",".join(profiles))
        except GLib.Error:
            continue
    return "none"


def pp_set(profile):
    bus = system()
    for name, path in PPD:
        try:
            bus.call_sync(name, path, "org.freedesktop.DBus.Properties", "Set",
                          GLib.Variant("(ssv)", (name, "ActiveProfile", GLib.Variant("s", profile))),
                          None, Gio.DBusCallFlags.NONE, 2000, None)
            return
        except GLib.Error:
            continue


KBD = ("org.freedesktop.UPower", "/org/freedesktop/UPower/KbdBacklight", "org.freedesktop.UPower.KbdBacklight")


def kbd_call(method, args=None, sig=None):
    bus = system()
    return bus.call_sync(KBD[0], KBD[1], KBD[2], method, args, GLib.VariantType(sig) if sig else None,
                         Gio.DBusCallFlags.NONE, 2000, None)


def kbd_get():
    try:
        mx = kbd_call("GetMaxBrightness", None, "(i)").unpack()[0]
        lv = kbd_call("GetBrightness", None, "(i)").unpack()[0]
        return "%d %d" % (lv, mx) if mx > 0 else "none"
    except GLib.Error:
        return "none"


def air_get():
    try:
        out = subprocess.run(["rfkill", "-J"], capture_output=True, text=True, timeout=5).stdout
        devs = json.loads(out).get("", []) or json.loads(out).get("rfkilldevices", [])
    except Exception:
        return "none"
    if not devs:
        return "none"
    return "1" if all(d.get("soft") == "blocked" or d.get("hard") == "blocked" for d in devs) else "0"


def main(a):
    if not a:
        print(__doc__, file=sys.stderr)
        return 2
    if a[0] == "pp-get":
        print(pp_get())
    elif a[0] == "pp-set":
        pp_set(a[1])
    elif a[0] == "kbd-get":
        print(kbd_get())
    elif a[0] == "kbd-set":
        try:
            kbd_call("SetBrightness", GLib.Variant("(i)", (int(a[1]),)))
        except GLib.Error as e:
            print(e.message, file=sys.stderr)
            return 1
    elif a[0] == "air-get":
        print(air_get())
    elif a[0] == "air-set":
        subprocess.run(["rfkill", "block" if a[1] == "on" else "unblock", "all"], capture_output=True)
    else:
        print(__doc__, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
