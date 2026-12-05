#!/usr/bin/env python3
"""Flamingo's own settings: the ones GNOME keeps in gnome-settings-daemon's
schemas, which are not installed here (Automatic Suspend, the power button).

  python3 flamingo-conf.py get-all          every key=value, one a line
  python3 flamingo-conf.py set KEY VALUE    change one (keys: letters, digits, _ .)

The file is ~/.config/flamingo/settings.conf, `key=value` lines. Settings
writes it and tells the running shell (`say wm`); the shell reads it when it
starts (logic/prefs.luau).
"""
import fcntl
import os
import re
import sys
import tempfile

HOME = os.path.expanduser("~")
DIR = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.join(HOME, ".config"), "flamingo")
PATH = os.path.join(DIR, "settings.conf")
KEY = re.compile(r"^[A-Za-z0-9_.]+$")


def read():
    out = {}
    try:
        with open(PATH) as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                out[k.strip()] = v.strip()
    except OSError:
        pass
    return out


def main(argv):
    if len(argv) >= 2 and argv[1] == "get-all":
        for k, v in sorted(read().items()):
            print(f"{k}={v}")
        return 0
    if len(argv) == 4 and argv[1] == "set" and KEY.match(argv[2]) and "\n" not in argv[3]:
        os.makedirs(DIR, exist_ok=True)
        # one writer at a time: two settings changed together are two of
        # these running at once, and each writes the whole file (without the
        # lock the second could write back what it read before the first)
        with open(os.path.join(os.environ.get("XDG_RUNTIME_DIR") or DIR, "flamingo-settings.lock"), "w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            conf = read()
            conf[argv[2]] = argv[3]
            fd, tmp = tempfile.mkstemp(dir=DIR)
            with os.fdopen(fd, "w") as f:
                f.write("# Flamingo's settings (Settings writes this file)\n")
                for k, v in sorted(conf.items()):
                    f.write(f"{k}={v}\n")
            os.replace(tmp, PATH)
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
