#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Flamingo Plasma's screen-share prompt: a desktop portal backend
(org.freedesktop.impl.portal.ScreenCast) that asks with Flamingo's own dialog
(parts/modals/screenshare.plm, GNOME's) and leaves everything else to KDE's
portal (xdg-desktop-portal-kde), which makes the streams.

How: KDE's portal shows no dialog when it is given a choice to restore (its
restore data: src/screencast.cpp, restoredata.cpp). So the app's request is
kept until it starts, the shell is asked what to share (its bridge to KWin,
tools/lite-windows.py ShareAsk), and KDE's portal is handed that choice as
one to restore. Whenever the shell cannot ask (not running, or it does not
answer), KDE's portal gets the request as it came, and asks itself.

  share-portal.py serve     the backend (D-Bus starts it: the .service file)
  share-portal.py mend      the portal service restarted when it was started for
                            another desktop than the session's (at the shell's start)
  share-portal.py install   its .portal and .service files in the user's data
                            folder, and kde-portals.conf's ScreenCast line;
                            says "changed" when the portal was restarted for it
  share-portal.py remove    all of that taken back
"""
import json
import os
import struct
import subprocess
import sys
import time

HOME = os.path.expanduser("~")
HERE = os.path.dirname(os.path.realpath(__file__))
DATA = os.environ.get("XDG_DATA_HOME") or os.path.join(HOME, ".local", "share")
CONF = os.environ.get("XDG_CONFIG_HOME") or os.path.join(HOME, ".config")
NAME = "org.freedesktop.impl.portal.desktop.flamingo"
KDE = "org.freedesktop.impl.portal.desktop.kde"
PATH = "/org/freedesktop/portal/desktop"
CAST = "org.freedesktop.impl.portal.ScreenCast"
SESSION, REQUEST = "org.freedesktop.impl.portal.Session", "org.freedesktop.impl.portal.Request"
OK, CANCELLED, FAILED = 0, 1, 2
# All Displays stitched by tools/share-stitch.py (each monitor at one height)
# instead of KDE's own workspace stream: kept, but off for now (the owner's
# choice, 2026-12-18). True turns it back on.
STITCH = False


# ---- KDE's restore data: a QVariantMap in a QDataStream (big-endian; a
# string is its length in bytes, then UTF-16; a variant its type's number, a
# byte that says whether it is null, then the value)
T_LIST, T_STRING, T_RECT, T_USER = 9, 10, 19, 65536
WINDOWS = b"QList<WindowRestoreInfo>\0"


def q_string(s):
    b = s.encode("utf-16-be")
    return struct.pack(">I", len(b)) + b


def choice(outputs=(), windows=()):
    """What to share, as KDE's portal keeps it: outputs "XxY" (their place on
    the desktop, its own name for them), windows (app id, title)."""
    outs = struct.pack(">IbI", T_LIST, 0, len(outputs)) + b"".join(
        struct.pack(">Ib", T_STRING, 0) + q_string(o) for o in outputs)
    region = struct.pack(">Ibiiii", T_RECT, 0, 0, 0, -1, -1)          # (none)
    wins = struct.pack(">IbI", T_USER, 0, len(WINDOWS)) + WINDOWS + struct.pack(">I", len(windows)) + b"".join(
        q_string(a) + q_string(t) for a, t in windows)
    return struct.pack(">I", 3) + q_string("outputs") + outs + q_string("region") + region + q_string("windows") + wins


PRESELECT = os.path.join(os.environ.get("XDG_RUNTIME_DIR") or "/tmp", "flamingo-share-preselect.json")


def preselected():
    """The window tools/screenrec.py named for its own request: (app id,
    title), taken once (the file goes), or None (none, or too old)."""
    try:
        with open(PRESELECT) as f:
            d = json.load(f)
        os.remove(PRESELECT)
    except (OSError, ValueError):
        return None
    w = d.get("window") if isinstance(d, dict) else None
    if not (isinstance(w, list) and len(w) == 2 and all(isinstance(v, str) for v in w) and w[0]):
        return None
    if not isinstance(d.get("until"), (int, float)) or d["until"] < time.time():
        return None
    return (w[0], w[1])


class Other(Exception):
    """Restore data with more in it than this reads."""


def chosen(b):
    """(outputs, windows) of KDE's restore data; Other when it has anything else."""
    p = [0]

    def take(fmt):
        v = struct.unpack_from(fmt, b, p[0])
        p[0] += struct.calcsize(fmt)
        return v[0] if len(v) == 1 else v

    def string():
        n = take(">I")
        if n == 0xFFFFFFFF:
            return ""
        s = b[p[0]:p[0] + n]
        if len(s) != n:
            raise Other("short")
        p[0] += n
        return s.decode("utf-16-be")
    outputs, windows = [], []
    try:
        for _ in range(take(">I")):
            key, (kind, _null) = string(), take(">Ib")
            if key == "outputs" and kind == T_LIST:
                for _ in range(take(">I")):
                    if take(">Ib")[0] != T_STRING:
                        raise Other(key)
                    outputs.append(string())
            elif key == "region" and kind == T_RECT:
                x0, y0, x1, y1 = take(">iiii")
                if x1 >= x0 and y1 >= y0:
                    raise Other(key)
            elif key == "windows" and kind == T_USER:
                n = take(">I")
                if b[p[0]:p[0] + n].rstrip(b"\0") != WINDOWS.rstrip(b"\0"):
                    raise Other(key)
                p[0] += n
                windows = [(string(), string()) for _ in range(take(">I"))]
            else:
                raise Other(key)
    except (struct.error, UnicodeDecodeError) as e:
        raise Other(str(e))
    if p[0] != len(b):
        raise Other("more")
    return outputs, windows


