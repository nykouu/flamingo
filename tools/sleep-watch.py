#!/usr/bin/env python3
"""Lock before the machine sleeps, and when logind says so (gnome-shell
js/ui/screenShield.js: _prepareForSleep, the session's Lock signal; and
js/misc/loginManager.js inhibit('sleep', ...)).

Holds logind's "sleep" delay inhibitor while running. Prints:
  sleep   the machine is about to suspend (PrepareForSleep true): lock now,
          then write a line ("locked") to stdin; the inhibitor is let go
          then, or after 2 s
  wake    it came back (the inhibitor is taken again)
  lock    logind asked the session to lock (loginctl lock-session, or the
          lid with HandleLidSwitch=lock)
  unlock  logind asked it to unlock (loginctl unlock-session)"""
import os, sys, select, threading
from gi.repository import Gio, GLib

bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
fd = None
loop = GLib.MainLoop()

def inhibit():
    global fd
    if fd is not None:
        return
    try:
        res, fdl = bus.call_with_unix_fd_list_sync(
            "org.freedesktop.login1", "/org/freedesktop/login1", "org.freedesktop.login1.Manager",
            "Inhibit", GLib.Variant("(ssss)", ("sleep", "Flamingo", "GNOME needs to lock the screen", "delay")),
            GLib.VariantType("(h)"), Gio.DBusCallFlags.NONE, -1, None, None)
        fd = fdl.get(res.unpack()[0])
    except GLib.Error as e:
        print("# no inhibitor:", e.message, file=sys.stderr, flush=True)

def release():
    global fd
    if fd is not None:
        os.close(fd)
        fd = None

def wait_locked():
    r, _, _ = select.select([sys.stdin], [], [], 2.0)
    if r:
        sys.stdin.readline()
    GLib.idle_add(lambda: (release(), False)[1])

def on_sleep(conn, sender, path, iface, signal, params, *_):
    if params.unpack()[0]:
        print("sleep", flush=True)
        threading.Thread(target=wait_locked, daemon=True).start()
    else:
        print("wake", flush=True)
        inhibit()

def on_session(conn, sender, path, iface, signal, params, *_):
    print(signal.lower(), flush=True)

bus.signal_subscribe("org.freedesktop.login1", "org.freedesktop.login1.Manager", "PrepareForSleep",
                     "/org/freedesktop/login1", None, Gio.DBusSignalFlags.NONE, on_sleep)
# this session's object (GetSession of XDG_SESSION_ID, or "auto")
spath = "/org/freedesktop/login1/session/auto"
sid = os.environ.get("XDG_SESSION_ID")
try:
    if sid:
        spath = bus.call_sync("org.freedesktop.login1", "/org/freedesktop/login1", "org.freedesktop.login1.Manager",
                              "GetSession", GLib.Variant("(s)", (sid,)), GLib.VariantType("(o)"),
                              Gio.DBusCallFlags.NONE, -1, None).unpack()[0]
    else:
        spath = bus.call_sync("org.freedesktop.login1", "/org/freedesktop/login1", "org.freedesktop.login1.Manager",
                              "GetSessionByPID", GLib.Variant("(u)", (os.getpid(),)), GLib.VariantType("(o)"),
                              Gio.DBusCallFlags.NONE, -1, None).unpack()[0]
except GLib.Error:
    pass
for sig in ("Lock", "Unlock"):
    bus.signal_subscribe("org.freedesktop.login1", "org.freedesktop.login1.Session", sig,
                         spath, None, Gio.DBusSignalFlags.NONE, on_session)
inhibit()
print("# watching", spath, file=sys.stderr, flush=True)
loop.run()
