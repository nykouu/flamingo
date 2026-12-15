#!/usr/bin/env python3
"""Settings › Keyboard › Keyboard Shortcuts, on pleamar-wm's keys.conf.

GNOME keeps its shortcuts in gsettings (org.gnome.desktop.wm.keybindings,
org.gnome.shell.keybindings, gsd media-keys); under Flamingo they are lines of
~/.config/pleamar/keys.conf, which pleamar-wm reads again as soon as it changes.
This tool is the only thing Settings uses to read or write them, and it changes
only the lines of the shortcut being edited:

  list                      JSON: the sections, each shortcut (its keys, its
                            defaults, the label GNOME shows), the custom ones
  set ID [COMBO]            that shortcut on COMBO only (none: disabled); a
                            shortcut using COMBO loses it. A reverse entry
                            (Switch applications) gets Shift+COMBO too
  reset ID | reset-all      back to Flamingo's defaults (custom ones are kept)
  custom-add NAME CMD [COMBO] | custom-edit N NAME CMD [COMBO] | custom-remove N
  check COMBO [ID]          JSON: is it valid, and what uses it now
  mode on|off               the tiling set live (Quick Settings › Tiling on), or
                            the floating one: the other set's lines commented out
  hold | release            while Settings waits for a key: keys.conf set aside
                            (empty: nothing is caught by pleamar-wm), and back.
                            The session puts it back by itself if Settings stops
                            saying it is waiting (logic/keyhold.luau)

The catalogue keeps GNOME's sections, names and order (the .xml key lists of
mutter, gnome-shell and gnome-settings-daemon), with only what Flamingo does.
"""
import json, os, re, subprocess, sys

HOME = os.path.expanduser("~")
# pleamar's folder (PLEAMAR_CONFIG when a session names another: a headless test's)
PDIR = os.environ.get("PLEAMAR_CONFIG") or os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.join(HOME, ".config"), "pleamar")
CONF = os.path.join(PDIR, "keys.conf")
HOLD = CONF + ".flamingo-hold"

