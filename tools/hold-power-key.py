#!/usr/bin/env python3
"""Flamingo: hold logind's handle-power-key inhibitor while the shell runs,
so the power button does what Settings › Power says (the shell does it)
instead of logind powering off. GNOME's gnome-settings-daemon holds the same
one. It lets go when the process that started it (the shell) is gone."""
import os
import sys

parent = os.getppid()
watch = (
    "import os, time\n"
    f"p = {parent}\n"
    "while True:\n"
    "    try:\n"
    "        os.kill(p, 0)\n"
    "    except OSError:\n"
    "        break\n"
    "    time.sleep(5)\n"
)
try:
    os.execvp("systemd-inhibit", [
        "systemd-inhibit", "--what=handle-power-key", "--who=Flamingo",
        "--why=Flamingo handles the power button", "--mode=block",
        sys.executable, "-c", watch,
    ])
except OSError as e:
    print(f"hold-power-key: {e}", file=sys.stderr)
    sys.exit(1)
