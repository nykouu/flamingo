#!/usr/bin/env python3
"""Flamingo Settings › Appearance › Theme › Tint Icons: the apps' icons in the
accent colour, everywhere (the shell, the app grid, file managers, Qt); and
the folders in the accent colour always, Tint Icons on or off (the owner's
choice, 2026-12-07), as Adwaita's folders are in its blue.

It makes an icon theme of its own, ~/.local/share/icons/Flamingo-Tinted, that
holds a tinted copy of every app's icon (the Icon= of each .desktop file, as
the chosen icon theme draws it, 256 px) and inherits that theme for the rest,
and sets it as the icon theme (org.gnome.desktop.interface icon-theme,
kdeglobals [Icons]). The theme chosen in Settings is kept in settings.conf
(icon_tint_base) and put back when tinting is turned off.

The tint is gentle: each icon's lightness mapped onto the accent (a dark
shade of it to a pale one), then laid half over the icon as it was, so its
own colours still show through. An icon drawn for it (an SVG with KDE's
colour-scheme stylesheet, <style id="current-color-scheme">, and its shapes'
ColorScheme-* classes: docs/icon-packs.md) is not tinted but recoloured as
KDE does it: the style's background, text and accent in place of the pack's
own, written as an SVG. Folders (the theme's folder*,
inode-directory, user-home and user-desktop) are recoloured entirely: every
colour to the accent's hue, as far from it as from the folder's own main
colour (its back), so a folder is drawn in the accent as Adwaita's is in its blue.

  python3 icon-tint.py apply     make it again (the accent or the icon theme changed):
                                 the folders, and the apps' icons with Tint Icons on
  python3 icon-tint.py off       Tint Icons off: the folders alone (the same as apply then)
  python3 icon-tint.py ensure    apply, unless the theme is already in use
  python3 icon-tint.py restyle   apply, if any icon was drawn for it (the style changed)
  python3 icon-tint.py remove    back to the chosen theme, nothing recoloured
"""
import configparser
import hashlib
import importlib.util
import io
import json
import os
import re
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
        if t.get("accent_custom"):
            return t["accent_custom"]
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


