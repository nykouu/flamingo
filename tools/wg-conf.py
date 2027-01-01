#!/usr/bin/env python3
"""Flamingo Settings › Network › a WireGuard VPN's options › Advanced: the
connection as the configuration file it would be (wg-quick's), and an edited
one back into the same connection.

  python3 wg-conf.py get UUID     prints the configuration, its keys too
  python3 wg-conf.py set UUID     reads the edited one from its input; prints
                                  JSON: {"ok": true, "changed": BOOL} or {"error": WHY}

NetworkManager reads such files but writes none, so the text is made from the
connection. Back, both the text it was and the edited one are read by
NetworkManager's own importer, and only what differs between the two is
changed: the connection's identity, name, interface and every choice a
configuration file has no word for stay. The keys go through the input and
output alone, never a command line, and the copy the importer needs is in the
user's own runtime folder for that moment.
"""
import json
import os
import re
import shutil
import sys
import tempfile

LIMIT = 1 << 18
KEY = re.compile(r"[A-Za-z0-9+/]{42}[AEIMQUYcgkosw048]=")
INTERFACE = {"privatekey", "listenport", "fwmark", "address", "dns", "mtu", "table"}
# (wg-quick's own, which NetworkManager has no place for: dropped without a
# word if they were let through)
SCRIPTS = {"preup": "PreUp", "postup": "PostUp", "predown": "PreDown", "postdown": "PostDown", "saveconfig": "SaveConfig"}
PEER = {"publickey", "presharedkey", "allowedips", "endpoint", "persistentkeepalive"}
ONCE = INTERFACE - {"address", "dns"} | PEER - {"allowedips"}


class Wrong(Exception):
    pass


def check(text):
    """Raises Wrong, with what and where, for what NetworkManager would refuse
    or leave out. (Its own words for the rest: reason().)"""
    at, interfaces, private, seen, began = None, 0, False, set(), 0

    def whole():
        if at == "[peer]" and "publickey" not in seen:
            raise Wrong("Line %d: this peer has no PublicKey" % began)
    for n, line in enumerate(text.splitlines(), 1):
        line = line.split("#")[0].strip()
        if not line:
            continue
        if line.startswith("["):
            whole()
            at, seen, began = line.lower(), set(), n
            if at == "[interface]":
                interfaces += 1
                if interfaces > 1:
                    raise Wrong("Line %d: there can be only one [Interface]" % n)
            elif at != "[peer]":
                raise Wrong("Line %d: %s is not a section WireGuard has" % (n, line[:40]))
            continue
        word, sep, value = (x.strip() for x in line.partition("="))
        key = word.lower()
        if not at:
            raise Wrong("Line %d: this belongs under [Interface] or [Peer]" % n)
        if not sep or not value:
            raise Wrong("Line %d: expected a name, = and a value" % n)
        if at == "[interface]" and key in SCRIPTS:
            raise Wrong("Line %d: NetworkManager does not support %s" % (n, SCRIPTS[key]))
        if key not in {"[interface]": INTERFACE, "[peer]": PEER}[at]:
            raise Wrong("Line %d: %s is not a setting %s has" % (n, word[:40], "[Interface]" if at == "[interface]" else "[Peer]"))
        if key in seen and key in ONCE:
            raise Wrong("Line %d: %s is there twice" % (n, word[:40]))
        seen.add(key)
        if key in ("privatekey", "publickey", "presharedkey") and not KEY.fullmatch(value):
            raise Wrong("Line %d: this %s is not a WireGuard key" % (n, word))
        private = private or key == "privatekey"
    whole()
    if not interfaces:
        raise Wrong("There is no [Interface]")
    if not private:
        raise Wrong("[Interface] has no PrivateKey")


def libnm():
    import gi
    gi.require_version("NM", "1.0")
    from gi.repository import GLib, NM
    return GLib, NM


def reason(message):
    message = re.sub(r"^Error:\s*", "", (message or "").strip())
    message = re.sub(r"\s+at \S*?[^/\s]+:(\d+)\s*$", r" (line \1)", message).rstrip(".")
    return message[:1].upper() + message[1:] if message else "NetworkManager refused it"


def wait(GLib, start, finish):
    """One of libnm's asynchronous calls, waited for"""
    loop, out = GLib.MainLoop(), []

    def done(src, res, *_):
        try:
            out.append((getattr(src, finish)(res), None))
        except GLib.Error as e:
            out.append((None, e))
        loop.quit()
    start(done)
    loop.run()
    value, error = out[0]
    if error:
        raise error
    return value


def find(GLib, NM, uuid):
    # (kept: its connections go with it)
    find.client = NM.Client.new(None)
    c = find.client.get_connection_by_uuid(uuid)
    w = c and c.get_setting_by_name("wireguard")
    if not w:
        raise Wrong("This is not a WireGuard connection")
    full = NM.SimpleConnection.new_clone(c)
    secrets = wait(GLib, lambda done: c.get_secrets_async("wireguard", None, done), "get_secrets_finish")
    if secrets:
        full.update_secrets("wireguard", secrets)
    return c, full