# (id, section, GNOME's description, keys.conf action, defaults, flags, reverse)
SECTIONS = ["Launchers", "Navigation", "Screenshots", "Sound and Media", "System", "Windows", "Tiling"]
CAT = [
    ("terminal", "Launchers", "Launch terminal", "terminal", ["Super+Return"], "", None),

    ("switch-applications", "Navigation", "Switch applications", "switch_apps", ["Super+Tab", "Alt+Tab"], "", "switch-applications-backward"),
    ("switch-applications-backward", "Navigation", "Switch to previous application", "switch_apps_back", ["Super+Shift+Tab", "Alt+Shift+Tab"], "", "hidden"),
    ("move-to-workspace-1", "Navigation", "Move window to workspace 1", "move_to_workspace 1", ["Super+Shift+Home"], "", None),
    ("move-to-workspace-2", "Navigation", "Move window to workspace 2", "move_to_workspace 2", [], "", None),
    ("move-to-workspace-3", "Navigation", "Move window to workspace 3", "move_to_workspace 3", [], "", None),
    ("move-to-workspace-4", "Navigation", "Move window to workspace 4", "move_to_workspace 4", [], "", None),
    ("move-to-monitor-left", "Navigation", "Move window one monitor to the left", "mon_left", ["Super+Ctrl+Left"], "", None),
    ("move-to-monitor-right", "Navigation", "Move window one monitor to the right", "mon_right", ["Super+Ctrl+Right"], "", None),
    ("move-to-monitor-up", "Navigation", "Move window one monitor up", "mon_up", ["Super+Ctrl+Up"], "", None),
    ("move-to-monitor-down", "Navigation", "Move window one monitor down", "mon_down", ["Super+Ctrl+Down"], "", None),
    ("move-to-workspace-left", "Navigation", "Move window one workspace to the left", "move_to_workspace_previous", ["Super+Shift+Page_Up"], "", None),
    ("move-to-workspace-right", "Navigation", "Move window one workspace to the right", "move_to_workspace_next", ["Super+Shift+Page_Down"], "", None),
    ("switch-to-workspace-1", "Navigation", "Switch to workspace 1", "workspace 1", ["Super+Home"], "", None),
    ("switch-to-workspace-2", "Navigation", "Switch to workspace 2", "workspace 2", [], "", None),
    ("switch-to-workspace-3", "Navigation", "Switch to workspace 3", "workspace 3", [], "", None),
    ("switch-to-workspace-4", "Navigation", "Switch to workspace 4", "workspace 4", [], "", None),
    ("switch-to-workspace-immersive", "Navigation", "Switch to the Immersive Workspace", "workspace 0", ["Super+0"], "", None),
    ("switch-to-workspace-left", "Navigation", "Switch to workspace on the left", "workspace_previous", ["Super+Page_Up"], "", None),
    ("switch-to-workspace-right", "Navigation", "Switch to workspace on the right", "workspace_next", ["Super+Page_Down"], "", None),

    ("volume-mute", "Sound and Media", "Volume mute/unmute", "vol_mute", ["XF86AudioMute"], "locked", None),
    ("volume-down", "Sound and Media", "Volume down", "vol_down", ["XF86AudioLowerVolume"], "repeat locked", None),
    ("volume-up", "Sound and Media", "Volume up", "vol_up", ["XF86AudioRaiseVolume"], "repeat locked", None),
    ("mic-mute", "Sound and Media", "Microphone mute/unmute", "mic_mute", ["XF86AudioMicMute"], "locked", None),
    ("play", "Sound and Media", "Play (or play/pause)", "play_pause", ["XF86AudioPlay", "XF86AudioPause"], "locked", None),
    ("next", "Sound and Media", "Next track", "media_next", ["XF86AudioNext"], "locked", None),
    ("previous", "Sound and Media", "Previous track", "media_prev", ["XF86AudioPrev"], "locked", None),

    ("show-screenshot-ui", "Screenshots", "Take a screenshot interactively", "screenshot_ui", ["Print"], "", None),
    ("screenshot", "Screenshots", "Take a screenshot", "screenshot_full", ["Shift+Print"], "", None),
    ("screenshot-window", "Screenshots", "Take a screenshot of a window", "screenshot_window", ["Alt+Print"], "", None),

    ("screensaver", "System", "Lock screen", "lock", ["Super+l"], "", None),
    ("toggle-overview", "System", "Show the overview", "overview", [], "", None),
    ("toggle-application-view", "System", "Show all apps", "app_grid", ["Super+a"], "", None),
    # Flamingo's: the overview's search without the overview (Quick Search)
    ("quick-search", "System", "Search without the overview", "search_open", ["Super+space"], "", None),
    # Flamingo's: the system monitor (Resources), as Windows' Ctrl+Shift+Esc
    ("system-monitor", "System", "Show the system monitor", "system_monitor", ["Ctrl+Shift+Escape"], "", None),

    ("toggle-fullscreen", "Windows", "Toggle fullscreen mode", "fullscreen", [], "", None),
    ("maximize", "Windows", "Maximize window", "maximize", ["Super+Up"], "", None),
    ("unmaximize", "Windows", "Restore window", "unmaximize", ["Super+Down"], "", None),
    ("close", "Windows", "Close window", "close", ["Alt+F4"], "", None),
    ("minimize", "Windows", "Hide window", "minimize", ["Super+h"], "", None),
    # GNOME's show-desktop (no key there); Flamingo's Super+M (2026-12-12)
    ("show-desktop", "Navigation", "Hide all normal windows", "minimize_all", ["Super+m"], "", None),
    ("toggle-tiled-left", "Windows", "View split on left", "tile_left", ["Super+Left"], "", None),
    ("toggle-tiled-right", "Windows", "View split on right", "tile_right", ["Super+Right"], "", None),
    # Flamingo's: Quick Settings › Tiling on and off (live in both sets)
    ("tiling-toggle", "Tiling", "Turn tiling on or off", "tiling_toggle", ["Super+t"], "", None),
    # Flamingo's (GNOME has no tiling): the window keys while Quick Settings ›
    # Tiling is on. A set of their own: they may use the same keys as the ones
    # above, which come back when tiling is turned off (see apply_mode)
    ("tiling-focus-left", "Tiling", "Focus the window on the left", "tl_focus_left", ["Super+Left"], "", None),
    ("tiling-focus-right", "Tiling", "Focus the window on the right", "tl_focus_right", ["Super+Right"], "", None),
    ("tiling-focus-up", "Tiling", "Focus the window above", "tl_focus_up", ["Super+Up"], "", None),
    ("tiling-focus-down", "Tiling", "Focus the window below", "tl_focus_down", ["Super+Down"], "", None),
    ("tiling-move-left", "Tiling", "Move window left", "tl_move_left", ["Super+Shift+Left"], "", None),
    ("tiling-move-right", "Tiling", "Move window right", "tl_move_right", ["Super+Shift+Right"], "", None),
    ("tiling-move-up", "Tiling", "Move window up", "tl_move_up", ["Super+Shift+Up"], "", None),
    ("tiling-move-down", "Tiling", "Move window down", "tl_move_down", ["Super+Shift+Down"], "", None),
    ("tiling-narrower", "Tiling", "Make the main area narrower", "tl_narrower", ["Super+Ctrl+Left"], "", None),
    ("tiling-wider", "Tiling", "Make the main area wider", "tl_wider", ["Super+Ctrl+Right"], "", None),
    ("tiling-float", "Tiling", "Float or tile window", "tl_float", ["Super+Shift+f"], "", None),
]
BY_ID = {c[0]: c for c in CAT}
BY_ACTION = {c[3]: c for c in CAT}
CUSTOM = "# flamingo custom: "

