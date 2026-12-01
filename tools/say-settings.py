#!/usr/bin/env python3
"""Flamingo: say something to the running Flamingo Settings (pleamar --say).

Settings answers as `flamingo-settings` (--answer-as). Its socket is in the
pleamar folder of the session that started it, which is not always the one
the shell's logic has in PLEAMAR_SOCKETS (programs the window manager starts
get their own), so it is looked for in every pleamar folder of XDG_RUNTIME_DIR.

  python3 say-settings.py "fact st.page 3" "fact st.sub false"
exits 0 when Settings heard it, 1 when no Settings is running.
"""
import glob
import os
import subprocess
import sys

NAME = "flamingo-settings"
run_dir = os.environ.get("XDG_RUNTIME_DIR") or "/run/user/%d" % os.getuid()
socks = sorted(glob.glob(os.path.join(run_dir, "pleamar*", NAME + ".sock")), key=os.path.getmtime, reverse=True)
for s in socks:
    env = dict(os.environ, PLEAMAR_SOCKETS=os.path.dirname(s))
    r = subprocess.run(["pleamar", "--say", NAME] + sys.argv[1:], env=env, capture_output=True, text=True)
    if r.returncode == 0:
        sys.exit(0)
sys.exit(1)
