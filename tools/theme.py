#!/usr/bin/env python3
"""Flamingo: themes for the whole desktop — the shell, GTK 4, GTK 3 and Qt.

The palettes are Rewaita's (https://github.com/SwordPuffin/Rewaita,
src/themes/dark and light, GPL-3.0), kept in themes/rewaita.json; "Adaptive"
is made from the wallpaper by matugen (Material You). A theme is applied the
way Rewaita applies it, plus Qt and the shell:

  GTK 4 / libadwaita  ~/.config/gtk-4.0/flamingo-theme.css: the theme's CSS
                      (libadwaita's --window-bg-color… variables) and the accent
  GTK 3               ~/.config/gtk-3.0/flamingo-theme.css: Rewaita's GTK 3
                      template (themes/gtk3-template.css) filled with the theme
  (both imported by one line of gtk.css that this owns: the rest of the file
   is left as it is)
  Qt (KDE's colours)  the [Colors:*] and [WM] colours of ~/.config/kdeglobals,
                      which KDE programs read in any session; what they were
                      is kept in ~/.config/flamingo/replaced-kdeglobals.json
                      and put back by `theme.py kde-restore`
  the shell, Settings ~/.config/flamingo/theme.json: the roles as colours
                      (logic/prefs.luau and settings/appearance.luau read it)
  color-scheme        prefer-dark or prefer-light, as the theme is

The accents: each palette's own, as its authors publish them (themes/
accents.json: Catppuccin's fourteen, Dracula's seven…); a palette without a
list there takes the distinct, readable colours of its Rewaita palette.
Adaptive and Zorin OS have one, their own. ACCENT names one of the palette's
(as theme.json's accent_names say) or one of GNOME's nine, which takes the
palette's nearest in hue.

Flatpak programs see the same: read access to ~/.config/gtk-4.0, gtk-3.0 and
kdeglobals, and QT_QPA_PLATFORMTHEME=kde (flatpak override --user, once). Qt
programs outside Flatpak read kdeglobals through KDE's platform theme, which
pleamar-wm's session loads when QT_QPA_PLATFORMTHEME=kde is in
~/.config/uwsm/env-pleamar (one line, written here; read at login).

  python3 theme.py list                      the themes, as JSON (with a preview each)
  python3 theme.py apply ID ACCENT [WALL]    apply one (ID: a theme's id, adaptive,
                                             or default to take the theme off)
  python3 theme.py current                   theme.json
  python3 theme.py toggle [WALL]             Dark Style: the theme's other variant
                                             (Catppuccin Mocha ↔ Latte…), or GNOME's
                                             style when it has none ({"id": "default",
                                             "dark": …})
  python3 theme.py live                      with no theme on: GTK 3 and Qt take
                                             Adwaita's colours for the color-scheme
                                             and accent-color in use (prints
                                             "default", or "theme" and does nothing)
  python3 theme.py kde-restore               give kdeglobals its own colours back

Running programs follow every change without being started again: GTK 4 and
3 re-read their CSS when org.gnome.desktop.a11y.interface high-contrast flips
(reload_gtk, as Rewaita does; libadwaita follows color-scheme and
accent-color by itself), and Qt programs on KDE's platform theme read
kdeglobals again when KGlobalSettings.notifyChange (palette) is sent, as
Plasma's colour settings do (kde_notify).
"""
import fcntl
import json
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
ROOT = os.path.dirname(HERE)
HOME = os.path.expanduser("~")
CONF = os.path.join(HOME, ".config")
FLAMINGO = os.path.join(CONF, "flamingo")
STATE = os.path.join(FLAMINGO, "theme.json")
KDE_BACKUP = os.path.join(FLAMINGO, "replaced-kdeglobals.json")
CACHE = os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.join(HOME, ".cache"), "flamingo")
PREVIEWS = os.path.join(CACHE, "theme-previews")
ACCENTS = ["blue", "teal", "green", "yellow", "orange", "red", "pink", "purple", "slate"]
ACCENT_KEYS = ["blue-1", "blue-2", "green-1", "yellow-1", "orange-1", "red-1", "purple-1", "purple-2", "dark-1"]
GNOME_HEX = {"blue": "#3584e4", "teal": "#2190a4", "green": "#3a944a", "yellow": "#c88800", "orange": "#ed5b00",
             "red": "#e62d42", "pink": "#d56199", "purple": "#9141ac", "slate": "#6f8396"}
# a palette without a list of its own: these of its keys, the distinct readable ones
FALLBACK = [("Blue", "blue-1"), ("Teal", "blue-2"), ("Green", "green-1"), ("Yellow", "yellow-1"), ("Orange", "orange-1"),
            ("Red", "red-1"), ("Pink", "purple-1"), ("Purple", "purple-2"), ("Slate", "dark-1"), ("Light Blue", "blue-3"),
            ("Light Green", "green-3"), ("Gold", "yellow-3"), ("Amber", "orange-3"), ("Crimson", "red-3"),
            ("Violet", "purple-3"), ("Brown", "brown-1")]
MAX_ACCENTS = 16
IMPORT = '@import url("flamingo-theme.css"); /* Flamingo theme (tools/theme.py) */'


