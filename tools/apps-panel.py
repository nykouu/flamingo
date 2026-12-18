#!/usr/bin/env python3
"""Flamingo Settings › Apps (gnome-control-center's cc-applications-panel.c,
cc-default-apps-page.c), through GIO and flatpak.

  apps-panel.py list                    the apps, by name: JSON [{id, name, icon}]
  apps-panel.py show ID                 one app's page: JSON
  apps-panel.py perm ID KEY on|off      a permission (the portals' permission store)
  apps-panel.py search ID on|off        its search provider (org.gnome.desktop.search-providers)
  apps-panel.py notify ID on|off        its notifications (org.gnome.desktop.notifications.application)
  apps-panel.py handler-remove ID TYPE  g_app_info_remove_supports_type
  apps-panel.py handler-reset ID        every type it supports, again
  apps-panel.py clear-cache ID          a Flatpak app's ~/.var/app/ID/cache
  apps-panel.py launch ID
  apps-panel.py defaults                Default Apps: JSON {rows: [{key, apps: [{id, name, icon}], cur}], autorun}
  apps-panel.py set-default KEY ID
  apps-panel.py autorun on|off          Media Autostart (autorun-never, inverted)

ID is a desktop file id ("org.gnome.Nautilus.desktop").
"""
import configparser
import glob
import json
import os
import re
import shutil
import subprocess
import sys

import gi
gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib

HERE = os.path.dirname(os.path.abspath(__file__))
import importlib.util
_spec = importlib.util.spec_from_file_location("icon_path", os.path.join(HERE, "icon-path.py"))
icon_path = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(icon_path)
THEMES = icon_path.chain()
HOME = os.path.expanduser("~")
DATA = [os.environ.get("XDG_DATA_HOME") or os.path.join(HOME, ".local/share")] + \
       (os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":")


def icon_of(info, size):
    icon = info.get_icon()
    if icon is None:
        return ""
    if isinstance(icon, Gio.FileIcon):
        return icon.get_file().get_path() or ""
    if isinstance(icon, Gio.ThemedIcon):
        for n in icon.get_names():
            p = icon_path.find(n, size, THEMES)
            if p:
                return p
    return ""


def app(aid):
    try:
        return Gio.DesktopAppInfo.new(aid)
    except TypeError:
        return None


def flatpak_id(info):
    return info.get_string("X-Flatpak") or ""


def gs(*args):
    try:
        r = subprocess.run(["gsettings", *args], capture_output=True, text=True, timeout=3)
        return r.stdout.strip()
    except Exception:
        return ""


def fmt(n):
    return GLib.format_size(int(n))


def du(path, skip=None):
    total = 0
    for root, dirs, files in os.walk(path):
        if skip and os.path.abspath(root).startswith(skip):
            continue
        for f in files:
            try:
                total += os.lstat(os.path.join(root, f)).st_size
            except OSError:
                pass
    return total


# ---- search providers (the same files gnome-shell reads)
def providers():
    out = {}
    for d in DATA:
        for ini in glob.glob(os.path.join(d, "gnome-shell", "search-providers", "*.ini")):
            cp = configparser.ConfigParser(interpolation=None, strict=False)
            try:
                cp.read(ini, encoding="utf-8")
                s = cp["Shell Search Provider"]
            except Exception:
                continue
            did = s.get("DesktopId", "")
            if did and did not in out:
                out[did] = {"bus": s.get("BusName", ""), "path": s.get("ObjectPath", ""),
                            "default_disabled": s.get("DefaultDisabled", "false").lower() == "true", "ini": ini}
    return out


def strv(key):
    return re.findall(r"'([^']*)'", gs("get", "org.gnome.desktop.search-providers", key))


def search_on(did, prov):
    if prov.get("default_disabled"):
        return did in strv("enabled")
    return did not in strv("disabled")


def set_strv(key, items):
    gs("set", "org.gnome.desktop.search-providers", key, "[" + ", ".join("'%s'" % i for i in items) + "]")


