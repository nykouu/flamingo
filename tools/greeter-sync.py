#!/usr/bin/env python3
"""Flamingo: the login screen (SDDM's Flamingo theme, sddm/flamingo) in the
signed-in user's colours and wallpaper. SDDM runs as its own user and can't
read your settings, so this writes them where it can:

  /var/lib/flamingo-greeter/theme.conf      (the theme's theme.conf.user links here)
  /var/lib/flamingo-greeter/background.jpg  (the wallpaper, blurred and dimmed
                                             as Flamingo's lock screen shows it)

The folder is made by the installer (Login Screen stage) and owned by you; if
it isn't there, this does nothing. Run by the shell when the style, accent,
theme or wallpaper changes (logic/greeter.luau), and by the installer.

  greeter-sync.py [--wall PATH] [--palette DARK BASE BG FG POPUP POPUPFG ACCENT]

Without --wall, GNOME's picture-uri; without --palette, Adwaita's colours for
org.gnome.desktop.interface color-scheme and accent-color.
"""
import hashlib, json, os, subprocess, sys, time

DIR = os.environ.get("FLAMINGO_GREETER_DIR", "/var/lib/flamingo-greeter")
HERE = os.path.dirname(os.path.realpath(__file__))
ACCENTS = {"blue": "#3584e4", "teal": "#2190a4", "green": "#3a944a", "yellow": "#c88800", "orange": "#ed5b00",
           "red": "#e62d42", "pink": "#d56199", "purple": "#9141ac", "slate": "#6f8396"}
PICTURES = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".apng", ".bmp", ".tif", ".tiff")
VIDEOS = (".mp4", ".webm", ".mkv", ".mov", ".m4v", ".avi", ".ogv")


def gget(schema, key):
    try:
        out = subprocess.run(["gsettings", "get", schema, key], capture_output=True, text=True, timeout=5).stdout
    except Exception:
        return ""
    return out.strip().strip("'")


def picture(wall):
    """The wallpaper as a picture PIL can open: a video's still frame."""
    if wall.startswith("file://"):
        wall = wall[7:]
    if not wall or not os.path.isfile(wall):
        return ""
    if wall.lower().endswith(VIDEOS):
        try:
            return subprocess.run([sys.executable, os.path.join(HERE, "wall-still.py"), wall],
                                  capture_output=True, text=True, timeout=90).stdout.strip()
        except Exception:
            return ""
    return wall


def background(src, dark, out):
    from PIL import Image, ImageEnhance, ImageFilter
    im = Image.open(src)
    try:
        im.seek(0)
    except Exception:
        pass
    im = im.convert("RGB")
    # small enough to load at once, big enough for the screen once blurred
    w = min(im.width, 1920)
    im = im.resize((w, max(1, round(im.height * w / im.width))), Image.LANCZOS)
    # parts/lock/lock.plm: blur 90, brightness 0.65 (here, a light style
    # gets a white veil instead, so its dark text reads)
    im = im.filter(ImageFilter.GaussianBlur(w * 0.03))
    if dark:
        im = ImageEnhance.Brightness(im).enhance(0.65)
    else:
        im = Image.blend(im, Image.new("RGB", im.size, (250, 250, 251)), 0.45)
    tmp = out + ".part.jpg"
    im.save(tmp, "JPEG", quality=90)
    os.replace(tmp, out)


def main(a):
    if not (os.path.isdir(DIR) and os.access(DIR, os.W_OK)):
        return 0                                   # not installed: nothing to do
    wall, pal = None, None
    i = 0
    while i < len(a):
        if a[i] == "--wall" and i + 1 < len(a):
            wall = a[i + 1]; i += 2
        elif a[i] == "--palette" and i + 7 < len(a):
            pal = a[i + 1:i + 8]; i += 8
        else:
            return "unknown argument: " + a[i]
    if wall is None:
        wall = gget("org.gnome.desktop.background", "picture-uri")
    conf = {"base": "", "bg": "", "fg": "", "popup": "", "popupfg": ""}
    if pal:
        conf["dark"] = "true" if pal[0] in ("1", "true") else "false"
        conf["base"], conf["bg"], conf["fg"], conf["popup"], conf["popupfg"], conf["accent"] = pal[1:7]
    else:
        conf["dark"] = "true" if gget("org.gnome.desktop.interface", "color-scheme") == "prefer-dark" else "false"
        conf["accent"] = ACCENTS.get(gget("org.gnome.desktop.interface", "accent-color"), ACCENTS["blue"])
    conf["clock24"] = "true" if gget("org.gnome.desktop.interface", "clock-format") == "24h" else "false"

    src = picture(wall)
    bg = os.path.join(DIR, "background.jpg")
    keyf = os.path.join(DIR, ".key")
    st = os.stat(src) if src else None
    key = hashlib.sha1(json.dumps([src, st.st_mtime_ns if st else 0, st.st_size if st else 0, conf["dark"]]).encode()).hexdigest()
    try:
        old = open(keyf).read().split("\n")
    except OSError:
        old = ["", "0"]
    stamp = old[1] if len(old) > 1 else "0"
    if src and (old[0] != key or not os.path.isfile(bg)):
        try:
            background(src, conf["dark"] == "true", bg)
            stamp = str(int(time.time()))
        except Exception as e:
            print("greeter-sync: the wallpaper:", e, file=sys.stderr)
            src = ""
    conf["background"] = bg if src and os.path.isfile(bg) else ""
    conf["stamp"] = stamp
    body = "[General]\n; written by Flamingo (tools/greeter-sync.py): your style, accent, wallpaper and clock\n"
    body += "".join("%s=%s\n" % (k, conf[k]) for k in ("dark", "accent", "base", "bg", "fg", "popup", "popupfg", "background", "stamp", "clock24"))
    out = os.path.join(DIR, "theme.conf")
    try:
        same = open(out).read() == body
    except OSError:
        same = False
    if not same:
        with open(out + ".tmp", "w") as f:
            f.write(body)
        os.chmod(out + ".tmp", 0o644)
        os.replace(out + ".tmp", out)
    with open(keyf + ".tmp", "w") as f:
        f.write(key + "\n" + stamp + "\n")
    os.replace(keyf + ".tmp", keyf)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
