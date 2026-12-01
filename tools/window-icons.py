#!/usr/bin/env python3
"""Flamingo: GNOME's window buttons in programs that draw their own title bar
with the icon theme's icons (Chromium and Electron programs — Claude, Discord,
VS Code… — GTK 3 without libadwaita): window-close / -minimize / -maximize /
-restore-symbolic come from the icon theme in use, and Breeze's are KDE's
shapes. GNOME's are Adwaita's (/usr/share/icons/Adwaita/symbolic/ui).

The icon theme itself stays (breeze, breeze-dark): its copies of those four
icons are shadowed by Adwaita's, in ~/.local/share/icons/THEME/<the same
folders>, which an icon theme reads before the system's. Only those files;
the list of what was put there is ~/.config/flamingo/window-icons.json.

  python3 window-icons.py          put them (the shell runs it at start)
  python3 window-icons.py remove   take them away
"""
import json
import os
import re
import shutil
import subprocess
import sys

HOME = os.path.expanduser("~")
CONF = os.environ.get("XDG_CONFIG_HOME") or os.path.join(HOME, ".config")
DATA = os.environ.get("XDG_DATA_HOME") or os.path.join(HOME, ".local", "share")
NOTE = os.path.join(CONF, "flamingo", "window-icons.json")
NAMES = ["window-close-symbolic", "window-minimize-symbolic", "window-maximize-symbolic", "window-restore-symbolic"]
SYSTEM = [os.path.join(d, "icons") for d in (os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":")]
HERE = os.path.dirname(os.path.realpath(__file__))


def source(name):
    for d in SYSTEM:
        p = os.path.join(d, "Adwaita", "symbolic", "ui", name + ".svg")
        if os.path.isfile(p):
            return p
    p = os.path.join(os.path.dirname(HERE), "icons", "w", name + ".svg")
    return p if os.path.isfile(p) else None


def themes():
    out = []
    try:
        v = subprocess.run(["gsettings", "get", "org.gnome.desktop.interface", "icon-theme"],
                           capture_output=True, text=True, timeout=5).stdout.strip().strip("'")
        if v:
            out.append(v)
    except Exception:
        pass
    for f in ("gtk-3.0", "gtk-4.0"):
        try:
            for l in open(os.path.join(CONF, f, "settings.ini")):
                k, _, v = l.partition("=")
                if k.strip() == "gtk-icon-theme-name" and v.strip():
                    out.append(v.strip())
        except OSError:
            pass
    # its light and dark twins (the scheme swaps breeze and breeze-dark), and
    # what they inherit (breeze-dark → breeze), not Adwaita or hicolor
    seen, i = [], 0
    for t in list(out):
        for v in (t, t + "-dark", t[:-5] if t.endswith("-dark") else None):
            if v and v not in seen and any(os.path.isdir(os.path.join(d, v)) for d in SYSTEM):
                seen.append(v)
    while i < len(seen):
        for d in SYSTEM:
            try:
                for l in open(os.path.join(d, seen[i], "index.theme")):
                    if l.startswith("Inherits="):
                        for p in l.split("=", 1)[1].strip().split(","):
                            p = p.strip()
                            if p and p not in seen and p not in ("hicolor", "Adwaita", "AdwaitaLegacy"):
                                seen.append(p)
                break
            except OSError:
                continue
        i += 1
    return [t for t in seen if t not in ("Adwaita", "AdwaitaLegacy", "hicolor")]


def put():
    made = []
    try:
        made = json.load(open(NOTE))
    except (OSError, ValueError):
        pass
    for t in themes():
        for d in SYSTEM:
            base = os.path.join(d, t)
            if not os.path.isdir(base):
                continue
            for root, _, files in os.walk(base, followlinks=True):
                for name in NAMES:
                    if name + ".svg" in files or name + ".png" in files:
                        src = source(name)
                        if not src:
                            continue
                        rel = os.path.relpath(root, base)
                        dst = os.path.join(DATA, "icons", t, rel, name + ".svg")
                        os.makedirs(os.path.dirname(dst), exist_ok=True)
                        if not os.path.exists(dst) or open(dst, "rb").read() != open(src, "rb").read():
                            shutil.copyfile(src, dst)
                        if dst not in made:
                            made.append(dst)
    os.makedirs(os.path.dirname(NOTE), exist_ok=True)
    json.dump(made, open(NOTE, "w"), indent=1)
    return len(made)


def remove():
    try:
        made = json.load(open(NOTE))
    except (OSError, ValueError):
        return 0
    for p in made:
        try:
            os.remove(p)
        except OSError:
            pass
    os.remove(NOTE)
    return len(made)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "remove":
        print("removed %d" % remove())
    else:
        print("icons %d" % put())
