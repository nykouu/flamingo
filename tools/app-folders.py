#!/usr/bin/env python3
"""Flamingo: the app grid's folders, kept in ~/.config/flamingo/app-folders.json
(GNOME keeps them in org.gnome.desktop.app-folders, a schema not installed
here; the same shape: each folder a name, the categories whose apps it takes,
the apps put in it by hand, and the ones taken out of it).

  python3 app-folders.py get      the folders as JSON, or null before any were made
  python3 app-folders.py set      the folders, as JSON on the input, written whole
"""
import json
import os
import sys

PATH = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "flamingo", "app-folders.json")

if len(sys.argv) > 1 and sys.argv[1] == "set":
    data = json.loads(sys.stdin.read() or "[]")
    os.makedirs(os.path.dirname(PATH), exist_ok=True)
    with open(PATH + ".tmp", "w") as f:
        json.dump(data, f, indent=1)
    os.replace(PATH + ".tmp", PATH)
    print("ok")
else:
    try:
        print(json.dumps(json.load(open(PATH))))
    except (OSError, ValueError):
        print("null")
