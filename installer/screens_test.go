package main

// Draws every screen once, without a terminal: `go test -v -run Screens`
// prints them (FLAMINGO_SHOW=1) to look at.

import (
	"context"
	"fmt"
	"os"
	"path/filepath"
	"regexp"
	"strings"
	"testing"

	tea "charm.land/bubbletea/v2"
)

var reEsc = regexp.MustCompile(`\x1b\[[0-9;:]*[A-Za-z]`)

func show(t *testing.T, name string, m *model) string {
	out := reEsc.ReplaceAllString(m.content(), "")
	if os.Getenv("FLAMINGO_SHOW") != "" {
		fmt.Printf("──── %s ────\n%s\n", name, out)
	}
	if strings.TrimSpace(out) == "" {
		t.Fatalf("%s: empty", name)
	}
	return out
}

func press(m *model, keys ...string) {
	for _, k := range keys {
		var msg tea.KeyPressMsg
		switch k {
		case "enter":
			msg = tea.KeyPressMsg{Code: tea.KeyEnter}
		case "esc":
			msg = tea.KeyPressMsg{Code: tea.KeyEscape}
		case "down":
			msg = tea.KeyPressMsg{Code: tea.KeyDown}
		case "right":
			msg = tea.KeyPressMsg{Code: tea.KeyRight}
		default:
			msg = tea.KeyPressMsg{Code: rune(k[0]), Text: k}
		}
		m.Update(msg)
	}
}

func testInstall(t *testing.T) *Install {
	dir := t.TempDir()
	sys := &System{Family: "debian", Distro: "Ubuntu 24.04.5 LTS", HasSystemd: true, Arch: "x86_64"}
	x := &Install{Sys: sys, Mode: "menu", Conf: filepath.Join(dir, "pleamar"), Work: dir,
		Log: openLog(filepath.Join(dir, "install.log")), Data: dir, Bin: dir, XConf: dir}
	x.Dest = filepath.Join(x.Conf, "shells", "flamingo")
	x.Src = x.Dest
	return x
}

func TestScreens(t *testing.T) {
	initStyles(true)
	x := testInstall(t)
	qs := questions(x.Sys)
	m := newModel(x, qs)
	m.Update(tea.WindowSizeMsg{Width: 90, Height: 30})

	show(t, "welcome", m)
	press(m, "enter")
	if m.sc != scQuestion || m.q != 0 {
		t.Fatalf("after welcome: screen %d question %d", m.sc, m.q)
	}
	// the first question: which Flamingo, several at once
	if !qs[0].Multi || qs[0].Key != "editions" || len(qs[0].Opts) != 3 ||
		qs[0].Opts[0].Label != "Flamingo Plasma (Recommended)" || qs[0].Opts[1].Label != "Flamingo Desktop" || qs[0].Opts[2].Label != "Flamingo Lite" {
		t.Fatalf("the first question is not the three editions: %+v", qs[0])
	}
	show(t, "editions (check boxes)", m)
	if got := m.choices()["editions"]; got != "plasma" {
		t.Fatalf("editions to begin with: %q, want plasma", got)
	}
	press(m, "down", " ", "down", " ") // Desktop and Lite too
	if got := m.choices()["editions"]; got != "plasma,desktop,lite" {
		t.Fatalf("all three ticked: %q", got)
	}
	out0 := show(t, "editions (all three)", m)
	if !strings.Contains(out0, "[✓] Flamingo Lite") {
		t.Errorf("a ticked option is not drawn ticked")
	}
	press(m, "3", "2", "1") // none
	press(m, "enter")
	if m.q != 0 || !m.none {
		t.Fatalf("enter with none chosen went on")
	}
	press(m, "2", "3") // Desktop and Lite
	if c := m.choices(); !c.Has("editions", "desktop") || c.Has("editions", "plasma") || !c.Has("editions", "lite") {
		t.Fatalf("Desktop and Lite: %q", c["editions"])
	}
	press(m, "enter")
	// the second: Flamingo's apps, both to begin with
	if qs[m.q].Key != "apps" || !qs[m.q].Multi {
		t.Fatalf("expected the apps question, got %s", qs[m.q].Key)
	}
	show(t, "apps (check boxes)", m)
	if got := m.choices()["apps"]; got != "files,store" {
		t.Fatalf("apps to begin with: %q, want files,store", got)
	}
	press(m, "2") // not the store
	if got := m.choices()["apps"]; got != "files" {
		t.Fatalf("the store unticked: %q", got)
	}
	press(m, "enter")
	if qs[m.q].Key != "pleamar" {
		t.Fatalf("expected the pleamar question, got %s", qs[m.q].Key)
	}
	show(t, "question 2 (yes/no)", m)
	press(m, "n") // pleamar: no
	if m.choices()["pleamar"] != "no" {
		t.Fatalf("n did not answer no")
	}
	press(m, "esc") // back to it
	if m.q != 2 {
		t.Fatalf("esc did not go back")
	}
	press(m, "y", "enter") // to the icons
	if qs[m.q].Key != "icons" {
		t.Fatalf("expected the icons question, got %s", qs[m.q].Key)
	}
	show(t, "icons (a list)", m)
	press(m, "enter") // Adwair (recommended)
	press(m, "enter") // Bibata (recommended)
	if qs[m.q].Key != "sddm" {
		t.Fatalf("expected the login screen question, got %s", qs[m.q].Key)
	}
	show(t, "login screen", m)
	press(m, "enter") // its default
	press(m, "y")     // walls: yes
	if m.sc != scSummary {
		t.Fatalf("expected the summary, got screen %d (question %s)", m.sc, qs[m.q].Key)
	}
	out := show(t, "summary", m)
	c := m.choices()
	want := Choices{"editions": "desktop,lite", "apps": "files", "pleamar": "yes", "extras": "yes",
		"icons": "adwair", "cursor": "bibata", "walls": "yes",
		"sddm": qs[6].Opts[qs[6].Def].Key}
	for k, v := range want {
		if c[k] != v {
			t.Errorf("%s: %s, want %s", k, c[k], v)
		}
	}
	if !strings.Contains(out, "Ready to install") {
		t.Errorf("summary lacks its title")
	}

	// the progress screen, as the steps would send it
	x.C = c
	m.steps = x.Steps()
	m.st = make([]stepState, len(m.steps))
	for i, s := range m.steps {
		m.st[i] = stepState{title: s.Title, state: "wait", frac: -1}
	}
	m.sc = scRunning
	m.Update(msgStepStart{0})
	m.Update(msgOk{"38 packages in place"})
	m.Update(msgStepEnd{0})
	m.Update(msgStepStart{1})
	m.Update(msgProgress{0.42})
	m.Update(msgDetail{"Compiling smithay v0.6.0"})
	m.Update(msgWarn{"Ubuntu 24.04.5 LTS has no package «libfoo»: skipped"})
	show(t, "running (a bar)", m)
	m.Update(msgProgress{-1})
	m.pulse = 7
	show(t, "running (no measure)", m)
	for i := 1; i < len(m.st); i++ {
		m.Update(msgStepStart{i})
		m.Update(msgStepEnd{i})
	}
	m.Update(msgAllDone{nil})
	x.Src = "/home/someone/.config/pleamar/shells/flamingo"
	show(t, "done", m)

	m.Update(msgAllDone{fatal("could not clone https://example.invalid/flamingo.git")})
	show(t, "stopped", m)
}

