#!/usr/bin/env python3
"""The unread counts programs give their launcher icon, for the badges on the
dock and the taskbar (logic/badges.luau): a line "COUNT DESKTOP-ID" each time
one changes (0: none, or not to be shown); and the progress they give it (a
copy, a conversion), drawn in place of the running indicator: "p FRACTION
DESKTOP-ID", 0 to 1, or -1 when there is none to show.

com.canonical.Unity.LauncherEntry: a program sends the signal Update(app_uri,
{count, count-visible, …}) on the session bus. Many only do when the name
com.canonical.Unity is on it, so it is taken when nobody has it (Plasma's
taskbar does the same).
"""
import ctypes, os, signal, sys

import gi
gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib

ctypes.CDLL(None).prctl(1, signal.SIGTERM)      # it ends with the shell
had = {}                                        # desktop id -> [count, shown, who sent it]
prog = {}                                       # desktop id -> [fraction, shown, who sent it]


def say(app):
    n, vis, _ = had[app]
    try:
        print(n if vis else 0, app, flush=True)
    except BrokenPipeError:
        os._exit(0)


def say_progress(app):
    f, vis, _ = prog[app]
    try:
        print("p %.3f %s" % (f if vis else -1, app), flush=True)
    except BrokenPipeError:
        os._exit(0)


def update(_bus, sender, _path, _iface, _signal, args):
    if args.get_type_string() != "(sa{sv})":
        return
    uri, props = args.unpack()
    app = uri.removeprefix("application://").removesuffix(".desktop")
    if not app or "\n" in app or len(app) > 200:
        return
    e = had.setdefault(app, [0, False, sender])
    was = e[:2]
    n, vis = props.get("count"), props.get("count-visible")
    if isinstance(n, int):
        e[0] = max(0, min(n, 9999))
    if isinstance(vis, bool):
        e[1] = vis
    e[2] = sender
    if e[:2] != was:
        say(app)
    f, fvis = props.get("progress"), props.get("progress-visible")
    if isinstance(f, (int, float)) or isinstance(fvis, bool):
        q = prog.setdefault(app, [0.0, False, sender])
        before = q[:2]
        if isinstance(f, (int, float)):
            q[0] = max(0.0, min(float(f), 1.0))
        if isinstance(fvis, bool):
            q[1] = fvis
        q[2] = sender
        # (a step under a thousandth is not worth a line)
        if q[1] != before[1] or abs(q[0] - before[0]) >= 0.001:
            say_progress(app)


def left(_bus, _sender, _path, _iface, _signal, args):
    """The program is gone: so is its count."""
    name, _old, new = args.unpack()
    if new == "":
        for app in [a for a, e in had.items() if e[2] == name]:
            had[app][:2] = [0, False]
            say(app)
        for app in [a for a, q in prog.items() if q[2] == name and q[1]]:
            prog[app][1] = False
            say_progress(app)


bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
bus.signal_subscribe(None, "com.canonical.Unity.LauncherEntry", "Update", None, None, Gio.DBusSignalFlags.NONE, update)
bus.signal_subscribe("org.freedesktop.DBus", "org.freedesktop.DBus", "NameOwnerChanged", "/org/freedesktop/DBus", None,
                     Gio.DBusSignalFlags.NONE, left)
Gio.bus_own_name_on_connection(bus, "com.canonical.Unity", Gio.BusNameOwnerFlags.ALLOW_REPLACEMENT, None, None)
GLib.MainLoop().run()