# ---------------------------------------------------------------- the backend

XML = """<node>
<interface name='%s'>
 <method name='CreateSession'><arg type='o' name='handle' direction='in'/><arg type='o' name='session_handle' direction='in'/>
  <arg type='s' name='app_id' direction='in'/><arg type='a{sv}' name='options' direction='in'/>
  <arg type='u' name='response' direction='out'/><arg type='a{sv}' name='results' direction='out'/></method>
 <method name='SelectSources'><arg type='o' name='handle' direction='in'/><arg type='o' name='session_handle' direction='in'/>
  <arg type='s' name='app_id' direction='in'/><arg type='a{sv}' name='options' direction='in'/>
  <arg type='u' name='response' direction='out'/><arg type='a{sv}' name='results' direction='out'/></method>
 <method name='Start'><arg type='o' name='handle' direction='in'/><arg type='o' name='session_handle' direction='in'/>
  <arg type='s' name='app_id' direction='in'/><arg type='s' name='parent_window' direction='in'/><arg type='a{sv}' name='options' direction='in'/>
  <arg type='u' name='response' direction='out'/><arg type='a{sv}' name='results' direction='out'/></method>
 <property name='AvailableSourceTypes' type='u' access='read'/>
 <property name='AvailableCursorModes' type='u' access='read'/>
 <property name='version' type='u' access='read'/>
</interface>
<interface name='%s'><method name='Close'/><signal name='Closed'/><property name='version' type='u' access='read'/></interface>
<interface name='%s'><method name='Close'/></interface>
</node>""" % (CAST, SESSION, REQUEST)


