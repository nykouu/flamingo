#!/usr/bin/env python3
"""Flamingo Plasma and Flamingo Lite: the shell's side of KWin.

pleamar's `window` service lists the windows of compositors that speak
wlr-foreign-toplevel (Hyprland, Sway, niri…); KWin does not. On KDE Plasma
this asks KWin through its own scripting: a small KWin script (written to
$XDG_RUNTIME_DIR, loaded over D-Bus, unloaded when this ends) reports the
windows and the workspaces to this program, which owns org.flamingo.Lite on
the session bus. The same name takes the Super key: KWin's own "Meta alone"
shortcut (kwinrc [ModifierOnlyShortcuts] Meta, set by the installer) calls
Super here, and the script binds Meta+Space to Search.

Flamingo Plasma's KWin effect (kwin/effects/flamingo-overview) talks to the
shell through the same name: State gives it what the shell knows (the
dock's items, the colours, the wallpaper: the last `state` line the shell
wrote here), Apps the app grid's apps and folders (the last `apps` line),
and DockActivate, DockMove, DockMenu, AppLaunch, SearchText and BarClick say back what was done
in the overview that is the shell's to do.

  lite-windows.py watch       a JSON line now and at each change, until stopped:
                                {"backend": "kwin" | "none", "overview": bool}  (first;
                                  overview: KWin has Flamingo's overview effect loaded)
                                {"windows": [{"id", "app", "title", "active", "minimized", "cover", "pid", "imm"}]}
                                {"desks": {"n", "cur", "imm", "immn", "mons", "per"}}
                                {"super": true}   {"search": true}
                                {"dock": "K"}  {"launch": "K" | "K/J"}  {"type": "text"}  {"barclick": "x/width"}
                              and takes a line at a time on its input:
                                activate ID · minimize ID · close ID
                                state JSON        what State answers the effect
                                apps JSON         what Apps answers it
                                overview          Flamingo's overview, opened or closed
                                appgrid           its app grid, opened or closed
                                conf GROUP KEY VALUE   a key of kwinrc, and KWin told to read it again
  lite-windows.py resolve APP…  what each app id or window class is, as JSON:
                              [{"app", "id", "name", "icon", "exec"}] (the .desktop
                              file found for it, its Name and its Icon as a file)
  lite-windows.py launch ID   starts that .desktop file's program (gio launch)
"""
import configparser
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.realpath(__file__))
RUN = os.environ.get("XDG_RUNTIME_DIR") or "/tmp"
BUS, PATH, IFACE = "org.flamingo.Lite", "/Lite", "org.flamingo.Lite"
SCRIPT = "flamingo-lite-windows"
PREVIEWS = "flamingo-previews"
OWNER = os.path.join(RUN, "flamingo-lite-windows.owner")     # the helper whose scripts are loaded

# The keyboard's own keys on Flamingo Plasma, as mainline's keys.conf binds
# them (vol_up…: parts/osd/osd.plm's events, done by logic/osd.luau and shown
# by the OSD). Plasma's own handlers of them were its shell (plasma-pa, the
# media controls, both off here) and powerdevil (brightness: it changes the
# level and shows its OSD through Plasma's shell, so nothing was shown).
# KWin's global shortcuts take them (registered by the script below, named
# FlamingoKey_<event>), and Key("vol_up") here hands them to the shell.
# (event, label, Qt's name of the key, Qt's code)
KEYS = [
    ("vol_up", "Volume up", "Volume Up", 0x01000072),
    ("vol_down", "Volume down", "Volume Down", 0x01000070),
    ("vol_mute", "Mute", "Volume Mute", 0x01000071),
    ("mic_mute", "Microphone mute", "Microphone Mute", 0x01000113),
    ("bri_up", "Brightness up", "Monitor Brightness Up", 0x010000b2),
    ("bri_down", "Brightness down", "Monitor Brightness Down", 0x010000b3),
    ("play_pause", "Play or pause", "Media Play", 0x01000080),
    ("media_next", "Next track", "Media Next", 0x01000083),
    ("media_prev", "Previous track", "Media Previous", 0x01000082),
    # Flamingo's screenshot tool (parts/screenshot/screenshot.plm: KWin takes
    # the screen for it, tools/screenshot.py), in Spectacle's place
    ("screenshot_ui", "Take a screenshot", "Print", 0x01000009),
    ("screenshot_full", "Screenshot the screen", "Shift+Print", 0x03000009),
    ("screenshot_window", "Screenshot the window", "Alt+Print", 0x09000009),
    # the power button: Settings › Power › Power Button Behavior, as mainline's
    # (parts/power/power.plm power_key: suspend, the power-off dialog, or
    # nothing), taken from Plasma's power management (org_kde_powerdevil's
    # PowerOff, given back with the rest when Flamingo Plasma is removed)
    ("power_key", "Power button", "Power Off", 0x010000b7),
]
# more keys for an event than its first (Qt's codes), given to Flamingo at
# each start: Meta+Shift+S, Plasma's Spectacle key (and Windows' Snipping
# Tool's, which a laptop's screenshot key sends: an ASUS's), opens
# Flamingo's screenshot tool too (2026-12-08). It was given only once
# (plasma-keys-added.json), and KWin's own record of the action, written
# again with Print alone, had lost it: the laptop's key did nothing
# (2026-12-13). Now it is put back whenever it is missing.
MORE_KEYS = {"screenshot_ui": [0x12000053]}
KEY_NAMES = {k[0] for k in KEYS}
# Move window one monitor to the left/right/up/down (mutter's
# move-to-monitor-*; Flamingo's keys Super+Ctrl+arrows, as mainline's
# keys.conf mon_left…), done by the KWin script itself: the monitor beside
# the window's in that direction (its centre the nearest along it), the
# window sent there (KWin keeps it maximized or tiled as it was). The keys
# are taken from KWin's "Switch One Desktop to the Left…", which had them.
# (direction, label, dx, dy, Qt's code)
# (left and right: kwin/scripts/flamingo-wm's, whose keys they share with the
# tiling set's narrower and wider)
MONS = [("up", "Move window one monitor up", 0, -1, 0x15000013),
        ("down", "Move window one monitor down", 0, 1, 0x15000015)]
MON_JS = """
function monMove(dx, dy) {
    var w = active();
    if (!w || w.specialWindow || w.desktopWindow || w.dock) return;
    var cur = w.output, l = workspace.screens || [], best = null, bd = 1e9;
    if (!cur) return;
    var g = cur.geometry, cx = g.x + g.width / 2, cy = g.y + g.height / 2;
    for (var i = 0; i < l.length; i++) {
        if (l[i] === cur) continue;
        var h = l[i].geometry, ox = h.x + h.width / 2 - cx, oy = h.y + h.height / 2 - cy;
        var along = dx ? ox * dx : oy * dy, across = Math.abs(dx ? oy : ox);
        if (along <= 0) continue;
        var d = along + 2 * across;
        if (d < bd) { bd = d; best = l[i]; }
    }
    if (best) workspace.sendClientToScreen(w, best);
}
""" + "".join('registerShortcut("FlamingoMon_%s", "Flamingo: %s", "Meta+Ctrl+%s", function () { monMove(%d, %d); });\n'
              % (d, label, d.capitalize(), dx, dy) for d, label, dx, dy, _ in MONS)
KEYS_JS = "".join(
    'registerShortcut("FlamingoKey_%s", "Flamingo: %s", "%s", function () {\n'
    '    callDBus("%%(bus)s", "%%(path)s", "%%(iface)s", "Key", "%s");\n});\n' % (e, label, key, e)
    for e, label, key, _ in KEYS)

