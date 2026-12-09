#!/usr/bin/env python3
"""Flamingo Settings › Online Accounts, on GNOME Online Accounts.

The accounts come from goa-daemon (org.gnome.OnlineAccounts, through Goa's
GObject introspection). Adding one and an account's own page are GNOME
Online Accounts' own dialogs: gnome-control-center calls
goa_provider_add_account() and goa_provider_show_account() of
libgoa-backend, which has no introspection, so this calls them through
ctypes, with no parent window (the dialog is then a window of its own,
libadwaita's).

  goa-panel.py state         JSON: {"ok": goa-daemon answers, "accounts": [{id,
                             title, sub, icon, attention}], "providers":
                             [{type, title, sub, icon}]}
  goa-panel.py add TYPE      GOA's dialog to connect an account of that provider
  goa-panel.py show ID       GOA's page of that account (what it is used for, Remove…)

Exits 0 when done (the account added, the page closed), 1 when cancelled or
not possible, 2 when goa-daemon or libgoa-backend is not there.
"""
import ctypes
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.realpath(__file__))

# gnome-control-center 51's own titles and descriptions of the providers it
# knows (cc-online-account-provider-row.c goa_metadata), in its order
META = [("owncloud", "Nextcloud", "Calendar, contacts, files"),
        ("google", "Google", "Email, calendar, contacts"),
        ("ms_graph", "Microsoft 365", "Email, calendar, contacts, files"),
        ("exchange", "Microsoft Exchange", "Email, calendar, contacts"),
        ("fedora", "Fedora", "Enterprise authentication"),
        ("imap_smtp", "Email Server", "IMAP/SMTP"),
        ("webdav", "Calendar, Contacts and Files", "WebDAV"),
        ("kerberos", "Enterprise Authentication", "Kerberos")]


def goa():
    import gi
    gi.require_version("Goa", "1.0")
    from gi.repository import Goa
    return Goa


def backend():
    """libgoa-backend, with the calls this needs typed (None without it)."""
    for name in ("libgoa-backend-1.0.so.2", "libgoa-backend-1.0.so"):
        try:
            lib = ctypes.CDLL(name)
            break
        except OSError:
            lib = None
    if lib is None:
        return None
    lib.goa_provider_get_for_provider_type.restype = ctypes.c_void_p
    lib.goa_provider_get_for_provider_type.argtypes = [ctypes.c_char_p]
    lib.goa_provider_get_provider_icon.restype = ctypes.c_void_p
    lib.goa_provider_get_provider_icon.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    lib.goa_provider_get_provider_name.restype = ctypes.c_void_p
    lib.goa_provider_get_provider_name.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    CB = ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)
    lib.CB = CB
    for f in ("goa_provider_add_account",):
        getattr(lib, f).restype = None
        getattr(lib, f).argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, CB, ctypes.c_void_p]
    lib.goa_provider_add_account_finish.restype = ctypes.c_void_p
    lib.goa_provider_add_account_finish.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
    lib.goa_provider_show_account.restype = None
    lib.goa_provider_show_account.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
                                              ctypes.c_void_p, CB, ctypes.c_void_p]
    lib.goa_provider_show_account_finish.restype = ctypes.c_int
    lib.goa_provider_show_account_finish.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
    return lib


def glib():
    lib = ctypes.CDLL("libgio-2.0.so.0")
    lib.g_icon_to_string.restype = ctypes.c_void_p
    lib.g_icon_to_string.argtypes = [ctypes.c_void_p]
    lib.g_free.argtypes = [ctypes.c_void_p]
    lib.g_object_unref.argtypes = [ctypes.c_void_p]
    return lib


def take_str(g, p):
    if not p:
        return ""
    s = ctypes.string_at(p).decode("utf-8", "replace")
    g.g_free(p)
    return s


def pointer(obj):
    """A PyGObject object's C pointer."""
    get = ctypes.pythonapi.PyCapsule_GetPointer
    get.restype = ctypes.c_void_p
    get.argtypes = [ctypes.py_object, ctypes.c_char_p]
    return get(obj.__gpointer__, None)


def icon_paths(names):
    """Each icon name as a file (tools/icon-path.py), in order."""
    if not names:
        return []
    try:
        r = subprocess.run([sys.executable, os.path.join(HERE, "icon-path.py"), "64"] + names,
                           capture_output=True, text=True, timeout=20)
        out = r.stdout.split("\n")
    except Exception:
        out = []
    return [(out[i].strip() if i < len(out) else "") for i in range(len(names))]


