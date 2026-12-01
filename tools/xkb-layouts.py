#!/usr/bin/env python3
"""Flamingo Settings › Keyboard: XKB's keyboard layouts, as GNOME's "Add
Input Source" lists them (xkeyboard-config's base.lst: layouts and their
variants, by description).

  python3 xkb-layouts.py search WORDS     up to 50 matches: LAYOUT<tab>VARIANT<tab>DESCRIPTION
  python3 xkb-layouts.py name L[,L…] [V[,V…]]   the description of each, one a line
  python3 xkb-layouts.py short L[,L…] [V[,V…]]  the short name of each (evdev.xml's
                                               shortDescription: "us" is "en"), one a line
"""
import sys

FILES = ["/usr/share/X11/xkb/rules/base.lst", "/usr/share/X11/xkb/rules/evdev.lst"]


def read():
    layouts, variants = {}, []
    for path in FILES:
        try:
            with open(path, encoding="utf-8") as f:
                part = None
                for line in f:
                    line = line.rstrip("\n")
                    if line.startswith("! "):
                        part = line[2:].strip()
                        continue
                    s = line.strip()
                    if not s:
                        continue
                    if part == "layout":
                        code, _, desc = s.partition(" ")
                        if code == "custom":
                            continue
                        layouts[code] = desc.strip()
                    elif part == "variant":
                        code, _, rest = s.partition(" ")
                        rest = rest.strip()
                        layout, _, desc = rest.partition(":")
                        variants.append((layout.strip(), code, desc.strip()))
            if layouts:
                break
        except OSError:
            continue
    return layouts, variants


def main(argv):
    layouts, variants = read()
    if len(argv) >= 2 and argv[1] == "search":
        words = [w.lower() for w in argv[2:] if w]
        rows = [(l, "", d) for l, d in layouts.items()] + [(l, v, d) for l, v, d in variants]
        out = []
        for l, v, d in rows:
            hay = f"{d} {l} {v}".lower()
            if all(w in hay for w in words):
                out.append((l, v, d))
        out.sort(key=lambda r: (r[2].lower()))
        for l, v, d in out[:50]:
            print(f"{l}\t{v}\t{d}")
        return 0
    if len(argv) >= 3 and argv[1] == "name":
        ls = argv[2].split(",")
        vs = (argv[3].split(",") if len(argv) > 3 else [])
        vs += [""] * (len(ls) - len(vs))
        vd = {(l, v): d for l, v, d in variants}
        for l, v in zip(ls, vs):
            print(vd.get((l, v)) or layouts.get(l) or l)
        return 0
    if len(argv) >= 3 and argv[1] == "short":
        ls = argv[2].split(",")
        vs = (argv[3].split(",") if len(argv) > 3 else [])
        vs += [""] * (len(ls) - len(vs))
        sl, sv = shorts()
        for l, v in zip(ls, vs):
            print(sv.get((l, v)) or sl.get(l) or l[:3])
        return 0
    print(__doc__, file=sys.stderr)
    return 2


def shorts():
    """evdev.xml's short names: {layout: short}, {(layout, variant): short}"""
    import xml.etree.ElementTree as ET
    sl, sv = {}, {}
    for path in ["/usr/share/X11/xkb/rules/evdev.xml", "/usr/share/X11/xkb/rules/base.xml"]:
        try:
            root = ET.parse(path).getroot()
        except (OSError, ET.ParseError):
            continue
        for lay in root.iter("layout"):
            ci = lay.find("configItem")
            if ci is None:
                continue
            name = ci.findtext("name") or ""
            short = ci.findtext("shortDescription") or ""
            if short and name not in sl:
                sl[name] = short
            for var in lay.iter("variant"):
                vci = var.find("configItem")
                if vci is None:
                    continue
                vs = vci.findtext("shortDescription") or ""
                if vs:
                    sv.setdefault((name, vci.findtext("name") or ""), vs)
        if sl:
            break
    return sl, sv


if __name__ == "__main__":
    sys.exit(main(sys.argv))
