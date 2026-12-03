#!/usr/bin/env python3
"""Flamingo Settings › Appearance › Theme: the icon, cursor, sound and boot
(Plymouth) themes installed, and which one is in use.

  theme-assets.py list KIND      JSON {current, items: [{id, name}]}
                                 KIND: icons, cursors, sounds, plymouth, sddm
  theme-assets.py folder KIND    opens the folder its themes go in (the user's own,
                                 made if missing; Plymouth's: the system's)
  theme-assets.py set KIND ID    use it:
     icons     org.gnome.desktop.interface icon-theme, and kdeglobals [Icons]
               Theme (Qt programs)
     cursors   org.gnome.desktop.interface cursor-theme, then cursor-theme.py
               (pleamar-wm's pointer reads it at the next login)
     sounds    org.gnome.desktop.sound theme-name (the shell's sounds follow:
               tools/sound-path.py)
     plymouth  pkexec plymouth-set-default-theme -R ID (asks for the password,
               rebuilds the initramfs; seen at the next boot). Prints when done.
     sddm      the login screen's theme: pkexec writes [Theme] Current=ID to
               /etc/sddm.conf.d/flamingo-theme.conf (seen at the next login).
               `list sddm` says whether SDDM is the display manager here
               ("active"): another one (GDM, Plasma Login Manager…) does not
               read SDDM's themes.
"""
import json
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
HOME = os.path.expanduser("~")
DATA = [os.environ.get("XDG_DATA_HOME") or os.path.join(HOME, ".local", "share")] + \
    (os.environ.get("XDG_DATA_DIRS") or "").split(":") + ["/usr/local/share", "/usr/share"]
DATA = [d for i, d in enumerate(DATA) if d and d not in DATA[:i]]
CONF = os.environ.get("XDG_CONFIG_HOME") or os.path.join(HOME, ".config")


def gget(schema, key):
    try:
        out = subprocess.run(["gsettings", "get", schema, key], capture_output=True, text=True, timeout=5).stdout
        return out.strip().strip("'")
    except Exception:
        return ""


def gset(schema, key, value):
    subprocess.run(["gsettings", "set", schema, key, value], capture_output=True, timeout=5)


def index(path):
    """index.theme's [Icon Theme] / [Sound Theme] keys."""
    keys = {}
    try:
        sec = None
        for line in open(os.path.join(path, "index.theme"), errors="replace"):
            line = line.strip()
            m = re.match(r"^\[(.+)\]$", line)
            if m:
                sec = m.group(1)
                continue
            if sec in ("Icon Theme", "Sound Theme", "X-GNOME-Metatheme") and "=" in line:
                k, _, v = line.partition("=")
                keys.setdefault(k.strip(), v.strip())
    except OSError:
        pass
    return keys


def folders(sub):
    roots = [os.path.join(d, sub) for d in DATA]
    if sub == "icons":
        roots = [os.path.join(HOME, ".icons")] + roots
    seen = {}
    for r in roots:
        try:
            names = sorted(os.listdir(r))
        except OSError:
            continue
        for n in names:
            p = os.path.join(r, n)
            if os.path.isdir(p):
                seen.setdefault(n, []).append(p)
    return seen


def icons():
    out = []
    for n, ps in folders("icons").items():
        # (a folder of the same name earlier in the path can be a cursor theme alone)
        ps = [p for p in ps if index(p).get("Directories")]
        if n in ("default", "hicolor", "locolor") or not ps:
            continue
        k = index(ps[0])
        # (Adwaita says Hidden, but it is GNOME's own and the default)
        if not k.get("Directories") or (k.get("Hidden", "").lower() == "true" and n != "Adwaita"):
            continue
        out.append({"id": n, "name": k.get("Name") or n})
    return out


def cursors():
    out = []
    for n, ps in folders("icons").items():
        ps = [p for p in ps if os.path.isdir(os.path.join(p, "cursors"))]
        if n == "default" or not ps:
            continue
        out.append({"id": n, "name": index(ps[0]).get("Name") or n})
    return out


