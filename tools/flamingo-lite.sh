#!/bin/sh
# Flamingo Lite: Flamingo's shell on another desktop (KDE Plasma's KWin,
# Hyprland, Sway, niri…), as a plain pleamar scene. Not for pleamar-wm's own
# session: there Flamingo is the window manager itself.
#
#   flamingo-lite.sh            starts it (the autostart entry the installer writes)
#   flamingo-lite.sh restart    stops the one running and starts it again
#                               (Settings › Appearance › Layout to or from Taskbar:
#                               that layout has its own entry file)
#   flamingo-lite.sh stop
#
# It answers `pleamar --say wm …`, as the window manager's shell does:
# Flamingo Settings is the same program for both.
R=$(dirname "$(dirname "$(readlink -f "$0")")")
PIDF="${XDG_RUNTIME_DIR:-/tmp}/flamingo-lite.pid"

stop() {
    pid=$(cat "$PIDF" 2>/dev/null)
    # (only if it still is Flamingo Lite, not another program with its number)
    if [ -n "$pid" ] && tr '\0' ' ' < "/proc/$pid/cmdline" 2>/dev/null | grep -q "lite.*\.plm"; then
        kill "$pid" 2>/dev/null
        for _ in 1 2 3 4 5 6 7 8 9 10; do kill -0 "$pid" 2>/dev/null || break; sleep 0.2; done
    fi
    rm -f "$PIDF"
}

start() {
    case "${XDG_CURRENT_DESKTOP:-}" in
        *pleamar*) echo "flamingo-lite: this is pleamar-wm's session: Flamingo is its window manager already" >&2; exit 1 ;;
    esac
    command -v pleamar > /dev/null || { echo "flamingo-lite: pleamar is not installed" >&2; exit 1; }
    python3 "$R/tools/lite-entry.py" > /dev/null
    layout=$(python3 "$R/tools/flamingo-conf.py" get-all | sed -n 's/^desktop_layout=//p')
    scene=lite.plm
    [ "$layout" = taskbar ] && scene=lite-taskbar.plm
    echo $$ > "$PIDF"
    exec pleamar --scene "$R/$scene" --no-hud --answer-as wm
}

case "${1:-start}" in
    start) stop; start ;;
    stop) stop ;;
    # (on its own: whoever asked, Lite's own logic, ends with the old one)
    restart) setsid -f sh "$0" start > /dev/null 2>&1 ;;
    *) sed -n '2,13p' "$0"; exit 2 ;;
esac
