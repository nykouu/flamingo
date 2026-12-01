#!/usr/bin/env python3
"""Flamingo Settings › System › Region & Language (cc-region-page.c,
cc-language-chooser.c, cc-format-chooser.c, cc-format-preview.c).

  region.py state                 JSON: the account's language and formats, the login
                                  screen's (the system's: localectl), each as {id, name}
  region.py list                  JSON: the installed locales [{id, name, region}]
  region.py preview ID            JSON: what formats ID gives {dates, times, datetimes, numbers, measurement, paper}
  region.py set-language ID       the account: AccountsService's Language, and LANG / LANGUAGE in
                                  ~/.config/uwsm/env-pleamar (read at login)
  region.py set-formats ID        the account: org.gnome.system.locale region, and LC_TIME …
                                  LC_PAPER in env-pleamar (read at login)
  region.py set-system-language ID / set-system-formats ID   localectl (polkit asks)

GNOME names a locale "Language (Country)" from iso-codes; here from iso-codes
when installed, else from glibc's locale sources (LC_IDENTIFICATION).
"""
import glob
import json
import locale
import os
import re
import subprocess
import sys
from datetime import datetime

HOME = os.path.expanduser("~")
ENV = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.join(HOME, ".config"), "uwsm", "env-pleamar")
FORMAT_VARS = ["LC_NUMERIC", "LC_TIME", "LC_MONETARY", "LC_MEASUREMENT", "LC_PAPER"]
MARK = "# Flamingo: Settings › Region & Language (tools/region.py)"


def iso(name, key):
    for p in ("/usr/share/iso-codes/json/%s.json" % name,):
        try:
            data = json.load(open(p))
            return data
        except Exception:
            pass
    return None


_LANG = None
_COUNTRY = None


def names():
    global _LANG, _COUNTRY
    if _LANG is None:
        _LANG, _COUNTRY = {}, {}
        d = iso("iso_639-3", "639-3")
        if d:
            for e in d.get("639-3", []):
                if "alpha_2" in e:
                    _LANG[e["alpha_2"]] = e["name"]
                _LANG.setdefault(e["alpha_3"], e["name"])
        d = iso("iso_3166-1", "3166-1")
        if d:
            for e in d.get("3166-1", []):
                _COUNTRY[e["alpha_2"]] = e.get("common_name") or e["name"]
    return _LANG, _COUNTRY


def glibc_names(base):
    try:
        with open("/usr/share/i18n/locales/" + base, encoding="utf-8", errors="replace") as f:
            s = f.read()
        lang = re.search(r'^language\s+"([^"]*)"', s, re.M)
        terr = re.search(r'^territory\s+"([^"]*)"', s, re.M)
        return (lang.group(1) if lang else ""), (terr.group(1) if terr else "")
    except OSError:
        return "", ""


def display(lid):
    base = lid.split(".")[0].split("@")[0]
    lang, _, cc = base.partition("_")
    L, C = names()
    ln, cn = L.get(lang, ""), C.get(cc, "")
    if not ln or (cc and not cn):
        gl, gc = glibc_names(base)
        ln = ln or gl or lang
        cn = cn or gc or cc
    return ("%s (%s)" % (ln, cn) if cn else ln), (cn or ln)


def installed():
    try:
        out = subprocess.run(["locale", "-a"], capture_output=True, text=True, timeout=5).stdout.split()
    except Exception:
        out = []
    seen, ids = set(), []
    for l in out:
        if l in ("C", "POSIX") or l.startswith("C."):
            continue
        base = l.split(".")[0]
        if base in seen:
            continue
        seen.add(base)
        ids.append(base + ".UTF-8" if ".utf8" in l.lower() or "." not in l else l)
    return ids


def env_lines():
    try:
        return open(ENV).read().splitlines()
    except OSError:
        return []


def env_get(var):
    for l in env_lines():
        m = re.match(r"\s*export\s+%s=(\S+)" % var, l)
        if m:
            return m.group(1).strip("'\"")
    return ""


def env_set(pairs):
    lines = [l for l in env_lines() if not (MARK in l and any(re.match(r"\s*export\s+%s=" % k, l) for k in pairs))]
    for k, v in pairs.items():
        lines.append("export %s=%s  %s" % (k, v, MARK))
    os.makedirs(os.path.dirname(ENV), exist_ok=True)
    with open(ENV + ".tmp", "w") as f:
        f.write("\n".join(lines) + "\n")
    os.replace(ENV + ".tmp", ENV)


def gs(*a):
    try:
        return subprocess.run(["gsettings", *a], capture_output=True, text=True, timeout=3).stdout.strip()
    except Exception:
        return ""