# ---- the two sets: floating (every shortcut) and tiling (tl_*)
# Both sets' lines are in keys.conf; only one set is live. The tiling set's
# lines start with TL_OFF while tiling is off; while it is on, a floating line
# on a key the tiling set uses starts with FL_OFF. MODE says which: the shell
# switches it (`mode on|off`) as Quick Settings › Tiling is turned on and off,
# and pleamar-wm reads keys.conf again by itself. Read here, all lines are live
# (normalize); written, the set that is off is commented out again (apply_mode).
TL_OFF = "#~tiling "
FL_OFF = "#~floating "
MODE = "# flamingo-tiling-keys "
SHOT = "# flamingo-screenshot-keys "
IMM = "# flamingo-immersive-keys "
TTOG = "# flamingo-tiling-toggle "
QSRCH = "# flamingo-quick-search "
SYSMON = "# flamingo-system-monitor "
MONKEYS = "# flamingo-monitor-keys "
MINALL = "# flamingo-minimize-all "


def is_tl(action):
    return (action or "").startswith("tl_")

MODS = {"super": "Super", "ctrl": "Ctrl", "control": "Ctrl", "alt": "Alt", "shift": "Shift"}
# GTK's label order (gtk_accelerator_get_label): Shift, Ctrl, Alt, Super
LABEL_ORDER = ["Shift", "Ctrl", "Alt", "Super"]
FILE_ORDER = ["Super", "Ctrl", "Alt", "Shift"]
KEY_LABELS = {
    "Page_Up": "Page Up", "Page_Down": "Page Down", "Return": "Return", "space": "Space", "Tab": "Tab",
    "BackSpace": "Backspace", "Escape": "Escape", "Delete": "Delete", "Print": "Print", "Home": "Home", "End": "End",
    "XF86AudioRaiseVolume": "Raise Volume", "XF86AudioLowerVolume": "Lower Volume", "XF86AudioMute": "Mute Volume",
    "XF86AudioMicMute": "Microphone Mute", "XF86AudioPlay": "Play", "XF86AudioPause": "Pause",
    "XF86AudioNext": "Next", "XF86AudioPrev": "Previous", "XF86AudioStop": "Stop",
    "XF86MonBrightnessUp": "Brightness Up", "XF86MonBrightnessDown": "Brightness Down", "XF86PowerOff": "Power Off",
    "minus": "-", "plus": "+", "equal": "=", "comma": ",", "period": ".", "slash": "/", "backslash": "\\",
    "semicolon": ";", "apostrophe": "'", "grave": "`", "bracketleft": "[", "bracketright": "]",
}
# GNOME's is_valid_binding: with no modifier (or only Shift) these would stop typing
NAV = {"Home", "Left", "Up", "Right", "Down", "Page_Up", "Page_Down", "End", "Tab", "KP_Enter", "Return", "Mode_switch"}


