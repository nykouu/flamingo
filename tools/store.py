#!/usr/bin/env python3
"""Flamingo: the app store (GNOME Software's place) — whichever one is chosen.

Settings › Apps › Default Apps › Store chooses it; it is kept as the desktop
keeps every default app: the handler of appstream:// links (and of Flatpak's
.flatpakref / .flatpakrepo files, when the store opens them), so a link to an
app in a web page goes to the same store. Everything in Flamingo that opened
GNOME Software (App Details, the start menu's Software) asks this tool.

  store.py list           JSON: {"apps": [{id, name, icon}], "cur": index or -1}
  store.py set ID         that store the default
  store.py current        JSON: {id, name, exec} of the store in use, or {}
  store.py launch         opens the store
  store.py details APPID  opens the store at that app (appstream://APPID)
"""

import json
import sys

import gi
gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib

SCHEME = "x-scheme-handler/appstream"
EXTRA = ["application/vnd.flatpak.ref", "application/vnd.flatpak.repo", "x-scheme-handler/flatpak"]
# when nothing is chosen: Flamingo Store, GNOME Software, then the usual ones
KNOWN = ["org.flamingo.Store.desktop", "org.gnome.Software.desktop", "io.github.kolunmi.Bazaar.desktop", "org.kde.discover.desktop",
         "org.manjaro.pamac.manager.desktop", "io.github.flattool.Warehouse.desktop"]


def stores():
    """Apps that open appstream:// links, or say they are System apps that manage packages."""
    seen, out = set(), []
    for a in Gio.AppInfo.get_all_for_type(SCHEME):
        if a.should_show() and a.get_id() not in seen:
            seen.add(a.get_id()); out.append(a)
    for a in Gio.AppInfo.get_all():
        cats = (a.get_categories() or "").split(";") if hasattr(a, "get_categories") else []
        # (game launchers and other apps' own launchers say PackageManager too,
        # for their games or their models: Lutris, Prism, ArtCraft; a store
        # is a System app as well)
        if "PackageManager" in cats and "System" in cats and "Game" not in cats and a.should_show() and a.get_id() not in seen:
            seen.add(a.get_id()); out.append(a)
    out.sort(key=lambda a: a.get_display_name().lower())
    return out


def current():
    apps = stores()
    by_id = {a.get_id(): a for a in apps}
    d = Gio.AppInfo.get_default_for_type(SCHEME, False)
    if d and d.get_id() in by_id:
        return by_id[d.get_id()]
    for k in KNOWN:
        if k in by_id:
            return by_id[k]
    return apps[0] if apps else None


def icon_name(info):
    ic = info.get_icon()
    if ic is None:
        return ""
    try:
        n = ic.get_names()
        return n[0] if n else ""
    except AttributeError:
        return ic.to_string() or ""


def opens_links(info):
    return SCHEME in (info.get_supported_types() or [])


def detached(fn):
    """Runs fn in a grandchild of its own session, and returns at once: the
    store outlives this tool and whatever ran it (Settings' `run` ends what
    its command leaves in its process group; the store's dev launcher builds
    first, so it is still there when this tool has returned)."""
    import os
    pid = os.fork()
    if pid > 0:
        os.waitpid(pid, 0)
        return 0
    os.setsid()
    if os.fork() > 0:
        os._exit(0)
    try:
        fn()
    finally:
        os._exit(0)


def main(a):
    cmd = a[0] if a else "current"
    if cmd == "list":
        apps = stores()
        cur = current()
        idx = next((i for i, x in enumerate(apps) if cur and x.get_id() == cur.get_id()), -1)
        print(json.dumps({"apps": [{"id": x.get_id(), "name": x.get_display_name(), "icon": icon_name(x)} for x in apps],
                          "cur": idx}))
        return 0
    if cmd == "set" and len(a) > 1:
        info = next((x for x in stores() if x.get_id() == a[1]), None)
        if info is None:
            return 1
        try:
            info.set_as_default_for_type(SCHEME)
        except GLib.Error:
            pass
        for t in EXTRA:
            if t in (info.get_supported_types() or []):
                try:
                    info.set_as_default_for_type(t)
                except GLib.Error:
                    pass
        return 0
    cur = current()
    if cmd == "current":
        print(json.dumps({"id": cur.get_id(), "name": cur.get_display_name(), "exec": cur.get_commandline() or ""} if cur else {}))
        return 0
    if cur is None:
        print("no app store is installed", file=sys.stderr)
        return 1
    if cmd == "launch":
        return detached(lambda: cur.launch([], None))
    if cmd == "details" and len(a) > 1:
        # the component ID: an app's desktop ID without .desktop (Flatpak's too)
        cid = a[1][:-8] if a[1].endswith(".desktop") else a[1]
        if opens_links(cur):
            return detached(lambda: cur.launch_uris(["appstream://" + cid], None))
        # a store that takes no links: opened, at least
        return detached(lambda: cur.launch([], None))
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
