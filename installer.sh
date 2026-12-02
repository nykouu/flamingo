#!/usr/bin/env bash
# Flamingo's installer: pleamar and pleamar-wm, the Flamingo shell, and the
# optional extras, one question at a time.
#
#   bash installer.sh             the questions, then the installation
#   bash installer.sh --defaults  no questions: the default answers
#   bash installer.sh --update    what `flamingo update` runs: new packages and
#                                 config lines for the version now checked out
#   curl -fsSL https://raw.githubusercontent.com/nykouu/flamingo/main/installer.sh | bash
#                                 the same, from GitHub (it clones Flamingo; add
#                                 `-s -- --defaults` after bash for no questions)
#
# The installer itself is a program (installer/, Go and Bubble Tea). This script
# gets Flamingo's source when it came through a pipe, then that program: the
# prebuilt one from the repository's «installer» release when it was built from
# the same source, else it builds it with Go (any Go from 1.21, or one it
# fetches from go.dev into ~/.cache/flamingo-install), and runs it.
#
# Supported: systemd distributions with pacman (Arch, CachyOS, EndeavourOS,
# Manjaro…), dnf (Fedora), zypper (openSUSE Tumbleweed) or apt (Debian 13+,
# Ubuntu 24.04+ and their derivatives). See docs/deploy.md.

# Everything is in one block, so bash reads the whole file before running any
# of it: piped in (curl … | bash), a command that reads its input would
# otherwise eat the rest of the script.
{
set -u

FLAMINGO_REPO="${FLAMINGO_REPO:-https://github.com/nykouu/flamingo.git}"
FLAMINGO_BRANCH="${FLAMINGO_BRANCH:-main}"
export FLAMINGO_REPO FLAMINGO_BRANCH
GH_RELEASE="https://github.com/nykouu/flamingo/releases/download/installer"

CONF="${XDG_CONFIG_HOME:-$HOME/.config}/pleamar"
DEST="$CONF/shells/flamingo"
WORK="${XDG_CACHE_HOME:-$HOME/.cache}/flamingo-install"
mkdir -p "$WORK"

say() { printf '\033[1;35m▸\033[0m %s\n' "$*"; }
die() { printf '\033[1;31m✗\033[0m %s\n' "$*" >&2; exit 1; }

case "${1:-}" in
    -h|--help)
        if [ -f "${BASH_SOURCE[0]:-}" ]; then awk 'NR > 1 && !/^#/ { exit } NR > 1' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
        else echo "Flamingo's installer: --defaults (no questions), --update. See https://github.com/nykouu/flamingo"; fi
        exit 0 ;;
esac
[ "$(id -u)" -eq 0 ] && die "run it as your own user, not root: it asks for sudo when it needs it"

# ── 1. Flamingo's source ────────────────────────────────────────────
here=""
[ -f "${BASH_SOURCE[0]:-}" ] && here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"

need_git() {
    command -v git >/dev/null && return
    say "git is needed to fetch Flamingo: installing it (sudo)"
    if command -v pacman >/dev/null; then sudo pacman -S --needed --noconfirm git
    elif command -v apt-get >/dev/null; then sudo apt-get update -qq && sudo apt-get install -y git
    elif command -v dnf >/dev/null; then sudo dnf install -y git
    elif command -v zypper >/dev/null; then sudo zypper --non-interactive install git
    fi < /dev/tty
    command -v git >/dev/null || die "install git, then run this again"
}

if [ -n "$here" ] && [ -f "$here/installer/go.mod" ]; then
    SRC="$here"                                   # bash installer.sh, from a clone
elif [ -d "$DEST/.git" ]; then
    SRC="$(cd "$DEST" && pwd -P)"
    say "updating Flamingo in ${DEST/#$HOME/\~}"
    git -C "$SRC" pull --ff-only -q || say "could not update it (local changes?): using it as it is"
elif [ -e "$DEST" ]; then
    SRC="$(cd "$DEST" && pwd -P)"
else
    need_git
    say "fetching Flamingo into ${DEST/#$HOME/\~}"
    mkdir -p "$(dirname "$DEST")"
    git clone --branch "$FLAMINGO_BRANCH" "$FLAMINGO_REPO" "$DEST" || die "could not clone $FLAMINGO_REPO"
    SRC="$(cd "$DEST" && pwd -P)"
