#!/usr/bin/env python3
"""Flamingo: GTK programs look as they do in GNOME, without GNOME installed.

Programs that draw their own title bar with the GTK theme (GTK 3, and GTK 4
without libadwaita) take it, and the buttons' order, from
org.gnome.desktop.interface gtk-theme and org.gnome.desktop.wm.preferences
button-layout (read through the GTK settings portal under pleamar). Plasma's
kde-gtk-config sets them to Breeze and KDE's order, and its window-decorations
module draws KDE's buttons for the Breeze theme. GNOME's are Adwaita (built
into GTK 3 and GTK 4: nothing to install) and 'appmenu:close'.

  python3 gtk-look.py [LAYOUT]
                           GNOME's values (the shell runs it at start, so they
                           come back if Plasma sets its own again). What they
                           replaced is noted in ~/.config/flamingo/replaced-gtk.conf.
                           ~/.config/gtk-3.0 and gtk-4.0 settings.ini too (X11 programs).
                           The button layout is the one chosen in Settings ›
                           Appearance (button_layout in ~/.config/flamingo/
                           settings.conf; GNOME's 'appmenu:close' until then);
                           LAYOUT, when given, is chosen now and kept there.
  python3 gtk-look.py --tiling
                           the same, but no buttons at all in programs' title
                           bars while Flamingo tiles (Quick Settings › Tiling);
                           the layout chosen stays kept, and comes back without it.
"""
import re
import sys
import os
import subprocess

HOME = os.path.expanduser("~")
NOTE = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.join(HOME, ".config"), "flamingo", "replaced-gtk.conf")
CONF = os.path.join(os.path.dirname(NOTE), "settings.conf")
VALID = re.compile(r"^[a-z,]*:[a-z,]*$")


def conf_layout():
    try:
        for line in open(CONF):
            k, _, v = line.strip().partition("=")
            if k.strip() == "button_layout" and VALID.match(v.strip()):
                return v.strip()
    except OSError:
        pass
    return None


def keep_layout(layout):
    lines = []
    try:
        lines = [l for l in open(CONF).read().splitlines() if l.partition("=")[0].strip() != "button_layout"]
    except OSError:
        pass
    lines.append("button_layout=" + layout)
    os.makedirs(os.path.dirname(CONF), exist_ok=True)
    with open(CONF + ".tmp", "w") as f:
        f.write("\n".join(lines) + "\n")
    os.replace(CONF + ".tmp", CONF)


TILING = "--tiling" in sys.argv[1:]
if len(sys.argv) > 1 and VALID.match(sys.argv[1]):
    keep_layout(sys.argv[1])
LAYOUT = conf_layout() or "appmenu:close"
EFFECTIVE = ":" if TILING else LAYOUT
GNOME = [
    ("org.gnome.desktop.interface", "gtk-theme", "'Adwaita'"),
    ("org.gnome.desktop.wm.preferences", "button-layout", "'%s'" % EFFECTIVE),
]


def gget(schema, key):
    r = subprocess.run(["gsettings", "get", schema, key], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None


changed = []
for schema, key, value in GNOME:
    now = gget(schema, key)
    if now is not None and now != value:
        subprocess.run(["gsettings", "set", schema, key, value], capture_output=True)
        changed.append("%s %s=%s" % (schema, key, now))
# GTK's own files, read by programs under X11 (XWayland: no settings portal
# there): the same theme and order, and without KDE's decorations module.
# Only those lines change.
def ini(path, want, drop_module):
    try:
        with open(path) as f:
            lines = f.read().split("\n")
    except OSError:
        return
    out, seen = [], set()
    for l in lines:
        k = l.split("=", 1)[0].strip()
        if k in want:
            seen.add(k)
            new = "%s=%s" % (k, want[k])
            if new != l:
                changed.append("%s %s" % (path, l))
            out.append(new)
        elif k == "gtk-modules" and drop_module in l:
            mods = [m for m in l.split("=", 1)[1].split(":") if m.strip() and m.strip() != drop_module]
            changed.append("%s %s" % (path, l))
            if mods:
                out.append("gtk-modules=" + ":".join(mods))
        else:
            out.append(l)
    for k in want:
        if k not in seen:
            i = next((n for n, l in enumerate(out) if l.strip() == "[Settings]"), None)
            if i is not None:
                out.insert(i + 1, "%s=%s" % (k, want[k]))
                changed.append("%s (no %s)" % (path, k))
    with open(path + ".tmp", "w") as f:
        f.write("\n".join(out))
    os.replace(path + ".tmp", path)


GTKCFG = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.join(HOME, ".config"))
ini(os.path.join(GTKCFG, "gtk-3.0", "settings.ini"), {"gtk-theme-name": "Adwaita", "gtk-decoration-layout": EFFECTIVE}, "window-decorations-gtk-module")
ini(os.path.join(GTKCFG, "gtk-4.0", "settings.ini"), {"gtk-decoration-layout": EFFECTIVE}, "window-decorations-gtk-module")

if changed:
    os.makedirs(os.path.dirname(NOTE), exist_ok=True)
    with open(NOTE, "a") as f:
        f.write("".join(c + "\n" for c in changed))
print(("changed " if changed else "same ") + LAYOUT)
