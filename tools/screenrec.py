#!/usr/bin/env python3
"""Flamingo's screen recording (Quick Settings › Screen Record; logic/screenrec.luau).

wf-recorder records the screen (wlr-screencopy, which pleamar-wm has); on
KDE Plasma (Flamingo Plasma), where there is no wlr-screencopy, the desktop
portal's ScreenCast does: the first monitor, asked once (Plasma's own dialog;
the answer is kept, a restore token in ~/.cache/flamingo/screenrec, so later
recordings start at once), its PipeWire stream recorded by GStreamer
(pipewiresrc, H.264 through VA-API, else x264, else OpenH264) with the system's sound; the
sound comes from PulseAudio / PipeWire: the default output's monitor
(the system's sound) and, with the microphone, the default input recorded
beside it by ffmpeg and mixed in when it stops.

  screenrec.py start AUDIO    AUDIO 0 none, 1 the system's, 2 the system's and the microphone
  screenrec.py start AUDIO X,Y,W,H,SW[,OX,OY,NAME] gif|video
                              a part of a monitor (the screenshot tool's GIF and
                              Video; its logical pixels, SW wide, at OX,OY on the
                              desktop): wf-recorder
                              records just that, the portal's whole monitor is cut
                              to it when it stops; a GIF is made from it by ffmpeg
                              (15 frames a second, at most 960 wide, its own palette)
  screenrec.py start AUDIO GEOM gif|video RADIUS
                              the same, of a window, as Floating Window has it: on
                              nothing, its corners (RADIUS, logical pixels) cut and
                              Adwaita's shadow under it, as the screenshot's
                              (tools/screenshot.py take); a video with its
                              transparency is a WebM (VP9), MP4 has none; and as a
                              GIF's transparency is all or nothing, a GIF's is an
                              animated WebP
  screenrec.py start AUDIO GEOM gif|video RADIUS APP TITLE
                              a window alone (Plasma): KDE's portal records that
                              window's own stream, following it where it goes and
                              with nothing over it; Flamingo's portal is told which
                              (PRESELECT, tools/share-portal.py) so nothing is asked
  screenrec.py follow ID      while a recording runs, where KWin's window ID is
                              (its internalId), a line each time it moves or
                              changes size: "X Y W H MONITOR", logical pixels from
                              that monitor's corner; "gone" when it closes or is
                              minimized (the outline the shell draws around it,
                              logic/screenrec.luau)
  screenrec.py stop           ends it; prints the file (~/Videos/Screencasts)
  screenrec.py cancel         ends it and keeps nothing (the screenshot tool's Cancel)
  screenrec.py check          "ok", or what is missing
  screenrec.py portal AUDIO   (start's, on Plasma: the portal's session and
                              GStreamer, for as long as the recording goes)
"""
import datetime, json, os, re, shutil, signal, subprocess, sys, time

import notify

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

def kde_here():
    return "KDE" in (os.environ.get("XDG_CURRENT_DESKTOP") or "").upper().split(":") or bool(os.environ.get("KDE_FULL_SESSION"))


STATUS = os.path.join(DIR, "portal.status")
FLOAT = 0           # Floating Window: the window's corner radius (start's 5th argument)
WINDOW = None       # a window recorded alone: (app id, title), start's 6th and 7th
# Flamingo's portal (tools/share-portal.py) reads it once, within PRESELECT_SECS,
# for the next request: that window, without asking
PRESELECT = os.path.join(os.environ.get("XDG_RUNTIME_DIR") or "/tmp", "flamingo-share-preselect.json")
PRESELECT_SECS = 10


def parse_geom(g):
    """X,Y,W,H,SW[,OX,OY,NAME] → ints, W and H even (H.264's 4:2:0 wants them so), or None."""
    try:
        f = g.split(",")
        x, y, w, h, sw = [int(float(v)) for v in f[:5]]
        ox, oy = [int(float(v)) for v in f[5:7]] if len(f) >= 7 else (0, 0)
    except (ValueError, AttributeError):
        return None
    name = f[7] if len(f) > 7 and re.fullmatch(r"[\w.-]+", f[7]) else ""
    w, h = max(2, w - w % 2), max(2, h - h % 2)
    return {"x": max(0, x), "y": max(0, y), "w": w, "h": h, "sw": max(1, sw), "ox": ox, "oy": oy, "name": name}


