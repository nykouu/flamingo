#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Flamingo: Settings › Appearance › Background › Select Random on Login.

Once a login (a mark in $XDG_RUNTIME_DIR, which logging out empties: the
shell started again does not choose again), with the option on
(settings.conf wall_random=1), one of the wallpapers Settings lists — the
pictures added with Add Picture… (~/.local/share/backgrounds), then every
XDG data folder's backgrounds/ and wallpapers/, without the ones taken off
the list (~/.config/flamingo/hidden-wallpapers), the first 48, as
settings/appearance.luau lists them — other than the one in use becomes
GNOME's background (picture-uri and picture-uri-dark).

  random-wall.py login    does it (prints the path chosen, or nothing)
"""
import os
import random
import subprocess
import sys

HOME = os.path.expanduser("~")
CONF = os.environ.get("XDG_CONFIG_HOME") or os.path.join(HOME, ".config")
DATA = os.environ.get("XDG_DATA_HOME") or os.path.join(HOME, ".local", "share")
HERE = os.path.dirname(os.path.realpath(__file__))
EXTS = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".apng", ".mp4", ".webm", ".mkv", ".mov", ".m4v")


def on():
    r = subprocess.run([sys.executable, os.path.join(HERE, "flamingo-conf.py"), "get-all"], capture_output=True, text=True)
    return any(l.strip() == "wall_random=1" for l in r.stdout.splitlines())


def walk(d):
    out = []
    base = d.rstrip("/").count("/")
    for root, dirs, files in os.walk(d):
        if root.count("/") - base >= 2:
            dirs[:] = []
        for f in files:
            if f.lower().endswith(EXTS):
                out.append(os.path.join(root, f))
    return sorted(out)


def listing():
    dirs, seen = [os.path.join(DATA, "wallpapers")], set()
    for d in (os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":") + ["/usr/share"]:
        if d:
            dirs += [os.path.join(d, "backgrounds"), os.path.join(d, "wallpapers")]
    try:
        hidden = set(open(os.path.join(CONF, "flamingo", "hidden-wallpapers")).read().split("\n"))
    except OSError:
        hidden = set()
    walls = walk(os.path.join(DATA, "backgrounds"))[:48]
    system = []
    for d in dirs:
        if d not in seen and os.path.isdir(d):
            seen.add(d)
            system += walk(d)
    for p in sorted(set(system)):
        if len(walls) >= 48:
            break
        if p not in hidden and p not in walls:
            walls.append(p)
    return walls


def main(a):
    if not a or a[0] != "login":
        sys.exit(__doc__)
    mark = os.path.join(os.environ.get("XDG_RUNTIME_DIR") or "/tmp", "flamingo-random-wall")
    if os.path.exists(mark) or not on():
        return
    open(mark, "w").close()
    cur = subprocess.run(["gsettings", "get", "org.gnome.desktop.background", "picture-uri"],
                         capture_output=True, text=True).stdout.strip().strip("'").replace("file://", "")
    walls = [p for p in listing() if p != cur]
    if not walls:
        return
    p = random.choice(walls)
    for key in ("picture-uri", "picture-uri-dark"):
        subprocess.run(["gsettings", "set", "org.gnome.desktop.background", key, "file://" + p], capture_output=True)
    print(p)


if __name__ == "__main__":
    main(sys.argv[1:])
