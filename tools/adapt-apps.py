#!/usr/bin/env python3
"""Flamingo: Appearance › Style › Adapt Applications.

Programs that keep colours of their own (terminals, editors, system
monitors, shells and prompts, browsers, Blender) get the style's colours: the palette theme chosen in Appearance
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

Settings live in ~/.config/flamingo/settings.conf (adapt_apps, adapt_apps_off),
through tools/flamingo-conf.py.
"""
import json
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
ROOT = os.path.dirname(HERE)
HOME = os.path.expanduser("~")
CONF = os.environ.get("XDG_CONFIG_HOME") or os.path.join(HOME, ".config")
DATA = os.environ.get("XDG_DATA_HOME") or os.path.join(HOME, ".local", "share")
FLAMINGO = os.path.join(CONF, "flamingo")
STATE = os.path.join(FLAMINGO, "adapt-apps.json")
MARK = "Flamingo (Appearance › Adapt Applications)"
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
    if tid != "default":
        colors = dict(st.get("roles") or {})
        try:
            import theme
            for t in theme.load_themes():
                if t.get("id") == tid:
                    colors = dict(theme.full(t.get("colors") or {}), **colors)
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
        acc = ACCENTS.get(gget("accent-color"), "#3584e4")
        acc_fg = "#ffffff"
    return {"bg": bg, "fg": fg, "dark": dark, "accent": acc, "accent_fg": acc_fg, "hues": hues, "adw": tid == "default"}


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
    if flatpak:
        try:
            out = subprocess.run(["flatpak", "list", "--app", "--columns=application"], capture_output=True, text=True, timeout=10).stdout
            return flatpak in out.split()
        except Exception:
            return False
    return False


# ---- the programs
class App:
    id = name = cmd = ""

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
        write(self.OWN, out)
        main = os.path.join(self.DIR, "alacritty.toml")
        text = read(main) or ""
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

    def revert(self, state):
        main = os.path.join(self.DIR, "alacritty.toml")
        text = read(main)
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
        out = "# %s\n[colors]\nforeground=%s\nbackground=%s\nselection-foreground=%s\nselection-background=%s\n" % (
            MARK, h(p["fg"]), h(p["bg"]), h(p["accent_fg"]), h(p["accent"]))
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
        out = "; %s\n[General]\nDescription=Flamingo\nOpacity=1\n\n" % MARK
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


