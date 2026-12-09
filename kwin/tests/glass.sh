#!/bin/sh
# Flamingo's Window Effect (kwin/native/flamingo-glass) in a private KWin, as
# virtual.sh runs one: the effect built into a folder of its own (QT_PLUGIN_PATH,
# nothing installed), a window of stripes and a see-through one over it, and
# a picture with each mode: 0-none.png, 1-blur.png, 2-glass.png, and the
# overview with Liquid Glass kept on the windows' pictures (3-overview.png,
# the installed flamingo-overview effect; the shell's state as virtual.sh
# serves it), and Blur Windows Behind off (4-wallpaper.png: a picture of
# its own as the wallpaper, yellow above, blue below, a white dot top left,
# behind the glass in place of the stripes), and Blur Websites (5-solid,
# 6-webblur, 7-solid-none: the test window taken for Firefox) in OUT
# (default .status/kg); kwin.txt has KWin's words, drive.txt the steps.
#   sh kwin/tests/glass.sh [OUT]       (EXTRA_INC: see build.sh)
# SPDX-License-Identifier: GPL-3.0-or-later
R=$(dirname "$(dirname "$(dirname "$(readlink -f "$0")")")")
T=$R/kwin/tests
OUT=$(readlink -f "${1:-$R/.status/kg}")
W=$(mktemp -d "${TMPDIR:-/tmp}/flamingo-glass.XXXXXX")
QML=$(command -v qml6 || command -v qml-qt6 || command -v qml)
rm -rf "$OUT"
mkdir -p "$W/run" "$W/cfg" "$W/cache" "$W/plugins/kwin/effects/plugins" "$OUT"
chmod 700 "$W/run"
sh "$R/kwin/native/flamingo-glass/build.sh" "$W/build" > "$OUT/build.txt" 2>&1 || { echo "glass.sh: the build failed (see $OUT/build.txt)" >&2; exit 1; }
cp "$W/build/flamingo_glass.so" "$W/plugins/kwin/effects/plugins/"
for f in kdeglobals; do
    [ -f "${XDG_CONFIG_HOME:-$HOME/.config}/$f" ] && cp "${XDG_CONFIG_HOME:-$HOME/.config}/$f" "$W/cfg/"
done
w() { XDG_CONFIG_HOME="$W/cfg" kwriteconfig6 --file kwinrc --group "$1" --key "$2" "$3"; }
w Plugins flamingo_glassEnabled true
w Plugins blurEnabled false
w Effect-flamingo_glass Mode 0
w Effect-flamingo_glass TintColor "#222226"
w Plugins flamingo-overviewEnabled true
w Effect-flamingo-overview GlassTint "#222226"
python3 "$T/virtual-lite.py" capture "$OUT" 2>> "$OUT/drive.txt"
mkdir -p "$W/cache/flamingo"
python3 - "$W/cache/flamingo/lens.png" << 'PY'
import sys
from PIL import Image, ImageDraw
im = Image.new("RGB", (1920, 1080), "#f6d32d")
d = ImageDraw.Draw(im)
d.rectangle((0, 540, 1920, 1080), fill="#1c71d8")
d.ellipse((60, 60, 260, 260), fill="#ffffff")
im.save(sys.argv[1])
PY

cat > "$W/drive.sh" << 'IN'
#!/bin/sh
OUT=$1; T=$2; QML=$3
log() { echo "$(date +%T.%N | cut -c1-12) $*" >> "$OUT/drive.txt"; }
shot() {
    timeout 15 spectacle -b -n -f -o "$OUT/$1.png" >> "$OUT/drive.txt" 2>&1
    if [ -f "$OUT/$1.png" ]; then log "picture $1"; else log "picture $1 FAILED"; fi
}
mode() {
    kwriteconfig6 --file kwinrc --group Effect-flamingo_glass --key Mode "$1"
    gdbus call --session --timeout 5 --dest org.kde.KWin --object-path /Effects \
        --method org.kde.kwin.Effects.reconfigureEffect flamingo_glass >> "$OUT/drive.txt" 2>&1
    log "mode $1"
}
python3 "$T/virtual-lite.py" serve "$OUT" >> "$OUT/drive.txt" 2>&1 &
sleep 0.5
printf 'loaded: ' >> "$OUT/drive.txt"
gdbus call --session --timeout 5 --dest org.kde.KWin --object-path /Effects \
    --method org.kde.kwin.Effects.isEffectLoaded flamingo_glass >> "$OUT/drive.txt" 2>&1
