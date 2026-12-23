#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Flamingo Plasma: Flamingo's key bindings (tools/keys-flamingo.conf, GNOME's)
given to KWin's own actions.

  plasma-shortcuts.py apply      the keys below to their actions (each key
                                 taken from whatever action held it); what
                                 every action changed had before is kept in
                                 ~/.config/flamingo/plasma-shortcuts.json
  plasma-shortcuts.py restore    each of those actions as it was; the file goes
  plasma-shortcuts.py list       what apply gives, one a line

KWin's global shortcuts are kglobalacceld's, inside KWin: while KWin runs
they are set through it (org.kde.KGlobalAccel), which saves them; without a
running KWin (the installer from a console), kglobalshortcutsrc is written
instead, and KWin reads it at its next start. Done again by `flamingo
update` and each time the shell starts (logic/litewin.luau): an action already
given its key is left (one the user changed in System Settings since stays
theirs). Given is only what KWin says back it has: for an action it does not
know (the installer, before kwin/scripts/flamingo-wm is loaded) it takes the
keys without a word and keeps nothing.

Super on its own and the keyboard's own keys (volume, brightness, media)
are the shell's bridge's (tools/lite-windows.py take_keys); Super+Space,
Search, is its script's too, and so are Print, Shift+Print and Alt+Print
(Flamingo's screenshot tool, in Spectacle's place). Not mapped:
Alt+F2 (KRunner). Plasma's own overview (Meta+W) is left with no key.
Super+L is Flamingo's lock (FlamingoLock). Alt+F4 is
Flamingo's kill (FlamingoKill), not KWin's Window Close.
"""
import json
import os
import shutil
import subprocess
import sys

STATE = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "flamingo",
                     "plasma-shortcuts.json")

# Qt's key codes
META, SHIFT, ALT, CTRL = 0x10000000, 0x02000000, 0x08000000, 0x04000000
KEY = {"Left": 0x01000012, "Up": 0x01000013, "Right": 0x01000014, "Down": 0x01000015,
       "PgUp": 0x01000016, "PgDown": 0x01000017, "A": 0x41, "H": 0x48, "F": 0x46, "Tab": 0x01000001,
       "Q": 0x51, "F4": 0x01000033, "Return": 0x01000004, "L": 0x4c, "M": 0x4d, "T": 0x54, "Esc": 0x01000000}
# Shift and a digit: KDE keeps both forms (Meta+Shift+1, and the symbol a US
# layout gives, Meta+!) so either matches
SHIFTED = {1: 0x21, 2: 0x40, 3: 0x23, 4: 0x24, 5: 0x25, 6: 0x5e, 7: 0x26, 8: 0x2a, 9: 0x28}


def binds():
    """(component, action, component's name, action's name, [keys], key names)"""
    out = []

    def kwin(action, keys, names, friendly=None):
        out.append(("kwin", action, "KWin", friendly or action, keys, names))

    # Plasma's own overview (Meta+W) left with no key: Flamingo's is Super
    # alone (the shell's bridge) and the app grid's Meta+A
    kwin("Overview", [], "none", "Toggle Overview")
    # parts/wm: the overview's app grid (kwin/effects/flamingo-overview)
    kwin("Flamingo App Grid", [META | KEY["A"]], "Meta+A", "Flamingo: Toggle App Grid")
    # switch_apps / switch_apps_back: KWin's Alt+Tab, in Flamingo's app
    # switcher's look (kwin/tabbox/flamingo-switcher, one window per
    # program); Super+Tab too, as GNOME's (Plasma gives it to activities)
    kwin("Walk Through Windows", [ALT | KEY["Tab"], META | KEY["Tab"]], "Alt+Tab, Meta+Tab")
    kwin("Walk Through Windows (Reverse)", [ALT | SHIFT | KEY["Tab"], META | SHIFT | KEY["Tab"]], "Alt+Shift+Tab, Meta+Shift+Tab")
    # tile_left / tile_right, maximize, unmaximize (mutter's Super+Down), and
    # while Tiling is on the tiling set on the same keys (parts/wm/tilekeys.plm:
    # focus, swap, the master's width): kwin/scripts/flamingo-wm's own actions,
    # which do one or the other as the workspace is tiled or not; and
    # tiling_toggle (KWin's Edit Tiles had Meta+T)
    kwin("FlamingoTilingToggle", [META | KEY["T"]], "Meta+T", "Flamingo: Turn Tiling On or Off")
    kwin("FlamingoSuperLeft", [META | KEY["Left"]], "Meta+Left", "Flamingo: Tile Left or Focus Left")
    kwin("FlamingoSuperRight", [META | KEY["Right"]], "Meta+Right", "Flamingo: Tile Right or Focus Right")
    kwin("FlamingoSuperUp", [META | KEY["Up"]], "Meta+Up", "Flamingo: Maximize or Focus Up")
    kwin("FlamingoUnmaximize", [META | KEY["Down"]], "Meta+Down", "Flamingo: Restore Window")
    for d in ("Left", "Right", "Up", "Down"):
        kwin("FlamingoMove" + d, [META | SHIFT | KEY[d]], "Meta+Shift+" + d, "Flamingo: Move Window " + d)
    kwin("FlamingoNarrower", [META | CTRL | KEY["Left"]], "Meta+Ctrl+Left", "Flamingo: Window to the Left Monitor or Main Area Narrower")
    kwin("FlamingoWider", [META | CTRL | KEY["Right"]], "Meta+Ctrl+Right", "Flamingo: Window to the Right Monitor or Main Area Wider")
    kwin("FlamingoTilingFloat", [META | SHIFT | KEY["F"], META | ALT | KEY["F"]], "Meta+Shift+F, Meta+Alt+F", "Flamingo: Float or Tile Window")
    kwin("Window Minimize", [META | KEY["H"]], "Meta+H")
    # minimize_all (keys-flamingo.conf Super+M): kwin/scripts/flamingo-wm's own
    kwin("FlamingoMinimizeAll", [META | KEY["M"]], "Meta+M", "Flamingo: Hide All Windows")
    # fullscreen (pleamar-wm's Super+F)
    kwin("Window Fullscreen", [META | KEY["F"]], "Meta+F")
    # close (keys-flamingo.conf Super+Q): kwin/scripts/flamingo-wm's own,
    # which closes programs' windows only (KWin's Window Close also closes
    # what has the keyboard when it is the shell's: pleamar); and Alt+F4, its
    # kill (the program's process, never pleamar's): KWin's Window Close is
    # left with no key
    kwin("FlamingoClose", [META | KEY["Q"]], "Meta+Q", "Flamingo: Close Window")
    kwin("FlamingoKill", [ALT | KEY["F4"]], "Alt+F4", "Flamingo: Kill Window")
    # terminal (keys-flamingo.conf Super+Return): kwin/scripts/flamingo-wm's
    # action, which asks the shell's bridge (tools/terminal.py's choice)
    kwin("FlamingoTerminal", [META | KEY["Return"]], "Meta+Return", "Flamingo: Open Terminal")
    # lock (keys-flamingo.conf Super+L): kwin/scripts/flamingo-wm's own, which
    # asks the screen locker (org.freedesktop.ScreenSaver Lock); the key is
    # taken from ksmserver's Lock Session, which keeps its Screensaver key
    kwin("FlamingoLock", [META | KEY["L"]], "Meta+L", "Flamingo: Lock Screen")
    # system_monitor (keys-flamingo.conf Ctrl+Shift+Escape): Resources, through
    # kwin/scripts/flamingo-wm's action and the shell's bridge
    kwin("FlamingoSystemMonitor", [CTRL | SHIFT | KEY["Esc"]], "Ctrl+Shift+Esc", "Flamingo: System Monitor")
    # the workspaces
    kwin("Switch to Previous Desktop", [META | KEY["PgUp"]], "Meta+PgUp")
    kwin("Switch to Next Desktop", [META | KEY["PgDown"]], "Meta+PgDown")
    # move_to_workspace: the window and the screen with it, as mutter
    # (kwin/scripts/flamingo-wm carryTo: KWin's "Window to Desktop N" leaves
    # the screen where it is)
    kwin("FlamingoWindowToPrevious", [META | SHIFT | KEY["PgUp"]], "Meta+Shift+PgUp", "Flamingo: Move Window to Previous Workspace")
    kwin("FlamingoWindowToNext", [META | SHIFT | KEY["PgDown"]], "Meta+Shift+PgDown", "Flamingo: Move Window to Next Workspace")
    for n in range(1, 10):
        kwin("Switch to Desktop %d" % n, [META | (0x30 + n)], "Meta+%d" % n)
        kwin("FlamingoWindowToWorkspace%d" % n, [META | SHIFT | (0x30 + n), META | SHIFTED[n]], "Meta+Shift+%d" % n,
             "Flamingo: Move Window to Workspace %d" % n)
    return out


# ---------------------------------------------------------------- KWin's side

def bus():
    try:
        import gi
        gi.require_version("Gio", "2.0")
        from gi.repository import Gio, GLib
        b = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        b.call_sync("org.kde.kglobalaccel", "/kglobalaccel", "org.freedesktop.DBus.Peer", "Ping",
                    None, None, Gio.DBusCallFlags.NONE, 2000, None)
        return b, Gio, GLib
    except Exception:
        return None


def accel(b, method, args, sig):
    conn, Gio, GLib = b
    return conn.call_sync("org.kde.kglobalaccel", "/kglobalaccel", "org.kde.KGlobalAccel", method,
                          GLib.Variant(sig, args), None, Gio.DBusCallFlags.NONE, 3000, None).unpack()


def load_state():
    try:
        st = json.load(open(STATE))
        return st if isinstance(st, dict) else {}
    except (OSError, ValueError):
        return {}


def save_state(st):
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    with open(STATE, "w") as f:
        json.dump(st, f, indent=1)


def apply_live(b, st):
    """Through KWin. st["before"]: "component/action" -> [id, keys before]."""
    before = st.setdefault("before", {})
    given = st.setdefault("given", [])
    # (those seen to have their key: before 2026-12-16 an action was put down
    # as given without asking, so one given, not seen and with none is given
    # again)
    took = st.setdefault("took", [])
    # (until 2026-12-17 the shell's bridge had Meta+Ctrl+Left / Right for the
    # window's monitor, and took them from these two each time it started:
    # they were not left without a key by the user)
    if "narrower" not in st.setdefault("mended", []):
        st["mended"].append("narrower")
        for l in (given, took):
            l[:] = [t for t in l if t not in ("kwin/FlamingoNarrower", "kwin/FlamingoWider")]
    changed = 0
    cleared = st.setdefault("cleared", [])
    for comp, action, cname, aname, keys, _ in binds():
        ident = [comp, action, cname, aname]
        tag = comp + "/" + action
        try:
            now = list(accel(b, "shortcut", (ident,), "(as)")[0])
        except Exception:
            continue                        # (an action KWin does not have)
        # (one left with no key: once, so a key the user gives it since stays)
        if not keys:
            if tag not in cleared:
                if tag not in before:
                    before[tag] = [ident, now]
                accel(b, "setForeignShortcut", (ident, []), "(asai)")
                cleared.append(tag)
                changed += 1
            continue
        if tag in given:
            # given once: the user's from then on; but when Flamingo gives it
            # a key more since (Alt+F4 to FlamingoClose, 2026-12-07) and the
            # user has not given it others, the missing ones are added
            mine = set(int(k) for k in keys)
            has = set(int(k) for k in now)
            if has and tag not in took:
                took.append(tag)
            if (not has and tag in took) or (has and not has < mine):
                continue
        # each key from whatever other action holds it
        for k in keys:
            try:
                who = list(accel(b, "action", (k,), "(i)")[0])
            except Exception:
                who = []
            if len(who) >= 2 and not (who[0] == comp and who[1] == action):
                wtag = who[0] + "/" + who[1]
                theirs = list(accel(b, "shortcut", (who,), "(as)")[0])
                if wtag not in before:
                    before[wtag] = [who, theirs]
                accel(b, "setForeignShortcut", (who, [x for x in theirs if x != k]), "(asai)")
        if tag not in before:
            before[tag] = [ident, now]
        accel(b, "setForeignShortcut", (ident, keys), "(asai)")
        try:
            has = list(accel(b, "shortcut", (ident,), "(as)")[0])
        except Exception:
            has = []
        if not has:
            if tag in given:
                given.remove(tag)
            continue                        # (not there yet: at the shell's next start)
        for l in (given, took):
            if tag not in l:
                l.append(tag)
        changed += 1
    return changed


def kconfig(args):
    tool = shutil.which("kwriteconfig6") or shutil.which("kwriteconfig5")
    return tool and subprocess.run([tool] + args).returncode == 0


def kread(group, key):
    tool = shutil.which("kreadconfig6") or shutil.which("kreadconfig5")
    if not tool:
        return None
    return subprocess.run([tool, "--file", "kglobalshortcutsrc", "--group", group, "--key", key],
                          capture_output=True, text=True).stdout.rstrip("\n")


def apply_file(st):
    """No KWin: kglobalshortcutsrc ("keys,default,name"), read at its next start.
    Keys others hold there are not looked for: KWin settles a clash when it
    starts (the first to register keeps it), so the file's own holders of
    Meta+1… (Plasma's task manager) are cleared by name."""
    before = st.setdefault("file_before", {})
    given = st.setdefault("given", [])
    for comp, action, _, aname, _, names in binds():
        tag = comp + "/" + action
        if tag in given or tag in st.setdefault("cleared", []):
            continue
        old = kread(comp, action) or ""
        parts = old.split(",") if old else ["", "", aname]
        while len(parts) < 3:
            parts.append(aname)
        before.setdefault(tag, old)
        parts[0] = names
        kconfig(["--file", "kglobalshortcutsrc", "--group", comp, "--key", action, ",".join(parts[:2] + [parts[2] or aname])])
        (st["cleared"] if names == "none" else given).append(tag)
    # Plasma's task manager entries held Meta+1…9 (its shell is off here)
    for n in range(1, 10):
        key = "activate task manager entry %d" % n
        old = kread("plasmashell", key)
        if old and old.split(",")[0] != "none":
            before.setdefault("plasmashell/" + key, old)
            p = old.split(",")
            p[0] = "none"
            kconfig(["--file", "kglobalshortcutsrc", "--group", "plasmashell", "--key", key, ",".join(p)])


def apply():
    st = load_state()
    b = bus()
    if b:
        n = apply_live(b, st)
        print("plasma-shortcuts: %d given (through KWin)" % n)
    else:
        apply_file(st)
        print("plasma-shortcuts: written to kglobalshortcutsrc (KWin reads it at its next start)")
    save_state(st)
    return 0


def restore():
    st = load_state()
    if not st:
        return 0
    b = bus()
    ok = True
    if b:
        # the actions given keys first, then those keys' old holders: a key
        # goes back to its holder only once ours has let it go
        items = sorted(st.get("before", {}).items(), key=lambda kv: 0 if kv[0] in st.get("given", []) else 1)
        for tag, (ident, keys) in items:
            try:
                accel(b, "setForeignShortcut", (ident, keys), "(asai)")
            except Exception:
                ok = False
    for tag, old in st.get("file_before", {}).items():
        comp, action = tag.split("/", 1)
        if old:
            ok = kconfig(["--file", "kglobalshortcutsrc", "--group", comp, "--key", action, old]) and ok
        else:
            ok = kconfig(["--file", "kglobalshortcutsrc", "--group", comp, "--key", action, "--delete"]) and ok
    if st.get("before") and not b:
        ok = False                          # (KWin's own record needs KWin)
    if ok:
        os.remove(STATE)
    return 0 if ok else 1


def main(argv):
    cmd = argv[0] if argv else ""
    if cmd == "apply":
        return apply()
    if cmd == "restore":
        return restore()
    if cmd == "list":
        for comp, action, _, _, _, names in binds():
            print("%-26s %s/%s" % (names, comp, action))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
