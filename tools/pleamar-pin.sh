#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
# For Flamingo's developers: pin the pleamar in use (pleamar.pin), once
# Flamingo has been tried on it, so `flamingo update` brings it to everyone:
#   tools/pleamar-pin.sh          the commits of the pleamar source in use
# (the one pleamar's installer last built: ~/.local/bin/.pleamar-src)
set -eu
here=$(cd "$(dirname "$0")/.." && pwd)
BIN=${PLEAMAR_BIN:-$HOME/.local/bin}
src=$(cat "$BIN/.pleamar-src" 2> /dev/null) || { echo "no pleamar built by its installer here" >&2; exit 1; }
v=$("$BIN/pleamar" --version | awk '{print $2}')
head() { git -C "$src/$1" rev-parse HEAD 2> /dev/null || sed -n "s/^$1=//p" "$here/pleamar.pin"; }
for r in pleamar pleamar-wm marea-plm; do
    [ -z "$(git -C "$src/$r" status --porcelain --untracked-files=no 2> /dev/null | grep -v ' Cargo.lock$')" ] \
        || echo "note: $src/$r has changes of its own; the pin names its commit, without them" >&2
done
tmp=$(mktemp)
{
    sed -n '/^#/p' "$here/pleamar.pin"
    echo "version=$v"
    for r in pleamar pleamar-wm marea-plm; do echo "$r=$(head "$r")"; done
} > "$tmp"
mv "$tmp" "$here/pleamar.pin"
cat "$here/pleamar.pin"
