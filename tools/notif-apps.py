#!/usr/bin/env python3
"""Flamingo Settings › Notifications: the apps to list, as
gnome-control-center's cc-notifications-panel.c finds them: the ones in
org.gnome.desktop.notifications application-children (gnome-shell, and
Flamingo, add every app that sends one) and the ones whose .desktop file says
X-GNOME-UsesNotifications=true; only apps with a .desktop file, by name.

  python3 notif-apps.py     ID<tab>NAME<tab>ICON_FILE<tab>ENABLE(1/0), one a line
"""
import configparser
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import importlib.util
_spec = importlib.util.spec_from_file_location("icon_path", os.path.join(os.path.dirname(os.path.abspath(__file__)), "icon-path.py"))
icon_path = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(icon_path)

HOME = os.path.expanduser("~")
DATA = [os.environ.get("XDG_DATA_HOME") or os.path.join(HOME, ".local/share")] + \
       (os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":")
SCHEMA = "org.gnome.desktop.notifications"


def gs(*args):
    try:
        return subprocess.run(["gsettings", *args], capture_output=True, text=True, timeout=3).stdout.strip()
    except Exception:
        return ""


def canon(desktop_id):
    return re.sub(r"[^a-z0-9-]", "-", desktop_id.removesuffix(".desktop").lower())


def desktop_files():
    seen = {}
    for d in DATA:
        apps = os.path.join(d, "applications")
        if not os.path.isdir(apps):
            continue
        for root, _dirs, files in os.walk(apps):
            for f in files:
                if not f.endswith(".desktop"):
                    continue
                rel = os.path.relpath(os.path.join(root, f), apps).replace(os.sep, "-")
                if rel not in seen:
                    seen[rel] = os.path.join(root, f)
    return seen


def main():
    children = re.findall(r"'([^']*)'", gs("get", SCHEMA, "application-children"))
    themes = icon_path.chain()
    rows = {}
    for did, path in desktop_files().items():
        cp = configparser.ConfigParser(interpolation=None, strict=False)
        try:
            cp.read(path, encoding="utf-8")
            e = cp["Desktop Entry"]
        except Exception:
            continue
        if e.get("NoDisplay", "false") == "true" or e.get("Hidden", "false") == "true":
            continue
        cid = canon(did)
        if cid not in children and e.get("X-GNOME-UsesNotifications", "false").lower() != "true":
            continue
        if cid in rows:
            continue
        rows[cid] = (e.get("Name", cid), e.get("Icon", ""))
    out = []
    for cid, (name, icon) in rows.items():
        path = f"{SCHEMA}.application:/org/gnome/desktop/notifications/application/{cid}/"
        enable = gs("get", path, "enable") != "false"
        out.append((name.lower(), cid, name, icon_path.find(icon, 32, themes) if icon else "", enable))
    for _, cid, name, icon, enable in sorted(out):
        print(f"{cid}\t{name}\t{icon}\t{1 if enable else 0}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
