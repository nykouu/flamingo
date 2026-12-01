"""Rewrite an Adwaita symbolic SVG into two named layers for pleamar figures:
<g id="ink"> holds the paths drawn at full strength, <g id="dim"> the ones the
theme draws translucent (fill-opacity < 1). Path geometry is kept exactly; every subpath is closed explicitly (SVG fill
closes them implicitly, pleamar strokes open ones): see svgclose.py."""
import re, sys, pathlib
from svgclose import close_subpaths
src, dst = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
dst.mkdir(parents=True, exist_ok=True)
for f in sorted(src.glob('*.svg')):
    s = f.read_text()
    vb = re.search(r'viewBox="([^"]+)"', s).group(1)
    ink, dim = [], []
    # group-level opacity is inherited by its paths
    for g in re.finditer(r'<g([^>]*)>(.*?)</g>', s, re.S):
        pass
    def walk(text, inherited):
        out = []
        pos = 0
        for m in re.finditer(r'<g([^>]*)>(.*?)</g>|<path([^>]*)/>', text, re.S):
            if m.group(1) is not None:
                op = re.search(r'(?:fill-)?opacity="([\d.]+)"', m.group(1))
                walk(m.group(2), float(op.group(1)) if op else inherited)
            else:
                attrs = m.group(3)
                op = re.search(r'fill-opacity="([\d.]+)"', attrs) or re.search(r'\bopacity="([\d.]+)"', attrs)
                o = float(op.group(1)) if op else inherited
                d = close_subpaths(re.search(r'\bd="([^"]+)"', attrs).group(1))
                rule = re.search(r'fill-rule="([^"]+)"', attrs)
                extra = f' fill-rule="{rule.group(1)}"' if rule else ''
                (dim if o < 0.99 else ink).append(f'<path fill="#2e3436"{extra} d="{d}"/>')
    body = re.search(r'<svg[^>]*>(.*)</svg>', s, re.S).group(1)
    walk(body, 1.0)
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="{vb}">']
    out.append('<g id="ink">' + ''.join(ink) + '</g>')
    if dim: out.append('<g id="dim">' + ''.join(dim) + '</g>')
    out.append('</svg>\n')
    (dst / f.name).write_text(''.join(out))
    print(f.name, len(ink), len(dim))