def parse_combo(s):
    """'Super+Shift+Tab' -> (frozenset({'Super','Shift'}), 'Tab'), or None."""
    if not s:
        return None
    parts = s.split("+")
    key = parts[-1]
    if key == "" and len(parts) >= 2:  # 'Ctrl++'
        key = "plus"; parts = parts[:-2]
    else:
        parts = parts[:-1]
    mods = set()
    for p in parts:
        m = MODS.get(p.lower())
        if not m:
            return None
        mods.add(m)
    if len(key) == 1:
        key = key.lower()
    return (frozenset(mods), key)


def fmt_file(c):
    mods, key = c
    return "+".join([m for m in FILE_ORDER if m in mods] + [key])


def fmt_label(c):
    if not c:
        return "Disabled"
    mods, key = c
    k = KEY_LABELS.get(key)
    if k is None:
        if len(key) == 1:
            k = key.upper()
        elif key.startswith("XF86"):
            k = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", key[4:])
        else:
            k = key.replace("_", " ")
    return "+".join([m for m in LABEL_ORDER if m in mods] + [k])


def valid(c, from_keys=False):
    """GNOME's is_valid_binding and is_valid_accel."""
    mods, key = c
    if key in ("Super_L", "Super_R", "Control_L", "Control_R", "Alt_L", "Alt_R", "Shift_L", "Shift_R", "Meta_L", "Meta_R", "ISO_Level3_Shift"):
        return False
    if not mods or mods == {"Shift"}:
        if (len(key) == 1 and key.isalnum()) or key in NAV or (key == "space" and not mods):
            return False
    return True


# ---- keys.conf
LINE = re.compile(r"^\s*bind\s+(\S+)\s+((?:(?:repeat|locked)\s+)*)(.*?)\s*$")
UNBIND = re.compile(r"^\s*unbind\s+(\S+)\s*$")


def read_lines():
    path = HOLD if os.path.exists(HOLD) else CONF
    try:
        with open(path) as f:
            lines = f.read().split("\n")
    except FileNotFoundError:
        lines = ["defaults", ""]
    return normalize(lines)


