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
		// (Flamingo Transition has no settings of its own: the shell says
		// when and how long)
		if len(kwinFxKeysOnce[f.id]) == 0 && f.id != "flamingo_transition" {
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
	for _, f := range kwinFxs {
		if f.repo != "" {
			continue
		}
		if _, err := os.Stat(filepath.Join("..", f.dir, "build.sh")); err != nil {
			t.Error(f.dir + "/build.sh is missing")
		}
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

func TestParseEffectIID(t *testing.T) {
	for in, want := range map[string]string{
		"\x00\x01org.kde.kwin.EffectPluginFactory6.8.3\x00more":                          "6.8.3",
		"org.kde.kwin.EffectPluginFactory\x00org.kde.kwin.EffectPluginFactory6.10.0\x00": "6.10.0",
		"org.kde.kwin.EffectPluginFactory.\x00":                                          "",
		"nothing here":                                                                   "",
	} {
		if got := parseEffectIID([]byte(in)); got != want {
			t.Errorf("parseEffectIID(%q) = %q, want %q", in, got, want)
		}
	}
}

func TestKwinHook(t *testing.T) {
	b, err := os.ReadFile(filepath.Join("..", "tools", "90-flamingo-kwin-effects.hook"))
	if err != nil {
		t.Fatal(err)
	}
	hook := string(b)
	for _, want := range []string{"Exec = " + kwinHookScript, "Target = kwin\n", "Target = kdecoration\n", "Target = qt6-base\n", "When = PostTransaction"} {
		if !strings.Contains(hook, want) {
			t.Errorf("the hook lacks %q", want)
		}
	}
	x := &Install{Dest: "/home/u/.config/pleamar/shells/flamingo", Work: "/home/u/.cache/flamingo-install", XConf: "/home/u/.config"}
	conf := x.kwinHookConfText()
	for _, want := range []string{"\nsrc=/home/u/.config/pleamar/shells/flamingo\n", "\nwork=/home/u/.cache/flamingo-install\n", "\nmanifests=/home/u/.config/flamingo/kwinfx\n"} {
		if !strings.Contains(conf, want) {
			t.Errorf("the conf lacks %q:\n%s", want, conf)
		}
	}
	// (the script reads the keys the installer writes)
	sb, err := os.ReadFile(filepath.Join("..", "tools", "kwin-effects-rebuild.sh"))
	if err != nil {
		t.Fatal(err)
	}
	for _, key := range []string{"user", "home", "src", "work", "manifests", "extra_inc"} {
		if !strings.Contains(string(sb), "$(get "+key+")") {
			t.Errorf("the script does not read %s", key)
		}
	}
}

// an effect of Flamingo's own is told apart when its source changes; one
// cloned from elsewhere has none to compare
func TestKwinFxSource(t *testing.T) {
	x := &Install{Dest: t.TempDir()}
	own := kwinFx{id: "a", dir: "kwin/native/a"}
	d := filepath.Join(x.Dest, own.dir, "shaders")
	if err := os.MkdirAll(d, 0o755); err != nil {
		t.Fatal(err)
	}
	p := filepath.Join(d, "a.frag")
	os.WriteFile(p, []byte("one"), 0o644)
	first := x.kwinFxSource(own)
	if first == "" || first != x.kwinFxSource(own) {
		t.Fatalf("the sum is not steady: %q", first)
	}
	os.WriteFile(p, []byte("two"), 0o644)
	if x.kwinFxSource(own) == first {
		t.Error("a changed file gives the same sum")
	}
	if got := x.kwinFxSource(kwinFx{id: "b", repo: "https://example.org/b", dir: "b"}); got != "" {
		t.Errorf("a cloned effect has a sum: %q", got)
	}
}

// the pointer is not held at the edge between monitors (put back by Uninstall)
func TestEdgeBarrierOff(t *testing.T) {
	for _, e := range kwinKeysOnce {
		if e[0] == "kwinrc" && e[1] == "EdgeBarrier" && e[2] == "EdgeBarrier" {
			if e[3] != "0" {
				t.Errorf("EdgeBarrier = %q", e[3])
			}
			return
		}
	}
	t.Error("the edge barrier is not set")
}