def sounds():
    out = []
    for n, ps in folders("sounds").items():
        ps = [p for p in ps if os.path.isfile(os.path.join(p, "index.theme"))]
        if not ps:
            continue
        k = index(ps[0])
        if k.get("Hidden", "").lower() == "true":
            continue
        out.append({"id": n, "name": k.get("Name") or n})
    return out


def plymouth():
    if not shutil.which("plymouth-set-default-theme"):
        return None, []
    try:
        cur = subprocess.run(["plymouth-set-default-theme"], capture_output=True, text=True, timeout=10).stdout.strip()
        ids = subprocess.run(["plymouth-set-default-theme", "-l"], capture_output=True, text=True, timeout=10).stdout.split()
    except Exception:
        return None, []
    out = []
    for i in ids:
        name = i
        for base in ("/usr/share/plymouth/themes", "/usr/local/share/plymouth/themes"):
            f = os.path.join(base, i, i + ".plymouth")
            try:
                for line in open(f, errors="replace"):
                    if line.startswith("Name="):
                        name = line.partition("=")[2].strip() or i
                        break
            except OSError:
                pass
        out.append({"id": i, "name": name})
    return cur, out


def kde_icons(theme):
    path = os.path.join(CONF, "kdeglobals")
    try:
        lines = open(path).read().splitlines()
    except OSError:
        lines = []
    out, sec, done = [], None, False
    for l in lines:
        m = re.match(r"^\[(.+)\]\s*$", l)
        if m:
            if sec == "Icons" and not done:
                out.append("Theme=" + theme)
                done = True
            sec = m.group(1)
        elif sec == "Icons" and l.partition("=")[0].strip() == "Theme":
            if not done:
                out.append("Theme=" + theme)
                done = True
            continue
        out.append(l)
    if not done:
        if sec == "Icons":
            out.append("Theme=" + theme)
        else:
            out += ["", "[Icons]", "Theme=" + theme]
    with open(path, "w") as f:
        f.write("\n".join(out) + "\n")


def conf_get(key):
    out = subprocess.run([sys.executable, os.path.join(HERE, "flamingo-conf.py"), "get-all"],
                         capture_output=True, text=True).stdout
    for line in out.splitlines():
        k, _, v = line.partition("=")
        if k.strip() == key:
            return v.strip()
    return ""


FOLDERS = {"icons": os.path.join(DATA[0], "icons"), "cursors": os.path.join(DATA[0], "icons"),
           "sounds": os.path.join(DATA[0], "sounds"), "plymouth": "/usr/share/plymouth/themes",
           "sddm": "/usr/share/sddm/themes"}


def sddm_conf_current():
    """[Theme] Current= as SDDM reads it: its defaults (/usr/lib/sddm/sddm.conf.d),
    then /etc/sddm.conf.d and /etc/sddm.conf, the last one saying it winning."""
    files = []
    for d in ("/usr/lib/sddm/sddm.conf.d", "/etc/sddm.conf.d"):
        try:
            files += sorted(os.path.join(d, f) for f in os.listdir(d) if f.endswith(".conf"))
        except OSError:
            pass
    files.append("/etc/sddm.conf")
    cur = ""
    for f in files:
        sect = ""
        try:
            for line in open(f, errors="replace"):
                line = line.strip()
                if line.startswith("["):
                    sect = line.strip("[]")
                elif sect == "Theme" and line.startswith("Current="):
                    cur = line.split("=", 1)[1].strip()
        except OSError:
            pass
    return cur


