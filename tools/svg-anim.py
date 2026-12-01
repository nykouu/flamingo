#!/usr/bin/env python3
"""Flamingo: turn one of GNOME's animated SVG illustrations (GtkSvg: SMIL
<animateTransform>, the `gpa:` colours; a dark @media block is dropped,
as GtkSvg drops it) into what
pleamar can draw: an animated WebP that loops, and a PNG of its first frame
(GNOME shows the illustration still until the pointer is over it).

  python3 svg-anim.py IN.svg OUT_DIR ACCENT FOREGROUND DARK HEIGHT
    ACCENT, FOREGROUND  #rrggbb   (what gpa:accent and gpa:foreground paint)
    DARK                0 or 1    (kept in the cache's name: the style in use)
    HEIGHT              pixels    (the width follows the picture's shape)

Writes OUT_DIR/NAME-ACCENT-FOREGROUND-DARK-HEIGHT.webp and .png (nothing if
they are there already) and prints the two paths. Needs rsvg-convert and
ffmpeg (libwebp_anim).
"""
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

FPS = 30
VERSION = 2
SVG = "http://www.w3.org/2000/svg"
ET.register_namespace("", SVG)
for p, u in (("xlink", "http://www.w3.org/1999/xlink"), ("inkscape", "http://www.inkscape.org/namespaces/inkscape"),
             ("sodipodi", "http://sodipodi.sourceforge.net/DTD/sodipodi-0.dtd"), ("svg", SVG)):
    ET.register_namespace(p, u)


def seconds(s):
    s = (s or "").strip()
    if s.endswith("ms"):
        return float(s[:-2]) / 1000
    if s.endswith("s"):
        return float(s[:-1])
    return float(s) if s else 0.0


def nums(s):
    return [float(x) for x in re.findall(r"-?[\d.]+(?:e-?\d+)?", s or "")]


def bezier(x, x1, y1, x2, y2):
    """y of a CSS / SMIL cubic-bezier at x (solved by bisection)."""
    lo, hi = 0.0, 1.0
    for _ in range(40):
        t = (lo + hi) / 2
        bx = 3 * (1 - t) ** 2 * t * x1 + 3 * (1 - t) * t ** 2 * x2 + t ** 3
        if bx < x:
            lo = t
        else:
            hi = t
    t = (lo + hi) / 2
    return 3 * (1 - t) ** 2 * t * y1 + 3 * (1 - t) * t ** 2 * y2 + t ** 3


class Anim:
    def __init__(self, el):
        a = el.attrib
        self.kind = a.get("type", "translate")
        self.dur = seconds(a.get("dur", "1s")) or 1.0
        self.begin = seconds(a.get("begin", "0s")) if re.match(r"^[\d.]+m?s?$", a.get("begin", "0s")) else 0.0
        self.additive = a.get("additive", "replace") == "sum"
        if "values" in a:
            self.values = [nums(v) for v in a["values"].split(";") if v.strip()]
        else:
            self.values = [nums(a.get("from", "")), nums(a.get("to", ""))]
        n = len(self.values)
        if "keyTimes" in a:
            self.times = [float(x) for x in a["keyTimes"].split(";") if x.strip()]
        else:
            self.times = [i / (n - 1) for i in range(n)] if n > 1 else [0.0]
        self.mode = a.get("calcMode", "linear")
        self.splines = [nums(s) for s in a.get("keySplines", "").split(";") if s.strip()]
        self.repeat = a.get("repeatCount", "1") == "indefinite"

    def at(self, t):
        t = t - self.begin
        if t < 0:
            p = 0.0
        elif self.repeat:
            p = (t % self.dur) / self.dur
        else:
            p = min(t / self.dur, 1.0)
        v, ts = self.values, self.times
        if len(v) == 1:
            return v[0]
        i = 0
        while i < len(ts) - 2 and p >= ts[i + 1]:
            i += 1
        span = ts[i + 1] - ts[i] or 1
        f = min(max((p - ts[i]) / span, 0.0), 1.0)
        if self.mode == "discrete":
            f = 0.0
        elif self.mode == "spline" and i < len(self.splines) and len(self.splines[i]) == 4:
            f = bezier(f, *self.splines[i])
        a, b = v[i], v[i + 1]
        return [x + (y - x) * f for x, y in zip(a, b)]

    def number(self, t):
        v = self.at(t)
        return f"{v[0]:.4f}" if v else "1"

    def transform(self, t):
        v = self.at(t)
        return f"{self.kind}({' '.join(f'{x:.4f}' for x in v)})"


