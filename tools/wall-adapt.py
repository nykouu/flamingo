#!/usr/bin/env python3
"""Flamingo: the wallpaper in the theme's colours (Settings › Appearance ›
Background › Adapt to theme colors), without touching the picture.

GNOME's picture-uri keeps naming the original. With the option on and a
theme chosen (Settings › Appearance › Style: a palette, Adaptive…), lutgen
(github.com/ozwaldorf/lutgen-rs, `cargo install lutgen-cli`) makes a copy
mapped onto the theme's colours — its roles and its accents — in
~/.cache/flamingo/wall-adapted, and the shell draws that copy instead
(the scene's wall.shown). Off, it draws the original again: nothing was
changed, so there is nothing to restore.

  wall-adapt.py show PATH     prints the picture to draw for PATH: its adapted
                              copy (made if missing), or PATH itself when the
                              option is off, no theme is on, PATH is not a
                              picture, or lutgen is not installed
  wall-adapt.py thumb PATH    as show, for a small picture (Settings' Layout
                              tiles: the wallpaper's thumbnail, a video's frame),
                              kept in a cache of its own
  wall-adapt.py lut           prints a colour lookup table (.cube) of the theme,
                              or nothing when the option is off or no theme is on
  wall-adapt.py strip         prints that table made small (12 x 12 x 12) and laid
                              out as a strip of 2 x 2 pixel cells, 480 to a row
                              (960 x 8 pixels), for a video wallpaper: the scene
                              draws it under its shader, which reads it there
                              (shaders/wall-lut.wgsl); or nothing, as lut
  wall-adapt.py video PATH    prints a copy of the video PATH in the theme's
                              colours, made once with ffmpeg's lut3d (the
                              table above) and kept; or nothing, as lut. The
                              shell plays it instead of mapping every frame
                              with the shader: one pass less on the card for
                              each frame (logic/wallvideo.luau)
  wall-adapt.py video-cached PATH   that copy if it is made already (and
                              the option is on), else nothing; never makes it
  wall-adapt.py get           prints on or off
  wall-adapt.py set on|off    the option (~/.config/flamingo/settings.conf: adapt_wall)
"""

import hashlib
import json
import os
import shutil
import subprocess
import sys

