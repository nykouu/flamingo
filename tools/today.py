#!/usr/bin/env python3
"""Today's facts for the redesigned date menu (parts/datemenu/datemenu.plm).

Only real sources, each left out when it is not set up:
  weather   the location GNOME Weather gave gnome-shell (org.gnome.shell.weather
            locations), its conditions from Open-Meteo (cached 15 minutes).
            Without GNOME Weather the card asks for it (wx.state=install, and
            wx.store=1 when an app store can show it: tools/store.py); with it
            but no place chosen, it offers to choose one (wx.state=setup,
            weather.js "Select weather location…")
  clocks    GNOME Clocks' world clocks (org.gnome.shell.world-clocks
            locations); each place's time zone from Open-Meteo, cached
  events    today's events and those of the week after it from Evolution
            Data Server (GObject introspection for ECal 2.0), from the
            calendars that are switched on, each with its date

  python3 today.py             key=value lines (logic/today.luau)
  python3 today.py YYYY-MM-DD  the same for a day chosen in the calendar: its
                               own events, and its forecast (high and low, the
                               day's conditions) when it is within the next
                               ten days; no weather card otherwise
"""
import datetime, json, os, re, subprocess, sys, threading, time, urllib.request, math

TODAY = datetime.date.today()
try:
    DAY = datetime.date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else TODAY
except ValueError:
    DAY = TODAY

CACHE = os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "flamingo")
os.makedirs(CACHE, exist_ok=True)


def gs(schema, key):
    try:
        r = subprocess.run(["gsettings", "get", schema, key], capture_output=True, text=True, timeout=5)
        return r.stdout.strip() if r.returncode == 0 else None
    except Exception:
        return None


def places(v):
    """GWeather locations, serialised: [<(uint32 2, <('Name', 'CODE', true, [(lat, lon)], …)>)>]"""
    out = []
    if not v:
        return out
    for chunk in v.split("<(uint32")[1:]:
        name = re.search(r"\('((?:[^'\\]|\\.)*)'", chunk)
        coord = re.search(r"\[\(\s*(-?[\d.e-]+),\s*(-?[\d.e-]+)\)\]", chunk)
        if name and coord:
            out.append((name.group(1), math.degrees(float(coord.group(1))), math.degrees(float(coord.group(2)))))
    return out


def keyfile(app, group, key):
    """A Flatpak app's own GSettings (it keeps them in its sandbox, in a
    keyfile, not in dconf): ~/.var/app/APP/config/glib-2.0/settings/keyfile."""
    path = os.path.join(os.path.expanduser("~"), ".var", "app", app, "config", "glib-2.0", "settings", "keyfile")
    sec = None
    try:
        for line in open(path, errors="replace"):
            line = line.rstrip("\n")
            if line.startswith("[") and line.endswith("]"):
                sec = line[1:-1]
            elif sec == group and line.split("=", 1)[0].strip() == key:
                return line.split("=", 1)[1]
    except OSError:
        pass
    return None


def locations(shell_schema, app_schema, flatpak, group, key):
    """GNOME Shell's copy of an app's places (org.gnome.shell.weather /
    world-clocks, which the app writes when gnome-shell's schemas are
    installed), else the app's own: its GSettings, or its Flatpak keyfile."""
    for v in (gs(shell_schema, "locations"), gs(app_schema, key), keyfile(flatpak, group, key)):
        got = places(v)
        if got:
            return got
    return []


def fetch(url, timeout=8):
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return json.loads(r.read().decode())


def cached(name, maxage, make):
    p = os.path.join(CACHE, name)
    try:
        if time.time() - os.path.getmtime(p) < maxage:
            return json.load(open(p))
    except Exception:
        pass
    try:
        data = make()
        json.dump(data, open(p, "w"))
        return data
    except Exception:
        try:
            return json.load(open(p))      # an old answer beats none while offline
        except Exception:
            return None


