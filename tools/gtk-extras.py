#!/usr/bin/env python3
"""Flamingo: what Settings › Appearance adds to GTK and Qt programs on top of
the theme (tools/theme.py writes the theme itself).

  ~/.config/gtk-4.0/flamingo-extras.css and gtk-3.0/flamingo-extras.css,
  imported by one line of each gtk.css that this owns (after the theme's):

  - Window Controls (settings.conf window_controls): Rewaita's styles for the
    title bar buttons (themes/window-controls/, from
    https://github.com/SwordPuffin/Rewaita, GPL-3.0): default, colored,
    macos, breeze, mint, hidden. Breeze needs its two arrows beside gtk.css.
  - Compact Window Decorations (window_controls_compact=1): libadwaita's
    smaller .default-decoration header bar for every header bar (COMPACT).
  - Window Effect (window_effect: none, blur, glass): the windows' own
    backgrounds made partly transparent (the theme's colours, or Adwaita's),
    so what the shell draws behind them (a blur or a glass) shows through,
    instead of the whole window being dimmed; the cards and boxed lists over
    them a little, half as see-through as the window (the owner's choice,
    2026-12-07). Popovers, menus and the dialogs inside a window are opaque:
    what is behind those is the window itself, which nothing blurs (the
    owner's, 2026-12-16). Qt programs get the same
    through Flamingo's Kvantum theme (`adapt-apps.py kvantum`, run from
    here: Kvantum's translucent windows at the same opacity), Kvantum being
    Flamingo's Qt style since 2026-12-08. Darkly's settings that Flamingo
    once changed (~/.config/flamingo/replaced-darklyrc.json) are put back,
    and kdeglobals' colours lose any alpha an older Flamingo gave them
    (tools/theme.py writes them, then runs this).

  python3 gtk-extras.py apply      write them from settings.conf (and theme.json)
  python3 gtk-extras.py off        take them all off
"""
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
HOME = os.path.expanduser("~")
CONF = os.environ.get("XDG_CONFIG_HOME") or os.path.join(HOME, ".config")
FLAMINGO = os.path.join(CONF, "flamingo")
SETTINGS = os.path.join(FLAMINGO, "settings.conf")
THEME = os.path.join(FLAMINGO, "theme.json")
DARKLY = os.path.join(CONF, "darklyrc")
DARKLY_BACKUP = os.path.join(FLAMINGO, "replaced-darklyrc.json")
IMPORT = '@import url("flamingo-extras.css"); /* Flamingo extras (tools/gtk-extras.py) */'
STYLES = ("default", "colored", "macos", "breeze", "mint", "hidden")
ALPHA = 0.78           # how much of a window's own background is left
DARKLY_KEYS = ("MenuOpacity", "MenuBarOpacity", "ToolBarOpacity", "TabBarOpacity",
               "DolphinSidebarOpacity", "DolphinViewOpacity")

# libadwaita's defaults (GNOME 48+: _defaults.scss), for when no theme is on
ADW = {
    False: {"window-bg-color": "#fafafb", "view-bg-color": "#ffffff", "headerbar-bg-color": "#ffffff",
            "sidebar-bg-color": "#ebebed", "secondary-sidebar-bg-color": "#f3f3f5", "dialog-bg-color": "#fafafb",
            "window-fg-color": "#000000", "card-bg-color": "#ffffff",
            "popover-bg-color": "#ffffff", "thumbnail-bg-color": "#ffffff",
            "red-1": "#f66151", "green-1": "#8ff0a4", "yellow-1": "#f9f06b"},
    True: {"window-bg-color": "#222226", "view-bg-color": "#1d1d20", "headerbar-bg-color": "#2e2e32",
           "sidebar-bg-color": "#2e2e32", "secondary-sidebar-bg-color": "#28282c", "dialog-bg-color": "#36363a",
           "window-fg-color": "#ffffff", "card-bg-color": "#38383b",
           "popover-bg-color": "#36363a", "thumbnail-bg-color": "#39393d",
           "red-1": "#f66151", "green-1": "#8ff0a4", "yellow-1": "#f9f06b"},
}


def settings():
    c = {}
    try:
        for line in open(SETTINGS):
            k, _, v = line.strip().partition("=")
            if k:
                c[k.strip()] = v.strip()
    except OSError:
        pass
    return c


def gget(schema, key):
    try:
        out = subprocess.run(["gsettings", "get", schema, key], capture_output=True, text=True, timeout=5).stdout
        return out.strip().strip("'")
    except Exception:
        return ""


