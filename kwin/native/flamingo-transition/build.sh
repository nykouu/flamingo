#!/bin/sh
# Builds Flamingo's screen transition for the KWin installed here (an effect is
# built against the exact KWin it runs in), with no build system: Qt's moc
# and rcc and a C++23 compiler.
#   sh build.sh [OUT_DIR]   writes OUT_DIR/flamingo_transition.so (default: ./build)
# It needs KWin's, Qt 6's, KF6 Config's and KDecoration3's headers (on Arch
# they come with the packages; elsewhere their -dev/-devel ones).
# Installed by the installer (installer/kwinfx.go) into Qt's plugin folder:
#   kwin/effects/plugins/flamingo_transition.so
# SPDX-License-Identifier: GPL-3.0-or-later
set -e
here=$(cd "$(dirname "$0")" && pwd)
out=${1:-$here/build}
mkdir -p "$out"
qtlib=$(qtpaths6 --query QT_HOST_LIBEXECS 2>/dev/null || true)
for d in "$qtlib" /usr/lib/qt6/libexec /usr/lib/qt6 /usr/lib64/qt6/libexec /usr/lib/x86_64-linux-gnu/qt6/libexec; do
    [ -n "$d" ] && [ -x "$d/moc" ] && { moc="$d/moc"; rcc="$d/rcc"; break; }
done
[ -n "$moc" ] || { echo "build.sh: Qt 6's moc not found" >&2; exit 1; }
cxx=${CXX:-c++}
inc=/usr/include
[ -d "$inc/kwin" ] || { echo "build.sh: KWin's headers ($inc/kwin) not found" >&2; exit 1; }
qtinc=$(qtpaths6 --query QT_INSTALL_HEADERS 2>/dev/null || echo "$inc/qt6")
flags="-std=c++23 -fPIC -O2 -DQT_NO_DEBUG -DQT_NO_KEYWORDS_UNUSED"
incs="-I$here -I$out -I$inc/kwin -I$qtinc"
for m in QtCore QtGui QtWidgets QtDBus QtQuick QtQml QtOpenGL; do incs="$incs -I$qtinc/$m"; done
for m in KConfig KConfigCore KConfigGui KCoreAddons KWindowSystem; do incs="$incs -I$inc/KF6/$m"; done
# (KWin's headers include Vulkan's: vulkan-headers, or EXTRA_INC naming a
# folder that has vulkan/vulkan_core.h)
[ -n "$EXTRA_INC" ] && incs="$incs -I$EXTRA_INC"
if [ ! -f "$inc/vulkan/vulkan_core.h" ] && [ ! -f "${EXTRA_INC:-/nonexistent}/vulkan/vulkan_core.h" ]; then
    echo "build.sh: Vulkan's headers (vulkan/vulkan_core.h) not found: KWin's headers need them" >&2; exit 1
fi
incs="$incs -I$inc/KDecoration3 -I$inc/libdrm $(pkg-config --cflags epoxy wayland-server libdrm 2>/dev/null || true)"
"$moc" $incs "$here/transition.h" -o "$out/moc_transition.cpp"
"$moc" $incs "$here/main.cpp" -o "$out/main.moc"
"$rcc" --name transition "$here/transition.qrc" -o "$out/qrc_transition.cpp"
cd "$here"
$cxx $flags $incs -c transition.cpp -o "$out/transition.o"
$cxx $flags $incs -c main.cpp -o "$out/main.o"
$cxx $flags $incs -c "$out/qrc_transition.cpp" -o "$out/qrc_transition.o"
# (KDecoration3's library: libkdecorations3 on most systems)
deco=-lkdecorations3
for d in /usr/lib /usr/lib64 /usr/lib/x86_64-linux-gnu /usr/lib/aarch64-linux-gnu; do
    [ -e "$d/libKDecoration3.so" ] && deco=-lKDecoration3
done
$cxx -shared -o "$out/flamingo_transition.so" "$out/transition.o" "$out/main.o" "$out/qrc_transition.o" \
    -lkwin -lKF6ConfigCore -lKF6CoreAddons $deco -lQt6Gui -lQt6DBus -lQt6Core -lepoxy
echo "$out/flamingo_transition.so"
