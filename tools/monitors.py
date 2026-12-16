#!/usr/bin/env python3
"""Flamingo Lite and Plasma: the monitors in the order pleamar numbers its
copies of the shell (`screens: each`: wl_output's order on the registry), and
which of them is the desktop's primary one (KWin says it through
kde_output_order_v1: System Settings › Display & Monitor › Primary; elsewhere
the first). A small Wayland client (tools/displays.py's).

  monitors.py          JSON: {"names": ["HDMI-A-1", "DP-1"], "main": 1}
  monitors.py watch    the same, a line now and one each time it changes
"""
import glob
import json
import struct
import sys

from displays import Reader, Wayland


class Order:
    def __init__(self):
        self.outs = {}          # the global's number -> the monitor's name (None: not said yet), in order
        self.order, self.coming = [], []
        self.w = Wayland()
        self.reg = self.w.new("wl_registry", self.on_registry)
        self.w.send(1, 1, struct.pack("<I", self.reg))
        self.w.roundtrip()      # the globals
        self.w.roundtrip()      # what they say of themselves

    def bind(self, name, iface, version, handler):
        i = self.w.new(iface, handler)
        self.w.send(self.reg, 0, struct.pack("<I", name) + Wayland.arg_string(iface) + struct.pack("<II", version, i))

    def on_registry(self, op, body):
        r = Reader(body)
        name = r.u()
        if op == 1:             # global_remove
            self.outs.pop(name, None)
            return
        iface, version = r.string(), r.u()
        if iface == "wl_output" and version >= 4:
            self.outs[name] = None

            def said(op_, body_):
                if op_ == 4 and name in self.outs:      # wl_output.name
                    self.outs[name] = Reader(body_).string()
            self.bind(name, iface, 4, said)
        elif iface == "kde_output_order_v1":
            self.bind(name, iface, 1, self.on_order)

    def on_order(self, op, body):
        if op == 0:             # output: one name, the primary first
            self.coming.append(Reader(body).string())
        else:                   # done
            self.order, self.coming = self.coming, []

    def state(self):
        """None while a monitor has not said its name."""
        names = list(self.outs.values())
        if not names or None in names:
            return None
        main = names.index(self.order[0]) if self.order and self.order[0] in names else 0
        return {"names": names, "main": main}


def real(name):
    """A monitor of this computer: the kernel has a connector of its name. A
    headless test's is not (2026-12-16: one, "HEADLESS-1", was written as the
    primary monitor of the real lock screen, which then took another)."""
    return bool(name) and bool(glob.glob("/sys/class/drm/card*-" + glob.escape(name)))


def session():
    """state(), of a session on this computer's own monitors; None when it
    cannot be asked, or is a test's."""
    try:
        s = Order().state()
    except (OSError, RuntimeError):
        return None
    return s if s and real(s["names"][s["main"]]) else None


def primary():
    """The primary monitor's name ("DP-3"), or "" when it cannot be asked."""
    s = session()
    return s["names"][s["main"]] if s else ""


def main(a):
    try:
        o = Order()
    except (OSError, RuntimeError) as e:
        return "monitors: " + str(e)
    if a and a[0] == "watch":
        last = None
        try:
            while True:
                s = o.state()
                if s and s != last:
                    last = s
                    print(json.dumps(s), flush=True)
                o.w.dispatch()
        except (OSError, RuntimeError):
            return 0            # the session ended, or the shell did
    s = o.state()
    if not s:
        return "monitors: none said its name"
    print(json.dumps(s))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
