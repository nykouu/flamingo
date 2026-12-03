#!/usr/bin/env python3
"""Flamingo: waits until every mouse button is up, then says so.

pleamar 0.7.31 tells the window manager's scene when the left button comes
up, but not the right one, and the logic's `mouse.right` reads false there.
So a Super + right-button resize (parts/wm/windows.plm, wm.smode 2 and 3)
could not end when the button was let go. logic/rightup.luau runs this when
a resize starts; it reads the pointing devices (mice, touchpads, pointing
sticks; never a keyboard) and prints "up" once no button is held on any of
them, which may be at once if the button is already up by then.

Reading them needs tools/70-flamingo-pointer.rules (docs/deploy.md); without
it this prints "noaccess" and exits 2.

  python3 buttons.py      "up" (exit 0), "noaccess" (2), or nothing after 120 s (1)
"""
import fcntl
import glob
import os
import select
import struct
import sys
import time

EV_KEY = 1
EVENT = struct.Struct("llHHi")                   # struct input_event (64-bit)
BUTTONS = range(0x110, 0x118)                    # BTN_LEFT … BTN_TASK
KEY_MAX = 0x2ff
EVIOCGKEY = (2 << 30) | ((KEY_MAX // 8 + 1) << 16) | (ord("E") << 8) | 0x18   # _IOR('E', 0x18, len)


def udev(name):
    props = {}
    try:
        dev = os.stat("/dev/input/" + name).st_rdev
        for line in open("/run/udev/data/c%d:%d" % (os.major(dev), os.minor(dev))):
            if line.startswith("E:") and "=" in line:
                k, v = line[2:].strip().split("=", 1)
                props[k] = v
    except OSError:
        pass
    return props


def pointers():
    out = []
    for p in sorted(glob.glob("/dev/input/event*")):
        u = udev(os.path.basename(p))
        if u.get("ID_INPUT_KEYBOARD") == "1":
            continue
        if "1" in (u.get("ID_INPUT_MOUSE"), u.get("ID_INPUT_TOUCHPAD"), u.get("ID_INPUT_POINTINGSTICK")):
            out.append(p)
    return out


def held(fd):
    """The buttons down on that device now."""
    buf = bytearray(KEY_MAX // 8 + 1)
    try:
        fcntl.ioctl(fd, EVIOCGKEY, buf)
    except OSError:
        return set()
    return {c for c in BUTTONS if buf[c // 8] >> (c % 8) & 1}


def main():
    fds = []
    for p in pointers():
        try:
            fds.append(os.open(p, os.O_RDONLY | os.O_NONBLOCK))
        except OSError:
            pass
    if not fds:
        print("noaccess", flush=True)
        return 2
    down = {fd: held(fd) for fd in fds}
    end = time.monotonic() + 120
    while any(down.values()):
        left = end - time.monotonic()
        if left <= 0:
            return 1
        ready, _, _ = select.select(fds, [], [], left)
        for fd in ready:
            try:
                data = os.read(fd, EVENT.size * 64)
            except OSError:
                fds.remove(fd)
                down.pop(fd, None)
                continue
            for off in range(0, len(data) - EVENT.size + 1, EVENT.size):
                _s, _us, typ, code, value = EVENT.unpack_from(data, off)
                if typ == EV_KEY and code in BUTTONS:
                    if value:
                        down[fd].add(code)
                    else:
                        down[fd].discard(code)
    print("up", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