WATCH_JS = r"""
// Flamingo Lite (tools/lite-windows.py): the windows, told as they change.
// Plasma 6 names first, Plasma 5's where they differ.
function all() { return workspace.windowList ? workspace.windowList() : workspace.clientList(); }
function active() { return workspace.activeWindow !== undefined ? workspace.activeWindow : workspace.activeClient; }
// the taskbar's band, for its Intellihide (the shell says where it is:
// `band`, logic/litewin.luau): a window that overlaps it has bar true. On
// the
// primary monitor, where the bar is (mon0).
var BAND = %(band)s;
function mon0() { return (workspace.screenOrder || [])[0] || (workspace.screens || [])[0]; }
// the workspace a monitor shows (each may show its own: Settings ›
// Multitasking › Separate Workspaces per Monitor, KWin's
// PerOutputVirtualDesktops); an older KWin has one for them all
function deskOn(s) {
    return s && workspace.currentDesktopForScreen ? workspace.currentDesktopForScreen(s) : workspace.currentDesktop;
}
var lastBar = {};
function barHit(w) {
    var m = mon0();
    if (!BAND || !BAND.on || !m || w.minimized) return false;
    var g = m.geometry, len = BAND.len > 0 ? g.width * BAND.len / 100 : g.width;
    var x0 = g.x + (BAND.anc === 0 ? 0 : BAND.anc === 2 ? g.width - len : (g.width - len) / 2);
    var y0 = BAND.top ? g.y : g.y + g.height - BAND.t;
    var f = w.frameGeometry;
    return f.x < x0 + len && f.x + f.width > x0 && f.y < y0 + BAND.t && f.y + f.height > y0;
}
function shown(w) {
    // (not the window previews, kwin/previews: a window of KWin's own,
    // "normal" to it and not skipping the taskbar, which showed as an
    // empty item. KWin's own windows skip the switcher; the previews'
    // has its title. Nor its popups: the tooltips of its title bars'
    // buttons, "normal" windows with no name)
    return !w.popupWindow && !w.skipTaskbar && !(w.skipSwitcher && String(w.caption) === "Flamingo Window Previews");
}
function send() {
    var out = [], l = all(), a = active(), apps = {};
    // (a dialog counts when its program has no window of its own listed, as
    // KDE's task manager has it: DaVinci Resolve's Project Manager, its only
    // window until a project is opened, is a dialog of a hidden one)
    for (var i = 0; i < l.length; i++) if (l[i].normalWindow && shown(l[i])) apps[l[i].pid] = true;
    for (var i = 0; i < l.length; i++) {
        var w = l[i];
        if (!shown(w) || !(w.normalWindow || (w.dialog && !apps[w.pid]))) continue;
        // (cover: maximized or fullscreen, on the workspace shown: it hides
        // the wallpaper, whose video then pauses)
        var here = w.onAllDesktops || !w.desktops || w.desktops.indexOf(deskOn(w.output)) !== -1;
        // (imm: on the Immersive Workspace, kwin/scripts/flamingo-wm's; its
        // pid, for Mute When Unfocused: logic/gamemode.luau)
        var imm = false;
        if (!w.onAllDesktops && w.desktops && typeof w.desktops !== "number")
            for (var j = 0; j < w.desktops.length; j++) if (String(w.desktops[j].name) === "Immersive") imm = true;
        out.push({ id: String(w.internalId), app: String(w.desktopFileName || w.resourceClass || ""),
                   title: String(w.caption || ""), active: w === a, minimized: !!w.minimized,
                   cover: here && !w.minimized && (!!w.fullScreen || w.maximizeMode === 3),
                   bar: here && barHit(w),
                   pid: w.pid || 0, imm: imm });
    }
    callDBus("%(bus)s", "%(path)s", "%(iface)s", "Windows", JSON.stringify(out));
}
function hook(w) {
    if (w.captionChanged) w.captionChanged.connect(send);
    if (w.minimizedChanged) w.minimizedChanged.connect(send);
    if (w.fullScreenChanged) w.fullScreenChanged.connect(send);
    if (w.maximizedChanged) w.maximizedChanged.connect(send);
    if (w.desktopsChanged) w.desktopsChanged.connect(send);
    // (moved or resized: told only when it comes to touch the taskbar or leaves it)
    if (w.frameGeometryChanged) w.frameGeometryChanged.connect(function () {
        var id = String(w.internalId), h = barHit(w);
        if (lastBar[id] !== h) { lastBar[id] = h; send(); }
    });
}
(workspace.windowAdded || workspace.clientAdded).connect(function (w) { hook(w); send(); });
(workspace.windowRemoved || workspace.clientRemoved).connect(send);
(workspace.windowActivated || workspace.clientActivated).connect(send);
all().forEach(hook);
// the workspaces: how many, and which is shown (Plasma 5: numbers from 1), on
// the monitor the bar is on; per: each monitor shows its own
function desks() {
    var n, cur, here = deskOn(mon0()), per = typeof options !== "undefined" ? options.perOutputVirtualDesktops : undefined;
    if (typeof workspace.desktops === "number") { n = workspace.desktops; cur = workspace.currentDesktop - 1; }
    else { n = workspace.desktops.length; cur = workspace.desktops.indexOf(here); }
    // (imm: the one shown is the Immersive Workspace, kwin/scripts/flamingo-wm's)
    var imm = typeof workspace.desktops !== "number" && here && String(here.name) === "Immersive";
    // (immn: which one it is, from 1; 0 with none)
    var immn = 0;
    if (typeof workspace.desktops !== "number")
        for (var i = 0; i < n; i++) if (String(workspace.desktops[i].name) === "Immersive") immn = i + 1;
    // (mons: what each monitor shows, where each has its own: the workspace's
    // place and its id, which stays when one before it goes)
    var mons = {};
    if (per && workspace.currentDesktopForScreen)
        (workspace.screens || []).forEach(function (s) {
            var d = deskOn(s);
            if (d) mons[String(s.name)] = [workspace.desktops.indexOf(d), String(d.id)];
        });
    callDBus("%(bus)s", "%(path)s", "%(iface)s", "Desktops", JSON.stringify({ n: n, cur: cur, imm: imm, immn: immn, mons: mons, per: per === undefined ? null : !!per }));
}
// the monitors' scales and sizes (System Settings › Display): the shell is
// started again when they change (a layer surface keeps the scale it opened at)
function screens() {
    var l = workspace.screens || [], out = [];
    for (var i = 0; i < l.length; i++) {
        var o = l[i];
        out.push(String(o.name) + ":" + (o.scale !== undefined ? o.scale : o.devicePixelRatio) + ":" + o.geometry.width + "x" + o.geometry.height
                 + "@" + o.geometry.x + ";" + o.geometry.y);
    }
    callDBus("%(bus)s", "%(path)s", "%(iface)s", "Screens", out.join(","));
}
function hookScreens() {
    var l = workspace.screens || [];
    for (var i = 0; i < l.length; i++) {
        if (l[i].scaleChanged) l[i].scaleChanged.connect(screens);
        if (l[i].geometryChanged) l[i].geometryChanged.connect(screens);
    }
    screens();
}
if (workspace.screensChanged) workspace.screensChanged.connect(hookScreens);
if (workspace.screenOrderChanged) { workspace.screenOrderChanged.connect(send); workspace.screenOrderChanged.connect(desks); }
hookScreens();
workspace.currentDesktopChanged.connect(desks);
workspace.currentDesktopChanged.connect(send);
if (workspace.desktopsChanged) workspace.desktopsChanged.connect(desks);
else if (workspace.numberDesktopsChanged) workspace.numberDesktopsChanged.connect(desks);
if (typeof options !== "undefined" && options.perOutputVirtualDesktopsChanged) options.perOutputVirtualDesktopsChanged.connect(desks);
desks();
registerShortcut("FlamingoLiteSearch", "Flamingo: Search", "Meta+Space", function () {
    callDBus("%(bus)s", "%(path)s", "%(iface)s", "Search");
});
// Super on its own (KWin 6's global shortcuts take a modifier alone: kwinrc's
// [ModifierOnlyShortcuts] is no longer read). Flamingo Plasma frees it from
// Plasma's launcher first (take_keys); elsewhere it stays the launcher's and
// this one has no key.
registerShortcut("FlamingoLiteSuper", "Flamingo: Activities and the start menu", "Meta", function () {
    callDBus("%(bus)s", "%(path)s", "%(iface)s", "Super");
});
%(keys)s
send();
"""

ACT_JS = r"""
(function () {
    var l = workspace.windowList ? workspace.windowList() : workspace.clientList();
    for (var i = 0; i < l.length; i++) {
        var w = l[i];
        if (String(w.internalId) !== "%(id)s") continue;
        var what = "%(what)s";
        if (what === "activate") {
            w.minimized = false;
            if (workspace.activeWindow !== undefined) workspace.activeWindow = w; else workspace.activeClient = w;
            // (the Immersive Workspace's game: its workspace shown on its
            // monitor, also when the game already counts as the active window)
            var d = !w.onAllDesktops && w.desktops && typeof w.desktops !== "number" && w.desktops.length === 1 ? w.desktops[0] : null;
            if (d && String(d.name) === "Immersive") {
                if (workspace.setCurrentDesktopForScreen && w.output) workspace.setCurrentDesktopForScreen(d, w.output);
                else workspace.currentDesktop = d;
            }
        } else if (what === "minimize") { w.minimized = true; }
        else if (what === "close") { w.closeWindow(); }
    }
})();
"""


