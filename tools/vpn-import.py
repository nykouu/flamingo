#!/usr/bin/env python3
"""Flamingo Settings › Network › Add VPN: configuration files into
NetworkManager.

  python3 vpn-import.py FILE…     prints JSON: {"added": [NAME…], "had": [NAME…], "errors": [[FILE, WHY]…]}
                                  (had: there already, the same name and peers)

WireGuard's (.conf) and OpenVPN's (.ovpn), told apart by what is in them, not
by how they are called. NetworkManager takes a WireGuard file only when its
name is one a network interface can have (15 characters, no spaces), which
what VPN providers give to download often is not ("Wrong name", said only to
who runs nmcli): it is given a copy with a name that is, in the user's own
runtime folder, gone again at once (it holds the private key), and the
connection keeps the file's own name.

A connection is added turned off. NetworkManager would bring a WireGuard one
up as soon as it is added, all traffic through it, and again at each start:
the switch in Settings is what turns it on.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

LIMIT = 1 << 20         # (a configuration is text, a few KB: nothing larger is read)


def kind(text):
    if re.search(r"(?im)^\s*\[Interface\]", text):
        return "wireguard"
    if re.search(r"(?im)^\s*(client|remote\s+\S+|dev\s+(tun|tap)\S*|<ca>)\s*", text):
        return "openvpn"
    return None


INTERFACE = set("privatekey listenport fwmark address dns mtu table preup postup predown postdown saveconfig "
                "jc jmin jmax s1 s2 s3 s4 h1 h2 h3 h4 i1 i2 i3 i4 i5".split())
PEER = set("publickey presharedkey allowedips endpoint persistentkeepalive advancedsecurity".split())
KEY = re.compile(r"[A-Za-z0-9+/]{42}[AEIMQUYcgkosw048]=")


def is_wireguard(path):
    """Whether a file is a WireGuard configuration for certain: for one the
    desktop handed over (tools/open-settings.py), not one chosen with Add
    VPN. One [Interface] with a private key that is one, a public key in
    every [Peer], and nothing WireGuard does not have. The same rules as
    Flamingo Files' (crates/tuck-core/src/wireguard.rs)."""
    try:
        if not os.path.isfile(path) or os.path.getsize(path) > LIMIT // 4:
            return False
        with open(path, encoding="utf-8-sig") as f:
            text = f.read()
    except (OSError, UnicodeDecodeError):
        return False
    at, interfaces, private, peers, public = None, 0, False, 0, 0
    for line in text.splitlines():
        line = line.split("#")[0].strip()
        if not line:
            continue
        if line.startswith("["):
            at = line.lower()
            if at == "[interface]":
                interfaces += 1
            elif at == "[peer]":
                peers += 1
            else:
                return False
            continue
        key, sep, value = line.partition("=")
        key, value = key.strip().lower(), value.strip()
        if not sep or key not in {"[interface]": INTERFACE, "[peer]": PEER}.get(at, ()):
            return False
        if key in ("privatekey", "publickey"):
            if not KEY.fullmatch(value):
                return False
            private = private or key == "privatekey"
            public += key == "publickey"
    return interfaces == 1 and private and peers > 0 and public == peers


def interface(name, taken):
    """An interface's name made from a file's: 15 characters, those the
    kernel and NetworkManager take, none already in use"""
    base = re.sub(r"[^A-Za-z0-9_=+.-]+", "-", name).strip("-.") or "wg"
    short = base[:15].rstrip("-.")
    n = 1
    while short in taken or short in ("all", "default", "bonding_masters"):
        n += 1
        tail = "-%d" % n
        short = base[:15 - len(tail)].rstrip("-.") + tail
    return short


def taken():
    """The interfaces there are, and the ones other connections name"""
    names = set()
    try:
        names.update(os.listdir("/sys/class/net"))
    except OSError:
        pass
    out = subprocess.run(["nmcli", "-t", "-f", "UUID", "connection", "show"], capture_output=True, text=True).stdout
    for uuid in out.split():
        r = subprocess.run(["nmcli", "-g", "connection.interface-name", "connection", "show", "uuid", uuid], capture_output=True, text=True)
        names.add(r.stdout.strip())
    return names - {""}


