#!/bin/sh
# Flamingo Plasma: what was changed, loaded again in the Plasma session that
# is running, without logging out. Run it in that session (a terminal there).
#
#   tools/plasma-reload.sh              everything below
#   tools/plasma-reload.sh overview     KWin's overview effect (kwin/effects/flamingo-overview)
#   tools/plasma-reload.sh windows      the window animations (kwin/effects/flamingo-windows)
#   tools/plasma-reload.sh wm           the window management script (kwin/scripts/flamingo-wm)
#   tools/plasma-reload.sh shell        the shell: the bar, the dock, its logic and its bridge to KWin
#   (several can be named)
#
#   --no-check   do not run the checks first (kwin/tests/run.sh, node --check)
#   --force      load it even if a check failed
#
# The overview is QML, and KWin keeps every QML file it has read for as long
# as it runs: taken out and loaded again, it would be the one read the first
# time. So its files are copied to a new folder under $XDG_RUNTIME_DIR, the
# folder is named in kwinrc ([Effect-flamingo-overview] Live), and the effect
# is loaded again: main.qml, which KWin remembers, makes the effect from
# that folder (it says how). The folder goes with the session; after a login
# the effect is the installed one again, which by then is the same.
# main.qml itself, the effect's metadata.json, and anything KWin reads once
# at its start show only after the next login: this says so when they are newer.
R=$(dirname "$(dirname "$(readlink -f "$0")")")
DATA=${XDG_DATA_HOME:-$HOME/.local/share}
RUN=${XDG_RUNTIME_DIR:-/tmp}
STARTED=$(date +%s)

check=1
force=0
parts=
for a in "$@"; do
    case "$a" in
        --no-check) check=0 ;;
        --force) force=1 ;;
        overview | windows | wm | shell) parts="$parts $a" ;;
        all) parts="overview windows wm shell" ;;
        *) sed -n '2,25p' "$0" | sed 's/^# \{0,1\}//'; exit 2 ;;
    esac
done
[ -n "$parts" ] || parts="overview windows wm shell"
want() { case " $parts " in *" $1 "*) return 0 ;; esac; return 1; }
have() { command -v "$1" > /dev/null 2>&1; }
say() { printf '%-5s %s\n' "$1" "$2"; }

# KWin, over the session bus: PATH METHOD ARGUMENT…
kwin() {
    p=$1
    m=$2
    shift 2
    gdbus call --session --timeout 8 --dest org.kde.KWin --object-path "$p" --method "$m" "$@" 2>&1
}

have gdbus || { echo "plasma-reload: gdbus (glib) is not installed" >&2; exit 1; }
if ! kwin /KWin org.freedesktop.DBus.Peer.Ping > /dev/null; then
    echo "plasma-reload: KWin does not answer on this session's bus. Run this in a terminal inside the Plasma session" >&2
    echo "  (this desktop: ${XDG_CURRENT_DESKTOP:-unknown})" >&2
    exit 1
fi
if [ ! -e "$DATA/kwin/effects/flamingo-overview/metadata.json" ]; then
    echo "plasma-reload: Flamingo Plasma is not installed for this user (no $DATA/kwin/effects/flamingo-overview)." >&2
    echo "  Run the installer and choose Flamingo Plasma first." >&2
    exit 1
fi

# ---- the checks first: a part that fails them is not loaded
bad=
if [ "$check" = 1 ]; then
    OUT=$(mktemp)
    if want overview; then
        if have qml6 || have qml-qt6 || have qml || [ -x /usr/lib/qt6/bin/qml ]; then
            if sh "$R/kwin/tests/run.sh" > "$OUT" 2>&1; then
                say ok "check: the overview effect outside KWin"
            else
                say FAIL "check: the overview effect outside KWin"
                tail -n 10 "$OUT" | sed 's/^/      /'
                bad="$bad overview"
            fi
        else
            say skip "check: the overview effect (Qt 6's qml program is not installed)"
        fi
    fi
    if have node; then
        for pair in "windows:kwin/effects/flamingo-windows/contents/code/main.js" "wm:kwin/scripts/flamingo-wm/contents/code/main.js"; do
            part=${pair%%:*}
            file=${pair#*:}
            want "$part" || continue
            if node --check "$R/$file" > "$OUT" 2>&1; then
                say ok "check: $file parses"
            else
                say FAIL "check: $file"
                tail -n 6 "$OUT" | sed 's/^/      /'
                bad="$bad $part"
            fi
        done
    fi
    rm -f "$OUT"
fi
skip() {
    [ "$force" = 1 ] && return 1
    case " $bad " in *" $1 "*) say skip "$2: its check failed (--force loads it anyway)"; return 0 ;; esac
    return 1
}

failed=0
loaded() { case "$1" in *true*) return 0 ;; esac; return 1; }

