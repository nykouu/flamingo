#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""An account's real name and picture, as GNOME's user widget shows them.

  user-face.py USER     prints two lines: the real name (else USER) and the
                        picture's path (else an empty line)

The picture is AccountsService's (its IconFile, over D-Bus: what GNOME's
and KDE's account settings set, KDE's stock avatars in /usr/share included),
else the copy in /var/lib/AccountsService/icons, else ~/.face.
"""
import os
import pwd
import re
import subprocess
import sys


def accounts_icon(user):
    def call(*args):
        try:
            return subprocess.run(["gdbus", "call", "--system", "--dest", "org.freedesktop.Accounts"] + list(args),
                                  capture_output=True, text=True, timeout=3).stdout
        except (OSError, subprocess.SubprocessError):
            return ""
    out = call("--object-path", "/org/freedesktop/Accounts", "--method", "org.freedesktop.Accounts.FindUserByName", user)
    m = re.search(r"objectpath '([^']+)'", out)
    if not m:
        return ""
    out = call("--object-path", m.group(1), "--method", "org.freedesktop.DBus.Properties.Get",
               "org.freedesktop.Accounts.User", "IconFile")
    m = re.search(r"<'(.*)'>", out)
    return m.group(1) if m else ""


def main():
    if len(sys.argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    user = sys.argv[1]
    try:
        p = pwd.getpwnam(user)
        name, home = p.pw_gecos.split(",")[0] or user, p.pw_dir
    except KeyError:
        name, home = user, ""
    print(name)
    for f in (accounts_icon(user), "/var/lib/AccountsService/icons/" + user, os.path.join(home, ".face") if home else ""):
        if f and os.path.isfile(f) and os.access(f, os.R_OK) and os.path.getsize(f) > 0:
            print(f)
            return 0
    print("")
    return 0


if __name__ == "__main__":
    sys.exit(main())
