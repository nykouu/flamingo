#!/usr/bin/env python3
"""Flamingo's desktop icons (parts/background/desktop.plm, logic/desktop.luau):
what is in the Desktop folder (xdg-user-dir DESKTOP), as GNOME's Desktop Icons
NG shows it: folders first, then files, by name.

  desktop-icons.py watch          a JSON line now and each time the folder changes
  desktop-icons.py open PATH      opens it (a .desktop file: the program it starts)
  desktop-icons.py trash PATH…    to the trash (gio trash)
  desktop-icons.py newfolder      "New Folder" (or "New Folder 2" …) in it; prints its path
  desktop-icons.py rename PATH NAME
                                  PATH (one of the desktop's) named NAME, its kept place,
                                  cell and order going with it; a launcher (.desktop)
                                  gets NAME as its Name instead, as Nautilus renames one
  desktop-icons.py files          the folder in the file manager
  desktop-icons.py add ID         an app's .desktop file (by its id) copied there, trusted
  desktop-icons.py place PATH X Y where an icon was put (Free Movement): kept in
                                  ~/.config/flamingo/desktop-positions.json, by file name
  desktop-icons.py cells JSON     the grid's places (Free Movement off), {name: [col, row]},
                                  the given names changed (null: back to the order)
  desktop-icons.py move PATH DIR  PATH into the folder DIR (dropped on it): a name
                                  taken there gets " (2)", " (3)"… as Nautilus does
  desktop-icons.py order JSON     Auto Arrange's order, [path, …] (kept by file name in
                                  ~/.config/flamingo/desktop-order.json)
  desktop-icons.py take JSON [DIR] [--at X Y STEP]
                                  files dropped from a program ([file:// URI, …]) into
                                  the Desktop folder (or DIR, one of its folders): moved
                                  on the same file system, copied from another, as
                                  Nautilus does; prints the new paths as JSON. --at: the
                                  place of the first (Free Movement), the next STEP under it
  desktop-icons.py copy JSON      [path, …] on the clipboard as files (text/uri-list, what
                                  file managers, browsers and chat programs paste)
  desktop-icons.py paste          the clipboard's files into the Desktop folder: copied, or
                                  moved when a file manager cut them (GNOME's
                                  x-special/gnome-copied-files says which)
"""
import fcntl, json, os, shutil, subprocess, sys, time, configparser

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

# Pictures in place of icons, as Flamingo Files shows them: a file's
# thumbnail (its own for PDFs, Photoshop, VectorCraft, 3D models, games…)
# and a folder's picture or album cover, from `flamingo-files --thumbnail`
# (Flamingo Files 0.2.18 and later; an older one says it knows no such
# option and the icons stay). Kept by path and when it last changed. A
# changed file's new thumbnail has the old one's path, so the path is given
# with a version after it ("…png?3"): without one pleamar goes on showing the
# picture it read before (reference: "A file that is written again under the
# same name").
THUMBS = {}

def files_program():
    return os.environ.get("FLAMINGO_FILES") or shutil.which("flamingo-files")

def changed_ns(path):
    try:
        return os.stat(path).st_mtime_ns
    except OSError:
        return None

def settling(path):
    """Changed just now: it may be half written, and a thumbnail says only
    the second it was made for, so a second save in it would go unseen."""
    ns = changed_ns(path)
    return ns is not None and 0 <= time.time_ns() - ns < 1_500_000_000

def versioned(png):
    return "%s?%d" % (png, os.stat(png).st_mtime_ns // 1_000_000 % 1_000_000_000)

def thumb_of(path):
    """(the one before while a changed file's is being made)"""
    t = THUMBS.get(path)
    return t[1] if t else ""

def fill_thumbs(paths):
    """Asks Flamingo Files for the pictures not known yet: True when one
    came that was not there before."""
    prog = files_program()
    want = [p for p in paths if not p.endswith(".desktop") and (THUMBS.get(p) or (None,))[0] != changed_ns(p) and not settling(p)]
    if not prog or not want:
        return False
    # (as they are now: one that changes meanwhile is asked for again)
    at = {p: changed_ns(p) for p in want}
    try:
        r = subprocess.run([prog, "--thumbnail"] + want, capture_output=True, text=True, timeout=120)
    except Exception:
        return False
    if r.returncode != 0:
        return False
    lines = r.stdout.split("\n")
    new = False
    for i, p in enumerate(want):
        png = lines[i].strip() if i < len(lines) else ""
        try:
            png = versioned(png) if png else ""
        except OSError:
            png = ""
        new = new or png != thumb_of(p)
        THUMBS[p] = (at[p], png)
    return new

CONF_DIR = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "flamingo")
POS = os.path.join(CONF_DIR, "desktop-positions.json")

class locked:
    """One writer of the kept places at a time: several icons let go
    together are several of these running at once, each writing a whole
    file (without it all but one place was lost)."""
    def __enter__(self):
        self.f = open(os.path.join(os.environ.get("XDG_RUNTIME_DIR") or "/tmp", "flamingo-desktop-icons.lock"), "w")
        fcntl.flock(self.f, fcntl.LOCK_EX)
    def __exit__(self, *a):
        self.f.close()

