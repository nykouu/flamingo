#!/usr/bin/env python3
"""Flamingo: pleamar-wm's pointer follows GNOME's cursor theme.

GNOME keeps it in org.gnome.desktop.interface cursor-theme, which mutter reads.
pleamar-wm draws the pointer itself and reads only XCURSOR_THEME or
~/.icons/default/index.theme (the freedesktop default cursor theme), when it
starts; without either it draws its own arrow. This writes that file from
gsettings when they differ, and says whether it changed it.

  python3 cursor-theme.py          sync; prints "changed THEME", "same THEME" or "none"
  python3 cursor-theme.py size N   the pointer's size (Settings › Accessibility ›
                                   Cursor Size): XCURSOR_SIZE in ~/.config/uwsm/env-pleamar,
                                   which pleamar-wm reads at login (one line, Flamingo's)
"""
import os
import re
import subprocess
import sys

HOME = os.path.expanduser("~")
DIR = os.path.join(HOME, ".icons", "default")
FILE = os.path.join(DIR, "index.theme")


def gget(key):
    r = subprocess.run(["gsettings", "get", "org.gnome.desktop.interface", key], capture_output=True, text=True)
    return r.stdout.strip().strip("'") if r.returncode == 0 else ""


def installed(theme):
    for base in (os.path.join(HOME, ".local/share/icons"), os.path.join(HOME, ".icons"), "/usr/local/share/icons", "/usr/share/icons"):
        if os.path.isdir(os.path.join(base, theme, "cursors")):
            return True
    return False


def set_size(n):
    path = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.join(HOME, ".config"), "uwsm", "env-pleamar")
    line = "export XCURSOR_SIZE=%d  # Flamingo: Settings › Accessibility › Cursor Size (tools/cursor-theme.py)" % n
    try:
        with open(path) as f:
            lines = f.read().splitlines()
    except OSError:
        lines = []
    # only our line: a user's own XCURSOR_SIZE line is kept, and ours goes after it
    lines = [l for l in lines if not (l.strip().startswith("export XCURSOR_SIZE=") and "Flamingo" in l)]
    lines.append(line)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "w") as f:
        f.write("\n".join(lines) + "\n")
    os.replace(path + ".tmp", path)
    for cmd in (["systemctl", "--user", "set-environment", "XCURSOR_SIZE=%d" % n],
                ["dbus-update-activation-environment", "XCURSOR_SIZE=%d" % n]):
        try:
            subprocess.run(cmd, capture_output=True, timeout=5)
        except Exception:
            pass
    print("size %d" % n)
    return 0


def main():
    if len(sys.argv) == 3 and sys.argv[1] == "size":
        return set_size(int(sys.argv[2]))
    theme = gget("cursor-theme")
    if not theme or theme == "default" or not installed(theme):
        print("none")
        return 0
    # (GTK's X11 programs read settings.ini; KDE's service that kept it is off,
    # installer/lite.go)
    for d in ("gtk-3.0", "gtk-4.0"):
        ini = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.join(HOME, ".config"), d, "settings.ini")
        try:
            with open(ini) as f:
                t = f.read()
        except OSError:
            continue
        new = re.sub(r"(?m)^gtk-cursor-theme-name=.*$", "gtk-cursor-theme-name=" + theme, t)
        if new != t:
            with open(ini + ".tmp", "w") as f:
                f.write(new)
            os.replace(ini + ".tmp", ini)
    want = "[Icon Theme]\nName=Default\nComment=The cursor theme GNOME's cursor-theme names (written by Flamingo)\nInherits=%s\n" % theme
    try:
        with open(FILE) as f:
            have = f.read()
    except OSError:
        have = ""
    if have == want:
        print("same " + theme)
        return 0
    # someone else's file (not one Flamingo wrote) is kept beside it
    if have and "written by Flamingo" not in have and not os.path.exists(FILE + ".before-flamingo"):
        os.replace(FILE, FILE + ".before-flamingo")
    os.makedirs(DIR, exist_ok=True)
    with open(FILE + ".tmp", "w") as f:
        f.write(want)
    os.replace(FILE + ".tmp", FILE)
    print("changed " + theme)
    return 0


if __name__ == "__main__":
    sys.exit(main())
