#!/bin/sh
# Flamingo Plasma's overview effect, run outside KWin: its QML with KWin's
# and Kirigami's types stood in for (stubs/: plain QML with the same names),
# in Qt's own `qml` program, drawn in memory. It says whether the effect
# loads without errors and whether its states behave (open, the app grid,
# the swipes, a window carried to another workspace); it says nothing of
# KWin itself (thumbnails, input, gestures, the shell's bar).
#
#   run.sh            the states (states.qml): "ALL OK", or what failed
#   run.sh look DIR   pictures of the views into DIR (look.qml)
#   run.sh switcher [DIR]   the app switcher (kwin/tabbox: switcher.qml), its picture in DIR
#   run.sh lock [DIR]       Plasma's lock screen (kwin/lockscreen: lockscreen.qml), its pictures in DIR
#   run.sh previews [DIR]   the taskbar's window previews (kwin/previews: previews.qml), a picture in DIR
#
# Needs Qt 6's qml and Qt Quick (Debian/Ubuntu: qml-qt6 qml6-module-qtquick
# qml6-module-qtquick-window qml6-module-qtqml-workerscript).
HERE=$(dirname "$(readlink -f "$0")")
QML=$(command -v qml6 || command -v qml-qt6 || command -v qml || echo /usr/lib/qt6/bin/qml)
[ -x "$QML" ] || { echo "kwin/tests: Qt 6's qml program is not installed" >&2; exit 2; }
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
mkdir "$WORK/fx"
cp "$HERE"/../effects/flamingo-overview/contents/ui/* "$WORK/fx/"
# (a type's file starts with a capital; the attached SceneView cannot be stood in for)
mv "$WORK/fx/main.qml" "$WORK/fx/MainEffect.qml"
sed -i -e 's/readonly property var screen: KWin.SceneView.screen/readonly property var screen: KWin.Workspace.viewScreen/' \
    -e 's/KWin.SceneView.currentDesktop/KWin.Workspace.viewDesktop/' "$WORK/fx/ScreenView.qml"
# a second copy, as tools/plasma-reload.sh makes one, told apart by a number
mkdir "$WORK/live"
cp "$HERE"/../effects/flamingo-overview/contents/ui/* "$WORK/live/"
sed -i 's/readonly property int time: 250 /readonly property int time: 251 /' "$WORK/live/Core.qml"
what=states.qml
out=$WORK/live
if [ "$1" = switcher ]; then
    # kwin/tabbox/flamingo-switcher: its states and a picture (in DIR, or here)
    out=${2:-$WORK}
    mkdir -p "$out"
    cp "$HERE/switcher.qml" "$WORK/"
    QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software timeout 60 "$QML" -I "$HERE/stubs" "$WORK/switcher.qml" -- \
        "$HERE/../tabbox/flamingo-switcher/contents/ui/main.qml" "$out" > "$WORK/log" 2>&1
    grep -v "XDG_RUNTIME_DIR\|^qml: DBUS" "$WORK/log"
    if grep -q "FAIL\|Error\|unavailable\|is not defined\|Unable to assign\|Cannot read property\|Cannot assign\|could not be\|Binding loop\|failed to load" "$WORK/log"; then
        exit 1
    fi
    grep -q "ALL OK" "$WORK/log"
    exit $?
fi
if [ "$1" = previews ]; then
    # kwin/previews: the window previews' states and a picture (in DIR, or here)
    out=${2:-$WORK}
    mkdir -p "$out"
    cp "$HERE/previews.qml" "$WORK/"
    QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software timeout 60 "$QML" -I "$HERE/stubs" "$WORK/previews.qml" -- \
        "$HERE/../previews/main.qml" "$out" > "$WORK/log" 2>&1
    grep -v "XDG_RUNTIME_DIR\|^qml: DBUS" "$WORK/log"
    if grep -q "FAIL\|Error\|unavailable\|is not defined\|Unable to assign\|Cannot read property\|Cannot assign\|could not be\|Binding loop\|failed to load" "$WORK/log"; then
        exit 1
    fi
    grep -q "ALL OK" "$WORK/log"
    exit $?
fi
if [ "$1" = lock ]; then
    # kwin/lockscreen/org.flamingo.lockscreen: Plasma's lock screen, with a
    # stand-in for kscreenlocker's authenticator; its pictures in DIR (or here)
    out=${2:-$WORK}
    mkdir -p "$out"
    cp -r "$HERE/../lockscreen/org.flamingo.lockscreen/contents/lockscreen" "$WORK/ls"
    cp "$HERE/lockscreen.qml" "$WORK/"
    # (WALL=picture: the wallpaper behind it, as Style.qml would name it)
    if [ -n "${WALL:-}" ]; then
        sed -i "s|property string picture: \"\"|property string picture: \"$WALL\"|; s|property string wallpaper: \"\"|property string wallpaper: \"$WALL\"|" "$WORK/ls/Style.qml"
    fi
    QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software timeout 60 "$QML" -I "$HERE/stubs" "$WORK/lockscreen.qml" -- "$WORK/ls/LockUi.qml" "$out" > "$WORK/log" 2>&1
    # and with Appearance › Lock Screen › Style › Sonoma
    QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software timeout 60 "$QML" -I "$HERE/stubs" "$WORK/lockscreen.qml" -- "$WORK/ls/LockUi.qml" "$out" sonoma >> "$WORK/log" 2>&1
    # (a Qt without its SVG plugin cannot show the icons: not the lock's fault;
    # the stand-in MultiEffect's own warnings neither)
    grep -v "XDG_RUNTIME_DIR\|Error decoding.*svg\|tests/stubs/" "$WORK/log" > "$WORK/log2"
    cat "$WORK/log2"
    if grep -q "FAIL\|Error\|unavailable\|is not defined\|Unable to assign\|Cannot read property\|Cannot assign\|could not be\|Binding loop\|failed to load" "$WORK/log2"; then
        exit 1
    fi
    # (both styles)
    [ "$(grep -c "ALL OK" "$WORK/log2")" = 2 ]
    exit $?
fi
if [ "$1" = look ]; then
    what=look.qml
    out=${2:-$PWD}
    mkdir -p "$out"
fi
cp "$HERE/$what" "$WORK/"
QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software timeout 60 "$QML" -I "$HERE/stubs" "$WORK/$what" -- "$out" > "$WORK/log" 2>&1
grep -v "XDG_RUNTIME_DIR\|^qml: DBUS\|Cannot open: file:///" "$WORK/log"
# any warning of the engine's own is a failure too (a binding that cannot be read, a missing name)
if grep -v "/nonexistent/" "$WORK/log" | grep -q "FAIL\|Error\|unavailable\|is not defined\|Unable to assign\|Cannot read property\|Cannot assign\|could not be\|Binding loop\|failed to load"; then
    exit 1
fi
[ "$what" = look.qml ] || grep -q "ALL OK" "$WORK/log"
