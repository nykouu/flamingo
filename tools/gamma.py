#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Flamingo Desktop's Night Light on the monitors themselves: their gamma
(zwlr_gamma_control_v1, which pleamar-wm offers), as gnome-settings-daemon's
colour plugin sets them. A colour laid over the shell's own drawing warmed
the windows but not the pointer, which pleamar-wm draws over everything.

  gamma.py run     reads lines "R G B" on stdin (each 0 to 1: the white the
                   monitors show, 1 1 1 being none), and fades every monitor
                   to the newest one over 2 s (gsd fades the temperature).
                   Says "ok" once the monitors' gamma is its own, "failed"
                   if another program holds it (then nothing changes).
                   It holds the gamma until stdin closes or it is ended;
                   then the compositor puts every monitor back as it was.

Wayland's own wire format, as tools/displays.py speaks it (no library), with
the ramps sent as a memfd beside the request (SCM_RIGHTS).
"""
import os
import select
import socket
import struct
import sys
import time

FADE = 2.0
STEP = 1 / 30


class Wayland:
    def __init__(self):
        name = os.environ.get("WAYLAND_DISPLAY") or "wayland-0"
        path = name if name.startswith("/") else os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/run/user/%d" % os.getuid()), name)
        self.s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.s.connect(path)
        self.next_id = 2
        self.objs = {1: ("wl_display", None)}
        self.buf = b""

    def new(self, iface, handler=None):
        i = self.next_id
        self.next_id += 1
        self.objs[i] = (iface, handler)
        return i

    @staticmethod
    def arg_string(s):
        b = s.encode() + b"\0"
        return struct.pack("<I", len(b)) + b + b"\0" * ((4 - len(b) % 4) % 4)

    def send(self, obj, op, payload=b"", fds=()):
        msg = struct.pack("<II", obj, ((8 + len(payload)) << 16) | op) + payload
        if fds:
            socket.send_fds(self.s, [msg], list(fds))
        else:
            self.s.sendall(msg)

    def roundtrip(self):
        cb = self.new("wl_callback")
        done = [False]
        self.objs[cb] = ("wl_callback", lambda op, data: done.__setitem__(0, True))
        self.send(1, 0, struct.pack("<I", cb))
        while not done[0]:
            self.dispatch()

    def dispatch(self):
        data = self.s.recv(65536)
        if not data:
            raise ConnectionError("the compositor closed the connection")
        self.buf += data
        while len(self.buf) >= 8:
            obj, so = struct.unpack_from("<II", self.buf)
            size, op = so >> 16, so & 0xFFFF
            if len(self.buf) < size:
                break
            body, self.buf = self.buf[8:size], self.buf[size:]
            if obj == 1 and op == 0:
                oid, code = struct.unpack_from("<II", body)
                raise RuntimeError("Wayland error on object %d (%s), code %d" % (oid, self.objs.get(oid, ("?",))[0], code))
            if obj == 1:
                continue
            h = self.objs.get(obj, (None, None))[1]
            if h:
                h(op, body)


class Gamma:
    def __init__(self):
        self.w = Wayland()
        self.manager = None
        self.outputs = {}       # the global's number -> its wl_output's id
        self.controls = {}      # the global's number -> {"id", "size", "failed"}
        self.reg = self.w.new("wl_registry", self.on_registry)
        self.w.send(1, 1, struct.pack("<I", self.reg))
        self.w.roundtrip()
        if self.manager is None:
            raise RuntimeError("the compositor does not offer zwlr_gamma_control_manager_v1")
        for name in list(self.outputs):
            self.control(name)
        self.w.roundtrip()

    def bind(self, name, iface, version, handler=None):
        i = self.w.new(iface, handler)
        self.w.send(self.reg, 0, struct.pack("<I", name) + Wayland.arg_string(iface) + struct.pack("<II", version, i))
        return i

    def on_registry(self, op, body):
        name = struct.unpack_from("<I", body)[0]
        if op == 1:             # global_remove: a monitor unplugged
            self.outputs.pop(name, None)
            self.controls.pop(name, None)
            return
        n = struct.unpack_from("<I", body, 4)[0]
        iface = body[8:8 + n - 1].decode()
        version = struct.unpack_from("<I", body, 8 + ((n + 3) & ~3))[0]
        if iface == "zwlr_gamma_control_manager_v1":
            self.manager = self.bind(name, iface, 1)
        elif iface == "wl_output":
            self.outputs[name] = self.bind(name, iface, min(version, 3))
            if self.manager is not None:
                self.control(name)

    def control(self, name):
        c = {"size": 0, "failed": False}
        c["id"] = self.w.new("zwlr_gamma_control_v1", lambda op, body: self.on_control(c, op, body))
        self.w.send(self.manager, 0, struct.pack("<II", c["id"], self.outputs[name]))
        self.controls[name] = c

    @staticmethod
    def on_control(c, op, body):
        if op == 0:             # gamma_size
            c["size"] = struct.unpack_from("<I", body)[0]
        else:                   # failed: another program holds it
            c["failed"] = True

    def ok(self):
        return any(c["size"] > 0 and not c["failed"] for c in self.controls.values())

    def set(self, r, g, b):
        for c in self.controls.values():
            n = c["size"]
            if n < 2 or c["failed"]:
                continue
            ramp = bytearray()
            for k in (r, g, b):
                ramp += struct.pack("<%dH" % n, *(min(65535, int(65535 * k * i / (n - 1) + 0.5)) for i in range(n)))
            fd = os.memfd_create("flamingo-gamma")
            try:
                os.write(fd, ramp)
                os.lseek(fd, 0, os.SEEK_SET)
                self.w.send(c["id"], 0, b"", fds=(fd,))
            finally:
                os.close(fd)


def run():
    # (the shell's logic starting again starts this again while the last one
    # is still ending, and holding the gamma: wait for it, up to 5 s)
    for tries in range(10):
        try:
            g = Gamma()
        except (OSError, RuntimeError, ConnectionError) as e:
            print("failed", e, flush=True)
            return 1
        if g.ok():
            break
        if tries < 9:
            g.w.s.close()
            time.sleep(0.5)
    print("ok" if g.ok() else "failed", flush=True)
    now = target = (1.0, 1.0, 1.0)
    start, frm = 0.0, now
    stdin = sys.stdin.fileno()
    pending = b""
    while True:
        fading = now != target
        timeout = STEP if fading else None
        ready, _, _ = select.select([stdin, g.w.s], [], [], timeout)
        if g.w.s in ready:
            g.w.dispatch()          # (a monitor plugged in: its control, its size)
        if stdin in ready:
            data = os.read(stdin, 4096)
            if not data:
                return 0
            pending += data
            while b"\n" in pending:
                line, pending = pending.split(b"\n", 1)
                try:
                    v = tuple(max(0.0, min(1.0, float(x))) for x in line.split()[:3])
                except ValueError:
                    continue
                if len(v) == 3 and v != target:
                    target, frm, start = v, now, time.monotonic()
        if now != target:
            t = min(1.0, (time.monotonic() - start) / FADE)
            e = 1 - (1 - t) * (1 - t)          # (ease out, as the shell's springs)
            now = target if t >= 1 else tuple(a + (b - a) * e for a, b in zip(frm, target))
            g.set(*now)


if __name__ == "__main__":
    if sys.argv[1:] == ["run"]:
        sys.exit(run())
    print(__doc__, file=sys.stderr)
    sys.exit(2)
