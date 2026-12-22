#!/usr/bin/env bash
# Flamingo dev loop: lets an agent that can only see this folder use pleamar.
# Run it in a terminal and leave it open:   bash ~/.config/pleamar/shells/flamingo/tools/devloop.sh
#
# - On start: writes pleamar's own docs and grammar to docs/pleamar/, so the
#   agent checks every word against the installed version instead of guessing.
# - Whenever a .plm or .luau under the project changes: runs `pleamar --check`
#   on every scene and writes the result to .status/check.txt.
# - When the agent writes .status/look.request (line 1: a scene path relative
#   to the project; optional line 2: PLEAMAR_HEADLESS_INPUT; optional line 3: seconds),
#   renders it in a screenless pleamar-wm and writes .status/look.png and
#   .status/look.log. Nothing touches your real screen, mouse or keyboard.
# Ctrl+C stops it.

set -u
# (-P: the project may be a link to a checkout elsewhere, and find does not
# go into a link it is given)
ROOT="$(cd "$(dirname "$0")/.." && pwd -P)"
ST="$ROOT/.status"
DOCS="$ROOT/docs/pleamar"
mkdir -p "$ST" "$DOCS"
# everything this loop says also goes to .status/devloop.log, for the agent to read
exec > >(tee -a "$ST/devloop.log") 2>&1

echo "flamingo devloop · project: $ROOT"

{
  pleamar --version 2>&1 | head -1
  pleamar-wm --version 2>&1 | head -1
} > "$DOCS/VERSION.txt"
pleamar --grammar > "$DOCS/grammar.txt" 2>&1
for d in reference guide recipes logic measuring; do
  pleamar --docs "$d" > "$DOCS/$d.md" 2>&1
done
pleamar-wm scene > "$DOCS/wm-session.plm" 2>&1
pleamar-wm keys > "$DOCS/wm-keys.txt" 2>&1
pleamar-wm config > "$DOCS/wm-config.txt" 2>&1
pleamar --help > "$DOCS/pleamar-help.txt" 2>&1
for d in desktop skill; do pleamar --docs "$d" > "$DOCS/$d.md" 2>&1; done
for b in pleamar pleamar-wm; do
  p="$(command -v "$b")" && grep -a -o 'PLEAMAR_[A-Z0-9_]*' "$p" | sort -u > "$DOCS/env-$b.txt"
  p="$(command -v "$b")" && grep -a -o '[ -~]\{0,80\}session\.plm[ -~]\{0,80\}' "$p" | sort -u | head -40 > "$DOCS/strings-session-$b.txt"
done
ls -la "$(command -v pleamar-wm)" > "$DOCS/wm-binary.txt" 2>&1
{
  echo "## what the running session says about its cursor"
  grep -a 'cursor' ~/.local/state/pleamar-wm/session.log 2>/dev/null | tail -3
  echo "## XCURSOR_* of the running session"
  for pid in $(pgrep -x pleamar-wm); do tr '\0' '\n' < /proc/$pid/environ 2>/dev/null | grep '^XCURSOR'; done
  echo "## ~/.icons/default/index.theme"; cat ~/.icons/default/index.theme 2>&1
  echo "## cursor lines in the live session log"; grep -a -i "cursor" ~/.local/state/pleamar-wm/session.log | tail -6
  echo "## gsettings cursor-theme / size"
  gsettings get org.gnome.desktop.interface cursor-theme 2>&1; gsettings get org.gnome.desktop.interface cursor-size 2>&1
} > "$DOCS/cursor-info.txt" 2>&1
python3 - "$(command -v pleamar-wm)" > "$ST/motif.txt" 2>&1 <<'PYEOF'
import sys,re
b=open(sys.argv[1],'rb').read()
for pat in [rb'scanout',rb'PLEAMAR_WM_SCANOUT',rb'on another card',rb'other card',rb'tearing']:
    for m in list(re.finditer(pat,b))[:4]:
        c=b[max(0,m.start()-300):m.end()+300]
        print('==',pat, ''.join(chr(x) if 32<=x<127 else '|' for x in c))
