#!/usr/bin/env python3
"""Flamingo: Settings › System › System Update's two weekly switches
(settings.conf update_check, update_auto), run by the shell
(logic/autoupdate.luau calls `tick` every hour).

  tick    if Install Updates Weekly is on and a week has passed since it
          last ran: `auto` in the background; else if Check for Updates
          Weekly is on and a week has passed since the last check: `check`
  check   counts what can be updated (the system's packages, Flatpak apps,
          Flamingo's git) and, if anything, says so in a notification whose
          button opens System Update
  auto    runs tools/system-update.sh unattended (no terminal; its output in
          $XDG_STATE_HOME/flamingo/auto-update.log) and says how it went.
          The system's packages need root: pkexec asks through the shell's
          password dialog. `flamingo update` gets no password here: what
          needs sudo in it is left for System Update.

The times of the last runs are kept in $XDG_STATE_HOME/flamingo/
auto-update.json; a run in progress in auto-update.pid.
"""
import json, os, shutil, subprocess, sys, time

HOME = os.path.expanduser("~")
HERE = os.path.dirname(os.path.realpath(__file__))
SRC = os.path.dirname(HERE)
STATE = os.path.join(os.environ.get("XDG_STATE_HOME") or os.path.join(HOME, ".local", "state"), "flamingo")
STAMP = os.path.join(STATE, "auto-update.json")
PID = os.path.join(STATE, "auto-update.pid")
LOG = os.path.join(STATE, "auto-update.log")
WEEK = 7 * 24 * 3600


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


def tick():
    c, st, now = conf(), stamps(), time.time()
    if busy():
        return
    if c.get("update_auto") == "1" and now - st.get("auto", 0) >= WEEK:
        st["auto"] = st["check"] = now
        save(st)
        detach("auto")
    elif c.get("update_check") == "1" and now - st.get("check", 0) >= WEEK:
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


def count():
    n = 0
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
    # Settings on System › System Update (settings.luau, systempanel.luau)
    told = subprocess.run([sys.executable, os.path.join(HERE, "say-settings.py"), "fact st.page 9", "emit sy.open_update"],
                          capture_output=True, timeout=10).returncode == 0
    if not told:
        env = dict(os.environ, FLAMINGO_SETTINGS_PANEL="9", FLAMINGO_SETTINGS_SUB="update")
        subprocess.Popen(["pleamar", "--scene", os.path.join(HOME, ".config/pleamar/wm/settings.plm"), "--no-hud",
                          "--answer-as", "flamingo-settings"], env=env, start_new_session=True,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def notify(title, body, button=None):
    if not shutil.which("notify-send"):
        return
    cmd = ["notify-send", "--app-name=System Update", "--icon=software-update-available-symbolic", title, body]
    if button:
        cmd[1:1] = ["--wait", "--action=open=" + button]
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=24 * 3600).stdout.strip()
    except Exception:
        return
    if out == "open":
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


def auto():
    mark()
    with open(LOG, "w") as log:
        code = subprocess.run(["bash", os.path.join(HERE, "system-update.sh")], stdin=subprocess.DEVNULL,
                              stdout=log, stderr=subprocess.STDOUT, env=dict(os.environ, FLAMINGO_UPDATE_AUTO="1", GIT_TERMINAL_PROMPT="0", GIT_ASKPASS="true", SSH_ASKPASS="true")).returncode
    if code == 0:
        notify("Software Updated", "The system’s packages, Flatpak apps and Flamingo are up to date")
    else:
        notify("Some Updates Did Not Finish", "Open System Update to try again", "Open System Update")


def main(a):
    cmd = a[0] if a else "tick"
    try:
        {"tick": tick, "check": check, "auto": auto}[cmd]()
    finally:
        if cmd != "tick":
            try:
                os.remove(PID)
            except OSError:
                pass


if __name__ == "__main__":
    main(sys.argv[1:])