def sddm():
    """(current, items, active): the themes in SDDM's theme folders, and
    whether SDDM is the display manager (display-manager.service)."""
    try:
        dm = os.path.basename(os.path.realpath("/etc/systemd/system/display-manager.service"))
    except OSError:
        dm = ""
    active = dm == "sddm.service"
    items = []
    for base in ("/usr/share/sddm/themes", "/usr/local/share/sddm/themes"):
        try:
            names = sorted(os.listdir(base))
        except OSError:
            continue
        for i in names:
            meta = os.path.join(base, i, "metadata.desktop")
            if not os.path.isfile(meta):
                continue
            name = i
            try:
                for line in open(meta, errors="replace"):
                    if line.startswith("Name="):
                        name = line.split("=", 1)[1].strip() or i
                        break
            except OSError:
                pass
            if not any(x["id"] == i for x in items):
                items.append({"id": i, "name": name})
    return sddm_conf_current(), items, active


def listing(kind):
    if kind == "icons":
        items, cur = icons(), gget("org.gnome.desktop.interface", "icon-theme")
        # Tint Icons' own theme stands for the one chosen (tools/icon-tint.py)
        items = [i for i in items if i["id"] != "Flamingo-Tinted"]
        if cur == "Flamingo-Tinted":
            cur = conf_get("icon_tint_base") or cur
    elif kind == "cursors":
        items, cur = cursors(), gget("org.gnome.desktop.interface", "cursor-theme")
    elif kind == "sounds":
        items, cur = sounds(), gget("org.gnome.desktop.sound", "theme-name")
    elif kind == "plymouth":
        cur, items = plymouth()
    elif kind == "sddm":
        cur, items, active = sddm()
        items.sort(key=lambda x: x["name"].lower())
        return {"kind": kind, "current": cur, "items": items[:64], "installed": bool(items), "active": active}
    else:
        sys.exit("unknown: " + kind)
    items.sort(key=lambda x: x["name"].lower())
    return {"kind": kind, "current": cur or "", "items": items[:64], "installed": kind != "plymouth" or cur is not None}


def main(a):
    if len(a) >= 2 and a[0] == "folder" and a[1] in FOLDERS:
        d = FOLDERS[a[1]]
        if a[1] not in ("plymouth", "sddm"):
            os.makedirs(d, exist_ok=True)
        subprocess.Popen(["gio", "open", d], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    elif len(a) >= 2 and a[0] == "list":
        print(json.dumps(listing(a[1])))
    elif len(a) >= 3 and a[0] == "set":
        kind, tid = a[1], a[2]
        if not re.match(r"^[\w.+@-][\w .+@-]*$", tid):
            sys.exit("bad name")
        if kind == "icons" and conf_get("icon_tint") == "1":
            # tinted: the new one is what gets tinted
            subprocess.run([sys.executable, os.path.join(HERE, "flamingo-conf.py"), "set", "icon_tint_base", tid])
            r = subprocess.run([sys.executable, os.path.join(HERE, "icon-tint.py"), "apply"])
            sys.exit(r.returncode)
        elif kind == "icons":
            gset("org.gnome.desktop.interface", "icon-theme", tid)
            kde_icons(tid)
        elif kind == "cursors":
            gset("org.gnome.desktop.interface", "cursor-theme", tid)
            subprocess.run([sys.executable, os.path.join(HERE, "cursor-theme.py")], capture_output=True)
        elif kind == "sounds":
            gset("org.gnome.desktop.sound", "theme-name", tid)
        elif kind == "plymouth":
            r = subprocess.run(["pkexec", "plymouth-set-default-theme", "-R", tid])
            sys.exit(r.returncode)
        elif kind == "sddm":
            if tid not in [x["id"] for x in sddm()[1]]:
                sys.exit("no such theme: " + tid)
            # (the name goes in as an argument, never into the script)
            r = subprocess.run(["pkexec", "sh", "-c",
                                'mkdir -p /etc/sddm.conf.d && printf "[Theme]\\nCurrent=%s\\n" "$1" > /etc/sddm.conf.d/flamingo-theme.conf',
                                "sh", tid])
            sys.exit(r.returncode)
        else:
            sys.exit("unknown: " + kind)
        print("ok")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
