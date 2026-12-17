#!/usr/bin/env python3
"""Programs ask the desktop portal for their file dialogs, so that the file
manager chosen in Settings › Apps › Default Apps › Files shows them, and not
each toolkit its own.

  file-picker.py apply     set up while such a file manager is chosen (the
                           FileChooser of the user's portals.conf, written by
                           tools/apps-panel.py), taken out while none is
  file-picker.py remove    taken out

Run when the shell starts and when the file manager is chosen. What it sets:

- PLASMA_INTEGRATION_USE_PORTAL=1: KDE's platform theme (plasma-integration,
  kdeplatformtheme.cpp) gives Qt programs the portal's file dialog instead of
  KDE's own.
- GTK_USE_PORTAL=1: GTK 3's GtkFileChooserNative (WebKitGTK, Tauri…) asks the
  portal, as GTK 4 and Chromium do by themselves.

both in ~/.config/environment.d (every session) and pleamar-wm's
uwsm/env-pleamar, read at login, and in the running session's systemd, for
what is started from now on.

- Firefox and its kin read GTK_USE_PORTAL too, for more than file dialogs:
  with it they look for extensions' helper programs (KeePassXC, Plasma
  Integration…) through a portal xdg-desktop-portal does not have, and those
  extensions stop working (NativeMessaging.sys.mjs), and open links and find
  the location in another way. Those are kept as they are without it, in each
  profile's user.js; their file dialogs are the portal's anyway. Not in
  Flatpak's, which need their portals, nor where the user set one.

Not reached by any of it: GTK 3 programs that build a GtkFileChooserDialog of
their own, Qt programs that bring their own Qt without KDE's theme, Java's,
Wine's and Steam's.
"""
import os
import re
import subprocess
import sys

HOME = os.path.expanduser("~")
CONF = os.environ.get("XDG_CONFIG_HOME") or os.path.join(HOME, ".config")
MARK = "Flamingo: file dialogs (tools/file-picker.py)"
ENV = {"GTK_USE_PORTAL": "1", "PLASMA_INTEGRATION_USE_PORTAL": "1"}
ENVD = os.path.join(CONF, "environment.d", "91-flamingo-file-picker.conf")
UWSM = os.path.join(CONF, "uwsm", "env-pleamar")
PREFS = ["widget.use-xdg-desktop-portal." + k for k in ("native-messaging", "native-messaging-proxy", "open-uri", "location")]
BROWSERS = [os.path.join(HOME, d) for d in (".mozilla/firefox", ".zen", ".librewolf", ".floorp", ".waterfox", ".thunderbird")] + \
           [os.path.join(CONF, d) for d in ("mozilla/firefox", "zen", "librewolf/librewolf", "floorp", "waterfox", "thunderbird")]


def read(path):
    try:
        with open(path) as f:
            return f.read()
    except OSError:
        return None


def write(path, text):
    """Where it differs: True when it was written"""
    if read(path) == text:
        return False
    path = os.path.realpath(path)           # (a link into dotfiles stays one)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".part", "w") as f:
        f.write(text)
    if os.path.exists(path):
        os.chmod(path + ".part", os.stat(path).st_mode & 0o777)
    os.replace(path + ".part", path)
    return True


def chosen():
    """A file manager with file dialogs of its own is the portal's"""
    for desk in ("kde", "pleamar"):
        m = re.search(r"(?m)^org\.freedesktop\.impl\.portal\.FileChooser=([^;\s]+)",
                      read(os.path.join(CONF, "xdg-desktop-portal", desk + "-portals.conf")) or "")
        if m and m.group(1) not in ("gtk", "kde", "none"):
            return True
    return False


def profiles():
    out = []
    for root in BROWSERS:
        for sec in re.split(r"(?m)^(?=\[)", read(os.path.join(root, "profiles.ini")) or ""):
            path = re.search(r"(?m)^Path=(.+)$", sec)
            if sec.startswith("[Profile") and path:
                rel = not re.search(r"(?m)^IsRelative=0", sec)
                d = os.path.join(root, path.group(1).strip()) if rel else path.group(1).strip()
                if os.path.isdir(d) and d not in out:
                    out.append(d)
    return out


def browsers(on):
    for prof in profiles():
        path = os.path.join(prof, "user.js")
        text = read(path)
        kept = "".join(l for l in (text or "").splitlines(True) if MARK not in l)
        if on:
            theirs = kept + (read(os.path.join(prof, "prefs.js")) or "")
            # (0, ours from before, is in prefs.js too; any other value is the user's)
            lines = ['user_pref("%s", 0); // %s\n' % (p, MARK) for p in PREFS
                     if not re.search(r'(?m)^\s*user_pref\("%s",\s*[1-9]' % re.escape(p), theirs)
                     and '"%s"' % p not in kept]
            kept += ("\n" if kept and not kept.endswith("\n") else "") + "".join(lines)
        if kept != (text or ""):
            write(path, kept)
        if not on and text and MARK in text:
            # (what user.js said stays in prefs.js: 2, as they come)
            p = os.path.join(prof, "prefs.js")
            if not os.path.islink(os.path.join(prof, "lock")):      # (it is not running)
                was = read(p)
                if was:
                    write(p, "".join(l for l in was.splitlines(True)
                                     if not any(l.startswith('user_pref("%s", 0)' % k) for k in PREFS)))


def uwsm(on):
    text = read(UWSM)
    kept = "".join(l for l in (text or "").splitlines(True) if MARK not in l)
    if on:
        # (only where pleamar-wm's session has that file or folder)
        if text is None and not os.path.isdir(os.path.dirname(UWSM)):
            return
        kept += ("\n" if kept and not kept.endswith("\n") else "") + \
            "".join("export %s=%s  # %s\n" % (k, v, MARK) for k, v in ENV.items())
    if kept != (text or ""):
        write(UWSM, kept)


def session(on):
    """The running session's, for what systemd and D-Bus start from now on"""
    q = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL, "timeout": 10}
    try:
        has = set(subprocess.run(["systemctl", "--user", "show-environment"], capture_output=True, text=True, timeout=10).stdout.splitlines())
        if on and not {"%s=%s" % kv for kv in ENV.items()} <= has:
            subprocess.run(["systemctl", "--user", "set-environment"] + ["%s=%s" % kv for kv in ENV.items()], **q)
        elif not on and any("%s=%s" % kv in has for kv in ENV.items()):
            subprocess.run(["systemctl", "--user", "unset-environment"] + list(ENV), **q)
    except (OSError, subprocess.SubprocessError):
        pass


def main(a):
    if a not in (["apply"], ["remove"]):
        print(__doc__, file=sys.stderr)
        return 2
    on = a == ["apply"] and chosen()
    was = os.path.exists(ENVD)
    if not on and not was:
        return 0                            # (nothing of ours)
    if on:
        browsers(True)                      # (before the variable they read)
        write(ENVD, "# %s\n%s" % (MARK, "".join("%s=%s\n" % kv for kv in ENV.items())))
    else:
        os.remove(ENVD)
    uwsm(on)
    session(on)
    if not on:
        browsers(False)
    if on != was:
        print("file-picker: " + ("on" if on else "off"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
