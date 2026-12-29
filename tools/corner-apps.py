#!/usr/bin/env python3
"""Settings › Appearance › Advanced Layout Settings › General › Windows ›
Square Corners: the programs whose windows keep their corners square (the
rounded corners of parts/wm/windows.plm on Flamingo Desktop and of
kwin/native/flamingo-glass on Flamingo Plasma left out for them).

  corner-apps.py list         the installed programs, as JSON:
                              [{"id", "name", "keys", "out"}], by name
                              (out: chosen, settings.conf square_corners)
  corner-apps.py keys ID,…    the names their windows go by, for those
                              programs (comma-separated, lower case)

A window is matched by the names it gives itself, which are not always its
.desktop file's: its id (org.gimp.GIMP), that id's last part, the entry's
StartupWMClass and its command's name. Windows of programs without a
.desktop file can't be chosen here.
"""
import configparser
import json
import shlex
import os
import sys


def data_dirs():
    home = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    rest = (os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":")
    # (Flatpak's, where they are not named already)
    rest += [os.path.expanduser("~/.local/share/flatpak/exports/share"), "/var/lib/flatpak/exports/share"]
    seen, out = set(), []
    for d in [home] + rest:
        if d and d not in seen:
            seen.add(d)
            out.append(d)
    return out


def entries():
    found = {}
    for d in data_dirs():
        top = os.path.join(d, "applications")
        for root, _, files in os.walk(top):
            for f in files:
                if not f.endswith(".desktop"):
                    continue
                rel = os.path.relpath(os.path.join(root, f), top)
                did = rel[:-8].replace(os.sep, "-")
                if did in found:
                    continue        # (the first folder's wins, as XDG says)
                found[did] = os.path.join(root, f)
    return found


def read(path):
    c = configparser.ConfigParser(interpolation=None, strict=False)
    c.optionxform = str
    try:
        c.read(path, encoding="utf-8")
        return c["Desktop Entry"]
    except Exception:
        return None


def exe_of(e):
    # (as the desktop entry spec splits it: Exec="/path/to/prog" --x, quoted,
    # gave the name `prog"`, which KWin's config was refused)
    try:
        exe = shlex.split(e.get("Exec") or "")
    except ValueError:
        exe = (e.get("Exec") or "").replace('"', " ").split()
    # (env VAR=… prog: the program's own name)
    while exe and (exe[0] == "env" or "=" in exe[0]):
        exe = exe[1:]
    return os.path.basename(exe[0]).lower() if exe else ""


def keys_of(did, e, shared):
    k = {did.lower(), did.split(".")[-1].lower()}
    wm = (e.get("StartupWMClass") or "").strip()
    if wm:
        k.add(wm.lower())
    # (its command, unless other programs start through it too: SteamVR's
    # is steam's, and leaving it out would leave Steam out)
    exe = exe_of(e)
    if exe and exe not in shared:
        k.add(exe)
    # (only what kwinrc's key can carry: tools/lite-windows.py refuses the rest)
    return sorted(x for x in k if x and all(c.isalnum() or c in "._-" for c in x))


def programs():
    shown = []
    for did, path in entries().items():
        e = read(path)
        if e is None or e.get("Type", "Application") != "Application":
            continue
        if e.get("NoDisplay", "false").lower() == "true" or e.get("Hidden", "false").lower() == "true":
            continue
        shown.append((did, e))
    count = {}
    for _, e in shown:
        x = exe_of(e)
        count[x] = count.get(x, 0) + 1
    shared = {x for x, n in count.items() if n > 1} | {"flatpak", "sh", "bash", "env", "snap", "gtk-launch", "xdg-open"}
    out = []
    for did, e in shown:
        out.append({"id": did, "name": e.get("Name") or did, "keys": keys_of(did, e, shared)})
    out.sort(key=lambda p: (p["name"].lower(), p["id"]))
    return out


CONF = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "flamingo", "settings.conf")


def chosen():
    """settings.conf's square_corners: the programs' ids, commas between"""
    try:
        with open(CONF) as f:
            for line in f:
                if line.startswith("square_corners="):
                    return set(x for x in line.split("=", 1)[1].strip().split(",") if x and x != "-")
    except OSError:
        pass
    return set()


def main():
    if len(sys.argv) >= 2 and sys.argv[1] == "list":
        out = chosen()
        print(json.dumps([dict(p, out=p["id"] in out) for p in programs()]))
    elif len(sys.argv) >= 2 and sys.argv[1] == "keys":
        want = set(x for x in (sys.argv[2] if len(sys.argv) > 2 else "").split(",") if x and x != "-")
        keys = set()
        for p in programs():
            if p["id"] in want:
                keys.update(p["keys"])
        print(",".join(sorted(keys)))
    else:
        print(__doc__, file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
