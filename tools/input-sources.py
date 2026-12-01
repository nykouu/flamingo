#!/usr/bin/env python3
"""The top bar's keyboard indicator (gnome-shell js/ui/status/keyboard.js
InputSourceIndicator): the input sources pleamar-wm started with, and which
one is in use.

  input-sources.py list     COUNT, then INDEX, then SHORT<tab>NAME per source
  input-sources.py set N    remember that source N is in use

The sources are the `keyboard` line of session.conf (pleamar-wm reads it when
the session starts). pleamar-wm does not say which XKB group is locked, so
the shell counts Super+Space (grp:win_space_toggle, which it also hears): the
count is kept in $XDG_RUNTIME_DIR for this compositor (its start time), so a
reload of the shell keeps it and a new session starts again at the first."""
import os, sys, subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
RUN = os.environ.get("XDG_RUNTIME_DIR") or "/tmp"
STATE = os.path.join(RUN, "flamingo-input-source")

def compositor():
    # the pleamar-wm this runs under (the nearest one up the process tree; the
    # oldest one if none is): its pid and start time
    def stat(pid):
        with open(f"/proc/{pid}/stat") as f:
            rest = f.read().rsplit(")", 1)[1].split()
        return int(rest[1]), int(rest[19])          # ppid, start time
    def comm(pid):
        with open(f"/proc/{pid}/comm") as f:
            return f.read().strip()
    pid = os.getpid()
    try:
        while pid > 1:
            if comm(pid) == "pleamar-wm":
                return f"{pid}:{stat(pid)[1]}"
            pid = stat(pid)[0]
    except (OSError, ValueError, IndexError):
        pass
    best = None
    for p in os.listdir("/proc"):
        if not p.isdigit():
            continue
        try:
            if comm(p) != "pleamar-wm":
                continue
            start = stat(p)[1]
        except (OSError, ValueError, IndexError):
            continue
        if best is None or start < best[1]:
            best = (p, start)
    return f"{best[0]}:{best[1]}" if best else "none"

def sources():
    conf = {}
    try:
        out = subprocess.run([sys.executable, os.path.join(HERE, "session-conf.py"), "get"],
                             capture_output=True, text=True).stdout
        for line in out.splitlines():
            k, _, v = line.partition("=")
            conf[k] = v
    except OSError:
        pass
    ls = [l for l in (conf.get("keyboard.layout") or "").split(",")]
    if ls == [""]:
        ls = ["us"]
    vs = (conf.get("keyboard.variant") or "").split(",")
    vs += [""] * (len(ls) - len(vs))
    xkb = os.path.join(HERE, "xkb-layouts.py")
    shorts = subprocess.run([sys.executable, xkb, "short", ",".join(ls), ",".join(vs)], capture_output=True, text=True).stdout.splitlines()
    names = subprocess.run([sys.executable, xkb, "name", ",".join(ls), ",".join(vs)], capture_output=True, text=True).stdout.splitlines()
    return [((shorts[i] if i < len(shorts) else ls[i]), (names[i] if i < len(names) else ls[i])) for i in range(len(ls))]

def current():
    try:
        with open(STATE) as f:
            key, idx = f.read().split()
        if key == compositor():
            return int(idx)
    except (OSError, ValueError):
        pass
    return 0

if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "list":
        src = sources()
        print(len(src))
        print(min(current(), max(len(src) - 1, 0)))
        for s, n in src:
            print(f"{s}\t{n}")
    elif len(a) == 2 and a[0] == "set":
        with open(STATE, "w") as f:
            f.write(f"{compositor()} {int(a[1])}\n")
    else:
        print(__doc__, file=sys.stderr)
        sys.exit(2)