def colours():
    """The theme's roles, or Adwaita's for the colour scheme in use."""
    try:
        t = json.load(open(THEME))
        roles = t.get("roles") or {}
        if t.get("id") not in (None, "", "default", "light", "dark") and roles.get("window-bg-color"):
            base = dict(ADW[bool(t.get("dark", True))])
            base.update({k: v for k, v in roles.items() if isinstance(v, str)})
            base.setdefault("secondary-sidebar-bg-color", base["sidebar-bg-color"])
            base.setdefault("dialog-bg-color", base["window-bg-color"])
            return base, True
    except (OSError, ValueError):
        pass
    return dict(ADW[gget("org.gnome.desktop.interface", "color-scheme") == "prefer-dark"]), False


def rgba(h, a):
    h = h.strip()
    if h.startswith("rgba") or h.startswith("rgb("):
        return h
    h = h.lstrip("#")
    if len(h) == 3:
        h = "".join(ch * 2 for ch in h)
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return "rgba(%d, %d, %d, %.2f)" % (r, g, b, a)


def read(*p):
    try:
        return open(os.path.join(ROOT, *p)).read()
    except OSError:
        return ""


# ---- what goes in
def controls(version, style):
    if style not in STYLES or style == "default":
        return ""
    return "/* Window Controls: %s (Rewaita's, GPL-3.0) */\n%s\n" % (style, read("themes", "window-controls", version, style + ".css"))


# Compact Window Decorations (settings.conf window_controls_compact):
# libadwaita's own smaller header bar, .default-decoration (_header-bar.scss:
# 37 px, padding 3 4 4 4, window buttons 22 px with 4 px padding and 3 px
# round the icon), for every header bar; its buttons and entries a little
# shorter to fit, and back to their own sizes in the popovers they open.
COMPACT = {
    "gtk4": """/* Compact Window Decorations: libadwaita's .default-decoration sizes */
headerbar { min-height: 37px; }
headerbar > windowhandle > box { padding: 3px 4px 4px 4px; }
headerbar button { padding-top: 2px; padding-bottom: 2px; }
headerbar entry, headerbar spinbutton { min-height: 28px; }
headerbar popover button { padding-top: 5px; padding-bottom: 5px; }
headerbar popover entry, headerbar popover spinbutton { min-height: 34px; }
windowcontrols > button { min-height: 22px; min-width: 22px; padding: 4px; }
windowcontrols > button > image { padding: 3px; }
""",
    "gtk3": """/* Compact Window Decorations: libadwaita's .default-decoration sizes */
headerbar, .titlebar { min-height: 37px; padding-top: 0; padding-bottom: 0; }
headerbar button, .titlebar button { min-height: 24px; padding-top: 2px; padding-bottom: 2px; }
headerbar entry, .titlebar entry { min-height: 28px; }
headerbar popover button, .titlebar popover button { padding-top: 5px; padding-bottom: 5px; }
headerbar popover entry, .titlebar popover entry { min-height: 34px; }
headerbar button.titlebutton, .titlebar button.titlebutton { min-height: 22px; min-width: 22px; padding: 0; }
""",
}


def transparent(version, c, alpha=ALPHA):
    w = rgba(c["window-bg-color"], alpha)
    v = rgba(c["view-bg-color"], alpha)
    hb = rgba(c["headerbar-bg-color"], alpha)
    sb = rgba(c["sidebar-bg-color"], alpha)
    ssb = rgba(c["secondary-sidebar-bg-color"], alpha)
    # the surfaces over the window: slightly see-through, half as much
    fa = 1 - (1 - alpha) * 0.5
    card = rgba(c.get("card-bg-color", c["view-bg-color"]), fa)
    dlg = rgba(c.get("dialog-bg-color", c["window-bg-color"]), 1)
    pop = rgba(c.get("popover-bg-color", c.get("dialog-bg-color", c["window-bg-color"])), 1)
    # (GTK 3's dialogs are windows of their own, with the blur behind them)
    win_dlg = rgba(c.get("dialog-bg-color", c["window-bg-color"]), fa)
    thumb = rgba(c.get("thumbnail-bg-color", c.get("card-bg-color", c["view-bg-color"])), fa)
    if version == "gtk4":
        # libadwaita's colours with their alpha: every surface that paints
        # them lets the blur behind the window through
        return ("/* Window Effect: see-through backgrounds */\n:root {\n"
                "  --window-bg-color: %s;\n  --view-bg-color: %s;\n  --headerbar-bg-color: %s;\n"
                "  --headerbar-backdrop-color: %s;\n  --sidebar-bg-color: %s;\n  --sidebar-backdrop-color: %s;\n"
                "  --secondary-sidebar-bg-color: %s;\n  --secondary-sidebar-backdrop-color: %s;\n"
                "  --card-bg-color: %s;\n  --dialog-bg-color: %s;\n  --popover-bg-color: %s;\n  --thumbnail-bg-color: %s;\n}\n"
                "window.background, window.background:backdrop {\n  background-color: var(--window-bg-color);\n}\n"
                % (w, v, hb, hb, sb, sb, ssb, ssb, card, dlg, pop, thumb)
                # in a dialog inside the window (AdwDialog: its sheet) all of
                # them are opaque again: a preferences dialog is painted with
                # the window's colour, not the dialog's
                + "floating-sheet > sheet, bottom-sheet > sheet {\n"
                + "".join("  --%s: %s;\n" % (k, rgba(c[n], 1)) for k, n in (
                    ("window-bg-color", "window-bg-color"), ("view-bg-color", "view-bg-color"),
                    ("headerbar-bg-color", "headerbar-bg-color"), ("headerbar-backdrop-color", "headerbar-bg-color"),
                    ("sidebar-bg-color", "sidebar-bg-color"), ("sidebar-backdrop-color", "sidebar-bg-color"),
                    ("secondary-sidebar-bg-color", "secondary-sidebar-bg-color"),
                    ("secondary-sidebar-backdrop-color", "secondary-sidebar-bg-color")))
                + "}\n")
    return ("/* Window Effect: see-through backgrounds */\n"
            "window.background, window.background:backdrop, .background {\n  background-color: %s;\n}\n"
            "headerbar, .titlebar, headerbar:backdrop, .titlebar:backdrop {\n  background-color: %s;\n  background-image: none;\n}\n"
            ".view, textview text, treeview.view, iconview, scrolledwindow > viewport, list, row {\n  background-color: %s;\n}\n"
            ".sidebar, placessidebar, placessidebar list, stacksidebar, .navigation-sidebar {\n  background-color: %s;\n}\n"
            ".card, list.boxed-list, list.content, frame > list, .frame > list {\n  background-color: %s;\n}\n"
            "messagedialog.background, dialog.background, .dialog-vbox {\n  background-color: %s;\n}\n"
            "popover.background, popover.background > contents, popover.menu, menu, .menu, .context-menu {\n  background-color: %s;\n}\n"
            % (w, hb, v, sb, card, win_dlg, pop))