def set_search(did, on):
    prov = providers().get(did, {})
    if prov.get("default_disabled"):
        en = [x for x in strv("enabled") if x != did] + ([did] if on else [])
        set_strv("enabled", en)
    else:
        dis = [x for x in strv("disabled") if x != did] + ([] if on else [did])
        set_strv("disabled", dis)


# ---- notifications (the per-app keys the shell obeys)
def notif_path(did):
    cid = re.sub(r"[^a-z0-9-]", "-", did.removesuffix(".desktop").lower())
    return f"org.gnome.desktop.notifications.application:/org/gnome/desktop/notifications/application/{cid}/"


# ---- the permission store (xdg-desktop-portal), as cc-applications-panel.c uses it
PERMS = [
    # key, table, id, title, subtitle, how "on" is written / read
    ("background", "background", "background", "Run in Background", "Allow activity when the app is closed", ["yes"], ["no"]),
    ("screenshot", "screenshot", "screenshot", "Screenshots", "Take pictures of the screen at any time", ["yes"], ["no"]),
    ("wallpaper", "wallpaper", "wallpaper", "Change Wallpaper", "Change the desktop wallpaper", ["yes"], ["no"]),
    ("shortcuts", "gnome", "shortcuts-inhibitor", "Inhibit Shortcuts", "Block standard keyboard shortcuts", ["GRANTED"], ["DENIED"]),
    ("camera", "devices", "camera", "Camera", "Take pictures with the camera", ["yes"], ["no"]),
    ("microphone", "devices", "microphone", "Microphone", "Record audio with the microphone", ["yes"], ["no"]),
    ("location", "location", "location", "Location Services", "Access device location data", ["EXACT", "0"], ["NONE", "0"]),
]


def store_lookup(table, oid, app_id):
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        r = bus.call_sync("org.freedesktop.impl.portal.PermissionStore", "/org/freedesktop/impl/portal/PermissionStore",
                          "org.freedesktop.impl.portal.PermissionStore", "Lookup", GLib.Variant("(ss)", (table, oid)),
                          GLib.VariantType("(a{sas}v)"), Gio.DBusCallFlags.NONE, 2000, None)
        perms = r.unpack()[0]
        return perms.get(app_id)
    except GLib.Error:
        return None


def store_set(table, oid, app_id, value):
    bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    bus.call_sync("org.freedesktop.impl.portal.PermissionStore", "/org/freedesktop/impl/portal/PermissionStore",
                  "org.freedesktop.impl.portal.PermissionStore", "SetPermission",
                  GLib.Variant("(sbssas)", (table, True, oid, app_id, value)), None, Gio.DBusCallFlags.NONE, 2000, None)


def static_perms(fid):
    # add_static_permissions: flatpak's own metadata (what it needs to run)
    try:
        meta = subprocess.run(["flatpak", "info", "--show-permissions", fid], capture_output=True, text=True, timeout=5).stdout
    except Exception:
        return []
    cp = configparser.ConfigParser(interpolation=None, strict=False, delimiters=("=",))
    try:
        cp.read_string(meta)
    except Exception:
        return []
    ctx = cp["Context"] if cp.has_section("Context") else {}
    def items(k):
        return [x for x in (ctx.get(k, "") if ctx else "").split(";") if x]
    sockets, devices, shared, fs = items("sockets"), items("devices"), items("shared"), items("filesystems")
    rows = []
    if "system-bus" in sockets:
        rows.append(["System Bus", "Full access"])
    if "session-bus" in sockets:
        rows.append(["Session Bus", "Full access"])
    if "all" in devices:
        rows.append(["Devices", "Full access to /dev"])
    if "network" in shared:
        rows.append(["Network", "Has network access"])
    if "home" in fs or "home:rw" in fs:
        rows.append(["Home", "Full access"])
    elif "home:ro" in fs:
        rows.append(["Home", "Read-only"])
    if "host" in fs or "host:rw" in fs:
        rows.append(["File System", "Full access"])
    elif "host:ro" in fs:
        rows.append(["File System", "Read-only"])
    talk = cp["Session Bus Policy"] if cp.has_section("Session Bus Policy") else {}
    if talk and talk.get("ca.desrt.dconf", "") == "talk":
        rows.append(["Settings", "Can change settings"])
    return rows


