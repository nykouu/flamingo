#!/usr/bin/env python3
"""Flamingo: the app menu's entries for Flamingo itself, in
~/.local/share/applications (written at each start of the shell, so they
follow the folder Flamingo lives in; changed only when they differ):

  org.flamingo.Settings.desktop   Flamingo Settings (also what gives its window
                                  its icon in the dash and the taskbar: the
                                  window's app id is org.flamingo.Settings).
                                  It opens WireGuard configurations too, added
                                  to Network's VPNs: a type of file of ours
                                  (MIME_XML), as shared-mime-info has none
  org.flamingo.Update.desktop     Update Flamingo: Settings on System › System Update

  python3 desktop-entries.py          write them
  python3 desktop-entries.py remove   take them away
"""
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.environ.get("XDG_DATA_HOME") or os.path.join(os.path.expanduser("~"), ".local", "share")
APPS = os.path.join(DATA, "applications")
OPEN = os.path.join(HERE, "open-settings.py")

def quote(arg):
    """An Exec argument, quoted as the desktop entry spec asks (double quotes)."""
    if all(c.isalnum() or c in "/._-+" for c in arg):
        return arg
    return '"' + "".join("\\" + c if c in '"`$\\' else c for c in arg) + '"'


ENTRIES = {
    "org.flamingo.Settings.desktop": {
        "Name": "Flamingo Settings", "Comment": "Change the desktop’s settings",
        "Icon": os.path.join(ROOT, "icons", "apps", "org.gnome.Settings.svg"),
        "Exec": "python3 %s %%F" % quote(OPEN), "Categories": "GTK;Settings;DesktopSettings;",
        "MimeType": "application/x-wireguard-config;",
        "Keywords": "Preferences;Settings;Flamingo;", "StartupWMClass": "org.flamingo.Settings",
    },
    "org.flamingo.Update.desktop": {
        "Name": "Update Flamingo", "Comment": "Update the system, its apps and Flamingo",
        "Icon": os.path.join(ROOT, "icons", "apps", "org.gnome.Software.svg"),
        "Exec": "python3 %s update" % quote(OPEN), "Categories": "GTK;System;Settings;",
        "Keywords": "Update;Upgrade;Flamingo;System;",
    },
}


# WireGuard's configurations (wg-quick's .conf). By what is in them and never
# by the name: ".conf" is any program's. Lines that start so, all three of them
# (a comment or two may come first); what opens them looks closer still
# (vpn-import.py's is_wireguard), and one that is not is opened as text.
MIME_XML = """<?xml version="1.0" encoding="UTF-8"?>
<!-- Flamingo (tools/desktop-entries.py) -->
<mime-info xmlns="http://www.freedesktop.org/standards/shared-mime-info">
  <mime-type type="application/x-wireguard-config">
    <comment>WireGuard configuration</comment>
    <comment xml:lang="de">WireGuard-Konfiguration</comment>
    <comment xml:lang="es">Configuración de WireGuard</comment>
    <comment xml:lang="fr">Configuration WireGuard</comment>
    <comment xml:lang="pt_BR">Configuração do WireGuard</comment>
    <sub-class-of type="text/plain"/>
    <generic-icon name="text-x-generic"/>
    <magic priority="60">
      <match type="string" offset="0" value="[Interface]">
        <match type="string" offset="11:2048" value="\\nPrivateKey">
          <match type="string" offset="11:4000" value="\\n[Peer]"/>
        </match>
      </match>
      <match type="string" offset="1:1024" value="\\n[Interface]">
        <match type="string" offset="11:2048" value="\\nPrivateKey">
          <match type="string" offset="11:4000" value="\\n[Peer]"/>
        </match>
      </match>
    </magic>
  </mime-type>
</mime-info>
"""


def put(path, want):
    """True when the file was written (it was not there, or differed)"""
    try:
        if open(path, encoding="utf-8").read() == want:
            return False
    except OSError:
        pass
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(want)
    os.replace(tmp, path)
    return True


def drop(path):
    try:
        os.remove(path)
        return True
    except OSError:
        return False


def tell(program, folder):
    """The desktop's index of that folder made again (which app opens what)"""
    if shutil.which(program) and os.path.isdir(folder):
        subprocess.run([program, folder], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def text(keys):
    out = "[Desktop Entry]\n# Flamingo (tools/desktop-entries.py): written at each start of the shell\nType=Application\n"
    out += "".join("%s=%s\n" % kv for kv in keys.items())
    return out + "Terminal=false\n"


def main(a):
    act = (lambda path, want: drop(path)) if a and a[0] == "remove" else put
    if any([act(os.path.join(APPS, name), text(keys)) for name, keys in ENTRIES.items()]):
        tell("update-desktop-database", APPS)
    if act(os.path.join(DATA, "mime", "packages", "flamingo-wireguard.xml"), MIME_XML):
        tell("update-mime-database", os.path.join(DATA, "mime"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
