#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Flamingo Plasma's window title bars: GNOME's, as KWin's Aurorae theme.

KWin draws the frames of the programs that ask for one (Plasma's own, Qt and
X11 programs); GTK and libadwaita programs draw their own header bars. This
writes an Aurorae (v2: SVG) theme with the title bar Flamingo draws itself in
mainline (parts/wm/windows.plm, from libadwaita 1.10 _header-bar.scss and
_window.scss): 46 px, the sidebar's colour (its backdrop colour while the
window is in the back), a 1 px shade under it, 15 px top corners, a centred
bold title, round 24 px buttons 34 px apart, 7 px from the sides, in the
Window Controls style chosen (Settings › Appearance: Default, Colored, MacOS,
Breeze, Mint, Hidden), and title and buttons at half opacity in the back
(:backdrop > windowhandle). The shadow is mutter's, roughly (0 2 14, 28 %,
16 % in the back), drawn with gradients.

  plasma-deco.py apply [--no-kwin] [--data DIR]
      the theme from what the shell says on its input (JSON, below; none: the
      defaults, light or dark as GNOME's color-scheme), then, unless
      --no-kwin, KWin told: kwinrc [org.kde.kdecoration2] theme and
      ButtonsOnLeft / ButtonsOnRight (from button-layout), and KWin
      reconfigured. Only where the decoration in use is already this one (the
      installer chose it: Flamingo Plasma), so one chosen by hand stays.
      DIR: where the theme goes (default ~/.local/share), aurorae/themes/.

The shell's JSON (logic/litewin.luau, from theme/palette.plm's roles):
  dark, bg, bg_b (backdrop), fg, fg_a, shade_a, accent, accent_fg, red,
  yellow, green (the Colored style's), wc (0 Default … 5 Hidden), left,
  right (button-layout's sides: "minimize,maximize,close"), compact (true:
  Compact Window Decorations, the smaller title bar).

Aurorae keeps a theme while any window uses it, so a change is written to the
other of two folders (Flamingo-A, Flamingo-B), KWin is switched to it, and
the old one removed once KWin has let it go. Bottom corners stay square:
Aurorae cannot round a window's own corners.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.realpath(__file__))
ICONS = os.path.join(HERE, "..", "icons", "w")

# mainline's title bar (parts/wm/windows.plm, geometry.plm wm.tbh)
TBH = 46          # headerbar.titlebar min-height
RADIUS = 15       # $window_radius (the top corners)
BTN = 34          # a button's box (windowcontrols > button, 34 apart)
EDGE = 7          # from the sides
ROUND = 12        # the Default and Colored styles' round button (24 px)
# Compact Window Decorations (the shell's "compact": true; ui.wcc):
# libadwaita's headerbar.default-decoration (_header-bar.scss: 37 px,
# padding 3 4 4 4, buttons 22 px + 4 px padding, 3 px round the icon), as
# parts/wm/geometry.plm draws them
COMPACT = {"TBH": 37, "BTN": 30, "EDGE": 4, "ROUND": 11}
# the shadow: room around the window, and its strength
PL = PR = 14
PT = 12
PB = 18
SHADOW = (0.28, 0.16)    # active, backdrop

LIGHT = {"dark": False, "bg": "#ebebed", "bg_b": "#f2f2f4", "fg": "#000006", "fg_a": 0.8, "shade_a": 0.12}
DARK = {"dark": True, "bg": "#2e2e32", "bg_b": "#28282c", "fg": "#ffffff", "fg_a": 1.0, "shade_a": 0.36}
COMMON = {"accent": "#3584e4", "accent_fg": "#ffffff", "red": "#e01b24", "yellow": "#f5c211", "green": "#2ec27e",
          "wc": 0, "left": "", "right": "close"}
KDE_BUTTON = {"minimize": "I", "maximize": "A", "close": "X"}


def hexcol(c):
    c = str(c or "").strip()
    if re.fullmatch(r"#[0-9a-fA-F]{6}", c):
        return c.lower()
    return None


def rgb(c):
    c = hexcol(c) or "#000000"
    return tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))


