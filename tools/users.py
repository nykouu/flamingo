#!/usr/bin/env python3
"""Flamingo Settings › System › Users (gnome-control-center 51:
panels/system/users/cc-users-page.c, cc-user-page.c, cc-add-user-dialog.c,
cc-password-dialog.c, cc-avatar-chooser.c), over AccountsService — what
libaccountsservice (ActUser) does for it. Changes ask polkit (the shell's agent).

  users.py list                       JSON: the users [{uid, user, name, icon, has_icon, admin, autologin,
                                      pwmode (0 regular, 1 set at login, 2 none), locked, current, lang, lang_name}]
  users.py faces                      JSON: the stock avatars (GNOME's /usr/share/pixmaps/faces; Plasma's
                                      avatars where GNOME's are not installed)
  users.py set-name UID NAME          SetRealName
  users.py set-admin UID 0|1          SetAccountType (refused for the only administrator)
  users.py set-autologin UID 0|1      SetAutomaticLogin
  users.py set-icon UID PATH          SetIconFile (AccountsService keeps its own copy)
  users.py set-icon-file UID PATH     a picture of one's own: its centre square at 512 px, then SetIconFile
  users.py remove-icon UID            SetIconFile ""
  users.py set-lang UID LOCALE        SetLanguage
  users.py check-name USERNAME        JSON {ok, msg}: what cc-add-user-dialog says under Username
  users.py suggest "Full Name"        the username it proposes (lower case, no spaces)
  users.py strength PASSWORD USER     JSON {level 0-4, hint}: the strength bar and its hint
  users.py passwd                     the user's own password: two lines on stdin (current, new), through passwd(1)
  users.py set-password UID           an administrator sets it: one line on stdin (SetPassword with a SHA-512 hash)
  users.py set-at-login UID           SetPasswordMode 1 (the user sets it at next login)
  users.py add NAME USERNAME ADMIN    CreateUser, then the password: one line on stdin, or none for "at first login"
  users.py delete UID 0|1             DeleteUser (1: delete files and settings)
"""
import hashlib
import json
import os
import pwd
import re
import select
import subprocess
import sys
import time

import gi
gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib

ACC = "org.freedesktop.Accounts"
USER_IF = "org.freedesktop.Accounts.User"
CACHE = os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "flamingo-settings", "avatars")
INTERACTIVE = Gio.DBusCallFlags.ALLOW_INTERACTIVE_AUTHORIZATION

# libadwaita's avatar colours (_avatar.scss: font, gradient top, gradient bottom)
COLORS = [("#cfe1f5", "#83b6ec", "#337fdc"), ("#caeaf2", "#7ad9f1", "#0f9ac8"), ("#cef8d8", "#8de6b1", "#29ae74"),
          ("#e6f9d7", "#b5e98a", "#6ab85b"), ("#f9f4e1", "#f8e359", "#d29d09"), ("#ffead1", "#ffcb62", "#d68400"),
          ("#ffe5c5", "#ffa95a", "#ed5b00"), ("#f8d2ce", "#f78773", "#e62d42"), ("#fac7de", "#e973ab", "#e33b6a"),
          ("#e7c2e8", "#cb78d4", "#9945b5"), ("#d5d2f5", "#9e91e8", "#7a59ca"), ("#f2eade", "#e3cf9c", "#b08952"),
          ("#e5d6ca", "#be916d", "#785336"), ("#d8d7d3", "#c0bfbc", "#6e6d71")]

_bus = None


def bus():
    global _bus
    if _bus is None:
        _bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
    return _bus


def call(path, iface, method, args=None, rtype=None, interactive=True):
    return bus().call_sync(ACC, path, iface, method, args, GLib.VariantType(rtype) if rtype else None,
                           INTERACTIVE if interactive else Gio.DBusCallFlags.NONE, 120000, None)


def user_path(uid):
    return call("/org/freedesktop/Accounts", ACC, "FindUserById", GLib.Variant("(x)", (int(uid),)), "(o)", False).unpack()[0]


def props(path):
    return call(path, "org.freedesktop.DBus.Properties", "GetAll", GLib.Variant("(s)", (USER_IF,)), "(a{sv})", False).unpack()[0]


def g_str_hash(s):
    h = 5381
    for b in s.encode():
        # signed char, as GLib does
        c = b - 256 if b > 127 else b
        h = (h * 33 + c) & 0xFFFFFFFF
    return h


