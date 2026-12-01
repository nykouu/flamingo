#!/usr/bin/env python3
"""Flamingo: small pictures of the wallpapers, for Settings › Appearance.

A wallpaper is several megapixels; Settings shows it at 144 x 108. Loading
the files themselves (48 of them) took the picture loader seconds, and the
rest of the window waited behind it. These are 288 x 216 (twice the size, for
a 2x screen), cut to fill, kept in ~/.cache/flamingo/wall-thumbs and made
again only when the wallpaper changes. Animated pictures (GIF, APNG, WebP)
keep moving in Settings: those are given back as they are. A video's is a
frame from a second in (ffmpeg).

  python3 thumbs.py PATH…     one line a path: its thumbnail (or the path itself)
"""
import hashlib
import os
import sys

CACHE = os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "flamingo", "wall-thumbs")
W, H = 288, 216


def animated(path):
    ext = path.rsplit(".", 1)[-1].lower()
    if ext == "gif":
        return True
    if ext in ("png", "apng", "webp"):
        try:
            from PIL import Image
            with Image.open(path) as im:
                return getattr(im, "is_animated", False)
        except Exception:
            return False
    return False


def thumb(path):
    try:
        st = os.stat(path)
    except OSError:
        return path
    key = hashlib.md5(("%s|%d|%d" % (path, st.st_mtime_ns, st.st_size)).encode()).hexdigest()
    out = os.path.join(CACHE, key + ".jpg")
    if os.path.exists(out):
        return out
    if animated(path):
        return path
    if path.rsplit(".", 1)[-1].lower() in ("mp4", "webm", "mkv", "mov", "m4v"):
        import subprocess
        os.makedirs(CACHE, exist_ok=True)
        for at in ("1", "0"):
            r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", at, "-i", path, "-frames:v", "1",
                                "-vf", "scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d" % (W, H, W, H),
                                "-q:v", "3", out], capture_output=True, timeout=30)
            if r.returncode == 0 and os.path.exists(out):
                return out
        return path
    try:
        from PIL import Image, ImageOps
        with Image.open(path) as im:
            im.draft("RGB", (W * 2, H * 2))      # JPEG: decode small to begin with
            im = ImageOps.exif_transpose(im).convert("RGB")
            im = ImageOps.fit(im, (W, H), Image.LANCZOS)
            os.makedirs(CACHE, exist_ok=True)
            im.save(out, "JPEG", quality=88)
        return out
    except Exception:
        return path


if __name__ == "__main__":
    for p in sys.argv[1:]:
        print(thumb(p))