def portal_start(audio, geom=None, kind="video"):
    """Start's way on Plasma: the portal's recorder, detached, waited for
    until it records (the first time, Plasma asks which monitor: a minute)."""
    for c in ("gst-launch-1.0",):
        if not shutil.which(c):
            fail("missing: " + c, "It needs GStreamer (gst-launch-1.0, gst-plugin-pipewire).")
    os.makedirs(DIR, exist_ok=True)
    for f in (os.path.join(DIR, "video.mkv"), os.path.join(DIR, "mic.ogg"), STATUS):
        if os.path.exists(f):
            os.remove(f)
    log = open(os.path.join(DIR, "portal.log"), "w")
    if WINDOW:
        # (the window alone: its own stream, any monitor)
        extra = ["window", WINDOW[0], WINDOW[1]]
    else:
        extra = [geom["name"], str(geom["ox"]), str(geom["oy"])] if geom and geom["name"] else []
    p = subprocess.Popen([sys.executable, os.path.abspath(__file__), "portal", str(audio)] + extra, stdin=subprocess.DEVNULL,
                         stdout=log, stderr=log, start_new_session=True)
    end = time.time() + 120
    while time.time() < end:
        try:
            st = open(STATUS).read().strip()
        except OSError:
            st = ""
        if st == "recording":
            break
        if st.startswith("other "):
            fail("cancelled: another monitor was chosen", "Choose %s: the area you selected is on it." % st[6:])
        if st.startswith("failed") or st == "cancelled" or p.poll() is not None:
            if st == "cancelled":
                sys.exit("cancelled")
            fail("the portal's recording did not start: " + (st or "see %s" % os.path.join(DIR, "portal.log")),
                 "See ~/.cache/flamingo/screenrec/portal.log.")
        time.sleep(0.2)
    else:
        p.send_signal(signal.SIGINT)
        sys.exit("the portal did not answer")
    st = {"rec": p.pid, "mic": None, "audio": audio, "t": time.time(), "portal": True, "geom": geom, "kind": kind,
          "float": FLOAT, "window": bool(WINDOW)}
    if audio == 2 and shutil.which("ffmpeg"):
        src = default_node("source") or "@DEFAULT_SOURCE@"
        m = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "pulse", "-i", src, "-c:a", "libopus",
                              os.path.join(DIR, "mic.ogg")], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                             stderr=open(os.path.join(DIR, "mic.log"), "w"), start_new_session=True)
        st["mic"] = m.pid
    json.dump(st, open(STATE, "w"))
    print("ok")


