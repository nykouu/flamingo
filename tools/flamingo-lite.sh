#!/bin/sh
# Flamingo Lite: Flamingo's shell on another desktop (KDE Plasma's KWin,
# Hyprland, Sway, niri…), as a plain pleamar scene. Not for pleamar-wm's own
# session: there Flamingo is the window manager itself.
#
#   flamingo-lite.sh            starts it, and again if it is killed or
#                               crashes (the autostart entry the installer writes)
#   flamingo-lite.sh restart    stops the one running and starts it again
#                               (Settings › Appearance › Layout to or from Taskbar:
#                               that layout has its own entry file)
#   flamingo-lite.sh stop
#
# It answers `pleamar --say wm …`, as the window manager's shell does:
# Flamingo Settings is the same program for both.
R=$(dirname "$(dirname "$(readlink -f "$0")")")
PIDF="${XDG_RUNTIME_DIR:-/tmp}/flamingo-lite.pid"          # the watcher (this script, start)
CHILD="${XDG_RUNTIME_DIR:-/tmp}/flamingo-lite.child"       # the shell (pleamar)

# (only if it still is ours, not another program with its number)
ours() { tr '\0' ' ' < "/proc/$1/cmdline" 2>/dev/null | grep -q "$2"; }

stop() {
    pid=$(cat "$PIDF" 2>/dev/null)
    # the watcher first, so it does not start the shell again
    if [ -n "$pid" ] && [ "$pid" != "$$" ] && ours "$pid" "flamingo-lite.sh"; then
        kill "$pid" 2>/dev/null
    elif [ -n "$pid" ] && ours "$pid" "lite.*\.plm"; then
        # (a shell started before the watcher: the file held its own number)
        kill "$pid" 2>/dev/null
    fi
    rm -f "$PIDF"
    pid=$(cat "$CHILD" 2>/dev/null)
    if [ -n "$pid" ] && ours "$pid" "lite.*\.plm"; then
        kill "$pid" 2>/dev/null
        for _ in 1 2 3 4 5 6 7 8 9 10; do kill -0 "$pid" 2>/dev/null || break; sleep 0.2; done
    fi
    rm -f "$CHILD"
}

scene() {
    python3 "$R/tools/lite-entry.py" > /dev/null
    layout=$(python3 "$R/tools/flamingo-conf.py" get-all | sed -n 's/^desktop_layout=//p')
    s=lite-run.plm
    # (not written: lite.plm itself, the bar on the first monitor)
    [ -f "$R/$s" ] || s=lite.plm
    [ "$layout" = taskbar ] && [ -f "$R/lite-taskbar.plm" ] && s=lite-taskbar.plm
    echo "$s"
}

# Is there still a session to be the shell of? Not once logind says it is
# closing, nor without a compositor that takes a connection (10 s are given to
# one that crashed and is started again). The watcher outlives a logout when
# it was started by `restart`: the shell it then started, with no session,
# woke xdg-desktop-portal before the next login (2026-12-16).
session() {
    for _ in 1 2 3 4 5 6 7 8 9 10; do
        # (logind not there or not answering: only the compositor is asked)
        if [ -n "${XDG_SESSION_ID:-}" ] && loginctl list-sessions > /dev/null 2>&1; then
            case "$(loginctl show-session "$XDG_SESSION_ID" -p State --value 2>/dev/null)" in
                active|online) ;;
                *) return 1 ;;
            esac
        fi
        python3 -c 'import os, socket
s = socket.socket(socket.AF_UNIX)
s.connect(os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/"), os.environ.get("WAYLAND_DISPLAY") or "wayland-0"))' 2>/dev/null && return 0
        sleep 1
    done
    return 1
}

# xdg-desktop-portal started before the desktop had told systemd its name (by
# something left from the session before) reads no portals.conf and hands
# everything to GTK's backend, for as long as it runs: GTK's file chooser in
# place of the one chosen. Started again, it knows.
portal() {
    command -v systemctl > /dev/null || return 0
    systemctl --user show-environment 2>/dev/null | grep -q '^XDG_CURRENT_DESKTOP=.' || return 0
    pid=$(systemctl --user show xdg-desktop-portal.service -p MainPID --value 2>/dev/null)
    [ "${pid:-0}" -gt 0 ] 2>/dev/null && [ -r "/proc/$pid/environ" ] || return 0
    tr '\0' '\n' < "/proc/$pid/environ" | grep -q '^XDG_CURRENT_DESKTOP=.' && return 0
    echo "flamingo-lite: the portal did not know the desktop; starting it again" >&2
    systemctl --user reset-failed xdg-desktop-portal-gtk.service 2>/dev/null
    systemctl --user try-restart xdg-desktop-portal.service
}

