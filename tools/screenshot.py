#!/usr/bin/env python3
"""Flamingo's screenshots (parts/screenshot/screenshot.plm, logic/screenshot.luau).

grim takes the picture (wlr-screencopy, which pleamar-wm has); on KDE
Plasma, KWin does (its org.kde.KWin.ScreenShot2, a pipe of raw pixels), which
also says where each window is, so a click there takes it. Each monitor is a
picture of its own, at its own scale; wl-copy puts the result on the clipboard; Pillow crops it, cuts a window out with its corners and a
shadow, and draws the annotations.

  screenshot.py grab                          the monitors, frozen: full-K.png and full-c-K.png (with
                                              the pointer); prints "ok", then "mons JSON": {mons: [{name,
                                              x, y, w, h, file, filec}], cur: the pointer's, or null} in
                                              the order of the shell's copies, and on KDE Plasma "wins
                                              JSON": the windows [{s: the monitor's number, x, y, w, h,
                                              fs, z, active}] in their monitor's logical pixels
  screenshot.py take KIND X Y W H MON PTR ALPHA RADIUS
                                              KIND region | window | screen (monitor MON) | all; the box
                                              in the desktop's logical pixels; PTR 1: with the
                                              pointer; ALPHA 1 (a window): its own corners on a
                                              transparent background, with a shadow. Prints W H
  screenshot.py finish SAVE [ANNOTATIONS.json | -]
                                              the annotations drawn on it; to the clipboard, and
                                              SAVE 1: to ~/Pictures/Screenshots. Prints the path
  screenshot.py notify [PATH]                 GNOME's "Screenshot captured"
  screenshot.py pick X Y                      the colour at (X, Y) of the frozen desktop (logical
                                              pixels): copied as #rrggbb, told, and printed
  screenshot.py thumbs                        each monitor small (share-K.jpg, 360 px tall), for
                                              the screen-share dialog's displays; prints "thumbs
                                              JSON": their paths in the order of the shell's copies
  screenshot.py check                         "ok", or what is missing
"""
import datetime, json, os, shutil, subprocess, sys

DIR = os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "flamingo", "screenshot")
META, SHOT, OUT = (os.path.join(DIR, n) for n in ("monitors.json", "shot.png", "result.png"))
# a window alone: its box taken live while the shell draws it above the
# others (and shows the frozen screen on a surface pictures leave out)
WIN = os.path.join(DIR, "window.png")
# = theme/palette.plm adw.red_3, yellow_3, green_4, blue_3, light_1, dark_5
COLORS = [(0xe0, 0x1b, 0x24), (0xf6, 0xd3, 0x2d), (0x2e, 0xc2, 0x7e), (0x35, 0x84, 0xe4), (255, 255, 255), (0, 0, 0)]


def need(*cmds):
    miss = [c for c in cmds if not shutil.which(c)]
    if miss:
        sys.exit("missing: " + " ".join(miss))


def kwin_here():
    """KDE Plasma's KWin, with its screenshot interface (Flamingo Plasma)."""
    if "KDE" not in (os.environ.get("XDG_CURRENT_DESKTOP") or "").upper().split(":") and not os.environ.get("KDE_FULL_SESSION"):
        return False
    try:
        r = subprocess.run(["gdbus", "introspect", "--session", "--dest", "org.kde.KWin", "--object-path",
                            "/org/kde/KWin/ScreenShot2"], capture_output=True, text=True, timeout=3)
        return "CaptureScreen" in r.stdout
    except Exception:
        return False


