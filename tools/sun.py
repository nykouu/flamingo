#!/usr/bin/env python3
"""Flamingo's Night Light: today's sunset and sunrise, as
gnome-settings-daemon's color plugin works them out (gsd-night-light-common.c,
NOAA's equations), for "Sunset to Sunrise".

gsd asks GeoClue where the computer is; without GeoClue, the place is the
time zone's own (tzdata's zone1970.tab / zone.tab coordinates: the city the
zone is named after), which is close enough for a sunset.

  sun.py            JSON {sunset, sunrise, lat, lon, zone}: hours, local time (19.75 = 19:45)
"""
import json
import math
import os
import re
import subprocess
import time
from datetime import date


def zone():
    try:
        z = subprocess.run(["timedatectl", "show", "-p", "Timezone", "--value"], capture_output=True, text=True, timeout=3).stdout.strip()
        if z:
            return z
    except Exception:
        pass
    try:
        return os.path.realpath("/etc/localtime").split("zoneinfo/", 1)[1]
    except Exception:
        return "UTC"


def coords(z):
    def dms(s, deg):
        sign = -1 if s[0] == "-" else 1
        s = s[1:]
        d = int(s[:deg]); m = int(s[deg:deg + 2]); sec = int(s[deg + 2:deg + 4] or 0)
        return sign * (d + m / 60 + sec / 3600)
    for tab in ("/usr/share/zoneinfo/zone1970.tab", "/usr/share/zoneinfo/zone.tab", "/usr/share/zoneinfo/tzdata.zi"):
        try:
            for line in open(tab):
                if line.startswith("#"):
                    continue
                f = line.rstrip("\n").split("\t")
                if len(f) >= 3 and f[2] == z:
                    m = re.match(r"([+-]\d+)([+-]\d+)", f[1])
                    if m:
                        la, lo = m.group(1), m.group(2)
                        return dms(la, 2), dms(lo, 3)
        except OSError:
            pass
    return None


def sun(lat, lon, d, offset_h):
    """gsd_night_light_get_sunrise_sunset: NOAA's solar calculator."""
    jd = d.toordinal() + 1721424.5          # Julian day at 00:00 UTC
    tz = offset_h

    def calc(rising):
        t = (jd + 0.5 - tz / 24 - 2451545.0) / 36525.0
        l0 = (280.46646 + t * (36000.76983 + t * 0.0003032)) % 360
        m = 357.52911 + t * (35999.05029 - 0.0001537 * t)
        e = 0.016708634 - t * (0.000042037 + 0.0000001267 * t)
        c = (math.sin(math.radians(m)) * (1.914602 - t * (0.004817 + 0.000014 * t))
             + math.sin(math.radians(2 * m)) * (0.019993 - 0.000101 * t) + math.sin(math.radians(3 * m)) * 0.000289)
        true_long = l0 + c
        omega = 125.04 - 1934.136 * t
        app = true_long - 0.00569 - 0.00478 * math.sin(math.radians(omega))
        eps0 = 23 + (26 + (21.448 - t * (46.815 + t * (0.00059 - t * 0.001813))) / 60) / 60
        eps = eps0 + 0.00256 * math.cos(math.radians(omega))
        decl = math.degrees(math.asin(math.sin(math.radians(eps)) * math.sin(math.radians(app))))
        y = math.tan(math.radians(eps / 2)) ** 2
        eqt = 4 * math.degrees(y * math.sin(2 * math.radians(l0)) - 2 * e * math.sin(math.radians(m))
                               + 4 * e * y * math.sin(math.radians(m)) * math.cos(2 * math.radians(l0))
                               - 0.5 * y * y * math.sin(4 * math.radians(l0)) - 1.25 * e * e * math.sin(2 * math.radians(m)))
        cos_ha = (math.cos(math.radians(90.833)) / (math.cos(math.radians(lat)) * math.cos(math.radians(decl)))
                  - math.tan(math.radians(lat)) * math.tan(math.radians(decl)))
        if cos_ha > 1 or cos_ha < -1:
            return None
        ha = math.degrees(math.acos(cos_ha))
        if rising:
            ha = -ha
        minutes = 720 - 4 * (lon - ha) - eqt + tz * 60
        return (minutes / 60.0) % 24
    return calc(True), calc(False)


def main():
    z = zone()
    c = coords(z)
    if not c:
        print(json.dumps({"zone": z}))
        return 1
    lat, lon = c
    offset = -(time.altzone if time.localtime().tm_isdst > 0 else time.timezone) / 3600.0
    rise, set_ = sun(lat, lon, date.today(), offset)
    print(json.dumps({"sunrise": round(rise, 4) if rise is not None else None,
                      "sunset": round(set_, 4) if set_ is not None else None,
                      "lat": round(lat, 4), "lon": round(lon, 4), "zone": z}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
