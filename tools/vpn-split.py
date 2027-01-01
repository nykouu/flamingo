#!/usr/bin/env python3
"""Flamingo's VPN helper: split tunneling (some apps around the VPN, or only
some apps through it) and the kill switch (nothing around a VPN that went
down by itself). Settings › Network › a VPN's options.

  vpn-split.py daemon USER      the root helper (flamingo-vpn-split@USER.service)
  vpn-split.py plan USER        what it would do now, as text (no changes)
  vpn-split.py stop             take everything of its own away

Installed as root's own copy (/usr/local/libexec/flamingo/vpn-split.py, by
the installer): a root service never runs a file the user can write. It only
reads the user's choices, as data:
~USER/.config/flamingo/vpn-split.json

  {"connections": {"<VPN uuid>": {"mode": "exclude" | "include" | "off",
                                  "apps": ["firefox", "org.mozilla.firefox"],
                                  "kill": true}}}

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

The kill switch: while a VPN that has it is up, an nftables table of its own
(inet flamingo_kill) lets out only what goes through the VPN, the tunnel's
own packets to its servers, and what stays on the local network. It is there
before the VPN goes down, so there is no moment without it. When the VPN goes
down because the user turned it off (NetworkManager says why), or the kill
switch is turned off, or its connection is deleted, the table goes too. When
it goes down any other way the table stays, the helper brings the VPN up
again (a few times, and again once the network changes), and
/run/flamingo-vpn/USER.json says so to Settings. Names are asked for
(DNS) through the VPN only, when it has servers of its own; while it is down,
only for as long as it takes to look up a VPN server that is a name.
"Exclude Apps" keep their way out; with "Only These Apps" only those are held.
A VPN that only reaches its own network (no default route: a home server's)
has nothing to hold: the kill switch stays off for it, and Settings is told.
"""
import json
import os
import pwd
import re
import signal
import socket
import subprocess
import sys
import threading
import time

MARK = "0x464c"
TABLE = "18252"
PRIO = "99"
NFT_TABLE = "flamingo_split"
KILL_TABLE = "flamingo_kill"
RUN = "/run/flamingo-vpn"
ID_RE = re.compile(r"^[A-Za-z0-9._+-]{1,128}$")
UUID_RE = re.compile(r"^[0-9a-fA-F-]{8,64}$")


def run(*args, data=None):
    p = subprocess.run(list(args), input=data, capture_output=True, text=True)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def log(*a):
    print("vpn-split:", *a, file=sys.stderr, flush=True)


# ---------------------------------------------------------------- the choices

def connections(home):
    try:
        with open(os.path.join(home, ".config", "flamingo", "vpn-split.json")) as f:
            raw = json.load(f)
    except (OSError, ValueError):
        return {}
    conns = raw.get("connections") if isinstance(raw, dict) else None
    return conns if isinstance(conns, dict) else {}


def read_kills(home):
    """The VPNs with the kill switch on."""
    return {u.lower() for u, c in connections(home).items()
            if isinstance(u, str) and UUID_RE.match(u) and isinstance(c, dict) and c.get("kill") is True}


def read_choices(home):
    out = {}
    for uuid, c in connections(home).items():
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


# ---------------------------------------------------------------- the kill switch

LAN4 = "10.0.0.0/8, 172.16.0.0/12, 192.168.0.0/16, 169.254.0.0/16, 224.0.0.0/4, 255.255.255.255"
LAN6 = "fe80::/10, fc00::/7, ff00::/8"
# NetworkManager's reasons for a connection going down that are the user's
# doing (NMActiveConnectionStateReason): disconnected, the connection deleted.
# (Not the device's own reasons: those say "user requested" of a device that
# goes with networking turned off, too)
MEANT = {2, 10}
TRIES = (2, 10, 30, 60, 120)        # seconds between attempts to bring it up again

SAYS = {
    "de": ("{} wurde getrennt", "Der Internetzugriff ist blockiert, bis es wieder verbunden ist. Der Notausschalter lässt sich in Einstellungen › Netzwerk ausschalten."),
    "es": ("{} se desconectó", "El acceso a Internet está bloqueado hasta que se vuelva a conectar. El interruptor de corte se desactiva en Configuración › Red."),
    "fr": ("{} s’est déconnecté", "L’accès à Internet est bloqué jusqu’à sa reconnexion. L’arrêt d’urgence se désactive dans Paramètres › Réseau."),
    "pt": ("{} foi desconectada", "O acesso à Internet está bloqueado até ela se reconectar. O bloqueio de emergência é desativado em Configurações › Rede."),
    "": ("{} disconnected", "Internet access is blocked until it reconnects. Kill Switch can be turned off in Settings › Network."),
}