def mix(a, b, t):
    x, y = rgb(a), rgb(b)
    return "#%02x%02x%02x" % tuple(round(x[i] + (y[i] - x[i]) * t) for i in range(3))


def defaults():
    """GNOME's color-scheme decides light or dark when the shell says nothing."""
    st = dict(COMMON)
    try:
        out = subprocess.run(["gsettings", "get", "org.gnome.desktop.interface", "color-scheme"],
                             capture_output=True, text=True, timeout=5).stdout
    except (OSError, subprocess.SubprocessError):
        out = ""
    st.update(DARK if "dark" in out else LIGHT)
    return st


def settings(given):
    st = defaults() if not given else dict(COMMON)
    if given:
        st.update(DARK if given.get("dark") else LIGHT)
    for k, v in (given or {}).items():
        if k in ("bg", "bg_b", "fg", "accent", "accent_fg", "red", "yellow", "green"):
            if hexcol(v):
                st[k] = hexcol(v)
        elif k in ("fg_a", "shade_a"):
            try:
                st[k] = max(0.0, min(1.0, float(v)))
            except (TypeError, ValueError):
                pass
        elif k == "wc":
            try:
                st[k] = max(0, min(5, int(v)))
            except (TypeError, ValueError):
                pass
        elif k in ("left", "right", "dark"):
            st[k] = v
        elif k == "compact":
            st[k] = v is True
    return st


# ---------------------------------------------------------------- the icons

def icon_path(name):
    """The path data of one of the Adwaita (or Breeze) symbolic icons Flamingo
    ships (icons/w): 16 × 16, drawn in one colour."""
    try:
        text = open(os.path.join(ICONS, name + "-symbolic.svg")).read()
    except OSError:
        return ""
    return " ".join(re.findall(r'<path[^>]*\sd="([^"]+)"', text))


# ---------------------------------------------------------------- the frame

class Sheet:
    """An SVG of named pieces (KSvg's elements), side by side."""

    def __init__(self):
        self.parts = []
        self.x = 0
        self.h = 0
        self.defs = []

    def piece(self, pid, w, h, body):
        x = self.x
        # (a transparent box gives the piece its size)
        self.parts.append('<g id="%s" transform="translate(%d 0)"><rect width="%g" height="%g" fill="#000000" fill-opacity="0"/>%s</g>'
                          % (pid, x, w, h, body))
        self.x += w + 4
        self.h = max(self.h, h)

    def grad(self, gid, kind, attrs, stops):
        st = "".join('<stop offset="%g" stop-color="#000000" stop-opacity="%.4f"/>' % (o, a) for o, a in stops)
        self.defs.append('<%sGradient id="%s" gradientUnits="userSpaceOnUse" %s>%s</%sGradient>' % (kind, gid, attrs, st, kind))

    def svg(self):
        return ('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d"><defs>%s</defs>%s</svg>\n'
                % (self.x, self.h, "".join(self.defs), "".join(self.parts)))


def falloff(a):
    """A blurred edge outwards from the window: half the strength at its edge,
    nothing 14 px out (a step through a Gaussian, roughly)."""
    return [(0, a * 0.5), (0.25, a * 0.3), (0.55, a * 0.1), (0.8, a * 0.025), (1, 0)]


