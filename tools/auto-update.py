#!/usr/bin/env python3
"""Flamingo: Settings › System › System Update's two daily switches
(settings.conf update_check, update_auto), run by the shell
(logic/autoupdate.luau calls `tick` every hour).

  tick    if Install Updates Daily is on and a day has passed since it
          last ran: `auto` in the background; else if Check for Updates
          Daily is on and a day has passed since the last check: `check`
  check   counts what can be updated (the system's packages, Flatpak apps,
          Flamingo's git, Flamingo Files and Store) and, if anything, says so in a notification whose
          button opens System Update
  kwinfx  Flamingo Plasma: KWin refuses an effect built for another KWin,
          so after an upgrade of KWin Flamingo Glass (blur, rounded corners)
          stop loading and Firefox and Zen turn see-through. Says so once
          per KWin version, with a button that opens System Update, whose
          `flamingo update` builds them again (`tick` runs it first, whatever
          the two switches)
  kwintested  Flamingo Plasma: a KWin this Flamingo has not been checked
          with (kwin.tested, tools/kwin-tested.sh) is installed: says so once
          per KWin version (`tick` runs it first, whatever the two switches;
          pacman's hook warned before it was installed)
  auto    runs tools/system-update.sh unattended (no terminal; its output in
          $XDG_STATE_HOME/flamingo/auto-update.log) and says how it went.
          The system's packages need root: pkexec asks through the shell's
          password dialog. `flamingo update` gets no password here: what
          needs sudo in it is left for System Update.

The times of the last runs are kept in $XDG_STATE_HOME/flamingo/
auto-update.json; a run in progress in auto-update.pid.
"""
import glob, json, os, re, shutil, subprocess, sys, time

HOME = os.path.expanduser("~")
HERE = os.path.dirname(os.path.realpath(__file__))
SRC = os.path.dirname(HERE)
STATE = os.path.join(os.environ.get("XDG_STATE_HOME") or os.path.join(HOME, ".local", "state"), "flamingo")
STAMP = os.path.join(STATE, "auto-update.json")
PID = os.path.join(STATE, "auto-update.pid")
LOG = os.path.join(STATE, "auto-update.log")
# (a little under a day: looked at every hour, it stays at the same time of
# day instead of an hour later each time)
DAY = 23.5 * 3600


def conf():
    try:
        out = subprocess.run([sys.executable, os.path.join(HERE, "flamingo-conf.py"), "get-all"],
                             capture_output=True, text=True, timeout=10).stdout
    except Exception:
        return {}
    return dict(l.split("=", 1) for l in out.splitlines() if "=" in l)


def stamps():
    try:
        with open(STAMP) as f:
            return json.load(f)
    except Exception:
        return {}


def save(st):
    os.makedirs(STATE, exist_ok=True)
    tmp = STAMP + ".tmp"
    with open(tmp, "w") as f:
        json.dump(st, f)
    os.replace(tmp, STAMP)


def busy():
    try:
        os.kill(int(open(PID).read().strip()), 0)
        return True
    except Exception:
        return False