def initials(text):
    words = [w for w in re.split(r"\s+", text.strip()) if w]
    if not words:
        return ""
    s = words[0][0]
    if len(words) > 1:
        s += words[-1][0]
    return s.upper()


def font_file():
    for q in ("Adwaita Sans:bold", "Cantarell:bold", "Inter:bold", "sans-serif:bold"):
        try:
            f = subprocess.run(["fc-match", "-f", "%{file}", q], capture_output=True, text=True, timeout=3).stdout.strip()
            if f and os.path.isfile(f):
                return f
        except Exception:
            pass
    return None


def initials_svg(text):
    """Adw.Avatar without a picture: the initials over its colour's gradient
    (a 240 px PNG: drawn at 120 and at 32)."""
    fg, top, bottom = COLORS[g_str_hash(text) % len(COLORS)]
    ini = initials(text)
    key = hashlib.sha1(("4|" + text).encode()).hexdigest()[:16]
    os.makedirs(CACHE, exist_ok=True)
    p = os.path.join(CACHE, key + ".png")
    if os.path.exists(p):
        return p
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        return ""
    S = 240

    def rgb(h):
        return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))
    t, b = rgb(top), rgb(bottom)
    grad = Image.new("RGBA", (S, S))
    d = ImageDraw.Draw(grad)
    for y in range(S):
        k = y / (S - 1)
        d.line([(0, y), (S, y)], fill=tuple(round(t[i] + (b[i] - t[i]) * k) for i in range(3)) + (255,))
    mask = Image.new("L", (S * 4, S * 4), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, S * 4 - 1, S * 4 - 1), fill=255)
    mask = mask.resize((S, S), Image.LANCZOS)
    out = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    out.paste(grad, (0, 0), mask)
    if ini:
        # adw-avatar.c: the label fits size - (0.4 size - 5) wide
        ff = font_file()
        fs = int(S * (0.38 if len(ini) > 1 else 0.46))
        font = ImageFont.truetype(ff, fs) if ff else ImageFont.load_default()
        # .avatar is bold: a variable font's Bold instance
        try:
            font.set_variation_by_name("Bold")
        except Exception:
            try:
                font.set_variation_by_axes([700])
            except Exception:
                pass
        dd = ImageDraw.Draw(out)
        dd.text((S / 2, S / 2), ini, font=font, fill=rgb(fg) + (255,), anchor="mm")
    out.save(p + ".tmp.png")
    os.replace(p + ".tmp.png", p)
    return p


def lang_name(lid):
    if not lid:
        return ""
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import region
        return region.display(lid)[0]
    except Exception:
        return lid


def admins(users):
    return [u for u in users if u["admin"] and not u["locked"]]


def list_users():
    paths = call("/org/freedesktop/Accounts", ACC, "ListCachedUsers", None, "(ao)", False).unpack()[0]
    me = os.getuid()
    # the current user even when AccountsService does not cache it
    try:
        mp = user_path(me)
        if mp not in paths:
            paths.insert(0, mp)
    except Exception:
        pass
    out = []
    for p in paths:
        try:
            v = props(p)
        except Exception:
            continue
        if v.get("SystemAccount"):
            continue
        name = v.get("RealName") or ""
        user = v.get("UserName") or ""
        icon = v.get("IconFile") or ""
        has_icon = bool(icon) and os.path.isfile(icon) and os.access(icon, os.R_OK)
        if not has_icon:
            icon = initials_svg(name or user)
        out.append({"uid": int(v.get("Uid", 0)), "user": user, "name": name or user, "real": name, "icon": icon, "has_icon": has_icon,
                    "admin": v.get("AccountType") == 1, "autologin": bool(v.get("AutomaticLogin")),
                    "pwmode": int(v.get("PasswordMode", 0)), "locked": bool(v.get("Locked")),
                    "current": int(v.get("Uid", -1)) == me, "lang": v.get("Language") or "",
                    "lang_name": lang_name(v.get("Language") or os.environ.get("LANG", ""))})
    # the current user first, then by name (cc-users-page.c: sort_users)
    out.sort(key=lambda u: (not u["current"], u["name"].lower()))
    n_admins = len(admins(out))
    for u in out:
        u["only_admin"] = u["admin"] and n_admins <= 1
    return out


