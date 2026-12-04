#!/usr/bin/env python3
"""Flamingo: the symbolic version of apps' icons, in the notification
header's colour (gnome-shell's .message-source-icon: -st-icon-style
symbolic; parts/notifications/message.plm draws the icon as it is given).

For each icon (a path or a name) the icon theme's `NAME-symbolic` is looked
for (the theme in use, then Adwaita, then hicolor, in every XDG data folder),
and a copy of it with every colour made the header's
(shell.card_insensitive_fg_color, theme/palette.plm: a palette theme's card
and text mixed 40/60, else #b1b1b3 in a dark style, #6b6b6e in a light one)
is written to ~/.cache/flamingo/symbolic/v2/COLOUR/NAME.svg. An icon with no
symbolic version is left out (it is drawn greyed, as before).

  python3 symbolic-icons.py '["/usr/share/icons/hicolor/scalable/apps/foo.svg", "bar"]'
prints {"icon as given": "the coloured symbolic copy", …}
"""
import json
import os
import re
import subprocess
import sys

HOME = os.path.expanduser("~")
CONF = os.environ.get("XDG_CONFIG_HOME") or os.path.join(HOME, ".config")
CACHE = os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.join(HOME, ".cache"), "flamingo", "symbolic")
DATA = [os.environ.get("XDG_DATA_HOME") or os.path.join(HOME, ".local", "share")] + \
    (os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":") + ["/usr/share"]
DATA = [d for i, d in enumerate(DATA) if d and d not in DATA[:i]]


def gget(schema, key):
    try:
        out = subprocess.run(["gsettings", "get", schema, key], capture_output=True, text=True, timeout=5).stdout
        return out.strip().strip("'")
    except Exception:
        return ""


def hexmix(a, b, t):
    a, b = a.lstrip("#")[:6], b.lstrip("#")[:6]
    ca = [int(a[i:i + 2], 16) for i in (0, 2, 4)]
    cb = [int(b[i:i + 2], 16) for i in (0, 2, 4)]
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * t) for x, y in zip(ca, cb))


def colour():
    try:
        st = json.load(open(os.path.join(CONF, "flamingo", "theme.json")))
    except (OSError, ValueError):
        st = {}
    roles = st.get("roles") or {}
    if st.get("id", "default") not in ("default", "", None) and roles.get("card-bg-color") and roles.get("window-fg-color"):
        return hexmix(roles["card-bg-color"], roles["window-fg-color"], 0.6)
    return "#6b6b6e" if gget("org.gnome.desktop.interface", "color-scheme") == "prefer-light" else "#b1b1b3"


def themes():
    want = [gget("org.gnome.desktop.interface", "icon-theme")]
    if want[0] == "Flamingo-Tinted":
        # Tint Icons' own theme (tools/icon-tint.py) stands for the one chosen
        try:
            for l in open(os.path.join(CONF, "flamingo", "settings.conf")):
                if l.startswith("icon_tint_base="):
                    want.append(l.split("=", 1)[1].strip())
        except OSError:
            pass
    return [t for t in want if t] + ["Adwaita", "AdwaitaLegacy", "hicolor"]


def index():
    """Every NAME-symbolic.svg of the themes, by NAME (the first theme wins)."""
    found = {}
    for theme in themes():
        for d in DATA + [os.path.join(HOME, ".icons")]:
            root = os.path.join(d if d.endswith(".icons") else os.path.join(d, "icons"), theme)
            if not os.path.isdir(root):
                continue
            for dirpath, _, files in os.walk(root):
                for f in files:
                    if f.endswith("-symbolic.svg"):
                        found.setdefault(f[:-len("-symbolic.svg")], os.path.join(dirpath, f))
    return found


def name_of(icon):
    base = os.path.basename(icon)
    return re.sub(r"\.(svg|png|xpm)$", "", base)


def recolour(src, dst, col):
    text = open(src, errors="replace").read()
    # every colour of the drawing (fill/stroke attributes and styles) becomes
    # the header's; "none" and gradients' references stay
    # (any value but none and a gradient's url(): a hex colour, a name,
    # currentColor, Firefox's context-fill…; opacities given by context, 1)
    text = re.sub(r'\b(fill|stroke|stop-color|flood-color)="(?!none|url)[^"]*"', r'\1="' + col + '"', text)
    text = re.sub(r"\b(fill|stroke|stop-color|flood-color)\s*:\s*(?!none|url)[^;\"']+", r"\1:" + col, text)
    text = re.sub(r'\b((?:fill|stroke)-opacity)="context-[^"]*"', r'\1="1"', text)
    if not re.search(r"\bfill\s*[:=]", text):
        text = re.sub(r"<svg\b", '<svg fill="%s"' % col, text, count=1)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    tmp = dst + ".tmp"
    with open(tmp, "w") as f:
        f.write(text)
    os.replace(tmp, dst)


def main(a):
    try:
        icons = json.loads(a[0]) if a else []
    except ValueError:
        sys.exit(__doc__)
    col = colour()
    idx = index()
    out = {}
    for icon in icons:
        if not isinstance(icon, str) or not icon:
            continue
        name = name_of(icon)
        if name.endswith("-symbolic"):
            name = name[:-len("-symbolic")]
        src = idx.get(name)
        if not src and os.path.isfile(icon) and icon.endswith("-symbolic.svg"):
            src = icon
        if not src:
            continue
        dst = os.path.join(CACHE, "v2", col.lstrip("#"), name + ".svg")
        try:
            if not os.path.exists(dst) or os.path.getmtime(dst) < os.path.getmtime(src):
                recolour(src, dst, col)
            out[icon] = dst
        except OSError:
            pass
    print(json.dumps(out))


if __name__ == "__main__":
    main(sys.argv[1:])