def h24():
    return (gs("org.gnome.desktop.interface", "clock-format") or "'24h'") != "'12h'"


def hm(t):
    if h24():
        return t.strftime("%H:%M")
    return t.strftime("%I:%M %p").lstrip("0")


# WMO weather codes → (GNOME Weather's wording, icon: 0 clear, 2 few clouds,
# 4 overcast, 5 fog, 6 scattered showers, 7 showers, 8 snow, 9 storm; +1 at night
# for the first two)
def condition(code):
    if code == 0: return "Clear Sky", 0
    if code in (1, 2): return ("Mainly Clear" if code == 1 else "Partly Cloudy"), 2
    if code == 3: return "Overcast", 4
    if code in (45, 48): return "Fog", 5
    if 51 <= code <= 57: return "Drizzle", 6
    if 61 <= code <= 67: return "Rain", 7
    if 71 <= code <= 77: return "Snow", 8
    if 80 <= code <= 82: return "Rain Showers", 7
    if code in (85, 86): return "Snow Showers", 8
    if code >= 95: return "Thunderstorm", 9
    return "Unknown", 4


def fahrenheit():
    u = gs("org.gnome.GWeather4", "temperature-unit") or gs("org.gnome.GWeather", "temperature-unit") or "'default'"
    if "fahrenheit" in u: return True
    if "centigrade" in u: return False
    loc = os.environ.get("LC_MEASUREMENT") or os.environ.get("LC_ALL") or os.environ.get("LANG") or ""
    return any(r in loc for r in ("_US", "_LR", "_MM"))


WEATHER = "org.gnome.Weather.desktop"


def desktop_file(name):
    """The first .desktop file of that name in every XDG data folder (Flatpak's too)."""
    home = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    dirs = [home] + (os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":")
    dirs += [os.path.join(home, "flatpak/exports/share"), "/var/lib/flatpak/exports/share"]
    for d in dirs:
        p = os.path.join(d, "applications", name)
        if d and os.path.isfile(p):
            return p
    return None


def weather_exec(path, fallback="gapplication launch org.gnome.Weather"):
    """Its Exec line, without the field codes (%U…) and Flatpak's file
    forwarding marks (@@u … @@), which would swallow what is added after."""
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            main = False
            for line in f:
                line = line.strip()
                if line.startswith("["):
                    main = line == "[Desktop Entry]"
                elif main and line.startswith("Exec="):
                    ex = re.sub(r"\s*%[a-zA-Z]", "", line[5:])
                    ex = re.sub(r"\s*--file-forwarding\b", "", re.sub(r"\s*@@[a-z]?(?=\s|$)", "", ex))
                    return ex.strip()
    except OSError:
        pass
    return fallback


