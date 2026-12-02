#!/usr/bin/env python3
"""Flamingo: the terminal Super+Return, Super+T and «Run in a terminal» open.

The choice is the desktop's: xdg-terminal-exec's list
(${XDG_CONFIG_HOME:-~/.config}/xdg-terminals.list, one desktop file ID a line,
the first installed one wins), which Settings › Apps › Default Apps ›
Terminal writes, so other programs that follow it agree with Flamingo.

  terminal.py cmd          the command to run: $TERMINAL, else the list's first
                           installed terminal, else xdg-terminal-exec, else the
                           first of GNOME's Console, Ptyxis, GNOME Terminal and
                           the usual ones that is installed
  terminal.py list         JSON: {"apps": [{id, name, icon}], "cur": index or -1}
  terminal.py set ID       puts ID first in the list (the rest of it is kept)
"""

import json
import os
import shlex
import shutil
import sys

FALLBACK = ["kgx", "ptyxis", "gnome-terminal", "kitty", "alacritty", "foot", "wezterm",
            "konsole", "xfce4-terminal", "xterm"]


def list_path():
    return os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"),
                        "xdg-terminals.list")


def read_list():
    try:
        with open(list_path()) as f:
            lines = f.read().splitlines()
    except OSError:
        return []
    # entries are desktop file IDs, optionally followed by :action (the spec's)
    return [l for l in lines]


def ids_in(lines):
    out = []
    for l in lines:
        t = l.strip()
        if not t or t.startswith("#") or t.startswith("+") or t.startswith("-"):
            continue
        out.append(t.split(":", 1)[0])
    return out


def terminals():
    """Installed apps that say they are terminal emulators."""
    try:
        import gi
        gi.require_version("Gio", "2.0")
        from gi.repository import Gio
    except Exception:
        return []
    out = []
    for info in Gio.AppInfo.get_all():
        cats = (info.get_categories() or "") if hasattr(info, "get_categories") else ""
        if "TerminalEmulator" not in cats.split(";"):
            continue
        if not info.should_show():
            continue
        out.append(info)
    out.sort(key=lambda a: a.get_display_name().lower())
    return out


def command_of(info):
    """The program and its fixed arguments (no %f/%u field codes)."""
    cl = info.get_commandline() or info.get_executable() or ""
    try:
        parts = [p for p in shlex.split(cl) if not (len(p) == 2 and p.startswith("%"))]
    except ValueError:
        parts = cl.split()
    return " ".join(shlex.quote(p) for p in parts)


def current_id(apps):
    by_id = {a.get_id(): a for a in apps}
    for i in ids_in(read_list()):
        if i in by_id:
            return i
    return None


def cmd():
    t = os.environ.get("TERMINAL")
    if t and shutil.which(shlex.split(t)[0]):
        return t
    apps = terminals()
    cur = current_id(apps)
    if cur:
        for a in apps:
            if a.get_id() == cur:
                c = command_of(a)
                if c and shutil.which(shlex.split(c)[0]):
                    return c
    for t in ["xdg-terminal-exec"] + FALLBACK:
        if shutil.which(t):
            return t
    return "xterm"


def icon_name(info):
    ic = info.get_icon()
    if ic is None:
        return ""
    try:
        names = ic.get_names()
        return names[0] if names else ""
    except AttributeError:
        return ic.to_string() or ""


def main(a):
    if not a or a[0] == "cmd":
        print(cmd())
        return 0
    if a[0] == "list":
        apps = terminals()
        cur = current_id(apps)
        if cur is None:
            # nothing chosen: the one Flamingo would run, if it is one of them
            run = shlex.split(cmd())[0] if cmd() else ""
            for a_ in apps:
                c = command_of(a_)
                if c and shlex.split(c)[0] == run:
                    cur = a_.get_id()
                    break
        rows = [{"id": x.get_id(), "name": x.get_display_name(), "icon": icon_name(x)} for x in apps]
        idx = next((i for i, x in enumerate(apps) if x.get_id() == cur), -1)
        print(json.dumps({"apps": rows, "cur": idx}))
        return 0
    if a[0] == "set" and len(a) > 1:
        aid = a[1]
        lines = read_list()
        # this one first; the user's other lines (and comments) stay, in their order
        kept = [l for l in lines if l.strip().split(":", 1)[0] != aid]
        os.makedirs(os.path.dirname(list_path()), exist_ok=True)
        with open(list_path(), "w") as f:
            f.write("\n".join([aid] + kept).rstrip("\n") + "\n")
        print(cmd())
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
