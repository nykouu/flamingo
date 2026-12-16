#!/usr/bin/env python3
"""Flamingo Settings: read and change pleamar-wm's input lines in
~/.config/pleamar/session.conf (or $PLEAMAR_WM_CONFIG):

  keyboard  layout L  variant V  options O  repeat KEYS_A_SECOND  delay MS
  pointer   accel flat|adaptive  speed -1..1  natural on|off  tap on|off  dwt on|off
  touchpad  (the same as pointer)

  python3 session-conf.py get                  SECTION.KEY=VALUE, one a line
  python3 session-conf.py set SECTION KEY VAL  change one; VAL "" takes it out
  python3 session-conf.py dock                 the dock line's programs (pleamar-wm's
                                               pinned ones, its app ids), one line;
                                               exit 1 when there is no dock line
  python3 session-conf.py set-dock [ID...]     the dock line written (no ID: taken out):
                                               Flamingo Plasma and Lite pin and unpin
                                               in it too, so all editions share one list
  python3 session-conf.py add-dock ID          ID after the pins there (nothing if it is
                                               one of them): the installer, for an app
                                               of Flamingo's it has just installed

Only that section's line is touched (the last one, if there are several);
every other line, comments included, stays as it was. A section with nothing
left loses its line. pleamar-wm reads session.conf when the session starts.
"""
import fcntl
import os
import re
import sys
import tempfile

PATH = os.environ.get("PLEAMAR_WM_CONFIG") or os.path.expanduser("~/.config/pleamar/session.conf")
SECTIONS = {
    "keyboard": ["layout", "variant", "options", "repeat", "delay"],
    "pointer": ["accel", "speed", "natural", "tap", "dwt"],
    "touchpad": ["accel", "speed", "natural", "tap", "dwt"],
}
VALUE = re.compile(r"^[A-Za-z0-9_.,:+()-]*$")


def lines():
    try:
        with open(PATH) as f:
            return f.read().splitlines()
    except OSError:
        return []


def parse(line):
    words = line.split()
    out = {}
    i = 1
    while i + 1 < len(words):
        out[words[i]] = words[i + 1]
        i += 2
    return out


def find(ls, section):
    idx = None
    for n, line in enumerate(ls):
        w = line.split()
        if w and w[0] == section:
            idx = n
    return idx


def write(ls):
    d = os.path.dirname(PATH)
    fd, tmp = tempfile.mkstemp(dir=d)
    with os.fdopen(fd, "w") as f:
        f.write("\n".join(ls) + "\n")
    os.replace(tmp, PATH)


def locked():
    d = os.path.dirname(PATH)
    os.makedirs(d, exist_ok=True)
    lock = open(os.path.join(os.environ.get("XDG_RUNTIME_DIR") or d, "flamingo-session-conf.lock"), "w")
    fcntl.flock(lock, fcntl.LOCK_EX)
    return lock


def main(argv):
    if len(argv) == 2 and argv[1] == "dock":
        ls = lines()
        n = find(ls, "dock")
        if n is None:
            return 1
        print(" ".join(ls[n].split()[1:]))
        return 0
    if len(argv) >= 2 and argv[1] == "set-dock" and all(VALUE.match(a) and a for a in argv[2:]):
        with locked():
            ls = lines()
            n = find(ls, "dock")
            new = ("dock " + " ".join(argv[2:])) if len(argv) > 2 else None
            if n is not None:
                if new is None:
                    del ls[n]
                else:
                    ls[n] = new
            elif new is not None:
                ls.append(new)
            write(ls)
        return 0
    if len(argv) == 3 and argv[1] == "add-dock" and argv[2] and VALUE.match(argv[2]):
        with locked():
            ls = lines()
            n = find(ls, "dock")
            pins = ls[n].split()[1:] if n is not None else []
            if argv[2].lower() in (p.lower().removesuffix(".desktop") for p in pins):
                return 0
            new = "dock " + " ".join(pins + [argv[2]])
            if n is not None:
                ls[n] = new
            else:
                ls.append(new)
            write(ls)
        return 0
    if len(argv) == 2 and argv[1] == "get":
        ls = lines()
        for sec in SECTIONS:
            n = find(ls, sec)
            if n is not None:
                for k, v in parse(ls[n]).items():
                    print(f"{sec}.{k}={v}")
        return 0
    if len(argv) == 5 and argv[1] == "set" and argv[2] in SECTIONS and argv[3] in SECTIONS[argv[2]] and VALUE.match(argv[4]):
        sec, key, val = argv[2], argv[3], argv[4]
        d = os.path.dirname(PATH)
        os.makedirs(d, exist_ok=True)
        # one writer at a time (two keys changed together: see flamingo-conf.py)
        with open(os.path.join(os.environ.get("XDG_RUNTIME_DIR") or d, "flamingo-session-conf.lock"), "w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            ls = lines()
            n = find(ls, sec)
            cur = parse(ls[n]) if n is not None else {}
            if val == "":
                cur.pop(key, None)
            else:
                cur[key] = val
            new = (sec + "".join(f"  {k} {cur[k]}" for k in SECTIONS[sec] if k in cur)) if cur else None
            if n is not None:
                if new is None:
                    del ls[n]
                else:
                    ls[n] = new
            elif new is not None:
                ls.append(new)
            fd, tmp = tempfile.mkstemp(dir=d)
            with os.fdopen(fd, "w") as f:
                f.write("\n".join(ls) + "\n")
            os.replace(tmp, PATH)
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
