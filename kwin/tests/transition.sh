#!/bin/sh
# Flamingo Transition (kwin/native/flamingo-transition) and the window
# previews (kwin/previews/main.qml) in a private KWin, as virtual.sh runs
# one (`kwin_wayland --virtual`, a private session bus, a copy of this user's
# kwinrc): nothing of the real session is touched.
#
#   sh kwin/tests/transition.sh PLUGIN_SO [OUT]   (default .status/kt-tr)
#
# PLUGIN_SO: a flamingo_transition.so just built (build.sh), loaded from a
# folder of its own (QT_PLUGIN_PATH). Pictures: 0-before (two windows),
# 1-held (a third window opened under the picture: not seen), 2-fading
# (half way), 3-after (the third there), 4-previews (the previews of the
# test windows over a bottom taskbar's middle). drive.txt says each step.
R=$(dirname "$(dirname "$(dirname "$(readlink -f "$0")")")")
T=$R/kwin/tests
SO=$(readlink -f "$1")
OUT=$(readlink -f "${2:-$R/.status/kt-tr}")
W=$(mktemp -d "${TMPDIR:-/tmp}/flamingo-kwin.XXXXXX")
QML=$(command -v qml6 || command -v qml-qt6 || command -v qml)
rm -rf "$OUT"
mkdir -p "$W/run" "$W/cfg" "$W/cache" "$W/plugins/kwin/effects/plugins" "$OUT"
chmod 700 "$W/run"
cp "$SO" "$W/plugins/kwin/effects/plugins/flamingo_transition.so"
for f in kwinrc kdeglobals; do
    [ -f "${XDG_CONFIG_HOME:-$HOME/.config}/$f" ] && cp "${XDG_CONFIG_HOME:-$HOME/.config}/$f" "$W/cfg/"
done
[ -f "$W/cfg/kwinrc" ] && sed -i '/^Live=/d' "$W/cfg/kwinrc"
XDG_CONFIG_HOME="$W/cfg" kwriteconfig6 --file kwinrc --group Plugins --key flamingo_transitionEnabled true
sed 's/readonly property bool debug: false/readonly property bool debug: true/' "$R/kwin/previews/main.qml" > "$W/previews.qml"

# a stand-in for the shell's bridge (org.flamingo.Lite): the windows a
# little KWin script tells it, given to the previews as one item's
cat > "$W/fake.py" << 'PY'
import json, sys
from gi.repository import Gio, GLib
st = {"seq": 0, "ids": [], "waiting": []}
XML = ("<node><interface name='org.flamingo.Lite'>"
       "<method name='Windows'><arg type='s' direction='in'/></method>"
       "<method name='PreviewsWait'><arg type='s' direction='in'/><arg type='s' direction='out'/></method>"
       "<method name='PreviewsHover'><arg type='s' direction='in'/></method>"
       "</interface></node>")
def answer():
    w, st["waiting"] = st["waiting"], []
    s = {"show": len(st["ids"]) > 0, "ids": st["ids"], "x": 960, "y": 1032, "side": 0,
         "pal": {"menu": "#36363a", "menu_fg": "#ffffff", "menu_border": "#424247", "menu_shadow": 0.2}}
    for inv in w:
        inv.return_value(GLib.Variant("(s)", ("%d %s" % (st["seq"], json.dumps(s)),)))
def called(conn, sender, path, iface, method, params, inv):
    if method == "Windows":
        got = json.loads(params.unpack()[0])
        print("watcher:", [w.get("title") for w in got], flush=True)
        ids = [w["id"] for w in got]
        if ids != st["ids"]:
            st["ids"] = ids
            st["seq"] += 1
            print("windows", ids, flush=True)
            answer()
        inv.return_value(None)
    elif method == "PreviewsWait":
        st["waiting"].append(inv)
        if params.unpack()[0] != str(st["seq"]):
            answer()
    else:
        print("hover", params.unpack()[0], flush=True)
        inv.return_value(None)
bus = Gio.bus_get_sync(Gio.BusType.SESSION)
node = Gio.DBusNodeInfo.new_for_xml(XML)
bus.register_object("/Lite", node.interfaces[0], called)
Gio.bus_own_name_on_connection(bus, "org.flamingo.Lite", 0, None, None)
GLib.MainLoop().run()
PY
# the shell's own window watcher (tools/lite-windows.py WATCH_JS): what the
# taskbar would list, the previews' window not among them
python3 - "$R/tools/lite-windows.py" "$W/wins.js" << 'PY'
import sys, importlib.util
spec = importlib.util.spec_from_file_location("lw", sys.argv[1])
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
names = {"bus": "org.flamingo.Lite", "path": "/Lite", "iface": "org.flamingo.Lite", "keys": "", "band": "null"}
open(sys.argv[2], "w").write(m.WATCH_JS % names)
PY

