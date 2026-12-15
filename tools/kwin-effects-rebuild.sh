#!/bin/sh
# Flamingo Plasma: Flamingo's KWin effects built again for the KWin now
# installed, run by pacman after it changed KWin, KDecoration or Qt
# (tools/90-flamingo-kwin-effects.hook). KWin refuses an effect built for
# another KWin, and then Flamingo Glass and the rounded corners are gone.
#
# Root runs root's own copy (/usr/local/libexec/flamingo/kwin-effects-rebuild,
# installer/kwinfx.go). Nothing the user can write runs as root: the builds
# run as the user who installed Flamingo (/etc/flamingo/kwin-effects.conf,
# root's too), and root only copies the plugins they made into Qt's plugin
# folder, those already installed there, once they say they are for this
# KWin. It never fails pacman's transaction; what it did goes in
# /var/log/flamingo-kwin-effects.log.
# SPDX-License-Identifier: GPL-3.0-or-later
# (the two paths can be given, for tools/test-kwin-hook.sh; pacman runs hooks
# with an environment of its own)
CONF=${FLAMINGO_KWIN_CONF:-/etc/flamingo/kwin-effects.conf}
LOG=${FLAMINGO_KWIN_LOG:-/var/log/flamingo-kwin-effects.log}
get() { sed -n "s/^$1=//p" "$CONF" | head -n 1; }
say() { echo "flamingo: $*"; echo "$(date '+%F %T') $*" >> "$LOG"; }
[ -r "$CONF" ] || exit 0
U=$(get user)
H=$(get home)
SRC=$(get src)
WORK=$(get work)
MAN=$(get manifests)
XI=$(get extra_inc)
id -u "$U" > /dev/null 2>&1 || { say "no user \"$U\": nothing built"; exit 0; }
V=$(kwin_wayland --version 2> /dev/null | awk '{ print $2 }')
[ -n "$V" ] || exit 0

PLUG=$(qtpaths6 --query QT_INSTALL_PLUGINS 2> /dev/null)
if [ ! -d "$PLUG" ]; then
    for d in /usr/lib/qt6/plugins /usr/lib64/qt6/plugins /usr/lib/x86_64-linux-gnu/qt6/plugins; do
        [ -d "$d" ] && { PLUG=$d; break; }
    done
fi
FX=$PLUG/kwin/effects/plugins

# (as the user, in their home, with a plain PATH)
as_user() { runuser -u "$U" -- env HOME="$H" USER="$U" LOGNAME="$U" PATH=/usr/local/bin:/usr/bin:/bin LANG=C.UTF-8 "$@"; }
# the KWin a plugin was built for (its interface id: EffectPluginFactory6.8.4)
built_for() { grep -ao 'org\.kde\.kwin\.EffectPluginFactory[0-9.]*[0-9]' "$1" 2> /dev/null | head -n 1 | sed 's/.*Factory//'; }

echo "$(date '+%F %T') KWin $V" >> "$LOG"

# Flamingo's own (Glass, Transition): kwin/native/<folder>/build.sh
for e in flamingo-glass:flamingo_glass:"Flamingo Glass" flamingo-transition:flamingo_transition:"Flamingo Transition"; do
    dir=${e%%:*}; rest=${e#*:}; id=${rest%%:*}; name=${rest#*:}
    if [ -f "$FX/$id.so" ] && [ "$(built_for "$FX/$id.so")" != "$V" ]; then
        OUT=$WORK/$dir
        if as_user env ${XI:+EXTRA_INC=$XI} sh "$SRC/kwin/native/$dir/build.sh" "$OUT" >> "$LOG" 2>&1 &&
            [ "$(built_for "$OUT/$id.so")" = "$V" ]; then
            install -m 755 -o root -g root "$OUT/$id.so" "$FX/$id.so" &&
                say "$name built for KWin $V: it loads at the next login"
        else
            say "$name did not build for KWin $V (see $LOG): run flamingo update"
        fi
    fi
done

# Rounded Corners: the installer's own clone and build folder, built again
# there; its plugins put where its install manifest says
if [ -f "$FX/kwin4_effect_shapecorners.so" ] && [ "$(built_for "$FX/kwin4_effect_shapecorners.so")" != "$V" ]; then
    B=$WORK/KDE-Rounded-Corners/build
    M=$MAN/kwin4_effect_shapecorners.manifest
    if [ -d "$B" ] && [ -r "$M" ]; then
        if as_user cmake --build "$B" -j "$(nproc)" >> "$LOG" 2>&1; then
            grep '^/usr/.*\.so$' "$M" | while read -r dst; do
                case "$dst" in *..*) continue ;; esac
                src=$(find "$B" -type f -name "$(basename "$dst")" | head -n 1)
                [ -n "$src" ] && install -m 755 -o root -g root "$src" "$dst"
            done
        fi
        if [ "$(built_for "$FX/kwin4_effect_shapecorners.so")" = "$V" ]; then
            say "Rounded Corners built for KWin $V: it loads at the next login"
        else
            say "Rounded Corners did not build for KWin $V (see $LOG): run flamingo update"
        fi
    else
        say "Rounded Corners was not built by Flamingo here (an AUR package?): rebuild it with your AUR helper"
    fi
fi
exit 0