def weather():
    app = desktop_file(WEATHER)
    if app is None and DAY != TODAY:
        return
    if app is None:
        store = os.path.join(os.path.dirname(os.path.abspath(__file__)), "store.py")
        try:
            r = subprocess.run(["python3", store, "current"], capture_output=True, text=True, timeout=10)
            has = r.returncode == 0 and bool(json.loads(r.stdout or "{}").get("id"))
        except Exception:
            has = False
        print("wx.state=install")
        print("wx.store=%d" % (1 if has else 0))
        return
    print("wx.exec=" + weather_exec(app))
    loc = locations("org.gnome.shell.weather", "org.gnome.Weather", "org.gnome.Weather", "org/gnome/Weather", "locations")
    if not loc:
        if DAY == TODAY:
            print("wx.state=setup")
        return
    name, lat, lon = loc[0]
    f = fahrenheit()
    # (ten days, as GNOME Weather's forecast: a chosen day past them, or
    # before today, has no card)
    url = ("https://api.open-meteo.com/v1/forecast?latitude=%.4f&longitude=%.4f"
           "&current=temperature_2m,weather_code,is_day&daily=weather_code,temperature_2m_max,temperature_2m_min"
           "&forecast_days=10&timezone=auto%s" % (lat, lon, "&temperature_unit=fahrenheit" if f else ""))
    d = cached("weather10-%.2f-%.2f-%s.json" % (lat, lon, "f" if f else "c"), 900, lambda: fetch(url))
    if not d or "current" not in d:
        return
    if DAY != TODAY:
        try:
            i = d["daily"]["time"].index(DAY.isoformat())
        except (KeyError, ValueError):
            return
        text, icon = condition(int(d["daily"]["weather_code"][i]))
        print("wx=1")
        print("wx.state=data")
        print("wx.place=" + name)
        print("wx.temp=%d°" % round(d["daily"]["temperature_2m_max"][i]))
        print("wx.cond=" + text)
        print("wx.icon=%d" % icon)
        print("wx.range=H: %d°  L: %d°" % (round(d["daily"]["temperature_2m_max"][i]), round(d["daily"]["temperature_2m_min"][i])))
        return
    i = 0
    try:
        i = d["daily"]["time"].index(TODAY.isoformat())
    except (KeyError, ValueError):
        pass
    c = d["current"]
    text, icon = condition(int(c.get("weather_code", 3)))
    if icon in (0, 2) and not c.get("is_day", 1):
        icon += 1
    print("wx=1")
    print("wx.state=data")
    print("wx.place=" + name)
    print("wx.temp=%d°" % round(c["temperature_2m"]))
    print("wx.cond=" + text)
    print("wx.icon=%d" % icon)
    try:
        print("wx.range=H: %d°  L: %d°" % (round(d["daily"]["temperature_2m_max"][i]), round(d["daily"]["temperature_2m_min"][i])))
    except Exception:
        print("wx.range=")


def clocks():
    try:
        from zoneinfo import ZoneInfo
    except Exception:
        return
    now = datetime.datetime.now().astimezone()
    for name, lat, lon in locations("org.gnome.shell.world-clocks", "org.gnome.clocks", "org.gnome.clocks", "org/gnome/clocks", "world-clocks")[:4]:
        url = "https://api.open-meteo.com/v1/forecast?latitude=%.4f&longitude=%.4f&timezone=auto&forecast_days=1" % (lat, lon)
        d = cached("tz-%.2f-%.2f.json" % (lat, lon), 30 * 86400, lambda: {"timezone": fetch(url)["timezone"]})
        if not d:
            continue
        try:
            t = now.astimezone(ZoneInfo(d["timezone"]))
        except Exception:
            continue
        off = (t.utcoffset() - now.utcoffset()).total_seconds() / 3600
        o = "" if off == 0 else ("%+g h" % off)
        day = t.date() - now.date()
        if day.days > 0: o = (o + " · Tomorrow").lstrip(" ·")
        if day.days < 0: o = (o + " · Yesterday").lstrip(" ·")
        print("clock=%s|%s|%s" % (name.replace("|", " "), hm(t), o))


AHEAD = 7           # how many days after today have their events listed too
PATIENCE = 1        # seconds for the calendars to answer
ROWS = 8            # (the model's max in parts/datemenu/datemenu.plm)