def icon_name(s):
    """A serialised GIcon (". GThemedIcon goa-account-google …" or a name) as its first name."""
    s = (s or "").strip()
    if s.startswith(". GThemedIcon"):
        parts = s.split()[2:]
        return parts[0] if parts else ""
    return s


def state():
    out = {"ok": False, "accounts": [], "providers": []}
    try:
        Goa = goa()
        client = Goa.Client.new_sync(None)
    except Exception:
        print(json.dumps(out))
        return 0
    out["ok"] = True
    accs = []
    for o in client.get_accounts() or []:
        a = o.get_account()
        if a is None:
            continue
        accs.append({"id": a.props.id, "title": a.props.provider_name or "",
                     "sub": a.props.presentation_identity or "", "icon": icon_name(a.props.provider_icon),
                     "attention": bool(a.props.attention_needed)})
    accs.sort(key=lambda x: (x["title"].lower(), x["sub"].lower()))
    provs = []
    lib = backend()
    g = glib() if lib else None
    for t, title, sub in META:
        if lib is not None and not lib.goa_provider_get_for_provider_type(t.encode()):
            continue        # (a provider this build of GOA leaves out)
        name = "goa-account-" + t
        if lib is not None:
            p = lib.goa_provider_get_for_provider_type(t.encode())
            ic = lib.goa_provider_get_provider_icon(p, None)
            if ic:
                name = icon_name(take_str(g, g.g_icon_to_string(ic))) or name
                g.g_object_unref(ic)
        provs.append({"type": t, "title": title, "sub": sub, "icon": name})
    out["can_add"] = lib is not None
    paths = icon_paths([x["icon"] or "goa-account" for x in accs] + [x["icon"] or "goa-account" for x in provs])
    for x, p in zip(accs + provs, paths):
        x["icon"] = p
    out["accounts"], out["providers"] = accs, provs
    print(json.dumps(out))
    return 0


def run_dialog(start):
    """GTK and libadwaita up (GOA's dialogs are AdwDialogs), START(lib, client,
    done) called, the main loop run until done(ok)."""
    import gi
    gi.require_version("Gtk", "4.0")
    gi.require_version("Adw", "1")
    from gi.repository import GLib, Gtk, Adw
    GLib.set_prgname("org.flamingo.Settings")
    GLib.set_application_name("Online Accounts")
    Adw.init()
    lib = backend()
    if lib is None:
        return 2
    Goa = goa()
    try:
        client = Goa.Client.new_sync(None)
    except Exception:
        return 2
    loop = GLib.MainLoop()
    res = {"ok": False}

    def done(ok):
        res["ok"] = ok
        loop.quit()
    keep = start(lib, client, done)      # (the callback kept alive while the loop runs)
    loop.run()
    del keep
    return 0 if res["ok"] else 1


def add(ptype):
    def start(lib, client, done):
        prov = lib.goa_provider_get_for_provider_type(ptype.encode())
        if not prov:
            done(False)
            return None

        def cb(src, result, _):
            obj = lib.goa_provider_add_account_finish(prov, result, None)
            done(bool(obj))
        c = lib.CB(cb)
        lib.goa_provider_add_account(prov, pointer(client), None, None, c, None)
        return c
    return run_dialog(start)


def show(acc_id):
    def start(lib, client, done):
        obj = client.lookup_by_id(acc_id)
        if obj is None or obj.get_account() is None:
            done(False)
            return None
        prov = lib.goa_provider_get_for_provider_type(obj.get_account().props.provider_type.encode())
        if not prov:
            done(False)
            return None

        def cb(src, result, _):
            done(bool(lib.goa_provider_show_account_finish(prov, result, None)))
        c = lib.CB(cb)
        lib.goa_provider_show_account(prov, pointer(client), pointer(obj), None, None, c, None)
        return (c, obj)
    return run_dialog(start)


def main(a):
    if not a or a[0] == "state":
        return state()
    if a[0] == "add" and len(a) > 1:
        return add(a[1])
    if a[0] == "show" and len(a) > 1:
        return show(a[1])
    sys.exit("usage: goa-panel.py state | add TYPE | show ID")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
