#!/usr/bin/env python3
"""Flamingo's VPN split tunneling: some apps around the VPN, or only some
apps through it. Settings › Network › a VPN's options › Split Tunneling.

  vpn-split.py daemon USER      the root helper (flamingo-vpn-split@USER.service)
  vpn-split.py plan USER        what it would do now, as text (no changes)
  vpn-split.py stop             take everything of its own away

Installed as root's own copy (/usr/local/libexec/flamingo/vpn-split.py, by
the installer): a root service never runs a file the user can write. It only
reads the user's choices, as data:
~USER/.config/flamingo/vpn-split.json

  {"connections": {"<VPN uuid>": {"mode": "exclude" | "include" | "off",
                                  "apps": ["firefox", "org.mozilla.firefox"]}}}

How (the way Mullvad's app does it): every app Flamingo (or GNOME, or
flatpak) starts runs in a systemd scope of its own,
app-<launcher>-<id>-<random>.scope in the user's app.slice. While the VPN
whose uuid is in the file is up, each scope of a listed app gets an
nftables rule that marks its packets (socket cgroupv2), and the marked
packets take a routing table of their own:
  exclude: the listed apps go out the way they would without the VPN (the
           physical default route), everything else through the VPN
  include: only the listed apps go through the VPN; the VPN must not be the
           default route (Settings sets the connection's never-default)
A masquerade on the way out gives them the right source address.

What it touches, and nothing else: the nftables table inet flamingo_split,
the ip rules with fwmark 0x464c, and routing table 18252. `stop` (and the
service stopping) takes all three away.
"""
import json
import os
import pwd
import re
import signal
import subprocess
import sys
import time

MARK = "0x464c"
TABLE = "18252"
PRIO = "99"
NFT_TABLE = "flamingo_split"
ID_RE = re.compile(r"^[A-Za-z0-9._+-]{1,128}$")
UUID_RE = re.compile(r"^[0-9a-fA-F-]{8,64}$")


def run(*args, data=None):
    p = subprocess.run(list(args), input=data, capture_output=True, text=True)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def log(*a):
    print("vpn-split:", *a, file=sys.stderr, flush=True)


# ---------------------------------------------------------------- the choices

def read_choices(home):
    try:
        with open(os.path.join(home, ".config", "flamingo", "vpn-split.json")) as f:
            raw = json.load(f)
    except (OSError, ValueError):
        return {}
    out = {}
    conns = raw.get("connections") if isinstance(raw, dict) else None
    if not isinstance(conns, dict):
        return {}
    for uuid, c in conns.items():
        if not (isinstance(uuid, str) and UUID_RE.match(uuid) and isinstance(c, dict)):
            continue
        mode = c.get("mode")
        apps = c.get("apps")
        if mode not in ("exclude", "include") or not isinstance(apps, list):
            continue
        ids = {stem(a) for a in apps if isinstance(a, str) and ID_RE.match(a)}
        ids.discard("")
        if ids:
            out[uuid.lower()] = (mode, ids)
    return out


def stem(app_id):
    return app_id[:-8] if app_id.endswith(".desktop") else app_id


# ---------------------------------------------------------------- the VPN

def active_vpn():
    """(uuid, its interface) of the VPN that is up, or None."""
    code, out = run("nmcli", "-t", "-f", "UUID,TYPE,DEVICE,STATE", "connection", "show", "--active")
    if code != 0:
        return None
    for line in out.splitlines():
        f = line.split(":")
        if len(f) < 4 or f[3] != "activated":
            continue
        uuid, kind, dev = f[0].lower(), f[1], f[2]
        if kind == "wireguard" and dev:
            return uuid, dev
        if kind == "vpn":
            # a plugin's (OpenVPN…): its own interface is a tun/tap one
            code, ifc = run("nmcli", "-g", "GENERAL.IP-IFACE", "connection", "show", "uuid", uuid)
            name = ifc.strip() if code == 0 else ""
            if name and os.path.isdir("/sys/class/net/" + name):
                return uuid, name
            for n in sorted(os.listdir("/sys/class/net")):
                if n.startswith(("tun", "tap")):
                    return uuid, n
    return None


