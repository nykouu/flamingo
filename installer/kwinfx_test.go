package main

import (
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestParseKwinVersion(t *testing.T) {
	for in, want := range map[string]string{
		"kwin_wayland 6.8.3\n": "6.8.3",
		"kwin 6.5.0":           "6.5.0",
		"":                     "",
		"no version here":      "",
	} {
		if got := parseKwinVersion(in); got != want {
			t.Errorf("parseKwinVersion(%q) = %q, want %q", in, got, want)
		}
	}
}

func TestKwinFxPackagesEveryFamily(t *testing.T) {
	for _, fam := range []string{"arch", "fedora", "suse", "debian"} {
		s := &System{Family: fam}
		if len(s.pkgsKwinFxBuild()) == 0 {
			t.Errorf("%s: no packages to build KWin's effects", fam)
		}
	}
}

func TestKwinFxKeys(t *testing.T) {
	for _, f := range kwinFxs {
		if len(kwinFxKeys[f.id]) == 0 {
			t.Errorf("%s: never turned on", f.id)
		}
		if len(kwinFxKeysOnce[f.id]) == 0 {
			t.Errorf("%s: no first settings", f.id)
		}
		on := false
		for _, k := range kwinFxKeys[f.id] {
			if k[0] == "Plugins" && k[1] == f.id+"Enabled" && k[2] == "true" {
				on = true
			}
		}
		if !on {
			t.Errorf("%s: [Plugins] %sEnabled is not set", f.id, f.id)
		}
	}
	// KWin's own blur and Better Blur DX off where Flamingo Glass is on (a
	// window blurred twice otherwise)
	for _, p := range []string{"blurEnabled", "better_blur_dxEnabled"} {
		off := false
		for _, k := range kwinFxKeys["flamingo_glass"] {
			if k[1] == p && k[2] == "false" {
				off = true
			}
		}
		if !off {
			t.Error(p + " stays on beside Flamingo Glass")
		}
	}
	// Flamingo's own is built from Flamingo's folder
	if _, err := os.Stat(filepath.Join("..", "kwin", "native", "flamingo-glass", "build.sh")); err != nil {
		t.Error("kwin/native/flamingo-glass/build.sh is missing")
	}
}

func TestPlasmaStateKnows(t *testing.T) {
	st := plasmaState{Keys: []kwinKey{{Group: "Round-Corners", Key: "Size"}, {File: "kdeglobals", Group: "General", Key: "font"}}}
	if !st.knows("kwinrc", "Round-Corners", "Size") || !st.knows("kdeglobals", "General", "font") {
		t.Error("a kept key is not known")
	}
	if st.knows("kdeglobals", "Round-Corners", "Size") {
		t.Error("a key of another file is known")
	}
}

func TestInheritBreeze(t *testing.T) {
	in := "[Icon Theme]\nName=Adwair\nInherits=Adwaita,hicolor\n\n[16x16/apps]\nSize=16\n"
	out, ch := inheritBreeze(in)
	if !ch || !strings.Contains(out, "Inherits=Adwaita,hicolor,breeze\n") {
		t.Fatalf("not appended: %q", out)
	}
	if _, again := inheritBreeze(out); again {
		t.Error("appended twice")
	}
	out, ch = inheritBreeze("[Icon Theme]\nName=X\n[a]\nInherits=nope\n")
	if !ch || !strings.Contains(out, "[Icon Theme]\nInherits=breeze\nName=X") || !strings.Contains(out, "[a]\nInherits=nope") {
		t.Errorf("no Inherits line: %q", out)
	}
	if _, ch := inheritBreeze("Name=no section\n"); ch {
		t.Error("changed a file with no [Icon Theme]")
	}
}

func TestAppThemeWanted(t *testing.T) {
	home := t.TempDir()
	none := func(string) bool { return false }
	var steam, spot appTheme
	for _, a := range appThemes {
		switch a.name {
		case "adwaita-for-steam":
			steam = a
		case "spicetify-themes":
			spot = a
		}
	}
	if spot.sparse != "Ziro" {
		t.Fatalf("spicetify-themes should fetch only Ziro, got %q", spot.sparse)
	}
	if appThemeWanted(home, steam, none) {
		t.Fatal("no Steam: not wanted")
	}
	if !appThemeWanted(home, steam, func(c string) bool { return c == "steam" }) {
		t.Fatal("steam on PATH: wanted")
	}
	os.MkdirAll(filepath.Join(home, ".var", "app", "com.valvesoftware.Steam"), 0o755)
	if !appThemeWanted(home, steam, none) {
		t.Fatal("flatpak Steam: wanted")
	}
}


func TestListWith(t *testing.T) {
	for _, c := range [][3]string{
		{"", "pleamar", "pleamar"},
		{"pleamar", "pleamar", "pleamar"},
		{"steam,firefox", "pleamar", "steam,firefox,pleamar"},
		{"steam, pleamar", "pleamar", "steam, pleamar"},
	} {
		if got := listWith(c[0], c[1]); got != c[2] {
			t.Errorf("listWith(%q, %q) = %q, want %q", c[0], c[1], got, c[2])
		}
	}
}