def say(obj):
    try:
        print(json.dumps(obj), flush=True)
    except (BrokenPipeError, OSError):
        os._exit(0)


# ---------------------------------------------------------------- .desktop files

def data_dirs():
    home = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    return [home] + (os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":")


_entries = None
_entries_at = 0.0


def entries():
    """Every .desktop file once: {id: (path, name, icon, wmclass, exec)}."""
    global _entries, _entries_at
    if _entries is not None:
        return _entries
    _entries, _entries_at = {}, time.time()
    for d in data_dirs():
        base = os.path.join(d, "applications")
        for dp, _, fs in os.walk(base):
            for f in fs:
                if not f.endswith(".desktop"):
                    continue
                p = os.path.join(dp, f)
                did = os.path.relpath(p, base).replace(os.sep, "-")[:-8]
                if did in _entries:
                    continue                   # (the user's own folder comes first)
                c = configparser.ConfigParser(interpolation=None, strict=False)
                try:
                    c.read(p, encoding="utf-8")
                    e = c["Desktop Entry"]
                except Exception:
                    continue
                if e.get("NoDisplay", "false").lower() == "true" and not e.get("StartupWMClass"):
                    continue
                _entries[did] = (p, e.get("Name", did), e.get("Icon", ""), e.get("StartupWMClass", ""), e.get("Exec", ""))
    return _entries


def _squash(v):
    return re.sub(r"[^0-9a-z]", "", (v or "").lower())


def _exec_base(e):
    e = re.sub(r"^env\s+", "", e or "")
    e = re.sub(r"^\S+=\S+\s+", "", e)
    m = re.match(r'^"([^"]+)"', e) or re.match(r"^(\S+)", e)
    return os.path.basename(m.group(1)).lower() if m else ""


def find(app):
    """The .desktop id for an app id or a window class, or None: matched as
    mainline's logic/wm.luau match_app does (gnome-shell's window tracker,
    then further): the id, StartupWMClass, the class as a file name with
    spaces as dashes; a Steam game's steam_app_<id> to the shortcut Steam
    made (Exec …rungameid/<id>); a program named as a .desktop Name without
    spaces or punctuation, or as its Exec."""
    es = entries()
    a = app[:-8] if app.endswith(".desktop") else app
    if a in es:
        return a
    low = a.lower()
    if not low:
        return None
    for want in (low, low.replace(" ", "-")):
        for did, (_, name, _, wmclass, ex) in es.items():
            if did.lower() == want or wmclass.lower() == want:
                return did
    m = re.fullmatch(r"steam_app_(\d+)", low)
    if m:
        for did, (_, name, _, wmclass, ex) in es.items():
            if re.search(r"rungameid/%s(?!\d)" % m.group(1), ex or ""):
                return did
    for did, (_, name, _, wmclass, ex) in es.items():
        if did.rsplit(".", 1)[-1].lower() == low:
            return did
    sq = _squash(low)
    if sq:
        for did, (_, name, _, wmclass, ex) in es.items():
            if _squash(name) == sq:
                return did
    for did, (_, name, _, wmclass, ex) in es.items():
        if _exec_base(ex) == low:
            return did
    return None


def readable(app):
    """A name for a program no .desktop file names: an app id written as a
    domain backwards (com.mojang.minecraft) by its last part, Minecraft;
    anything else as it is."""
    if not re.fullmatch(r"[A-Za-z][\w-]*(\.[\w-]+){2,}", app) or app.lower().endswith((".exe", ".sh", ".py", ".x86_64")):
        return app
    last = re.sub(r"[-_]+", " ", app.rsplit(".", 1)[1]).strip()
    return " ".join(w[:1].upper() + w[1:] for w in last.split()) or app


def steam_name(appid):
    """A Steam game's name from its library's appmanifest_<id>.acf (a game
    Steam made no shortcut for)."""
    roots = [os.path.expanduser(d) for d in ("~/.local/share/Steam", "~/.steam/steam",
                                             "~/.var/app/com.valvesoftware.Steam/data/Steam")]
    libs = []
    for r in roots:
        if not os.path.isdir(r):
            continue
        libs.append(r)
        try:
            with open(os.path.join(r, "steamapps", "libraryfolders.vdf"), encoding="utf-8", errors="replace") as f:
                libs += re.findall(r'"path"\s+"([^"]+)"', f.read())
        except OSError:
            pass
    for lib in libs:
        try:
            with open(os.path.join(lib, "steamapps", "appmanifest_%s.acf" % appid), encoding="utf-8", errors="replace") as f:
                m = re.search(r'"name"\s+"([^"]+)"', f.read())
            if m:
                return m.group(1)
        except OSError:
            continue
    return None


def capturing():
    """A capture the shell started (tools/lite-capture.py) is choosing its
    region: Spectacle still running, or started under 3 s ago (one already
    running takes the request and the new one ends at once)."""
    f = os.path.join(os.environ.get("XDG_RUNTIME_DIR") or "/tmp", "flamingo-capture.pid")
    try:
        if time.time() - os.path.getmtime(f) < 3:
            return True
        with open(f) as fh:
            pid = int(fh.read().strip() or "0")
        return pid > 0 and os.path.exists("/proc/%d" % pid)
    except (OSError, ValueError):
        return False


def kind(app):
    """What kind of program a window is, for the Immersive Workspace (as
    mainline's logic/wm.luau kind_of): 1 a game (Categories Game, or a Steam
    game), 2 another program, 3 a terminal, 0 unknown (no .desktop file:
    games started by launchers often have none)."""
    a = (app or "").lower()
    if re.fullmatch(r"steam_app_\d+", a):
        return 1
    did = find(app) if app else None
    if not did:
        return 0
    c = configparser.ConfigParser(interpolation=None, strict=False)
    try:
        c.read(entries()[did][0], encoding="utf-8")
        e = c["Desktop Entry"]
    except Exception:
        return 2
    cats = ";" + e.get("Categories", "") + ";"
    if ";TerminalEmulator;" in cats or e.get("Terminal", "false").lower() == "true":
        return 3
    if ";Game;" in cats:
        return 1
    return 2


GENERIC = {"", "application-x-executable", "application-default-icon", "wine", "steam_app", "xorg"}


# Icons for KWin's overview (QML): Qt's own SVG renderer draws some
# themes' icons wrongly (gradients black, `fill: url("#…")` in a style left
# out: Adwair's org.gnome.Calendar comes out a black square), where GNOME's
# librsvg, what GTK and the shell draw with, draws them right. So an icon
# that is an SVG file reaches KWin as a PNG librsvg made of it, kept in
# ~/.cache/flamingo/qt-icons by its path and its time (symbolic ones, which
# QML recolours, stay as they are).
QT_ICONS = os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "flamingo", "qt-icons")
QT_ICON_PX = 256
_qt_icon = {}


def qt_icon(path):
    try:
        st = os.stat(path)
    except OSError:
        return path
    key = (path, st.st_mtime_ns, st.st_size)
    if key in _qt_icon:
        return _qt_icon[key]
    import hashlib
    out = os.path.join(QT_ICONS, hashlib.sha1(("%s|%d|%d|%d" % (path, st.st_mtime_ns, st.st_size, QT_ICON_PX)).encode()).hexdigest() + ".png")
    if not os.path.exists(out):
        if not shutil.which("rsvg-convert"):
            _qt_icon[key] = path
            return path
        os.makedirs(QT_ICONS, exist_ok=True)
        tmp = out + ".tmp"
        try:
            r = subprocess.run(["rsvg-convert", "-w", str(QT_ICON_PX), "-h", str(QT_ICON_PX), "-a", "-o", tmp, path],
                               capture_output=True, timeout=10)
            ok = r.returncode == 0 and os.path.getsize(tmp) > 0
        except (OSError, subprocess.TimeoutExpired):
            ok = False
        if not ok:
            try:
                os.remove(tmp)
            except OSError:
                pass
            _qt_icon[key] = path
            return path
        os.replace(tmp, out)
    _qt_icon[key] = out
    return out