def tint_full(im, acc):
    """The whole icon in the accent. A coloured folder (Adwaita's blue, and
    most themes'): every colour turned to the accent's hue, its saturation
    and lightness moved as far as the folder's own main colour is from the
    accent, so its pale front and its stronger back stay as they were drawn.
    A grey one: its lightness mapped onto the accent (the middle tone the
    accent itself)."""
    import colorsys
    from PIL import Image
    ah, al, asat = colorsys.rgb_to_hls(*(v / 255 for v in acc))
    # (the folder's own main colour: of its coloured areas (a twentieth of
    # what is drawn or more), the darkest, its back: Adwaita's #438de6, its
    # pale front then stays paler than the accent)
    counts, total = {}, 0
    for n, (r, g, b, a) in im.getcolors(1 << 20) or []:
        if a > 200:
            total += n
            h, l, s_ = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
            if s_ > 0.35 and 0.15 < l < 0.9:
                c = counts.setdefault((round(h * 24) % 24, round(l * 10)), [0, 0.0, 0.0])
                c[0] += n
                c[1] += l * n
                c[2] += s_ * n
    big = [c for c in counts.values() if c[0] >= total * 0.05]
    if not big:
        return tint_grey(im, acc)
    n, lsum, ssum = min(big, key=lambda c: c[1] / c[0])
    rl, rs = lsum / n, ssum / n
    seen = {}

    def f(px):
        r, g, b, a = px
        if a == 0:
            return px
        got = seen.get((r, g, b))
        if got is None:
            h, l, s_ = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
            l2 = l * al / rl if l <= rl else al + (l - rl) * (1 - al) / (1 - rl)
            s2 = min(1.0, s_ * asat / rs) if rs > 0 else asat
            got = tuple(int(round(v * 255)) for v in colorsys.hls_to_rgb(ah, max(0, min(1, l2)), s2))
            seen[(r, g, b)] = got
        return got + (a,)
    out = im.copy()
    flat = getattr(im, "get_flattened_data", None) or im.getdata
    out.putdata([f(px) for px in flat()])
    canvas = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    canvas.paste(out, ((SIZE - out.width) // 2, (SIZE - out.height) // 2))
    return canvas


def tint_grey(im, acc):
    """A grey icon in the accent: its lightness, the middle tone of what is
    drawn the accent itself (darker toward a deep shade of it, lighter
    toward a pale one)."""
    from PIL import Image
    lo = tuple(c * 0.25 for c in acc)
    hi = tuple(c + (255 - c) * 0.75 for c in acc)
    alpha = im.getchannel("A")
    lum = im.convert("L")
    def flat(x):
        return (getattr(x, "get_flattened_data", None) or x.getdata)()
    seen = [v for v, a in zip(flat(lum), flat(alpha)) if a > 128]
    m = sorted(seen)[len(seen) // 2] if seen else 128
    m = min(max(m, 24), 231)

    def lut(c, lo_c, hi_c):
        return [int(round(lo_c + (c - lo_c) * v / m)) if v <= m else int(round(c + (hi_c - c) * (v - m) / (255 - m)))
                for v in range(256)]
    out = Image.merge("RGBA", [lum.point(lut(c, l, h)) for c, l, h in zip(acc, lo, hi)] + [alpha])
    canvas = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    canvas.paste(out, ((SIZE - out.width) // 2, (SIZE - out.height) // 2))
    return canvas


SCHEME = re.compile(r"(<style\b[^>]*\bid\s*=\s*[\"']current-color-scheme[\"'][^>]*>)(.*?)(</style>)", re.S)


def read_svg(path):
    """An SVG's text (.svgz unpacked), or None for any other picture."""
    if path.endswith(".svgz"):
        import gzip
        try:
            return gzip.open(path).read().decode("utf-8", "replace")
        except OSError:
            return None
    if path.endswith(".svg"):
        try:
            return open(path, encoding="utf-8", errors="replace").read()
        except OSError:
            return None
    return None


def scheme_colors(acc_hex):
    """KDE's colour-scheme classes in the style's colours (as kiconthemes'
    KIconColors::stylesheet names them): Background the window's, Text its
    text, Highlight and Accent the accent."""
    p = {}
    try:
        spec = importlib.util.spec_from_file_location("adapt_apps", os.path.join(HERE, "adapt-apps.py"))
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        p = m.palette()
        hue = lambda h: m.pick(p, h)
    except Exception:
        hue = lambda h: {"green": "#2ec27e", "yellow": "#e5a50a", "red": "#e01b24"}[h]
    dark = p.get("dark", gget("org.gnome.desktop.interface", "color-scheme") == "prefer-dark")
    bg = p.get("bg") or ("#222226" if dark else "#fafafb")
    fg = p.get("fg") or ("#ffffff" if dark else "#333338")
    on_acc = p.get("accent_fg") or "#ffffff"
    return {"Text": fg, "Background": bg, "Highlight": acc_hex, "HighlightedText": on_acc,
            "PositiveText": hue("green"), "NeutralText": hue("yellow"), "NegativeText": hue("red"),
            "Accent": acc_hex}


def recolor_svg(text, colors):
    """The SVG with its colour-scheme stylesheet replaced by the style's (as
    KDE's KIconLoaderPrivate::processSvg does), or None if it has none."""
    if not SCHEME.search(text):
        return None
    css = "".join(".ColorScheme-%s { color:%s; }\n" % kv for kv in colors.items())
    return SCHEME.sub(lambda m: m.group(1) + css + m.group(3), text, count=1)


FOLDER = re.compile(r"^(folder(-[a-z0-9_-]+)?|inode-directory|user-home|user-desktop)$")
NETWORK = re.compile(r"^network(-[a-z0-9_-]+)?$")
ALIAS = {}          # a name tinted from another's picture (folder_icons)


def folder_icons(ip, themes):
    """The folder icons the themes have (not the symbolic ones, which follow
    the text's colour)."""
    names = set()
    for t in themes:
        for n in ip.index(t):
            if n.endswith("-symbolic"):
                continue
            if FOLDER.match(n):
                names.add(n)
            elif NETWORK.match(n):
                # (a network place drawn as a folder: Adwair's network-server
                # and network-workgroup are links to folder-network-*, which
                # were tinted while the names the file managers ask for were
                # not: 2026-12-12. Its folder-network-* is what is tinted: the
                # name alone can find another context's picture first)
                src = ip.find(n, SIZE, themes)
                if ip.find("folder-" + n, SIZE, themes):
                    names.add(n)
                    ALIAS[n] = "folder-" + n
                elif src and FOLDER.match(os.path.splitext(os.path.basename(os.path.realpath(src)))[0]):
                    names.add(n)
    return sorted(names)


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
    colors = scheme_colors(acc_hex)
    for sub in ("apps", "places"):
        os.makedirs(os.path.join(DEST, "256x256", sub), exist_ok=True)
        os.makedirs(os.path.join(DEST, "scalable", sub), exist_ok=True)
    # what was made, and from what: kept when nothing changed
    man_path = os.path.join(DEST, "manifest.json")
    try:
        old = json.load(open(man_path))
    except (OSError, ValueError):
        old = {}
    man = {}
    wrote = {}
    made = 0
    # (the apps' icons only with Tint Icons on; the folders always)
    apps = conf_get("icon_tint") == "1"
    jobs = [(n, "apps") for n in app_icons()] if apps else []
    folders = folder_icons(ip, themes)
    jobs += [(n, "places") for n in folders if n not in dict(jobs)]
    for name, sub in jobs:
        src = ip.find(ALIAS.get(name, name), SIZE, themes)
        if not src:
            continue
        try:
            st = os.stat(src)
        except OSError:
            continue
        full = sub == "places"
        # (drawn for it: recoloured, an SVG; else tinted, a PNG)
        svg = read_svg(src)
        svg = recolor_svg(svg, colors) if svg else None
        how = "scheme:" + json.dumps(colors, sort_keys=True) if svg else ("full4" if full else "")
        key = hashlib.sha1(("%s|%d|%s|%s|%s" % (src, st.st_mtime_ns, acc_hex, STRENGTH, how)).encode()).hexdigest()
        out = os.path.join(DEST, "scalable", sub, name + ".svg") if svg else os.path.join(DEST, "256x256", sub, name + ".png")
        man[name] = key
        wrote[(sub, name)] = out
        if old.get(name) == key and os.path.exists(out):
            continue
        try:
            if svg:
                with open(out, "w", encoding="utf-8") as f:
                    f.write(svg)
            else:
                (tint_full if full else tint)(load(src), acc).save(out)
            made += 1
        except Exception as e:
            print("skipped %s: %s" % (name, e), file=sys.stderr)
            man.pop(name, None)
            wrote.pop((sub, name), None)
    # (what is no longer made, and a name's other kind: drawn for it now or no longer)
    for size, ext in (("256x256", ".png"), ("scalable", ".svg")):
        for sub in ("apps", "places"):
            folder = os.path.join(DEST, size, sub)
            for f in os.listdir(folder):
                if f.endswith(ext) and wrote.get((sub, f[:-len(ext)])) != os.path.join(folder, f):
                    os.remove(os.path.join(folder, f))
    json.dump(man, open(man_path, "w"))
    cp = configparser.ConfigParser(interpolation=None)
    cp.optionxform = str
    cp["Icon Theme"] = {"Name": "Flamingo Tinted", "Comment": ("The apps' icons and folders of %s in the accent colour" if apps else "The folders of %s in the accent colour") % base,
                        "Inherits": ",".join(dict.fromkeys([base, "Adwaita", "hicolor", "breeze"])),
                        "Hidden": "true",
                        "Directories": "256x256/apps,256x256/places,scalable/apps,scalable/places"}
    cp["256x256/apps"] = {"Size": "256", "MinSize": "8", "MaxSize": "512", "Context": "Applications", "Type": "Scalable"}
    cp["256x256/places"] = {"Size": "256", "MinSize": "8", "MaxSize": "512", "Context": "Places", "Type": "Scalable"}
    cp["scalable/apps"] = {"Size": "256", "MinSize": "8", "MaxSize": "512", "Context": "Applications", "Type": "Scalable"}
    cp["scalable/places"] = {"Size": "256", "MinSize": "8", "MaxSize": "512", "Context": "Places", "Type": "Scalable"}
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
    kde_reload()
    print("ok %d tinted, %d made now" % (len(man), made))


def kde_reload():
    """KDE's programs (and Plasma's) find their icons again: the theme keeps
    its name while its files are made anew, so their icon cache is told
    (KIconLoader's iconChanged, KGlobalSettings' IconChanged)."""
    for cmd in (["gdbus", "emit", "--session", "--object-path", "/KIconLoader", "--signal",
                 "org.kde.KIconLoader.iconChanged", "0"],
                ["gdbus", "emit", "--session", "--object-path", "/KGlobalSettings", "--signal",
                 "org.kde.KGlobalSettings.notifyChange", "4", "0"]):
        try:
            subprocess.run(cmd, capture_output=True, timeout=5)
        except Exception:
            pass
    # (the icon cache KIconLoader keeps on disk, which holds the old pictures)
    cache = os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.join(HOME, ".cache"), "icon-cache.kcache")
    try:
        os.remove(cache)
    except OSError:
        pass


def restyle():
    """The style changed (tools/theme.py): the icons drawn for it
    (scalable/, recoloured) take its colours; nothing to do without any."""
    for sub in ("apps", "places"):
        d = os.path.join(DEST, "scalable", sub)
        if os.path.isdir(d) and any(f.endswith(".svg") for f in os.listdir(d)):
            return apply()
    print("ok")


def ensure():
    if gget("org.gnome.desktop.interface", "icon-theme") != NAME or not os.path.isfile(os.path.join(DEST, "index.theme")):
        apply()
    else:
        print("ok")


def remove():
    base = conf_get("icon_tint_base") or "Adwaita"
    if gget("org.gnome.desktop.interface", "icon-theme") == NAME:
        gset("org.gnome.desktop.interface", "icon-theme", base)
        kde_icons(base)
        kde_reload()
    if os.path.isdir(DEST):
        shutil.rmtree(DEST)
    print("ok")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "apply"
    # one at a time: Settings' retint and theme.py's restyle can cross
    import fcntl
    lock = open(os.path.join(os.environ.get("XDG_RUNTIME_DIR") or "/tmp", "flamingo-icon-tint.lock"), "w")
    fcntl.flock(lock, fcntl.LOCK_EX)
    {"apply": apply, "off": apply, "ensure": ensure, "restyle": restyle,
     "remove": remove}.get(cmd, lambda: sys.exit("unknown: " + cmd))()