# KWin's monitors, its windows on them on the workspace shown, and which
# monitor the pointer is on, from a KWin script that calls back here
# (org.flamingo.Shot, for as long as it takes)
SHOT_JS = r"""
var mons = [], l = workspace.screens || [], c = workspace.cursorPos, cur = "";
for (var i = 0; i < l.length; i++) {
    var g = l[i].geometry;
    mons.push({ name: String(l[i].name), x: g.x, y: g.y, w: g.width, h: g.height });
    if (c && c.x >= g.x && c.x < g.x + g.width && c.y >= g.y && c.y < g.y + g.height) cur = String(l[i].name);
}
var out = [], a = workspace.activeWindow;
// (each monitor may show a workspace of its own: PerOutputVirtualDesktops)
function deskOn(s) {
    return s && workspace.currentDesktopForScreen ? workspace.currentDesktopForScreen(s) : workspace.currentDesktop;
}
l = workspace.stackingOrder || [];
for (var i = 0; i < l.length; i++) {
    var w = l[i];
    if (!(w.normalWindow || w.dialog) || w.popupWindow || w.minimized || w.deleted || (w.skipTaskbar && !w.dialog) || !w.output) continue;
    if (!w.onAllDesktops && w.desktops && w.desktops.indexOf(deskOn(w.output)) === -1) continue;
    var f = w.frameGeometry, g = w.output.geometry;
    // (something over it, whatever it is: another window, one always on
    // top; not the shell's own surfaces, which are the whole monitor's)
    var over = false;
    for (var j = i + 1; j < l.length && !over; j++) {
        var o = l[j], q = o.frameGeometry;
        if (o.minimized || o.deleted || o.desktopWindow || (String(o.resourceClass) === "pleamar" && o.skipTaskbar)) continue;
        if (!o.onAllDesktops && o.desktops && o.output && o.desktops.indexOf(deskOn(o.output)) === -1) continue;
        // (its shadow falls on it too)
        over = q.x - 24 < f.x + f.width && q.x + q.width + 24 > f.x && q.y - 24 < f.y + f.height && q.y + q.height + 24 > f.y;
    }
    out.push({ id: String(w.internalId), over: over, on: String(w.output.name), x: f.x - g.x, y: f.y - g.y, w: f.width, h: f.height, fs: !!w.fullScreen, z: i, active: w === a,
               app: String(w.desktopFileName || w.resourceClass || ""), title: String(w.caption || "") });
}
callDBus("org.flamingo.Shot", "/Shot", "org.flamingo.Shot", "Report", JSON.stringify({ mons: mons, cur: cur, wins: out }));
"""


def kwin_report():
    from gi.repository import Gio, GLib
    bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    got = {}
    loop = GLib.MainLoop()
    node = Gio.DBusNodeInfo.new_for_xml("<node><interface name='org.flamingo.Shot'><method name='Report'>"
                                        "<arg type='s' direction='in'/></method></interface></node>")

    def called(conn, sender, path, iface, method, params, inv):
        try:
            got.update(json.loads(params.unpack()[0]))
        except ValueError:
            pass
        inv.return_value(None)
        loop.quit()
    reg = bus.register_object("/Shot", node.interfaces[0], called, None, None)
    owner = Gio.bus_own_name_on_connection(bus, "org.flamingo.Shot", Gio.BusNameOwnerFlags.REPLACE, None, None)
    path = os.path.join(os.environ.get("XDG_RUNTIME_DIR") or "/tmp", "flamingo-shot-%d.js" % os.getpid())
    name = "flamingo-shot-%d" % os.getpid()
    with open(path, "w") as fh:
        fh.write(SHOT_JS)

    def kwin(obj, iface, method, args=None, rtype=None):
        return bus.call_sync("org.kde.KWin", obj, iface, method, args, GLib.VariantType(rtype) if rtype else None,
                             Gio.DBusCallFlags.NONE, 3000, None)
    try:
        sid = kwin("/Scripting", "org.kde.kwin.Scripting", "loadScript", GLib.Variant("(ss)", (path, name)), "(i)").unpack()[0]
        # (Scripting.start runs it: /Scripting/ScriptN can be another script's,
        # KWin numbering a new one by how many it holds; tools/lite-windows.py)
        kwin("/Scripting", "org.kde.kwin.Scripting", "start")
        GLib.timeout_add(2000, loop.quit)
        loop.run()
    except GLib.Error as e:
        print("screenshot: KWin's windows: " + e.message, file=sys.stderr)
    finally:
        try:
            kwin("/Scripting", "org.kde.kwin.Scripting", "unloadScript", GLib.Variant("(s)", (name,)))
        except GLib.Error:
            pass
        Gio.bus_unown_name(owner)
        bus.unregister_object(reg)
        try:
            os.remove(path)
        except OSError:
            pass
    return got


