# shellcheck shell=sh
# Read (not run) by pleamar-wm's login, from a line the installer keeps in
# ~/.config/uwsm/env-pleamar: on a machine with two graphics cards, pleamar-wm
# draws with the one the monitors are on (tools/render-card.py says when that
# has to be asked for). A PLEAMAR_GPU of the user's own is left as it is, and
# it is never set empty: pleamar takes that for a choice too.
if [ -z "${PLEAMAR_GPU:-}" ]; then
    if [ "$(timeout 10 python3 "${XDG_CONFIG_HOME:-$HOME/.config}/pleamar/shells/flamingo/tools/render-card.py" 2> /dev/null)" = high ]; then
        export PLEAMAR_GPU=high
    fi
fi
