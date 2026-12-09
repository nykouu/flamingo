#!/usr/bin/env python3
"""Flamingo: Quick Settings › Caffeine. Keeps the screen awake while it runs,
as GNOME's Caffeine extension does with gnome-session's Inhibit: it holds
the desktop's idle inhibitors, each where there is one:

  org.freedesktop.ScreenSaver.Inhibit   Plasma's screen locker and power
                                        management (no automatic lock, no
                                        dimming or screen off)
  org.freedesktop.PowerManagement.Inhibit   Plasma's automatic suspend
  logind Inhibit("idle:sleep")          everything else that asks logind

Flamingo Desktop's own idle rules (Screen Blank, Automatic Suspend) wait on
the scene's caf.on themselves; these are for the rest of the desktop.

  caffeine.py        hold them until stdin says `off` or closes (or the shell
                     that started it ends); prints `on` once held
"""
import ctypes
import os
import signal
import sys

from gi.repository import Gio, GLib

WHY = "Caffeine is on (Flamingo Quick Settings)"


def die_with_parent():
    # (a program the shell's logic started ends with it: PR_SET_PDEATHSIG)
    try:
        ctypes.CDLL("libc.so.6", use_errno=True).prctl(1, signal.SIGTERM)
    except Exception:
        pass


def main():
    die_with_parent()
    bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    held = []

    def call(conn, name, path, iface, method, args, rtype):
        try:
            return conn.call_sync(name, path, iface, method, args, GLib.VariantType(rtype),
                                  Gio.DBusCallFlags.NONE, 5000, None).unpack()
        except GLib.Error as e:
            print("# %s: %s" % (name, e.message), file=sys.stderr, flush=True)
            return None

    # (the bus connection stays open while this runs, so the inhibitors stay:
    # both services drop a cookie when its owner leaves the bus)
    r = call(bus, "org.freedesktop.ScreenSaver", "/ScreenSaver", "org.freedesktop.ScreenSaver",
             "Inhibit", GLib.Variant("(ss)", ("Flamingo", WHY)), "(u)")
    if r:
        held.append("screensaver")
    r = call(bus, "org.freedesktop.PowerManagement.Inhibit", "/org/freedesktop/PowerManagement/Inhibit",
             "org.freedesktop.PowerManagement.Inhibit", "Inhibit", GLib.Variant("(ss)", ("Flamingo", WHY)), "(u)")
    if r:
        held.append("power")
    fd = None
    try:
        sysbus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
        res, fds = sysbus.call_with_unix_fd_list_sync(
            "org.freedesktop.login1", "/org/freedesktop/login1", "org.freedesktop.login1.Manager", "Inhibit",
            GLib.Variant("(ssss)", ("idle:sleep", "Flamingo", WHY, "block")), GLib.VariantType("(h)"),
            Gio.DBusCallFlags.NONE, 5000, None, None)
        fd = fds.get(res.unpack()[0])           # (held while it stays open)
        held.append("logind")
    except GLib.Error as e:
        print("# logind: " + e.message, file=sys.stderr, flush=True)
    print("on " + ",".join(held), flush=True)

    loop = GLib.MainLoop()

    def stdin(ch, cond):
        line = sys.stdin.readline() if cond & GLib.IO_IN else ""
        if not line or line.strip() == "off":
            loop.quit()
            return False
        return True
    GLib.io_add_watch(GLib.IOChannel.unix_new(sys.stdin.fileno()), GLib.PRIORITY_DEFAULT,
                      GLib.IO_IN | GLib.IO_HUP | GLib.IO_ERR, stdin)
    for s in (signal.SIGTERM, signal.SIGINT):
        GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, s, lambda *a: (loop.quit(), False)[1])
    loop.run()
    if fd is not None:
        os.close(fd)
    print("off", flush=True)


if __name__ == "__main__":
    main()