# QImage's formats KWin hands over (its enum's numbers) and how Pillow reads
# their bytes (little-endian: Qt's 32-bit ARGB is B, G, R, A in memory)
QIMAGE = {4: ("RGB", "BGRX"), 5: ("RGBA", "BGRA"), 6: ("RGBA", "BGRA"),
          16: ("RGB", "RGBX"), 17: ("RGBA", "RGBA"), 18: ("RGBA", "RGBA"), 29: ("RGB", "BGR")}


def kwin_capture(screen, cursor, window=None):
    """KWin's picture of that monitor (all of them with no name), or of a
    window alone (its internalId), as Pillow's image."""
    from gi.repository import Gio, GLib
    from PIL import Image
    bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    r, w = os.pipe()
    fds = Gio.UnixFDList.new()
    fds.append(w)
    os.close(w)
    opts = {"include-cursor": GLib.Variant("b", cursor), "native-resolution": GLib.Variant("b", True),
            "hide-caller-windows": GLib.Variant("b", False)}
    if window:
        opts = {"include-cursor": GLib.Variant("b", cursor), "native-resolution": GLib.Variant("b", True),
                "include-decoration": GLib.Variant("b", True), "include-shadow": GLib.Variant("b", False)}
        method, args, sig = "CaptureWindow", (window, opts, 0), "(sa{sv}h)"
    elif screen:
        method, args, sig = "CaptureScreen", (screen, opts, 0), "(sa{sv}h)"
    else:
        method, args, sig = "CaptureWorkspace", (opts, 0), "(a{sv}h)"
    res, _ = bus.call_with_unix_fd_list_sync("org.kde.KWin", "/org/kde/KWin/ScreenShot2", "org.kde.KWin.ScreenShot2",
                                             method, GLib.Variant(sig, args), GLib.VariantType("(a{sv})"),
                                             Gio.DBusCallFlags.NONE, 10000, fds, None)
    # (the list's own copy of the pipe's end closed, or no end of file comes)
    for fd in fds.steal_fds():
        os.close(fd)
    info = res.unpack()[0]
    fmt = QIMAGE.get(int(info.get("format", -1)))
    if not fmt:
        os.close(r)
        raise RuntimeError("KWin's picture is in a format this does not read (QImage %s)" % info.get("format"))
    width, height, stride = int(info["width"]), int(info["height"]), int(info["stride"])
    need_ = stride * height
    raw = bytearray()
    while len(raw) < need_:
        b = os.read(r, min(1 << 20, need_ - len(raw)))
        if not b:
            break
        raw += b
    os.close(r)
    if len(raw) < need_:
        raise RuntimeError("KWin's picture came short (%d of %d bytes)" % (len(raw), need_))
    return Image.frombuffer(fmt[0], (width, height), bytes(raw), "raw", fmt[1], stride, 1)


def kwin_grab():
    from concurrent.futures import ThreadPoolExecutor
    os.makedirs(DIR, exist_ok=True)
    rep = kwin_report()
    mons = rep.get("mons") or []
    if not mons:
        sys.exit("KWin did not say its monitors")
    # (in the order pleamar numbers the shell's copies, the bar's monitor
    # being any of them)
    main = 0
    try:
        import monitors
        o = monitors.Order().state()
        by = {m["name"]: m for m in mons}
        if o and all(n in by for n in o["names"]):
            mons, main = [by[n] for n in o["names"]], o["main"]
    except Exception as e:
        print("screenshot: the monitors' order:", e, file=sys.stderr)
    place = {m["name"]: k for k, m in enumerate(mons)}
    cur = place.get(rep.get("cur"), main)
    jobs = []
    with ThreadPoolExecutor(4) as pool:
        for k, m in enumerate(mons):
            m["file"] = m["filec"] = "full-%d.png" % k
            # with the pointer: only where it is (the others' is the same picture)
            for cursor in ((False, True) if k == cur else (False,)):
                im = kwin_capture(m["name"], cursor).convert("RGB")
                if cursor:
                    m["filec"] = "full-c-%d.png" % k
                jobs.append(pool.submit(im.save, os.path.join(DIR, m["filec"] if cursor else m["file"]), compress_level=0))
        for j in jobs:
            j.result()
    wins = [dict(w, s=place[w["on"]]) for w in rep.get("wins") or [] if w.get("on") in place]
    said(mons, cur)
    print("wins " + json.dumps(wins))


