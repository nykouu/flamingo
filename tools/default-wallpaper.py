#!/usr/bin/env python3
"""Flamingo: the wallpaper to show when GNOME's own cannot be drawn (no
picture-uri, an XML slideshow, a .jxl or .svg, which pleamar cannot draw).
Distribution-neutral: it looks, in order, for

  1. the PNG twin of GNOME's picture (installer.sh converts GNOME's .jxl /
     .svg backgrounds into ~/.local/share/wallpapers/gnome/NAME.png): so
     adwaita-l.jxl is shown as adwaita-l.png;
  2. GNOME's default, adwaita-l / adwaita-d (dark), as PNG, in those folders;
  3. the distribution's default: backgrounds/default.*, Debian's
     images/desktop-base/default, KDE's wallpapers/Next;
  4. any picture in backgrounds/ or wallpapers/ of the XDG data folders.

  default-wallpaper.py [PICTURE-URI] [dark]    prints a path (nothing if none is found)
"""
import glob
import os
import sys

DRAWABLE = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".apng")


def data_dirs():
    home = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    dirs = [home] + [d for d in (os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":") if d]
    for d in ("/usr/local/share", "/usr/share", "/run/current-system/sw/share"):
        if d not in dirs:
            dirs.append(d)
    return dirs


def ok(p):
    return p and os.path.isfile(p) and p.lower().endswith(DRAWABLE)


def first(paths):
    for p in paths:
        if ok(p):
            return p
    return None


def main(a):
    uri = a[0] if a else ""
    dark = len(a) > 1 and a[1] == "dark"
    path = uri[7:] if uri.startswith("file://") else uri
    if ok(path):
        print(path)
        return 0
    dirs = data_dirs()
    found = None
    # 1. the converted twin of GNOME's picture
    if path:
        stem = os.path.splitext(os.path.basename(path))[0]
        found = first(os.path.join(d, sub, stem + ext) for d in dirs
                      for sub in ("wallpapers/gnome", "backgrounds/gnome") for ext in DRAWABLE)
    # 2. GNOME's default
    if not found:
        names = ("adwaita-d", "adwaita-l") if dark else ("adwaita-l", "adwaita-d")
        found = first(os.path.join(d, sub, n + ext) for n in names for d in dirs
                      for sub in ("wallpapers/gnome", "backgrounds/gnome") for ext in DRAWABLE)
    # 3. the distribution's default
    if not found:
        cands = []
        for d in dirs:
            cands += sorted(glob.glob(os.path.join(d, "backgrounds", "default.*")))
            cands += sorted(glob.glob(os.path.join(d, "images", "desktop-base", "default*")))
            cands += [os.path.realpath(p) for p in glob.glob(os.path.join(d, "images", "desktop-base", "default"))]
            cands += sorted(glob.glob(os.path.join(d, "wallpapers", "Next", "contents", "images", "*")), reverse=True)
        found = first(cands)
    # 4. any picture there is
    if not found:
        for d in dirs:
            for sub in ("backgrounds", "wallpapers"):
                for p in sorted(glob.glob(os.path.join(d, sub, "**", "*"), recursive=True)):
                    if ok(p):
                        found = p
                        break
                if found:
                    break
            if found:
                break
    if found:
        print(found)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