def faces():
    for d in ("/usr/share/pixmaps/faces", "/usr/local/share/pixmaps/faces", "/usr/share/plasma/avatars"):
        if os.path.isdir(d):
            fs = []
            for root, _, files in os.walk(d):
                for f in sorted(files):
                    if f.lower().endswith((".png", ".jpg", ".jpeg", ".svg")):
                        fs.append(os.path.join(root, f))
            if fs:
                return fs
    return []


def check_name(name):
    # cc-add-user-dialog.c / user-utils.c: is_valid_username
    if not name:
        return {"ok": False, "msg": "Usernames can only include lower case letters, numbers, hyphens and underscores."}
    if len(name) > 32:
        return {"ok": False, "msg": "The username is too long."}
    if name.startswith("-"):
        return {"ok": False, "msg": "The username cannot start with a “-”."}
    if not re.fullmatch(r"[a-z0-9_][a-z0-9_.-]*", name) or name in (".", ".."):
        return {"ok": False, "msg": "Usernames can only include lower case letters, numbers, hyphens and underscores."}
    try:
        pwd.getpwnam(name)
        return {"ok": False, "msg": "A user with the username “%s” already exists." % name}
    except KeyError:
        pass
    return {"ok": True, "msg": "This will be used to name your home folder and can't be changed."}


def suggest(full):
    import unicodedata
    s = unicodedata.normalize("NFKD", full).encode("ascii", "ignore").decode().lower()
    words = re.findall(r"[a-z0-9]+", s)
    if not words:
        return ""
    base = words[0] if len(words) == 1 else words[0]
    base = base[:32]
    cand = base
    n = 2
    while True:
        try:
            pwd.getpwnam(cand)
            cand = "%s%d" % (base, n)
            n += 1
        except KeyError:
            return cand


def strength(pw, user=""):
    """pw_strength() in panels/system/users/pw-utils.c, without libpwquality: a
    score from length and kinds of character, and its hint."""
    if not pw:
        return {"level": 0, "hint": "For a good password, mix upper case, lower case, numbers and punctuation."}
    if user and pw.lower() == user.lower():
        return {"level": 0, "hint": "The new password needs to be different from the user's name."}
    kinds = sum(bool(re.search(r, pw)) for r in (r"[a-z]", r"[A-Z]", r"[0-9]", r"[^a-zA-Z0-9]"))
    if len(pw) < 8:
        return {"level": 1, "hint": "The new password is too short."}
    score = kinds + (1 if len(pw) >= 12 else 0) + (1 if len(pw) >= 16 else 0)
    if len(set(pw)) < 4:
        return {"level": 1, "hint": "The new password does not contain enough different characters."}
    level = 1 if score <= 2 else 2 if score == 3 else 3 if score == 4 else 4
    hints = {1: "Try to use more characters, punctuation or numbers.", 2: "Mix upper case, lower case and numbers.",
             3: "Good password! Adding more letters, numbers and punctuation will make it stronger.",
             4: "Strong password"}
    return {"level": level, "hint": hints[level]}


def own_passwd(old, new):
    """passwd(1) on a pseudo terminal (run-passwd.c does the same)."""
    import pty
    pid, fd = pty.fork()
    if pid == 0:
        os.environ["LC_ALL"] = "C"
        os.execvp("passwd", ["passwd"])
    buf = b""
    answers = [old, new, new]
    deadline = time.time() + 30
    ok = False
    while time.time() < deadline:
        r, _, _ = select.select([fd], [], [], 0.5)
        if fd in r:
            try:
                data = os.read(fd, 1024)
            except OSError:
                break
            if not data:
                break
            buf += data
            low = buf.lower()
            if re.search(rb"(password|token)[^:\n]*:\s*$", low) and answers:
                os.write(fd, (answers.pop(0) + "\n").encode())
                buf = b""
            if b"successfully" in low or b"updated" in low:
                ok = True
        _, st = os.waitpid(pid, os.WNOHANG)
        if _:
            ok = ok or os.WEXITSTATUS(st) == 0
            break
    text = buf.decode(errors="replace").strip()
    if not ok:
        if "authentication" in text.lower() or "incorrect" in text.lower():
            print("The current password is incorrect.")
        else:
            print(text.splitlines()[-1] if text else "The password could not be changed.")
        return 1
    return 0


