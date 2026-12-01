#!/usr/bin/env python3
"""Flamingo Settings › Displays: the monitors, over wlr-output-management
(zwlr_output_manager_v1, which pleamar-wm offers: what wlr-randr and kanshi
use). A small Wayland client of its own, speaking the wire protocol, since
no Wayland bindings are installed.

  displays.py list              JSON: [{name, description, make, model, serial, enabled, x, y,
                                transform, scale, mode, modes: [{w, h, hz, preferred}], vrr,
                                vrr_capable, phys_w, phys_h}] (mode: the current one's index)
  displays.py test JSON         is that configuration possible? (exit 0 / 1)
  displays.py apply JSON        applies it; the one before is kept for `revert`.
                                JSON: [{name, enabled, mode (index), x, y, transform, scale, vrr}]
  displays.py revert            back to the configuration before the last apply
  displays.py persist           the current configuration into session.conf's `monitor` lines
                                (pleamar-wm reads them at login); only those lines change

transform: wl_output's (0 normal, 1 90, 2 180, 3 270, 4-7 flipped).
FLAMINGO_DISPLAYS_FAKE=FILE answers `list` from a file (for testing a layout
of several monitors on a machine that has one).
"""
import json
import os
import re
import socket
import struct
import sys

HOME = os.path.expanduser("~")
CACHE = os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.join(HOME, ".cache"), "flamingo-settings")
PREV = os.path.join(CACHE, "displays-before.json")
CONF = os.environ.get("PLEAMAR_WM_CONFIG") or os.path.join(HOME, ".config", "pleamar", "session.conf")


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

    def send(self, obj, op, payload=b""):
        self.s.sendall(struct.pack("<II", obj, ((8 + len(payload)) << 16) | op) + payload)

    def roundtrip(self):
        cb = self.new("wl_callback")
        self.send(1, 0, struct.pack("<I", cb))     # wl_display.sync
        done = [False]
        self.objs[cb] = ("wl_callback", lambda op, data: done.__setitem__(0, True))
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
                msg = Reader(body[8:]).string()
                raise RuntimeError("Wayland error on object %d (%s), code %d: %s" % (oid, self.objs.get(oid, ("?",))[0], code, msg))
            if obj == 1:
                continue
            h = self.objs.get(obj, (None, None))[1]
            if h:
                h(op, body)


class Reader:
    def __init__(self, b):
        self.b, self.p = b, 0

    def u(self):
        v = struct.unpack_from("<I", self.b, self.p)[0]
        self.p += 4
        return v

    def i(self):
        v = struct.unpack_from("<i", self.b, self.p)[0]
        self.p += 4
        return v

    def fixed(self):
        return self.i() / 256.0

    def string(self):
        n = self.u()
        s = self.b[self.p:self.p + max(n - 1, 0)].decode(errors="replace")
        self.p += n + ((4 - n % 4) % 4)
        return s


