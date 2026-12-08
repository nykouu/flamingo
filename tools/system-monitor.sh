#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
# Flamingo: the system monitor, on Ctrl+Shift+Esc in every edition
# (keys.conf system_monitor under pleamar-wm, a KWin shortcut on Plasma
# (tools/lite-windows.py), a line of the compositor's own under Lite).
# Resources (net.nokyan.Resources, the installer puts it in from Flathub):
# its own package first, then the Flatpak; without it, the desktop's own
# monitor. One already open is brought forward (each is a single-instance
# program: a second start activates the first).
if command -v resources > /dev/null 2>&1; then
    exec resources
fi
if command -v flatpak > /dev/null 2>&1 && flatpak info net.nokyan.Resources > /dev/null 2>&1; then
    exec flatpak run net.nokyan.Resources
fi
for p in missioncenter gnome-system-monitor plasma-systemmonitor; do
    if command -v "$p" > /dev/null 2>&1; then
        exec "$p"
    fi
done
if command -v flatpak > /dev/null 2>&1 && flatpak info io.missioncenter.MissionCenter > /dev/null 2>&1; then
    exec flatpak run io.missioncenter.MissionCenter
fi
echo "system-monitor.sh: no system monitor is installed (Resources: flatpak install flathub net.nokyan.Resources)" >&2
exit 1