def save(path, value):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = "%s.%d.tmp" % (path, os.getpid())
    with open(tmp, "w") as f:
        json.dump(value, f)
    os.replace(tmp, path)

def positions():
    try:
        v = json.load(open(POS))
        return v if isinstance(v, dict) else {}
    except (OSError, ValueError):
        return {}

def place(path, x, y):
    with locked():
        p = positions()
        p[os.path.basename(path)] = [int(float(x)), int(float(y))]
        save(POS, p)

# (in the same folder as the places, XDG_CONFIG_HOME's: a test with a
# config folder of its own must not write the user's)
CELLS = os.path.join(CONF_DIR, "desktop-cells.json")

def cells():
    try:
        v = json.load(open(CELLS))
        return v if isinstance(v, dict) else {}
    except (OSError, ValueError):
        return {}

def set_cells(js):
    with locked():
        c = cells()
        for k, v in json.loads(js).items():
            if v is None:
                c.pop(os.path.basename(k), None)
            else:
                c[os.path.basename(k)] = [int(v[0]), int(v[1])]
        save(CELLS, c)

ORDER = os.path.join(CONF_DIR, "desktop-order.json")

def order():
    try:
        v = json.load(open(ORDER))
        return [n for n in v if isinstance(n, str)] if isinstance(v, list) else []
    except (OSError, ValueError):
        return []

def set_order(js):
    names = [os.path.basename(p) for p in json.loads(js) if isinstance(p, str)]
    with locked():
        save(ORDER, names)

def unique(folder, name, is_dir):
    stem, ext = (name, "") if is_dir else os.path.splitext(name)
    dst, k = os.path.join(folder, name), 1
    while os.path.lexists(dst):
        k += 1
        dst = os.path.join(folder, "%s (%d)%s" % (stem, k, ext))
    return dst

def copy(js):
    from urllib.parse import quote
    uris = ["file://" + quote(os.path.abspath(p)) for p in json.loads(js) if isinstance(p, str) and os.path.lexists(p)]
    if not uris:
        return
    # wl-copy stays to serve the clipboard: on its own, and not waited for
    subprocess.Popen(["wl-copy", "--type", "text/uri-list"], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, start_new_session=True).communicate(("\r\n".join(uris) + "\r\n").encode())

def paste():
    import shutil
    try:
        types = subprocess.run(["wl-paste", "--list-types"], capture_output=True, text=True, timeout=3).stdout.split()
    except (OSError, subprocess.TimeoutExpired):
        return
    cut, uris = False, []
    if "x-special/gnome-copied-files" in types:
        t = subprocess.run(["wl-paste", "--no-newline", "--type", "x-special/gnome-copied-files"], capture_output=True, text=True, timeout=3).stdout
        lines = [l for l in t.replace("\r", "").split("\n") if l]
        if lines and lines[0] in ("copy", "cut"):
            cut, uris = lines[0] == "cut", lines[1:]
    if not uris and "text/uri-list" in types:
        t = subprocess.run(["wl-paste", "--no-newline", "--type", "text/uri-list"], capture_output=True, text=True, timeout=3).stdout
        uris = [l for l in t.replace("\r", "").split("\n") if l and not l.startswith("#")]
    uris = [u for u in uris if u.startswith("file://")]
    if not uris:
        return
    take(json.dumps(uris), None, move_ok=cut)

def take(js, folder=None, move_ok=True, at=None):
    import shutil
    from urllib.parse import urlparse, unquote
    d = os.path.realpath(desktop_dir())
    os.makedirs(d, exist_ok=True)
    folder = os.path.realpath(folder) if folder else d
    if not os.path.isdir(folder) or (folder != d and os.path.dirname(folder) != d):
        sys.exit("not a desktop folder: " + folder)
    out = []
    for uri in json.loads(js):
        u = urlparse(uri)
        if u.scheme != "file" or u.netloc not in ("", "localhost"):
            continue
        src = os.path.realpath(unquote(u.path))
        if not os.path.lexists(src) or os.path.dirname(src) == folder or folder == src or folder.startswith(src + os.sep):
            continue
        dst = unique(folder, os.path.basename(src), os.path.isdir(src))
        # Free Movement: where it was let go (one under another), written
        # before the file arrives, so the listing that shows it has its place
        if at and folder == d:
            place(dst, at[0], at[1] + len(out) * at[2])
        try:
            if move_ok and os.stat(src).st_dev == os.stat(folder).st_dev:
                shutil.move(src, dst)
            elif os.path.isdir(src):
                shutil.copytree(src, dst, symlinks=True)
            else:
                shutil.copy2(src, dst)
            out.append(dst)
        except OSError as e:
            print("take %s: %s" % (src, e), file=sys.stderr)
    print(json.dumps(out))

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
    od = {n: k for k, n in enumerate(order())}
    for p in full[:64]:
        icon, label = icon_for(p)
        xy = pos.get(os.path.basename(p)) or [-1, -1]
        cc = cl.get(os.path.basename(p)) or [-1, -1]
        out.append({"name": label or os.path.basename(p), "icon": icon, "thumb": thumb_of(p), "path": p, "px": xy[0], "py": xy[1], "cc": cc[0], "cr": cc[1],
                    "dir": os.path.isdir(p), "ord": od.get(os.path.basename(p), -1)})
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
            items = listing()
            print(json.dumps(items), flush=True)
            # (then the pictures: the icons first, the pictures as they come)
            paths = [it["path"] for it in items]
            seen = None
        # (and each time one of them is saved, which its folder does not
        # always tell, once it is done changing)
        now = [changed_ns(p) for p in paths]
        if now != seen:
            seen = None if any(settling(p) for p in paths) else now
            if fill_thumbs(paths):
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

