package main

import (
	"context"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"testing"
)

type quiet struct{}

func (quiet) Progress(float64) {}
func (quiet) Detail(string)    {}
func (quiet) Ok(string)        {}
func (quiet) Warn(string)      {}

// The line: written once however many times it runs, the user's lines kept,
// and read by sh it sets PLEAMAR_GPU only when asked, never empty.
func TestRenderCardLine(t *testing.T) {
	src, _ := filepath.Abs("..")
	conf := filepath.Join(t.TempDir(), "my conf")
	env := filepath.Join(conf, "uwsm", "env-pleamar")
	os.MkdirAll(filepath.Join(conf, "pleamar", "shells"), 0o755)
	os.MkdirAll(filepath.Dir(env), 0o755)
	os.WriteFile(env, []byte("export MINE=1"), 0o644) // (no line end)
	x := &Install{Src: src, XConf: conf}
	for i := 0; i < 3; i++ {
		if err := stepRenderCard(context.Background(), x, quiet{}); err != nil {
			t.Fatal(err)
		}
	}
	b, _ := os.ReadFile(env)
	if want := "export MINE=1\n" + renderCardLine + "\n"; string(b) != want {
		t.Fatalf("env-pleamar:\n%s\nwanted:\n%s", b, want)
	}
	bin := t.TempDir()
	login := func(says string, extra ...string) string {
		os.WriteFile(filepath.Join(bin, "python3"), []byte("#!/bin/sh\n"+says+"\n"), 0o755)
		c := exec.Command("sh", "-c", `. "$1"; echo "$MINE ${PLEAMAR_GPU-unset}"`, "sh", env)
		c.Env = append([]string{"PATH=" + bin + ":" + os.Getenv("PATH"), "HOME=/nonexistent", "XDG_CONFIG_HOME=" + conf}, extra...)
		out, err := c.CombinedOutput()
		if err != nil {
			t.Fatal(err, string(out))
		}
		return strings.TrimSpace(string(out))
	}
	// Flamingo gone: the login goes on
	if got := login("echo high"); got != "1 unset" {
		t.Error("without Flamingo:", got)
	}
	if err := os.Symlink(src, filepath.Join(conf, "pleamar", "shells", "flamingo")); err != nil {
		t.Fatal(err)
	}
	for _, c := range []struct{ says, env, want string }{
		{"echo high", "X=", "1 high"},
		{":", "X=", "1 unset"},
		{"exit 1", "X=", "1 unset"},
		{"echo high", "PLEAMAR_GPU=low", "1 low"},
	} {
		if got := login(c.says, c.env); got != c.want {
			t.Errorf("python says %q, %s: %q, wanted %q", c.says, c.env, got, c.want)
		}
	}
}

// Which card: render-card.py's own choice, and the card it takes from /sys.
func TestRenderCardChoice(t *testing.T) {
	if !have("python3") {
		t.Skip("no python3")
	}
	test := `
import os, runpy, sys, tempfile
m = runpy.run_path(sys.argv[1]); decide, monitors = m["decide"], m["monitors_card"]
amd, nv = ("0000:0c:00.0", 1, "iGPU"), ("0000:01:00.0", 2, "dGPU")
assert decide(nv[0], [amd, nv]) == "high"
assert decide(amd[0], [amd, nv]) == ""           # a laptop's panel on the integrated card
assert decide(nv[0], [nv]) == ""
assert decide(nv[0], [amd]) == ""                # the monitors' card has no Vulkan driver
assert decide(nv[0], [nv, ("0000:02:00.0", 2, "")]) == ""
assert decide(nv[0], [nv, ("0000:00:00.0", 4, "llvmpipe")]) == ""
d = tempfile.mkdtemp()
def card(n, pci, boot):
    os.makedirs(f"{d}/pci/{pci}"); os.makedirs(f"{d}/drm/card{n}"); os.makedirs(f"{d}/drm/card{n}-DP-1")
    if boot is not None: open(f"{d}/pci/{pci}/boot_vga", "w").write(boot + "\n")
    os.symlink(f"{d}/pci/{pci}", f"{d}/drm/card{n}/device")
assert monitors(d + "/drm") == (None, 0)
card(10, "0000:03:00.0", None); card(2, "0000:0c:00.0", None)
assert monitors(d + "/drm") == ("0000:0c:00.0", 2)  # none says: the first
card(3, "0000:01:00.0", "1")
assert monitors(d + "/drm") == ("0000:01:00.0", 3)
`
	out, err := exec.Command("python3", "-c", test, "../tools/render-card.py").CombinedOutput()
	if err != nil {
		t.Fatalf("%v\n%s", err, out)
	}
}