def normalize(lines):
    """Every line live (the markers off); the tiling set's defaults added once."""
    out = []
    for l in lines:
        for m in (TL_OFF, FL_OFF):
            if l.startswith(m):
                l = l[len(m):]
        out.append(l)
    if not any(l.startswith(MODE) for l in out):
        at = insert_at(out)
        add = ["# Tiling & scrolling (Settings › Keyboard › Keyboard Shortcuts › Tiling): live",
               "# while Quick Settings › Tiling is on, in place of the keys above they share",
               MODE + "off"]
        for c in CAT:
            if is_tl(c[3]):
                for x in c[4]:
                    add.append(" ".join(["bind", fmt_file(parse_combo(x)).ljust(20), c[3]]))
        out = out[:at] + add + out[at:]
    # four fingers: the workspaces' own events (three fingers scroll the
    # scrolling layout's columns since 2026-12-02)
    out = [l.replace("swipe_left", "ws_swipe_left") if l.split()[:2] == ["gesture", "swipe4_left"] and l.split()[-1] == "swipe_left" else
           l.replace("swipe_right", "ws_swipe_right") if l.split()[:2] == ["gesture", "swipe4_right"] and l.split()[-1] == "swipe_right" else l
           for l in out]
    # the Immersive Workspace's key (Settings › Multitasking › More), once
    if not any(l.startswith(IMM) for l in out):
        at = insert_at(out)
        out = out[:at] + [IMM + "(Settings › Multitasking › More › Immersive Workspace)",
                          " ".join(["bind", fmt_file(parse_combo("Super+0")).ljust(20), "workspace 0"])] + out[at:]
    # Super+t turns tiling on and off (2026-12-03), once: it was a second
    # terminal key, which goes; a Super+t of the user's own stays theirs
    if not any(l.startswith(TTOG) for l in out):
        t = [i for i, l in enumerate(out) if split_line(l) and split_line(l)[0] == parse_combo("Super+t")]
        own = [i for i in t if split_line(out[i])[2] != "terminal"]
        out = [l for i, l in enumerate(out) if i not in t or i in own]
        at = insert_at(out)
        add = [TTOG + "(Settings › Keyboard › Keyboard Shortcuts › Tiling)"]
        if not own:
            add.append(" ".join(["bind", fmt_file(parse_combo("Super+t")).ljust(20), "tiling_toggle"]))
        out = out[:at] + add + out[at:]
    # the screenshot keys (Flamingo's screenshot tool), once
    if not any(l.startswith(SHOT) for l in out):
        at = insert_at(out)
        add = [SHOT + "(Settings › Keyboard › Keyboard Shortcuts › Screenshots)"]
        for c in CAT:
            if c[3].startswith("screenshot_"):
                for x in c[4]:
                    add.append(" ".join(["bind", fmt_file(parse_combo(x)).ljust(20), c[3]]))
        out = out[:at] + add + out[at:]
    # Super+Space opens Quick Search (2026-12-03), once: it was the input
    # sources' key (input_next), which goes; a Super+Space of the user's own stays
    if not any(l.startswith(QSRCH) for l in out):
        t = [i for i, l in enumerate(out) if split_line(l) and split_line(l)[0] == parse_combo("Super+space")]
        own = [i for i in t if split_line(out[i])[2] not in ("input_next", "search_open")]
        out = [l for i, l in enumerate(out) if i not in t or i in own]
        at = insert_at(out)
        add = [QSRCH + "(Settings › Keyboard › Keyboard Shortcuts › System)"]
        if not own:
            add.append(" ".join(["bind", fmt_file(parse_combo("Super+space")).ljust(20), "search_open"]))
        out = out[:at] + add + out[at:]
    # Ctrl+Shift+Escape opens the system monitor (2026-12-07), once; a key
    # of the user's own there stays theirs
    if not any(l.startswith(SYSMON) for l in out):
        own = [l for l in out if split_line(l) and split_line(l)[0] == parse_combo("Ctrl+Shift+Escape")]
        at = insert_at(out)
        add = [SYSMON + "(Settings › Keyboard › Keyboard Shortcuts › System)"]
        if not own:
            add.append(" ".join(["bind", fmt_file(parse_combo("Ctrl+Shift+Escape")).ljust(20), "system_monitor"]))
        out = out[:at] + add + out[at:]
    # Super+Ctrl+arrows move the window to the monitor that way (2026-12-08),
    # once; a key of the user's own there stays theirs (the tiling set's
    # Super+Ctrl+Left/Right, narrower/wider, take those two while tiling is on)
    if not any(l.startswith(MONKEYS) for l in out):
        at = insert_at(out)
        add = [MONKEYS + "(Settings › Keyboard › Keyboard Shortcuts › Navigation)"]
        for c in CAT:
            if c[3].startswith("mon_"):
                for x in c[4]:
                    if not any(split_line(l) and split_line(l)[0] == parse_combo(x) and not is_tl(split_line(l)[2]) for l in out):
                        add.append(" ".join(["bind", fmt_file(parse_combo(x)).ljust(20), c[3]]))
        out = out[:at] + add + out[at:]
    # Super+M hides every window (2026-12-12), once; a key of the user's own
    # there stays theirs
    if not any(l.startswith(MINALL) for l in out):
        own = [l for l in out if split_line(l) and split_line(l)[0] == parse_combo("Super+m")]
        at = insert_at(out)
        add = [MINALL + "(Settings › Keyboard › Keyboard Shortcuts › Navigation)"]
        if not own:
            add.append(" ".join(["bind", fmt_file(parse_combo("Super+m")).ljust(20), "minimize_all"]))
        out = out[:at] + add + out[at:]
    return out


def mode_on(lines):
    return any(l.strip() == (MODE + "on").strip() for l in lines)


