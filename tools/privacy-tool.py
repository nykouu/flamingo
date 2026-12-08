#!/usr/bin/env python3
"""Flamingo Settings › Privacy & Security, and the housekeeping
gnome-settings-daemon does (plugins/housekeeping/gsd-disk-space.c) for it.

  privacy-tool.py cameras               JSON [{id, name, icon, on}]: the sandboxed apps in the
                                        portals' permission store, devices / camera
  privacy-tool.py camera APP on|off     one app's permission
  privacy-tool.py locations / location APP on|off   the same for location / location
  privacy-tool.py microphones / microphone APP on|off   the same for devices / microphone
  privacy-tool.py clear-history         empties GTK's recently-used.xbel
  privacy-tool.py empty-trash           every item in the Trash, now
  privacy-tool.py purge-temp            the user's temporary files, now
  privacy-tool.py housekeeping          what org.gnome.desktop.privacy asks: the Trash
                                        (remove-old-trash-files) and the temporary files
                                        (remove-old-temp-files) older than old-files-age
                                        days (0: an hour); and the file history older than
                                        recent-files-max-age days
  privacy-tool.py has-geoclue / has-bolt   prints 1 or 0
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime

import gi
gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib

HERE = os.path.dirname(os.path.abspath(__file__))
import importlib.util
_spec = importlib.util.spec_from_file_location("icon_path", os.path.join(HERE, "icon-path.py"))
icon_path = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(icon_path)
HOME = os.path.expanduser("~")
DATA = os.environ.get("XDG_DATA_HOME") or os.path.join(HOME, ".local/share")
TRASH = os.path.join(DATA, "Trash")
RECENT = os.path.join(DATA, "recently-used.xbel")
PRIV = "org.gnome.desktop.privacy"


def gs(*args):
    try:
        return subprocess.run(["gsettings", *args], capture_output=True, text=True, timeout=3).stdout.strip()
    except Exception:
        return ""


def store():
    return Gio.bus_get_sync(Gio.BusType.SESSION, None)


def perm_apps(table, oid):
    try:
        r = store().call_sync("org.freedesktop.impl.portal.PermissionStore", "/org/freedesktop/impl/portal/PermissionStore",
                              "org.freedesktop.impl.portal.PermissionStore", "Lookup", GLib.Variant("(ss)", (table, oid)),
                              GLib.VariantType("(a{sas}v)"), Gio.DBusCallFlags.NONE, 2000, None)
        perms = r.unpack()[0]
    except GLib.Error:
        perms = {}
    themes = icon_path.chain()
    out = []
    for app_id, val in perms.items():
        if not app_id:
            continue
        try:
            info = Gio.DesktopAppInfo.new(app_id + ".desktop")
        except TypeError:
            info = None
        if info is None:
            continue
        icon = ""
        gi_ = info.get_icon()
        if isinstance(gi_, Gio.ThemedIcon):
            for n in gi_.get_names():
                icon = icon_path.find(n, 32, themes)
                if icon:
                    break
        elif isinstance(gi_, Gio.FileIcon):
            icon = gi_.get_file().get_path() or ""
        out.append({"id": app_id, "name": info.get_display_name(), "icon": icon, "on": list(val)[:1] in (["yes"], ["EXACT"], ["CITY"], ["NEIGHBORHOOD"], ["STREET"], ["COUNTRY"])})
    out.sort(key=lambda a: a["name"].lower())
    return out


def set_perm(table, oid, app_id, value):
    store().call_sync("org.freedesktop.impl.portal.PermissionStore", "/org/freedesktop/impl/portal/PermissionStore",
                      "org.freedesktop.impl.portal.PermissionStore", "SetPermission",
                      GLib.Variant("(sbssas)", (table, True, oid, app_id, value)),
                      None, Gio.DBusCallFlags.NONE, 2000, None)


def remove(path):
    try:
        if os.path.isdir(path) and not os.path.islink(path):
            shutil.rmtree(path, ignore_errors=True)
        else:
            os.unlink(path)
    except OSError:
        pass


def empty_trash(older_than=None):
    info_dir, files_dir = os.path.join(TRASH, "info"), os.path.join(TRASH, "files")
    now = time.time()
    if older_than is None:
        for d in (files_dir, info_dir, os.path.join(TRASH, "expunged")):
            if os.path.isdir(d):
                for e in os.listdir(d):
                    remove(os.path.join(d, e))
        return
    if not os.path.isdir(info_dir):
        return
    for f in os.listdir(info_dir):
        if not f.endswith(".trashinfo"):
            continue
        p = os.path.join(info_dir, f)
        when = None
        try:
            with open(p) as fh:
                m = re.search(r"^DeletionDate=(.+)$", fh.read(), re.M)
            if m:
                when = datetime.fromisoformat(m.group(1).strip()).timestamp()
        except (OSError, ValueError):
            pass
        if when is None:
            when = os.path.getmtime(p)
        if now - when > older_than:
            remove(os.path.join(files_dir, f[: -len(".trashinfo")]))
            remove(p)


def purge_temp(older_than=0):
    # gsd's purge_temp_files: the files in the temporary folder that are the
    # user's own, older than that
    tmp = tempfile.gettempdir()
    uid = os.getuid()
    now = time.time()
    for e in os.listdir(tmp):
        p = os.path.join(tmp, e)
        try:
            st = os.lstat(p)
        except OSError:
            continue
        if st.st_uid != uid or e.startswith(".X") or e.startswith(".ICE") or e.startswith("ssh-"):
            continue
        if now - max(st.st_mtime, st.st_atime) > older_than:
            remove(p)


def clear_history():
    with open(RECENT, "w") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<xbel version="1.0"\n'
                '      xmlns:bookmark="http://www.freedesktop.org/standards/desktop-bookmarks"\n'
                '      xmlns:mime="http://www.freedesktop.org/standards/shared-mime-info"\n>\n</xbel>\n')


def trim_history(days):
    # what GtkRecentManager drops when recent-files-max-age says so
    try:
        with open(RECENT) as f:
            s = f.read()
    except OSError:
        return
    limit = time.time() - days * 86400
    def keep(m):
        mod = re.search(r'modified="([^"]+)"', m.group(0)) or re.search(r'visited="([^"]+)"', m.group(0))
        try:
            t = datetime.fromisoformat(mod.group(1).replace("Z", "+00:00")).timestamp() if mod else time.time()
        except ValueError:
            t = time.time()
        return m.group(0) if t >= limit else ""
    new = re.sub(r"<bookmark .*?</bookmark>\s*", keep, s, flags=re.S)
    if new != s:
        with open(RECENT, "w") as f:
            f.write(new)


def housekeeping():
    age = int(re.sub(r"[^0-9]", "", gs("get", PRIV, "old-files-age")) or 30)
    secs = 3600 if age == 0 else age * 86400
    if gs("get", PRIV, "remove-old-trash-files") == "true":
        empty_trash(secs)
    if gs("get", PRIV, "remove-old-temp-files") == "true":
        purge_temp(secs)
    if gs("get", PRIV, "remember-recent-files") == "false":
        clear_history()
    else:
        m = gs("get", PRIV, "recent-files-max-age")
        try:
            d = int(m.split()[-1])
        except (ValueError, IndexError):
            d = -1
        if d > 0:
            trim_history(d)


def main(a):
    if not a:
        print(__doc__, file=sys.stderr)
        return 2
    c = a[0]
    if c == "cameras":
        print(json.dumps(perm_apps("devices", "camera")))
    elif c == "camera":
        set_perm("devices", "camera", a[1], ["yes" if a[2] == "on" else "no"])
    elif c == "microphones":
        print(json.dumps(perm_apps("devices", "microphone")))
    elif c == "microphone":
        set_perm("devices", "microphone", a[1], ["yes" if a[2] == "on" else "no"])
    elif c == "locations":
        print(json.dumps(perm_apps("location", "location")))
    elif c == "location":
        set_perm("location", "location", a[1], ["EXACT" if a[2] == "on" else "NONE", "0"])
    elif c == "clear-history":
        clear_history()
    elif c == "empty-trash":
        empty_trash()
    elif c == "purge-temp":
        purge_temp(0)
    elif c == "housekeeping":
        housekeeping()
    elif c == "has-geoclue":
        ok = os.path.exists("/usr/share/dbus-1/system-services/org.freedesktop.GeoClue2.service")
        print(1 if ok else 0)
    elif c == "has-bolt":
        try:
            out = subprocess.run(["boltctl", "domains"], capture_output=True, text=True, timeout=5).stdout
        except Exception:
            out = ""
        print(1 if out.strip() else 0)
    else:
        print(__doc__, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
