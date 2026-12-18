#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Flamingo Plasma's All Displays screen share: every monitor side by side,
each scaled to the tallest one's height, as one PipeWire video source.

KDE's own All Displays (KWin's workspace stream) draws the desktop as it is
laid out, in logical pixels: monitors of different scales or heights leave
black steps and bands in the picture. tools/share-portal.py asks KDE's portal
for each monitor's own stream instead and hands the app this one.

  share-stitch.py NODE:X:W:H [NODE:X:W:H …]
      the monitors' PipeWire nodes, their places across the desktop (left
      to right by X) and their sizes in pixels. Prints "node ID WIDTH HEIGHT" once the stitched source
      is up (ID: its PipeWire node), or "failed WHY"; runs until stdin closes
      or it is ended.

All of them go into GStreamer's compositor, the tallest height for every
one, at most 30 frames a second, out through a
pipewiresink that provides a video source.
"""
import json
import os
import subprocess
import sys
import threading
import time

FPS = 30


def even(v):
    return max(2, int(round(v / 2.0)) * 2)


def main(args):
    if not args:
        sys.exit(__doc__)
    try:
        mons = sorted((tuple(float(v) for v in a.split(":")) for a in args), key=lambda m: m[1])
    except ValueError:
        sys.exit(__doc__)
    if any(len(m) != 4 or m[2] <= 0 or m[3] <= 0 for m in mons):
        sys.exit(__doc__)
    import gi
    gi.require_version("Gst", "1.0")
    from gi.repository import Gst, GLib
    Gst.init(None)

    def out(line):
        print(line, flush=True)

    # (no picture is read first to learn a size: KWin ends a monitor's
    # stream when whoever reads it leaves)
    print("share-stitch: monitors", mons, file=sys.stderr, flush=True)
    sizes = [(m[2], m[3]) for m in mons]
    H = even(max(h for _w, h in sizes))
    widths = [even(w * H / h) for w, h in sizes]
    W = sum(widths)
    name = "flamingo-all-displays-%d" % os.getpid()
    parts = ["compositor name=mix background=black ! video/x-raw,width=%d,height=%d,framerate=%d/1 ! videoconvert ! "
             "video/x-raw,format=BGRx ! pipewiresink mode=provide sync=false "
             "stream-properties=\"props,node.name=%s,media.class=Video/Source\"" % (W, H, FPS, name)]
    for i, ((node, _x, _w, _h), w) in enumerate(zip(mons, widths)):
        parts.append("pipewiresrc path=%d always-copy=true do-timestamp=true ! videoconvert ! videoscale ! "
                     "video/x-raw,width=%d,height=%d,pixel-aspect-ratio=1/1 ! queue max-size-buffers=2 leaky=downstream ! mix.sink_%d"
                     % (node, w, H, i))
    pipe = Gst.parse_launch(" ".join(parts))
    x = 0
    for i, w in enumerate(widths):
        pad = pipe.get_by_name("mix").get_static_pad("sink_%d" % i)
        pad.set_property("xpos", x)
        pad.set_property("ypos", 0)
        x += w
    loop = GLib.MainLoop()

    def on_msg(_bus, msg):
        if msg.type == Gst.MessageType.ERROR:
            err, _dbg = msg.parse_error()
            print("share-stitch:", err.message, file=sys.stderr, flush=True)
            loop.quit()
        elif msg.type == Gst.MessageType.EOS:
            loop.quit()
    b = pipe.get_bus()
    b.add_signal_watch()
    b.connect("message", on_msg)
    print("share-stitch: %d x %d from" % (W, H), sizes, file=sys.stderr, flush=True)
    pipe.set_state(Gst.State.PLAYING)

    # its node's id, as PipeWire numbers it (pw-dump), once it is there
    def find():
        for _ in range(50):
            try:
                objs = json.loads(subprocess.run(["pw-dump"], capture_output=True, text=True, timeout=5).stdout or "[]")
            except (OSError, ValueError, subprocess.SubprocessError):
                objs = []
            for o in objs:
                props = ((o.get("info") or {}).get("props") or {})
                if o.get("type") == "PipeWire:Interface:Node" and props.get("node.name") == name:
                    out("node %d %d %d" % (o["id"], W, H))
                    return
            time.sleep(0.1)
        out("failed: the stitched source did not appear")
        GLib.idle_add(loop.quit)
    threading.Thread(target=find, daemon=True).start()

    # (ended when whoever started it lets go of its stdin)
    def gone(_src, _cond):
        loop.quit()
        return False
    GLib.io_add_watch(sys.stdin.fileno(), GLib.IO_HUP | GLib.IO_IN, lambda s, c: gone(s, c) if not os.read(sys.stdin.fileno(), 1) else True)
    try:
        loop.run()
    finally:
        pipe.set_state(Gst.State.NULL)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
