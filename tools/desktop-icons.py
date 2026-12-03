#!/usr/bin/env python3
"""Flamingo's desktop icons (parts/background/desktop.plm, logic/desktop.luau):
what is in the Desktop folder (xdg-user-dir DESKTOP), as GNOME's Desktop Icons
NG shows it: folders first, then files, by name.

  desktop-icons.py watch          a JSON line now and each time the folder changes
  desktop-icons.py open PATH      opens it (a .desktop file: the program it starts)
  desktop-icons.py trash PATH     to the trash (gio trash)
  desktop-icons.py newfolder      "New Folder" (or "New Folder 2" …) in it
  desktop-icons.py files          the folder in the file manager
"""
import json, os, subprocess, sys, time, configparser

def desktop_dir():
    try:
        d = subprocess.run(["xdg-user-dir", "DESKTOP"], capture_output=True, text=True, timeout=3).stdout.strip()
    except Exception:
        d = ""
    home = os.path.expanduser("~")
    if not d or os.path.realpath(d) == os.path.realpath(home):
        d = os.path.join(home, "Desktop")
    return d

ICON_DIRS = []
for base in [os.path.expanduser("~/.local/share/icons"), os.path.expanduser("~/.icons")] + \
        [os.path.join(p, "icons") for p in (os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":")]:
    if os.path.isdir(base):
        ICON_DIRS.append(base)
_known = None

def known_icons():
    """The icon names the themes have (once): to pick a name that will draw."""
    global _known
    if _known is None:
        _known = set()
        for base in ICON_DIRS:
            for theme in ("Adwaita", "hicolor", "AdwaitaLegacy"):
                root = os.path.join(base, theme)
                for dp, _, fs in os.walk(root):
                    for f in fs:
                        if f.endswith((".svg", ".png")):
                            _known.add(f.rsplit(".", 1)[0])
    return _known

def icon_for(path):
    if path.endswith(".desktop"):
        c = configparser.ConfigParser(interpolation=None, strict=False)
        try:
            c.read(path, encoding="utf-8")
            e = c["Desktop Entry"]
            return e.get("Icon", "application-x-executable"), e.get("Name", os.path.basename(path)[:-8])
        except Exception:
            return "application-x-executable", os.path.basename(path)
    names = []
    try:
        import gi
        gi.require_version("Gio", "2.0")
        from gi.repository import Gio
        if os.path.isdir(path):
            names = ["folder"]
        else:
            ct, _ = Gio.content_type_guess(path, None)
            names = list(Gio.content_type_get_icon(ct).get_names())
    except Exception:
        names = ["folder"] if os.path.isdir(path) else []
    k = known_icons()
    for n in names:
        if n in k:
            return n, None
    return ("folder" if os.path.isdir(path) else "text-x-generic"), None

def listing():
    d = desktop_dir()
    out = []
    try:
        names = [n for n in os.listdir(d) if not n.startswith(".")]
    except OSError:
        names = []
    full = [os.path.join(d, n) for n in names]
    full.sort(key=lambda p: (not os.path.isdir(p), os.path.basename(p).lower()))
    for p in full[:64]:
        icon, label = icon_for(p)
        out.append({"name": label or os.path.basename(p), "icon": icon, "path": p})
    return out

def sig(d):
    try:
        st = os.stat(d)
        return (st.st_mtime_ns, len(os.listdir(d)))
    except OSError:
        return None

def watch():
    d = desktop_dir()
    last = object()
    while True:
        s = sig(d)
        if s != last:
            last = s
            print(json.dumps(listing()), flush=True)
        time.sleep(2)

def open_(p):
    if p.endswith(".desktop"):
        subprocess.Popen(["gio", "launch", p], start_new_session=True)
    else:
        subprocess.Popen(["gio", "open", p], start_new_session=True)

def main(a):
    if not a or a[0] == "watch":
        watch()
    elif a[0] == "open":
        open_(a[1])
    elif a[0] == "trash":
        subprocess.run(["gio", "trash", a[1]])
    elif a[0] == "newfolder":
        d = desktop_dir()
        os.makedirs(d, exist_ok=True)
        n, k = "New Folder", 1
        while os.path.exists(os.path.join(d, n)):
            k += 1
            n = "New Folder %d" % k
        os.mkdir(os.path.join(d, n))
    elif a[0] == "files":
        d = desktop_dir()
        os.makedirs(d, exist_ok=True)
        subprocess.Popen(["gio", "open", d], start_new_session=True)
    elif a[0] == "list":
        print(json.dumps(listing()))

if __name__ == "__main__":
    main(sys.argv[1:])
