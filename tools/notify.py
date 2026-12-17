#!/usr/bin/env python3
"""Flamingo: a notification from the shell's own parts (the screenshot tool,
the Color Picker, the screen recorder, the Pomodoro).

  python3 notify.py APP ICON TITLE BODY

None while Settings › Notifications › Other Notifications is off
(settings.conf other_notifications). What tells that something failed does
not go through here: it shows either way.
"""
import os
import shutil
import subprocess
import sys


def wanted():
    conf = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    try:
        with open(os.path.join(conf, "flamingo", "settings.conf")) as f:
            return not any(line.strip() == "other_notifications=0" for line in f)
    except OSError:
        return True


def send(app, icon, title, body):
    """Not waited for: the caller goes on"""
    if wanted() and shutil.which("notify-send"):
        subprocess.Popen(["notify-send", "--app-name=" + app, "--icon=" + icon, title, body], start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


if __name__ == "__main__" and len(sys.argv) >= 5:
    send(*sys.argv[1:5])
