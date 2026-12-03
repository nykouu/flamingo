#!/usr/bin/env python3
"""Flamingo: a video wallpaper's still picture, drawn under the video (and
in its place while mpv starts, is paused or cannot play it), and used by
everything that needs a picture of the wallpaper (the lock screen's blur,
the glass's lens, Adapt to Theme Colors). ffmpeg takes one frame a second
in (the first is often black), at most 3840 px wide, once per file: kept
in ~/.cache/flamingo/wall-still/ by path, size and time, the newest eight.

  python3 wall-still.py PATH      prints the picture's path (nothing: no ffmpeg, or not a video)
"""
import hashlib, os, shutil, subprocess, sys

CACHE = os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "flamingo", "wall-still")


def still(path):
    st = os.stat(path)
    key = hashlib.sha1(("%s|%d|%d" % (os.path.abspath(path), st.st_mtime_ns, st.st_size)).encode()).hexdigest()[:20]
    out = os.path.join(CACHE, key + ".png")
    if os.path.isfile(out):
        os.utime(out)
        return out
    if not shutil.which("ffmpeg"):
        return ""
    os.makedirs(CACHE, exist_ok=True)
    tmp = out + ".part.png"
    for at in ("1", "0"):
        r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", at, "-i", path, "-frames:v", "1",
                            "-vf", "scale='min(3840,iw)':-2", tmp], capture_output=True, timeout=60)
        if r.returncode == 0 and os.path.isfile(tmp) and os.path.getsize(tmp) > 0:
            break
    else:
        return ""
    os.replace(tmp, out)
    olds = sorted((os.path.join(CACHE, f) for f in os.listdir(CACHE) if f.endswith(".png") and ".part" not in f),
                  key=os.path.getmtime, reverse=True)
    for f in olds[8:]:
        try:
            os.remove(f)
        except OSError:
            pass
    return out


def main(a):
    if not a or not os.path.isfile(a[0]):
        return 1
    p = still(a[0])
    if not p:
        return 1
    print(p)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
