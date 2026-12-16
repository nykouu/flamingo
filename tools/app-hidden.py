#!/usr/bin/env python3
"""Which programs the launchers must not list, and which of two entries with
one id counts (logic/applist.luau).

A .desktop file in the user's folder stands for every other of its name, and
one that says NoDisplay=true or Hidden=true takes the program out of the menus:
what a menu editor writes to remove an entry (the desktop entry
specification, "File naming"). pleamar 0.8's `apps` leaves the hidden file out
and then lists the system's of the same id, and both of two that are shown
(docs/pleamar-workarounds.md).

  app-hidden.py    JSON: {"hidden": ["org.kde.kate"], "first": {"drwrap": "DRWrap"}}
                   (first: the Name of the one that counts, where there are more)
"""
import json, os, sys

HOME = os.path.expanduser("~")


def entry(path):
    """(Name, hidden) of a file's [Desktop Entry], or None."""
    name, hidden, here = "", False, False
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            for line in f:
                s = line.strip()
                if s.startswith("["):
                    if here:
                        break
                    here = s == "[Desktop Entry]"
                elif here and "=" in s:
                    k, v = (x.strip() for x in s.split("=", 1))
                    if k == "Name":
                        name = v
                    elif k in ("NoDisplay", "Hidden") and v.lower() in ("true", "1"):
                        hidden = True
    except OSError:
        return None
    return name, hidden


def main():
    dirs = [os.environ.get("XDG_DATA_HOME") or os.path.join(HOME, ".local", "share")]
    dirs += (os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":")
    seen, hidden, first = {}, [], {}
    done = set()
    for d in dirs:
        root = os.path.join(d, "applications")
        if not d or os.path.realpath(root) in done:
            continue
        done.add(os.path.realpath(root))
        for at, _, files in os.walk(root, followlinks=True):
            for n in files:
                if not n.endswith(".desktop"):
                    continue
                path = os.path.join(at, n)
                # (its id: the path under the folder, "/" made "-"; pleamar
                # names one by its file alone, so both are said)
                whole = os.path.relpath(path, root)[:-8].replace(os.sep, "-")
                for i in {whole, n[:-8]}:
                    if i in seen:
                        if not seen[i][1]:
                            first[i] = seen[i][0]
                        continue
                    e = entry(path)
                    if e is None:
                        continue
                    seen[i] = e
                    if e[1]:
                        hidden.append(i)
    print(json.dumps({"hidden": sorted(hidden), "first": first}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