def events():
    try:
        import gi
        gi.require_version("ECal", "2.0")
        gi.require_version("EDataServer", "1.2")
        # (libical 4, Arch's since 2026: ICalGLib 4.0, which Evolution Data
        # Server built against it uses; 3.0 elsewhere)
        for v in ("3.0", "4.0"):
            try:
                gi.require_version("ICalGLib", v)
                break
            except ValueError:
                continue
        from gi.repository import ECal, EDataServer, ICalGLib
    except Exception:
        return
    print("ev.ok=1")
    reg = EDataServer.SourceRegistry.new_sync(None)
    day0 = datetime.datetime.combine(DAY, datetime.time()).astimezone()
    # (midnight to midnight by the calendar, not 24 h each: summer time)
    last = DAY + datetime.timedelta(days=1 + (AHEAD if DAY == TODAY else 0))
    day1 = datetime.datetime.combine(last, datetime.time()).astimezone()
    found = []
    utc = ICalGLib.Timezone.get_utc_timezone()

    def when(v, client):
        """An ICal time here: a day's own date, or the moment in this time zone"""
        if v.is_date():
            return datetime.datetime(v.get_year(), v.get_month(), v.get_day())
        zone = v.get_timezone()
        if zone is None and v.get_tzid():
            try:
                zone = client.get_timezone_sync(v.get_tzid(), None)[1]
            except Exception:
                zone = None
        if zone is None and not v.is_utc():
            return datetime.datetime(v.get_year(), v.get_month(), v.get_day(), v.get_hour(), v.get_minute())
        return datetime.datetime.fromtimestamp(v.as_timet_with_zone(zone or utc))

    def one(comp, start, end, data, *_):
        """Each time an event happens in those days (a repeating one: each of
        them, with its own date, where the event itself has its first)"""
        client, source = data
        allday = start.is_date()
        t, e = when(start, client), when(end, client)
        # (an instance only touching the range: ended as it begins)
        if t.date() >= last or (e <= datetime.datetime.combine(DAY, datetime.time()) and e > t):
            return True
        # one begun before is on the first day listed
        date = max(t.date(), DAY)
        rid = comp.get_recurrenceid()
        rid = rid.as_ical_string() if rid and not rid.is_null_time() else None
        # (GNOME Calendar's id of it, --uuid: the calendar's source, the
        # event's uid, and for one instance of a repeating event its
        # recurrence id; gcal-event.c)
        uuid = ":".join(x for x in (source, comp.get_uid() or "", rid) if x)
        found.append(((date, 0 if allday or t.date() < date else 1), t, "All Day" if allday else hm(t), date.isoformat(),
                      (comp.get_summary() or "").replace("|", " ").replace("\n", " "), uuid.replace("|", "").replace("\n", "")))
        return True

    def ask(src):
        # (0: no wait for a remote calendar to say it is connected; what it has
        # cached answers at once, where waiting cost 5 s a menu)
        try:
            cl = ECal.Client.connect_sync(src, ECal.ClientSourceType.EVENTS, 0, None)
            # (a time without a zone is the local one; UTC unless said)
            local = ECal.util_get_system_timezone()
            if local:
                cl.set_default_timezone(local)
            cl.generate_instances_sync(int(day0.timestamp()), int(day1.timestamp()), None, one, (cl, src.get_uid()))
        except Exception:
            pass
    asked = []
    for src in reg.list_sources(EDataServer.SOURCE_EXTENSION_CALENDAR):
        ext = src.get_extension(EDataServer.SOURCE_EXTENSION_CALENDAR)
        if src.get_enabled() and (not hasattr(ext, "get_selected") or ext.get_selected()):
            asked.append(threading.Thread(target=ask, args=(src,), daemon=True))
    # all at once: one that cannot be reached (an account to sign in to again,
    # say) can keep its question waiting for good, and the others were lost
    # with it. They answer within a few hundredths of a second
    for t in asked:
        t.start()
    end = time.monotonic() + PATIENCE
    for t in asked:
        t.join(max(0, end - time.monotonic()))
    for _, _, at, date, title, uuid in sorted(list(found))[:ROWS]:
        print("event=%s|%s|%s|%s" % (at, date, title, uuid))
    # (GNOME Calendar, where an event is opened: its .desktop's Exec)
    app = desktop_file("org.gnome.Calendar.desktop")
    if app:
        print("ev.exec=" + weather_exec(app, "gnome-calendar"))


def told(part):
    try:
        part()
    except Exception:
        pass


# (a chosen day: its weather and events only; the clocks are the menu's own)
for part in ((weather, clocks, events) if DAY == TODAY else (weather, events)):
    told(part)
# (not waiting for a calendar that has not answered)
sys.stdout.flush()
os._exit(0)