def load_themes():
    """Rewaita's palettes, then Zorin OS's (zorin.json: its gtk-4.0 colours,
    one accent each, so no palette of accents)."""
    with open(os.path.join(ROOT, "themes", "rewaita.json")) as f:
        out = [dict(t, family="rewaita") for t in json.load(f)["themes"]]
    # palettes set out the same way, Rewaita has none of: Everblush
    # (everblush.json); in among Rewaita's, by name
    for extra_file in ("everblush.json",):
        try:
            with open(os.path.join(ROOT, "themes", extra_file)) as f:
                out += [dict(t, family="rewaita") for t in json.load(f)["themes"]]
        except OSError:
            pass
    out.sort(key=lambda t: t["id"])
    try:
        with open(os.path.join(ROOT, "themes", "zorin.json")) as f:
            for t in json.load(f)["themes"]:
                out.append(dict(t, family="zorin", css=None))
    except OSError:
        pass
    # Ubuntu's Yaru (yaru.json: its GTK 4 colours, and its accents under
    # GNOME's nine names, so they are a palette like Rewaita's)
    try:
        with open(os.path.join(ROOT, "themes", "yaru.json")) as f:
            for t in json.load(f)["themes"]:
                out.append(dict(t, family="yaru", css=None))
    except OSError:
        pass
    return out


_EXTRA = None


def extra():
    global _EXTRA
    if _EXTRA is None:
        try:
            _EXTRA = json.load(open(os.path.join(ROOT, "themes", "accents.json")))
        except (OSError, ValueError):
            _EXTRA = {}
    return _EXTRA


