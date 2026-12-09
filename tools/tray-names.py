#!/usr/bin/env python3
"""Flamingo: names for the tray's items (Quick Settings › Background Apps,
the top bar's and the taskbar's tray). Many programs give their
StatusNotifierItem no Title, and an Id such as "Claude_status_icon_1" or
"chrome_status_icon_1" (Electron, GTK's status icons); GNOME's Background
Apps names the program instead. This asks the session's
StatusNotifierWatcher for its items and, for each, prints the name of the
program behind it:

  the .desktop entry of the process that owns the item on the bus (a
  Flatpak's own app id; else the entry whose Exec, TryExec or
  StartupWMClass is the program), else the tooltip's heading, else the
  Id without its "_status_icon_N" ending, else the process's name.

  tray-names.py      prints {"<Id>": "<name>", …} as one line of JSON
"""
import configparser
import glob
import json
import os
import re
import sys

from gi.repository import Gio, GLib

bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)


def get(name, path, iface, prop):
    try:
        return bus.call_sync(name, path, "org.freedesktop.DBus.Properties", "Get",
                             GLib.Variant("(ss)", (iface, prop)), GLib.VariantType("(v)"),
                             Gio.DBusCallFlags.NONE, 1500, None).unpack()[0]
    except GLib.Error:
        return None


def pid_of(name):
    try:
        return bus.call_sync("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus",
                             "GetConnectionUnixProcessID", GLib.Variant("(s)", (name,)), GLib.VariantType("(u)"),
                             Gio.DBusCallFlags.NONE, 1500, None).unpack()[0]
    except GLib.Error:
        return 0


def data_dirs():
    home = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    dirs = [home] + (os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":")
    dirs += [os.path.expanduser("~/.local/share/flatpak/exports/share"), "/var/lib/flatpak/exports/share"]
    return list(dict.fromkeys(d for d in dirs if d))


_ENTRIES = None


def entries():
    """Every .desktop entry: (file id, Name, the programs it names, its window class)"""
    global _ENTRIES
    if _ENTRIES is not None:
        return _ENTRIES
    out, seen = [], set()
    for d in data_dirs():
        for f in glob.glob(os.path.join(d, "applications", "**", "*.desktop"), recursive=True):
            fid = os.path.basename(f)
            if fid in seen:
                continue
            seen.add(fid)
            c = configparser.RawConfigParser(strict=False, interpolation=None)
            try:
                c.read(f, encoding="utf-8")
                e = c["Desktop Entry"]
            except Exception:
                continue
            if e.get("NoDisplay", "").lower() == "true" or e.get("Type", "Application") != "Application":
                continue
            progs = set()
            for k in ("Exec", "TryExec"):
                v = e.get(k, "")
                for tok in v.split():
                    if tok.startswith("%") or "=" in tok and not tok.startswith("/"):
                        continue
                    b = os.path.basename(tok.strip('"'))
                    if b in ("env", "flatpak", "sh", "bash"):
                        continue
                    progs.add(b.lower())
                    break
            out.append((fid[:-8], e.get("Name", ""), progs, e.get("StartupWMClass", "").lower()))
    _ENTRIES = out
    return out


def flatpak_app(pid):
    try:
        info = open("/proc/%d/root/.flatpak-info" % pid).read()
    except OSError:
        return ""
    m = re.search(r"(?m)^name=(.+)$", info)
    return m.group(1).strip() if m else ""


def program_name(pid, sid):
    """The .desktop Name of the program with this process, or ''"""
    if not pid:
        return ""
    app = flatpak_app(pid)
    if app:
        for fid, name, _, _ in entries():
            if fid == app:
                return name
    names = set()
    try:
        names.add(os.path.basename(os.readlink("/proc/%d/exe" % pid)).lower())
    except OSError:
        pass
    try:
        argv = open("/proc/%d/cmdline" % pid, "rb").read().split(b"\0")
        if argv and argv[0]:
            names.add(os.path.basename(argv[0].decode(errors="ignore")).lower())
    except OSError:
        pass
    try:
        names.add(open("/proc/%d/comm" % pid).read().strip().lower())
    except OSError:
        pass
    base = re.sub(r"_status_icon_\d+$", "", sid or "").lower()
    names.discard("")
    for fid, name, progs, wm in entries():
        if names & progs or (base and (wm == base or fid.lower() == base or fid.lower().endswith("." + base))):
            return name
    return ""


def tidy(sid):
    s = re.sub(r"_status_icon_\d+$", "", sid or "")
    s = re.sub(r"-\d+(-\d+)?$", "", s)
    if not s or s.lower() in ("chrome", "chromium", "electron", "status_icon"):
        return ""
    return s.replace("_", " ").replace("-", " ").strip()


def main():
    items = get("org.kde.StatusNotifierWatcher", "/StatusNotifierWatcher", "org.kde.StatusNotifierWatcher",
                "RegisteredStatusNotifierItems") or []
    out = {}
    for it in items:
        svc, _, path = it.partition("/")
        path = "/" + path if path else "/StatusNotifierItem"
        sid = get(svc, path, "org.kde.StatusNotifierItem", "Id") or ""
        if not sid or sid in out:
            continue
        pid = pid_of(svc)
        name = program_name(pid, sid)
        if not name:
            tip = get(svc, path, "org.kde.StatusNotifierItem", "ToolTip")
            if isinstance(tip, tuple) and len(tip) >= 3 and tip[2]:
                name = str(tip[2])
        if not name:
            name = tidy(sid)
        if not name and pid:
            try:
                name = open("/proc/%d/comm" % pid).read().strip()
            except OSError:
                pass
        if name:
            out[sid] = name
    print(json.dumps(out), flush=True)


if __name__ == "__main__":
    sys.exit(main())
