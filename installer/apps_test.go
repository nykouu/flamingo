package main

import (
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"testing"
)

func TestAppAssets(t *testing.T) {
	as := []relAsset{
		{Name: "flamingo-store-0.9.5-1-x86_64.pkg.tar.zst"},
		{Name: "flamingo-store-0.9.5-1.fc44.x86_64.rpm"},
		{Name: "flamingo-store-0.9.5-1.fc44.src.rpm"},
		{Name: "flamingo-store-debuginfo-0.9.5-1.fc44.x86_64.rpm"},
		{Name: "flamingo-store-0.9.5-1.suse.x86_64.rpm"},
		{Name: "flamingo-store_0.9.5-1_amd64.deb"},
		{Name: "flamingo-store-0.9.5-x86_64.flatpak"},
		{Name: "flamingo-store-0.9.5-aarch64.flatpak"},
		{Name: "SHA256SUMS"},
	}
	for _, c := range []struct {
		sys  System
		want string
	}{
		{System{Family: "arch", Arch: "x86_64"}, "flamingo-store-0.9.5-1-x86_64.pkg.tar.zst"},
		{System{Family: "debian", Arch: "x86_64"}, "flamingo-store_0.9.5-1_amd64.deb"},
		{System{Family: "fedora", Arch: "x86_64", VersionID: "44"}, "flamingo-store-0.9.5-1.fc44.x86_64.rpm"},
		{System{Family: "fedora", Arch: "x86_64", VersionID: "45"}, "flamingo-store-0.9.5-1.fc44.x86_64.rpm"},
		{System{Family: "fedora", Arch: "x86_64", VersionID: "43"}, ""},
		{System{Family: "suse", Arch: "x86_64", ID: "opensuse-tumbleweed"}, "flamingo-store-0.9.5-1.suse.x86_64.rpm"},
		{System{Family: "suse", Arch: "x86_64", ID: "opensuse-leap"}, ""},
		{System{Family: "", Arch: "x86_64", Distro: "Gentoo"}, ""},
		{System{Family: "arch", Arch: "aarch64"}, ""},
	} {
		a, why := nativeAsset(&c.sys, as)
		if a.Name != c.want || (c.want == "") != (why != "") {
			t.Errorf("%+v: %q (%q), want %q", c.sys, a.Name, why, c.want)
		}
	}
	if a, _ := pickAsset(as, regexpFlatpak(), "aarch64"); a.Name != "flamingo-store-0.9.5-aarch64.flatpak" {
		t.Errorf("aarch64 flatpak: %q", a.Name)
	}
	sums := "abc123  flamingo-store_0.9.5-1_amd64.deb\nDEF456 *flamingo-store-0.9.5-x86_64.flatpak\n"
	if sumFor(sums, "flamingo-store-0.9.5-x86_64.flatpak") != "def456" || sumFor(sums, "flamingo-store_0.9.5-1_amd64.deb") != "abc123" || sumFor(sums, "x") != "" {
		t.Error("sumFor")
	}
}

// an app that failed is tried again on an update, and --app is that app alone
func TestAppPendingAndAlone(t *testing.T) {
	x := &Install{XConf: t.TempDir(), Mode: "update", C: Choices{}, Sys: &System{Family: "none"}}
	has := func() bool {
		for _, s := range x.Steps() {
			if s.Title == "Flamingo's apps" {
				return true
			}
		}
		return false
	}
	if has() {
		t.Error("an update installs an app nobody asked for")
	}
	x.setAppPending("store", true)
	if !has() {
		t.Error("an update does not try the app that failed again")
	}
	x.setAppPending("store", false)
	if has() {
		t.Error("an installed app is still pending")
	}
	x.Mode = "app-store"
	if st := x.Steps(); len(st) != 1 || st[0].Title != "Flamingo Store" {
		t.Errorf("--app store: %d steps", len(st))
	}
	// --apps (flamingo update with local changes): the apps' step alone, and
	// nothing at all when none is installed or pending
	x.Mode = "apps"
	if st := x.Steps(); len(st) != 0 {
		t.Errorf("--apps with no app: %d steps", len(st))
	}
	x.setAppPending("files", true)
	if st := x.Steps(); len(st) != 1 || st[0].Title != "Flamingo's apps" {
		t.Errorf("--apps: %d steps", len(st))
	}
}

func TestAppDue(t *testing.T) {
	for v, want := range map[string]string{"0.2.2-1": "0.2.2", "1:0.2.2-3": "0.2.2", "0.9.5": "0.9.5", " v1.0 \n": "1.0", "": ""} {
		if got := pkgVersion(v); got != want {
			t.Errorf("pkgVersion(%q) = %q, want %q", v, got, want)
		}
	}
	rel := &release{Tag: "v0.2.10"}
	for _, c := range []struct {
		u    appUpdate
		want bool
	}{
		{appUpdate{kind: "native", have: "0.2.2", rel: rel}, true},
		{appUpdate{kind: "native", have: "0.2.10", rel: rel}, false},
		{appUpdate{kind: "flatpak", have: "0.3", rel: rel}, false}, // (newer than the release: left)
		{appUpdate{kind: "flatpak", have: "", rel: rel}, true},
		{appUpdate{kind: "", rel: rel}, true},
		{appUpdate{kind: "native", have: "0.2.2", err: fatal("offline")}, false},
	} {
		if c.u.due() != c.want {
			t.Errorf("%+v: due %v", c.u, !c.want)
		}
	}
}

// the dock line: the app after the pins there, once, every other line kept
func TestPinApp(t *testing.T) {
	if !have("python3") {
		t.Skip("no python3")
	}
	conf := filepath.Join(t.TempDir(), "pleamar", "session.conf")
	t.Setenv("PLEAMAR_WM_CONFIG", conf)
	t.Setenv("XDG_RUNTIME_DIR", t.TempDir())
	add := func(id string) string {
		if out, err := exec.Command("python3", "../tools/session-conf.py", "add-dock", id).CombinedOutput(); err != nil {
			t.Fatalf("add-dock: %v %s", err, out)
		}
		b, _ := os.ReadFile(conf)
		return string(b)
	}
	if got := add("org.flamingo.Store"); got != "dock org.flamingo.Store\n" {
		t.Errorf("with no file: %q", got)
	}
	os.WriteFile(conf, []byte("# mine\ndock zen discord\nkeyboard layout us\n"), 0o644)
	want := "# mine\ndock zen discord io.github.nykouu.FlamingoFiles\nkeyboard layout us\n"
	for i := 0; i < 2; i++ {
		if got := add("io.github.nykouu.FlamingoFiles"); got != want {
			t.Errorf("time %d: %q", i+1, got)
		}
	}
}

func TestNoRelease(t *testing.T) {
	a := appByKey("store")
	if got := noRelease(a, fatal("x: 404 Not Found"), ""); !strings.Contains(got, "is private or has no release") {
		t.Error(got)
	}
	if got := noRelease(a, fatal("x: 403 rate limit"), ""); !strings.Contains(got, "rate limit") {
		t.Error(got)
	}
}