# What tools/file-picker.py says in environment.d is read at login: given to
# the shell here too, for the programs started from it before the next one.
dialogs() {
    f="${XDG_CONFIG_HOME:-$HOME/.config}/environment.d/91-flamingo-file-picker.conf"
    if [ -f "$f" ]; then
        export GTK_USE_PORTAL=1 PLASMA_INTEGRATION_USE_PORTAL=1
    elif [ -n "${GTK_USE_PORTAL:-}" ] && [ -n "${PLASMA_INTEGRATION_USE_PORTAL:-}" ]; then
        unset GTK_USE_PORTAL PLASMA_INTEGRATION_USE_PORTAL
    fi
}

# The watcher: the shell started, and started again whenever it ends without
# being asked to (killed, crashed: Super+Q on its surface, 2026-12-07), a
# second later. Asked to end (stop, restart, the session's end: this script
# is killed first) it stays ended. Five ends within a minute: something is
# wrong with it, and it is left ended rather than started in a loop.
start() {
    case "${XDG_CURRENT_DESKTOP:-}" in
        *pleamar*) echo "flamingo-lite: this is pleamar-wm's session: Flamingo is its window manager already" >&2; exit 1 ;;
    esac
    command -v pleamar > /dev/null || { echo "flamingo-lite: pleamar is not installed" >&2; exit 1; }
    echo $$ > "$PIDF"
    child=""
    trap 'rm -f "$PIDF"; [ -n "$child" ] && kill "$child" 2>/dev/null; exit 0' TERM INT HUP
    ends=""
    portal &
    # (pleamar paints every letter once, at the finest monitor's scale, and
    # shrinks it for the others; its hinting then sets the letters' lines on
    # that scale's pixels, and on a 100 % monitor beside a 130 % one their tops
    # came out shaved (the clock's 8, 2026-12-28). Unhinted, until pleamar
    # paints each scale's letters on their own: docs/pleamar-workarounds.md)
    export PLEAMAR_FONT_HINTING="${PLEAMAR_FONT_HINTING:-none}"
    while :; do
        dialogs
        pleamar --scene "$R/$(scene)" --no-hud --answer-as wm &
        child=$!
        echo "$child" > "$CHILD"
        wait "$child"
        code=$?
        # (asked to end: the pid file is gone, or another watcher took it)
        [ "$(cat "$PIDF" 2>/dev/null)" = "$$" ] || exit 0
        now=$(date +%s)
        ends=$(for t in $ends $now; do [ $((now - t)) -lt 60 ] && echo "$t"; done)
        if [ "$(echo "$ends" | wc -w)" -ge 5 ]; then
            echo "flamingo-lite: the shell ended five times in a minute (last: $code); not started again" >&2
            rm -f "$PIDF" "$CHILD"
            exit 1
        fi
        sleep 1
        session || { echo "flamingo-lite: the session is over; not started again" >&2; rm -f "$PIDF" "$CHILD"; exit 0; }
        # (a newer watcher may have come meanwhile)
        [ "$(cat "$PIDF" 2>/dev/null)" = "$$" ] || exit 0
        echo "flamingo-lite: the shell ended ($code); starting it again" >&2
    done
}

case "${1:-start}" in
    start) stop; start ;;
    stop) stop ;;
    # (on its own: whoever asked, Lite's own logic, ends with the old one)
    # (under a picture of the screen, Flamingo Transition's, KWin's effect from
    # kwin/native/flamingo-transition: the shell's surfaces going and coming
    # back are not seen; the new shell lets it fade, logic/litewin.luau, and
    # it goes by itself after 8 s. Without the effect, nothing.)
    restart)
        gdbus call --session --dest org.kde.KWin --object-path /org/flamingo/Transition \
            --method org.flamingo.Transition.Freeze > /dev/null 2>&1 && sleep 0.15
        setsid -f sh "$0" start > /dev/null 2>&1 ;;
    *) sed -n '2,13p' "$0"; exit 2 ;;
esac
