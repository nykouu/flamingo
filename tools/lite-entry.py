#!/usr/bin/env python3
"""Flamingo Lite: writes lite-taskbar.plm from lite.plm.

A layer surface's edge and the room it keeps are fixed numbers in a scene,
and the Taskbar layout's bar is at the bottom, 48 px, where the others' is
at the top, 32. So Lite has two entry files that differ in that one line;
this makes the second from the first (after editing lite.plm; tools/
flamingo-lite.sh runs it too when lite.plm is the newer).

  lite-entry.py            writes it if it would change; prints the file's path
"""
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
SRC, DST = os.path.join(HERE, "lite.plm"), os.path.join(HERE, "lite-taskbar.plm")
OLD, NEW = "anchor: top; reserve: 32;", "anchor: bottom; reserve: 48;"
# (the wallpaper's and the OSDs' surfaces take the bar's room back: lite.plm
# lwall, losd; each of them)
WOLD, WNEW = "anchor: top; margin: -32, 0, 0, 0;", "anchor: top; margin: 0, 0, -48, 0;"


def main():
    s = open(SRC).read()
    if s.count(OLD) != 1 or s.count(WOLD) < 1:
        sys.exit("lite-entry: lite.plm's surface lines are not as expected (%s; %s)" % (OLD, WOLD))
    out = ("// WRITTEN BY tools/lite-entry.py FROM lite.plm (the Taskbar layout's edge\n"
           "// and room): edit lite.plm, not this file.\n" + s.replace(OLD, NEW).replace(WOLD, WNEW))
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
