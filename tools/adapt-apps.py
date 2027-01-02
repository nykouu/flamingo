#!/usr/bin/env python3
"""Flamingo: Appearance › Style › Style Applications.

Programs that keep colours of their own (terminals, editors, system
monitors, shells and prompts, browsers, creative tools, launchers and
chat programs, and websites in Firefox and Zen) get the style's colours: the palette theme chosen in Appearance
(themes/*.json, through tools/theme.py), or GNOME's own (libadwaita's
palette, the style's light or dark, the accent). Each program gets a file of
Flamingo's that its own configuration includes or names, and the lines this
adds to that configuration are marked; what was there before is kept in
~/.config/flamingo/adapt-apps.json and put back when the program (or the
whole option) is turned off.

  adapt-apps.py list           JSON: {"on": bool, "apps": [{id, name, installed, on}]}
  adapt-apps.py apply          the colours to every program turned on (nothing when the
                               option is off); run when the style, theme or accent changes
  adapt-apps.py set on|off     the option; off puts every program back
  adapt-apps.py app ID on|off  one program in or out
  adapt-apps.py sites          JSON: the sites Websites styles, [{id, name, on}]
  adapt-apps.py site ID on|off one site in or out (settings.conf websites_off);
                               @history: the browsers' history read for the
                               addresses of self-hosted apps (websites_history)
  adapt-apps.py browsers       Firefox and Zen alone: their frame see-through or not, as
                               Settings › Appearance › Effect says (tools/gtk-extras.py),
                               and Transparent Browsers' flags in their profiles
  adapt-apps.py update         what is fetched from the web (Catppuccin's
                               userstyles), pulled once a week; applied again
                               when it changed (the shell runs it daily)

Settings live in ~/.config/flamingo/settings.conf (adapt_apps, adapt_apps_off),
through tools/flamingo-conf.py.
"""
import glob
import hashlib
import json
import os
import re
import shlex
import shutil
import struct
import subprocess
import sys
import tempfile
import time
from xml.etree import ElementTree

HERE = os.path.dirname(os.path.realpath(__file__))
ROOT = os.path.dirname(HERE)
HOME = os.path.expanduser("~")
CONF = os.environ.get("XDG_CONFIG_HOME") or os.path.join(HOME, ".config")
DATA = os.environ.get("XDG_DATA_HOME") or os.path.join(HOME, ".local", "share")
FLAMINGO = os.path.join(CONF, "flamingo")
STATE = os.path.join(FLAMINGO, "adapt-apps.json")
MARK = "Flamingo (Appearance › Adapt Applications)"
# the terminals whose background follows Window Opacity (term_alpha): applied
# again with the browsers when Settings' Effect changes (tools/gtk-extras.py)
TERMINALS = {"alacritty", "kitty", "foot", "ghostty", "wezterm", "konsole", "gnome-terminal", "tilix", "ptyxis",
             "xfce4-terminal", "terminator", "blackbox", "qterminal"}
ASK = False         # an option turned on by hand: a password may be asked (Spotify)
ASK_OFF = False     # and turned off by hand (Spotify's updates let through again)


def shlex_q(s):
    import shlex
    return shlex.quote(s)
sys.path.insert(0, HERE)

# libadwaita's palette (GNOME's named colours), 1 the lightest
ADW = {
    "blue": ["#99c1f1", "#62a0ea", "#3584e4", "#1c71d8", "#1a5fb4"],
    "green": ["#8ff0a4", "#57e389", "#33d17a", "#2ec27e", "#26a269"],
    "yellow": ["#f9f06b", "#f8e45c", "#f6d32d", "#f5c211", "#e5a50a"],
    "orange": ["#ffbe6f", "#ffa348", "#ff7800", "#e66100", "#c64600"],
    "red": ["#f66151", "#ed333b", "#e01b24", "#c01c28", "#a51d2d"],
    "purple": ["#dc8add", "#c061cb", "#9141ac", "#813d9c", "#613583"],
    "brown": ["#cdab8f", "#b5835a", "#986a44", "#865e3c", "#63452c"],
}
ACCENTS = {"blue": "#3584e4", "teal": "#2190a4", "green": "#3a944a", "yellow": "#c88800", "orange": "#ed5b00",
           "red": "#e62d42", "pink": "#d56199", "purple": "#9141ac", "slate": "#6f8396"}


# ---- colours
def hsl_of(h):
    """A colour's hue, saturation and lightness: (degrees, %, %)"""
    import colorsys
    r, g, b = (x / 255 for x in rgb(h))
    hh, l, ss = colorsys.rgb_to_hls(r, g, b)
    return round(hh * 360) % 360, round(ss * 100), round(l * 100)


def rgb(h):
    h = h.lstrip("#")[:6]
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def hexc(c):
    return "#%02x%02x%02x" % tuple(max(0, min(255, round(v))) for v in c)


def mix(a, b, t):
    a, b = rgb(a), rgb(b)
    return hexc([a[i] + (b[i] - a[i]) * t for i in range(3)])


def lum(h):
    def ch(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (ch(v) for v in rgb(h))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def gget(key):
    try:
        out = subprocess.run(["gsettings", "get", "org.gnome.desktop.interface", key],
                             capture_output=True, text=True, timeout=5).stdout
    except Exception:
        return ""
    return out.strip().strip("'")


def palette():
    """The style's colours: bg, fg, accent, accent_fg, dark, and each hue's five shades."""
    st = {}
    try:
        st = json.load(open(os.path.join(FLAMINGO, "theme.json")))
    except (OSError, ValueError):
        pass
    tid = st.get("id") or "default"
    named = {}
    for n, c in zip(st.get("accent_names") or [], st.get("accents") or []):
        named[str(n).lower().replace(" ", "")] = c
    if tid != "default":
        colors = dict(st.get("roles") or {})
        try:
            import theme
            for t in theme.load_themes():
                if t.get("id") == tid:
                    colors = dict(theme.full(t.get("colors") or {}), **colors)
                    # (a palette's own named colours: Catppuccin's are
                    # Rosewater … Lavender, which Websites uses as they are)
                    for n, c in zip(t.get("accent_names") or [], t.get("accents") or []):
                        named[str(n).lower().replace(" ", "")] = c
                    break
        except Exception:
            pass
        dark = bool(st.get("dark", True))
        bg = colors.get("window-bg-color") or ("#222226" if dark else "#fafafb")
        fg = colors.get("window-fg-color") or ("#ffffff" if dark else "#333338")
        hues = {}
        for k in ADW:
            shades = [colors.get("%s-%d" % (k, n)) for n in range(1, 6)]
            hues[k] = [s for s in shades if s] or ADW[k]
        acc = colors.get("accent") or ACCENTS.get(st.get("accent_gnome") or "", "#3584e4")
        acc_fg = colors.get("accent-fg") or ("#ffffff" if lum(acc) < 0.4 else "#1e1e1e")
    else:
        dark = gget("color-scheme") != "prefer-light"
        bg, fg = ("#222226", "#ffffff") if dark else ("#fafafb", "#333338")
        hues = dict(ADW)
        acc = st.get("accent_custom") or ACCENTS.get(gget("accent-color"), "#3584e4")
        acc_fg = "#ffffff" if not st.get("accent_custom") or lum(acc) < 0.4 else "#1e1e1e"
        colors = {}
    return {"bg": bg, "fg": fg, "dark": dark, "accent": acc, "accent_fg": acc_fg, "hues": hues, "adw": tid == "default",
            "roles": colors, "named": named}


def pick(p, hue):
    """The shade of a hue that reads on the background: the lightest that does
    on a dark one, a darker one on a light one."""
    shades = p["hues"].get(hue) or ADW[hue]
    # (a palette theme's first shade is its own colour of that name; its
    # others can be other colours of the palette: the first, if it reads)
    if not p.get("adw") and contrast(shades[0], p["bg"]) >= 2:
        return shades[0]
    order = shades if p["dark"] else shades[2:] + shades[1::-1]
    for s in order:
        if contrast(s, p["bg"]) >= 3:
            return s
    return max(shades, key=lambda s: contrast(s, p["bg"]))


def ansi(p):
    """The 16 terminal colours."""
    bg, fg = p["bg"], p["fg"]
    red, green, yellow, blue, purple = (pick(p, h) for h in ("red", "green", "yellow", "blue", "purple"))
    cyan = mix(blue, green, 0.5)
    normal = [mix(bg, fg, 0.18), red, green, yellow, blue, purple, cyan, mix(fg, bg, 0.15)]
    up = "#ffffff" if p["dark"] else "#000000"
    bright = [mix(bg, fg, 0.4)] + [mix(c, up, 0.15) for c in normal[1:7]] + [fg]
    return normal, bright


# ---- files
def read(path):
    try:
        with open(path) as f:
            return f.read()
    except OSError:
        return None


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".flamingo.tmp"
    with open(tmp, "w") as f:
        f.write(text)
    os.replace(tmp, path)


def remove(path):
    try:
        os.remove(path)
    except OSError:
        pass


def load_state():
    try:
        return json.load(open(STATE))
    except (OSError, ValueError):
        return {}


def save_state(s):
    write(STATE, json.dumps(s, indent=1) + "\n")


def has(cmd, flatpak=None):
    if shutil.which(cmd):
        return True
    return bool(flatpak) and flatpak in flatpaks()


_FLATPAKS = None


def flatpaks():
    """The flatpak apps installed (asked once a run)."""
    global _FLATPAKS
    if _FLATPAKS is None:
        try:
            out = subprocess.run(["flatpak", "list", "--app", "--columns=application"], capture_output=True,
                                 text=True, timeout=10).stdout
            _FLATPAKS = set(out.split())
        except Exception:
            _FLATPAKS = set()
    return _FLATPAKS


# ---- the programs
def term_alpha():
    """A terminal's background: opaque, or Window Opacity's see-through when
    Settings' Effect makes windows see-through (Blur or Liquid Glass with
    Blur Windows on), the compositor's glass behind it (2026-12-08)"""
    a = fx_alpha()
    return 1.0 if a is None else round(a, 2)


class App:
    id = name = cmd = ""
    CREDIT = ""             # what it is given, by whom (Settings shows it under the name)

    def installed(self):
        return has(self.cmd)

    def apply(self, p, state):
        raise NotImplementedError

    def revert(self, state):
        raise NotImplementedError


class Alacritty(App):
    id, name, cmd = "alacritty", "Alacritty", "alacritty"
    DIR = os.path.join(CONF, "alacritty")
    OWN = os.path.join(DIR, "flamingo-colors.toml")
    REF = "~/.config/alacritty/flamingo-colors.toml"

    def apply(self, p, state):
        n, b = ansi(p)
        names = ["black", "red", "green", "yellow", "blue", "magenta", "cyan", "white"]
        out = "# %s: written again when the style changes\n" % MARK
        out += '[colors.primary]\nbackground = "%s"\nforeground = "%s"\n' % (p["bg"], p["fg"])
        out += '[colors.cursor]\ncursor = "%s"\ntext = "%s"\n' % (p["accent"], p["accent_fg"])
        out += '[colors.selection]\nbackground = "%s"\ntext = "%s"\n' % (p["accent"], p["accent_fg"])
        out += "[colors.normal]\n" + "".join('%s = "%s"\n' % (k, v) for k, v in zip(names, n))
        out += "[colors.bright]\n" + "".join('%s = "%s"\n' % (k, v) for k, v in zip(names, b))
        out += "[window]\nopacity = %s\n" % term_alpha()
        write(self.OWN, out)
        main = os.path.join(self.DIR, "alacritty.toml")
        text = read(main) or ""
        # (the main file's own window opacity would win over the import:
        # commented out while Flamingo sets it, given back by Revert)
        off = re.sub(r"(?m)^(\s*opacity\s*=.*)$", lambda m: "# %s  # %s" % (m.group(1), MARK + ": Window Opacity"),
                     self.window_part(text)[1])
        if off != self.window_part(text)[1]:
            a, part, b = self.window_part(text)
            text = a + off + b
            write(main, text)
        if "flamingo-colors.toml" in text:
            return
        m = re.search(r'(?m)^import\s*=\s*\[', text)
        if m:
            # its own list of imports: ours first (the program's own file still wins)
            text = text[:m.end()] + ' "%s",' % self.REF + text[m.end():]
        elif re.search(r"(?m)^\[general\]\s*$", text):
            text = re.sub(r"(?m)^\[general\]\s*$", '[general]\nimport = ["%s"]  # %s' % (self.REF, MARK), text, count=1)
        else:
            text = text.rstrip("\n") + ("\n\n" if text.strip() else "") + '[general]  # %s\nimport = ["%s"]\n' % (MARK, self.REF)
        write(main, text)

    @staticmethod
    def window_part(text):
        """(before, the [window] table, after)"""
        m = re.search(r"(?m)^\[window\]\s*$", text)
        if not m:
            return text, "", ""
        n = re.search(r"(?m)^\[", text[m.end():])
        end = m.end() + n.start() if n else len(text)
        return text[:m.start()], text[m.start():end], text[end:]

    def revert(self, state):
        main = os.path.join(self.DIR, "alacritty.toml")
        text = read(main)
        if text is not None and MARK + ": Window Opacity" in text:
            text = re.sub(r"(?m)^# (\s*opacity\s*=.*?)  # %s$" % re.escape(MARK + ": Window Opacity"), r"\1", text)
            write(main, text)
        if text is not None and "flamingo-colors.toml" in text:
            text = re.sub(r'\n*\[general\]  # %s\nimport = \["%s"\]\n' % (re.escape(MARK), re.escape(self.REF)), "\n", text)
            text = re.sub(r'(?m)^import = \["%s"\]  # %s\n' % (re.escape(self.REF), re.escape(MARK)), "", text)
            text = text.replace(' "%s",' % self.REF, "")
            write(main, text)
        remove(self.OWN)


class Kitty(App):
    id, name, cmd = "kitty", "Kitty", "kitty"
    DIR = os.path.join(CONF, "kitty")
    OWN = os.path.join(DIR, "flamingo-colors.conf")
    LINE = "include flamingo-colors.conf  # " + MARK

    def apply(self, p, state):
        n, b = ansi(p)
        out = "# %s\nforeground %s\nbackground %s\ncursor %s\ncursor_text_color %s\nselection_foreground %s\nselection_background %s\n" % (
            MARK, p["fg"], p["bg"], p["accent"], p["accent_fg"], p["accent_fg"], p["accent"])
        out += "".join("color%d %s\n" % (i, c) for i, c in enumerate(n + b))
        out += "background_opacity %s\n" % term_alpha()
        write(self.OWN, out)
        main = os.path.join(self.DIR, "kitty.conf")
        text = read(main) or ""
        if "flamingo-colors.conf" not in text:
            write(main, text.rstrip("\n") + ("\n" if text.strip() else "") + self.LINE + "\n")
        subprocess.run(["pkill", "-USR1", "-x", "kitty"], capture_output=True)   # kitty reads its config again

    def revert(self, state):
        main = os.path.join(self.DIR, "kitty.conf")
        text = read(main)
        if text is not None and self.LINE in text:
            write(main, text.replace(self.LINE + "\n", "").replace(self.LINE, ""))
        remove(self.OWN)


class Foot(App):
    id, name, cmd = "foot", "Foot", "foot"
    DIR = os.path.join(CONF, "foot")
    OWN = os.path.join(DIR, "flamingo-colors.ini")
    LINE = "include=~/.config/foot/flamingo-colors.ini  # " + MARK

    def apply(self, p, state):
        n, b = ansi(p)
        h = lambda c: c.lstrip("#")
        out = "# %s\n[colors]\nalpha=%s\nforeground=%s\nbackground=%s\nselection-foreground=%s\nselection-background=%s\n" % (
            MARK, term_alpha(), h(p["fg"]), h(p["bg"]), h(p["accent_fg"]), h(p["accent"]))
        out += "".join("regular%d=%s\n" % (i, h(c)) for i, c in enumerate(n))
        out += "".join("bright%d=%s\n" % (i, h(c)) for i, c in enumerate(b))
        write(self.OWN, out)
        main = os.path.join(self.DIR, "foot.ini")
        text = read(main) or ""
        if "flamingo-colors.ini" in text:
            return
        if re.search(r"(?m)^\[main\]\s*$", text):
            text = re.sub(r"(?m)^\[main\]\s*$", "[main]\n" + self.LINE, text, count=1)
        else:
            text = self.LINE + "\n" + text       # (keys before any section are [main]'s)
        write(main, text)

    def revert(self, state):
        main = os.path.join(self.DIR, "foot.ini")
        text = read(main)
        if text is not None and self.LINE in text:
            write(main, text.replace(self.LINE + "\n", ""))
        remove(self.OWN)


def ini_get(path, section, key):
    sec = None
    for line in (read(path) or "").splitlines():
        s = line.strip()
        if s.startswith("[") and s.endswith("]"):
            sec = s[1:-1]
        elif sec == section and "=" in s and s.split("=", 1)[0].strip() == key:
            return s.split("=", 1)[1].strip()
    return None


def ink(c):
    """Text that reads on a colour: white, or nearly black."""
    return "#ffffff" if contrast(c, "#ffffff") >= contrast(c, "#1a1a1e") else "rgba(0, 0, 6, 0.8)"


def ini_set(path, section, key, value):
    """Sets one key, keeping every other line; value None takes it out."""
    lines = (read(path) or "").splitlines()
    out, sec, done, seen = [], None, False, False
    for line in lines:
        s = line.strip()
        if s.startswith("[") and s.endswith("]"):
            if sec == section and not done and value is not None:
                out.append("%s=%s" % (key, value))
                done = True
            sec = s[1:-1]
            seen = seen or sec == section
        elif sec == section and "=" in s and s.split("=", 1)[0].strip() == key:
            if value is not None and not done:
                out.append("%s=%s" % (key, value))
            done = True
            continue
        out.append(line)
    if not done and value is not None:
        if sec != section:
            if not seen:
                out += ["", "[%s]" % section]
            else:
                # (the section is there, but earlier: put it at its end)
                for i in range(len(out) - 1, -1, -1):
                    if out[i].strip() == "[%s]" % section:
                        j = i + 1
                        while j < len(out) and not out[j].strip().startswith("["):
                            j += 1
                        out.insert(j, "%s=%s" % (key, value))
                        break
                write(path, "\n".join(out) + "\n")
                return
        out.append("%s=%s" % (key, value))
    write(path, "\n".join(out) + "\n")


class Konsole(App):
    id, name, cmd = "konsole", "Konsole", "konsole"
    DIR = os.path.join(DATA, "konsole")
    OWN = os.path.join(DIR, "Flamingo.colorscheme")
    RC = os.path.join(CONF, "konsolerc")

    def apply(self, p, state):
        n, b = ansi(p)
        c = lambda h: ",".join(str(v) for v in rgb(h))
        out = "; %s\n[General]\nDescription=Flamingo\nOpacity=%s\n\n" % (MARK, term_alpha())
        out += "[Background]\nColor=%s\n\n[BackgroundIntense]\nColor=%s\n\n" % (c(p["bg"]), c(p["bg"]))
        out += "[Foreground]\nColor=%s\n\n[ForegroundIntense]\nColor=%s\n\n" % (c(p["fg"]), c(p["fg"]))
        for i in range(8):
            out += "[Color%d]\nColor=%s\n\n[Color%dIntense]\nColor=%s\n\n" % (i, c(n[i]), i, c(b[i]))
        write(self.OWN, out)
        prof = ini_get(self.RC, "Desktop Entry", "DefaultProfile")
        mine = state.setdefault("konsole", {})
        if not prof:
            prof = "Flamingo.profile"
            path = os.path.join(self.DIR, prof)
            if not os.path.exists(path):
                write(path, "[General]\nName=Flamingo\nParent=FALLBACK/\n\n[Appearance]\nColorScheme=Flamingo\n")
                mine["made_profile"] = prof
            ini_set(self.RC, "Desktop Entry", "DefaultProfile", prof)
            mine["set_default"] = True
        path = os.path.join(self.DIR, prof)
        old = ini_get(path, "Appearance", "ColorScheme")
        if old != "Flamingo":
            mine.setdefault("profile", prof)
            mine.setdefault("scheme", old)
            ini_set(path, "Appearance", "ColorScheme", "Flamingo")

    def revert(self, state):
        mine = state.pop("konsole", {})
        if mine.get("profile"):
            ini_set(os.path.join(self.DIR, mine["profile"]), "Appearance", "ColorScheme", mine.get("scheme"))
        if mine.get("set_default"):
            ini_set(self.RC, "Desktop Entry", "DefaultProfile", None)
        if mine.get("made_profile"):
            remove(os.path.join(self.DIR, mine["made_profile"]))
        remove(self.OWN)


class Btop(App):
    id, name, cmd = "btop", "btop", "btop"
    DIR = os.path.join(CONF, "btop")
    OWN = os.path.join(DIR, "themes", "flamingo.theme")
    CONFF = os.path.join(DIR, "btop.conf")

    def apply(self, p, state):
        n, _ = ansi(p)
        g = lambda a, b2, c: '"%s" "%s" "%s"' % (a, b2, c)
        red, green, yellow = n[1], n[2], n[3]
        theme = {
            "main_bg": p["bg"], "main_fg": p["fg"], "title": p["fg"], "hi_fg": p["accent"],
            "selected_bg": p["accent"], "selected_fg": p["accent_fg"], "inactive_fg": mix(p["fg"], p["bg"], 0.5),
            "graph_text": p["fg"], "meter_bg": mix(p["bg"], p["fg"], 0.15), "proc_misc": p["accent"],
            "cpu_box": p["accent"], "mem_box": green, "net_box": n[5], "proc_box": n[4],
            "div_line": mix(p["bg"], p["fg"], 0.25),
        }
        out = "# %s\n" % MARK + "".join('theme[%s]="%s"\n' % (k, v) for k, v in theme.items())
        for k in ("temp", "cpu", "free", "cached", "available", "used", "download", "upload", "process"):
            out += 'theme[%s_start]="%s"\ntheme[%s_mid]="%s"\ntheme[%s_end]="%s"\n' % (k, green, k, yellow, k, red)
        write(self.OWN, out)
        text = read(self.CONFF)
        if text is None:
            return                              # btop writes it on its first run: next time
        m = re.search(r'(?m)^color_theme\s*=\s*"([^"]*)"', text)
        if m and m.group(1) != "flamingo":
            state.setdefault("btop", {"theme": m.group(1)})
        if m:
            text = text[:m.start()] + 'color_theme = "flamingo"' + text[m.end():]
        else:
            text += '\ncolor_theme = "flamingo"\n'
        write(self.CONFF, text)

    def revert(self, state):
        old = state.pop("btop", {}).get("theme", "Default")
        text = read(self.CONFF)
        if text is not None:
            write(self.CONFF, re.sub(r'(?m)^color_theme\s*=\s*"flamingo"', 'color_theme = "%s"' % old, text))
        remove(self.OWN)


class Fish(App):
    id, name, cmd = "fish", "fish", "fish"
    OWN = os.path.join(CONF, "fish", "conf.d", "flamingo-colors.fish")

    def apply(self, p, state):
        n, b = ansi(p)
        h = lambda c: c.lstrip("#")
        v = {
            "fish_color_normal": h(p["fg"]), "fish_color_command": h(n[4]), "fish_color_keyword": h(n[5]),
            "fish_color_quote": h(n[2]), "fish_color_redirection": h(n[6]), "fish_color_end": h(n[3]),
            "fish_color_error": h(n[1]), "fish_color_param": h(p["fg"]), "fish_color_comment": h(b[0]),
            "fish_color_operator": h(n[6]), "fish_color_escape": h(n[5]), "fish_color_autosuggestion": h(b[0]),
            "fish_color_selection": "--background=" + h(p["accent"]), "fish_color_search_match": "--background=" + h(mix(p["bg"], p["accent"], 0.35)),
            "fish_pager_color_prefix": h(p["accent"]), "fish_pager_color_completion": h(p["fg"]),
            "fish_pager_color_description": h(b[0]), "fish_color_valid_path": "--underline",
        }
        out = "# %s\n" % MARK + "".join("set -g %s %s\n" % (k, val) for k, val in v.items())
        write(self.OWN, out)

    def revert(self, state):
        remove(self.OWN)


class Micro(App):
    id, name, cmd = "micro", "micro", "micro"
    DIR = os.path.join(CONF, "micro")
    OWN = os.path.join(DIR, "colorschemes", "flamingo.micro")
    SET = os.path.join(DIR, "settings.json")

    def apply(self, p, state):
        n, b = ansi(p)
        bg, fg = p["bg"], p["fg"]
        rules = [("default", fg, bg), ("comment", b[0], bg), ("identifier", n[4], bg), ("constant", n[5], bg),
                 ("constant.string", n[2], bg), ("statement", n[1], bg), ("symbol", n[6], bg), ("preproc", n[3], bg),
                 ("type", n[3], bg), ("special", n[5], bg), ("underlined", n[4], bg), ("error", fg, n[1]),
                 ("todo", bg, n[3]), ("selection", p["accent_fg"], p["accent"]), ("line-number", b[0], bg),
                 ("current-line-number", fg, bg), ("cursor-line", fg, mix(bg, fg, 0.06)), ("statusline", fg, mix(bg, fg, 0.12)),
                 ("tabbar", fg, mix(bg, fg, 0.12)), ("indent-char", mix(bg, fg, 0.25), bg)]
        out = "# %s\n" % MARK + "".join('color-link %s "%s,%s"\n' % r for r in rules)
        write(self.OWN, out)
        try:
            s = json.loads(read(self.SET) or "{}")
        except ValueError:
            return                              # not plain JSON: left alone
        if s.get("colorscheme") != "flamingo":
            state.setdefault("micro", {"scheme": s.get("colorscheme")})
            s["colorscheme"] = "flamingo"
            write(self.SET, json.dumps(s, indent=4) + "\n")

    def revert(self, state):
        old = state.pop("micro", {}).get("scheme")
        try:
            s = json.loads(read(self.SET) or "{}")
            if s.get("colorscheme") == "flamingo":
                if old:
                    s["colorscheme"] = old
                else:
                    s.pop("colorscheme", None)
                write(self.SET, json.dumps(s, indent=4) + "\n")
        except ValueError:
            pass
        remove(self.OWN)


class Ghostty(App):
    id, name, cmd = "ghostty", "Ghostty", "ghostty"
    DIR = os.path.join(CONF, "ghostty")
    OWN = os.path.join(DIR, "flamingo-colors")
    LINES = "# %s\nconfig-file = ?flamingo-colors\n" % MARK

    def main(self):
        for n in ("config.ghostty", "config"):
            if os.path.exists(os.path.join(self.DIR, n)):
                return os.path.join(self.DIR, n)
        return os.path.join(self.DIR, "config")

    def apply(self, p, state):
        n, b = ansi(p)
        out = "# %s: written again when the style changes\n" % MARK
        out += "background = %s\nforeground = %s\ncursor-color = %s\ncursor-text = %s\n" % (
            p["bg"], p["fg"], p["accent"], p["accent_fg"])
        out += "selection-background = %s\nselection-foreground = %s\n" % (p["accent"], p["accent_fg"])
        out += "".join("palette = %d=%s\n" % (i, c) for i, c in enumerate(n + b))
        out += "background-opacity = %s\n" % term_alpha()
        write(self.OWN, out)
        main = self.main()
        text = read(main) or ""
        if "?flamingo-colors" not in text:
            # (config-file is read after the whole file: these colours win)
            write(main, text.rstrip("\n") + ("\n\n" if text.strip() else "") + self.LINES)
        # Ghostty 1.2 reads its configuration again on SIGUSR2 (older ones
        # would end on it: only when the version says so)
        try:
            v = subprocess.run(["ghostty", "--version"], capture_output=True, text=True, timeout=5).stdout
            m = re.search(r"(\d+)\.(\d+)", v)
            if m and (int(m.group(1)), int(m.group(2))) >= (1, 2):
                subprocess.run(["pkill", "-USR2", "-x", "ghostty"], capture_output=True)
        except Exception:
            pass

    def revert(self, state):
        main = self.main()
        text = read(main)
        if text is not None and "?flamingo-colors" in text:
            text = text.replace("\n\n" + self.LINES, "\n").replace(self.LINES, "")
            write(main, text)
        remove(self.OWN)


def moz_profiles(roots):
    """Every profile folder that a profiles.ini under these roots names."""
    out = []
    for root in roots:
        ini, sec, path, rel = os.path.join(root, "profiles.ini"), None, None, True
        lines = (read(ini) or "").splitlines() + ["[end]"]
        for line in lines:
            line = line.strip()
            if line.startswith("["):
                if sec and sec.startswith("Profile") and path:
                    d = os.path.join(root, path) if rel else path
                    if os.path.isdir(d) and d not in out:
                        out.append(d)
                sec, path, rel = line[1:-1], None, True
            elif "=" in line:
                k, v = line.split("=", 1)
                if k == "Path":
                    path = v
                elif k == "IsRelative":
                    rel = v.strip() != "0"
    return out


# Firefox and Zen: GNOME's look for the browser itself, from the projects
# that make it (rafaelmardojai/firefox-gnome-theme, ClixTW/zen-gnome-theme:
# kept in ~/.local/share/flamingo/app-themes by the installer and
# `flamingo update`, else fetched here), copied into each profile's chrome
# folder and imported by its userChrome.css (and userContent.css), with the
# preferences they ask for; then the style's colours over theirs
# (flamingo-colors.css: their --gnome-* variables). With GNOME's own style
# only the accent is set: their colours are Adwaita's already.
THEMES = os.path.join(DATA, "flamingo", "app-themes")
OLD_THEMES = os.path.join(DATA, "flamingo", "browser-themes")     # (its name until 2026-12-07)


def theme_source(name, repo, check="userChrome.css", sparse=None, branch=None):
    """A theme's folder (fetched the first time it is wanted: the whole
    repository, or only `sparse`, a folder of it; `branch`: not its main
    one), or None. `check`: a file that is there once it is."""
    d = os.path.join(THEMES, name)
    old = os.path.join(OLD_THEMES, name)
    if not os.path.exists(d) and os.path.isdir(old):
        os.makedirs(THEMES, exist_ok=True)
        try:
            os.rename(old, d)
        except OSError:
            pass
    if not os.path.isfile(os.path.join(d, check)) and shutil.which("git"):
        os.makedirs(THEMES, exist_ok=True)
        env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
        q = {"timeout": 180, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL, "env": env}
        try:
            shutil.rmtree(d, ignore_errors=True)
            if sparse:
                subprocess.run(["git", "clone", "--depth", "1", "-q", "--filter=blob:none", "--sparse", repo, d], **q)
                subprocess.run(["git", "-C", d, "sparse-checkout", "set", sparse], **q)
            else:
                subprocess.run(["git", "clone", "--depth", "1", "-q"] + (["--branch", branch] if branch else []) + [repo, d], **q)
        except Exception:
            pass
    return d if os.path.isfile(os.path.join(d, check)) else None


def theme_version(d):
    try:
        return subprocess.run(["git", "-C", d, "rev-parse", "HEAD"], capture_output=True, text=True,
                              timeout=5).stdout.strip() or "?"
    except Exception:
        return "?"


class Firefox(App):
    id, name, cmd = "firefox", "Firefox", "firefox"
    flatpak = "org.mozilla.firefox"
    ROOTS = [os.path.join(HOME, ".mozilla", "firefox"), os.path.join(CONF, "mozilla", "firefox"),
             os.path.join(HOME, ".var", "app", "org.mozilla.firefox", ".mozilla", "firefox"),
             os.path.join(HOME, ".var", "app", "org.mozilla.firefox", "config", "mozilla", "firefox")]
    THEME = "firefox-gnome-theme"
    REPO = "https://github.com/rafaelmardojai/firefox-gnome-theme"
    CREDIT = "Firefox GNOME Theme by Rafael Mardojai"
    CONTENT = True                      # (it has a userContent.css: new tab, about: pages)
    # (its top bar —the tabs, the header bar, the bookmarks— opaque, the
    # owner's choice, 2026-12-08; the sidebar and the window see-through)
    OPAQUE_BARS = True
    # its configuration/user.js
    PREFS = [("toolkit.legacyUserProfileCustomizations.stylesheets", "true"), ("svg.context-properties.content.enabled", "true"),
             ("browser.uidensity", "0"), ("browser.theme.dark-private-windows", "false"),
             ("widget.gtk.rounded-bottom-corners.enabled", "true")]
    zen = False

    def alpha(self):
        """Its frame's alpha, None when it is opaque."""
        return browser_alpha()

    def installed(self):
        return bool(moz_profiles(self.ROOTS)) or has(self.cmd, self.flatpak)

    def imports(self):
        return ['@import "%s/userChrome.css"; /* %s */' % (self.THEME, MARK),
                '@import url("flamingo-colors.css"); /* %s */' % MARK]

    def content_imports(self):
        return ['@import "%s/userContent.css"; /* %s */' % (self.THEME, MARK),
                '@import url("flamingo-colors.css"); /* %s */' % MARK]

    def css(self, p):
        """Their colour variables, the style's (theme/colors/light.css's names)."""
        acc = p["accent"]
        v = [("--gnome-accent-bg", acc), ("--gnome-accent", acc)]
        alpha = self.alpha()
        if alpha is not None and p.get("adw"):
            # (see-through: the window's own colours, libadwaita's, made so)
            bg, dark = p["bg"], p["dark"]
            head = "#2e2e32" if dark else "#ffffff"
            side = "#2e2e32" if dark else "#ebebed"
            bar = (lambda c: c) if self.OPAQUE_BARS else (lambda c: rgba(c, alpha))
            v += [("--gnome-window-background", rgba(bg, alpha)), ("--gnome-headerbar-background", bar(head)),
                  ("--gnome-tabbar-background", bar(head)), ("--gnome-toolbar-background", bar(head)),
                  ("--gnome-sidebar-background", rgba(side, alpha)),
                  ("--gnome-secondary-sidebar-background", rgba(mix(side, bg, 0.5), alpha))]
        if not p.get("adw"):
            r = p.get("roles") or {}
            bg, fg, dark = p["bg"], p["fg"], p["dark"]

            def role(k, alt):
                return r.get(k) or alt
            view = role("view-bg-color", mix(bg, "#000000", 0.1) if dark else mix(bg, "#ffffff", 0.7))
            head = role("headerbar-bg-color", mix(bg, fg, 0.04))
            side = role("sidebar-bg-color", mix(bg, fg, 0.05))
            card = role("card-bg-color", mix(bg, fg, 0.06))
            pop = role("popover-bg-color", mix(bg, fg, 0.06) if dark else mix(bg, "#ffffff", 0.7))
            vf = role("view-fg-color", fg)
            a = (lambda c: rgba(c, alpha)) if alpha is not None else (lambda c: c)
            v += [("--gnome-window-background", a(bg)), ("--gnome-window-color", fg),
                  ("--gnome-view-background", view), ("--gnome-view-color", vf),
                  ("--gnome-sidebar-background", a(side)), ("--gnome-secondary-sidebar-background", a(mix(side, bg, 0.5))),
                  ("--gnome-card-background", card), ("--gnome-menu-background", pop), ("--gnome-menu-color", fg),
                  ("--gnome-headerbar-background", head if self.OPAQUE_BARS else a(head)),
                  ("--gnome-tabbar-background", head if self.OPAQUE_BARS else a(head)),
                  ("--gnome-toolbar-background", head if self.OPAQUE_BARS else a(head)), ("--gnome-toolbar-icon-fill", fg),
                  ("--gnome-entry-background", mix(head, fg, 0.1)), ("--gnome-entry-color", fg),
                  ("--gnome-private-in-content-page-background", bg)]
            for hue in ("blue", "green", "yellow", "orange", "red", "purple", "brown"):
                for n, c in enumerate((p["hues"].get(hue) or [])[:5], 1):
                    v.append(("--gnome-palette-%s-%d" % (hue, n), c))
        if self.OPAQUE_BARS:
            # (its title bar, the tabs and the toolbar, in the colour of the
            # other windows' title bars: Flamingo's, KWin's on Plasma
            # (logic/litewin.luau deco, tools/plasma-deco.py: the sidebar
            # colour, its backdrop colour unfocused), not libadwaita's
            # header bar colour: the owner's, 2026-12-12)
            if p.get("adw"):
                dark = p["dark"]
                tb, tb_b = ("#2e2e32", "#28282c") if dark else ("#ebebed", "#f2f2f4")
            else:
                r = p.get("roles") or {}
                tb = r.get("sidebar-bg-color") or mix(p["bg"], p["fg"], 0.05)
                tb_b = r.get("sidebar-backdrop-color") or tb
            v = [kv for kv in v if kv[0] not in ("--gnome-headerbar-background", "--gnome-tabbar-background", "--gnome-toolbar-background")]
            v += [("--gnome-headerbar-background", tb), ("--gnome-tabbar-background", tb), ("--gnome-toolbar-background", tb)]
            bars_b = [("--gnome-headerbar-background", tb_b), ("--gnome-tabbar-background", tb_b), ("--gnome-toolbar-background", tb_b)]
        else:
            bars_b = []
        out = "/* %s: written again when the style changes; the browser reads it when it starts */\n" % MARK
        # (private windows too: the theme gives them a purple title bar, and
        # Zen a blue backdrop, in rules a plain :root loses to; the attribute
        # twice outweighs them wherever they are read: the owner's, 2026-12-23)
        pv = ':root[privatebrowsingmode][privatebrowsingmode]'
        out += (":root, :root:-moz-window-inactive, %s, %s:-moz-window-inactive {\n" % (pv, pv)
                + "".join("  %s: %s !important;\n" % kv for kv in v) + "}\n")
        if bars_b:
            out += (":root:-moz-window-inactive, %s:-moz-window-inactive {\n" % pv
                    + "".join("  %s: %s !important;\n" % kv for kv in bars_b) + "}\n")
        if alpha is not None:
            out += self.CLEAR_CSS
        if self.NOVA:
            out += self.NOVA_CSS
        out += self.AUTOSCROLL_CSS
        return out

    # Settings › Appearance › Effect (Blur or Liquid Glass, Blur Windows on):
    # the browser's own frame see-through as GTK's windows are
    # (tools/gtk-extras.py, Window Opacity), the compositor's glass behind it;
    # what sits under the theme's bars cleared, web pages as they are
    CLEAR_CSS = """
/* Window Opacity: the frame see-through (Settings › Appearance › Effect):
   nothing under the theme's bars, each of which is laid once (the toolbox
   under them cleared, or they would be laid twice) */
:root, #main-window, body {
  background-color: transparent !important;
  background-image: none !important;
  appearance: none !important;
}
#navigator-toolbox {
  background: transparent !important;
}
/* and the tab area behind the page, which the GNOME theme fills with the
   view colour: clear, so a clear page shows the compositor's backdrop, as
   Zen's does, in the colour the website styles give their bars (2026-12-11) */
:root {
  --tabpanel-background-color: transparent !important;
}
#tabbrowser-tabpanels, #tabbrowser-tabbox, .browserSidebarContainer, .browserContainer, .browserStack {
  background-color: transparent !important;
}
"""

    # Firefox 157's Nova look paints a violet-to-orange gradient across the
    # toolbox and frames the active tab with one; the browser.nova.enabled
    # pref that turned Nova off is gone from Firefox 161. Off here, by its
    # variables and, should they be renamed, the rules that use them
    # (MeecM/firefox-classic-tabs found them).
    NOVA = True
    NOVA_CSS = """
/* Nova's gradients, off */
:root {
  --toolbox-background-gradient: none !important;
  --tab-border-color-accent: linear-gradient(transparent, transparent) !important;
  --tab-border-color-selected-leading: transparent !important;
  --tab-border-color-selected-trailing: transparent !important;
}
:root:not([theme-image-in-toolbox]) body,
:root[theme-image-in-toolbox] #navigator-toolbox {
  background-image: none !important;
}
.tabbrowser-tab[selected]:not([multiselected]) > .tab-stack > .tab-background {
  background: var(--tab-background-color-selected) !important;
}
#TabsToolbar #firefox-view-button[open] > .toolbarbutton-icon {
  background: var(--tab-background-color-selected) !important;
}
"""

    # The round mark a middle click leaves to scroll from (Autoscroll) is a
    # `panel` too, whose arrows are in --panel-background-color itself: both
    # themes give every panel a menu's colour, corners and shadow, and it
    # became a plain box. Its own values again (Firefox's
    # toolkit/themes/shared/global-shared.css, .autoscroller).
    AUTOSCROLL_CSS = """
/* the autoscroll mark: the browser's own, not a menu's look */
#autoscroller.autoscroller {
  --panel-background-color: rgba(249, 249, 250, 0.8) no-repeat center var(--autoscroll-background-image) !important;
  --panel-border-color: rgba(0, 0, 0, 0.4) !important;
  --panel-border-radius: 100% !important;
  --panel-padding: 0 !important;
  --panel-padding-block: 0 !important;
  --panel-box-shadow: 0 0 var(--panel-box-shadow-margin) rgba(0, 0, 0, 0.2) !important;
  --panel-box-shadow-margin: 4px !important;
}
"""

    def prefs_lines(self):
        return ['user_pref("%s", %s); // %s' % (k, val, MARK) for k, val in self.PREFS]

    @staticmethod
    def add_imports(path, lines):
        text = read(path) or ""
        if all(l in text for l in lines):
            return
        for l in lines:
            text = text.replace(l + "\n", "").replace(l, "")
        m = re.match(r'@charset[^;]*;\s*', text)
        at = m.end() if m else 0
        write(path, text[:at] + "\n".join(lines) + "\n" + text[at:])

    @staticmethod
    def drop_lines(path, lines):
        text = read(path)
        if text is None:
            return
        # Whole lines only: taken out of the middle of a longer line, an
        # older line that began the same way left its tail behind
        # (" (blur websites)", " (transparent browsers)"), and a browser reading user.js stops at such
        # a line ("expected 'user_pref'"). Those tails go too (2026-12-15).
        drop = {l.strip() for l in lines}
        keep = [l for l in text.split("\n")
                if l.strip() not in drop
                and not (path.endswith("user.js") and re.fullmatch(r"\s*\([^()]*\)\s*", l))]
        new = "\n".join(keep)
        if new != text:
            if new.strip():
                write(path, new)
            else:
                remove(path)

    # The theme's own icons (theme/icons/icons.css: GNOME's symbolic icons
    # as pictures, --gnome-icon-NAME) have their colour written into them:
    # white with a dark style, #2f2f2f with a light one, whatever the
    # style's text colour; GTK draws its symbolic icons in that colour, so
    # they are drawn again here in it (the owner's, 2026-12-21: Zen's white
    # icons over Catppuccin's #cdd6f4 text). Adwaita's own style keeps them.
    ICON_INK = ("%23ffffff", "%232f2f2f")

    def icon_css(self, p, src):
        if not src or p.get("adw"):
            return ""
        text = read(os.path.join(src, "theme", "icons", "icons.css")) or ""
        at = text.find("@media (prefers-color-scheme: dark)")
        if at < 0:
            return ""
        part = text[at:] if p["dark"] else text[:at]
        ink = self.ICON_INK[0] if p["dark"] else self.ICON_INK[1]
        want = "%23" + p["fg"].lstrip("#").lower()
        out = []
        for m in re.finditer(r'(--gnome-icon-[\w-]+):\s*(url\("data:[^"]*"\))\s*;', part):
            # (not inside a mask, whose white says what shows)
            v = "".join(piece if piece.startswith("%3Cmask") else re.sub(re.escape(ink), want, piece, flags=re.I)
                        for piece in re.split(r"(%3Cmask.*?%3C/mask%3E)", m.group(2)))
            if v != m.group(2):
                out.append("  %s: %s !important;\n" % (m.group(1), v))
        if not out:
            return ""
        return "/* the theme's icons in the style's text colour, as GTK's */\n:root {\n" + "".join(out) + "}\n"

    def apply(self, p, state):
        src = theme_source(self.THEME, self.REPO)
        css = self.css(p) + self.icon_css(p, src)
        ver = theme_version(src) if src else ""
        for prof in moz_profiles(self.ROOTS):
            chrome = os.path.join(prof, "chrome")
            if src:
                dst = os.path.join(chrome, self.THEME)
                if read(os.path.join(dst, ".flamingo-version")) != ver:
                    shutil.rmtree(dst, ignore_errors=True)
                    shutil.copytree(src, dst, ignore=shutil.ignore_patterns(".git", "assets", "screenshot.png"))
                    write(os.path.join(dst, ".flamingo-version"), ver)
            write(os.path.join(chrome, "flamingo-colors.css"), css)
            self.add_imports(os.path.join(chrome, "userChrome.css"), self.imports() if src else self.imports()[1:])
            if self.CONTENT and src:
                self.add_imports(os.path.join(chrome, "userContent.css"), self.content_imports())
            uj = os.path.join(prof, "user.js")
            text = read(uj) or ""
            want = [l for l in self.prefs_lines() if l not in text]
            if want:
                write(uj, text.rstrip("\n") + ("\n" if text.strip() else "") + "\n".join(want) + "\n")

    def revert(self, state):
        for prof in moz_profiles(self.ROOTS):
            chrome = os.path.join(prof, "chrome")
            self.drop_lines(os.path.join(chrome, "userChrome.css"), self.imports() + [OLD_IMPORT])
            self.drop_lines(os.path.join(chrome, "userContent.css"), self.content_imports())
            remove(os.path.join(chrome, "flamingo-colors.css"))
            shutil.rmtree(os.path.join(chrome, self.THEME), ignore_errors=True)
            self.drop_lines(os.path.join(prof, "user.js"), self.prefs_lines() + [OLD_PREF])


# (Flamingo's lines before the GNOME themes, 2026-12-07: taken out by revert)
OLD_IMPORT = '@import url("flamingo-colors.css"); /* %s */' % MARK
OLD_PREF = 'user_pref("toolkit.legacyUserProfileCustomizations.stylesheets", true); // %s' % MARK


class Zen(Firefox):
    id, name, cmd = "zen", "Zen Browser", "zen-browser"
    NOVA = False                # (Zen's own look: no Nova)
    OPAQUE_BARS = False
    flatpak = "app.zen_browser.zen"
    ROOTS = [os.path.join(HOME, ".zen"), os.path.join(CONF, "zen"),
             os.path.join(HOME, ".var", "app", "app.zen_browser.zen", ".zen"),
             os.path.join(HOME, ".var", "app", "app.zen_browser.zen", "config", "zen")]
    THEME = "zen-gnome-theme"
    REPO = "https://github.com/ClixTW/zen-gnome-theme"
    CREDIT = "Zen GNOME Theme by ClixTW"
    CONTENT = False
    # its README's Usage
    PREFS = [("toolkit.legacyUserProfileCustomizations.stylesheets", "true"), ("svg.context-properties.content.enabled", "true"),
             ("zen.theme.content-element-separation", "0"),
             # (its menus whole: the theme takes out what it finds seldom used,
             # Open Link in New Private Window and View Source among them)
             ("zen.gnome.theme.context-menu-cleanup.disabled", "true")]
    # (its window transparency: transparent_browsers())
    zen = True

    # (Zen's: its main background is the theme's sidebar colour, made
    # see-through with the rest; only the window under it is cleared)
    CLEAR_CSS = """
/* Window Opacity: the frame see-through (Settings › Appearance › Effect) */
:root, #main-window, body {
  background-color: transparent !important;
  background-image: none !important;
  appearance: none !important;
}
/* and the layer Zen lays itself behind the window when it is see-through
   (ZenGradientGenerator: rgba(0, 0, 0, 0.4) dark, white light, on its
   background elements' own style): the theme's sidebar colour instead, as
   the rest, so the clear page and the bars a website keeps solid read as
   one colour (2026-12-08) */
.zen-browser-generic-background {
  --zen-main-browser-background: var(--gnome-sidebar-background) !important;
  --zen-main-browser-background-toolbar: var(--gnome-sidebar-background) !important;
  --zen-main-browser-background-old: var(--gnome-sidebar-background) !important;
  --zen-main-browser-background-toolbar-old: var(--gnome-sidebar-background) !important;
}
"""

    # compact mode (its bars hidden, shown floating when the pointer comes
    # to the edge): Zen paints those floating bars, and what shows around the
    # page, in --zen-compact-mode-toolbar-background, black here; the
    # style's sidebar colour instead, solid (the floating bars lie over the
    # page): the owner's, 2026-12-12 (zen-browser/desktop
    # src/zen/compact-mode/zen-compact-mode.css)
    COMPACT_CSS = """
/* compact mode: the style's sidebar colour, not black */
:root {
  --zen-compact-mode-toolbar-background: %(bg)s !important;
  --zen-compact-mode-toolbar-acrylic-background: %(bg)s !important;
}
"""
    # with Blur Windows on it is glass as the rest is: Zen's own acrylic
    # sidebar (zen.theme.acrylic-sidebar: blurred over the page by the browser,
    # which KWin cannot do inside a window), in the style's colour at Window
    # Opacity, Blur Strength the compositor's, and unfocused too
    COMPACT_GLASS_CSS = """
/* compact mode: the floating sidebar as glass over the page */
:root {
  --zen-compact-mode-toolbar-background: %(a)s !important;
  --zen-compact-mode-toolbar-acrylic-background: %(a)s !important;
}
:is(#navigator-toolbox, .zen-library-space) .zen-toolbar-background {
  background: %(a)s !important;
  backdrop-filter: blur(%(px)dpx) !important;
}
"""
    # Blur Windows without Transparent Browsers: the glass is the sidebar's
    # (and the toolbar's); what is behind a page stays solid
    SOLID_PAGE_CSS = """
/* the page's own area, solid */
#tabbrowser-tabpanels, .browserSidebarContainer, .browserContainer, .browserStack {
  background-color: var(--gnome-view-background, %(bg)s) !important;
}
"""
    COMPACT_PAGE_CSS = """
:root[zen-compact-mode="true"] #browser,
:root[zen-compact-mode="true"] #zen-main-app-wrapper,
:root[zen-compact-mode="true"] #tabbrowser-tabbox {
  background-color: %(bg)s !important;
}
"""

    # private windows: zen-gnome-theme's own backdrop for them (#252F49,
    # theme/parts/adw-theme.css) gives way to the style's, as the rest
    PRIVATE_CSS = """
/* private windows: the style's colours too */
:root[privatebrowsingmode][privatebrowsingmode] .zen-browser-generic-background {
  --zen-main-browser-background: var(--gnome-sidebar-background) !important;
  --zen-main-browser-background-toolbar: var(--gnome-sidebar-background) !important;
}
"""

    def css(self, p):
        if p.get("adw"):
            bg = "#2e2e32" if p["dark"] else "#ebebed"
        else:
            bg = (p.get("roles") or {}).get("sidebar-bg-color") or mix(p["bg"], p["fg"], 0.05)
        out, a = super().css(p), self.alpha()
        if a is None:
            out += self.COMPACT_CSS % {"bg": bg}
        else:
            out += self.COMPACT_GLASS_CSS % {"a": rgba(bg, a), "px": blur_px()}
            if browser_alpha() is None:
                out += self.SOLID_PAGE_CSS % {"bg": bg}
        # (around the page too, unless Settings' Effect makes the window
        # see-through: the glass shows there then)
        if browser_alpha() is None:
            out += self.COMPACT_PAGE_CSS % {"bg": bg}
        out += self.PRIVATE_CSS
        return out

    # its sidebar is glass whenever Blur Windows is on, as a GTK program's
    # is, Transparent Browsers or not (that one is for the pages)
    def alpha(self):
        return fx_alpha()

    def installed(self):
        return bool(moz_profiles(self.ROOTS)) or has("zen-browser", self.flatpak) or has("zen")


# Blender: a startup script in each version's user scripts that sets the
# theme's colours from a file beside it, and again whenever that file changes
# (every 2 s), without marking the preferences as changed (nothing is saved)
BLENDER_SCRIPT = r"""# %s
# Sets Blender's theme colours from flamingo-colors.json beside this file,
# and again whenever Flamingo writes it. Nothing is saved in the preferences.
import json
import os

import bpy

COLORS = os.path.join(os.path.dirname(os.path.realpath(__file__)), "flamingo-colors.json")
_seen = [None]
FIELD = ("wcol_text", "wcol_num", "wcol_numslider")
POPUP = ("wcol_menu_back", "wcol_tooltip", "wcol_pie_menu", "wcol_pulldown")
# (buttons that stay pressed —tools, the Properties tabs, the workspace tabs,
# toggles in headers, the select modes—: a lighter surface, not the accent)
PRESSED = ("wcol_tool", "wcol_toolbar_item", "wcol_radio", "wcol_toggle", "wcol_regular", "wcol_tab",
           "wcol_pulldown")
# (rows chosen in a list —vertex groups, shape keys, UV maps— and the item
# under the pointer in a menu: the highlight of the outliner's and the file
# browser's rows, the text in its own colour, not the accent's dark)
HIGHLIGHT = ("wcol_list_item", "wcol_menu_item")
# (Blender 4 and 5 name some of these differently: whatever this one has)
SPACE = (("back", "view"), ("header", "frame"), ("header_text", "fg"), ("header_text_hi", "accent"),
         ("text", "fg"), ("text_hi", "accent"), ("title", "fg"), ("button", "bg"), ("button_title", "fg"),
         ("button_text", "fg"), ("button_text_hi", "accent"), ("navigation_bar", "frame"),
         ("execution_buts", "frame"), ("tab_back", "frame"), ("tab_active", "bg"), ("tab_inactive", "frame"),
         ("tab_outline", "border"))
EDITOR = (("grid", "grid"), ("grid_major", "grid_major"), ("row_alternate", "alt"), ("match", "accent"),
          ("selected_highlight", "sel"), ("active_highlight", "sel2"), ("active", "sel2"),
          ("selected_object", "accent"), ("active_object", "acc_hi"), ("edited_object", "acc_hi"),
          ("object_selected", "accent"), ("object_active", "acc_hi"), ("editmesh_active", "acc_hi"),
          ("vertex_select", "accent"), ("edge_select", "accent"), ("edge_mode_select", "accent"),
          ("face_select", "accent"), ("face_mode_select", "accent"), ("vertex_active", "acc_hi"),
          ("bone_pose_active", "acc_hi"), ("frame_current", "accent"), ("time_marker_line_selected", "accent"),
          ("strip_select", "accent"), ("selected_strip", "accent"), ("active_strip", "acc_hi"),
          ("node_selected", "accent"), ("node_active", "acc_hi"), ("wire_select", "accent"),
          ("node_backdrop", "button"), ("selected_text", "sel"), ("select", "sel"), ("cursor", "accent"),
          ("line_numbers_background", "frame"), ("line_numbers", "dim"), ("line_input", "fg"),
          ("line_output", "fg"), ("info_selected", "sel"), ("info_selected_text", "fg"),
          ("scope_back", "frame"), ("preview_back", "view"), ("metadatabg", "frame"), ("metadatatext", "fg"),
          ("selected_marker", "accent"), ("active_marker", "acc_hi"), ("selected_file", "sel"),
          ("view_overlay", "fg"), ("node_outline", "border"), ("wire_inner", "wire_inner"),
          ("frame_node", "frame_node"), ("summary", "summary"), ("line_info", "yellow"), ("line_error", "red"),
          # the text editor's syntax: the terminal colours of the style
          ("syntax_builtin", "blue"), ("syntax_symbols", "fg"), ("syntax_special", "purple"),
          ("syntax_preprocessor", "yellow"), ("syntax_reserved", "red"), ("syntax_comment", "dim"),
          ("syntax_string", "green"), ("syntax_numbers", "cyan"))


def _rgb(h, cur):
    h = h.lstrip("#")
    v = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return v + [cur[3]] if len(cur) == 4 else v


def _set(st, name, h):
    if st is None or not h or not hasattr(st, name):
        return
    try:
        setattr(st, name, _rgb(h, getattr(st, name)))
    except Exception:
        pass


def _all(st, pairs, c):
    for k, role in pairs:
        _set(st, k, c.get(role))


def apply(c):
    prefs = bpy.context.preferences
    dirty = prefs.is_dirty
    t = prefs.themes[0]
    ui = t.user_interface
    for name in dir(ui):
        if not name.startswith("wcol_") or name == "wcol_state":
            continue
        w = getattr(ui, name)
        _set(w, "inner", c["field"] if name in FIELD else c["popup"] if name in POPUP
             else c.get("box", c["button"]) if name == "wcol_box" else c["button"])
        _set(w, "inner_sel", c["field"] if name in FIELD else c["accent"])
        _set(w, "item", c["accent"] if name in ("wcol_numslider", "wcol_progress", "wcol_option") else c["dim"])
        _set(w, "outline", c["border"])
        _set(w, "outline_sel", c["accent"])
        _set(w, "text", c["fg"])
        # (popups' titles —"Save changes before closing?"— are drawn in their
        # text_sel: the text's own colour there, not the dark of the accent's)
        _set(w, "text_sel", c["fg"] if name in FIELD or name in POPUP else c["accent_fg"])
        if name in PRESSED and "pressed" in c:
            for k in ("inner_sel", "outline_sel"):
                _set(w, k, c["pressed"])
            _set(w, "text_sel", c["fg"])
        if name in HIGHLIGHT and "sel2" in c:
            for k in ("inner_sel", "outline_sel"):
                _set(w, k, c["sel2"])
            _set(w, "text_sel", c["fg"])
        if name == "wcol_tab" and "tab" in c:
            # (the Properties editor's tabs, as Catppuccin's: flat on the
            # mantle, the open one the editor's own colour, not the accent)
            for k, role in (("inner", "tab"), ("outline", "tab"), ("outline_sel", "tab"), ("item", "tab"),
                            ("inner_sel", "tab_sel"), ("text", "tab_text"), ("text_sel", "fg")):
                _set(w, k, c[role])
    # the gaps between editors, their outlines, panels (Blender 5: here;
    # Blender 4: each editor's panelcolors, below)
    _all(ui, (("editor_border", "gap"), ("editor_outline", "border"), ("editor_outline_active", "border_hi"),
              ("widget_text_cursor", "accent"), ("link", "accent"), ("panel_header", "panel_header"),
              ("panel_back", "panel"), ("panel_sub_back", "panel_sub"), ("panel_outline", "border"),
              ("panel_title", "fg"), ("panel_text", "fg"), ("panel_active", "accent"),
              # the axes (navigation gizmo, grid lines, transform handles): the style's own red, green, blue
              ("axis_x", "red"), ("axis_y", "green"), ("axis_z", "blue"), ("axis_w", "purple")), c)
    # the icons' colours (the Properties tabs, the outliner): the style's
    # hues, a little muted as Catppuccin's are, with no dark rim around them
    _all(ui, (("icon_scene", "fg"), ("icon_collection", "fg"), ("icon_object", "icon_object"),
              ("icon_object_data", "icon_object_data"), ("icon_modifier", "icon_modifier"),
              ("icon_shading", "icon_shading"), ("icon_folder", "icon_folder"), ("icon_autokey", "icon_autokey")), c)
    for k, v in (("icon_saturation", c.get("icon_saturation")), ("icon_border_intensity", 0.0)):
        if v is not None and hasattr(ui, k):
            try:
                setattr(ui, k, v)
            except Exception:
                pass
    # Blender 5: the regions (sidebars, channels, scrubbing, asset shelf)
    rg = getattr(t, "regions", None)
    if rg is not None:
        _all(getattr(rg, "sidebars", None), (("back", "mantle"), ("tab_back", "mantle")), c)
        _all(getattr(rg, "asset_shelf", None), (("back", "mantle"), ("header_back", "crust")), c)
        _all(getattr(rg, "channels", None), (("back", "mantle"), ("text", "fg"), ("text_selected", "accent")), c)
        _all(getattr(rg, "scrubbing", None), (("back", "scrub"), ("text", "fg"), ("time_marker", "dim"),
                                               ("time_marker_selected", "accent")), c)
    cm = getattr(t, "common", None)
    if cm is not None:
        _all(getattr(cm, "anim", None), (("playhead", "accent"), ("channels", "channels"),
                                          ("channels_sub", "channels_sub"), ("channel_selected", "sel"),
                                          ("channel_group", "channel_group"), ("channel_group_active", "sel2"),
                                          ("channel", "channel")), c)
    for name in dir(t):
        if name.startswith("_") or name in ("user_interface", "regions", "common", "bl_rna", "rna_type"):
            continue
        sp = getattr(t, name, None)
        space = getattr(sp, "space", None)
        if space is None:
            continue
        _all(space, SPACE, c)
        # (the top and status bars are crust; the Properties and Preferences
        # editors mantle, their panels a step lighter)
        if name in ("topbar", "statusbar"):
            _all(space, (("back", "crust"), ("header", "crust")), c)
        elif name in ("properties", "preferences"):
            _all(space, (("back", "mantle"), ("header", "mantle")), c)
        g = getattr(space, "gradients", None)
        if g is not None:
            _set(g, "high_gradient", c["view"])
            _set(g, "gradient", c["view"])
        pc = getattr(space, "panelcolors", None)
        _all(pc, (("header", "panel_header"), ("back", "panel"), ("sub_back", "panel_sub")), c)
        _all(getattr(sp, "space_list", None), (("list", "bg"), ("list_title", "fg"), ("list_text", "fg"),
                                                ("list_text_hi", "accent")), c)
        _all(sp, EDITOR, c)
        if name == "node_editor":
            _set(sp, "wire", c.get("wire"))
    try:
        prefs.is_dirty = dirty
    except Exception:
        pass
    for win in bpy.context.window_manager.windows:
        for area in win.screen.areas:
            area.tag_redraw()


def poll():
    try:
        m = os.path.getmtime(COLORS)
        if m != _seen[0]:
            _seen[0] = m
            with open(COLORS) as f:
                apply(json.load(f))
    except Exception:
        pass
    return 2.0


def register():
    if not bpy.app.timers.is_registered(poll):
        bpy.app.timers.register(poll, first_interval=0.5, persistent=True)


def unregister():
    if bpy.app.timers.is_registered(poll):
        bpy.app.timers.unregister(poll)
"""


class Blender(App):
    id, name, cmd = "blender", "Blender", "blender"
    # (Bforartists, a fork Blendhub installs, keeps its own; UPBGE uses Blender's)
    ROOTS = [os.path.join(CONF, "blender"), os.path.join(CONF, "bforartists"),
             os.path.join(HOME, ".var", "app", "org.blender.Blender", "config", "blender")]
    # Blendhub (github.com/nykouu/blendhub): an instance with settings of its
    # own keeps Blender's user folder in <library>/Instances/<id>/settings
    # (BLENDER_USER_RESOURCES; before 4.2 BLENDER_USER_SCRIPTS is its
    # scripts/), the library ~/Blender unless BLENDHUB_LIBRARY says otherwise
    BLENDHUB = os.path.join(os.environ.get("BLENDHUB_LIBRARY") or os.path.join(HOME, "Blender"), "Instances")

    def installed(self):
        return has(self.cmd, "org.blender.Blender") or bool(self.instances())

    def instances(self):
        try:
            names = sorted(os.listdir(self.BLENDHUB))
        except OSError:
            return []
        return [os.path.join(self.BLENDHUB, n, "settings") for n in names
                if os.path.isfile(os.path.join(self.BLENDHUB, n, "instance.json"))
                and os.path.isdir(os.path.join(self.BLENDHUB, n, "settings"))]

    def versions(self):
        out = []
        for root in self.ROOTS:
            try:
                names = os.listdir(root)
            except OSError:
                continue
            out += [os.path.join(root, n) for n in names if re.fullmatch(r"\d+\.\d+", n)]
        return out + self.instances()

    def lost(self, state):
        """A Blendhub instance made since the colours were written (its
        first start has Blender's own; mend gives it them for the next)."""
        return any(not os.path.isfile(os.path.join(d, "scripts", "startup", "flamingo_theme.py")) for d in self.instances())

    def apply(self, p, state):
        bg, fg, dark = p["bg"], p["fg"], p["dark"]
        acc = p["accent"]
        # the layers of a Catppuccin-style Blender theme, from the style's
        # background down: base (editors), mantle (headers, side panels,
        # buttons), crust (the gaps, top and status bars). Measured from
        # Catppuccin's own Mocha theme for Blender: mantle and crust are its
        # base taken 20 % and 42 % towards black (light styles: 4 % and 8 %)
        k = (lambda d, l: d if dark else l)
        dark_ = lambda t: mix(bg, "#000000", t)
        mantle, crust = dark_(k(0.20, 0.04)), dark_(k(0.42, 0.08))
        panel = dark_(k(0.07, 0.015))
        c = {"bg": bg, "fg": fg, "accent": acc, "accent_fg": p["accent_fg"], "acc_hi": mix(acc, "#ffffff", 0.3),
             "view": bg, "frame": mantle, "mantle": mantle, "crust": crust, "gap": crust,
             "button": mantle, "field": bg, "popup": mantle, "box": dark_(k(0.12, 0.025)),
             "border": mix(bg, fg, 0.1), "border_hi": mix(bg, fg, 0.25), "dim": mix(fg, bg, 0.4),
             "panel": panel, "panel_header": panel, "panel_sub": mantle,
             "grid": mix(bg, fg, 0.15), "grid_major": mix(bg, fg, 0.25), "alt": dark_(k(0.13, 0.025)),
             "scrub": dark_(k(0.30, 0.06)), "sel": mix(bg, acc, 0.3), "sel2": mix(bg, acc, 0.45),
             "channels": mantle, "channels_sub": panel,
             "channel_group": mix(bg, acc, 0.15), "channel": mix(bg, fg, 0.06), "summary": mix(bg, acc, 0.25),
             "wire": mix(fg, bg, 0.3), "wire_inner": mix(bg, fg, 0.25), "frame_node": mix(bg, fg, 0.08)}
        n, _ = ansi(p)
        c.update(zip(("red", "green", "yellow", "blue", "purple", "cyan"), n[1:7]))
        # (the Properties tabs and the icons, laid out as Catppuccin for
        # Blender's: flat tabs on the mantle, the open one the editor's
        # colour, text dimmed to overlay2; icons in the style's hues)
        hue = lambda h: pick(p, h)
        # (pressed buttons: Catppuccin's surface1, the base 20 % towards the
        # text; light styles 15 %)
        c["pressed"] = mix(bg, fg, k(0.20, 0.15))
        c.update(tab=mantle, tab_sel=bg, tab_text=mix(bg, fg, 0.67),
                 icon_object=hue("orange"), icon_object_data=mix(hue("green"), hue("blue"), 0.3),
                 icon_modifier=hue("blue"), icon_shading=mix(hue("red"), hue("purple"), 0.25),
                 icon_folder=hue("yellow"), icon_autokey=mix(hue("red"), "#000000", 0.25),
                 icon_saturation=0.8)
        for v in self.versions():
            d = os.path.join(v, "scripts", "startup")
            write(os.path.join(d, "flamingo_theme.py"), BLENDER_SCRIPT % MARK)
            write(os.path.join(d, "flamingo-colors.json"), json.dumps(c, indent=1) + "\n")

    def revert(self, state):
        # (a running Blender keeps the colours until it starts again)
        for v in self.versions():
            d = os.path.join(v, "scripts", "startup")
            remove(os.path.join(d, "flamingo_theme.py"))
            remove(os.path.join(d, "flamingo-colors.json"))


# ---- more terminals and shells (2026-12-03)
CACHE = os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.join(HOME, ".cache"), "flamingo")


def gs(*args):
    """gsettings; its output, or None when it fails (no such schema)."""
    try:
        r = subprocess.run(["gsettings"] + list(args), capture_output=True, text=True, timeout=5)
    except Exception:
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def sq(v):
    return "'%s'" % v


def top_key(path, key, value, state, sid, made_text=None):
    """Sets a top-level `key = "value"` of a TOML file (before its first table),
    keeping what was there in state[sid] once; made_text: the file to make."""
    text = read(path)
    mine = state.setdefault(sid, {})
    if text is None:
        if made_text is None:
            return False
        text = made_text
        mine["made"] = True
    line = '%s = "%s"  # %s' % (key, value, MARK)
    first = re.search(r"(?m)^\s*\[", text)
    head, rest = (text[:first.start()], text[first.start():]) if first else (text, "")
    m = re.search(r'(?m)^%s\s*=\s*(.*)$' % re.escape(key), head)
    if m:
        if MARK not in m.group(0):
            mine.setdefault("old", m.group(0))
        head = head[:m.start()] + line + head[m.end():]
    else:
        head = line + "\n" + head
    write(path, head + rest)
    return True


def top_key_revert(path, key, state, sid):
    mine = state.pop(sid, {})
    text = read(path)
    if text is None:
        return
    m = re.search(r'(?m)^%s\s*=.*# %s\n?' % (re.escape(key), re.escape(MARK)), text)
    if m:
        text = text[:m.start()] + (mine["old"] + "\n" if mine.get("old") else "") + text[m.end():]
    if mine.get("made") and not text.strip():
        remove(path)
    else:
        write(path, text)


class Sequences(App):
    """Any terminal: its 16 colours, text, background and cursor through the
    escape codes terminals know (OSC 4, 10, 11, 12, 17, 19), written to every
    terminal of this user open now; new ones get them from the shell."""
    id, name = "sequences", "Other Terminals"
    OWN = os.path.join(CACHE, "sequences")
    HOOK = '[ -t 1 ] && [ -r "${XDG_CACHE_HOME:-$HOME/.cache}/flamingo/sequences" ] && command cat "${XDG_CACHE_HOME:-$HOME/.cache}/flamingo/sequences"  # ' + MARK
    FISH = os.path.join(CONF, "fish", "conf.d", "flamingo-sequences.fish")
    RESET = "\033]104\033\\\033]110\033\\\033]111\033\\\033]112\033\\\033]117\033\\\033]119\033\\"

    def installed(self):
        return True

    def rcs(self):
        return [os.path.join(HOME, ".bashrc"), os.path.join(os.environ.get("ZDOTDIR") or HOME, ".zshrc")]

    @staticmethod
    def send(text):
        import glob
        for path in glob.glob("/dev/pts/[0-9]*"):
            try:
                if os.stat(path).st_uid != os.getuid():
                    continue
                fd = os.open(path, os.O_WRONLY | os.O_NOCTTY | os.O_NONBLOCK)
                try:
                    os.write(fd, text.encode())
                finally:
                    os.close(fd)
            except OSError:
                pass

    def apply(self, p, state):
        n, b = ansi(p)
        o = lambda code, v: "\033]%s;%s\033\\" % (code, v)
        seq = "".join(o("4;%d" % i, c) for i, c in enumerate(n + b))
        seq += o(10, p["fg"]) + o(11, p["bg"]) + o(12, p["accent"]) + o(17, p["accent"]) + o(19, p["accent_fg"])
        write(self.OWN, seq)
        self.send(seq)
        for rc in self.rcs():
            text = read(rc)
            if text is not None and "flamingo/sequences" not in text:
                write(rc, text.rstrip("\n") + "\n" + self.HOOK + "\n")
        if os.path.isdir(os.path.dirname(self.FISH)):
            write(self.FISH, "# %s\nif status is-interactive; and isatty stdout; and test -r %s\n    cat %s\nend\n"
                  % (MARK, self.OWN, self.OWN))

    def revert(self, state):
        for rc in self.rcs():
            text = read(rc)
            if text is not None and self.HOOK in text:
                write(rc, text.replace("\n" + self.HOOK + "\n", "\n").replace(self.HOOK + "\n", ""))
        remove(self.FISH)
        remove(self.OWN)
        self.send(self.RESET)


class Zsh(App):
    id, name, cmd = "zsh", "zsh", "zsh"
    OWN = os.path.join(FLAMINGO, "zsh-colors.zsh")
    LINE = '[ -r "${XDG_CONFIG_HOME:-$HOME/.config}/flamingo/zsh-colors.zsh" ] && source "${XDG_CONFIG_HOME:-$HOME/.config}/flamingo/zsh-colors.zsh"  # ' + MARK

    def rc(self):
        return os.path.join(os.environ.get("ZDOTDIR") or HOME, ".zshrc")

    def apply(self, p, state):
        n, b = ansi(p)
        red, green, yellow, blue, purple, cyan = n[1:7]
        fg, dim = p["fg"], b[0]
        st = {"default": fg, "unknown-token": red, "reserved-word": purple, "alias": blue, "suffix-alias": blue,
              "global-alias": blue, "builtin": blue, "function": blue, "command": blue, "precommand": blue + ",underline",
              "commandseparator": cyan, "hashed-command": blue, "path": fg + ",underline", "globbing": cyan,
              "history-expansion": purple, "single-hyphen-option": yellow, "double-hyphen-option": yellow,
              "back-quoted-argument": purple, "single-quoted-argument": green, "double-quoted-argument": green,
              "dollar-quoted-argument": green, "dollar-double-quoted-argument": cyan, "back-double-quoted-argument": cyan,
              "assign": fg, "redirection": cyan, "comment": dim, "arg0": blue}
        out = "# %s: written again when the style changes\n" % MARK
        out += "# (zsh-syntax-highlighting and zsh-autosuggestions read these; harmless without them)\n"
        out += "typeset -gA ZSH_HIGHLIGHT_STYLES\n"
        out += "".join("ZSH_HIGHLIGHT_STYLES[%s]='fg=%s'\n" % kv for kv in st.items())
        out += "ZSH_AUTOSUGGEST_HIGHLIGHT_STYLE='fg=%s'\n" % dim
        out += "zstyle ':completion:*' list-colors 'ma=48;2;%d;%d;%d;38;2;%d;%d;%d'\n" % (rgb(p["accent"]) + rgb(p["accent_fg"]))
        write(self.OWN, out)
        text = read(self.rc()) or ""
        if "flamingo/zsh-colors.zsh" not in text:
            write(self.rc(), text.rstrip("\n") + ("\n" if text.strip() else "") + self.LINE + "\n")

    def revert(self, state):
        text = read(self.rc())
        if text is not None and self.LINE in text:
            write(self.rc(), text.replace(self.LINE + "\n", "").replace(self.LINE, ""))
        remove(self.OWN)


class Starship(App):
    id, name, cmd = "starship", "Starship", "starship"
    START, END = "# >>> %s" % MARK, "# <<< %s" % MARK

    def path(self):
        return os.environ.get("STARSHIP_CONFIG") or os.path.join(CONF, "starship.toml")

    def apply(self, p, state):
        n, b = ansi(p)
        names = ["black", "red", "green", "yellow", "blue", "purple", "cyan", "white"]
        block = self.START + "\n[palettes.flamingo]\n"
        block += "".join('%s = "%s"\n' % kv for kv in zip(names, n))
        block += "".join('bright-%s = "%s"\n' % kv for kv in zip(names, b))
        block += 'magenta = "%s"\nbright-magenta = "%s"\naccent = "%s"\n' % (n[5], b[5], p["accent"])
        block += self.END + "\n"
        top_key(self.path(), "palette", "flamingo", state, self.id, made_text="")
        text = read(self.path()) or ""
        m = re.search(r"%s.*?%s\n?" % (re.escape(self.START), re.escape(self.END)), text, re.S)
        text = (text[:m.start()] + block + text[m.end():]) if m else (text.rstrip("\n") + "\n\n" + block)
        write(self.path(), text)

    def revert(self, state):
        text = read(self.path())
        if text is not None:
            text = re.sub(r"\n*%s.*?%s\n?" % (re.escape(self.START), re.escape(self.END)), "\n", text, flags=re.S)
            write(self.path(), text)
        top_key_revert(self.path(), "palette", state, self.id)


class Nushell(App):
    id, name, cmd = "nushell", "Nushell", "nu"
    DIR = os.path.join(CONF, "nushell")
    OWN = os.path.join(DIR, "flamingo-colors.nu")

    def line(self):
        return "source %s  # %s" % (self.OWN.replace(HOME, "~", 1), MARK)

    def apply(self, p, state):
        main = os.path.join(self.DIR, "config.nu")
        if read(main) is None:
            return                              # Nushell makes it on its first run: next time
        n, b = ansi(p)
        red, green, yellow, blue, purple, cyan = n[1:7]
        fg, dim, acc = p["fg"], b[0], p["accent"]
        cc = {"separator": dim, "leading_trailing_space_bg": '{ attr: "n" }', "header": '{ fg: "%s" attr: "b" }' % acc,
              "empty": blue, "bool": cyan, "int": purple, "float": purple, "filesize": cyan, "duration": cyan,
              "date": purple, "range": purple, "string": green, "nothing": dim, "binary": purple,
              "cell-path": fg, "row_index": '{ fg: "%s" attr: "b" }' % green, "record": fg, "list": fg,
              "hints": dim, "search_result": '{ fg: "%s" bg: "%s" }' % (p["accent_fg"], acc),
              "shape_external": cyan, "shape_externalarg": fg, "shape_internalcall": '{ fg: "%s" attr: "b" }' % blue,
              "shape_string": green, "shape_string_interpolation": cyan, "shape_bool": cyan, "shape_int": purple,
              "shape_float": purple, "shape_flag": yellow, "shape_variable": purple, "shape_operator": yellow,
              "shape_keyword": '{ fg: "%s" attr: "b" }' % purple, "shape_garbage": '{ fg: "%s" attr: "b" }' % red,
              "shape_filepath": cyan, "shape_directory": cyan, "shape_globpattern": cyan, "shape_pipe": purple,
              "shape_redirection": purple, "shape_signature": green, "shape_block": blue, "shape_closure": green,
              "shape_custom": green, "shape_literal": blue, "shape_nothing": cyan, "shape_range": yellow}
        val = lambda v: v if v.startswith("{") else '"%s"' % v
        out = "# %s: written again when the style changes\n" % MARK
        out += "$env.config.color_config = ($env.config.color_config? | default {} | merge {\n"
        out += "".join("    %s: %s\n" % (k, val(v)) for k, v in cc.items()) + "})\n"
        write(self.OWN, out)
        text = read(main)
        if "flamingo-colors.nu" not in text:
            write(main, text.rstrip("\n") + "\n" + self.line() + "\n")

    def revert(self, state):
        main = os.path.join(self.DIR, "config.nu")
        text = read(main)
        if text is not None and self.line() in text:
            write(main, text.replace(self.line() + "\n", "").replace(self.line(), ""))
        remove(self.OWN)


class WezTerm(App):
    id, name, cmd = "wezterm", "WezTerm", "wezterm"
    SCHEME = os.path.join(CONF, "wezterm", "colors", "Flamingo.toml")

    def config(self):
        for f in (os.environ.get("WEZTERM_CONFIG_FILE"), os.path.join(CONF, "wezterm", "wezterm.lua"),
                  os.path.join(HOME, ".wezterm.lua")):
            if f and os.path.exists(f):
                return f
        return os.path.join(CONF, "wezterm", "wezterm.lua")

    def apply(self, p, state):
        n, b = ansi(p)
        q = lambda cs: "[" + ", ".join('"%s"' % c for c in cs) + "]"
        out = "# %s: written again when the style changes\n[metadata]\nname = \"Flamingo\"\n\n[colors]\n" % MARK
        out += 'foreground = "%s"\nbackground = "%s"\ncursor_bg = "%s"\ncursor_fg = "%s"\ncursor_border = "%s"\n' % (
            p["fg"], p["bg"], p["accent"], p["accent_fg"], p["accent"])
        out += 'selection_bg = "%s"\nselection_fg = "%s"\nansi = %s\nbrights = %s\n' % (p["accent"], p["accent_fg"], q(n), q(b))
        write(self.SCHEME, out)
        cfg = self.config()
        text = read(cfg)
        a = term_alpha()
        if text is None:
            write(cfg, "-- %s: made by Flamingo\nreturn { color_scheme = \"Flamingo\", window_background_opacity = %s }\n" % (MARK, a))
            state.setdefault(self.id, {})["made"] = cfg
        elif MARK not in text:
            ms = list(re.finditer(r"(?m)^return\s+([A-Za-z_]\w*)\s*$", text))
            if ms:
                m = ms[-1]
                text = text[:m.start()] + '%s.color_scheme = "Flamingo"  -- %s\n%s.window_background_opacity = %s  -- %s\n' % (
                    m.group(1), MARK, m.group(1), a, MARK) + text[m.start():]
            else:
                m = re.search(r"(?m)^return\s*\{", text)
                if not m:
                    return                      # a config of another shape: left as it is
                text = text[:m.end()] + '\n  color_scheme = "Flamingo",  -- %s\n  window_background_opacity = %s,  -- %s' % (MARK, a, MARK) + text[m.end():]
            write(cfg, text)
        else:
            # (Window Opacity again: Flamingo's own line; one an older Flamingo
            # did not write is added after its colour scheme line)
            new = re.sub(r"(window_background_opacity = )[0-9.]+(,?  -- %s)" % re.escape(MARK), r"\g<1>%s\g<2>" % a, text)
            if "window_background_opacity" not in new:
                new = re.sub(r'(?m)^(\s*)([A-Za-z_]\w*\.)?color_scheme = "Flamingo"(,?)  -- %s$' % re.escape(MARK),
                             lambda m: m.group(0) + "\n%s%swindow_background_opacity = %s%s  -- %s" % (
                                 m.group(1), m.group(2) or "", a, m.group(3), MARK), new, count=1)
            if new != text:
                write(cfg, new)
        try:
            os.utime(cfg)                       # WezTerm reads its config again when it changes
        except OSError:
            pass

    def revert(self, state):
        mine = state.pop(self.id, {})
        if mine.get("made"):
            remove(mine["made"])
        else:
            cfg = self.config()
            text = read(cfg)
            if text is not None and MARK in text:
                text = re.sub(r"(?m)^[^\n]*-- %s\n?" % re.escape(MARK), "", text)
                text = re.sub(r"\n\s*color_scheme = \"Flamingo\",  -- %s" % re.escape(MARK), "", text)
                write(cfg, text)
        remove(self.SCHEME)


class DconfTerminal(App):
    """GNOME Terminal and Tilix: the colours of the default profile (dconf),
    which they take at once; what was there is kept."""
    LIST = PROFILE = ""

    def schema(self):
        uuid = gs("get", self.LIST, "default")
        if not uuid:
            return None
        return self.PROFILE % uuid.strip("'")

    def values(self, p):
        n, b = ansi(p)
        return {"palette": "[" + ", ".join(sq(c) for c in n + b) + "]", "use-theme-colors": "false",
                "background-color": sq(p["bg"]), "foreground-color": sq(p["fg"]),
                "cursor-colors-set": "true", "cursor-background-color": sq(p["accent"]),
                "cursor-foreground-color": sq(p["accent_fg"]), "highlight-colors-set": "true",
                "highlight-background-color": sq(p["accent"]), "highlight-foreground-color": sq(p["accent_fg"])}

    def opacity(self, a):
        """the profile's own see-through keys"""
        return {}

    def apply(self, p, state):
        sch = self.schema()
        if not sch:
            return
        mine = state.setdefault(self.id, {"schema": sch, "old": {}})
        vals = self.values(p)
        vals.update(self.opacity(term_alpha()))
        for k, v in vals.items():
            if k not in mine["old"]:
                mine["old"][k] = gs("get", sch, k)
            gs("set", sch, k, v)

    def revert(self, state):
        mine = state.pop(self.id, {})
        for k, v in (mine.get("old") or {}).items():
            if v is not None:
                gs("set", mine["schema"], k, v)


class GnomeTerminal(DconfTerminal):
    id, name, cmd = "gnome-terminal", "GNOME Terminal", "gnome-terminal"
    LIST = "org.gnome.Terminal.ProfilesList"
    PROFILE = "org.gnome.Terminal.Legacy.Profile:/org/gnome/terminal/legacy/profiles:/:%s/"

    def opacity(self, a):
        return {"use-transparent-background": "true" if a < 1 else "false",
                "background-transparency-percent": str(int(round((1 - a) * 100)))}


class Tilix(DconfTerminal):
    id, name, cmd = "tilix", "Tilix", "tilix"
    LIST = "com.gexperts.Tilix.ProfilesList"
    PROFILE = "com.gexperts.Tilix.Profile:/com/gexperts/Tilix/profiles/%s/"

    def opacity(self, a):
        return {"background-transparency-percent": str(int(round((1 - a) * 100)))}


class Ptyxis(App):
    id, name, cmd = "ptyxis", "Ptyxis", "ptyxis"
    DIRS = [os.path.join(DATA, "org.gnome.Ptyxis", "palettes"),
            os.path.join(HOME, ".var", "app", "app.devsuite.Ptyxis", "data", "org.gnome.Ptyxis", "palettes")]

    def installed(self):
        return has(self.cmd, "app.devsuite.Ptyxis")

    def apply(self, p, state):
        n, b = ansi(p)
        out = "# %s\n[Palette]\nName=Flamingo\nForeground=%s\nBackground=%s\n" % (MARK, p["fg"], p["bg"])
        out += "".join("Color%d=%s\n" % (i, c) for i, c in enumerate(n + b))
        for d in self.DIRS:
            if d == self.DIRS[0] or os.path.isdir(os.path.dirname(os.path.dirname(d))):
                write(os.path.join(d, "Flamingo.palette"), out)
        uuid = gs("get", "org.gnome.Ptyxis", "default-profile-uuid")
        if uuid and uuid.strip("'"):
            sch = "org.gnome.Ptyxis.Profile:/org/gnome/Ptyxis/Profiles/%s/" % uuid.strip("'")
            mine = state.setdefault(self.id, {"schema": sch, "old": gs("get", sch, "palette")})
            gs("set", sch, "palette", "'Flamingo'")
            if "opacity" not in mine:
                mine["opacity"] = gs("get", sch, "opacity")
            gs("set", sch, "opacity", str(term_alpha()))

    def revert(self, state):
        mine = state.pop(self.id, {})
        if mine.get("old"):
            gs("set", mine["schema"], "palette", mine["old"])
        if mine.get("opacity"):
            gs("set", mine["schema"], "opacity", mine["opacity"])
        for d in self.DIRS:
            remove(os.path.join(d, "Flamingo.palette"))


class Xfce4Terminal(App):
    id, name, cmd = "xfce4-terminal", "Xfce Terminal", "xfce4-terminal"
    RC = os.path.join(CONF, "xfce4", "terminal", "terminalrc")

    def values(self, p):
        n, b = ansi(p)
        return {"color-foreground": p["fg"], "color-background": p["bg"], "color-palette": ";".join(n + b),
                "color-cursor": p["accent"], "color-cursor-foreground": p["accent_fg"], "color-cursor-use-default": "false",
                "color-selection": p["accent_fg"], "color-selection-background": p["accent"],
                "color-selection-use-default": "false",
                "background-mode": "TERMINAL_BACKGROUND_TRANSPARENT" if term_alpha() < 1 else "TERMINAL_BACKGROUND_SOLID",
                "background-darkness": "%.2f" % term_alpha()}

    @staticmethod
    def rc_key(k):
        return "".join(w.capitalize() for w in k.split("-"))   # color-palette → ColorPalette

    def apply(self, p, state):
        mine = state.setdefault(self.id, {"xfconf": {}, "rc": {}})
        vals = self.values(p)
        if shutil.which("xfconf-query"):
            for k, v in vals.items():
                prop = "/" + k
                if k not in mine["xfconf"]:
                    r = subprocess.run(["xfconf-query", "-c", "xfce4-terminal", "-p", prop], capture_output=True, text=True)
                    mine["xfconf"][k] = r.stdout.strip() if r.returncode == 0 else None
                t = "bool" if v in ("true", "false") else "string"
                subprocess.run(["xfconf-query", "-c", "xfce4-terminal", "-p", prop, "-n", "-t", t, "-s", v], capture_output=True)
        if os.path.exists(self.RC):
            for k, v in vals.items():
                key = self.rc_key(k)
                if key not in mine["rc"]:
                    mine["rc"][key] = ini_get(self.RC, "Configuration", key)
                ini_set(self.RC, "Configuration", key, v.upper() if v in ("true", "false") else v)

    def revert(self, state):
        mine = state.pop(self.id, {})
        for k, v in (mine.get("xfconf") or {}).items():
            if v is None:
                subprocess.run(["xfconf-query", "-c", "xfce4-terminal", "-p", "/" + k, "-r"], capture_output=True)
            else:
                subprocess.run(["xfconf-query", "-c", "xfce4-terminal", "-p", "/" + k, "-s", v], capture_output=True)
        for k, v in (mine.get("rc") or {}).items():
            ini_set(self.RC, "Configuration", k, v)


class Terminator(App):
    id, name, cmd = "terminator", "Terminator", "terminator"
    CFG = os.path.join(CONF, "terminator", "config")

    def apply(self, p, state):
        n, b = ansi(p)
        vals = {"use_theme_colors": "False", "foreground_color": '"%s"' % p["fg"], "background_color": '"%s"' % p["bg"],
                "cursor_color": '"%s"' % p["accent"], "cursor_bg_color": '"%s"' % p["accent"],
                "cursor_fg_color": '"%s"' % p["accent_fg"], "palette": '"%s"' % ":".join(n + b),
                "background_type": "transparent" if term_alpha() < 1 else "solid", "background_darkness": str(term_alpha())}
        mine = state.setdefault(self.id, {"old": {}})
        text = read(self.CFG)
        if text is None:
            text = "[profiles]\n  [[default]]\n"
            mine["made"] = True
        lines = text.splitlines()
        # the [[default]] block of [profiles]
        sec, start, end = None, None, None
        for i, l in enumerate(lines):
            s = l.strip()
            if re.fullmatch(r"\[[^\[\]]+\]", s):
                sec = s
                if start is not None and end is None:
                    end = i
            elif s.startswith("[["):
                if start is not None and end is None:
                    end = i
                if sec == "[profiles]" and s == "[[default]]":
                    start, end = i, None
        if start is None:
            if "[profiles]" not in [l.strip() for l in lines]:
                lines += ["[profiles]"]
            at = [l.strip() for l in lines].index("[profiles]") + 1
            lines[at:at] = ["  [[default]]"]
            start, end = at, at + 1
        if end is None:
            end = len(lines)
        for k, v in vals.items():
            for i in range(start + 1, end):
                if lines[i].split("=", 1)[0].strip() == k:
                    mine["old"].setdefault(k, lines[i])
                    lines[i] = "    %s = %s" % (k, v)
                    break
            else:
                mine["old"].setdefault(k, None)
                lines.insert(end, "    %s = %s" % (k, v))
                end += 1
        write(self.CFG, "\n".join(lines) + "\n")

    def revert(self, state):
        mine = state.pop(self.id, {})
        if mine.get("made"):
            remove(self.CFG)
            return
        text = read(self.CFG)
        if text is None:
            return
        out = []
        for l in text.splitlines():
            k = l.split("=", 1)[0].strip()
            if "=" in l and k in (mine.get("old") or {}):
                if mine["old"][k] is not None:
                    out.append(mine["old"][k])
                continue
            out.append(l)
        write(self.CFG, "\n".join(out) + "\n")


class Rio(App):
    id, name, cmd = "rio", "Rio", "rio"
    DIR = os.path.join(CONF, "rio")

    def apply(self, p, state):
        n, b = ansi(p)
        names = ["black", "red", "green", "yellow", "blue", "magenta", "cyan", "white"]
        out = "# %s: written again when the style changes\n[colors]\n" % MARK
        out += 'background = "%s"\nforeground = "%s"\ncursor = "%s"\nselection-background = "%s"\nselection-foreground = "%s"\n' % (
            p["bg"], p["fg"], p["accent"], p["accent"], p["accent_fg"])
        out += "".join('%s = "%s"\n' % kv for kv in zip(names, n))
        out += "".join('light-%s = "%s"\n' % kv for kv in zip(names, b))
        write(os.path.join(self.DIR, "themes", "flamingo.toml"), out)
        top_key(os.path.join(self.DIR, "config.toml"), "theme", "flamingo", state, self.id, made_text="")

    def revert(self, state):
        top_key_revert(os.path.join(self.DIR, "config.toml"), "theme", state, self.id)
        remove(os.path.join(self.DIR, "themes", "flamingo.toml"))


class BlackBox(App):
    id, name, cmd = "blackbox", "Black Box", "blackbox"
    FLATPAK = "com.raggesilver.BlackBox"
    DIRS = [os.path.join(DATA, "blackbox", "schemes"),
            os.path.join(HOME, ".var", "app", "com.raggesilver.BlackBox", "data", "blackbox", "schemes")]

    def installed(self):
        return has("blackbox", self.FLATPAK) or has("blackbox-terminal")

    def gset(self, *args):
        if shutil.which("blackbox") or shutil.which("blackbox-terminal"):
            return gs(*args)
        try:
            r = subprocess.run(["flatpak", "run", "--command=gsettings", self.FLATPAK] + list(args),
                               capture_output=True, text=True, timeout=20)
            return r.stdout.strip() if r.returncode == 0 else None
        except Exception:
            return None

    def apply(self, p, state):
        n, b = ansi(p)
        s = {"name": "Flamingo", "comment": MARK, "use-theme-colors": False, "foreground-color": p["fg"],
             "background-color": p["bg"], "palette": n + b}
        for d in self.DIRS:
            if d == self.DIRS[0] or os.path.isdir(os.path.dirname(os.path.dirname(os.path.dirname(d)))):
                write(os.path.join(d, "Flamingo.json"), json.dumps(s, indent=1) + "\n")
        mine = state.setdefault(self.id, {})
        for k in ("theme-light", "theme-dark"):
            if k not in mine:
                mine[k] = self.gset("get", "com.raggesilver.BlackBox", k)
            self.gset("set", "com.raggesilver.BlackBox", k, "'Flamingo'")
        if "opacity" not in mine:
            mine["opacity"] = self.gset("get", "com.raggesilver.BlackBox", "opacity")
        self.gset("set", "com.raggesilver.BlackBox", "opacity", str(int(round(term_alpha() * 100))))

    def revert(self, state):
        mine = state.pop(self.id, {})
        for k, v in mine.items():
            if v:
                self.gset("set", "com.raggesilver.BlackBox", k, v)
        for d in self.DIRS:
            remove(os.path.join(d, "Flamingo.json"))


class QTerminal(App):
    id, name, cmd = "qterminal", "QTerminal", "qterminal"
    DIRS = [os.path.join(DATA, "qtermwidget6", "color-schemes"), os.path.join(DATA, "qtermwidget5", "color-schemes")]
    INI = os.path.join(CONF, "qterminal.org", "qterminal.ini")

    def apply(self, p, state):
        n, b = ansi(p)
        c = lambda h: ",".join(str(v) for v in rgb(h))
        out = "; %s\n[General]\nDescription=Flamingo\nOpacity=%s\n\n" % (MARK, term_alpha())
        out += "[Background]\nColor=%s\n\n[BackgroundIntense]\nColor=%s\n\n" % (c(p["bg"]), c(p["bg"]))
        out += "[Foreground]\nColor=%s\n\n[ForegroundIntense]\nColor=%s\n\n" % (c(p["fg"]), c(p["fg"]))
        for i in range(8):
            out += "[Color%d]\nColor=%s\n\n[Color%dIntense]\nColor=%s\n\n" % (i, c(n[i]), i, c(b[i]))
        for d in self.DIRS:
            write(os.path.join(d, "Flamingo.colorscheme"), out)
        if os.path.exists(self.INI):
            mine = state.setdefault(self.id, {})
            old = ini_get(self.INI, "General", "colorScheme")
            if old != "Flamingo":
                mine.setdefault("old", old)
            ini_set(self.INI, "General", "colorScheme", "Flamingo")
            # (its own see-through, in percent: the scheme's Opacity it ignores)
            old = ini_set(self.INI, "General", "TerminalTransparency", str(int(round((1 - term_alpha()) * 100))))
            mine.setdefault("transparency", old)

    def revert(self, state):
        mine = state.pop(self.id, {})
        if os.path.exists(self.INI) and ini_get(self.INI, "General", "colorScheme") == "Flamingo":
            ini_set(self.INI, "General", "colorScheme", mine.get("old"))
        if os.path.exists(self.INI) and "transparency" in mine:
            ini_set(self.INI, "General", "TerminalTransparency", mine.get("transparency"))
        for d in self.DIRS:
            remove(os.path.join(d, "Flamingo.colorscheme"))


class Warp(App):
    id, name, cmd = "warp", "Warp", "warp-terminal"
    OWN = os.path.join(DATA, "warp-terminal", "themes", "flamingo.yaml")

    def apply(self, p, state):
        n, b = ansi(p)
        names = ["black", "red", "green", "yellow", "blue", "magenta", "cyan", "white"]
        out = "# %s\nname: Flamingo\naccent: '%s'\nbackground: '%s'\nforeground: '%s'\ndetails: %s\nterminal_colors:\n" % (
            MARK, p["accent"], p["bg"], p["fg"], "darker" if p["dark"] else "lighter")
        for part, cs in (("normal", n), ("bright", b)):
            out += "  %s:\n" % part + "".join("    %s: '%s'\n" % kv for kv in zip(names, cs))
        write(self.OWN, out)

    def revert(self, state):
        remove(self.OWN)


class XResources(App):
    """XTerm and URxvt read X resources: a file of Flamingo's for each,
    #included from ~/.Xresources and merged at once (new windows)."""
    CLASS = ""
    MAIN = os.path.join(HOME, ".Xresources")

    def own(self):
        return os.path.join(FLAMINGO, "xresources-%s" % self.id)

    def lines(self):
        return '! %s\n#include "%s"\n' % (MARK, self.own())

    def apply(self, p, state):
        n, b = ansi(p)
        k = self.CLASS
        out = "! %s: written again when the style changes\n" % MARK
        out += "%s.foreground: %s\n%s.background: %s\n%s.cursorColor: %s\n" % (k, p["fg"], k, p["bg"], k, p["accent"])
        out += "".join("%s.color%d: %s\n" % (k, i, c) for i, c in enumerate(n + b))
        write(self.own(), out)
        text = read(self.MAIN) or ""
        if self.own() not in text:
            write(self.MAIN, text.rstrip("\n") + ("\n" if text.strip() else "") + self.lines())
        if shutil.which("xrdb") and os.environ.get("DISPLAY"):
            subprocess.run(["xrdb", "-merge", self.own()], capture_output=True, timeout=10)

    def revert(self, state):
        text = read(self.MAIN)
        if text is not None and self.lines() in text:
            text = text.replace(self.lines(), "")
            if text.strip():
                write(self.MAIN, text)
            else:
                remove(self.MAIN)
        remove(self.own())


class XTerm(XResources):
    id, name, cmd, CLASS = "xterm", "XTerm", "xterm", "XTerm*VT100"


class URxvt(XResources):
    id, name, cmd, CLASS = "urxvt", "URxvt", "urxvt", "URxvt"

    def installed(self):
        return has("urxvt") or has("rxvt-unicode")

# ---- the style's colours, named as libadwaita's (each program below picks
# what it needs): a palette theme's own roles where it has them, else made
# from its background and text colours
def adw_roles(p):
    r = p.get("roles") or {}
    bg, fg, dark = p["bg"], p["fg"], p["dark"]

    def role(k, alt):
        return r.get(k) or alt
    if p.get("adw"):
        # (libadwaita's own: 1.10's light and dark)
        if dark:
            d = {"view": "#1d1d20", "head": "#2e2e32", "side": "#2e2e32", "card": "#303034", "pop": "#36363a"}
        else:
            d = {"view": "#ffffff", "head": "#ffffff", "side": "#ebebed", "card": "#ffffff", "pop": "#ffffff"}
    else:
        d = {"view": mix(bg, "#000000", 0.1) if dark else mix(bg, "#ffffff", 0.7),
             "head": mix(bg, fg, 0.04), "side": mix(bg, fg, 0.05), "card": mix(bg, fg, 0.06),
             "pop": mix(bg, fg, 0.08) if dark else mix(bg, "#ffffff", 0.7)}
    return {"bg": bg, "fg": fg, "dark": dark, "accent": p["accent"], "accent_fg": p["accent_fg"],
            "view": role("view-bg-color", d["view"]), "head": role("headerbar-bg-color", d["head"]),
            "side": role("sidebar-bg-color", d["side"]), "card": role("card-bg-color", d["card"]),
            "pop": role("popover-bg-color", d["pop"]), "muted": mix(fg, bg, 0.45), "border": mix(bg, fg, 0.15),
            "red": pick(p, "red"), "green": pick(p, "green"), "yellow": pick(p, "yellow"),
            "blue": pick(p, "blue"), "purple": pick(p, "purple"), "orange": pick(p, "orange")}


def ink(c):
    """Text that reads on a colour: white, or nearly black."""
    return "#ffffff" if contrast(c, "#ffffff") >= contrast(c, "#1a1a1e") else "rgba(0, 0, 6, 0.8)"


def ini_set(path, section, key, value):
    """One key of an ini file (its other lines as they were); the old value, or None."""
    text = read(path) or ""
    lines = text.split("\n")
    sec, at_sec, old = None, -1, None
    for i, l in enumerate(lines):
        t = l.strip()
        if t.startswith("[") and t.endswith("]"):
            if sec == section:
                break
            sec = t[1:-1]
            if sec == section:
                at_sec = i
            continue
        if sec == section and "=" in t and t.split("=", 1)[0].strip() == key:
            old = t.split("=", 1)[1]
            if value is None:
                del lines[i]
            else:
                lines[i] = "%s=%s" % (key, value)
            write(path, "\n".join(lines))
            return old
    if value is None:
        return None
    if at_sec < 0:
        lines = (lines if text.strip() else []) + ([""] if text.strip() else []) + ["[%s]" % section, "%s=%s" % (key, value)]
    else:
        lines.insert(at_sec + 1, "%s=%s" % (key, value))
    write(path, "\n".join(lines).rstrip("\n") + "\n")
    return None


def json_load(path):
    try:
        return json.load(open(path))
    except (OSError, ValueError):
        return None


def json_save(path, data):
    write(path, json.dumps(data, indent=2) + "\n")


# ---- JSON with comments (VS Code's settings): one top-level key's value
# replaced or added, the rest of the file (its comments too) as it was
def _jsonc_top(text):
    """Each top-level key: (key, value start, value end, entry start, entry end with its comma)."""
    out, i, n, depth = [], 0, len(text), 0
    key = None
    vstart = estart = None
    while i < n:
        c = text[i]
        if c == "/" and i + 1 < n and text[i + 1] == "/":
            j = text.find("\n", i)
            i = n if j < 0 else j
            continue
        if c == "/" and i + 1 < n and text[i + 1] == "*":
            j = text.find("*/", i + 2)
            i = n if j < 0 else j + 2
            continue
        if c == '"':
            j = i + 1
            while j < n and text[j] != '"':
                j += 2 if text[j] == "\\" else 1
            s = text[i + 1:j]
            if depth == 1 and key is None and vstart is None:
                key, estart = json.loads('"' + s + '"'), i
            i = j + 1
            continue
        if c in "{[":
            depth += 1
        elif c in "}]":
            depth -= 1
            if depth == 0 and key is not None:
                out.append((key, vstart, i, estart, i))
                key = vstart = None
        elif c == ":" and depth == 1 and key is not None and vstart is None:
            vstart = i + 1
        elif c == "," and depth == 1 and key is not None:
            out.append((key, vstart, i, estart, i + 1))
            key = vstart = None
        i += 1
    return out


def jsonc_get(text, key):
    for k, vs, ve, _, _ in _jsonc_top(text):
        if k == key:
            return text[vs:ve].strip()
    return None


def jsonc_set(text, key, value):
    """value: JSON text, or None to take the key out."""
    if not text.strip():
        text = "{\n}\n"
    for k, vs, ve, es, ee in _jsonc_top(text):
        if k == key:
            if value is None:
                return text[:es] + text[ee:].lstrip(" ")
            return text[:vs] + " " + value + text[ve:]
    if value is None:
        return text
    end = text.rfind("}")
    head = text[:end].rstrip()
    comma = "" if head.endswith("{") or head.endswith(",") else ","
    return head + comma + "\n  " + json.dumps(key) + ": " + value + "\n" + text[end:]


class Godot(App):
    id, name = "godot", "Godot"
    DIRS = [os.path.join(CONF, "godot"), os.path.join(HOME, ".var", "app", "org.godotengine.Godot", "config", "godot")]

    def files(self):
        import glob
        out = []
        for d in self.DIRS:
            out += sorted(glob.glob(os.path.join(d, "editor_settings-*.tres")))
        return out

    def installed(self):
        return bool(self.files()) or any(has(c) for c in ("godot", "godot4", "godot-mono")) \
            or has("godot", "org.godotengine.Godot")

    @staticmethod
    def color(h):
        r, g, b = rgb(h)
        return "Color(%.4g, %.4g, %.4g, 1)" % (r / 255, g / 255, b / 255)

    def apply(self, p, state):
        # (the editor's theme: Custom, its base colour the style's window, its
        # accent the style's; the rest Godot works out from those two)
        kept = state.setdefault("godot", {})
        for f in self.files():
            text = read(f) or ""
            if "[resource]" not in text:
                continue
            # (Godot 4.5 renamed its preset color_preset, beside a style;
            # its own system-theme following and accent off, or they win)
            pk = "interface/theme/color_preset" if "interface/theme/color_preset" in text or "interface/theme/style" in text \
                else "interface/theme/preset"
            want = {pk: '"Custom"', "interface/theme/base_color": self.color(p["bg"]),
                    "interface/theme/accent_color": self.color(p["accent"]), "interface/theme/icon_and_font_color": "0"}
            for k in ("interface/theme/follow_system_theme", "interface/theme/use_system_accent_color"):
                if k in text:
                    want[k] = "false"
            old = kept.setdefault(f, {})
            for k, v in want.items():
                m = re.search(r"(?m)^%s = (.*)$" % re.escape(k), text)
                if m:
                    if k not in old and m.group(1) != v:
                        old[k] = m.group(1)
                    text = text[:m.start()] + "%s = %s" % (k, v) + text[m.end():]
                else:
                    old.setdefault(k, None)
                    at = "[resource]\n\n" if "[resource]\n\n" in text else "[resource]\n"
                    text = text.replace(at, at + "%s = %s\n" % (k, v), 1)
            write(f, text)

    def revert(self, state):
        for f, old in state.pop("godot", {}).items():
            text = read(f)
            if text is None:
                continue
            for k, v in old.items():
                if v is None:
                    text = re.sub(r"(?m)^%s = .*\n" % re.escape(k), "", text)
                else:
                    text = re.sub(r"(?m)^%s = .*$" % re.escape(k), ("%s = %s" % (k, v)).replace("\\", "\\\\"), text)
            write(f, text)


class CoolRetroTerm(App):
    # cool-retro-term: its "Boring" preset (app/qml/ApplicationSettings.qml:
    # no curvature, noise, flicker or frame; the terminal's own colours) as
    # the current profile, with the style's background, text and frame
    # colours, in Qt's LocalStorage, an SQLite file (settings table,
    # _CURRENT_PROFILE as JSON). The profile it had is kept and put back.
    # The program writes its own settings back as it quits: a style changed
    # while it is open is taken at its next start only if it is closed first.
    id, name, cmd = "cool-retro-term", "cool-retro-term", "cool-retro-term"
    ROOTS = [os.path.join(DATA, "cool-retro-term")] + glob.glob(os.path.join(HOME, ".var", "app", "*[Rr]etro*", "data", "cool-retro-term"))
    BORING = {
        "ambientLight": 0.1, "backgroundColor": "#000000", "bloom": 0.5, "brightness": 0.5, "burnIn": 0.05,
        "chromaColor": 1, "contrast": 0.8, "flickering": 0.0, "fontColor": "#ffffff", "fontName": "JETBRAINS_MONO",
        "fontSource": 0, "fontWidth": 1, "lineSpacing": 0.1, "glowingLine": 0.1, "horizontalSync": 0, "jitter": 0.0,
        "rasterization": 4, "rgbShift": 0, "saturationColor": 0.0, "screenCurvature": 0, "screenRadius": 0.0,
        "staticNoise": 0.0, "windowOpacity": 1.0, "margin": 0.0, "blinkingCursor": False, "frameSize": 0,
        "frameColor": "#c0c0c0", "frameShininess": 0.2}

    def installed(self):
        return has("cool-retro-term", "com.github.Swordfish90.cool-retro-term") or bool(self.dbs())

    def dbs(self):
        out = []
        for r in self.ROOTS:
            out += glob.glob(os.path.join(r, "**", "QML", "OfflineStorage", "Databases", "*.sqlite"), recursive=True)
        return out

    def apply(self, p, state):
        import sqlite3
        c = adw_roles(p)
        kept = state.setdefault("cool-retro-term", {})
        for db in self.dbs():
            try:
                con = sqlite3.connect(db, timeout=5)
                row = con.execute("select value from settings where setting = '_CURRENT_PROFILE'").fetchone()
                if not row:
                    con.close()
                    continue
                if not isinstance(kept.get(db), str):
                    kept[db] = row[0]
                prof = dict(self.BORING)
                prof.update({"backgroundColor": p["bg"], "fontColor": p["fg"], "frameColor": c["head"]})
                con.execute("update settings set value = ? where setting = '_CURRENT_PROFILE'", (json.dumps(prof),))
                con.commit()
                con.close()
            except (sqlite3.Error, ValueError) as e:
                print("cool-retro-term:", db, e, file=sys.stderr)

    def revert(self, state):
        import sqlite3
        for db, was in state.pop("cool-retro-term", {}).items():
            if not isinstance(was, str):
                continue
            try:
                con = sqlite3.connect(db, timeout=5)
                con.execute("update settings set value = ? where setting = '_CURRENT_PROFILE'", (was,))
                con.commit()
                con.close()
            except sqlite3.Error as e:
                print("cool-retro-term:", db, e, file=sys.stderr)


class Limine(App):
    # Limine, the boot loader: its menu in the style's colours (CONFIG.md:
    # the terminal's palette, background and text, the branding and help
    # strings), in every limine.conf. The file is root's: a helper the
    # installer puts in place does it (tools/limine-theme.py, as
    # /usr/local/libexec/flamingo-limine-theme), through pkexec, which polkit
    # lets the user at the computer run without a password. It keeps what the
    # file said and puts it back when this is turned off; a file whose hash
    # is enrolled in Limine is enrolled again, or left alone.
    id, name = "limine", "Limine"
    HELPER = "/usr/local/libexec/flamingo-limine-theme"

    def installed(self):
        return os.path.isfile(self.HELPER) and has("pkexec")

    def run(self, *args):
        try:
            r = subprocess.run(["pkexec", self.HELPER] + list(args), capture_output=True, text=True, timeout=60)
            if r.returncode != 0:
                print("limine:", (r.stderr or r.stdout).strip(), file=sys.stderr)
            return r.returncode == 0
        except (OSError, subprocess.SubprocessError) as e:
            print("limine:", e, file=sys.stderr)
            return False

    def apply(self, p, state):
        c = adw_roles(p)
        n, b = ansi(p)
        hx = lambda v: v.lstrip("#")[:6].lower()
        # (the owner's, 2026-12-18: no wallpaper; the style's darkest colour
        # behind everything, no box of its own; its lightest for the text;
        # the accent for the branding and the help's keys, "arrows",
        # "enter"… — dark and light whatever the style is)
        tones = sorted({c[k] for k in ("bg", "fg", "view", "head", "side", "card", "pop") if str(c[k]).startswith("#")}, key=lum)
        dark, light = tones[0], tones[-1]
        vals = {"term_background": hx(dark), "term_foreground": hx(light),
                "term_background_bright": hx(mix(dark, light, 0.12)), "term_foreground_bright": hx(light),
                "term_palette": ";".join(hx(v) for v in n), "term_palette_bright": ";".join(hx(v) for v in b),
                "interface_branding_colour": hx(p["accent"]), "interface_help_colour": hx(p["accent"]),
                "backdrop": hx(dark), "wallpaper": "none"}
        key = hashlib.sha1(json.dumps(vals, sort_keys=True).encode()).hexdigest()
        if state.get("limine", {}).get("key") == key:
            return                              # (the same colours: no password prompt, no write)
        if self.run("set", *("%s=%s" % kv for kv in vals.items())):
            state["limine"] = {"key": key}

    def revert(self, state):
        if state.pop("limine", None) is not None:
            self.run("restore")


class Unity(App):
    # Unity's editor: its skin, light or dark (EditorPrefs UserSkin,
    # ~/.local/share/unity3d/prefs), and the style's colours as a style
    # sheet in each project Unity Hub knows: the editor adds any
    # Assets/Editor/…/StyleSheets/Extensions/common.uss to its own (Unity's
    # Timeline manual, "Defining custom USS styles"), here
    # Assets/Editor/Flamingo/StyleSheets/Extensions/common.uss setting its
    # --unity-colors-* variables. Unity does not support theming its editor:
    # what its IMGUI draws itself keeps its own colours.
    id, name = "unity", "Unity Editor"
    # (the editor's prefs, and the Flatpak Hub's: the editor it starts keeps
    # them in the Flatpak's data/unity3d; Hub 3.x keeps its projects in
    # hub.db's projects table, older ones in projects-v1.json)
    FLATPAK = os.path.join(HOME, ".var", "app", "com.unity.UnityHub")
    PREFS_ALL = [os.path.join(DATA, "unity3d", "prefs"), os.path.join(FLATPAK, "data", "unity3d", "prefs"),
                 os.path.join(FLATPAK, "config", "unity3d", "prefs")]
    PREFS = PREFS_ALL[0]
    HUBS = [os.path.join(CONF, "UnityHub"), os.path.join(CONF, "unityhub"),
            os.path.join(FLATPAK, "config", "UnityHub"), os.path.join(FLATPAK, "config", "unityhub")]
    SHEET = os.path.join("Assets", "Editor", "Flamingo", "StyleSheets", "Extensions", "common.uss")
    # (the editor's own style sheets reach what it draws with IMGUI; its UI
    # Toolkit windows (Unity 6's Hierarchy, a list whose every other row has
    # its own grey) take only sheets added to them: this editor script adds
    # the same sheet to every window's panel, once a second, as windows open)
    SCRIPT = os.path.join("Assets", "Editor", "Flamingo", "FlamingoTheme.cs")
    CS = """// %s: the style's colours in Unity's UI Toolkit windows too.
// Removed when Adapt Applications is off.
#if UNITY_EDITOR
using UnityEditor;
using UnityEngine;
using UnityEngine.UIElements;

namespace Flamingo
{
    [InitializeOnLoad]
    static class FlamingoTheme
    {
        const string SheetPath = "Assets/Editor/Flamingo/StyleSheets/Extensions/common.uss";
        static StyleSheet s_Sheet;
        static double s_Next;

        static FlamingoTheme()
        {
            EditorApplication.update += Tick;
        }

        static void Tick()
        {
            if (EditorApplication.timeSinceStartup < s_Next)
                return;
            s_Next = EditorApplication.timeSinceStartup + 1.0;
            if (s_Sheet == null)
                s_Sheet = AssetDatabase.LoadAssetAtPath<StyleSheet>(SheetPath);
            if (s_Sheet == null)
                return;
            foreach (var w in Resources.FindObjectsOfTypeAll<EditorWindow>())
            {
                VisualElement root = w.rootVisualElement;
                if (root == null)
                    continue;
                VisualElement top = root.panel != null ? root.panel.visualTree : root;
                if (!top.styleSheets.Contains(s_Sheet))
                    top.styleSheets.Add(s_Sheet);
            }
        }
    }
}
#endif
""" % MARK

    def installed(self):
        return any(os.path.isfile(f) for f in self.PREFS_ALL) or has("unityhub", "com.unity.UnityHub") or any(os.path.isdir(h) for h in self.HUBS)

    def prefs(self):
        return [f for f in self.PREFS_ALL if os.path.isfile(f)]

    def projects(self):
        found = []
        for h in self.HUBS:
            data = json_load(os.path.join(h, "projects-v1.json")) or {}
            data = data.get("data", data) if isinstance(data, dict) else {}
            for k, v in data.items():
                found.append(v.get("path", k) if isinstance(v, dict) else k)
            db = os.path.join(h, "hub.db")
            if os.path.isfile(db):
                import sqlite3
                for uri in ("file:%s?mode=ro", "file:%s?immutable=1"):
                    try:
                        con = sqlite3.connect(uri % db, uri=True)
                        found += [r[0] for r in con.execute("select path from projects")]
                        con.close()
                        break
                    except sqlite3.Error:
                        pass
        # (and the editor's own recent and last projects: base64 in its prefs)
        import base64
        for f in self.prefs():
            for m in re.finditer(r'<pref name="(?:RecentlyUsedProjectPaths-\d+|LastUsedProjectPath|kProjectBasePath)" type="string">([^<]*)</pref>', read(f) or ""):
                try:
                    found.append(base64.b64decode(m.group(1)).decode("utf-8", "replace").rstrip("\0"))
                except ValueError:
                    found.append(m.group(1))
        out = []
        for d in found:
            d = os.path.expanduser(d or "")
            if d not in out and os.path.isdir(os.path.join(d, "Assets")) and os.path.isdir(os.path.join(d, "ProjectSettings")):
                out.append(d)
        return out

    def sheet(self, p):
        c = adw_roles(p)
        bg, fg, acc, dark = c["bg"], c["fg"], c["accent"], c["dark"]
        def t(k):
            return mix(bg, fg, k)
        v = {
            "default-background": bg, "window-background": bg, "default-text": fg, "default-text-hover": fg,
            "default-border": t(0.15), "window-border": t(0.15), "label-text": fg, "label-text-focus": fg,
            "app_toolbar-background": c["head"], "app_toolbar_button-background": t(0.1),
            "app_toolbar_button-background-hover": t(0.15), "app_toolbar_button-background-pressed": t(0.3),
            "app_toolbar_button-background-checked": t(0.3),
            "toolbar-background": c["head"], "toolbar-border": t(0.15),
            "toolbar_button-background": c["head"], "toolbar_button-background-hover": t(0.1),
            "toolbar_button-background-checked": t(0.16), "toolbar_button-background-focus": t(0.1),
            "tab-background": c["side"], "tab-background-checked": bg, "tab-background-hover": t(0.1),
            "tab-text": mix(fg, bg, 0.3), "tab-text-checked": fg, "tab-border": t(0.15),
            "inspector_titlebar-background": c["card"], "inspector_titlebar-background-hover": t(0.1),
            "inspector_titlebar-border": t(0.15), "inspector_titlebar-border_accent": t(0.15),
            "button-background": t(0.1), "button-background-hover": t(0.15), "button-background-pressed": t(0.3),
            "button-background-focus": t(0.15), "button-background-checked": t(0.3),
            "button-background-hover_pressed": t(0.3), "button-text": fg, "button-border": t(0.15),
            "button-border-pressed": t(0.3),
            "input_field-background": c["view"], "input_field-border": t(0.15),
            "input_field-border-hover": t(0.3), "input_field-border-focus": acc, "input_field-text": fg,
            "object_field-background": c["view"], "object_field_button-background": t(0.1),
            "dropdown-background": t(0.1), "dropdown-background-hover": t(0.15), "dropdown-border": t(0.15),
            "dropdown-text": fg, "toggle-background": c["view"], "toggle-checkmark": fg,
            "slider_groove-background": t(0.15), "slider_thumb-background": mix(bg, fg, 0.6),
            "slider_thumb-background-hover": fg, "slider_thumb-border": t(0.15),
            "scrollbar_groove-background": bg, "scrollbar_groove-border": bg,
            "scrollbar_thumb-background": t(0.3), "scrollbar_thumb-background-hover": t(0.45),
            "highlight-background": acc, "highlight-background-hover": mix(acc, fg, 0.1),
            "highlight-background-inactive": t(0.2), "highlight-text": c["accent_fg"],
            "highlight-text-inactive": fg, "alternated_rows-background": t(0.03),
            "helpbox-background": c["card"], "helpbox-border": t(0.15), "helpbox-text": fg,
            "box-background": c["card"], "box-border": t(0.15),
            "preview-background": c["view"], "preview_overlay-background": mix(bg, "#000000", 0.5),
            "tooltip-background": c["pop"], "tooltip-border": t(0.15), "tooltip-text": fg,
            "popup-background": c["pop"], "popup-border": t(0.15),
            "play_mode_tint": mix(acc, bg, 0.6) + "ff",
        }
        lines = ["/* " + MARK + ": the style's colours for Unity's editor. Removed when Adapt Applications is off. */",
                 ":root {"] + ["    --unity-colors-%s: %s;" % (k, x) for k, x in v.items()] + ["}", ""]
        # (what the editor still draws with its IMGUI styles, which the
        # variables do not reach: each style is a class, its name's spaces
        # as dashes, as the themes in Unity's "Editor skinning" threads do)
        border = t(0.15)
        def rule(names, colour, edge=None):
            e = edge or colour
            lines.extend([", ".join("." + n for n in names) + " {",
                          "    background-image: none;", "    background-color: %s;" % colour,
                          "    border-top-color: %s;" % e, "    border-bottom-color: %s;" % e,
                          "    border-left-color: %s;" % e, "    border-right-color: %s;" % e, "}", ""])
        # (window backgrounds: the Project window's icon area and folder
        # tree, the hierarchy, docked areas, previews, lists)
        rule(["dockArea", "hostview", "TabWindowBackground", "ProjectBrowserIconAreaBg", "ProjectBrowserTreeBg",
              "ScrollViewAlt", "PreBackground", "OL-EntryBackEven", "CN-EntryBackEven", "OL-box", "OL-Box",
              "RL-Background", "ObjectPickerBackground", "ScriptText", "GameViewBackground"], bg, border)
        # (the hierarchy's and the console's other rows: a shade, like libadwaita's striped lists)
        rule(["OL-EntryBackOdd", "CN-EntryBackOdd"], t(0.03), t(0.03))
        # (Unity 6's hierarchy is a UI Toolkit list: its other rows are
        # .unity-collection-view__item--alternative-background, which keeps
        # its own grey over the variable; set here, then the selected and
        # hovered rows over it again, which that rule would otherwise hide)
        lines += [".unity-collection-view__item--alternative-background {",
                  "    background-color: %s;" % t(0.03), "}", "",
                  ".unity-collection-view__item--alternative-background:hover {",
                  "    background-color: %s;" % t(0.08), "}", "",
                  ".unity-collection-view__item--alternative-background.unity-collection-view__item--selected {",
                  "    background-color: var(--unity-colors-highlight-background);", "}", ""]
        # (bars: toolbars, the Project window's top and bottom bars, the
        # scene's, the inspector's titles and footers, list headers)
        rule(["AppToolbar", "Toolbar", "PreToolbar", "ProjectBrowserTopBarBg", "ProjectBrowserBottomBarBg",
              "SceneTopBarBg", "IN-BigTitle", "IN-Footer", "RL-Header", "RL-Footer", "dragtabdropwindow",
              "StatusBar"], c["head"], border)
        lines += [".ProjectBrowserGridLabel, .ProjectBrowserHeaderBgTop, .OL-Label, .CN-EntryInfo, .CN-EntryWarn, .CN-EntryError {",
                  "    color: %s;" % fg, "}", ""]
        return "\n".join(lines)

    def apply(self, p, state):
        kept = state.setdefault("unity", {})
        if "skin" in kept:                      # (the state from before the Flatpak's prefs were known)
            kept.setdefault("skins", {})[self.PREFS] = kept.pop("skin")
        skins = kept.setdefault("skins", {})
        for f in self.prefs():                  # (Unity writes them on its first run: next time)
            text = read(f) or ""
            v = "1" if p["dark"] else "0"
            line = '<pref name="UserSkin" type="int">%s</pref>' % v
            m = re.search(r'<pref name="UserSkin" type="int">(\d+)</pref>', text)
            if m:
                skins.setdefault(f, m.group(1))
                text = text[:m.start()] + line + text[m.end():]
            elif "</unity_prefs>" in text:
                skins.setdefault(f, None)
                text = text.replace("</unity_prefs>", "\t" + line + "\n</unity_prefs>", 1)
            else:
                continue
            write(f, text)
        css = self.sheet(p)
        done = kept.setdefault("projects", [])
        for d in self.projects():
            f = os.path.join(d, self.SHEET)
            if os.path.isfile(f) and MARK not in (read(f) or ""):
                continue                        # (a sheet of the user's own there: left alone)
            os.makedirs(os.path.dirname(f), exist_ok=True)
            if read(f) != css:
                write(f, css)
            cs = os.path.join(d, self.SCRIPT)
            if (not os.path.isfile(cs) or MARK in (read(cs) or "")) and read(cs) != self.CS:
                write(cs, self.CS)
            if d not in done:
                done.append(d)

    def revert(self, state):
        kept = state.pop("unity", {})
        for d in kept.get("projects", []):
            cs = os.path.join(d, self.SCRIPT)
            if MARK in (read(cs) or ""):
                remove(cs)
                remove(cs + ".meta")
            f = os.path.join(d, self.SHEET)
            if MARK in (read(f) or ""):
                remove(f)
                remove(f + ".meta")
                # (the folders Flamingo made, with the .meta files Unity gave them, if nothing else is in them)
                sub = os.path.dirname(f)
                stop = os.path.join(d, "Assets")
                while sub != stop:
                    left = [n for n in os.listdir(sub)] if os.path.isdir(sub) else []
                    if left:
                        break
                    try:
                        os.rmdir(sub)
                    except OSError:
                        break
                    remove(sub + ".meta")
                    sub = os.path.dirname(sub)
        skins = kept.get("skins", {})
        if "skin" in kept:
            skins[self.PREFS] = kept["skin"]
        for f, old in skins.items():
            text = read(f)
            if text is None:
                continue
            if old is None:
                text = re.sub(r'\s*<pref name="UserSkin" type="int">\d+</pref>', "", text)
            else:
                text = re.sub(r'<pref name="UserSkin" type="int">\d+</pref>', '<pref name="UserSkin" type="int">%s</pref>' % old, text)
            write(f, text)


class VSCode(App):
    # VS Code and VSCodium: their default theme (Dark or Light Modern) with
    # the style's colours over it (settings.json workbench.colorCustomizations)
    id, name = "vscode", "VS Code / VSCodium"
    SETTINGS = [os.path.join(CONF, n, "User", "settings.json") for n in ("Code", "VSCodium", "Code - OSS", "Cursor")] + [
        os.path.join(HOME, ".var", "app", a, "config", n, "User", "settings.json")
        for a, n in (("com.visualstudio.code", "Code"), ("com.vscodium.codium", "VSCodium"))]

    def files(self):
        return [f for f in self.SETTINGS if os.path.isdir(os.path.dirname(f))]

    def installed(self):
        return bool(self.files()) or any(has(c) for c in ("code", "codium", "code-oss", "vscodium"))

    def colors(self, p):
        c = adw_roles(p)
        n, b = ansi(p)
        bg, fg, acc, afg = c["bg"], c["fg"], c["accent"], c["accent_fg"]
        v = {"foreground": fg, "focusBorder": acc, "textLink.foreground": acc, "textLink.activeForeground": acc,
             "editor.background": c["view"], "editor.foreground": fg, "editorGutter.background": c["view"],
             "editorLineNumber.foreground": c["muted"], "editorLineNumber.activeForeground": fg,
             "editor.selectionBackground": mix(c["view"], acc, 0.35), "editor.lineHighlightBackground": mix(c["view"], fg, 0.05),
             "editorCursor.foreground": acc, "editorWidget.background": c["pop"], "editorGroupHeader.tabsBackground": c["head"],
             "editorGroup.border": c["border"], "tab.activeBackground": c["view"], "tab.inactiveBackground": c["head"],
             "tab.activeForeground": fg, "tab.inactiveForeground": c["muted"], "tab.border": c["head"], "tab.activeBorderTop": acc,
             "sideBar.background": c["side"], "sideBar.foreground": fg, "sideBar.border": c["border"],
             "sideBarSectionHeader.background": c["side"], "activityBar.background": c["side"], "activityBar.foreground": fg,
             "activityBar.inactiveForeground": c["muted"], "activityBar.activeBorder": acc, "activityBarBadge.background": acc,
             "activityBarBadge.foreground": afg, "titleBar.activeBackground": c["head"], "titleBar.activeForeground": fg,
             "titleBar.inactiveBackground": bg, "titleBar.inactiveForeground": c["muted"], "statusBar.background": c["head"],
             "statusBar.foreground": fg, "statusBar.border": c["border"], "statusBar.noFolderBackground": c["head"],
             "panel.background": c["view"], "panel.border": c["border"], "panelTitle.activeBorder": acc,
             "terminal.background": c["view"], "terminal.foreground": fg, "button.background": acc, "button.foreground": afg,
             "button.hoverBackground": mix(acc, fg, 0.12), "badge.background": acc, "badge.foreground": afg,
             "progressBar.background": acc, "input.background": mix(c["view"], fg, 0.06), "input.foreground": fg,
             "input.border": c["border"], "dropdown.background": c["pop"], "dropdown.foreground": fg,
             "menu.background": c["pop"], "menu.foreground": fg, "menu.selectionBackground": acc, "menu.selectionForeground": afg,
             "quickInput.background": c["pop"], "list.activeSelectionBackground": mix(c["side"], acc, 0.3),
             "list.activeSelectionForeground": fg, "list.inactiveSelectionBackground": mix(c["side"], fg, 0.08),
             "list.hoverBackground": mix(c["side"], fg, 0.05), "list.highlightForeground": acc,
             "scrollbarSlider.background": mix(bg, fg, 0.2) + "80", "widget.border": c["border"]}
        names = ["Black", "Red", "Green", "Yellow", "Blue", "Magenta", "Cyan", "White"]
        for i, nm in enumerate(names):
            v["terminal.ansi" + nm] = n[i]
            v["terminal.ansiBright" + nm] = b[i]
        return v

    def apply(self, p, state):
        kept = state.setdefault("vscode", {})
        cc = json.dumps(self.colors(p), indent=4).replace("\n", "\n  ")
        theme = json.dumps("Default Dark Modern" if p["dark"] else "Default Light Modern")
        for f in self.files():
            text = read(f) or ""
            if text.strip() and not text.lstrip().startswith("{"):
                continue
            old = kept.setdefault(f, {})
            for k, v in (("workbench.colorCustomizations", cc), ("workbench.colorTheme", theme)):
                if k not in old:
                    old[k] = jsonc_get(text, k)
                text = jsonc_set(text, k, v)
            write(f, text)

    def revert(self, state):
        for f, old in state.pop("vscode", {}).items():
            text = read(f)
            if text is None:
                continue
            for k, v in old.items():
                text = jsonc_set(text, k, v)
            write(f, text)


class Audacity4(App):
    # Audacity 4 (MuseScore's framework): its own theme's colours, kept by
    # QSettings in ~/.config/Audacity/Audacity4.conf or .ini ([ui] application\themes,
    # the modified themes as JSON; application\currentThemeCode)
    id, name = "audacity4", "Audacity 4"
    # (.conf or .ini: the Flatpak's, 4.0.2, writes Audacity4.ini)
    CONFS = [os.path.join(d, "Audacity", n + e) for d in (CONF, os.path.join(HOME, ".var", "app", "org.audacityteam.Audacity", "config"))
             for n in ("Audacity4", "Audacity4Development") for e in (".conf", ".ini")]

    def files(self):
        return [f for f in self.CONFS if os.path.isfile(f)]

    def installed(self):
        return bool(self.files())

    @staticmethod
    def qstring(s):
        return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'

    def apply(self, p, state):
        c = adw_roles(p)
        bg, fg = c["bg"], c["fg"]
        code = "dark" if c["dark"] else "light"
        theme = {"codeKey": code, "title": "Dark" if c["dark"] else "Light",
                 "backgroundPrimaryColor": bg, "backgroundSecondaryColor": c["head"],
                 "backgroundTertiaryColor": mix(bg, fg, 0.1), "backgroundQuarternaryColor": mix(bg, fg, 0.16),
                 "popupBackgroundColor": c["pop"], "projectTabColor": c["view"], "textFieldColor": mix(c["view"], fg, 0.06),
                 "accentColor": c["accent"], "strokeColor": mix(bg, fg, 0.25), "strokeSecondaryColor": mix(bg, fg, 0.35),
                 "buttonColor": mix(bg, fg, 0.15), "fontPrimaryColor": fg, "fontSecondaryColor": c["muted"],
                 "linkColor": c["accent"], "focusColor": c["accent"]}
        value = self.qstring(json.dumps([theme], separators=(",", ":")))
        kept = state.setdefault("audacity4", {})
        for f in self.files():
            old = kept.setdefault(f, {})
            for k, v in (("application\\themes", value), ("application\\currentThemeCode", code),
                         ("application\\followSystemTheme", "false")):
                was = ini_set(f, "ui", k, v)
                if k not in old:
                    old[k] = was

    def revert(self, state):
        for f, old in state.pop("audacity4", {}).items():
            for k, v in old.items():
                ini_set(f, "ui", k, v)


class Tenacity(App):
    # Tenacity 1.3 (Audacity's themes): its Custom theme is a picture of every
    # image and colour it draws, Theme/ImageCache.png in its data folder
    # (~/.config/tenacity: FileNames::ThemeCachePng). Made here from its
    # Audacium Dark Blue or Light Blue (tools/data/tenacity, Tenacity 1.3.5's
    # own, by the style's lightness), recoloured pixel by pixel: its greys
    # from its background to its text become the style's, its blue (the
    # selection, the waveform) the accent; its red (recording, the cursor),
    # the frames (orange) and the unused cells (magenta) stay. Chosen in
    # tenacity.cfg [GUI] Theme=custom. Tenacity 1.4's theme packages are not
    # this: not done.
    id, name, cmd = "tenacity", "Tenacity", "tenacity"
    ROOTS = [os.path.join(CONF, "tenacity"),
             os.path.join(HOME, ".var", "app", "org.tenacityaudio.Tenacity", "config", "tenacity")]
    BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "tenacity")

    def installed(self):
        return any(os.path.isfile(os.path.join(r, "tenacity.cfg")) for r in self.ROOTS) or has("tenacity", "org.tenacityaudio.Tenacity")

    def picture(self, p):
        import colorsys
        import io
        from PIL import Image
        dark = p["dark"]
        im = Image.open(os.path.join(self.BASE, "ImageCache-%s.png" % ("dark" if dark else "light"))).convert("RGBA")
        c = adw_roles(p)
        bg, fg = c["bg"], c["fg"]
        # (the base's own background and text greys: its most used dark (or
        # light) grey among the colour cells at the bottom, and white (black))
        cells = im.crop((0, im.height - 40, im.width, im.height)).getcolors(1 << 16) or []
        greys = [(n, col) for n, col in cells if col[3] > 200 and max(col[:3]) - min(col[:3]) < 12 and col[:3] != (1, 1, 1)]
        def lum(col):
            return (0.2126 * col[0] + 0.7152 * col[1] + 0.0722 * col[2]) / 255
        pool = [g for g in greys if (lum(g[1]) < 0.3) == dark and 0.03 < lum(g[1]) < 0.97]
        lo = lum(max(pool)[1]) if pool else (0.12 if dark else 0.92)
        hi = 1.0 if dark else 0.0
        far = "#000000" if dark else "#ffffff"
        ah, al, as_ = colorsys.rgb_to_hls(*(v / 255 for v in rgb(p["accent"])))
        keep = {(242, 176, 39), (255, 0, 255), (1, 1, 1), (0, 0, 0)}
        seen = {}

        def f(px):
            col = px[:3]
            if px[3] == 0 or col in keep:
                return px
            r = seen.get(col)
            if r is None:
                h, l, s_ = colorsys.rgb_to_hls(*(v / 255 for v in col))
                if max(col) - min(col) < 20:
                    t = (lum(col) - lo) / (hi - lo)
                    r = rgb(mix(bg, fg, min(1, t)) if t >= 0 else mix(bg, far, min(1, -t) * 0.6))
                elif 0.5 < h < 0.72 and s_ > 0.25:
                    # (the blue: the accent, as much lighter or darker)
                    k = colorsys.hls_to_rgb(ah, max(0, min(1, al + (l - 0.5))), as_)
                    r = tuple(round(v * 255) for v in k)
                else:
                    r = col
                seen[col] = r
            return tuple(r) + (px[3],)
        flat = getattr(im, "get_flattened_data", None) or im.getdata
        im.putdata([f(px) for px in flat()])
        buf = io.BytesIO()
        im.save(buf, "PNG")
        return buf.getvalue()

    def apply(self, p, state):
        kept = state.setdefault("tenacity", {})
        data = None
        for r in self.ROOTS:
            cfg = os.path.join(r, "tenacity.cfg")
            if not os.path.isfile(cfg):
                continue
            if data is None:
                data = self.picture(p)
            out = os.path.join(r, "Theme", "ImageCache.png")
            if r + "#png" not in kept:
                kept[r + "#png"] = os.path.isfile(out) and not os.path.isfile(out + ".flamingo")
                if kept[r + "#png"]:
                    shutil.copyfile(out, out + ".before-flamingo")
            os.makedirs(os.path.dirname(out), exist_ok=True)
            with open(out, "wb") as fh:
                fh.write(data)
            write(out + ".flamingo", MARK + "\n")
            was = ini_set(cfg, "GUI", "Theme", "custom")
            kept.setdefault(cfg, was)

    def revert(self, state):
        kept = state.pop("tenacity", {})
        for k, was in kept.items():
            if k.endswith("#png"):
                out = os.path.join(k[:-4], "Theme", "ImageCache.png")
                remove(out + ".flamingo")
                if was and os.path.isfile(out + ".before-flamingo"):
                    shutil.copyfile(out + ".before-flamingo", out)
                    remove(out + ".before-flamingo")
                else:
                    remove(out)
            else:
                ini_set(k, "GUI", "Theme", was)


class Discord(App):
    # Midnight (refact0r's, version 2: the one MoriitoDev's releases follow)
    # in the style's colours, its options as in the owner's own flavour of
    # it (catppuccin mocha, with the window controls, the DMs icon and its
    # background left to Discord). Discord loads a theme only through a
    # client mod, so it goes to each one there is (Vesktop, Vencord,
    # Equicord, Equibop, BetterDiscord), and to Sunbird for Discord Phoenix
    # (Discord's native client), with Midnight's own port to it
    id, name = "discord", "Discord"
    CREDIT = "Midnight Discord Theme by refact0r"
    REPO = "https://github.com/refact0r/midnight-discord"
    BUILD = "https://refact0r.github.io/midnight-discord/build/midnight.css"
    FILE = "flamingo-midnight.theme.css"
    VENCORDS = [os.path.join(CONF, n) for n in ("vesktop", "Vencord", "Equicord", "equibop")] + [
        os.path.join(HOME, ".var", "app", "dev.vencord.Vesktop", "config", "vesktop")]
    BD = os.path.join(CONF, "BetterDiscord")
    # Sunbird's folder (its loader: $XDG_DATA_HOME/discord-phoenix/sunbird,
    # or LIBDISCORD_DATA_DIR/sunbird); themes in themes/, the one shown in
    # themes.json's "active"
    SUNBIRD = os.path.join(os.environ.get("LIBDISCORD_DATA_DIR") or os.path.join(DATA, "discord-phoenix"), "sunbird")
    # (the Phoenix port's own default colours, which its rules also use
    # written out: Midnight's red, green and yellow, lightest first, and
    # its accent)
    PHOENIX_HUES = {"red": ["#ec8dab", "#da7d9b", "#ca6e8c", "#b95f7d", "#a8506f"],
                    "green": ["#5bc4a3", "#4ab494", None, "#37a585", None],
                    "yellow": ["#d9bb66", "#c9ab56", None, "#b99b46", None],
                    "accent": ["#58bed5", "#46aec5", "#339eb5", "#1b8fa5", "#008096"]}
    # (the theme's options, as the owner's flavour has them)
    OPTIONS = [("--font", "'figtree'"), ("--code-font", "''"), ("--gap", "12px"), ("--divider-thickness", "4px"),
               ("--border-thickness", "1px"), ("--animations", "on"), ("--list-item-transition", "0.2s ease"),
               ("--dms-icon-svg-transition", "0.4s ease"), ("--border-hover-transition", "0.2s ease"),
               ("--top-bar-height", "var(--gap)"), ("--top-bar-button-position", "titlebar"),
               ("--top-bar-title-position", "off"), ("--subtle-top-bar-title", "off"),
               ("--custom-window-controls", "off"), ("--window-control-size", "14px"), ("--custom-dms-icon", "off"),
               ("--custom-dms-background", "off"), ("--background-image", "off"), ("--transparency-tweaks", "off"),
               ("--remove-bg-layer", "off"), ("--panel-blur", "off"), ("--blur-amount", "12px"),
               ("--bg-floating", "var(--bg-3)"), ("--custom-chatbar", "off"), ("--chatbar-height", "47px"),
               ("--small-user-panel", "on")]

    def installed(self):
        return any(has(c) for c in ("discord", "vesktop", "equibop", "discord-canary", "discord-ptb")) \
            or has("discord", "com.discordapp.Discord") or has("vesktop", "dev.vencord.Vesktop") \
            or any(os.path.isdir(d) for d in self.VENCORDS + [self.BD, self.SUNBIRD])

    @staticmethod
    def ramp(c, light):
        """Midnight's five shades of a colour: 1 a step lighter (darker on a
        light style, where it is text), 2 and 3 the colour, 4 and 5 a step
        and two darker; a step is 5 % of lightness, as its flavours have it."""
        import colorsys
        r, g, b = (v / 255 for v in rgb(c))
        h, l, s_ = colorsys.rgb_to_hls(r, g, b)

        def at(dl):
            return hexc(tuple(v * 255 for v in colorsys.hls_to_rgb(h, max(0, min(1, l + dl)), s_)))
        return [at(-0.05 if light else 0.05), c, c, at(-0.05), at(-0.1)]

    def colors(self, p):
        # (catppuccin's layers are even steps from base to text, and
        # Midnight's mocha flavour names them: bg-2 surface0 at 11 %, bg-1
        # surface1 at 22 %, text-5 surface2 at 33 %, text-4 overlay1 at 55 %,
        # text-3 subtext1 at 89 %; bg-3 mantle, base 20 % to black)
        bg, fg, dark = p["bg"], p["fg"], p["dark"]
        light = not dark
        grey = mix(bg, fg, 0.55)
        v = [("--colors", "on"),
             ("--text-0", p["accent_fg"]), ("--text-1", mix(fg, "#ffffff" if dark else "#000000", 0.6)),
             ("--text-2", fg), ("--text-3", mix(bg, fg, 0.89)), ("--text-4", grey), ("--text-5", mix(bg, fg, 0.33)),
             ("--bg-1", mix(bg, fg, 0.22)), ("--bg-2", mix(bg, fg, 0.11)),
             ("--bg-3", mix(bg, "#000000", 0.2) if dark else mix(bg, fg, 0.05)), ("--bg-4", bg),
             ("--hover", grey + "1a"), ("--active", grey + "33"), ("--active-2", grey + "4d"),
             ("--message-hover", "#0000001a" if dark else "var(--hover)")]
        # (the accent is Midnight's purple, as the owner's flavour has it:
        # its lavender in place of mauve, and the accents named after it)
        v += [("--accent-%d" % i, "var(--purple-%d)" % i) for i in range(1, 6)]
        v += [("--accent-new", "var(--accent-2)"),
              ("--mention", "linear-gradient(to right, color-mix(in hsl, var(--accent-2), transparent 90%) 40%, transparent)"),
              ("--mention-hover", "linear-gradient(to right, color-mix(in hsl, var(--accent-2), transparent 95%) 40%, transparent)"),
              ("--reply", "linear-gradient(to right, color-mix(in hsl, var(--text-3), transparent 90%) 40%, transparent)"),
              ("--reply-hover", "linear-gradient(to right, color-mix(in hsl, var(--text-3), transparent 95%) 40%, transparent)"),
              ("--online", "var(--green-2)"), ("--dnd", "var(--red-2)"), ("--idle", "var(--yellow-2)"),
              ("--streaming", "var(--purple-2)"), ("--offline", "var(--text-4)"),
              ("--border-light", "var(--hover)"), ("--border", "var(--active)"), ("--border-hover", "var(--active)"),
              ("--button-border", "#ffffff1a" if dark else "#0000001a")]
        for hue in ("red", "green", "blue", "yellow", "purple"):
            for i, x in enumerate(self.ramp(p["accent"] if hue == "purple" else pick(p, hue), light)):
                v.append(("--%s-%d" % (hue, i + 1), x))
        return v

    def css(self, p, src):
        base = read(os.path.join(src, "build", "midnight.css")) if src else None
        head = ("/**\n * @name Flamingo Midnight\n * @description Midnight in Flamingo's colours: written again when "
                "the style changes (%s)\n * @author refact0r, Flamingo\n * @version 2.0.0\n"
                " * @source https://github.com/refact0r/midnight-discord\n*/\n\n" % MARK)
        # (Midnight's own CSS from Flamingo's copy, else from its site as
        # its flavours import it; its one @import, a font, stays first)
        body = base if base else "@import url('%s');\n" % self.BUILD
        opts = "\nbody {\n" + "".join("    %s: %s;\n" % kv for kv in self.OPTIONS) + "    font-weight: 400;\n}\n"
        cols = "\n:root {\n" + "".join("    %s: %s;\n" % kv for kv in self.colors(p)) + "}\n"
        return head + body + opts + cols

    def phoenix_css(self, p, src):
        """Midnight's Sunbird port with the style's colours as its
        parameters' defaults (Sunbird reads them from the header), and its
        written-out hues swapped for the style's. None without the port."""
        import re
        base = read(os.path.join(src, "phoenix", "midnight.theme.css")) if src else None
        if not base or "*/" not in base:
            return None
        head, body = base.split("*/", 1)
        light = not p["dark"]
        c = dict(self.colors(p))
        ramps = {h: self.ramp(p["accent"] if h == "accent" else pick(p, h), light) for h in self.PHOENIX_HUES}
        n = lambda x: hexc(rgb(x))
        params = {"bg_%d" % i: c["--bg-%d" % i] for i in range(1, 5)}
        params.update({"text_%d" % i: c["--text-%d" % i] for i in range(1, 6)})
        params["border"] = mix(p["bg"], p["fg"], 0.55)
        params.update({"accent_%d" % (i + 1): x for i, x in enumerate(ramps["accent"])})

        def param(m):
            v = params.get(m.group(2))
            return m.group(1) + (n(v) if v else m.group(3)) + m.group(4)
        head = re.sub(r"(@param (\w+) color )(#[0-9a-fA-F]{6})(\b)", param, head)
        head = re.sub(r"@name .*", "@name Flamingo Midnight", head, count=1)
        head = re.sub(r"@description .*", "@description Midnight in Flamingo's colours: written again when the "
                      "style changes (%s)" % MARK, head, count=1)
        head = re.sub(r"@author .*", "@author refact0r, Flamingo", head, count=1)
        head = re.sub(r"@mode \w+", "@mode " + ("light" if light else "dark"), head, count=1)
        swap = {old: n(new) for hue, olds in self.PHOENIX_HUES.items() for old, new in zip(olds, ramps[hue]) if old}
        body = re.sub(r"#[0-9a-fA-F]{6}", lambda m: swap.get(m.group(0).lower(), m.group(0)), body)
        return head + "*/" + body

    def apply_phoenix(self, p, src, kept):
        if not os.path.isdir(self.SUNBIRD):
            return
        # (a copy of Midnight from before its port came is fetched again)
        if not (src and os.path.isfile(os.path.join(src, "phoenix", "midnight.theme.css"))):
            src = theme_source("midnight-discord", self.REPO, check="phoenix/midnight.theme.css") or src
        css = self.phoenix_css(p, src)
        if not css:
            return
        themes = os.path.join(self.SUNBIRD, "themes")
        write(os.path.join(themes, self.FILE), css)
        # (Figtree, which the port loads from themes/fonts; files there
        # already are left as they are)
        fonts = os.path.join(src, "phoenix", "fonts")
        for f in sorted(os.listdir(fonts)) if os.path.isdir(fonts) else []:
            to = os.path.join(themes, "fonts", f)
            if f.endswith(".ttf") and not os.path.exists(to):
                os.makedirs(os.path.dirname(to), exist_ok=True)
                shutil.copyfile(os.path.join(fonts, f), to)
                kept.setdefault("fonts", []).append(to)
        # (shown once the desktop-themes plugin is on; a theme picked
        # before comes back on revert)
        tf = os.path.join(self.SUNBIRD, "themes.json")
        s = json_load(tf)
        s = s if isinstance(s, dict) else {}
        if s.get("active") != self.FILE:
            kept["sunbird_was"] = s.get("active")
            s["active"] = self.FILE
            json_save(tf, s)

    def apply(self, p, state):
        src = theme_source("midnight-discord", self.REPO, check="build/midnight.css")
        css = self.css(p, src)
        kept = state.setdefault("discord", {"enabled": []})
        self.apply_phoenix(p, src, kept)
        for d in self.VENCORDS:
            if not os.path.isdir(d):
                continue
            write(os.path.join(d, "themes", self.FILE), css)
            sf = os.path.join(d, "settings", "settings.json")
            s = json_load(sf)
            if isinstance(s, dict):
                on = s.setdefault("enabledThemes", [])
                if self.FILE not in on:
                    on.append(self.FILE)
                    json_save(sf, s)
                    kept["enabled"].append(sf)
        if os.path.isdir(self.BD):
            write(os.path.join(self.BD, "themes", self.FILE), css)
            for tf in glob_all(os.path.join(self.BD, "data", "*", "themes.json")):
                s = json_load(tf) or {}
                if s.get("Flamingo Midnight") is not True:
                    s["Flamingo Midnight"] = True
                    json_save(tf, s)
                    kept["enabled"].append(tf)

    def revert(self, state):
        kept = state.pop("discord", {})
        for f in kept.get("enabled", []):
            s = json_load(f)
            if isinstance(s, dict):
                if isinstance(s.get("enabledThemes"), list) and self.FILE in s["enabledThemes"]:
                    s["enabledThemes"].remove(self.FILE)
                s.pop("Flamingo Midnight", None)
                json_save(f, s)
        for d in self.VENCORDS + [self.BD]:
            remove(os.path.join(d, "themes", self.FILE))
        tf = os.path.join(self.SUNBIRD, "themes.json")
        s = json_load(tf)
        if isinstance(s, dict) and s.get("active") == self.FILE:
            if kept.get("sunbird_was"):
                s["active"] = kept["sunbird_was"]
            else:
                s.pop("active", None)
            json_save(tf, s)
        remove(os.path.join(self.SUNBIRD, "themes", self.FILE))
        for f in kept.get("fonts", []):
            remove(f)


def glob_all(pattern):
    import glob
    return sorted(glob.glob(pattern))


class Steam(App):
    # Adwaita for Steam: its installer patches Steam's own files, with a
    # colour theme of the style's (written into Flamingo's copy of it),
    # light or dark and the accent; again only when the colours changed, or
    # when Steam's files no longer have it (an update of Steam puts its own
    # back: `mend`, every hour from logic/adaptapps.luau)
    id, name, cmd = "steam", "Steam", "steam"
    CREDIT = "Adwaita for Steam by tkashkin"
    REPO = "https://github.com/tkashkin/adwaita-for-steam"
    TARGETS = [("default", os.path.join(DATA, "Steam")),
               ("flatpak", os.path.join(HOME, ".var", "app", "com.valvesoftware.Steam", ".local", "share", "Steam"))]

    # Steam's interface is built in another way since December 2026: no
    # css/library.css, gamerecording.css and gamenotes.css, which 4.5
    # patches, but files named by their contents. 5.0 patches index.html
    # instead; it was the `beta` branch (app-themes/adwaita-for-steam-5)
    # until the main branch took it (2026-12-18, `beta` deleted). The main
    # branch's copy is brought up to date here (a shallow clone: fetched and
    # reset, which a pull of it could not do), and the old one let go
    NEW = os.path.join("scripts", "installer", "utils", "patcher.py")      # (5.0's)
    MAIN = os.path.join(THEMES, "adwaita-for-steam")
    OLD5 = os.path.join(THEMES, "adwaita-for-steam-5")

    # Flamingo's own additions, loaded after the theme (its --custom-css):
    # a game's page keeps the game's icon beside its name. Steam first draws
    # the icon there, then covers it with the library's portrait art (the
    # grid image, Adwaita for Steam's 64 px square: a poster cut to a
    # square); that box hidden, the icon under it stays (the owner's
    # choice, 2026-12-18; the art still shows in the library's grid)
    CUSTOM = (
        "/* %s: a game's page keeps its icon (the grid image over it hidden) */\n"
        "body.DesktopUI div.l7lg4qCRHE8-\n{\n    display: none !important;\n}\n" % MARK)

    def dirs(self, targets):
        return [d for t, d in self.TARGETS if t in targets]

    def rebuilt(self, d):
        return not os.path.isfile(os.path.join(d, "steamui", "css", "library.css"))

    def source(self, dirs):
        src = theme_source("adwaita-for-steam", self.REPO, check="install.py")
        # (an older copy, from before the main branch had 5.0, for a Steam
        # that needs it: brought up to date now, not at the week's end)
        if src and not os.path.isfile(os.path.join(src, self.NEW)) and any(self.rebuilt(d) for d in dirs):
            self.refresh(src)
            if not os.path.isfile(os.path.join(src, self.NEW)):
                return None
        if src and os.path.isfile(os.path.join(src, self.NEW)) and os.path.isdir(self.OLD5):
            shutil.rmtree(self.OLD5, ignore_errors=True)
        return src

    def refresh(self, d):
        """The copy at the main branch's newest commit (its untracked files,
        our colour theme among them, stay): True if it changed."""
        was = theme_version(d)
        q = {"timeout": 120, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL,
             "env": dict(os.environ, GIT_TERMINAL_PROMPT="0")}
        try:
            if subprocess.run(["git", "-C", d, "fetch", "--depth", "1", "-q", "origin", "HEAD"], **q).returncode == 0:
                subprocess.run(["git", "-C", d, "reset", "--hard", "-q", "FETCH_HEAD"], **q)
        except Exception:
            pass
        return theme_version(d) != was

    def patched(self, d):
        """Steam's files in that folder have the theme."""
        ui = os.path.join(d, "steamui")
        return ("/adwaita/js/shared.js" in (read(os.path.join(ui, "index.html")) or "")
                or (read(os.path.join(ui, "css", "library.css")) or "").startswith("/* Adwaita-for-Steam */"))

    def lost(self, state):
        """It was applied, and an update of Steam (a minute ago or more: not
        one under way) has taken it out."""
        for d in self.dirs(state.get("steam", {}).get("targets") or []):
            page = os.path.join(d, "steamui", "index.html")
            try:
                if not self.patched(d) and time.time() - os.path.getmtime(page) > 60:
                    return True
            except OSError:
                pass
        return False

    def update(self, state):
        """The theme brought up to date once a week: True if it changed."""
        d, kept = self.MAIN, state.setdefault("steam", {})
        if not os.path.isdir(os.path.join(d, ".git")) or time.time() - kept.get("pulled", 0) < 7 * 86400:
            return False
        kept["pulled"] = time.time()
        return self.refresh(d)

    def installed(self):
        return has("steam", "com.valvesoftware.Steam") or any(os.path.isdir(d) for _, d in self.TARGETS)

    def targets(self):
        return [t for t, d in self.TARGETS if os.path.isdir(os.path.join(d, "steamui"))]

    def theme(self, p):
        c = adw_roles(p)
        bg, fg = c["bg"], c["fg"]
        shade = "rgba(0, 0, 0, %s)" % ("0.36" if c["dark"] else "0.07")
        # (its title bar, the header bar with the window's buttons, in the
        # colour of the windows' title bars: as logic/litewin.luau gives
        # KWin's decoration (tools/plasma-deco.py), the style's sidebar
        # colour, or Adwaita's own title bar's for the default style)
        if p.get("adw"):
            deco, deco_b = ("#2e2e32", "#28282c") if c["dark"] else ("#ebebed", "#f2f2f4")
        else:
            deco = deco_b = c["side"]
        v = [("--adw-color-scheme", "dark" if c["dark"] else "light"),
             ("--adw-accent-bg-light", c["accent"]), ("--adw-accent-bg-dark", c["accent"]),
             ("--adw-destructive-bg-light", c["red"]), ("--adw-destructive-bg-dark", c["red"]),
             ("--adw-success-bg-light", c["green"]), ("--adw-success-bg-dark", c["green"]),
             ("--adw-warning-bg-light", c["yellow"]), ("--adw-warning-bg-dark", c["yellow"]),
             ("--adw-error-bg-light", c["red"]), ("--adw-error-bg-dark", c["red"]),
             ("--adw-destructive-fg", ink(c["red"])), ("--adw-success-fg", ink(c["green"])),
             ("--adw-warning-fg", ink(c["yellow"])), ("--adw-error-fg", ink(c["red"])),
             ("--adw-window-bg", bg), ("--adw-window-fg", fg), ("--adw-view-bg", c["view"]), ("--adw-view-fg", fg),
             ("--adw-headerbar-bg", deco), ("--adw-headerbar-fg", fg), ("--adw-headerbar-backdrop", deco_b),
             ("--adw-headerbar-border", fg), ("--adw-headerbar-shade", shade), ("--adw-headerbar-darker-shade", shade),
             ("--adw-sidebar-bg", c["side"]), ("--adw-sidebar-fg", fg), ("--adw-sidebar-backdrop", bg), ("--adw-sidebar-shade", shade),
             ("--adw-secondary-sidebar-bg", mix(c["side"], bg, 0.5)), ("--adw-secondary-sidebar-fg", fg),
             ("--adw-secondary-sidebar-backdrop", bg), ("--adw-secondary-sidebar-border", shade),
             ("--adw-secondary-sidebar-shade", shade), ("--adw-card-bg", c["card"]), ("--adw-card-fg", fg),
             ("--adw-card-shade", shade), ("--adw-dialog-bg", c["pop"]), ("--adw-dialog-fg", fg),
             ("--adw-popover-bg", c["pop"]), ("--adw-popover-fg", fg), ("--adw-popover-shade", shade),
             ("--adw-thumbnail-bg", c["pop"]), ("--adw-thumbnail-fg", fg), ("--adw-shade", shade),
             ("--adw-banner", c["muted"]), ("--adw-user-offline", c["muted"]), ("--adw-user-online", c["blue"]),
             ("--adw-user-ingame", c["green"])]
        return "/* %s: the style's colours */\n:root\n{\n" % MARK + "".join("    %s: %s !important;\n" % kv for kv in v) + "}\n"

    # Big Picture mode, where Decky Loader's CSS Loader is installed: a theme
    # of its own (~/homebrew/themes/Flamingo: theme.json and shared.css, as
    # docs.deckthemes.com describes them), the gamepad UI's colour variables
    # (--gpSystem*Grey, --gpColor-*) in the style's colours. CSS Loader lists
    # it; it is turned on there, once
    DECKY = os.path.join(HOME, "homebrew")
    DECKY_THEME = os.path.join(HOME, "homebrew", "themes", "Flamingo")

    def decky_css(self, p):
        c = adw_roles(p)
        bg, fg, acc = c["bg"], c["fg"], c["accent"]
        # (darkest to lightest, as Steam's own greys go, from the style's window
        # colour: darker under it, its text's colour over it)
        v = [("--gpSystemDarkestGrey", mix(bg, "#000000", 0.35)),
             ("--gpSystemDarkerGrey", mix(bg, "#000000", 0.18)), ("--gpSystemDarkGrey", bg),
             ("--gpSystemGrey", mix(bg, fg, 0.12)),
             ("--gpSystemLightGrey", mix(bg, fg, 0.45)), ("--gpSystemLighterGrey", mix(bg, fg, 0.7)),
             ("--gpSystemLightestGrey", fg),
             ("--gpStoreDarkestGrey", mix(bg, "#000000", 0.35)), ("--gpStoreDarkerGrey", mix(bg, "#000000", 0.18)),
             ("--gpStoreDarkGrey", bg),
             ("--gpStoreGrey", mix(bg, fg, 0.3)), ("--gpStoreLightGrey", mix(bg, fg, 0.6)),
             ("--gpStoreLighterGrey", mix(bg, fg, 0.8)), ("--gpStoreLightestGrey", fg),
             ("--gpColor-Blue", acc), ("--gpColor-BlueHi", mix(acc, "#ffffff", 0.2)),
             ("--gpColor-ChalkyBlue", mix(acc, fg, 0.3)), ("--gpColor-DustyBlue", mix(acc, bg, 0.3)),
             ("--gpColor-Green", c["green"]), ("--gpColor-GreenHi", mix(c["green"], "#ffffff", 0.2)),
             ("--gpColor-Orange", c["orange"]), ("--gpColor-Red", c["red"]), ("--gpColor-RedHi", mix(c["red"], "#ffffff", 0.2)),
             ("--gpColor-Yellow", c["yellow"])]
        return ("/* %s: Steam's Big Picture mode in the style's colours */\n:root {\n" % MARK
                + "".join("  %s: %s !important;\n" % kv for kv in v) + "}\n")

    def decky(self, p, state):
        if not os.path.isdir(os.path.join(self.DECKY, "themes")) and not os.path.isdir(os.path.join(self.DECKY, "plugins")):
            return
        meta = {"name": "Flamingo", "author": "Flamingo", "version": "v1.0", "manifest_version": 9,
                "target": "System-Wide",
                "description": "Big Picture mode in your Flamingo style's colors (Appearance › Adapt Applications)",
                "inject": {"shared.css": ["SP", "QuickAccess", "MainMenu"]}}
        css = self.decky_css(p)
        if read(os.path.join(self.DECKY_THEME, "shared.css")) != css:
            write(os.path.join(self.DECKY_THEME, "theme.json"), json.dumps(meta, indent=2) + "\n")
            write(os.path.join(self.DECKY_THEME, "shared.css"), css)
        state.setdefault("steam", {})["decky"] = True

    def apply(self, p, state):
        self.decky(p, state)
        targets = self.targets()
        dirs = self.dirs(targets)
        src = self.source(dirs) if targets else None
        if not src:
            return
        css = self.theme(p)
        write(os.path.join(src, "adwaita", "colorthemes", "flamingo", "flamingo.css"), css)
        custom = os.path.join(THEMES, "steam-custom.css")
        write(custom, self.CUSTOM)
        import hashlib
        # (GNOME's window buttons, in GNOME's order as the user has it: its
        # "auto" would pick Breeze's under Plasma)
        layout = ""
        try:
            layout = subprocess.run(["gsettings", "get", "org.gnome.desktop.wm.preferences", "button-layout"],
                                    capture_output=True, text=True, timeout=5).stdout.strip().strip("'")
        except Exception:
            pass
        layout = layout if ":" in layout else ":close"
        key = hashlib.sha1((css + self.CUSTOM + theme_version(src) + ",".join(targets) + "|adwaita|" + layout).encode()).hexdigest()
        kept = state.setdefault("steam", {})
        if kept.get("applied") == key and all(self.patched(d) for d in dirs):
            return
        args = [sys.executable, os.path.join(src, "install.py"), "-c", "flamingo", "-s", "dark" if p["dark"] else "light",
                "-a", p["accent"], "--windowcontrols-theme", "adwaita", "--windowcontrols-layout", layout,
                "--custom-css", custom, "-t"] + dirs
        r = subprocess.run(args, cwd=src, capture_output=True, text=True, timeout=300)
        # (it ends with 0 when it could not, too: Steam's files are asked)
        if r.returncode == 0 and all(self.patched(d) for d in dirs):
            kept["applied"] = key
            kept["targets"] = targets
        else:
            print("adapt-apps: steam: %s" % (r.stderr or r.stdout).strip()[-400:], file=sys.stderr)

    def revert(self, state):
        kept = state.pop("steam", {})
        if kept.get("decky") and MARK in (read(os.path.join(self.DECKY_THEME, "shared.css")) or ""):
            for f in ("shared.css", "theme.json"):
                remove(os.path.join(self.DECKY_THEME, f))
            try:
                os.rmdir(self.DECKY_THEME)
            except OSError:
                pass
        dirs = [d for d in self.dirs(kept.get("targets") or []) if self.patched(d)]
        src = self.source(dirs) if dirs else None
        if src:
            subprocess.run([sys.executable, os.path.join(src, "install.py"), "--uninstall", "-t"] + dirs,
                           cwd=src, capture_output=True, timeout=300)


class Heroic(App):
    # Heroic Games Launcher: a theme of its own (a CSS file in its custom
    # themes folder, chosen in its store), every one of its colours set
    id, name, cmd = "heroic", "Heroic Games Launcher", "heroic"
    ROOTS = [os.path.join(CONF, "heroic"), os.path.join(HOME, ".var", "app", "com.heroicgameslauncher.hgl", "config", "heroic")]
    FILE = "flamingo.css"

    def installed(self):
        return has("heroic", "com.heroicgameslauncher.hgl") or any(os.path.isdir(r) for r in self.ROOTS)

    def css(self, p):
        c = adw_roles(p)
        bg, fg, acc, afg = c["bg"], c["fg"], c["accent"], c["accent_fg"]
        n1, n2, n3 = c["view"], bg, mix(bg, fg, 0.08)
        v = [("--neutral-01", n1), ("--neutral-02", n2), ("--neutral-03", n3), ("--neutral-04", mix(bg, fg, 0.14)),
             ("--neutral-05", mix(bg, fg, 0.4)), ("--neutral-06", mix(bg, fg, 0.6)),
             ("--on-panel", fg), ("--on-panel-muted", c["muted"]), ("--on-panel-faint", mix(fg, bg, 0.6)),
             ("--ink-on-accent", afg), ("--panel-base", bg), ("--accent", acc), ("--accent-overlay", mix(acc, fg, 0.15)),
             ("--brand-primary", acc), ("--brand-primary-hover", mix(acc, fg, 0.15)), ("--brand-secondary", acc),
             ("--primary", acc), ("--primary-hover", mix(acc, fg, 0.15)), ("--secondary", c["head"]),
             ("--role-brand", acc), ("--button-surface", mix(bg, fg, 0.1)), ("--gradient-brand", acc),
             ("--status-success", c["green"]), ("--status-warning", c["yellow"]), ("--status-danger", c["red"]),
             ("--status-info", c["blue"]), ("--status-default", c["blue"]),
             ("--background", n2), ("--background-darker", n1), ("--background-lighter", n3),
             ("--body-background", n1), ("--input-background", n3), ("--current-background", n1),
             ("--modal-background", c["pop"]), ("--modal-border", c["border"]), ("--navbar-background", c["side"]),
             ("--search-bar-background", n2), ("--search-bar-border", n3), ("--icons-background", n2),
             ("--text-default", fg), ("--text-secondary", c["muted"]), ("--text-tertiary", afg), ("--text-hover", fg),
             ("--text-quartenary", mix(fg, bg, 0.6)), ("--action-icon", c["muted"]), ("--action-icon-hover", fg),
             ("--action-icon-active", fg), ("--primary-button", acc), ("--secondary-button", acc),
             ("--button-stroke", acc), ("--link-highlight", acc), ("--disabled-button", n3),
             ("--disabled-button-overlay", mix(bg, fg, 0.3)), ("--success-button", c["green"]),
             ("--play-button", acc), ("--install-button", acc), ("--osk-background", n1),
             ("--osk-button-background", n3), ("--osk-button-border", c["side"])]
        return "/* %s: written again when the style changes */\nbody {\n" % MARK + \
            "".join("  %s: %s !important;\n" % kv for kv in v) + "}\n"

    def apply(self, p, state):
        kept = state.setdefault("heroic", {})
        for root in self.ROOTS:
            if not os.path.isdir(root):
                continue
            tdir = os.path.join(root, "flamingo-themes")
            write(os.path.join(tdir, self.FILE), self.css(p))
            old = kept.setdefault(root, {})
            gc = os.path.join(root, "config.json")
            g = json_load(gc)
            if isinstance(g, dict):
                ds = g.setdefault("defaultSettings", {})
                if "path" not in old:
                    old["path"] = ds.get("customThemesPath")
                if ds.get("customThemesPath") != tdir:
                    ds["customThemesPath"] = tdir
                    json_save(gc, g)
            sc = os.path.join(root, "store", "config.json")
            s = json_load(sc)
            if isinstance(s, dict):
                if "theme" not in old:
                    old["theme"] = s.get("theme")
                if s.get("theme") != self.FILE:
                    s["theme"] = self.FILE
                    json_save(sc, s)

    def revert(self, state):
        for root, old in state.pop("heroic", {}).items():
            for f, k, sub in ((os.path.join(root, "config.json"), "customThemesPath", "defaultSettings"),
                              (os.path.join(root, "store", "config.json"), "theme", None)):
                d = json_load(f)
                if not isinstance(d, dict):
                    continue
                t = d.setdefault(sub, {}) if sub else d
                v = old.get("path" if sub else "theme")
                if v is None:
                    t.pop(k, None)
                else:
                    t[k] = v
                json_save(f, d)
            shutil.rmtree(os.path.join(root, "flamingo-themes"), ignore_errors=True)


class OBS(App):
    # OBS Studio: a variant of its Yami theme (a .ovt in its themes folder)
    # laid out as Catppuccin's OBS theme, with the style's colours, chosen
    # in its settings
    id, name, cmd = "obs", "OBS Studio", "obs"
    ROOTS = [os.path.join(CONF, "obs-studio"), os.path.join(HOME, ".var", "app", "com.obsproject.Studio", "config", "obs-studio")]
    ID = "com.flamingo.Yami.Flamingo"
    # (no subtitle in Settings, the owner's choice, 2026-12-08: the credit
    # stays in CREDITS.md)
    CREDIT = ""

    def installed(self):
        return has("obs", "com.obsproject.Studio") or any(os.path.isdir(r) for r in self.ROOTS)

    def ovt(self, p):
        # (the roles as Catppuccin's OBS theme lays them over Yami: its
        # window on mantle, lists on base, the preview on crust, buttons and
        # fields on surface0 and their hover on surface1, selections on
        # surface1 rather than the accent; Catppuccin's ramp, from the
        # style's own window and text colours, in Websites.palette)
        c = Websites.palette(p)
        dark, acc = p["dark"], p["accent"]
        c["accent"], c["accent_light"] = acc, mix(acc, p["fg"] if dark else "#ffffff", 0.35)
        c["accent_dark"] = mix(acc, "#000000", 0.15)
        c["on_accent"] = p["accent_fg"]
        c["selection"] = mix(c["surface0"], c["surface1"], 0.2) if dark else mix(c["surface0"], c["base"], 0.25)

        def meter(h):
            # (the meter's bright part: Catppuccin's own are its hues at
            # about 60 % lightness and a little more saturation)
            import colorsys
            hh, l, sat = colorsys.rgb_to_hls(*(x / 255 for x in rgb(h)))
            r, g, b = colorsys.hls_to_rgb(hh, 0.6, min(1.0, sat * 1.15))
            return hexc([r * 255, g * 255, b * 255])
        names = ["rosewater", "flamingo", "pink", "mauve", "red", "maroon", "peach", "yellow", "green", "teal",
                 "sky", "sapphire", "blue", "lavender", "text", "subtext1", "subtext0", "overlay2", "overlay1",
                 "overlay0", "surface2", "surface1", "surface0", "base", "mantle", "crust", "selection",
                 "accent", "accent_light", "accent_dark", "on_accent"]
        v = ["--fl_%s: %s;" % (n, c[n]) for n in names]
        # (Yami's own greys, which Catppuccin's leaves as they are: the dock
        # title bars (grey5, outlined grey4), list headers, scrollbars and
        # more are drawn from them; from the same layers, Yami's order kept:
        # 8 the deepest, 7 the window, 6 the lists, then raised steps)
        if dark:
            greys = [c["surface2"], mix(c["surface1"], c["surface2"], 0.5), c["surface1"],
                     mix(c["surface0"], c["surface1"], 0.5), c["surface0"], c["base"], c["mantle"], c["crust"]]
        else:
            white = lambda t: mix(c["base"], "#ffffff", t)
            greys = [c["overlay1"], white(0.95), white(0.95), white(0.6), white(0.35), c["base"], c["mantle"], c["crust"]]
        v += ["--grey%d: %s;" % (i + 1, g) for i, g in enumerate(greys)]
        R = lambda n: "var(--fl_%s)" % n
        roles = [("bg_window", "mantle"), ("bg_base", "base"), ("bg_preview", "crust"),
                 ("primary", "accent"), ("primary_light", "accent_light"), ("primary_lighter", "accent_light"),
                 ("primary_dark", "accent"), ("primary_darker", "accent_dark"),
                 ("warning", "peach"), ("danger", "red"),
                 ("text", "text"), ("text_light", "subtext1"), ("text_muted", "overlay1"),
                 ("text_disabled", "overlay1"), ("text_inactive", "subtext0"),
                 ("scrollbar_bg", "crust"), ("scrollbar_handle", "surface0"), ("scrollbar_hover", "surface1"),
                 ("scrollbar_down", "surface2"), ("scrollbar_border", "surface1"),
                 ("border_color", "surface0"),
                 ("input_bg", "surface0"), ("input_bg_hover", "base"), ("input_bg_focus", "base"),
                 ("input_border", "surface0"), ("input_border_hover", "surface2"), ("input_border_focus", "accent"),
                 ("list_item_bg_hover", "surface0"),
                 ("button_bg", "surface0"), ("button_bg_hover", "surface1"), ("button_bg_down", "crust"),
                 ("button_bg_disabled", "base"),
                 ("button_border", "surface0"), ("button_border_hover", "surface1"), ("button_border_focus", "surface1"),
                 ("tab_bg", "mantle"), ("tab_bg_hover", "surface1"), ("tab_bg_down", "surface0"), ("tab_bg_disabled", "mantle"),
                 ("tab_border", "overlay0"), ("tab_border_hover", "overlay0"), ("tab_border_focus", "accent_light"),
                 ("tab_border_selected", "accent"),
                 ("separator_hover", "subtext1"), ("highlight_color", "accent_light"),
                 ("palette_window", "mantle"), ("palette_windowText", "subtext0"),
                 ("palette_base", "mantle"), ("palette_alternateBase", "crust"),
                 ("palette_text", "text"), ("palette_brightText", "subtext0"),
                 ("palette_button", "surface0"), ("palette_buttonText", "subtext0"),
                 ("palette_light", "surface0"), ("palette_mid", "base"), ("palette_dark", "mantle"),
                 ("palette_shadow", "crust"), ("palette_highlight", "surface1"), ("palette_highlightedText", "text"),
                 ("palette_link", "rosewater"), ("palette_linkVisited", "flamingo"),
                 ("palette_text_active", "text"), ("palette_text_disabled", "overlay1"),
                 ("palette_text_inactive", "subtext0")]
        v += ["--%s: %s;" % (k, R(n)) for k, n in roles]
        out = "/* %s: written again when the style changes */\n" % MARK
        out += "@OBSThemeMeta {\n    name: 'Flamingo';\n    id: '%s';\n    extends: '%s';\n    author: 'Flamingo';\n    dark: '%s';\n}\n\n" % (
            self.ID, "com.obsproject.Yami" if dark else "com.obsproject.Yami.Light", "true" if dark else "false")
        out += "@OBSThemeVars {\n" + "".join("    %s\n" % l for l in v) + "}\n\n"
        active = ["#%s:%s!pressed.state-active" % (b, h) for b in
                  ("streamButton", "recordButton", "pauseRecordButton", "replayBufferButton", "virtualCamButton",
                   "modeSwitch", "broadcastButton") for h in ("",)]
        rules = [
            ("QWidget", "selection-background-color: %s;" % R("selection")),
            (",\n".join(x.replace(":!pressed", ":!hover:!pressed") for x in active),
             "background: %s;\n    color: %s;" % (R("accent"), R("on_accent"))),
            (",\n".join(x.replace(":!pressed", ":hover:!pressed") for x in active),
             "background: %s;\n    color: %s;" % (R("accent_light"), R("on_accent"))),
            ("QPushButton:checked,\nQPushButton:checked:hover,\nQPushButton:checked:focus", "color: %s;" % R("on_accent")),
            ("QMenu::item:selected,\nQMenu > QWidget:selected,\nQListView::item:selected,\nQListWidget::item:selected,\n"
             "SourceTree::item:selected,\nSourceTreeItem:selected",
             "background-color: %s;\n    color: %s;\n    border-color: %s;" % (R("surface1"), R("text"), R("surface2"))),
            ("QMenu::item:selected:hover,\nQListView::item:selected:hover,\nQListWidget::item:selected:hover,\n"
             "SourceTree::item:selected:hover,\nSourceTreeItem:selected:hover",
             "background-color: %s;\n    color: %s;" % (R("surface2"), R("text"))),
            ("QMenuBar::item:selected", "background: %s;\n    color: %s;" % (R("surface1"), R("text"))),
            ("VolumeMeter", "\n    ".join([
                "qproperty-backgroundNominalColor: %s;" % R("green"),
                "qproperty-backgroundWarningColor: %s;" % R("peach"),
                "qproperty-backgroundErrorColor: %s;" % R("red"),
                "qproperty-foregroundNominalColor: %s;" % meter(c["green"]),
                "qproperty-foregroundWarningColor: %s;" % meter(c["peach"]),
                "qproperty-foregroundErrorColor: %s;" % meter(c["red"]),
                "qproperty-backgroundNominalColorDisabled: %s;" % R("surface0"),
                "qproperty-backgroundWarningColorDisabled: %s;" % R("overlay0"),
                "qproperty-backgroundErrorColorDisabled: %s;" % R("subtext1"),
                "qproperty-foregroundNominalColorDisabled: %s;" % R("surface1"),
                "qproperty-foregroundWarningColorDisabled: %s;" % R("overlay1"),
                "qproperty-foregroundErrorColorDisabled: %s;" % R("subtext0"),
                "qproperty-magnitudeColor: %s;" % R("surface0"),
                "qproperty-majorTickColor: %s;" % R("text"),
                "qproperty-minorTickColor: %s;" % R("overlay0")])),
            ("VolumeControl .mixer-category", "background: %s;\n    color: %s;" % (R("surface1"), R("mauve"))),
            ("VolumeControl.volume-pinned .mixer-category", "background: %s;\n    color: %s;" % (R("surface2"), R("text"))),
            ("VolumeControl.volume-hidden .mixer-category", "background: %s;\n    color: %s;" % (R("surface0"), R("mauve"))),
            ("VolumeControl.volume-unassigned .mixer-category", "background: %s;\n    color: %s;" % (R("surface0"), R("yellow"))),
            ("VolumeControl.volume-inactive .mixer-category", "background: %s;\n    color: %s;" % (R("surface0"), R("overlay1"))),
            ("VolumeControl.volume-preview .mixer-category", "background: %s;\n    color: %s;" % (R("surface0"), R("green"))),
            ("QSlider::sub-page:horizontal,\nQSlider::add-page:vertical", "background-color: %s;" % R("accent")),
            (".slider-tbar::sub-page:horizontal", "background: %s;" % R("accent")),
            ("#previewXContainer,\n#previewScalingMode,\n#previewXScrollBar,\n#previewYScrollBar",
             "border: 1px solid %s;" % R("base")),
            ("#previewScalingMode:hover,\n#previewScalingMode:focus", "border-color: %s;" % R("base")),
        ]
        return out + "".join("%s {\n    %s\n}\n\n" % r for r in rules)

    def apply(self, p, state):
        kept = state.setdefault("obs", {})
        for root in self.ROOTS:
            if not os.path.isdir(root):
                continue
            write(os.path.join(root, "themes", "Flamingo.ovt"), self.ovt(p))
            for f in ("user.ini", "global.ini"):
                path = os.path.join(root, f)
                if not os.path.isfile(path):
                    continue
                was = ini_set(path, "Appearance", "Theme", self.ID)
                kept.setdefault(path, was)
                break

    def revert(self, state):
        for path, was in state.pop("obs", {}).items():
            ini_set(path, "Appearance", "Theme", was)
        for root in self.ROOTS:
            remove(os.path.join(root, "themes", "Flamingo.ovt"))


class Obsidian(App):
    # Obsidian: the Adwaita theme in every vault it knows, chosen, and a
    # snippet of the style's colours over it; light or dark as the style
    id, name, cmd = "obsidian", "Obsidian", "obsidian"
    CREDIT = "Obsidian Adwaita Theme by birneee"
    REPO = "https://github.com/birneee/obsidian-adwaita-theme"
    ROOTS = [os.path.join(CONF, "obsidian"), os.path.join(HOME, ".var", "app", "md.obsidian.Obsidian", "config", "obsidian")]
    SNIP = "flamingo-colors"

    def installed(self):
        return has("obsidian", "md.obsidian.Obsidian") or any(os.path.isfile(os.path.join(r, "obsidian.json")) for r in self.ROOTS)

    def vaults(self):
        out = []
        for r in self.ROOTS:
            j = json_load(os.path.join(r, "obsidian.json")) or {}
            for v in (j.get("vaults") or {}).values():
                d = v.get("path") if isinstance(v, dict) else None
                if d and os.path.isdir(os.path.join(d, ".obsidian")) and d not in out:
                    out.append(d)
        return out

    def snippet(self, p):
        c = adw_roles(p)
        bg, fg, acc = c["bg"], c["fg"], c["accent"]
        v = [("--adwaita-accent-bg-color", acc), ("--adwaita-accent-color", acc), ("--adwaita-accent-fg-color", c["accent_fg"])]
        if not p.get("adw"):
            v += [("--adwaita-window-bg-color", bg), ("--adwaita-window-fg-color", fg), ("--adwaita-view-bg-color", bg),
                  ("--adwaita-view-fg-color", fg), ("--adwaita-headerbar-bg-color", c["head"]),
                  ("--adwaita-headerbar-fg-color", fg), ("--adwaita-headerbar-backdrop-color", bg),
                  ("--adwaita-card-bg-color", c["card"]), ("--adwaita-card-fg-color", fg),
                  ("--adwaita-dialog-bg-color", c["pop"]), ("--adwaita-dialog-fg-color", fg),
                  ("--adwaita-popover-bg-color", c["pop"]), ("--adwaita-popover-fg-color", fg),
                  ("--adwaita-destructive-bg-color", c["red"]), ("--adwaita-success-bg-color", c["green"]),
                  ("--adwaita-warning-bg-color", c["yellow"]), ("--adwaita-error-bg-color", c["red"]),
                  # (its 1.1.0, 2026-12-18: the side panels drawn from
                  # libadwaita's sidebar colours, which it sets itself)
                  ("--adwaita-sidebar-bg-color", c["side"]), ("--adwaita-sidebar-backdrop-color", c["side"]),
                  ("--adwaita-sidebar-fg-color", fg), ("--adwaita-sidebar-border-color", mix(c["side"], fg, 0.12)),
                  ("--adwaita-sidebar-shade-color", mix(c["side"], "#000000", 0.25)),
                  ("--adwaita-secondary-sidebar-bg-color", mix(c["side"], bg, 0.5)),
                  ("--adwaita-secondary-sidebar-backdrop-color", mix(c["side"], bg, 0.5)),
                  ("--adwaita-secondary-sidebar-fg-color", fg),
                  ("--adwaita-secondary-sidebar-border-color", mix(c["side"], fg, 0.12)),
                  ("--adwaita-thumbnail-bg-color", c["pop"]), ("--adwaita-thumbnail-fg-color", fg)]
        # (the Adwaita theme gives Adwaita's colours to the title bar and the
        # text only: Obsidian's own scale of greys, which every surface is
        # drawn from, and its accent, are set here too)
        import colorsys
        steps = [("00", 0), ("05", 0.03), ("10", 0.06), ("20", 0.1), ("25", 0.14), ("30", 0.18), ("35", 0.24),
                 ("40", 0.32), ("50", 0.42), ("60", 0.58), ("70", 0.72), ("100", 1)]
        # (its notes on the window's own colour, as a GTK window's content,
        # not the darker colour of a GTK list: the owner's, 2026-12-14)
        base0 = bg if p["dark"] else mix(bg, "#ffffff", 0.5)
        for n, t in steps:
            v.append(("--color-base-%s" % n, mix(base0, fg, t)))
        v += [("--background-primary", bg), ("--background-primary-alt", mix(bg, fg, 0.04)),
              ("--background-secondary", c["side"]), ("--background-secondary-alt", mix(c["side"], fg, 0.06)),
              # (the title bar one colour from end to end, the one behind its
              # window buttons, a GTK header bar's: the tab bars took the
              # sidebar's, lighter: 2026-12-14)
              ("--titlebar-background", c["head"]), ("--titlebar-background-focused", c["head"]),
              ("--ribbon-background", c["side"]), ("--tab-container-background", c["head"]),
              ("--modal-background", c["pop"]), ("--text-normal", fg), ("--text-muted", c["muted"]),
              ("--text-faint", mix(fg, bg, 0.6)), ("--text-on-accent", c["accent_fg"]),
              ("--interactive-accent", acc), ("--text-accent", acc),
              ("--color-red", c["red"]), ("--color-green", c["green"]), ("--color-yellow", c["yellow"]),
              ("--color-blue", c["blue"]), ("--color-purple", c["purple"]), ("--color-orange", c["orange"])]
        # (the theme's own greys, written as numbers: hover, the active tab,
        # its window buttons, the dimmed icons and tab titles)
        hov, act = mix(bg, fg, 0.08), mix(bg, fg, 0.14)
        v += [("--background-modifier-hover", hov), ("--background-modifier-active-hover", act),
              ("--background-modifier-border", mix(bg, fg, 0.12)), ("--background-modifier-form-field", mix(bg, fg, 0.06)),
              ("--tab-background-active", hov), ("--nav-item-background-hover", hov), ("--nav-item-background-active", act),
              ("--interactive-normal", mix(bg, fg, 0.1)), ("--interactive-hover", act),
              ("--adwaita-mod-background", mix(c["head"], fg, 0.08)), ("--adwaita-mod-background-focus", mix(c["head"], fg, 0.14)),
              ("--adwaita-mod-background-hover", mix(c["head"], fg, 0.18)), ("--adwaita-mod-background-active", mix(c["head"], fg, 0.28)),
              ("--adwaita-mod-foreground", fg), ("--titlebar-text-color", c["muted"]), ("--titlebar-text-color-focused", fg),
              ("--icon-color", c["muted"]), ("--icon-color-hover", fg), ("--icon-color-focused", fg),
              ("--tab-text-color", c["muted"]), ("--tab-text-color-focused", c["muted"]),
              ("--tab-text-color-focused-active", fg), ("--tab-text-color-focused-active-current", fg)]
        h, l, sat = colorsys.rgb_to_hls(*(x / 255 for x in rgb(acc)))
        v += [("--accent-h", "%d" % round(h * 360)), ("--accent-s", "%d%%" % round(sat * 100)), ("--accent-l", "%d%%" % round(l * 100))]
        # (on every element: the theme sets some of them again on the tab
        # bars and buttons, which would win over the body's)
        return "/* %s: written again when the style changes */\nbody.theme-dark, body.theme-light, body.theme-dark *, body.theme-light * {\n" % MARK + \
            "".join("  %s: %s !important;\n" % kv for kv in v) + "}\n"

    def apply(self, p, state):
        vaults = self.vaults()
        src = theme_source("obsidian-adwaita-theme", self.REPO, check="theme.css") if vaults else None
        if not src:
            return
        snip = self.snippet(p)
        kept = state.setdefault("obsidian", {})
        for v in vaults:
            o = os.path.join(v, ".obsidian")
            for f in ("theme.css", "manifest.json"):
                write(os.path.join(o, "themes", "Adwaita", f), read(os.path.join(src, f)) or "")
            write(os.path.join(o, "snippets", self.SNIP + ".css"), snip)
            af = os.path.join(o, "appearance.json")
            a = json_load(af)
            a = a if isinstance(a, dict) else {}
            old = kept.setdefault(v, {})
            for k in ("cssTheme", "theme"):
                if k not in old:
                    old[k] = a.get(k)
            a["cssTheme"] = "Adwaita"
            a["theme"] = "obsidian" if p["dark"] else "moonstone"
            sn = a.setdefault("enabledCssSnippets", [])
            if self.SNIP not in sn:
                sn.append(self.SNIP)
            json_save(af, a)

    def revert(self, state):
        for v, old in state.pop("obsidian", {}).items():
            o = os.path.join(v, ".obsidian")
            af = os.path.join(o, "appearance.json")
            a = json_load(af)
            if isinstance(a, dict):
                for k, val in old.items():
                    if val is None:
                        a.pop(k, None)
                    else:
                        a[k] = val
                if isinstance(a.get("enabledCssSnippets"), list) and self.SNIP in a["enabledCssSnippets"]:
                    a["enabledCssSnippets"].remove(self.SNIP)
                json_save(af, a)
            remove(os.path.join(o, "snippets", self.SNIP + ".css"))
            shutil.rmtree(os.path.join(o, "themes", "Adwaita"), ignore_errors=True)


class Spotify(App):
    # Spotify, through Spicetify (it alone can theme it): Ziro, from
    # spicetify-themes, with a colour scheme of the style's; applied again
    # only when the colours changed (Spicetify restarts Spotify)
    id, name = "spotify", "Spotify"
    CREDIT = "Ziro by schnensch"
    REPO = "https://github.com/spicetify/spicetify-themes"
    DIR = os.path.join(CONF, "spicetify")

    # Spicetify itself, where it is missing: its latest release from GitHub
    # into ~/.spicetify, as its own install.sh puts it (2026-12-08)
    HOME_BIN = os.path.join(HOME, ".spicetify")
    FLATPAK = "com.spotify.Client"

    def installed(self):
        return has("spotify", "com.spotify.Client") or os.path.isdir(self.DIR)

    def fetch_spicetify(self):
        import platform
        import tarfile
        import urllib.request
        arch = {"x86_64": "amd64", "amd64": "amd64", "aarch64": "arm64", "arm64": "arm64"}.get(platform.machine().lower())
        if not arch:
            return False
        try:
            req = urllib.request.Request("https://api.github.com/repos/spicetify/cli/releases/latest",
                                         headers={"Accept": "application/vnd.github+json", "User-Agent": "flamingo"})
            rel = json.loads(urllib.request.urlopen(req, timeout=30).read())
            url = next(a["browser_download_url"] for a in rel.get("assets", [])
                       if a.get("name", "").endswith("-linux-%s.tar.gz" % arch))
            tmp = os.path.join(CACHE, "spicetify.tar.gz")
            os.makedirs(CACHE, exist_ok=True)
            with urllib.request.urlopen(url, timeout=120) as r, open(tmp, "wb") as f:
                shutil.copyfileobj(r, f)
            os.makedirs(self.HOME_BIN, exist_ok=True)
            with tarfile.open(tmp) as t:
                for m in t.getmembers():
                    # (its own files only: nothing outside ~/.spicetify)
                    if m.name.startswith("/") or ".." in m.name.split("/") or m.issym() or m.islnk():
                        continue
                    t.extract(m, self.HOME_BIN)
            os.chmod(os.path.join(self.HOME_BIN, "spicetify"), 0o755)
            os.remove(tmp)
            print("adapt-apps: spotify: Spicetify %s installed in ~/.spicetify" % rel.get("tag_name", ""), file=sys.stderr)
            return True
        except Exception as e:
            print("adapt-apps: spotify: Spicetify could not be downloaded: %s" % e, file=sys.stderr)
            return False

    def spotify_paths(self):
        """(Spotify's own folder, its prefs file): the Flatpak's (its active
        deployment, which follows its updates) or a package's"""
        if has("flatpak") and subprocess.run(["flatpak", "info", self.FLATPAK], capture_output=True).returncode == 0:
            loc = subprocess.run(["flatpak", "info", "--show-location", self.FLATPAK],
                                 capture_output=True, text=True).stdout.strip()
            if loc:
                d = os.path.join(os.path.dirname(loc), "active", "files", "extra", "share", "spotify")
                return d, os.path.join(HOME, ".var", "app", self.FLATPAK, "config", "spotify", "prefs")
        for d in ("/opt/spotify", "/usr/share/spotify", "/usr/lib/spotify", os.path.join(HOME, ".local", "share", "spotify-launcher", "install", "usr", "share", "spotify")):
            if os.path.isfile(os.path.join(d, "Apps", "xpui.spa")) or os.path.isdir(os.path.join(d, "Apps")):
                return d, os.path.join(CONF, "spotify", "prefs")
        return None, None

    def writable(self, d):
        apps = os.path.join(d, "Apps")
        return os.access(d, os.W_OK) and (not os.path.isdir(apps) or os.access(apps, os.W_OK))

    def prepare(self):
        """Spicetify there, pointed at this Spotify, which it may write to;
        False (and said why) when it cannot be"""
        if self.spicetify("-v") is None and not self.fetch_spicetify():
            return False
        d, prefs = self.spotify_paths()
        if not d:
            print("adapt-apps: spotify: Spotify's own folder was not found", file=sys.stderr)
            return False
        if not os.path.isfile(prefs):
            print("adapt-apps: spotify: open Spotify once first (%s is not there yet)" % prefs, file=sys.stderr)
            return False
        self.spicetify("config", "spotify_path", d + "/", "prefs_path", prefs)
        # (root's work in one password prompt: Spotify's folder made writable
        # for Spicetify, as its docs say, and a system Flatpak's updates
        # held back (flatpak mask) while the option is on, so an update does
        # not undo the theme. Asked only when the option is turned on in
        # Settings, never behind a style change)
        root = []
        if not self.writable(d):
            root.append("chmod -R a+wr %s" % shlex_q(os.path.realpath(d)))
        inst = self.flatpak_installation()
        if inst == "system" and not self.masked("system"):
            root.append("flatpak mask --system %s" % self.FLATPAK)
        elif inst == "user" and not self.masked("user"):
            subprocess.run(["flatpak", "mask", "--user", self.FLATPAK], capture_output=True)
        if root:
            if not ASK:
                if not self.writable(d):
                    print("adapt-apps: spotify: Spicetify cannot write to %s (turn Spotify on again in Settings › "
                          "Appearance › Style Applications)" % d, file=sys.stderr)
                    return False
            else:
                r = subprocess.run(["pkexec", "sh", "-c", " && ".join(root)], capture_output=True, text=True)
                if r.returncode != 0:
                    print("adapt-apps: spotify: " + (r.stderr or "the password was not given").strip()[-200:], file=sys.stderr)
            if not self.writable(d):
                print("adapt-apps: spotify: no write access to %s" % os.path.realpath(d), file=sys.stderr)
                return False
        if not inst:
            # (a package's Spotify: Spicetify's own block on its updater)
            self.spicetify("spotify-updates", "block")
        self.marketplace()
        return True

    def flatpak_installation(self):
        """'system' or 'user' for the Flatpak, else ''"""
        if not has("flatpak"):
            return ""
        out = subprocess.run(["flatpak", "info", self.FLATPAK], capture_output=True, text=True)
        if out.returncode != 0:
            return ""
        m = re.search(r"(?m)^\s*Installation:\s*(\S+)", out.stdout)
        return "user" if m and m.group(1) == "user" else "system"

    def masked(self, where):
        out = subprocess.run(["flatpak", "mask", "--" + where], capture_output=True, text=True).stdout
        return any(l.strip() == self.FLATPAK for l in out.splitlines())

    # Spicetify Marketplace (spicetify/marketplace, its latest release's
    # marketplace.zip), a custom app of Spicetify's: unpacked into
    # ~/.config/spicetify/CustomApps/marketplace and named in custom_apps,
    # as its install script does; Flamingo's theme stays the theme
    def marketplace(self):
        import urllib.request
        import zipfile
        dst = os.path.join(self.DIR, "CustomApps", "marketplace")
        if not os.path.isfile(os.path.join(dst, "index.js")):
            try:
                url = "https://github.com/spicetify/marketplace/releases/latest/download/marketplace.zip"
                tmp = os.path.join(CACHE, "marketplace.zip")
                os.makedirs(CACHE, exist_ok=True)
                req = urllib.request.Request(url, headers={"User-Agent": "flamingo"})
                with urllib.request.urlopen(req, timeout=120) as r, open(tmp, "wb") as f:
                    shutil.copyfileobj(r, f)
                shutil.rmtree(dst, ignore_errors=True)
                os.makedirs(dst, exist_ok=True)
                with zipfile.ZipFile(tmp) as z:
                    for n in z.namelist():
                        parts = n.split("/")
                        if n.startswith("/") or ".." in parts:
                            continue
                        rel = "/".join(parts[1:]) if len(parts) > 1 else parts[0]   # (marketplace-dist/…)
                        if not rel or n.endswith("/"):
                            continue
                        out = os.path.join(dst, rel)
                        os.makedirs(os.path.dirname(out), exist_ok=True)
                        with z.open(n) as src, open(out, "wb") as o:
                            shutil.copyfileobj(src, o)
                os.remove(tmp)
            except Exception as e:
                print("adapt-apps: spotify: Marketplace could not be downloaded: %s" % e, file=sys.stderr)
                return
        r = self.spicetify("config", "custom_apps")
        if r is not None and "marketplace" not in (r.stdout or "").split():
            self.spicetify("config", "custom_apps", "marketplace")

    @staticmethod
    def running():
        for n in ("spotify", "Spotify"):
            if subprocess.run(["pgrep", "-x", n], capture_output=True).returncode == 0:
                return True
        return False

    @staticmethod
    def spicetify(*args):
        exe = shutil.which("spicetify") or os.path.join(HOME, ".spicetify", "spicetify")
        if not os.path.isfile(exe):
            return None
        try:
            return subprocess.run([exe] + list(args), capture_output=True, text=True, timeout=180)
        except Exception:
            return None

    # Every control of the player bar in the accent, the play button filled
    # with it, and both bars' fill and knob too (2026-12-11): Ziro's own
    # selectors (.player-controls__buttons button, .main-genericButton-button)
    # no longer reach most of them in Spotify 1.2.7x, which left its green
    # and grey there. By Spotify's data-testid names and the bar's class.
    BAR_CSS_V = "2"
    BAR_CSS = """
/* Flamingo: the player bar in the accent */
.Root__now-playing-bar button:not([data-testid="control-button-playpause"]),
.main-nowPlayingBar-nowPlayingBar button:not([data-testid="control-button-playpause"]),
.Root__now-playing-bar button:not([data-testid="control-button-playpause"]) svg {
  color: var(--spice-button) !important;
  fill: var(--spice-button) !important;
}
/* (the play button is encore's primary button, colorSet invertedLight: its
   circle is the inner span, painted from that set's own colours) */
[data-testid="control-button-playpause"] > span,
.main-playPauseButton-button > span {
  --background-base: var(--spice-button-active) !important;
  --background-highlight: var(--spice-button-active) !important;
  --background-press: var(--spice-button-active) !important;
  --text-base: var(--spice-shadow) !important;
  background-color: var(--spice-button-active) !important;
  color: var(--spice-shadow) !important;
}
[data-testid="control-button-playpause"]:hover > span,
.main-playPauseButton-button:hover > span {
  filter: brightness(1.08);
}
[data-testid="control-button-playpause"] svg,
.main-playPauseButton-button svg {
  fill: var(--spice-shadow) !important;
  color: var(--spice-shadow) !important;
}
.Root__now-playing-bar .progress-bar,
.main-nowPlayingBar-nowPlayingBar .progress-bar,
.playback-bar, .volume-bar {
  --fg-color: var(--spice-button) !important;
  --bar: var(--spice-button) !important;
}
.Root__now-playing-bar .progress-bar__slider,
.main-nowPlayingBar-nowPlayingBar .progress-bar__slider {
  border-color: var(--spice-button) !important;
}
"""

    def scheme(self, p):
        c = adw_roles(p)
        h = lambda x: x.lstrip("#")
        v = [("text", c["fg"]), ("subtext", c["muted"]), ("main", c["bg"]), ("sidebar", c["side"]), ("player", c["head"]),
             ("card", c["card"]), ("shadow", c["view"]), ("selected-row", c["accent"]), ("button", c["accent"]),
             ("button-active", c["accent"]), ("button-disabled", c["border"]), ("tab-active", c["accent"]),
             ("notification", c["pop"]), ("notification-error", c["red"]), ("misc", c["bg"])]
        return "\n[flamingo]\n" + "".join("%-18s = %s\n" % (k, h(x)) for k, x in v)

    def apply(self, p, state):
        if not self.prepare():
            return                              # (no Spicetify, or no Spotify it may change)
        src = theme_source("spicetify-themes", self.REPO, check="Ziro/color.ini", sparse="Ziro")
        if not src:
            return
        dst = os.path.join(self.DIR, "Themes", "Ziro")
        shutil.rmtree(dst, ignore_errors=True)
        shutil.copytree(os.path.join(src, "Ziro"), dst, ignore=shutil.ignore_patterns("screenshots", "*.md"))
        scheme = self.scheme(p) + "; (Flamingo's player bar: %s)\n" % self.BAR_CSS_V
        write(os.path.join(dst, "color.ini"), (read(os.path.join(dst, "color.ini")) or "") + scheme)
        write(os.path.join(dst, "user.css"), (read(os.path.join(dst, "user.css")) or "") + self.BAR_CSS)
        kept = state.setdefault("spotify", {})
        if "theme" not in kept:
            for k in ("current_theme", "color_scheme"):
                r = self.spicetify("config", k)
                kept[k] = (r.stdout.strip() if r and r.returncode == 0 else "")
            kept["theme"] = True
        # (a Spotify update undoes Spicetify's changes: applied again then)
        ver = ""
        d, _ = self.spotify_paths()
        try:
            ver = str(os.stat(os.path.join(d, "Apps", "xpui.spa")).st_mtime_ns) if d else ""
        except OSError:
            pass
        r0 = self.spicetify("config", "custom_apps")
        apps = (r0.stdout or "").strip() if r0 is not None else ""
        if kept.get("applied") == scheme and kept.get("spotify") == ver and ver and kept.get("apps") == apps:
            return
        self.spicetify("config", "current_theme", "Ziro", "color_scheme", "flamingo")
        # (Spicetify starts Spotify again after applying: only one that was
        # open, so a style change does not open it, 2026-12-08)
        nr = [] if self.running() else ["--no-restart"]
        r = self.spicetify("apply", *nr)
        if r is not None and r.returncode != 0 and "backup" in (r.stdout + r.stderr).lower():
            r = self.spicetify("backup", "apply", *nr)
        if r is not None and r.returncode == 0:
            kept["applied"] = scheme
            kept["apps"] = apps
            try:
                kept["spotify"] = str(os.stat(os.path.join(d, "Apps", "xpui.spa")).st_mtime_ns)
            except OSError:
                kept["spotify"] = ""
        elif r is not None:
            print("adapt-apps: spotify: spicetify apply: " + (r.stdout + r.stderr).strip()[-300:], file=sys.stderr)

    def revert(self, state):
        kept = state.pop("spotify", {})
        # (Spotify's updates come again: the mask taken off (root's, for a
        # system Flatpak: asked when the option is turned off in Settings),
        # Spicetify's own block lifted; Marketplace no longer loaded)
        inst = self.flatpak_installation()
        if inst == "user" and self.masked("user"):
            subprocess.run(["flatpak", "mask", "--user", "--remove", self.FLATPAK], capture_output=True)
        elif inst == "system" and self.masked("system") and ASK_OFF:
            subprocess.run(["pkexec", "flatpak", "mask", "--system", "--remove", self.FLATPAK], capture_output=True)
        if not inst:
            self.spicetify("spotify-updates", "unblock")
        r = self.spicetify("config", "custom_apps")
        if r is not None and "marketplace" in (r.stdout or "").split():
            self.spicetify("config", "custom_apps", "marketplace-")
        if kept.get("theme"):
            self.spicetify("config", "current_theme", kept.get("current_theme") or "", "color_scheme", kept.get("color_scheme") or "")
        self.spicetify("apply", *([] if self.running() else ["--no-restart"]))
        shutil.rmtree(os.path.join(self.DIR, "Themes", "Ziro"), ignore_errors=True)


# ---- PNG pictures, recoloured pixel by pixel (Pillow when it is there;
# else this: 8-bit, not interlaced, every colour type; others are left)
def png_map(data, f):
    """The PNG `data` with each colour through f((r, g, b)) -> (r, g, b), or None."""
    try:
        from PIL import Image
        import io
        im = Image.open(io.BytesIO(data))
        if im.mode == "P":
            pal = im.getpalette()
            out = []
            for i in range(0, len(pal) - 2, 3):
                out += list(f(tuple(pal[i:i + 3])))
            im.putpalette(out)
        else:
            mode = im.mode
            im = im.convert("RGBA")
            seen = {}
            out = []
            flat = getattr(im, "get_flattened_data", None) or im.getdata     # (Pillow 12+, and older)
            for r, g, b, a in flat():
                if not a:
                    out.append((r, g, b, a))
                    continue
                c = seen.get((r, g, b))
                if c is None:
                    c = seen[(r, g, b)] = tuple(f((r, g, b)))
                out.append(c + (a,))
            im.putdata(out)
            if mode in ("RGB", "L", "LA"):
                im = im.convert("RGB" if mode in ("RGB", "L") else "RGBA")
        buf = io.BytesIO()
        im.save(buf, "PNG")
        return buf.getvalue()
    except ImportError:
        pass
    except Exception:
        return None
    return _png_map_raw(data, f)


def _png_map_raw(data, f):
    import struct
    import zlib
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    chunks, i = [], 8
    while i < len(data):
        n, = struct.unpack(">I", data[i:i + 4])
        chunks.append([data[i + 4:i + 8], data[i + 8:i + 8 + n]])
        i += 12 + n
    hdr = chunks[0][1]
    w, h, depth, ctype, _, _, inter = struct.unpack(">IIBBBBB", hdr)
    if depth != 8 or inter:
        return None

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    if ctype == 3:
        out = data[:8]
        for t, d in chunks:
            if t == b"PLTE":
                d = b"".join(bytes(f(tuple(d[k:k + 3]))) for k in range(0, len(d) - 2, 3))
            out += chunk(t, d)
        return out
    bpp = {0: 1, 2: 3, 4: 2, 6: 4}.get(ctype)
    if not bpp:
        return None
    raw = zlib.decompress(b"".join(d for t, d in chunks if t == b"IDAT"))
    stride = w * bpp
    rows, prev, k = [], bytearray(stride), 0
    for _ in range(h):
        ft, line = raw[k], bytearray(raw[k + 1:k + 1 + stride])
        k += 1 + stride
        for x in range(stride):
            a = line[x - bpp] if x >= bpp else 0
            b = prev[x]
            c = prev[x - bpp] if x >= bpp else 0
            if ft == 1:
                line[x] = (line[x] + a) & 255
            elif ft == 2:
                line[x] = (line[x] + b) & 255
            elif ft == 3:
                line[x] = (line[x] + (a + b) // 2) & 255
            elif ft == 4:
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                line[x] = (line[x] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        rows.append(line)
        prev = line
    seen = {}
    out_rows = []
    for line in rows:
        for x in range(0, stride, bpp):
            if ctype in (2, 6):
                key = (line[x], line[x + 1], line[x + 2])
            else:
                key = (line[x],) * 3
            if ctype in (4, 6) and line[x + bpp - 1] == 0:
                continue
            c = seen.get(key)
            if c is None:
                c = seen[key] = f(key)
            if ctype in (2, 6):
                line[x:x + 3] = bytes(c)
            else:
                line[x] = round(0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2])
        out_rows.append(b"\x00" + bytes(line))
    idat = zlib.compress(b"".join(out_rows), 9)
    out, done = data[:8], False
    for t, d in chunks:
        if t == b"IDAT":
            if not done:
                out += chunk(t, idat)
                done = True
            continue
        out += chunk(t, d)
    return out


class Resolve(App):
    # DaVinci Resolve (and Fusion Studio): its skin, Skins/Fusion.fuskin, a
    # zip of Fusion.skin and Neutral.skin (the colours, as { r, g, b }) and
    # the PNG buttons. Flamingo keeps the original and writes a recoloured
    # copy in its place: greys follow the style from its window colour to
    # its text, the skin's own highlight hue becomes the accent, other
    # colours (red, green…) stay. The file is the system's: the installer
    # gives it to the user (flamingo update); until then nothing is written.
    id, name = "resolve", "DaVinci Resolve Fusion"
    KEEP = os.path.join(DATA, "flamingo", "resolve")
    NOTE = b"Flamingo (Appearance > Adapt Applications)"

    def skins(self):
        import glob
        out = []
        # (Resolve unpacks into /opt/resolve, its skin in libs/Fusion/Skins;
        # the Flatpak, com.blackmagic.Resolve, into its own data folder the
        # same way, the user's already; older versions and Fusion Studio
        # keep Skins elsewhere)
        for g in ("/opt/resolve/libs/Fusion/Skins/Fusion.fuskin", "/opt/resolve/Fusion/Skins/Fusion.fuskin",
                  "/opt/resolve/Skins/Fusion.fuskin", "/home/resolve/libs/Fusion/Skins/Fusion.fuskin",
                  "/home/resolve/Fusion/Skins/Fusion.fuskin", "/opt/BlackmagicDesign/Fusion*/Skins/Fusion.fuskin",
                  os.path.join(HOME, ".var", "app", "com.blackmagic.Resolve", "data", "libs", "Fusion", "Skins", "Fusion.fuskin"),
                  os.path.join(HOME, ".var", "app", "com.blackmagic.Resolve", "data", "Fusion", "Skins", "Fusion.fuskin")):
            out += [p for p in sorted(glob.glob(g)) if p not in out]
        return out

    def installed(self):
        return bool(self.skins()) or has("resolve", "com.blackmagic.Resolve")

    def kept(self, path):
        import hashlib
        return os.path.join(self.KEEP, hashlib.sha1(path.encode()).hexdigest()[:12] + ".fuskin")

    # (in a .skin, Lua: every { r, g, b[, a] } of 0 to 255 is a colour; the
    # few other number lists have two or four values, or negative ones)
    COLOR = re.compile(r"\{\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})\s*(,\s*\d{1,3}\s*)?\}")
    NOT_COLOUR = re.compile(r"(?:^|[^\w])(Hitbox|Offset|Margins?|Size|Padding|Pos|Position|Rect)\s*=\s*\{?\s*$")
    # (what is the accent: Fusion's coral red, named so in Fusion.skin)
    ACCENT_NAMES = ("CoralRed", "HalfCoralRed")
    # (pictures left as they are: colour wheels, checkers, histograms)
    KEEP_PNG = re.compile(r"colorwheel|qualifier|chequer|histogram|gradient|swatch", re.I)

    def colours(self, text):
        """Each { r, g, b[, a] } colour, as (match, (r, g, b))."""
        out = []
        for m in self.COLOR.finditer(text):
            c = tuple(int(m.group(i)) for i in (1, 2, 3))
            if max(c) > 255 or (m.group(4) and int(m.group(4).strip(" ,")) > 255):
                continue
            if self.NOT_COLOUR.search(text[max(0, m.start() - 60):m.start()]):
                continue
            out.append((m, c))
        return out

    @staticmethod
    def named(text, name):
        m = re.search(r"(?m)^%s\s*=\s*\{\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)" % name, text)
        return tuple(int(v) for v in m.groups()) if m else None

    @staticmethod
    def light(c):
        # (lightness as it looks: luminance back through the gamma)
        r, g, b = (v / 255 for v in c)
        return (0.2126 * r ** 2.2 + 0.7152 * g ** 2.2 + 0.0722 * b ** 2.2) ** (1 / 2.2)

    @staticmethod
    def chroma(c):
        return (max(c) - min(c)) / 255

    def mapper(self, p, text):
        """f(rgb) -> rgb and the accent's f, from Fusion.skin: its window
        grey (AppBackground: PenguinGray) becomes the style's window colour,
        its text grey (SmokeGray) the style's text a little dimmed, white the
        style's text; darker greys go towards black (white on a light
        style), the coral red of its highlights becomes the accent."""
        import colorsys
        bg_c = self.named(text, "PenguinGray") or (40, 40, 46)
        tx_c = self.named(text, "SmokeGray") or (146, 146, 146)
        lo, mid, hi = self.light(bg_c), self.light(tx_c), 1.0
        bg, fg, dark = p["bg"], p["fg"], p["dark"]
        far = "#000000" if dark else "#ffffff"
        tx = mix(bg, fg, 0.8)
        ah, al, as_ = colorsys.rgb_to_hls(*(v / 255 for v in rgb(p["accent"])))
        marks = {}
        for n in self.ACCENT_NAMES:
            c = self.named(text, n)
            if c:
                marks[c] = n
        coral = self.named(text, "CoralRed") or (230, 75, 61)
        cl = colorsys.rgb_to_hls(*(v / 255 for v in coral))[1]

        ch = colorsys.rgb_to_hls(*(v / 255 for v in coral))[0]

        def grey(L):
            if L < lo:
                # (darker than the window: wells and borders; on a light
                # style a little darker than it too, not lighter)
                t = 1 - L / lo if lo else 0
                return rgb(mix(bg, "#000000", t * 0.6) if dark else mix(bg, fg, t * 0.25))
            if L < mid:
                return rgb(mix(bg, tx, (L - lo) / (mid - lo)))
            return rgb(mix(tx, fg, min(1, (L - mid) / (hi - mid))))

        cs_ = colorsys.rgb_to_hls(*(v / 255 for v in coral))[2] or 1

        def accent(c, ref=cl):
            # (as much lighter or darker than the accent, and as much less
            # vivid, as the colour is than the skin's coral)
            _, l, sc = colorsys.rgb_to_hls(*(v / 255 for v in c))
            k = colorsys.hls_to_rgb(ah, max(0, min(1, al + (l - ref))), min(1, as_ * min(1, sc / cs_)))
            return tuple(round(v * 255) for v in k)

        def coralish(c):
            h, l, s_ = colorsys.rgb_to_hls(*(v / 255 for v in c))
            return self.chroma(c) >= 0.2 and min(abs(h - ch), 1 - abs(h - ch)) < 0.035

        def f(c):
            if c in marks:
                return accent(c)
            if self.chroma(c) < 0.1:
                return grey(self.light(c))
            return c

        def picture(c):
            # (in the pictures, the coral of highlighted buttons and its
            # edges: the accent too)
            if self.chroma(c) < 0.1:
                return grey(self.light(c))
            return accent(c) if coralish(c) else c

        def blue(ref):
            # (a picture of the blue of selection: its most used blue is the
            # accent, the others as much lighter or darker)
            def g(c):
                return accent(c, ref) if self.chroma(c) >= 0.1 else grey(self.light(c))
            return g
        return picture, blue, f

    def blue_ref(self, data):
        """The lightness of a picture's most used saturated colour."""
        import colorsys
        try:
            import io
            from PIL import Image
            cs = Image.open(io.BytesIO(data)).convert("RGBA").getcolors(1 << 20) or []
            cs = [(n, c[:3]) for n, c in cs if c[3] > 128 and self.chroma(c[:3]) >= 0.2]
            if cs:
                return colorsys.rgb_to_hls(*(v / 255 for v in max(cs)[1]))[1]
        except Exception:
            pass
        return 0.45

    def build(self, src, p):
        """The recoloured skin (zip bytes) from the original's."""
        import io
        import zipfile
        zin = zipfile.ZipFile(src)
        names = zin.namelist()
        base = next((n for n in names if os.path.basename(n).lower() == "fusion.skin"), None)
        picture, blue, f = self.mapper(p, zin.read(base).decode("utf-8", "replace") if base else "")
        buf = io.BytesIO()
        zout = zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED)
        for info in zin.infolist():
            data = zin.read(info)
            n = info.filename
            if n.lower().endswith(".skin"):
                t = data.decode("utf-8", "replace")
                parts, last = [], 0
                for m, c in self.colours(t):
                    nc = f(c)
                    parts.append(t[last:m.start()])
                    parts.append("{ %3d, %3d, %3d%s }" % (nc[0], nc[1], nc[2], (m.group(4) or "").rstrip()))
                    last = m.end()
                parts.append(t[last:])
                data = "".join(parts).encode()
            elif n.lower().endswith(".png") and not self.KEEP_PNG.search(n):
                # (the blue of selected check boxes and radio buttons, and
                # of "Blue" icons, is the accent too)
                g = picture
                if "blue" in os.path.basename(n).lower():
                    g = blue(self.blue_ref(data))
                data = png_map(data, g) or data
            zout.writestr(info, data)
        zout.comment = self.NOTE
        zout.close()
        return buf.getvalue()

    def apply(self, p, state):
        import hashlib
        import zipfile
        kept = state.setdefault("resolve", {})
        key = hashlib.sha1(json.dumps([p["bg"], p["fg"], p["dark"], p["accent"]]).encode()).hexdigest()
        for path in self.skins():
            orig = self.kept(path)
            try:
                mine = zipfile.ZipFile(path).comment == self.NOTE
            except (OSError, zipfile.BadZipFile):
                continue
            if not mine:
                # (Resolve's own: a new install or an update; kept as the original)
                os.makedirs(self.KEEP, exist_ok=True)
                shutil.copyfile(path, orig)
            elif kept.get(path) == key:
                continue
            if not os.path.isfile(orig):
                continue
            if not os.access(path, os.W_OK):
                print("adapt-apps: resolve: %s is not yours to change (flamingo update makes it so)" % path, file=sys.stderr)
                continue
            data = self.build(orig, p)
            with open(path, "wb") as fh:
                fh.write(data)
            kept[path] = key

    def revert(self, state):
        for path in state.pop("resolve", {}):
            orig = self.kept(path)
            if os.path.isfile(orig) and os.access(path, os.W_OK):
                shutil.copyfile(orig, path)


# ---- a CSS filter that turns black into a colour (Catppuccin's styles tint
# icons so: @x-filter); found by search, as Barrett Sonntag's solver does
# (codepen.io/sosuke/pen/Pjoqqp), with a fixed seed so it is the same each time
def css_filter(hexc_):
    import math
    import random
    rnd = random.Random(7)
    tr, tg, tb = rgb(hexc_)

    def run(f):
        r = g = b = 0.0

        def cl(v):
            return max(0.0, min(255.0, v))

        def mul(m):
            nonlocal r, g, b
            r, g, b = (cl(r * m[0] + g * m[1] + b * m[2]), cl(r * m[3] + g * m[4] + b * m[5]),
                       cl(r * m[6] + g * m[7] + b * m[8]))
        v = f[0] / 100
        r, g, b = (cl((v + x / 255 * (1 - 2 * v)) * 255) for x in (r, g, b))
        v = f[1] / 100
        mul([0.393 + 0.607 * (1 - v), 0.769 - 0.769 * (1 - v), 0.189 - 0.189 * (1 - v), 0.349 - 0.349 * (1 - v),
             0.686 + 0.314 * (1 - v), 0.168 - 0.168 * (1 - v), 0.272 - 0.272 * (1 - v), 0.534 - 0.534 * (1 - v),
             0.131 + 0.869 * (1 - v)])
        v = f[2] / 100
        mul([0.213 + 0.787 * v, 0.715 - 0.715 * v, 0.072 - 0.072 * v, 0.213 - 0.213 * v, 0.715 + 0.285 * v,
             0.072 - 0.072 * v, 0.213 - 0.213 * v, 0.715 - 0.715 * v, 0.072 + 0.928 * v])
        a = f[3] * 3.6 / 180 * math.pi
        s, c = math.sin(a), math.cos(a)
        mul([0.213 + c * 0.787 - s * 0.213, 0.715 - c * 0.715 - s * 0.715, 0.072 - c * 0.072 + s * 0.928,
             0.213 - c * 0.213 + s * 0.143, 0.715 + c * 0.285 + s * 0.14, 0.072 - c * 0.072 - s * 0.283,
             0.213 - c * 0.213 - s * 0.787, 0.715 - c * 0.715 + s * 0.715, 0.072 + c * 0.928 + s * 0.072])
        v = f[4] / 100
        r, g, b = (cl(x * v) for x in (r, g, b))
        v = f[5] / 100
        r, g, b = (cl(x * v + (-(0.5 * v) + 0.5) * 255) for x in (r, g, b))
        return r, g, b

    def hsl(r, g, b):
        r, g, b = r / 255, g / 255, b / 255
        mx, mn = max(r, g, b), min(r, g, b)
        l = (mx + mn) / 2
        if mx == mn:
            return 0, 0, l * 100
        d = mx - mn
        s = d / (2 - mx - mn) if l > 0.5 else d / (mx + mn)
        h = ((g - b) / d + (6 if g < b else 0)) if mx == r else ((b - r) / d + 2) if mx == g else ((r - g) / d + 4)
        return h / 6 * 100, s * 100, l * 100
    th = hsl(tr, tg, tb)

    def loss(f):
        r, g, b = run(f)
        h = hsl(r, g, b)
        return abs(r - tr) + abs(g - tg) + abs(b - tb) + sum(abs(h[i] - th[i]) for i in range(3))

    def fix(v, i):
        mx = 7500 if i == 2 else 200 if i in (4, 5) else 100
        if i == 3:
            return v % mx
        return max(0, min(mx, v))

    def spsa(A, a, c, vals, iters):
        best, bl = list(vals), loss(vals)
        vals = list(vals)
        for k in range(iters):
            ck = c / ((k + 1) ** (1 / 6))
            d = [1 if rnd.random() > 0.5 else -1 for _ in range(6)]
            ld = loss([vals[i] + ck * d[i] for i in range(6)]) - loss([vals[i] - ck * d[i] for i in range(6)])
            for i in range(6):
                vals[i] = fix(vals[i] - a[i] / (A + k + 1) * ld / (2 * ck) * d[i], i)
            l = loss(vals)
            if l < bl:
                best, bl = list(vals), l
        return best, bl
    best, bl = None, 1e9
    for _ in range(4):
        v, l = spsa(5, [60, 180, 18000, 600, 1.2, 1.2], 15, [50, 20, 3750, 50, 100, 100], 800)
        if l < bl:
            best, bl = v, l
        if bl < 25:
            break
    v, l = spsa(bl, [0.25 * bl + 1, 0.25 * bl + 1, bl + 1, 0.25 * bl + 1, 0.2 * bl + 1, 0.2 * bl + 1], 2, best, 600)
    f = v if l < bl else best
    return ("brightness(0) saturate(100%%) invert(%d%%) sepia(%d%%) saturate(%d%%) hue-rotate(%ddeg) "
            "brightness(%d%%) contrast(%d%%)" % (round(f[0]), round(f[1]), round(f[2]), round(f[3] * 3.6), round(f[4]), round(f[5])))


class Websites(App):
    # Websites: Catppuccin's userstyles (136 of them), compiled with a palette
    # of the style's in place of Catppuccin's, in Firefox's and Zen's
    # userContent.css (each site's rules under its @-moz-document): no
    # extension, nothing to install by hand. (Stylus and Tampermonkey keep
    # their styles in the extension's own database, which nothing outside the
    # browser can write: they could only be imported by hand.) Catppuccin's
    # repository is pulled once a week (adapt-apps.py update, from the shell)
    # and on each `flamingo update`.
    id, name = "websites", "Websites"
    CREDIT = "Catppuccin Userstyles by Catppuccin, YouTube DeepDark by RaitaroH, theme.park by GilbN"
    REPO = "https://github.com/catppuccin/userstyles"
    THEME = "catppuccin-userstyles"
    NODE = os.path.join(DATA, "flamingo", "node")
    FILE = "flamingo-websites.css"
    PREF = 'user_pref("toolkit.legacyUserProfileCustomizations.stylesheets", true); // %s (websites)' % MARK
    # (its see-through pages' flags, 2026-12-08 for an hour: Settings ›
    # Appearance › Effect › Transparent Browsers now, transparent_browsers(); taken out)
    PREFS_CLEAR = ['user_pref("browser.tabs.allow_transparent_browser", true); // %s (websites)' % MARK]
    PREFS_CLEAR_ZEN = ['user_pref("zen.widget.linux.transparency", true); // %s (websites)' % MARK]
    WEEK = 7 * 24 * 3600

    def browsers(self):
        return [b for b in (Firefox(), Zen())]

    def profiles(self):
        out = []
        for b in self.browsers():
            out += moz_profiles(b.ROOTS)
        return out

    def installed(self):
        return bool(self.profiles())

    def import_line(self):
        return '@import url("%s"); /* %s */' % (self.FILE, MARK)

    def less(self):
        """The `less` package, and `stylus` beside it (put in Flamingo's own
        node folder the first time), or None."""
        mods = os.path.join(self.NODE, "node_modules")
        d = os.path.join(mods, "less")
        want = [m for m in ("less@4", "stylus") if not os.path.isfile(os.path.join(mods, m.split("@")[0], "package.json"))]
        if want and shutil.which("npm"):
            os.makedirs(self.NODE, exist_ok=True)
            try:
                subprocess.run(["npm", "install", "--prefix", self.NODE, "--no-audit", "--no-fund"] + want,
                               capture_output=True, timeout=300)
            except Exception:
                pass
        return d if os.path.isfile(os.path.join(d, "package.json")) else None

    # YouTube: RaitaroH's YouTube DeepDark (Material) in place of Catppuccin's,
    # its Custom preset in the style's colours, and the owner's rules after it
    # (the header bar, the side bar and the video's description, 2026-12-07)
    DEEPDARK = "youtube-deepdark"
    DEEPDARK_REPO = "https://github.com/RaitaroH/YouTube-DeepDark"
    DEEPDARK_FILE = "YouTubeDeepDarkMaterial.user.css"
    DEEPDARK_RULES = """
/*header bar*/
ytd-masthead,
#yt-masthead-container, #masthead-positioner-height-offset /*account page*/
{
	background-color: var(--main-background) !important;
	border-bottom-color: var(--hover-background) !important;
}
/*Sidebar*/
#guide-content.ytd-app, #contentContainer.app-drawer, #guide-wrapper.ytd-app
{
	background: var(--main-background) !important;
}
/*Video Description*/
#description:not([class*="yt-music"]):not([class*="ytd-channel-video-player-renderer"]),
#bio, #right-column > yt-formatted-string
{
	background: var(--hover-background) !important;
	color: var(--dimmer-text) !important;
}
"""

    # Plex (its web app: app.plex.tv, and a server's own page on port 32400),
    # which Catppuccin has no style for: theme.park's Plex theme
    # (themepark-dev/theme.park, css/base/plex/plex-base.css, with the two
    # files it imports), its colours set from the style's palette as its
    # Catppuccin Mocha options file sets them from Catppuccin's (the owner's,
    # 2026-12-18)
    PARK = "theme-park"
    PARK_REPO = "https://github.com/themepark-dev/theme.park"
    PARK_BASE = os.path.join("css", "base", "plex", "plex-base.css")
    PLEX_SITES = 'domain("app.plex.tv"), url-prefix("https://plex.tv/web"), regexp("https?://[^/]+:32400/web/.*")'
    # (its backgrounds stay solid: theme.park lays Plex's panels as dark
    # veils over one page colour, which, see-through as clear_css makes the
    # others, let the browser's own grey through: washed out, 2026-12-18)
    PLEX_MARK = "/* %s: Plex, theme.park's (MIT, GilbN) */"

    def plex(self, p):
        """theme.park's Plex theme in the style's colours, under its sites'
        @-moz-document: the block, or "" (and what changes it, for the key)."""
        d = theme_source(self.PARK, self.PARK_REPO, check=self.PARK_BASE, sparse="css")
        if not d:
            return ""
        part = lambda *f: read(os.path.join(d, "css", *f)) or ""
        base = re.sub(r"^\s*@import[^;]*;\s*$", "", part("base", "plex", "plex-base.css"), flags=re.M)
        if not base.strip():
            return ""
        c = self.palette(p)
        acc = p["accent"]
        v = {"main-bg-color": c["base"], "modal-bg-color": c["mantle"], "modal-header-color": c["crust"],
             "modal-footer-color": c["crust"], "drop-down-menu-bg": c["surface0"],
             "button-color": c["surface0"], "button-color-hover": c["surface1"],
             "button-text": "var(--text)", "button-text-hover": "var(--text-hover)",
             "accent-color": "%d, %d, %d" % rgb(acc), "accent-color-hover": "rgb(var(--accent-color), 0.8)",
             "link-color": "var(--text)", "link-color-hover": acc, "label-text-color": "#fff",
             "text": c["text"], "text-hover": "var(--text)", "text-muted": c["subtext0"],
             "plex-poster-unwatched": c["peach"]}
        root = ":root {\n" + "".join("  --%s: %s;\n" % kv for kv in v.items()) + "}\n"
        body = root + part("defaults", "transparent.css") + part("defaults", "placeholders.css") + base
        return "\n%s\n@-moz-document %s {\n%s\n}\n" % (self.PLEX_MARK % MARK, self.PLEX_SITES, self.important(body))

    # umbrelOS (getumbrel/umbrel, packages/ui), which no one has a style
    # for: its macOS-like glass made Adwaita's, in the style's colours (the
    # owner's, 2027-01-01). umbrelOS builds its look from variables on html
    # (index.css: the system material, its windows' background, the focus
    # ring, the brand colour it takes from the wallpaper): they are set here,
    # with Adwaita's radii (theme/tokens.plm: windows 15, popovers and menus
    # 12, buttons 9), solid surfaces in place of the blurred glass, no shine on
    # their edges, Adwaita Sans. It is dark only: on a light style its
    # surfaces are the style's text colour darkened, not its background.
    UMBREL_SITES = 'domain("umbrel.local"), regexp("https?://umbrel(:[0-9]+)?/.*")'
    EXTRA_MARK = "/* %s: styles of Flamingo's own and theme.park's, not see-through */"

    # Self-hosted apps (tools/selfhosted.py says which page is which, by the
    # page's own mark and by the browser's history, 2027-01-01): theme.park's
    # styles in the style's colours for the apps it has one for, Catppuccin's
    # again on the addresses found, and Flamingo's own (JetKVM)
    def park_css(self, name, d, seen=()):
        """theme.park's css/base/NAME/…-base.css with what it imports of
        theme.park's own (what it asks of other sites, fonts, left out)"""
        part = name if name.endswith(".css") else "base/%s/%s-base.css" % (name.split("/")[0], name.split("/")[-1])
        if part in seen:
            return ""
        css = re.sub(r"/\*.*?\*/", "", read(os.path.join(d, "css", part)) or "", flags=re.S)
        def one(m):
            at = re.search(r"/css/([\w./-]+\.css)", m.group(0))
            return self.park_css(at.group(1), d, seen + (part,)) if at and "://" not in m.group(0) else ""
        return re.sub(r"@import[^;]*;", one, css)

    def park_root(self, p):
        """theme.park's variables, the style's"""
        c, acc, dark = self.palette(p), p["accent"], p["dark"]
        v = {"main-bg-color": c["base"], "modal-bg-color": c["mantle"], "modal-header-color": c["crust"],
             "modal-footer-color": c["crust"], "drop-down-menu-bg": c["surface0"],
             "button-color": c["surface0"], "button-color-hover": c["surface1"],
             "button-text": c["text"], "button-text-hover": c["text"],
             "accent-color": "%d, %d, %d" % rgb(acc), "accent-color-hover": "rgb(var(--accent-color), 0.8)",
             "link-color": acc, "link-color-hover": mix(acc, c["text"], 0.3), "label-text-color": p["accent_fg"],
             "text": c["text"], "text-hover": c["text"], "text-muted": c["subtext0"],
             "arr-queue-color": c["green"], "gitea-color-primary-dark-4": "%d, %d, %d" % rgb(acc),
             "overseerr-gradient": "linear-gradient(180deg, %s 0%%, %s 100%%)" % (rgba(c["base"], 0.17), c["base"])}
        # (its veils, black and white over a dark page: on a light style the
        # black ones lighter, the white ones the text's colour)
        for n in (5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70, 75, 80, 85, 90, 95):
            v["transparency-dark-%02d" % n] = "rgba(0, 0, 0, %.3f)" % (n / 100 * (1 if dark else 0.3))
            v["transparency-light-%02d" % n] = rgba("#ffffff" if dark else c["text"], n / 100 * (1 if dark else 0.5))
        return ":root {\n" + "".join("  --%s: %s;\n" % kv for kv in v.items()) + "}\n"

    def jetkvm(self, p):
        """JetKVM's page (github.com/jetkvm/kvm, ui/: Tailwind, every colour a
        variable): its palette made of the style's. Slate runs from the
        style's text (50) to under its background (950) on a dark style, the
        other way on a light one; its blue is the accent. Newer versions name
        their surfaces (--color-canvas, -column, -surface…): set too."""
        c, acc, dark = self.palette(p), p["accent"], p["dark"]
        bg, fg = c["base"], c["text"]
        steps = (50, 100, 200, 300, 400, 500, 600, 700, 800, 900, 950)
        if dark:
            greys = (fg, mix(fg, bg, 0.05), mix(fg, bg, 0.1), c["subtext1"], c["subtext0"], c["overlay1"], c["surface2"],
                     c["surface1"], mix(bg, fg, 0.06), bg, c["mantle"])
        else:
            greys = (mix(bg, fg, 0.02), c["mantle"], c["surface0"], c["surface1"], c["overlay0"], c["overlay2"],
                     c["subtext0"], c["subtext1"], mix(fg, bg, 0.08), mix(fg, bg, 0.04), fg)
        v = {}
        for family in ("slate", "gray"):
            v.update(("color-%s-%d" % (family, n), g) for n, g in zip(steps, greys))
        v["color-white"] = fg if dark else bg
        def scale(name, base, at):
            for n in steps:
                v["color-%s-%d" % (name, n)] = (base if n in at else mix(base, "#ffffff", 0.9 * (min(at) - n) / min(at)) if n < min(at)
                                                else mix(base, "#000000", 0.55 * (n - max(at)) / (950 - max(at))))
        scale("blue", acc, (600, 700))
        for name, hue in (("red", "red"), ("green", "green"), ("emerald", "green"), ("yellow", "yellow"), ("amber", "orange")):
            scale(name, c[{"orange": "peach"}.get(hue, hue)], (500, 600))
        line = lambda a: rgba(fg, a)
        sans = "'Adwaita Sans', 'Inter', sans-serif"
        v.update({"font-sans": sans, "font-display": sans, "font-mono": "'Adwaita Mono', monospace",
                  # (Adwaita's radii: its buttons and fields 9, cards 12)
                  "radius-xs": "4px", "radius-sm": "6px", "radius-md": "9px", "radius-lg": "12px", "radius-xl": "15px",
                  "color-canvas": bg, "color-column": bg, "color-surface": mix(bg, fg, 0.06), "color-surface-hover": mix(bg, fg, 0.09),
                  "color-surface-strong": mix(bg, fg, 0.15), "color-control": mix(bg, fg, 0.08), "color-line": line(0.12),
                  "color-line-strong": line(0.2), "color-ink": fg, "color-ink-muted": c["subtext1"], "color-ink-subtle": c["subtext0"],
                  "color-ink-faint": c["overlay1"], "color-accent": acc, "color-accent-ink": acc,
                  "color-danger": c["red"], "color-danger-ink": c["red"]})
        # (the page's outline while it loads, drawn with its own)
        sk = {"bg": bg, "surface": bg, "line": line(0.12), "outline": line(0.15), "bone": c["surface1"], "bone-strong": c["surface2"],
              "stage": mix(bg, fg, 0.03), "dot": c["surface1"], "tint": line(0.03), "spinner": fg, "step": c["surface1"], "brand": acc}
        decl = lambda pre, d: "".join("  --%s%s: %s;\n" % (pre, k, x) for k, x in d.items())
        return (":root, .dark {\n%s}\n#skeleton {\n%s}\n" % (decl("", v), decl("sk-", sk))
                + "html, body { background-color: %s; color: %s; }\n" % (bg, fg)
                # what stands on the accent: Adwaita's accent foreground
                + ":is(.bg-blue-600, .bg-blue-700), :is(.bg-blue-600, .bg-blue-700) :is(.text-white, span, svg) { color: %s; }\n" % p["accent_fg"]
                # and on its other colours (badges, the red buttons)
                + "{0}.text-white, {0} .text-white {{ color: {1}; }}\n".format(
                    ":is(.bg-blue-500, .bg-red-500, .bg-red-600, .bg-red-700, .bg-green-500, .bg-green-600, .bg-yellow-500, .bg-amber-500)",
                    c["crust"] if dark else "#ffffff")
                # a checked box: the accent, its check in the accent's foreground
                + "[type=checkbox]:checked, [type=radio]:checked { background-color: %s; }\n" % acc
                + "[type=checkbox]:checked { background-image: url(\"data:image/svg+xml,%%3csvg viewBox='0 0 16 16' fill='%%23%s' "
                  "xmlns='http://www.w3.org/2000/svg'%%3e%%3cpath d='M12.207 4.793a1 1 0 010 1.414l-5 5a1 1 0 01-1.414 0l-2-2a1 1 0 "
                  "011.414-1.414L6.5 9.086l4.293-4.293a1 1 0 011.414 0z'/%%3e%%3c/svg%%3e\"); }\n" % p["accent_fg"].lstrip("#")
                + "::selection { background-color: %s; }\n" % rgba(acc, 0.35))

    def shop(self, name, p):
        """Amazon's and eBay's shops, every country's (tools/amazon.py, tools/ebay.py), and Keepa (tools/keepa.py)"""
        import importlib
        m = importlib.import_module(name)
        return "\n/* %s: %s, Flamingo's */\n@-moz-document %s {\n%s\n}\n" % (
            MARK, {"amazon": "Amazon", "ebay": "eBay", "keepa": "Keepa"}[name], m.SITES, self.important(m.css(p, self.palette(p), mix, rgba)))

    def found(self):
        """{app: [address, …]} of the browsers' history, where that is on
        (settings.conf websites_history)"""
        if conf_all().get("websites_history") != "1":
            return {}
        import selfhosted
        return selfhosted.found([f for f in (os.path.join(d, "places.sqlite") for d in self.profiles()) if os.path.isfile(f)])

    def selfhosted(self, p, css, found, off):
        """(Catppuccin's for the addresses found and the pages marked, from
        the compiled styles; theme.park's and Flamingo's own)"""
        import selfhosted as sh
        d = theme_source(self.PARK, self.PARK_REPO, check=self.PARK_BASE, sparse="css")
        names = dict(self.sites())
        cat, own = [], []
        for i, (name, _, _, styles) in sh.APPS.items():
            if i in off:
                continue
            at = found.get(i, [])
            if styles is None:
                # (its part of the compiled sheet: from its name's comment to the next)
                meta = read(os.path.join(THEMES, self.THEME, "styles", i, "catppuccin.user.less")) or ""
                m = re.search(r"@name\s+(.*)", meta)
                start = css.find("/* %s */\n" % m.group(1).strip()) if m else -1
                if start >= 0:
                    end = css.find("\n/* ", start + 4)
                    body = sh.documents(css[start:end if end > 0 else len(css)])
                    if body:
                        cat.append("/* %s */%s" % (names.get(i, i), sh.block(i, body, at)))
            elif styles == sh.OWN:
                own.append("/* %s: %s, Flamingo's */%s" % (MARK, name, sh.block(i, self.important(getattr(self, i)(p)), at)))
            elif d:
                for f, more in styles:
                    body = self.park_css(f, d)
                    if not body.strip():
                        continue
                    inner, apart = sh.split(body)
                    body = self.important(self.park_root(p) + inner) + "\n" + apart
                    own.append("/* %s: %s, theme.park's (MIT, GilbN) */%s" % (MARK, name, sh.block(i, body, at, more or "")))
        return "\n".join(cat), "\n".join(own)

    def umbrel(self, p):
        bg, fg, acc = p["bg"], p["fg"], p["accent"]
        base = bg if p["dark"] else mix(fg, "#000000", 0.35)
        text = fg if p["dark"] else "#ffffff"
        card = mix(base, text, 0.06)
        hsl = lambda h: "%d %d%% %d%%" % hsl_of(h)
        trip = lambda h: "%d %d %d" % rgb(h)
        v = {"font-inter": "'Adwaita Sans'", "focus-ring": "rgb(%s / 0.5)" % trip(acc),
             "color-brand": hsl(acc), "color-brand-lighter": hsl(mix(acc, "#ffffff", 0.15)),
             "color-brand-lightest": hsl(mix(acc, "#ffffff", 0.3)),
             # (menus, popovers, dialogs, toasts: solid, as Adwaita's)
             "material-tint-rgb": trip(base), "material-tint-opacity": "1", "material-blur": "0px",
             "material-saturation": "100%", "material-brightness": "100%", "material-border-opacity": "0.12",
             "material-shine-opacity": "0", "material-shadow-opacity": "0.36", "material-shadow-y": "4px",
             "material-shadow-blur": "14px", "material-context-menu-radius": "12px",
             "material-dropdown-radius": "12px", "material-popover-radius": "12px",
             "material-modal-radius": "15px", "material-item-radius": "6px", "material-toast-radius": "12px",
             # (the windows: Settings, the App Store, Files)
             "window-radius": "15px", "window-edge-opacity": "0.12", "window-shine-opacity": "0",
             "window-background-tint-rgb": trip(base), "window-background-tint-opacity": "1",
             "window-background-blur": "0px", "window-background-saturation": "100%",
             "window-background-brightness": "100%", "window-background-shadow-opacity": "0.36",
             "window-background-shadow-y": "4px", "window-background-shadow-blur": "24px"}
        root = "html {\n" + "".join("  --%s: %s;\n" % kv for kv in v.items()) + "}\n"
        flat = "0 1px 3px rgb(0 0 0 / 0.3), 0 0 0 1px rgb(255 255 255 / 0.06) inset"
        body = root + """
html, body { color: %(text)s; }
.bg-dialog-content { background-color: %(base)s; }
/* the dock, the widgets and the glass buttons: Adwaita's flat shadow, no shine */
.shadow-dock, .shadow-floating-island, .shadow-widget, .shadow-dialog { --tw-shadow: %(flat)s; }
.shadow-glass-button, .shadow-button-highlight, .shadow-button-highlight-hpx, .shadow-button-highlight-soft,
.shadow-button-highlight-soft-hpx, .shadow-glass-cell { --tw-shadow: 0 0 transparent; }
/* buttons and links drawn as buttons: Adwaita's 9 px, round ones (icon
   buttons, avatars) kept round */
button.rounded-full:not([class*="w-["]):not([class*="size-"]),
a.rounded-full:not([class*="w-["]):not([class*="size-"]) { border-radius: 9px; }
/* cards and panels: Adwaita's 12 px, not umbrelOS's 15 to 32 */
.rounded-15, .rounded-17, .rounded-20, .rounded-24, .rounded-2xl, .rounded-3xl,
.rounded-\\[18px\\], .rounded-\\[20px\\], .rounded-\\[27px\\], .rounded-\\[32px\\] { border-radius: 12px; }
/* its <Glass> (the dock, the home screen's widgets, the sign-in dock): the
   backdrop layer it draws under them solid, no refraction, as an Adwaita card
   (components/ui/glass.tsx; the layer's own inline style, hence !important) */
.isolate > div[aria-hidden][style*="backdrop-filter"], .isolate > div[aria-hidden].-z-10[style*="linear-gradient"] { background: %(base)s; backdrop-filter: none; -webkit-backdrop-filter: none; }
.isolate > canvas[aria-hidden] { display: none; }
/* Files (features/files) laid out as Flamingo Files. Everywhere: the
   sidebar's text in the text's colour, the list's rows without a band on
   every other one. Beside the list (1024 px and wider; narrower, umbrelOS's
   own phone and tablet layouts stay): the window's margins gone; a 46 px
   header, "Files" in the middle of the sidebar's half of it, over a darker
   260 px sidebar with a line along it; rows 34 px, 36 px apart, 16 px icons,
   the text 44 px in; the path in a 34 px field with the count at its end,
   the buttons 34 px and flat, the close button a 24 px circle in the corner */
nav .text-white\\/60 { color: %(text)s; }
.files-list-view-file-item[data-striped]:not([data-selected="true"]) { background-color: transparent; }
@media (min-width: 1024px) {
[data-window-slot="files"] div:has(> .grid > div > nav.lg\\:pb-5) { padding: 0 16px 0 0; gap: 0; }
[data-window-slot="files"] div:has(> .grid > div > nav.lg\\:pb-5) > div:first-child > .min-h-11 { min-height: 46px; height: 46px; width: 260px; }
[data-window-slot="files"] h2.lg\\:text-36 { width: 260px; text-align: center; font-size: 15px; line-height: 20px; letter-spacing: normal; font-weight: 700; color: %(text)s; }
[data-window-slot="files"] .grid:has(> div > nav.lg\\:pb-5) { margin-top: 0; grid-template-columns: 260px minmax(0, 1fr); }
[data-window-slot="files"] nav.lg\\:pb-5 { position: relative; z-index: 1; padding: 4px 8px 8px 8px; }
[data-window-slot="files"] nav.lg\\:pb-5::before { content: ""; position: absolute; z-index: -1; top: -400px; bottom: -400px; left: 0; right: 0; background: %(sidebar)s; border-right: 1px solid rgb(%(text_trip)s / 0.12); }
[data-window-slot="files"] nav.lg\\:pb-5 section { padding-right: 0; gap: 2px; }
[data-window-slot="files"] nav.lg\\:pb-5 .mr-4 { margin-right: 0; }
[data-window-slot="files"] nav.lg\\:pb-5 .mt-2 { margin-top: 2px; }
[data-window-slot="files"] nav.lg\\:pb-5 [class*="from-white/[0.04]"] { border-radius: 9px; }
[data-window-slot="files"] nav.lg\\:pb-5 section > [class*="text-12"] { font-size: 15px; line-height: 20px; }
[data-window-slot="files"] nav.lg\\:pb-5 section .text-12, [data-window-slot="files"] nav.lg\\:pb-5 .pt-2 button, [data-window-slot="files"] nav.lg\\:pb-5 button.w-full.flex-row-reverse > .text-12 { font-size: 15px; line-height: 20px; letter-spacing: normal; }
[data-window-slot="files"] nav.lg\\:pb-5 section button:first-child, [data-window-slot="files"] nav.lg\\:pb-5 .mt-2 button { height: 32px; padding: 0 8px; gap: 8px; border-width: 0; }
[data-window-slot="files"] nav.lg\\:pb-5 .group > button:first-child { height: 34px; padding: 0 9px; }
[data-window-slot="files"] nav.lg\\:pb-5 .h-\\[35px\\] { height: 34px; }
[data-window-slot="files"] nav.lg\\:pb-5 button.w-full.flex-row-reverse { height: 34px; padding: 0 9px; gap: 8px; align-items: center; }
[data-window-slot="files"] nav.lg\\:pb-5 button.w-full.flex-row-reverse > div { margin: 0; }
[data-window-slot="files"] nav.lg\\:pb-5 section .text-11 { font-size: 12px; font-weight: 700; padding: 6px 10px 4px 10px; color: rgb(%(text_trip)s / 0.55); }
[data-window-slot="files"] nav.lg\\:pb-5 [role="separator"] { background: rgb(%(text_trip)s / 0.15); width: auto; margin: 7px 6px; }
[data-window-slot="files"] nav.h-11 { height: 46px; margin-top: -46px; padding: 0 26px 0 12px; gap: 6px; }
[data-window-slot="files"] nav.h-11 > div:has(> button) { transform: none; translate: none; gap: 4px; }
[data-window-slot="files"] nav.h-11 > .shrink-0 > div { transform: none; translate: none; gap: 4px; }
[data-window-slot="files"] nav.h-11 > .shrink-0 > div > button { width: 34px; height: 34px; border-radius: 9px; display: flex; align-items: center; justify-content: center; }
[data-window-slot="files"] nav.h-11 > .flex-col { flex-direction: row; align-items: center; justify-content: space-between; gap: 12px; height: 34px; padding: 0 12px; border-radius: 9px; background: rgb(%(text_trip)s / 0.1); }
[data-window-slot="files"] nav.h-11 > .flex-col > div { flex: 1 1 auto; min-width: 0; }
[data-window-slot="files"] nav.h-11 > .flex-col > p { flex: none; }
[data-window-slot="files"] nav.h-11 > .flex-col .text-17, [data-window-slot="files"] nav.h-11 > .flex-col h2 { font-size: 15px; letter-spacing: normal; font-weight: 700; color: %(text)s; }
[data-window-slot="files"] nav.h-11 > .flex-col > .text-17, [data-window-slot="files"] nav.h-11 > .flex-col h2 { height: 20px; line-height: 20px; }
[data-window-slot="files"] nav.h-11 .settings-edge-material { height: 34px; border-radius: 9px; }
[data-window-slot="files"] nav.h-11 button.settings-edge-material { background: transparent; padding: 0 10px; }
[data-window-slot="files"] nav.h-11 button.settings-edge-material.w-11 { width: 34px; padding: 0; }
[data-window-slot="files"] nav.h-11 button.settings-edge-material:hover { background: rgb(%(text_trip)s / 0.1); }
[data-window-slot="files"] nav.h-11 button.settings-edge-material, [data-window-slot="files"] nav.h-11 button.settings-edge-material svg { color: %(text)s; }
[data-window-slot="files"] nav.h-11 button.settings-edge-material { font-family: "Adwaita Sans", sans-serif; font-size: 15px; letter-spacing: normal; font-weight: 700; }
[data-window-slot="files"] nav.h-11 label.settings-edge-material { height: 34px; padding: 0 12px; gap: 9px; border-radius: 99px; background-color: rgb(%(text_trip)s / 0.1); }
[data-window-slot="files"] nav.h-11 label.settings-edge-material:focus-within { box-shadow: 0 0 0 2px rgb(%(acc_trip)s / 0.5); }
[data-window-slot="files"] nav.h-11 label.settings-edge-material > svg { color: %(text)s; opacity: 1; }
[data-window-slot="files"] nav.h-11 label.settings-edge-material input { font-family: "Adwaita Sans", sans-serif; font-size: 15px; letter-spacing: normal; color: %(text)s; }
[data-window-slot="files"] nav.h-11 label.settings-edge-material input::placeholder { color: rgb(%(text_trip)s / 0.55); opacity: 1; }
[data-window-slot="files"] nav.h-11 div.settings-edge-material { background: transparent; padding: 0; gap: 2px; }
[data-window-slot="files"] nav.h-11 div.settings-edge-material > button { width: 34px; height: 34px; border-radius: 9px; box-shadow: none; }
[data-window-slot="files"] nav.h-11 div.settings-edge-material > button[aria-pressed="true"] { background: rgb(%(text_trip)s / 0.1); }
[data-window-slot="files"] .grid:has(> div > nav.lg\\:pb-5) > div:last-child { gap: 0; }
[data-window-slot="files"] .grid:has(> div > nav.lg\\:pb-5) > div:last-child > div:last-child { padding: 6px 0 0 12px; }
[data-close-surface="sheet"] { top: 11px; right: 11px; }
}
/* the App Store's header (features/app-store/components/store-header.tsx, its
   wide one; a phone's is another) as Flamingo Store's: no title, the search
   field round, 375 px wide, in the middle at the window's top, the "…"
   menu beside it, over the categories. umbrelOS folds the two rows into one as the page scrolls, which
   leaves no middle for the field: here they stay as they are, at the top,
   on the window's colour */
[data-window-slot="app-store"]:has([data-testid="store-scroll-header"]) .pt-\\(--page-top\\):has([data-testid="store-header-anchor"]) { padding-top: 0; }
[data-window-slot="app-store"]:has([data-testid="store-scroll-header"]) [data-testid="store-header-anchor"] { height: 106px; }
[data-window-slot="app-store"]:has([data-testid="store-scroll-header"]) [data-testid="store-header-anchor"][style*="36px"] { height: 50px; }
[data-testid="store-scroll-header"] > div > div:has(> h2) { opacity: 0; }
[data-testid="store-scroll-header"] > div > div:has(> .max-w-\\[200px\\]) { left: 0; right: 0; height: 38px; top: 12px; transform: none; justify-content: flex-start; padding-left: calc(50%% + min(375px, 100%% - 320px) / 2 + 8px); }
[data-testid="store-scroll-header"] button[aria-haspopup="menu"] { order: -1; }
[data-testid="store-scroll-header"] > div > div:has(> .umbrel-hide-scrollbar), [data-testid="store-scroll-header"] > div > div:has(a[aria-current]) { right: 0; transform: translateY(62px); }
[data-window-slot="app-store"] [data-testid="store-scroll-header"] div.rounded-full.max-w-\\[200px\\] { position: absolute; left: 50%%; top: 0; transform: translateX(-50%%); width: min(375px, 100%% - 320px); max-width: none; height: 38px; border-radius: 99px; padding: 0 12px; gap: 9px; background-color: rgb(%(text_trip)s / 0.1); }
[data-window-slot="app-store"] [data-testid="store-scroll-header"] div.rounded-full.max-w-\\[200px\\]:focus-within { box-shadow: 0 0 0 2px rgb(%(acc_trip)s / 0.5); }
[data-window-slot="app-store"] [data-testid="store-scroll-header"] div.rounded-full.max-w-\\[200px\\] > svg { color: %(text)s; opacity: 1; }
[data-window-slot="app-store"] [data-testid="store-scroll-header"] div.rounded-full.max-w-\\[200px\\] input { font-size: 15px; letter-spacing: normal; color: %(text)s; }
[data-window-slot="app-store"] [data-testid="store-scroll-header"] div.rounded-full.max-w-\\[200px\\] input::placeholder { color: rgb(%(text_trip)s / 0.55); opacity: 1; }
[data-window-slot="app-store"]:has([data-testid="store-scroll-header"]) [data-surface-state] { height: 112px; }
[data-window-slot="app-store"]:has([data-testid="store-header-anchor"][style*="36px"]) [data-surface-state] { height: 54px; }
[data-window-slot="app-store"]:has([data-testid="store-scroll-header"]) [data-surface-state] > button { background: %(base)s; border: none; box-shadow: none; opacity: 1; }
[data-window-slot="app-store"]:has([data-testid="store-scroll-header"]) [data-close-surface="sheet"], :has(> [data-window-slot="settings"][data-slot-mode="front"]) > [data-close-surface="sheet"], :has(> [data-slot-mode="front"] [data-testid="store-scroll-header"]) > [data-close-surface="sheet"] { top: 19px; right: 19px; }
/* Photos (features/photos) on the same plan. Its pictures run to the window's
   edges under a bar that rides down as the page is at its top: here the bar
   stays in the 46 px header, so the box they are in (placed in px from the
   window's top by listing/surface.tsx) is drawn 36 px higher, and fades out
   under the header's edge */
@media (min-width: 1024px) {
[data-window-slot="photos"] div:has(> .grid > nav.z-10) { padding: 0; gap: 0; }
[data-window-slot="photos"] div:has(> .grid > nav.z-10) > div:first-child > .min-h-11 { z-index: 20; min-height: 46px; height: 46px; width: 260px; }
[data-window-slot="photos"] h2.lg\\:text-36 { width: 260px; margin: 0; text-align: center; font-size: 15px; line-height: 20px; font-weight: 700; color: %(text)s; }
[data-window-slot="photos"] .grid:has(> nav.z-10) { margin-top: 0; grid-template-columns: 260px minmax(0, 1fr); }
[data-window-slot="photos"] .grid > nav.z-10 { height: calc(100vh - 106px); padding: 4px 8px 8px 8px; }
[data-window-slot="photos"] .grid > nav.z-10::before { content: ""; position: absolute; z-index: -1; top: -400px; bottom: -400px; left: 0; right: 0; background: %(sidebar)s; border-right: 1px solid rgb(%(text_trip)s / 0.12); }
[data-window-slot="photos"] .grid > nav.z-10 > .lg\\:-ml-2 { margin: 0 -7px 0 0; }
[data-window-slot="photos"] .grid > nav.z-10 > .lg\\:-ml-2 > [data-radix-scroll-area-viewport] { padding: 0 7px 0 0; }
[data-window-slot="photos"] .grid > nav.z-10 section { padding-right: 0; gap: 2px; }
[data-window-slot="photos"] .grid > nav.z-10 .mr-4 { margin-right: 0; }
[data-window-slot="photos"] .grid > nav.z-10 [class*="from-white/[0.04]"] { border-radius: 9px; }
[data-window-slot="photos"] .grid > nav.z-10 section > button[class*="from-white/[0.04]"] { height: 34px; padding: 0 9px; gap: 8px; border-width: 0; font-size: 15px; line-height: 20px; color: %(text)s; }
[data-window-slot="photos"] .grid > nav.z-10 section > button[aria-current="page"][class*="from-white/[0.04]"] { background: rgb(%(text_trip)s / 0.1); box-shadow: none; }
[data-window-slot="photos"] .grid > nav.z-10 .group { font-size: 15px; line-height: 20px; color: %(text)s; }
[data-window-slot="photos"] .grid > nav.z-10 .group.pr-2 { height: 34px; border-width: 0; gap: 8px; }
[data-window-slot="photos"] .grid > nav.z-10 .group.pr-2 > button:first-child { height: 34px; padding: 0 0 0 9px; }
[data-window-slot="photos"] .grid > nav.z-10 .group[role="button"] > div { height: 34px; padding: 0 9px; border-width: 0; color: %(text)s; }
[data-window-slot="photos"] .grid > nav.z-10 section > .text-11, [data-window-slot="photos"] .grid > nav.z-10 section > button:not([class*="from-white"]) { font-size: 12px; font-weight: 700; padding: 6px 10px 4px 10px; color: rgb(%(text_trip)s / 0.55); }
[data-window-slot="photos"] .grid > nav.z-10 [role="separator"] { background: rgb(%(text_trip)s / 0.15); width: auto; margin: 7px 6px; }
[data-window-slot="photos"] .umbrel-photos-column { --umbrel-photos-drop: 0px; }
[data-window-slot="photos"] nav.umbrel-photos-actions { height: 46px; min-height: 46px; margin-top: -46px; padding: 0 41px 0 12px; gap: 6px; transform: none; animation: none; }
[data-window-slot="photos"] nav.umbrel-photos-actions > .flex-col, [data-window-slot="photos"] nav.umbrel-photos-actions > h2 { display: flex; flex: 1 1 auto; flex-direction: row; align-items: center; align-self: center; justify-content: space-between; gap: 12px; height: 34px; margin: 0; padding: 0 12px; border-radius: 9px; background: rgb(%(text_trip)s / 0.1); text-shadow: none; }
[data-window-slot="photos"] nav.umbrel-photos-actions > h2, [data-window-slot="photos"] nav.umbrel-photos-actions > .flex-col h2 { font-size: 15px; line-height: 20px; font-weight: 700; color: %(text)s; }
[data-window-slot="photos"] nav.umbrel-photos-actions > .flex-col > .text-17 { flex: 0 1 auto; min-width: 0; height: 20px; line-height: 20px; }
[data-window-slot="photos"] nav.umbrel-photos-actions .settings-edge-material { height: 34px; border-radius: 9px; backdrop-filter: none; -webkit-backdrop-filter: none; background-image: none; }
[data-window-slot="photos"] nav.umbrel-photos-actions button.settings-edge-material { padding: 0 10px; background-color: transparent; font-size: 15px; font-weight: 700; color: %(text)s; }
[data-window-slot="photos"] nav.umbrel-photos-actions button.settings-edge-material.w-11 { width: 34px; padding: 0; }
[data-window-slot="photos"] nav.umbrel-photos-actions button.settings-edge-material:hover { background-color: rgb(%(text_trip)s / 0.1); }
[data-window-slot="photos"] nav.umbrel-photos-actions div.settings-edge-material:not(:has(input[placeholder])) { padding: 0; gap: 2px; background-color: transparent; }
[data-window-slot="photos"] nav.umbrel-photos-actions div.settings-edge-material:not(:has(input[placeholder])) > span[aria-hidden] { border-radius: 9px; border: none; box-shadow: none; background: rgb(%(text_trip)s / 0.1); }
[data-window-slot="photos"] nav.umbrel-photos-actions div.settings-edge-material:not(:has(input[placeholder])) > button { height: 34px; min-width: 34px; border-radius: 9px; box-shadow: none; font-weight: 700; color: %(text)s; }
[data-window-slot="photos"] nav.umbrel-photos-actions div.settings-edge-material:has(input[placeholder]) { border-radius: 99px; padding: 0 12px; gap: 9px; background-color: rgb(%(text_trip)s / 0.1); }
[data-window-slot="photos"] nav.umbrel-photos-actions div.settings-edge-material:has(input[placeholder]):focus-within { box-shadow: 0 0 0 2px rgb(%(acc_trip)s / 0.5); }
[data-window-slot="photos"] nav.umbrel-photos-actions input[placeholder] { font-size: 15px; color: %(text)s; }
[data-window-slot="photos"] nav.umbrel-photos-actions input[placeholder]::placeholder { color: rgb(%(text_trip)s / 0.55); opacity: 1; }
[data-window-slot="photos"] .umbrel-photos-column > .flex-col > div[style*="--umbrel-photos-inset"] { margin: -94px 0 0 12px; height: calc(100vh - 24px); }
[data-window-slot="photos"] .umbrel-photos-scroller { --umbrel-photos-fade-from: 76px; --umbrel-photos-fade-to: 90px; }
[data-window-slot="photos"] .umbrel-photos-map > .umbrel-material.absolute[aria-hidden] { display: none; }
[data-window-slot="photos"] .umbrel-photos-map .umbrel-material { background-color: %(base)s; }
body:has(.umbrel-photos-map) [data-window-slot="photos"] nav.umbrel-photos-actions > .flex-col, body:has(.umbrel-photos-map) [data-window-slot="photos"] nav.umbrel-photos-actions div.settings-edge-material:has(input[placeholder]) { background-color: %(card)s; }
[data-window-slot="photos"] .umbrel-photos-column > .flex-col > div[class*="lg:mt-(--umbrel-photos-drop)"], [data-window-slot="photos"] .umbrel-photos-column div[class*="lg:mt-(--umbrel-photos-drop)"] { margin: 0 12px; height: calc(100vh - 130px); }
:is([data-window-slot="photos"], [data-window-slot="files"]) .grid nav[aria-label] .group.items-stretch { gap: 0; }
:is([data-window-slot="photos"], [data-window-slot="files"]) .grid nav[aria-label] .group.items-stretch > :first-child { border-radius: 9px 0 0 9px; }
:is([data-window-slot="photos"], [data-window-slot="files"]) .grid nav[aria-label] .group.items-stretch > :last-child { border-radius: 0 9px 9px 0; }
}
/* The windows (modules/window-manager/window-host.tsx) float over the dock, as
   Machines does, where umbrelOS runs them off the bottom of the page under it:
   all four corners round, 12 px above the dock (83 px of the page's bottom).
   Files, Settings and the App Store fit themselves to the window; Photos
   measures the page, so its heights give up the same 95 px. Not on phones,
   tablets or a page too short for it: umbrelOS's sheet stays there */
@media (min-width: 1024px) and (min-height: 600px) {
.umbrel-sheet-zoom[data-window] { bottom: 95px; height: calc(100dvh - 155px - var(--safe-top)); border-radius: 15px; }
.umbrel-sheet-zoom[data-window] .umbrel-window-surface-top { border-radius: 15px; }
.umbrel-sheet-zoom[data-window] .pt-\\(--page-top\\) > .mt-4.w-full.shrink-0[style*="height"]:last-child { height: 8px; }
[data-window-slot="photos"] .grid > nav.z-10 { height: calc(100vh - 201px); }
[data-window-slot="photos"] .grid > nav.z-10::before { bottom: 0; }
[data-window-slot="photos"] .umbrel-photos-column > .flex-col > div[style*="--umbrel-photos-inset"] { height: calc(100vh - 119px); }
[data-window-slot="photos"] .umbrel-photos-column div[class*="lg:mt-(--umbrel-photos-drop)"] { height: calc(100vh - 217px); }
}
/* the bar a page keeps at its top once scrolled (providers/sheet-sticky-header.tsx)
   the window's colour, not black */
[data-surface-state] .umbrel-window-surface-top.bg-black { background: %(base)s; }
/* the back button of an app's page and of a dialog's step a flat 34 px one, as
   Adwaita's header bars'; the page's close button on the same line */
button.left-3.z-60, button.size-9.-ml-2.rounded-full { display: flex; align-items: center; justify-content: center; width: 34px; height: 34px; border-radius: 9px; }
button.left-3.z-60:hover, button.size-9.-ml-2.rounded-full:hover { background-color: rgb(%(text_trip)s / 0.1); }
@media (min-width: 1024px) {
button.left-3.z-60 { top: 15px; left: 15px; }
:has(> [data-slot-mode="front"] [data-testid="app-scroll-hero"]) > [data-close-surface="sheet"], [data-window-slot]:has([data-testid="app-scroll-hero"]) [data-close-surface="sheet"] { top: 20px; right: 20px; }
}
/* Install, Open and Update (components/progress-button.tsx) capsules, as
   Flamingo Store's */
button[data-progressing].rounded-full.rounded-full.rounded-full { border-radius: 99px; font-weight: 700; }
[data-testid="app-top"] button[data-progressing].rounded-full, [data-testid="app-scroll-hero"] button[data-progressing].rounded-full { height: 42px; padding: 0 32px; font-size: 15px; }
/* Machines (features/machines/index.tsx) a window as the others: umbrelOS
   floats its name and close button over the blurred home screen, above a
   see-through panel. Here the home screen's own things step out of the way
   (as they do for its windows), and the name, the tabs of its machines and
   the panel are one solid window under a 46 px header. A machine's screen
   keeps umbrelOS's room for it, its tabs on solid shades over the wallpaper */
.fixed.inset-0.z-30:has(> .relative > div img[src*="dock-machines"]) { background-color: transparent; backdrop-filter: none; -webkit-backdrop-filter: none; }
body:has(.fixed.inset-0.z-30:has(> .relative > div img[src*="dock-machines"])) .umbrel-home-enter { opacity: 0; }
.fixed.inset-0.z-30:has(> .relative > div img[src*="dock-machines"]) .shadow-dialog.bg-black\\/60 { background-color: %(base)s; backdrop-filter: none; -webkit-backdrop-filter: none; border-radius: 15px; }
.fixed.inset-0.z-30:has(> .relative > div img[src*="dock-machines"]) nav .settings-edge-material { height: 34px; padding: 0 12px; gap: 8px; border-radius: 9px; border-color: transparent; background-color: %(card)s; font-size: 15px; font-weight: 700; color: %(text)s; }
.fixed.inset-0.z-30:has(> .relative > div img[src*="dock-machines"]) nav .settings-edge-material.w-10 { width: 34px; padding: 0; }
.fixed.inset-0.z-30:has(> .relative > div img[src*="dock-machines"]) nav .settings-edge-material.w-10 > svg { width: 16px; height: 16px; }
.fixed.inset-0.z-30:has(> .relative > div img[src*="dock-machines"]) nav .settings-edge-material:hover { background-color: %(hover)s; }
.fixed.inset-0.z-30:has(> .relative > div img[src*="dock-machines"]) nav .settings-edge-material[aria-current="page"] { background-color: %(chosen)s; }
@media (min-width: 768px) and (min-height: 500px) {
.fixed.inset-0.z-30:has(> .relative > div img[src*="dock-machines"]):has(.shadow-dialog.bg-black\\/60) > .relative { padding-top: 60px; }
.fixed.inset-0.z-30:has(> .relative > div img[src*="dock-machines"]):has(.shadow-dialog.bg-black\\/60) > .relative > div:first-child { position: relative; z-index: 1; gap: 0; margin-top: 0; margin-bottom: -20px; border-radius: 15px 15px 0 0; background: %(base)s; box-shadow: inset 1px 0 rgb(%(text_trip)s / 0.12), inset -1px 0 rgb(%(text_trip)s / 0.12), inset 0 1px rgb(%(text_trip)s / 0.12); }
.fixed.inset-0.z-30:has(> .relative > div img[src*="dock-machines"]):has(.shadow-dialog.bg-black\\/60) > .relative > div:first-child > div:first-child { position: relative; height: 46px; margin: 0; justify-content: center; }
.fixed.inset-0.z-30:has(> .relative > div img[src*="dock-machines"]):has(.shadow-dialog.bg-black\\/60) > .relative > div:first-child > div:first-child img, .fixed.inset-0.z-30:has(> .relative > div img[src*="dock-machines"]):has(.shadow-dialog.bg-black\\/60) > .relative > div:first-child > div:first-child h1 ~ p { display: none; }
.fixed.inset-0.z-30:has(> .relative > div img[src*="dock-machines"]):has(.shadow-dialog.bg-black\\/60) > .relative > div:first-child h1 { font-size: 15px; line-height: 20px; font-weight: 700; }
.fixed.inset-0.z-30:has(> .relative > div img[src*="dock-machines"]):has(.shadow-dialog.bg-black\\/60) > .relative > div:first-child > div:first-child > button { position: absolute; top: 11px; right: 11px; }
.fixed.inset-0.z-30:has(> .relative > div img[src*="dock-machines"]):has(.shadow-dialog.bg-black\\/60) > .relative > div:first-child > div:nth-child(2) { padding: 0 12px 8px 12px; }
.fixed.inset-0.z-30:has(> .relative > div img[src*="dock-machines"]):has(.shadow-dialog.bg-black\\/60) > .relative > div:first-child nav { margin: 0; justify-content: safe center; }
.fixed.inset-0.z-30:has(> .relative > div img[src*="dock-machines"]):has(.shadow-dialog.bg-black\\/60) nav .settings-edge-material:not([aria-current="page"]):not(:hover) { background-color: transparent; }
.fixed.inset-0.z-30:has(> .relative > div img[src*="dock-machines"]):has(.shadow-dialog.bg-black\\/60) .shadow-dialog.bg-black\\/60 { border-radius: 0 0 15px 15px; box-shadow: inset 1px 0 rgb(%(text_trip)s / 0.12), inset -1px 0 rgb(%(text_trip)s / 0.12), inset 0 -1px rgb(%(text_trip)s / 0.12), 0 4px 24px rgb(0 0 0 / 0.36); }
}
/* its buttons, fields and choices 9 px round, as Adwaita's */
.fixed.inset-0.z-30:has(> .relative > div img[src*="dock-machines"]) .inline-flex.rounded-full, .fixed.inset-0.z-30:has(> .relative > div img[src*="dock-machines"]) input.rounded-full, .fixed.inset-0.z-30:has(> .relative > div img[src*="dock-machines"]) button.rounded-full.border, .fixed.inset-0.z-30:has(> .relative > div img[src*="dock-machines"]) .rounded-full.border-hpx, .fixed.inset-0.z-30:has(> .relative > div img[src*="dock-machines"]) button.rounded-full.h-9, .fixed.inset-0.z-30:has(> .relative > div img[src*="dock-machines"]) button.rounded-full.h-11 { border-radius: 9px; }
.fixed.inset-0.z-30:has(> .relative > div img[src*="dock-machines"]) .inline-flex.rounded-full { border-color: transparent; }
/* the buttons beside a machine's screen solid, as its tabs: they lie on the
   bare wallpaper */
.fixed.inset-0.z-30:has(> .relative > div img[src*="dock-machines"]) .settings-edge-material.size-10.flex { background-color: %(base)s; border-color: transparent; border-radius: 9px; color: %(text)s; }
.fixed.inset-0.z-30:has(> .relative > div img[src*="dock-machines"]) .settings-edge-material.size-10.flex:hover { background-color: %(hover)s; }
.fixed.inset-0.z-30:has(> .relative > div img[src*="dock-machines"]) .settings-edge-material.size-10.flex.bg-white\\/20 { background-color: %(chosen)s; }
.fixed.inset-0.z-30:has(> .relative > div img[src*="dock-machines"]) .settings-edge-material.size-10.flex:disabled { opacity: 1; }
.fixed.inset-0.z-30:has(> .relative > div img[src*="dock-machines"]) .settings-edge-material.size-10.flex:disabled > svg { opacity: 0.4; }
/* Notices (components/ui/toast.tsx) solid, in the page's own letters */
[data-sonner-toaster] { font-family: "Adwaita Sans", sans-serif; }
[data-sonner-toast].umbrel-material { background: %(card)s; backdrop-filter: none; -webkit-backdrop-filter: none; color: %(text)s; }
[data-sonner-toast] [data-button] { border-radius: 9px; }
/* Settings (routes/settings) on the same plan as Files: the device's half a
   darker sidebar with "Settings" over its middle in a 46 px header, the
   filters and the search in the header's other half */
@media (min-width: 1024px) {
[data-window-slot="settings"] div:has(> .contents) { padding: 0 24px 0 0; gap: 0; }
[data-window-slot="settings"] .contents > div:has(> h2) { position: relative; z-index: 2; padding: 0; gap: 0; height: 62px; width: 310px; flex: none; justify-content: center; }
[data-window-slot="settings"] .contents > div > h2 { font-size: 15px; line-height: 20px; letter-spacing: normal; font-weight: 700; text-align: center; color: %(text)s; }
[data-window-slot="settings"] .grid:has(> aside) { grid-template-columns: 310px minmax(0, 1fr); gap: 24px; }
[data-window-slot="settings"] .grid > aside { position: relative; margin-left: 0; width: 100%%; }
[data-window-slot="settings"] .grid > aside::before { content: ""; position: absolute; z-index: -1; top: -400px; bottom: -400px; left: 0; right: 0; background: %(sidebar)s; border-right: 1px solid rgb(%(text_trip)s / 0.12); }
[data-window-slot="settings"] .grid > aside { z-index: 1; }
[data-window-slot="settings"] .grid > aside .lg\\:pr-\\[34px\\] { padding: 6px 12px 96px 12px; }
[data-window-slot="settings"] .grid > aside .mr-\\[22px\\] { margin-right: 2px; }
[data-window-slot="settings"] .grid > aside h2 { font-family: "Adwaita Sans", sans-serif; letter-spacing: normal; font-weight: 700; color: %(text)s; }
[data-window-slot="settings"] .grid > aside .lg\\:translate-x-2 { translate: 3px 0; }
[data-window-slot="settings"] .grid > main { margin-top: -62px; height: calc(100%% + 62px); }
[data-window-slot="settings"] [data-testid="settings-controls-rail"] { flex-direction: column-reverse; flex-wrap: nowrap; align-items: center; gap: 10px; margin: 0; padding: 12px 0 8px 0; }
[data-window-slot="settings"] [data-testid="settings-controls-rail"] label { width: min(375px, 100%% - 90px); height: 38px; margin: 0; padding: 0 12px; gap: 9px; border-radius: 99px; background-color: rgb(%(text_trip)s / 0.1); }
[data-window-slot="settings"] [data-testid="settings-controls-rail"] label:focus-within { box-shadow: 0 0 0 2px rgb(%(acc_trip)s / 0.5); }
[data-window-slot="settings"] [data-testid="settings-controls-rail"] label > svg { color: %(text)s; }
[data-window-slot="settings"] [data-testid="settings-controls-rail"] label input { font-size: 15px; letter-spacing: normal; color: %(text)s; }
[data-window-slot="settings"] [data-testid="settings-controls-rail"] label input::placeholder { color: rgb(%(text_trip)s / 0.55); opacity: 1; }
[data-window-slot="settings"] [data-testid="settings-controls-rail"] > .settings-edge-material:not(label) { height: 34px; max-width: 100%%; padding: 0; gap: 6px; border-radius: 9px; background: transparent; }
[data-window-slot="settings"] [data-testid="settings-controls-rail"] > .settings-edge-material:not(label) > span { border-radius: 9px; border: none; box-shadow: none; background: rgb(%(text_trip)s / 0.1); }
[data-window-slot="settings"] [data-testid="settings-controls-rail"] > .settings-edge-material:not(label) > button { height: 34px; padding: 0 12px; gap: 8px; border-radius: 9px; font-size: 15px; line-height: 20px; letter-spacing: normal; font-weight: 700; color: %(text)s; }
[data-window-slot="settings"] [data-testid="settings-controls-rail"] > .settings-edge-material:not(label) > button > span { opacity: 1; line-height: 20px; }
[data-window-slot="settings"] [data-testid="settings-controls-rail"] > .settings-edge-material:not(label) > button:hover { background-color: rgb(%(text_trip)s / 0.07); }
}
/* no glows, reflections or sheens: the blurred copies umbrelOS lays behind
   icons, pictures and progress, the mirrored icon under a store tile, the
   light behind the welcome cards and the search's orb, haloed text */
.absolute.blur-xl, .absolute.blur-2xl, .absolute.blur-3xl, .absolute.blur-\\[22px\\], .absolute.blur-\\[6px\\], .blur-\\[72px\\],
.blur-\\[2px\\]:has(.-scale-y-100), circle.blur-\\[2px\\], path.blur-\\[2px\\],
.absolute.bg-cover[style*="blur(16px)"], [aria-hidden][style*="radial-gradient(closest-side"],
.cmdk-orb-stage > [aria-hidden], .cmdk-aura, .cmdk-glyph-glow { display: none; }
[class*="shadow-[0_0_14px"] { --tw-shadow: 0 0 transparent; }
[style*="text-shadow"] { text-shadow: none; }
.after\\:rounded-24::after { border-radius: 12px; }
/* Live Usage: matte. The home screen's widget, its three numbers on the card
   itself, no pill under each; the window's cards one flat shade, the chosen
   one of the accent, and their charts filled flat */
.w-expanded\\:rounded-full[class*="from-white/[0.03]"] { background: none; box-shadow: none; border-color: transparent; }
.bg-linear-to-b.from-brand\\/15 { background: rgb(%(acc_trip)s / 0.12); }
.bg-linear-to-b.from-white\\/5.to-transparent { background: rgb(%(text_trip)s / 0.04); }
.recharts-area-area { fill: rgb(%(text_trip)s / 0.06); }
/* (the App Store's own dialogs set theirs lighter; and under every one's
   border, the card, not what is behind it) */
.umbrel-app-store-modal { --material-tint-opacity: 1; --material-brightness: 100%%; }
.umbrel-material { background-clip: border-box; }
/* Adwaita Sans everywhere, at its own spacing: umbrelOS sets Inter tight
   (-0.03em on the page, a class per size on top). By its own classes, so a
   document shown in Files keeps its author's; code and the terminal keep
   theirs; the account's letter and the sign-in's dots, in faces of their own
   there, follow */
html, body, button, input, textarea, select, [class*="tracking-"], .lyric-row { letter-spacing: normal; }
[style*="Instrument Serif"], [style*="SF Pro Rounded"] { font-family: "Adwaita Sans", sans-serif; letter-spacing: normal; }
/* umbrelOS's white, the style's text colour: Tailwind works out every shade of
   it (text-white/60, the icons, the faint fills) from this one value. Its
   near-whites (75 and up: titles, names) are the colour itself, as
   Adwaita's; what is filled with plain white (a document's page, a switch's
   knob) stays white */
html { --color-white: %(text)s; }
.bg-white { background-color: #ffffff; }
.decoration-white\\/30, .text-white\\/75, .text-white\\/80, .text-white\\/85, .text-white\\/90, .text-white\\/95 { color: %(text)s; }
/* the wallpaper in the style's colours: the layer umbrelOS keeps over it to
   dim it for Increase Contrast (providers/wallpaper.tsx) shown always, as the
   style's background over the picture's lightness (the owner's, 2027-01-01) */
div[data-wallpaper-layer].bg-black\\/50 { display: block; background-color: %(base)s; mix-blend-mode: color; opacity: 0.85; }
/* the home screen's widgets themselves: a card (widgets/shared/shared.tsx) */
.shadow-widget-drop { background-color: %(base)s; }
/* Settings' lists: their first and last rows rounded as the list, 12 px */
.settings-list-row:first-child { border-top-left-radius: 12px; border-top-right-radius: 12px; }
.settings-list-row:last-child { border-bottom-left-radius: 12px; border-bottom-right-radius: 12px; }
/* the widgets' inner cells: flat, a shade of the card (widgets/shared/glass-cell.ts) */
[class*="from-white/[0.03]"] { background: %(card)s; }
/* no glow under the titles; the home screen's greeting (modules/desktop/
   header.tsx) a drop shadow instead, to read over any wallpaper (a filter:
   its letters may be the brand's gradient, clipped to them) */
h1, h2 { text-shadow: none; }
h1.text-center.leading-tight.font-bold { filter: drop-shadow(0 1px 3px rgb(0 0 0 / 0.28)) drop-shadow(0 2px 12px rgb(0 0 0 / 0.22)); }
/* buttons (components/ui/button.tsx): Adwaita's, no border, the text's
   colour at a tenth, more under the pointer */
.inline-flex.items-center.justify-center.font-medium:not(.bg-brand) { border-color: transparent; box-shadow: none; background-color: rgb(%(text_trip)s / 0.1); }
.inline-flex.items-center.justify-center.font-medium:not(.bg-brand):hover { background-color: rgb(%(text_trip)s / 0.15); }
/* the App Store's "…" and its cards: flat, no edge or shadow */
.settings-edge-material { box-shadow: none; border-color: transparent; }
.settings-edge-material.rounded-full { border-radius: 9px; background-color: rgb(%(text_trip)s / 0.1); }
/* toolbar buttons (Files' Folder and Upload) as Adwaita's buttons; the tab
   bars (Settings' All, Account…) as Adwaita's toggle groups, 11 px around
   their 9 px toggles */
button.settings-edge-material { border-radius: 9px; background-color: rgb(%(text_trip)s / 0.1); }
button.settings-edge-material:hover { background-color: rgb(%(text_trip)s / 0.15); }
div.settings-edge-material.p-1 { border-radius: 11px; background-color: rgb(%(text_trip)s / 0.08); }
/* fields: Adwaita's entries, 9 px, a shade of the text's colour, no edge */
.rounded-full:has(> input:not([type=checkbox]):not([type=radio])), .rounded-full:has(> svg + input) { border-radius: 9px; border-color: transparent; box-shadow: none; background-color: rgb(%(text_trip)s / 0.08); }
/* sidebars (Files): rows 6 px, the chosen one a shade of the text's colour, no edge */
[class*="from-white/[0.04]"] { border-radius: 6px; }
[class*="from-white/[0.04]"].border-white\\/6 { background: rgb(%(text_trip)s / 0.1); border-color: transparent; box-shadow: none; }
/* Settings' row icons: as GNOME Settings' symbolic icons, in the text's
   colour on no tile (routes/settings/_components/list-row.tsx; the tile's colour is
   index.css's .settings-list-icon) */
.settings-list-icon { background: none; box-shadow: none; border-color: transparent; }
.settings-list-icon > svg, .settings-list-icon > img { width: 20px; height: 20px; }
.settings-list-icon svg, .settings-list-icon svg * { color: %(text)s; }
.settings-list-icon img { filter: %(text_filter)s; }
/* the primary button: the accent, its text Adwaita's accent foreground */
.bg-brand { background-color: %(acc)s; }
.bg-brand, .bg-brand * { color: %(acc_fg)s; }
/* cards and rows on the surfaces */
.bg-white\\/5, .bg-white\\/6, .bg-white\\/4 { background-color: %(card)s; }
::selection { background-color: rgb(%(acc_trip)s / 0.35); }
""" % {"text": text, "base": base, "flat": flat, "acc": acc, "acc_fg": p["accent_fg"], "card": card,
       "acc_trip": trip(acc), "text_trip": trip(text), "text_filter": css_filter(text),
       "sidebar": mix(base, "#000000", 0.28), "hover": mix(base, text, 0.12), "chosen": mix(base, text, 0.18)}
        # (and the addresses it is reached at besides umbrel.local: an IP
        # address or a name of the owner's, settings.conf umbrel_hosts)
        sites = self.UMBREL_SITES + "".join(', url-prefix("http://%s/"), url-prefix("https://%s/")' % (h, h)
                                            for h in conf_all().get("umbrel_hosts", "").split(",")
                                            if re.fullmatch(r"[\w.:-]+", h.strip() or "-") and h.strip())
        # (the folders' rules carry data: addresses, whose ";" important()
        # would split: their !important written here)
        return "\n/* %s: umbrelOS, Flamingo's */\n@-moz-document %s {\n%s\n%s\n}\n" % (
            MARK, sites, self.important(body), self.umbrel_folders(text, acc))

    @staticmethod
    def icon_uri(rels):
        """The first of these icons (relative to an icons folder: the user's,
        then every XDG data folder's) as a data: address, or None"""
        import base64
        roots = [os.path.join(HOME, ".local", "share", "icons")] + [
            os.path.join(d, "icons") for d in (os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":") if d]
        for rel in rels:
            for r in roots:
                f = os.path.join(r, rel)
                if os.path.isfile(f):
                    with open(f, "rb") as fh:
                        data = fh.read()
                    kind = "image/svg+xml" if f.endswith(".svg") else "image/png"
                    return "data:%s;base64,%s" % (kind, base64.b64encode(data).decode())
        return None

    def umbrel_folders(self, text, acc):
        """umbrelOS Files' folders (its FolderIcon, an SVG of viewBox 0 0 57 50)
        drawn with Flamingo's folder; the sidebar's as Adwaita's symbolic one"""
        out = []
        # the glyph umbrelOS lays over a home's own folders, by its viewBox
        # (embedded-overlay-icons.tsx) → the theme's icon with that glyph
        kinds = [("0 0 26 30", ("folder-documents",)), ("0 0 29 29", ("folder-download",)),
                 ("0 0 30 30", ("folder-pictures", "folder-images")), ("0 0 32 28", ("folder-videos", "folder-video"))]
        box = 'svg[viewBox="0 0 57 50"]'
        def full(*names):
            return self.icon_uri([f % n for f in ("Flamingo-Tinted/256x256/places/%s.png", "Flamingo-Tinted/scalable/places/%s.svg",
                                                  "Adwaita/scalable/places/%s.svg") for n in names])
        folder = full("folder")
        if folder:
            out.append('%s { background: url("%s") center / contain no-repeat !important; }' % (box, folder))
            out.append('%s > g, %s > defs { display: none !important; }' % (box, box))
            for vb, names in kinds:
                u = full(*names)
                if u:
                    out.append('%s:has(~ * svg[viewBox="%s"]) { background-image: url("%s") !important; }' % (box, vb, u))
                    out.append('%s ~ * svg[viewBox="%s"] { display: none !important; }' % (box, vb))
        def symbolic(*names):
            dirs = ("places", "actions", "devices", "status", "apps", "categories", "mimetypes", "legacy")
            return self.icon_uri(["Adwaita/symbolic/%s/%s.svg" % (d, n) for n in names for d in dirs])
        # the sidebar's other rows, by their place in it (features/files/
        # components/sidebar): Home, Recents, Apps, Machines; Network devices,
        # Cloud; Trash, Rewind: Adwaita's symbolic icons in the text's colour
        # (not in Photos, whose sidebar is built of the same pieces)
        nav = 'nav:not([data-window-slot="photos"] *)'
        rows = [(nav + " section:first-child > :nth-child(1)", ("user-home-symbolic",)),
                (nav + " section:first-child > :nth-child(2)", ("document-open-recent-symbolic",)),
                (nav + " section:first-child > :nth-child(3)", ("view-app-grid-symbolic", "view-grid-symbolic")),
                (nav + " section:first-child > :nth-child(4)", ("computer-symbolic",)),
                (nav + ' section:first-child ~ section[aria-label=""]:not(:last-of-type)', ("network-workgroup-symbolic", "network-server-symbolic")),
                (nav + ' section:first-child ~ section[aria-label=""]:last-of-type', ("weather-overcast-symbolic", "folder-remote-symbolic")),
                (nav + " > .pt-2 > .mt-2", ("document-revert-symbolic", "edit-undo-symbolic"))]
        for sel, names in rows:
            u = symbolic(*names)
            if not u:
                continue
            # (the row's own button only, not its "+")
            btn = "%s button:first-child" % sel
            ic = "%s :is(svg, img)" % btn
            out.append('%s { background: %s !important; -webkit-mask: url("%s") center / 16px no-repeat !important; mask: url("%s") center / 16px no-repeat !important; object-position: -9999px 0 !important; }' % (ic, text, u, u))
            out.append("%s svg > * { display: none !important; }" % btn)
            out.append("%s svg ~ svg { display: none !important; }" % btn)
        # Trash: a can drawn at 70 x 74, scaled down and pulled into its row.
        # Only the closed row's (its classes say so): the card it opens into
        # under the pointer keeps the can with what is in it
        trash = symbolic("user-trash-symbolic")
        if trash:
            can = "nav > .pt-2 button > .mt-\\[-18px\\].ml-\\[-16px\\]"
            out.append('%s { width: 20px !important; height: 20px !important; margin: 8px 0 0 9px !important; transform: none !important; background: %s !important; -webkit-mask: url("%s") center / 16px no-repeat !important; mask: url("%s") center / 16px no-repeat !important; }' % (can, text, trash, trash))
            out.append("%s > * { display: none !important; }" % can)
            out.append("nav > .pt-2 button > .mt-\\[10px\\] { margin: 10px 0 0 7px !important; }")
        # the App Store's categories (public/assets/app-store/categories/
        # NAME.webp, 3D pictures): Adwaita's symbolic icons in the text's
        # colour, 16 px in the row of them, as large as the picture on a
        # category's own page. Adwaita has no coin: Bitcoin's is drawn here,
        # in its manner (16 px, 2 px lines)
        import base64
        coin = ("<svg xmlns='http://www.w3.org/2000/svg' width='16' height='16' viewBox='0 0 16 16' fill='none' stroke='#222' stroke-width='2'>"
                "<circle cx='8' cy='8' r='7'/><path stroke-width='1.5' stroke-linejoin='round' d='M6.25 5.25V10.75H8.75A1.4 1.4 0 0 0 8.75 8H6.25H8.25A1.4 1.4 0 0 0 8.25 5.25ZM7.5 3.5V5M7.5 11V12.5'/></svg>")
        cats = {"discover": ("find-location-symbolic",), "all": ("view-app-grid-symbolic",),
                "files": ("folder-documents-symbolic",), "ai": ("applications-science-symbolic",),
                "media": ("applications-multimedia-symbolic", "video-x-generic-symbolic"),
                "finance": ("accessories-calculator-symbolic",), "networking": ("network-wireless-symbolic", "network-wireless-signal-excellent-symbolic"),
                "automation": ("user-home-symbolic",), "social": ("system-users-symbolic",),
                "developer": ("utilities-terminal-symbolic",), "crypto": ("dialog-password-symbolic",),
                "bitcoin": ()}
        for cat, names in cats.items():
            u = symbolic(*names) if names else "data:image/svg+xml;base64," + base64.b64encode(coin.encode()).decode()
            if u:
                out.append('img[src*="/app-store/categories/%s."] { background: %s !important; -webkit-mask: url("%s") center / contain no-repeat !important; mask: url("%s") center / contain no-repeat !important; object-position: -9999px 0 !important; }' % (cat, text, u, u))
        out.append('a > img[src*="/app-store/categories/"], span > img[src*="/app-store/categories/"] { width: 16px !important; height: 16px !important; }')
        out.append('header > img[src*="/app-store/categories/"] { width: 48px !important; height: 48px !important; margin: 4px !important; }')
        # every close button (RiCloseCircleFill, a disc with its cross cut
        # out): Adwaita's window button, a circle in a tenth of the text's
        # colour and its cross in the text's colour
        cross = self.icon_uri(["Adwaita/symbolic/ui/window-close-symbolic.svg", "Adwaita/symbolic/actions/window-close-symbolic.svg"])
        if cross:
            svg = base64.b64decode(cross.split(",", 1)[1]).decode()
            svg = re.sub(r"#[0-9a-fA-F]{6}\b|#[0-9a-fA-F]{3}\b", text, svg)
            if text not in svg:
                svg = svg.replace("<svg", '<svg fill="%s"' % text, 1)
            cross = "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()
            x = 'svg:has(> path[d*="12 10.5858L9.17157 7.75736"])'
            tt = "%d %d %d" % rgb(text)
            out.append('%s { opacity: 1 !important; border-radius: 50%% !important; background: url("%s") center / 66.7%% no-repeat rgb(%s / 0.1) !important; }' % (x, cross, tt))
            out.append(':is(button, [role="button"]):hover > %s { background-color: rgb(%s / 0.15) !important; }' % (x, tt))
            out.append("%s > path { display: none !important; }" % x)
        # every way back: Adwaita's own arrow in the text's colour. An app's
        # page (app-hero.tsx: an arrow cut out of a disc), Files' back and
        # forward, the steps of Settings' and the storage setup's dialogs
        # (Tabler's chevron; not the carousels', which has a next beside it)
        # and the backups' (Lucide's arrow)
        back, fwd = symbolic("go-previous-symbolic"), symbolic("go-next-symbolic")
        walk = '[data-window-slot="files"] nav.h-11 > .shrink-0 > div > button:nth-child(%d) > svg'
        ways = [(back, ", ".join(("button.left-3.z-60 > svg", walk % 1,
                                  ':is(a, button):not(:has(+ button)) > svg:first-child:has(> path[d="M15 6l-6 6l6 6"])',
                                  ':is(button, [role="button"]).inline-flex.items-center.justify-center > svg.lucide-arrow-left'))),
                (fwd, walk % 2)]
        for u, sel in ways:
            if u:
                out.append(':is(%s) { opacity: 1 !important; background: %s !important; -webkit-mask: url("%s") center / 16px no-repeat !important; mask: url("%s") center / 16px no-repeat !important; }' % (sel, text, u, u))
                out.append(":is(%s) > * { display: none !important; }" % sel)
        # Settings' tabs (their order: SETTINGS_FILTER_IDS): an icon before
        # each name, as Adwaita's view switcher's
        tabs = '[data-window-slot="settings"] [data-testid="settings-controls-rail"] > .settings-edge-material:not(label) > button'
        for n, names in enumerate((("view-app-grid-symbolic",), ("avatar-default-symbolic", "system-users-symbolic"),
                                   ("drive-harddisk-symbolic",), ("preferences-system-symbolic", "computer-symbolic"),
                                   ("applications-engineering-symbolic", "help-browser-symbolic")), 1):
            u = symbolic(*names)
            if u:
                out.append('@media (min-width: 1024px) { %s:nth-of-type(%d)::before { content: "" !important; flex: none !important; width: 16px !important; height: 16px !important; position: relative !important; z-index: 10 !important; background: %s !important; -webkit-mask: url("%s") center / 16px no-repeat !important; mask: url("%s") center / 16px no-repeat !important; } }' % (tabs, n, text, u, u))
        # Photos' sidebar, by its rows' order (features/photos/components/
        # sidebar/index.tsx): the library's, then the utilities'; its sources
        # by their pictures' names
        side = '[data-window-slot="photos"] .grid > nav.z-10'
        lib = ("folder-pictures-symbolic", "user-bookmarks-symbolic", "emote-love-symbolic", "system-users-symbolic",
               "mark-location-symbolic", "camera-photo-symbolic", "folder-videos-symbolic", "view-conceal-symbolic", "user-trash-symbolic")
        util = ("media-record-symbolic", "orientation-landscape-symbolic", "applets-screenshooter-symbolic", "web-browser-symbolic")
        pics = [("%s section:nth-of-type(1) > button:nth-of-type(%d) > span:first-child > svg" % (side, n), i) for n, i in enumerate(lib, 1)]
        pics += [("%s section:nth-of-type(3) > button:nth-of-type(%d) > span:first-child > svg" % (side, n), i) for n, i in enumerate(util, 1)]
        pics += [('%s img[src*="%s"]' % (side, src), i) for src, i in (
            ("sources-icon", "drive-multidisk-symbolic"), ("umbrel-ios", "computer-symbolic"), ("iphone-icon", "phone-symbolic"),
            ("android-phone-icon", "phone-symbolic"), ("external-storage-icon", "drive-harddisk-usb-symbolic"), ("nas-icon", "network-server-symbolic"))]
        for sel, name in pics:
            u = symbolic(name)
            if u:
                out.append('%s { width: 20px !important; height: 20px !important; border-radius: 0 !important; background: %s !important; -webkit-mask: url("%s") center / 16px no-repeat !important; mask: url("%s") center / 16px no-repeat !important; object-position: -9999px 0 !important; }' % (sel, text, u, u))
                if sel.endswith("svg"):
                    out.append("%s > * { display: none !important; }" % sel)
        # the path field: a house before it at home, as Flamingo Files'
        home = symbolic("user-home-symbolic")
        if home:
            out.append('@media (min-width: 1024px) { [data-window-slot="files"]:has(nav section:first-child > :first-child [aria-current="page"]) nav.h-11 > .flex-col::before { content: "" !important; flex: none !important; width: 16px !important; height: 16px !important; margin-right: -6px !important; background: %s !important; -webkit-mask: url("%s") center / 16px no-repeat !important; mask: url("%s") center / 16px no-repeat !important; } }' % (text, home, home))
        # Settings' Smart Search: its glass orb (smart-search-orb.tsx, the only
        # row icon of viewBox 0 0 30 30) a magnifying glass, as the other rows'
        find = symbolic("system-search-symbolic", "edit-find-symbolic")
        if find:
            orb = '.settings-list-icon > svg[viewBox="0 0 30 30"]'
            out.append('%s { scale: none !important; background: %s !important; -webkit-mask: url("%s") center / 18px no-repeat !important; mask: url("%s") center / 18px no-repeat !important; }' % (orb, text, find, find))
            out.append("%s > * { display: none !important; }" % orb)
            # and the one in the windows' search fields (Files, the App Store,
            # Settings: two icon sets' there), the same for all three
            fields = ':is([data-window-slot="files"] nav.h-11 label, [data-window-slot="photos"] nav.umbrel-photos-actions div:has(> input[placeholder]), [data-testid="settings-controls-rail"] label, [data-testid="store-scroll-header"] .max-w-\\[200px\\]) > svg'
            out.append('%s { flex: none !important; width: 16px !important; height: 16px !important; opacity: 1 !important; background: %s !important; -webkit-mask: url("%s") center / 16px no-repeat !important; mask: url("%s") center / 16px no-repeat !important; }' % (fields, text, find, find))
            out.append("%s > * { display: none !important; }" % fields)
        sym = self.icon_uri(["Adwaita/symbolic/places/folder-symbolic.svg", "Adwaita/scalable/places/folder-symbolic.svg"])
        if sym:
            out.append('nav svg[viewBox="0 0 57 50"] { background: %s !important; -webkit-mask: url("%s") center / 16px no-repeat !important; mask: url("%s") center / 16px no-repeat !important; }' % (text, sym, sym))
            for vb, names in kinds:
                u = symbolic(*[n + "-symbolic" for n in names])
                if u:
                    out.append('nav %s:has(~ * svg[viewBox="%s"]) { background: %s !important; -webkit-mask-image: url("%s") !important; mask-image: url("%s") !important; }' % (box, vb, text, u, u))
        return "\n".join(out)

    def sites(self):
        """Every site it styles, by name: [(id, name)]. Catppuccin's (the
        folder's style's @name, less "Catppuccin"), YouTube's DeepDark in
        place of Catppuccin's, Plex's theme.park and umbrelOS."""
        src = os.path.join(THEMES, self.THEME, "styles")
        out = {"plex": "Plex", "umbrel": "umbrelOS", "amazon": "Amazon", "ebay": "eBay", "keepa": "Keepa"}
        try:
            dirs = sorted(os.listdir(src))
        except OSError:
            dirs = []
        for d in dirs:
            meta = read(os.path.join(src, d, "catppuccin.user.less")) or ""
            m = re.search(r"@name\s+(.*)", meta)
            if not meta:
                continue
            name = re.sub(r"\s*Catppuccin\s*$", "", m.group(1).strip()) if m else d
            out[d] = name or d
        import selfhosted
        out.update((i, a[0]) for i, a in selfhosted.APPS.items() if a[0])
        return sorted(out.items(), key=lambda kv: kv[1].casefold())

    @staticmethod
    def off():
        """settings.conf's websites_off: the sites left as they are"""
        return set(x for x in conf_all().get("websites_off", "").split(",") if x)

    @staticmethod
    def important(css):
        """Every declaration !important: theme.park is written to be the
        page's own CSS (a proxy, Stylus), and in userContent.css, a user
        sheet, a plain declaration loses to the page's: Plex kept its own
        greys (2026-12-18)."""
        css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
        def leaf(m):
            out = []
            for d in m.group(1).split(";"):
                if ":" in d and "!important" not in d:
                    d = d.rstrip() + " !important"
                out.append(d)
            return "{" + ";".join(out) + "}"
        return re.sub(r"\{([^{}]*)\}", leaf, css)

    def extras(self, p):
        """The other styles, for userstyles.cjs; and what changes them (for the key)."""
        d = theme_source(self.DEEPDARK, self.DEEPDARK_REPO, check=self.DEEPDARK_FILE)
        if not d:
            return [], ""
        c = self.palette(p)
        bg, fg = p["bg"], p["fg"]
        x = {"file": os.path.join(d, self.DEEPDARK_FILE), "replaces": "youtube", "append": self.DEEPDARK_RULES,
             "vars": {"stylus-deepdark-style": '"Custom"', "mainColor": p["accent"], "mainBackground": bg,
                      "secondBackground": mix(bg, fg, 0.06), "hoverBackground": c["surface0"], "mainText": fg,
                      "dimmerText": c["subtext0"], "colorShadow": "rgba(0, 0, 0, .3)" if p["dark"] else "rgba(0, 0, 0, .1)",
                      "scrollbar_track": c["surface1"]}}
        return [x], json.dumps(x) + theme_version(d)

    @staticmethod
    def palette(p):
        """Catppuccin's 26 colours, the style's: its layers as Catppuccin
        spaces them from base to text (mocha's steps, latte's on a light
        style), its colours from the style's hues."""
        bg, fg, dark = p["bg"], p["fg"], p["dark"]
        steps = ([0.11, 0.22, 0.33, 0.446, 0.555, 0.669, 0.777, 0.89] if dark else
                 [0.215, 0.31, 0.4, 0.51, 0.61, 0.7, 0.8, 0.9])
        names = ["surface0", "surface1", "surface2", "overlay0", "overlay1", "overlay2", "subtext0", "subtext1"]
        c = {n: mix(bg, fg, t) for n, t in zip(names, steps)}
        c.update(base=bg, text=fg,
                 mantle=mix(bg, "#000000", 0.2) if dark else mix(bg, fg, 0.055),
                 crust=mix(bg, "#000000", 0.43) if dark else mix(bg, fg, 0.117))
        red, green, yellow, blue, purple, orange = (pick(p, h) for h in ("red", "green", "yellow", "blue", "purple", "orange"))
        c.update(red=red, green=green, yellow=yellow, blue=blue, mauve=purple, peach=orange,
                 maroon=mix(red, orange, 0.25), pink=mix(purple, red, 0.45),
                 flamingo=mix(red, fg, 0.6), rosewater=mix(red, fg, 0.72),
                 teal=mix(green, blue, 0.45), sky=mix(blue, green, 0.3), sapphire=mix(blue, green, 0.15),
                 lavender=mix(blue, purple, 0.4))
        # (a palette's own colours of those names, as they are)
        for k, v in (p.get("named") or {}).items():
            if k in c and k not in ("base", "text") and re.match(r"^#[0-9a-fA-F]{6}$", v or ""):
                c[k] = v
        # (the accent under a name of its own: a style's own @accent would be
        # read for it, once the styles' accentColor names it)
        c["flamingo-accent"] = p["accent"]
        return c

    def lib(self, src, p, state):
        """Catppuccin's library with the style's palette in the flavour used (mocha, latte on a light style)."""
        text = read(os.path.join(src, "lib", "std", "v1.less")) or ""
        flav = "mocha" if p["dark"] else "latte"
        c = self.palette(p)
        cache = state.setdefault("filters", {})
        filt = {}
        for k, v in c.items():
            if v not in cache:
                cache[v] = css_filter(v)
            filt[k] = cache[v]
        for name, val in (("catppuccin", c), ("catppuccin-filters", filt)):
            body = " ".join("@%s: %s;" % kv for kv in val.items())
            text = re.sub(r"(@%s:\s*\{.*?\n\s*@%s:\s*)\{[^}]*\};" % (re.escape(name), flav),
                          lambda m: m.group(1) + "{ " + body + " };", text, count=1, flags=re.S)
            # (the other flavours, which a few styles read for their inverse
            # (a light popup on a dark page): Catppuccin's, with the accent)
            for other in ("latte", "frappe", "macchiato", "mocha"):
                if other != flav:
                    text = re.sub(r"(@%s:\s*\{.*?\n\s*@%s:\s*\{)" % (re.escape(name), other),
                                  lambda m: m.group(1) + " @flamingo-accent: %s;" % val["flamingo-accent"], text,
                                  count=1, flags=re.S)
        return text, flav

    def build(self, p, state):
        """The compiled CSS's path (written again only when the colours or the styles changed), or None."""
        import hashlib
        src = theme_source(self.THEME, self.REPO, check="lib/std/v1.less")
        mod = self.less() if src else None
        if not mod or not shutil.which("node"):
            return None
        kept = state.setdefault("websites", {})
        lib, flav = self.lib(src, p, kept)
        out = os.path.join(DATA, "flamingo", "websites", self.FILE)
        tool = os.path.join(os.path.dirname(os.path.abspath(__file__)), "userstyles.cjs")
        off = self.off()
        extras, ekey = self.extras(p)
        extras = [x for x in extras if x.get("replaces") not in off]
        plex = self.plex(p) if "plex" not in off else ""
        umbrel = self.umbrel(p) if "umbrel" not in off else ""
        shops = "".join(self.shop(n, p) for n in ("amazon", "ebay", "keepa") if n not in off)
        found = self.found()
        key = hashlib.sha1((lib + theme_version(src) + (read(tool) or "") + ekey + plex + umbrel + shops
                            + ",".join(sorted(off)) + json.dumps(found) + self.park_root(p) + self.jetkvm(p)
                            + (read(os.path.join(HERE, "selfhosted.py")) or "")
                            + theme_version(os.path.join(THEMES, self.PARK))).encode()).hexdigest()
        if kept.get("built") == key and os.path.isfile(out):
            return out
        os.makedirs(os.path.dirname(out), exist_ok=True)
        lp = os.path.join(os.path.dirname(out), "palette.less")
        write(lp, lib)
        vars_ = json.dumps({"darkFlavor": flav, "lightFlavor": flav, "accentColor": "flamingo-accent"})
        r = subprocess.run(["node", tool, mod, src, lp, out, vars_, json.dumps(extras), json.dumps(sorted(off))],
                           capture_output=True, text=True, timeout=600)
        if r.returncode != 0 or not os.path.isfile(out):
            print("adapt-apps: websites: %s" % r.stderr.strip()[-400:], file=sys.stderr)
            return None
        if r.stderr.strip():
            print("adapt-apps: websites: left out: %s" % r.stderr.strip().replace("\n", "; ")[:400], file=sys.stderr)
        # (after a mark of their own: not made see-through, clear_css)
        css = read(out) or ""
        cat, own = self.selfhosted(p, css, found, off)
        write(out, css + "\n" + cat + "\n" + self.EXTRA_MARK % MARK + "\n" + plex + umbrel + shops + own)
        kept["built"] = key
        return out

    # The pages' own layers (Catppuccin's base, mantle and crust, in their
    # backgrounds and the sites' background variables) see-through in the
    # styles themselves, for Firefox and Zen alike, no add-on needed (Zen
    # Internet's clearing until 2026-12-08); the cards, buttons and fields
    # over them keep their colours.
    def clear_css(self, data, p):
        c = self.palette(p)
        alpha = browser_alpha()
        layers = {}
        for n in ("base", "mantle", "crust"):
            v = (c.get(n) or "").lower()
            if re.match(r"^#[0-9a-f]{6}$", v) and v not in layers:
                layers[v] = n

        def decl(m):
            def one(h):
                hx = h.group(0).lower()
                if len(hx) == 4:
                    hx = "#" + "".join(ch * 2 for ch in hx[1:])
                n = layers.get(hx)
                # (see-through in the styles themselves, no add-on needed: on
                # Plasma clear, KWin laying the window colour at Window
                # Opacity behind; elsewhere at Window Opacity, 2026-12-08)
                return rgba(hx, alpha) if n and alpha is not None else h.group(0)
            # (not inside url(…): a picture's address)
            parts = re.split(r"(url\([^)]*\))", m.group(2))
            return m.group(1) + "".join(x if x.startswith("url(") else re.sub(r"#[0-9a-fA-F]{6}\b|#[0-9a-fA-F]{3}\b", one, x) for x in parts)
        # (background and background-color, and the sites' own colour
        # variables for a background, which many of the styles set instead:
        # --bgColor-default, --background-primary, --yt-spec-base-background…)
        prop = re.compile(r"((?:(?<![-\w])background(?:-color)?|--[\w-]*(?:background|[bB]g)[\w-]*)\s*:\s*)([^;}]*)")
        # but not the bars that stay over the page as it scrolls (a header, a
        # masthead, a sticky toolbar): see-through, the page showed through
        # them, and YouTube's frosted masthead turned black (2026-12-08). By
        # the rule's selector, the comment before it (Catppuccin's Google
        # style names its obfuscated classes so: "header background"), or the
        # variable's own name.
        keep = re.compile(r"header|masthead|frosted|banner|sticky|navbar|nav-bar|topbar|top-bar|toolbar|appbar|app-bar"
                          r"|chip-bar|chips-wrapper|guide"
                          r"|sfbg|minidiv|searchform"
                          # (Google's header, its obfuscated classes, named so
                          # only in the style's comments, which the build drops)
                          r"|CvDJxb|v6U7rf|JiJthb", re.I)

        # (those bars in the style's own base colour, solid: until 2026-12-13
        # on Plasma the window colour KWin laid behind the clear page, now
        # gone with that backdrop)
        page = None

        def solid(m):
            if not page:
                return m.group(0)
            def one(h):
                hx = h.group(0).lower()
                if len(hx) == 4:
                    hx = "#" + "".join(ch * 2 for ch in hx[1:])
                return page if layers.get(hx) == "base" else h.group(0)
            parts = re.split(r"(url\([^)]*\))", m.group(2))
            return m.group(1) + "".join(x if x.startswith("url(") else re.sub(r"#[0-9a-fA-F]{6}\b|#[0-9a-fA-F]{3}\b", one, x) for x in parts)

        def keep_decl(m):
            return solid(m) if keep.search(m.group(1)) else decl(m)

        def block(m):
            head, body = m.group(1), m.group(2)
            if keep.search(head):
                return head + "{" + prop.sub(solid, body) + "}"
            return head + "{" + prop.sub(keep_decl, body) + "}"
        # (each innermost rule: its selector, with the comment before it)
        out = re.sub(r"([^{}]*)\{([^{}]*)\}", block, data)
        # and the bars a site paints with the page's own colour (a variable
        # now clear): the page's colour again, solid, on each styled site
        # (YouTube's masthead; a page's banner)
        base = page or c.get("base") or ""
        if alpha is not None and re.match(r"^#[0-9a-fA-F]{6}$", base):
            # (YouTube's chips under the masthead —its feed's filter bar, which
            # stays as the page scrolls— too: see-through, the thumbnails
            # showed through it as a glassy strip)
            guard = ("\n#masthead-container #background, ytd-masthead #background, #frosted-glass, [role=\"banner\"], "
                     "ytd-feed-filter-chip-bar-renderer, #chips-wrapper.ytd-feed-filter-chip-bar-renderer, "
                     "ytd-rich-grid-renderer > #header, "
                     # (and its sidebar, the guide —wide and mini—: the
                     # header's colour, one frame around the page, 2026-12-08)
                     # (over DeepDark's own sidebar rule, written after the
                     # guard and as specific: #guide-content.ytd-app)
                     "ytd-app #guide-content.ytd-app, ytd-app #guide-wrapper.ytd-app, "
                     "tp-yt-app-drawer#guide #contentContainer.app-drawer, ytd-app #guide-inner-content, "
                     "ytd-app ytd-guide-renderer, ytd-app ytd-mini-guide-renderer "
                     "{ background-color: %s !important; }\n" % base)
            out = re.sub(r"(@-moz-document[^{]*\{)", lambda m: m.group(1) + guard, out)
        # Google's AI Overview (2026-12-11): Google draws it in dark mode with
        # its own bluish greys on classes Catppuccin's style does not name
        # (the response box WsAdTd/epzRm, its inner bar N4Jf1d, its border
        # eFSEae, the "show more" fade bPlg5e into Google's page colour, the
        # highlight band b6AQX), which read as another palette's: here in
        # the style's neutrals (the box a half step above the page, as
        # Google's), the band in its blue. Google's class names change: seen
        # with Google's dark mode in Flamingo's browser pane.
        if p["dark"]:
            box = mix(c["base"], c["surface0"], 0.5)
            gfix = ("\n.WsAdTd, .WsAdTd.epzRm, .epzRm { background-color: %s !important; }\n"
                    ".Mr0eg { background-color: transparent !important; }\n"
                    ".N4Jf1d { background-color: %s !important; }\n"
                    ".eFSEae { border-color: %s !important; }\n"
                    ".bPlg5e { background-image: linear-gradient(transparent, %s 14px) !important; }\n"
                    "mark.b6AQX { background-image: linear-gradient(90deg, %s 50%%, transparent 50%%) !important; }\n"
                    % (box, c["surface0"], c["surface1"], box, rgba(c["blue"], 0.3)))
            out = re.sub(r"(@-moz-document[^{]*\{)",
                         lambda m: m.group(1) + gfix if "?google\\\\." in m.group(1) else m.group(1), out)
        return out

    def apply(self, p, state):
        css = self.build(p, state)
        if not css:
            return
        plain = read(css) or ""
        zen_roots = tuple(os.path.join(r, "") for r in Zen.ROOTS)
        zen_data = None
        for prof in self.profiles():
            # (both browsers: the pages' backgrounds see-through, clear_css)
            if zen_data is None:
                cut = plain.find(self.EXTRA_MARK % MARK)
                zen_data = self.clear_css(plain, p) if cut < 0 else self.clear_css(plain[:cut], p) + plain[cut:]
            data = zen_data
            chrome = os.path.join(prof, "chrome")
            dst = os.path.join(chrome, self.FILE)
            if read(dst) != data:
                write(dst, data)
            Firefox.add_imports(os.path.join(chrome, "userContent.css"), [self.import_line()])
            uj = os.path.join(prof, "user.js")
            text = read(uj) or ""
            Firefox.drop_lines(uj, self.PREFS_CLEAR + self.PREFS_CLEAR_ZEN)
            text = read(uj) or ""
            want = [l for l in [self.PREF] if l not in text]
            if want:
                write(uj, text.rstrip("\n") + ("\n" if text.strip() else "") + "\n".join(want) + "\n")
        transparent_browsers()

    def revert(self, state):
        state.pop("websites", None)
        for prof in self.profiles():
            chrome = os.path.join(prof, "chrome")
            Firefox.drop_lines(os.path.join(chrome, "userContent.css"), [self.import_line()])
            remove(os.path.join(chrome, self.FILE))
            Firefox.drop_lines(os.path.join(prof, "user.js"), [self.PREF] + self.PREFS_CLEAR + self.PREFS_CLEAR_ZEN)

    def update(self, state):
        """Catppuccin's styles (and the others) brought up to date once a
        week; True when they changed. (Shallow copies: fetched and reset,
        which a pull of them could not do.)"""
        import time
        d = os.path.join(THEMES, self.THEME)
        kept = state.setdefault("websites", {})
        if not os.path.isdir(os.path.join(d, ".git")) or time.time() - kept.get("pulled", 0) < self.WEEK:
            return False
        changed = False
        for g in (d, os.path.join(THEMES, self.DEEPDARK), os.path.join(THEMES, self.PARK)):
            if not os.path.isdir(os.path.join(g, ".git")):
                continue
            before = theme_version(g)
            q = {"capture_output": True, "timeout": 180, "env": dict(os.environ, GIT_TERMINAL_PROMPT="0")}
            try:
                if subprocess.run(["git", "-C", g, "fetch", "--depth", "1", "-q", "origin", "HEAD"], **q).returncode == 0:
                    subprocess.run(["git", "-C", g, "reset", "--hard", "-q", "FETCH_HEAD"], **q)
            except Exception:
                continue
            changed = changed or theme_version(g) != before
        kept["pulled"] = time.time()
        return changed




# RetroArch: its three menus in the style's colours, in each retroarch.cfg
# found (its own and the Flatpak's), what was set before kept for Revert.
#   RGUI: an exact theme of its own (rgui_menu_color_theme 0, custom, from
#         a file of 0xAARRGGBB colours beside retroarch.cfg).
#   XMB:  its Custom Wallpaper theme (xmb_menu_color_theme 10) over a
#         picture in the style's background, its text in the style's.
#   Ozone: has no custom theme (menu/drivers/ozone.c, its presets only):
#         the preset of the same palette when there is one (Gruvbox, Nord,
#         Dracula, Solarized), else the nearest by background, text and
#         accent. Its numbers are the ones RetroArch still maps
#         (configuration.c, legacy_ozone_color_themes).
# Read when RetroArch starts; one that is running writes its settings back
# when it quits (2026-12-08).
class RetroArch(App):
    id, name, cmd = "retroarch", "RetroArch", "retroarch"
    flatpak = "org.libretro.RetroArch"
    CFGS = [os.path.join(CONF, "retroarch", "retroarch.cfg"),
            os.path.join(HOME, ".var", "app", "org.libretro.RetroArch", "config", "retroarch", "retroarch.cfg")]
    # (number, name, background, text, accent: ozone.c's own)
    OZONE = [(0, "basic_white", "#ebebeb", "#333333", "#374cff"), (1, "basic_black", "#2d2d2d", "#ffffff", "#00d9ae"),
             (2, "nord", "#2e3440", "#eceff4", "#a9c791"), (3, "gruvbox", "#282828", "#ebdbb2", "#8ec07c"),
             (7, "dracula", "#282a36", "#f8f8f2", "#ff79c6"), (8, "solarized-dark", "#002b36", "#93a1a1", "#268bd2"),
             (9, "solarized-light", "#fdf6e3", "#586e75", "#cb4b16"), (10, "gray-dark", "#101010", "#ffffff", "#ffffff"),
             (13, "selenium", "#2a2a2a", "#a6a6a6", "#91a666"), (14, "evergarden", "#232a2e", "#f8f9e8", "#cbe3b3")]
    KEYS = ("rgui_menu_color_theme", "rgui_menu_theme_preset", "xmb_menu_color_theme", "menu_wallpaper",
            "menu_wallpaper_opacity", "menu_font_color_red", "menu_font_color_green", "menu_font_color_blue",
            "ozone_menu_color_theme", "menu_use_preferred_system_color_theme")

    def installed(self):
        return has(self.cmd, self.flatpak) or any(os.path.isfile(c) for c in self.CFGS)

    def ozone(self, p):
        tid = ""
        try:
            tid = (json.load(open(os.path.join(FLAMINGO, "theme.json"))).get("id") or "").lower()
        except (OSError, ValueError):
            pass
        for n, name, *_ in self.OZONE:
            if name.split("-")[0] in tid and (("light" in name) == (not p["dark"]) or "-" not in name):
                return n
        def d(a, b):
            return sum((x - y) ** 2 for x, y in zip(rgb(a), rgb(b))) ** 0.5
        cands = [o for o in self.OZONE if (lum(o[2]) > 0.4) == (not p["dark"])]
        return min(cands or self.OZONE, key=lambda o: 3 * d(o[2], p["bg"]) + d(o[3], p["fg"]) + 0.5 * d(o[4], p["accent"]))[0]

    def rgui(self, p):
        bg, fg, acc = p["bg"], p["fg"], p["accent"]
        c = lambda h: "0xFF" + h.lstrip("#").upper()
        rows = [("rgui_entry_normal_color", fg), ("rgui_entry_hover_color", acc), ("rgui_title_color", acc),
                ("rgui_bg_dark_color", bg), ("rgui_bg_light_color", mix(bg, fg, 0.04)),
                ("rgui_border_dark_color", mix(bg, fg, 0.18)), ("rgui_border_light_color", mix(bg, fg, 0.28)),
                ("rgui_shadow_color", "#000000"), ("rgui_particle_color", acc)]
        return "# %s\n" % MARK + "".join('%s = "%s"\n' % (k, c(v)) for k, v in rows)

    def wallpaper(self, p, path):
        # (XMB's background: the style's neutral background colours only,
        # 2026-12-11: the window's at the top into the deeper of the view's,
        # the header bar's and the sidebar's at the bottom, as XMB's own
        # gradients darken downwards; no accent)
        from PIL import Image
        w, h = 1920, 1080
        c = adw_roles(p)
        shades = [c["view"], c["head"], c["side"]]
        if p["dark"]:
            deep = min(shades, key=lum)
        else:
            deep = max((x for x in shades if lum(x) < lum(p["bg"]) - 0.001), key=lum, default=mix(p["bg"], p["fg"], 0.06))
        if abs(lum(deep) - lum(p["bg"])) < 0.001:
            deep = mix(p["bg"], "#000000" if p["dark"] else p["fg"], 0.25 if p["dark"] else 0.06)
        top, bottom = rgb(p["bg"]), rgb(deep)
        col = Image.new("RGB", (1, h))
        for y in range(h):
            t = (y / (h - 1)) ** 1.6
            col.putpixel((0, y), tuple(round(top[i] + (bottom[i] - top[i]) * t) for i in range(3)))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        col.resize((w, h)).save(path + ".tmp.png")
        os.replace(path + ".tmp.png", path)

    @staticmethod
    def cfg_get(text, key):
        m = re.search(r'(?m)^%s\s*=\s*"?([^"\n]*)"?\s*$' % re.escape(key), text)
        return m.group(1) if m else None

    @staticmethod
    def cfg_set(text, key, val):
        line = '%s = "%s"' % (key, val)
        pat = re.compile(r'(?m)^%s\s*=.*$' % re.escape(key))
        if val is None:
            return pat.sub("", text).replace("\n\n\n", "\n\n")
        if pat.search(text):
            return pat.sub(lambda m: line, text, count=1)
        return text.rstrip("\n") + "\n" + line + "\n"

    def targets(self):
        out = [c for c in self.CFGS if os.path.isfile(c)]
        if not out and has(self.cmd):
            out = [self.CFGS[0]]
        return out

    def apply(self, p, state):
        mine = state.setdefault("retroarch", {})
        fg = rgb(p["fg"])
        for cfg in self.targets():
            own = os.path.join(os.path.dirname(cfg), "flamingo")
            write(os.path.join(own, "rgui.cfg"), self.rgui(p))
            wall = os.path.join(own, "xmb.png")
            self.wallpaper(p, wall)
            want = {"rgui_menu_color_theme": "0", "rgui_menu_theme_preset": os.path.join(own, "rgui.cfg"),
                    "xmb_menu_color_theme": "10", "menu_wallpaper": wall, "menu_wallpaper_opacity": "1.000000",
                    "menu_font_color_red": str(fg[0]), "menu_font_color_green": str(fg[1]),
                    "menu_font_color_blue": str(fg[2]), "ozone_menu_color_theme": str(self.ozone(p)),
                    "menu_use_preferred_system_color_theme": "false"}
            text = read(cfg) or ""
            kept = mine.setdefault(cfg, {})
            for k, v in want.items():
                if k not in kept:
                    kept[k] = self.cfg_get(text, k)
                text = self.cfg_set(text, k, v)
            write(cfg, text)

    def revert(self, state):
        mine = state.pop("retroarch", {})
        for cfg, kept in mine.items():
            text = read(cfg)
            if text is None:
                continue
            for k, v in kept.items():
                text = self.cfg_set(text, k, v)
            write(cfg, text)
            own = os.path.join(os.path.dirname(cfg), "flamingo")
            for n in ("rgui.cfg", "xmb.png"):
                remove(os.path.join(own, n))
            try:
                os.rmdir(own)
            except OSError:
                pass


# Wine (and Bottles' bottles): Windows programs' system colours, the classic
# "Control Panel\Colors" a Windows colour scheme sets, from the style, in each
# prefix's user.reg (~/.wine, $WINEPREFIX, Bottles' bottles, umu's prefixes in
# ~/Games/umu, Faugus Launcher's in its default-prefix folder, Proton's in
# every Steam library (compatdata/APPID/pfx; a game running waits), Flamingo
# Store's Wine containers; one made since is given them by mend, each hour,
# and by Flamingo Store once it has made one: 2026-12-21): the dialogs'
# background and text, the views', selections in the accent, 3D edges
# lighter and darker than the face. Wine's own visual style (light.msstyles)
# draws over those colours, so it is turned off ("(No theme)" in winecfg)
# while this is on; Windows' light/dark switch (Personalize, which Wine 9
# and newer programs read) follows the style. A prefix reads user.reg when
# its wineserver starts, and a running wineserver writes its own copy back
# when it ends: programs already open keep their colours until Wine is
# started again (2026-12-08).
class Wine(App):
    id, name, cmd = "wine", "Wine", "wine"
    COLORS = "Control Panel\\\\Colors"
    THEME = "Software\\\\Microsoft\\\\Windows\\\\CurrentVersion\\\\ThemeManager"
    LIGHT = "Software\\\\Microsoft\\\\Windows\\\\CurrentVersion\\\\Themes\\\\Personalize"

    FAUGUS = ("io.github.Faugus.faugus-launcher",)

    def faugus_roots(self):
        """Faugus Launcher's prefixes' folder: its config.json's
        default-prefix (as installed, or its Flatpak's), else ~/Faugus."""
        roots = []
        for conf in (os.path.join(CONF, "faugus-launcher", "config.json"),
                     *(os.path.join(HOME, ".var", "app", i, "config", "faugus-launcher", "config.json") for i in self.FAUGUS)):
            try:
                with open(conf) as f:
                    d = json.load(f).get("default-prefix")
                if d:
                    roots.append(os.path.expanduser(d))
            except (OSError, ValueError, AttributeError):
                pass
        return roots or [os.path.join(HOME, "Faugus")]

    def prefixes(self):
        out = [os.path.join(HOME, ".wine")]
        if os.environ.get("WINEPREFIX"):
            out.append(os.path.expanduser(os.environ["WINEPREFIX"]))
        # (each a folder of prefixes, one a program: Bottles' bottles, umu's
        # (umu-run's default, ~/Games/umu/GAMEID), Faugus Launcher's,
        # Flamingo Store's own Wine containers, and Proton's, one a game, in
        # each Steam library: compatdata/APPID/pfx)
        for d in self.proton():
            out.append(d)
        for root in (os.path.join(DATA, "bottles", "bottles"),
                     os.path.join(HOME, ".var", "app", "com.usebottles.bottles", "data", "bottles", "bottles"),
                     os.path.join(HOME, "Games", "umu"),
                     *self.faugus_roots(),
                     os.path.join(DATA, "flamingo-store", "wine")):
            try:
                out += [os.path.join(root, d) for d in sorted(os.listdir(root))]
            except OSError:
                pass
        seen, regs = set(), []
        for d in out:
            r = os.path.realpath(os.path.join(d, "user.reg"))
            if r not in seen and os.path.isfile(r):
                seen.add(r)
                regs.append(r)
        return regs

    def proton(self):
        """Proton's prefixes: compatdata/APPID/pfx in every Steam library
        (the ones steamapps/libraryfolders.vdf names, of Steam as installed
        and its Flatpak's)."""
        libs = []
        for steam in (os.path.join(DATA, "Steam"), os.path.join(HOME, ".steam", "steam"),
                      os.path.join(HOME, ".var", "app", "com.valvesoftware.Steam", ".local", "share", "Steam"),
                      os.path.join(HOME, ".var", "app", "com.valvesoftware.Steam", "data", "Steam")):
            libs.append(steam)
            vdf = read(os.path.join(steam, "steamapps", "libraryfolders.vdf")) or ""
            libs += [m.replace("\\\\", "\\") for m in re.findall(r'"path"\s+"([^"]+)"', vdf)]
        out = []
        for lib in libs:
            out += glob.glob(os.path.join(lib, "steamapps", "compatdata", "*", "pfx"))
        return out

    @staticmethod
    def busy():
        """The prefixes a wineserver has open now (a game running): what is
        written into their user.reg would be put back when it saves its own
        copy, so they wait for the next mend."""
        out = set()
        for pid in os.listdir("/proc"):
            if not pid.isdigit():
                continue
            try:
                with open("/proc/%s/comm" % pid) as f:
                    if f.read().strip() != "wineserver":
                        continue
                with open("/proc/%s/environ" % pid, "rb") as f:
                    env = dict(e.split(b"=", 1) for e in f.read().split(b"\0") if b"=" in e)
            except OSError:
                continue
            pfx = env.get(b"WINEPREFIX", os.path.join(HOME, ".wine").encode())
            out.add(os.path.realpath(os.path.join(os.fsdecode(pfx), "user.reg")))
        return out

    def installed(self):
        return (has(self.cmd, "com.usebottles.bottles") or has("umu-run") or has("faugus-launcher", self.FAUGUS[0])
                or bool(self.prefixes()))

    def lost(self, state):
        """A prefix made since the colours were written (a new bottle, a
        game's umu or Faugus prefix, a Flamingo Store container): mend gives
        it them."""
        known, wrote = state.get("wine", {}), state.get("wine_wrote", {})
        if any(r not in known for r in self.prefixes()):
            return True
        # (and one whose colours were put back since: Proton's update of
        # a prefix, a wineserver that saved over them)
        for reg, window in wrote.items():
            text = read(reg) or ""
            at = self.section(text, self.COLORS)
            if text and (at is None or '"Window"=%s' % window not in text[at[0]:at[1]]):
                return True
        return False

    @staticmethod
    def section(text, name):
        """Where a key's lines are in user.reg: (start of its values, end), or None."""
        m = re.search(r"(?m)^\[%s\][^\n]*\n" % re.escape(name), text)
        if not m:
            return None
        n = re.search(r"(?m)^\[", text[m.end():])
        return m.end(), (m.end() + n.start() if n else len(text))

    @classmethod
    def reg_set(cls, text, name, values):
        """Sets (or, for None, removes) values in a key; gives the text and what was there."""
        old = {}
        at = cls.section(text, name)
        if at is None:
            if all(v is None for v in values.values()):
                return text, {k: None for k in values}
            text = text.rstrip("\n") + "\n\n[%s] %d\n" % (name, int(time.time())) + "\n"
            at = cls.section(text, name)
        a, b = at
        body = text[a:b]
        for k, v in values.items():
            pat = re.compile(r'(?m)^"%s"=(.*)\n' % re.escape(k))
            m = pat.search(body)
            old[k] = m.group(1) if m else None
            line = '"%s"=%s\n' % (k, v) if v is not None else ""
            if m:
                body = body[:m.start()] + line + body[m.end():]
            elif v is not None:
                body = (body.rstrip("\n") + "\n" if body.strip() else "") + line
        if not re.search(r'(?m)^["@]', body):
            # (a key left with nothing in it, as one this made: gone again)
            h = text.rfind("\n[", 0, a)
            return (text[:h + 1] if h >= 0 else text[:a]).rstrip("\n") + "\n" + \
                ("\n" + text[b:] if b < len(text) else ""), old
        if not body.endswith("\n\n") and b < len(text):
            body = body.rstrip("\n") + "\n\n"
        return text[:a] + body + text[b:], old

    def colors(self, p):
        bg, fg, acc, dark = p["bg"], p["fg"], p["accent"], p["dark"]
        roles = p.get("roles") or {}
        view = roles.get("view-bg-color") or ("#1d1d20" if dark and p.get("adw") else
                                              mix(bg, "#000000", 0.15) if dark else "#ffffff")
        edge = (lambda t: mix(bg, fg, t)) if dark else (lambda t: mix(bg, "#ffffff", t))
        deep = (lambda t: mix(bg, "#000000", t)) if dark else (lambda t: mix(bg, fg, t))
        rows = {"Background": deep(0.2), "AppWorkSpace": deep(0.1), "Window": view, "WindowText": fg,
                "WindowFrame": mix(bg, fg, 0.2), "ButtonFace": bg, "ButtonText": fg,
                "ButtonAlternateFace": mix(bg, fg, 0.1), "ButtonHilight": edge(0.18 if dark else 0.8),
                "ButtonLight": edge(0.1 if dark else 0.4), "ButtonShadow": deep(0.35 if dark else 0.3),
                "ButtonDkShadow": deep(0.6), "Menu": bg, "MenuBar": bg, "MenuText": fg, "MenuHilight": acc,
                "Hilight": acc, "HilightText": p["accent_fg"], "HotTrackingColor": acc,
                "GrayText": mix(fg, bg, 0.5), "InfoWindow": mix(bg, fg, 0.1), "InfoText": fg,
                "Scrollbar": mix(bg, fg, 0.08), "ActiveTitle": mix(bg, fg, 0.08),
                "GradientActiveTitle": mix(bg, fg, 0.08), "TitleText": fg, "InactiveTitle": bg,
                "GradientInactiveTitle": bg, "InactiveTitleText": mix(fg, bg, 0.4),
                "ActiveBorder": bg, "InactiveBorder": bg}
        return {k: '"%s"' % " ".join(str(c) for c in rgb(v)) for k, v in rows.items()}

    def apply(self, p, state):
        mine = state.setdefault("wine", {})
        wrote = state.setdefault("wine_wrote", {})
        light = "dword:%08x" % (0 if p["dark"] else 1)
        busy = self.busy()
        for reg in self.prefixes():
            text = read(reg)
            if text is None or not text.startswith("WINE REGISTRY") or reg in busy:
                continue
            wrote[reg] = self.colors(p)["Window"]
            kept = mine.setdefault(reg, {})
            for name, values in ((self.COLORS, self.colors(p)), (self.THEME, {"ThemeActive": '"0"'}),
                                 (self.LIGHT, {"AppsUseLightTheme": light, "SystemUsesLightTheme": light})):
                text, old = self.reg_set(text, name, values)
                had = kept.setdefault(name, {})
                for k, v in old.items():
                    had.setdefault(k, v)
            write(reg, text)

    def revert(self, state):
        state.pop("wine_wrote", None)
        for reg, kept in state.pop("wine", {}).items():
            text = read(reg)
            if text is None:
                continue
            for name, values in kept.items():
                text, _ = self.reg_set(text, name, values)
            write(reg, text)


# Kvantum (Qt's style, every edition; the installer installs it and makes it
# Qt's style with this theme): KvLibadwaita, libadwaita's look for Qt
# programs (GabePoel/KvLibadwaita, GPL-3.0, bundled in themes/kvlibadwaita/),
# recoloured from the style: its greys laid between the style's background
# and text where libadwaita's lie between its own, its blues the accent at
# the same lightness, its red the style's. Written as the "Flamingo" theme
# (~/.config/Kvantum/Flamingo/) and made Kvantum's theme, whatever Adapt
# Applications says: tools/gtk-extras.py runs `adapt-apps.py kvantum` with
# the rest of the style (theme.py after a style change, Settings' Effect).
# With Settings' Effect making windows see-through (Blur Windows),
# Kvantum's translucent windows at Window Opacity: the window's own
# background see-through, KWin's Flamingo Glass blurring behind it, as for
# GTK's (tools/gtk-extras.py) (2026-12-08).
class Kvantum(App):
    id, name, cmd = "kvantum", "Kvantum", "kvantummanager"
    CREDIT = "KvLibadwaita by GabePoel"
    SRC = os.path.join(os.path.dirname(HERE), "themes", "kvlibadwaita")
    DIR = os.path.join(CONF, "Kvantum")
    OWN = os.path.join(DIR, "Flamingo")
    KV = os.path.join(DIR, "kvantum.kvconfig")
    # libadwaita's own, as KvLibadwaita draws them: background, text, accent
    REF = {True: ("#2c2c2c", "#dfdfdf", "#3584e4"), False: ("#f5f5f5", "#444444", "#3c84f7")}

    def installed(self):
        if has(self.cmd):
            return True
        for d in ("/usr/lib/qt6/plugins/styles", "/usr/lib64/qt6/plugins/styles",
                  "/usr/lib/x86_64-linux-gnu/qt6/plugins/styles"):
            if os.path.exists(os.path.join(d, "libkvantum.so")):
                return True
        return False

    @staticmethod
    def hsl(h):
        r, g, b = [v / 255 for v in rgb(h)]
        mx, mn = max(r, g, b), min(r, g, b)
        l = (mx + mn) / 2
        if mx == mn:
            return 0.0, 0.0, l
        d = mx - mn
        s = d / (2 - mx - mn) if l > 0.5 else d / (mx + mn)
        if mx == r:
            hh = ((g - b) / d) % 6
        elif mx == g:
            hh = (b - r) / d + 2
        else:
            hh = (r - g) / d + 4
        return hh * 60, s, l

    def recolour(self, p, dark):
        bg0, fg0, acc0 = self.REF[dark]
        bg, fg, acc = p["bg"], p["fg"], p["accent"]
        v = lambda h: sum(rgb(h)) / 3
        vb, vf = v(bg0), v(fg0)
        la = self.hsl(acc0)[2]

        def one(h):
            hh, s, l = self.hsl(h)
            if s >= 0.3 and 190 <= hh <= 235:               # libadwaita's blues: the accent
                if l >= la:
                    return mix(acc, "#ffffff", (l - la) / max(1 - la, 1e-6))
                return mix(acc, "#000000", (la - l) / max(la, 1e-6))
            if s >= 0.3 and (hh < 15 or hh >= 345):          # its red
                return pick(p, "red")
            if s >= 0.3 and 260 <= hh < 300:                 # its purple (visited links)
                return pick(p, "purple")
            if s >= 0.3:
                return h
            x = v(h)
            t = (x - vb) / (vf - vb)                         # 0 the background, 1 the text
            if 0 <= t <= 1:
                return mix(bg, fg, t)
            if t > 1:                                        # past the text: towards its extreme
                end = 255 if vf > vb else 0
                return mix(fg, "#ffffff" if end else "#000000", (x - vf) / (end - vf) if end != vf else 1)
            end = 0 if vf > vb else 255
            return mix(bg, "#000000" if end == 0 else "#ffffff", (x - vb) / (end - vb) if end != vb else 1)
        return one

    def apply(self, p, state):
        dark = bool(p["dark"])
        base = "KvLibadwaitaDark" if dark else "KvLibadwaita"
        svg = read(os.path.join(self.SRC, base + ".svg"))
        conf = read(os.path.join(self.SRC, base + ".kvconfig"))
        if not svg or not conf:
            raise RuntimeError("KvLibadwaita is missing from themes/kvlibadwaita")
        one = self.recolour(p, dark)
        cache = {}

        def sub(m):
            h = m.group(1).lower()
            if len(h) == 3:
                h = "".join(c * 2 for c in h)
            if h not in cache:
                cache[h] = one("#" + h)[1:]
            return "#" + cache[h] + (m.group(2) or "")
        hexes = re.compile(r"#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})(?![0-9a-fA-F])([0-9a-fA-F]{2})?(?![0-9a-fA-F])")
        svg = hexes.sub(sub, svg)
        conf = hexes.sub(sub, conf)
        # (KvLibadwaita's highlight text: what reads on the accent)
        conf = re.sub(r"(?m)^highlight\.text\.color=.*$", "highlight.text.color=" + p["accent_fg"], conf)
        # (links in the accent, as libadwaita's)
        conf = re.sub(r"(?m)^link\.color=.*$", "link.color=" + p["accent"], conf)
        # Window Opacity (Settings › Appearance › Effect, Blur Windows): the
        # window's background see-through, menus a little less; KWin blurs
        a = fx_alpha()
        keys = {"translucent_windows": "true" if a is not None else "false",
                "reduce_window_opacity": str(int(round((1 - a) * 100))) if a is not None else "0",
                "reduce_menu_opacity": str(int(round((1 - a) * 50))) if a is not None else "0",
                "blurring": "false", "popup_blurring": "false"}
        for k, val in keys.items():
            conf, n = re.subn(r"(?m)^%s=.*$" % re.escape(k), "%s=%s" % (k, val), conf)
            if not n:
                conf = conf.replace("[%General]\n", "[%%General]\n%s=%s\n" % (k, val), 1)
        if a is not None:
            # (what lies on the window: the panels Qt's widgets draw from the
            # theme (a tab widget's pane, frames) and the lists' background,
            # half as opaque as the window, so the whole window lets the
            # glass through, not only its edges)
            x = a * 0.5
            conf = re.sub(r"(?m)^((?:alt\.)?base\.color)=(#[0-9a-fA-F]{6})[0-9a-fA-F]{0,2}$",
                          lambda m: "%s=%s%02x" % (m.group(1), m.group(2), int(round(x * 255))), conf)

            # (each piece of the pane: its middle, and its edges and corners,
            # which carry some of its fill: groups, faded as a whole)
            def panel(m):
                tag = m.group(0)
                if not re.search(r'\bid="tabframe-normal(?:-(?:top|bottom|left|right)(?:left|right)?)?"', tag):
                    return tag
                if re.search(r'\sopacity="', tag):
                    return re.sub(r'(\sopacity=")([0-9.]+)"', lambda f: '%s%.4f"' % (f.group(1), float(f.group(2)) * x), tag, count=1)
                return re.sub(r"\s*/?>$", lambda e: ' opacity="%.3f"%s' % (x, e.group(0)), tag, count=1)
            svg = re.sub(r"<(?:g|path|rect)\b(?:(?!<)[^>])*>", panel, svg, flags=re.S)
        conf = conf.replace("[%General]\n", "[%General]\n# Flamingo: written from the style (tools/adapt-apps.py kvantum), from KvLibadwaita (GPL-3.0)\n", 1)
        write(os.path.join(self.OWN, "Flamingo.svg"), svg)
        write(os.path.join(self.OWN, "Flamingo.kvconfig"), conf)
        ini_set(self.KV, "General", "theme", "Flamingo")


class ProtonVPN(App):
    """A GTK 4 program without libadwaita, with a palette of its own written
    in its code (Proton's violet on near-black, as named colours): nothing of
    a GTK theme reaches it. The user's gtk.css comes after a program's own
    style, so the same names said again there are the ones it uses. A file of
    its own, imported by gtk-4.0/gtk.css as the theme's is."""
    id, name, cmd = "protonvpn", "Proton VPN", "protonvpn-app"
    DIR = os.path.join(CONF, "gtk-4.0")
    FILE = "flamingo-protonvpn.css"

    def apply(self, p, state):
        bg, fg, acc = p["bg"], p["fg"], p["accent"]
        r, h = p["roles"], p["hues"]
        bar = r.get("sidebar-bg-color") or mix(bg, fg, 0.06)
        a = lambda c, x: "alpha(%s, %s)" % (c, x)
        far = "#ffffff" if p["dark"] else "#000000"
        step = lambda x: mix(acc, far, x)
        red, green, yellow = h["red"][0], h["green"][0 if p["dark"] else 3], h["yellow"][0 if p["dark"] else 4]
        if not p["dark"]:
            red = h["red"][2 if len(h["red"]) > 2 and p["adw"] else 0]
        names = [
            ("interaction-norm", acc), ("interaction-norm-hover", step(0.12)), ("interaction-norm-active", step(0.22)),
            ("interaction-norm-accent", acc), ("interaction-norm-accent-hover", step(0.12)), ("interaction-norm-accent-active", step(0.22)),
            ("interaction-weak", mix(bg, fg, 0.16)), ("interaction-weak-hover", mix(bg, fg, 0.22)), ("interaction-weak-active", mix(bg, fg, 0.3)),
            ("interaction-default-hover", a(fg, 0.08)), ("interaction-default-active", a(fg, 0.16)),
            ("text-norm", fg), ("text-weak", a(fg, 0.7)), ("text-hint", a(fg, 0.5)), ("text-disabled", a(fg, 0.3)), ("text-invert", bg),
            ("link-norm", acc), ("link-hover", step(0.12)), ("link-active", step(0.22)),
            ("field-norm", mix(bg, fg, 0.3)), ("field-hover", mix(bg, fg, 0.38)), ("field-disabled", mix(bg, fg, 0.16)),
            ("border-norm", a(fg, 0.2)), ("border-weak", a(fg, 0.1)),
            ("background-norm", bg), ("background-weak", bar), ("background-strong", mix(bg, fg, 0.18)), ("background-invert", fg),
            ("surface-default", a(fg, 0.07)), ("surface-hover", a(fg, 0.12)), ("surface-active", a(fg, 0.2)),
            ("signal-danger", red), ("signal-danger-hover", mix(red, far, 0.12)), ("signal-danger-active", mix(red, far, 0.22)),
            ("signal-danger-tint", a(red, 0.08)), ("signal-warning", yellow), ("signal-success", green),
            ("proton-vpn-green", green), ("focus-ring", acc)]
        css = "/* %s: Proton VPN's colours, written again when the style changes */\n" % MARK
        css += "".join("@define-color %s %s;\n" % kv for kv in names)
        # its windows' own: what the older of its two looks leaves to GTK,
        # and the accent's text (Proton's is white on anything)
        css += (".proton-app, .proton-app box.background { background-color: %s; color: %s; }\n" % (bg, fg)
                + ".proton-app headerbar { background-color: %s; background-image: none; color: %s; }\n" % (bar, fg)
                + ".proton-app popover > contents, .proton-app popover > arrow { background-color: %s; color: %s; }\n" % (
                    r.get("popover-bg-color") or bg, fg)
                + ".proton-app button.primary:not(:disabled), .proton-app entry text selection { color: %s; }\n" % p["accent_fg"]
                + ".proton-app windowcontrols > button { color: %s; }\n" % fg
                + ".proton-app check:checked, .proton-app radio:checked { color: %s; }\n" % p["accent_fg"])
        on = lambda c: "#ffffff" if contrast("#ffffff", c) >= contrast("#1e1e1e", c) else "#1e1e1e"
        css += "".join(".proton-app label.%s { color: %s; }\n" % (k, on(c)) for k, c in (("error", red), ("success", green)))
        # (at rest only: pointed at and pressed, they are Proton's own rules,
        # with the names above)
        css += (".proton-app button.secondary:not(:hover):not(:active), .proton-app button.danger:not(:hover):not(:active) "
                "{ background-color: %s; background-image: none; border-color: %s; color: %s; text-shadow: none; box-shadow: none; }\n"
                % (mix(bg, fg, 0.16), a(fg, 0.1), fg)
                + ".proton-app entry:not(:focus-within):not(:hover):not(.input-error) { background-color: %s; background-image: none; border-color: transparent; color: %s; }\n"
                % (a(fg, 0.07), fg))
        write(os.path.join(self.DIR, self.FILE), css)
        self.imported(True)

    def imported(self, on):
        """Its line in gtk.css, after the other @imports (one after a rule is ignored)."""
        path = os.path.join(self.DIR, "gtk.css")
        lines = (read(path) or "").splitlines()
        if on == any(self.FILE in l for l in lines):
            return
        if on:
            at = max([i + 1 for i, l in enumerate(lines) if l.strip().startswith("@import")] or [0])
            lines.insert(at, '@import url("%s"); /* %s */' % (self.FILE, MARK))
        else:
            lines = [l for l in lines if self.FILE not in l]
        write(path, "\n".join(lines) + ("\n" if lines else ""))

    def revert(self, state):
        self.imported(False)
        remove(os.path.join(self.DIR, self.FILE))


# qBittorrent: Nightseed (Xtenso/qbittorrent-theme, MIT), its rounded cards
# and icons, in the style's colours. Its greys run from its canvas (#121212)
# to white text, so each becomes the same step from the style's background to
# its text; its state colours become the style's own red, green, blue…; its
# blue checks and sliders the accent. Written as a folder (qBittorrent takes a
# config.json in place of a .qbtheme: uithememanager.cpp FolderThemeSource)
# beside its settings, and named in them. Read when it starts; one that is
# running writes its settings over ours, so they are set once it has quit
# (later()).
class QBittorrent(App):
    id, name, cmd = "qbittorrent", "qBittorrent", "qbittorrent"
    flatpak = "org.qbittorrent.qBittorrent"
    CREDIT = "Nightseed by Xtenso"
    THEME, REPO = "qbittorrent-theme", "https://github.com/Xtenso/qbittorrent-theme"
    DIRS = [os.path.join(CONF, "qBittorrent"),
            os.path.join(HOME, ".var", "app", "org.qbittorrent.qBittorrent", "config", "qBittorrent")]
    RUNNING = ("qbittorrent",)
    KEYS = ("General\\CustomUIThemePath", "General\\UseCustomUITheme")
    # (its accent: checks, sliders, selected text; the light ends and hovers)
    ACCENT = {"#356ebf": 0, "#3a7bd5": 0, "#417cca": 0.12, "#72b4f5": 0}

    BARS = {"#1c7c3e": 5.2, "#279a4a": 4.5, "#228b44": 4.8, "#1f8f41": 4.8}

    def installed(self):
        return has(self.cmd, self.flatpak)

    def recolour(self, p):
        r = adw_roles(p)
        canvas, fg, acc = r["view"], p["fg"], p["accent"]

        def colour(m):
            h = m.group(0).lower()
            if len(h) not in (7, 9):
                return m.group(0)
            alpha, c = (h[1:3], "#" + h[3:]) if len(h) == 9 else ("", h)    # (Qt's #AARRGGBB)
            if c in self.ACCENT:
                out = mix(acc, fg, self.ACCENT[c])
            else:
                red, green, blue = rgb(c)
                if max(red, green, blue) - min(red, green, blue) <= 8:
                    g = (red + green + blue) / 3
                    # (darker than the canvas: its dividers)
                    out = mix(canvas, "#000000", (18 - g) / 18 * 0.5) if g < 18 else mix(canvas, fg, (g - 18) / 237)
                else:
                    import colorsys
                    hue = colorsys.rgb_to_hsv(red / 255, green / 255, blue / 255)[0] * 360
                    name = next((n for top, n in ((16, "red"), (42, "orange"), (70, "yellow"), (165, "green"),
                                                  (232, "blue"), (318, "purple")) if hue < top), "red")
                    out = pick(p, name)
                    # (the progress bars: dark enough, or light enough, for
                    # the text on them, its gradient's one end more than the other)
                    if c in self.BARS:
                        h_, s_, v_ = colorsys.rgb_to_hsv(*(x / 255 for x in rgb(out)))
                        s_ = max(s_, 0.6) if p["dark"] else s_
                        while contrast(out, fg) < self.BARS[c] and 0.1 < v_ <= 1 and s_ >= 0:
                            if p["dark"]:
                                v_ -= 0.04
                            else:
                                v_, s_ = min(1, v_ + 0.04), s_ - 0.04
                            out = hexc([x * 255 for x in colorsys.hsv_to_rgb(h_, max(0, s_), max(0, v_))])
            return "#" + alpha + out[1:] if alpha else out

        def over(m):        # rgba(255, 255, 255, a): a veil of the text's colour
            return "rgba(%d, %d, %d, %s)" % (*rgb(fg), m.group(1))
        return lambda t: re.sub(r"rgba\(255, 255, 255, ([\d.]+)\)", over, re.sub(r"#[0-9A-Fa-f]{6,8}\b", colour, t))

    def build(self, src, dst, p):
        turn = self.recolour(p)
        tmp = dst + ".new"
        shutil.rmtree(tmp, ignore_errors=True)
        shutil.copytree(os.path.join(src, "source"), tmp)
        for root, _, files in os.walk(tmp):
            for n in files:
                if n.endswith((".svg", ".json", ".qss")):
                    f = os.path.join(root, n)
                    text = turn(read(f) or "")
                    if n == "stylesheet.qss":
                        text = self.sheet(text, p)
                    write(f, text)
        # (what is drawn on the accent: the check, the dash and the radio dot)
        on = "#ffffff" if ink(p["accent"]) == "#ffffff" else "#1a1a1e"
        for n in ("check.svg", "dash.svg", "radio-dot.svg"):
            f = os.path.join(tmp, "ui", n)
            if read(f):
                write(f, re.sub(r"#[0-9A-Fa-f]{6}\b", on, read(f)))
        shutil.copy(os.path.join(src, "LICENSE"), tmp)
        write(os.path.join(tmp, "README"), "%s\nNightseed by Xtenso (%s, MIT), in Flamingo's colours.\n" % (MARK, self.REPO))
        shutil.rmtree(dst, ignore_errors=True)
        os.rename(tmp, dst)

    @staticmethod
    def sheet(text, p):
        # (GNOME's font first; the text a selection or a bar is under)
        text = text.replace('font-family: "Inter"', 'font-family: "Adwaita Sans", "Inter"')
        on = "#ffffff" if ink(p["accent"]) == "#ffffff" else "#1a1a1e"
        return re.sub(r"(selection-color:\s*)[^;]+;", r"\g<1>%s;" % on, text)

    def confs(self):
        return [d for d in self.DIRS if os.path.isfile(os.path.join(d, "qBittorrent.conf"))]

    def apply(self, p, state):
        src = theme_source(self.THEME, self.REPO, "source/config.json", "source")
        if not src:
            return
        was = state.setdefault("qbittorrent", {})
        for d in self.confs():
            dst = os.path.join(d, "flamingo-theme")
            self.build(src, dst, p)
            conf, want = os.path.join(d, "qBittorrent.conf"), os.path.join(dst, "config.json")
            if ini_get(conf, "Preferences", self.KEYS[0]) == want and ini_get(conf, "Preferences", self.KEYS[1]) == "true":
                continue
            if is_running(self.RUNNING):
                later(self.id)
                continue
            olds = [ini_set(conf, "Preferences", k, v) for k, v in zip(self.KEYS, (want, "true"))]
            if olds[0] != want:
                was[d] = olds

    def revert(self, state):
        was = state.get("qbittorrent") or {}
        for d in self.confs():
            conf, mine = os.path.join(d, "qBittorrent.conf"), os.path.join(d, "flamingo-theme", "config.json")
            if ini_get(conf, "Preferences", self.KEYS[0]) != mine:
                continue
            if is_running(self.RUNNING):
                # (its folder stays, as it was made with: the next start
                # takes the setting back)
                later("revert:" + self.id)
                state.setdefault("applied", []).append(self.id)
                return
            for k, v in zip(self.KEYS, was.get(d) or (None, None)):
                ini_set(conf, "Preferences", k, v)
            shutil.rmtree(os.path.join(d, "flamingo-theme"), ignore_errors=True)
        state.pop("qbittorrent", None)


# Kaint (ssserch/Kaint): its own Custom theme (Settings › Theme, Theme.cpp:
# settings/colorScheme 4 and the theme as JSON in settings/customTheme), in
# the style's colours; the one it had is put back. Its layout (docked or
# floating windows, icon sizes) is left as it was chosen. Read when it
# starts; as qBittorrent, set once it has quit.
class Kaint(App):
    id, name, cmd = "kaint", "Kaint", "kaint"
    flatpak = "io.github.ssserch.Kaint"
    CONFS = [os.path.join(CONF, "Kaint", "Kaint.conf"),
             os.path.join(HOME, ".var", "app", "io.github.ssserch.Kaint", "config", "Kaint", "Kaint.conf")]
    RUNNING = ("kaint",)

    def installed(self):
        # (an AppImage too: it has no command, but it has its settings)
        return has(self.cmd, self.flatpak) or any(os.path.isfile(c) for c in self.CONFS)

    def theme(self, p, old):
        r = adw_roles(p)
        sel = mix(r["view"], p["accent"], 0.35 if p["dark"] else 0.25)
        colors = {"accent": p["accent"], "window": p["bg"], "text": p["fg"], "base": r["view"],
                  "button": mix(p["bg"], p["fg"], 0.1), "border": mix(p["bg"], p["fg"], 0.2),
                  "menuBar": r["head"], "menuBarText": p["fg"], "toolBar": r["head"], "statusBar": r["head"],
                  "panel": r["side"], "panelTitle": r["side"], "panelTitleEnd": r["side"],
                  "panelTitleText": p["fg"], "panelClose": r["red"], "selection": sel,
                  "selectionBorder": p["accent"], "hover": mix(p["bg"], p["fg"], 0.12),
                  "workspace": mix(r["view"], "#000000", 0.15) if p["dark"] else mix(p["bg"], p["fg"], 0.12)}
        t = {"radius": 9, "buttonStyle": 2}
        # (a custom theme of the user's keeps its sizes and its density)
        t.update({k: v for k, v in old.items() if k in ("iconSize", "toolIconSize", "density", "panelOpacity", "iconTheme")})
        t.update({"dark": bool(p["dark"]), "colors": colors, "fontFamily": old.get("fontFamily") or "Adwaita Sans"})
        return t

    # QSettings' ini: a byte array in quotes, " and \ escaped, what is not
    # ASCII as \xHHHH
    @staticmethod
    def quoted(t):
        s = json.dumps(t, separators=(",", ":"), sort_keys=True)
        return '"@ByteArray(%s)"' % s.replace("\\", "\\\\").replace('"', '\\"')

    @staticmethod
    def unquoted(v):
        m = re.fullmatch(r'"?@ByteArray\((.*)\)"?', v or "", re.S)
        try:
            d = json.loads(re.sub(r'\\(["\\])', r"\1", m.group(1))) if m else {}
            return d if isinstance(d, dict) else {}
        except ValueError:
            return {}

    def apply(self, p, state):
        was = state.setdefault("kaint", {})
        for c in self.CONFS:
            if not os.path.isfile(c):
                continue
            old = was.get(c) or [ini_get(c, "settings", k) for k in ("colorScheme", "customTheme")]
            want = self.quoted(self.theme(p, self.unquoted(old[1])))
            if ini_get(c, "settings", "colorScheme") == "4" and ini_get(c, "settings", "customTheme") == want:
                continue
            if is_running(self.RUNNING):
                later(self.id)
                continue
            was[c] = old
            ini_set(c, "settings", "colorScheme", "4")
            ini_set(c, "settings", "customTheme", want)

    def revert(self, state):
        if state.get("kaint") and is_running(self.RUNNING):
            later("revert:" + self.id)
            state.setdefault("applied", []).append(self.id)
            return
        for c, old in (state.pop("kaint", None) or {}).items():
            if os.path.isfile(c) and ini_get(c, "settings", "colorScheme") == "4":
                for k, v in zip(("colorScheme", "customTheme"), old):
                    ini_set(c, "settings", k, v)



# Krita: its own colour schemes (KDE .colors files) in krita/color-schemes,
# the one in use kritarc [theme] Theme (KisMainWindow.cpp; ThemeManager reads
# every color-schemes/*.colors by its [General] Name, thememanager.cpp).
# Krita writes kritarc when it closes and reads the scheme when it starts:
# written while it is closed, as Kaint's.
class Krita(App):
    id, name, cmd = "krita", "Krita", "krita"
    flatpak = "org.kde.krita"
    VAR = os.path.join(HOME, ".var", "app", "org.kde.krita")
    PLACES = [(os.path.join(CONF, "kritarc"), os.path.join(DATA, "krita", "color-schemes")),
              (os.path.join(VAR, "config", "kritarc"), os.path.join(VAR, "data", "krita", "color-schemes"))]
    RUNNING = ("krita",)

    def installed(self):
        # (an AppImage has no command, but it has its settings)
        return has(self.cmd, self.flatpak) or any(os.path.isfile(rc) for rc, _ in self.PLACES)

    @staticmethod
    def scheme(p):
        r = adw_roles(p)
        bg, fg, acc = p["bg"], p["fg"], p["accent"]
        c = lambda h: "%d,%d,%d" % rgb(h)

        def sec(back, text):
            return {"BackgroundNormal": c(back), "BackgroundAlternate": c(mix(back, text, 0.04)),
                    "ForegroundNormal": c(text), "ForegroundInactive": c(mix(text, back, 0.4)),
                    "ForegroundActive": c(acc), "ForegroundLink": c(acc), "ForegroundVisited": c(r["purple"]),
                    "ForegroundNegative": c(r["red"]), "ForegroundNeutral": c(r["yellow"]),
                    "ForegroundPositive": c(r["green"]), "DecorationFocus": c(acc), "DecorationHover": c(acc)}
        sel = sec(acc, p["accent_fg"])
        sel["BackgroundAlternate"] = c(mix(acc, bg, 0.3))
        secs = [("Colors:Window", sec(bg, fg)), ("Colors:View", sec(r["view"], fg)),
                ("Colors:Button", sec(mix(bg, fg, 0.1), fg)), ("Colors:Selection", sel),
                ("Colors:Tooltip", sec(r["pop"], fg)), ("Colors:Complementary", sec(r["head"], fg)),
                ("Colors:Header", sec(r["head"], fg))]
        out = "# %s: written again when the style changes\n" % MARK
        out += "[General]\nName=Flamingo\nColorScheme=Flamingo\n\n"
        out += "[ColorEffects:Disabled]\nColor=%s\nColorAmount=0\nColorEffect=0\nContrastAmount=0.65\n" \
               "ContrastEffect=1\nIntensityAmount=0.1\nIntensityEffect=2\n\n" % c(bg)
        out += "[ColorEffects:Inactive]\nChangeSelectionColor=false\nEnable=false\n\n"
        for name, keys in secs:
            out += "[%s]\n" % name + "".join("%s=%s\n" % kv for kv in keys.items()) + "\n"
        out += "[KDE]\ncontrast=4\n"
        return out

    def apply(self, p, state):
        was = state.setdefault(self.id, {})
        text = self.scheme(p)
        for rc, d in self.PLACES:
            flat = rc.startswith(self.VAR)
            # (a Krita not started yet gets it for its first start)
            if not (os.path.isfile(rc) or (self.flatpak in flatpaks() if flat else shutil.which(self.cmd))):
                continue
            own = os.path.join(d, "Flamingo.colors")
            if read(own) != text:
                write(own, text)
            if ini_get(rc, "theme", "Theme") == "Flamingo":
                continue
            if is_running(self.RUNNING):
                later(self.id)
                continue
            was.setdefault(rc, ini_get(rc, "theme", "Theme"))
            ini_set(rc, "theme", "Theme", "Flamingo")

    def revert(self, state):
        if state.get(self.id) and is_running(self.RUNNING):
            later("revert:" + self.id)
            state.setdefault("applied", []).append(self.id)
            return
        was = state.pop(self.id, None) or {}
        for rc, d in self.PLACES:
            if os.path.isfile(rc) and ini_get(rc, "theme", "Theme") == "Flamingo":
                ini_set(rc, "theme", "Theme", was.get(rc))
            remove(os.path.join(d, "Flamingo.colors"))


# GIMP 3: dp0sk/adw-gimp3, its libadwaita look for GIMP, laid over the GTK 3
# style Flamingo already gives GTK 3 programs (~/.config/gtk-3.0: the
# style's named colours, which the theme reads). It knows only dark: its
# few colours of its own (dark greys, its text's tints) become the style's,
# so a light style has it too. Copied as GIMP's theme "Flamingo" into each
# of GIMP's own folders (GIMP/3.x, the Flatpak's too), and chosen in gimprc
# (theme, theme-color-scheme), which GIMP reads when it starts and writes
# when it quits: written while it is closed, as Krita's.
class Gimp(App):
    id, name, cmd = "gimp", "GIMP", "gimp"
    flatpak = "org.gimp.GIMP"
    REPO = "https://github.com/dp0sk/adw-gimp3"
    CREDIT = "adw-gimp3 by dp0sk"
    ROOTS = [os.path.join(CONF, "GIMP"), os.path.join(HOME, ".var", "app", "org.gimp.GIMP", "config", "GIMP")]
    RUNNING = ("gimp", "gimp-3.0", "gimp-3.2", "gimp-3")
    THEME = "Flamingo"

    def installed(self):
        return has(self.cmd, self.flatpak) or bool(self.dirs())

    def dirs(self):
        """GIMP 3's settings folders (3.0, 3.2…), the newest last."""
        out = []
        for r in self.ROOTS:
            try:
                names = os.listdir(r)
            except OSError:
                continue
            out += [os.path.join(r, n) for n in sorted(names, key=lambda n: [int(x) for x in n.split(".")])
                    if re.fullmatch(r"3\.\d+", n) and os.path.isdir(os.path.join(r, n))]
        return out

    @staticmethod
    def colours(css, p):
        bg, fg = p["bg"], p["fg"]
        fr, fgg, fb = rgb(fg)
        # (measured on Adwaita's dark window, #222226 under #ffffff: the
        # theme's greys are its text that far over its background)
        swap = {"rgb(44, 47, 47)": mix(bg, fg, 0.05), "rgb(84, 87, 87)": mix(bg, fg, 0.23),
                "rgb(56, 58, 58)": mix(bg, fg, 0.1)}
        for k, v in swap.items():
            css = css.replace(k, v)
        return re.sub(r"rgba\(222, 226, 223, ([0-9.]+)\)", lambda m: "rgba(%d, %d, %d, %s)" % (fr, fgg, fb, m.group(1)), css)

    def theme(self, p):
        src = theme_source("adw-gimp3", self.REPO, check="adw-gimp3/gimp.css")
        if not src:
            return None
        src = os.path.join(src, "adw-gimp3")
        out = {}
        for n in sorted(os.listdir(src)):
            if n.endswith(".css"):
                out[n] = self.colours(read(os.path.join(src, n)) or "", p)
        out["gimp.css"] = "/* %s: adw-gimp3 (github.com/dp0sk/adw-gimp3) in the style's colours, written again when it changes */\n" % MARK + out.get("gimp.css", "")
        return out

    def apply(self, p, state):
        files = self.theme(p)
        if not files:
            return
        was = state.setdefault(self.id, {})
        scheme = "dark" if p["dark"] else "light"
        # (the folders GIMP has used, else its newest: an old 3.0 one left
        # beside a 3.2 is not given a gimprc)
        dirs = [d for d in self.dirs() if os.path.isfile(os.path.join(d, "gimprc"))] or self.dirs()[-1:]
        for d in dirs:
            tdir = os.path.join(d, "themes", self.THEME)
            for n, text in files.items():
                if read(os.path.join(tdir, n)) != text:
                    write(os.path.join(tdir, n), text)
            rc = os.path.join(d, "gimprc")
            text = read(rc) or ""
            want = {"theme": '"%s"' % self.THEME, "theme-color-scheme": scheme}
            if all(self.rc_get(text, k) == v for k, v in want.items()):
                continue
            if is_running(self.RUNNING):
                later(self.id)
                continue
            mine = was.setdefault(rc, {})
            for k, v in want.items():
                if k not in mine:
                    mine[k] = self.rc_get(text, k)
                text = self.rc_set(text, k, v)
            write(rc, text)

    @staticmethod
    def rc_get(text, key):
        m = re.search(r"(?m)^\(%s (.*)\)\s*$" % re.escape(key), text)
        return m.group(1).strip() if m else None

    @staticmethod
    def rc_set(text, key, value):
        line = "(%s %s)" % (key, value)
        pat = r"(?m)^\(%s .*\)\s*$" % re.escape(key)
        if value is None:
            return re.sub(pat + r"\n?", "", text)
        if re.search(pat, text):
            return re.sub(pat, lambda m: line, text)
        # (before the closing comment GIMP writes, or at the end)
        m = re.search(r"(?m)^# end of gimprc", text)
        return text[:m.start()] + line + "\n\n" + text[m.start():] if m else text.rstrip("\n") + ("\n" if text else "") + line + "\n"

    def revert(self, state):
        if state.get(self.id) and is_running(self.RUNNING):
            later("revert:" + self.id)
            state.setdefault("applied", []).append(self.id)
            return
        was = state.pop(self.id, None) or {}
        for d in self.dirs():
            rc = os.path.join(d, "gimprc")
            text = read(rc)
            if text and self.rc_get(text, "theme") == '"%s"' % self.THEME:
                for k, v in (was.get(rc) or {"theme": None, "theme-color-scheme": None}).items():
                    text = self.rc_set(text, k, v)
                write(rc, text)
            shutil.rmtree(os.path.join(d, "themes", self.THEME), ignore_errors=True)


# Programs whose look is chosen by an environment variable read when they
# start: set for their launcher, the desktop entry's Exec (the user's copy
# of it, made from the system's when there is none) and the Flatpak's own
# environment (flatpak override).
class EnvApp(App):
    flatpak = ""
    DESKTOP = ""
    ENV = ()

    @property
    def prefix(self):
        return "env " + " ".join("%s=%s" % kv for kv in self.ENV) + " "

    def installed(self):
        return has(self.cmd, self.flatpak)

    def system_entry(self):
        dirs = (os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":")
        for d in dirs:
            p = os.path.join(d, "applications", self.DESKTOP)
            if os.path.isfile(p):
                return p
        return None

    def apply(self, p, state):
        mine = state.setdefault(self.id, {})
        if shutil.which(self.cmd):
            own = os.path.join(DATA, "applications", self.DESKTOP)
            text = read(own)
            if text is None:
                src = self.system_entry()
                text = read(src) if src else None
                if text is not None:
                    mine["made"] = True
            if text is not None:
                first = re.escape(self.ENV[0][0])
                new = re.sub(r"(?m)^(Exec=)(?!env %s=)(.*)$" % first, lambda m: m.group(1) + self.prefix + m.group(2), text)
                if new != text or not os.path.exists(own):
                    write(own, new)
        if self.flatpak and self.flatpak in flatpaks():
            try:
                subprocess.run(["flatpak", "override", "--user"] + ["--env=%s=%s" % kv for kv in self.ENV] + [self.flatpak],
                               capture_output=True, timeout=20)
                mine["flatpak"] = True
            except Exception:
                pass

    def revert(self, state):
        mine = state.pop(self.id, None) or {}
        own = os.path.join(DATA, "applications", self.DESKTOP)
        text = read(own)
        if text is not None:
            back = text.replace("Exec=" + self.prefix, "Exec=")
            # (a copy made only for this, unchanged since: gone again)
            src = self.system_entry()
            if mine.get("made") and src and read(src) == back:
                remove(own)
            elif back != text:
                write(own, back)
        if mine.get("flatpak"):
            try:
                subprocess.run(["flatpak", "override", "--user"] + ["--unset-env=%s" % k for k, _ in self.ENV] + [self.flatpak],
                               capture_output=True, timeout=20)
            except Exception:
                pass


# Nicotine+: GTK 4 with libadwaita, which it uses only in a GNOME session
# (pynicotine/gtkgui/application.py reads XDG_CURRENT_DESKTOP) unless
# NICOTINE_LIBADWAITA says so; NICOTINE_GTK_VERSION picks GTK 4
class Nicotine(EnvApp):
    id, name, cmd = "nicotine", "Nicotine+", "nicotine"
    flatpak = "org.nicotine_plus.Nicotine"
    DESKTOP = "org.nicotine_plus.Nicotine.desktop"
    ENV = (("NICOTINE_GTK_VERSION", "4"), ("NICOTINE_LIBADWAITA", "1"))


# MusicBrainz Picard: on Linux it sets Qt's Fusion style and its own
# palette (picard/ui/theme.py), over the Qt style Flamingo gives every Qt
# program (Kvantum's Flamingo theme); PICARD_FORCE_FUSION=0 leaves the
# system's
class Picard(EnvApp):
    id, name, cmd = "picard", "MusicBrainz Picard", "picard"
    flatpak = "org.musicbrainz.Picard"
    DESKTOP = "org.musicbrainz.Picard.desktop"
    ENV = (("PICARD_FORCE_FUSION", "0"),)

    # and then its own palette: tools/picard-run.py keeps the style's (the
    # Flatpak, whose Python is its own, gets the style alone)
    @property
    def prefix(self):
        return EnvApp.prefix.fget(self) + "python3 %s " % shlex.quote(os.path.join(HERE, "picard-run.py"))


class LevelStore:
    """A Chromium (Electron) app's localStorage, a LevelDB folder, read and
    written while the app is closed: its newest value of a key, from the
    logs and the tables (Snappy-compressed blocks too), and a put or a
    delete appended to its log as LevelDB writes one (a record of a write
    batch, with the next sequence number, CRC32C). Keys are
    `_ORIGIN\\x00\\x01NAME`; values a byte saying how the text is kept (1:
    Latin-1, 0: UTF-16) and the text. Blockbench is the first to need it."""

    BLOCK = 32768
    _CRC = None

    def __init__(self, folder, origin="file://"):
        self.dir = folder
        self.origin = origin

    def key(self, name):
        return b"_" + self.origin.encode() + b"\x00\x01" + name.encode()

    @staticmethod
    def text_of(raw):
        if raw is None:
            return None
        if raw[:1] == b"\x01":
            return raw[1:].decode("latin-1")
        if raw[:1] == b"\x00":
            return raw[1:].decode("utf-16-le", "replace")
        return None

    @staticmethod
    def raw_of(text):
        try:
            return b"\x01" + text.encode("latin-1")
        except UnicodeEncodeError:
            return b"\x00" + text.encode("utf-16-le")

    # -- its pieces

    @staticmethod
    def _varint(b, i):
        r = s = 0
        while True:
            c = b[i]
            i += 1
            r |= (c & 0x7f) << s
            s += 7
            if c < 0x80:
                return r, i

    @staticmethod
    def _put_varint(n):
        out = bytearray()
        while True:
            c = n & 0x7f
            n >>= 7
            if n:
                out.append(c | 0x80)
            else:
                out.append(c)
                return bytes(out)

    @classmethod
    def _crc32c(cls, data):
        if cls._CRC is None:
            t = []
            for i in range(256):
                c = i
                for _ in range(8):
                    c = (c >> 1) ^ 0x82F63B78 if c & 1 else c >> 1
                t.append(c)
            cls._CRC = t
        c = 0xFFFFFFFF
        for b in data:
            c = cls._CRC[(c ^ b) & 0xFF] ^ (c >> 8)
        return c ^ 0xFFFFFFFF

    @classmethod
    def _masked(cls, data):
        c = cls._crc32c(data)
        return ((((c >> 15) | (c << 17)) & 0xFFFFFFFF) + 0xa282ead8) & 0xFFFFFFFF

    @classmethod
    def _records(cls, data):
        """The records of a log-format file (a log or the manifest)."""
        out, frag, pos = [], b"", 0
        while pos + 7 <= len(data):
            left = cls.BLOCK - pos % cls.BLOCK
            if left < 7:
                pos += left
                continue
            _, ln, t = struct.unpack("<IHB", data[pos:pos + 7])
            if t == 0 and ln == 0:
                pos += left
                continue
            payload = data[pos + 7:pos + 7 + ln]
            pos += 7 + ln
            if t == 1:
                out.append(payload)
            elif t == 2:
                frag = payload
            elif t == 3:
                frag += payload
            elif t == 4:
                out.append(frag + payload)
                frag = b""
        return out

    @staticmethod
    def _snappy(src):
        n, i = LevelStore._varint(src, 0)
        out = bytearray()
        while i < len(src):
            tag = src[i]
            i += 1
            kind = tag & 3
            if kind == 0:
                ln = tag >> 2
                if ln >= 60:
                    nb = ln - 59
                    ln = int.from_bytes(src[i:i + nb], "little")
                    i += nb
                ln += 1
                out += src[i:i + ln]
                i += ln
                continue
            if kind == 1:
                ln = ((tag >> 2) & 7) + 4
                off = ((tag >> 5) << 8) | src[i]
                i += 1
            elif kind == 2:
                ln = (tag >> 2) + 1
                off = int.from_bytes(src[i:i + 2], "little")
                i += 2
            else:
                ln = (tag >> 2) + 1
                off = int.from_bytes(src[i:i + 4], "little")
                i += 4
            for _ in range(ln):
                out.append(out[-off])
        return bytes(out[:n])

    def _block(self, data, off, size):
        raw, kind = data[off:off + size], data[off + size]
        return self._snappy(raw) if kind == 1 else raw

    def _block_entries(self, blk):
        n = struct.unpack("<I", blk[-4:])[0]
        end = len(blk) - 4 - 4 * n
        i, last = 0, b""
        while i < end:
            shared, i = self._varint(blk, i)
            ns, i = self._varint(blk, i)
            vl, i = self._varint(blk, i)
            k = last[:shared] + blk[i:i + ns]
            i += ns
            yield k, blk[i:i + vl]
            i += vl
            last = k

    def _table(self, path, want):
        """(sequence, value or None for a deletion) of the key in a table."""
        best = None
        try:
            with open(path, "rb") as f:
                data = f.read()
            foot = data[-48:]
            _, i = self._varint(foot, 0)
            _, i = self._varint(foot, i)
            io, i = self._varint(foot, i)
            isz, i = self._varint(foot, i)
            for _, h in self._block_entries(self._block(data, io, isz)):
                bo, j = self._varint(h, 0)
                bs, j = self._varint(h, j)
                for k, v in self._block_entries(self._block(data, bo, bs)):
                    if k[:-8] == want:
                        tag = struct.unpack("<Q", k[-8:])[0]
                        if best is None or tag >> 8 > best[0]:
                            best = (tag >> 8, v if tag & 0xff == 1 else None)
        except (OSError, IndexError, struct.error, ValueError):
            pass
        return best

    def _batches(self, data):
        for r in self._records(data):
            if len(r) < 12:
                continue
            seq, cnt = struct.unpack("<QI", r[:12])
            i, ops = 12, []
            try:
                for n in range(cnt):
                    tag = r[i]
                    i += 1
                    kl, i = self._varint(r, i)
                    k = r[i:i + kl]
                    i += kl
                    v = None
                    if tag == 1:
                        vl, i = self._varint(r, i)
                        v = r[i:i + vl]
                        i += vl
                    ops.append((seq + n, k, v))
            except IndexError:
                pass
            yield seq, cnt, ops

    def _files(self, ext):
        try:
            return sorted(os.path.join(self.dir, f) for f in os.listdir(self.dir) if f.endswith(ext))
        except OSError:
            return []

    def _last_sequence(self):
        last = 0
        for m in self._files(""):
            if not os.path.basename(m).startswith("MANIFEST-"):
                continue
            try:
                data = open(m, "rb").read()
            except OSError:
                continue
            for r in self._records(data):
                i = 0
                try:
                    while i < len(r):
                        tag, i = self._varint(r, i)
                        if tag in (2, 3, 4, 9):
                            v, i = self._varint(r, i)
                            if tag == 4:
                                last = max(last, v)
                        elif tag == 1:
                            n, i = self._varint(r, i)
                            i += n
                        elif tag == 5:
                            _, i = self._varint(r, i)
                            n, i = self._varint(r, i)
                            i += n
                        elif tag == 6:
                            _, i = self._varint(r, i)
                            _, i = self._varint(r, i)
                        elif tag == 7:
                            _, i = self._varint(r, i)
                            _, i = self._varint(r, i)
                            _, i = self._varint(r, i)
                            for _ in range(2):
                                n, i = self._varint(r, i)
                                i += n
                        else:
                            break
                except IndexError:
                    pass
        for lg in self._files(".log"):
            try:
                for seq, cnt, _ in self._batches(open(lg, "rb").read()):
                    last = max(last, seq + cnt - 1)
            except OSError:
                pass
        return last

    # -- what it is for

    def get(self, name):
        """The value's text (None: not there)."""
        want, best = self.key(name), None
        for t in self._files(".ldb") + self._files(".sst"):
            got = self._table(t, want)
            if got and (best is None or got[0] > best[0]):
                best = got
        for lg in self._files(".log"):
            try:
                data = open(lg, "rb").read()
            except OSError:
                continue
            for _, _, ops in self._batches(data):
                for s, k, v in ops:
                    if k == want and (best is None or s > best[0]):
                        best = (s, v)
        return self.text_of(best[1]) if best else None

    def busy(self):
        """Whether the app has it open (its LOCK held)."""
        import fcntl
        try:
            fd = os.open(os.path.join(self.dir, "LOCK"), os.O_RDWR | os.O_CREAT, 0o644)
        except OSError:
            return True
        try:
            fcntl.lockf(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            fcntl.lockf(fd, fcntl.LOCK_UN)
            return False
        except OSError:
            return True
        finally:
            os.close(fd)

    def write(self, values):
        """Puts (a text) or deletes (None) these names in one batch, at the
        end of the newest log. False when the app has it open, or there is
        no log to add to."""
        logs = self._files(".log")
        if not logs or self.busy():
            return False
        ops = b""
        for name, text in values.items():
            k = self.key(name)
            if text is None:
                ops += b"\x00" + self._put_varint(len(k)) + k
            else:
                v = self.raw_of(text)
                ops += b"\x01" + self._put_varint(len(k)) + k + self._put_varint(len(v)) + v
        batch = struct.pack("<QI", self._last_sequence() + 1, len(values)) + ops
        log = logs[-1]
        pos = os.path.getsize(log)
        out, first = bytearray(), True
        while True:
            left = self.BLOCK - pos % self.BLOCK
            if left < 7:
                out += b"\x00" * left
                pos += left
                continue
            room = left - 7
            piece, batch = batch[:room], batch[room:]
            t = (1 if first else 4) if not batch else (2 if first else 3)
            out += struct.pack("<IHB", self._masked(bytes([t]) + piece), len(piece), t) + piece
            pos += 7 + len(piece)
            first = False
            if not batch:
                break
        with open(log, "ab") as f:
            f.write(out)
            f.flush()
            os.fsync(f.fileno())
        return True


class Blockbench(App):
    # Blockbench: a custom theme of its own (Settings › Theme's "custom"),
    # every one of its colours from the style. It keeps the theme chosen in
    # its localStorage (LevelStore above), read when it starts: written
    # while it is closed, and once it is (later) when it is open
    id, name, cmd = "blockbench", "Blockbench", "blockbench"
    flatpak = "net.blockbench.Blockbench"
    ROOTS = [os.path.join(CONF, "Blockbench"),
             os.path.join(HOME, ".var", "app", "net.blockbench.Blockbench", "config", "Blockbench")]
    RUNNING = ("blockbench",)

    def installed(self):
        return has(self.cmd, self.flatpak) or any(os.path.isdir(r) for r in self.ROOTS)

    def stores(self):
        return [LevelStore(os.path.join(r, "Local Storage", "leveldb")) for r in self.ROOTS
                if os.path.isdir(os.path.join(r, "Local Storage", "leveldb"))]

    def theme(self, p):
        r = adw_roles(p)
        bg, fg, dark = p["bg"], p["fg"], p["dark"]
        k = (lambda d, l: d if dark else l)
        # (its roles, from its own Dark and Light themes: ui the panels, back
        # behind them, dark the fields and the deepest, frame round the 3D
        # view, elevated menus and dialogs, bright_ui the tooltips)
        colors = {"ui": bg, "back": k(mix(bg, "#000000", 0.18), mix(bg, fg, 0.05)),
                  "dark": k(mix(bg, "#000000", 0.32), mix(bg, fg, 0.1)), "border": k(mix(bg, "#000000", 0.32), mix(bg, fg, 0.2)),
                  "selected": mix(bg, fg, 0.14), "elevated": r["pop"], "button": mix(bg, fg, 0.12),
                  "bright_ui": k(mix(fg, "#ffffff", 0.5), "#ffffff"), "accent": p["accent"],
                  "frame": k(mix(bg, "#000000", 0.45), mix(bg, fg, 0.15)), "text": fg,
                  "light": k("#ffffff", "#111111"), "accent_text": p["accent_fg"], "bright_ui_text": k(bg, fg),
                  "subtle_text": r["muted"], "grid": mix(bg, fg, 0.18), "wireframe": mix(p["accent"], bg, 0.35),
                  "checkerboard": k(mix(bg, "#000000", 0.25), mix(bg, fg, 0.06))}
        return json.dumps({"name": "Flamingo", "author": "Flamingo", "id": "flamingo", "source": "custom",
                           "borders": False, "css": "", "thumbnail": "", "main_font": "", "headline_font": "",
                           "code_font": "", "colors": colors, "option_values": {}}, separators=(",", ":"))

    def apply(self, p, state):
        was = state.setdefault("blockbench", {})
        want = self.theme(p)
        for s in self.stores():
            if s.get("theme") == want:
                continue
            # (its LOCK is not always held while it runs: its processes too)
            if s.busy() or is_running(self.RUNNING):
                later(self.id)
                continue
            if s.dir not in was:
                was[s.dir] = s.get("theme")
            s.write({"theme": want})

    def revert(self, state):
        kept = state.get("blockbench") or {}
        for s in self.stores():
            if s.dir in kept and (s.busy() or is_running(self.RUNNING)):
                later("revert:" + self.id)
                state.setdefault("applied", []).append(self.id)
                return
        for d, old in (state.pop("blockbench", None) or {}).items():
            s = LevelStore(d)
            cur = s.get("theme") or ""
            # (only if it is still ours: one chosen since in Blockbench stays)
            if '"id":"flamingo"' in cur and '"source":"custom"' in cur:
                s.write({"theme": old})

class Signal(App):
    # Signal Desktop, the Flatpak: it has no themes, so its app.asar (the
    # Electron archive all of it is in) is edited, in a copy. The app's files
    # are copied to ~/.local/share/flamingo/signal (sharing the disk's blocks
    # where the file system can), and the launcher in Signal's place starts
    # Flatpak with that copy as /app (flatpak run --app-path): no root, and
    # the Signal that Flatpak installed and updates is never written to. In
    # the copy's archive:
    #   - its style sheets' colours are made variables, each with Signal's own
    #     colour to fall back on: --fl-MODE-NAME for the ones it names itself
    #     (--axo-color-NAME), --fl-MODE-HEX for the ones written as numbers;
    #   - its main script gets LOADER at its end, which puts the style's file
    #     (~/.var/app/…/config/flamingo-signal.css, those variables) in every
    #     window, and again when it changes: a new style shows at once.
    # An update of Signal is another commit: the launcher makes that one's
    # copy first, and starts Signal as it is when that fails.
    id, name = "signal", "Signal"
    FLATPAK = "org.signal.Signal"
    VERSION = "1"           # (of what is done to the archive: a new one is made when it changes)
    DIR = os.path.join(DATA, "flamingo", "signal")
    CSS = os.path.join(HOME, ".var", "app", "org.signal.Signal", "config", "flamingo-signal.css")
    DESKTOP = os.path.join(DATA, "applications", "org.signal.Signal.desktop")
    RUNNING = ("signal-desktop",)
    LOADER = r"""
;(() => { // Flamingo: the style's colours in every window, again when they change
  try {
    const { app } = require("electron"), fs = require("fs"), path = require("path");
    const dir = process.env.XDG_CONFIG_HOME, name = "flamingo-signal.css";
    if (!dir) return;
    const windows = new Map();
    const put = (w) => {
      const s = windows.get(w);
      if (!s) return;
      s.turn = s.turn.then(async () => {
        if (w.isDestroyed()) return;
        let css = "";
        try { css = fs.readFileSync(path.join(dir, name), "utf8"); } catch {}
        const old = s.key;
        s.key = css ? await w.insertCSS(css) : null;
        if (old) await w.removeInsertedCSS(old);
      }).catch(() => {});
    };
    app.on("web-contents-created", (_, w) => {
      windows.set(w, { key: null, turn: Promise.resolve() });
      w.on("dom-ready", () => { const s = windows.get(w); if (s) { s.key = null; put(w); } });
      w.once("destroyed", () => windows.delete(w));
    });
    let soon;
    fs.watch(dir, (_, f) => {
      if (f && f !== name) return;
      clearTimeout(soon);
      soon = setTimeout(() => { for (const w of windows.keys()) put(w); }, 150);
    });
  } catch (e) { console.error("Flamingo:", e); }
})();
"""

    def installed(self):
        return self.FLATPAK in flatpaks()

    # -- the archive
    @staticmethod
    def variables(css):
        """A style sheet of Signal's with its colours as variables."""
        css = re.sub(r"--axo-color-([\w-]+):light-dark\(((?:[^(),]|\([^()]*\))+),((?:[^(),]|\([^()]*\))+)\)",
                     r"--axo-color-\1:light-dark(var(--fl-l-\1,\2),var(--fl-d-\1,\3))", css)
        number = re.compile(r"#[0-9a-fA-F]{6}\b|#[0-9a-fA-F]{3}\b")

        def var(mode, h, fill):
            h6 = h[1:].lower()
            h6 = h6 if len(h6) == 6 else "".join(x * 2 for x in h6)
            return "var(--fl-%s%s-%s,%s)" % (mode, "f" if fill else "", h6, h)

        def rule(m):
            sel, body = m.group(1), m.group(2)
            dark = ".dark-theme" in sel
            out = []
            for d in re.split(r";(?![^(]*\))", body):
                k, c, v = d.partition(":")
                k = k.strip()
                if c and not k.startswith("--") and "url(" not in v and "#" in v:
                    fill = k.startswith("background")
                    if "light-dark(" in v:
                        one = lambda mode, a: var(mode, a, fill) if number.fullmatch(a) else a
                        v = re.sub(r"light-dark\(\s*((?:[^(),]|\([^()]*\))+?)\s*,\s*((?:[^(),]|\([^()]*\))+?)\s*\)",
                                   lambda q: "light-dark(%s,%s)" % (one("l", q.group(1)), one("d", q.group(2))), v)
                    else:
                        v = number.sub(lambda q: var("d" if dark else "b", q.group(0), fill), v)
                out.append(k + c + v if c else d)
            return sel + "{" + ";".join(out) + "}"
        return re.sub(r"([^{}]+)\{([^{}]*)\}", rule, css)

    @classmethod
    def patch(cls, src, dst):
        """src, an app.asar, written to dst with the changed files at its end."""
        with open(src, "rb") as f:
            _, head, _, size = struct.unpack("<4I", f.read(16))
            tree = json.loads(f.read(size))
            base = 8 + head

            def node(p):
                n = tree
                for x in p.split("/"):
                    n = n["files"][x]
                return n

            def get(p):
                n = node(p)
                f.seek(base + int(n["offset"]))
                return f.read(n["size"])
            main = os.path.normpath(json.loads(get("package.json"))["main"])
            new = {main: get(main) + cls.LOADER.encode()}
            for p in ("stylesheets/manifest.css", "stylesheets/manifest_bridge.css", "stylesheets/tailwind.css"):
                try:
                    old = get(p).decode()
                except KeyError:
                    continue
                new[p] = cls.variables(old).encode()
            if b"--fl-d-surface-primary" not in b"".join(new.values()):
                raise ValueError("Signal's style sheets are not as they were: its colours were not found")
            end = os.path.getsize(src) - base
            tail = b""
            for p, data in new.items():
                n = node(p)
                n["offset"], n["size"] = str(end + len(tail)), len(data)
                block = (n.get("integrity") or {}).get("blockSize", 4194304)
                n["integrity"] = {"algorithm": "SHA256", "hash": hashlib.sha256(data).hexdigest(), "blockSize": block,
                                  "blocks": [hashlib.sha256(data[i:i + block]).hexdigest() for i in range(0, max(len(data), 1), block)]}
                tail += data
            text = json.dumps(tree, separators=(",", ":"), ensure_ascii=False).encode()
            pad = -len(text) % 4
            with open(dst + ".new", "wb") as o:
                # (Chromium's Pickle: the header's size, then the header, a
                # string with its length, padded to four bytes)
                o.write(struct.pack("<4I", 4, len(text) + pad + 8, len(text) + pad + 4, len(text)) + text + b"\0" * pad)
                f.seek(base)
                shutil.copyfileobj(f, o, 1 << 20)
                o.write(tail)
        os.replace(dst + ".new", dst)

    def info(self, what):
        return subprocess.run(["flatpak", "info", what, self.FLATPAK], capture_output=True, text=True).stdout.strip()

    def build(self):
        """The copy for the Signal installed now: its folder, or None."""
        commit, loc = self.info("--show-commit"), self.info("--show-location")
        if not commit or not loc:
            return None
        d = os.path.join(self.DIR, commit[:16] + "-" + self.VERSION)
        if not os.path.isfile(os.path.join(d, ".flamingo")):
            import fcntl
            os.makedirs(self.DIR, exist_ok=True)
            with open(os.path.join(self.DIR, ".lock"), "w") as lk:
                fcntl.flock(lk, fcntl.LOCK_EX)
                if not os.path.isfile(os.path.join(d, ".flamingo")):
                    shutil.rmtree(d, ignore_errors=True)
                    tmp = d + ".part"
                    shutil.rmtree(tmp, ignore_errors=True)
                    subprocess.run(["cp", "-r", "--no-preserve=ownership", "--preserve=mode,links", "--reflink=auto",
                                    os.path.join(loc, "files"), tmp], check=True)
                    asar = os.path.join(tmp, "Signal", "resources", "app.asar")
                    self.patch(os.path.join(loc, "files", "Signal", "resources", "app.asar"), asar)
                    write(os.path.join(tmp, ".flamingo"), commit + "\n")
                    os.rename(tmp, d)
        if not is_running(self.RUNNING):
            for x in glob.glob(os.path.join(self.DIR, "*-*")):
                if x != d:
                    shutil.rmtree(x, ignore_errors=True)
        return d

    def launcher(self):
        loc = self.info("--show-location")
        entry = read(os.path.join(loc, "export", "share", "applications", self.FLATPAK + ".desktop"))
        if not entry:
            return
        run = os.path.join(self.DIR, "run.sh")
        write(run, """#!/bin/sh
# %s: Signal with the style's
# colours (tools/adapt-apps.py, Signal). As Flatpak installed it when its
# copy cannot be made.
c=$(flatpak info --show-commit %s 2>/dev/null | cut -c1-16)
d=%s/$c-%s
[ -f "$d/.flamingo" ] || python3 %s signal >/dev/null 2>&1
[ -n "$c" ] && [ -f "$d/.flamingo" ] && exec flatpak run --app-path="$d" --file-forwarding %s "$@"
exec flatpak run --file-forwarding %s "$@"
""" % (MARK, self.FLATPAK, shlex_q(self.DIR), self.VERSION, shlex_q(os.path.realpath(__file__)), self.FLATPAK, self.FLATPAK))
        os.chmod(run, 0o755)
        entry = re.sub(r"(?m)^Exec=.*?%s(.*)$" % re.escape(self.FLATPAK), lambda m: 'Exec="%s"%s' % (run, m.group(1)), entry)
        write(self.DESKTOP, entry.rstrip("\n") + "\nX-Flamingo=signal\n")

    # -- the colours
    def css(self, p):
        r = adw_roles(p)
        bg, fg, acc, dark = r["bg"], r["fg"], r["accent"], r["dark"]
        m = "d" if dark else "l"
        t = lambda a: mix(bg, fg, a)
        # (a colour white text reads on: the accent, darker where it has to be)
        def deep(c):
            a = 0
            while contrast(mix(c, "#000000", a), "#ffffff") < 4.5 and a < 0.9:
                a += 0.03
            return mix(c, "#000000", a)
        mine, mine2 = deep(mix(acc, bg, 0.25) if dark else acc), deep(mix(acc, bg, 0.15) if dark else mix(acc, "#000000", 0.1))
        red, green, yellow = r["red"], r["green"], r["yellow"]
        text = lambda a: "rgb(%d %d %d / %s)" % (rgb(fg) + (a,))
        of = lambda c, a: "rgb(%d %d %d / %s)" % (rgb(c) + (a,))
        v = {"label-primary": fg, "label-secondary": text(0.7), "label-placeholder": text(0.5), "label-disabled": text(0.4),
             "label-primary-inverted": bg, "label-accent": acc, "label-accent-disabled": of(acc, 0.4),
             "label-affirmative": green, "label-affirmative-disabled": of(green, 0.4), "label-warning": yellow,
             "label-warning-disabled": of(yellow, 0.4), "label-safety": r["orange"], "label-destructive": red,
             "label-destructive-disabled": of(red, 0.4),
             "surface-primary": bg, "surface-secondary": r["side"], "surface-tertiary": t(0.08), "surface-quaternary": t(0.14),
             "surface-card": r["card"], "surface-message-incoming": t(0.12), "surface-message-outgoing": mine,
             "material-primary": bg, "material-secondary": r["side"], "material-tertiary": r["pop"],
             "material-tertiary-pressed": mix(r["pop"], fg, 0.06), "material-quaternary": t(0.12),
             "material-quaternary-pressed": t(0.16), "material-dialog": r["pop"],
             "fill-primary": text(0.1), "fill-primary-pressed": text(0.15), "fill-secondary": text(0.12),
             "fill-secondary-pressed": text(0.18), "fill-tertiary": text(0.18), "fill-tertiary-pressed": text(0.24),
             "fill-control": text(0.1), "fill-control-pressed": text(0.15), "fill-inverted": mix(fg, bg, 0.06),
             "fill-inverted-pressed": mix(fg, bg, 0.14), "fill-accent": mine, "fill-accent-pressed": mine2,
             "fill-accent-tint": of(acc, 0.16), "fill-accent-tint-pressed": of(acc, 0.22),
             "fill-affirmative": deep(green), "fill-affirmative-pressed": mix(deep(green), "#000000", 0.1),
             "fill-affirmative-tint": of(green, 0.16), "fill-affirmative-tint-pressed": of(green, 0.22),
             "fill-destructive": deep(red), "fill-destructive-pressed": mix(deep(red), "#000000", 0.1),
             "fill-destructive-tint": of(red, 0.16), "fill-destructive-tint-pressed": of(red, 0.22),
             "fill-warning-tint": of(yellow, 0.16), "fill-warning-tint-pressed": of(yellow, 0.2),
             "border-primary": text(0.15), "border-secondary": text(0.25), "border-selected": acc,
             "border-focused-inner": bg, "border-focused-outer": of(acc, 0.8),
             "legacy-conversation-header-bg": bg, "legacy-signal-conversation-bg": bg,
             "legacy-official-chat-badge-bg": of(acc, 0.2), "legacy-official-chat-badge-text": acc}
        out = ["--fl-%s-%s: %s" % (m, k, c) for k, c in v.items()]
        # its greys written as numbers, by how far each is from the window's
        # grey to the text's (1b1b1b to e9e9e9 in its dark look, f6f6f6 to
        # 1b1b1b in its light one): as far from the style's to its text's.
        # (b: the rules for both looks, which are its light one's unless the
        # dark one says otherwise. White there is as often text on a colour)
        greys = ("121212", "1b1b1b", "262626", "2e2e2e", "343434", "3b3b3b", "4a4a4a", "545454", "5e5e5e", "848484",
                 "b9b9b9", "c6c6c6", "dedede", "e9e9e9", "f0f0f0", "f6f6f6")
        for g in greys + (("ffffff",) if dark else ()):
            n = int(g[:2], 16)
            a = (n - 0x1b) / (0xe9 - 0x1b) if dark else (0xf6 - n) / (0xf6 - 0x1b)
            c = t(min(max(a, 0), 1))
            for mode in ("d",) if dark else ("l", "b"):
                out += ["--fl-%s-%s: %s" % (mode, g, c), "--fl-%sf-%s: %s" % (mode, g, c)]
        for g in ("2c6bed", "406ec9", "6191f3", "abc4f8", "b0c8f9", "3b45fd"):
            for mode in ("d", "b", "l"):
                out += ["--fl-%s-%s: %s" % (mode, g, acc), "--fl-%sf-%s: %s" % (mode, g, mine if g in ("2c6bed", "406ec9", "3b45fd") else acc)]
        for g in ("f44336", "ff261f", "fb4332"):
            for mode in ("d", "b", "l"):
                out += ["--fl-%s-%s: %s" % (mode, g, red), "--fl-%sf-%s: %s" % (mode, g, deep(red))]
        # the accent's buttons in the accent itself, its own text on them (the
        # rest of what the accent fills has Signal's white text)
        on = of(r["accent_fg"], 0.5) if r["accent_fg"].startswith("#") else r["accent_fg"]
        buttons = ":is(.axo-button-strong-primary, .module-Button--primary, .bg-accent, [aria-pressed=true].aria-pressed\\:bg-accent)"
        extra = ("%s { --axo-color-fill-accent: %s; --axo-color-fill-accent-pressed: %s; --axo-color-label-primary-oncolor: %s; "
                 "--axo-color-label-disabled-oncolor: %s; }\n") % (buttons, acc, mix(acc, fg, 0.15), r["accent_fg"], on)
        # one's own messages in the chat colour Signal starts with
        # (ultramarine); a chat's colour chosen in Signal stays
        extra += ('.module-message__container--outgoing[style*="0552f0" i] { --module-message__container-bg: %s !important; }\n' % mine)
        extra += ("::selection { background-color: %s; }\n" % of(acc, 0.35))
        # (white text on the unread count; the card of the code to scan, always
        # white: its links too light on it in a dark style)
        extra += ".NavTabs__ItemUnreadBadge { background-color: %s !important; }\n" % deep(red)
        extra += ".module-InstallScreenQrCodeNotScannedStep__contents { --fl-b-2c6bed: %s; --fl-bf-2c6bed: %s; }\n" % (mine, mine)
        scope = ":root, body"
        return "/* %s: written again when the style changes */\n%s {\n  %s;\n}\n%s" % (MARK, scope, ";\n  ".join(out), extra)

    def apply(self, p, state):
        if "signal" not in state:
            # (a launcher of the user's own in its place: put back when turned off)
            old = read(self.DESKTOP)
            state["signal"] = {"desktop": None if old and "X-Flamingo=signal" in old else old}
        write(self.CSS, self.css(p))
        if not self.build():
            raise OSError("its copy could not be made")
        self.launcher()

    def revert(self, state):
        old = (state.pop("signal", None) or {}).get("desktop")
        if old:
            write(self.DESKTOP, old)
        elif "X-Flamingo=signal" in (read(self.DESKTOP) or ""):
            remove(self.DESKTOP)
        # (an open Signal goes back to its own colours at once)
        remove(self.CSS)
        remove(os.path.join(self.DIR, "run.sh"))
        # (what it runs from stays until it is closed, unless it is turned on again)
        subprocess.Popen(["sh", "-c", 'while pgrep -u "$(id -u)" -x signal-desktop >/dev/null; do sleep 5; done; '
                          '[ -e "$1/run.sh" ] || rm -rf "$1"', "sh", self.DIR], start_new_session=True,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


class WayVR(App):
    # WayVR (the desktop overlay for VR, an AppImage or a package): a palette
    # of its own for all of it, the dashboard too (~/.config/wayvr/palettes/
    # flamingo.json), and Adwaita's look for its watch, keyboard, messages,
    # volume display, title bars and edit mode, which it lets a theme replace
    # (~/.config/wayvr/theme/gui). Those are made from the installed WayVR's
    # own layouts, read from its program, with only the looks changed: what
    # each button does, and what a newer WayVR adds, stays as it has it. One
    # that does not come out whole is left to WayVR's own. Flat, and its
    # corners by ui_round_multiplier (x 1.5: 6 is a button's 9 px, 10 a
    # popover's 15). Where Adwaita has an icon that means the same, it takes
    # the place of WayVR's (theme/gui/flamingo/). Read when WayVR starts.
    id, name = "wayvr", "WayVR"
    DIR = os.path.join(CONF, "wayvr")
    THEME = os.path.join(DIR, "theme")
    PALETTE = os.path.join(DIR, "palettes", "flamingo.json")
    CONF_D = os.path.join(DIR, "conf.d")
    OURS = os.path.join(CONF_D, "50-flamingo.json")
    SAVED = os.path.join(CONF_D, "zz-saved-config.json5")     # (the dashboard's settings, read last)
    CACHE = os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.join(HOME, ".cache"), "flamingo", "wayvr")
    KEYS = {"color_palette": "flamingo.json", "ui_round_multiplier": 1.5, "ui_gradient_intensity": 0.0, "opaque_background": True}
    RUNNING = ("wayvr",)
    # which layout is which, by an id only it has (the program names them elsewhere)
    LAYOUTS = {"watch": "devices_root", "keyboard": "keyboard_root", "toast": "sprite_bell", "osd": "rect_track",
               "edit": "top_lock", "whisper": "rect_vu_meter", "grab-help": "grabbing_watch"}
    ICONS = {"watch/keyboard": "input-keyboard", "watch/edit": "document-edit", "watch/recenter": "find-location",
             "watch/fix-floor": "go-bottom", "edit/screen": "video-display", "edit/delete": "user-trash",
             "edit/close": "window-close", "edit/check": "object-select", "icons/bell": "preferences-system-notifications",
             "icons/landscape": "image-x-generic", "keyboard/burger": "open-menu"}

    # -- the program
    @staticmethod
    def program():
        """WayVR's: its command, or the AppImage its menu entry starts."""
        cmd = shutil.which("wayvr")
        if cmd:
            return os.path.realpath(cmd)
        for d in [os.path.join(DATA, "applications")] + [os.path.join(x, "applications") for x in
                  (os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":")]:
            for f in sorted(glob_all(os.path.join(d, "*[Ww]ay[Vv][Rr]*.desktop"))):
                m = re.search(r'(?m)^Exec=(?:"([^"]+)"|(\S+))', read(f) or "")
                path = m and (m.group(1) or m.group(2))
                if path and os.path.isfile(path):
                    return os.path.realpath(path)
        for d in ("Applications", "AppImages"):
            for f in sorted(glob_all(os.path.join(HOME, d, "*"))):
                if re.match(r"wayvr.*\.appimage$", os.path.basename(f), re.I):
                    return f
        return None

    def installed(self):
        return self.program() is not None

    def layouts(self):
        """The installed WayVR's own layouts, {name: XML}, and the colours its
        palettes have. Kept for that program (its size and date): an AppImage
        is unpacked for it, 70 MB for a moment."""
        prog = self.program()
        st = os.stat(prog)
        key = [prog, st.st_size, int(st.st_mtime)]
        kept = json_load(os.path.join(self.CACHE, "layouts.json"))
        if kept and kept.get("key") == key:
            return kept["layouts"], kept["colours"]
        with open(prog, "rb") as f:
            appimage = f.read(11)[8:10] == b"AI"
        if appimage:
            tmp = tempfile.mkdtemp(prefix="flamingo-wayvr-")
            try:
                subprocess.run([prog, "--appimage-extract", "usr/bin/wayvr"], cwd=tmp, timeout=120, check=True,
                               stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                data = open(os.path.join(tmp, "squashfs-root", "usr", "bin", "wayvr"), "rb").read()
            finally:
                shutil.rmtree(tmp, ignore_errors=True)
        else:
            data = open(prog, "rb").read()
        found = {}
        for m in re.finditer(rb'<layout(?: version="\d+")?>.*?</layout>', data, re.S):
            try:
                text = m.group(0).decode()
            except UnicodeDecodeError:
                continue
            name = next((n for n, i in self.LAYOUTS.items() if 'id="%s"' % i in text), None)
            if not name and "::DecorCloseWindow" in text and 'id="title"' in text:
                name = "decor"
            if name:
                found.setdefault(name, text)
        # (a palette with a colour it does not know, or without one it does, is
        # refused whole: success came after 26.8)
        names = ["primary", "secondary", "tertiary"] + (["success"] if b"on_success" in data else []) + \
                ["danger", "background", "background_variant", "background_contrast"]
        colours = [x for n in names for x in (n, "on_" + n)] + ["outline", "shadow", "highlight"]
        json_save(os.path.join(self.CACHE, "layouts.json"), {"key": key, "layouts": found, "colours": colours})
        return found, colours

    # -- Adwaita's look
    def palette(self, p, colours):
        """WayVR's names: primary fills what is on, tertiary what is pointed
        at, background_variant a button, secondary is the headings' text.
        background_contrast is the dashboard's side bar and title, and what its
        page, its dialogs and its bottom bar (shadow) fade to: the same as the
        background, so they are flat. What is left is a faint glow in the
        middle of the page, made of the buttons' colour: the dashboard's
        layouts are in the program, where a theme does not reach. highlight is
        a line of light along the top of a panel, at a fifth (hardly there
        now), and a key's edge while it is pressed."""
        c = adw_roles(p)
        bg, fg = c["bg"], c["fg"]
        v = {"primary": c["accent"], "on_primary": c["accent_fg"], "secondary": fg, "on_secondary": fg,
             "tertiary": mix(bg, fg, 0.2), "on_tertiary": fg, "success": c["green"], "on_success": ink(c["green"]),
             "danger": c["red"], "on_danger": ink(c["red"]), "background": bg, "on_background": fg,
             "background_variant": mix(bg, fg, 0.1), "on_background_variant": fg,
             "background_contrast": bg, "on_background_contrast": fg,
             "outline": c["border"], "shadow": bg, "highlight": mix(bg, fg, 0.35)}
        return {k: hexc(rgb(v[k])) if v[k].startswith("#") else mix(v[k[3:]], "#000006", 0.8) for k in colours}

    @classmethod
    def restyle(cls, name, xml, dim, quiet_key):
        """One of WayVR's layouts in Adwaita's look. dim: the quieter text's
        colour (see-through white would come out lighter: WayVR mixes light);
        quiet_key: a key's that writes nothing."""
        def attrs(tag, **new):
            """That tag with these attributes (None: without it)."""
            for k, v in new.items():
                tag = re.sub(r'\s+%s="[^"]*"' % k, "", tag)
                if v is not None:
                    tag = re.sub(r"\s*(/?>)$", lambda m: ' %s="%s"%s' % (k, v, " />" if m.group(1) == "/>" else ">"), tag)
            return tag

        def each(rx, f, text):
            return re.sub(rx, lambda m: f(m.group(0)), text, flags=re.S)

        def macro(m, text, **new):
            return each(r'<macro name="%s"[^>]*>' % m, lambda t: attrs(t, **new), text)

        def ident(i, text, **new):
            return each(r'<\w+(?=[^>]*\sid="%s")[^>]*>' % i, lambda t: attrs(t, **new), text)
        x = xml
        if x.startswith('<layout version="2">'):
            # (a path without "@" is from the layout's own folder)
            for of, icon in cls.ICONS.items():
                x = re.sub(r'\bsrc(?:_builtin)?="@/%s\.svg"' % of, 'src="flamingo/%s.svg"' % icon, x)
            # (Adwaita's fill their box: smaller in the same one; the screen has text in it)
            x = each(r'<sprite(?=[^>]*"flamingo/(?!video-display))[^>]*>',
                     lambda t: re.sub(r'width="(38|40|48)" height="\1"', lambda m: 'width="%d" height="%d" margin="%d"'
                                      % ({"38": (28, 28, 5), "40": (30, 30, 5), "48": (34, 34, 7)}[m.group(1)]), t), x)
        # a colour's own border, which was a darker one
        x = re.sub(r'\b(border_color|hover_border_color)="(\w+)\(rgb-mult-0\.5\)"', r'\1="\2"', x)
        x = re.sub(r'\bhover_color="danger\(rgb-add-0\.2\)"', 'hover_color="danger(rgb-add-0.08)"', x)
        x = x.replace('color="on_background_variant"', 'color="%s"' % dim)
        # lines: 1 px, a separator's colour
        x = each(r'<rectangle (?:width="2" height="100%"|height="2" width="100%"|width="100%" height="2")[^>]*>',
                 lambda t: attrs(t, color="outline").replace('width="2"', 'width="1"').replace('height="2"', 'height="1"'), x)
        x = macro("button_style", x, border="0", round="100%" if name == "edit" else "6", gradient=None)
        if name == "watch":
            x = macro("decorative_rect", x, border="1", round="10")
            x = x.replace('_normal_color="primary"', 'color="on_background" _normal_color="on_background"')
            x = re.sub(r'_charging_color="\w+"', '_charging_color="SUCCESS"', x)
            # the other time zones: the name dim, the time plain
            x = re.sub(r'(<label [^>]*_display="name"[^>]*?) color="\w+"', r'\1 color="%s"' % dim, x)
            x = re.sub(r'(<label [^>]*_display="time" _timezone[^>]*?) color="\w+"', r'\1 color="on_background"', x)
        if name == "keyboard":
            x = macro("bg_rect", x, color="background", round="10", border="1", border_color="outline")
            # keys: flat, their edge only shown while pressed (WayVR lights it then)
            x = macro("keycap_rect", x, color="background_variant", color2=None, gradient=None, border="1.5",
                      border_color="background_variant")
            x = x.replace('</layout>', '').rstrip() + "\n</layout>"
            own = re.search(r'<macro name="keycap_rect"[^>]*>', x, re.S)
            if own:
                # (Shift, Enter, Ctrl…: the quieter ones, as on GNOME's keyboard)
                quiet = attrs(own.group(0).replace('"keycap_rect"', '"keycap_quiet"'), color=quiet_key, border_color=quiet_key)
                x = x.replace(own.group(0), own.group(0) + "\n  " + quiet, 1)
                x = re.sub(r'(<template name="Key(?:Special|Other)">.*?)macro="keycap_rect"', r'\1macro="keycap_quiet"', x, flags=re.S)
            x = each(r'<label [^>]*_display="time"[^>]*>', lambda t: attrs(t, color="on_background"), x)
        if name in ("watch", "keyboard"):
            # a set's number, and a screen's name in the screen: text on the
            # button, where they were cut out of a filled picture
            x = each(r'<template name="Set">.*?</template>',
                     lambda t: re.sub(r'<sprite [^>]*/>\s*<div [^>]*>\s*(<label [^>]*/>)\s*</div>',
                                      lambda m: '<div width="38" height="38" align_items="center" justify_content="center">%s</div>'
                                      % attrs(m.group(1), parent_color=None, size="22"), t), x)
            x = each(r'<template name="Screen">.*?</template>',
                     lambda t: re.sub(r'<div position="absolute"[^>]*>\s*(<label [^>]*/>)\s*</div>',
                                      lambda m: '<div position="absolute" margin_top="-7">%s</div>'
                                      % attrs(m.group(1), parent_color=None, size="14"), t) if "flamingo/video-display" in t else t, x)
        if name == "toast":
            x = ident("rect", x, border="1", round="10", color="background")
            x = ident("rect_separator", x, color="primary", height="2")       # (the time left)
            x = ident("label_title", x, color="on_background", size="22")
            x = ident("sprite_bell", x, color="on_background", min_width="28", min_height="28", max_width="28", max_height="28")
        if name == "osd":
            x = each(r'<rectangle(?=[^>]*border_color)[^>]*>', lambda t: attrs(t, border="1", round="12"), x)
            x = ident("sprite", x, color="on_background")
            x = ident("label_title", x, color="on_background")
            x = ident("label_value", x, color=dim)
            x = ident("rect_level", x, color="on_background")
        if name == "decor":
            x = macro("window_button", x, border="0", round="100%")
            x = macro("window_button_icon", x, width="24", height="24")
            x = ident("rect", x, color="background", border="1", round="10", gap="12")
            x = ident("title", x, size="20")
            # (Adwaita's close button is no warning)
            x = each(r'<Button(?=[^>]*::DecorCloseWindow)[^>]*>', lambda t: attrs(t, color=None, border_color=None, hover_color=None, hover_border_color=None), x)
        if name == "edit":
            x = each(r'<rectangle(?=[^>]*round="32")[^>]*>', lambda t: attrs(t, round="16", border="1", color="background"), x)
            # (WayVR's own icons fill their button, Adwaita's leave it room)
            x = re.sub(r'(<sprite id="\$\{id\}_sprite" )width="(48|40)" height="\2"',
                       lambda m: m.group(1) + 'width="%d" height="%d" margin="%d"' % {"48": (34, 34, 7), "40": (28, 28, 6)}[m.group(2)], x)
            for t in ("TopButtonDanger", "TopButtonTertiary"):
                x = each(r'<template name="%s">.*?</template>' % t,
                         lambda t: t.replace('width="48" height="48"', 'width="30" height="30" margin="9"'), x)
            # (Done: the suggested one)
            x = each(r'<template name="TopButtonTertiary">.*?</template>',
                     lambda t: t.replace('hover_color="tertiary(rgb-add-0.2)"', 'hover_color="primary(rgb-add-0.08)"').replace('"tertiary"', '"primary"'), x)
        if name in ("whisper", "grab-help"):
            x = each(r'<(?:rectangle|macro)(?=[^>]*border="2")[^>]*>', lambda t: attrs(t, border="1"), x)
        return x

    @staticmethod
    def whole(old, new):
        """The changed layout is one, with every id, action and part it had."""
        try:
            a, b = ElementTree.fromstring(old), ElementTree.fromstring(new)
        except ElementTree.ParseError:
            return False

        def parts(t):
            return sorted((k, v) for e in t.iter() for k, v in e.attrib.items()
                          if k in ("id", "name", "tooltip", "translation", "text") or k.startswith("_") and "color" not in k and v)
        gone = [x for x in parts(a) if x not in parts(b)]
        return not gone

    def apply(self, p, state):
        layouts, colours = self.layouts()
        kept = state.setdefault("wayvr", {})
        ours = kept.setdefault("files", [])
        write(self.PALETTE, json.dumps(self.palette(p, colours), indent=2) + "\n")

        def put(path, text):
            # (a theme of the user's own stays where it has that file)
            if path not in ours:
                if os.path.exists(path):
                    return
                ours.append(path)
            write(path, text)
        for name, xml in layouts.items():
            new = self.restyle(name, xml, adw_roles(p)["muted"], mix(p["bg"], p["fg"], 0.05)).replace("SUCCESS", "success" if "success" in colours else "primary")
            path = os.path.join(self.THEME, "gui", name + ".xml")
            if self.whole(xml, new):
                put(path, new)
            elif path in ours:
                remove(path)
        for icon in self.ICONS.values():
            put(os.path.join(self.THEME, "gui", "flamingo", icon + ".svg"),
                read(os.path.join(ROOT, "icons", "w", icon + "-symbolic.svg")))
        write(self.OURS, json.dumps(self.KEYS, indent=2) + "\n")
        self.saved(kept, True)

    def saved(self, kept, on):
        """The dashboard's own settings file, which wins over ours once one of
        its settings was changed. WayVR writes it from what it holds: while it
        runs, after it."""
        data = json_load(self.SAVED)
        if not isinstance(data, dict):
            return
        want = dict(data)
        if on:
            for k, v in self.KEYS.items():
                if data.get(k) != v:
                    kept.setdefault("saved", {})[k] = data.get(k)
                    want[k] = v
        else:
            was = kept.get("saved", {})
            for k, v in self.KEYS.items():
                if data.get(k) == v:
                    want.pop(k)
                    if was.get(k) is not None:
                        want[k] = was[k]
        if want == data:
            return
        if is_running(self.RUNNING):
            later(self.id)
            return
        json_save(self.SAVED, want)

    def revert(self, state):
        if state.get(self.id) and os.path.exists(self.SAVED) and is_running(self.RUNNING):
            later("revert:" + self.id)
            state.setdefault("applied", []).append(self.id)
            return
        kept = state.pop(self.id, None) or {}
        self.saved(kept, False)
        files = kept.get("files", []) + [self.PALETTE, self.OURS]
        for f in files:
            remove(f)
        for d in sorted({os.path.dirname(f) for f in files} - {self.CONF_D}, reverse=True) + [self.THEME]:
            try:
                os.rmdir(d)         # (only when nothing else is in it)
            except OSError:
                pass


# ---- a program that writes its settings back when it quits: ours set then
def is_running(names):
    for n in names:
        if subprocess.run(["pgrep", "-u", str(os.getuid()), "-x", "-i", n], capture_output=True).returncode == 0:
            return True
    return False


def later(what):
    """`adapt-apps.py wait WHAT` in the background (one for each program)."""
    subprocess.Popen([sys.executable, os.path.realpath(__file__), "wait", what], start_new_session=True,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def wait(what):
    import fcntl
    ident = what.split(":")[-1]
    app = next((a for a in APPS if a.id == ident), None)
    if not app:
        return 1
    f = open(os.path.join(os.environ.get("XDG_RUNTIME_DIR") or "/tmp", "flamingo-adapt-%s.lock" % ident), "w")
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        return 0        # (one waits already: it does what the settings say then)
    while is_running(app.RUNNING):
        time.sleep(3)
    time.sleep(1)       # (its settings written)
    on, off = conf_get()
    if on and ident not in off:
        return apply_all({ident})
    revert([ident])
    return 0


APPS = [Alacritty(), Kitty(), Foot(), Ghostty(), WezTerm(), Konsole(), GnomeTerminal(), Ptyxis(), Tilix(),
        Xfce4Terminal(), Terminator(), Rio(), BlackBox(), QTerminal(), Warp(), XTerm(), URxvt(), Sequences(),
        Fish(), Zsh(), Nushell(), Starship(), Btop(), Micro(), Firefox(), Zen(), Blender(), RetroArch(), Wine(), Godot(), Unity(),
        VSCode(), Audacity4(), Tenacity(), ProtonVPN(), Discord(), Steam(), Heroic(), OBS(), Obsidian(), Spotify(), Resolve(), Websites(),
        CoolRetroTerm(), Limine(), QBittorrent(), Kaint(), Krita(), Gimp(), Nicotine(), Picard(), Blockbench(), Signal(), WayVR()]


# ---- Firefox's and Zen's transparency flags: Settings › Appearance › Effect
# › Transparent Browsers (settings.conf fx_websites, 2026-12-13; before, the
# flags were always on and KWin's Flamingo Glass told the browsers apart and
# laid a backdrop behind them). On, with the Effect making windows
# see-through (Blur or Liquid Glass, Blur Windows): Firefox lets a page
# whose background is see-through (as the website userstyles make it) show
# what is behind the window (browser.tabs.allow_transparent_browser), and
# Zen's window is see-through (zen.widget.linux.transparency); its frame
# and the userstyles at Window Opacity (browser_alpha). Off: both false,
# their own colours opaque. In every profile's user.js; read when they
# start; written again whenever the Effect changes (adapt-apps.py browsers).
WEB_TAG = "%s (transparent browsers)" % MARK
WEB_ON = 'user_pref("browser.tabs.allow_transparent_browser", true); // ' + WEB_TAG
WEB_OFF = 'user_pref("browser.tabs.allow_transparent_browser", false); // ' + WEB_TAG
WEB_ZEN_ON = 'user_pref("zen.widget.linux.transparency", true); // ' + WEB_TAG
# (and its sidebar in compact mode blurs the page under it)
WEB_ZEN_ACRYLIC = 'user_pref("zen.theme.acrylic-sidebar", true); // ' + WEB_TAG
WEB_ZEN_OFF = 'user_pref("zen.widget.linux.transparency", false); // ' + WEB_TAG
# (Zen greys an unfocused window out, over what is behind it too: not then)
WEB_ZEN_NO_GREY = 'user_pref("zen.view.grey-out-inactive-windows", false); // ' + WEB_TAG
# (what earlier versions wrote, taken out)
WEB_OLD = ['user_pref("browser.tabs.allow_transparent_browser", true); // %s (blur websites)' % MARK,
           'user_pref("zen.widget.linux.transparency", true); // %s (blur websites)' % MARK,
           'user_pref("zen.view.grey-out-inactive-windows", false); // %s (blur websites)' % MARK,
           'user_pref("browser.tabs.allow_transparent_browser", false); // %s (blur websites)' % MARK,
           'user_pref("browser.tabs.allow_transparent_browser", true); // %s' % MARK,
           'user_pref("zen.widget.linux.transparency", true); // %s' % MARK]


def transparent_browsers():
    on = browser_alpha() is not None
    zen_roots = tuple(os.path.join(r, "") for r in Zen.ROOTS)
    for prof in moz_profiles(Firefox.ROOTS) + moz_profiles(Zen.ROOTS):
        uj = os.path.join(prof, "user.js")
        zen = os.path.join(prof, "").startswith(zen_roots)
        Firefox.drop_lines(uj, WEB_OLD + [WEB_ON, WEB_OFF, WEB_ZEN_ON, WEB_ZEN_OFF, WEB_ZEN_NO_GREY, WEB_ZEN_ACRYLIC])
        lines = [WEB_ON if on else WEB_OFF]
        if zen:
            # (Zen's frame is see-through with Blur Windows alone)
            lines += [WEB_ZEN_ON, WEB_ZEN_NO_GREY, WEB_ZEN_ACRYLIC] if fx_alpha() is not None else [WEB_ZEN_OFF]
        text = read(uj) or ""
        write(uj, text.rstrip("\n") + ("\n" if text.strip() else "") + "\n".join(lines) + "\n")


# ---- settings
def browser_alpha():
    """Firefox's and Zen's own colours' alpha: Window Opacity when
    Transparent Browsers is on and the Effect makes windows see-through;
    None (opaque) else. Read when they start."""
    return fx_alpha(browser=True)


def fx_alpha(browser=False):
    """Window Opacity, when Settings › Appearance › Effect makes windows
    see-through (Blur or Liquid Glass, Blur Windows on): as tools/gtk-extras.py
    reads it; None when they are opaque. browser: Firefox's and Zen's, which
    Transparent Browsers (fx_websites) makes see-through too."""
    try:
        out = subprocess.run([sys.executable, os.path.join(HERE, "flamingo-conf.py"), "get-all"],
                             capture_output=True, text=True, timeout=10).stdout
    except Exception:
        return None
    c = dict(l.split("=", 1) for l in out.splitlines() if "=" in l)
    if c.get("window_effect", "none") not in ("blur", "glass") or c.get("fx_windows") == "0":
        return None
    if browser and c.get("fx_websites") != "1":
        return None
    try:
        return min(max(float(c.get("fx_alpha", "0.78")), 0.3), 1.0)
    except ValueError:
        return 0.78


def blur_px():
    """Settings' Blur Strength (1 to 6) as a CSS blur's radius: what KWin's
    glass looks like at that strength."""
    try:
        out = subprocess.run([sys.executable, os.path.join(HERE, "flamingo-conf.py"), "get-all"],
                             capture_output=True, text=True, timeout=10).stdout
        c = dict(l.split("=", 1) for l in out.splitlines() if "=" in l)
        return round(min(max(float(c.get("fx_blur", "2.5")), 1), 6) * 9)
    except Exception:
        return 24


def rgba(h, a):
    h = h.lstrip("#")
    return "rgba(%d, %d, %d, %.3f)" % (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)


def conf_all():
    """settings.conf, every key"""
    try:
        out = subprocess.run([sys.executable, os.path.join(HERE, "flamingo-conf.py"), "get-all"],
                             capture_output=True, text=True, timeout=10).stdout
    except Exception:
        out = ""
    return dict(l.split("=", 1) for l in out.splitlines() if "=" in l)


def conf_get():
    try:
        out = subprocess.run([sys.executable, os.path.join(HERE, "flamingo-conf.py"), "get-all"],
                             capture_output=True, text=True, timeout=10).stdout
    except Exception:
        out = ""
    c = dict(l.split("=", 1) for l in out.splitlines() if "=" in l)
    on = c.get("adapt_apps") == "1"
    off = set(x for x in c.get("adapt_apps_off", "").split(",") if x)
    return on, off


def conf_set(key, value):
    subprocess.run([sys.executable, os.path.join(HERE, "flamingo-conf.py"), "set", key, value], capture_output=True, timeout=10)


def apply_all(only=None):
    on, off = conf_get()
    state = load_state()
    if not on:
        return 0
    p = palette()
    for a in APPS:
        if a.id in off or not a.installed() or (only is not None and a.id not in only):
            continue
        try:
            a.apply(p, state)
            state.setdefault("applied", [])
            if a.id not in state["applied"]:
                state["applied"].append(a.id)
        except Exception as e:
            print("adapt-apps: %s: %s" % (a.id, e), file=sys.stderr)
    save_state(state)
    return 0


def revert(ids):
    state = load_state()
    for a in APPS:
        if a.id in ids and a.id in state.get("applied", []):
            try:
                a.revert(state)
            except Exception as e:
                print("adapt-apps: %s: %s" % (a.id, e), file=sys.stderr)
            state["applied"].remove(a.id)
    save_state(state)


def main(a):
    cmd = a[0] if a else "list"
    if cmd == "list":
        on, off = conf_get()
        print(json.dumps({"on": on, "apps": [{"id": x.id, "name": x.name, "installed": x.installed(),
                                               "on": x.id not in off, "credit": getattr(x, "CREDIT", "")}
                                              # (Settings lists them in this order: by name)
                                              for x in sorted(APPS, key=lambda a: a.name.casefold())]}))
        return 0
    if cmd == "sites":
        # (Settings › Style Applications › Websites: each site, in or out)
        w, off = Websites(), Websites.off()
        # (first, whether the browsers' history is read for self-hosted apps;
        # beside an app, where it was found)
        found = w.found()
        at = lambda i: ", ".join(o.split("://")[1].rstrip("/") for o in found.get(i, [])[:2])
        print(json.dumps([{"id": "@history", "name": "", "on": conf_all().get("websites_history") == "1", "at": ""}]
                         + [{"id": i, "name": n, "on": i not in off, "at": at(i)} for i, n in w.sites()]))
        return 0
    if cmd == "site" and len(a) > 2:
        if a[1] == "@history":
            conf_set("websites_history", "1" if a[2] == "on" else "0")
        else:
            off = Websites.off()
            (off.discard if a[2] == "on" else off.add)(a[1])
            conf_set("websites_off", ",".join(sorted(off)))
        # (one at a time: switches flipped in a row each start one, and each
        # builds from settings.conf as it is when its turn comes)
        import fcntl
        with open(os.path.join(os.environ.get("XDG_RUNTIME_DIR") or "/tmp", "flamingo-websites.lock"), "w") as lk:
            fcntl.flock(lk, fcntl.LOCK_EX)
            return apply_all({"websites"})
    if cmd == "apply":
        return apply_all()
    if cmd == "wait":
        # (later(): a program that had to quit first)
        return wait(a[1]) if len(a) > 1 else 1
    if cmd == "kvantum":
        # (Qt's Kvantum theme, Flamingo's own, written whatever Adapt
        # Applications says: tools/gtk-extras.py runs this)
        k = Kvantum()
        if not k.installed():
            return 0
        k.apply(palette(), {})
        return 0
    if cmd == "browsers":
        # (Settings › Appearance › Effect changed: Firefox's and Zen's frame
        # made see-through or not, tools/gtk-extras.py; and Transparent Browsers)
        # (and the websites' styles: see-through with the browsers or not)
        transparent_browsers()
        # (and the terminals: their background opaque or at Window Opacity)
        return apply_all({"firefox", "zen", "websites"} | TERMINALS)
    if cmd == "update":
        # (once a day from the shell: what is fetched from the web, pulled
        # when a week old, and applied again if it changed)
        on, off = conf_get()
        state = load_state()
        changed = [x.id for x in APPS if x.id in ("websites", "steam") and x.update(state) and x.id not in off]
        save_state(state)
        if changed and on:
            return apply_all()
        return 0
    if cmd == "signal":
        # (Signal's launcher, after an update of Signal: its copy made anew)
        on, off = conf_get()
        return 0 if on and "signal" not in off and Signal().build() else 1
    if cmd == "mend":
        # (every hour from the shell: an update of Steam took its theme out)
        on, off = conf_get()
        if on and "steam" not in off and next(x for x in APPS if x.id == "steam").lost(load_state()):
            return apply_all({"steam"})
        # (and a Blendhub instance made since: Blender's colours for it)
        if on and "blender" not in off and next(x for x in APPS if x.id == "blender").lost(load_state()):
            return apply_all({"blender"})
        # (and a Wine prefix made since: a bottle, umu's, Faugus', Flamingo
        # Store's; the Store runs this once it has made one)
        if on and "wine" not in off and next(x for x in APPS if x.id == "wine").lost(load_state()):
            return apply_all({"wine"})
        return 0
    if cmd == "set" and len(a) > 1:
        conf_set("adapt_apps", "1" if a[1] == "on" else "0")
        if a[1] == "on":
            return apply_all()
        revert([x.id for x in APPS])
        return 0
    if cmd == "app" and len(a) > 2:
        # (turned on by hand in Settings: a program that needs it may ask for
        # a password, Spotify's write access for Spicetify)
        global ASK, ASK_OFF
        ASK = a[2] == "on"
        ASK_OFF = a[2] == "off"
        _, off = conf_get()
        if a[2] == "on":
            off.discard(a[1])
        else:
            off.add(a[1])
        conf_set("adapt_apps_off", ",".join(sorted(off)))
        if a[2] == "on":
            return apply_all()
        revert([a[1]])
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
