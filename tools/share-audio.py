#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""A shared window's sound alone (Flamingo Plasma's screen share).

Discord on Linux, sharing a window, records every program that plays sound,
each through its own capture stream aimed at that program's playback stream
(target.object): the window it was given by the portal says nothing about
whose sound is the window's. tools/share-portal.py knows which window was
chosen, and runs this while it is shared:

  share-audio.py PID NODE…        PID: the shared window's process; NODE: the
                                  portal's video streams (their PipeWire nodes)
  share-audio.py PID --consumer P…  (tests: the recording programs given by pid)

The programs that take the video (the clients linked to those nodes) are
watched (pw-dump --monitor): an audio capture of theirs that is aimed at
another program's playback is moved (the default metadata's target.object,
as a volume mixer moves a stream) to a silent source of this helper's
(pw-cli's null-audio-sink, gone when this ends). The window's own program —
its process, the ones it started and those its own program started, as a
browser plays from a child — stays. Captures of a device (a microphone, a
monitor) are left alone. When this ends (the share does, or SIGTERM), the
moved streams are put back where they were aimed.
"""
import codecs
import json
import os
import signal
import subprocess
import sys
import time

MUTED = "flamingo_share_muted"
# Off for now (the owner's call, 2026-12-20): a window shared keeps every
# program's sound, as Discord records it. True to turn it back on; the portal
# runs this anew for each share, so it applies from the next one.
ENABLED = False
log = lambda *a: print("share-audio:", *a, file=sys.stderr, flush=True)


def pdeathsig():
    # (ends with the portal that started it, and takes its children with it)
    try:
        import ctypes
        ctypes.CDLL("libc.so.6", use_errno=True).prctl(1, signal.SIGTERM)
    except (OSError, AttributeError):
        pass


def stat(pid):
    """(ppid, exe) of a process, or None"""
    try:
        with open("/proc/%d/stat" % pid) as f:
            s = f.read()
        ppid = int(s[s.rindex(")") + 2:].split()[1])
    except (OSError, ValueError):
        return None
    try:
        exe = os.path.realpath("/proc/%d/exe" % pid)
    except OSError:
        exe = ""
    return ppid, exe


def family(pid):
    """The shared window's program: from the highest parent running the same
    program down, everything started under it."""
    me = stat(pid)
    if me is None:
        return {pid}
    root, exe = pid, me[1]
    while True:
        up = stat(root)
        if up is None or up[0] <= 1:
            break
        p = stat(up[0])
        if p is None or not exe or p[1] != exe:
            break
        root = up[0]
    kids = {}
    for d in os.listdir("/proc"):
        if d.isdigit():
            s = stat(int(d))
            if s:
                kids.setdefault(s[0], []).append(int(d))
    out, todo = set(), [root]
    while todo:
        p = todo.pop()
        if p not in out:
            out.add(p)
            todo += kids.get(p, [])
    return out


def num(v):
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


class Graph:
    def __init__(self):
        self.objs = {}

    def update(self, batch):
        for o in batch:
            if o.get("info") is None:
                self.objs.pop(o.get("id"), None)
            else:
                self.objs[o["id"]] = o

    def props(self, o):
        return (o.get("info") or {}).get("props") or {}

    def pid(self, o):
        """a node's program: its own application.process.id, else its client's"""
        p = self.props(o)
        v = num(p.get("application.process.id"))
        if v is None:
            c = self.objs.get(num(p.get("client.id")))
            v = num(self.props(c).get("application.process.id")) if c else None
        return v

    def nodes(self):
        return [o for o in self.objs.values() if o.get("type", "").endswith(":Node")]

    def by_target(self, t):
        """target.object: a node's serial (usually) or its id, or its name"""
        n = num(t)
        for o in self.nodes():
            p = self.props(o)
            if n is not None and (num(p.get("object.serial")) == n or o["id"] == n):
                return o
            if n is None and t and p.get("node.name") == t:
                return o
        return None

    def consumers(self, sources):
        """the programs taking the shared video: clients linked from it"""
        out = set()
        for o in self.objs.values():
            if o.get("type", "").endswith(":Link"):
                i = o.get("info") or {}
                if i.get("output-node-id") in sources:
                    n = self.objs.get(i.get("input-node-id"))
                    p = self.pid(n) if n else None
                    if p:
                        out.add(p)
        return out


def main(a):
    if len(a) < 2 or not a[1].isdigit():
        print(__doc__)
        return 2
    if not ENABLED and "--consumer" not in a:
        return 0
    pdeathsig()
    window = int(a[1])
    sources, fixed = set(), set()
    if "--consumer" in a:
        fixed = {int(x) for x in a[a.index("--consumer") + 1:] if x.isdigit()}
    else:
        sources = {int(x) for x in a[2:] if x.isdigit()}

    # the silent source (pw-cli keeps it while it runs)
    cli = subprocess.Popen(["pw-cli"], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           text=True, preexec_fn=pdeathsig)
    cli.stdin.write("create-node adapter { factory.name=support.null-audio-sink node.name=%s "
                    "node.description=\"Screen Share (Exclusive Audio)\" media.class=Audio/Source/Virtual "
                    "audio.position=[ FL FR ] object.linger=false node.virtual=true priority.session=0 "
                    "priority.driver=0 }\n" % MUTED)
    cli.stdin.flush()

    dump = subprocess.Popen(["pw-dump", "--monitor", "--no-colors"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                            preexec_fn=pdeathsig)
    g, moved = Graph(), {}          # capture node id -> where it was aimed

    def put_back(*_):
        for nid in list(moved):
            subprocess.run(["pw-metadata", "-n", "default", "-d", str(nid), "target.object"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if moved:
            log("put back:", len(moved))
        moved.clear()
        for p in (dump, cli):
            try:
                p.terminate()
            except OSError:
                pass
        sys.exit(0)

    signal.signal(signal.SIGTERM, put_back)
    signal.signal(signal.SIGINT, put_back)
    fam, fam_at = family(window), time.monotonic()
    log("window %d: %d processes" % (window, len(fam)))

    def look():
        nonlocal fam, fam_at
        muted = next((o for o in g.nodes() if g.props(o).get("node.name") == MUTED), None)
        if muted is None:
            return
        who = fixed or g.consumers(sources)
        if not who:
            return
        serial = g.props(muted).get("object.serial", muted["id"])
        for o in g.nodes():
            p = g.props(o)
            if o["id"] in moved or p.get("media.class") != "Stream/Input/Audio" or g.pid(o) not in who:
                continue
            aim = g.by_target(p.get("target.object"))
            if aim is None or g.props(aim).get("media.class") != "Stream/Output/Audio":
                continue            # (a device's: a microphone, a monitor)
            if time.monotonic() - fam_at > 2:
                fam, fam_at = family(window), time.monotonic()
            if g.pid(aim) in fam:
                continue
            r = subprocess.run(["pw-metadata", "-n", "default", str(o["id"]), "target.object", str(serial)],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if r.returncode == 0:
                moved[o["id"]] = p.get("target.object")
                log("muted %s (%s's)" % (o["id"], g.props(aim).get("application.name") or g.props(aim).get("node.name")))
        for nid in [n for n in moved if n not in g.objs]:
            moved.pop(nid)

    dec, buf = json.JSONDecoder(), ""
    text = codecs.getincrementaldecoder("utf-8")("replace")
    while True:
        chunk = os.read(dump.stdout.fileno(), 65536)
        if not chunk:
            break
        buf += text.decode(chunk)
        while True:
            s = buf.lstrip()
            if not s:
                buf = ""
                break
            try:
                v, end = dec.raw_decode(s)
            except ValueError:
                buf = s
                break
            buf = s[end:]
            if isinstance(v, list):
                g.update(v)
        look()
    put_back()


if __name__ == "__main__":
    sys.exit(main(sys.argv))