class Reasons:
    """Why NetworkManager's connections went down, as it says so on the bus:
    {object path: meant by the user}. wake is set at each change."""

    def __init__(self):
        self.meant, self.wake = {}, threading.Event()
        try:
            import gi
            gi.require_version("Gio", "2.0")
            from gi.repository import Gio, GLib
            # (kept: let go of, the connection closes and nothing is heard)
            self.bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
            self.bus.set_exit_on_close(False)
            self.bus.signal_subscribe("org.freedesktop.NetworkManager", "org.freedesktop.NetworkManager.Connection.Active",
                                      "StateChanged", None, None, Gio.DBusSignalFlags.NONE, self.heard)
            threading.Thread(target=GLib.MainLoop().run, daemon=True).start()
        except Exception as e:
            log("cannot listen to NetworkManager (the kill switch holds however a VPN goes down):", e)

    def heard(self, _bus, _sender, path, _iface, _signal, args, *_):
        if args.unpack()[-1] in MEANT:
            self.meant[path] = True
        self.wake.set()


def vpns():
    """Every VPN that is up or on its way: {uuid: (device, state)}; None when
    NetworkManager does not answer."""
    code, out = run("nmcli", "-t", "-f", "UUID,TYPE,DEVICE,STATE", "connection", "show", "--active")
    if code != 0:
        return None
    got = {}
    for line in out.splitlines():
        f = line.split(":")
        if len(f) >= 4 and f[1] in ("wireguard", "vpn"):
            got[f[0].lower()] = (f[2], f[3])
    return got


def tunnel_device(uuid, dev, kind_wg):
    if kind_wg:
        return dev
    name = run("nmcli", "-g", "GENERAL.IP-IFACE", "connection", "show", "uuid", uuid)[1].strip()
    if name and name != dev and os.path.isdir("/sys/class/net/" + name):
        return name
    return next((n for n in sorted(os.listdir("/sys/class/net")) if n.startswith(("tun", "tap"))), None)


def carries_all(dev):
    """The computer's own way out is that device."""
    for fam, to in (("4", "198.51.100.1"), ("6", "2001:db8::1")):
        code, out = run("ip", "-j", "-" + fam, "route", "get", to)
        try:
            if code == 0 and json.loads(out)[0].get("dev") == dev:
                return True
        except (ValueError, LookupError, AttributeError):
            pass
    return False


def host_of(end):
    """The host in HOST, HOST:PORT, [IPv6]:PORT or HOST:PORT:PROTO."""
    end = end.strip().strip('"')
    if end.startswith("["):
        return end[1:].split("]")[0]
    return end if end.count(":") > 2 else end.split(":")[0]


def servers(uuid, dev, kind_wg):
    """What the tunnel itself talks to, as it is set up: hosts (addresses or
    names)."""
    hosts = set()
    if kind_wg:
        # NetworkManager's own files (root's): [wireguard-peer.KEY] endpoint=
        for d in ("/etc/NetworkManager/system-connections", "/run/NetworkManager/system-connections",
                  "/usr/lib/NetworkManager/system-connections"):
            try:
                names = os.listdir(d)
            except OSError:
                continue
            for n in names:
                try:
                    with open(os.path.join(d, n), encoding="utf-8", errors="replace") as f:
                        text = f.read()
                except OSError:
                    continue
                if re.search(r"(?mi)^uuid=%s\s*$" % re.escape(uuid), text):
                    hosts |= {host_of(e) for e in re.findall(r"(?m)^endpoint=(.+)$", text)}
        # and where its packets go now (a peer can move)
        for line in run("wg", "show", dev, "endpoints")[1].splitlines() if dev and has("wg") else ():
            end = line.split("\t")[-1].strip()
            if end and end != "(none)":
                hosts.add(host_of(end))
    else:
        data = run("nmcli", "-g", "vpn.data", "connection", "show", "uuid", uuid)[1].replace("\\:", ":")
        for m in re.finditer(r"(?i)(?:^|,)\s*(remote|gateway|address|server|IPSec gateway)\s*=\s*([^=]*?)(?=,\s*[\w .-]+\s*=|$)", data.strip()):
            hosts |= {host_of(e) for e in re.split(r"[,\s]+", m.group(2).replace("\\", "")) if e.strip()}
    return {h for h in hosts if re.match(r"^[0-9A-Za-z.:_%-]{1,253}$", h)}


