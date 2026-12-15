#!/usr/bin/env python3
"""Flamingo Lite: writes lite-taskbar.plm from lite.plm.

A layer surface's edge and the room it keeps are fixed numbers in a scene,
and the Taskbar layout's bar is on the bottom or top edge, as thick as
Advanced Layout Settings say, and keeps no room while it hides (Autohide).
So Lite has two entry files that differ in those lines; this makes the
second from the first and from settings.conf (panel_position, panel_size,
panel_autohide), after editing lite.plm and each time Lite starts
(tools/flamingo-lite.sh); logic/litemain.luau starts Lite again when those
settings change.

A surface that is closed (`open:` false) still keeps its room on KWin
(2026-12-14: eighteen strips, one per edge and thickness, kept them all),
so there is one strip, of the room in use.

  lite-entry.py            writes it if it would change; prints the file's path
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
SRC, DST = os.path.join(HERE, "lite.plm"), os.path.join(HERE, "lite-taskbar.plm")
OLD = """    surface lres {
        size: full, 32; anchor: top; reserve: 32; level: background; screens: each max 1
"""
WOLD = "anchor: top; margin: if(screen.index == 0, -32, 0), 0, 0, 0;"
FOLD = ("    fact lite.rpos = 0\n", "    fact lite.rsize = 48\n", "    fact lite.rah = 0\n")


def settings():
    try:
        out = subprocess.run([sys.executable, os.path.join(HERE, "tools", "flamingo-conf.py"), "get-all"],
                             capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.SubprocessError):
        out = ""
    c = dict(line.split("=", 1) for line in out.splitlines() if "=" in line)
    top = c.get("panel_position") == "top"
    try:
        size = max(32, min(96, int(float(c.get("panel_size", "48")))))
    except ValueError:
        size = 48
    ah = {"always": 1, "dodge": 2}.get(c.get("panel_autohide", ""), 0)
    return top, size, ah


def main():
    s = open(SRC).read()
    if s.count(OLD) != 1 or s.count(WOLD) < 1 or any(s.count(f) != 1 for f in FOLD):
        sys.exit("lite-entry: lite.plm's surface lines are not as expected (lres; %s; lite.r*)" % WOLD)
    top, size, ah = settings()
    room = 0 if ah else size
    edge = "top" if top else "bottom"
    new = ("    surface lres {\n        size: full, %d; anchor: %s; reserve: %d; level: background; screens: each max 1\n"
           % (max(room, 1), edge, room))
    if top:
        wnew = "anchor: top; margin: if(screen.index == 0, -%d, 0), 0, 0, 0;" % room
    else:
        wnew = "anchor: top; margin: 0, 0, if(screen.index == 0, -%d, 0), 0;" % room
    s = s.replace(OLD, new).replace(WOLD, wnew)
    s = (s.replace(FOLD[0], "    fact lite.rpos = %d\n" % (1 if top else 0))
          .replace(FOLD[1], "    fact lite.rsize = %d\n" % size)
          .replace(FOLD[2], "    fact lite.rah = %d\n" % ah))
    out = ("// WRITTEN BY tools/lite-entry.py FROM lite.plm AND settings.conf (the\n"
           "// Taskbar layout's edge and room): edit lite.plm, not this file.\n" + s)
    try:
        same = open(DST).read() == out
    except OSError:
        same = False
    if not same:
        with open(DST + ".tmp", "w") as f:
            f.write(out)
        os.replace(DST + ".tmp", DST)
    print(DST)


if __name__ == "__main__":
    main()