def apply_mode(lines):
    """The set that is off, commented out (see TL_OFF)."""
    on = mode_on(lines)
    tl_combos = {b[0] for b in map(split_line, lines) if b and is_tl(b[2])}
    out = []
    for l in lines:
        b = split_line(l)
        if b and is_tl(b[2]) and not on:
            l = TL_OFF + l
        elif b and not is_tl(b[2]) and on and b[0] in tl_combos:
            l = FL_OFF + l
        out.append(l)
    return out


def cmd_mode(on):
    lines = read_lines()
    lines = [(MODE + ("on" if on else "off")) if l.startswith(MODE) else l for l in lines]
    write_lines(lines)


def write_lines(lines):
    lines = apply_mode(lines)
    target = HOLD if os.path.exists(HOLD) else CONF
    tmp = target + ".tmp"
    with open(tmp, "w") as f:
        f.write("\n".join(lines))
    os.replace(tmp, target)


def split_line(l):
    """A bind line: (combo, flags, action, comment) or None."""
    m = LINE.match(l)
    if not m:
        return None
    rest = m.group(3)
    comment = ""
    if "#" in rest:
        rest, comment = rest.split("#", 1)
        rest = rest.strip(); comment = "#" + comment
    c = parse_combo(m.group(1))
    if not c:
        return None
    return (c, m.group(2).split(), " ".join(rest.split()), comment)


_defaults = None
def defaults():
    """pleamar-wm's own bindings (what `defaults` keeps): combo -> action."""
    global _defaults
    if _defaults is None:
        _defaults = {}
        try:
            out = subprocess.run(["pleamar-wm", "keys"], capture_output=True, text=True, timeout=5).stdout
        except Exception:
            out = ""
        for l in out.split("\n"):
            b = split_line(l)
            if b:
                _defaults[b[0]] = b[2]
    return _defaults


def effective(lines, tiling=False):
    """combo -> (action, line index or -1 for pleamar-wm's own), in one set."""
    eff = {}
    for i, l in enumerate(lines):
        s = l.strip()
        if s == "defaults":
            if not tiling:
                for c, a in defaults().items():
                    eff[c] = (a, -1)
            continue
        b = split_line(l)
        if b:
            if is_tl(b[2]) == tiling:
                eff[b[0]] = (b[2], i)
            continue
        u = UNBIND.match(l)
        if u and not tiling:
            c = parse_combo(u.group(1))
            if c:
                eff.pop(c, None)
    return eff


def combos_of(eff, action):
    """Its keys: keys.conf's lines first, in their order, then pleamar-wm's own."""
    mine = [(i, c) for c, (a, i) in eff.items() if a == action]
    return [c for i, c in sorted(mine, key=lambda t: (t[0] < 0, t[0]))]


def taken_by_others(action):
    """Keys Flamingo gives other shortcuts by default (pleamar-wm's Super+Tab
    is the app switcher's, not the overview's)."""
    out = set()
    for c in CAT:
        if c[3] != action and is_tl(c[3]) == is_tl(action):
            out |= {parse_combo(x) for x in c[4]}
    return out


def own_defaults(action):
    """pleamar-wm's own keys for it (`defaults`): not a change made here."""
    if is_tl(action):
        return []
    return [c for c, a in defaults().items() if a == action]


def describe(action):
    if action in BY_ACTION:
        return BY_ACTION[action][2]
    if action.startswith("launch "):
        return action[7:]
    return action


def custom_entries(lines):
    out = []
    for i, l in enumerate(lines):
        if CUSTOM in l:
            b = split_line(l)
            name = l.split(CUSTOM, 1)[1].strip()
            if b and b[2].startswith("launch "):
                out.append({"line": i, "name": name, "command": b[2][7:], "combo": b[0]})
            elif l.lstrip().startswith("#"):  # a disabled one: '# flamingo custom: NAME ⟶ CMD'
                n, _, cmd = name.partition(" ⟶ ")
                out.append({"line": i, "name": n, "command": cmd, "combo": None})
    return out


def insert_at(lines):
    """Where new lines go: after the last Flamingo line, else at the end."""
    last = -1
    for i, l in enumerate(lines):
        b = split_line(l)
        if (b and (b[2] in BY_ACTION or CUSTOM in l)) or CUSTOM in l:
            last = i
    if last >= 0:
        return last + 1
    while lines and lines[-1] == "":
        lines.pop()
    return len(lines)


