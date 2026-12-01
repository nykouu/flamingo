#!/usr/bin/env python3
"""Flamingo Settings › Search (gnome-control-center's cc-search-panel.c,
cc-search-locations-page.c).

  search-panel.py state                 JSON {app_search, providers: [{id, name, icon, on}], locations}
  search-panel.py app-search on|off     disable-external, inverted
  search-panel.py provider ID on|off    disabled / enabled (DefaultDisabled providers)
  search-panel.py move ID up|down       sort-order, as search_panel_move_selected does
  search-panel.py loc PATH on|off       a location searched (Tracker's index-*-directories)
  search-panel.py loc-add PATH          a custom location
  search-panel.py loc-remove PATH

The providers are the ones gnome-shell finds: $XDG_DATA_DIRS/gnome-shell/
search-providers/*.ini whose app is installed. "locations" is null without
Tracker (localsearch), whose settings are the locations."""
import configparser
import glob
import json
import os
import re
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
HOME = os.path.expanduser("~")
DATA = [os.environ.get("XDG_DATA_HOME") or os.path.join(HOME, ".local/share")] + \
       (os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":")
SP = "org.gnome.desktop.search-providers"
TRACKER = "org.freedesktop.Tracker3.Miner.Files"


def gs(*args):
    try:
        return subprocess.run(["gsettings", *args], capture_output=True, text=True, timeout=3).stdout.strip()
    except Exception:
        return ""


def strv(schema, key):
    return re.findall(r"'([^']*)'", gs("get", schema, key))


def set_strv(schema, key, items):
    gs("set", schema, key, "[" + ", ".join("'%s'" % i.replace("'", "\\'") for i in items) + "]")


def providers():
    seen = {}
    for d in DATA:
        for ini in sorted(glob.glob(os.path.join(d, "gnome-shell", "search-providers", "*.ini"))):
            cp = configparser.ConfigParser(interpolation=None, strict=False)
            try:
                cp.read(ini, encoding="utf-8")
                s = cp["Shell Search Provider"]
            except Exception:
                continue
            did = s.get("DesktopId", "")
            if not did or did in seen:
                continue
            try:
                info = Gio.DesktopAppInfo.new(did)
            except TypeError:
                info = None
            if info is None:
                continue
            seen[did] = {"info": info, "default_disabled": s.get("DefaultDisabled", "false").lower() == "true",
                         "bus": s.get("BusName", ""), "path": s.get("ObjectPath", ""),
                         "version": s.get("Version", "2")}
    return seen


def icon_of(info, size):
    icon = info.get_icon()
    if isinstance(icon, Gio.FileIcon):
        return icon.get_file().get_path() or ""
    if isinstance(icon, Gio.ThemedIcon):
        themes = icon_path.chain()
        for n in icon.get_names():
            p = icon_path.find(n, size, themes)
            if p:
                return p
    return ""


def ordered(provs):
    order = strv(SP, "sort-order")
    def key(did):
        return (order.index(did) if did in order else len(order), provs[did]["info"].get_display_name().lower())
    return sorted(provs, key=key)


def enabled(did, p, disabled, en):
    return did in en if p["default_disabled"] else did not in disabled