class Firefox(App):
    id, name, cmd = "firefox", "Firefox", "firefox"
    flatpak = "org.mozilla.firefox"
    ROOTS = [os.path.join(HOME, ".mozilla", "firefox"), os.path.join(CONF, "mozilla", "firefox"),
             os.path.join(HOME, ".var", "app", "org.mozilla.firefox", ".mozilla", "firefox"),
             os.path.join(HOME, ".var", "app", "org.mozilla.firefox", "config", "mozilla", "firefox")]
    IMPORT = '@import url("flamingo-colors.css"); /* %s */' % MARK
    PREF = 'user_pref("toolkit.legacyUserProfileCustomizations.stylesheets", true); // %s' % MARK
    zen = False

    def installed(self):
        return bool(moz_profiles(self.ROOTS)) or has(self.cmd, self.flatpak)

    def css(self, p):
        bg, fg, acc, afg = p["bg"], p["fg"], p["accent"], p["accent_fg"]
        dark = p["dark"]
        frame = mix(bg, "#000000", 0.18) if dark else mix(bg, fg, 0.05)
        field = mix(bg, fg, 0.08)
        view = mix(bg, "#000000", 0.15) if dark else mix(bg, "#ffffff", 0.7)
        pop = mix(bg, fg, 0.06) if dark else mix(bg, "#ffffff", 0.7)
        border = mix(bg, fg, 0.15)
        v = [("--lwt-accent-color", frame), ("--lwt-text-color", fg),
             ("--toolbox-bgcolor", frame), ("--toolbox-bgcolor-inactive", frame),
             ("--toolbox-textcolor", fg), ("--toolbox-textcolor-inactive", fg),
             ("--toolbar-bgcolor", bg), ("--toolbar-color", fg),
             ("--tab-selected-bgcolor", bg), ("--tab-selected-textcolor", fg),
             ("--toolbar-field-background-color", field), ("--toolbar-field-color", fg),
             ("--toolbar-field-focus-background-color", view), ("--toolbar-field-focus-color", fg),
             ("--toolbar-field-border-color", "transparent"), ("--toolbar-field-focus-border-color", acc),
             ("--urlbar-box-bgcolor", field), ("--urlbar-box-text-color", fg),
             ("--arrowpanel-background", pop), ("--arrowpanel-color", fg), ("--arrowpanel-border-color", border),
             ("--panel-separator-color", border), ("--chrome-content-separator-color", border),
             ("--sidebar-background-color", frame), ("--sidebar-text-color", fg), ("--sidebar-border-color", border),
             ("--focus-outline-color", acc), ("--color-accent-primary", acc),
             ("--button-primary-bgcolor", acc), ("--button-primary-color", afg),
             ("--button-background-color-primary", acc), ("--button-text-color-primary", afg),
             ("--urlbarView-highlight-background", acc), ("--urlbarView-highlight-color", afg),
             ("--autocomplete-popup-highlight-background", acc), ("--autocomplete-popup-highlight-color", afg),
             ("--toolbarbutton-icon-fill", fg), ("--tabpanel-background-color", view)]
        if self.zen:
            v += [("--zen-colors-primary", mix(bg, fg, 0.1)), ("--zen-colors-secondary", mix(bg, fg, 0.05)),
                  ("--zen-colors-tertiary", frame), ("--zen-colors-border", border), ("--zen-primary-color", acc),
                  ("--zen-main-browser-background", frame), ("--zen-main-browser-background-toolbar", frame),
                  ("--zen-themed-toolbar-bg", frame), ("--zen-themed-toolbar-bg-transparent", frame),
                  ("--zen-dialog-background", pop), ("--zen-urlbar-background", field)]
        out = "/* %s: written again when the style changes; the browser reads it when it starts */\n" % MARK
        out += ":root, :root:-moz-lwtheme {\n" + "".join("  %s: %s !important;\n" % kv for kv in v) + "}\n"
        out += "#navigator-toolbox { background-color: %s !important; color: %s !important; }\n" % (frame, fg)
        return out

    def apply(self, p, state):
        css = self.css(p)
        for prof in moz_profiles(self.ROOTS):
            chrome = os.path.join(prof, "chrome")
            write(os.path.join(chrome, "flamingo-colors.css"), css)
            uc = os.path.join(chrome, "userChrome.css")
            text = read(uc) or ""
            if "flamingo-colors.css" not in text:
                m = re.match(r'@charset[^;]*;\s*', text)
                at = m.end() if m else 0
                write(uc, text[:at] + self.IMPORT + "\n" + text[at:])
            uj = os.path.join(prof, "user.js")
            text = read(uj) or ""
            if "toolkit.legacyUserProfileCustomizations.stylesheets" not in text:
                write(uj, text.rstrip("\n") + ("\n" if text.strip() else "") + self.PREF + "\n")

    def revert(self, state):
        for prof in moz_profiles(self.ROOTS):
            chrome = os.path.join(prof, "chrome")
            uc = os.path.join(chrome, "userChrome.css")
            text = read(uc)
            if text is not None and self.IMPORT in text:
                text = text.replace(self.IMPORT + "\n", "").replace(self.IMPORT, "")
                if text.strip():
                    write(uc, text)
                else:
                    remove(uc)
            remove(os.path.join(chrome, "flamingo-colors.css"))
            uj = os.path.join(prof, "user.js")
            text = read(uj)
            if text is not None and self.PREF in text:
                text = text.replace(self.PREF + "\n", "").replace(self.PREF, "")
                if text.strip():
                    write(uj, text)
                else:
                    remove(uj)