def prepare(text, accent, fg, dark):
    # the gpa: paints (each comes with a plain colour after it, for renderers
    # that do not know them): ours instead
    fallback = r"(?:\s*(?:#[0-9a-fA-F]{3,8}|rgba?\([^)]*\)))?"
    text = re.sub(r"url\(#gpa:accent\)" + fallback, accent, text)
    text = re.sub(r"url\(#gpa:foreground\)" + fallback, fg, text)
    # @media (prefers-color-scheme: dark) { … }: left out, as GtkSvg does
    # (scroll-natural.svg's turns the window red there: GNOME never shows it)
    text = re.sub(r"@media\s*\(prefers-color-scheme:\s*dark\)\s*\{((?:[^{}]*\{[^{}]*\})*[^{}]*)\}", "", text)
    return text


def main(argv):
    if len(argv) != 7:
        print(__doc__, file=sys.stderr)
        return 2
    src, outdir, accent, fg, dark, height = argv[1], argv[2], argv[3], argv[4], argv[5] == "1", int(argv[6])
    name = os.path.splitext(os.path.basename(src))[0]
    # VERSION: bumped when the rendering changes, so older renders are not reused
    stem = os.path.join(outdir, f"{name}-{accent.lstrip('#')}-{fg.lstrip('#')}-{int(dark)}-{height}-v{VERSION}")
    webp, png = stem + ".webp", stem + ".png"
    if os.path.isfile(webp) and os.path.isfile(png):
        print(webp)
        print(png)
        return 0
    os.makedirs(outdir, exist_ok=True)
    with open(src, encoding="utf-8") as f:
        text = prepare(f.read(), accent, fg, dark)
    root = ET.fromstring(text)
    parents = {c: p for p in root.iter() for c in p}
    anims = []      # (element, Anim): its transform
    numbers = []    # (element, attribute, Anim): <animate> of a number (opacity…)
    for el in list(root.iter(f"{{{SVG}}}animateTransform")):
        if el.get("attributeName", "transform") != "transform":
            continue
        target = parents[el]
        anims.append((target, Anim(el)))
        target.remove(el)
    for el in list(root.iter(f"{{{SVG}}}animate")):
        attr = el.get("attributeName", "")
        if not attr or not nums(el.get("values", el.get("from", ""))):
            continue
        target = parents[el]
        numbers.append((target, attr, Anim(el)))
        target.remove(el)
    base = {id(t): t.get("transform", "") for t, _ in anims}
    # one loop of everything: the durations' least common multiple (in 1/100 s)
    period = 1.0
    every = [a for _, a in anims] + [a for _, _, a in numbers]
    if every:
        cs = [max(1, round(a.dur * 100)) for a in every if a.repeat] or [100]
        lcm = cs[0]
        for c in cs[1:]:
            lcm = lcm * c // math.gcd(lcm, c)
        period = min(lcm / 100, 12.0)
    frames = max(1, round(period * FPS)) if every else 1
    tmp = tempfile.mkdtemp(prefix="flamingo-svg-")
    try:
        for n in range(frames):
            t = n / FPS
            by_target = {}
            for target, a in anims:
                by_target.setdefault(id(target), (target, []))[1].append(a)
            for _, (target, list_) in by_target.items():
                parts = []
                b = base[id(target)]
                # SMIL: "replace" animations stand in for the element's own
                # transform; "sum" ones go after it
                if any(a.additive for a in list_) and not any(not a.additive for a in list_):
                    parts.append(b)
                for a in list_:
                    parts.append(a.transform(t))
                target.set("transform", " ".join(p for p in parts if p))
            for target, attr, a in numbers:
                target.set(attr, a.number(t))
            frame_svg = os.path.join(tmp, "frame.svg")
            ET.ElementTree(root).write(frame_svg, encoding="utf-8", xml_declaration=True)
            subprocess.run(["rsvg-convert", "-h", str(height), "-o", os.path.join(tmp, f"f{n:04d}.png"), frame_svg], check=True)
        shutil.copyfile(os.path.join(tmp, "f0000.png"), png)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS), "-i", os.path.join(tmp, "f%04d.png"),
                        "-c:v", "libwebp_anim", "-lossless", "0", "-quality", "85", "-loop", "0", webp], check=True)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print(webp)
    print(png)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
