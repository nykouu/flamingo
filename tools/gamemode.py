#!/usr/bin/env python3
"""Flamingo: Feral's GameMode on and off for the whole desktop (Quick
Settings › Game Mode; the Immersive Workspace, logic/immersive.luau).

`gamemoded -r` asks the daemon for GameMode and holds it while it runs, so
"on" starts one in the background and "off" ends it.

  gamemode.py on | off | status     status: "on", "off" or "missing"
"""
import os, shutil, signal, subprocess, sys

RUN = os.environ.get("XDG_RUNTIME_DIR") or "/tmp"
PID = os.path.join(RUN, "flamingo-gamemode.pid")

def pid():
    try:
        p = int(open(PID).read().strip())
        os.kill(p, 0)
        # (ours still, not another program that got its number since: "off"
        # would interrupt that one)
        if b"gamemoded" not in open("/proc/%d/cmdline" % p, "rb").read():
            return None
        return p
    except (OSError, ValueError):
        return None

def main(a):
    cmd = a[0] if a else "status"
    if cmd == "status":
        print("missing" if not shutil.which("gamemoded") else ("on" if pid() else "off"))
    elif cmd == "on":
        if not shutil.which("gamemoded"):
            if shutil.which("notify-send"):
                subprocess.Popen(["notify-send", "--app-name=Game Mode", "Game Mode could not start",
                                  "It needs Feral's GameMode (gamemoded) installed."], start_new_session=True)
            sys.exit("missing: gamemode")
        if not pid():
            p = subprocess.Popen(["gamemoded", "-r"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL, start_new_session=True)
            open(PID, "w").write(str(p.pid))
        print("on")
    elif cmd == "off":
        p = pid()
        if p:
            os.kill(p, signal.SIGINT)
        if os.path.exists(PID):
            os.remove(PID)
        print("off")
    else:
        sys.exit("unknown: " + cmd)

if __name__ == "__main__":
    main(sys.argv[1:])