def qt_icons(text):
    """The shell's JSON for KWin, its SVG icons' paths made PNGs (qt_icon)"""
    if ".svg" not in text:
        return text
    try:
        obj = json.loads(text)
    except ValueError:
        return text

    def walk(v):
        if isinstance(v, str):
            low = v.lower()
            if v.startswith("/") and low.endswith(".svg") and not low.endswith("-symbolic.svg"):
                return qt_icon(v)
            return v
        if isinstance(v, list):
            return [walk(x) for x in v]
        if isinstance(v, dict):
            return {k: walk(x) for k, x in v.items()}
        return v
    return json.dumps(walk(obj))


def resolve(apps):
    global _entries
    # (a program no .desktop file names: read them again, at most every 30 s,
    # for a shortcut made since, as Steam's for a game just installed)
    if _entries is not None and time.time() - _entries_at > 30 and any(not find(a) for a in apps):
        _entries = None
    out, names = [], []
    for app in apps:
        did = find(app)
        game = re.fullmatch(r"steam_app_(\d+)", app.lower())
        if did:
            _, name, icon, _, ex = entries()[did]
        else:
            name, icon, ex = readable(app), app, ""
            if game:
                name = steam_name(game.group(1)) or name
        out.append({"app": app, "id": did or "", "name": name, "icon": "", "exec": ex})
        names.append(icon or "application-x-executable")
    try:
        r = subprocess.run([sys.executable, os.path.join(HERE, "icon-path.py"), "64"] + names,
                           capture_output=True, text=True, timeout=20)
        for o, line in zip(out, (r.stdout + "\n" * len(out)).split("\n")):
            o["icon"] = line.strip()
    except Exception:
        pass
    # (an icon that is generic or nowhere: what window-icon.py finds, as
    # mainline's icon_for: Steam's own icon for a game, its library cache)
    for o, n in zip(out, names):
        if o["icon"] and n not in GENERIC and not (re.fullmatch(r"steam_app_\d+", o["app"].lower()) and not o["id"]):
            continue
        try:
            r = subprocess.run([sys.executable, os.path.join(HERE, "window-icon.py"), "-", "-", o["app"]],
                               capture_output=True, text=True, timeout=10)
            got = r.stdout.strip()
            if got:
                o["icon"] = got
        except Exception:
            pass
    return out


# ---------------------------------------------------------------- KWin

