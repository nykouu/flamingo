#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""For kwin/tests/virtual.sh: the shell's side of the overview, as it is now.

  virtual-lite.py capture DIR   asks the running shell's bridge (org.flamingo.Lite,
                           on the real session bus) for its State and Apps,
                           read-only, into DIR/state.json and DIR/apps.json
  virtual-lite.py serve DIR     answers as org.flamingo.Lite with those, on the
                           bus it runs on (the private KWin's), and logs
                           what the overview tells it into DIR/told.txt
"""
import json, os, sys
from gi.repository import Gio, GLib

NAME = "org.flamingo.Lite"
XML = ("<node><interface name='org.flamingo.Lite'>"
       "<method name='Windows'><arg type='s' direction='in'/></method>"
       "<method name='Desktops'><arg type='s' direction='in'/></method>"
       "<method name='Super'/><method name='Search'/>"
       "<method name='State'><arg type='s' direction='out'/></method>"
       "<method name='DockActivate'><arg type='s' direction='in'/></method>"
       "<method name='Apps'><arg type='s' direction='out'/></method>"
       "<method name='AppLaunch'><arg type='s' direction='in'/></method>"
       "<method name='SearchText'><arg type='s' direction='in'/></method>"
       "<method name='BarClick'><arg type='s' direction='in'/></method>"
       "</interface></node>")

mode, d = sys.argv[1], sys.argv[2]
bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
if mode == "capture":
    for m, f in (("State", "state.json"), ("Apps", "apps.json")):
        try:
            v = bus.call_sync(NAME, "/Lite", NAME, m, None, GLib.VariantType("(s)"),
                              Gio.DBusCallFlags.NONE, 3000, None).unpack()[0]
        except GLib.Error as e:
            print("kt-lite:", m, e.message, file=sys.stderr)
            v = "{}" if m == "State" else "[]"
        open(os.path.join(d, f), "w").write(v)
    sys.exit(0)

state = open(os.path.join(d, "state.json")).read()
apps = open(os.path.join(d, "apps.json")).read()
told = open(os.path.join(d, "told.txt"), "a")

def call(conn, sender, path, iface, method, params, inv):
    if method == "State":
        inv.return_value(GLib.Variant("(s)", (state,)))
    elif method == "Apps":
        inv.return_value(GLib.Variant("(s)", (apps,)))
    else:
        told.write("%s %s\n" % (method, params.unpack() if params else ""))
        told.flush()
        inv.return_value(None)

info = Gio.DBusNodeInfo.new_for_xml(XML)
bus.register_object("/Lite", info.interfaces[0], call, None, None)
Gio.bus_own_name_on_connection(bus, NAME, Gio.BusNameOwnerFlags.NONE, None, None)
GLib.MainLoop().run()
