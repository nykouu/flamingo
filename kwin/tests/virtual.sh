#!/bin/sh
# Flamingo Plasma's KWin packages in a private KWin: `kwin_wayland --virtual`
# draws into memory (no screen), on a private session bus, with a copy of
# this user's KWin config. Three test windows are opened, the overview and the
# app grid toggled through their shortcuts, and a picture taken of each step
# (spectacle). The real session is only read: its kwinrc, and the shell's
# state and apps from its bridge (org.flamingo.Lite State/Apps), which
# virtual-lite.py serves to the private KWin. Its own windows, buses and
# settings go with it.
#
#   sh kwin/tests/virtual.sh [OUT]     (default .status/kt): 0-desktop.png
#       1-overview.png 2-appgrid.png 3-closed.png, 4-tiled.png and
#       5-untiled.png (tiling on, then off: 5 should be 0 again), 6-extra.png
#       (with EXTRA="a command", EXTRA_WAIT seconds after starting it), drive.txt (each
#       step, and whether KWin had the effects), kwin.txt (KWin's own words),
#       told.txt (what the overview told the shell), state.json, apps.json
#
# Needs kwin_wayland, spectacle, Qt 6's qml, gdbus, dbus-run-session and
# python3 with gi: all there with Plasma. No gestures (nothing can make them
# here) and no shell (its polkit agent would be a second one).
R=$(dirname "$(dirname "$(dirname "$(readlink -f "$0")")")")
T=$R/kwin/tests
OUT=$(readlink -f "${1:-$R/.status/kt}")
W=$(mktemp -d "${TMPDIR:-/tmp}/flamingo-kwin.XXXXXX")
for p in kwin_wayland spectacle gdbus dbus-run-session; do
    command -v $p > /dev/null || { echo "virtual.sh: $p is not installed" >&2; exit 1; }
done
QML=$(command -v qml6 || command -v qml-qt6 || command -v qml)
[ -n "$QML" ] || { echo "virtual.sh: Qt 6's qml program is not installed" >&2; exit 1; }
rm -rf "$OUT"
mkdir -p "$W/run" "$W/cfg" "$W/cache" "$OUT"
chmod 700 "$W/run"
for f in kwinrc kdeglobals kcminputrc kxkbrc; do
    [ -f "${XDG_CONFIG_HOME:-$HOME/.config}/$f" ] && cp "${XDG_CONFIG_HOME:-$HOME/.config}/$f" "$W/cfg/"
done
# the installed effect, not a reload's copy (tools/plasma-reload.sh)
[ -f "$W/cfg/kwinrc" ] && sed -i '/^Live=/d' "$W/cfg/kwinrc"
# the title bars: tools/plasma-deco.py's theme in this KWin's own data folder
# (first: XDG_DATA_HOME below), chosen in its own kwinrc copy. DECO_JSON: what
# the shell would say, e.g. '{"dark":false,"wc":2,"right":"minimize,maximize,close"}';
# without it, the copy the running shell wrote (its colours now), or the defaults.
mkdir -p "$W/data/aurorae/themes"
USERDATA=${XDG_DATA_HOME:-$HOME/.local/share}
live=$(ls -d "$USERDATA"/aurorae/themes/Flamingo-[AB] 2> /dev/null | head -n 1)
if [ -z "${DECO_JSON:-}" ] && [ -n "$live" ]; then
    cp -r "$live" "$W/data/aurorae/themes/Flamingo-A"
    [ "$(basename "$live")" = Flamingo-A ] || mv "$W/data/aurorae/themes/Flamingo-A/Flamingo-Brc" "$W/data/aurorae/themes/Flamingo-A/Flamingo-Arc"
    echo "title bars: the shell's ($live)" >> "$OUT/info.txt"
else
    printf '%s' "${DECO_JSON:-}" | python3 "$R/tools/plasma-deco.py" apply --no-kwin --data "$W/data" > /dev/null 2>> "$OUT/info.txt"
    echo "title bars: ${DECO_JSON:-the defaults}" >> "$OUT/info.txt"
fi
for kv in "library org.kde.kwin.aurorae.v2" "theme __aurorae__svg__Flamingo-A" "BorderSize None" "BorderSizeAuto false" \
          "ButtonsOnLeft " "ButtonsOnRight IAX"; do
    XDG_CONFIG_HOME="$W/cfg" kwriteconfig6 --file kwinrc --group org.kde.kdecoration2 --key "${kv%% *}" "${kv#* }"
done
XDG_CONFIG_HOME="$W/cfg" kwriteconfig6 --file kdeglobals --group WM --key activeFont "Adwaita Sans,11,-1,5,700,0,0,0,0,0,0,0,0,0,0,1"
{
    echo "kwin: $(kwin_wayland --version 2>&1)"
    echo "qml: $QML"
} >> "$OUT/info.txt"
python3 "$T/virtual-lite.py" capture "$OUT" 2>> "$OUT/info.txt"

