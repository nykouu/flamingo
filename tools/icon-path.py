#!/usr/bin/env python3
"""Flamingo: the file of an icon, by its name, as GTK would find it.

  python3 icon-path.py SIZE NAME [NAME…]   one path a line (empty if none)

Looks in the icon theme gsettings names (org.gnome.desktop.interface
icon-theme), what it inherits, hicolor and Adwaita, under ~/.local/share/icons,
~/.icons and $XDG_DATA_DIRS, then /usr/share/pixmaps; the size nearest SIZE,
scalable last. A name that is already a path is given back.
"""
import configparser
import os
import subprocess
import sys

HOME = os.path.expanduser("~")
DATA = [os.path.join(HOME, ".local/share")] + (os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":")
BASES = [os.path.join(HOME, ".icons")] + [os.path.join(d, "icons") for d in DATA]
EXTS = (".png", ".svg")


def theme_name():
    try:
        out = subprocess.run(["gsettings", "get", "org.gnome.desktop.interface", "icon-theme"],
                             capture_output=True, text=True, timeout=3).stdout.strip().strip("'")
        return out or "hicolor"
    except Exception:
        return "hicolor"


def theme_dirs(name):
    return [os.path.join(b, name) for b in BASES if os.path.isdir(os.path.join(b, name))]


def inherits(name):
    for d in theme_dirs(name):
        p = os.path.join(d, "index.theme")
        if os.path.isfile(p):
            cp = configparser.ConfigParser(interpolation=None, strict=False)
            try:
                cp.read(p)
                return [x.strip() for x in cp.get("Icon Theme", "Inherits", fallback="").split(",") if x.strip()]
            except Exception:
                return []
    return []


def chain():
    seen, order, todo = set(), [], [theme_name()]
    while todo:
        t = todo.pop(0)
        if t in seen:
            continue
        seen.add(t)
        order.append(t)
        todo.extend(inherits(t))
    for t in ("hicolor", "Adwaita"):
        if t not in seen:
            order.append(t)
    return order


def size_of(path):
    for part in path.split(os.sep):
        if part == "scalable":
            return 10000
        n = part.split("x")[0].split("@")[0]
        if n.isdigit():
            return int(n)
    return 9999


_index = {}


def index(theme):
    """Every icon file of a theme, by name: walked once."""
    if theme not in _index:
        idx = {}
        for d in theme_dirs(theme):
            for root, _dirs, files in os.walk(d):
                for f in files:
                    for ext in EXTS:
                        if f.endswith(ext):
                            idx.setdefault(f[:-len(ext)], []).append(os.path.join(root, f))
        _index[theme] = idx
    return _index[theme]


def find(name, size, themes):
    if os.sep in name:
        return name if os.path.isfile(name) else ""
    for t in themes:
        best = None
        for p in index(t).get(name, ()):
            s = size_of(p)
            score = (0 if s >= size else 1, abs(s - size))
            if best is None or score < best[0]:
                best = (score, p)
        if best:
            return best[1]
    # (then unthemed icons: the base folders' own files, as the icon theme
    # spec says, /usr/share/icons/cachyos.svg; then /usr/share/pixmaps)
    bases = [os.path.expanduser("~/.local/share/icons"), os.path.expanduser("~/.icons")] + \
        [os.path.join(d, "icons") for d in (os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":") if d] + \
        ["/usr/share/pixmaps"]
    for b in bases:
        for ext in EXTS:
            p = os.path.join(b, name + ext)
            if os.path.isfile(p):
                return p
    return ""


def main(argv):
    if len(argv) < 3 or not argv[1].isdigit():
        print(__doc__, file=sys.stderr)
        return 2
    size = int(argv[1])
    themes = chain()
    for name in argv[2:]:
        print(find(name, size, themes))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
