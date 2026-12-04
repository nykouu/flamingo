#!/usr/bin/env python3
"""Flamingo's screenshots (parts/screenshot/screenshot.plm, logic/screenshot.luau).

grim takes the picture (wlr-screencopy, which pleamar-wm has); wl-copy puts it
on the clipboard; Pillow crops it, cuts a window out with its corners and a
shadow, and draws the annotations.

  screenshot.py grab                          the screen, frozen: full.png and full-c.png (with the pointer)
  screenshot.py take KIND X Y W H SW SH PTR ALPHA RADIUS
                                              KIND region | window | screen; the box in the
                                              screen's logical pixels (SW × SH); PTR 1: with the
                                              pointer; ALPHA 1 (a window): its own corners on a
                                              transparent background, with a shadow. Prints W H
  screenshot.py finish SAVE [ANNOTATIONS.json | -]
                                              the annotations drawn on it; to the clipboard, and
                                              SAVE 1: to ~/Pictures/Screenshots. Prints the path
  screenshot.py notify [PATH]                 GNOME's "Screenshot captured"
  screenshot.py pick X Y SW SH                the colour at (X, Y) of the frozen screen (SW × SH
                                              logical pixels): copied as #rrggbb, told, and printed
  screenshot.py check                         "ok", or what is missing
"""
import datetime, json, os, shutil, subprocess, sys

DIR = os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "flamingo", "screenshot")
FULL, FULL_C, SHOT, OUT = (os.path.join(DIR, n) for n in ("full.png", "full-c.png", "shot.png", "result.png"))
# = theme/palette.plm adw.red_3, yellow_3, green_4, blue_3, light_1, dark_5
COLORS = [(0xe0, 0x1b, 0x24), (0xf6, 0xd3, 0x2d), (0x2e, 0xc2, 0x7e), (0x35, 0x84, 0xe4), (255, 255, 255), (0, 0, 0)]


def need(*cmds):
    miss = [c for c in cmds if not shutil.which(c)]
    if miss:
        sys.exit("missing: " + " ".join(miss))


def grab():
    need("grim")
    os.makedirs(DIR, exist_ok=True)
    # both at once, uncompressed (-l 0): PNG compression was most of the wait
    a = subprocess.Popen(["grim", "-l", "0", FULL])
    b = subprocess.Popen(["grim", "-l", "0", "-c", FULL_C])
    if a.wait() != 0 or b.wait() != 0:
        sys.exit("grim failed")
    # the size from the PNG's header (IHDR), without loading Pillow
    with open(FULL, "rb") as f:
        head = f.read(24)
    w, h = int.from_bytes(head[16:20], "big"), int.from_bytes(head[20:24], "big")
    print("ok", w, h)


def rounded_mask(size, r):
    from PIL import Image, ImageDraw
    m = Image.new("L", size, 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, size[0] - 1, size[1] - 1], radius=r, fill=255)
    return m


def take(kind, x, y, w, h, sw, sh, ptr, alpha, radius):
    from PIL import Image, ImageFilter
    src = Image.open(FULL_C if ptr else FULL).convert("RGBA")
    k = src.size[0] / float(sw)                       # the screen's scale
    box = [round(x * k), round(y * k), round((x + w) * k), round((y + h) * k)]
    box = [max(0, box[0]), max(0, box[1]), min(src.size[0], box[2]), min(src.size[1], box[3])]
    if kind == "screen":
        box = [0, 0, src.size[0], src.size[1]]
    im = src.crop(box)
    if kind == "window" and alpha:
        # the window's own corners, on nothing, with a soft shadow below it
        # (Adwaita's window shadow: 0 2 14 rgba(0,0,0,.24), as libadwaita draws it)
        r = round(radius * k)
        im.putalpha(rounded_mask(im.size, r))
        pad = round(40 * k)
        canvas = Image.new("RGBA", (im.size[0] + 2 * pad, im.size[1] + 2 * pad), (0, 0, 0, 0))
        sh_ = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        dark = Image.new("RGBA", im.size, (0, 0, 0, round(255 * 0.32)))
        sh_.paste(dark, (pad, pad + round(4 * k)), rounded_mask(im.size, r))
        sh_ = sh_.filter(ImageFilter.GaussianBlur(14 * k))
        canvas = Image.alpha_composite(canvas, sh_)
        canvas.alpha_composite(im, (pad, pad))
        im = canvas
    im.save(SHOT)
    shutil.copyfile(SHOT, OUT)
    print(im.size[0], im.size[1])


