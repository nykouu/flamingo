#!/usr/bin/env python3
"""Flamingo: the picture glass blurs when Window Effect shows only the
wallpaper behind the windows (session.plm `lens = image`): the wallpaper
shown (or its adapted copy), at most 1920 px wide, as
~/.cache/flamingo/lens.png. A video wallpaper's first frame, if ffmpeg can
take it; anything that is not a picture leaves the old one.

Also the lock screen's blurred wallpaper, ~/.cache/flamingo/lock-blur.png.

  python3 lens-wall.py PATH
"""
import os, shutil, subprocess, sys

OUT = os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "flamingo", "lens.png")
# the lock screen's background: GNOME's BLUR_RADIUS 90 (a gaussian of sigma 45
# at 1920 px), worked out at a quarter of the size (sigma 11.25) and stretched
# back by the scene, which keeps it smooth: parts/lock/lock.plm lkblur
LOCK = os.path.join(os.path.dirname(OUT), "lock-blur.png")

def main(a):
    if not a:
        sys.exit(__doc__)
    path = a[0].split("?")[0]
    if path.startswith("file://"):
        path = path[7:]
    if not os.path.isfile(path):
        sys.exit("no such file: " + path)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    from PIL import Image
    src = path
    tmp = OUT + ".frame.png"
    # a video: its still frame (wall-still.py: a second in, the first is often black)
    if path.lower().endswith((".mp4", ".webm", ".mkv", ".mov", ".avi", ".m4v", ".ogv")):
        try:
            still = subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.realpath(__file__)), "wall-still.py"), path],
                                   capture_output=True, text=True, timeout=90).stdout.strip()
        except Exception:
            still = ""
        if still:
            src = still
    try:
        im = Image.open(src)
        im.seek(0)
    except Exception:
        if not shutil.which("ffmpeg"):
            sys.exit("not a picture")
        r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", path, "-frames:v", "1", tmp])
        if r.returncode != 0:
            sys.exit("not a picture")
        im = Image.open(tmp)
    im = im.convert("RGB")
    if im.width > 1920:
        im = im.resize((1920, round(im.height * 1920 / im.width)), Image.LANCZOS)
    im.save(OUT + ".tmp.png")
    os.replace(OUT + ".tmp.png", OUT)
    from PIL import ImageFilter
    small = im.resize((max(im.width // 4, 1), max(im.height // 4, 1)), Image.LANCZOS)
    small = small.filter(ImageFilter.GaussianBlur(45 * small.width / 1920))
    small.save(LOCK + ".tmp.png")
    os.replace(LOCK + ".tmp.png", LOCK)
    if os.path.exists(tmp):
        os.remove(tmp)
    print(OUT)

if __name__ == "__main__":
    main(sys.argv[1:])
