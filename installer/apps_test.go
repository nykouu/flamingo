package main

import "testing"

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
