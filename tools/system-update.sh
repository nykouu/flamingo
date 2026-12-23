#!/bin/bash
# Flamingo Settings › System › System Update (settings/system.plm runs this
# in its terminal, hidden until Show Terminal): the system's packages (one
# pkexec, so the shell's password dialog asks), the Flatpak apps, then
# `flamingo update` (Flamingo, pleamar, installer.sh --update).
#
# It tells the page how it goes through the terminal's title (OSC 0):
#   "step:N:what"  a step began (1 packages, 2 Flatpak, 3 Flamingo)
#   "password"     sudo is about to ask in the terminal (the page shows it)
#   "done:0"       all went well;  "done:1"  something failed (see above)
#
# With FLAMINGO_UPDATE_AUTO set (tools/auto-update.py: Install Updates
# Weekly) it runs with no terminal: sudo cannot ask, and it ends with what
# happened instead of staying open.
set -u
title() { printf '\033]0;%s\007' "$*"; }
say() { printf '\n\033[1;35m==>\033[0m \033[1m%s\033[0m\n' "$*"; }
failed=0
here=$(cd "$(dirname "$0")/.." && pwd -P)

title "step:1:system packages"
say "System packages"
if command -v pacman >/dev/null; then pm="pacman -Syu --noconfirm"
elif command -v dnf >/dev/null; then pm="dnf upgrade -y --refresh"
elif command -v zypper >/dev/null; then pm="zypper --non-interactive update"
elif command -v apt-get >/dev/null; then pm="apt-get update && DEBIAN_FRONTEND=noninteractive apt-get -y upgrade"
else pm=""
fi
# (Install Updates Weekly: a KWin Flamingo has not been checked with
# (kwin.tested) is not installed unattended; the packages wait for a
# Flamingo that supports it, or for System Update run by hand, where
# pacman's hook only warns)
held=""
if [ -n "${FLAMINGO_UPDATE_AUTO:-}" ] && command -v pacman >/dev/null && command -v kwin_wayland >/dev/null; then
    next=$(sh "$here/tools/kwin-tested.sh" next)
    if [ -n "$next" ]; then
        sh "$here/tools/kwin-tested.sh" check "$next" "$here/kwin.tested"
        [ "$?" = 1 ] && held=$next
    fi
fi
if [ -n "$held" ]; then
    echo "KWin $held is not one Flamingo has been checked with yet: the system's packages wait (run System Update to install them anyway)."
    echo "kwin-held:$held"
elif [ -z "$pm" ]; then
    echo "No package manager this knows (pacman, dnf, zypper, apt) was found."
elif ! command -v pkexec >/dev/null; then
    echo "pkexec is missing: the system's packages were not updated."; failed=1
else
    echo "\$ pkexec sh -c '$pm'"
    pkexec sh -c "$pm" || { echo "The system's packages were not updated."; failed=1; }
fi

title "step:2:Flatpak apps"
say "Flatpak apps"
if command -v flatpak >/dev/null; then
    flatpak update -y --noninteractive || { echo "Flatpak did not finish."; failed=1; }
else
    echo "Flatpak is not installed."
fi

title "step:3:Flamingo"
say "Flamingo"
# installer.sh --update asks for sudo when it needs it: in this terminal
if [ -z "${FLAMINGO_UPDATE_AUTO:-}" ] && ! sudo -n true 2>/dev/null; then title "password"; fi
if command -v flamingo >/dev/null; then flamingo update || failed=1
else bash "$here/tools/flamingo-cli.sh" update || failed=1
fi

title "done:$failed"
if [ "$failed" = 0 ]; then say "Everything is up to date"; else say "Some updates did not finish (see above)"; fi
[ -n "${FLAMINGO_UPDATE_AUTO:-}" ] && exit "$failed"
# (kept open, so what it printed can still be read)
exec sleep infinity