def serve():
    import gi
    gi.require_version("Gio", "2.0")
    from gi.repository import Gio, GLib
    V = GLib.Variant
    FOREVER = 2 ** 31 - 1
    bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    node = Gio.DBusNodeInfo.new_for_xml(XML)
    i_cast, i_session, i_request = (node.lookup_interface(n) for n in (CAST, SESSION, REQUEST))
    loop = GLib.MainLoop()
    sessions = {}           # our sessions' handles -> {"reg", "options", "sub"}

    def say(*a):
        print("share-portal:", *a, file=sys.stderr, flush=True)

    def call(dest, path, iface, method, args, done, timeout=FOREVER):
        """done(result) or done(None, error)"""
        def got(conn, res):
            try:
                r = conn.call_finish(res)
            except GLib.Error as e:
                done(None, e)
                return
            done(r, None)
        bus.call(dest, path, iface, method, args, None, Gio.DBusCallFlags.NONE, timeout, None, got)

    def entries(v):
        """an a{sv} as {key: the value's own variant}"""
        out = {}
        for i in range(v.n_children()):
            e = v.get_child_value(i)
            out[e.get_child_value(0).get_string()] = e.get_child_value(1).get_variant()
        return out

    def kde(method, params, inv, then=None):
        """KDE's portal asked the same thing; its answer given back as it is."""
        def done(r, err):
            if err:
                say(method + ":", err.message)
                inv.return_value(V("(ua{sv})", (FAILED, {})))
            elif then:
                then(r)
            else:
                inv.return_value(r)
        call(KDE, PATH, CAST, method, params, done)

    def forget(handle, tell=False):
        s = sessions.pop(handle, None)
        if not s:
            return
        if s.get("stitch"):
            s["stitch"].force_exit()     # (the stitched All Displays: share-stitch.py)
        if s.get("audio"):
            s["audio"].send_signal(15)   # (a window's sound alone: share-audio.py puts things back)
        if tell:
            try:
                bus.emit_signal(None, handle, SESSION, "Closed", None)
            except GLib.Error:
                pass
        bus.signal_unsubscribe(s["sub"])
        bus.unregister_object(s["reg"])

    def session_called(conn, sender, path, iface, method, params, inv):
        inv.return_value(None)
        call(KDE, path, SESSION, "Close", None, lambda r, e: None, 5000)
        forget(path)

    def create(handle, app, params, inv):
        def made(r):
            if r.get_child_value(0).get_uint32() == OK:
                sessions[handle] = {
                    "options": None,
                    "reg": bus.register_object(handle, i_session, session_called, lambda *a: V("u", 2), None),
                    "sub": bus.signal_subscribe(KDE, SESSION, "Closed", handle, None, Gio.DBusSignalFlags.NONE,
                                                lambda *a: forget(handle, True))}
            inv.return_value(r)
        kde("CreateSession", params, inv, made)

    def desktop(then):
        """then({"outputs": ["XxY"…], "windows": [(app id, title)…]}), as the shell knows them, or then(None)"""
        def done(r, err):
            try:
                v = None if err else json.loads(r.unpack()[0])
                then({"outputs": v["outputs"], "windows": [tuple(w) for w in v["windows"]]} if v else None)
            except (ValueError, KeyError, TypeError):
                then(None)
        call("org.flamingo.Lite", "/Lite", "org.flamingo.Lite", "ShareList", None, done, 3000)

    def start(handle, session, app, parent, params, inv):
        opts = sessions[session]["options"] or {}
        types = opts["types"].get_uint32() if "types" in opts else 1
        persist = opts["persist_mode"].get_uint32() if "persist_mode" in opts else 0
        state = {"reg": 0, "over": False, "asking": False}

        def answer(v):
            if state["over"]:
                return
            state["over"] = True
            if state["reg"]:
                bus.unregister_object(state["reg"])
            inv.return_value(v)

        def closed(conn, sender, path, iface, method, p, request):
            # (the app, or the portal, gave up on it)
            request.return_value(None)
            if state["asking"]:
                call("org.flamingo.Lite", "/Lite", "org.flamingo.Lite", "ShareCancel", None, lambda r, e: None, 3000)
                answer(V("(ua{sv})", (CANCELLED, {})))
            else:
                call(KDE, handle, REQUEST, "Close", None, lambda r, e: None, 5000)
        try:
            state["reg"] = bus.register_object(handle, i_request, closed, None, None)
        except GLib.Error:
            pass

        def window_sound(pid, res):
            """A window shared: the app taking it hears that window's program
            alone (Discord records every program: tools/share-audio.py)."""
            nodes = [str(n) for n, _ in (res["streams"].unpack() if "streams" in res else [])]
            if not pid or not nodes or session not in sessions:
                return
            try:
                launcher = Gio.SubprocessLauncher.new(Gio.SubprocessFlags.NONE)
                launcher.set_stderr_file_path(os.path.join(os.environ.get("XDG_RUNTIME_DIR") or "/tmp", "flamingo-share-audio.log"))
                sessions[session]["audio"] = launcher.spawnv([sys.executable, os.path.join(HERE, "share-audio.py"), str(pid)] + nodes)
            except GLib.Error as e:
                say("share-audio:", e.message)

        def go(options, remember=True, pid=0):
            """KDE's portal: the sources (with a choice to restore, or not), then the start."""
            def started(r, err):
                if err:
                    say("Start:", err.message)
                    answer(V("(ua{sv})", (FAILED, {})))
                    return
                res = entries(r.get_child_value(1))
                if not remember and r.get_child_value(0).get_uint32() == OK:
                    res.pop("restore_data", None)
                    res["persist_mode"] = V("u", 0)
                if r.get_child_value(0).get_uint32() == OK:
                    window_sound(pid, res)
                answer(V("(ua{sv})", (r.get_child_value(0).get_uint32(), res)))

            def selected(r, err):
                if err or r.get_child_value(0).get_uint32() != OK:
                    say("SelectSources:", err.message if err else "refused")
                    answer(V("(ua{sv})", (FAILED, {})))
                    return
                call(KDE, PATH, CAST, "Start", params, started)
            call(KDE, PATH, CAST, "SelectSources", V("(oosa{sv})", (handle, session, app, options)), selected, 10000)

        def stitched(remember):
            """All Displays: KDE's portal streams each monitor (not its
            workspace stream, laid out in logical pixels: steps and bands
            where the monitors' scales or heights differ), and
            tools/share-stitch.py puts them side by side at one height, the
            app given that one source. Kept as the Workspace choice, so asked
            again it is done the same way."""
            keep = V("(suv)", ("KDE", 1, V("ay", choice(["Workspace"]))))

            def as_kde():
                go(dict(opts, restore_data=keep, persist_mode=V("u", persist if remember else 0)), remember)

            def got(d):
                outs = [o for o in (d or {}).get("outputs", []) if o != "Workspace"]
                if not STITCH or len(outs) < 2:
                    as_kde()            # (one monitor: KDE's own is the same)
                    return
                o2 = dict(opts, restore_data=V("(suv)", ("KDE", 1, V("ay", choice(outs)))), persist_mode=V("u", 0), multiple=V("b", True))

                def started(r, err):
                    if err or r.get_child_value(0).get_uint32() != OK:
                        say("Start (each monitor):", err.message if err else "refused")
                        answer(V("(ua{sv})", (FAILED, {})))
                        return
                    res = entries(r.get_child_value(1))
                    streams = res["streams"].unpack() if "streams" in res else []
                    if len(streams) < 2:
                        say("each monitor: %d streams" % len(streams))
                        answer(r)
                        return
                    # (each one's place across the desktop and its size in pixels, as KDE's portal says them)
                    args = ["%d:%d:%d:%d" % ((n, (p.get("position") or (0, 0))[0]) + tuple(p.get("size") or (0, 0))) for n, p in streams]
                    try:
                        # (what it says goes to $XDG_RUNTIME_DIR/flamingo-share-stitch.log)
                        launcher = Gio.SubprocessLauncher.new(Gio.SubprocessFlags.STDIN_PIPE | Gio.SubprocessFlags.STDOUT_PIPE)
                        launcher.set_stderr_file_path(os.path.join(os.environ.get("XDG_RUNTIME_DIR") or "/tmp", "flamingo-share-stitch.log"))
                        proc = launcher.spawnv([sys.executable, os.path.join(HERE, "share-stitch.py")] + args)
                    except GLib.Error as e:
                        say("share-stitch:", e.message)
                        answer(r)
                        return
                    if session in sessions:
                        sessions[session]["stitch"] = proc
                    lines = Gio.DataInputStream.new(proc.get_stdout_pipe())

                    def line(src, res2):
                        try:
                            text = (src.read_line_finish_utf8(res2)[0] or "").split()
                        except GLib.Error as e:
                            say("share-stitch: its answer:", e.message)
                            text = []
                        if len(text) == 4 and text[0] == "node":
                            node, w, h = int(text[1]), int(text[2]), int(text[3])
                            out = {k: v for k, v in res.items() if k not in ("streams", "restore_data", "persist_mode")}
                            out["streams"] = V("a(ua{sv})", [(node, {"position": V("(ii)", (0, 0)), "size": V("(ii)", (w, h)),
                                                                     "source_type": V("u", 1)})])
                            if remember:
                                out["restore_data"] = keep
                                out["persist_mode"] = V("u", persist)
                            answer(V("(ua{sv})", (OK, out)))
                        else:
                            say("share-stitch:", " ".join(text) or "nothing")
                            proc.wait_async(None, lambda p, res3: say("share-stitch ended:", p.get_status()))
                            answer(r)       # (each monitor apart, as KDE gave them: better than none)
                    lines.read_line_async(GLib.PRIORITY_DEFAULT, None, line)

                def selected(r, err):
                    if err or r.get_child_value(0).get_uint32() != OK:
                        say("SelectSources (each monitor):", err.message if err else "refused")
                        as_kde()
                        return
                    call(KDE, PATH, CAST, "Start", params, started)
                call(KDE, PATH, CAST, "SelectSources", V("(oosa{sv})", (handle, session, app, o2)), selected, 10000)
            desktop(got)

        def asked(r, err):
            state["asking"] = False
            if state["over"]:
                return
            try:
                a = None if err else json.loads(r.unpack()[0])
            except ValueError:
                a = None
            if not isinstance(a, dict) or not a:
                say("the shell did not ask" + (": " + err.message if err else "") + "; KDE's own prompt instead")
                go(opts)
            elif a.get("output") == "Workspace":
                stitched(bool(persist and a.get("remember")))
            elif a.get("output") or a.get("window"):
                data = choice([a["output"]] if a.get("output") else [], [tuple(a["window"])] if a.get("window") else [])
                remember = bool(persist and a.get("remember"))
                go(dict(opts, restore_data=V("(suv)", ("KDE", 1, V("ay", data))),
                        persist_mode=V("u", persist if remember else 0)), remember,
                   int(a.get("pid") or 0) if a.get("window") else 0)
            else:
                answer(V("(ua{sv})", (CANCELLED, {})))

        def ask():
            state["asking"] = True
            call("org.flamingo.Lite", "/Lite", "org.flamingo.Lite", "ShareAsk",
                 V("(s)", (json.dumps({"app": app, "types": types & 3, "persist": persist == 2}),)), asked)

        if not types & 3:
            go(opts)                    # (a new virtual display alone: nothing to choose here)
            return
        # a window the screenshot tool records alone (tools/screenrec.py): it
        # named it just before asking, for this one request, within seconds
        pre = preselected() if types & 2 else None
        if pre:
            go(dict(opts, restore_data=V("(suv)", ("KDE", 1, V("ay", choice([], [pre])))), persist_mode=V("u", 0)), False)
            return
        if "restore_data" not in opts:
            ask()
            return
        # a choice kept from before: KDE's portal restores it while what was
        # chosen is still there; one it would have to ask about is asked here
        try:
            vendor, version, data = opts["restore_data"].unpack()
            outs, wins = chosen(bytes(data)) if vendor == "KDE" and version == 1 else ([], [])
        except Other:
            go(opts)
            return
        except (TypeError, ValueError):
            outs, wins = [], []
        if not outs and not wins:
            ask()
            return
        if outs == ["Workspace"] and not wins:
            stitched(True)
            return

        def known(d):
            # (a window's title may have changed: KDE's portal finds the nearest)
            if d is None or (all(o in d["outputs"] or o == "Workspace" for o in outs)
                             and all(any(w[0] == x[0] for x in d["windows"]) for w in wins)):
                # (the window's program: the one of that title, else of that app)
                pid = 0
                if d is not None and len(wins) == 1:
                    same = [x for x in d["windows"] if x[0] == wins[0][0] and len(x) > 2]
                    best = [x for x in same if x[1] == wins[0][1]] or same
                    pid = int(best[0][2] or 0) if best else 0
                go(opts, True, pid)
            else:
                ask()
        desktop(known)

    def called(conn, sender, path, iface, method, params, inv):
        try:
            if method == "CreateSession":
                create(params.unpack()[1], params.unpack()[2], params, inv)
                return
            session = params.get_child_value(1).get_string()
            if session not in sessions:
                # (a remote desktop's: KDE's own, with its own dialog)
                kde(method, params, inv)
            elif method == "SelectSources":
                sessions[session]["options"] = entries(params.get_child_value(3))
                inv.return_value(V("(ua{sv})", (OK, {})))
            else:
                start(params.get_child_value(0).get_string(), session, params.get_child_value(2).get_string(),
                      params.get_child_value(3).get_string(), params, inv)
        except Exception as e:                                  # never leave an app waiting
            say(method + ":", repr(e))
            inv.return_value(V("(ua{sv})", (FAILED, {})))

    props = {"version": 4, "AvailableSourceTypes": 7, "AvailableCursorModes": 7}
    try:
        r = bus.call_sync(KDE, PATH, "org.freedesktop.DBus.Properties", "GetAll", V("(s)", (CAST,)), None,
                          Gio.DBusCallFlags.NONE, 10000, None).unpack()[0]
        props.update({k: v for k, v in r.items() if k in props})
    except GLib.Error as e:
        say("KDE's portal:", e.message)
    bus.register_object(PATH, i_cast, called, lambda c, s, p, i, name: V("u", props[name]), None)
    Gio.bus_own_name_on_connection(bus, NAME, Gio.BusNameOwnerFlags.NONE, None, lambda *a: loop.quit())
    loop.run()
    return 0