def physical_default(family, vpn_dev):
    """The default route that does not go through the VPN: (via, dev) or None."""
    code, out = run("ip", "-j", "-" + family, "route", "show", "default", "table", "main")
    if code != 0:
        return None
    try:
        routes = json.loads(out or "[]")
    except ValueError:
        return None
    best = None
    for r in routes:
        dev = r.get("dev")
        if not dev or dev == vpn_dev or dev.startswith(("tun", "tap", "wg")):
            continue
        metric = r.get("metric", 0)
        if best is None or metric < best[2]:
            best = (r.get("gateway"), dev, metric)
    return best[:2] if best else None


# ---------------------------------------------------------------- the apps

def unescape(s):
    return re.sub(r"\\x([0-9a-fA-F]{2})", lambda m: chr(int(m.group(1), 16)), s)


def scope_app(name):
    """The app id in a scope's name (app-<launcher>-<id>-<random>.scope, or
    app-<id>-<random>.scope), or None. Split before unescaping: an id's own
    dashes are escaped (\\x2d)."""
    if not name.startswith("app-"):
        return None
    if name.endswith(".scope"):
        inner = name[4:-6]
    elif name.endswith(".service") and "@" in name:
        inner = name[4:name.index("@")] + "-x"
    else:
        return None
    parts = inner.split("-")
    if len(parts) >= 3:
        return unescape("-".join(parts[1:-1])), unescape(parts[0])
    if len(parts) == 2:
        return unescape(parts[0]), ""
    return None


def app_scopes(uid, ids):
    """The cgroup paths (from the root, as nftables wants them) of the
    scopes of the listed apps."""
    rel = f"user.slice/user-{uid}.slice/user@{uid}.service/app.slice"
    base = "/sys/fs/cgroup/" + rel
    out = []
    try:
        names = os.listdir(base)
    except OSError:
        return out
    for n in sorted(names):
        got = scope_app(n)
        if not got:
            continue
        app, launcher = got
        if {stem(app), app} & ids and os.path.isdir(os.path.join(base, n)):
            # (a name nftables could not quote is left out)
            if '"' in n or "\n" in n:
                continue
            out.append(rel + "/" + n)
    return out


# ---------------------------------------------------------------- applying

def nft_rules(mode, scopes, out_dev):
    lines = [f"table inet {NFT_TABLE} {{",
             "  chain out {",
             "    type route hook output priority mangle; policy accept;"]
    for path in scopes:
        level = path.count("/") + 1
        lines.append(f'    socket cgroupv2 level {level} "{path}" meta mark set {MARK} ct mark set {MARK}')
    lines += ["  }",
              "  chain pre {",
              "    type filter hook prerouting priority mangle; policy accept;",
              f"    ct mark {MARK} meta mark set {MARK}",
              "  }",
              "  chain post {",
              "    type nat hook postrouting priority srcnat; policy accept;",
              f'    meta mark {MARK} oifname "{out_dev}" masquerade',
              "  }",
              "}"]
    return "\n".join(lines) + "\n"


# rp_filter values changed while active, to put back: {path: old}
LOOSENED = {}


def teardown():
    run("nft", "delete", "table", "inet", NFT_TABLE)
    for p, old in list(LOOSENED.items()):
        try:
            with open(p, "w") as w:
                w.write(old)
        except OSError:
            pass
        LOOSENED.pop(p, None)
    for fam in ("4", "6"):
        for _ in range(4):
            if run("ip", "-" + fam, "rule", "del", "fwmark", MARK, "table", TABLE)[0] != 0:
                break
        run("ip", "-" + fam, "route", "flush", "table", TABLE)


def has_rule(fam):
    out = run("ip", "-" + fam, "rule", "show")[1]
    return any(f"fwmark {MARK}" in l and f"lookup {TABLE}" in l for l in out.splitlines())


def carries(dev, fam):
    """Whether the device has an address of that family to send from."""
    code, out = run("ip", "-j", "-" + fam, "addr", "show", "dev", dev, "scope", "global")
    try:
        return code == 0 and any(a.get("addr_info") for a in json.loads(out or "[]"))
    except ValueError:
        return False