def portal_record(audio, name="", at=None, window=None):
    """The portal's ScreenCast session and GStreamer, until SIGINT (stop).
    name, at: the monitor it has to be (a part of it was chosen): each has an
    answer kept of its own, and another one chosen in the dialog is refused.
    window: (app id, title), a window's own stream instead, the window named
    to Flamingo's portal beforehand (PRESELECT); kept at the size it starts
    at (a window made bigger or smaller is fitted into it)."""
    TOKEN = os.path.join(DIR, "restore-token" + ("-" + name if name else ""))
    from gi.repository import Gio, GLib
    bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    sender = bus.get_unique_name()[1:].replace(".", "_")
    loop = GLib.MainLoop()
    n = [0]

    def status(v):
        with open(STATUS + ".part", "w") as f:
            f.write(v)
        os.replace(STATUS + ".part", STATUS)

    def request(method, args, sig, opts_at):
        """A portal call that answers through a Request's Response signal."""
        n[0] += 1
        tok = "flamingo%d_%d" % (os.getpid(), n[0])
        path = "/org/freedesktop/portal/desktop/request/%s/%s" % (sender, tok)
        got = {}

        def on_response(conn, snd, obj, iface, sig_, params):
            code, results = params.unpack()
            got["code"], got["results"] = code, results
            loop.quit()
        sub = bus.signal_subscribe("org.freedesktop.portal.Desktop", "org.freedesktop.portal.Request", "Response",
                                   path, None, Gio.DBusSignalFlags.NO_MATCH_RULE, on_response)
        args = list(args)
        args[opts_at] = dict(args[opts_at], handle_token=GLib.Variant("s", tok))
        bus.call_sync("org.freedesktop.portal.Desktop", "/org/freedesktop/portal/desktop",
                      "org.freedesktop.portal.ScreenCast", method, GLib.Variant(sig, tuple(args)), None,
                      Gio.DBusCallFlags.NONE, 10000, None)
        timer = GLib.timeout_add_seconds(110, lambda: (loop.quit(), False)[1])
        loop.run()
        GLib.source_remove(timer) if "code" in got else None
        bus.signal_unsubscribe(sub)
        return got.get("code", 2), got.get("results", {})

    try:
        code, res = request("CreateSession", ({"session_handle_token": GLib.Variant("s", "flamingo%d" % os.getpid())},),
                            "(a{sv})", 0)
        if code != 0:
            status("failed: CreateSession")
            return 1
        session = res["session_handle"]
        try:
            token = "" if window else open(TOKEN).read().strip()
        except OSError:
            token = ""
        opts = {"types": GLib.Variant("u", 2 if window else 1), "multiple": GLib.Variant("b", False),
                "cursor_mode": GLib.Variant("u", 2), "persist_mode": GLib.Variant("u", 0 if window else 2)}
        if token:
            opts["restore_token"] = GLib.Variant("s", token)
        if window:
            with open(PRESELECT + ".part", "w") as f:
                json.dump({"window": list(window), "until": time.time() + PRESELECT_SECS}, f)
            os.replace(PRESELECT + ".part", PRESELECT)
        code, _ = request("SelectSources", (session, opts), "(oa{sv})", 1)
        if code != 0:
            status("cancelled" if code == 1 else "failed: SelectSources")
            return 1
        code, res = request("Start", (session, "", {}), "(osa{sv})", 2)
        if code != 0:
            status("cancelled" if code == 1 else "failed: Start")
            return 1
        if window and os.path.exists(PRESELECT):
            os.remove(PRESELECT)            # (not taken: no one else's to take)
        streams = res.get("streams") or []
        where = streams[0][1].get("position") if streams else None
        size = streams[0][1].get("size") if streams else None
        if at and where and tuple(where) != tuple(at):
            status("other " + name)
            return 1
        if res.get("restore_token"):
            with open(TOKEN, "w") as f:
                f.write(res["restore_token"])
        if not streams:
            status("failed: no stream")
            return 1
        node = streams[0][0]
        ret, fdl = bus.call_with_unix_fd_list_sync("org.freedesktop.portal.Desktop", "/org/freedesktop/portal/desktop",
                                                   "org.freedesktop.portal.ScreenCast", "OpenPipeWireRemote",
                                                   GLib.Variant("(oa{sv})", (session, {})), GLib.VariantType("(h)"),
                                                   Gio.DBusCallFlags.NONE, 10000, None, None)
        fd = fdl.steal_fds()[ret.unpack()[0]]
    except GLib.Error as e:
        status("failed: " + e.message)
        return 1

    video = os.path.join(DIR, "video.mkv")
    src = "pipewiresrc fd=%d path=%d do-timestamp=true keepalive-time=1000 always-copy=true" % (fd, node)

    # (a window's stream changes size with it: kept at the first, the new one fitted in)
    fit = []
    if window and size and size[0] > 1 and size[1] > 1:
        fit = ["videoscale", "add-borders=true", "!", "video/x-raw,width=%d,height=%d,pixel-aspect-ratio=1/1"
               % (size[0] - size[0] % 2, size[1] - size[1] % 2), "!"]

    def pipeline(enc):
        p = [src, "!", "videoconvert", "!"] + fit + ["video/x-raw,format=NV12", "!", "queue", "max-size-buffers=0",
             "max-size-time=0", "max-size-bytes=0", "!"] + enc + ["!", "h264parse", "!", "queue", "!",
             "matroskamux", "name=mux", "!", "filesink", "location=" + video]
        if audio >= 1:
            sink = default_node("sink")
            dev = (sink + ".monitor") if sink else ""
            p += ["pulsesrc"] + (["device=" + dev] if dev else []) + ["do-timestamp=true", "!", "audioconvert", "!",
                  "audioresample", "!", "queue", "!", "opusenc", "!", "mux."]
        return " ".join(p).split(" ")
    encoders = []
    if subprocess.run(["gst-inspect-1.0", "vah264enc"], capture_output=True).returncode == 0:
        encoders.append(["vah264enc"])
    if subprocess.run(["gst-inspect-1.0", "x264enc"], capture_output=True).returncode == 0:
        encoders.append(["x264enc", "speed-preset=veryfast", "tune=zerolatency", "key-int-max=120"])
    # (Fedora's: Cisco's OpenH264, where x264 is not packaged)
    encoders.append(["openh264enc"])
    gst = None
    for enc in encoders:
        gst = subprocess.Popen(["gst-launch-1.0", "-e"] + pipeline(enc), pass_fds=(fd,),
                               stdin=subprocess.DEVNULL)
        time.sleep(1.2)
        if gst.poll() is None:
            break
        print("screenrec: %s did not start" % enc[0], flush=True)
    if gst.poll() is not None:
        status("failed: GStreamer (see portal.log)")
        return 1
    os.close(fd)
    status("recording")

    # stop: SIGINT, handed to GStreamer (-e: it ends the file first)
    def on_int(*_):
        try:
            gst.send_signal(signal.SIGINT)
        except OSError:
            pass
    signal.signal(signal.SIGINT, on_int)
    signal.signal(signal.SIGTERM, on_int)
    gst.wait()
    try:
        bus.call_sync("org.freedesktop.portal.Desktop", session, "org.freedesktop.portal.Session", "Close",
                      None, None, Gio.DBusCallFlags.NONE, 3000, None)
    except GLib.Error:
        pass
    return 0


