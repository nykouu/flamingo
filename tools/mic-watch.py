#!/usr/bin/env python3
"""Flamingo: is something recording from the microphone? (gnome-shell
status/volume.js InputStreamSlider._maybeShowInput: a source is RUNNING and
a source-output belongs to an application other than GNOME's and
PulseAudio's volume controls, which "appear as recording because they show
the input level"). Monitor sources (what is playing, as a level meter reads
it) are not a microphone and do not count.

  python3 mic-watch.py     prints 1 or 0 now, and again on every change
                           (pactl subscribe), until it is stopped
"""
import json
import subprocess
import os
import signal
import sys

SKIP = {"org.gnome.VolumeControl", "org.PulseAudio.pavucontrol"}


def pactl_json(*args):
    try:
        r = subprocess.run(["pactl", "-f", "json", "list"] + list(args), capture_output=True, text=True, timeout=3)
        return json.loads(r.stdout or "[]")
    except Exception:
        return []


def recording():
    sources = pactl_json("sources")
    mics = {s.get("index"): s for s in sources if not (s.get("monitor_source") == "" and False)
            and ".monitor" not in (s.get("name") or "") and s.get("properties", {}).get("device.class") != "monitor"}
    if not any(s.get("state") == "RUNNING" for s in mics.values()):
        return False
    for o in pactl_json("source-outputs"):
        props = o.get("properties", {})
        if props.get("application.id") in SKIP or props.get("application.process.binary") in ("pavucontrol",):
            continue
        if o.get("source") in mics:
            return True
    return False


last = None
def report():
    global last
    now = "1" if recording() else "0"
    if now != last:
        last = now
        print(now, flush=True)


def with_me():
    """pactl ends when this does (PR_SET_PDEATHSIG): the shell kills this
    script when its logic starts again, and pactl ignores the closed pipe, so
    every one stayed, each holding one of the sound server's 64 places for a
    client; when they were all taken nothing new could play a sound."""
    try:
        import ctypes
        ctypes.CDLL(None, use_errno=True).prctl(1, signal.SIGTERM)   # PR_SET_PDEATHSIG
    except Exception:
        pass
    if os.getppid() != ME:      # (gone already, before the line above)
        os._exit(0)


ME = os.getpid()
report()
p = subprocess.Popen(["pactl", "subscribe"], stdout=subprocess.PIPE, text=True, preexec_fn=with_me)
try:
    for line in p.stdout:
        if "source" in line:
            report()
except (BrokenPipeError, KeyboardInterrupt):
    pass                         # (the shell is gone: nobody to tell)
finally:
    p.terminate()