def thumbs():
    """The monitors as they are now, small: the screen-share dialog's
    pictures of its displays (parts/modals/screenshare.plm), taken before
    the dialog shows. Not the frozen screenshot's files."""
    from PIL import Image
    os.makedirs(DIR, exist_ok=True)
    pics = []
    if kwin_here():
        rep = kwin_report()
        mons = rep.get("mons") or []
        try:
            import monitors
            o = monitors.Order().state()
            by = {m["name"]: m for m in mons}
            if o and all(n in by for n in o["names"]):
                mons = [by[n] for n in o["names"]]
        except Exception as e:
            print("screenshot: the monitors' order:", e, file=sys.stderr)
        pics = [kwin_capture(m["name"], False) for m in mons]
    else:
        need("grim")
        names = []
        try:
            import displays
            names = [d["name"] for d in displays.current() if d["enabled"]]
        except (Exception, SystemExit) as e:
            print("screenshot: the monitors:", e, file=sys.stderr)
        for k, n in enumerate(names or [""]):
            tmp = os.path.join(DIR, "share-raw-%d.ppm" % k)
            if subprocess.run(["grim", "-t", "ppm"] + (["-o", n] if n else []) + [tmp]).returncode == 0:
                pics.append(Image.open(tmp))
    out = []
    for k, im in enumerate(pics):
        im = im.convert("RGB")
        im.thumbnail((10000, 360), Image.BILINEAR)
        p = os.path.join(DIR, "share-%d.jpg" % k)
        im.save(p, quality=85)
        out.append(p)
    print("thumbs " + json.dumps(out))


def said(mons, cur):
    """What was taken: kept for `take`, `pick`, and told to the shell."""
    with open(META, "w") as f:
        json.dump({"mons": mons, "cur": cur}, f)
    print("ok")
    print("mons " + json.dumps({"mons": mons, "cur": cur}))


def grab():
    # (KWin first: grim may be installed, but KWin has no wlr-screencopy for it)
    if kwin_here():
        return kwin_grab()
    need("grim")
    os.makedirs(DIR, exist_ok=True)
    # the monitors, as pleamar-wm numbers the shell's copies (tools/displays.py;
    # one picture of everything where the compositor does not say them)
    mons = []
    try:
        import displays
        for d in displays.current():
            if d["enabled"] and 0 <= d["mode"] < len(d["modes"]):
                m, sc = d["modes"][d["mode"]], d["scale"] or 1
                w, h = round(m["w"] / sc), round(m["h"] / sc)
                if d["transform"] % 2:
                    w, h = h, w
                mons.append({"name": d["name"], "x": d["x"], "y": d["y"], "w": w, "h": h})
    except (Exception, SystemExit) as e:
        print("screenshot: the monitors:", e, file=sys.stderr)
    one = not mons
    if one:
        mons = [{"name": "", "x": 0, "y": 0, "w": 0, "h": 0}]
    # all at once, uncompressed (-l 0): PNG compression was most of the wait
    procs = []
    for k, m in enumerate(mons):
        m["file"], m["filec"] = "full-%d.png" % k, "full-c-%d.png" % k
        which = ["-o", m["name"]] if not one else []
        procs.append(subprocess.Popen(["grim", "-l", "0"] + which + [os.path.join(DIR, m["file"])]))
        procs.append(subprocess.Popen(["grim", "-l", "0", "-c"] + which + [os.path.join(DIR, m["filec"])]))
    if any([p.wait() for p in procs]):
        sys.exit("grim failed")
    if one:
        # the size from the PNG's header (IHDR), without loading Pillow
        with open(os.path.join(DIR, mons[0]["file"]), "rb") as f:
            head = f.read(24)
        mons[0]["w"], mons[0]["h"] = int.from_bytes(head[16:20], "big"), int.from_bytes(head[20:24], "big")
    said(mons, None)


