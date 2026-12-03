#!/usr/bin/env python3
"""Flamingo: the other users' sessions, for the end-session dialog's "Other
users are logged in" (endSessionDialog.js _loadSessions): logind's sessions
of class user, not closing, not this one; at most five. JSON: [{label}].
A remote one is "Name (remote)", a console one "Name (console)", else the
user name, as GNOME labels them."""
import json, os, pwd, subprocess

def show(sid):
    out = subprocess.run(["loginctl", "show-session", sid, "-p", "Class", "-p", "State", "-p", "Type",
                          "-p", "Remote", "-p", "Name", "-p", "Id"], capture_output=True, text=True).stdout
    return dict(l.split("=", 1) for l in out.splitlines() if "=" in l)

def main():
    me = os.environ.get("XDG_SESSION_ID", "")
    try:
        ids = [l.split()[0] for l in subprocess.run(["loginctl", "list-sessions", "--no-legend"],
               capture_output=True, text=True, timeout=5).stdout.splitlines() if l.strip()]
    except Exception:
        ids = []
    out = []
    for sid in ids:
        p = show(sid)
        if p.get("Class") != "user" or p.get("State") == "closing" or p.get("Id") == me or sid == me:
            continue
        name = p.get("Name", "")
        try:
            real = (pwd.getpwnam(name).pw_gecos or "").split(",")[0] or name
        except KeyError:
            real = name
        if p.get("Remote") == "yes":
            label = "%s (remote)" % real
        elif p.get("Type") == "tty":
            label = "%s (console)" % real
        else:
            label = name
        out.append({"label": label})
        if len(out) == 5:
            break
    print(json.dumps(out))

if __name__ == "__main__":
    main()
