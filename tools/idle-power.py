#!/usr/bin/env python3
"""Flamingo: the monitors off once the screen has blanked, back on at the
first input (gnome-shell fades, then mutter's DPMS turns the monitors off).

The shell decides when (its idle fade: Settings › Power › Screen Blank) and
says so on stdin; this turns the outputs off and on over Wayland:
zwlr_output_power_manager_v1 (what wlopm / swayidle use), and
ext_idle_notifier_v1 to hear the first input after they went off.

  idle-power.py            then on stdin: `off` (every output off until input) or `on`
                           prints `off` / `on` as it changes them
"""
import os
import select
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from displays import Wayland, Reader  # noqa: E402


class Power:
    def __init__(self):
        self.w = Wayland()
        self.g = {}
        self.outputs = {}          # global name -> (wl_output id, power id or None)
        self.mgr = None
        self.notifier = None
        self.seat = None
        self.nver = 1
        self.notif = None
        self.state = "on"
        self.reg = self.w.new("wl_registry", self.on_global)
        self.w.send(1, 1, struct.pack("<I", self.reg))
        self.w.roundtrip()
        if self.mgr is None:
            raise SystemExit("no zwlr_output_power_manager_v1: the compositor cannot turn monitors off for programs")

    def bind(self, name, iface, ver, handler=None):
        oid = self.w.new(iface, handler)
        self.w.send(self.reg, 0, struct.pack("<I", name) + Wayland.arg_string(iface) + struct.pack("<II", ver, oid))
        return oid

    def on_global(self, op, body):
        r = Reader(body)
        if op == 0:
            name = r.u()
            iface = r.string()
            ver = r.u()
            if iface == "zwlr_output_power_manager_v1":
                self.mgr = self.bind(name, iface, 1)
            elif iface == "ext_idle_notifier_v1":
                self.nver = min(ver, 2)
                self.notifier = self.bind(name, iface, self.nver)
            elif iface == "wl_seat" and self.seat is None:
                self.seat = self.bind(name, iface, 1)
            elif iface == "wl_output":
                self.outputs[name] = [self.bind(name, iface, 1), None]
                if self.state == "off":
                    self.set_mode(self.outputs[name], 0)
        elif op == 1:
            name = r.u()
            self.outputs.pop(name, None)

    def set_mode(self, o, mode):
        if o[1] is None:
            o[1] = self.w.new("zwlr_output_power_v1")
            self.w.send(self.mgr, 0, struct.pack("<II", o[1], o[0]))   # get_output_power
        self.w.send(o[1], 0, struct.pack("<I", mode))                # set_mode: 0 off, 1 on

    def off(self):
        if self.state == "off":
            return
        self.state = "off"
        for o in self.outputs.values():
            self.set_mode(o, 0)
        # the first input after this wakes them: an idle notification that
        # goes idle almost at once, then says `resumed` at the next input
        if self.notifier and self.seat:
            self.notif = self.w.new("ext_idle_notification_v1", self.on_notif)
            op = 2 if self.nver >= 2 else 1     # get_input_idle_notification ignores inhibitors
            self.w.send(self.notifier, op, struct.pack("<III", self.notif, 200, self.seat))
        print("off", flush=True)

    def on(self):
        if self.state == "on":
            return
        self.state = "on"
        for o in self.outputs.values():
            self.set_mode(o, 1)
        if self.notif:
            self.w.send(self.notif, 0)      # destroy
            self.notif = None
        print("on", flush=True)

    def on_notif(self, op, body):
        if op == 1:         # resumed: someone is there
            self.on()

    def run(self):
        sock = self.w.s
        while True:
            r, _, _ = select.select([sock, sys.stdin], [], [])
            if sock in r:
                self.w.dispatch()
            if sys.stdin in r:
                line = sys.stdin.readline()
                if not line:
                    self.on()
                    return
                cmd = line.strip()
                if cmd == "off":
                    self.off()
                elif cmd == "on":
                    self.on()


if __name__ == "__main__":
    Power().run()