# ---- Files & Links (update_handler_dialog)
def globs_of():
    g = {}
    for d in DATA:
        p = os.path.join(d, "mime", "globs")
        try:
            with open(p) as f:
                for line in f:
                    if line.startswith("#") or ":" not in line:
                        continue
                    t, pat = line.strip().split(":", 1)
                    g.setdefault(t, pat)
        except OSError:
            pass
    return g


def handlers(info):
    types = info.get_supported_types() or []
    files, links, seen, unrecommended = [], [], set(), False
    gl = None
    for t in types:
        ct = Gio.content_type_from_mime_type(t) or t
        if ct in seen:
            continue
        rec = [a.get_id() for a in Gio.AppInfo.get_recommended_for_type(ct)]
        if info.get_id() not in rec:
            unrecommended = True
            continue
        seen.add(ct)
        if Gio.content_type_is_a(ct, "x-scheme-handler/*"):
            links.append({"type": ct, "title": ct.split("/", 1)[1] + "://", "sub": ""})
        else:
            if gl is None:
                gl = globs_of()
            files.append({"type": ct, "title": Gio.content_type_get_description(ct), "sub": gl.get(ct, "")})
    return files, links, unrecommended


def show(aid):
    info = app(aid)
    if info is None:
        return {"error": "no such app"}
    fid = flatpak_id(info)
    prov = providers()
    out = {
        "id": aid, "name": info.get_display_name(), "icon": icon_of(info, 96),
        "sandboxed": bool(fid), "flatpak": fid,
        "has_details": _tool("store").current() is not None,   # the chosen app store (tools/store.py)
    }
    rows = []
    if aid in prov:
        rows.append({"key": "search", "title": "Search", "sub": "Receive system searches and send results", "on": search_on(aid, prov[aid])})
    children = re.findall(r"'([^']*)'", gs("get", "org.gnome.desktop.notifications", "application-children"))
    cid = re.sub(r"[^a-z0-9-]", "-", aid.removesuffix(".desktop").lower())
    if info.get_boolean("X-GNOME-UsesNotifications") or cid in children:
        rows.append({"key": "notify", "title": "Notifications", "sub": "Show system notifications",
                     "on": gs("get", notif_path(aid), "enable") != "false"})
    if fid:
        for key, table, oid, title, sub, yes, no in PERMS:
            got = store_lookup(table, oid, fid)
            if got is None:
                continue
            rows.append({"key": key, "title": title, "sub": sub, "on": list(got) != no and (got[:1] == yes[:1])})
    out["perms"] = rows
    out["static"] = static_perms(fid) if fid else []
    files, links, unrec = handlers(info)
    out["files"], out["links"], out["can_reset"] = files, links, unrec
    n = len(files) + len(links)
    out["handlers"] = ("%d type" % n if n == 1 else "%d types" % n) if n else ("None" if unrec else "")
    if fid:
        base = os.path.join(HOME, ".var", "app", fid)
        cache = du(os.path.join(base, "cache"))
        data = du(base, skip=os.path.join(base, "cache"))
        size = 0
        try:
            inst = subprocess.run(["flatpak", "info", "--show-location", fid], capture_output=True, text=True, timeout=5).stdout.strip()
            size = du(inst) if inst else 0
        except Exception:
            pass
        out["storage"] = {"app": fmt(size), "data": fmt(data), "cache": fmt(cache), "total": fmt(size + data + cache)}
    else:
        out["storage"] = None
    return out


