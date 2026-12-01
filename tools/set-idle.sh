#!/bin/sh
# Flamingo Settings › Power › Screen Blank: pleamar-wm's `idle off-after`
# line in session.conf (the one who turns the monitors off).
# Usage: set-idle.sh SECONDS   (0: Never, the line is taken out)
#
# Flamingo owns only the `idle` line: every other line of session.conf is
# kept as it is. pleamar-wm reads session.conf when the session starts.
f="${PLEAMAR_WM_CONFIG:-$HOME/.config/pleamar/session.conf}"
n="$1"
case "$n" in ''|*[!0-9]*) echo "set-idle.sh: SECONDS, a number" >&2; exit 2 ;; esac
[ -f "$f" ] || : > "$f"
tmp="$(mktemp)" || exit 1
grep -v '^[[:space:]]*idle[[:space:]]' "$f" > "$tmp"
if [ "$n" -gt 0 ]; then
  printf 'idle off-after %s\n' "$n" >> "$tmp"
fi
cat "$tmp" > "$f"
rm -f "$tmp"
