#!/usr/bin/env python3
"""Flamingo Lite: writes the scenes it runs, from lite.plm.

A layer surface's edge, the room it keeps and its monitor are fixed in a
scene. The Taskbar layout's bar is on the bottom or top edge, as thick as
Advanced Layout Settings say, and keeps no room while it hides (Autohide);
and the bar is on the desktop's primary monitor, whichever number pleamar
gives it (tools/monitors.py: mon.main). So what runs is written from
lite.plm, settings.conf (panel_position, panel_size, panel_autohide) and the
monitors each time Lite starts (tools/flamingo-lite.sh): lite-run.plm, and
lite-taskbar.plm for the Taskbar layout. Neither is kept in git (they are
this machine's). logic/litemain.luau starts Lite again when those change.

A surface that is closed (`open:` false) still keeps its room on KWin
(2026-12-14: eighteen strips, one per edge and thickness, kept them all),
so there is one strip, of the room in use.

  lite-entry.py            writes them where they would change; prints their paths
"""
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
SRC = os.path.join(HERE, "lite.plm")
RUN, TASKBAR = os.path.join(HERE, "lite-run.plm"), os.path.join(HERE, "lite-taskbar.plm")
OLD = """    surface lres {
        size: full, 32; anchor: top; reserve: 32; level: background; screens: each max 1
"""
# the primary monitor: its number, and its name for the surfaces that are on it alone
MOLD = ("    let mon.main = 0\n", "    fact lite.rmain = 0\n", '    text lite.rname = ""\n')
FIRST = "screens: each max 1"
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


def before():
    """The primary monitor as lite-run.plm was last written; (0, "") with none."""
    try:
        s = open(RUN).read()
    except OSError:
        return 0, ""
    k, name = re.search(r"let mon\.main = ([0-3])\n", s), re.search(r'text lite\.rname = "([\w.-]*)"\n', s)
    return (int(k[1]), name[1]) if k and name else (0, "")


def monitors():
    """(the primary monitor's number, its name). When no desktop answers (run
    outside the session), the last one known: a running Lite reads the files
    again when they change, and its bar would go to the first monitor."""
    try:
        out = subprocess.run([sys.executable, os.path.join(HERE, "tools", "monitors.py")],
                             capture_output=True, text=True, timeout=5).stdout
        m = json.loads(out)
        k, name = int(m["main"]), str(m["names"][m["main"]])
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, IndexError, TypeError):
        return before()
    # (lite.plm has four copies; a name goes between quotes in the scene)
    if not 0 <= k < 4 or not re.fullmatch(r"[\w.-]+", name):
        return 0, ""
    return k, name


def on_monitor(s, k, name):
    s = (s.replace(MOLD[0], "    let mon.main = %d\n" % k)
          .replace(MOLD[1], "    fact lite.rmain = %d\n" % k)
          .replace(MOLD[2], '    text lite.rname = "%s"\n' % name))
    return s.replace(FIRST, 'screens: "%s"' % name) if name and k > 0 else s


def taskbar(s, top, size, ah):
    room = 0 if ah else size
    edge = "top" if top else "bottom"
    new = ("    surface lres {\n        size: full, %d; anchor: %s; reserve: %d; level: background; screens: each max 1\n"
           % (max(room, 1), edge, room))
    s = s.replace(OLD, new)
    return (s.replace(FOLD[0], "    fact lite.rpos = %d\n" % (1 if top else 0))
             .replace(FOLD[1], "    fact lite.rsize = %d\n" % size)
             .replace(FOLD[2], "    fact lite.rah = %d\n" % ah))


def write(path, s):
    out = ("// WRITTEN BY tools/lite-entry.py FROM lite.plm, settings.conf AND THE\n"
           "// MONITORS, each time Lite starts: edit lite.plm, not this file.\n" + s)
    try:
        same = open(path).read() == out
    except OSError:
        same = False
    if not same:
        with open(path + ".tmp", "w") as f:
            f.write(out)
        os.replace(path + ".tmp", path)
    print(path)


def main():
    s = open(SRC).read()
    if (s.count(OLD) != 1 or any(s.count(f) != 1 for f in FOLD + MOLD) or s.count(FIRST) != 2):
        sys.exit("lite-entry: lite.plm's surface lines are not as expected (lres, losd; lite.r*; mon.main)")
    k, name = monitors()
    write(RUN, on_monitor(s, k, name))
    write(TASKBAR, on_monitor(taskbar(s, *settings()), k, name))


if __name__ == "__main__":
    main()
