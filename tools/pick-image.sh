#!/bin/sh
# Flamingo Settings' "Add Picture…": ask the desktop portal for a picture
# (org.freedesktop.portal.FileChooser.OpenFile), so the file chooser is
# whichever one xdg-desktop-portal is configured to use (portals.conf:
# org.freedesktop.impl.portal.FileChooser=gtk / gnome / kde / termfilechooser…).
# As gnome-control-center does (panels/background/bg-recent-source.c), the
# chosen file is copied into ~/.local/share/backgrounds.
#
#   sh tools/pick-image.sh pick           prints the copy's path (nothing if cancelled)
#   sh tools/pick-image.sh remove PATH    deletes a picture added before (only from that folder)
#   sh tools/pick-image.sh folder         prints the folder
#
# Needs python3 with PyGObject (Gio) and a running xdg-desktop-portal.

set -u
dir="${XDG_DATA_HOME:-$HOME/.local/share}/backgrounds"

case "${1:-}" in
folder)
	printf '%s\n' "$dir"
	exit 0
	;;
remove)
	p="${2:-}"
	case "$p" in
	"$dir"/*) [ -f "$p" ] && rm -f -- "$p" ;;
	*) echo "pick-image: not one of the added pictures: $p" >&2; exit 2 ;;
	esac
	exit 0
	;;
pick) ;;
*) echo "usage: pick-image.sh pick | remove PATH | folder" >&2; exit 2 ;;
esac

# The portal's answer goes only to the connection that asked: one Python
# (Gio) process asks and listens (tools/portal-open.py).
src=$(python3 "$(dirname -- "$0")/portal-open.py" "Select a Picture") || exit 5
[ -n "$src" ] || exit 0
[ -f "$src" ] || { echo "pick-image: not a file: $src" >&2; exit 7; }

mkdir -p "$dir" || exit 8
name=$(basename -- "$src")
dst="$dir/$name"
case "$src" in
"$dir"/*) dst="$src" ;;   # already one of them
*)
	n=1
	while [ -e "$dst" ]; do
		dst="$dir/${name%.*}-$n.${name##*.}"
		n=$((n + 1))
	done
	cp -- "$src" "$dst" || exit 9
	;;
esac
printf '%s\n' "$dst"
