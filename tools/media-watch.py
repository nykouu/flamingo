#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Flamingo: what the Quick Settings media card shows, as MPRIS says it.

pleamar's media service gives the card its title, artist and cover, but it
counts a player that plays nothing (Spotify open, stopped: no title) and
draws no cover from the web (Spotify's are https URLs). This watches the
same players over D-Bus and prints a JSON line now and on every change:

  {"ok": true, "art": "/home/…/.cache/flamingo/media-art/<sha1>.jpg",
   "shuffle": false, "loop": "None", "vol": 0.8, "names": ["spotify"]}

  ok       a player has something to show (a title); the card hides without
  art      the cover of the player shown (the one playing, else the first with
           a title), fetched once into ~/.cache/flamingo/media-art when it is
           on the web (a file:// cover as it is); "" when there is none
  shuffle  its Shuffle (true / false), null when it has none or can't be told
  loop     its LoopStatus ("None", "Track", "Playlist"), null likewise
  vol      its own Volume (0 to 1), null likewise
  names    the names it goes by (its DesktopEntry, its bus name, its
           Identity), lower case: for the shell to find its sound stream

And, for the card's progress and its cover's press, a line on its input:

  pos      {"pos": s, "len": s, "rate": r, "playing": bool} of the player
           shown, asked again now (MPRIS says the position only on a seek, a
           pause or a new song; the shell asks when Quick Settings opens, and
           this says it again after each of those)
  raise    the player shown asked to Raise() when it can, and
           {"focus": ["spotify", …]}: the names its window may go by (its
           DesktopEntry, its bus name), for the shell to bring it forward
  shuffle  its Shuffle turned the other way (the bar's music player)
  loop     its LoopStatus to the next: None → Playlist → Track → None
  volume F its own Volume to F (0 to 1), when it has no sound stream of its
           own the shell can set

  python3 media-watch.py     until it is stopped (or the shell that started it goes)
"""
import ctypes
import hashlib
import json
import os
import signal
import sys
import threading
import urllib.request

from gi.repository import Gio, GLib

CACHE = os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "flamingo", "media-art")
PREFIX = "org.mpris.MediaPlayer2."
KEEP = 64  # covers kept in the cache


def die_with_parent():
    try:
        ctypes.CDLL("libc.so.6").prctl(1, signal.SIGTERM)  # PR_SET_PDEATHSIG
    except Exception:
        pass


bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
state = {"last": None, "fetching": set(), "fetched": {}}


def call(name, path, iface, method, args=None, rtype=None):
    return bus.call_sync(name, path, iface, method, args, GLib.VariantType(rtype) if rtype else None,
                         Gio.DBusCallFlags.NONE, 2000, None)


def players():
    try:
        names = call("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "ListNames",
                     None, "(as)").unpack()[0]
    except GLib.Error:
        return []
    out = []
    for n in sorted(x for x in names if x.startswith(PREFIX)):
        try:
            props = call(n, "/org/mpris/MediaPlayer2", "org.freedesktop.DBus.Properties", "GetAll",
                         GLib.Variant("(s)", ("org.mpris.MediaPlayer2.Player",)), "(a{sv})").unpack()[0]
        except GLib.Error:
            continue
        meta = props.get("Metadata") or {}
        title = meta.get("xesam:title") or ""
        out.append({"name": n, "status": props.get("PlaybackStatus") or "", "title": title,
                    "art": meta.get("mpris:artUrl") or "", "len": (meta.get("mpris:length") or 0) / 1e6,
                    "rate": props.get("Rate") or 1.0, "track": meta.get("mpris:trackid") or "",
                    "canseek": bool(props.get("CanSeek")), "canctl": bool(props.get("CanControl")),
                    "shuffle": props.get("Shuffle"), "loop": props.get("LoopStatus"),
                    "vol": props.get("Volume")})
    return out


def web(url):
    # (Spotify's older covers: the same picture on its image server)
    if url.startswith("https://open.spotify.com/image/"):
        url = "https://i.scdn.co/image/" + url[len("https://open.spotify.com/image/"):]
    return url


def cached(url):
    return os.path.join(CACHE, hashlib.sha1(url.encode()).hexdigest() + ".jpg")


def fetch(url):
    path = cached(url)
    try:
        os.makedirs(CACHE, exist_ok=True)
        req = urllib.request.Request(url, headers={"User-Agent": "Flamingo"})
        with urllib.request.urlopen(req, timeout=10) as r:
            data = r.read(8 * 1024 * 1024)
        with open(path + ".part", "wb") as f:
            f.write(data)
        os.replace(path + ".part", path)
        # (the oldest go)
        files = sorted((os.path.join(CACHE, f) for f in os.listdir(CACHE) if f.endswith(".jpg")), key=os.path.getmtime)
        for f in files[:-KEEP]:
            os.remove(f)
    except Exception as e:
        print("media-watch: " + url + ": " + str(e), file=sys.stderr)
    GLib.idle_add(done, url)


def done(url):
    state["fetching"].discard(url)
    update()
    return False


def art_of(url):
    if url.startswith("file://"):
        p = GLib.filename_from_uri(url)[0]
        return p if os.path.isfile(p) else ""
    if url.startswith(("http://", "https://")):
        url = web(url)
        p = cached(url)
        if os.path.isfile(p):
            return p
        if url not in state["fetching"]:
            state["fetching"].add(url)
            threading.Thread(target=fetch, args=(url,), daemon=True).start()
    return ""


def shown_player(ps=None):
    with_title = [p for p in (ps if ps is not None else players()) if p["title"]]
    return next((p for p in with_title if p["status"] == "Playing"), None) or (with_title[0] if with_title else None)


def names_of(name):
    """The names a player goes by (its DesktopEntry, its bus name, its
    Identity), lower case: asked once per player"""
    known = state.setdefault("names", {})
    if name not in known:
        try:
            root = call(name, "/org/mpris/MediaPlayer2", "org.freedesktop.DBus.Properties", "GetAll",
                        GLib.Variant("(s)", ("org.mpris.MediaPlayer2",)), "(a{sv})").unpack()[0]
        except GLib.Error:
            root = {}
        ns = [root.get("DesktopEntry") or "", name[len(PREFIX):].split(".instance")[0], root.get("Identity") or ""]
        known[name] = [n.lower() for n in dict.fromkeys(ns) if n]
    return known[name]


def update(*_):
    ps = players()
    shown = shown_player(ps)
    out = {"ok": shown is not None, "art": art_of(shown["art"]) if shown else ""}
    if shown:
        # (what the bar's music player can turn: only what the player has
        # and lets be set)
        ctl = shown["canctl"]
        out["shuffle"] = shown["shuffle"] if ctl and isinstance(shown["shuffle"], bool) else None
        out["loop"] = shown["loop"] if ctl and shown["loop"] in ("None", "Track", "Playlist") else None
        v = shown["vol"]
        out["vol"] = max(0.0, min(1.0, float(v))) if ctl and isinstance(v, (int, float)) and not isinstance(v, bool) else None
        out["names"] = names_of(shown["name"])
    line = json.dumps(out)
    if line != state["last"]:
        state["last"] = line
        print(line, flush=True)
    # (a pause, a new song, a seek: where it is now)
    key = (shown["name"], shown["status"], shown["title"], shown["rate"]) if shown else None
    if key != state.get("pkey"):
        state["pkey"] = key
        position(shown)


def position(p=None):
    p = p or shown_player()
    if not p:
        return
    try:
        pos = call(p["name"], "/org/mpris/MediaPlayer2", "org.freedesktop.DBus.Properties", "Get",
                   GLib.Variant("(ss)", ("org.mpris.MediaPlayer2.Player", "Position")), "(v)").unpack()[0]
    except GLib.Error:
        return
    print(json.dumps({"pos": max(0, (pos or 0) / 1e6), "len": p["len"], "rate": p["rate"],
                      "playing": p["status"] == "Playing"}), flush=True)


def raise_player():
    p = shown_player()
    if not p:
        return
    name = p["name"]
    names = []
    try:
        root = call(name, "/org/mpris/MediaPlayer2", "org.freedesktop.DBus.Properties", "GetAll",
                    GLib.Variant("(s)", ("org.mpris.MediaPlayer2",)), "(a{sv})").unpack()[0]
    except GLib.Error:
        root = {}
    if root.get("DesktopEntry"):
        names.append(root["DesktopEntry"])
    # (org.mpris.MediaPlayer2.firefox.instance_1_23 → firefox)
    names.append(name[len(PREFIX):].split(".instance")[0])
    if root.get("CanRaise"):
        try:
            call(name, "/org/mpris/MediaPlayer2", "org.mpris.MediaPlayer2", "Raise")
        except GLib.Error:
            pass
    print(json.dumps({"focus": [n.lower() for n in dict.fromkeys(names) if n]}), flush=True)


def on_input(src, cond):
    line = sys.stdin.readline()
    if not line:
        return False
    cmd = line.strip()
    if cmd == "pos":
        position()
    elif cmd == "raise":
        raise_player()
    elif cmd.startswith("seek "):
        seek(cmd[5:])
    elif cmd in ("shuffle", "loop") or cmd.startswith("volume "):
        setting(cmd)
    return True


def setting(cmd):
    """The bar's music player: Shuffle turned, LoopStatus stepped, Volume set
    on the player shown (MPRIS properties; it says the change back itself)"""
    p = shown_player()
    if not p or not p["canctl"]:
        return
    if cmd == "shuffle" and isinstance(p["shuffle"], bool):
        prop, value = "Shuffle", GLib.Variant("b", not p["shuffle"])
    elif cmd == "loop" and p["loop"] in ("None", "Track", "Playlist"):
        nxt = {"None": "Playlist", "Playlist": "Track", "Track": "None"}[p["loop"]]
        prop, value = "LoopStatus", GLib.Variant("s", nxt)
    elif cmd.startswith("volume "):
        try:
            prop, value = "Volume", GLib.Variant("d", max(0.0, min(1.0, float(cmd[7:]))))
        except ValueError:
            return
    else:
        return
    try:
        call(p["name"], "/org/mpris/MediaPlayer2", "org.freedesktop.DBus.Properties", "Set",
             GLib.Variant("(ssv)", ("org.mpris.MediaPlayer2.Player", prop, value)))
    except GLib.Error as e:
        print("# " + prop + ": " + e.message, file=sys.stderr, flush=True)


def seek(frac):
    """The miniplayer's bar dragged: the shown player to that share of its
    song (MPRIS SetPosition, which needs the track's id), then where it is"""
    p = shown_player()
    try:
        f = min(max(float(frac), 0.0), 1.0)
    except ValueError:
        return
    if not p or not p["len"] or not p["canseek"]:
        return
    try:
        if p["track"]:
            call(p["name"], "/org/mpris/MediaPlayer2", "org.mpris.MediaPlayer2.Player", "SetPosition",
                 GLib.Variant("(ox)", (p["track"], int(f * p["len"] * 1e6))))
        else:
            # (no track id: a relative seek from where it is)
            pos = call(p["name"], "/org/mpris/MediaPlayer2", "org.freedesktop.DBus.Properties", "Get",
                       GLib.Variant("(ss)", ("org.mpris.MediaPlayer2.Player", "Position")), "(v)").unpack()[0] or 0
            call(p["name"], "/org/mpris/MediaPlayer2", "org.mpris.MediaPlayer2.Player", "Seek",
                 GLib.Variant("(x)", (int(f * p["len"] * 1e6) - int(pos),)))
    except GLib.Error as e:
        print("# seek: " + e.message, file=sys.stderr, flush=True)
    position(p)


def seeked(*_):
    position()


def soon():
    state.pop("soon", None)
    update()
    return False


def changed(*_):
    # (a burst of changes: looked at once)
    if not state.get("soon"):
        state["soon"] = GLib.timeout_add(150, soon)


def main():
    die_with_parent()
    bus.signal_subscribe(None, "org.freedesktop.DBus.Properties", "PropertiesChanged", "/org/mpris/MediaPlayer2",
                         None, Gio.DBusSignalFlags.NONE, changed)
    bus.signal_subscribe("org.freedesktop.DBus", "org.freedesktop.DBus", "NameOwnerChanged", "/org/freedesktop/DBus",
                         None, Gio.DBusSignalFlags.NONE, changed)
    bus.signal_subscribe(None, "org.mpris.MediaPlayer2.Player", "Seeked", "/org/mpris/MediaPlayer2",
                         None, Gio.DBusSignalFlags.NONE, seeked)
    GLib.io_add_watch(sys.stdin.fileno(), GLib.IO_IN | GLib.IO_HUP, on_input)
    update()
    GLib.MainLoop().run()


if __name__ == "__main__":
    main()
