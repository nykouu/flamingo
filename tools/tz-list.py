#!/usr/bin/env python3
"""Flamingo Settings › Date & Time › Select Time Zone (cc-tz-dialog.c): the
zones, by city, from tzdata (zone1970.tab and iso3166.tab; GNOME's own list
is libgweather's cities, which is not installed here).

  tz-list.py search WORDS   JSON: up to 80 [{tz, name, country, zone, offset, time}]
  tz-list.py current        JSON {tz, label}: "CST (Chicago, United States)"
"""
import json
import os
import subprocess
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

ZI = "/usr/share/zoneinfo"


def countries():
    out = {}
    try:
        with open(os.path.join(ZI, "iso3166.tab"), encoding="utf-8") as f:
            for line in f:
                if line.startswith("#") or "\t" not in line:
                    continue
                code, name = line.rstrip("\n").split("\t", 1)
                out[code] = name
    except OSError:
        pass
    return out


def zones():
    names = countries()
    seen = []
    for tab in ("zone1970.tab", "zone.tab"):
        try:
            with open(os.path.join(ZI, tab), encoding="utf-8") as f:
                for line in f:
                    if line.startswith("#"):
                        continue
                    p = line.rstrip("\n").split("\t")
                    if len(p) < 3:
                        continue
                    codes, tz = p[0].split(","), p[2]
                    if any(z[0] == tz for z in seen):
                        continue
                    city = tz.rsplit("/", 1)[-1].replace("_", " ")
                    seen.append((tz, city, names.get(codes[0], codes[0])))
        except OSError:
            continue
        if seen:
            break
    return seen


def h24():
    try:
        r = subprocess.run(["gsettings", "get", "org.gnome.desktop.interface", "clock-format"], capture_output=True, text=True, timeout=3)
        return "12h" not in r.stdout
    except Exception:
        return True


def describe(tz, city, country, twentyfour):
    now = datetime.now(ZoneInfo(tz))
    off = now.utcoffset()
    mins = int(off.total_seconds() // 60) if off is not None else 0
    sign = "+" if mins >= 0 else "−"
    mins = abs(mins)
    offset = "UTC%s%02d:%02d" % (sign, mins // 60, mins % 60)
    if twentyfour:
        t = now.strftime("%H:%M")
    else:
        t = now.strftime("%I:%M %p").lstrip("0")
    return {"tz": tz, "name": city, "country": country, "zone": now.tzname() or "", "offset": offset, "time": t}


def current():
    tz = ""
    try:
        r = subprocess.run(["timedatectl", "show", "-p", "Timezone", "--value"], capture_output=True, text=True, timeout=5)
        tz = r.stdout.strip()
    except Exception:
        pass
    if not tz:
        try:
            tz = os.path.realpath("/etc/localtime").split("zoneinfo/", 1)[1]
        except IndexError:
            tz = "UTC"
    city, country = tz.rsplit("/", 1)[-1].replace("_", " "), ""
    for z in zones():
        if z[0] == tz:
            city, country = z[1], z[2]
    abbr = datetime.now(ZoneInfo(tz)).tzname() or ""
    return {"tz": tz, "label": "%s (%s%s)" % (abbr, city, ", " + country if country else "")}


def main(a):
    if not a:
        print(__doc__, file=sys.stderr)
        return 2
    if a[0] == "search":
        words = [w.lower() for w in " ".join(a[1:]).split()]
        twentyfour = h24()
        out = []
        for tz, city, country in sorted(zones(), key=lambda z: z[1]):
            hay = (city + " " + country + " " + tz).lower()
            if all(w in hay for w in words):
                out.append(describe(tz, city, country, twentyfour))
            if len(out) >= 80:
                break
        print(json.dumps(out))
    elif a[0] == "current":
        print(json.dumps(current()))
    else:
        print(__doc__, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