def watch_kwin():
    import gi
    gi.require_version("Gio", "2.0")
    from gi.repository import Gio, GLib

    bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)

    def kwin(path, iface, method, args=None, sig=None):
        return bus.call_sync("org.kde.KWin", path, iface, method,
                             GLib.Variant(sig, args) if sig else None, None, Gio.DBusCallFlags.NONE, 5000, None)

    try:
        kwin("/Scripting", "org.freedesktop.DBus.Peer", "Ping")
    except GLib.Error:
        return False

    def unload(name):
        # (KWin takes a script out later, in its own loop: one loaded again
        # under the same name before it has gone is refused (-1), and the
        # old one goes anyway. The band's reload three seconds after start
        # left the taskbar with no window watcher at all, every pinned app
        # "not running", and quick presses lost their actions: 2026-12-14.
        # So: out, then wait until it has gone, up to a second.)
        try:
            kwin("/Scripting", "org.kde.kwin.Scripting", "unloadScript", (name,), "(s)")
        except GLib.Error:
            return
        for _ in range(50):
            try:
                if not kwin("/Scripting", "org.kde.kwin.Scripting", "isScriptLoaded", (name,), "(s)").unpack()[0]:
                    return
            except GLib.Error:
                return
            time.sleep(0.02)

    def run_script(sid):
        # KWin numbers a script by how many it holds (id = their count): with
        # one taken out before, a new one gets the number of one still there,
        # whose D-Bus object /Scripting/ScriptN then stands for both, and
        # `run` there runs the other one, not this. So: Scripting.start, which
        # runs every script not running yet (the new one), and leaves the
        # others as they are. (The band's reload, after the previews' script,
        # was left never running: 2026-12-14.)
        try:
            kwin("/Scripting", "org.kde.kwin.Scripting", "start")
        except GLib.Error:
            for obj in ("/Scripting/Script%d" % sid, "/%d" % sid):     # (Plasma 5)
                try:
                    kwin(obj, "org.kde.kwin.Script", "run")
                    return
                except GLib.Error:
                    continue

    def load(name, text, keep):
        path = os.path.join(RUN, name + ".js")
        with open(path, "w") as f:
            f.write(text)
        unload(name)
        sid = -1
        for _ in range(3):
            sid = kwin("/Scripting", "org.kde.kwin.Scripting", "loadScript", (path, name), "(ss)").unpack()[0]
            if sid >= 0:
                break
            unload(name)
        if sid < 0:
            print("lite-windows: KWin would not load " + name, file=sys.stderr)
            return
        run_script(sid)
        if not keep:
            unload(name)

    node = Gio.DBusNodeInfo.new_for_xml(
        "<node><interface name='%s'>"
        "<method name='Windows'><arg type='s' direction='in'/></method>"
        "<method name='Desktops'><arg type='s' direction='in'/></method>"
        "<method name='Super'/><method name='Search'/>"
        "<method name='State'><arg type='s' direction='out'/></method>"
        "<method name='DockActivate'><arg type='s' direction='in'/></method>"
        "<method name='DockMove'><arg type='s' direction='in'/></method>"
        "<method name='DockMenu'><arg type='s' direction='in'/></method>"
        "<method name='Overview'><arg type='s' direction='in'/></method>"
        "<method name='Slide'><arg type='s' direction='in'/></method>"
        "<method name='Screens'><arg type='s' direction='in'/></method>"
        "<method name='SearchQuery'><arg type='s' direction='in'/></method>"
        "<method name='SearchResults'><arg type='s' direction='out'/></method>"
        "<method name='SearchActivate'><arg type='s' direction='in'/></method>"
        "<method name='PreviewsWait'><arg type='s' direction='in'/><arg type='s' direction='out'/></method>"
        "<method name='PreviewsHover'><arg type='s' direction='in'/></method>"
        "<method name='PreviewsPeek'><arg type='s' direction='in'/></method>"
        "<method name='Kind'><arg type='s' direction='in'/><arg type='i' direction='out'/></method>"
        "<method name='Terminal'/>"
        "<method name='SystemMonitor'/>"
        "<method name='Kill'><arg type='s' direction='in'/></method>"
        "<method name='Apps'><arg type='s' direction='out'/></method>"
        "<method name='AppLaunch'><arg type='s' direction='in'/></method>"
        "<method name='SearchText'><arg type='s' direction='in'/></method>"
        "<method name='BarClick'><arg type='s' direction='in'/></method>"
        "<method name='Key'><arg type='s' direction='in'/></method>"
        "<method name='FolderEdit'><arg type='s' direction='in'/></method>"
        "<method name='ShareAsk'><arg type='s' direction='in'/><arg type='s' direction='out'/></method>"
        "<method name='ShareCancel'/>"
        "<method name='ShareList'><arg type='s' direction='out'/></method>"
        "<method name='FolderOpen'><arg type='s' direction='out'/></method>"
        "<method name='PipPlace'><arg type='s' direction='in'/></method>"
        "<method name='PipGet'><arg type='s' direction='out'/></method>"
        "</interface></node>" % IFACE)
    # Where the last picture-in-picture window was (kwin/scripts/flamingo-wm
    # pipKeep): {x, y, width, height, screen}, kept between sessions
    PIP = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "flamingo", "pip.json")
    # what the shell last said of itself (`state …`), for the overview effect;
    # its process is the one that started this (the shell's own surfaces are
    # found by it)
    shell = {"json": "{}", "apps": "[]", "open": "", "results": "{}", "kov": False, "kov_t": 0.0, "super_open": 0.0}

    # The taskbar's and the dock's window previews (kwin/previews/main.qml, a
    # KWin script: only KWin can show its windows' pictures): what the shell
    # says (`previews {…}`, logic/litewin.luau), given to the script, which
    # asks again at once (PreviewsWait, its last number: answered when there
    # is something newer, or after 20 s with the same); what the pointer
    # does on them back to the shell (PreviewsHover).
    pv = {"seq": 0, "json": '{"show":false}', "waiting": []}

    def pv_answer(_=None):
        w, pv["waiting"] = pv["waiting"], []
        for inv in w:
            inv.return_value(GLib.Variant("(s)", ("%d %s" % (pv["seq"], pv["json"]),)))
        return True

    GLib.timeout_add_seconds(20, pv_answer)

    # The screen-share prompt (tools/share-portal.py, the portal's backend):
    # its question to the shell (ShareAsk: {app, types, persist}), which says
    # it is up (`share up`) and then what was chosen (`share {…}`,
    # logic/litewin.luau). One at a time; "" when the shell is not there to
    # ask: KDE's own prompt then.
    share = {"inv": None, "timer": 0}

    def share_answer(text):
        if share["timer"]:
            GLib.source_remove(share["timer"])
        inv, share["inv"], share["timer"] = share["inv"], None, 0
        if inv:
            inv.return_value(GLib.Variant("(s)", (text,)))

    def share_late():
        share["timer"] = 0
        say({"share": None})
        share_answer("")
        return False

    def invoke(name):
        # (asynchronous: this may be answering KWin itself)
        bus.call("org.kde.kglobalaccel", "/component/kwin", "org.kde.kglobalaccel.Component", "invokeShortcut",
                 GLib.Variant("(s)", (name,)), None, Gio.DBusCallFlags.NONE, 2000, None, None, None)

    def super_log(what):
        # (what Super did, the last hundred presses: $XDG_RUNTIME_DIR/
        # flamingo-super.log, to find out why a double tap did not work)
        try:
            path = os.path.join(os.environ.get("XDG_RUNTIME_DIR") or "/tmp", "flamingo-super.log")
            lines = open(path).read().splitlines()[-99:] if os.path.exists(path) else []
            lines.append("%.3f %s" % (time.monotonic(), what))
            with open(path, "w") as f:
                f.write("\n".join(lines) + "\n")
        except OSError:
            pass

    def st_double():
        try:
            return json.loads(shell["json"]).get("super_double", True) is not False
        except (ValueError, AttributeError):
            return True

    def super_fast():
        try:
            st = json.loads(shell["json"])
        except ValueError:
            return False
        if not isinstance(st, dict) or "layout" not in st:
            return False                    # (the shell has not said itself yet)
        if st.get("super_key") is False:
            return True                     # (Settings: Super does nothing)
        if st.get("layout") == 1 and st.get("super_menu", True):
            return False                    # the Taskbar's start menu: the shell's
        if st.get("super_search"):
            return False                    # Super Key Opens › Search: the shell's Quick Search
        # a second press within 400 ms of one that opened it (a double tap,
        # GTK's double-click time), or while it is still coming up: the grid
        now = time.monotonic()
        # (Super Key Opens › Double Tap off: a second press only closes it)
        # (timed from the press that opened it, whether or not the effect has
        # said it is open yet: KWin can take longer than a quick double tap
        # to answer the first, and the second then closed it again, which
        # the Taskbar layout with Super › Overview showed: 2026-12-12)
        double_on = st.get("super_double", True)
        opening = double_on and (now - shell["super_open"] < 0.4 or (shell["kov"] and now - shell["kov_t"] < 0.25))
        if opening:
            shell["super_open"] = 0.0
            invoke("Flamingo App Grid")
        else:
            shell["super_open"] = now if not shell["kov"] else 0.0
            invoke("Flamingo Overview")
        return True

    def called(conn, sender, path, iface, method, params, inv):
        if method == "Windows":
            try:
                say({"windows": json.loads(params.unpack()[0])})
            except ValueError:
                pass
        elif method == "Desktops":
            try:
                say({"desks": json.loads(params.unpack()[0])})
            except ValueError:
                pass
        elif method == "Super" and time.monotonic() - shell.get("super_in", 0.0) < 0.05:
            # (one press heard twice: KWin's own modifier-only shortcut
            # (kwinrc [ModifierOnlyShortcuts] Meta, which a KWin started
            # again reads) and Flamingo's global Meta shortcut both call here,
            # a few milliseconds apart. 150 ms took a quick double tap's
            # second press for that too, and the double tap did nothing:
            # 2026-12-13)
            super_log("twice, once taken")
        elif method == "Super":
            shell["super_in"] = time.monotonic()
            # Super on its own: straight to KWin's overview when that is all
            # it does here (no start menu to open), without the round trip
            # through the shell; the shell hears the overview open (its
            # menus close then: lite.plm). Pressed again while it is still
            # opening, its app grid (as lite.plm's double tap).
            if not super_fast():
                # (the Taskbar's start menu: a second press within 400 ms
                # (GTK's double-click time) is a double tap, timed here,
                # where the key arrives, not in the shell after the trip
                # through its logic, which made it come and go: 2026-12-07)
                now = time.monotonic()
                double = now - shell.get("super_prev", 0.0) < 0.4 and st_double()
                super_log("to the shell, %s (%.0f ms after the last)" % ("double" if double else "single",
                          (now - shell.get("super_prev", 0.0)) * 1000))
                shell["super_prev"] = 0.0 if double else now
                say({"super": True, "double": double})
            else:
                super_log("to KWin's overview")
        elif method == "Search":
            say({"search": True})
        elif method == "ShareAsk":
            try:
                q = json.loads(params.unpack()[0])
                app = str(q.get("app") or "")
                q["name"] = (resolve([app])[0].get("name") or "") if app and find(app) else ""
            except (ValueError, AttributeError, IndexError, KeyError):
                q = None
            if q is None or share["inv"]:
                inv.return_value(GLib.Variant("(s)", ("",)))
                return
            share["inv"] = inv
            share["timer"] = GLib.timeout_add(4000, share_late)
            say({"share": q})
            return
        elif method == "ShareCancel":
            if share["inv"]:
                say({"share": None})
                share_answer("{\"none\":true}")
        elif method == "ShareList":
            inv.return_value(GLib.Variant("(s)", (shell.get("share", ""),)))
            return
        elif method == "State":
            try:
                st = json.loads(shell["json"])
            except ValueError:
                st = {}
            st["pid"] = os.getppid()
            inv.return_value(GLib.Variant("(s)", (json.dumps(st),)))
            return
        elif method == "DockActivate":
            say({"dock": params.unpack()[0]})
        elif method == "SearchQuery":
            # typed in the overview's search entry: the shell searches, and
            # says its results as they come (`results …`, SearchResults)
            say({"query": params.unpack()[0]})
        elif method == "SearchResults":
            inv.return_value(GLib.Variant("(s)", (shell["results"],)))
            return
        elif method == "SearchActivate":
            try:
                c = json.loads(params.unpack()[0])
                if isinstance(c, dict) and c.get("k") in ("app", "res", "more") and isinstance(c.get("i"), int):
                    say({"sact": {"k": c["k"], "i": c["i"]}})
            except ValueError:
                pass
        elif method == "Kill":
            # Alt+F4 (kwin/scripts/flamingo-wm FlamingoKill): the focused
            # program's process ended at once, if it is this user's and not
            # pleamar (the shell, Flamingo Settings), KWin, Xwayland or this
            try:
                pid = int(params.unpack()[0])
                comm = open("/proc/%d/comm" % pid).read().strip().lower()
                exe = os.path.basename(os.path.realpath("/proc/%d/exe" % pid)).lower()
                spared = ("pleamar", "kwin", "xwayland", "systemd", "dbus", "plasma", "startplasma", "ksmserver")
                if pid > 1 and pid != os.getpid() and os.stat("/proc/%d" % pid).st_uid == os.getuid() \
                        and not any(comm.startswith(n) or exe.startswith(n) for n in spared):
                    os.kill(pid, 9)
                else:
                    print("lite-windows: not killed:", pid, comm, file=sys.stderr)
            except (ValueError, OSError) as e:
                print("lite-windows: kill:", e, file=sys.stderr)
        elif method == "SystemMonitor":
            # Ctrl+Shift+Esc (kwin/scripts/flamingo-wm): Resources, as
            # Flamingo Desktop's (tools/system-monitor.sh)
            try:
                subprocess.Popen(["sh", os.path.join(HERE, "system-monitor.sh")], start_new_session=True,
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except OSError as e:
                print("lite-windows: the system monitor:", e, file=sys.stderr)
        elif method == "Terminal":
            # Super+Return (kwin/scripts/flamingo-wm): the terminal Flamingo
            # Desktop's opens, tools/terminal.py's choice
            try:
                cmd = subprocess.run([sys.executable, os.path.join(HERE, "terminal.py"), "cmd"],
                                     capture_output=True, text=True, timeout=5).stdout.strip()
                if cmd:
                    subprocess.Popen(["sh", "-c", cmd], start_new_session=True,
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except (OSError, subprocess.SubprocessError) as e:
                print("lite-windows: the terminal:", e, file=sys.stderr)
        elif method == "PreviewsWait":
            seen = params.unpack()[0]
            pv["waiting"].append(inv)
            if seen != str(pv["seq"]):
                pv_answer()
            return
        elif method == "PreviewsHover":
            say({"phover": params.unpack()[0]})
        elif method == "PreviewsPeek":
            # kwin/previews: reveal the window under the pointer with KWin's
            # Highlight Window effect (what Plasma's taskbar uses); "" ends it.
            # Called from here: the effect takes `as`, which a DBusCall in
            # QML cannot send.
            ids = [w for w in params.unpack()[0].split() if w]
            bus.call("org.kde.KWin", "/org/kde/KWin/HighlightWindow", "org.kde.KWin.HighlightWindow",
                     "highlightWindows", GLib.Variant("(as)", (ids,)), None, Gio.DBusCallFlags.NONE,
                     2000, None, None, None)
        elif method == "Kind":
            # (kwin/scripts/flamingo-wm: may this window have the Immersive Workspace)
            # 4: the shell's own capture's region chooser (never there)
            try:
                k = 4 if capturing() else kind(params.unpack()[0])
            except Exception:
                k = 0
            inv.return_value(GLib.Variant("(i)", (k,)))
            return
        elif method == "Screens":
            # a monitor's scale or size changed (not the first word of them):
            # the shell is started again at the new scale (logic/litewin.luau)
            v = params.unpack()[0]
            # (a place alone changing, "@X;Y", needs no new start: the
            # wallpaper's Span reads it, parts/layout.plm mon.*)
            size = re.sub(r"@-?\d+;-?\d+", "", v)
            if shell.get("screens") is not None and size != shell["screens"]:
                say({"rescale": v})
            shell["screens"] = size
            say({"mons": v})
        elif method == "Slide":
            # the overview effect slides the workspaces itself (KWin's slide
            # effect off): the shell's wallpaper surface keeps still
            say({"kslide": params.unpack()[0] == "1"})
        elif method == "Overview":
            was_open = shell["kov"]
            shell["kov"] = params.unpack()[0] in ("1", "2")
            shell["kov_t"] = time.monotonic()
            if shell["kov"] and shell.get("locked") and not was_open:
                # (opened under the lock screen: closed again, see locked() below)
                GLib.idle_add(lambda: invoke("Flamingo Overview") and False)
            # the overview opening ("1") or closing ("0"): the shell's desktop
            # icons fade with it, its wallpaper holds still under it
            # ("2": on a monitor without the bar: away)
            say({"kov": shell["kov"], "away": params.unpack()[0] == "2"})
        elif method == "DockMove":
            # a pinned item of the dash dragged (Dash.qml): {"k": item, "to": its new place}
            try:
                c = json.loads(params.unpack()[0])
                if isinstance(c, dict) and isinstance(c.get("k"), int) and isinstance(c.get("to"), int):
                    say({"dockmove": {"k": c["k"], "to": c["to"]}})
            except ValueError:
                pass
        elif method == "DockMenu":
            # a row of a dash item's menu (Dash.qml): {"k": item, "j": row},
            # the shell's to do (logic/litewin.luau, logic/apps.luau)
            try:
                c = json.loads(params.unpack()[0])
                if isinstance(c, dict) and isinstance(c.get("k"), int) and isinstance(c.get("j"), int):
                    say({"dockmenu": {"k": c["k"], "j": c["j"]}})
            except ValueError:
                pass
        elif method == "Apps":
            inv.return_value(GLib.Variant("(s)", (shell["apps"],)))
            return
        elif method == "AppLaunch":
            say({"launch": params.unpack()[0]})
        elif method == "SearchText":
            say({"type": params.unpack()[0]})
        elif method == "BarClick":
            say({"barclick": params.unpack()[0]})
        elif method == "FolderEdit":
            # the app grid's folders edited in KWin's overview: the shell does it
            # (logic/apps.luau bus.apps.edit); a folder it made to be named is
            # told back (`open K`) for FolderOpen
            try:
                c = json.loads(params.unpack()[0])
                if isinstance(c, dict):
                    shell["open"] = ""
                    say({"edit": c})
            except ValueError:
                pass
        elif method == "PipPlace":
            try:
                g = json.loads(params.unpack()[0])
                if isinstance(g, dict) and all(isinstance(g.get(k), (int, float)) for k in ("x", "y", "width", "height")):
                    os.makedirs(os.path.dirname(PIP), exist_ok=True)
                    tmp = PIP + ".tmp"
                    with open(tmp, "w") as f:
                        json.dump({k: g[k] for k in ("x", "y", "width", "height", "screen", "ax", "ay", "aw", "ah") if k in g}, f)
                    os.replace(tmp, PIP)
            except (ValueError, OSError):
                pass
        elif method == "PipGet":
            try:
                with open(PIP) as f:
                    v = f.read().strip() or "{}"
            except OSError:
                v = "{}"
            inv.return_value(GLib.Variant("(s)", (v,)))
            return
        elif method == "FolderOpen":
            v, shell["open"] = shell["open"], ""
            inv.return_value(GLib.Variant("(s)", (v,)))
            return
        elif method == "Key":
            # as keys.conf's bindings reach mainline: an event said to the
            # shell, which its scene (the OSD) and its logic (the volume, the
            # brightness, the player) both hear; one the logic emitted itself
            # it would not hear
            ev = params.unpack()[0]
            # (tiling_toggle: Super+T, kwin/scripts/flamingo-wm)
            if ev in KEY_NAMES or ev == "tiling_toggle":
                env = dict(os.environ, PLEAMAR_SOCKETS=os.path.join(RUN, "pleamar"))
                subprocess.Popen(["pleamar", "--say", "wm", "emit " + ev], env=env,
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        inv.return_value(None)

    bus.register_object(PATH, node.interfaces[0], called, None, None)
    loop = GLib.MainLoop()
    names = {"bus": BUS, "path": PATH, "iface": IFACE}
    names["keys"] = KEYS_JS % names + MON_JS
    names["band"] = "null"              # the taskbar's band, once the shell says it (`band`)

    # Super alone and the keyboard's own keys, for Flamingo Plasma (KWin has
    # its overview). KWin 6's global shortcuts (kglobalacceld, in KWin) take
    # a modifier on its own as a key (Meta is Qt::Key_Meta there). Plasma's
    # handlers had these keys: its launcher Meta (with Alt+F1), plasma-pa and
    # the media controls (in its shell, which is off here), powerdevil the
    # brightness. Each key is taken from whatever action holds it and given to
    # Flamingo's, unless the user has given Flamingo's other keys; the actions
    # taken from are kept in ~/.config/flamingo/plasma-keys.json, and
    # Uninstall gives them their defaults back (installer/lite.go).
    OURS = [("FlamingoLiteSuper", "Flamingo: Activities and the start menu", 0x01000022)] + \
        [("FlamingoKey_" + e, "Flamingo: " + label, code) for e, label, _, code in KEYS] + \
        [("FlamingoMon_" + d, "Flamingo: " + label, code) for d, label, _, _, code in MONS]
    TAKEN = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "flamingo", "plasma-keys.json")
    ADDED = os.path.join(os.path.dirname(TAKEN), "plasma-keys-added.json")

    def accel(method, args, sig):
        return bus.call_sync("org.kde.kglobalaccel", "/kglobalaccel", "org.kde.KGlobalAccel", method,
                             GLib.Variant(sig, args), None, Gio.DBusCallFlags.NONE, 3000, None)

    def take_keys():
        try:
            taken = json.load(open(TAKEN))
        except (OSError, ValueError):
            taken = []
        for name, label, code in OURS:
            mine = ["kwin", name, "KWin", label]
            try:
                who = list(accel("action", (code,), "(i)").unpack()[0])
                if len(who) >= 2 and not (who[0] == "kwin" and who[1] == name):
                    keys = list(accel("shortcut", (who,), "(as)").unpack()[0])
                    accel("setForeignShortcut", (who, [k for k in keys if k != code]), "(asai)")
                    if who[:2] not in [t[:2] for t in taken]:
                        taken.append(who)
                if not [k for k in accel("shortcut", (mine,), "(as)").unpack()[0] if k]:
                    accel("setForeignShortcut", (mine, [code]), "(asai)")
            except GLib.Error as e:
                print("lite-windows: the key for", name, "could not be given to Flamingo:", e.message, file=sys.stderr)
        # (the events' further keys, MORE_KEYS: each taken from whatever holds
        # it and added to Flamingo's action, once)
        try:
            added = json.load(open(ADDED))
        except (OSError, ValueError):
            added = []
        for ev, codes in MORE_KEYS.items():
            name = "FlamingoKey_" + ev
            label = next(("Flamingo: " + l for e, l, _, _ in KEYS if e == ev), name)
            mine = ["kwin", name, "KWin", label]
            for code in codes:
                tag = "%s:%d" % (name, code)
                try:
                    who = list(accel("action", (code,), "(i)").unpack()[0])
                    if len(who) >= 2 and not (who[0] == "kwin" and who[1] == name):
                        keys = list(accel("shortcut", (who,), "(as)").unpack()[0])
                        accel("setForeignShortcut", (who, [k for k in keys if k != code]), "(asai)")
                        if who[:2] not in [t[:2] for t in taken]:
                            taken.append(who)
                    have = [k for k in accel("shortcut", (mine,), "(as)").unpack()[0] if k]
                    if code not in have:
                        accel("setForeignShortcut", (mine, have + [code]), "(asai)")
                    if tag not in added:
                        added.append(tag)
                except GLib.Error as e:
                    print("lite-windows: a key for", name, "could not be given to Flamingo:", e.message, file=sys.stderr)
        try:
            os.makedirs(os.path.dirname(TAKEN), exist_ok=True)
            with open(TAKEN, "w") as f:
                json.dump(taken, f, indent=1)
            with open(ADDED, "w") as f:
                json.dump(added, f, indent=1)
        except OSError:
            pass

    def load_previews():
        # (a copy in a new folder each time: KWin keeps every QML file it has
        # read, docs/plasma.md, and Qt keeps each folder's listing as it was
        # when it first looked: a new file in a folder it had seen was
        # refused, "File name case mismatch", and the previews were gone after
        # the shell's first restart: 2026-12-14)
        src = os.path.join(os.path.dirname(HERE), "kwin", "previews", "main.qml")
        base = os.path.join(RUN, "flamingo-previews")
        d = os.path.join(base, "%d-%d" % (int(time.time() * 1000), os.getpid()))
        dst = os.path.join(d, "main.qml")
        try:
            for old in glob.glob(os.path.join(base, "*")) + glob.glob(os.path.join(RUN, "flamingo-previews-*.qml")):
                shutil.rmtree(old, ignore_errors=True) if os.path.isdir(old) else os.remove(old)
            os.makedirs(d)
            shutil.copyfile(src, dst)
        except OSError:
            return
        unload(PREVIEWS)
        try:
            sid = kwin("/Scripting", "org.kde.kwin.Scripting", "loadDeclarativeScript", (dst, PREVIEWS), "(ss)").unpack()[0]
            if sid >= 0:
                run_script(sid)
        except GLib.Error as e:
            print("lite-windows: KWin would not load the previews:", e.message, file=sys.stderr)

    def acquired(*_):
        # (this helper's scripts from now on: an old one ending later, the
        # shell started again, must not unload them, OWNER)
        try:
            with open(OWNER, "w") as f:
                f.write(str(os.getpid()))
        except OSError:
            pass
        try:
            load(SCRIPT, WATCH_JS % names, True)
        except GLib.Error as e:
            print("lite-windows: KWin would not load the script:", e.message, file=sys.stderr)
        load_previews()
        if overview_loaded():
            take_keys()

    Gio.bus_own_name_on_connection(bus, BUS, Gio.BusNameOwnerFlags.REPLACE | Gio.BusNameOwnerFlags.ALLOW_REPLACEMENT,
                                   acquired, lambda *_: loop.quit())

    # The screen locking: the overview closed. It is a full-screen effect of
    # KWin's, drawn over everything, the lock screen too, which kept the
    # pointer and the keys: the overview was all that could be seen and
    # nothing in it could be pressed (2026-12-13). KWin's own overview
    # closes when the screen locks; a QML effect is not told, so the bridge
    # tells it (its toggle, which closes it while it is open).
    def locked(_c, _s, _p, _i, _sig, params):
        # (said twice, on /ScreenSaver and /org/freedesktop/ScreenSaver:
        # acted on once, as it changes, or the toggle would open it again)
        on = bool(params.unpack()[0])
        was = shell.get("locked", False)
        shell["locked"] = on
        if on and not was and shell.get("kov"):
            invoke("Flamingo Overview")

    bus.signal_subscribe(None, "org.freedesktop.ScreenSaver", "ActiveChanged", None, None,
                         Gio.DBusSignalFlags.NONE, locked)

    # KWin's Night Light, on or off, now and whenever it changes (here, or in
    # System Settings › Display & Monitor › Night Light): Quick Settings' toggle
    NIGHT = ("/org/kde/KWin/NightLight", "org.kde.KWin.NightLight")

    def night(*_):
        try:
            on = kwin(NIGHT[0], "org.freedesktop.DBus.Properties", "Get", (NIGHT[1], "enabled"), "(ss)").unpack()[0]
        except GLib.Error:
            return
        if shell.get("night") != bool(on):
            shell["night"] = bool(on)
            say({"night": bool(on)})
    bus.signal_subscribe("org.kde.KWin", "org.freedesktop.DBus.Properties", "PropertiesChanged", NIGHT[0], NIGHT[1],
                         Gio.DBusSignalFlags.NONE, night)

    def word(v):
        # (a colour as #rrggbb too: Flamingo Glass's outline)
        if re.fullmatch(r"#[0-9a-fA-F]{6}", v):
            return True
        # (and commas: a list, Flamingo Glass's SquareWindows)
        return v != "" and v.replace("-", "").replace("_", "").replace(".", "").replace(",", "").isalnum()

    pending = {"reconf": 0, "effects": set()}
    # kwinrc's effect groups the shell writes, and the effect that reads each:
    # KWin's reconfigure does not tell a loaded effect its settings changed
    # (an effect's own reconfigure is reconfigureEffect), so the overview's
    # hot corner and hot edge stayed as they were at login
    EFFECT_OF = {"Effect-flamingo-overview": "flamingo-overview", "Effect-flamingo-windows": "flamingo-windows",
                 "Effect-flamingo_glass": "flamingo_glass", "Effect-wobblywindows": "wobblywindows"}

    def reconfigure():
        pending["reconf"] = 0
        # (the effects first: KWin's reconfigure has the tiling script lay
        # the windows out at once, and flamingo-windows must already know
        # that Tiling is on to ease them into place)
        for name in sorted(pending["effects"]):
            try:
                kwin("/Effects", "org.kde.kwin.Effects", "reconfigureEffect", (name,), "(s)")
            except GLib.Error as e:
                print("lite-windows: " + name + ":", e.message, file=sys.stderr)
        pending["effects"].clear()
        try:
            kwin("/KWin", "org.kde.KWin", "reconfigure")
        except GLib.Error as e:
            print("lite-windows:", e.message, file=sys.stderr)
        return False

    def handle(line):
        if line.startswith("state "):
            shell["json"] = qt_icons(line[6:].strip())
            return
        if line.startswith("apps "):
            shell["apps"] = qt_icons(line[5:].strip())
            return
        if line.startswith("sharelist "):
            shell["share"] = line[10:].strip()
            return
        if line.strip() == "share up":
            if share["timer"]:
                GLib.source_remove(share["timer"])
                share["timer"] = 0
            return
        if line.startswith("share "):
            share_answer(line[6:].strip())
            return
        if line.startswith("results "):
            shell["results"] = qt_icons(line[8:].strip())
            return
        f = line.split()
        if len(f) == 2 and f[0] == "open" and f[1].isdigit():
            shell["open"] = f[1]
            return
        if len(f) == 2 and f[0] in ("activate", "minimize", "close") and f[1].replace("-", "").replace("{", "").replace("}", "").isalnum():
            try:
                load("flamingo-lite-act", ACT_JS % {"id": f[1], "what": f[0]}, False)
            except GLib.Error as e:
                print("lite-windows:", e.message, file=sys.stderr)
        elif f == ["overview"] or f == ["appgrid"]:
            # the effect's own shortcuts, through KDE's global shortcuts
            name = "Flamingo Overview" if f == ["overview"] else "Flamingo App Grid"
            try:
                bus.call_sync("org.kde.kglobalaccel", "/component/kwin", "org.kde.kglobalaccel.Component", "invokeShortcut",
                              GLib.Variant("(s)", (name,)), None, Gio.DBusCallFlags.NONE, 2000, None)
            except GLib.Error as e:
                print("lite-windows: the overview's shortcut:", e.message, file=sys.stderr)
        elif len(f) == 6 and f[0] == "band" and all(v.isdigit() for v in f[1:]):
            # where the taskbar is (logic/litewin.luau): the window watcher
            # loaded again with it, to say which windows touch it (its
            # Intellihide); top, thickness, length % (0: the whole edge),
            # anchor, on
            top, t, ln, anc, on = (int(v) for v in f[1:])
            band = json.dumps({"top": top == 1, "t": t, "len": ln, "anc": anc, "on": on == 1})
            if band != names["band"]:
                names["band"] = band
                try:
                    load(SCRIPT, WATCH_JS % names, True)
                except GLib.Error as e:
                    print("lite-windows: the window watcher:", e.message, file=sys.stderr)
        elif f and f[0] == "previews":
            # (the whole line after the word: the shell's JSON)
            pv["seq"] += 1
            pv["json"] = line.split(None, 1)[1] if len(f) > 1 else '{"show":false}'
            pv_answer()
        elif f == ["freeze"] or (len(f) == 3 and f[0] == "thaw" and f[1].isdigit() and f[2].isdigit()):
            # the screen transition (Flamingo Transition, KWin's effect from
            # kwin/native/flamingo-transition): a picture of the screen held
            # over a change, then faded into it (logic/transition.luau,
            # logic/litemain.luau). Without the effect, nothing.
            try:
                if f[0] == "freeze":
                    kwin("/org/flamingo/Transition", "org.flamingo.Transition", "Freeze")
                else:
                    kwin("/org/flamingo/Transition", "org.flamingo.Transition", "Release", (int(f[1]), int(f[2])), "(ii)")
            except GLib.Error:
                pass
        elif f == ["cube"]:
            # an empty spot of the desktop or the panel dragged (Desktop Cube)
            invoke("Flamingo Turn Cube")
        elif f == ["showdesktop"]:
            # the taskbar's Show Desktop button: Flamingo's (kwin/scripts/
            # flamingo-wm: the windows minimized, and the next press brings
            # them back). KWin's own hid the shell's wallpaper too
            invoke("FlamingoShowDesktop")
        elif len(f) == 2 and f[0] == "desk" and f[1].isdigit():
            # the wheel over the shell's bar or dock (logic/litewin.luau): a
            # workspace, counted from 1; the overview effect slides to it
            try:
                # (of the monitor the pointer is on, the bar's, where each has its own)
                kwin("/KWin", "org.kde.KWin", "setCurrentDesktop", (int(f[1]),), "(i)")
            except GLib.Error as e:
                print("lite-windows: the workspace:", e.message, file=sys.stderr)
        elif len(f) == 2 and f[0] == "nightlight" and f[1] in ("on", "off"):
            # Night Light (logic/litewin.luau): KWin's own, turned on or off.
            # Nothing else of it is written: its switching times and its
            # temperatures are System Settings' (--notify: what KWin's night
            # light listens for)
            tool = next((t for t in ("kwriteconfig6", "kwriteconfig5") if shutil.which(t)), None)
            if tool:
                subprocess.run([tool, "--notify", "--file", "kwinrc", "--group", "NightColor", "--key", "Active",
                                "true" if f[1] == "on" else "false"],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10)
        elif len(f) == 3 and f[0] == "minimize" and re.fullmatch(r"-?\d+(,-?\d+){5}", f[1]) \
                and re.fullmatch(r"-|[\w.,;-]+", f[2]):
            # where the taskbar's or dock's items are (logic/litewin.luau, from
            # the scene): for kwin/effects/flamingo-windows' minimize, which
            # reads them as its settings; only that effect is told
            tool = next((t for t in ("kwriteconfig6", "kwriteconfig5") if shutil.which(t)), None)
            if tool:
                for key, value in (("Icons", f[1]), ("Apps", "" if f[2] == "-" else f[2])):
                    subprocess.run([tool, "--file", "kwinrc", "--group", "Effect-flamingo-windows", "--key", key, value],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10)
                try:
                    kwin("/Effects", "org.kde.kwin.Effects", "reconfigureEffect", ("flamingo-windows",), "(s)")
                except GLib.Error as e:
                    print("lite-windows: the minimize effect:", e.message, file=sys.stderr)
        elif len(f) == 4 and f[0] == "conf" and all(word(v) for v in f[1:]):
            tool = next((t for t in ("kwriteconfig6", "kwriteconfig5") if shutil.which(t)), None)
            if tool:
                subprocess.run([tool, "--file", "kwinrc", "--group", f[1], "--key", f[2], f[3]],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10)
                if f[1:] in (["Plugins", "maximizeEnabled", "false"], ["Plugins", "wobblywindowsEnabled", "false"]):
                    # (KWin's reconfigure takes no effect out: two would
                    # animate each maximize until the next login; and Jelly
                    # Mode would stay)
                    try:
                        kwin("/Effects", "org.kde.kwin.Effects", "unloadEffect", (f[2][:-len("Enabled")],), "(s)")
                    except GLib.Error:
                        pass
                if f[1:] == ["Plugins", "wobblywindowsEnabled", "true"]:
                    # (nor does it bring one in)
                    try:
                        kwin("/Effects", "org.kde.kwin.Effects", "loadEffect", ("wobblywindows",), "(s)")
                    except GLib.Error as e:
                        print("lite-windows: wobblywindows:", e.message, file=sys.stderr)
                if f[1] in EFFECT_OF:
                    pending["effects"].add(EFFECT_OF[f[1]])
                # (once for a burst of keys)
                if not pending["reconf"]:
                    pending["reconf"] = GLib.timeout_add(40, reconfigure)

    # the shell's lines, every one that has arrived (several come at once:
    # a line at a time through Python's own buffer would leave the rest
    # waiting for the next to come)
    fd = sys.stdin.fileno()
    os.set_blocking(fd, False)
    waiting = {"data": b""}

    def command(src, cond):
        try:
            chunk = os.read(fd, 65536)
        except BlockingIOError:
            return True
        except OSError:
            chunk = b""
        if not chunk:
            loop.quit()
            return False
        waiting["data"] += chunk
        while b"\n" in waiting["data"]:
            line, waiting["data"] = waiting["data"].split(b"\n", 1)
            try:
                handle(line.decode("utf-8", "replace"))
            except Exception as e:                 # one bad line never ends the bridge
                print("lite-windows:", e, file=sys.stderr)
        return True

    def overview_loaded():
        try:
            return bool(kwin("/Effects", "org.kde.kwin.Effects", "isEffectLoaded", ("flamingo-overview",), "(s)").unpack()[0])
        except GLib.Error:
            return False

    def slide_loaded():
        try:
            return bool(kwin("/Effects", "org.kde.kwin.Effects", "isEffectLoaded", ("slide",), "(s)").unpack()[0])
        except GLib.Error:
            return True

    GLib.io_add_watch(fd, GLib.IO_IN | GLib.IO_HUP, command)
    ov = overview_loaded()
    say({"backend": "kwin", "overview": ov})
    # (whether the overview effect slides the workspaces: told again by it at
    # each change; known here from the start)
    say({"kslide": ov and not slide_loaded()})
    night()
    try:
        loop.run()
    finally:
        # (only if they are still this helper's: when the shell is started
        # again the new helper loads its own under the same names, often
        # before this one has ended, and unloading them then left the
        # taskbar blind to every window opened after, 2026-12-14)
        try:
            mine = open(OWNER).read().strip() == str(os.getpid())
        except OSError:
            mine = True
        if mine:
            try:
                kwin("/Scripting", "org.kde.kwin.Scripting", "unloadScript", (SCRIPT,), "(s)")
                kwin("/Scripting", "org.kde.kwin.Scripting", "unloadScript", (PREVIEWS,), "(s)")
            except Exception:
                pass
    return True


def main(a):
    if a and a[0] == "resolve":
        print(json.dumps(resolve(a[1:])))
        return 0
    if len(a) == 2 and a[0] == "launch":
        did = find(a[1])
        if not did:
            return "no .desktop file for " + a[1]
        subprocess.Popen(["gio", "launch", entries()[did][0]], start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return 0
    if not a or a[0] == "watch":
        ok = False
        try:
            ok = watch_kwin()
        except Exception as e:                     # no gi, no bus: no KWin as far as this goes
            print("lite-windows:", e, file=sys.stderr)
        if not ok:
            say({"backend": "none"})
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