def annotate(items):
    from PIL import Image, ImageDraw, ImageFilter
    im = Image.open(SHOT).convert("RGBA")
    W, H = im.size
    s = max(W, H) / 1000.0
    over = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(over)
    for a in items:
        k = int(a.get("k", 0))
        c = COLORS[int(a.get("c", 0)) % len(COLORS)]
        x0, y0, x1, y1 = a["x0"] * W, a["y0"] * H, a["x1"] * W, a["y1"] * H
        if k == 0:            # pen
            wd = max(2, round(4 * s))
            d.line([x0, y0, x1, y1], fill=c + (255,), width=wd)
            for px, py in ((x0, y0), (x1, y1)):
                d.ellipse([px - wd / 2, py - wd / 2, px + wd / 2, py + wd / 2], fill=c + (255,))
        elif k == 1:          # highlighter: wide, half see-through (drawn on its own layer below)
            pass
        elif k == 2:          # arrow
            import math
            wd = max(2, round(4 * s))
            d.line([x0, y0, x1, y1], fill=c + (255,), width=wd)
            ang = math.atan2(y1 - y0, x1 - x0)
            L = 18 * s + 2 * wd
            for t in (ang + 2.6, ang - 2.6):
                d.line([x1, y1, x1 + L * math.cos(t), y1 + L * math.sin(t)], fill=c + (255,), width=wd)
        elif k == 3:          # box
            wd = max(2, round(4 * s))
            d.rectangle([min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)], outline=c + (255,), width=wd)
        elif k == 4:          # redact: pixelated
            b = [int(min(x0, x1)), int(min(y0, y1)), int(max(x0, x1)), int(max(y0, y1))]
            if b[2] - b[0] > 1 and b[3] - b[1] > 1:
                part = im.crop(b)
                n = max(1, round(14 * s))
                part = part.resize((max(1, part.size[0] // n), max(1, part.size[1] // n)), Image.BILINEAR).resize(part.size, Image.NEAREST)
                im.paste(part, b)
    # the highlighter's strokes, on a layer of their own at 40 %
    hl = Image.new("RGBA", im.size, (0, 0, 0, 0))
    hd = ImageDraw.Draw(hl)
    for a in items:
        if int(a.get("k", 0)) == 1:
            c = COLORS[int(a.get("c", 0)) % len(COLORS)]
            wd = max(6, round(18 * s))
            hd.line([a["x0"] * W, a["y0"] * H, a["x1"] * W, a["y1"] * H], fill=c + (255,), width=wd, joint="curve")
    a_ = hl.getchannel("A").point(lambda v: int(v * 0.4))
    hl.putalpha(a_)
    im = Image.alpha_composite(im, hl)
    im = Image.alpha_composite(im, over)
    return im


def notify(path):
    """GNOME's notification (screenshot.js: "Screenshot captured")."""
    body = "You can paste the image from the clipboard."
    if path:
        body += " Saved in Pictures › Screenshots."
    if shutil.which("notify-send"):
        subprocess.run(["notify-send", "--app-name=Screenshot", "--icon=" + (path or OUT), "Screenshot captured", body])


def finish(save, annotations=None, replace=""):
    items = []
    if annotations == "-":
        try:
            items = json.loads(sys.stdin.read() or "[]")
        except Exception:
            items = []
    elif annotations and os.path.exists(annotations):
        items = json.load(open(annotations))
    im = annotate(items) if items else None
    if im is not None:
        im.save(OUT)
    elif not os.path.exists(OUT):
        shutil.copyfile(SHOT, OUT)
    path = ""
    if replace and os.path.isfile(replace) and os.path.dirname(replace).endswith("Screenshots"):
        os.remove(replace)                   # the copy saved before the annotations
    if save:
        try:
            pics = subprocess.run(["xdg-user-dir", "PICTURES"], capture_output=True, text=True).stdout.strip()
        except Exception:
            pics = ""
        # (xdg-user-dir says the home folder itself when none is set)
        if not pics or os.path.realpath(pics) == os.path.realpath(os.path.expanduser("~")):
            pics = os.path.expanduser("~/Pictures")
        d = os.path.join(pics, "Screenshots")
        os.makedirs(d, exist_ok=True)
        # GNOME's name (screenshot-ui: "Screenshot From %Y-%m-%d %H-%M-%S")
        path = os.path.join(d, datetime.datetime.now().strftime("Screenshot From %Y-%m-%d %H-%M-%S.png"))
        shutil.copyfile(OUT, path)
    if shutil.which("wl-copy"):
        with open(OUT, "rb") as f:
            subprocess.Popen(["wl-copy", "--type", "image/png"], stdin=f, start_new_session=True,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        print("missing: wl-copy", file=sys.stderr)
    print(path)


def pick(x, y, sw, sh):
    """Quick Settings' Color Picker: the pixel under the pointer of the
    screen taken by grab(), as #rrggbb, to the clipboard and a notification."""
    from PIL import Image
    im = Image.open(FULL).convert("RGB")
    px = min(max(int(x * im.width / max(sw, 1)), 0), im.width - 1)
    py = min(max(int(y * im.height / max(sh, 1)), 0), im.height - 1)
    hexc = "#%02x%02x%02x" % im.getpixel((px, py))
    if shutil.which("wl-copy"):
        # (it stays to serve the clipboard: on its own, not holding our output open)
        subprocess.Popen(["wl-copy", hexc], start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if shutil.which("notify-send"):
        subprocess.run(["notify-send", "--app-name=Color Picker", "--icon=color-select-symbolic",
                        "Color copied", hexc + " is on the clipboard."])
    print(hexc)


def main(a):
    if not a or a[0] == "check":
        miss = [c for c in ("grim", "wl-copy") if not shutil.which(c)]
        print("missing: " + " ".join(miss) if miss else "ok")
    elif a[0] == "grab":
        grab()
    elif a[0] == "take":
        take(a[1], *(float(v) for v in a[2:8]), a[8] == "1", a[9] == "1", float(a[10]))
    elif a[0] == "finish":
        finish(a[1] == "1", a[2] if len(a) > 2 else None, a[3] if len(a) > 3 else "")
    elif a[0] == "pick":
        pick(*(float(v) for v in a[1:5]))
    elif a[0] == "notify":
        notify(a[1] if len(a) > 1 else "")
    else:
        sys.exit("unknown: " + a[0])


if __name__ == "__main__":
    main(sys.argv[1:])
