#!/bin/sh
# flamingo: Flamingo's command (installer.sh puts a launcher for it in
# ~/.local/bin/flamingo). It lives in the repository, so updating Flamingo
# updates the command too.
#
#   flamingo update        the latest Flamingo from git, then pleamar's
#                          (pleamar-update), then what the new version needs
#                          (installer.sh --update: new packages, config lines)
#   flamingo update --flamingo-only   without updating pleamar
#   flamingo settings      opens Flamingo Settings
#   flamingo version       the version in use
#   flamingo help

set -u
conf="${XDG_CONFIG_HOME:-$HOME/.config}/pleamar"
dest="$conf/shells/flamingo"
say() { printf '\033[1;35mflamingo\033[0m · %s\n' "$*"; }
fail() { say "$*" >&2; exit 1; }

# the folder may be a link to a checkout elsewhere (a developer's)
src=$(cd "$dest" 2>/dev/null && pwd -P) || fail "Flamingo is not installed in $dest (run installer.sh)"

version() {
    if [ -d "$src/.git" ]; then
        git -C "$src" describe --tags --always --dirty 2>/dev/null || git -C "$src" rev-parse --short HEAD
    else
        echo "unknown (not a git checkout)"
    fi
}

case "${1:-help}" in
update)
    pleamar=true
    [ "${2:-}" = "--flamingo-only" ] && pleamar=false
    [ -d "$src/.git" ] || fail "$src is not a git checkout: there is nothing to pull"
    if [ -n "$(git -C "$src" status --porcelain --untracked-files=no)" ]; then
        fail "your copy has local changes (git -C $src status): commit or stash them, then update again"
    fi
    before=$(version)
    say "Flamingo: getting the latest version…"
    git -C "$src" pull --ff-only || fail "git could not bring your copy up to date (see above)"
    after=$(version)
    if [ "$before" = "$after" ]; then say "Flamingo is up to date ($after)"; else say "Flamingo: $before → $after"; fi
    if $pleamar; then
        if command -v pleamar-update > /dev/null 2>&1; then
            say "pleamar: updating (pleamar-update)…"
            pleamar-update || say "pleamar-update did not finish (see above); Flamingo itself is updated"
        else
            say "pleamar-update is not installed: pleamar was not updated"
        fi
    fi
    say "applying what the new version needs…"
    bash "$src/installer.sh" --update || fail "installer.sh --update did not finish (see above)"
    say "done. The shell and Settings reload by themselves; a new pleamar takes effect at the next login."
    ;;
settings)
    exec pleamar --scene "$conf/wm/settings.plm" --no-hud --answer-as flamingo-settings
    ;;
version|--version)
    echo "Flamingo $(version)"
    command -v pleamar > /dev/null 2>&1 && pleamar --version
    ;;
help|--help|-h)
    sed -n '6,13p' "$0" | sed 's/^# \{0,1\}//'
    ;;
*)
    fail "I don't know «$1» (update, settings, version, help)"
    ;;
esac