# (KWin: the window's frame where it is now, each time it moves, to Follow)
FOLLOW_JS = r"""
var id = "%s", w = null, l = workspace.windowList ? workspace.windowList() : workspace.stackingOrder;
for (var i = 0; i < l.length; i++) if (String(l[i].internalId) === id) w = l[i];
function tell() {
    if (!w || w.deleted || w.minimized) { callDBus("org.flamingo.RecFollow", "/Follow", "org.flamingo.RecFollow", "Report", "gone"); return; }
    var f = w.frameGeometry, g = w.output ? w.output.geometry : { x: 0, y: 0 };
    callDBus("org.flamingo.RecFollow", "/Follow", "org.flamingo.RecFollow", "Report",
             [Math.round(f.x - g.x), Math.round(f.y - g.y), Math.round(f.width), Math.round(f.height), String(w.output ? w.output.name : "")].join(" "));
}
if (w) {
    w.frameGeometryChanged.connect(tell);
    if (w.outputChanged) w.outputChanged.connect(tell);
    w.minimizedChanged.connect(tell);
    w.closed.connect(function () { w = null; tell(); });
}
tell();
"""


def follow(wid):
    """FOLLOW_JS in KWin for as long as the recording runs (state.json is
    there), its reports printed; unloaded at the end."""
    if not re.fullmatch(r"[\w{}-]+", wid or ""):
        sys.exit("follow: a KWin window id")
    from gi.repository import Gio, GLib
    bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    loop = GLib.MainLoop()
    node = Gio.DBusNodeInfo.new_for_xml("<node><interface name='org.flamingo.RecFollow'><method name='Report'>"
                                        "<arg type='s' direction='in'/></method></interface></node>")
    last = [None]

    def called(conn, sender, path, iface, method, params, inv):
        line = params.unpack()[0]
        inv.return_value(None)
        if line != last[0]:
            last[0] = line
            try:
                print(line, flush=True)
            except BrokenPipeError:
                loop.quit()
    reg = bus.register_object("/Follow", node.interfaces[0], called, None, None)
    owner = Gio.bus_own_name_on_connection(bus, "org.flamingo.RecFollow", Gio.BusNameOwnerFlags.REPLACE, None, None)
    path = os.path.join(os.environ.get("XDG_RUNTIME_DIR") or "/tmp", "flamingo-recfollow-%d.js" % os.getpid())
    name = "flamingo-recfollow-%d" % os.getpid()
    with open(path, "w") as fh:
        fh.write(FOLLOW_JS % wid)

    def kwin(method, args=None, rtype=None):
        return bus.call_sync("org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting", method, args,
                             GLib.VariantType(rtype) if rtype else None, Gio.DBusCallFlags.NONE, 3000, None)

    def recording():
        if not os.path.exists(STATE):
            loop.quit()
            return False
        return True
    try:
        from gi.repository import GLibUnix
        add_signal = GLibUnix.signal_add
    except ImportError:                     # (PyGObject before 3.50)
        add_signal = GLib.unix_signal_add
    for s in (signal.SIGTERM, signal.SIGINT):
        add_signal(GLib.PRIORITY_DEFAULT, s, lambda *_: (loop.quit(), False)[1])
    try:
        kwin("loadScript", GLib.Variant("(ss)", (path, name)), "(i)")
        kwin("start")
        GLib.timeout_add(500, recording)
        loop.run()
    except GLib.Error as e:
        print("follow: " + e.message, file=sys.stderr)
    finally:
        try:
            kwin("unloadScript", GLib.Variant("(s)", (name,)))
        except GLib.Error:
            pass
        Gio.bus_unown_name(owner)
        bus.unregister_object(reg)
        try:
            os.remove(path)
        except OSError:
            pass