cat > "$W/drive.sh" << 'IN'
#!/bin/sh
# inside the private KWin (WAYLAND_DISPLAY is its socket): OUT T QML
OUT=$1
T=$2
QML=$3
log() { echo "$(date +%T.%N | cut -c1-12) $*" >> "$OUT/drive.txt"; }
shot() {
    timeout 15 spectacle -b -n -f -o "$OUT/$1.png" >> "$OUT/drive.txt" 2>&1
    if [ -f "$OUT/$1.png" ]; then log "picture $1"; else log "picture $1 FAILED"; fi
}
loaded() {
    printf '%s loaded: ' "$1" >> "$OUT/drive.txt"
    gdbus call --session --timeout 5 --dest org.kde.KWin --object-path /Effects \
        --method org.kde.kwin.Effects.isEffectLoaded "$1" >> "$OUT/drive.txt" 2>&1
}
key() {
    log "shortcut $1"
    gdbus call --session --timeout 5 --dest org.kde.kglobalaccel --object-path /component/kwin \
        --method org.kde.kglobalaccel.Component.invokeShortcut "$1" > /dev/null 2>> "$OUT/drive.txt"
}
python3 "$T/virtual-lite.py" serve "$OUT" >> "$OUT/drive.txt" 2>&1 &
sleep 0.5
loaded flamingo-overview
loaded flamingo-windows
for n in 1 2 3; do
    "$QML" "$T/virtual-window.qml" -- $n >> "$OUT/clients.txt" 2>&1 &
    sleep 0.7
done
sleep 2
shot 0-desktop
# EXTRA: one more program to look at, alone over the others (its picture: 6-extra)
if [ -n "${EXTRA:-}" ]; then
    log "extra: $EXTRA"
    sh -c "$EXTRA" >> "$OUT/extra.txt" 2>&1 &
    sleep "${EXTRA_WAIT:-8}"
    shot 6-extra
fi
key "Flamingo Overview"; sleep 1.5; shot 1-overview
key "Flamingo App Grid"; sleep 1.5; shot 2-appgrid
# (the app grid's shortcut again leaves the overview, as GNOME's Super+A)
key "Flamingo App Grid"; sleep 1.5; shot 3-closed
# tiling (kwin/scripts/flamingo-wm) on, then off again: laid out without
# title bars, then back where they were with them (this KWin's own kwinrc copy)
tiling() {
    log "tiling $1"
    kwriteconfig6 --file kwinrc --group Script-flamingo-wm --key Tiling "$1"
    gdbus call --session --timeout 5 --dest org.kde.KWin --object-path /KWin --method org.kde.KWin.reconfigure > /dev/null 2>> "$OUT/drive.txt"
}
tiling true; sleep 1.5; shot 4-tiled
tiling false; sleep 1.5; shot 5-untiled
# the focused window carried to the next workspace (kwin/scripts/flamingo-wm
# carryTo): mid-slide it stays still over the sliding workspaces (Core.qml
# carried), then it is there; and back
key "FlamingoWindowToNext"; sleep 0.12; shot 7-carrying
sleep 1.5; shot 8-carried
key "FlamingoWindowToPrevious"; sleep 1.5; shot 9-back
log done
IN
cat > "$W/inner.sh" << IN
#!/bin/sh
export XDG_RUNTIME_DIR=$W/run XDG_CONFIG_HOME=$W/cfg XDG_CACHE_HOME=$W/cache
export XDG_CURRENT_DESKTOP=KDE KDE_FULL_SESSION=true QT_QPA_PLATFORM=wayland
export EXTRA='${EXTRA:-}' EXTRA_WAIT='${EXTRA_WAIT:-8}'
export XDG_DATA_HOME=$W/data XDG_DATA_DIRS=$USERDATA:\${XDG_DATA_DIRS:-/usr/local/share:/usr/share}
unset WAYLAND_DISPLAY DISPLAY WAYLAND_SOCKET
exec kwin_wayland --virtual --width 1920 --height 1080 --socket flamingo-virtual \\
    --no-lockscreen --no-kactivities --exit-with-session "sh $W/drive.sh $OUT $T $QML"
IN
# its own process group, ended whole (with what its private bus started)
setsid timeout -k 5 75 dbus-run-session -- sh "$W/inner.sh" > "$OUT/kwin.txt" 2>&1 &
pid=$!
wait $pid
echo "kwin ended: $?" >> "$OUT/info.txt"
pg=$(ps -o pgid= -p $pid 2> /dev/null | tr -d ' ')
[ -n "$pg" ] && kill -- -"$pg" 2> /dev/null
rm -rf "$W"
grep -c "^.* picture .* FAILED\|FAILED" "$OUT/drive.txt" > /dev/null && echo "virtual.sh: something failed (see $OUT/drive.txt)" >&2
ls "$OUT"/*.png 2> /dev/null
