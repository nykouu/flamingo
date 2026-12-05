#!/usr/bin/env python3
"""Flamingo: the laptop's hotkeys that are not on a keyboard.

On many laptops the brightness keys are not keys of the keyboard: the
firmware sends them through the ACPI video device ("Video Bus") or the
vendor's WMI driver ("Asus WMI hotkeys", "ThinkPad Extra Buttons", "Dell WMI
hotkeys"...). gnome-settings-daemon hears them because mutter reads every
input device logind hands it; pleamar-wm only opens keyboards and pointers,
so these never reach keys.conf. This reads them itself and tells the shell
what keys.conf would have: `emit bri_up` / `emit bri_down`.

Only devices that send keys and are neither a keyboard nor a pointer
(udev's ID_INPUT_KEY without ID_INPUT_KEYBOARD / ID_INPUT_MOUSE) are read,
so no typing goes through here. They are root's (group input); the udev
rule in tools/70-flamingo-hotkeys.rules gives the seat's user access to
them (docs/deploy.md). Without it this waits and looks again every 10 s.

  python3 hotkeys.py        starts in the background (once per session) and exits
  python3 hotkeys.py --fg   runs in the foreground, saying what it hears
"""
import glob
import os
import select
import struct
import subprocess
import sys
import time

KEYS = {224: "bri_down", 225: "bri_up"}       # KEY_BRIGHTNESSDOWN, KEY_BRIGHTNESSUP
EV_KEY = 1
EVENT = struct.Struct("llHHi")                  # struct input_event (64-bit)
RUN = os.environ.get("XDG_RUNTIME_DIR") or "/tmp"
DISPLAY = os.environ.get("WAYLAND_DISPLAY") or "wayland-0"
# one per session (a test session beside the real one has its own display)
PIDFILE = os.path.join(RUN, "flamingo-hotkeys-%s.pid" % DISPLAY.replace("/", "_"))


def session_socket():
    sock = DISPLAY if DISPLAY.startswith("/") else os.path.join(RUN, DISPLAY)
    try:
        st = os.stat(sock)
        return (st.st_ino, st.st_ctime_ns)
    except OSError:
        return None


# (the socket this was started with: a later session takes the same name,
# pleamar-1 again after logging in again, and the old one stayed for good)
SESSION = session_socket()


def session_gone():
    return SESSION is None or session_socket() != SESSION
FG = "--fg" in sys.argv


def say(*a):
    if FG:
        print(*a, flush=True)


def udev(name):
    """ID_INPUT_* of /dev/input/NAME, from udev's database."""
    props = {}
    try:
        dev = os.stat("/dev/input/" + name).st_rdev
        path = "/run/udev/data/c%d:%d" % (os.major(dev), os.minor(dev))
        for line in open(path):
            if line.startswith("E:") and "=" in line:
                k, v = line[2:].strip().split("=", 1)
                props[k] = v
    except OSError:
        pass
    return props


def sends(name, codes):
    """Whether the device's key bitmap has any of the codes."""
    try:
        words = open("/sys/class/input/%s/device/capabilities/key" % name).read().split()
    except OSError:
        return False
    bits = 0
    for w in words:                              # most significant word first
        bits = (bits << 64) | int(w, 16)
    return any(bits >> c & 1 for c in codes)


def candidates():
    out = []
    for p in sorted(glob.glob("/dev/input/event*")):
        name = os.path.basename(p)
        u = udev(name)
        if u.get("ID_INPUT_KEY") != "1" or u.get("ID_INPUT_KEYBOARD") == "1" or u.get("ID_INPUT_MOUSE") == "1":
            continue
        if sends(name, KEYS):
            out.append(p)
    return out


def emit(action):
    say("->", action)
    env = dict(os.environ)
    # the session's scenes listen in $XDG_RUNTIME_DIR/pleamar-<display>; a
    # program pleamar-wm starts is not always told (pleamar --say looks in
    # $XDG_RUNTIME_DIR/pleamar otherwise)
    if not env.get("PLEAMAR_SOCKETS"):
        env["PLEAMAR_SOCKETS"] = os.path.join(RUN, "pleamar-" + DISPLAY)
    try:
        subprocess.run(["pleamar", "--say", "wm", "emit " + action], timeout=5, env=env,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception as e:
        say("say failed:", e)


def main():
    open_fds = {}
    last_scan = 0
    while True:
        if session_gone():
            say("the session is gone")
            return
        now = time.monotonic()
        if now - last_scan > 10:
            last_scan = now
            for p in candidates():
                if p in open_fds.values():
                    continue
                try:
                    fd = os.open(p, os.O_RDONLY | os.O_NONBLOCK)
                    open_fds[fd] = p
                    say("reading", p)
                except OSError as e:
                    say("cannot read", p, e)
        if not open_fds:
            time.sleep(10)
            continue
        ready, _, _ = select.select(list(open_fds), [], [], 10)
        for fd in ready:
            try:
                data = os.read(fd, EVENT.size * 64)
            except OSError:
                say("lost", open_fds[fd])
                os.close(fd)
                del open_fds[fd]
                continue
            for off in range(0, len(data) - EVENT.size + 1, EVENT.size):
                _s, _us, typ, code, value = EVENT.unpack_from(data, off)
                if typ == EV_KEY and code in KEYS and value in (1, 2):
                    emit(KEYS[code])


def running():
    """Whether one is already running for this very session (the file holds
    its pid and the session's socket: one left by a session before this one
    does not count, and leaves by itself)."""
    try:
        f = open(PIDFILE).read().split()
        pid = int(f[0])
        os.kill(pid, 0)
        if open("/proc/%d/cmdline" % pid, "rb").read().find(b"hotkeys.py") < 0:
            return False
        return SESSION is not None and f[1:] == [str(v) for v in SESSION]
    except (OSError, ValueError, IndexError):
        return False


if __name__ == "__main__":
    if FG:
        main()
    if running():
        sys.exit(0)
    if os.fork() > 0:
        sys.exit(0)
    os.setsid()
    if os.fork() > 0:
        os._exit(0)
    devnull = os.open(os.devnull, os.O_RDWR)
    for f in (0, 1, 2):
        os.dup2(devnull, f)
    with open(PIDFILE, "w") as f:
        f.write(" ".join([str(os.getpid())] + [str(v) for v in (SESSION or ())]))
    main()