"$QML" "$T/glass-window.qml" -- stripes >> "$OUT/clients.txt" 2>&1 &
sleep 1.2
"$QML" "$T/glass-window.qml" -- glass >> "$OUT/clients.txt" 2>&1 &
sleep 2
shot 0-none
mode 1; sleep 1; shot 1-blur
mode 2; sleep 1; shot 2-glass
kwriteconfig6 --file kwinrc --group Effect-flamingo-overview --key Glass 2
gdbus call --session --timeout 5 --dest org.kde.KWin --object-path /Effects \
    --method org.kde.kwin.Effects.reconfigureEffect flamingo-overview >> "$OUT/drive.txt" 2>&1
gdbus call --session --timeout 5 --dest org.kde.kglobalaccel --object-path /component/kwin \
    --method org.kde.kglobalaccel.Component.invokeShortcut "Flamingo Overview" > /dev/null 2>> "$OUT/drive.txt"
sleep 1.5; shot 3-overview
gdbus call --session --timeout 5 --dest org.kde.kglobalaccel --object-path /component/kwin \
    --method org.kde.kglobalaccel.Component.invokeShortcut "Flamingo Overview" > /dev/null 2>> "$OUT/drive.txt"
sleep 1.5
kwriteconfig6 --file kwinrc --group Effect-flamingo_glass --key Behind false
mode 1; sleep 1; shot 4-wallpaper
# Blur Websites (Firefox and Zen: here the test window, by its class): off, a
# solid backdrop (5-solid); on, the glass (6-webblur); off with no Effect at
# all, solid still (7-solid-none)
kwriteconfig6 --file kwinrc --group Effect-flamingo_glass --key Behind true
kwriteconfig6 --file kwinrc --group Effect-flamingo_glass --key WebApps "qml,org.qt-project.qml,glass-window"
kwriteconfig6 --file kwinrc --group Effect-flamingo_glass --key Websites false
mode 1; sleep 1; shot 5-solid
kwriteconfig6 --file kwinrc --group Effect-flamingo_glass --key Websites true
mode 1; sleep 1; shot 6-webblur
kwriteconfig6 --file kwinrc --group Effect-flamingo_glass --key Websites false
mode 0; sleep 1; shot 7-solid-none
log done
IN
cat > "$W/inner.sh" << IN
#!/bin/sh
export XDG_RUNTIME_DIR=$W/run XDG_CONFIG_HOME=$W/cfg XDG_CACHE_HOME=$W/cache
export XDG_CURRENT_DESKTOP=KDE KDE_FULL_SESSION=true QT_QPA_PLATFORM=wayland
export QT_PLUGIN_PATH=$W/plugins\${QT_PLUGIN_PATH:+:\$QT_PLUGIN_PATH}
unset WAYLAND_DISPLAY DISPLAY WAYLAND_SOCKET
exec kwin_wayland --virtual --width 1920 --height 1080 --socket flamingo-glass \\
    --no-lockscreen --no-kactivities --exit-with-session "sh $W/drive.sh $OUT $T $QML"
IN
setsid timeout -k 5 60 dbus-run-session -- sh "$W/inner.sh" > "$OUT/kwin.txt" 2>&1 &
pid=$!
wait $pid
pg=$(ps -o pgid= -p $pid 2> /dev/null | tr -d ' ')
[ -n "$pg" ] && kill -- -"$pg" 2> /dev/null
rm -rf "$W"
ls "$OUT"/*.png 2> /dev/null
