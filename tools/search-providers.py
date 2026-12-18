#!/usr/bin/env python3
"""Flamingo's overview search: the apps' search providers
(org.gnome.Shell.SearchProvider2), as gnome-shell's js/ui/remoteSearch.js and
search.js ask them.

Runs while the shell does; one JSON object a line on stdin:
  {"q": "some words", "n": 7}         search: every enabled provider, in
                                      Settings › Search's order
  {"act": "app.desktop", "rid": "…", "terms": [...]}   ActivateResult
  {"launch": "app.desktop", "terms": [...]}            LaunchSearch (the provider's icon)
  {"reload": true}                    the settings changed
and answers, for each search, one line per provider that found something:
  {"n": 7, "provider": "app.desktop", "name": "Files", "icon": PATH, "more": 4,
   "results": [{"id": "…", "name": "…", "description": "…", "icon": PATH}]}
then {"n": 7, "done": true}. An older search's answers carry their own n, so
the shell drops them.

The settings: org.gnome.desktop.search-providers disable-external (App
Search off: none), disabled / enabled (DefaultDisabled), sort-order. At most
MAX_LIST_SEARCH_RESULTS_ROWS (5) results each; each provider gets 5 s."""
import configparser
import glob
import hashlib
import json
import os
import re
import subprocess
import sys
import threading
import time

import gi
gi.require_version("Gio", "2.0")
gi.require_version("GLib", "2.0")
from gi.repository import Gio, GLib

HERE = os.path.dirname(os.path.abspath(__file__))
import importlib.util
_spec = importlib.util.spec_from_file_location("icon_path", os.path.join(HERE, "icon-path.py"))
icon_path = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(icon_path)
HOME = os.path.expanduser("~")
DATA = [os.environ.get("XDG_DATA_HOME") or os.path.join(HOME, ".local/share")] + \
       (os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":")
CACHE = os.path.join(os.environ.get("XDG_RUNTIME_DIR") or "/tmp", "flamingo-search-icons")
SP = "org.gnome.desktop.search-providers"
MAX_ROWS = 5
IFACE = "org.gnome.Shell.SearchProvider2"

out_lock = threading.Lock()
bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
themes = icon_path.chain()
providers = []
latest = [0]


def say(obj):
    with out_lock:
        sys.stdout.write(json.dumps(obj) + "\n")
        sys.stdout.flush()


def gs(*args):
    try:
        return subprocess.run(["gsettings", *args], capture_output=True, text=True, timeout=3).stdout.strip()
    except Exception:
        return ""


def strv(key):
    return re.findall(r"'([^']*)'", gs("get", SP, key))


def icon_file(icon, size):
    if icon is None:
        return ""
    if isinstance(icon, Gio.FileIcon):
        return icon.get_file().get_path() or ""
    if isinstance(icon, Gio.ThemedIcon):
        for n in icon.get_names():
            p = icon_path.find(n, size, themes)
            if p:
                return p
    if isinstance(icon, Gio.BytesIcon):
        data = icon.get_bytes().get_data()
        os.makedirs(CACHE, exist_ok=True)
        p = os.path.join(CACHE, hashlib.sha1(data).hexdigest() + ".png")
        if not os.path.exists(p):
            with open(p, "wb") as f:
                f.write(data)
        return p
    return ""


def icon_data_file(v):
    # 'icon-data': (iiibiiay) width, height, rowstride, has alpha, bits, channels, pixels
    try:
        w, h, stride, alpha, bits, ch, px = v
        os.makedirs(CACHE, exist_ok=True)
        key = hashlib.sha1(bytes(px)).hexdigest()
        p = os.path.join(CACHE, key + ".png")
        if not os.path.exists(p):
            gi.require_version("GdkPixbuf", "2.0")
            from gi.repository import GdkPixbuf
            pb = GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(bytes(px)), GdkPixbuf.Colorspace.RGB, alpha, bits, w, h, stride)
            pb.savev(p, "png", [], [])
        return p
    except Exception:
        return ""


