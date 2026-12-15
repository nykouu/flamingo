#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
# Build and install the pleamar this Flamingo is made for (pleamar.pin), and
# no other: `flamingo update` and the installer use this instead of
# pleamar-update, which always builds pleamar's newest.
#
#   tools/pleamar-pinned.sh [--alone | --all]
#
# Nothing is built when the pleamar installed is the pinned one, or newer
# (a newer one is yours: never put back). An older one, none, or the same
# version with a pin that has moved on (pleamar-wm or Marea) is built from
# the pinned commits, in Flamingo's own copy of the source
# (~/.local/share/flamingo/pleamar), by pleamar's own installer
# (PLEAMAR_SRC: "built as it is", never pulled). pleamar's installer then
# remembers that copy, so a plain pleamar-update rebuilds the pinned
# pleamar too; to follow pleamar's newest again:
#   PLEAMAR_SRC=~/.local/share/pleamar/src PLEAMAR_PULL=1 pleamar-update
# --alone: pleamar without pleamar-wm and Marea (Flamingo Plasma and Lite);
# --all: with them (Flamingo Desktop). Neither: as installed before.
set -eu
here=$(cd "$(dirname "$0")/.." && pwd)
PIN=${FLAMINGO_PLEAMAR_PIN:-$here/pleamar.pin}
SRC=${FLAMINGO_PLEAMAR_SRC:-${XDG_DATA_HOME:-$HOME/.local/share}/flamingo/pleamar}
BIN=${PLEAMAR_BIN:-$HOME/.local/bin}
BASE=${PLEAMAR_REPOS:-https://github.com/k4ditano}
say() { printf '\033[1;35mflamingo\033[0m · %s\n' "$*"; }
fail() { say "$*" >&2; exit 1; }

[ -r "$PIN" ] || fail "no pleamar.pin in $here"
pin() { sed -n "s/^$1=//p" "$PIN" | head -n1; }
WANT=$(pin version)
[ -n "$WANT" ] && [ -n "$(pin pleamar)" ] || fail "pleamar.pin names no pleamar"

alone=""
for a in "$@"; do
    case "$a" in
        --alone) alone=true ;;
        --all) alone=false ;;
        *) fail "I don't know «$a» (--alone, --all)" ;;
    esac
done
if [ -z "$alone" ]; then
    if [ -f "$BIN/.pleamar-alone" ]; then alone=true
    elif [ -x "$BIN/pleamar-wm" ] || command -v pleamar-wm > /dev/null 2>&1; then alone=false
    else alone=true
    fi
fi
repos="pleamar"
$alone || repos="pleamar pleamar-wm marea-plm"

pl="$BIN/pleamar"
[ -x "$pl" ] || pl=$(command -v pleamar 2> /dev/null || echo "")
HAVE=""
[ -n "$pl" ] && HAVE=$("$pl" --version 2> /dev/null | awk '{print $2}' || true)
# $1 newer than $2 (versions as 0.8.11)
newer() { [ "$1" != "$2" ] && [ "$(printf '%s\n%s\n' "$1" "$2" | sort -V | tail -n1)" = "$1" ]; }
SUM=$(grep -v '^#' "$PIN" | cksum | cut -d' ' -f1)
wm_missing=false
$alone || { [ -x "$BIN/pleamar-wm" ] || command -v pleamar-wm > /dev/null 2>&1 || wm_missing=true; }

if [ -n "$HAVE" ] && newer "$HAVE" "$WANT" && ! $wm_missing; then
    say "pleamar $HAVE is newer than the $WANT this Flamingo is made for: left as it is"
    exit 0
fi
if [ "$HAVE" = "$WANT" ] && ! $wm_missing; then
    built=$(cat "$SRC/.built" 2> /dev/null || echo "")
    if [ -z "$built" ] || [ "$built" = "$SUM" ]; then
        # (built before this script, by pleamar's installer: taken as the pinned one)
        mkdir -p "$SRC" && echo "$SUM" > "$SRC/.built"
        say "pleamar $HAVE: the one this Flamingo is made for"
        exit 0
    fi
    say "pleamar $HAVE: this Flamingo pins other pleamar-wm or Marea commits"
fi

command -v git > /dev/null || fail "git is not installed: pleamar can't be fetched"
now="none installed"
[ -z "$HAVE" ] || now="$HAVE now"
say "pleamar: building $WANT, the one this Flamingo is made for ($now)"
mkdir -p "$SRC"
for r in $repos; do
    ref=$(pin "$r")
    [ -n "$ref" ] || fail "pleamar.pin names no $r"
    if [ -d "$SRC/$r/.git" ]; then
        git -C "$SRC/$r" cat-file -e "$ref^{commit}" 2> /dev/null || git -C "$SRC/$r" fetch --quiet origin \
            || fail "could not fetch $r"
    else
        git clone --quiet "$BASE/$r.git" "$SRC/$r" || fail "could not fetch $BASE/$r.git"
    fi
    # (Flamingo's own copy: a build's rewritten Cargo.lock is put back)
    git -C "$SRC/$r" -c advice.detachedHead=false checkout --quiet --force "$ref" || fail "$r has no commit $ref"
done
# pleamar's installer: with PLEAMAR_SRC it builds this copy as it is
set --
$alone && set -- --alone
$alone || set -- --all
PLEAMAR_SRC="$SRC" PLEAMAR_BIN="$BIN" sh "$SRC/pleamar/install.sh" "$@"
echo "$SUM" > "$SRC/.built"
say "pleamar $("$BIN/pleamar" --version 2> /dev/null | awk '{print $2}') installed (a new one takes effect at the next login)"