def has(program):
    return any(os.access(os.path.join(d, program), os.X_OK) for d in os.environ.get("PATH", "/usr/bin:/usr/sbin").split(":"))


def is_address(h):
    for fam in (socket.AF_INET, socket.AF_INET6):
        try:
            socket.inet_pton(fam, h.split("%")[0])
            return True
        except (OSError, ValueError):
            pass
    return False


def addresses(hosts):
    """The addresses of those hosts, the names looked up."""
    got = set()
    for h in hosts:
        if is_address(h):
            got.add(h.split("%")[0])
            continue
        try:
            got |= {i[4][0].split("%")[0] for i in socket.getaddrinfo(h, None, type=socket.SOCK_DGRAM)}
        except (OSError, UnicodeError):
            pass
    return got


def kill_rules(dev, ends, own_dns, names, mode, scopes):
    """The table. ends: the VPN's servers; own_dns: names are the VPN's to
    look up; names: looking one up outside is let through for now; mode,
    scopes: split tunneling's."""
    v4 = sorted(e for e in ends if ":" not in e)
    v6 = sorted(e for e in ends if ":" in e)
    lines = [f"table inet {KILL_TABLE} {{", "  chain check {", '    oifname "lo" accept']
    if dev:
        lines.append(f'    oifname "{dev}" accept')
    if v4:
        lines.append("    ip daddr { %s } accept" % ", ".join(v4))
    if v6:
        lines.append("    ip6 daddr { %s } accept" % ", ".join(v6))
    sock = [f'    socket cgroupv2 level {s.count("/") + 1} "{s}"' for s in scopes]
    # (an address from the router, and who is on the link: the network itself)
    lines += ["    udp sport 68 udp dport 67 accept", "    udp sport 546 udp dport 547 accept",
              "    icmpv6 type { nd-router-solicit, nd-router-advert, nd-neighbor-solicit, nd-neighbor-advert } accept"]
    held = ["reject with icmpx type admin-prohibited"]
    if mode == "include":
        # only those apps are the VPN's: the rest is not held
        lines += ["    ip daddr { %s } accept" % LAN4, "    ip6 daddr { %s } accept" % LAN6]
        lines += [s + " " + held[0] for s in sock]
        lines += ["    accept", "  }"]
    else:
        if mode == "exclude":
            lines += [f"    meta mark {MARK} accept"] + [s + " accept" for s in sock]
        if names:
            lines.append("    meta l4proto { tcp, udp } th dport 53 accept")
        elif own_dns or not dev:
            # (the router answers them from outside)
            lines.append("    meta l4proto { tcp, udp } th dport { 53, 853 } " + held[0])
        lines += ["    ip daddr { %s } accept" % LAN4, "    ip6 daddr { %s } accept" % LAN6, "    " + held[0], "  }"]
    lines += ["  chain out {", "    type filter hook output priority filter + 5; policy accept;", "    jump check", "  }"]
    if mode != "include":
        # containers and virtual machines
        lines += ["  chain forward {", "    type filter hook forward priority filter + 5; policy accept;", "    jump check", "  }"]
    return "\n".join(lines + ["}"]) + "\n"


