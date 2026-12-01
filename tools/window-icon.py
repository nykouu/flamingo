#!/usr/bin/env python3
"""Flamingo: an icon for a window whose program no .desktop file names.

GNOME shows these (a Steam game under Proton, a Wine program, a script's
window) with a generic icon. Flamingo looks harder, in this order:

  1. Steam games (WM_CLASS steam_app_<id>): the icon Steam installs,
     steam_icon_<id> in ~/.local/share/icons/hicolor (the largest);
  2. the window's own picture, _NET_WM_ICON (what Wine/Proton set from the
     .exe, and most X11 programs), the largest one, saved as a PNG;
  3. Steam games again: the small icon in Steam's library cache
     (appcache/librarycache/<id>/<sha1>.jpg).

  python3 window-icon.py DISPLAY XID CLASS   prints a path, or nothing

Needs xprop (for 2). Files go to $XDG_CACHE_HOME/flamingo/icons.
"""
import os, re, struct, subprocess, sys, zlib

def steam_root():
    for d in ("~/.local/share/Steam", "~/.steam/steam", "~/.var/app/com.valvesoftware.Steam/data/Steam"):
        d = os.path.expanduser(d)
        if os.path.isdir(d):
            return d
    return None

def themed_steam_icon(appid):
    base = os.path.expanduser("~/.local/share/icons/hicolor")
    best, best_size = None, -1
    if not os.path.isdir(base):
        return None
    for sub in os.listdir(base):
        m = re.match(r"(\d+)x\d+$", sub)
        size = int(m.group(1)) if m else (10000 if sub == "scalable" else 0)
        for ext in ("png", "svg"):
            p = os.path.join(base, sub, "apps", f"steam_icon_{appid}.{ext}")
            if os.path.isfile(p) and size > best_size:
                best, best_size = p, size
    return best

def library_cache_icon(appid):
    root = steam_root()
    if not root:
        return None
    d = os.path.join(root, "appcache", "librarycache", appid)
    if os.path.isdir(d):
        for f in sorted(os.listdir(d)):
            if re.fullmatch(r"[0-9a-f]{40}\.(jpg|png)", f):
                return os.path.join(d, f)
    old = os.path.join(root, "appcache", "librarycache", f"{appid}_icon.jpg")
    return old if os.path.isfile(old) else None

def png(width, height, argb):
    raw = bytearray()
    for y in range(height):
        raw.append(0)
        for x in range(width):
            v = argb[y * width + x]
            raw += bytes(((v >> 16) & 255, (v >> 8) & 255, v & 255, (v >> 24) & 255))
    def chunk(kind, data):
        c = struct.pack(">I", len(data)) + kind + data
        return c + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(bytes(raw), 6)) + chunk(b"IEND", b""))

def window_icon(display, xid, key):
    try:
        out = subprocess.run(["xprop", "-display", display, "-id", xid, "-notype", "32c", "_NET_WM_ICON"],
                             capture_output=True, text=True, timeout=5).stdout
    except Exception:
        return None
    if "=" not in out:
        return None
    nums = [int(n) & 0xFFFFFFFF for n in re.findall(r"\d+", out.split("=", 1)[1])]
    best, i = None, 0
    while i + 2 <= len(nums):
        w, h = nums[i], nums[i + 1]
        if w <= 0 or h <= 0 or w > 1024 or h > 1024 or i + 2 + w * h > len(nums):
            break
        if best is None or w * h > best[0] * best[1]:
            best = (w, h, nums[i + 2:i + 2 + w * h])
        i += 2 + w * h
    if not best:
        return None
    cache = os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "flamingo", "icons")
    os.makedirs(cache, exist_ok=True)
    w, h, px = best
    path = os.path.join(cache, f"{re.sub(r'[^A-Za-z0-9_.-]', '_', key)}-{zlib.crc32(bytes(str(px[:64]), 'ascii')):08x}-{w}.png")
    if not os.path.isfile(path):
        tmp = path + ".tmp"
        with open(tmp, "wb") as f:
            f.write(png(w, h, px))
        os.replace(tmp, path)
    return path

def main():
    if len(sys.argv) < 4:
        return
    display, xid, cls = sys.argv[1], sys.argv[2], sys.argv[3]
    m = re.fullmatch(r"steam_app_(\d+)", cls.lower())
    appid = m.group(1) if m else None
    for found in ((themed_steam_icon(appid) if appid else None),
                  (window_icon(display, xid, cls) if xid not in ("", "-") else None),
                  (library_cache_icon(appid) if appid else None)):
        if found:
            print(found)
            return

main()