# ---- Default Apps (cc-default-apps-page.c: the content type of each row, and
# what else goes with it when one is chosen)
DEFAULTS = [
    ("web", "x-scheme-handler/http", ["x-scheme-handler/https", "text/html", "application/xhtml+xml"]),
    ("mail", "x-scheme-handler/mailto", []),
    ("calendar", "text/calendar", []),
    ("music", "audio/x-vorbis+ogg", ["audio/mpeg", "audio/flac", "audio/x-flac", "audio/mp4", "audio/ogg", "audio/x-wav", "audio/x-mpegurl"]),
    ("video", "video/x-ogm+ogg", ["video/mp4", "video/webm", "video/x-matroska", "video/mpeg", "video/quicktime", "video/x-msvideo"]),
    ("photos", "image/jpeg", ["image/png", "image/gif", "image/webp", "image/bmp", "image/tiff"]),
    # Flamingo's (2026-12-08): the file manager, which also picks the desktop's
    # file dialogs (file_picker: the desktop portal's FileChooser)
    ("files", "inode/directory", []),
    ("calls", "x-scheme-handler/tel", []),
    ("sms", "x-scheme-handler/sms", []),
]


def defaults():
    rows = []
    for key, ct, _extra in DEFAULTS:
        # the apps that name the type themselves (GtkAppChooser's recommended
        # ones): not the fallbacks a parent type brings (text/calendar is a
        # kind of text/plain, so every text editor would be a calendar)
        apps, seen = [], set()
        # the media rows: any of their formats (a player that names MP4 but not
        # Ogg); the others by their own type (Web by http, not text/html)
        for t in [ct] + (list(_extra) if key in ("music", "video", "photos") else []):
            for a in Gio.AppInfo.get_recommended_for_type(t):
                if a.should_show() and a.get_id() not in seen:
                    seen.add(a.get_id()); apps.append(a)
        # Files: only file managers (Categories FileManager): image viewers,
        # editors and disk-usage tools say they open folders too
        if key == "files":
            apps = [a for a in apps if "FileManager" in (a.get_categories() or "").split(";")]
        cur = Gio.AppInfo.get_default_for_type(ct, False)
        # the default kept, even if only a parent type brought it
        if cur and cur.should_show() and all(a.get_id() != cur.get_id() for a in apps):
            apps.insert(0, cur)
        idx = -1
        lst = []
        for i, a in enumerate(apps[:16]):
            lst.append({"id": a.get_id(), "name": a.get_display_name(), "icon": icon_of(a, 16)})
            if cur and a.get_id() == cur.get_id():
                idx = i
        rows.append({"key": key, "apps": lst, "cur": idx})
    # Flamingo's: the terminal (xdg-terminal-exec's list; tools/terminal.py),
    # after Photos and before Calls and SMS
    try:
        term = _terminal()
        apps = term.terminals()
        cur = term.current_id(apps)
        if cur is None:
            listed = json.loads(_capture(term.main, ["list"]))
            cur = listed["apps"][listed["cur"]]["id"] if listed.get("cur", -1) >= 0 else None
        lst = [{"id": a.get_id(), "name": a.get_display_name(), "icon": icon_of(a, 16)} for a in apps[:16]]
        idx = next((i for i, a in enumerate(apps[:16]) if a.get_id() == cur), -1)
        at = next((i for i, r in enumerate(rows) if r["key"] == "photos"), len(rows) - 1) + 1
        rows.insert(at, {"key": "terminal", "apps": lst, "cur": idx})
    except Exception as e:  # the other rows still show
        print(f"terminal: {e}", file=sys.stderr)
    # and the app store (tools/store.py), after the terminal
    try:
        st = _tool("store")
        apps = st.stores()
        cur = st.current()
        lst = [{"id": a.get_id(), "name": a.get_display_name(), "icon": icon_of(a, 16)} for a in apps[:16]]
        idx = next((i for i, a in enumerate(apps[:16]) if cur and a.get_id() == cur.get_id()), -1)
        at = next((i for i, r in enumerate(rows) if r["key"] == "terminal"), len(rows) - 1) + 1
        rows.insert(at, {"key": "store", "apps": lst, "cur": idx})
    except Exception as e:
        print(f"store: {e}", file=sys.stderr)
    never = gs("get", "org.gnome.desktop.media-handling", "autorun-never") == "true"
    return {"rows": rows, "autorun": not never}