class Outputs:
    """The manager's heads and modes, as its events describe them."""

    def __init__(self):
        self.w = Wayland()
        self.heads = {}         # head id -> dict
        self.modes = {}         # mode id -> dict
        self.serial = 0
        self.ver = 0
        reg = self.w.new("wl_registry", self.on_global)
        self.globals = {}
        self.w.send(1, 1, struct.pack("<I", reg))   # wl_display.get_registry
        self.reg = reg
        self.w.roundtrip()
        if "zwlr_output_manager_v1" not in self.globals:
            raise SystemExit("this compositor does not let programs change its monitors (no zwlr_output_manager_v1)")
        gname, gver = self.globals["zwlr_output_manager_v1"]
        self.ver = min(gver, 4)
        self.mgr = self.w.new("zwlr_output_manager_v1", self.on_manager)
        self.done = False
        self.w.send(reg, 0, struct.pack("<I", gname) + Wayland.arg_string("zwlr_output_manager_v1") + struct.pack("<II", self.ver, self.mgr))
        while not self.done:
            self.w.dispatch()
        self.w.roundtrip()

    def on_global(self, op, body):
        if op == 0:
            r = Reader(body)
            name = r.u()
            iface = r.string()
            ver = r.u()
            self.globals[iface] = (name, ver)

    def on_manager(self, op, body):
        r = Reader(body)
        if op == 0:
            hid = r.u()
            self.heads[hid] = {"id": hid, "name": "", "description": "", "make": "", "model": "", "serial": "",
                               "enabled": False, "x": 0, "y": 0, "transform": 0, "scale": 1.0, "mode_id": None,
                               "mode_ids": [], "vrr": False, "vrr_capable": False, "phys_w": 0, "phys_h": 0, "gone": False}
            self.w.objs[hid] = ("zwlr_output_head_v1", lambda o, b, h=hid: self.on_head(h, o, b))
        elif op == 1:
            self.serial = r.u()
            self.done = True

    def on_head(self, hid, op, body):
        h = self.heads[hid]
        r = Reader(body)
        if op == 0:
            h["name"] = r.string()
        elif op == 1:
            h["description"] = r.string()
        elif op == 2:
            h["phys_w"], h["phys_h"] = r.i(), r.i()
        elif op == 3:
            mid = r.u()
            self.modes[mid] = {"id": mid, "w": 0, "h": 0, "mhz": 0, "preferred": False}
            h["mode_ids"].append(mid)
            self.w.objs[mid] = ("zwlr_output_mode_v1", lambda o, b, m=mid: self.on_mode(m, o, b))
        elif op == 4:
            h["enabled"] = r.i() != 0
        elif op == 5:
            h["mode_id"] = r.u()
        elif op == 6:
            h["x"], h["y"] = r.i(), r.i()
        elif op == 7:
            h["transform"] = r.i()
        elif op == 8:
            h["scale"] = r.fixed()
        elif op == 9:
            h["gone"] = True
        elif op == 10:
            h["make"] = r.string()
        elif op == 11:
            h["model"] = r.string()
        elif op == 12:
            h["serial"] = r.string()
        elif op == 13:
            h["vrr"] = r.u() == 1
            h["vrr_capable"] = True

    def on_mode(self, mid, op, body):
        m = self.modes[mid]
        r = Reader(body)
        if op == 0:
            m["w"], m["h"] = r.i(), r.i()
        elif op == 1:
            m["mhz"] = r.i()
        elif op == 2:
            m["preferred"] = True

    def describe(self):
        out = []
        for h in self.heads.values():
            if h["gone"]:
                continue
            modes = [self.modes[m] for m in h["mode_ids"] if m in self.modes]
            cur = -1
            for k, m in enumerate(modes):
                if m["id"] == h["mode_id"]:
                    cur = k
            out.append({"name": h["name"], "description": h["description"], "make": h["make"], "model": h["model"],
                        "serial": h["serial"], "enabled": h["enabled"], "x": h["x"], "y": h["y"], "transform": h["transform"],
                        "scale": round(h["scale"], 4), "mode": cur, "vrr": h["vrr"], "vrr_capable": h["vrr_capable"],
                        "phys_w": h["phys_w"], "phys_h": h["phys_h"],
                        "modes": [{"w": m["w"], "h": m["h"], "hz": round(m["mhz"] / 1000.0, 3), "preferred": m["preferred"]} for m in modes]})
        out.sort(key=lambda d: (not d["name"].startswith(("eDP", "LVDS", "DSI")), d["x"], d["name"]))
        return out

    def configure(self, wanted, test=False):
        """wanted: [{name, enabled, mode, x, y, transform, scale, vrr}] → True / False"""
        by_name = {h["name"]: (hid, h) for hid, h in self.heads.items() if not h["gone"]}
        result = [None]
        cfg = self.w.new("zwlr_output_configuration_v1",
                         lambda op, b: result.__setitem__(0, {0: "succeeded", 1: "failed", 2: "cancelled"}.get(op)))
        self.w.send(self.mgr, 0, struct.pack("<II", cfg, self.serial))
        for want in wanted:
            if want["name"] not in by_name:
                continue
            hid, h = by_name[want["name"]]
            if not want.get("enabled", True):
                self.w.send(cfg, 1, struct.pack("<I", hid))
                continue
            ch = self.w.new("zwlr_output_configuration_head_v1")
            self.w.send(cfg, 0, struct.pack("<II", ch, hid))
            k = want.get("mode")
            if k is not None and 0 <= k < len(h["mode_ids"]):
                self.w.send(ch, 0, struct.pack("<I", h["mode_ids"][k]))
            self.w.send(ch, 2, struct.pack("<ii", int(want.get("x", 0)), int(want.get("y", 0))))
            self.w.send(ch, 3, struct.pack("<i", int(want.get("transform", 0))))
            self.w.send(ch, 4, struct.pack("<i", int(round(float(want.get("scale", 1.0)) * 256))))
            if self.ver >= 4 and h["vrr_capable"] and "vrr" in want:
                self.w.send(ch, 5, struct.pack("<I", 1 if want["vrr"] else 0))
        self.w.send(cfg, 3 if test else 2)
        while result[0] is None:
            self.w.dispatch()
        self.w.send(cfg, 4)
        return result[0]


