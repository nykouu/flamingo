package main

// The card pleamar-wm draws with, on a machine with two: worked out at each
// login by tools/render-card.sh, from one line in pleamar-wm's env-pleamar.

import (
	"bytes"
	"context"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"strings"
)

// (tested for first: in sh, a «.» of a missing file ends the login)
const renderCardLine = `_f="${XDG_CONFIG_HOME:-$HOME/.config}/pleamar/shells/flamingo/tools/render-card.sh"; if [ -r "$_f" ]; then . "$_f"; fi  # Flamingo: draw with the monitors' graphics card`

var renderCardOld = regexp.MustCompile(`(?m)^[^\n]*# Flamingo: draw with the monitors' graphics card[^\n]*\n?`)

// stepRenderCard: idempotent, run again on every update; only its own line
// is written, every other one stays as it is.
func stepRenderCard(ctx context.Context, x *Install, r Reporter) error {
	path := filepath.Join(x.XConf, "uwsm", "env-pleamar")
	old, err := os.ReadFile(path)
	if err != nil && !os.IsNotExist(err) {
		return err
	}
	b := renderCardOld.ReplaceAll(old, nil)
	if len(b) > 0 && b[len(b)-1] != '\n' {
		b = append(b, '\n')
	}
	b = append(b, []byte(renderCardLine+"\n")...)
	if !bytes.Equal(b, old) {
		if err := os.MkdirAll(filepath.Dir(path), 0o755); err != nil {
			return err
		}
		if err := os.WriteFile(path, b, 0o644); err != nil {
			return err
		}
	}
	out, _ := exec.CommandContext(ctx, "python3", filepath.Join(x.Src, "tools", "render-card.py")).Output()
	if strings.TrimSpace(string(out)) == "high" {
		r.Ok("two graphics cards: pleamar-wm draws with the one your monitors are on (from the next login)")
	}
	r.Progress(1)
	return nil
}