def first_monitor():
    try:
        l = json.loads(subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "displays.py"), "list"],
                                      capture_output=True, text=True, timeout=5).stdout)
        return next((m["name"] for m in l if m["enabled"]), "")
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        return ""


def start(audio, geom=None, kind="video"):
    if kind == "gif" and not shutil.which("ffmpeg"):
        fail("missing: ffmpeg", "A GIF needs ffmpeg.")
    if kde_here():
        return portal_start(audio, geom, kind)
    if not shutil.which("wf-recorder"):
        fail("missing: wf-recorder", "It needs wf-recorder.")
    os.makedirs(DIR, exist_ok=True)
    video = os.path.join(DIR, "video.mkv")
    mic = os.path.join(DIR, "mic.ogg")
    for f in (video, mic):
        if os.path.exists(f):
            os.remove(f)
    cmd = ["wf-recorder", "-y", "-f", video, "-c", "libx264", "-p", "preset=veryfast"]
    if geom:
        cmd += ["-g", "%d,%d %dx%d" % (geom["x"] + geom["ox"], geom["y"] + geom["oy"], geom["w"], geom["h"])]
    else:
        # (with several monitors wf-recorder asks which, on a terminal: the
        # first one, the bar's)
        first = first_monitor()
        if first:
            cmd += ["-o", first]
    if audio >= 1:
        # without pactl or wpctl, the sound server's own name for it
        sink = default_node("sink")
        cmd.append("--audio=" + (sink + ".monitor" if sink else "@DEFAULT_MONITOR@"))
    log = open(os.path.join(DIR, "wf-recorder.log"), "w")
    rec = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True)
    st = {"rec": rec.pid, "mic": None, "audio": audio, "t": time.time(), "kind": kind,
          "geom": geom, "float": FLOAT}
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
            wait_gone(pid, 30 if st.get("portal") else 15)
    video = os.path.join(DIR, "video.mkv")
    mic = os.path.join(DIR, "mic.ogg")
    if not os.path.exists(video):
        sys.exit("no recording was written")
    out_dir = videos_dir()
    os.makedirs(out_dir, exist_ok=True)
    geom = st.get("geom")
    # the portal's whole monitor, cut to the part chosen (wf-recorder's is already)
    # (a window's own stream is the window already)
    crop = crop_filter(video, geom) if (geom and st.get("portal") and not st.get("window")) else None
    # (Floating Window: a GIF of it is an animated WebP, which keeps the shadow)
    floating = floating_parts(video, geom, crop, st.get("float") or 0, False) if geom else None
    if floating:
        return stop_floating(video, mic, out_dir, st, crop, floating, st.get("kind") == "gif")
    if st.get("kind") == "gif":
        return stop_gif(video, mic, out_dir, st, crop)
    if crop:
        cut = os.path.join(DIR, "cut.mkv")
        r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", video, "-vf", crop, "-c:v", "libx264",
                            "-preset", "veryfast", "-c:a", "copy", cut])
        if r.returncode == 0:
            os.replace(cut, video)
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
    notify.send("Screen Recording", "media-record-symbolic", "Screencast recorded", "Saved in Videos › Screencasts.")
    print(out)

