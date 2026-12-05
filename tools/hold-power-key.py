#!/usr/bin/env python3
"""Flamingo: hold logind's handle-power-key inhibitor while the shell runs,
so the power button does what Settings › Power says (the shell does it)
instead of logind powering off. GNOME's gnome-settings-daemon holds the same
one. It lets go when the process that started it (the shell) is gone.

One for each shell: the logic asks again every time it starts again (a
reload, a saved file), and each asking used to stay, with its own
systemd-inhibit, polkit agent and watcher, until the session ended."""
import fcntl
import os
import sys

parent = os.getppid()
# (the lock goes on to systemd-inhibit and the watcher, and is let go when
# they end; a second one for the same shell finds it taken and leaves)
run_dir = os.environ.get("XDG_RUNTIME_DIR") or "/tmp"
lock = os.open(os.path.join(run_dir, "flamingo-power-key-%d.lock" % parent), os.O_WRONLY | os.O_CREAT, 0o600)
try:
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
except OSError:
    sys.exit(0)
os.set_inheritable(lock, True)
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
        "--why=Flamingo handles the power button", "--mode=block", "--no-ask-password",
        sys.executable, "-c", watch,
    ])
except OSError as e:
    print(f"hold-power-key: {e}", file=sys.stderr)
    sys.exit(1)