def frame(sheet, prefix, bg, shade_a, strength):
    """decoration[-inactive]: the shadow round the window, the title bar on top."""
    L = PL + RADIUS
    T = PT + TBH
    B = PB
    at, aside, abot = strength * 0.75, strength * 0.9, strength

    tag = prefix.replace("decoration", "d")
    # top left: the shadow round the corner, down the side; the corner of the title bar
    sheet.grad(tag + "tlr", "radial", 'cx="%d" cy="%d" r="%d" fx="%d" fy="%d"' % (L, PT + RADIUS, RADIUS + 14, L, PT + RADIUS),
               [(o * 14 / (RADIUS + 14) + RADIUS / (RADIUS + 14), a) for o, a in falloff(at)])
    sheet.grad(tag + "tls", "linear", 'x1="%d" y1="0" x2="0" y2="0"' % PL, falloff(aside))
    corner = ('<path d="M%d %d L%d %d A%d %d 0 0 1 %d %d L%d %d Z" fill="%s"/>'
              % (PL, T, PL, PT + RADIUS, RADIUS, RADIUS, L, PT, L, T, bg))
    shade = '<rect x="%d" y="%d" width="%d" height="1" fill="#000006" fill-opacity="%.3f"/>' % (PL, T - 1, L - PL, shade_a)
    sheet.piece(prefix + "-topleft", L, T,
                '<rect width="%d" height="%d" fill="url(#%stlr)"/>' % (L, PT + RADIUS, tag)
                + '<rect y="%d" width="%d" height="%d" fill="url(#%stls)"/>' % (PT + RADIUS, PL, T - PT - RADIUS, tag)
                + corner + shade)
    # top right: the same, the other way round
    sheet.grad(tag + "trr", "radial", 'cx="0" cy="%d" r="%d" fx="0" fy="%d"' % (PT + RADIUS, RADIUS + 14, PT + RADIUS),
               [(o * 14 / (RADIUS + 14) + RADIUS / (RADIUS + 14), a) for o, a in falloff(at)])
    sheet.grad(tag + "trs", "linear", 'x1="%d" y1="0" x2="%d" y2="0"' % (RADIUS, L), falloff(aside))
    sheet.piece(prefix + "-topright", L, T,
                '<rect width="%d" height="%d" fill="url(#%strr)"/>' % (L, PT + RADIUS, tag)
                + '<rect x="%d" y="%d" width="%d" height="%d" fill="url(#%strs)"/>' % (RADIUS, PT + RADIUS, PL, T - PT - RADIUS, tag)
                + '<path d="M%d %d L%d %d A%d %d 0 0 0 0 %d L0 %d Z" fill="%s"/>' % (RADIUS, T, RADIUS, PT + RADIUS, RADIUS, RADIUS, PT, T, bg)
                + '<rect y="%d" width="%d" height="1" fill="#000006" fill-opacity="%.3f"/>' % (T - 1, RADIUS, shade_a))
    # the top: shadow above, the title bar, its shade
    sheet.grad(tag + "t", "linear", 'x1="0" y1="%d" x2="0" y2="0"' % PT, falloff(at))
    sheet.piece(prefix + "-top", 10, T,
                '<rect width="10" height="%d" fill="url(#%st)"/>' % (PT, tag)
                + '<rect y="%d" width="10" height="%d" fill="%s"/>' % (PT, TBH, bg)
                + '<rect y="%d" width="10" height="1" fill="#000006" fill-opacity="%.3f"/>' % (T - 1, shade_a))
    # the sides (their inner part lies under the program: nothing)
    sheet.grad(tag + "l", "linear", 'x1="%d" y1="0" x2="0" y2="0"' % PL, falloff(aside))
    sheet.piece(prefix + "-left", L, 10, '<rect width="%d" height="10" fill="url(#%sl)"/>' % (PL, tag))
    sheet.grad(tag + "r", "linear", 'x1="%d" y1="0" x2="%d" y2="0"' % (RADIUS, L), falloff(aside))
    sheet.piece(prefix + "-right", L, 10, '<rect x="%d" width="%d" height="10" fill="url(#%sr)"/>' % (RADIUS, PL, tag))
    # the bottom: square corners, the shadow below and round them
    sheet.grad(tag + "b", "linear", 'x1="0" y1="0" x2="0" y2="%d"' % B, falloff(abot))
    sheet.grad(tag + "blr", "radial", 'cx="%d" cy="0" r="%d" fx="%d" fy="0"' % (PL, B, PL), falloff((abot + aside) / 2))
    sheet.grad(tag + "brr", "radial", 'cx="%d" cy="0" r="%d" fx="%d" fy="0"' % (RADIUS, B, RADIUS), falloff((abot + aside) / 2))
    sheet.piece(prefix + "-bottomleft", L, B,
                '<rect width="%d" height="%d" fill="url(#%sblr)"/>' % (PL, B, tag)
                + '<rect x="%d" width="%d" height="%d" fill="url(#%sb)"/>' % (PL, RADIUS, B, tag))
    sheet.piece(prefix + "-bottom", 10, B, '<rect width="10" height="%d" fill="url(#%sb)"/>' % (B, tag))
    sheet.piece(prefix + "-bottomright", L, B,
                '<rect width="%d" height="%d" fill="url(#%sb)"/>' % (RADIUS, B, tag)
                + '<rect x="%d" width="%d" height="%d" fill="url(#%sbrr)"/>' % (RADIUS, PL, B, tag))
    sheet.piece(prefix + "-center", 10, 10, "")


