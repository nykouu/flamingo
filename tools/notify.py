#!/usr/bin/env python3
"""Flamingo: a notification from the shell's own parts (the Pomodoro).

  python3 notify.py APP ICON TITLE BODY
"""
import shutil
import subprocess
import sys

if __name__ == "__main__" and len(sys.argv) >= 5 and shutil.which("notify-send"):
    app, icon, title, body = sys.argv[1:5]
    subprocess.run(["notify-send", "--app-name=" + app, "--icon=" + icon, title, body])