class Zen(Firefox):
    id, name, cmd = "zen", "Zen Browser", "zen-browser"
    flatpak = "app.zen_browser.zen"
    ROOTS = [os.path.join(HOME, ".zen"), os.path.join(CONF, "zen"),
             os.path.join(HOME, ".var", "app", "app.zen_browser.zen", ".zen"),
             os.path.join(HOME, ".var", "app", "app.zen_browser.zen", "config", "zen")]
    zen = True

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
        _set(w, "text_sel", c["fg"] if name in FIELD else c["accent_fg"])
    # the gaps between editors, their outlines, panels (Blender 5: here;
    # Blender 4: each editor's panelcolors, below)
    _all(ui, (("editor_border", "gap"), ("editor_outline", "border"), ("editor_outline_active", "border_hi"),
              ("widget_text_cursor", "accent"), ("link", "accent"), ("panel_header", "panel_header"),
              ("panel_back", "panel"), ("panel_sub_back", "panel_sub"), ("panel_outline", "border"),
              ("panel_title", "fg"), ("panel_text", "fg"), ("panel_active", "accent"),
              # the axes (navigation gizmo, grid lines, transform handles): the style's own red, green, blue
              ("axis_x", "red"), ("axis_y", "green"), ("axis_z", "blue"), ("axis_w", "purple")), c)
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
    ROOTS = [os.path.join(CONF, "blender"), os.path.join(HOME, ".var", "app", "org.blender.Blender", "config", "blender")]

    def installed(self):
        return has(self.cmd, "org.blender.Blender")

    def versions(self):
        out = []
        for root in self.ROOTS:
            try:
                names = os.listdir(root)
            except OSError:
                continue
            out += [os.path.join(root, n) for n in names if re.fullmatch(r"\d+\.\d+", n)]
        return out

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
        if text is None:
            write(cfg, "-- %s: made by Flamingo\nreturn { color_scheme = \"Flamingo\" }\n" % MARK)
            state.setdefault(self.id, {})["made"] = cfg
        elif MARK not in text:
            ms = list(re.finditer(r"(?m)^return\s+([A-Za-z_]\w*)\s*$", text))
            if ms:
                m = ms[-1]
                text = text[:m.start()] + '%s.color_scheme = "Flamingo"  -- %s\n' % (m.group(1), MARK) + text[m.start():]
            else:
                m = re.search(r"(?m)^return\s*\{", text)
                if not m:
                    return                      # a config of another shape: left as it is
                text = text[:m.end()] + '\n  color_scheme = "Flamingo",  -- %s' % MARK + text[m.end():]
            write(cfg, text)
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

    def apply(self, p, state):
        sch = self.schema()
        if not sch:
            return
        mine = state.setdefault(self.id, {"schema": sch, "old": {}})
        for k, v in self.values(p).items():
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


class Tilix(DconfTerminal):
    id, name, cmd = "tilix", "Tilix", "tilix"
    LIST = "com.gexperts.Tilix.ProfilesList"
    PROFILE = "com.gexperts.Tilix.Profile:/com/gexperts/Tilix/profiles/%s/"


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

    def revert(self, state):
        mine = state.pop(self.id, {})
        if mine.get("old"):
            gs("set", mine["schema"], "palette", mine["old"])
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
                "color-selection-use-default": "false"}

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
                "cursor_fg_color": '"%s"' % p["accent_fg"], "palette": '"%s"' % ":".join(n + b)}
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
        out = "; %s\n[General]\nDescription=Flamingo\nOpacity=1\n\n" % MARK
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

    def revert(self, state):
        mine = state.pop(self.id, {})
        if os.path.exists(self.INI) and ini_get(self.INI, "General", "colorScheme") == "Flamingo":
            ini_set(self.INI, "General", "colorScheme", mine.get("old"))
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

APPS = [Alacritty(), Kitty(), Foot(), Ghostty(), WezTerm(), Konsole(), GnomeTerminal(), Ptyxis(), Tilix(),
        Xfce4Terminal(), Terminator(), Rio(), BlackBox(), QTerminal(), Warp(), XTerm(), URxvt(), Sequences(),
        Fish(), Zsh(), Nushell(), Starship(), Btop(), Micro(), Firefox(), Zen(), Blender()]


# ---- settings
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


def apply_all():
    on, off = conf_get()
    state = load_state()
    if not on:
        return 0
    p = palette()
    for a in APPS:
        if a.id in off or not a.installed():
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
                                               "on": x.id not in off} for x in APPS]}))
        return 0
    if cmd == "apply":
        return apply_all()
    if cmd == "set" and len(a) > 1:
        conf_set("adapt_apps", "1" if a[1] == "on" else "0")
        if a[1] == "on":
            return apply_all()
        revert([x.id for x in APPS])
        return 0
    if cmd == "app" and len(a) > 2:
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