def maximized(sheet, prefix, bg, shade_a):
    """decoration-maximized[-inactive]: the title bar alone, square (its centre:
    Aurorae draws a maximized window's frame without borders)."""
    shade = '<rect y="%d" width="%%d" height="1" fill="#000006" fill-opacity="%.3f"/>' % (TBH - 1, shade_a)
    for side in ("topleft", "topright"):
        sheet.piece(prefix + "-" + side, 1, TBH, '<rect width="1" height="%d" fill="%s"/>' % (TBH, bg) + shade % 1)
    sheet.piece(prefix + "-top", 10, TBH, '<rect width="10" height="%d" fill="%s"/>' % (TBH, bg) + shade % 10)
    for side in ("left", "right", "bottomleft", "bottomright"):
        sheet.piece(prefix + "-" + side, 1, 1, "")
    sheet.piece(prefix + "-bottom", 10, 1, "")
    # (Aurorae draws a maximized window's frame with no borders, KSvg's
    # NoBorder: the centre alone, stretched over the title bar; empty, the
    # title bar was see-through)
    sheet.piece(prefix + "-center", 10, TBH, '<rect width="10" height="%d" fill="%s"/>' % (TBH, bg) + shade % 10)


def decoration_svg(st):
    s = Sheet()
    frame(s, "decoration", st["bg"], st["shade_a"], SHADOW[0])
    frame(s, "decoration-inactive", st["bg_b"], st["shade_a"], SHADOW[1])
    maximized(s, "decoration-maximized", st["bg"], st["shade_a"])
    maximized(s, "decoration-maximized-inactive", st["bg_b"], st["shade_a"])
    return s.svg()


# ---------------------------------------------------------------- the buttons