def cancel():
    """Ends the recording and throws it away."""
    try:
        st = json.load(open(STATE))
    except Exception:
        sys.exit("not recording")
    os.remove(STATE)
    for key in ("rec", "mic"):
        pid = st.get(key)
        if pid and alive(pid):
            os.kill(pid, signal.SIGINT)
    for key in ("rec", "mic"):
        pid = st.get(key)
        if pid:
            wait_gone(pid, 15)
    for f in ("video.mkv", "mic.ogg", "cut.mkv"):
        p = os.path.join(DIR, f)
        if os.path.exists(p):
            os.remove(p)
    print("cancelled")


def crop_filter(video, geom):
    """ffmpeg's crop for geom (logical pixels of a screen geom.sw wide) on
    the video's own pixels, or None when its size can't be read."""
    try:
        out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                              "stream=width,height", "-of", "csv=p=0", video], capture_output=True, text=True,
                             timeout=10).stdout.strip()
        vw, vh = [int(v) for v in out.split(",")[:2]]
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    k = vw / float(geom["sw"])
    x, y = round(geom["x"] * k), round(geom["y"] * k)
    w, h = min(round(geom["w"] * k), vw - x), min(round(geom["h"] * k), vh - y)
    w, h = w - w % 2, h - h % 2
    if w <= 0 or h <= 0:
        return None
    return "crop=%d:%d:%d:%d" % (w, h, x, y)


def video_size(video):
    """(width, height, seconds) of a recording, or None"""
    try:
        out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                              "stream=width,height:format=duration", "-of", "json", video], capture_output=True,
                             text=True, timeout=10).stdout
        d = json.loads(out)
        s = d["streams"][0]
        return int(s["width"]), int(s["height"]), float(d.get("format", {}).get("duration") or 0)
    except (OSError, ValueError, KeyError, IndexError, subprocess.SubprocessError):
        return None