def system():
    out = subprocess.run(["localectl", "status"], capture_output=True, text=True).stdout
    lang = re.search(r"LANG=(\S+)", out)
    time_ = re.search(r"LC_TIME=(\S+)", out)
    return (lang.group(1) if lang else "en_US.UTF-8"), (time_.group(1) if time_ else (lang.group(1) if lang else "en_US.UTF-8"))


def state():
    slang, sreg = system()
    def real(x):
        return x if x and not x.startswith(("C", "POSIX")) else ""
    lang = real(env_get("LANG")) or real(os.environ.get("LANG", "")) or slang
    reg = real(gs("get", "org.gnome.system.locale", "region").strip("'")) or real(env_get("LC_TIME")) or lang
    return {"language": {"id": lang, "name": display(lang)[0]}, "formats": {"id": reg, "name": display(reg)[1]},
            "login_language": {"id": slang, "name": display(slang)[0]}, "login_formats": {"id": sreg, "name": display(sreg)[1]}}


def preview(lid):
    """cc-format-preview.c: %x, %X, %c, "%'.2f" of 123456789.00, US Customary
    or Metric, the paper's display name (GTK's)."""
    env = dict(os.environ, LC_ALL=lid)
    code = ("import locale,datetime,json;locale.setlocale(locale.LC_ALL,'');n=datetime.datetime.now();"
            "print(json.dumps([n.strftime('%x'),n.strftime('%X'),n.strftime('%c'),locale.format_string('%.2f',123456789.00,grouping=True)]))")
    out = {"dates": "", "times": "", "datetimes": "", "numbers": "", "measurement": "Metric", "paper": "A4"}
    try:
        r = json.loads(subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env, timeout=5).stdout)
        out["dates"], out["times"], out["datetimes"], out["numbers"] = r
    except Exception:
        pass
    try:
        m = subprocess.run(["locale", "-k", "LC_MEASUREMENT"], capture_output=True, text=True, env=env).stdout
        out["measurement"] = "US Customary" if re.search(r"measurement=2", m) else "Metric"
        p = subprocess.run(["locale", "-k", "LC_PAPER"], capture_output=True, text=True, env=env).stdout
        h = re.search(r"height=(\d+)", p)
        w = re.search(r"width=(\d+)", p)
        sizes = {("279", "216"): "US Letter", ("297", "210"): "A4", ("356", "216"): "US Legal"}
        out["paper"] = sizes.get((h.group(1) if h else "", w.group(1) if w else ""), "A4")
    except Exception:
        pass
    return {k: v.strip() for k, v in out.items()}


def set_user_language(lid):
    uid = os.getuid()
    try:
        import gi
        gi.require_version("Gio", "2.0")
        from gi.repository import Gio, GLib
        bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
        path = bus.call_sync("org.freedesktop.Accounts", "/org/freedesktop/Accounts", "org.freedesktop.Accounts",
                             "FindUserById", GLib.Variant("(x)", (uid,)), GLib.VariantType("(o)"),
                             Gio.DBusCallFlags.NONE, 3000, None).unpack()[0]
        bus.call_sync("org.freedesktop.Accounts", path, "org.freedesktop.Accounts.User", "SetLanguage",
                      GLib.Variant("(s)", (lid,)), None, Gio.DBusCallFlags.ALLOW_INTERACTIVE_AUTHORIZATION, 30000, None)
    except Exception as e:
        print("accountsservice:", e, file=sys.stderr)
    env_set({"LANG": lid, "LANGUAGE": lid.split(".")[0] + ":" + lid.split("_")[0]})


def main(a):
    if not a:
        print(__doc__, file=sys.stderr)
        return 2
    if a[0] == "state":
        print(json.dumps(state()))
    elif a[0] == "list":
        rows = []
        for lid in installed():
            n, r = display(lid)
            rows.append({"id": lid, "name": n, "region": r})
        rows.sort(key=lambda x: x["name"].lower())
        print(json.dumps(rows))
    elif a[0] == "preview":
        print(json.dumps(preview(a[1])))
    elif a[0] == "set-language":
        set_user_language(a[1])
    elif a[0] == "set-formats":
        gs("set", "org.gnome.system.locale", "region", a[1])
        env_set({k: a[1] for k in FORMAT_VARS})
    elif a[0] == "set-system-language":
        subprocess.run(["localectl", "set-locale", "LANG=" + a[1]])
    elif a[0] == "set-system-formats":
        slang, _ = system()
        subprocess.run(["localectl", "set-locale", "LANG=" + slang] + ["%s=%s" % (k, a[1]) for k in FORMAT_VARS])
    else:
        print(__doc__, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