def detach(cmd):
    os.makedirs(STATE, exist_ok=True)
    subprocess.Popen([sys.executable, os.path.realpath(__file__), cmd], start_new_session=True,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


# KWin's effects Flamingo builds (installer/kwinfx.go kwinFxs)
KWIN_FX = ("flamingo_glass", "flamingo_transition", "flamingo_scroll")
KWIN_FX_DIRS = ("/usr/lib*/qt6/plugins/kwin/effects/plugins/", "/usr/lib/*/qt6/plugins/kwin/effects/plugins/")
EFFECT_IID = re.compile(rb"org\.kde\.kwin\.EffectPluginFactory([0-9]+(?:\.[0-9]+)+)")


def kwin_version():
    try:
        out = subprocess.run(["kwin_wayland", "--version"], capture_output=True, text=True, timeout=10).stdout
    except Exception:
        return ""
    m = re.search(r"\b([0-9]+(?:\.[0-9]+)+)", out)
    return m.group(1) if m else ""


def built_for(path):
    # (KWin's plugin interface id carries the version it was built for,
    # installer/kwinfx.go parseEffectIID)
    try:
        with open(path, "rb") as f:
            m = EFFECT_IID.search(f.read())
    except OSError:
        return ""
    return m.group(1).decode() if m else ""


def kwinfx_stale():
    """The KWin installed when an effect Flamingo built was built for another,
    else ""."""
    if not shutil.which("kwin_wayland"):
        return ""
    v = kwin_version()
    if not v:
        return ""
    for fx in KWIN_FX:
        for d in KWIN_FX_DIRS:
            for path in glob.glob(d + fx + ".so"):
                b = built_for(path)
                if b and b != v:
                    return v
    return ""


def kwin_untested():
    """The KWin installed when it is not one kwin.tested names, else ""."""
    if not shutil.which("kwin_wayland"):
        return ""
    v = kwin_version()
    if not v:
        return ""
    try:
        code = subprocess.run(["sh", os.path.join(HERE, "kwin-tested.sh"), "check", v], timeout=10).returncode
    except Exception:
        return ""
    return v if code == 1 else ""


def tick():
    c, st, now = conf(), stamps(), time.time()
    if busy():
        return
    v = kwinfx_stale()
    if v and st.get("kwinfx") != v:
        st["kwinfx"] = v
        save(st)
        detach("kwinfx")
        return
    v = kwin_untested()
    if v and st.get("kwintested") != v:
        st["kwintested"] = v
        save(st)
        detach("kwintested")
        return
    if c.get("update_auto") == "1" and now - st.get("auto", 0) >= DAY:
        st["auto"] = st["check"] = now
        save(st)
        detach("auto")
    elif c.get("update_check") == "1" and now - st.get("check", 0) >= DAY:
        st["check"] = now
        save(st)
        detach("check")


def lines(cmd, ok=(0,), timeout=600):
    try:
        # (git never asks for a password here: a checkout that needs one is skipped)
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, stdin=subprocess.DEVNULL,
                           env=dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_ASKPASS="true", SSH_ASKPASS="true"))
    except Exception:
        return []
    if p.returncode not in ok:
        return []
    return [l for l in p.stdout.splitlines() if l.strip()]


# Flamingo's apps, which `flamingo update` brings to their GitHub releases
# (installer/apps.go): the package, the app id, the repository
APPS = (("flamingo-files", "io.github.nykouu.FlamingoFiles", "nykouu/flamingo-files"),
        ("flamingo-store", "org.flamingo.Store", "nykouu/flamingo-store"))


def app_version(pkg, aid):
    """The version installed, as a package or the user's Flatpak; "" for neither."""
    def out(*cmd):
        return (lines(list(cmd)) or [""])[0].strip() if shutil.which(cmd[0]) else ""
    v = out("pacman", "-Q", pkg).rpartition(" ")[2]
    if not v:
        s, _, d = out("dpkg-query", "-W", "-f", "${db:Status-Status} ${Version}", pkg).partition(" ")
        v = d if s == "installed" else ""
    if not v and shutil.which("rpm"):
        v = out("rpm", "-q", "--qf", "%{VERSION}", pkg)
    if not v and shutil.which("flatpak"):
        for l in lines(["env", "LC_ALL=C", "flatpak", "info", "--user", aid]):
            if l.strip().startswith("Version:"):
                v = l.split(":", 1)[1].strip()
    return v.rpartition(":")[2].partition("-")[0].lstrip("v")


def app_updates():
    import urllib.request
    nums = lambda v: [int(x) for x in re.findall(r"[0-9]+", v)]
    n = 0
    for pkg, aid, repo in APPS:
        v = app_version(pkg, aid)
        if not v:
            continue
        try:
            q = urllib.request.Request("https://api.github.com/repos/" + repo + "/releases/latest",
                                       headers={"User-Agent": "flamingo", "Accept": "application/vnd.github+json"})
            with urllib.request.urlopen(q, timeout=15) as r:
                tag = json.load(r).get("tag_name") or ""
        except Exception:
            continue
        if nums(tag) > nums(v):
            n += 1
    return n