def rounded_mask(size, r):
    from PIL import Image, ImageDraw
    m = Image.new("L", size, 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, size[0] - 1, size[1] - 1], radius=r, fill=255)
    return m


def grab_window(x, y, w, h, ptr):
    """The box of a window, taken live (logical pixels): grim -g."""
    need("grim")
    os.makedirs(DIR, exist_ok=True)
    if os.path.exists(WIN):
        os.remove(WIN)
    cmd = ["grim", "-l", "0", "-g", "%d,%d %dx%d" % (round(x), round(y), max(1, round(w)), max(1, round(h)))]
    if ptr:
        cmd.append("-c")
    if subprocess.run(cmd + [WIN]).returncode != 0:
        sys.exit("grim failed")
    print("ok")


def kwin_alone(window, im, k, box, here, ptr):
    """The window without what covers it: KWin's picture of it alone, where
    the box is (im: the box cut from the screen, its size and place). What is
    see-through in it shows the wallpaper, blurred as the glass has it
    (tools/lens-wall.py), not the windows that were over it."""
    from PIL import Image
    # (QImage's 5 and 6 are both B, G, R, A; KWin gives 6, premultiplied)
    win = kwin_capture(None, ptr, window).convert("RGBA")
    back = Image.new("RGBA", im.size, (34, 34, 38, 255))
    lens = os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "flamingo", "lens.png")
    x0, y0 = max(box[0], here["x"]), max(box[1], here["y"])
    try:
        wall = Image.open(lens).convert("RGB")
        s = max(here["w"] / wall.width, here["h"] / wall.height)
        # (the part of it under the window, laid on the monitor as cover)
        ox, oy = (here["w"] - wall.width * s) / 2, (here["h"] - wall.height * s) / 2
        l, t = (x0 - here["x"] - ox) / s, (y0 - here["y"] - oy) / s
        back = wall.resize(im.size, Image.BILINEAR, (max(0, l), max(0, t), min(wall.width, l + im.size[0] / k / s),
                                                     min(wall.height, t + im.size[1] / k / s))).convert("RGBA")
    except (OSError, ValueError):
        pass
    full = (max(1, round(box[2] * k)), max(1, round(box[3] * k)))
    if abs(win.size[0] - full[0]) > 2 or abs(win.size[1] - full[1]) > 2:
        win = win.resize(full, Image.LANCZOS)
    at = (round((box[0] - x0) * k), round((box[1] - y0) * k))
    # (premultiplied: over what is behind it, colour plus what it lets through)
    lay = Image.new("RGBA", im.size, (0, 0, 0, 0))
    lay.paste(win, at)
    from PIL import ImageChops
    a = lay.getchannel("A")
    through = Image.merge("RGB", [ImageChops.invert(a)] * 3)
    return ImageChops.add(lay.convert("RGB"), ImageChops.multiply(back.convert("RGB"), through)).convert("RGBA")


def taken():
    with open(META) as f:
        return json.load(f)["mons"]


