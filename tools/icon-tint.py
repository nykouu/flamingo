#!/usr/bin/env python3
"""Flamingo Settings › Appearance › Theme › Tint Icons: the apps' icons in the
accent colour, everywhere (the shell, the app grid, file managers, Qt).

It makes an icon theme of its own, ~/.local/share/icons/Flamingo-Tinted, that
holds a tinted copy of every app's icon (the Icon= of each .desktop file, as
the chosen icon theme draws it, 256 px) and inherits that theme for the rest,
and sets it as the icon theme (org.gnome.desktop.interface icon-theme,
kdeglobals [Icons]). The theme chosen in Settings is kept in settings.conf
(icon_tint_base) and put back when tinting is turned off.

The tint is gentle: each icon's lightness mapped onto the accent (a dark
shade of it to a pale one), then laid half over the icon as it was, so its
own colours still show through.

  python3 icon-tint.py apply     make it again (the accent or the icon theme changed)
  python3 icon-tint.py off       back to the chosen theme
"""
import configparser
import hashlib
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
HOME = os.path.expanduser("~")
CONF = os.environ.get("XDG_CONFIG_HOME") or os.path.join(HOME, ".config")
DATA_HOME = os.environ.get("XDG_DATA_HOME") or os.path.join(HOME, ".local", "share")
NAME = "Flamingo-Tinted"
DEST = os.path.join(DATA_HOME, "icons", NAME)
SIZE = 256
STRENGTH = 0.5          # how much of the accent version (the rest: the icon itself)
GNOME = {"blue": "#3584e4", "teal": "#2190a4", "green": "#3a944a", "yellow": "#c88800", "orange": "#ed5b00",
         "red": "#e62d42", "pink": "#d56199", "purple": "#9141ac", "slate": "#6f8396"}


def gget(schema, key):
    try:
        return subprocess.run(["gsettings", "get", schema, key], capture_output=True, text=True,
                              timeout=5).stdout.strip().strip("'")
    except Exception:
        return ""


def gset(schema, key, value):
    subprocess.run(["gsettings", "set", schema, key, value], capture_output=True, timeout=5)


def conf(cmd, *args):
    r = subprocess.run([sys.executable, os.path.join(HERE, "flamingo-conf.py"), cmd, *args],
                       capture_output=True, text=True)
    return r.stdout


def conf_get(key):
    for line in conf("get-all").splitlines():
        k, _, v = line.partition("=")
        if k.strip() == key:
            return v.strip()
    return ""


def accent():
    try:
        t = json.load(open(os.path.join(CONF, "flamingo", "theme.json")))
        a = (t.get("roles") or {}).get("accent")
        if t.get("id") not in (None, "", "default", "light", "dark") and a:
            return a
    except (OSError, ValueError):
        pass
    return GNOME.get(gget("org.gnome.desktop.interface", "accent-color") or "blue", GNOME["blue"])


def hexrgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def icon_path():
    spec = importlib.util.spec_from_file_location("icon_path", os.path.join(HERE, "icon-path.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def app_icons():
    """The Icon= of every .desktop file (names, not paths)."""
    dirs = [DATA_HOME] + (os.environ.get("XDG_DATA_DIRS") or "").split(":") + ["/usr/local/share", "/usr/share",
           os.path.join(DATA_HOME, "flatpak", "exports", "share"), "/var/lib/flatpak/exports/share"]
    names = set()
    for d in dict.fromkeys(x for x in dirs if x):
        base = os.path.join(d, "applications")
        for root, _dirs, files in os.walk(base):
            for f in files:
                if not f.endswith(".desktop"):
                    continue
                try:
                    for line in open(os.path.join(root, f), errors="replace"):
                        if line.startswith("Icon="):
                            n = line[5:].strip()
                            if n and os.sep not in n:
                                names.add(n)
                            break
                        if line.startswith("[") and not line.startswith("[Desktop Entry]"):
                            break
                except OSError:
                    pass
    return sorted(names)


def load(path):
    """The icon as a 256 px RGBA picture (Pillow): GdkPixbuf reads SVG and PNG
    alike; rsvg-convert for an SVG where it cannot."""
    from PIL import Image
    try:
        import gi
        gi.require_version("GdkPixbuf", "2.0")
        from gi.repository import GdkPixbuf
        pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(path, SIZE, SIZE, True)
        ok, buf = pb.save_to_bufferv("png", [], [])
        if ok:
            return Image.open(io.BytesIO(buf)).convert("RGBA")
    except Exception:
        pass
    if path.endswith(".svg") and shutil.which("rsvg-convert"):
        r = subprocess.run(["rsvg-convert", "-w", str(SIZE), "-h", str(SIZE), "-a", path], capture_output=True)
        if r.returncode == 0:
            return Image.open(io.BytesIO(r.stdout)).convert("RGBA")
    im = Image.open(path).convert("RGBA")
    im.thumbnail((SIZE, SIZE))
    return im


def tint(im, acc):
    from PIL import Image, ImageOps
    r, g, b = acc
    lo = (int(r * 0.22), int(g * 0.22), int(b * 0.22))
    hi = (int(r + (255 - r) * 0.82), int(g + (255 - g) * 0.82), int(b + (255 - b) * 0.82))
    alpha = im.getchannel("A")
    grey = ImageOps.autocontrast(im.convert("L"), cutoff=1)
    out = ImageOps.colorize(grey, black=lo, white=hi, mid=acc).convert("RGBA")
    out.putalpha(alpha)
    out = Image.blend(im, out, STRENGTH)
    canvas = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    canvas.paste(out, ((SIZE - out.width) // 2, (SIZE - out.height) // 2))
    return canvas


def kde_icons(theme):
    spec = importlib.util.spec_from_file_location("theme_assets", os.path.join(HERE, "theme-assets.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    m.kde_icons(theme)


def base_theme():
    cur = gget("org.gnome.desktop.interface", "icon-theme")
    if cur and cur != NAME:
        return cur
    return conf_get("icon_tint_base") or "Adwaita"


def apply():
    base = base_theme()
    conf("set", "icon_tint_base", base)
    acc_hex = accent()
    acc = hexrgb(acc_hex)
    ip = icon_path()
    ip.theme_name = lambda: base
    themes = ip.chain()
    os.makedirs(os.path.join(DEST, "256x256", "apps"), exist_ok=True)
    # what was made, and from what: kept when nothing changed
    man_path = os.path.join(DEST, "manifest.json")
    try:
        old = json.load(open(man_path))
    except (OSError, ValueError):
        old = {}
    man = {}
    made = 0
    for name in app_icons():
        src = ip.find(name, SIZE, themes)
        if not src:
            continue
        try:
            st = os.stat(src)
        except OSError:
            continue
        key = hashlib.sha1(("%s|%d|%s|%s" % (src, st.st_mtime_ns, acc_hex, STRENGTH)).encode()).hexdigest()
        out = os.path.join(DEST, "256x256", "apps", name + ".png")
        man[name] = key
        if old.get(name) == key and os.path.exists(out):
            continue
        try:
            tint(load(src), acc).save(out)
            made += 1
        except Exception as e:
            print("skipped %s: %s" % (name, e), file=sys.stderr)
            man.pop(name, None)
    for f in os.listdir(os.path.join(DEST, "256x256", "apps")):
        if f.endswith(".png") and f[:-4] not in man:
            os.remove(os.path.join(DEST, "256x256", "apps", f))
    json.dump(man, open(man_path, "w"))
    cp = configparser.ConfigParser(interpolation=None)
    cp.optionxform = str
    cp["Icon Theme"] = {"Name": "Flamingo Tinted", "Comment": "The apps' icons of %s in the accent colour" % base,
                        "Inherits": ",".join(dict.fromkeys([base, "Adwaita", "hicolor"])),
                        "Hidden": "true", "Directories": "256x256/apps"}
    cp["256x256/apps"] = {"Size": "256", "MinSize": "8", "MaxSize": "512", "Context": "Applications", "Type": "Scalable"}
    with open(os.path.join(DEST, "index.theme"), "w") as f:
        cp.write(f, space_around_delimiters=False)
    # GTK caches what a theme holds: tell it the theme changed
    if shutil.which("gtk-update-icon-cache"):
        subprocess.run(["gtk-update-icon-cache", "-f", "-q", DEST], capture_output=True)
    if gget("org.gnome.desktop.interface", "icon-theme") == NAME:
        # (the same name again would not be noticed: away and back)
        gset("org.gnome.desktop.interface", "icon-theme", base)
    gset("org.gnome.desktop.interface", "icon-theme", NAME)
    kde_icons(NAME)
    print("ok %d tinted, %d made now" % (len(man), made))


def off():
    base = conf_get("icon_tint_base") or "Adwaita"
    if gget("org.gnome.desktop.interface", "icon-theme") == NAME:
        gset("org.gnome.desktop.interface", "icon-theme", base)
        kde_icons(base)
    if os.path.isdir(DEST):
        shutil.rmtree(DEST)
    print("ok")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "apply"
    {"apply": apply, "off": off}.get(cmd, lambda: sys.exit("unknown: " + cmd))()