def move(src, folder):
    import shutil
    d = os.path.realpath(desktop_dir())
    src, folder = os.path.realpath(src), os.path.realpath(folder)
    # only the desktop's own files, into one of its folders (never into itself)
    if os.path.dirname(src) != d or not os.path.isdir(folder) or folder == src or folder.startswith(src + os.sep):
        sys.exit("not moved: " + src)
    name = os.path.basename(src)
    dst = unique(folder, name, os.path.isdir(src))
    shutil.move(src, dst)
    # its kept place goes with it
    with locked():
        for f, load in ((POS, positions), (CELLS, cells)):
            v = load()
            if v.pop(name, None) is not None:
                save(f, v)

def rename(src, name):
    d = os.path.realpath(desktop_dir())
    src = os.path.realpath(src)
    name = name.strip()
    if os.path.dirname(src) != d or not os.path.lexists(src):
        sys.exit("not renamed: " + src)
    if not name or "/" in name or name in (".", "..") or "\0" in name:
        sys.exit("not a name: " + name)
    # a launcher: the name it shows (its Name, the localized ones dropped so
    # the new one shows in every language), its file left as it is
    if src.endswith(".desktop") and os.path.isfile(src):
        lines = open(src, encoding="utf-8").read().split("\n")
        out, group, done = [], None, False
        for ln in lines:
            t = ln.strip()
            if t.startswith("[") and t.endswith("]"):
                if group == "Desktop Entry" and not done:
                    out.append("Name=" + name)
                    done = True
                group = t[1:-1]
            elif group == "Desktop Entry" and (t.startswith("Name=") or t.startswith("Name[")):
                if not done and t.startswith("Name="):
                    out.append("Name=" + name)
                    done = True
                continue
            out.append(ln)
        if not done:
            out.append("Name=" + name)
        tmp = src + ".%d.tmp" % os.getpid()
        with open(tmp, "w", encoding="utf-8") as f:
            f.write("\n".join(out))
        os.chmod(tmp, os.stat(src).st_mode & 0o7777)
        os.replace(tmp, src)
        # (trusted again: GNOME asks a launcher whose file changed to be trusted anew)
        subprocess.run(["gio", "set", src, "metadata::trusted", "true"], capture_output=True)
        return
    old = os.path.basename(src)
    if old == name:
        return
    dst = os.path.join(d, name)
    if os.path.lexists(dst) and old.lower() != name.lower():
        sys.exit("taken: " + name)
    os.rename(src, dst)
    with locked():
        for f, load in ((POS, positions), (CELLS, cells)):
            v = load()
            if old in v:
                v[name] = v.pop(old)
                save(f, v)
        o = order()
        if old in o:
            save(ORDER, [name if n == old else n for n in o])
    print(dst)

def main(a):
    if not a or a[0] == "watch":
        watch()
    elif a[0] == "open":
        open_(a[1])
    elif a[0] == "trash":
        return subprocess.run(["gio", "trash", "--"] + a[1:]).returncode
    elif a[0] == "newfolder":
        d = desktop_dir()
        os.makedirs(d, exist_ok=True)
        n, k = "New Folder", 1
        while os.path.exists(os.path.join(d, n)):
            k += 1
            n = "New Folder %d" % k
        os.mkdir(os.path.join(d, n))
        print(os.path.join(d, n))
    elif a[0] == "rename":
        rename(a[1], a[2])
    elif a[0] == "files":
        d = desktop_dir()
        os.makedirs(d, exist_ok=True)
        subprocess.Popen(["gio", "open", d], start_new_session=True)
    elif a[0] == "place":
        place(a[1], a[2], a[3])
    elif a[0] == "cells":
        set_cells(a[1])
    elif a[0] == "copy":
        copy(a[1])
    elif a[0] == "paste":
        paste()
    elif a[0] == "order":
        set_order(a[1])
    elif a[0] == "take":
        # take JSON [DIR] [--at X Y STEP]
        rest = a[2:]
        at = None
        if "--at" in rest:
            k = rest.index("--at")
            at = [int(float(v)) for v in rest[k + 1:k + 4]]
            rest = rest[:k]
        take(a[1], rest[0] if rest else None, at=at if at and len(at) == 3 else None)
    elif a[0] == "move":
        move(a[1], a[2])
    elif a[0] == "add":
        add(a[1])
    elif a[0] == "list":
        print(json.dumps(listing()))

if __name__ == "__main__":
    main(sys.argv[1:])