def _tool(name):
    """Another of Flamingo's tools (tools/NAME.py), as a module."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("flamingo_" + name, os.path.join(os.path.dirname(os.path.abspath(__file__)), name + ".py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _terminal():
    return _tool("terminal")


def _capture(f, args):
    import io
    import contextlib
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        f(args)
    return buf.getvalue()


# The file dialogs (Open, Save As) of the file manager chosen, where the
# desktop portal has them, and its Open With dialog where its backend has
# one (Flamingo Files'): its FileChooser and AppChooser in the user's portals.conf for
# Plasma (kde) and pleamar-wm's session (pleamar), each copied from the
# system's with that one line changed, GTK's as the fallback; the portal
# started again so it reads it.
PORTALS = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.join(HOME, ".config"), "xdg-desktop-portal")
PORTAL_OF = {"org.kde.dolphin": "kde", "dolphin": "kde", "org.gnome.nautilus": "gnome", "nautilus": "gnome",
             "sonda": "sonda", "org.bahia.sonda": "sonda",
             # Flamingo Files (its own package's flamingofiles.portal; the
             # Flatpak, the AppImage and a copy run from its folder have none)
             "io.github.nykouu.flamingofiles": "flamingofiles", "flamingo-files-dev": "flamingofiles",
             "flamingo-files": "flamingofiles"}


def portal_backends(iface="org.freedesktop.impl.portal.FileChooser"):
    """The portal backends that have file dialogs (their .portal names
    org.freedesktop.impl.portal.FileChooser), or another interface."""
    out = set()
    for d in (os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":"):
        p = os.path.join(d, "xdg-desktop-portal", "portals")
        try:
            names = [f for f in os.listdir(p) if f.endswith(".portal")]
        except OSError:
            continue
        for f in names:
            try:
                if iface in open(os.path.join(p, f)).read():
                    out.add(f[:-7])
            except OSError:
                pass
    return out


def file_picker(aid):
    have = portal_backends()
    name = (aid[:-8] if aid.endswith(".desktop") else aid).lower()
    # (by Flamingo's list, else a backend named in the app's id: Tuck's
    # io.github.anuzdhk.Tuck and tuck.portal)
    want = PORTAL_OF.get(name) or next((b for b in sorted(have) if b not in ("gtk", "gnome") and b in name.split(".")), None)
    if want and want not in have:
        # (said, not silently GTK's: the app has file dialogs, not here)
        if shutil.which("notify-send"):
            subprocess.Popen(["notify-send", "--app-name=Settings", "--icon=system-file-manager-symbolic",
                              "Other apps keep their usual file dialogs",
                              "This copy of the file manager has no file dialogs for other apps. Install it from its "
                              "package (Arch, .deb or .rpm) to use them."],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    chain = ([want] if want and want in have else []) + (["gtk"] if "gtk" in have else [])
    if not chain:
        return
    line = "org.freedesktop.impl.portal.FileChooser=" + ";".join(chain) + ";"
    # (Open With: Flamingo Files' own dialog; any other file manager leaves
    # the desktop's, Plasma's or GNOME's)
    apps = "org.freedesktop.impl.portal.AppChooser=flamingofiles;" if want == "flamingofiles" and want in portal_backends(
        "org.freedesktop.impl.portal.AppChooser") else None
    changed = False
    for desk in ("kde", "pleamar"):
        mine = os.path.join(PORTALS, desk + "-portals.conf")
        try:
            text = open(mine).read()
        except OSError:
            text = None
            for d in (os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":"):
                try:
                    text = open(os.path.join(d, "xdg-desktop-portal", desk + "-portals.conf")).read()
                    break
                except OSError:
                    continue
            if text is None:
                continue
        note = "# Flamingo Settings › Apps › Default Apps › Files"
        lines = [l for l in text.splitlines() if not l.startswith("org.freedesktop.impl.portal.FileChooser=") and l != note
                 and l != "org.freedesktop.impl.portal.AppChooser=flamingofiles;"]
        at = next((i + 1 for i, l in enumerate(lines) if l.strip() == "[preferred]"), None)
        if at is None:
            lines += ["[preferred]"]
            at = len(lines)
        lines[at:at] = [note, line] + ([apps] if apps else [])
        new = "\n".join(lines) + "\n"
        if new != text:
            os.makedirs(PORTALS, exist_ok=True)
            with open(mine + ".part", "w") as f:
                f.write(new)
            os.replace(mine + ".part", mine)
            changed = True
    if changed:
        subprocess.Popen(["systemctl", "--user", "try-restart", "xdg-desktop-portal.service"],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


def set_default(key, aid):
    if key == "terminal":
        # prints the command the shell should now run (Settings tells it)
        return _terminal().main(["set", aid])
    if key == "store":
        return _tool("store").main(["set", aid])
    info = app(aid)
    if info is None:
        return 1
    for k, ct, extra in DEFAULTS:
        if k != key:
            continue
        info.set_as_default_for_type(ct)
        if k == "files":
            file_picker(aid)
            # (and the programs that show their own unless told to ask)
            _tool("file-picker").main(["apply"])
        for e in extra:
            # only the types the app says it opens (cc-default-apps-row.c)
            if e in (info.get_supported_types() or []) or k == "web":
                try:
                    info.set_as_default_for_type(e)
                except GLib.Error:
                    pass
    return 0


def main(a):
    if not a:
        print(__doc__, file=sys.stderr)
        return 2
    cmd = a[0]
    if cmd == "list":
        rows = []
        for info in Gio.AppInfo.get_all():
            if not info.should_show():
                continue
            rows.append({"id": info.get_id(), "name": info.get_display_name(), "icon": icon_of(info, 32)})
        rows.sort(key=lambda r: r["name"].lower())
        print(json.dumps(rows))
    elif cmd == "show":
        print(json.dumps(show(a[1])))
    elif cmd == "perm":
        info = app(a[1])
        fid = flatpak_id(info) if info else ""
        for key, table, oid, _t, _s, yes, no in PERMS:
            if key == a[2] and fid:
                store_set(table, oid, fid, yes if a[3] == "on" else no)
    elif cmd == "search":
        set_search(a[1], a[2] == "on")
    elif cmd == "notify":
        gs("set", notif_path(a[1]), "enable", "true" if a[2] == "on" else "false")
    elif cmd == "handler-remove":
        info = app(a[1])
        if info:
            info.remove_supports_type(a[2])
    elif cmd == "handler-reset":
        info = app(a[1])
        if info:
            for t in info.get_supported_types() or []:
                info.add_supports_type(Gio.content_type_from_mime_type(t) or t)
    elif cmd == "clear-cache":
        info = app(a[1])
        fid = flatpak_id(info) if info else ""
        if fid:
            cache = os.path.join(HOME, ".var", "app", fid, "cache")
            for entry in os.listdir(cache) if os.path.isdir(cache) else []:
                p = os.path.join(cache, entry)
                if os.path.isdir(p) and not os.path.islink(p):
                    shutil.rmtree(p, ignore_errors=True)
                else:
                    try:
                        os.unlink(p)
                    except OSError:
                        pass
    elif cmd == "launch":
        info = app(a[1])
        if info:
            info.launch([], None)
    elif cmd == "details":
        # the app's page in the chosen store (Settings › Apps › Default Apps › Store)
        info = app(a[1])
        fid = (flatpak_id(info) if info else "") or a[1].removesuffix(".desktop")
        return _tool("store").main(["details", fid])
    elif cmd == "defaults":
        print(json.dumps(defaults()))
    elif cmd == "set-default":
        return set_default(a[1], a[2])
    elif cmd == "autorun":
        gs("set", "org.gnome.desktop.media-handling", "autorun-never", "false" if a[1] == "on" else "true")
    else:
        print(__doc__, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
