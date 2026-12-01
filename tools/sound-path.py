#!/usr/bin/env python3
"""Flamingo: the file of a sound, by its name, from the sound theme in use
(org.gnome.desktop.sound theme-name), as the freedesktop sound theme
specification finds it: the theme's directories, what it inherits, then
"freedesktop". Prints the path, or nothing (also when the theme disables
that sound with a NAME.disabled file, or event-sounds is off).

  python3 sound-path.py NAME
"""
import configparser
import os
import subprocess
import sys

HOME = os.path.expanduser("~")
DATA = [os.environ.get("XDG_DATA_HOME") or os.path.join(HOME, ".local/share")] + \
       (os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":")
BASES = [os.path.join(d, "sounds") for d in DATA]
EXTS = (".disabled", ".oga", ".ogg", ".wav")


def gsetting(key):
    try:
        return subprocess.run(["gsettings", "get", "org.gnome.desktop.sound", key],
                              capture_output=True, text=True, timeout=3).stdout.strip().strip("'")
    except Exception:
        return ""


def index(theme):
    for b in BASES:
        p = os.path.join(b, theme, "index.theme")
        if os.path.isfile(p):
            cp = configparser.ConfigParser(interpolation=None, strict=False)
            try:
                cp.read(p)
            except Exception:
                return [], []
            dirs = [d.strip() for d in cp.get("Sound Theme", "Directories", fallback="").split(",") if d.strip()]
            inh = [d.strip() for d in cp.get("Sound Theme", "Inherits", fallback="").split(",") if d.strip()]
            return dirs, inh
    return [], []


def find(name, theme, seen):
    if theme in seen:
        return None
    seen.add(theme)
    dirs, inherits = index(theme)
    for b in BASES:
        for d in dirs or ["stereo"]:
            for ext in EXTS:
                p = os.path.join(b, theme, d, name + ext)
                if os.path.isfile(p):
                    return "" if ext == ".disabled" else p
    for t in inherits:
        r = find(name, t, seen)
        if r is not None:
            return r
    return None


def main(argv):
    if len(argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    if gsetting("event-sounds") == "false":
        return 0
    seen = set()
    r = find(argv[1], gsetting("theme-name") or "freedesktop", seen)
    if r is None:
        r = find(argv[1], "freedesktop", seen)
    print(r or "")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