def square(path):
    try:
        from PIL import Image, ImageOps
    except ImportError:
        return path
    im = ImageOps.exif_transpose(Image.open(path)).convert("RGBA")
    side = min(im.size)
    left, top = (im.width - side) // 2, (im.height - side) // 2
    im = im.crop((left, top, left + side, top + side)).resize((512, 512), Image.LANCZOS)
    os.makedirs(CACHE, exist_ok=True)
    out = os.path.join(CACHE, "picked-%d.png" % os.getuid())
    im.save(out)
    return out


def hashed(pw):
    r = subprocess.run(["openssl", "passwd", "-6", "-stdin"], input=pw + "\n", capture_output=True, text=True)
    return r.stdout.strip()


def main(a):
    if not a:
        print(__doc__, file=sys.stderr)
        return 2
    c = a[0]
    try:
        if c == "list":
            print(json.dumps(list_users()))
        elif c == "faces":
            print(json.dumps(faces()))
        elif c == "check-name":
            print(json.dumps(check_name(a[1] if len(a) > 1 else "")))
        elif c == "suggest":
            print(suggest(a[1] if len(a) > 1 else ""))
        elif c == "strength":
            print(json.dumps(strength(a[1] if len(a) > 1 else "", a[2] if len(a) > 2 else "")))
        elif c == "set-name":
            call(user_path(a[1]), USER_IF, "SetRealName", GLib.Variant("(s)", (a[2],)))
        elif c == "set-admin":
            call(user_path(a[1]), USER_IF, "SetAccountType", GLib.Variant("(i)", (1 if a[2] == "1" else 0,)))
        elif c == "set-autologin":
            call(user_path(a[1]), USER_IF, "SetAutomaticLogin", GLib.Variant("(b)", (a[2] == "1",)))
        elif c == "set-icon":
            call(user_path(a[1]), USER_IF, "SetIconFile", GLib.Variant("(s)", (a[2],)))
        elif c == "set-icon-file":
            # a picture of one's own: cc-avatar-chooser.c crops it square (its
            # crop dialog) and scales it to 512 px; here, the centre square
            call(user_path(a[1]), USER_IF, "SetIconFile", GLib.Variant("(s)", (square(a[2]),)))
        elif c == "remove-icon":
            call(user_path(a[1]), USER_IF, "SetIconFile", GLib.Variant("(s)", ("",)))
        elif c == "set-lang":
            call(user_path(a[1]), USER_IF, "SetLanguage", GLib.Variant("(s)", (a[2],)))
        elif c == "passwd":
            old = sys.stdin.readline().rstrip("\n")
            new = sys.stdin.readline().rstrip("\n")
            return own_passwd(old, new)
        elif c == "set-password":
            new = sys.stdin.readline().rstrip("\n")
            p = user_path(a[1])
            call(p, USER_IF, "SetPasswordMode", GLib.Variant("(i)", (0,)))
            call(p, USER_IF, "SetPassword", GLib.Variant("(ss)", (hashed(new), "")))
        elif c == "set-at-login":
            call(user_path(a[1]), USER_IF, "SetPasswordMode", GLib.Variant("(i)", (1,)))
        elif c == "add":
            name, user, admin = a[1], a[2], a[3] == "1"
            p = call("/org/freedesktop/Accounts", ACC, "CreateUser", GLib.Variant("(ssi)", (user, name, 1 if admin else 0)), "(o)").unpack()[0]
            pw = sys.stdin.readline().rstrip("\n") if not sys.stdin.isatty() else ""
            if pw:
                call(p, USER_IF, "SetPasswordMode", GLib.Variant("(i)", (0,)))
                call(p, USER_IF, "SetPassword", GLib.Variant("(ss)", (hashed(pw), "")))
            else:
                call(p, USER_IF, "SetPasswordMode", GLib.Variant("(i)", (1,)))
        elif c == "delete":
            call("/org/freedesktop/Accounts", ACC, "DeleteUser", GLib.Variant("(xb)", (int(a[1]), a[2] == "1")))
        else:
            print(__doc__, file=sys.stderr)
            return 2
    except GLib.Error as e:
        msg = e.message
        if "NotAuthorized" in msg or "not authorized" in msg.lower() or "dismissed" in msg.lower():
            print("cancelled", file=sys.stderr)
        else:
            print(msg, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