# ---- KWin's overview: from a new folder (above)
if want overview && ! skip overview "the overview effect"; then
    live="$RUN/flamingo-overview/$STARTED-$$"
    mkdir -p "$live" && cp "$R"/kwin/effects/flamingo-overview/contents/ui/* "$live/"
    tool=$(command -v kwriteconfig6 || command -v kwriteconfig5)
    if [ -n "$tool" ] && [ -e "$live/Core.qml" ]; then
        "$tool" --file kwinrc --group Effect-flamingo-overview --key Live "$live"
        # (KWin reads kwinrc again a moment after it is told to)
        kwin /KWin org.kde.KWin.reconfigure > /dev/null
        sleep 1
    else
        say FAIL "the overview effect: kwriteconfig6 is not installed (KWin cannot be told where the new files are)"
        failed=1
    fi
    kwin /Effects org.kde.kwin.Effects.unloadEffect flamingo-overview > /dev/null
    if loaded "$(kwin /Effects org.kde.kwin.Effects.loadEffect flamingo-overview)"; then
        say ok "the overview effect is loaded again"
    else
        say FAIL "the overview effect did not load (KWin's own words are below, if it logged any)"
        failed=1
        if have journalctl && journalctl --user -b --since "@$STARTED" -o cat 2> /dev/null | grep -q "flamingo-overview/contents/ui/main.qml"; then
            say note "KWin names main.qml: the one it read at its start had a fault, and it keeps that file (and its fault) until it ends."
            say note "Log out and in once; after that, changes load with this tool."
        fi
    fi
    # the copies before this one
    for d in "$RUN"/flamingo-overview/*; do
        [ "$d" = "$live" ] || rm -rf "$d"
    done
    # what KWin read at its start and will not read again
    pid=$(pgrep -u "$(id -u)" -x kwin_wayland 2> /dev/null | head -n 1)
    [ -n "$pid" ] || pid=$(pgrep -u "$(id -u)" -x kwin_x11 2> /dev/null | head -n 1)
    if [ -n "$pid" ] && [ -e "/proc/$pid" ]; then
        since=$(stat -c %Y "/proc/$pid")
        for f in contents/ui/main.qml metadata.json; do
            if [ "$(stat -c %Y "$R/kwin/effects/flamingo-overview/$f")" -gt "$since" ]; then
                say note "the overview's $f changed since KWin started: that file shows after the next login"
            fi
        done
    fi
fi

# ---- the window animations: a script of its own each time it is loaded
if want windows && ! skip windows "the window animations"; then
    kwin /Effects org.kde.kwin.Effects.unloadEffect flamingo-windows > /dev/null
    if loaded "$(kwin /Effects org.kde.kwin.Effects.loadEffect flamingo-windows)"; then
        say ok "the window animations are loaded again"
    else
        say FAIL "the window animations did not load"
        failed=1
    fi
fi

# ---- the window management script: taken out, and KWin's enabled scripts started
if want wm && ! skip wm "the window management script"; then
    kwin /Scripting org.kde.kwin.Scripting.unloadScript flamingo-wm > /dev/null
    kwin /Scripting org.kde.kwin.Scripting.start > /dev/null
    if loaded "$(kwin /Scripting org.kde.kwin.Scripting.isScriptLoaded flamingo-wm)"; then
        say ok "the window management script is loaded again"
    else
        say FAIL "the window management script did not load (is it enabled? kwinrc [Plugins] flamingo-wmEnabled)"
        failed=1
    fi
fi

# ---- the shell: the scene reads itself again when a file is saved, but its
# logic and its bridge to KWin start anew only with it (after KWin's parts:
# the bridge asks KWin whether the overview is there)
if want shell; then
    case "${XDG_CURRENT_DESKTOP:-}" in
        *pleamar*) say skip "the shell: this is pleamar-wm's session" ;;
        *)
            # Never `systemctl --user restart` its autostart unit: whatever was
            # launched from the dock or the app grid lives in that unit too, and
            # a restart ends all of it (2026-12-06: it closed the owner's
            # terminals). A service of its own instead, with the session's
            # environment (the user manager's: WAYLAND_DISPLAY is KWin's, not
            # this terminal's); flamingo-lite.sh start stops the old shell alone.
            if have systemd-run && systemd-run --user --collect --quiet -p ExitType=cgroup \
                --unit "flamingo-shell-$STARTED-$$" sh "$R/tools/flamingo-lite.sh" start; then
                say ok "the shell is starting again (flamingo-shell-$STARTED-$$)"
            else
                sock=$(pgrep -u "$(id -u)" -a -x kwin_wayland 2> /dev/null | sed -n 's/.*--socket \([^ ]*\).*/\1/p' | head -n 1)
                WAYLAND_DISPLAY=${sock:-$WAYLAND_DISPLAY} sh "$R/tools/flamingo-lite.sh" restart
                say ok "the shell is starting again"
            fi
            ;;
    esac
fi

# ---- what KWin said meanwhile (its warnings name the file and the line)
if have journalctl; then
    said=$(journalctl --user -b --since "@$STARTED" -o cat 2> /dev/null | grep -i "flamingo\|\.qml" | tail -n 20)
    if [ -n "$said" ]; then
        echo "KWin said:"
        echo "$said" | sed 's/^/      /'
    fi
fi
exit "$failed"