class KillSwitch:
    def __init__(self, user, uid, home):
        self.user, self.uid, self.home = user, uid, home
        self.why = Reasons()
        self.armed = None       # {"uuid", "name", "wg", "dev", "ends", "path", "own_dns"}
        self.blocked = False
        self.rules = None       # the table that is there
        self.partial = None     # a VPN that is up, with nothing to hold
        self.checked = 0        # when the armed one was last looked at
        self.gone = 0           # rounds it has been down, unexplained
        self.tries, self.next_try, self.net = 0, 0, None
        # (the helper died while it held: as it was)
        try:
            with open(self.state_file()) as f:
                old = json.load(f)
            if old.get("uuid") in read_kills(home):
                old["ends"] = set(old.get("ends") or [])
                self.armed, self.blocked = old, bool(old.get("blocked"))
        except (OSError, ValueError, AttributeError):
            self.drop_table()

    def state_file(self):
        return os.path.join(RUN, self.user + ".json")

    def drop_table(self):
        run("nft", "delete", "table", "inet", KILL_TABLE)
        self.rules = None

    def release(self, why):
        log("kill switch: off:", why)
        self.armed, self.blocked = None, False
        self.drop_table()
        self.say()

    def say(self):
        """What Settings reads."""
        try:
            if not self.armed and not self.partial:
                os.remove(self.state_file())
                return
            os.makedirs(RUN, mode=0o755, exist_ok=True)
            tmp = self.state_file() + ".tmp"
            with open(tmp, "w") as f:
                json.dump(dict(self.armed, ends=sorted(self.armed["ends"]), blocked=self.blocked) if self.armed
                          else {"partial": self.partial}, f)
            os.chmod(tmp, 0o644)
            os.replace(tmp, self.state_file())
        except OSError:
            pass

    def put(self, names=False):
        a = self.armed
        mode, ids = read_choices(self.home).get(a["uuid"], (None, set()))
        scopes = app_scopes(self.uid, ids) if ids else []
        dev = None if self.blocked else a["dev"]
        text = kill_rules(dev, a["ends"], a["own_dns"], names, mode, scopes)
        if text == self.rules:
            return True
        head = f"add table inet {KILL_TABLE}\ndelete table inet {KILL_TABLE}\n"
        code, out = run("nft", "-f", "-", data=head + text)
        if code != 0 and scopes:
            # (an app that closed just then: the others without it)
            good = [s for s in scopes if run("nft", "-c", "-f", "-", data=kill_rules(dev, a["ends"], a["own_dns"], names, mode, [s]))[0] == 0]
            code, out = run("nft", "-f", "-", data=head + kill_rules(dev, a["ends"], a["own_dns"], names, mode, good))
        if code != 0:
            log("kill switch: nft refused the rules:", out.strip())
            return False
        self.rules = text
        return True

    def arm(self, uuid, dev):
        now = time.monotonic()
        if self.armed and not self.blocked and self.armed["uuid"] == uuid and now - self.checked < 30 \
                and os.path.isdir("/sys/class/net/" + self.armed["dev"]):
            return
        self.checked = now
        name, kind = (run("nmcli", "-g", "connection.id,connection.type", "connection", "show", "uuid", uuid)[1].split("\n") + ["", ""])[:2]
        wg = kind.strip() == "wireguard"
        tun = tunnel_device(uuid, dev, wg)
        if not tun:
            return
        old = self.armed if self.armed and self.armed["uuid"] == uuid else None
        if not old and read_choices(self.home).get(uuid, ("",))[0] != "include" and not carries_all(tun):
            if self.partial != uuid:
                self.partial = uuid
                self.say()
            return
        self.partial = None
        hosts = servers(uuid, tun, wg)
        # (the names are looked up before anything is held)
        ends = addresses(hosts if not old or self.blocked else {h for h in hosts if is_address(h)}) | (old["ends"] if old else set())
        path = run("nmcli", "-g", "GENERAL.DBUS-PATH", "connection", "show", "uuid", uuid)[1].strip()
        dns = run("nmcli", "-g", "IP4.DNS,IP6.DNS", "connection", "show", "uuid", uuid)[1].strip()
        new = {"uuid": uuid, "name": name.replace("\\:", ":"), "wg": wg, "dev": tun, "ends": ends, "path": path, "own_dns": bool(dns)}
        changed = new != old or self.blocked
        was = self.blocked
        self.armed, self.blocked, self.gone, self.tries = new, False, 0, 0
        if changed:
            self.why.meant.pop(path, None)
            if self.put():
                log("kill switch: " + ("back" if was else "on") + f": {tun}, {len(ends)} server address(es)")
            self.say()

    def notify(self):
        try:
            with open("/etc/locale.conf") as f:
                lang = re.search(r"(?m)^LANG=\"?([a-z]{2})", f.read())
            title, body = SAYS.get(lang.group(1) if lang else "", SAYS[""])
        except OSError:
            title, body = SAYS[""]
        try:
            subprocess.Popen(["notify-send", "-a", "Flamingo", "-i", "network-vpn-symbolic", "-u", "critical", title.format(self.armed["name"]), body],
                             user=self.uid, group=pwd.getpwuid(self.uid).pw_gid, extra_groups=[], cwd="/",
                             env={"PATH": "/usr/bin:/bin", "HOME": self.home, "XDG_RUNTIME_DIR": f"/run/user/{self.uid}",
                                  "DBUS_SESSION_BUS_ADDRESS": f"unix:path=/run/user/{self.uid}/bus"},
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        except (OSError, ValueError, KeyError, subprocess.SubprocessError) as e:
            log("kill switch: could not notify:", e)

    def reconnect(self):
        """Bring it up again, now and then; from the first again once the
        computer's own way out is another (woken up, another Wi-Fi)."""
        net = (physical_default("4", self.armed["dev"]), physical_default("6", self.armed["dev"]))
        now = time.monotonic()
        if net != self.net:
            self.net, self.tries, self.next_try = net, 0, now + TRIES[0]
        if not any(net) or self.tries >= len(TRIES) or now < self.next_try:
            return
        self.tries += 1
        self.next_try = now + TRIES[min(self.tries, len(TRIES) - 1)]
        uuid = self.armed["uuid"]
        named = {h for h in servers(uuid, None, self.armed["wg"]) if not is_address(h)}
        if named:
            self.put(names=True)
            self.armed["ends"] |= addresses(named)
        code = run("nmcli", "-w", "25", "connection", "up", "uuid", uuid)[0]
        log("kill switch: brought up again" if code == 0 else "kill switch: still down")
        self.put()

    def step(self):
        kills = read_kills(self.home)
        if not kills and not self.armed and not self.partial:
            return
        up = vpns()
        if up is None:
            return              # (NetworkManager does not answer: as it is)
        on = [u for u in up if u in kills and up[u][1] == "activated"]
        if on:
            u = self.armed["uuid"] if self.armed and self.armed["uuid"] in on else on[0]
            self.arm(u, up[u][0])
            if self.armed:
                self.put()
            return
        if self.partial:
            self.partial = None
            self.say()
        if not self.armed:
            return
        u = self.armed["uuid"]
        if u not in kills:
            return self.release("turned off")
        if u in up:
            if up[u][1] == "activating" and self.blocked:
                # (the user, or this, brings it up: a server that is a name
                # has to be found)
                named = {h for h in servers(u, None, self.armed["wg"]) if not is_address(h)}
                if named:
                    self.put(names=True)
                    self.armed["ends"] |= addresses(named)
                    self.put(names=True)
            return
        if not self.blocked and self.why.meant.get(self.armed["path"]):
            return self.release("the VPN was turned off")
        if any(s == "activated" for _, s in up.values()):
            return self.release("another VPN is up")
        if run("nmcli", "-g", "connection.id", "connection", "show", "uuid", u)[0] == 10:
            return self.release("the connection was deleted")
        if not self.blocked:
            # (its reason may be a moment behind)
            self.gone += 1
            if self.gone < 2:
                return
            self.blocked = True
            self.net, self.tries, self.next_try = None, 0, 0
            log("kill switch: the VPN went down by itself: blocking")
            self.put()
            self.say()
            self.notify()
        self.put()
        self.reconnect()


def user_of(name):
    pw = pwd.getpwnam(name)
    return pw.pw_uid, pw.pw_dir


def main(argv):
    if len(argv) == 2 and argv[1] == "stop":
        teardown()
        # (the unit's ExecStopPost: the helper that died is started again, and
        # what it held is held meanwhile)
        if os.environ.get("SERVICE_RESULT", "success") == "success":
            run("nft", "delete", "table", "inet", KILL_TABLE)
            try:
                for n in os.listdir(RUN):
                    os.remove(os.path.join(RUN, n))
            except OSError:
                pass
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
        kill = KillSwitch(argv[2], uid, home)
        while not stopping:
            try:
                kill.step()
            except Exception as e:
                log("kill switch: error:", e)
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
            # (sooner when NetworkManager says something changed)
            kill.why.wake.wait(2)
            if kill.why.wake.is_set():
                kill.why.wake.clear()
                time.sleep(0.2)
        teardown()
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