def fake():
    p = os.environ.get("FLAMINGO_DISPLAYS_FAKE")
    if p and os.path.isfile(p):
        return json.load(open(p))
    return None


def current():
    f = fake()
    if f is not None:
        return f
    return Outputs().describe()


def as_wanted(desc):
    return [{"name": d["name"], "enabled": d["enabled"], "mode": d["mode"], "x": d["x"], "y": d["y"],
             "transform": d["transform"], "scale": d["scale"], "vrr": d.get("vrr", False)} for d in desc]


# ---- session.conf's monitor lines
TRANSFORM_WORD = {1: "90", 2: "180", 3: "270"}


def monitor_line(d):
    if not d["enabled"]:
        return "monitor %s off" % d["name"]
    m = d["modes"][d["mode"]] if 0 <= d["mode"] < len(d["modes"]) else None
    parts = ["monitor", d["name"]]
    if m:
        hz = m["hz"]
        parts.append("%dx%d@%s" % (m["w"], m["h"], ("%g" % round(hz, 3))))
    else:
        parts.append("preferred")
    parts += ["at", "%d,%d" % (d["x"], d["y"])]
    if abs(d["scale"] - 1.0) > 1e-3:
        parts += ["scale", "%g" % round(d["scale"], 4)]
    if d["transform"] in TRANSFORM_WORD:
        parts += ["transform", TRANSFORM_WORD[d["transform"]]]
    if d.get("vrr"):
        parts.append("vrr")
    return " ".join(parts)


def persist(desc):
    try:
        lines = open(CONF).read().splitlines()
    except OSError:
        lines = []
    names = {d["name"] for d in desc}
    out, placed = [], False
    new = [monitor_line(d) for d in desc]
    for l in lines:
        m = re.match(r"\s*monitor\s+(\S+)", l)
        if m and m.group(1) in names:
            if not placed:
                out += new
                placed = True
            continue
        out.append(l)
    if not placed:
        out += new
    tmp = CONF + ".flamingo.tmp"
    with open(tmp, "w") as f:
        f.write("\n".join(out) + "\n")
    os.replace(tmp, CONF)


def main(a):
    if not a:
        print(__doc__, file=sys.stderr)
        return 2
    c = a[0]
    try:
        if c == "list":
            print(json.dumps(current()))
        elif c in ("test", "apply"):
            wanted = json.loads(a[1])
            if fake() is not None:
                print("succeeded")
                return 0
            o = Outputs()
            if c == "apply":
                os.makedirs(CACHE, exist_ok=True)
                with open(PREV, "w") as f:
                    json.dump(as_wanted(o.describe()), f)
            r = o.configure(wanted, test=(c == "test"))
            print(r)
            return 0 if r == "succeeded" else 1
        elif c == "revert":
            if not os.path.isfile(PREV):
                return 1
            wanted = json.load(open(PREV))
            r = Outputs().configure(wanted)
            print(r)
            return 0 if r == "succeeded" else 1
        elif c == "persist":
            persist(current())
        else:
            print(__doc__, file=sys.stderr)
            return 2
    except (OSError, RuntimeError, ConnectionError) as e:
        print(str(e), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