def load():
    order = strv("sort-order")
    disabled, enabled = strv("disabled"), strv("enabled")
    external_off = gs("get", SP, "disable-external") == "true"
    found = {}
    for d in DATA:
        for ini in sorted(glob.glob(os.path.join(d, "gnome-shell", "search-providers", "*.ini"))):
            cp = configparser.ConfigParser(interpolation=None, strict=False)
            try:
                cp.read(ini, encoding="utf-8")
                s = cp["Shell Search Provider"]
            except Exception:
                continue
            did = s.get("DesktopId", "")
            if not did or did in found:
                continue
            try:
                info = Gio.DesktopAppInfo.new(did)
            except TypeError:
                info = None
            if info is None or int(s.get("Version", "0") or 0) < 2:
                continue
            dd = s.get("DefaultDisabled", "false").lower() == "true"
            on = (did in enabled) if dd else (did not in disabled)
            if not on:
                continue
            # (Flamingo's own apps by their plain name, as GNOME's are:
            # Store and Files, not Flamingo Store and Flamingo Files)
            name = info.get_display_name()
            if did.startswith(("org.flamingo.", "io.github.nykouu.")) and name.startswith("Flamingo "):
                name = name[len("Flamingo "):]
            found[did] = {"id": did, "bus": s.get("BusName", ""), "path": s.get("ObjectPath", ""),
                          "name": name, "icon": icon_file(info.get_icon(), 32),
                          "autostart": s.get("AutoStart", "true").lower() != "false"}
    ids = sorted(found, key=lambda i: (order.index(i) if i in order else len(order), found[i]["name"].lower()))
    for k, i in enumerate(ids):
        found[i]["rank"] = k
    providers[:] = [] if external_off else [found[i] for i in ids]


def call(p, method, args, sig, timeout=5000):
    flags = Gio.DBusCallFlags.NONE if p["autostart"] else Gio.DBusCallFlags.NO_AUTO_START
    return bus.call_sync(p["bus"], p["path"], IFACE, method, args, GLib.VariantType(sig) if sig else None, flags, timeout, None)


def ask(p, terms, n):
    try:
        ids = call(p, "GetInitialResultSet", GLib.Variant("(as)", (terms,)), "(as)").unpack()[0]
        if n != latest[0] or not ids:
            return
        shown = ids[:MAX_ROWS]
        metas = call(p, "GetResultMetas", GLib.Variant("(as)", (shown,)), "(aa{sv})").unpack()[0]
        results = []
        for m in metas:
            icon = ""
            if "icon" in m:
                try:
                    icon = icon_file(Gio.Icon.deserialize(GLib.Variant.new_variant(GLib.Variant("v", m["icon"])).get_variant()), 24)
                except Exception:
                    icon = ""
            if not icon and "gicon" in m:
                try:
                    icon = icon_file(Gio.Icon.new_for_string(m["gicon"]), 24)
                except Exception:
                    icon = ""
            if not icon and "icon-data" in m:
                icon = icon_data_file(m["icon-data"])
            desc = (m.get("description") or "").split("\n")[0]
            results.append({"id": m.get("id", ""), "name": m.get("name", ""), "description": desc, "icon": icon})
        if n != latest[0] or not results:
            return
        say({"n": n, "rank": p["rank"], "provider": p["id"], "name": p["name"], "icon": p["icon"],
             "more": max(len(ids) - len(results), 0), "results": results})
    except GLib.Error as e:
        print("search-providers:", p["id"], e.message, file=sys.stderr, flush=True)


def search(q, n):
    terms = [t for t in q.split() if t]
    if not terms:
        say({"n": n, "done": True})
        return
    threads = [threading.Thread(target=ask, args=(p, terms, n), daemon=True) for p in list(providers)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(6)
    if n == latest[0]:
        say({"n": n, "done": True})


def main():
    load()
    for line in sys.stdin:
        try:
            msg = json.loads(line)
        except ValueError:
            continue
        if "q" in msg:
            latest[0] = msg.get("n", 0)
            threading.Thread(target=search, args=(msg["q"], latest[0]), daemon=True).start()
        elif "act" in msg:
            for p in providers:
                if p["id"] == msg["act"]:
                    try:
                        call(p, "ActivateResult", GLib.Variant("(sasu)", (msg.get("rid", ""), msg.get("terms", []), int(time.time()) & 0xffffffff)), None)
                    except GLib.Error as e:
                        print("search-providers: activate:", e.message, file=sys.stderr, flush=True)
        elif "launch" in msg:
            for p in providers:
                if p["id"] == msg["launch"]:
                    try:
                        call(p, "LaunchSearch", GLib.Variant("(asu)", (msg.get("terms", []), int(time.time()) & 0xffffffff)), None)
                    except GLib.Error as e:
                        print("search-providers: launch:", e.message, file=sys.stderr, flush=True)
        elif msg.get("reload"):
            load()


if __name__ == "__main__":
    main()