def contrast(a, b):
    la, lb = lum(a), lum(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def palette_accents(t, c):
    """[[name, hex], …] of a palette theme."""
    own = extra().get("accents", {}).get(t["id"])
    if own:
        return [list(x) for x in own][:MAX_ACCENTS]
    out = []
    bg = c["window-bg-color"]
    for name, key in FALLBACK:
        h = c.get(key)
        if not h or contrast(h, bg) < 1.6:
            continue
        rgb = hex_rgb(h)
        if any(sum((rgb[i] - hex_rgb(o)[i]) ** 2 for i in range(3)) ** 0.5 < 48 for _, o in out):
            continue
        out.append([name, h])
    return out[:MAX_ACCENTS] or [["Blue", c.get("blue-1", "#3584e4")]]


def hls(h):
    import colorsys
    r, g, b = (v / 255 for v in hex_rgb(h))
    return colorsys.rgb_to_hls(r, g, b)


def pick_accent(accents, want):
    """The index of WANT among ACCENTS ([[name, hex]]): by name, else the
    nearest in hue to GNOME's accent of that name (slate: the greyest)."""
    # "Mauve/purple": the palette's Mauve if it has one, else nearest GNOME's purple
    parts = [x.strip().lower() for x in (want or "").split("/") if x.strip()]
    for w in parts:
        for i, (n, _) in enumerate(accents):
            if n.lower() == w:
                return i
    w = next((x for x in reversed(parts) if x in GNOME_HEX), "blue")
    ref = GNOME_HEX[w]
    rh, _, rs = hls(ref)
    best, bi = None, 0
    for i, (_, h) in enumerate(accents):
        hh, _, ss = hls(h)
        d = abs(hh - rh)
        d = min(d, 1 - d) * 2 + abs(ss - rs) * (1.5 if w == "slate" else 0.4)
        if best is None or d < best:
            best, bi = d, i
    return bi


def nearest_gnome(h):
    hh, _, ss = hls(h)
    best, name = None, "blue"
    for n, ref in GNOME_HEX.items():
        rh, _, rs = hls(ref)
        d = abs(hh - rh)
        d = min(d, 1 - d) * 2 + abs(ss - rs) * 0.4
        if ss < 0.18:
            d = 0 if n == "slate" else d + 1
        if best is None or d < best:
            best, name = d, n
    return name


# GNOME's own styles, drawn like the themes (Adwaita's colours; Default has
# the shell dark over light programs)
BUILTIN = [
    ("default", "Default", {"window-bg-color": "#fafafb", "window-fg-color": "#000006", "headerbar-bg-color": "#ffffff",
                            "card-bg-color": "#ffffff", "bar": "#000000", "accent": "#3584e4"}),
    ("light", "Light", {"window-bg-color": "#fafafb", "window-fg-color": "#000006", "headerbar-bg-color": "#ffffff",
                        "card-bg-color": "#ffffff", "bar": "#fafafb", "accent": "#3584e4"}),
    ("dark", "Dark", {"window-bg-color": "#222226", "window-fg-color": "#ffffff", "headerbar-bg-color": "#2e2e32",
                      "card-bg-color": "#38383c", "bar": "#000000", "accent": "#3584e4"}),
]


# with no theme on: GNOME's palette (libadwaita's named colours, _colors.scss)
# and libadwaita's roles (_defaults.scss) for GTK 3's template and kdeglobals
GNOME_PALETTE = {
    "blue": ("#99c1f1", "#62a0ea", "#3584e4", "#1c71d8", "#1a5fb4"),
    "green": ("#8ff0a4", "#57e389", "#33d17a", "#2ec27e", "#26a269"),
    "yellow": ("#f9f06b", "#f8e45c", "#f6d32d", "#f5c211", "#e5a50a"),
    "orange": ("#ffbe6f", "#ffa348", "#ff7800", "#e66100", "#c64600"),
    "red": ("#f66151", "#ed333b", "#e01b24", "#c01c28", "#a51d2d"),
    "purple": ("#dc8add", "#c061cb", "#9141ac", "#813d9c", "#613583"),
    "brown": ("#cdab8f", "#b5835a", "#986a44", "#865e3c", "#63452c"),
    "light": ("#ffffff", "#f6f5f4", "#deddda", "#c0bfbc", "#9a9996"),
    "dark": ("#77767b", "#5e5c64", "#3d3846", "#241f31", "#000000"),
}
ADW_ROLES = {
    False: {"window-bg-color": "#fafafb", "window-fg-color": "#323233", "view-bg-color": "#ffffff",
            "view-fg-color": "#323233", "headerbar-bg-color": "#ffffff", "headerbar-backdrop-color": "#fafafb",
            "headerbar-fg-color": "#323233", "popover-bg-color": "#ffffff", "popover-fg-color": "#323233",
            "card-bg-color": "#ffffff", "dialog-bg-color": "#fafafb", "sidebar-bg-color": "#ebebed",
            "sidebar-border-color": "#d8d8db", "border-color": "#dcdcdf"},
    True: {"window-bg-color": "#222226", "window-fg-color": "#ffffff", "view-bg-color": "#1d1d20",
           "view-fg-color": "#ffffff", "headerbar-bg-color": "#2e2e32", "headerbar-backdrop-color": "#222226",
           "headerbar-fg-color": "#ffffff", "popover-bg-color": "#36363a", "popover-fg-color": "#ffffff",
           "card-bg-color": "#38383b", "dialog-bg-color": "#36363a", "sidebar-bg-color": "#2e2e32",
           "sidebar-border-color": "#1f1f23", "border-color": "#3a3a3e"},
}


def hex_rgb(h):
    h = h.strip().lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def rgb_hex(c):
    return "#%02x%02x%02x" % tuple(max(0, min(255, round(v))) for v in c)


def mix(a, b, t):
    a, b = hex_rgb(a), hex_rgb(b)
    return rgb_hex([a[i] + (b[i] - a[i]) * t for i in range(3)])


def lum(h):
    r, g, b = (v / 255 for v in hex_rgb(h))
    f = lambda c: c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def on_color(bg):
    # white or near-black, whichever reads better on it (WCAG contrast)
    l = lum(bg)
    return "#ffffff" if (1.05 / (l + 0.05)) >= ((l + 0.05) / 0.05) * 0.9 else "#1e1e1e"


def full(colors):
    """The palette with every key Rewaita's templates use (missing shades from the first)."""
    c = dict(colors)
    for k in ("blue", "green", "yellow", "orange", "red", "purple", "brown", "light", "dark"):
        for n in range(1, 6):
            key = "%s-%d" % (k, n)
            if key not in c:
                c[key] = c.get(k + "-1") or c.get("dark-1") or c.get("window-fg-color")
    for k, v in (("view-fg-color", "window-fg-color"), ("headerbar-fg-color", "window-fg-color"),
                 ("card-fg-color", "window-fg-color"), ("popover-fg-color", "window-fg-color"),
                 ("dialog-bg-color", "popover-bg-color"), ("dialog-fg-color", "popover-fg-color"),
                 ("sidebar-fg-color", "window-fg-color"), ("sidebar-bg-color", "window-bg-color"),
                 ("sidebar-backdrop-color", "sidebar-bg-color"), ("sidebar-border-color", "sidebar-bg-color"),
                 ("headerbar-backdrop-color", "headerbar-bg-color")):
        c.setdefault(k, c.get(v))
    return c


# ---- Adaptive: matugen
VIDEOS = (".mp4", ".webm", ".mkv", ".mov", ".avi", ".m4v", ".ogv")


def picture(wall):
    """matugen reads pictures only: a video wallpaper's still frame (wall-still.py)."""
    if wall.startswith("file://"):
        wall = wall[7:]
    if wall.lower().endswith(VIDEOS):
        try:
            still = subprocess.run([sys.executable, os.path.join(HERE, "wall-still.py"), wall],
                                   capture_output=True, text=True, timeout=90).stdout.strip()
        except Exception:
            still = ""
        if not still:
            raise SystemExit("the wallpaper is a video and no still frame of it could be made (ffmpeg)")
        return still
    return wall


def matugen(wall, dark=True):
    if not shutil.which("matugen"):
        raise SystemExit("matugen is not installed")
    wall = picture(wall)
    mode = "dark" if dark else "light"
    out = None
    # matugen 4 asks which colour to use when an image has several and fails
    # without a terminal unless --prefer says; older ones don't know --prefer.
    for args in (["matugen", "image", wall, "--json", "hex", "--dry-run", "--mode", mode, "--quiet",
                  "--prefer", "saturation"],
                 ["matugen", "image", wall, "--json", "hex", "--dry-run", "--mode", mode, "--quiet"],
                 ["matugen", "image", wall, "-j", "hex", "--dry-run", "-m", mode],
                 ["matugen", "image", wall, "--json", "hex", "--dry-run"]):
        try:
            r = subprocess.run(args, capture_output=True, text=True, timeout=60)
        except Exception:
            continue
        if r.returncode == 0 and r.stdout.strip().startswith("{"):
            out = json.loads(r.stdout)
            break
    if out is None:
        raise SystemExit("matugen gave no colours")
    cols = out.get("colors", out)

    def get(name):
        v = cols.get(name)
        if isinstance(v, dict):          # matugen 3: {"primary": {"dark": {"color": …}}}
            v = v.get(mode, v.get("default", v))
            if isinstance(v, dict):
                v = v.get("color")
        if v is None and mode in cols:   # matugen 2: {"dark": {"primary": …}}
            v = cols[mode].get(name)
        return v
    surface = get("surface")
    fg = get("on_surface")
    p = {
        "window-bg-color": surface, "window-fg-color": fg,
        "view-bg-color": get("surface_container_lowest") or get("surface_dim") or surface, "view-fg-color": fg,
        "headerbar-bg-color": get("surface_container") or surface, "headerbar-fg-color": fg,
        "popover-bg-color": get("surface_container_high") or surface, "popover-fg-color": fg,
        "card-bg-color": get("surface_container_low") or surface, "card-fg-color": fg,
        "sidebar-bg-color": get("surface_container_low") or surface, "sidebar-fg-color": fg,
        "red-1": get("error") or "#e62d42", "green-1": "#3a944a", "yellow-1": "#c88800",
        "accent": get("primary"), "accent-fg": get("on_primary"),
    }
    return full(p)


def adaptive_css(c, accent, accent_fg):
    keys = ["window-bg-color", "window-fg-color", "view-bg-color", "view-fg-color", "headerbar-bg-color",
            "headerbar-backdrop-color", "headerbar-fg-color", "popover-bg-color", "popover-fg-color",
            "dialog-bg-color", "dialog-fg-color", "card-bg-color", "card-fg-color", "sidebar-bg-color",
            "sidebar-fg-color", "sidebar-backdrop-color", "sidebar-border-color"]
    return ":root {\n" + "".join("  --%s: %s;\n" % (k, c[k]) for k in keys) + "}\n"


def legacy_names(css):
    """libadwaita's named colours for the theme's variables. libadwaita
    defines its variables from its named colours (--window-bg-color:
    @window_bg_color), not the other way round, so a theme that sets only
    the variables leaves the names at Adwaita's own: programs whose own CSS
    still says @window_bg_color (Blanket's sounds, Resources' process list)
    kept Adwaita's grey under the theme. Each --name set in a :root block is
    said again as @define-color name (a var() inside worked out from the same
    blocks; one that cannot be is left out)."""
    found = {}
    for block in re.findall(r":root\s*\{([^}]*)\}", css):
        for k, v in re.findall(r"--([A-Za-z0-9-]+)\s*:\s*([^;]+);", block):
            found[k] = v.strip()

    def value(k, seen=()):
        v = found.get(k)
        if v is None or k in seen:
            return None
        for ref in re.findall(r"var\(--([A-Za-z0-9-]+)\)", v):
            r = value(ref, seen + (k,))
            if r is None:
                return None
            v = v.replace("var(--%s)" % ref, r)
        return v

    out = []
    for k in found:
        v = value(k)
        if v and "url(" not in v:
            out.append("@define-color %s %s;" % (k.replace("-", "_"), v))
    return "\n".join(out) + ("\n" if out else "")


# ---- the files
def own_import(folder):
    path = os.path.join(CONF, folder, "gtk.css")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    try:
        lines = open(path).read().splitlines()
    except OSError:
        lines = []
    if any("flamingo-theme.css" in l for l in lines):
        return
    # after the last @import (an @import after a rule is ignored)
    at = 0
    for i, l in enumerate(lines):
        if l.strip().startswith("@import"):
            at = i + 1
    lines.insert(at, IMPORT)
    with open(path, "w") as f:
        f.write("\n".join(lines) + "\n")


def write(folder, text):
    own_import(folder)
    with open(os.path.join(CONF, folder, "flamingo-theme.css"), "w") as f:
        f.write(text)


def gtk3(c):
    tpl = open(os.path.join(ROOT, "themes", "gtk3-template.css")).read()
    for k in sorted(c, key=len, reverse=True):
        if isinstance(c[k], str):
            tpl = tpl.replace("@" + k, c[k])
    return tpl


# kdeglobals: only the colour keys of these sections are touched
KDE_SECTIONS = ["Colors:Window", "Colors:View", "Colors:Button", "Colors:Selection", "Colors:Tooltip",
                "Colors:Complementary", "Colors:Header", "Colors:Header][Inactive", "WM"]


def kde_values(c, accent, accent_fg):
    rgb = lambda h: "%d,%d,%d" % hex_rgb(h)
    fg = c["window-fg-color"]

    def sec(bg, fgc):
        return {"BackgroundNormal": rgb(bg), "BackgroundAlternate": rgb(mix(bg, fgc, 0.04)),
                "ForegroundNormal": rgb(fgc), "ForegroundInactive": rgb(mix(fgc, bg, 0.4)),
                "ForegroundActive": rgb(accent), "ForegroundLink": rgb(accent), "ForegroundVisited": rgb(c["purple-1"]),
                "ForegroundNegative": rgb(c["red-1"]), "ForegroundNeutral": rgb(c["yellow-1"]),
                "ForegroundPositive": rgb(c["green-1"]), "DecorationFocus": rgb(accent), "DecorationHover": rgb(accent)}
    hb = c["headerbar-bg-color"]
    v = {
        "Colors:Window": sec(c["window-bg-color"], fg),
        "Colors:View": sec(c["view-bg-color"], c["view-fg-color"]),
        "Colors:Button": sec(mix(c["window-bg-color"], fg, 0.1), fg),
        "Colors:Selection": dict(sec(accent, accent_fg), BackgroundAlternate=rgb(mix(accent, c["window-bg-color"], 0.3))),
        "Colors:Tooltip": sec(c["popover-bg-color"], c["popover-fg-color"]),
        "Colors:Complementary": sec(hb, c["headerbar-fg-color"]),
        "Colors:Header": sec(hb, c["headerbar-fg-color"]),
        "Colors:Header][Inactive": sec(c.get("headerbar-backdrop-color", hb), c["headerbar-fg-color"]),
        "WM": {"activeBackground": rgb(hb), "activeForeground": rgb(c["headerbar-fg-color"]),
               "activeBlend": rgb(hb), "inactiveBackground": rgb(c.get("headerbar-backdrop-color", hb)),
               "inactiveForeground": rgb(mix(c["headerbar-fg-color"], hb, 0.4)), "inactiveBlend": rgb(hb)},
    }
    return v


def read_ini(path):
    """[(section or None, [lines])], keeping every line as it is."""
    out = [(None, [])]
    try:
        for line in open(path).read().splitlines():
            s = line.strip()
            if s.startswith("[") and s.endswith("]"):
                out.append((s[1:-1], [line]))
            else:
                out[-1][1].append(line)
    except OSError:
        pass
    return out


def write_ini(path, blocks):
    text = "\n".join(l for _, lines in blocks for l in lines)
    with open(path, "w") as f:
        f.write(text.rstrip("\n") + "\n")


def kde_apply(values):
    path = os.path.join(CONF, "kdeglobals")
    blocks = read_ini(path)
    try:
        backup = json.load(open(KDE_BACKUP))
    except (OSError, ValueError):
        backup = None
    keep = backup is None
    if keep:
        backup = {}
    for sec, keys in values.items():
        block = next((b for b in blocks if b[0] == sec), None)
        if block is None:
            block = (sec, ["", "[%s]" % sec])
            blocks.append(block)
            if keep:
                backup.setdefault("__created__", []).append(sec)
        lines = block[1]
        for k, val in keys.items():
            for i, l in enumerate(lines):
                if l.split("=", 1)[0].strip() == k and "=" in l:
                    if keep:
                        backup.setdefault(sec, {})[k] = l.split("=", 1)[1]
                    lines[i] = "%s=%s" % (k, val)
                    break
            else:
                if keep:
                    backup.setdefault(sec, {})[k] = None
                # before the block's trailing blank lines
                at = len(lines)
                while at > 1 and not lines[at - 1].strip():
                    at -= 1
                lines.insert(at, "%s=%s" % (k, val))
    if keep:
        os.makedirs(FLAMINGO, exist_ok=True)
        json.dump(backup, open(KDE_BACKUP, "w"), indent=1)
    write_ini(path, blocks)


def kde_restore():
    try:
        backup = json.load(open(KDE_BACKUP))
    except (OSError, ValueError):
        return
    path = os.path.join(CONF, "kdeglobals")
    blocks = read_ini(path)
    created = backup.pop("__created__", [])
    blocks = [b for b in blocks if b[0] not in created]
    for sec, keys in backup.items():
        block = next((b for b in blocks if b[0] == sec), None)
        if block is None:
            continue
        lines = block[1]
        for k, val in keys.items():
            for i, l in enumerate(lines):
                if l.split("=", 1)[0].strip() == k and "=" in l:
                    if val is None:
                        del lines[i]
                    else:
                        lines[i] = "%s=%s" % (k, val)
                    break
    write_ini(path, blocks)
    os.remove(KDE_BACKUP)


def gsettings(schema, key, value):
    try:
        subprocess.run(["gsettings", "set", schema, key, value], timeout=5, capture_output=True)
    except Exception:
        pass


def gget(schema, key):
    try:
        out = subprocess.run(["gsettings", "get", schema, key], capture_output=True, text=True, timeout=5).stdout
        return out.strip().strip("'")
    except Exception:
        return ""


def kde_notify():
    """KDE's platform theme reads kdeglobals again (KHintsSettings, PaletteChanged)."""
    try:
        subprocess.run(["gdbus", "emit", "--session", "--object-path", "/KGlobalSettings", "--signal",
                        "org.kde.KGlobalSettings.notifyChange", "0", "0"], capture_output=True, timeout=5)
    except Exception:
        pass


HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


def custom_of(accent_name):
    """A custom accent (Settings › Appearance › Accent Color › Custom): a
    part of ACCENT that is a colour, #rrggbb, or None."""
    for x in (accent_name or "").split("/"):
        if HEX_RE.match(x.strip()):
            return x.strip().lower()
    return None


def saved_custom():
    try:
        return custom_of(json.load(open(STATE)).get("accent_custom"))
    except (OSError, ValueError, AttributeError):
        return None


def adwaita_colors(dark, accent_name):
    c = dict(ADW_ROLES[dark])
    for hue, shades in GNOME_PALETTE.items():
        for n, h in enumerate(shades, 1):
            c["%s-%d" % (hue, n)] = h
    c = full(c)
    accent = custom_of(accent_name) or GNOME_HEX.get(accent_name, GNOME_HEX["blue"])
    c["accent-color"] = c["accent-bg-color"] = accent
    c["accent-fg-color"] = on_color(accent) if custom_of(accent_name) else "#ffffff"
    return c, accent


def default_look(custom=None):
    """No theme: GTK 4 is libadwaita's own; GTK 3 (Rewaita's template) and Qt
    (kdeglobals) take Adwaita's colours for the style and accent in use. A
    custom accent (theme.json accent_custom) is libadwaita's accent too:
    --accent-bg-color in GTK 4's CSS, from which libadwaita works out the
    accent's text colour itself."""
    dark = gget("org.gnome.desktop.interface", "color-scheme") == "prefer-dark"
    custom = custom or saved_custom()
    c, accent = adwaita_colors(dark, custom or gget("org.gnome.desktop.interface", "accent-color") or "blue")
    if custom:
        fg = c["accent-fg-color"]
        write("gtk-4.0", "/* Flamingo: GNOME's style, a custom accent */\n:root {\n  --accent-bg-color: %s;\n"
              "  --accent-fg-color: %s;\n}\n@define-color accent_bg_color %s;\n@define-color accent_fg_color %s;\n"
              % (accent, fg, accent, fg))
    else:
        write("gtk-4.0", "/* no Flamingo theme */\n")
    write("gtk-3.0", "/* Flamingo: GNOME's %s style (Rewaita's GTK 3 template) */\n%s"
          % ("dark" if dark else "light", gtk3(c)))
    kde_apply(kde_values(c, accent, c["accent-fg-color"]))
    outside()
    reload_gtk()
    kde_notify()


def reload_gtk():
    # Settings › Appearance's extras follow the theme's colours (window
    # effects' see-through backgrounds): written again first
    subprocess.run([sys.executable, os.path.join(HERE, "gtk-extras.py"), "apply"], capture_output=True)
    # what Rewaita does: GTK re-reads its style when high contrast flips
    gsettings("org.gnome.desktop.a11y.interface", "high-contrast", "true")
    gsettings("org.gnome.desktop.a11y.interface", "high-contrast", "false")


def state(theme_id, name, dark, c, accent, accent_fg, accents, names=None, chosen=None, back=None, custom=None):
    roles = {k: c[k] for k in ("window-bg-color", "window-fg-color", "view-bg-color", "headerbar-bg-color",
                               "headerbar-fg-color", "card-bg-color", "popover-bg-color", "sidebar-bg-color",
                               "red-1", "green-1", "yellow-1")}
    roles["accent"] = accent
    roles["accent-fg"] = accent_fg
    s = {"id": theme_id, "name": name, "dark": dark, "roles": roles, "accents": accents,
         "accent_names": names or [], "accent_name": chosen or "", "accent_gnome": nearest_gnome(accent)}
    if back:
        s["back"] = back
    if custom:
        s["accent_custom"] = custom
    os.makedirs(FLAMINGO, exist_ok=True)
    json.dump(s, open(STATE, "w"), indent=1)
    return s


def apply(theme_id, accent_name, wall=None, back=None):
    custom = custom_of(accent_name)
    if theme_id in ("default", "light", "dark", "none", ""):
        os.makedirs(FLAMINGO, exist_ok=True)
        st = {"id": "default"}
        if custom:
            st["accent_custom"] = custom
            st["accent_gnome"] = nearest_gnome(custom)
            gsettings("org.gnome.desktop.interface", "accent-color", nearest_gnome(custom))
        json.dump(st, open(STATE, "w"))
        default_look(custom)
        if not custom:
            # (back to GNOME's own accents: libadwaita's, gsettings')
            write("gtk-4.0", "/* no Flamingo theme */\n")
        return st
    if theme_id in ("adaptive", "adaptive-dark", "adaptive-light"):
        if not wall:
            raise SystemExit("adaptive needs the wallpaper")
        dark = theme_id != "adaptive-light"
        c = matugen(wall, dark=dark)
        name, accents, names, chosen = "Adaptive " + ("Dark" if dark else "Light"), [], [], ""
        preview_of("adaptive-" + ("dark" if dark else "light"), c, c["accent"], c["window-bg-color"], [])
        accent, accent_fg = c["accent"], c["accent-fg"] or on_color(c["accent"])
        css4 = adaptive_css(c, accent, accent_fg)
    else:
        t = next((t for t in load_themes() if t["id"] == theme_id), None)
        if t is None:
            raise SystemExit("no theme " + theme_id)
        c = full(t["colors"])
        name, dark = t["name"], t["dark"]
        names, chosen = [], ""
        if t["family"] == "zorin":
            accents = []
            accent, accent_fg = c["accent"], c.get("accent-fg") or on_color(c["accent"])
            css4 = adaptive_css(c, accent, accent_fg)
        else:
            pal = palette_accents(t, c)
            accents, names = [h for _, h in pal], [n for n, _ in pal]
            k = pick_accent(pal, accent_name)
            accent, chosen = accents[k], names[k]
            if custom:
                accent, chosen = custom, ""
            accent_fg = "#ffffff" if t["family"] == "yaru" else on_color(accent)
            css4 = t["css"] or adaptive_css(c, accent, accent_fg)
    c["accent-color"] = accent
    c["accent-bg-color"] = accent
    c["accent-fg-color"] = accent_fg
    c.setdefault("border-color", "transparent")
    extra = ("\n:root {\n  --accent-bg-color: %s;\n  --accent-fg-color: %s;\n  --accent-color: %s;\n}\n"
             "@define-color accent_bg_color %s;\n@define-color accent_fg_color %s;\n@define-color accent_color %s;\n"
             % (accent, accent_fg, accent, accent, accent_fg, accent))
    write("gtk-4.0", "/* Flamingo: %s */\n%s%s%s" % (name, css4, legacy_names(css4), extra))
    write("gtk-3.0", "/* Flamingo: %s (Rewaita's GTK 3 template) */\n%s" % (name, gtk3(c)))
    kde_apply(kde_values(c, accent, accent_fg))
    gsettings("org.gnome.desktop.interface", "color-scheme", "prefer-dark" if dark else "prefer-light")
    gsettings("org.gnome.desktop.interface", "accent-color", nearest_gnome(accent))
    outside()
    reload_gtk()
    kde_notify()
    return state(theme_id, name, dark, c, accent, accent_fg, accents, names, chosen, back,
                 custom if (custom and theme_id not in ("adaptive", "adaptive-dark", "adaptive-light")) else None)


# ---- what programs outside need to see it: Flatpak's, and Qt's environment
FLATPAK_FS = ["xdg-config/gtk-4.0:ro", "xdg-config/gtk-3.0:ro", "xdg-config/kdeglobals:ro"]
UWSM_ENV = os.path.join(CONF, "uwsm", "env-pleamar")
QT_LINE = "export QT_QPA_PLATFORMTHEME=kde  # Flamingo: Qt programs take kdeglobals' colours (tools/theme.py)"


def outside():
    if shutil.which("flatpak"):
        try:
            shown = subprocess.run(["flatpak", "override", "--user", "--show"], capture_output=True, text=True,
                                   timeout=10).stdout
            want = [fs for fs in FLATPAK_FS if fs not in shown]
            args = ["--filesystem=" + fs for fs in want]
            if "QT_QPA_PLATFORMTHEME=kde" not in shown:
                args.append("--env=QT_QPA_PLATFORMTHEME=kde")
            if args:
                subprocess.run(["flatpak", "override", "--user"] + args, capture_output=True, timeout=10)
        except Exception:
            pass
    try:
        lines = open(UWSM_ENV).read().splitlines()
    except OSError:
        lines = []
    if not any(l.strip().startswith("export QT_QPA_PLATFORMTHEME=") for l in lines):
        os.makedirs(os.path.dirname(UWSM_ENV), exist_ok=True)
        with open(UWSM_ENV, "a") as f:
            f.write(QT_LINE + "\n")
    # programs D-Bus or systemd start from now on, without logging in again
    for cmd in (["systemctl", "--user", "set-environment", "QT_QPA_PLATFORMTHEME=kde"],
                ["dbus-update-activation-environment", "QT_QPA_PLATFORMTHEME=kde"]):
        try:
            subprocess.run(cmd, capture_output=True, timeout=5)
        except Exception:
            pass


def other_variant(cur):
    """The id of the current theme's variant of the other brightness, or None."""
    tid = cur.get("id", "default")
    want_dark = not cur.get("dark", True)
    back = cur.get("back")
    if back:
        if back.startswith("adaptive"):
            if (back == "adaptive-dark") == want_dark:
                return back
        else:
            t = next((t for t in load_themes() if t["id"] == back), None)
            if t is not None and bool(t["dark"]) == want_dark:
                return back
    pairs = extra().get("pairs", {})
    if tid in pairs:
        return pairs[tid] if want_dark is False else None
    for d, l in pairs.items():
        if l == tid and want_dark:
            return extra().get("pairs_back", {}).get(tid, d)
    if want_dark and tid in extra().get("pairs_back", {}):
        return extra()["pairs_back"][tid]
    return None


def current():
    """theme.json; one written before the palettes had their own accents
    gets them (the accent in use found among them by its colour)."""
    try:
        st = json.load(open(STATE))
    except (OSError, ValueError):
        return {"id": "default"}
    if st.get("accent_names") or st.get("id", "default") == "default":
        return st
    t = next((t for t in load_themes() if t["id"] == st.get("id")), None)
    if t is None or t["family"] == "zorin":
        return st
    pal = palette_accents(t, full(t["colors"]))
    acc = (st.get("roles") or {}).get("accent", "").lower()
    k = next((i for i, (_, h) in enumerate(pal) if h.lower() == acc), None)
    if k is None:
        k = pick_accent(pal, nearest_gnome(acc) if acc else "blue")
    st["accents"], st["accent_names"], st["accent_name"] = [h for _, h in pal], [n for n, _ in pal], pal[k][0]
    st["accent_gnome"] = nearest_gnome(pal[k][1])
    try:
        json.dump(st, open(STATE, "w"), indent=1)
    except OSError:
        pass
    return st


def toggle(wall=None):
    try:
        cur = json.load(open(STATE))
    except (OSError, ValueError):
        cur = {"id": "default"}
    if cur.get("id", "default") == "default":
        return {"id": "default", "dark": None}
    to = other_variant(cur)
    keep = cur.get("accent_custom") or ""
    if to is None:
        s = apply("default", keep or cur.get("accent_gnome") or "blue")
        return dict(s, dark=not cur.get("dark", True))
    return apply(to, "%s/%s/%s" % (cur.get("accent_name") or "", cur.get("accent_gnome") or "blue", keep), wall, back=cur.get("id"))


def preview_of(pid, c, accent, bar, dots):
    """A small picture of a style: the shell's bar, a window with its header
    bar, a card with an accent button, and the palette's accents."""
    os.makedirs(PREVIEWS, exist_ok=True)
    path = os.path.join(PREVIEWS, pid + ".svg")
    bg, fg = c["window-bg-color"], c["window-fg-color"]
    hb, card = c.get("headerbar-bg-color", bg), c.get("card-bg-color", bg)
    dd = "".join('<circle cx="%d" cy="70" r="5" fill="%s"/>' % (20 + i * 13, a) for i, a in enumerate(dots[:7]))
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="144" height="96" viewBox="0 0 144 96">'
           '<rect width="144" height="96" fill="%s"/>'
           '<rect y="6" width="144" height="18" fill="%s"/>'
           '<rect width="144" height="6" fill="%s"/>'
           '<rect x="10" y="33" width="124" height="22" rx="5" fill="%s"/>'
           '<rect x="17" y="41" width="48" height="6" rx="3" fill="%s" opacity="0.8"/>'
           '<rect x="94" y="37" width="34" height="14" rx="7" fill="%s"/>'
           '%s<rect x="16" y="%d" width="70" height="6" rx="3" fill="%s" opacity="0.5"/></svg>'
           % (bg, hb, bar, card, fg, accent, dd, 84 if dots else 70, fg))
    with open(path, "w") as f:
        f.write(svg)
    return path


