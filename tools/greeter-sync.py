#!/usr/bin/env python3
"""Flamingo: the login screen (SDDM's Flamingo theme, sddm/flamingo) in the
signed-in user's colours and wallpaper. SDDM runs as its own user and can't
read your settings, so this writes them where it can:

  /var/lib/flamingo-greeter/theme.conf      (the theme's theme.conf.user links here)
  /var/lib/flamingo-greeter/background.jpg  (the wallpaper, blurred and dimmed
                                             as Flamingo's lock screen shows it)
  /var/lib/flamingo-greeter/faces/USER      (your picture: SDDM looks only in
                                             /var/lib/AccountsService/icons, and
                                             AccountsService leaves a stock picture
                                             where it is; ~/.face is behind your
                                             home folder's permissions)

With Appearance › Lock Screen › Primary Monitor Only, theme.conf also says
so and which monitor that is. SDDM's greeter has no primary monitor of yours
(it runs before your session, usually on X, where a monitor can have another
name: DP-3 here, DP-4 there), so it is told by its model as well.

The folder is made by the installer (Login Screen stage) and owned by you; if
it isn't there, this does nothing. Run by the shell when the style, accent,
theme or wallpaper changes (logic/greeter.luau), and by the installer.

  greeter-sync.py [--wall PATH] [--palette DARK BASE BG FG POPUP POPUPFG ACCENT]

Without --wall, GNOME's picture-uri; without --palette, Adwaita's colours for
org.gnome.desktop.interface color-scheme and accent-color.
"""
import glob, hashlib, json, os, pwd, re, shutil, subprocess, sys, time

DIR = os.environ.get("FLAMINGO_GREETER_DIR", "/var/lib/flamingo-greeter")
HERE = os.path.dirname(os.path.realpath(__file__))
ACCENTS = {"blue": "#3584e4", "teal": "#2190a4", "green": "#3a944a", "yellow": "#c88800", "orange": "#ed5b00",
           "red": "#e62d42", "pink": "#d56199", "purple": "#9141ac", "slate": "#6f8396"}
PICTURES = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".apng", ".bmp", ".tif", ".tiff")
VIDEOS = (".mp4", ".webm", ".mkv", ".mov", ".m4v", ".avi", ".ogv")



def custom_accent():
    """Settings › Appearance › Accent Color › Custom: theme.json accent_custom (#rrggbb), or None."""
    try:
        v = json.load(open(os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"),
                                        "flamingo", "theme.json"))).get("accent_custom")
        return v if isinstance(v, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", v) else None
    except (OSError, ValueError, AttributeError):
        return None

def setting(key):
    """One of Flamingo's own (settings.conf)."""
    try:
        for line in open(os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"),
                                      "flamingo", "settings.conf")):
            k, _, v = line.strip().partition("=")
            if k.strip() == key:
                return v.strip()
    except OSError:
        pass
    return ""


def edid(name):
    """A monitor's model and serial number, as Qt reads them from its EDID
    (qedidparser.cpp: the name's and the serial's descriptors, else the
    serial's number); "" for what it does not say."""
    model = serial = ""
    for path in glob.glob("/sys/class/drm/card*-%s/edid" % glob.escape(name)):
        try:
            d = open(path, "rb").read()
        except OSError:
            continue
        if len(d) < 128 or d[:2] != b"\x00\xff":
            continue
        n = int.from_bytes(d[12:16], "little")
        serial = str(n) if n else ""
        for at in range(54, 126, 18):
            if d[at:at + 3] == b"\0\0\0" and d[at + 3] in (0xfc, 0xff):
                s = d[at + 5:at + 18].split(b"\n")[0].decode("latin-1").strip()
                if d[at + 3] == 0xfc:
                    model = s
                else:
                    serial = s
        break
    return model, serial


def monitor(old):
    """The primary monitor, for the login screen: name, model and, when
    another monitor is of the same model, its serial number. What the last
    run wrote when it cannot be asked (the installer, outside the session)."""
    keys = ("mon_name", "mon_model", "mon_serial")
    try:
        import monitors
        s = monitors.Order().state()
    except Exception:
        s = None
    if not s:
        return {k: old.get(k, "") for k in keys}
    name = s["names"][s["main"]]
    model, serial = edid(name)
    twins = [n for n in s["names"] if n != name and edid(n)[0] == model]
    return dict(zip(keys, (name, model, serial if twins else "")))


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


def face():
    """The signed-in user's picture: AccountsService's IconFile, else ~/.face."""
    uid = os.getuid()
    try:
        out = subprocess.run(["busctl", "get-property", "org.freedesktop.Accounts",
                              "/org/freedesktop/Accounts/User%d" % uid, "org.freedesktop.Accounts.User", "IconFile"],
                             capture_output=True, text=True, timeout=5).stdout.strip()
        m = re.match(r'^s "(.*)"$', out)
        if m and m.group(1) and os.path.isfile(m.group(1)):
            return m.group(1)
    except Exception:
        pass
    for p in ("~/.face", "~/.face.icon"):
        p = os.path.expanduser(p)
        if os.path.isfile(p):
            return p
    return ""


def copy_face(user):
    """Copies it where SDDM can read it; the path, or "" when there is none."""
    src = face()
    out = os.path.join(DIR, "faces", user)
    if not src:
        try:
            os.remove(out)
        except OSError:
            pass
        return ""
    os.makedirs(os.path.dirname(out), mode=0o755, exist_ok=True)
    os.chmod(os.path.dirname(out), 0o755)
    try:
        if open(src, "rb").read() != open(out, "rb").read():
            raise OSError
    except OSError:
        shutil.copyfile(src, out + ".tmp")
        os.chmod(out + ".tmp", 0o644)
        os.replace(out + ".tmp", out)
    return out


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
        # (Flamingo's Default style keeps the shell dark, and GDM is always dark:
        # only an explicit Light makes the login screen light)
        conf["dark"] = "false" if gget("org.gnome.desktop.interface", "color-scheme") == "prefer-light" else "true"
        conf["accent"] = custom_accent() or ACCENTS.get(gget("org.gnome.desktop.interface", "accent-color"), ACCENTS["blue"])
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
    # every user's picture (other users' lines are kept from the last file)
    me = pwd.getpwuid(os.getuid()).pw_name
    faces, old_conf = {}, {}
    try:
        for line in open(os.path.join(DIR, "theme.conf")):
            k, _, v = line.strip().partition("=")
            old_conf[k] = v
            if k.startswith("face_") and k != "face_" + me and os.path.isfile(v):
                faces[k] = v
    except OSError:
        pass
    try:
        mine = copy_face(me)
    except OSError as e:
        print("greeter-sync: the picture:", e, file=sys.stderr)
        mine = ""
    if mine:
        faces["face_" + me] = mine
    conf["primary_only"] = "true" if setting("lock_primary") == "1" else "false"
    conf.update(monitor(old_conf))
    body = "[General]\n; written by Flamingo (tools/greeter-sync.py): your style, accent, wallpaper and clock\n"
    body += "".join("%s=%s\n" % (k, conf[k]) for k in ("dark", "accent", "base", "bg", "fg", "popup", "popupfg", "background", "stamp", "clock24",
                                                  "primary_only", "mon_name", "mon_model", "mon_serial"))
    body += "".join("%s=%s\n" % (k, faces[k]) for k in sorted(faces))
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