def free_combo(lines, combo, keep_action):
    """Nothing but keep_action on combo: its other lines go (pleamar-wm's own
    are covered by the new line, which comes after `defaults`)."""
    out = []
    for l in lines:
        b = split_line(l)
        # (the other set's lines stay: they may share keys)
        if b and b[0] == combo and b[2] != keep_action and is_tl(b[2]) == is_tl(keep_action):
            continue
        u = UNBIND.match(l)
        if u and parse_combo(u.group(1)) == combo and not is_tl(keep_action):
            continue
        out.append(l)
    return out


def set_action(lines, action, new, flags, reset=False):
    """The action on exactly the combos `new` (in that order)."""
    eff = effective(lines, is_tl(action))
    old = combos_of(eff, action)
    # already so: its lines stay as they are
    mine = [b[0] for b in map(split_line, lines) if b and b[2] == action]
    own = set(own_defaults(action)) - taken_by_others(action)
    if mine == new and (set(old) - set(new) <= own if reset else set(old) <= set(new)):
        return lines
    pos = None
    keep_flags = None
    out = []
    for l in lines:
        b = split_line(l)
        if b and b[2] == action:
            if pos is None:
                pos = len(out)
            if keep_flags is None:
                keep_flags = b[1]
            continue
        out.append(l)
    lines = out
    if reset:  # pleamar-wm's own keys for it, unbound here before: back
        own = set(own_defaults(action))
        lines = [l for l in lines if not (UNBIND.match(l) and parse_combo(UNBIND.match(l).group(1)) in own)]
    for c in new:
        lines = free_combo(lines, c, action)
    if pos is None or pos > len(lines):
        pos = insert_at(lines)
    fl = keep_flags if keep_flags is not None else flags.split()
    add = []
    for c in new:
        add.append(" ".join(["bind", fmt_file(c).ljust(20)] + fl + [action]))
    # one of pleamar-wm's own that would come back: unbound
    d = defaults()
    has_defaults = any(l.strip() == "defaults" for l in lines) and not is_tl(action)
    for c in old:
        if reset and d.get(c) == action:
            continue
        if c not in new and has_defaults and c in d:
            add.append("unbind " + fmt_file(c))
    return lines[:pos] + add + lines[pos:]


def item_json(eff, cid):
    c = BY_ID[cid]
    cur = combos_of(eff, c[3])
    dfl = [parse_combo(x) for x in c[4]]
    own = set(own_defaults(c[3])) - taken_by_others(c[3])
    base = set(map(fmt_file, dfl)) | (set(map(fmt_file, own)) if any(l.strip() == "defaults" for l in read_lines()) else set())
    return {
        "id": cid, "section": c[1], "title": c[2], "hidden": c[6] == "hidden",
        "label": fmt_label(cur[0]) if cur else "Disabled",
        "modified": set(map(fmt_file, cur)) != base,
    }


def cmd_list():
    lines = read_lines()
    effs = {False: effective(lines, False), True: effective(lines, True)}
    items = [item_json(effs[is_tl(c[3])], c[0]) for c in CAT]
    sections = []
    for s in SECTIONS:
        its = [i for i in items if i["section"] == s and not i["hidden"]]
        sections.append({"name": s, "modified": sum(1 for i in its if i["modified"])})
    custom = [{"name": e["name"], "command": e["command"], "label": fmt_label(e["combo"]),
               "file": fmt_file(e["combo"]) if e["combo"] else ""} for e in custom_entries(lines)]
    print(json.dumps({"sections": sections, "items": [i for i in items if not i["hidden"]], "custom": custom}))


def shifted(c):
    return (frozenset(set(c[0]) | {"Shift"}), c[1])


def cmd_set(cid, combo):
    c = BY_ID[cid]
    lines = read_lines()
    new = [parse_combo(combo)] if combo else []
    lines = set_action(lines, c[3], new, c[5])
    if c[6] and c[6] != "hidden":  # its reverse: the same with Shift
        r = BY_ID[c[6]]
        rnew = [shifted(x) for x in new if "Shift" not in x[0]]
        lines = set_action(lines, r[3], rnew, r[5])
    write_lines(lines)