def cut(box, ptr, only=None):
    """(x, y, w, h), the desktop's logical pixels, out of the monitors'
    pictures: (the picture, its scale). Over several monitors they are put
    side by side at the sharpest one's scale; where there is none, nothing."""
    from PIL import Image
    x, y, w, h = box
    parts = []
    for m in (taken() if only is None else [only]):
        x0, y0 = max(x, m["x"]), max(y, m["y"])
        x1, y1 = min(x + w, m["x"] + m["w"]), min(y + h, m["y"] + m["h"])
        if x1 > x0 and y1 > y0:
            im = Image.open(os.path.join(DIR, m["filec" if ptr else "file"]))
            parts.append((m, im, im.size[0] / float(m["w"]), (x0, y0, x1, y1)))
    if not parts:
        sys.exit("nothing there to take")

    def part(m, im, k, r):
        return im.crop((max(0, round((r[0] - m["x"]) * k)), max(0, round((r[1] - m["y"]) * k)),
                        min(im.size[0], round((r[2] - m["x"]) * k)), min(im.size[1], round((r[3] - m["y"]) * k)))).convert("RGBA")
    if len(parts) == 1:
        return part(*parts[0]), parts[0][2]
    K = max(k for _, _, k, _ in parts)
    # (no more than the monitors cover)
    left, top = min(r[0] for *_, r in parts), min(r[1] for *_, r in parts)
    right, bottom = max(r[2] for *_, r in parts), max(r[3] for *_, r in parts)
    out = Image.new("RGBA", (round((right - left) * K), round((bottom - top) * K)), (0, 0, 0, 0))
    for m, im, k, r in parts:
        px, py = round((r[0] - left) * K), round((r[1] - top) * K)
        size = (round((r[2] - left) * K) - px, round((r[3] - top) * K) - py)
        p = part(m, im, k, r)
        out.paste(p if p.size == size else p.resize(size, Image.LANCZOS), (px, py))
    return out, K


def take(kind, x, y, w, h, mon, ptr, alpha, radius, live=False, window=""):
    from PIL import Image, ImageFilter
    mons = taken()
    here = mons[int(mon)] if 0 <= int(mon) < len(mons) else mons[0]
    if kind == "screen":
        x, y, w, h = here["x"], here["y"], here["w"], here["h"]
    elif kind == "all":
        x, y = min(m["x"] for m in mons), min(m["y"] for m in mons)
        w, h = max(m["x"] + m["w"] for m in mons) - x, max(m["y"] + m["h"] for m in mons) - y
    # (a window's box: its own monitor's picture alone, what KWin says it is on)
    im, k = cut((x, y, w, h), ptr, here if kind in ("window", "screen") else None)
    # a window taken alone (grab_window): what covered it is not in it
    if kind == "window" and live and os.path.exists(WIN):
        im = Image.open(WIN).convert("RGBA")
    elif kind == "window" and window:
        try:
            im = kwin_alone(window, im, k, (x, y, w, h), here, ptr)
        except Exception as e:      # (closed meanwhile: as it was on the screen)
            print("screenshot: the window alone:", e, file=sys.stderr)
    if kind == "window" and alpha:
        # the window's own corners, on nothing, with a soft shadow below it
        # (Adwaita's window shadow: 0 2 14 rgba(0,0,0,.24), as libadwaita draws it)
        r = round(radius * k)
        im.putalpha(rounded_mask(im.size, r))
        pad = round(40 * k)
        canvas = Image.new("RGBA", (im.size[0] + 2 * pad, im.size[1] + 2 * pad), (0, 0, 0, 0))
        sh_ = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        dark = Image.new("RGBA", im.size, (0, 0, 0, round(255 * 0.32)))
        sh_.paste(dark, (pad, pad + round(4 * k)), rounded_mask(im.size, r))
        sh_ = sh_.filter(ImageFilter.GaussianBlur(14 * k))
        canvas = Image.alpha_composite(canvas, sh_)
        canvas.alpha_composite(im, (pad, pad))
        im = canvas
    im.save(SHOT)
    shutil.copyfile(SHOT, OUT)
    print(im.size[0], im.size[1])