PYEOF
{ echo "## steam"; ls ~/.local/share/icons/hicolor/*/apps/ 2>/dev/null | grep -c steam_icon; ls -d ~/.local/share/icons/hicolor/*/apps 2>/dev/null | head; ls ~/.local/share/icons/hicolor/32x32/apps 2>/dev/null | head -5; S=~/.local/share/Steam; [ -d $S ] || S=~/.steam/steam; echo "steam at $S"; ls $S/appcache/librarycache 2>/dev/null | head -5; d=$(ls -d $S/appcache/librarycache/*/ 2>/dev/null | head -1); echo "$d"; ls -la "$d" 2>/dev/null | head; ls $S/appcache/librarycache/*_icon.jpg 2>/dev/null | head -3; echo "## probe"; grep -a "probe\|wm:" ~/.local/state/pleamar-wm/session.log | tail -30; echo "## x"; ls -la /tmp/.X11-unix/ /tmp/.X*-lock 2>&1; echo "## motif"; grep -a -o '[ -~]\{0,100\}MOTIF[ -~]\{0,100\}' "$(command -v pleamar-wm)" | head -5; grep -a -o -i '[ -~]\{0,100\}decorations[ -~]\{0,100\}' "$(command -v pleamar-wm)" | sort -u | head -15; echo "## tools"; command -v xprop xwininfo xdotool; echo "## window lines"; grep -a -i "steam\|frame\|decorat\|x11 \|xwayland ·" ~/.local/state/pleamar-wm/session.log | grep -v xkbcomp | tail -25; echo "## sockets"; ls -la /run/user/$(id -u)/pleamar/ 2>&1 | head -20; echo "## gsettings bg"; gsettings get org.gnome.desktop.background picture-uri 2>&1; gsettings get org.gnome.desktop.interface accent-color 2>&1; echo "## agent windows"; timeout 10 pleamar-wm agent windows 2>&1 | head -40; echo "## session.log tail"; tail -60 ~/.local/state/pleamar-wm/session.log; } > "$ST/windows-probe.txt" 2>&1
pleamar --docs > "$DOCS/docs-index.txt" 2>&1
{ echo "## live session: reloads and errors"; grep -a -n -i "reload\|read again\|error\|could not\|cannot\|panic\|stays as it was\|session.plm" ~/.local/state/pleamar-wm/session.log | tail -40
  echo "## live: the drag props"; WAYLAND_DISPLAY=pleamar-1 PLEAMAR_SOCKETS=$XDG_RUNTIME_DIR/pleamar-pleamar-1 timeout 5 pleamar --say wm "get wm.odk" "get wm.od.who" "get wm.carry" "get ov.open" 2>&1
  ls -la $XDG_RUNTIME_DIR/ | grep -i pleamar
} > "$ST/live-probe.txt" 2>&1
{ echo "## gsettings interface"; for k in gtk-theme icon-theme color-scheme cursor-theme font-name; do echo "$k $(gsettings get org.gnome.desktop.interface $k 2>&1)"; done
  echo "## gsettings wm buttons"; gsettings get org.gnome.desktop.wm.preferences button-layout 2>&1
  for f in ~/.config/gtk-3.0/settings.ini ~/.config/gtk-4.0/settings.ini ~/.gtkrc-2.0 ~/.config/gtk-3.0/gtk.css ~/.config/gtk-4.0/gtk.css; do echo "## $f"; ls -la "$f" 2>&1; head -30 "$f" 2>/dev/null; done
  echo "## portals"; ls /usr/share/xdg-desktop-portal/portals/ 2>&1; ls /usr/share/xdg-desktop-portal/*.conf ~/.config/xdg-desktop-portal/ 2>&1; cat /usr/share/xdg-desktop-portal/*portals.conf ~/.config/xdg-desktop-portal/*.conf 2>/dev/null
  echo "## running portals"; pgrep -a xdg-desktop-por 2>&1
  echo "## gtk3 themes"; ls /usr/share/themes 2>&1 | head -30; ls ~/.themes ~/.local/share/themes 2>&1 | head
  echo "## env"; for pid in $(pgrep -x pleamar-wm); do tr '\0' '\n' < /proc/$pid/environ 2>/dev/null | grep -E '^(GTK|QT|XDG_CURRENT|XDG_SESSION_DESKTOP|DESKTOP_SESSION)'; done
  echo "## gtk3 test programs / xsettings"; command -v gtk3-widget-factory gtk3-demo zenity yad pavucontrol nm-connection-editor xsettingsd 2>&1; pacman -Qo /usr/lib/gtk-3.0/modules/libwindow-decorations-gtk-module.so 2>&1
  for f in ~/.config/gtk-3.0/colors.css ~/.config/gtk-4.0/colors.css; do echo "## $f"; wc -l "$f" 2>&1; grep -o "@define-color [a-z_]*" "$f" 2>/dev/null | head -60 | tr '\n' ' '; echo; done
  echo "## autostart"; ls ~/.config/autostart 2>&1
  echo "## libadwaita / gtk packages"; command -v pacman >/dev/null && pacman -Q gtk3 gtk4 libadwaita adw-gtk-theme adw-gtk3 xdg-desktop-portal-gtk xdg-desktop-portal-gnome xdg-desktop-portal-kde 2>&1
} > "$ST/gtk-probe.txt" 2>&1
python3 - "$(command -v pleamar-wm)" > "$ST/headless-probe.txt" 2>&1 <<'PYEOF'
import sys,re
b=open(sys.argv[1],'rb').read()
for pat in [rb'PLEAMAR_HEADLESS_INPUT',rb'keydown:',rb'wheel']:
    ms=list(re.finditer(pat,b)); print('==',pat,len(ms))
    for m in ms[:6]:
        c=b[max(0,m.start()-200):m.end()+200]
        print('  ', ''.join(chr(x) if 32<=x<127 else '|' for x in c))
PYEOF
python3 - "$(command -v pleamar-wm)" > "$ST/cursor-probe.txt" 2>&1 <<'PYEOF'
import sys,re
b=open(sys.argv[1],'rb').read()
for pat in [rb'XCURSOR_THEME',rb'XCURSOR_SIZE',rb'index.theme',rb'icons/default',rb'cursor-theme',rb'cursor_theme',rb'its own arrow',rb'Inherits']:
    ms=list(re.finditer(pat,b)); print('==',pat,len(ms))
    for m in ms[:4]:
        c=b[max(0,m.start()-200):m.end()+200]
        print('  ', ''.join(chr(x) if 32<=x<127 else '|' for x in c))
PYEOF
{ echo "## backlight"; for d in /sys/class/backlight/*; do echo "$d $(cat $d/type 2>/dev/null) $(cat $d/brightness 2>/dev/null)/$(cat $d/max_brightness 2>/dev/null)"; done
  echo "## brightness in the session log"; grep -a -i "brightness\|bri_\|backlight" ~/.local/state/pleamar-wm/session.log | tail -40
  echo "## the brightness service"; WAYLAND_DISPLAY=pleamar-1 PLEAMAR_SOCKETS=$XDG_RUNTIME_DIR/pleamar-pleamar-1 timeout 5 pleamar --say wm "get sys.bri_present" "get sys.brightness" 2>&1
  echo "## brightnessctl"; command -v brightnessctl busctl
  echo "## XF86 in the session log"; grep -a "XF86\|vol_up\|bri_up\|key ·\|keys ·" ~/.local/state/pleamar-wm/session.log | tail -25
  echo "## input devices (kernel)"; grep -E "^N: |^H: " /proc/bus/input/devices | paste - - | grep -i "kbd" | head -20
  echo "## session log: devices"; grep -a -i "device\|libinput\|seat" ~/.local/state/pleamar-wm/session.log | head -20
  echo "## /dev/input"; ls -l /dev/input/event* | head -30; id
  echo "## acpi_video / asus"; cat /sys/module/video/parameters/brightness_switch_enabled /sys/module/video/parameters/report_key_events 2>&1; ls /sys/class/backlight; cat /proc/cmdline
  echo "## which events Video Bus and WMI can send (KEY bitmaps)"; for e in /sys/class/input/event*; do n=$(cat $e/device/name); case "$n" in *Video*|*WMI*|*N-KEY*|*AT\ Trans*) echo "$e $n: $(cat $e/device/capabilities/key)";; esac; done
  echo "## pleamar-wm --help"; pleamar-wm --help 2>&1 | head -80
  echo "## pleamar-wm agent --help"; pleamar-wm agent --help 2>&1 | head -40
  echo "## key devices"; grep -a -i "keyboard\|video bus\|input ·" ~/.local/state/pleamar-wm/session.log | head -15
} > "$ST/bri-probe.txt" 2>&1
python3 - "$(command -v pleamar-wm)" > "$ST/keys-probe.txt" 2>&1 <<'PYEOF'
import sys,re
b=open(sys.argv[1],'rb').read()
for pat in [rb'shortcuts_inhibit',rb'keyboard_shortcuts_inhibit',rb'inhibit',rb'keys.conf',rb'unbind']:
    ms=list(re.finditer(pat,b)); print('==',pat,len(ms))
    for m in ms[:5]:
        c=b[max(0,m.start()-160):m.end()+160]
        print('  ', ''.join(chr(x) if 32<=x<127 else '|' for x in c))
PYEOF
echo "flamingo devloop · docs written to docs/pleamar/ ($(cat "$DOCS/VERSION.txt" | head -1))"

run_checks() {
  {
    echo "# pleamar --check · $(date '+%F %T')"
    found=0
    while IFS= read -r f; do
      found=1
      rel="${f#$ROOT/}"
      # parts and libraries are checked through the scenes that include them
      if grep -qE '^[[:space:]]*(part|library)[[:space:]]' "$f" && ! grep -qE '^[[:space:]]*scene[[:space:]]' "$f"; then continue; fi
      out="$(timeout 60 pleamar --check "$f" 2>&1)"; code=$?
      if [ $code -eq 0 ]; then echo "OK    $rel"; else echo "FAIL  $rel (exit $code)"; fi
      [ -n "$out" ] && printf '%s\n' "$out" | sed 's/^/      /'
    done < <(find "$ROOT" -name '*.plm' -not -path '*/docs/*' -not -path '*/.status/*' | sort)
    [ $found -eq 0 ] && echo "(no scenes yet)"
  } > "$ST/check.tmp" 2>&1
  mv "$ST/check.tmp" "$ST/check.txt"
}

# A look runs on a session bus of its own (dbus-run-session): on the real one
# its shell took the desktop's org.freedesktop.Notifications (pleamar: the
# newest shell takes them) and its other names for as long as it ran, and
# the running desktop's notifications went to the look, unseen (2026-12-22).
# A look's script that needs the real bus (tools/plasma-reload.sh reaching
# KWin, gdbus to the desktop) finds its address in FLAMINGO_REAL_BUS.
look() {
  echo "flamingo devloop · look request at $(date +%T)"
  set -x
  scene="$(sed -n 1p "$ST/look.request")"
  input="$(sed -n 2p "$ST/look.request")"
  secs="$(sed -n 3p "$ST/look.request")"
  case "$secs" in ''|*[!0-9]*) echo "flamingo devloop · line 3 is not a number of seconds ('$secs'): using 6"; secs=6 ;; esac
  mode="$(sed -n 4p "$ST/look.request")"
  rm -f "$ST/look.request"
  at=$(( secs > 2 ? secs - 2 : 1 ))
  if [ "$mode" = "wm" ]; then
    # Flamingo as the window manager, in a throwaway config folder whose wm/
    # is this project; line 1 is then a program to open in it (or nothing).
    cfg="$ST/cfg"; mkdir -p "$cfg"
    # an experiment copy (.status/exp, the agent's) instead of the live project
    if [ -d "$ST/exp" ] && [ -s "$ST/use-exp" ]; then ln -sfn "$ST/exp" "$cfg/wm"; else ln -sfn "$ROOT" "$cfg/wm"; fi
    cp ~/.config/pleamar/session.conf ~/.config/pleamar/keys.conf "$cfg/" 2>/dev/null
    # a keys.conf to try (the agent's), instead of the user's
    [ -f "$ST/keys.test" ] && cp "$ST/keys.test" "$cfg/keys.conf"
    : > "$ST/autostart"
    [ -n "$scene" ] && echo "$scene" > "$ST/autostart"
    echo "flamingo devloop · looking at Flamingo as the WM ($scene)"
    # (its XWayland takes the next display: Flamingo's logic/wm.luau reads X11 there)
    FLAMINGO_DISPLAY=":$(n=0; while [ -f "/tmp/.X$n-lock" ] && kill -0 "$(tr -d ' ' < "/tmp/.X$n-lock")" 2>/dev/null; do n=$((n + 1)); done; echo $n)" \
    PLEAMAR_CONFIG="$cfg" PLEAMAR_WM_CONFIG="$cfg/session.conf" \
    PLEAMAR_WM_AUTOSTART="$ST/autostart" PLEAMAR_HEADLESS_AT="$at" \
    PLEAMAR_HEADLESS_PNG="$ST/look.tmp.png" PLEAMAR_HEADLESS_INPUT="$input" \
    FLAMINGO_REAL_BUS="${DBUS_SESSION_BUS_ADDRESS:-}" \
      dbus-run-session -- timeout -k 5 $((secs + 25)) pleamar-wm headless --seconds "$secs" > "$ST/look.log" 2>&1 || echo "flamingo devloop · headless run ended with $? (124: killed after a timeout)" >> "$ST/look.log"
  else
    echo "pleamar --scene $ROOT/$scene --no-hud" > "$ST/autostart"
    echo "flamingo devloop · looking at $scene"
    PLEAMAR_WM_AUTOSTART="$ST/autostart" PLEAMAR_HEADLESS_AT="$at" \
    PLEAMAR_HEADLESS_PNG="$ST/look.tmp.png" PLEAMAR_HEADLESS_INPUT="$input" \
    FLAMINGO_REAL_BUS="${DBUS_SESSION_BUS_ADDRESS:-}" \
      dbus-run-session -- timeout -k 5 $((secs + 25)) pleamar-wm headless --seconds "$secs" > "$ST/look.log" 2>&1 || echo "flamingo devloop · headless run ended with $? (124: killed after a timeout)" >> "$ST/look.log"
  fi
  [ -f "$ST/look.tmp.png" ] && mv "$ST/look.tmp.png" "$ST/look.png"
  date '+%F %T' > "$ST/look.done"
  set +x
}

touch -d '1970-01-01' "$ST/stamp" 2>/dev/null || touch "$ST/stamp"
SELF="$(cd "$(dirname "$0")" && pwd)/$(basename "$0")"
SELF_MTIME="$(stat -c %Y "$SELF")"
while :; do
  # this script updated (by the agent, in this folder): start again with the new one
  if [ "$(stat -c %Y "$SELF")" != "$SELF_MTIME" ] && bash -n "$SELF"; then
    echo "flamingo devloop · updated, restarting"; exec bash "$SELF"
  fi
  if [ -n "$(find "$ROOT" \( -name '*.plm' -o -name '*.luau' -o -name '*.wgsl' -o -name '*.svg' \) -not -path '*/.status/*' -not -path '*/docs/*' -newer "$ST/stamp" -print -quit)" ]; then
    touch "$ST/stamp"
    run_checks
    echo "flamingo devloop · checked ($(grep -c '^FAIL' "$ST/check.txt") failing)"
  fi
  [ -f "$ST/look.request" ] && look
  sleep 1
done