def text_of(NM, c):
    w = c.get_setting_by_name("wireguard")
    ips = [s for s in (c.get_setting_ip4_config(), c.get_setting_ip6_config()) if s]
    out = ["[Interface]"]

    def add(key, value):
        if value:
            out.append("%s = %s" % (key, value))
    add("PrivateKey", w.get_private_key())
    add("ListenPort", w.get_listen_port())
    add("FwMark", w.get_fwmark() and "0x%x" % w.get_fwmark())
    add("Address", ", ".join("%s/%d" % (a.get_address(), a.get_prefix()) for s in ips
                             for a in (s.get_address(i) for i in range(s.get_num_addresses()))))
    # (a search for "~" is the importer's: every name is asked of these servers)
    dns = [s.get_dns(i) for s in ips for i in range(s.get_num_dns())]
    for s in ips:
        for i in range(s.get_num_dns_searches()):
            d = s.get_dns_search(i)
            if d != "~" and d not in dns:
                dns.append(d)
    add("DNS", ", ".join(dns))
    add("MTU", w.get_mtu())
    tables = {s.get_route_table() for s in ips} - {0}
    add("Table", "off" if not w.get_peer_routes() else tables.pop() if tables else None)
    for i in range(w.get_peers_len()):
        p = w.get_peer(i)
        out += ["", "[Peer]"]
        add("PublicKey", p.get_public_key())
        add("PresharedKey", p.get_preshared_key())
        add("AllowedIPs", ", ".join(p.get_allowed_ip(k)[0] if isinstance(p.get_allowed_ip(k), tuple) else p.get_allowed_ip(k)
                                    for k in range(p.get_allowed_ips_len())))
        add("Endpoint", p.get_endpoint())
        add("PersistentKeepalive", p.get_persistent_keepalive())
    return "\n".join(out) + "\n"


def imported(GLib, NM, text):
    d = tempfile.mkdtemp(prefix="flamingo-vpn-", dir=os.environ.get("XDG_RUNTIME_DIR") or None)
    try:
        path = os.path.join(d, "wg.conf")
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        return NM.conn_wireguard_import(path)
    except GLib.Error as e:
        raise Wrong(reason(e.message))
    finally:
        shutil.rmtree(d, ignore_errors=True)


def merge(NM, full, old, new):
    """What is different between the two goes into the connection"""
    changed = False
    w, wo, wn = (c.get_setting_by_name("wireguard") for c in (full, old, new))
    for prop in ("private-key", "listen-port", "fwmark", "mtu", "peer-routes"):
        if wo.get_property(prop) != wn.get_property(prop):
            w.set_property(prop, wn.get_property(prop))
            changed = True

    def peers(s):
        return [s.get_peer(i) for i in range(s.get_peers_len())]
    a, b = peers(wo), peers(wn)
    if len(a) != len(b) or any(x.cmp(y, NM.SettingCompareFlags.EXACT) for x, y in zip(a, b)):
        # (where a shared key is kept is the connection's choice, not the file's)
        flags = {p.get_public_key(): p.get_preshared_key_flags() for p in peers(w) if p.get_preshared_key()}
        w.clear_peers()
        for p in b:
            if p.get_preshared_key() and p.get_public_key() in flags:
                p = p.new_clone(True)
                p.set_preshared_key_flags(flags[p.get_public_key()])
                p.seal()
            w.append_peer(p)
        changed = True
    for get in ("get_setting_ip4_config", "get_setting_ip6_config"):
        s, so, sn = (getattr(c, get)() for c in (full, old, new))
        if not (s and so and sn):
            continue

        def addresses(x):
            return [(k.get_address(), k.get_prefix()) for k in (x.get_address(i) for i in range(x.get_num_addresses()))]
        if addresses(so) != addresses(sn):
            # (the importer's method with them: Manual, or none without one)
            if s.get_method() == so.get_method():
                s.set_property("method", sn.get_method())
            s.clear_addresses()
            for i in range(sn.get_num_addresses()):
                s.add_address(sn.get_address(i))
            changed = True
        for prop in ("dns", "dns-search", "dns-priority", "route-table"):
            if so.get_property(prop) != sn.get_property(prop):
                s.set_property(prop, sn.get_property(prop))
                changed = True
    return changed


def save(GLib, NM, uuid, text):
    if len(text) > LIMIT:
        raise Wrong("It is too long to be a WireGuard configuration")
    check(text)
    c, full = find(GLib, NM, uuid)
    if not merge(NM, full, imported(GLib, NM, text_of(NM, full)), imported(GLib, NM, text)):
        return False
    try:
        full.verify()
        flags = NM.SettingsUpdate2Flags.TO_DISK
        wait(GLib, lambda done: c.update2(full.to_dbus(NM.ConnectionSerializationFlags.ALL), flags, None, None, done), "update2_finish")
    except GLib.Error as e:
        raise Wrong(reason(e.message))
    return True


def main(args):
    if len(args) != 2 or args[0] not in ("get", "set"):
        print(__doc__, file=sys.stderr)
        return 2
    try:
        GLib, NM = libnm()
        NM.conn_wireguard_import
    except (ImportError, ValueError, AttributeError):
        why = "NetworkManager’s library for Python is not installed"
        print(json.dumps({"error": why}) if args[0] == "set" else why)
        return 1
    try:
        if args[0] == "get":
            sys.stdout.write(text_of(NM, find(GLib, NM, args[1])[1]))
        else:
            text = sys.stdin.read().replace("\r\n", "\n").replace(" ", " ")
            print(json.dumps({"ok": True, "changed": save(GLib, NM, args[1], text)}))
        return 0
    except (Wrong, GLib.Error) as e:
        why = str(e) if isinstance(e, Wrong) else reason(e.message)
        print(json.dumps({"error": why}) if args[0] == "set" else why)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