func TestParsers(t *testing.T) {
	cases := []struct {
		p    parser
		line string
		want float64
	}{
		{parseApt, "pmstatus:libfoo:50.0000:Installing libfoo", 0.75},
		{parseApt, "dlstatus:1:25.0000:Retrieving file 1 of 4", 0.2},
		{parseCount, "( 3/12) installing python-pillow", 0.5 + 0.5*3/12},
		{parseCount, "[ 2/8] Installing glib2", 0.5 + 0.5*2/8},
		{parseCount, "Retrieving: foo-1.0.x86_64 (4/8), 120 KiB", 0.1 + 0.4*4/8},
		{parseCmake, "[ 45%] Building CXX object", 0.45},
		{parseGit, "Receiving objects:  50% (10/20)", 0.45},
	}
	for _, c := range cases {
		if f, _ := c.p(c.line); fmt.Sprintf("%.3f", f) != fmt.Sprintf("%.3f", c.want) {
			t.Errorf("%q: %.3f, want %.3f", c.line, f, c.want)
		}
	}
}

func TestIniSet(t *testing.T) {
	f := filepath.Join(t.TempDir(), "kdeglobals")
	os.WriteFile(f, []byte("[General]\nfoo=1\n\n[Icons]\nTheme=breeze\n"), 0o644)
	IniSet(f, "Icons", "Theme", "Adwaita")
	IniSet(f, "KDE", "widgetStyle", "kvantum")
	b, _ := os.ReadFile(f)
	want := "[General]\nfoo=1\n\n[Icons]\nTheme=Adwaita\n\n[KDE]\nwidgetStyle=kvantum\n"
	if string(b) != want {
		t.Errorf("got %q", b)
	}
	if v := IniGet(f, "KDE", "widgetStyle"); v != "kvantum" {
		t.Errorf("IniGet: %q", v)
	}
	if v := IniGet(f, "KDE", "nothing"); v != "" {
		t.Errorf("IniGet of a missing key: %q", v)
	}
}

func TestRunProgress(t *testing.T) {
	x := testInstall(t)
	r := &recorder{}
	err := x.Sys.Run(context.Background(), r, parseCount, "sh", "-c", `printf '( 1/4) installing a\n( 2/4) installing b\r( 4/4) installing d\n'`)
	if err != nil {
		t.Fatal(err)
	}
	if len(r.p) != 3 || r.p[2] != 1 {
		t.Errorf("progress %v", r.p)
	}
}

type recorder struct{ p []float64 }

func (r *recorder) Progress(f float64) { r.p = append(r.p, f) }
func (r *recorder) Detail(string)      {}
func (r *recorder) Ok(string)          {}
func (r *recorder) Warn(string)        {}

func TestKdeRuntimes(t *testing.T) {
	got := kdeRuntimes("org.freedesktop.Platform\t25.08\norg.kde.Platform\t6.10\norg.kde.Platform\t5.15-24.08\norg.kde.Platform\t6.9\norg.kde.KStyle.Adwaita\t6.10\n")
	if strings.Join(got, ",") != "6.10,6.9" {
		t.Errorf("kdeRuntimes: %v", got)
	}
}