def cmd_reset(cid):
    c = BY_ID[cid]
    lines = read_lines()
    lines = set_action(lines, c[3], [parse_combo(x) for x in c[4]], c[5], True)
    if c[6] and c[6] != "hidden":
        r = BY_ID[c[6]]
        lines = set_action(lines, r[3], [parse_combo(x) for x in r[4]], r[5], True)
    write_lines(lines)


def cmd_reset_all():
    lines = read_lines()
    for c in CAT:
        lines = set_action(lines, c[3], [parse_combo(x) for x in c[4]], c[5], True)
    write_lines(lines)


def custom_line(name, cmd, combo):
    name = " ".join(name.split())
    if combo:
        return "bind %s launch %s  %s%s" % (fmt_file(combo).ljust(20), " ".join(cmd.split()), CUSTOM, name)
    return "%s%s ⟶ %s" % (CUSTOM, name, " ".join(cmd.split()))


def cmd_custom(op, args):
    lines = read_lines()
    ents = custom_entries(lines)
    if op == "add":
        name, cmd = args[0], args[1]
        combo = parse_combo(args[2]) if len(args) > 2 and args[2] else None
        if combo:
            lines = free_combo(lines, combo, None)
        pos = insert_at(lines)
        lines = lines[:pos] + [custom_line(name, cmd, combo)] + lines[pos:]
    elif op == "edit":
        n = int(args[0]); e = ents[n]
        combo = parse_combo(args[3]) if len(args) > 3 and args[3] else None
        line = custom_line(args[1], args[2], combo)
        lines[e["line"]] = line
        if combo:
            mine = lines[e["line"]]
            lines[e["line"]] = "\0"
            lines = free_combo(lines, combo, None)
            lines[lines.index("\0")] = mine
    elif op == "remove":
        n = int(args[0])
        del lines[ents[n]["line"]]
    write_lines(lines)


def cmd_check(combo, cid=None):
    c = parse_combo(combo)
    if not c:
        print(json.dumps({"valid": False})); return
    mine = BY_ID[cid][3] if cid and cid in BY_ID else None
    # what uses it in the same set (the other set may share keys)
    eff = effective(read_lines(), is_tl(mine))
    used = eff.get(c)
    other = ""
    if used and used[0] != mine:
        other = describe(used[0])
        lines = read_lines()
        if used[1] >= 0 and CUSTOM in lines[used[1]]:
            other = lines[used[1]].split(CUSTOM, 1)[1].strip()
    print(json.dumps({"valid": valid(c), "label": fmt_label(c), "file": fmt_file(c), "used_by": other}))


def cmd_hold():
    if not os.path.exists(HOLD) and os.path.exists(CONF):
        os.replace(CONF, HOLD)
    with open(CONF + ".tmp", "w") as f:
        f.write("# Flamingo Settings is waiting for a new shortcut: your keys.conf is\n"
                "# keys.conf.flamingo-hold, and comes back as soon as it is done.\n")
    os.replace(CONF + ".tmp", CONF)


def cmd_release():
    if os.path.exists(HOLD):
        os.replace(HOLD, CONF)


def main(a):
    if not a or a[0] == "list":
        cmd_list()
    elif a[0] == "set":
        cmd_set(a[1], a[2] if len(a) > 2 else "")
    elif a[0] == "reset":
        cmd_reset(a[1])
    elif a[0] == "reset-all":
        cmd_reset_all()
    elif a[0].startswith("custom-"):
        cmd_custom(a[0][7:], a[1:])
    elif a[0] == "check":
        cmd_check(a[1], a[2] if len(a) > 2 else None)
    elif a[0] == "hold":
        cmd_hold()
    elif a[0] == "release":
        cmd_release()
    elif a[0] == "sync":
        write_lines(read_lines())       # what normalize adds (new defaults), written once
    elif a[0] == "mode":
        cmd_mode(len(a) > 1 and a[1] == "on")
    else:
        sys.exit("unknown: " + a[0])


if __name__ == "__main__":
    main(sys.argv[1:])