fi
[ -f "$SRC/installer/go.mod" ] || die "$SRC has no installer/ (an old Flamingo?): update it with git pull"

# ── 2. the installer program ────────────────────────────────────────
case "$(uname -m)" in
    x86_64|amd64) GOARCH=amd64 ;;
    aarch64|arm64) GOARCH=arm64 ;;
    *) GOARCH="" ;;
esac
BIN="$WORK/flamingo-installer"
# which version of installer/ this is: its last commit, unless it has changes of its own
stamp=$(git -C "$SRC" log -1 --format=%H -- installer 2>/dev/null || true)
if [ -n "$stamp" ] && [ -n "$(git -C "$SRC" status --porcelain -- installer 2>/dev/null)" ]; then
    stamp=""                                      # edited here: always build it
fi

have_bin() { [ -n "$stamp" ] && [ -x "$BIN" ] && [ "$(cat "$BIN.stamp" 2>/dev/null)" = "$stamp" ]; }

fetch_prebuilt() {   # the release's, when it was built from this same installer/
    [ -n "$stamp" ] && [ -n "$GOARCH" ] && command -v curl >/dev/null || return 1
    local built
    built=$(curl -fsSL "$GH_RELEASE/flamingo-installer.commit" 2>/dev/null) || return 1
    [ "$built" = "$stamp" ] || return 1
    say "downloading the installer"
    curl -fsSL "$GH_RELEASE/flamingo-installer-linux-$GOARCH" -o "$BIN.new" || return 1
    if command -v sha256sum >/dev/null; then
        local want
        want=$(curl -fsSL "$GH_RELEASE/SHA256SUMS" 2>/dev/null | awk -v f="flamingo-installer-linux-$GOARCH" '$2 == f { print $1 }')
        [ -n "$want" ] && [ "$(sha256sum "$BIN.new" | cut -d' ' -f1)" = "$want" ] || { rm -f "$BIN.new"; return 1; }
    fi
    chmod 755 "$BIN.new" && mv -f "$BIN.new" "$BIN" && echo "$stamp" > "$BIN.stamp"
}

go_ok() {   # a Go new enough to fetch the toolchain installer/go.mod asks for
    local v
    v=$("$1" env GOVERSION 2>/dev/null) || return 1
    v=${v#go}
    [ "$(printf '%s\n%s\n' "1.21" "$v" | sort -V | head -n1)" = "1.21" ]
}

find_go() {
    local g
    for g in "$(command -v go 2>/dev/null)" "$WORK/go/bin/go"; do
        [ -n "$g" ] && [ -x "$g" ] && go_ok "$g" && { echo "$g"; return 0; }
    done
    [ -n "$GOARCH" ] || return 1
    say "fetching Go from go.dev (once, into ${WORK/#$HOME/\~}/go; about 75 MB)" >&2
    local v
    v=$(curl -fsSL "https://go.dev/VERSION?m=text" | head -n1) || return 1
    rm -rf "$WORK/go" && curl -fL --progress-bar "https://go.dev/dl/$v.linux-$GOARCH.tar.gz" | tar -xz -C "$WORK" || return 1
    [ -x "$WORK/go/bin/go" ] && echo "$WORK/go/bin/go"
}

build() {
    local go
    go=$(find_go) || die "no Go to build the installer with, and none could be fetched: install Go (1.21 or newer) and run this again"
    say "building the installer (the first time, Go fetches its libraries: a minute or two)"
    # a copy, so go.sum is written there and not in your checkout
    rm -rf "$WORK/build" && mkdir -p "$WORK/build" && cp -r "$SRC/installer/." "$WORK/build/"
    (cd "$WORK/build" && GOFLAGS=-mod=mod CGO_ENABLED=0 GOTOOLCHAIN=auto "$go" build -trimpath -o "$BIN.new" .) \
        || die "the installer did not build (see above)"
    mv -f "$BIN.new" "$BIN"
    if [ -n "$stamp" ]; then echo "$stamp" > "$BIN.stamp"; else rm -f "$BIN.stamp"; fi
}

have_bin || fetch_prebuilt || build

# ── 3. run it, on the terminal even when this came through a pipe ──
if [ -r /dev/tty ] && [ -w /dev/tty ] && { true < /dev/tty; } 2>/dev/null; then
    exec "$BIN" --source "$SRC" "$@" < /dev/tty
fi
exec "$BIN" --source "$SRC" "$@"
}