# ---------------------------------------------------------------- its files

PORTAL = os.path.join(DATA, "xdg-desktop-portal", "portals", "flamingo.portal")
SERVICE = os.path.join(DATA, "dbus-1", "services", NAME + ".service")
KDECONF = os.path.join(CONF, "xdg-desktop-portal", "kde-portals.conf")
LINE = CAST + "=flamingo;kde;"
NOTE = "# Flamingo Plasma's screen-share prompt (tools/share-portal.py)"
COPIED = "# (the system's kde-portals.conf, copied by Flamingo to change a line)"


def write(path, text):
    try:
        if open(path).read() == text:
            return False
    except OSError:
        pass
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "w") as f:
        f.write(text)
    os.replace(path + ".tmp", path)
    return True


def without(text):
    """a portals.conf without our line and its notes"""
    return [l for l in text.splitlines() if l.strip() not in (LINE, NOTE)]


def conf_with():
    try:
        lines = without(open(KDECONF).read())
    except OSError:
        text = "[preferred]\ndefault=kde\n"
        for d in (os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":"):
            try:
                text = open(os.path.join(d, "xdg-desktop-portal", "kde-portals.conf")).read()
                break
            except OSError:
                continue
        lines = [COPIED] + text.splitlines()
    if any(l.strip().startswith(CAST + "=") for l in lines):
        return None                     # (the user's own choice: left)
    at = next((i for i, l in enumerate(lines) if l.strip() == "[preferred]"), None)
    if at is None:
        lines.append("[preferred]")
        at = len(lines) - 1
    lines[at + 1:at + 1] = [NOTE, LINE]
    return "\n".join(lines) + "\n"