def reason(text):
    text = re.sub(r"^Error:\s*", "", text.strip())
    # (nmcli's own opening, with the copy's path in it)
    text = re.sub(r"^failed to import '[^']*':\s*", "", text)
    text = re.sub(r"\s+at \S*?[^/\s]+:(\d+)\s*$", r" (line \1)", text)
    if "openvpn" in text and "plugin" in text:
        return "NetworkManager’s OpenVPN plugin is not installed"
    text = text.rstrip(".")
    return text[:1].upper() + text[1:] if text else "NetworkManager refused it"


def add_wireguard(path, name, iface):
    """Through libnm, which can change the connection before it is added.
    True, or why not; None when libnm is not there for Python. "had" when
    it is there already (opened twice, say): the same name and peers."""
    try:
        import gi
        gi.require_version("NM", "1.0")
        from gi.repository import GLib, NM
        read = NM.conn_wireguard_import
    except (ImportError, ValueError, AttributeError):
        return None
    try:
        c = read(path)
        s = c.get_setting_connection()
        s.set_property(NM.SETTING_CONNECTION_ID, name)
        s.set_property(NM.SETTING_CONNECTION_AUTOCONNECT, False)
        client = NM.Client.new(None)

        def peers(con):
            w = con.get_setting_by_name("wireguard")
            return {w.get_peer(i).get_public_key() for i in range(w.get_peers_len())} if w else None
        if any(o.get_id() == name and peers(o) == peers(c) for o in client.get_connections()):
            return "had"
    except GLib.Error as e:
        return reason(e.message)
    loop, out = GLib.MainLoop(), []

    def done(src, res):
        try:
            src.add_connection_finish(res)
            out.append(True)
        except GLib.Error as e:
            out.append(reason(e.message))
        loop.quit()
    client.add_connection_async(c, True, None, done)
    loop.run()
    return out[0]


def nmcli(*args):
    return subprocess.run(["nmcli", *args], capture_output=True, text=True, env=dict(os.environ, LC_ALL="C.UTF-8"))


def add(path, used):
    """True, or why it could not be added"""
    try:
        if os.path.getsize(path) > LIMIT:
            return "It is too large to be a VPN configuration"
        with open(path, encoding="utf-8-sig", errors="replace") as f:
            text = f.read()
    except OSError as e:
        return e.strerror or str(e)
    what = kind(text)
    if not what:
        return "It does not contain recognized VPN connection information"
    name = os.path.splitext(os.path.basename(path))[0]
    if what == "openvpn":
        # (its certificates are named relative to it: from where it is)
        r = nmcli("connection", "import", "type", "openvpn", "file", path)
        return True if r.returncode == 0 else reason(r.stderr or r.stdout)
    iface = interface(name, used)
    d = tempfile.mkdtemp(prefix="flamingo-vpn-", dir=os.environ.get("XDG_RUNTIME_DIR") or None)
    try:
        copy = os.path.join(d, iface + ".conf")
        fd = os.open(copy, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        ok = add_wireguard(copy, name, iface)
        if ok is None:
            r = nmcli("connection", "import", "type", "wireguard", "file", copy)
            if r.returncode != 0:
                return reason(r.stderr or r.stdout)
            m = re.search(r"\(([0-9a-f-]{36})\)", r.stdout)
            if m:
                nmcli("connection", "modify", "uuid", m.group(1), "connection.id", name, "connection.autoconnect", "no")
                nmcli("connection", "down", "uuid", m.group(1))
            ok = True
    finally:
        shutil.rmtree(d, ignore_errors=True)
    if ok is True:
        used.add(iface)
    return ok


def main(files):
    out = {"added": [], "had": [], "errors": []}
    used = taken() if files else set()
    for p in files:
        r = add(p, used)
        if r is True or r == "had":
            out["had" if r == "had" else "added"].append(os.path.splitext(os.path.basename(p))[0])
        else:
            out["errors"].append([os.path.basename(p), r])
    print(json.dumps(out))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
