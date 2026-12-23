#!/bin/sh
# Flamingo Plasma: is a KWin version one this Flamingo has been checked with
# (kwin.tested)?
#
#   kwin-tested.sh check VERSION [FILE]   exit 0 tested, 1 not, 2 unknown
#   kwin-tested.sh series VERSION         the feature release it belongs to:
#                                         6.8.4 → 6.8, 6.8.90 (a beta) → 6.9
#   kwin-tested.sh next                   the KWin the next pacman -Syu brings,
#                                         when it brings one (checkupdates,
#                                         else pacman's last synced lists)
#   kwin-tested.sh pacman [FILE]          pacman's hook, before a transaction
#                                         that changes KWin: a warning if the
#                                         version it brings is not tested
#                                         (never fails the transaction)
#
# FILE: kwin.tested, by default the one beside this script's folder. Root
# runs its own copies (/usr/local/libexec/flamingo/kwin-tested-check and
# /etc/flamingo/kwin-tested, installer/kwinfx.go): nothing the user can
# write runs as root.
# SPDX-License-Identifier: GPL-3.0-or-later
HERE=$(dirname "$(readlink -f "$0")")
series() {
    echo "$1" | awk -F. '{ if (NF < 2 || $1 !~ /^[0-9]+$/ || $2 !~ /^[0-9]+$/) exit 1
        maj = $1; min = $2
        # (X.Y.90 and up: the beta and RCs of X.(Y+1))
        if (NF >= 3 && $3 + 0 >= 90) min = min + 1
        print maj "." min }'
}
tested() {
    f=${2:-$HERE/../kwin.tested}
    [ -r "$f" ] || return 2
    s=$(series "$1") || return 2
    sed -n 's/^tested=//p' "$f" | tr ', ' '\n\n' | grep -qx "$s"
}
case "$1" in
series) series "$2" ;;
next)
    if command -v checkupdates > /dev/null; then
        checkupdates 2> /dev/null | awk '$1 == "kwin" { sub(/-.*/, "", $4); print $4 }'
    else
        new=$(LC_ALL=C pacman -Si kwin 2> /dev/null | sed -n 's/^Version *: *\([0-9.]*\).*/\1/p' | head -n 1)
        old=$(LC_ALL=C pacman -Q kwin 2> /dev/null | awk '{ print $2 }' | sed 's/-.*//')
        [ -n "$new" ] && [ "$new" != "$old" ] && echo "$new"
    fi
    exit 0 ;;
check) tested "$2" "$3" ;;
pacman)
    f=${2:-$HERE/../kwin.tested}
    # (the version the transaction brings: the repositories', as pacman -U
    # of a file cannot be told from here)
    new=$(LC_ALL=C pacman -Si kwin 2> /dev/null | sed -n 's/^Version *: *\([0-9.]*\).*/\1/p' | head -n 1)
    old=$(LC_ALL=C pacman -Q kwin 2> /dev/null | awk '{ print $2 }' | sed 's/-.*//')
    [ -n "$new" ] || exit 0
    [ "$new" = "$old" ] && exit 0
    tested "$new" "$f"
    case $? in
    0) exit 0 ;;
    2) exit 0 ;;
    esac
    t=$(sed -n 's/^tested=//p' "$f" | head -n 1)
    echo "flamingo: KWin $new is not one Flamingo has been checked with yet (tested: Plasma $t)."
    echo "flamingo: Flamingo Plasma's overview, window management or lock screen may misbehave"
    echo "flamingo: until a Flamingo update supports it (flamingo update). The upgrade goes on;"
    echo "flamingo: to wait next time, update the system once Flamingo has caught up."
    exit 0 ;;
*) echo "usage: kwin-tested.sh check VERSION [FILE] | series VERSION | pacman [FILE]" >&2; exit 2 ;;
esac