def floating_parts(video, geom, crop, radius, gif):
    """Floating Window's pieces, drawn once (Pillow): the window's corners as a
    mask, and for a video its shadow on a canvas with room for it (Adwaita's
    0 2 14 at 32 %, as tools/screenshot.py draws a screenshot's). A dict with
    the files, the margin and the length, or None (not floating, or no Pillow)."""
    if radius <= 0 or not shutil.which("ffprobe"):
        return None
    try:
        from PIL import Image, ImageDraw, ImageFilter
    except ImportError:
        return None
    size = video_size(video)
    if not size:
        return None
    w, h, secs = size
    if crop:
        w, h = [int(v) for v in crop[len("crop="):].split(":")[:2]]
    k = w / float(max(geom["w"], 1))
    r = round(radius * k)
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, w - 1, h - 1], radius=r, fill=255)
    if gif:
        # (all or nothing: its corners alone, as the picture's are)
        mask = mask.point(lambda v: 255 if v >= 128 else 0)
    mfile = os.path.join(DIR, "float-mask.png")
    mask.save(mfile)
    parts = {"mask": mfile, "pad": 0, "w": w, "h": h, "secs": secs}
    if not gif:
        pad = round(40 * k)
        pad += pad % 2                       # (4:2:0 wants the canvas even)
        canvas = Image.new("RGBA", (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0))
        dark = Image.new("RGBA", (w, h), (0, 0, 0, round(255 * 0.32)))
        canvas.paste(dark, (pad, pad + round(4 * k)), mask)
        canvas = canvas.filter(ImageFilter.GaussianBlur(14 * k))
        sfile = os.path.join(DIR, "float-shadow.png")
        canvas.save(sfile)
        parts.update(shadow=sfile, pad=pad)
    return parts


def stop_floating(video, mic, out_dir, st, crop, fl, anim=False):
    """Floating Window's: the window on nothing, with its corners and its
    shadow, kept transparent: a WebM (VP9 with an alpha channel; Opus sound),
    or for a GIF (anim) an animated WebP (15 frames a second, at most 960 px
    wide, as the GIF's), beside the screencasts."""
    ext = "webp" if anim else "webm"
    out = os.path.join(out_dir, datetime.datetime.fromtimestamp(st.get("t", time.time())).strftime("Screencast From %Y-%m-%d %H-%M-%S." + ext))
    ins = ["-i", video, "-loop", "1", "-i", fl["shadow"], "-loop", "1", "-i", fl["mask"]]
    vf = "[0:v]setpts=PTS-STARTPTS,%sformat=rgba[v];[2:v]format=gray[m];[v][m]alphamerge=shortest=1[w];[1:v]format=rgba[s];" \
         "[s][w]overlay=%d:%d:shortest=1%s,format=yuva420p[o]" % ((crop + ",") if crop else "", fl["pad"], fl["pad"],
                                                                   ",fps=15,scale='min(iw,960)':-2:flags=lanczos" if anim else "")
    if anim:
        dur = ["-t", "%.3f" % fl["secs"]] if fl["secs"] > 0 else ["-shortest"]
        r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *ins, "-an", "-filter_complex", vf, "-map", "[o]", *dur,
                            "-c:v", "libwebp_anim", "-lossless", "0", "-quality", "80", "-loop", "0", out])
        for f in (video, mic, fl["mask"], fl.get("shadow")):
            if f and os.path.exists(f):
                os.remove(f)
        if r.returncode != 0:
            sys.exit("the floating window's WebP could not be made")
        notify.send("Screen Recording", "media-record-symbolic", "Screencast recorded", "Saved in Videos › Screencasts.")
        print(out)
        return
    maps = ["-map", "[o]"]
    has_mic = bool(st.get("mic")) and os.path.exists(mic)
    if has_mic:
        ins += ["-i", mic]
    if has_mic and st.get("audio", 0) >= 1:
        vf += ";[0:a][3:a]amix=inputs=2:duration=first:dropout_transition=0[a]"
        maps += ["-map", "[a]"]
    elif has_mic:
        maps += ["-map", "3:a"]
    elif st.get("audio", 0) >= 1:
        maps += ["-map", "0:a?"]
    dur = ["-t", "%.3f" % fl["secs"]] if fl["secs"] > 0 else ["-shortest"]
    r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *ins, "-filter_complex", vf, *maps, *dur,
                        "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-b:v", "0", "-crf", "30", "-deadline", "realtime",
                        "-cpu-used", "8", "-row-mt", "1", "-auto-alt-ref", "0", "-c:a", "libopus", out])
    for f in (video, mic, fl["mask"], fl.get("shadow")):
        if f and os.path.exists(f):
            os.remove(f)
    if r.returncode != 0:
        sys.exit("the floating window's video could not be made")
    notify.send("Screen Recording", "media-record-symbolic", "Screencast recorded", "Saved in Videos › Screencasts.")
    print(out)


