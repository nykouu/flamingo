#!/bin/sh
# What can be checked of Flamingo Plasma and the installer without a KWin:
# a line for each, "ok", "FAIL" (with the end of what it said) or "skip"
# (the program it needs is not installed). Ends with 1 if anything failed.
#
#   tools/check.sh           the KWin effect outside KWin (kwin/tests/run.sh),
#                            KWin's scripts and the bridge parse, the installer
#                            (go vet, go test)
#   tools/check.sh scenes    the scenes too (pleamar --check on each: the
#                            devloop does the same on every save; a minute or so)
#
# The scenes' own check is the devloop's (.status/check.txt). None of this is
# a real Plasma session: docs/plasma.md says what has never been run there.
R=$(dirname "$(dirname "$(readlink -f "$0")")")
cd "$R" || exit 2
OUT=$(mktemp)
trap 'rm -f "$OUT"' EXIT
failed=0

say() { printf '%-5s %s\n' "$1" "$2"; }
# run NAME COMMAND…: ok or FAIL, with the last lines said on a failure
run() {
    name=$1
    shift
    if "$@" > "$OUT" 2>&1; then
        say ok "$name"
    else
        say FAIL "$name"
        tail -n 12 "$OUT" | sed 's/^/      /'
        failed=1
    fi
}
have() { command -v "$1" > /dev/null 2>&1; }

# ---- the overview effect, with stand-ins for KWin's types
if have qml6 || have qml-qt6 || have qml || [ -x /usr/lib/qt6/bin/qml ]; then
    run "KWin overview effect: its states, outside KWin (kwin/tests)" sh kwin/tests/run.sh
    run "KWin app switcher (Alt+Tab): its states, outside KWin (kwin/tests)" sh kwin/tests/run.sh switcher
else
    say skip "KWin overview effect: Qt 6's qml program is not installed"
fi

# ---- KWin's scripts and the effect's own JavaScript parse
if have node; then
    run "KWin script flamingo-wm parses" node --check kwin/scripts/flamingo-wm/contents/code/main.js
    run "KWin effect flamingo-windows parses" node --check kwin/effects/flamingo-windows/contents/code/main.js
    # (a QML library file: its first line is QML's, not JavaScript's)
    LAY=$(mktemp --suffix=.js)
    sed '/^\.pragma library/d' kwin/effects/flamingo-overview/contents/ui/layout.js > "$LAY"
    run "the overview's window layout parses" node --check "$LAY"
    rm -f "$LAY"
else
    say skip "KWin's scripts: node is not installed"
fi

# ---- the tool that loads them again in a Plasma session
run "tools/plasma-reload.sh parses" sh -n tools/plasma-reload.sh

# ---- the shell's side of KWin
if have python3; then
    deco_all() {
        d=$(mktemp -d)
        for wc in 0 1 2 3 4 5; do
            for dark in true false; do
                printf '{"dark":%s,"wc":%s,"right":"minimize,maximize,close"}' "$dark" "$wc" \
                    | python3 tools/plasma-deco.py apply --no-kwin --data "$d" > /dev/null || return 1
                python3 -c "import sys, xml.dom.minidom as m; [m.parse(f) for f in sys.argv[1:]]" "$d"/aurorae/themes/Flamingo-A/*.svg || return 1
            done
        done
        rm -rf "$d"
    }
    run "the title bars' theme, every style, light and dark (tools/plasma-deco.py)" deco_all
fi
if have python3; then
    run "the bridge to KWin parses (tools/lite-windows.py)" python3 -m py_compile tools/lite-windows.py
    run "Flamingo's keys for KWin parse (tools/plasma-shortcuts.py)" python3 -m py_compile tools/plasma-shortcuts.py
fi

# ---- the installer
if have go; then
    run "installer: go vet" sh -c 'cd installer && go vet ./...'
    run "installer: go test (the editions' screens; Plasma and Lite installed and taken out)" sh -c 'cd installer && go test ./...'
else
    say skip "installer: go is not installed"
fi

# ---- the scenes, when asked
if [ "$1" = scenes ]; then
    if have pleamar; then
        for s in lite-run.plm lite-taskbar.plm session.plm settings.plm; do
            run "pleamar --check $s" pleamar --check "$s"
        done
    else
        say skip "the scenes: pleamar is not installed"
    fi
fi

[ "$failed" = 0 ] && echo "All that ran passed." || echo "Something failed: see above."
exit "$failed"
