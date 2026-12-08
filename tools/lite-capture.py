#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Flamingo Lite's Screenshot, Screen Record and Color Picker (Quick
Settings), on a desktop whose compositor is not pleamar-wm: there Flamingo's
own screenshot tool cannot see the screen (it takes it with grim, through
wlr-screencopy, which KWin does not have), so the desktop's own tools do it.

  lite-capture.py shot      a part of the screen: Spectacle (KDE's, region),
                            else Flameshot, else GNOME Screenshot
  lite-capture.py record    a recording of a part of the screen: Spectacle
  lite-capture.py pick      a colour from the screen: the desktop portal's
                            PickColor (KDE's through KWin's own picker,
                            GNOME's through gnome-shell), copied with wl-copy
                            when it is there, and printed (#rrggbb) for the
                            Quick Settings tile

It prints what is missing and ends with 1 when nothing can do it.
"""
import os
import shutil
import subprocess
import sys


# a capture the shell started (its pid; the file's time: when): the region
# chooser is a fullscreen window, which Flamingo Plasma's Immersive Workspace
# must not take (tools/lite-windows.py capturing(), its Kind)
CAPTURE = os.path.join(os.environ.get("XDG_RUNTIME_DIR") or "/tmp", "flamingo-capture.pid")


def start(argv, capture=False):
    p = subprocess.Popen(argv, start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if capture:
        try:
            with open(CAPTURE, "w") as f:
                f.write(str(p.pid))
        except OSError:
            pass
    return 0


def shot():
    # Spectacle in the background (-b): the region chosen, it is saved (and
    # said in a notification), with no Spectacle window after it, as
    # GNOME's screenshot UI
    if shutil.which("spectacle"):
        return start(["spectacle", "--background", "--region"], capture=True)
    if shutil.which("flameshot"):
        return start(["flameshot", "gui"])
    if shutil.which("gnome-screenshot"):
        return start(["gnome-screenshot", "--interactive"])
    print("missing: spectacle (or flameshot, gnome-screenshot)", file=sys.stderr)
    return 1


def record():
    if shutil.which("spectacle"):
        return start(["spectacle", "--background", "--record", "region"], capture=True)
    print("missing: spectacle", file=sys.stderr)
    return 1


def pick():
    try:
        import gi
        gi.require_version("Gio", "2.0")
        from gi.repository import Gio, GLib
    except (ImportError, ValueError):
        print("missing: python3-gobject", file=sys.stderr)
        return 1
    bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    loop = GLib.MainLoop()
    got = {}
    token = "flamingo%d" % os.getpid()
    sender = bus.get_unique_name()[1:].replace(".", "_")
    handle = "/org/freedesktop/portal/desktop/request/%s/%s" % (sender, token)

    def response(conn, sender_name, path, iface, signal, params):
        code, results = params.unpack()
        if code == 0 and "color" in results:
            got["c"] = results["color"]
        loop.quit()

    # (subscribed before asking: the answer can come at once)
    bus.signal_subscribe("org.freedesktop.portal.Desktop", "org.freedesktop.portal.Request", "Response",
                         handle, None, Gio.DBusSignalFlags.NO_MATCH_RULE, response)
    try:
        bus.call_sync("org.freedesktop.portal.Desktop", "/org/freedesktop/portal/desktop",
                      "org.freedesktop.portal.Screenshot", "PickColor",
                      GLib.Variant("(sa{sv})", ("", {"handle_token": GLib.Variant("s", token)})),
                      None, Gio.DBusCallFlags.NONE, 10000, None)
    except GLib.Error as e:
        print("the desktop portal could not pick a colour:", e.message, file=sys.stderr)
        return 1
    GLib.timeout_add_seconds(120, loop.quit)
    loop.run()
    if "c" not in got:
        return 1                                    # (cancelled)
    r, g, b = (max(0, min(255, round(v * 255))) for v in got["c"])
    hexc = "#%02x%02x%02x" % (r, g, b)
    if shutil.which("wl-copy"):
        subprocess.Popen(["wl-copy", hexc], start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(hexc)
    return 0


def main(argv):
    cmd = argv[0] if argv else ""
    return {"shot": shot, "record": record, "pick": pick}.get(cmd, lambda: (print(__doc__), 2)[1])()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