def stop_gif(video, mic, out_dir, st, crop, fl=None):
    """The recording as a GIF: 15 frames a second, at most 960 px wide, one
    palette made for it (palettegen / paletteuse), beside the screencasts;
    with fl (floating_parts with gif): the window's corners transparent,
    all or nothing (Floating Window makes an animated WebP instead)."""
    out = os.path.join(out_dir, datetime.datetime.fromtimestamp(st.get("t", time.time())).strftime("Screencast From %Y-%m-%d %H-%M-%S.gif"))
    ins = ["-i", video]
    if fl:
        ins += ["-loop", "1", "-i", fl["mask"]]
        vf = "[0:v]setpts=PTS-STARTPTS,%sformat=rgba[v];[1:v]format=gray[m];[v][m]alphamerge=shortest=1," % ((crop + ",") if crop else "") + \
             "fps=15,scale='min(iw,960)':-2:flags=lanczos,split[a][b];" \
             "[a]palettegen=stats_mode=diff:reserve_transparent=1[p];" \
             "[b][p]paletteuse=dither=bayer:bayer_scale=5:diff_mode=rectangle:alpha_threshold=128"
        dur = ["-t", "%.3f" % fl["secs"]] if fl["secs"] > 0 else ["-shortest"]
    else:
        vf = ((crop + ",") if crop else "") + "fps=15,scale='min(iw,960)':-2:flags=lanczos,split[a][b];" \
             "[a]palettegen=stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=5:diff_mode=rectangle"
        dur = []
    r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *ins, "-an", "-filter_complex", vf, *dur, out])
    if fl and os.path.exists(fl["mask"]):
        os.remove(fl["mask"])
    for f in (video, mic):
        if os.path.exists(f):
            os.remove(f)
    if r.returncode != 0:
        sys.exit("the GIF could not be made")
    # (on the clipboard too, as a file a chat or a mail can take)
    if shutil.which("wl-copy"):
        subprocess.Popen(["wl-copy", "-t", "text/uri-list", "file://" + out], stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    notify.send("Screen Recording", "media-record-symbolic", "GIF recorded", "Saved in Videos › Screencasts.")
    print(out)


def main(a):
    if not a or a[0] == "check":
        miss = [c for c in (("gst-launch-1.0",) if kde_here() else ("wf-recorder",)) + ("ffmpeg",) if not shutil.which(c)]
        print("missing: " + " ".join(miss) if miss else "ok")
    elif a[0] == "start":
        geom = parse_geom(a[2]) if len(a) > 2 else None
        kind = a[3] if len(a) > 3 and a[3] in ("gif", "video") else "video"
        global FLOAT, WINDOW
        FLOAT = int(a[4]) if len(a) > 4 and a[4].isdigit() else 0
        WINDOW = (a[5], a[6] if len(a) > 6 else "") if len(a) > 5 and a[5] and kde_here() else None
        start(int(a[1]) if len(a) > 1 else 1, geom, kind)
    elif a[0] == "stop":
        stop()
    elif a[0] == "follow":
        follow(a[1] if len(a) > 1 else "")
    elif a[0] == "cancel":
        cancel()
    elif a[0] == "portal" and len(a) > 2 and a[2] == "window":
        sys.exit(portal_record(int(a[1]), window=(a[3] if len(a) > 3 else "", a[4] if len(a) > 4 else "")))
    elif a[0] == "portal":
        at = (int(a[3]), int(a[4])) if len(a) > 4 else None
        sys.exit(portal_record(int(a[1]) if len(a) > 1 else 1, a[2] if len(a) > 2 else "", at))
    else:
        sys.exit("unknown: " + a[0])

if __name__ == "__main__":
    main(sys.argv[1:])