def gtk3_names(c):
    """The names Rewaita's GTK 3 controls use, when no theme defines them."""
    keys = ("window-bg-color", "window-fg-color", "card-bg-color", "red-1", "green-1", "yellow-1")
    out = "".join("@define-color %s %s;\n" % (k, c[k]) for k in keys if k in c)
    return out + "@define-color accent-bg-color @theme_selected_bg_color;\n@define-color accent-fg-color @theme_selected_fg_color;\n"


# ---- the files
def own_import(folder, on):
    path = os.path.join(CONF, folder, "gtk.css")
    try:
        lines = open(path).read().splitlines()
    except OSError:
        lines = []
    has = any("flamingo-extras.css" in l for l in lines)
    if on == has:
        return
    if on:
        at = 0
        for i, l in enumerate(lines):
            if l.strip().startswith("@import"):
                at = i + 1
        lines.insert(at, IMPORT)
    else:
        lines = [l for l in lines if "flamingo-extras.css" not in l]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write("\n".join(lines) + ("\n" if lines else ""))


def write(folder, text):
    """Writes it; says whether anything changed."""
    path = os.path.join(CONF, folder, "flamingo-extras.css")
    try:
        before = open(path).read()
    except OSError:
        before = ""
    if before == text:
        return False
    if text.strip():
        own_import(folder, True)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(text)
    else:
        own_import(folder, False)
        if os.path.exists(path):
            os.remove(path)
    return True


def arrows(on):
    for folder in ("gtk-4.0", "gtk-3.0"):
        for name in ("minimize-symbolic.svg", "maximize-symbolic.svg"):
            dst = os.path.join(CONF, folder, name)
            if on:
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                with open(dst, "w") as f:
                    f.write(read("themes", "window-controls", name))
            elif os.path.exists(dst) and "M2.8" in open(dst).read():
                os.remove(dst)


# ---- Darkly (Qt)
def ini_set(path, section, values):
    try:
        lines = open(path).read().splitlines()
    except OSError:
        lines = []
    out, sec, done, found_sec = [], None, set(), False
    for l in lines:
        m = re.match(r"^\[(.+)\]\s*$", l)
        if m:
            if sec == section:
                out += ["%s=%s" % (k, v) for k, v in values.items() if k not in done and v is not None]
            sec = m.group(1)
            found_sec = found_sec or sec == section
            out.append(l)
            continue
        k = l.partition("=")[0].strip()
        if sec == section and k in values:
            done.add(k)
            if values[k] is not None:
                out.append("%s=%s" % (k, values[k]))
            continue
        out.append(l)
    if sec == section:
        out += ["%s=%s" % (k, v) for k, v in values.items() if k not in done and v is not None]
    elif not found_sec:
        out += ["", "[%s]" % section] + ["%s=%s" % (k, v) for k, v in values.items() if v is not None]
    with open(path, "w") as f:
        f.write("\n".join(out) + "\n")