cat > "$W/drive.sh" << 'IN'
#!/bin/sh
OUT=$1; T=$2; QML=$3; W=$4
log() { echo "$(date +%T.%N | cut -c1-12) $*" >> "$OUT/drive.txt"; }
shot() {
    timeout 15 spectacle -b -n -f -o "$OUT/$1.png" >> "$OUT/drive.txt" 2>&1
    if [ -f "$OUT/$1.png" ]; then log "picture $1"; else log "picture $1 FAILED"; fi
}
call() { log "$*"; gdbus call --session --timeout 5 "$@" >> "$OUT/drive.txt" 2>&1; }
trn() { call --dest org.kde.KWin --object-path /org/flamingo/Transition --method org.flamingo.Transition.$1 ${2:+"$2"} ${3:+"$3"}; }
script() {
    id=$(gdbus call --session --dest org.kde.KWin --object-path /Scripting --method org.kde.kwin.Scripting.$1 "$2" "$3" 2>> "$OUT/drive.txt" | sed 's/int32//; s/[^0-9]//g')
    gdbus call --session --dest org.kde.KWin --object-path /Scripting/Script$id --method org.kde.kwin.Script.run >> "$OUT/drive.txt" 2>&1
    log "script $3: $id"
}
python3 "$W/fake.py" >> "$OUT/drive.txt" 2>&1 &
sleep 0.5
printf 'flamingo_transition loaded: ' >> "$OUT/drive.txt"
gdbus call --session --timeout 5 --dest org.kde.KWin --object-path /Effects --method org.kde.kwin.Effects.isEffectLoaded flamingo_transition >> "$OUT/drive.txt" 2>&1
for n in 1 2; do "$QML" "$T/virtual-window.qml" -- $n >> "$OUT/clients.txt" 2>&1 & sleep 0.7; done
sleep 2
shot 0-before
trn Freeze
sleep 0.3
"$QML" "$T/virtual-window.qml" -- 3 >> "$OUT/clients.txt" 2>&1 &
sleep 1.5
shot 1-held
# (spectacle's picture is KWin's own rendering of the windows, not the frame
# the effect paints: what the effect did is in kwin.txt, flamingo_transition)
trn Release 0 1600
sleep 0.8
shot 2-fading
sleep 2
shot 3-after
script loadDeclarativeScript "$W/previews.qml" flamingo-previews-test
sleep 0.5
script loadScript "$W/wins.js" flamingo-wins-test
sleep 2
shot 4-previews
# (the watcher told again once the previews are up: a window activated)
"$QML" "$T/virtual-window.qml" -- 1 >> "$OUT/clients.txt" 2>&1 &
sleep 1.5
log done
IN
cat > "$W/inner.sh" << IN
#!/bin/sh
export XDG_RUNTIME_DIR=$W/run XDG_CONFIG_HOME=$W/cfg XDG_CACHE_HOME=$W/cache
export XDG_CURRENT_DESKTOP=KDE KDE_FULL_SESSION=true QT_QPA_PLATFORM=wayland
export QT_LOGGING_RULES="flamingo_transition.debug=true;kwin_scripting.debug=true;js.debug=true;qml.debug=true"
# (KWin's words here, not in the journal)
unset JOURNAL_STREAM
export QT_FORCE_STDERR_LOGGING=1
export QT_PLUGIN_PATH=$W/plugins\${QT_PLUGIN_PATH:+:\$QT_PLUGIN_PATH}
unset WAYLAND_DISPLAY DISPLAY WAYLAND_SOCKET
exec kwin_wayland --virtual --width 1920 --height 1080 --socket flamingo-virtual-tr \\
    --no-lockscreen --no-kactivities --exit-with-session "sh $W/drive.sh $OUT $T $QML $W"
IN
setsid timeout -k 5 60 dbus-run-session -- sh "$W/inner.sh" > "$OUT/kwin.txt" 2>&1 &
pid=$!
wait $pid
echo "kwin ended: $?" >> "$OUT/drive.txt"
pg=$(ps -o pgid= -p $pid 2> /dev/null | tr -d ' ')
[ -n "$pg" ] && kill -- -"$pg" 2> /dev/null
rm -rf "$W"
ls "$OUT"/*.png 2> /dev/null
