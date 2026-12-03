#!/usr/bin/env python3
"""Flamingo's screen recording (Quick Settings › Screen Record; logic/screenrec.luau).

wf-recorder records the screen (wlr-screencopy, which pleamar-wm has);
the sound comes from PulseAudio / PipeWire: the default output's monitor
(the system's sound) and, with the microphone, the default input recorded
beside it by ffmpeg and mixed in when it stops.

  screenrec.py start AUDIO    AUDIO 0 none, 1 the system's, 2 the system's and the microphone
  screenrec.py stop           ends it; prints the file (~/Videos/Screencasts)
  screenrec.py check          "ok", or what is missing
"""
import datetime, json, os, shutil, signal, subprocess, sys, time

DIR = os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "flamingo", "screenrec")
STATE = os.path.join(DIR, "state.json")

def pactl(*a):
    try:
        return subprocess.run(["pactl", *a], capture_output=True, text=True, timeout=3).stdout.strip()
    except Exception:
        return ""

def default_node(kind):
    """The default output ("sink") or input ("source") by its node name:
    pactl when there is one, else PipeWire's wpctl."""
    name = pactl("get-default-" + kind)
    if name:
        return name
    try:
        out = subprocess.run(["wpctl", "inspect", "@DEFAULT_AUDIO_%s@" % kind.upper()],
                             capture_output=True, text=True, timeout=3).stdout
    except Exception:
        return ""
    for line in out.splitlines():
        line = line.strip().lstrip("* ")
        if line.startswith("node.name"):
            return line.split("=", 1)[1].strip().strip('"')
    return ""

def videos_dir():
    try:
        d = subprocess.run(["xdg-user-dir", "VIDEOS"], capture_output=True, text=True, timeout=3).stdout.strip()
    except Exception:
        d = ""
    if not d or os.path.realpath(d) == os.path.realpath(os.path.expanduser("~")):
        d = os.path.expanduser("~/Videos")
    return os.path.join(d, "Screencasts")

def fail(msg, body):
    if shutil.which("notify-send"):
        subprocess.Popen(["notify-send", "--app-name=Screen Recording", "Screen recording could not start", body], start_new_session=True)
    sys.exit(msg)

def start(audio):
    if not shutil.which("wf-recorder"):
        fail("missing: wf-recorder", "It needs wf-recorder.")
    os.makedirs(DIR, exist_ok=True)
    video = os.path.join(DIR, "video.mkv")
    mic = os.path.join(DIR, "mic.ogg")
    for f in (video, mic):
        if os.path.exists(f):
            os.remove(f)
    cmd = ["wf-recorder", "-y", "-f", video, "-c", "libx264", "-p", "preset=veryfast"]
    if audio >= 1:
        # without pactl or wpctl, the sound server's own name for it
        sink = default_node("sink")
        cmd.append("--audio=" + (sink + ".monitor" if sink else "@DEFAULT_MONITOR@"))
    log = open(os.path.join(DIR, "wf-recorder.log"), "w")
    rec = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True)
    st = {"rec": rec.pid, "mic": None, "audio": audio, "t": time.time()}
    if audio == 2 and shutil.which("ffmpeg"):
        src = default_node("source") or "@DEFAULT_SOURCE@"
        if src:
            m = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "pulse", "-i", src, "-c:a", "libopus", mic],
                                 stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=open(os.path.join(DIR, "mic.log"), "w"),
                                 start_new_session=True)
            st["mic"] = m.pid
    json.dump(st, open(STATE, "w"))
    time.sleep(0.6)
    if rec.poll() is not None:
        fail("wf-recorder stopped at once (see %s)" % os.path.join(DIR, "wf-recorder.log"), "See ~/.cache/flamingo/screenrec/wf-recorder.log.")
    print("ok")

def alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False

def wait_gone(pid, secs):
    t = time.time() + secs
    while time.time() < t and alive(pid):
        time.sleep(0.1)

def stop():
    try:
        st = json.load(open(STATE))
    except Exception:
        sys.exit("not recording")
    os.remove(STATE)
    for key in ("rec", "mic"):
        pid = st.get(key)
        if pid and alive(pid):
            os.kill(pid, signal.SIGINT)        # both write their file's end on SIGINT
    for key in ("rec", "mic"):
        pid = st.get(key)
        if pid:
            wait_gone(pid, 15)
    video = os.path.join(DIR, "video.mkv")
    mic = os.path.join(DIR, "mic.ogg")
    if not os.path.exists(video):
        sys.exit("no recording was written")
    out_dir = videos_dir()
    os.makedirs(out_dir, exist_ok=True)
    # GNOME's name (screencast.js: "Screencast From %Y-%m-%d %H-%M-%S")
    out = os.path.join(out_dir, datetime.datetime.fromtimestamp(st.get("t", time.time())).strftime("Screencast From %Y-%m-%d %H-%M-%S.mp4"))
    if st.get("mic") and os.path.exists(mic) and shutil.which("ffmpeg"):
        if st.get("audio", 0) >= 1:
            fc = ["-filter_complex", "[0:a][1:a]amix=inputs=2:duration=first:dropout_transition=0[a]", "-map", "0:v", "-map", "[a]"]
        else:
            fc = ["-map", "0:v", "-map", "1:a"]
        r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", video, "-i", mic, *fc, "-c:v", "copy", "-c:a", "aac", out])
        if r.returncode != 0:
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", video, "-c", "copy", out])
    elif shutil.which("ffmpeg"):
        r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", video, "-c:v", "copy", "-c:a", "aac", out])
        if r.returncode != 0:
            shutil.copyfile(video, out[:-4] + ".mkv")
            out = out[:-4] + ".mkv"
    else:
        shutil.copyfile(video, out[:-4] + ".mkv")
        out = out[:-4] + ".mkv"
    for f in (video, mic):
        if os.path.exists(f):
            os.remove(f)
    if shutil.which("notify-send"):
        subprocess.Popen(["notify-send", "--app-name=Screen Recording", "--icon=media-record-symbolic",
                          "Screencast recorded", "Saved in Videos › Screencasts."], start_new_session=True)
    print(out)

def main(a):
    if not a or a[0] == "check":
        miss = [c for c in ("wf-recorder", "ffmpeg") if not shutil.which(c)]
        print("missing: " + " ".join(miss) if miss else "ok")
    elif a[0] == "start":
        start(int(a[1]) if len(a) > 1 else 1)
    elif a[0] == "stop":
        stop()
    else:
        sys.exit("unknown: " + a[0])

if __name__ == "__main__":
    main(sys.argv[1:])