def ini_get(path, section, key):
    sec = None
    try:
        for l in open(path):
            m = re.match(r"^\[(.+)\]\s*$", l.strip())
            if m:
                sec = m.group(1)
            elif sec == section and l.partition("=")[0].strip() == key:
                return l.partition("=")[2].strip()
    except OSError:
        pass
    return None


def darkly(on, alpha=ALPHA):
    if on:
        if not os.path.exists(DARKLY_BACKUP):
            old = {k: ini_get(DARKLY, "Style", k) for k in DARKLY_KEYS}
            os.makedirs(FLAMINGO, exist_ok=True)
            json.dump(old, open(DARKLY_BACKUP, "w"))
        ini_set(DARKLY, "Style", {k: str(int(alpha * 100)) for k in DARKLY_KEYS})
    elif os.path.exists(DARKLY_BACKUP):
        try:
            old = json.load(open(DARKLY_BACKUP))
        except ValueError:
            old = {}
        ini_set(DARKLY, "Style", {k: old.get(k) for k in DARKLY_KEYS})
        os.remove(DARKLY_BACKUP)


KDEGLOBALS = os.path.join(CONF, "kdeglobals")
KDE_ALPHA = ("Colors:Window", "Colors:View")


def kde_alpha(on, alpha):
    """Qt's window and view backgrounds with the effect's alpha, or without."""
    changed = False
    for sec in KDE_ALPHA:
        v = ini_get(KDEGLOBALS, sec, "BackgroundNormal")
        if not v:
            continue
        parts = [p.strip() for p in v.split(",")]
        if len(parts) not in (3, 4) or not all(p.isdigit() for p in parts):
            continue
        want = ",".join(parts[:3] + ([str(int(round(alpha * 255)))] if on and alpha < 1 else []))
        if want != v:
            ini_set(KDEGLOBALS, sec, {"BackgroundNormal": want})
            changed = True
    if changed:
        # (KDE's programs read their palette again; Darkly makes a window
        # see-through when it is made, so the ones open keep theirs)
        try:
            subprocess.run(["gdbus", "emit", "--session", "--object-path", "/KGlobalSettings", "--signal",
                            "org.kde.KGlobalSettings.notifyChange", "0", "0"], capture_output=True, timeout=5)
        except Exception:
            pass


def apply(everything=True):
    s = settings() if everything else {}
    style = s.get("window_controls", "default")
    effect = s.get("window_effect", "none")
    # (Effect › Blur Windows off: the shell keeps its glass, windows none)
    if s.get("fx_windows") == "0":
        effect = "none"
    # (Window Effect's fine tuning: how much of a window's background is left)
    try:
        alpha = min(max(float(s.get("fx_alpha", ALPHA)), 0.3), 1.0)
    except ValueError:
        alpha = ALPHA
    c, themed = colours()
    css4 = controls("gtk4", style)
    css3 = controls("gtk3", style)
    if s.get("window_controls_compact") == "1":
        css4 += COMPACT["gtk4"]
        css3 += COMPACT["gtk3"]
    if css3 and not themed:
        css3 = gtk3_names(c) + css3
    if effect in ("blur", "glass"):
        css4 += transparent("gtk4", c, alpha)
        css3 += transparent("gtk3", c, alpha)
    changed = write("gtk-4.0", css4)
    changed = write("gtk-3.0", css3) or changed
    arrows(style == "breeze")
    # (Darkly is no longer Flamingo's Qt style, Kvantum is (2026-12-08):
    # Darkly's own settings as they were before Flamingo changed them)
    darkly(False)
    # (Qt's backgrounds stay opaque: an alpha in the colour scheme was
    # painted over a solid window by Darkly —the body darker than its title
    # bar, nothing seen through— 2026-12-07; this takes it out again)
    kde_alpha(False, alpha)
    # (Firefox's and Zen's GNOME themes, Style Applications': their frame
    # see-through with the same opacity, or opaque again; read when they start)
    # And Qt's: Flamingo's Kvantum theme, in the style's colours, its windows
    # see-through with the same opacity or opaque (programs read it when they
    # start)
    for what in ("browsers", "kvantum"):
        try:
            subprocess.Popen([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "adapt-apps.py"), what],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        except OSError:
            pass
    if changed:
        # what Rewaita does: GTK programs read their style again when high
        # contrast flips (open windows take the new CSS at once)
        for v in ("true", "false"):
            subprocess.run(["gsettings", "set", "org.gnome.desktop.a11y.interface", "high-contrast", v], capture_output=True)


def main(a):
    cmd = a[0] if a else "apply"
    if cmd == "apply":
        apply()
    elif cmd == "off":
        apply(everything=False)
    else:
        sys.exit("unknown: " + cmd)


if __name__ == "__main__":
    main(sys.argv[1:])
