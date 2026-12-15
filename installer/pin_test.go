package main

import (
	"os"
	"path/filepath"
	"testing"
)

// The installer builds the pleamar pleamar.pin names (tools/pleamar-pinned.sh)
// when the Flamingo it installs has one, from the bootstrap's checkout first.
func TestPinnedPleamar(t *testing.T) {
	src, dest := t.TempDir(), t.TempDir()
	x := &Install{Source: src, Dest: dest}
	if p := pinnedPleamar(x); p != "" {
		t.Fatalf("no pin anywhere, got %q", p)
	}
	mk := func(d string) string {
		os.MkdirAll(filepath.Join(d, "tools"), 0o755)
		os.WriteFile(filepath.Join(d, "pleamar.pin"), []byte("version=0.8.11\npleamar=abc\n"), 0o644)
		p := filepath.Join(d, "tools", "pleamar-pinned.sh")
		os.WriteFile(p, []byte("#!/bin/sh\n"), 0o755)
		return p
	}
	want := mk(dest)
	if p := pinnedPleamar(x); p != want {
		t.Fatalf("the installed Flamingo's: want %q, got %q", want, p)
	}
	want = mk(src)
	if p := pinnedPleamar(x); p != want {
		t.Fatalf("the bootstrap's checkout first: want %q, got %q", want, p)
	}
	// (a Flamingo older than the pin: its script missing, or not executable)
	os.Chmod(want, 0o644)
	if p := pinnedPleamar(x); p != filepath.Join(dest, "tools", "pleamar-pinned.sh") {
		t.Fatalf("a script that can't run is skipped, got %q", p)
	}
}