HOME = os.path.expanduser("~")
CONF_DIR = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.join(HOME, ".config"), "flamingo")
CACHE = os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.join(HOME, ".cache"), "flamingo", "wall-adapted")
HERE = os.path.dirname(os.path.abspath(__file__))
KEEP = 12                      # adapted copies kept (the newest)
PICTURES = (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff")


def conf(cmd, *args):
    r = subprocess.run([sys.executable, os.path.join(HERE, "flamingo-conf.py"), cmd, *args],
                       capture_output=True, text=True)
    return r.stdout


def is_on():
    for line in conf("get-all").splitlines():
        if line.strip() == "adapt_wall=1":
            return True
    return False


def lutgen():
    return shutil.which("lutgen") or (os.path.join(HOME, ".cargo", "bin", "lutgen")
                                      if os.access(os.path.join(HOME, ".cargo", "bin", "lutgen"), os.X_OK) else None)


# Ubuntu's wallpaper palette (design.ubuntu.com brand colours: aubergine
# #2c001e, mid #5e2750, canonical #772953, light aubergine #77216f, orange
# #e95420, warm grey #aea79f), with the deep and pale ends their wallpapers use
UBUNTU = ["1a0014", "2c001e", "3d0a30", "5e2750", "772953", "77216f", "9c3d8c",
          "c34a7a", "e95420", "f29b79", "aea79f", "f2e9f0"]


# Everblush: not its own bright colours but a stormy sea's (the owner's
# picture, 2026-12-07: its darkest, its slate blues and greys, its foam),
# made with Pillow's median cut of it, darkest to lightest
EVERBLUSH = ["1a2326", "1e272b", "232c30", "232e31", "263034", "283237", "2a393d", "303f43",
             "3a484c", "505f62", "6d7c7e", "94a09e", "bac0ba"]


def palette():
    """The theme's colours, or None when GNOME's own style is on."""
    try:
        with open(os.path.join(CONF_DIR, "theme.json")) as f:
            t = json.load(f)
    except (OSError, ValueError):
        return None
    tid = str(t.get("id") or "")
    # GNOME's own styles, and Adaptive (its colours are the wallpaper's): none
    if not tid or tid in ("default", "light", "dark") or tid.startswith("adaptive"):
        return None
    # Yaru: Ubuntu's own wallpapers' purples (aubergine to orange), not the
    # style's greys
    if tid.startswith("yaru"):
        return list(UBUNTU)
    if tid == "dark-everblush":
        return list(EVERBLUSH)
    cols = []
    for v in list((t.get("roles") or {}).values()) + list(t.get("accents") or []):
        if isinstance(v, str) and v.startswith("#") and len(v) in (4, 7):
            v = v[1:].lower()
            if v not in cols:
                cols.append(v)
    return cols or None


def show(path, cache=CACHE, keep=KEEP):
    if not path or not os.path.isfile(path) or not path.lower().endswith(PICTURES):
        return path
    if not is_on():
        return path
    cols = palette()
    lg = lutgen()
    if not cols or not lg:
        if not lg:
            print("wall-adapt: lutgen is not installed (cargo install lutgen-cli)", file=sys.stderr)
        return path
    st = os.stat(path)
    key = hashlib.sha1(json.dumps([os.path.abspath(path), st.st_mtime_ns, st.st_size, cols]).encode()).hexdigest()[:20]
    out = os.path.join(cache, key + ".png")
    if os.path.isfile(out):
        os.utime(out)                      # (the newest kept)
        return out
    os.makedirs(cache, exist_ok=True)
    tmp = out + ".part.png"
    r = subprocess.run([lg, "apply", "-o", tmp, path, "--", *cols], capture_output=True, text=True, timeout=300)
    if r.returncode != 0 or not os.path.isfile(tmp):
        print("wall-adapt: lutgen failed: " + (r.stderr or r.stdout).strip()[-400:], file=sys.stderr)
        try:
            os.remove(tmp)
        except OSError:
            pass
        return path
    os.replace(tmp, out)
    # the oldest copies go
    olds = sorted((os.path.join(cache, f) for f in os.listdir(cache) if f.endswith(".png") and ".part" not in f),
                  key=os.path.getmtime, reverse=True)
    for f in olds[keep:]:
        try:
            os.remove(f)
        except OSError:
            pass
    return out


def lut():
    """lutgen's Hald CLUT of the palette, as an Adobe .cube (cached)."""
    if not is_on():
        return ""
    cols = palette()
    lg = lutgen()
    if not cols or not lg:
        return ""
    LEVEL = 8                                     # 64 steps an axis: smooth, and a small file
    key = hashlib.sha1(json.dumps([cols, LEVEL]).encode()).hexdigest()[:20]
    out = os.path.join(CACHE, key + ".cube")
    if os.path.isfile(out):
        return out
    os.makedirs(CACHE, exist_ok=True)
    hald = os.path.join(CACHE, key + ".hald.png")
    r = subprocess.run([lg, "generate", "-l", str(LEVEL), "-o", hald, "--", *cols], capture_output=True, text=True, timeout=300)
    if r.returncode != 0 or not os.path.isfile(hald):
        print("wall-adapt: lutgen generate failed: " + (r.stderr or r.stdout).strip()[-400:], file=sys.stderr)
        return ""
    from PIL import Image
    im = Image.open(hald).convert("RGB")
    n = LEVEL * LEVEL
    px = im.load()
    w = im.width
    # Hald order (red fastest, then green, then blue) is .cube's order
    lines = ["TITLE \"flamingo\"", "LUT_3D_SIZE %d" % n]
    for i in range(n * n * n):
        rr, gg, bb = px[i % w, i // w]
        lines.append("%.4f %.4f %.4f" % (rr / 255, gg / 255, bb / 255))
    tmp = out + ".part"
    with open(tmp, "w") as f:
        f.write("\n".join(lines) + "\n")
    os.replace(tmp, out)
    os.remove(hald)
    return out


VIDEO_KEEP = 2                 # adapted videos kept (they are big)


def video(path, make=True):
    """The video in the theme's colours, made once (slowly, niced) and kept;
    make False: only the copy already made, or nothing."""
    if not path or not os.path.isfile(path):
        return ""
    cube = lut()
    ff = shutil.which("ffmpeg")
    if not cube or not ff:
        return ""
    st = os.stat(path)
    key = hashlib.sha1(json.dumps([os.path.abspath(path), st.st_mtime_ns, st.st_size, os.path.basename(cube)]).encode()).hexdigest()[:20]
    out = os.path.join(CACHE, key + ".mp4")
    if os.path.isfile(out):
        os.utime(out)
        return out
    if not make:
        return ""
    os.makedirs(CACHE, exist_ok=True)
    tmp = out + ".part.mp4"
    base = [ff, "-nostdin", "-hide_banner", "-loglevel", "error", "-y", "-i", path, "-map", "0:v:0", "-an", "-sn",
            "-vf", "lut3d=file=%s" % cube, "-pix_fmt", "yuv420p"]
    # whichever H.264 encoder this ffmpeg has (Fedora's ffmpeg-free has no
    # x264), else MPEG-4 Part 2, which every ffmpeg can make
    for enc in (["-c:v", "libx264", "-preset", "veryfast", "-crf", "18"],
                ["-c:v", "libopenh264", "-b:v", "12M"],
                ["-c:v", "mpeg4", "-q:v", "2"]):
        try:
            r = subprocess.run(base + enc + [tmp], capture_output=True, text=True, timeout=1800,
                               preexec_fn=lambda: os.nice(10))
        except (OSError, subprocess.TimeoutExpired) as e:
            print("wall-adapt: ffmpeg: %s" % e, file=sys.stderr)
            break
        if r.returncode == 0 and os.path.isfile(tmp) and os.path.getsize(tmp) > 0:
            os.replace(tmp, out)
            olds = sorted((os.path.join(CACHE, f) for f in os.listdir(CACHE) if f.endswith(".mp4") and ".part" not in f),
                          key=os.path.getmtime, reverse=True)
            for f in olds[VIDEO_KEEP:]:
                try:
                    os.remove(f)
                except OSError:
                    pass
            return out
    try:
        os.remove(tmp)
    except OSError:
        pass
    print("wall-adapt: ffmpeg could not make the adapted video", file=sys.stderr)
    return ""


# shaders/wall-lut.wgsl's N, ROW and CELL
STRIP_N, STRIP_ROW, STRIP_CELL = 12, 480, 2


def strip():
    """The theme's .cube, resampled to STRIP_N³ (trilinear, as the card reads
    it) and laid out as shaders/wall-lut.wgsl reads it: red fastest, then
    green, then blue; STRIP_ROW entries a row, each a STRIP_CELL-pixel cell."""
    cube = lut()
    if not cube:
        return ""
    base = os.path.splitext(cube)[0]
    out = "%s.strip%d.png" % (base, STRIP_N)
    if os.path.isfile(out):
        return out
    size, vals = 0, []
    with open(cube) as f:
        for line in f:
            t = line.split()
            if not t:
                continue
            if t[0] == "LUT_3D_SIZE":
                size = int(t[1])
            elif t[0][0].isdigit() or t[0][0] in "-.":
                vals.append(tuple(float(v) for v in t[:3]))
    if size < 2 or len(vals) != size ** 3:
        return ""

    def at(r, g, b):
        return vals[r + g * size + b * size * size]

    def sample(x, y, z):
        # trilinear, the input 0..1 on each axis
        p = [min(max(v, 0.0), 1.0) * (size - 1) for v in (x, y, z)]
        lo = [min(int(v), size - 2) for v in p]
        t = [p[i] - lo[i] for i in range(3)]
        acc = [0.0, 0.0, 0.0]
        for dz in (0, 1):
            for dy in (0, 1):
                for dx in (0, 1):
                    w = (t[0] if dx else 1 - t[0]) * (t[1] if dy else 1 - t[1]) * (t[2] if dz else 1 - t[2])
                    c = at(lo[0] + dx, lo[1] + dy, lo[2] + dz)
                    for k in range(3):
                        acc[k] += w * c[k]
        return acc

    from PIL import Image
    n = STRIP_N
    rows = -(-n ** 3 // STRIP_ROW)
    im = Image.new("RGB", (STRIP_ROW * STRIP_CELL, rows * STRIP_CELL))
    px = im.load()
    for i in range(n ** 3):
        r, g, b = i % n, (i // n) % n, i // (n * n)
        c = sample(r / (n - 1), g / (n - 1), b / (n - 1))
        col = tuple(int(round(min(max(v, 0.0), 1.0) * 255)) for v in c)
        x0, y0 = (i % STRIP_ROW) * STRIP_CELL, (i // STRIP_ROW) * STRIP_CELL
        for dy in range(STRIP_CELL):
            for dx in range(STRIP_CELL):
                px[x0 + dx, y0 + dy] = col
    tmp = out + ".part.png"
    im.save(tmp)
    os.replace(tmp, out)
    return out


def main(a):
    if not a:
        print(__doc__, file=sys.stderr)
        return 2
    if a[0] == "show":
        print(show(a[1] if len(a) > 1 else ""))
    elif a[0] == "thumb":
        # a small picture (Settings' thumbnail of the wallpaper, a video's
        # frame) in the theme's colours, kept apart so it never pushes the
        # shell's full-size copies out of the cache
        print(show(a[1] if len(a) > 1 else "", os.path.join(CACHE, "thumbs"), 24))
    elif a[0] == "lut":
        print(lut())
    elif a[0] == "strip":
        print(strip())
    elif a[0] == "video":
        print(video(a[1] if len(a) > 1 else ""))
    elif a[0] == "video-cached":
        # (a video wallpaper starting: its copy in the theme's colours when
        # one is made already, played from its first picture instead of the
        # original, logic/wallvideo.luau)
        print(video(a[1] if len(a) > 1 else "", make=False) if is_on() else "")
    elif a[0] == "get":
        print("on" if is_on() else "off")
    elif a[0] == "set" and len(a) > 1:
        conf("set", "adapt_wall", "1" if a[1] == "on" else "0")
    else:
        print(__doc__, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