def annotate(items):
    from PIL import Image, ImageDraw, ImageFilter
    im = Image.open(SHOT).convert("RGBA")
    W, H = im.size
    s = max(W, H) / 1000.0
    over = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(over)
    for a in items:
        k = int(a.get("k", 0))
        c = COLORS[int(a.get("c", 0)) % len(COLORS)]
        x0, y0, x1, y1 = a["x0"] * W, a["y0"] * H, a["x1"] * W, a["y1"] * H
        if k == 0:            # pen
            wd = max(2, round(4 * s))
            d.line([x0, y0, x1, y1], fill=c + (255,), width=wd)
            for px, py in ((x0, y0), (x1, y1)):
                d.ellipse([px - wd / 2, py - wd / 2, px + wd / 2, py + wd / 2], fill=c + (255,))
        elif k == 1:          # highlighter: wide, half see-through (drawn on its own layer below)
            pass
        elif k == 2:          # arrow
            import math
            wd = max(2, round(4 * s))
            d.line([x0, y0, x1, y1], fill=c + (255,), width=wd)
            ang = math.atan2(y1 - y0, x1 - x0)
            L = 18 * s + 2 * wd
            for t in (ang + 2.6, ang - 2.6):
                d.line([x1, y1, x1 + L * math.cos(t), y1 + L * math.sin(t)], fill=c + (255,), width=wd)
        elif k == 3:          # box
            wd = max(2, round(4 * s))
            d.rectangle([min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)], outline=c + (255,), width=wd)
        elif k == 4:          # redact: pixelated
            b = [int(min(x0, x1)), int(min(y0, y1)), int(max(x0, x1)), int(max(y0, y1))]
            if b[2] - b[0] > 1 and b[3] - b[1] > 1:
                part = im.crop(b)
                n = max(1, round(14 * s))
                part = part.resize((max(1, part.size[0] // n), max(1, part.size[1] // n)), Image.BILINEAR).resize(part.size, Image.NEAREST)
                im.paste(part, b)
    # the highlighter's strokes, on a layer of their own at 40 %
    hl = Image.new("RGBA", im.size, (0, 0, 0, 0))
    hd = ImageDraw.Draw(hl)
    for a in items:
        if int(a.get("k", 0)) == 1:
            c = COLORS[int(a.get("c", 0)) % len(COLORS)]
            wd = max(6, round(18 * s))
            hd.line([a["x0"] * W, a["y0"] * H, a["x1"] * W, a["y1"] * H], fill=c + (255,), width=wd, joint="curve")
    a_ = hl.getchannel("A").point(lambda v: int(v * 0.4))
    hl.putalpha(a_)
    im = Image.alpha_composite(im, hl)
    im = Image.alpha_composite(im, over)
    return im


def notify(path):
    """GNOME's notification (screenshot.js: "Screenshot captured")."""
    body = "You can paste the image from the clipboard."
    if path:
        body += " Saved in Pictures › Screenshots."
    import notify as note
    note.send("Screenshot", path or OUT, "Screenshot captured", body)


def finish(save, annotations=None, replace=""):
    items = []
    if annotations == "-":
        try:
            items = json.loads(sys.stdin.read() or "[]")
        except Exception:
            items = []
    elif annotations and os.path.exists(annotations):
        items = json.load(open(annotations))
    im = annotate(items) if items else None
    if im is not None:
        im.save(OUT)
    elif not os.path.exists(OUT):
        shutil.copyfile(SHOT, OUT)
    path = ""
    if replace and os.path.isfile(replace) and os.path.dirname(replace).endswith("Screenshots"):
        os.remove(replace)                   # the copy saved before the annotations
    if save:
        try:
            pics = subprocess.run(["xdg-user-dir", "PICTURES"], capture_output=True, text=True).stdout.strip()
        except Exception:
            pics = ""
        # (xdg-user-dir says the home folder itself when none is set)
        if not pics or os.path.realpath(pics) == os.path.realpath(os.path.expanduser("~")):
            pics = os.path.expanduser("~/Pictures")
        d = os.path.join(pics, "Screenshots")
        os.makedirs(d, exist_ok=True)
        # GNOME's name (screenshot-ui: "Screenshot From %Y-%m-%d %H-%M-%S")
        path = os.path.join(d, datetime.datetime.now().strftime("Screenshot From %Y-%m-%d %H-%M-%S.png"))
        shutil.copyfile(OUT, path)
    if shutil.which("wl-copy"):
        with open(OUT, "rb") as f:
            subprocess.Popen(["wl-copy", "--type", "image/png"], stdin=f, start_new_session=True,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        print("missing: wl-copy", file=sys.stderr)
    print(path)


def pick(x, y):
    """Quick Settings' Color Picker: the pixel under the pointer of the
    screen taken by grab() (the desktop's logical pixels), as #rrggbb, to the
    clipboard and a notification."""
    from PIL import Image
    mons = taken()
    m = next((m for m in mons if m["x"] <= x < m["x"] + m["w"] and m["y"] <= y < m["y"] + m["h"]), mons[0])
    im = Image.open(os.path.join(DIR, m["file"])).convert("RGB")
    px = min(max(int((x - m["x"]) * im.width / max(m["w"], 1)), 0), im.width - 1)
    py = min(max(int((y - m["y"]) * im.height / max(m["h"], 1)), 0), im.height - 1)
    hexc = "#%02x%02x%02x" % im.getpixel((px, py))
    if shutil.which("wl-copy"):
        # (it stays to serve the clipboard: on its own, not holding our output open)
        subprocess.Popen(["wl-copy", hexc], start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    import notify as note
    if note.wanted():
        note.send("Color Picker", swatch(im.getpixel((px, py)), hexc) or "color-select-symbolic",
                  "Color copied", hexc + " is on the clipboard.")
    print(hexc)


def swatch(rgb, hexc):
    """The notification's icon: a rounded square of the colour picked
    (~/.cache/flamingo/color-pick/RRGGBB.png, the last 16 kept), with a
    faint rim so white on a light card and black on a dark one still show."""
    from PIL import Image, ImageDraw
    d = os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "flamingo", "color-pick")
    path = os.path.join(d, hexc.lstrip("#") + ".png")
    try:
        os.makedirs(d, exist_ok=True)
        if not os.path.isfile(path):
            k, n = 4, 128          # drawn 4× larger, then scaled down: smooth corners
            big = Image.new("RGBA", (n * k, n * k), (0, 0, 0, 0))
            dr = ImageDraw.Draw(big)
            box = [4 * k, 4 * k, (n - 4) * k - 1, (n - 4) * k - 1]
            lum = (0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]) / 255
            rim = (255, 255, 255, 46) if lum < 0.5 else (0, 0, 0, 38)
            dr.rounded_rectangle(box, radius=28 * k, fill=rim)
            inset = [v + (2 * k if i < 2 else -2 * k) for i, v in enumerate(box)]
            dr.rounded_rectangle(inset, radius=26 * k, fill=tuple(rgb) + (255,))
            big.resize((n, n), Image.LANCZOS).save(path + ".part.png")
            os.replace(path + ".part.png", path)
        old = sorted((os.path.join(d, f) for f in os.listdir(d) if f.endswith(".png")), key=os.path.getmtime)
        for f in old[:-16]:
            if f != path:
                os.remove(f)
        os.utime(path)
        return path
    except Exception as e:
        print("screenshot: the swatch:", e, file=sys.stderr)
        return ""


def main(a):
    if not a or a[0] == "check":
        miss = [c for c in ("wl-copy",) if not shutil.which(c)]
        if not shutil.which("grim") and not kwin_here():
            miss.insert(0, "grim")
        print("missing: " + " ".join(miss) if miss else "ok")
    elif a[0] == "grab":
        grab()
    elif a[0] == "thumbs":
        thumbs()
    elif a[0] == "take":
        take(a[1], *(float(v) for v in a[2:7]), a[7] == "1", a[8] == "1", float(a[9]), len(a) > 10 and a[10] == "live",
             a[11] if len(a) > 11 else "")
    elif a[0] == "grabwin":
        grab_window(*(float(v) for v in a[1:5]), len(a) > 5 and a[5] == "1")
    elif a[0] == "finish":
        finish(a[1] == "1", a[2] if len(a) > 2 else None, a[3] if len(a) > 3 else "")
    elif a[0] == "pick":
        pick(*(float(v) for v in a[1:3]))
    elif a[0] == "notify":
        notify(a[1] if len(a) > 1 else "")
    else:
        sys.exit("unknown: " + a[0])


if __name__ == "__main__":
    main(sys.argv[1:])
