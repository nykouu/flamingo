#!/usr/bin/env python3
"""Flamingo: open Flamingo Settings, on a page if asked (the app menu's
Flamingo Settings and Update Flamingo entries, tools/desktop-entries.py).

A Settings already open is brought forward and turned to the page (through
say-settings.py, and the shell's st.raise under pleamar-wm, a KWin script
on Plasma); otherwise one is started on it
(FLAMINGO_SETTINGS_PANEL / FLAMINGO_SETTINGS_SUB, settings.luau).

  python3 open-settings.py               Settings as it opens
  python3 open-settings.py update        System › System Update
  python3 open-settings.py N             panel N (settings/frame.plm pg.*)
  python3 open-settings.py pair ADDRESS  Bluetooth, setting up that device
                                         (Quick Settings' menu: its pairing
                                         dialog is Settings')
  python3 open-settings.py FILE…         WireGuard configurations opened (a file
                                         manager's double-click: the menu entry
                                         is the app for them, tools/
                                         desktop-entries.py): Network, added to
                                         its VPNs. One that is not certainly one
                                         is opened as the text it is.
"""
import importlib.util
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
SCENE = os.path.join(os.path.dirname(HERE), "settings.plm")
# the pages (settings/frame.plm pg.*) and the sub-page to open on them
PAGES = {"update": ("9", "update", "emit sy.open_update")}


def say_wm(cmd):
    try:
        r = subprocess.run(["pleamar", "--say", "wm", cmd], capture_output=True, text=True, timeout=5)
        return r.stdout.strip() if r.returncode == 0 else None
    except Exception:
        return None


def raise_settings():
    """The window manager's slot of Settings' window, brought forward."""
    for i in range(16):
        app = say_wm("get win.%d.app" % i)
        if app is None:
            return False                     # no Flamingo session to ask
        if "org.flamingo.Settings" in app and "true" in (say_wm("get win.%d.open" % i) or ""):
            say_wm("fact st.raise %d" % i)
            return True
    return False


RAISE_JS = r"""
(function () {
    var l = workspace.windowList ? workspace.windowList() : workspace.clientList();
    for (var i = 0; i < l.length; i++) {
        var w = l[i];
        var id = String(w.resourceClass || "").toLowerCase(), df = String(w.desktopFileName || "").toLowerCase();
        if (id !== "org.flamingo.settings" && df !== "org.flamingo.settings") continue;
        if (w.desktops !== undefined && workspace.currentDesktop !== undefined && !w.onAllDesktops) w.desktops = [workspace.currentDesktop];
        w.minimized = false;
        if (workspace.activeWindow !== undefined) workspace.activeWindow = w; else workspace.activeClient = w;
        break;
    }
})();
"""


def raise_kwin():
    """On Plasma (Flamingo Plasma): Settings' window brought to this
    workspace and forward, by a KWin script, as tools/lite-windows.py
    activates a window."""
    try:
        import gi
        gi.require_version("Gio", "2.0")
        from gi.repository import Gio, GLib
        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)

        def kwin(path, iface, method, args=None, sig=None):
            return bus.call_sync("org.kde.KWin", path, iface, method, GLib.Variant(sig, args) if sig else None,
                                 None, Gio.DBusCallFlags.NONE, 5000, None)
        name = "flamingo-raise-settings"
        path = os.path.join(os.environ.get("XDG_RUNTIME_DIR") or "/tmp", name + ".js")
        with open(path, "w") as f:
            f.write(RAISE_JS)
        try:
            kwin("/Scripting", "org.kde.kwin.Scripting", "unloadScript", (name,), "(s)")
        except GLib.Error:
            pass
        sid = kwin("/Scripting", "org.kde.kwin.Scripting", "loadScript", (path, name), "(ss)").unpack()[0]
        # (Scripting.start runs it: /Scripting/ScriptN can be another script's,
        # KWin numbering a new one by how many it holds; tools/lite-windows.py)
        try:
            kwin("/Scripting", "org.kde.kwin.Scripting", "start")
        except GLib.Error:
            for obj in ("/Scripting/Script%d" % sid, "/%d" % sid):
                try:
                    kwin(obj, "org.kde.kwin.Script", "run")
                    break
                except GLib.Error:
                    continue
        kwin("/Scripting", "org.kde.kwin.Scripting", "unloadScript", (name,), "(s)")
        return True
    except Exception:
        return False


def open_as_text(files):
    """The desktop took them for WireGuard's, and they are not: to the app
    for text files, as if Settings had not been asked"""
    try:
        from gi.repository import Gio
        app = Gio.AppInfo.get_default_for_type("text/plain", False)
        if app and app.launch([Gio.File.new_for_path(f) for f in files], None):
            return 0
    except Exception as e:
        print("open-settings:", e, file=sys.stderr)
    return 1


def main(a):
    page, sub, emit = PAGES.get(a[0] if a else "", (None, None, None))
    told = []
    pair = vpn = None
    if a and a[0].startswith("/"):
        spec = importlib.util.spec_from_file_location("vpn_import", os.path.join(HERE, "vpn-import.py"))
        vi = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(vi)
        files = [f for f in a if vi.is_wireguard(f)]
        rest = [f for f in a if f not in files]
        if rest:
            r = open_as_text(rest)
            if not files:
                return r
        # (one line, whatever the names have in them)
        vpn = json.dumps(files)
        page, sub = "10", ""
        told = ["fact st.page 10", "fact st.sub false", "text nw.vpn_files " + vpn, "emit nw.vpn_open"]
    elif len(a) >= 2 and a[0] == "pair" and re.fullmatch(r"[0-9A-Fa-f]{2}(:[0-9A-Fa-f]{2}){5}", a[1]):
        page, sub, pair = "1", "", a[1]
        told = ["fact st.page 1", "fact st.sub false", "text bt.pair_addr " + pair, "emit bt.pair_go"]
    elif a and a[0].isdigit():               # a panel by its number (Flamingo Lite's logic)
        page, sub = a[0], ""
        told = ["fact st.page " + page, "fact st.sub false"]
    elif page is not None:
        told = ["fact st.page " + page, "fact st.sub false", emit]
    running = subprocess.run([sys.executable, os.path.join(HERE, "say-settings.py")] + (told or ["get st.page"]),
                             capture_output=True, timeout=10).returncode == 0
    if running:
        # (pleamar-wm's slot, else KWin's window)
        raise_settings() or raise_kwin()
        return 0
    env = dict(os.environ)
    if page is not None:
        env["FLAMINGO_SETTINGS_PANEL"] = page
        if sub:
            env["FLAMINGO_SETTINGS_SUB"] = sub
    if pair:
        env["FLAMINGO_BT_PAIR"] = pair
    if vpn:
        env["FLAMINGO_VPN_FILES"] = vpn
    os.execvpe("pleamar", ["pleamar", "--scene", SCENE, "--no-hud", "--answer-as", "flamingo-settings"], env)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
