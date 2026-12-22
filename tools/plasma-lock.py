#!/usr/bin/env python3
"""Flamingo Plasma: Flamingo's lock screen in Plasma's screen locker.

KWin has no ext-session-lock, so Flamingo's own lock surface
(parts/lock/lock.plm) cannot lock a Plasma session: Plasma's screen locker
(kscreenlocker_greet) does, and it draws the lock screen of the shell
package plasmashellrc [Shell] ShellPackage names. This installs Flamingo's
(kwin/lockscreen/org.flamingo.lockscreen: lockscreen/ only, the rest falls
back to Plasma's own desktop shell) in ~/.local/share/plasma/shells and names
it, and keeps its Style.qml in the style's colours, the wallpaper (blurred
and darkened as lock.plm shows it) and Appearance › Lock Screen › Use
Wallpaper. Plasma's shell itself is not running under Flamingo Plasma (its
unit is masked), so naming another shell package changes only the lock.
If the lock screen fails to load, kscreenlocker shows its built-in one.

  plasma-lock.py sync [--wall PATH] [--palette DARK BASE BG FG POPUP POPUPFG ACCENT]
        installs it if missing or changed, writes Style.qml (run by the shell
        on every style or wallpaper change, logic/greeter.luau; does nothing
        outside Flamingo Plasma)
  plasma-lock.py remove      Plasma's own lock screen back
"""
import re
import hashlib, json, os, shutil, subprocess, sys, time

HOME = os.path.expanduser("~")
CONF = os.environ.get("XDG_CONFIG_HOME") or os.path.join(HOME, ".config")
DATA = os.environ.get("XDG_DATA_HOME") or os.path.join(HOME, ".local", "share")
HERE = os.path.dirname(os.path.realpath(__file__))
SRC = os.path.join(HERE, "..", "kwin", "lockscreen", "org.flamingo.lockscreen")
ID = "org.flamingo.lockscreen"
DST = os.path.join(DATA, "plasma", "shells", ID)
LS = os.path.join(DST, "contents", "lockscreen")
STATE = os.path.join(CONF, "flamingo", "plasma-lock.json")
ACCENTS = {"blue": "#3584e4", "teal": "#2190a4", "green": "#3a944a", "yellow": "#c88800", "orange": "#ed5b00",
           "red": "#e62d42", "pink": "#d56199", "purple": "#9141ac", "slate": "#6f8396"}