def apply(plan):
    """Puts the plan in place over whatever was there. Nothing is taken away
    first: the new nftables table replaces the old one in one transaction
    and the routes are replaced, so the apps already marked never spend a
    moment unmarked (taken down and put up again, each change of the list
    let them out the wrong way for an instant)."""
    mode, scopes, vpn_dev, phys = plan
    r = phys.get("4") or phys.get("6")
    out_dev = r[1] if mode == "exclude" and r else vpn_dev
    head = f"add table inet {NFT_TABLE}\ndelete table inet {NFT_TABLE}\n"
    code, out = run("nft", "-f", "-", data=head + nft_rules(mode, scopes, out_dev))
    if code != 0:
        log("nft refused the rules:", out.strip())
        # one scope at a time, so one bad name does not take the rest
        good = []
        for s in scopes:
            if run("nft", "-c", "-f", "-", data=nft_rules(mode, [s], out_dev))[0] == 0:
                good.append(s)
        if run("nft", "-f", "-", data=head + nft_rules(mode, good, out_dev))[0] != 0:
            teardown()
            return False
    for fam in ("4", "6"):
        if mode == "exclude":
            r = phys.get(fam)
            route = ((["via", r[0]] if r[0] else []) + ["dev", r[1]]) if r else None
        else:
            route = ["dev", vpn_dev] if carries(vpn_dev, fam) else None
        if route:
            args = ["ip", "-" + fam, "route", "replace", "default"] + route + ["table", TABLE]
        else:
            # no way out of that family the chosen way (a VPN without IPv6,
            # no IPv6 outside it): the listed apps get none of it, and use
            # the other family, instead of going out the way they must not
            args = ["ip", "-" + fam, "route", "replace", "unreachable", "default", "table", TABLE]
        if run(*args)[0] == 0:
            if not has_rule(fam):
                run("ip", "-" + fam, "rule", "add", "fwmark", MARK, "table", TABLE, "priority", PRIO)
        else:
            while has_rule(fam) and run("ip", "-" + fam, "rule", "del", "fwmark", MARK, "table", TABLE)[0] == 0:
                pass
            run("ip", "-" + fam, "route", "flush", "table", TABLE)
    # loose reverse-path checks while it is on (the effective value is the
    # larger of `all` and the device's), or the replies to marked packets
    # are dropped; put back by teardown
    for dev in ("all", vpn_dev, out_dev):
        p = f"/proc/sys/net/ipv4/conf/{dev}/rp_filter"
        try:
            with open(p) as f:
                old = f.read().strip()
            if old == "1":
                with open(p, "w") as w:
                    w.write("2")
                LOOSENED.setdefault(p, old)
        except OSError:
            pass
    return True


def make_plan(uid, home):
    # (the choices first: a file read; nmcli only once there are some)
    choices = read_choices(home)
    if not choices:
        return None
    vpn = active_vpn()
    if not vpn:
        return None
    choice = choices.get(vpn[0])
    if not choice:
        return None
    mode, ids = choice
    phys = {fam: physical_default(fam, vpn[1]) for fam in ("4", "6")}
    if mode == "exclude" and not phys.get("4") and not phys.get("6"):
        return None
    return (mode, app_scopes(uid, ids), vpn[1], phys)


def user_of(name):
    pw = pwd.getpwnam(name)
    return pw.pw_uid, pw.pw_dir


def main(argv):
    if len(argv) == 2 and argv[1] == "stop":
        teardown()
        return 0
    if len(argv) == 3 and argv[1] == "plan":
        uid, home = user_of(argv[2])
        print(make_plan(uid, home) or "nothing: no VPN up with a choice")
        return 0
    if len(argv) == 3 and argv[1] == "daemon":
        if os.geteuid() != 0:
            log("the daemon runs as root (flamingo-vpn-split@USER.service)")
            return 1
        uid, home = user_of(argv[2])
        stopping = []
        signal.signal(signal.SIGTERM, lambda *_: stopping.append(1))
        signal.signal(signal.SIGINT, lambda *_: stopping.append(1))
        last = None
        teardown()
        while not stopping:
            try:
                plan = make_plan(uid, home)
                if plan != last:
                    if plan:
                        ok = apply(plan)
                        log(f"{plan[0]}: {len(plan[1])} app scope(s), VPN {plan[2]}" + ("" if ok else " (not applied)"))
                    else:
                        teardown()
                        if last:
                            log("off")
                    last = plan
            except Exception as e:  # keep going: the next round tries again
                log("error:", e)
            time.sleep(2)
        teardown()
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