def button_svg(st, kind, restore=False):
    """kind: 1 minimize, 2 maximize, 3 close; restore: maximize's other face.
    Each state: active, hover, pressed, then the same in the back (half)."""
    wc = st["wc"]
    fg, fa, bg = st["fg"], st["fg_a"], st["bg"]
    col = {1: st["yellow"], 2: st["green"], 3: st["red"]}[kind]
    c = BTN / 2
    # the icon: Adwaita's, or Breeze's arrows (Breeze style), 16 px (12: MacOS)
    if wc == 3 and kind in (1, 2) and not restore:
        name = "breeze-minimize" if kind == 1 else "breeze-maximize"
    else:
        name = {1: "window-minimize", 2: "window-restore" if restore else "window-maximize", 3: "window-close"}[kind]
    d = icon_path(name)
    isz = 12 if wc == 2 else 16

    def icon(color, alpha):
        if not d or alpha <= 0:
            return ""
        k = isz / 16
        return ('<path transform="translate(%g %g) scale(%g)" d="%s" fill="%s" fill-opacity="%.3f"/>'
                % (c - isz / 2, c - isz / 2, k, d, color, alpha))

    def circle(r, color, alpha):
        if alpha <= 0:
            return ""
        return '<circle cx="%g" cy="%g" r="%g" fill="%s" fill-opacity="%.3f"/>' % (c, c, r, color, alpha)

    def face(hover, pressed, back):
        hp = 1 if (hover or pressed) else 0
        if wc in (0, 1):
            out = circle(ROUND, fg, fa * (0.10 + 0.05 * hover + 0.15 * pressed))
            out += icon(col, 1) if wc == 1 else icon(fg, fa)
        elif wc == 2:
            out = circle(8.5, fg if back else col, (0.2 if back else 1) * (1 - 0.2 * pressed))
            out += icon(bg, 1) if hover or pressed else ""
        elif wc == 3:
            out = circle(11, st["red"] if kind == 3 else fg, hp)
            out += icon(mix(fg, "#ffffff" if kind == 3 else bg, hp), fa if not hp else 1)
        else:
            if kind == 3:
                out = circle(11, st["accent"], 1 - 0.1 * hover - 0.2 * pressed)
                out += icon(st["accent_fg"], 1)
            else:
                out = circle(11, fg, fa * (0.10 * hover + 0.15 * pressed))
                out += icon(fg, fa)
        # :backdrop > windowhandle: opacity(.5)
        return '<g opacity="%.2f">%s</g>' % (0.5 if back else 1, out)

    s = Sheet()
    for prefix, hover, pressed, back in (("active", 0, 0, False), ("hover", 1, 0, False), ("pressed", 0, 1, False),
                                         ("inactive", 0, 0, True), ("hover-inactive", 1, 0, True),
                                         ("pressed-inactive", 0, 1, True), ("deactivated", 0, 0, False),
                                         ("deactivated-inactive", 0, 0, True)):
        body = face(hover, pressed, back)
        if prefix.startswith("deactivated"):
            body = '<g opacity="0.5">%s</g>' % body
        s.piece(prefix + "-center", BTN, BTN, body)
    return s.svg()


def colour_entry(c, a):
    r, g, b = rgb(c)
    return "%d,%d,%d,%d" % (r, g, b, round(255 * a))