def preview(t):
    c = full(t["colors"])
    if t["family"] == "zorin":
        return preview_of(t["id"], c, c["accent"], c["window-bg-color"], [])
    pal = palette_accents(t, c)
    acc = [h for _, h in pal]
    return preview_of(t["id"], c, acc[pick_accent(pal, "blue")], c["window-bg-color"], acc)


def adaptive_preview(pid, dark):
    p = os.path.join(PREVIEWS, pid + ".svg")
    if os.path.exists(p):
        return p
    # not made yet: a neutral one with Material's tones
    c = ({"window-bg-color": "#1d1b20", "window-fg-color": "#e6e0e9", "headerbar-bg-color": "#211f26",
          "card-bg-color": "#2b2930"} if dark else
         {"window-bg-color": "#fef7ff", "window-fg-color": "#1d1b20", "headerbar-bg-color": "#f3edf7",
          "card-bg-color": "#ece6f0"})
    return preview_of(pid, c, "#d0bcff" if dark else "#6750a4", c["window-bg-color"],
                      ["#e46962", "#f2b8b5", "#d0bcff", "#ccc2dc", "#efb8c8", "#7fcfff", "#a5d6a7"])


def main(argv):
    cmd = argv[1] if len(argv) > 1 else "current"
    if cmd in ("apply", "toggle", "live", "kde-restore"):
        # one writer at a time: the shell's live and Settings' apply can cross
        os.makedirs(FLAMINGO, exist_ok=True)
        lock = open(os.path.join(FLAMINGO, "theme.lock"), "w")
        fcntl.flock(lock, fcntl.LOCK_EX)
    if cmd == "list":
        # sections: 0 GNOME's styles, 1 Ubuntu's Yaru, 2 Adaptive, 3 Rewaita's
        # dark ones, 4 its light ones, 5 Zorin OS's; palette: its accents replace GNOME's;
        # single: one accent of its own (no Accent Color)
        out = []
        for bid, name, c in BUILTIN:
            out.append({"id": bid, "name": name, "sec": 0, "palette": False, "single": False,
                        "preview": preview_of("builtin-" + bid, c, c["accent"], c["bar"], [])})
        for mode in ("dark", "light"):
            out.append({"id": "adaptive-" + mode, "name": "Adaptive " + mode.capitalize(), "sec": 2, "palette": False,
                        "single": True, "preview": adaptive_preview("adaptive-" + mode, mode == "dark")})
        for t in load_themes():
            sec = {"zorin": 5, "yaru": 1}.get(t["family"]) or (3 if t["dark"] else 4)
            out.append({"id": t["id"], "name": t["name"], "sec": sec, "palette": t["family"] != "zorin",
                        "single": t["family"] == "zorin", "preview": preview(t),
                        "accents": [h for _, h in palette_accents(t, full(t["colors"]))] if t["family"] != "zorin" else []})
        print(json.dumps({"themes": out, "matugen": bool(shutil.which("matugen"))}))
    elif cmd == "apply":
        s = apply(argv[2] if len(argv) > 2 else "default", argv[3] if len(argv) > 3 else "blue",
                  argv[4] if len(argv) > 4 else None)
        print(json.dumps(s))
    elif cmd == "toggle":
        print(json.dumps(toggle(argv[2] if len(argv) > 2 else None)))
    elif cmd == "live":
        if current().get("id", "default") != "default":
            print("theme")
        else:
            default_look()
            print("default")
    elif cmd == "kde-restore":
        kde_restore()
        kde_notify()
    else:
        print(json.dumps(current()))
    if cmd in ("apply", "toggle", "live"):
        # icons drawn to follow the style (docs/icon-packs.md) take its
        # colours: in the background, after this has let go of its lock
        subprocess.Popen([sys.executable, os.path.join(HERE, "icon-tint.py"), "restyle"], start_new_session=True,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
