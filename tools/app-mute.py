#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Flamingo: a program's sound muted or back (the Immersive Workspace's Mute
When Unfocused: its game silent while another window has the focus,
logic/gamemode.luau).

The sound server's playback streams (pactl's sink inputs) of the process
PID and of every process under it (a game's sound can come from a helper it
started) are muted or unmuted. Only the streams it muted itself are
unmuted again: a stream muted by hand stays muted.

  app-mute.py PID on     mute them
  app-mute.py PID off    unmute what this muted
  app-mute.py app ID on|off
                         the same by the window's app id (Flamingo Desktop's
                         windows say no process): the streams whose program
                         is named so (its binary, its name, its command line),
                         or, for Steam's games (steam_app_N), whose process or
                         a parent of it runs with SteamAppId / SteamGameId N
"""
import json
import os
import subprocess
import sys

KEPT = os.path.join(os.environ.get("XDG_RUNTIME_DIR") or "/tmp", "flamingo-app-mute.json")


def tree(pid):
    """pid and its descendants, from /proc."""
    kids = {}
    for d in os.listdir("/proc"):
        if not d.isdigit():
            continue
        try:
            with open("/proc/%s/stat" % d) as f:
                ppid = int(f.read().rsplit(")", 1)[1].split()[1])
        except (OSError, ValueError, IndexError):
            continue
        kids.setdefault(ppid, []).append(int(d))
    out, todo = set(), [pid]
    while todo:
        p = todo.pop()
        if p in out:
            continue
        out.add(p)
        todo += kids.get(p, [])
    return out


def inputs():
    try:
        r = subprocess.run(["pactl", "-f", "json", "list", "sink-inputs"], capture_output=True, text=True, timeout=5)
        return json.loads(r.stdout or "[]")
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return []


def hosts():
    """Each playback stream's process as the host sees it, and its Flatpak
    app: PipeWire's own (pw-dump: the client's pipewire.sec.pid and
    pipewire.access.portal.app_id), by the stream's object.serial, which is
    pactl's sink-input index. A Flatpak's stream tells pactl the process
    number inside its sandbox (4, say), or none: matched against the
    window's (KWin's, the host's) it never was (2026-12-08)."""
    try:
        r = subprocess.run(["pw-dump"], capture_output=True, text=True, timeout=5)
        d = json.loads(r.stdout or "[]")
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return {}
    clients = {o.get("id"): ((o.get("info") or {}).get("props") or {})
               for o in d if o.get("type") == "PipeWire:Interface:Client"}
    out = {}
    for o in d:
        if o.get("type") != "PipeWire:Interface:Node":
            continue
        pr = (o.get("info") or {}).get("props") or {}
        if pr.get("media.class") != "Stream/Output/Audio":
            continue
        c = clients.get(pr.get("client.id"), {})
        try:
            hp = int(c.get("pipewire.sec.pid") or 0)
        except (TypeError, ValueError):
            hp = 0
        out[str(pr.get("object.serial", o.get("id")))] = (hp, c.get("pipewire.access.portal.app_id") or "")
    return out


def flatpak_of(pid):
    try:
        with open("/proc/%d/root/.flatpak-info" % pid) as f:
            for line in f:
                if line.startswith("name="):
                    return line.split("=", 1)[1].strip()
    except OSError:
        pass
    return ""


def parent(p):
    try:
        with open("/proc/%d/stat" % p) as f:
            return int(f.read().rsplit(")", 1)[1].split()[1])
    except (OSError, ValueError, IndexError):
        return 0


def env(p):
    try:
        with open("/proc/%d/environ" % p, "rb") as f:
            return dict(x.split(b"=", 1) for x in f.read().split(b"\0") if b"=" in x)
    except OSError:
        return {}


def by_app(app, spid, props):
    """Is this stream the program app id names?"""
    app = app.lower()
    if app.startswith("steam_app_"):
        n = app[len("steam_app_"):].encode()
        p, seen = spid, 0
        while p > 1 and seen < 12:
            e = env(p)
            if e.get(b"SteamAppId") == n or e.get(b"SteamGameId") == n:
                return True
            p, seen = parent(p), seen + 1
        return False
    short = app.rsplit(".", 1)[-1]
    names = [str(props.get(k) or "").lower() for k in ("application.process.binary", "application.name", "application.id")]
    names = [n[:-4] if n.endswith(".exe") else n for n in names]
    if any(n and (n == app or n == short) for n in names):
        return True
    try:
        with open("/proc/%d/cmdline" % spid, "rb") as f:
            cmd = f.read().replace(b"\0", b" ").decode("utf-8", "replace").lower()
        return short in cmd.split("/")[-1] if len(short) > 3 else False
    except OSError:
        return False


def kept():
    try:
        return json.load(open(KEPT))
    except (OSError, ValueError):
        return {}


def main(a):
    app = None
    if len(a) == 3 and a[0] == "app" and a[1] and a[2] in ("on", "off"):
        app, key, on = a[1], "app:" + a[1], a[2] == "on"
    elif len(a) == 2 and a[0].isdigit() and a[1] in ("on", "off"):
        pid, on = int(a[0]), a[1] == "on"
        key = str(pid)
    else:
        sys.exit(__doc__)
    k = kept()
    mine = set(k.get(key, []))
    procs = tree(pid) if on and app is None else set()
    fp = flatpak_of(pid) if on and app is None else ""
    host = hosts() if on else {}
    for s in inputs():
        idx = s.get("index")
        props = s.get("properties") or {}
        hp, happ = host.get(str(props.get("object.serial", idx)), (0, ""))
        try:
            spid = hp or int(props.get("application.process.id") or 0)
        except ValueError:
            spid = 0
        if app is None:
            # (its process or one under it; else, for a Flatpak game, a
            # stream of the same Flatpak app)
            ours = spid in procs or (fp != "" and happ == fp)
        else:
            ours = on and spid > 0 and by_app(app, spid, props)
        if on and ours and not s.get("mute"):
            subprocess.run(["pactl", "set-sink-input-mute", str(idx), "1"], capture_output=True)
            mine.add(idx)
        elif not on and idx in mine:
            subprocess.run(["pactl", "set-sink-input-mute", str(idx), "0"], capture_output=True)
    if on:
        k[key] = sorted(mine)
    else:
        k.pop(key, None)
    with open(KEPT + ".part", "w") as f:
        json.dump(k, f)
    os.replace(KEPT + ".part", KEPT)


if __name__ == "__main__":
    main(sys.argv[1:])