def count():
    n = app_updates()
    if shutil.which("pacman"):
        # checkupdates (pacman-contrib) refreshes a copy of the databases;
        # without it, what the last `pacman -Sy` knew
        n += len(lines(["checkupdates"], (0, 2)) if shutil.which("checkupdates") else lines(["pacman", "-Qu"], (0, 1)))
    elif shutil.which("dnf"):
        n += len([l for l in lines(["dnf", "-q", "check-update"], (0, 100)) if not l.startswith(("Obsoleting", " "))])
    elif shutil.which("zypper"):
        n += len([l for l in lines(["zypper", "-q", "--non-interactive", "list-updates"]) if l.startswith("v ")])
    elif shutil.which("apt"):
        n += len([l for l in lines(["apt", "list", "--upgradable"]) if "/" in l])
    if shutil.which("flatpak"):
        n += len(lines(["flatpak", "remote-ls", "--updates", "--columns=application"]))
    if os.path.isdir(os.path.join(SRC, ".git")):
        lines(["git", "-C", SRC, "fetch", "-q"], timeout=120)
        got = lines(["git", "-C", SRC, "rev-list", "--count", "HEAD..@{u}"])
        if got and got[0].isdigit() and int(got[0]) > 0:
            n += 1
    return n


def open_page():
    # Settings on System › System Update, raised if it is open (on Plasma
    # too: tools/open-settings.py, as the app menu's Update Flamingo)
    subprocess.Popen([sys.executable, os.path.join(HERE, "open-settings.py"), "update"], start_new_session=True,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def notify(title, body, button=None):
    if not shutil.which("notify-send"):
        return
    cmd = ["notify-send", "--app-name=System Update", "--icon=software-update-available-symbolic", title, body]
    # (the notification itself pressed, its default action, opens System
    # Update too, as its button does)
    if button:
        cmd[1:1] = ["--wait", "--action=default=" + button, "--action=open=" + button]
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=24 * 3600).stdout.strip()
    except Exception:
        return
    if out in ("open", "default"):
        open_page()


def mark():
    os.makedirs(STATE, exist_ok=True)
    with open(PID, "w") as f:
        f.write(str(os.getpid()))


def check():
    mark()
    n = count()
    if n > 0:
        # GNOME Software's: "Software Updates Available"
        notify("Software Updates Available", ("1 update is" if n == 1 else "%d updates are" % n) + " ready to install",
               "Open System Update")


def kwinfx():
    mark()
    v = kwinfx_stale()
    if v:
        notify("Window Effects Need Updating",
               "KWin was updated to " + v + ": the blur and rounded corners stay off until System Update builds them again",
               "Open System Update")


def kwintested():
    mark()
    v = kwin_untested()
    if v:
        notify("KWin " + v + " Not Yet Tested",
               "Flamingo has not been checked with this KWin: the overview, window management or lock screen may misbehave until a Flamingo update supports it",
               "Open System Update")


def auto():
    mark()
    with open(LOG, "w") as log:
        code = subprocess.run(["bash", os.path.join(HERE, "system-update.sh")], stdin=subprocess.DEVNULL,
                              stdout=log, stderr=subprocess.STDOUT, env=dict(os.environ, FLAMINGO_UPDATE_AUTO="1", GIT_TERMINAL_PROMPT="0", GIT_ASKPASS="true", SSH_ASKPASS="true")).returncode
    held = ""
    try:
        with open(LOG) as f:
            for line in f:
                if line.startswith("kwin-held:"):
                    held = line.strip().split(":", 1)[1]
    except OSError:
        pass
    if held and code == 0:
        notify("System Packages Not Updated",
               "They bring KWin " + held + ", which Flamingo has not been checked with yet: they wait for a Flamingo update, or System Update installs them anyway",
               "Open System Update")
    elif code == 0:
        notify("Software Updated", "The system’s packages, Flatpak apps and Flamingo are up to date")
    else:
        notify("Some Updates Did Not Finish", "Open System Update to try again", "Open System Update")


def main(a):
    cmd = a[0] if a else "tick"
    try:
        {"tick": tick, "check": check, "kwinfx": kwinfx, "kwintested": kwintested, "auto": auto}[cmd]()
    finally:
        if cmd != "tick":
            try:
                os.remove(PID)
            except OSError:
                pass


if __name__ == "__main__":
    main(sys.argv[1:])
