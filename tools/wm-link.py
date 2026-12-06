#!/usr/bin/env python3
"""Flamingo: makes sure `pleamar --say wm …` reaches the shell.

pleamar-wm leaves its scene's socket under a second name, `wm`, in the
session's own folder ($XDG_RUNTIME_DIR/pleamar-$WAYLAND_DISPLAY), and tells
the programs it starts to look there (PLEAMAR_SOCKETS). Some logins it does
neither (seen 2026-12-04: no wm.sock, and Settings, Alacritty, everything
started without PLEAMAR_SOCKETS), and then nothing Settings says reaches the
shell: a wallpaper, an accent, a key binding chosen there did nothing.

This puts the `wm` name back where it is missing, as pleamar-wm itself does
(a link to the scene's socket):
  - in the session's folder (what tools/hotkeys.py and pleamar-wm's own
    programs use), and
  - beside the scene's socket, in the folder a program started without
    PLEAMAR_SOCKETS looks in (Settings, then).
A name already there and answering is left alone. Run by the shell's logic
at start (session.luau).

  wm-link.py [SCENE]      SCENE: the shell's socket name (default "session",
                          its file's name: session.plm)
"""
import os
import socket
import sys


def answers(path):
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.settimeout(1)
    try:
        s.connect(path)
        return True
    except OSError:
        return False
    finally:
        s.close()


def link(target, at):
    if os.path.lexists(at):
        if answers(at):
            return "kept"
        os.remove(at)                           # a dead one, from before
    os.makedirs(os.path.dirname(at), exist_ok=True)
    os.symlink(target, at)
    return "made"


def main(a):
    name = a[0] if a else "session"
    run = os.environ.get("XDG_RUNTIME_DIR") or "/tmp"
    display = os.environ.get("WAYLAND_DISPLAY") or ""
    scenes = os.environ.get("PLEAMAR_SOCKETS") or os.path.join(run, "pleamar")
    target = os.path.join(scenes, name + ".sock")
    if not answers(target):
        print("wm-link: the shell does not answer at", target, file=sys.stderr)
        return 1
    places = [os.path.join(scenes, "wm.sock")]
    if display and not display.startswith("/"):
        places.append(os.path.join(run, "pleamar-" + display, "wm.sock"))
    for at in places:
        if os.path.realpath(at) == os.path.realpath(target) and os.path.exists(at):
            continue
        try:
            print("wm-link:", at, link(target, at))
        except OSError as e:
            print("wm-link:", at, e, file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