def locations():
    if TRACKER not in subprocess.run(["gsettings", "list-schemas"], capture_output=True, text=True).stdout.split():
        return None
    rec = strv(TRACKER, "index-recursive-directories")
    single = strv(TRACKER, "index-single-directories")
    def special(name):
        return GLib.get_user_special_dir(getattr(GLib.UserDirectory, name))
    places = [("$HOME", HOME, "Home", single)]
    for tag, name, title in [("&DESKTOP", "DIRECTORY_DESKTOP", "Desktop"), ("&DOCUMENTS", "DIRECTORY_DOCUMENTS", "Documents"),
                             ("&DOWNLOAD", "DIRECTORY_DOWNLOAD", "Downloads"), ("&MUSIC", "DIRECTORY_MUSIC", "Music"),
                             ("&PICTURES", "DIRECTORY_PICTURES", "Pictures"), ("&VIDEOS", "DIRECTORY_VIDEOS", "Videos")]:
        path = special(name)
        if path and path != HOME:
            places.append((tag, path, title, rec))
    out = {"places": [], "bookmarks": [], "others": []}
    known = set()
    for tag, path, title, lst in places:
        out["places"].append({"path": path, "title": title, "on": tag in lst or path in lst})
        known.update([tag, path])
    try:
        with open(os.path.join(HOME, ".config/gtk-3.0/bookmarks")) as f:
            for line in f:
                uri = line.split()[0] if line.strip() else ""
                if not uri.startswith("file://"):
                    continue
                path = GLib.filename_from_uri(uri)[0]
                if path in known:
                    continue
                title = line.strip()[len(uri):].strip() or os.path.basename(path)
                out["bookmarks"].append({"path": path, "title": title, "on": path in rec})
                known.add(path)
    except OSError:
        pass
    for p in rec:
        if p not in known and not p.startswith("&"):
            out["others"].append({"path": p, "title": os.path.basename(p.rstrip("/")) or p, "on": True})
    return out


def state():
    provs = providers()
    disabled, en = strv(SP, "disabled"), strv(SP, "enabled")
    rows = []
    for did in ordered(provs):
        p = provs[did]
        rows.append({"id": did, "name": p["info"].get_display_name(), "icon": icon_of(p["info"], 32),
                     "on": enabled(did, p, disabled, en)})
    return {"app_search": gs("get", SP, "disable-external") != "true", "providers": rows, "locations": locations()}


def set_provider(did, on):
    p = providers().get(did)
    if not p:
        return
    if p["default_disabled"]:
        set_strv(SP, "enabled", [x for x in strv(SP, "enabled") if x != did] + ([did] if on else []))
    else:
        set_strv(SP, "disabled", [x for x in strv(SP, "disabled") if x != did] + ([] if on else [did]))


def move(did, down):
    # the whole list as it is shown, with the one moved, becomes sort-order
    ids = ordered(providers())
    if did not in ids:
        return
    i = ids.index(did)
    j = i + (1 if down else -1)
    if j < 0 or j >= len(ids):
        return
    ids[i], ids[j] = ids[j], ids[i]
    set_strv(SP, "sort-order", ids)


def set_loc(path, on, custom=False):
    rec = strv(TRACKER, "index-recursive-directories")
    single = strv(TRACKER, "index-single-directories")
    if path == HOME:
        lst, key, tag = single, "index-single-directories", "$HOME"
    else:
        lst, key, tag = rec, "index-recursive-directories", None
        for t, name in [("&DESKTOP", "DIRECTORY_DESKTOP"), ("&DOCUMENTS", "DIRECTORY_DOCUMENTS"), ("&DOWNLOAD", "DIRECTORY_DOWNLOAD"),
                        ("&MUSIC", "DIRECTORY_MUSIC"), ("&PICTURES", "DIRECTORY_PICTURES"), ("&VIDEOS", "DIRECTORY_VIDEOS")]:
            if GLib.get_user_special_dir(getattr(GLib.UserDirectory, name)) == path:
                tag = t
    lst = [x for x in lst if x != path and x != tag]
    if on:
        lst.append(tag or path)
    set_strv(TRACKER, key, lst)


def main(a):
    if not a:
        print(__doc__, file=sys.stderr)
        return 2
    if a[0] == "state":
        print(json.dumps(state()))
    elif a[0] == "app-search":
        gs("set", SP, "disable-external", "false" if a[1] == "on" else "true")
    elif a[0] == "provider":
        set_provider(a[1], a[2] == "on")
    elif a[0] == "move":
        move(a[1], a[2] == "down")
    elif a[0] == "loc":
        set_loc(a[1], a[2] == "on")
    elif a[0] == "loc-add":
        set_loc(a[1], True)
    elif a[0] == "loc-remove":
        set_loc(a[1], False)
    else:
        print(__doc__, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