def rc(st):
    return "\n".join([
        "[General]",
        "TitleAlignment=Center",
        "TitleVerticalAlignment=Center",
        "ActiveTextColor=" + colour_entry(st["fg"], st["fg_a"]),
        "InactiveTextColor=" + colour_entry(st["fg"], st["fg_a"] * 0.5),
        "Animation=0",
        "DecorationPosition=0",
        "",
        "[Layout]",
        "BorderLeft=0", "BorderRight=0", "BorderTop=0", "BorderBottom=0",
        "TitleEdgeTop=0", "TitleEdgeBottom=0", "TitleEdgeLeft=%d" % EDGE, "TitleEdgeRight=%d" % EDGE,
        "TitleEdgeTopMaximized=0", "TitleEdgeBottomMaximized=0",
        "TitleEdgeLeftMaximized=%d" % EDGE, "TitleEdgeRightMaximized=%d" % EDGE,
        "TitleBorderLeft=%d" % EDGE, "TitleBorderRight=%d" % EDGE,
        "TitleHeight=%d" % TBH,
        "ButtonWidth=%d" % BTN, "ButtonHeight=%d" % BTN, "ButtonSpacing=0",
        "ButtonMarginTop=%d" % ((TBH - BTN) // 2), "ButtonMarginTopMaximized=%d" % ((TBH - BTN) // 2),
        "ExplicitButtonSpacer=10",
        "PaddingLeft=%d" % PL, "PaddingRight=%d" % PR, "PaddingTop=%d" % PT, "PaddingBottom=%d" % PB,
        "",
    ])


def write_theme(root, name, st):
    d = os.path.join(root, "aurorae", "themes", name)
    os.makedirs(d, exist_ok=True)
    files = {
        "metadata.desktop": "[Desktop Entry]\nName=Flamingo\nComment=GNOME's title bars, in Flamingo's colours (written by Flamingo: tools/plasma-deco.py)\n"
                            "X-KDE-PluginInfo-Name=%s\nX-KDE-PluginInfo-Author=Flamingo\nX-KDE-PluginInfo-License=GPL-3.0-or-later\n" % name,
        name + "rc": rc(st),
        "decoration.svg": decoration_svg(st),
        "minimize.svg": button_svg(st, 1),
        "maximize.svg": button_svg(st, 2),
        "restore.svg": button_svg(st, 2, restore=True),
        "close.svg": button_svg(st, 3),
    }
    for f, text in files.items():
        tmp = os.path.join(d, f + ".new")
        with open(tmp, "w") as fh:
            fh.write(text)
        os.replace(tmp, os.path.join(d, f))
    return d


# ---------------------------------------------------------------- KWin

GROUP = "org.kde.kdecoration2"
PREFIX = "__aurorae__svg__"


def kread(group, key):
    tool = shutil.which("kreadconfig6") or shutil.which("kreadconfig5")
    if not tool:
        return None
    out = subprocess.run([tool, "--file", "kwinrc", "--group", group, "--key", key], capture_output=True, text=True)
    return out.stdout.strip()


def kwrite(group, key, value):
    tool = shutil.which("kwriteconfig6") or shutil.which("kwriteconfig5")
    if tool:
        subprocess.run([tool, "--file", "kwinrc", "--group", group, "--key", key, value])


def buttons(side):
    out = ""
    for b in (side or "").split(","):
        out += KDE_BUTTON.get(b.strip(), "")
    return out


def reconfigure():
    try:
        subprocess.run(["gdbus", "call", "--session", "--timeout", "5", "--dest", "org.kde.KWin", "--object-path", "/KWin",
                        "--method", "org.kde.KWin.reconfigure"], capture_output=True, timeout=8)
    except (OSError, subprocess.SubprocessError):
        pass


def apply(argv):
    no_kwin = "--no-kwin" in argv
    root = os.path.join(os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"))
    if "--data" in argv:
        root = argv[argv.index("--data") + 1]
    given = None
    if not sys.stdin.isatty():
        text = sys.stdin.read().strip()
        if text:
            try:
                given = json.loads(text)
            except ValueError:
                print("plasma-deco: what was said is not JSON", file=sys.stderr)
                return 2
    st = settings(given)
    if st.get("compact"):
        globals().update(COMPACT)
    theme = kread(GROUP, "theme") or ""
    ours = theme in (PREFIX + "Flamingo-A", PREFIX + "Flamingo-B")
    # the other folder than the one in use (Aurorae keeps that one while windows use it)
    name = "Flamingo-B" if theme == PREFIX + "Flamingo-A" else "Flamingo-A"
    if no_kwin or not ours:
        name = theme[len(PREFIX):] if ours else "Flamingo-A"
    d = write_theme(root, name, st)
    left, right = buttons(st.get("left")), buttons(st.get("right"))
    if st["wc"] == 5:
        left = right = ""
    if no_kwin or not ours:
        print(d)
        return 0
    kwrite(GROUP, "theme", PREFIX + name)
    kwrite(GROUP, "ButtonsOnLeft", left)
    kwrite(GROUP, "ButtonsOnRight", right)
    reconfigure()
    # the old copy, once KWin has let it go
    old = os.path.join(root, "aurorae", "themes", "Flamingo-A" if name == "Flamingo-B" else "Flamingo-B")
    time.sleep(2)
    if kread(GROUP, "theme") == PREFIX + name:
        shutil.rmtree(old, ignore_errors=True)
    print(d)
    return 0


def main(argv):
    if argv and argv[0] == "apply":
        return apply(argv[1:])
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
