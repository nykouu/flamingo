#!/usr/bin/env python3
"""Flamingo: the app menu's entries for Flamingo itself, in
~/.local/share/applications (written at each start of the shell, so they
follow the folder Flamingo lives in; changed only when they differ):

  org.flamingo.Settings.desktop   Flamingo Settings (also what gives its window
                                  its icon in the dash and the taskbar: the
                                  window's app id is org.flamingo.Settings)
  org.flamingo.Update.desktop     Update Flamingo: Settings on System › System Update

  python3 desktop-entries.py          write them
  python3 desktop-entries.py remove   take them away
"""
import os
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.environ.get("XDG_DATA_HOME") or os.path.join(os.path.expanduser("~"), ".local", "share")
APPS = os.path.join(DATA, "applications")
OPEN = os.path.join(HERE, "open-settings.py")

def quote(arg):
    """An Exec argument, quoted as the desktop entry spec asks (double quotes)."""
    if all(c.isalnum() or c in "/._-+" for c in arg):
        return arg
    return '"' + "".join("\\" + c if c in '"`$\\' else c for c in arg) + '"'


ENTRIES = {
    "org.flamingo.Settings.desktop": {
        "Name": "Flamingo Settings", "Comment": "Change the desktop’s settings",
        "Icon": os.path.join(ROOT, "icons", "apps", "org.gnome.Settings.svg"),
        "Exec": "python3 %s" % quote(OPEN), "Categories": "GTK;Settings;DesktopSettings;",
        "Keywords": "Preferences;Settings;Flamingo;", "StartupWMClass": "org.flamingo.Settings",
    },
    "org.flamingo.Update.desktop": {
        "Name": "Update Flamingo", "Comment": "Update the system, its apps and Flamingo",
        "Icon": os.path.join(ROOT, "icons", "apps", "org.gnome.Software.svg"),
        "Exec": "python3 %s update" % quote(OPEN), "Categories": "GTK;System;Settings;",
        "Keywords": "Update;Upgrade;Flamingo;System;",
    },
}


def text(keys):
    out = "[Desktop Entry]\n# Flamingo (tools/desktop-entries.py): written at each start of the shell\nType=Application\n"
    out += "".join("%s=%s\n" % kv for kv in keys.items())
    return out + "Terminal=false\n"


def main(a):
    for name, keys in ENTRIES.items():
        path = os.path.join(APPS, name)
        if a and a[0] == "remove":
            try:
                os.remove(path)
            except OSError:
                pass
            continue
        want = text(keys)
        try:
            if open(path).read() == want:
                continue
        except OSError:
            pass
        os.makedirs(APPS, exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w") as f:
            f.write(want)
        os.replace(tmp, path)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