def custom_accent():
    """Settings › Appearance › Accent Color › Custom: theme.json accent_custom (#rrggbb), or None."""
    try:
        v = json.load(open(os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"),
                                        "flamingo", "theme.json"))).get("accent_custom")
        return v if isinstance(v, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", v) else None
    except (OSError, ValueError, AttributeError):
        return None

def gget(schema, key):
    try:
        return subprocess.run(["gsettings", "get", schema, key], capture_output=True, text=True, timeout=5).stdout.strip().strip("'")
    except Exception:
        return ""


def kread(f, g, k):
    for exe in ("kreadconfig6", "kreadconfig5"):
        if shutil.which(exe):
            try:
                return subprocess.run([exe, "--file", f, "--group", g, "--key", k], capture_output=True, text=True,
                                      timeout=5).stdout.strip()
            except Exception:
                return ""
    return ""


def kwrite(f, g, k, v):
    for exe in ("kwriteconfig6", "kwriteconfig5"):
        if shutil.which(exe):
            args = [exe, "--file", f, "--group", g, "--key", k]
            subprocess.run(args + (["--delete"] if v is None else [v]), capture_output=True, timeout=5)
            return True
    return False


def plasma():
    """Flamingo Plasma, with Plasma's screen locker: else nothing to do."""
    if not os.path.isfile(os.path.join(CONF, "flamingo", "plasma.json")):
        return False
    return any(os.path.isfile(p) for p in ("/usr/lib/kscreenlocker_greet", "/usr/libexec/kscreenlocker_greet",
                                           "/usr/lib/x86_64-linux-gnu/libexec/kscreenlocker_greet",
                                           "/usr/lib64/libexec/kscreenlocker_greet")) or bool(shutil.which("kscreenlocker_greet"))


def load_state():
    try:
        return json.load(open(STATE))
    except (OSError, ValueError):
        return {}


def save_state(s):
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    with open(STATE + ".tmp", "w") as f:
        json.dump(s, f, indent=1)
    os.replace(STATE + ".tmp", STATE)


def tree_hash(d):
    h = hashlib.sha1()
    for root, _, files in sorted(os.walk(d)):
        for n in sorted(files):
            if n in ("Style.qml", "background.jpg", "wallpaper.jpg"):
                continue
            p = os.path.join(root, n)
            h.update(os.path.relpath(p, d).encode())
            h.update(open(p, "rb").read())
    return h.hexdigest()


def install(st):
    """The package in place (again when Flamingo's copy changed) and named."""
    want = tree_hash(SRC)
    if st.get("hash") != want or not os.path.isfile(os.path.join(LS, "LockScreen.qml")):
        keep = {n: open(os.path.join(LS, n), "rb").read() for n in ("Style.qml", "background.jpg", "wallpaper.jpg")
                if os.path.isfile(os.path.join(LS, n))}
        shutil.rmtree(DST, ignore_errors=True)
        shutil.copytree(SRC, DST)
        for n, b in keep.items():
            with open(os.path.join(LS, n), "wb") as f:
                f.write(b)
        st["hash"] = want
    cur = kread("plasmashellrc", "Shell", "ShellPackage")
    if cur != ID:
        if "old" not in st:
            st["old"] = cur
        kwrite("plasmashellrc", "Shell", "ShellPackage", ID)


def background(src, out):
    """parts/lock/lock.plm's background: blurred (90 px), brightness 0.65."""
    from PIL import Image, ImageEnhance, ImageFilter
    im = Image.open(src)
    try:
        im.seek(0)
    except Exception:
        pass
    im = im.convert("RGB")
    w = min(im.width, 1920)
    im = im.resize((w, max(1, round(im.height * w / im.width))), Image.LANCZOS)
    im = im.filter(ImageFilter.GaussianBlur(w * 0.03))
    im = ImageEnhance.Brightness(im).enhance(0.65)
    im.save(out + ".part.jpg", "JPEG", quality=90)
    os.replace(out + ".part.jpg", out)


def sharp(src, out):
    """Appearance › Lock Screen › Style › Sonoma's background: the wallpaper
    itself (a JPEG Qt can read, whatever the wallpaper's format: JXL, WebP…),
    at most 3840 px wide."""
    from PIL import Image
    im = Image.open(src)
    try:
        im.seek(0)
    except Exception:
        pass
    im = im.convert("RGB")
    if im.width > 3840:
        im = im.resize((3840, max(1, round(im.height * 3840 / im.width))), Image.LANCZOS)
    im.save(out + ".part.jpg", "JPEG", quality=92)
    os.replace(out + ".part.jpg", out)


def picture(wall):
    """The wallpaper as a picture: a video's still frame (tools/wall-still.py)."""
    if wall.startswith("file://"):
        wall = wall[7:]
    if not wall or not os.path.isfile(wall):
        return ""
    if wall.lower().endswith((".mp4", ".webm", ".mkv", ".mov", ".m4v", ".avi", ".ogv")):
        try:
            return subprocess.run([sys.executable, os.path.join(HERE, "wall-still.py"), wall],
                                  capture_output=True, text=True, timeout=90).stdout.strip()
        except Exception:
            return ""
    return wall


def conf_get(key, default=""):
    try:
        for line in open(os.path.join(CONF, "flamingo", "settings.conf")):
            k, _, v = line.strip().partition("=")
            if k.strip() == key:
                return v.strip()
    except OSError:
        pass
    return default


def face():
    """The account's picture (tools/user-face.py: AccountsService's IconFile,
    its copy, else ~/.face). kscreenlocker's own kscreenlocker_userImage is
    KUser's, which looks at ~/.face.icon and AccountsService's copies only:
    a stock avatar (/usr/share/plasma/avatars, which AccountsService does not
    copy) never reaches it."""
    import getpass
    try:
        out = subprocess.run([sys.executable, os.path.join(HERE, "user-face.py"), getpass.getuser()],
                             capture_output=True, text=True, timeout=10).stdout.split("\n")
        return out[1].strip() if len(out) > 1 else ""
    except Exception:
        return ""


def round_face(src, out, size=320):
    """The picture cut to a circle, as a file: the lock screen shows it as a
    plain image. Its own circle (a MultiEffect mask, a GPU layer) could come
    back empty after the computer slept, the picture missing on the lock
    screen that woke with it (2026-12-08)."""
    from PIL import Image, ImageDraw
    im = Image.open(src).convert("RGBA")
    w, h = im.size
    k = min(w, h)
    im = im.crop(((w - k) // 2, (h - k) // 2, (w - k) // 2 + k, (h - k) // 2 + k)).resize((size, size), Image.LANCZOS)
    big = Image.new("L", (size * 4, size * 4), 0)
    ImageDraw.Draw(big).ellipse((0, 0, size * 4 - 1, size * 4 - 1), fill=255)
    im.putalpha(Image.composite(im.getchannel("A"), Image.new("L", (size, size), 0), big.resize((size, size), Image.LANCZOS)))
    im.save(out + ".tmp.png")
    os.replace(out + ".tmp.png", out)


def qml_str(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def sync(a):
    if not plasma():
        return 0
    wall, pal = None, None
    i = 0
    while i < len(a):
        if a[i] == "--wall" and i + 1 < len(a):
            wall = a[i + 1]; i += 2
        elif a[i] == "--palette" and i + 7 < len(a):
            pal = a[i + 1:i + 8]; i += 8
        else:
            return "unknown argument: " + a[i]
    st = load_state()
    install(st)
    if wall is None:
        wall = gget("org.gnome.desktop.background", "picture-uri")
    # (the lock's text is light: lock.plm's system_fg; a dark palette's own
    # background and text, else Adwaita's dark)
    bg, fg, acc = "#222226", "#fafafb", custom_accent() or ACCENTS.get(gget("org.gnome.desktop.interface", "accent-color"), ACCENTS["blue"])
    if pal:
        acc = pal[6] or acc
        if pal[0] in ("1", "true"):
            bg, fg = pal[2] or bg, pal[3] or fg
    src = picture(wall)
    out = os.path.join(LS, "background.jpg")
    s = os.stat(src) if src else None
    key = hashlib.sha1(json.dumps([src, s.st_mtime_ns if s else 0, s.st_size if s else 0]).encode()).hexdigest()
    if src and (st.get("wall") != key or not os.path.isfile(out)):
        try:
            background(src, out)
            st["wall"] = key
        except Exception as e:
            print("plasma-lock: the wallpaper:", e, file=sys.stderr)
    have = src and os.path.isfile(out)
    # (Appearance › Lock Screen › Style: settings.conf lock_style, "sonoma" or
    # GNOME's; Sonoma shows the wallpaper sharp, a copy made only for it)
    style = "sonoma" if conf_get("lock_style", "gnome") == "sonoma" else "gnome"
    sout = os.path.join(LS, "wallpaper.jpg")
    if style == "sonoma" and src and (st.get("sharp") != key or not os.path.isfile(sout)):
        try:
            sharp(src, sout)
            st["sharp"] = key
        except Exception as e:
            print("plasma-lock: the wallpaper (sharp):", e, file=sys.stderr)
    have_sharp = style == "sonoma" and src and os.path.isfile(sout) and st.get("sharp") == key
    use = conf_get("lock_wallpaper", "1") != "0"
    prim = conf_get("lock_primary", "0") == "1"
    # (the monitor it is on; not read, outside the session: the one kept)
    import monitors
    was = st.get("primary") or ""
    st["primary"] = monitors.primary() or (was if monitors.real(was) else "")
    # (Appearance › Advanced Layout › Media Player: the card on the lock screen too)
    media = conf_get("media_player", "1") != "0"
    # (and its Excluded Programs: every name each goes by)
    try:
        without = json.loads(subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "media-watch.py"), "excluded"],
                                            capture_output=True, text=True, timeout=10).stdout)
    except (ValueError, OSError, subprocess.SubprocessError):
        without = []
    h24 = gget("org.gnome.desktop.interface", "clock-format") != "12h"
    fc = face()
    rnd = os.path.join(LS, "face.png")
    if fc and os.path.isfile(fc):
        fs = os.stat(fc)
        fkey = hashlib.sha1(json.dumps([fc, fs.st_mtime_ns, fs.st_size]).encode()).hexdigest()
        if st.get("face") != fkey or not os.path.isfile(rnd):
            try:
                round_face(fc, rnd)
                st["face"] = fkey
            except Exception as e:
                print("plasma-lock: the picture:", e, file=sys.stderr)
    have_rnd = bool(fc) and os.path.isfile(rnd) and st.get("face")
    body = ("// Written by tools/plasma-lock.py (%s): the style, the wallpaper, the clock's\n"
            "// format, Appearance › Lock Screen › Style, Use Wallpaper and Primary\n"
            "// Monitor Only, Advanced Layout › Media Player, and your picture.\n"
            "import QtQuick\n\nQtObject {\n"
            "    readonly property bool useWall: %s\n"
            "    readonly property bool primaryOnly: %s\n"
            "    readonly property string primary: %s\n"
            "    readonly property bool mediaPlayer: %s\n"
            "    readonly property var mediaExclude: [%s]\n"
            "    readonly property string picture: %s\n"
            "    readonly property string wallpaper: %s\n"
            "    readonly property string lockStyle: %s\n"
            "    readonly property string face: %s\n"
            "    readonly property string faceRound: %s\n"
            "    readonly property color bg: %s\n"
            "    readonly property color fg: %s\n"
            "    readonly property color accent: %s\n"
            "    readonly property bool h24: %s\n"
            "    readonly property string family: \"Adwaita Sans\"\n}\n") % (
        time.strftime("%Y-%m-%d %H:%M"), "true" if use else "false", "true" if prim else "false", qml_str(st["primary"]), "true" if media else "false", ", ".join(qml_str(n) for n in without), qml_str(out if have else ""),
        qml_str(sout if have_sharp else ""), qml_str(style), qml_str(fc), qml_str(rnd if have_rnd else ""), qml_str(bg), qml_str(fg), qml_str(acc), "true" if h24 else "false")
    sp = os.path.join(LS, "Style.qml")
    try:
        old = open(sp).read()
    except OSError:
        old = ""
    if old.split("\n", 2)[-1] != body.split("\n", 2)[-1]:
        with open(sp + ".tmp", "w") as f:
            f.write(body)
        os.replace(sp + ".tmp", sp)
    save_state(st)
    return 0


def remove():
    st = load_state()
    if kread("plasmashellrc", "Shell", "ShellPackage") == ID:
        kwrite("plasmashellrc", "Shell", "ShellPackage", st.get("old") or None)
    shutil.rmtree(DST, ignore_errors=True)
    try:
        os.remove(STATE)
    except OSError:
        pass
    return 0


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["sync"]:
        sys.exit(sync(a[1:]))
    if a[:1] == ["remove"]:
        sys.exit(remove())
    print(__doc__, file=sys.stderr)
    sys.exit(2)
