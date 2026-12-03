#!/usr/bin/env python3
"""Flamingo's desktop icons (parts/background/desktop.plm, logic/desktop.luau):
what is in the Desktop folder (xdg-user-dir DESKTOP), as GNOME's Desktop Icons
NG shows it: folders first, then files, by name.

  desktop-icons.py watch          a JSON line now and each time the folder changes
  desktop-icons.py open PATH      opens it (a .desktop file: the program it starts)
  desktop-icons.py trash PATH     to the trash (gio trash)
  desktop-icons.py newfolder      "New Folder" (or "New Folder 2" …) in it
  desktop-icons.py files          the folder in the file manager
  desktop-icons.py add ID         an app's .desktop file (by its id) copied there, trusted
  desktop-icons.py place PATH X Y where an icon was put (Free Movement): kept in
                                  ~/.config/flamingo/desktop-positions.json, by file name
  desktop-icons.py cells JSON     the grid's places (Free Movement off), {name: [col, row]},
                                  the given names changed (null: back to the order)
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

POS = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "flamingo", "desktop-positions.json")

def positions():
    try:
        v = json.load(open(POS))
        return v if isinstance(v, dict) else {}
    except (OSError, ValueError):
        return {}

def place(path, x, y):
    p = positions()
    p[os.path.basename(path)] = [int(float(x)), int(float(y))]
    os.makedirs(os.path.dirname(POS), exist_ok=True)
    with open(POS + ".tmp", "w") as f:
        json.dump(p, f)
    os.replace(POS + ".tmp", POS)

CELLS = os.path.join(os.path.expanduser("~"), ".config", "flamingo", "desktop-cells.json")

def cells():
    try:
        v = json.load(open(CELLS))
        return v if isinstance(v, dict) else {}
    except (OSError, ValueError):
        return {}

def set_cells(js):
    c = cells()
    for k, v in json.loads(js).items():
        if v is None:
            c.pop(k, None)
        else:
            c[os.path.basename(k)] = [int(v[0]), int(v[1])]
    os.makedirs(os.path.dirname(CELLS), exist_ok=True)
    with open(CELLS + ".tmp", "w") as f:
        json.dump(c, f)
    os.replace(CELLS + ".tmp", CELLS)

def listing():
    d = desktop_dir()
    out = []
    try:
        names = [n for n in os.listdir(d) if not n.startswith(".")]
    except OSError:
        names = []
    full = [os.path.join(d, n) for n in names]
    full.sort(key=lambda p: (not os.path.isdir(p), os.path.basename(p).lower()))
    pos = positions()
    cl = cells()
    for p in full[:64]:
        icon, label = icon_for(p)
        xy = pos.get(os.path.basename(p)) or [-1, -1]
        cc = cl.get(os.path.basename(p)) or [-1, -1]
        out.append({"name": label or os.path.basename(p), "icon": icon, "path": p, "px": xy[0], "py": xy[1], "cc": cc[0], "cr": cc[1]})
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

def find_app(app_id):
    name = app_id if app_id.endswith(".desktop") else app_id + ".desktop"
    dirs = [os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")] + \
        (os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":")
    for d in dirs:
        base = os.path.join(d, "applications")
        p = os.path.join(base, name)
        if os.path.isfile(p):
            return p
        # (ids with dashes may live in subfolders: kde4-foo.desktop is kde4/foo.desktop)
        p = os.path.join(base, *name.split("-", 1)) if "-" in name else ""
        if p and os.path.isfile(p):
            return p
    return None

def add(app_id):
    src = find_app(app_id)
    if not src:
        sys.exit("no .desktop file for " + app_id)
    d = desktop_dir()
    os.makedirs(d, exist_ok=True)
    dst = os.path.join(d, os.path.basename(src))
    if not os.path.exists(dst):
        with open(src, "rb") as f, open(dst, "wb") as g:
            g.write(f.read())
    os.chmod(dst, 0o755)
    # (what Nautilus and Desktop Icons NG ask before running a launcher)
    subprocess.run(["gio", "set", dst, "metadata::trusted", "true"], capture_output=True)
    print(dst)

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
    elif a[0] == "place":
        place(a[1], a[2], a[3])
    elif a[0] == "cells":
        set_cells(a[1])
    elif a[0] == "add":
        add(a[1])
    elif a[0] == "list":
        print(json.dumps(listing()))

if __name__ == "__main__":
    main(sys.argv[1:])
