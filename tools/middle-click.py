#!/usr/bin/env python3
"""Flamingo: what the middle button does — paste the primary selection
(GNOME's default) or autoscroll.

  python3 middle-click.py paste | autoscroll
  python3 middle-click.py current        prints paste or autoscroll

GNOME's own switch is org.gnome.desktop.interface gtk-enable-primary-paste
(GNOME Tweaks' "Middle Click Paste"): GTK programs follow it. Autoscroll is a
browser's own feature, so Firefox's profiles (and those of other Gecko
browsers: LibreWolf, Zen, Floorp, Waterfox, their Flatpaks) get two lines in
their user.js, which the browser reads when it starts:
  user_pref("middlemouse.paste", …);  user_pref("general.autoScroll", …);
Only those lines (marked "Flamingo") are written; the rest is left alone.
"""
import glob
import os
import subprocess
import sys

HOME = os.path.expanduser("~")
MARK = "// Flamingo: Settings › Mouse & Touchpad › Middle Click"
ROOTS = [".mozilla/firefox", ".config/mozilla/firefox", ".librewolf", ".zen", ".floorp", ".waterfox",
         ".var/app/*/.mozilla/firefox", ".var/app/*/.librewolf", ".var/app/*/.zen", ".var/app/*/.floorp",
         ".var/app/*/config/mozilla/firefox"]


def profiles():
    out = set()
    for r in ROOTS:
        for prefs in glob.glob(os.path.join(HOME, r, "*", "prefs.js")):
            out.add(os.path.dirname(prefs))
    return sorted(out)


def write_user_js(profile, paste):
    path = os.path.join(profile, "user.js")
    try:
        lines = open(path).read().splitlines()
    except OSError:
        lines = []
    keep = [l for l in lines if MARK not in l]
    keep.append('user_pref("middlemouse.paste", %s); %s' % ("true" if paste else "false", MARK))
    keep.append('user_pref("general.autoScroll", %s); %s' % ("false" if paste else "true", MARK))
    with open(path + ".tmp", "w") as f:
        f.write("\n".join(keep) + "\n")
    os.replace(path + ".tmp", path)


def main(argv):
    mode = argv[1] if len(argv) > 1 else "current"
    if mode == "current":
        r = subprocess.run(["gsettings", "get", "org.gnome.desktop.interface", "gtk-enable-primary-paste"],
                           capture_output=True, text=True)
        print("autoscroll" if r.stdout.strip() == "false" else "paste")
        return 0
    if mode not in ("paste", "autoscroll"):
        print("usage: middle-click.py paste | autoscroll | current", file=sys.stderr)
        return 2
    paste = mode == "paste"
    subprocess.run(["gsettings", "set", "org.gnome.desktop.interface", "gtk-enable-primary-paste",
                    "true" if paste else "false"], capture_output=True)
    n = 0
    for p in profiles():
        try:
            write_user_js(p, paste)
            n += 1
        except OSError:
            pass
    print("%s (%d browser profiles)" % (mode, n))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
