#!/usr/bin/env python3
"""Flamingo Lite: the desktop's windows, where pleamar cannot see them itself.

pleamar's `window` service lists the windows of compositors that speak
wlr-foreign-toplevel (Hyprland, Sway, niri…); KWin does not. On KDE Plasma
this asks KWin through its own scripting: a small KWin script (written to
$XDG_RUNTIME_DIR, loaded over D-Bus, unloaded when this ends) reports the
windows to this program, which owns org.flamingo.Lite on the session bus.
The same name takes the Super key: KWin's own "Meta alone" shortcut
(kwinrc [ModifierOnlyShortcuts] Meta, set by the installer) calls Super
here, and the script binds Meta+Space to Search.

  lite-windows.py watch       a JSON line now and at each change, until stopped:
                                {"backend": "kwin" | "none"}       (first)
                                {"windows": [{"id", "app", "title", "active", "minimized"}]}
                                {"super": true}   {"search": true}
                              and takes a line at a time on its input:
                                activate ID · minimize ID · close ID
  lite-windows.py resolve APP…  what each app id or window class is, as JSON:
                              [{"app", "id", "name", "icon", "exec"}] (the .desktop
                              file found for it, its Name and its Icon as a file)
  lite-windows.py launch ID   starts that .desktop file's program (gio launch)
"""
import configparser
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
RUN = os.environ.get("XDG_RUNTIME_DIR") or "/tmp"
BUS, PATH, IFACE = "org.flamingo.Lite", "/Lite", "org.flamingo.Lite"
SCRIPT = "flamingo-lite-windows"

WATCH_JS = r"""
// Flamingo Lite (tools/lite-windows.py): the windows, told as they change.
// Plasma 6 names first, Plasma 5's where they differ.
function all() { return workspace.windowList ? workspace.windowList() : workspace.clientList(); }
function active() { return workspace.activeWindow !== undefined ? workspace.activeWindow : workspace.activeClient; }
function send() {
    var out = [], l = all(), a = active();
    for (var i = 0; i < l.length; i++) {
        var w = l[i];
        if (!w.normalWindow || w.skipTaskbar) continue;
        out.push({ id: String(w.internalId), app: String(w.desktopFileName || w.resourceClass || ""),
                   title: String(w.caption || ""), active: w === a, minimized: !!w.minimized });
    }
    callDBus("%(bus)s", "%(path)s", "%(iface)s", "Windows", JSON.stringify(out));
}
function hook(w) {
    if (w.captionChanged) w.captionChanged.connect(send);
    if (w.minimizedChanged) w.minimizedChanged.connect(send);
}
(workspace.windowAdded || workspace.clientAdded).connect(function (w) { hook(w); send(); });
(workspace.windowRemoved || workspace.clientRemoved).connect(send);
(workspace.windowActivated || workspace.clientActivated).connect(send);
all().forEach(hook);
registerShortcut("FlamingoLiteSearch", "Flamingo: Search", "Meta+Space", function () {
    callDBus("%(bus)s", "%(path)s", "%(iface)s", "Search");
});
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


def entries():
    """Every .desktop file once: {id: (path, name, icon, wmclass, exec)}."""
    global _entries
    if _entries is not None:
        return _entries
    _entries = {}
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


def find(app):
    """The .desktop id for an app id or a window class, or None."""
    es = entries()
    a = app[:-8] if app.endswith(".desktop") else app
    if a in es:
        return a
    low = a.lower()
    for did, (_, name, _, wmclass, ex) in es.items():
        if did.lower() == low or wmclass.lower() == low:
            return did
    for did, (_, name, _, wmclass, ex) in es.items():
        last = did.rsplit(".", 1)[-1].lower()
        first = os.path.basename(ex.split(" ")[0]).lower() if ex else ""
        if low and (last == low or first == low or name.lower() == low):
            return did
    return None


def resolve(apps):
    out, names = [], []
    for app in apps:
        did = find(app)
        if did:
            _, name, icon, _, ex = entries()[did]
        else:
            name, icon, ex = app, app, ""
        out.append({"app": app, "id": did or "", "name": name, "icon": "", "exec": ex})
        names.append(icon or "application-x-executable")
    try:
        r = subprocess.run([sys.executable, os.path.join(HERE, "icon-path.py"), "64"] + names,
                           capture_output=True, text=True, timeout=20)
        for o, line in zip(out, (r.stdout + "\n" * len(out)).split("\n")):
            o["icon"] = line.strip()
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

    def load(name, text, keep):
        path = os.path.join(RUN, name + ".js")
        with open(path, "w") as f:
            f.write(text)
        try:
            kwin("/Scripting", "org.kde.kwin.Scripting", "unloadScript", (name,), "(s)")
        except GLib.Error:
            pass
        sid = kwin("/Scripting", "org.kde.kwin.Scripting", "loadScript", (path, name), "(ss)").unpack()[0]
        # Plasma 6: /Scripting/ScriptN; Plasma 5: /N
        for obj in ("/Scripting/Script%d" % sid, "/%d" % sid):
            try:
                kwin(obj, "org.kde.kwin.Script", "run")
                break
            except GLib.Error:
                continue
        if not keep:
            try:
                kwin("/Scripting", "org.kde.kwin.Scripting", "unloadScript", (name,), "(s)")
            except GLib.Error:
                pass

    node = Gio.DBusNodeInfo.new_for_xml(
        "<node><interface name='%s'>"
        "<method name='Windows'><arg type='s' direction='in'/></method>"
        "<method name='Super'/><method name='Search'/>"
        "</interface></node>" % IFACE)

    def called(conn, sender, path, iface, method, params, inv):
        if method == "Windows":
            try:
                say({"windows": json.loads(params.unpack()[0])})
            except ValueError:
                pass
        elif method == "Super":
            say({"super": True})
        elif method == "Search":
            say({"search": True})
        inv.return_value(None)

    bus.register_object(PATH, node.interfaces[0], called, None, None)
    loop = GLib.MainLoop()
    names = {"bus": BUS, "path": PATH, "iface": IFACE}

    def acquired(*_):
        try:
            load(SCRIPT, WATCH_JS % names, True)
        except GLib.Error as e:
            print("lite-windows: KWin would not load the script:", e.message, file=sys.stderr)

    Gio.bus_own_name_on_connection(bus, BUS, Gio.BusNameOwnerFlags.REPLACE | Gio.BusNameOwnerFlags.ALLOW_REPLACEMENT,
                                   acquired, lambda *_: loop.quit())

    def command(src, cond):
        line = sys.stdin.readline()
        if not line:
            loop.quit()
            return False
        f = line.split()
        if len(f) == 2 and f[0] in ("activate", "minimize", "close") and f[1].replace("-", "").replace("{", "").replace("}", "").isalnum():
            try:
                load("flamingo-lite-act", ACT_JS % {"id": f[1], "what": f[0]}, False)
            except GLib.Error as e:
                print("lite-windows:", e.message, file=sys.stderr)
        return True

    GLib.io_add_watch(sys.stdin.fileno(), GLib.IO_IN | GLib.IO_HUP, command)
    say({"backend": "kwin"})
    try:
        loop.run()
    finally:
        try:
            kwin("/Scripting", "org.kde.kwin.Scripting", "unloadScript", (SCRIPT,), "(s)")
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
