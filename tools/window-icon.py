#!/usr/bin/env python3
"""Flamingo: an icon for a window whose program no .desktop file names.

GNOME shows these (a Steam game under Proton, a Wine program, a script's
window) with a generic icon. Flamingo looks harder, in this order:

  1. Steam games (WM_CLASS steam_app_<id>): the icon Steam installs,
     steam_icon_<id> in ~/.local/share/icons/hicolor (the largest);
  2. the window's own picture, _NET_WM_ICON (what Wine/Proton set from the
     .exe, and most X11 programs), the largest one, saved as a PNG;
  3. KWin only: the icon a Wayland window gave the compositor itself
     (xdg-toplevel-icon: SDL's and Qt's programs, so Minecraft), which KWin
     hands to KRunner's search (org.kde.krunner1 on /WindowsRunner: Match, it
     changes nothing), 64 px, or the name of one in the icon theme;
  4. Steam games again: the small icon in Steam's library cache
     (appcache/librarycache/<id>/<sha1>.jpg).

  python3 window-icon.py DISPLAY XID CLASS   prints a path, or nothing

DISPLAY "-": the session's X display ($DISPLAY, else systemd's user
environment). XID "-": the X window of that class the window manager lists
(_NET_CLIENT_LIST, its WM_CLASS's class or instance, case aside), as Flamingo
Plasma has no X id of its own to give (KWin's XWayland windows).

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
    return save(key, *best)

def save(key, w, h, px):
    cache = os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "flamingo", "icons")
    os.makedirs(cache, exist_ok=True)
    path = os.path.join(cache, f"{re.sub(r'[^A-Za-z0-9_.-]', '_', key)}-{zlib.crc32(bytes(str(px[:64]), 'ascii')):08x}-{w}.png")
    if not os.path.isfile(path):
        tmp = path + ".tmp"
        with open(tmp, "wb") as f:
            f.write(png(w, h, px))
        os.replace(tmp, path)
    return path

def kwin_icon(cls):
    """The icon KWin has for a window of that class (RemoteMatches:
    a(sssida{sv}): id, text, icon name, …, properties with icon-data,
    (iiibiiay), RGBA rows, when the icon has no name), or None."""
    if not cls:
        return None
    try:
        from gi.repository import Gio, GLib
        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        found = bus.call_sync("org.kde.KWin", "/WindowsRunner", "org.kde.krunner1", "Match",
                              GLib.Variant("(s)", (cls,)), None, Gio.DBusCallFlags.NO_AUTO_START, 2000, None).get_child_value(0)
    except Exception:
        return None
    for i in range(found.n_children()):
        m = found.get_child_value(i)
        # (0.8: the class or the title starts with what was asked; less: only
        # holds it, or is on a workspace of that name)
        if m.get_child_value(4).get_double() < 0.79:
            continue
        name = m.get_child_value(2).get_string()
        if name in ("wayland", "xorg", "application-x-executable"):     # (KWin's own, for none)
            continue
        if name:
            try:
                got = subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "icon-path.py"), "64", name],
                                     capture_output=True, text=True, timeout=10).stdout.strip()
            except Exception:
                got = ""
            if got:
                return got
            continue
        data = m.get_child_value(5).lookup_value("icon-data", None)
        if data is None:
            continue
        w, h, stride = (data.get_child_value(k).get_int32() for k in range(3))
        raw = bytes(data.get_child_value(6).get_data_as_bytes().get_data())
        if not (0 < w <= 1024 and 0 < h <= 1024 and stride >= 4 * w and len(raw) >= stride * h):
            continue
        px = []
        for y in range(h):
            for r, g, b, a in struct.iter_unpack("4B", raw[y * stride:y * stride + 4 * w]):
                px.append(a << 24 | r << 16 | g << 8 | b)
        if any(v >> 24 for v in px):
            return save(cls, w, h, px)
    return None

def session_display():
    """The session's X display, and its XAUTHORITY when this has none (KWin's
    XWayland asks for it), from systemd's user environment."""
    d = os.environ.get("DISPLAY")
    if d and os.environ.get("XAUTHORITY"):
        return d
    try:
        out = subprocess.run(["systemctl", "--user", "show-environment"], capture_output=True, text=True, timeout=5).stdout
    except Exception:
        return d
    a = re.search(r"(?m)^XAUTHORITY=(.+)$", out)
    if a and not os.environ.get("XAUTHORITY"):
        os.environ["XAUTHORITY"] = a.group(1).strip()
    m = re.search(r"(?m)^DISPLAY=(.+)$", out)
    return d or (m.group(1).strip() if m else None)

def find_window(display, cls):
    """The X window of that class the window manager lists, or None."""
    def prop(args):
        try:
            return subprocess.run(["xprop", "-display", display] + args, capture_output=True, text=True, timeout=5).stdout
        except Exception:
            return ""
    want = cls.lower()
    for xid in re.findall(r"0x[0-9a-fA-F]+", prop(["-root", "_NET_CLIENT_LIST"]).split("=", 1)[-1]):
        names = [n.lower() for n in re.findall(r'"((?:[^"\\]|\\.)*)"', prop(["-id", xid, "WM_CLASS"]))]
        if want in names:
            return xid
    return None

def main():
    if len(sys.argv) < 4:
        return
    display, xid, cls = sys.argv[1], sys.argv[2], sys.argv[3]
    if display in ("", "-"):
        display = session_display() or ""
    if xid in ("", "-") and display:
        xid = find_window(display, cls) or ""
    m = re.fullmatch(r"steam_app_(\d+)", cls.lower())
    appid = m.group(1) if m else None
    for found in ((themed_steam_icon(appid) if appid else None),
                  (window_icon(display, xid, cls) if xid not in ("", "-") else None),
                  (kwin_icon(cls) if xid in ("", "-") else None),
                  (library_cache_icon(appid) if appid else None)):
        if found:
            print(found)
            return

main()
