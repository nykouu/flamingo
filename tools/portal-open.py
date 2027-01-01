#!/usr/bin/env python3
"""Flamingo: ask the desktop portal for a picture (FileChooser.OpenFile) and
print the chosen file's path (nothing when cancelled).

The portal sends its Response only to the connection that asked (it is a
signal with that caller as its destination), so the asking and the listening
are one connection here: `gdbus call` and a separate `gdbus monitor` never
heard the answer.

  python3 portal-open.py "Select a Picture"
  python3 portal-open.py "Select file to import" --any     (no filters)
  python3 portal-open.py "Select Location" --dir           (a folder)
  … --multiple                  (several files: a path a line)
"""
import sys
from urllib.parse import unquote, urlparse

import gi
gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib

title = sys.argv[1] if len(sys.argv) > 1 else "Select a Picture"
bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
loop = GLib.MainLoop()
result = {"uris": [], "code": 2}

sender = bus.get_unique_name()[1:].replace(".", "_")
token = "flamingo_%d" % (GLib.random_int() % 1000000)
path = "/org/freedesktop/portal/desktop/request/%s/%s" % (sender, token)


def on_response(_c, _s, _p, _i, _sig, params):
    code, res = params.unpack()
    result["code"] = code
    result["uris"] = res.get("uris", [])
    loop.quit()


bus.signal_subscribe("org.freedesktop.portal.Desktop", "org.freedesktop.portal.Request", "Response",
                     path, None, Gio.DBusSignalFlags.NONE,
                     on_response)
mimes = ["image/png", "image/jpeg", "image/webp", "image/gif", "image/apng"]
videos = ["video/mp4", "video/webm", "video/x-matroska", "video/quicktime", "video/x-m4v"]
opts = {
    "handle_token": GLib.Variant("s", token),
    "modal": GLib.Variant("b", True),
    "accept_label": GLib.Variant("s", "_Open"),
    "filters": GLib.Variant("a(sa(us))", [("Pictures and Videos", [(1, m) for m in mimes + videos]),
                                           ("Image Files", [(1, m) for m in mimes]),
                                           ("Videos", [(1, m) for m in videos])]),
}
if "--any" in sys.argv[2:] or "--dir" in sys.argv[2:]:
    del opts["filters"]
if "--multiple" in sys.argv[2:]:
    opts["multiple"] = GLib.Variant("b", True)
if "--dir" in sys.argv[2:]:
    opts["directory"] = GLib.Variant("b", True)
    opts["accept_label"] = GLib.Variant("s", "_Select")
try:
    reply = bus.call_sync("org.freedesktop.portal.Desktop", "/org/freedesktop/portal/desktop",
                          "org.freedesktop.portal.FileChooser", "OpenFile",
                          GLib.Variant("(ssa{sv})", ("", title, opts)), GLib.VariantType("(o)"),
                          Gio.DBusCallFlags.NONE, -1, None)
except GLib.Error as e:
    print("portal-open: the portal did not answer: %s" % e.message, file=sys.stderr)
    sys.exit(5)
got = reply.unpack()[0]
if got != path:
    # an older portal makes its own path: listen there too
    bus.signal_subscribe("org.freedesktop.portal.Desktop", "org.freedesktop.portal.Request", "Response",
                         got, None, Gio.DBusSignalFlags.NONE, on_response)
loop.run()
if result["code"] == 0 and result["uris"]:
    for uri in result["uris"] if "--multiple" in sys.argv[2:] else result["uris"][:1]:
        u = urlparse(uri)
        if u.scheme == "file":
            print(unquote(u.path))