def restart():
    subprocess.run(["systemctl", "--user", "try-restart", "xdg-desktop-portal.service"],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)


def startable():
    """D-Bus knows the service now (True too when there is no session to ask: it reads it at the next login)."""
    try:
        r = subprocess.run(["dbus-send", "--session", "--print-reply", "--dest=org.freedesktop.DBus", "/org/freedesktop/DBus",
                            "org.freedesktop.DBus.ListActivatableNames"], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return True
    return r.returncode != 0 or '"%s"' % NAME in r.stdout


def install():
    text = conf_with()
    if text is None:
        print("kept: kde-portals.conf has a ScreenCast of its own")
        return 0
    # (by the place Flamingo is installed at, which follows a checkout that is moved)
    tool = os.path.join(CONF, "pleamar", "shells", "flamingo", "tools", "share-portal.py")
    if not os.path.exists(tool):
        tool = os.path.realpath(__file__)
    if any(c in tool for c in "\"'\\\n"):
        return "share-portal: cannot be started from " + tool
    changed = [write(PORTAL, "[portal]\nDBusName=%s\nInterfaces=%s;\nUseIn=KDE\n" % (NAME, CAST)),
               write(SERVICE, "[D-BUS Service]\nName=%s\nExec=%s \"%s\" serve\n" % (NAME, sys.executable or "/usr/bin/python3", tool)),
               write(KDECONF, text)]
    if any(changed):
        # (D-Bus looks at its services again; the portal reads its files at start)
        subprocess.run(["dbus-send", "--session", "--type=method_call", "--dest=org.freedesktop.DBus", "/org/freedesktop/DBus",
                        "org.freedesktop.DBus.ReloadConfig"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10)
        if not startable():
            # (a portal that cannot be started would leave apps with no sharing at all)
            remove()
            return "share-portal: D-Bus does not find the prompt's service: KDE's own prompt stays"
        restart()
        print("changed")
    return 0


def mend():
    """The portal service started in another session than this one (one of
    pleamar-wm's before Plasma, 2026-12-21: XDG_CURRENT_DESKTOP=pleamar, so
    it read pleamar-portals.conf and sent sharing the screen to pleamar-wm,
    which was not there; Discord's Share Screen did nothing): restarted,
    so it starts again with the session's own desktop. It keeps the one it
    started with, whatever the session says later."""
    try:
        pid = subprocess.run(["systemctl", "--user", "show", "-p", "MainPID", "--value", "xdg-desktop-portal.service"],
                             capture_output=True, text=True, timeout=10).stdout.strip()
        env = subprocess.run(["systemctl", "--user", "show-environment"], capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.SubprocessError):
        return 0
    want = next((l.split("=", 1)[1] for l in env.splitlines() if l.startswith("XDG_CURRENT_DESKTOP=")), None)
    if not pid or pid == "0" or not want:
        return 0
    try:
        with open("/proc/%s/environ" % pid, "rb") as f:
            vals = dict(e.split(b"=", 1) for e in f.read().split(b"\0") if b"=" in e)
    except OSError:
        return 0
    has = vals.get(b"XDG_CURRENT_DESKTOP", b"").decode(errors="replace")
    if has != want:
        restart()
        print("restarted: it was started for %s, the session is %s" % (has or "nothing", want))
    return 0


def remove():
    changed = False
    for p in (PORTAL, SERVICE):
        if os.path.exists(p):
            os.remove(p)
            changed = True
    try:
        text = open(KDECONF).read()
    except OSError:
        text = ""
    if LINE in text:
        changed = True
        lines = without(text)
        # (Settings' Default Apps writes its line here too: kept)
        if COPIED in lines and not any("Flamingo Settings" in l for l in lines):
            os.remove(KDECONF)
        else:
            write(KDECONF, "\n".join(lines) + "\n")
    if changed:
        restart()
    return 0


def main(a):
    if a == ["serve"]:
        return serve()
    if a == ["install"]:
        return install()
    if a == ["remove"]:
        return remove()
    if a == ["mend"]:
        return mend()
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
