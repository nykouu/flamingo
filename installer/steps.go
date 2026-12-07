package main

// What gets installed, step by step: the same steps as the old installer.sh,
// each one reporting its progress.

import (
	"bufio"
	"bytes"
	"context"
	"errors"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"strings"
	"time"
)

// Reporter is where a step says how it is going: the progress screen, or
// plain lines when there is no terminal.
type Reporter interface {
	Progress(f float64) // 0–1; below 0 when it cannot be known
	Detail(s string)    // the latest thing happening
	Ok(s string)
	Warn(s string)
}

type Step struct {
	Title string
	Run   func(ctx context.Context, x *Install, r Reporter) error
}

// errFatal stops the whole installation (the old installer's `die`).
type errFatal struct{ msg string }

func (e errFatal) Error() string { return e.msg }

func fatal(f string, a ...any) error { return errFatal{fmt.Sprintf(f, a...)} }

type Install struct {
	Sys    *System
	C      Choices
	Mode   string // menu, defaults, update
	Source string // a checkout of Flamingo, when the bootstrap had one
	Repo   string
	Branch string
	Conf   string // ~/.config/pleamar
	Dest   string // ~/.config/pleamar/shells/flamingo
	Bin    string // ~/.local/bin
	Data   string // ~/.local/share
	XConf  string // ~/.config
	Work   string // ~/.cache/flamingo-install
	Src    string // where Flamingo ended up (resolved)
	Log    *Log
	Home   string
}

const (
	pleamarInstaller = "https://raw.githubusercontent.com/k4ditano/pleamar/main/install.sh"
	darklyRepo       = "https://github.com/Bali10050/Darkly.git"
	adwairRepo       = "https://github.com/kusaida/Adwair.git"
	matugenReleases  = "https://github.com/InioX/matugen/releases"
	bibataURL        = "https://github.com/ful1e5/Bibata_Cursor/releases/latest/download"
	backgroundsURL   = "https://github.com/GNOME/gnome-backgrounds/archive/refs/heads/main.tar.gz"
	minRust          = "1.88"
	// the oldest pleamar Flamingo runs on: its scenes say `language 0.15`
	// and use the video service (0.8.2) and the logic's on("shown") (0.8.3);
	// an older one refuses session.plm and the login stays black
	minPleamar = "0.8.3"
)

func (x *Install) Steps() []Step {
	var st []Step
	add := func(t string, f func(context.Context, *Install, Reporter) error) { st = append(st, Step{t, f}) }
	update := x.Mode == "update"
	// Uninstall Flamingo Plasma and Flamingo Lite (the first screen;
	// --uninstall-plasma, --uninstall-lite: one of them): that alone
	switch x.Mode {
	case "uninstall-shells":
		add("Uninstall Flamingo Plasma and Flamingo Lite", stepUninstallShells)
		return st
	case "uninstall-plasma":
		add("Uninstall Flamingo Plasma", stepUninstallShells)
		return st
	case "uninstall-lite":
		add("Uninstall Flamingo Lite", stepUninstallShells)
		return st
	}

	if !update && x.C.Yes("pleamar") {
		add("pleamar and pleamar-wm", stepPleamar)
	}
	// An update brings scenes that may need a newer pleamar than the one
	// installed: it is updated first, so the new Flamingo never meets an
	// old pleamar (one that is new enough is left to pleamar's own updates).
	if update && have("pleamar") && !versionGE(pleamarVersion(), minPleamar) {
		add("pleamar and pleamar-wm "+minPleamar, stepPleamar)
	}
	add("Flamingo", stepFlamingo)
	// everything Flamingo needs to work, in one stage: the packages, the theme
	// tools, the brightness keys, pkexec, the login screen, the flamingo
	// command. Each part that fails is a warning; the install goes on.
	// Flamingo Plasma and Flamingo Lite are set up in it too (KWin's effects
	// and Plasma's own shell replaced; the shell's autostart), and again on
	// an update where they are installed.
	add("Dependencies", stepDeps)
	if update {
		return st
	}
	if x.C["icons"] != "keep" {
		add("Icons: "+map[string]string{"adwaita": "Adwaita", "adwair": "Adwair"}[x.C["icons"]], stepIcons)
	}
	if x.C["cursor"] != "keep" {
		add("Cursor: "+map[string]string{"adwaita": "Adwaita", "bibata": "Bibata Modern Classic"}[x.C["cursor"]], stepCursor)
	}
	if x.C.Yes("sddm") {
		add("Login Screen: SDDM and Flamingo's", stepLoginScreen)
	}
	if x.C.Yes("darkly") {
		add("Darkly (Qt style)", stepDarkly)
	}
	if x.C.Yes("walls") {
		add("GNOME's wallpapers", stepWalls)
	}
	return st
}

// ── Dependencies: one stage, each part a share of its bar ──────────

func stepDeps(ctx context.Context, x *Install, r Reporter) error {
	type part struct {
		share  float64
		detail string
		run    func(context.Context, *Install, Reporter) error
		always bool // also on `flamingo update`
	}
	parts := []part{
		{0.40, "Flamingo's packages", stepPackages, true},
		{0.12, "matugen (Appearance › Adaptive)", stepMatugen, true},
		{0.22, "lutgen (Background › Adapt to Theme Colors)", stepLutgen, true},
		{0.05, "the brightness keys and the mouse buttons", stepHotkeys, false},
		{0.05, "pkexec inside pleamar-wm", stepShells, false},
		{0.12, "pleamar-wm on the login screen", stepSession, false},
		{0.04, "the flamingo command", stepCommand, true},
		{0.02, "the login screen's theme", stepLoginTheme, true},
		{0.02, "VPN split tunneling's helper", stepVpnSplit, true},
	}
	if x.wants("plasma") {
		parts = append(parts, part{0.04, "Flamingo Plasma: KWin's effects, Plasma's own shell replaced", stepPlasma, true})
	}
	if x.wants("lite") {
		parts = append(parts, part{0.02, "Flamingo Lite: the shell started with your desktops", stepLite, true})
	}
	total := 0.0
	for _, p := range parts {
		total += p.share
	}
	at := 0.0
	for _, p := range parts {
		if x.Mode == "update" && !p.always {
			continue
		}
		p.share /= total
		r.Detail(p.detail)
		s := sub{r, at, at + p.share}
		if err := p.run(ctx, x, s); err != nil {
			if errors.Is(ctx.Err(), context.Canceled) {
				return ctx.Err()
			}
			r.Warn(p.detail + ": " + err.Error())
		}
		at += p.share
		r.Progress(at)
	}
	r.Progress(1)
	return nil
}

// ── 1. packages ─────────────────────────────────────────────────────

func stepPackages(ctx context.Context, x *Install, r Reporter) error {
	pk := x.Sys.pkgsCore()
	// Flamingo Plasma, chosen where KDE Plasma is not installed yet: KWin and
	// Plasma's session (not its applications)
	if x.Mode != "update" && x.wants("plasma") && !hasPlasma() {
		pk = append(pk, x.Sys.pkgsPlasma()...)
	} else if x.wants("plasma") && hasPlasma() && !auroraeInstalled() {
		pk = append(pk, x.Sys.pkgsAurorae()...)
	}
	if x.Mode != "update" && x.C.Yes("extras") {
		pk = append(pk, x.Sys.pkgsExtra()...)
		pk = append(pk, x.Sys.pkgsVideoDecode()...)
	}
	if err := x.Sys.Install(ctx, r, pk); err != nil {
		r.Warn("some packages did not install (see the log)")
	} else {
		r.Ok(fmt.Sprintf("%d packages in place", len(pk)))
	}
	if x.Sys.HasSystemd && x.Mode != "update" && x.C.Yes("extras") {
		for _, s := range []string{"bluetooth", "power-profiles-daemon"} {
			if exec.Command("systemctl", "list-unit-files", s+".service").Run() == nil &&
				exec.Command("systemctl", "is-enabled", "-q", s).Run() != nil {
				if x.Sys.Run(ctx, r, nil, "sudo", "-n", "systemctl", "enable", "--now", s) == nil {
					r.Ok("enabled " + s)
				}
			}
		}
	}
	if x.Sys.HasSystemd && exec.Command("systemctl", "is-active", "-q", "NetworkManager").Run() != nil {
		r.Warn("NetworkManager is not running: Settings' Wi-Fi and Network pages need it (sudo systemctl enable --now NetworkManager, if nothing else manages your network)")
	}
	return nil
}

// ── 2. pleamar ──────────────────────────────────────────────────────

// pleamarVersion: the installed pleamar's version ("0.8.3"), or "" if it
// does not answer. `pleamar --version` says "pleamar 0.8.3 · language 0.15".
func pleamarVersion() string {
	out, err := exec.Command("pleamar", "--version").Output()
	if err != nil {
		return ""
	}
	f := strings.Fields(string(out))
	if len(f) < 2 {
		return ""
	}
	return f[1]
}

func cargoVersion() string {
	out, err := exec.Command("cargo", "--version").Output()
	if err != nil {
		return ""
	}
	f := strings.Fields(string(out))
	if len(f) < 2 {
		return ""
	}
	return f[1]
}

func versionGE(a, b string) bool {
	pa, pb := strings.Split(a, "."), strings.Split(b, ".")
	for i := 0; i < len(pb); i++ {
		var na, nb int
		if i < len(pa) {
			fmt.Sscanf(pa[i], "%d", &na)
		}
		fmt.Sscanf(pb[i], "%d", &nb)
		if na != nb {
			return na > nb
		}
	}
	return true
}

// a share of a step's bar: stages laid one after another
type sub struct {
	r        Reporter
	from, to float64
}

func (s sub) Progress(f float64) {
	if f < 0 {
		s.r.Progress(-1)
		return
	}
	s.r.Progress(s.from + (s.to-s.from)*f)
}
func (s sub) Detail(t string) { s.r.Detail(t) }
func (s sub) Ok(t string)     { s.r.Ok(t) }
func (s sub) Warn(t string)   { s.r.Warn(t) }

func stepPleamar(ctx context.Context, x *Install, r Reporter) error {
	if err := x.Sys.Install(ctx, sub{r, 0, 0.15}, x.Sys.pkgsPleamarBuild()); err != nil {
		r.Warn("some of pleamar's build packages did not install")
	}
	rust := cargoVersion()
	if rust == "" || !versionGE(rust, minRust) {
		if rust == "" && x.Sys.Family != "debian" {
			p := map[string]string{"arch": "rust", "fedora": "cargo", "suse": "cargo"}[x.Sys.Family]
			if p != "" {
				x.Sys.Install(ctx, sub{r, 0.15, 0.2}, []string{p})
				rust = cargoVersion()
			}
		}
		if rust == "" || !versionGE(rust, minRust) {
			r.Detail(fmt.Sprintf("Rust %s is older than pleamar needs (%s): rustup's, in ~/.rustup and ~/.cargo", orNone(rust), minRust))
			rs := filepath.Join(x.Work, "rustup-init.sh")
			if err := x.Sys.Download(ctx, sub{r, 0.2, 0.22}, "https://sh.rustup.rs", rs); err == nil &&
				x.Sys.Run(ctx, sub{r, 0.22, 0.3}, nil, "sh", rs, "-y", "--profile", "minimal") == nil {
				r.Ok("rust " + cargoVersion() + " (rustup)")
			} else {
				r.Warn("rustup did not install: pleamar may not build")
			}
			os.Remove(rs)
		}
	}
	r.Progress(0.3)
	// pleamar's installer asks only when its input is a terminal: here it has
	// none, and what it would offer to install is already in place.
	var cmd []string
	if have("pleamar-update") {
		r.Detail("pleamar is installed: updating it (pleamar-update)")
		cmd = []string{"pleamar-update"}
	} else {
		sh := filepath.Join(x.Work, "pleamar-install.sh")
		if err := x.Sys.Download(ctx, sub{r, 0.3, 0.31}, pleamarInstaller, sh); err != nil {
			return fatal("could not download pleamar's installer: %v", err)
		}
		cmd = []string{"sh", sh}
	}
	stop := make(chan struct{})
	go watchCargo(x, sub{r, 0.31, 0.99}, stop)
	err := x.Sys.Run(ctx, sub{r, 0.31, 0.99}, nil, cmd[0], cmd[1:]...)
	close(stop)
	if err != nil {
		if errors.Is(ctx.Err(), context.Canceled) {
			return ctx.Err()
		}
		if cmd[0] != "pleamar-update" {
			return fatal("pleamar's installer did not finish (see the log)")
		}
		r.Warn("pleamar-update did not finish (see the log)")
	}
	// Flamingo's scenes need minPleamar: an older one left in place (an
	// update that did not finish) would leave the login black
	if v := pleamarVersion(); !versionGE(v, minPleamar) {
		return fatal("Flamingo needs pleamar %s or newer, and %s is installed (see the log)", minPleamar, orNone(v))
	}
	if out, err := exec.Command("pleamar", "--version").Output(); err == nil {
		r.Ok(strings.SplitN(strings.TrimSpace(string(out)), "\n", 2)[0])
	}
	return nil
}

func orNone(s string) string {
	if s == "" {
		return "(none)"
	}
	return s
}

// watchCargo estimates a first build's progress: cargo --quiet says nothing
// while it works, but each unit it builds leaves a folder in
// target/release/.fingerprint, and Cargo.lock says how many crates there are.
// A build that starts with those folders already there (an update) is too
// short to bother: the bar just shows that it is working.
func watchCargo(x *Install, r Reporter, stop chan struct{}) {
	src := filepath.Join(x.Data, "pleamar", "src")
	if b, err := os.ReadFile(filepath.Join(x.Bin, ".pleamar-src")); err == nil {
		src = strings.TrimSpace(string(b))
	}
	repos := []string{"pleamar", "pleamar-wm"}
	fresh := true
	for _, rp := range repos {
		if _, err := os.Stat(filepath.Join(src, rp, "target", "release", ".fingerprint")); err == nil {
			fresh = false
		}
	}
	t := time.NewTicker(time.Second)
	defer t.Stop()
	for {
		select {
		case <-stop:
			return
		case <-t.C:
		}
		if !fresh {
			r.Progress(-1)
			continue
		}
		total, done := 0, 0
		for _, rp := range repos {
			if b, err := os.ReadFile(filepath.Join(src, rp, "Cargo.lock")); err == nil {
				total += strings.Count(string(b), "[[package]]")
			}
			if es, err := os.ReadDir(filepath.Join(src, rp, "target", "release", ".fingerprint")); err == nil {
				done += len(es)
			}
		}
		if total == 0 {
			r.Progress(-1)
			continue
		}
		// a crate leaves about 1.3 folders (its build script makes more)
		f := float64(done) / (float64(total) * 1.3)
		if f > 0.97 {
			f = 0.97
		}
		r.Progress(f)
	}
}

// ── 3. Flamingo ─────────────────────────────────────────────────────

func isFlamingo(dir string) bool {
	if dir == "" {
		return false
	}
	_, e1 := os.Stat(filepath.Join(dir, "session.plm"))
	st, e2 := os.Stat(filepath.Join(dir, "settings"))
	return e1 == nil && e2 == nil && st.IsDir()
}

func stepFlamingo(ctx context.Context, x *Install, r Reporter) error {
	if _, err := os.Lstat(x.Dest); err == nil {
		real, _ := filepath.EvalSymlinks(x.Dest)
		src, _ := filepath.EvalSymlinks(x.Source)
		_, gerr := os.Stat(filepath.Join(real, ".git"))
		// the bootstrap has just cloned or pulled the checkout it hands over
		if x.Mode != "update" && gerr == nil && real != src {
			if x.Sys.Run(ctx, r, parseGit, "git", "-C", real, "pull", "--ff-only", "--progress") == nil {
				r.Ok("updated " + real)
			} else {
				r.Warn("could not pull " + real + " (local changes?)")
			}
		} else {
			r.Ok("in " + real)
		}
	} else if isFlamingo(x.Source) {
		os.MkdirAll(filepath.Dir(x.Dest), 0o755)
		if err := os.Symlink(x.Source, x.Dest); err != nil {
			return fatal("could not link %s: %v", x.Dest, err)
		}
		r.Ok("linked " + x.Dest + " → " + x.Source)
	} else {
		os.MkdirAll(filepath.Dir(x.Dest), 0o755)
		if err := x.Sys.Run(ctx, r, parseGit, "git", "clone", "--progress", "--branch", x.Branch, x.Repo, x.Dest); err != nil {
			return fatal("could not clone %s", x.Repo)
		}
		r.Ok("cloned into " + x.Dest)
	}
	x.Src, _ = filepath.EvalSymlinks(x.Dest)
	r.Progress(0.6)

	// the window manager's scene
	wm := filepath.Join(x.Conf, "wm")
	if fi, err := os.Lstat(wm); err == nil && fi.Mode()&os.ModeSymlink == 0 {
		os.Rename(wm, wm+".before-flamingo")
		r.Ok("the old ~/.config/pleamar/wm is now wm.before-flamingo")
	}
	os.Remove(wm)
	// only a scene this pleamar can read becomes the window manager: one it
	// cannot would end the session at once, back to the login screen
	pl := "pleamar"
	if !have(pl) && fileExec(filepath.Join(x.Bin, "pleamar")) {
		pl = filepath.Join(x.Bin, "pleamar")
	}
	checkErr := x.Sys.Run(ctx, r, nil, pl, "--check", filepath.Join(x.Src, "session.plm"))
	if checkErr != nil {
		r.Warn("Flamingo's scene does not pass `pleamar --check` with this pleamar (see the log): pleamar-wm keeps its own scene. Run `flamingo update` (or update pleamar) and install again")
	} else if err := os.Symlink("shells/flamingo", wm); err != nil {
		r.Warn("could not link ~/.config/pleamar/wm: " + err.Error())
	} else {
		r.Ok("~/.config/pleamar/wm → shells/flamingo")
	}

	// keys.conf: Flamingo's block, once (Settings edits it afterwards)
	keys := filepath.Join(x.Conf, "keys.conf")
	if _, err := os.Stat(keys); err != nil {
		os.WriteFile(keys, []byte("# Your key bindings (pleamar-wm keys).\ndefaults\n"), 0o644)
	}
	kb, _ := os.ReadFile(keys)
	if regexp.MustCompile(`(?m)^# ---- Flamingo`).Match(kb) {
		r.Ok("keys.conf has Flamingo's block")
	} else {
		if _, err := os.Stat(keys + ".before-flamingo"); err != nil {
			os.WriteFile(keys+".before-flamingo", kb, 0o644)
		}
		block, err := os.ReadFile(filepath.Join(x.Src, "tools", "keys-flamingo.conf"))
		if err != nil {
			r.Warn("tools/keys-flamingo.conf is missing: keys.conf left as it was")
		} else {
			f, _ := os.OpenFile(keys, os.O_APPEND|os.O_WRONLY, 0o644)
			f.Write(append([]byte("\n"), block...))
			f.Close()
			r.Ok("keys.conf: Flamingo's block added (backup: keys.conf.before-flamingo)")
		}
	}
	// new default bindings (the screenshot keys, the tiling set), each added
	// once; the user's own lines are kept (tools/keys-conf.py sync)
	if x.Sys.RunIn(ctx, r, nil, "", []string{"PLEAMAR_CONFIG=" + x.Conf}, "python3",
		filepath.Join(x.Src, "tools", "keys-conf.py"), "sync") != nil {
		r.Warn("keys.conf: the new default bindings were not added (see the log)")
	}
	// a key binding hold left by Settings (docs/deploy.md §9)
	if st, err := os.Stat(keys); err == nil && st.Size() == 0 {
		if _, err := os.Stat(keys + ".flamingo-hold"); err == nil {
			os.Rename(keys+".flamingo-hold", keys)
		}
	}
	r.Progress(0.8)

	// autostart: no Marea, no swaybg, no second polkit agent (Flamingo is all three)
	auto := filepath.Join(x.Conf, "autostart")
	if b, err := os.ReadFile(auto); err == nil {
		re := regexp.MustCompile(`marea start|swaybg|polkit`)
		var out []string
		changed := false
		for _, l := range strings.Split(string(b), "\n") {
			if !strings.HasPrefix(strings.TrimSpace(l), "#") && re.MatchString(l) {
				l = "# replaced by Flamingo: " + l
				changed = true
			}
			out = append(out, l)
		}
		if changed {
			if _, err := os.Stat(auto + ".before-flamingo"); err != nil {
				os.WriteFile(auto+".before-flamingo", b, 0o644)
			}
			os.Remove(auto) // it may be read-only
			if err := os.WriteFile(auto, []byte(strings.Join(out, "\n")), 0o644); err != nil {
				r.Warn("could not rewrite autostart: " + err.Error())
			} else {
				r.Ok("autostart: Marea, swaybg and the polkit agent turned off (backup: autostart.before-flamingo)")
			}
		} else {
			r.Ok("autostart is ready")
		}
	}
	r.Progress(1)
	return nil
}

// ── 4. the flamingo command ─────────────────────────────────────────

func stepCommand(ctx context.Context, x *Install, r Reporter) error {
	os.MkdirAll(x.Bin, 0o755)
	script := "#!/bin/sh\n# Flamingo's command: the real one is in the repository (tools/flamingo-cli.sh)\n" +
		"exec sh \"${XDG_CONFIG_HOME:-$HOME/.config}/pleamar/shells/flamingo/tools/flamingo-cli.sh\" \"$@\"\n"
	p := filepath.Join(x.Bin, "flamingo")
	if err := os.WriteFile(p, []byte(script), 0o755); err != nil {
		return err
	}
	os.Chmod(p, 0o755)
	r.Ok(p + " (flamingo update, flamingo settings, flamingo version)")
	if !strings.Contains(":"+os.Getenv("PATH")+":", ":"+x.Bin+":") {
		r.Warn(x.Bin + " is not in your PATH: add it to your shell's profile")
	}
	r.Progress(1)
	return nil
}

// ── 5. system files (sudo) ─────────────────────────────────────────

func stepSession(ctx context.Context, x *Install, r Reporter) error {
	pu := "pleamar-update"
	if !have(pu) && fileExec(filepath.Join(x.Bin, "pleamar-update")) {
		pu = filepath.Join(x.Bin, "pleamar-update") // ~/.local/bin, not in this PATH yet
	} else if !have(pu) {
		r.Warn("pleamar-update is not installed: no login-screen session")
		return nil
	}
	r.Progress(-1)
	if err := x.Sys.Run(ctx, r, nil, pu, "--session"); err != nil {
		r.Warn("pleamar-update --session did not finish (see the log)")
	} else {
		r.Ok("«pleamar-wm» is on the login screen")
	}
	return nil
}

func loginShell() string {
	out, _ := exec.Command("sh", "-c", `getent passwd "$(id -un)" | cut -d: -f7`).Output()
	s := strings.TrimSpace(string(out))
	if s == "" {
		s = os.Getenv("SHELL")
	}
	return filepath.Base(s)
}

func stepShells(ctx context.Context, x *Install, r Reporter) error {
	wrapper := filepath.Join(x.Data, "pleamar-wm", "shell", loginShell())
	b, _ := os.ReadFile("/etc/shells")
	for _, l := range strings.Split(string(b), "\n") {
		if strings.TrimSpace(l) == wrapper {
			r.Ok("already there")
			return nil
		}
	}
	cmd := exec.CommandContext(ctx, "sudo", "-n", "tee", "-a", "/etc/shells")
	cmd.Stdin = strings.NewReader(wrapper + "\n")
	if err := cmd.Run(); err != nil {
		r.Warn("could not add " + wrapper + " to /etc/shells")
		return nil
	}
	r.Ok("added " + wrapper)
	return nil
}

// VPN split tunneling (Settings › Network › a VPN › Split Tunneling): its
// root helper as root's own copy (a root service never runs a file the
// user can write) and its service for this user, enabled. It does nothing
// until the user chooses apps for a VPN. Run again whenever the helper
// changed (vpnSplitOutdated), so `flamingo update` keeps it current.
const (
	vpnSplitHelper = "/usr/local/libexec/flamingo/vpn-split.py"
	vpnSplitUnit   = "/etc/systemd/system/flamingo-vpn-split@.service"
)

func vpnSplitOutdated(x *Install) bool {
	if !x.Sys.HasSystemd || x.Src == "" {
		return false
	}
	for src, dst := range map[string]string{"vpn-split.py": vpnSplitHelper, "flamingo-vpn-split@.service": vpnSplitUnit} {
		a, err := os.ReadFile(filepath.Join(x.Src, "tools", src))
		if err != nil {
			return false
		}
		b, err := os.ReadFile(dst)
		if err != nil || !bytes.Equal(a, b) {
			return true
		}
	}
	return false
}

func stepVpnSplit(ctx context.Context, x *Install, r Reporter) error {
	if !x.Sys.HasSystemd {
		r.Warn("no systemd: VPN split tunneling stays unavailable")
		return nil
	}
	user := os.Getenv("USER")
	if user == "" {
		out, _ := exec.Command("id", "-un").Output()
		user = strings.TrimSpace(string(out))
	}
	unit := "flamingo-vpn-split@" + user + ".service"
	if vpnSplitOutdated(x) {
		if x.Sys.Run(ctx, r, nil, "sudo", "-n", "install", "-D", "-o", "root", "-g", "root", "-m", "755", filepath.Join(x.Src, "tools", "vpn-split.py"), vpnSplitHelper) != nil ||
			x.Sys.Run(ctx, r, nil, "sudo", "-n", "install", "-D", "-o", "root", "-g", "root", "-m", "644", filepath.Join(x.Src, "tools", "flamingo-vpn-split@.service"), vpnSplitUnit) != nil {
			r.Warn("could not install VPN split tunneling's helper")
			return nil
		}
		x.Sys.Run(ctx, r, nil, "sudo", "-n", "systemctl", "daemon-reload")
		// a running one takes the new helper
		x.Sys.Run(ctx, r, nil, "sudo", "-n", "systemctl", "try-restart", unit)
	}
	if exec.Command("systemctl", "is-enabled", "-q", unit).Run() != nil {
		if x.Sys.Run(ctx, r, nil, "sudo", "-n", "systemctl", "enable", "--now", unit) != nil {
			r.Warn("could not start " + unit)
			return nil
		}
	}
	r.Ok(unit + " in place")
	return nil
}

func stepHotkeys(ctx context.Context, x *Install, r Reporter) error {
	// the laptop's hotkey devices (brightness keys: tools/hotkeys.py) and the
	// pointing devices (the right button's release: tools/buttons.py)
	for _, name := range []string{"70-flamingo-hotkeys.rules", "70-flamingo-pointer.rules"} {
		rule := filepath.Join(x.Src, "tools", name)
		if x.Sys.Run(ctx, r, nil, "sudo", "-n", "install", "-m", "644", rule, "/etc/udev/rules.d/") != nil {
			r.Warn("could not install " + name)
			return nil
		}
	}
	x.Sys.Run(ctx, r, nil, "sudo", "-n", "udevadm", "control", "--reload")
	x.Sys.Run(ctx, r, nil, "sudo", "-n", "udevadm", "trigger", "-s", "input")
	r.Ok("rules installed (in effect now, or from the next boot)")
	return nil
}

// ── 6. themes ───────────────────────────────────────────────────────

func (x *Install) gset(r Reporter, args ...string) {
	out, err := exec.Command("gsettings", append([]string{"set"}, args...)...).CombinedOutput()
	if err != nil {
		x.Log.Printf("gsettings set %s: %s", strings.Join(args, " "), out)
		r.Warn("gsettings set " + strings.Join(args, " ") + " failed")
	}
}

func stepIcons(ctx context.Context, x *Install, r Reporter) error {
	kde := filepath.Join(x.XConf, "kdeglobals")
	switch x.C["icons"] {
	case "adwaita":
		x.Sys.Install(ctx, r, []string{"adwaita-icon-theme"})
		x.gset(r, "org.gnome.desktop.interface", "icon-theme", "Adwaita")
		IniSet(kde, "Icons", "Theme", "Adwaita")
		r.Ok("Adwaita")
	case "adwair":
		dir := filepath.Join(x.Work, "Adwair")
		os.RemoveAll(dir)
		if x.Sys.Run(ctx, sub{r, 0, 0.7}, parseGit, "git", "clone", "--progress", "--depth", "1", adwairRepo, dir) != nil {
			r.Warn("Adwair did not download (see the log)")
			return nil
		}
		r.Progress(-1)
		if x.Sys.RunIn(ctx, r, nil, dir, nil, "bash", "./install.sh") != nil {
			r.Warn("Adwair did not install (see the log)")
			return nil
		}
		x.gset(r, "org.gnome.desktop.interface", "icon-theme", "Adwair")
		IniSet(kde, "Icons", "Theme", "Adwair")
		r.Ok("Adwair, in " + filepath.Join(x.Data, "icons", "Adwair"))
	}
	r.Progress(1)
	return nil
}

func stepCursor(ctx context.Context, x *Install, r Reporter) error {
	switch x.C["cursor"] {
	case "adwaita":
		if x.Sys.Family == "arch" {
			x.Sys.Install(ctx, r, []string{"adwaita-cursors"})
		}
		x.gset(r, "org.gnome.desktop.interface", "cursor-theme", "Adwaita")
		r.Ok("Adwaita")
	case "bibata", "bibata-ice":
		name := "Bibata-Modern-Classic"
		if x.C["cursor"] == "bibata-ice" {
			name = "Bibata-Modern-Ice"
		}
		tarball := filepath.Join(x.Work, name+".tar.xz")
		icons := filepath.Join(x.Data, "icons")
		os.MkdirAll(icons, 0o755)
		if err := x.Sys.Download(ctx, sub{r, 0, 0.9}, bibataURL+"/"+name+".tar.xz", tarball); err != nil {
			r.Warn("Bibata did not download: " + err.Error())
			return nil
		}
		r.Detail("unpacking")
		if x.Sys.Run(ctx, r, nil, "tar", "-xJf", tarball, "-C", icons) != nil {
			r.Warn("Bibata did not unpack (see the log)")
			return nil
		}
		x.gset(r, "org.gnome.desktop.interface", "cursor-theme", name)
		r.Ok(name + ", in " + filepath.Join(icons, name))
	}
	// pleamar-wm reads ~/.icons/default (the shell keeps it on gsettings' too)
	if exec.Command("python3", filepath.Join(x.Src, "tools", "cursor-theme.py")).Run() == nil {
		r.Ok("pleamar-wm's pointer follows it from the next login")
	}
	r.Progress(1)
	return nil
}

func stepDarkly(ctx context.Context, x *Install, r Reporter) error {
	// (not plasma-integration: on Arch it brings xdg-desktop-portal-kde and
	// pieces of Plasma with it; the style is set by QT_STYLE_OVERRIDE instead)
	installed := "no"
	switch x.Sys.Family {
	case "arch":
		for _, h := range []string{"paru", "yay"} {
			if have(h) {
				r.Detail("darkly-bin from the AUR (" + h + ")")
				if x.Sys.Run(ctx, sub{r, 0.1, 1}, parseCount, h, "-S", "--needed", "--noconfirm", "darkly-bin") == nil {
					installed = "yes"
				}
				break
			}
		}
	case "fedora":
		if x.Sys.Run(ctx, sub{r, 0.1, 0.3}, nil, "sudo", "-n", "dnf", "copr", "enable", "-y", "deltacopy/darkly") == nil &&
			x.Sys.Install(ctx, sub{r, 0.3, 1}, []string{"darkly"}) == nil {
			installed = "yes"
		}
	}
	if installed == "no" && x.Sys.Family == "debian" && !x.Sys.pkgAvailable("libkf6coreaddons-dev") {
		r.Warn("Darkly needs KDE Frameworks 6, which " + x.Sys.Distro + " does not have (Debian 13 and Ubuntu 25.04 do): skipped")
		return nil
	}
	if installed == "no" {
		r.Detail("building Darkly from source (Qt 6)")
		x.Sys.Install(ctx, sub{r, 0.1, 0.35}, x.Sys.pkgsDarklyBuild())
		dir := filepath.Join(x.Work, "Darkly")
		os.RemoveAll(dir)
		if x.Sys.Run(ctx, sub{r, 0.35, 0.45}, parseGit, "git", "clone", "--progress", "--single-branch", "--depth", "1", darklyRepo, dir) == nil &&
			x.Sys.RunIn(ctx, sub{r, 0.45, 1}, parseCmake, dir, nil, "bash", "./install.sh", "QT6") == nil {
			for _, g := range []string{"/usr/lib*/qt6/plugins/styles/darkly6.so*", "/usr/lib/*/qt6/plugins/styles/darkly6.so*"} {
				if m, _ := filepath.Glob(g); len(m) > 0 {
					installed = "yes"
				}
			}
		}
	}
	if installed != "yes" {
		r.Warn("Darkly did not install (see the log)")
		return nil
	}
	IniSet(filepath.Join(x.XConf, "kdeglobals"), "KDE", "widgetStyle", "Darkly")
	// Qt programs take the style from the environment (pleamar-session loads
	// env-pleamar); an older install's KDE platform theme line is replaced
	envf := filepath.Join(x.XConf, "uwsm", "env-pleamar")
	os.MkdirAll(filepath.Dir(envf), 0o755)
	b, _ := os.ReadFile(envf)
	b = regexp.MustCompile(`(?m)^export QT_QPA_PLATFORMTHEME=kde  # Flamingo.*\n?`).ReplaceAll(b, nil)
	if !regexp.MustCompile(`(?m)^export QT_STYLE_OVERRIDE=`).Match(b) {
		b = append(b, []byte("export QT_STYLE_OVERRIDE=Darkly  # Flamingo: the Qt style\n")...)
	}
	os.WriteFile(envf, b, 0o644)
	r.Ok("Darkly is the Qt style (Qt programs started after the next login)")
	r.Progress(1)
	return nil
}

func matugenVersion() string {
	for _, p := range []string{"matugen", filepath.Join(os.Getenv("HOME"), ".local", "bin", "matugen")} {
		if out, err := exec.Command(p, "--version").Output(); err == nil {
			return strings.TrimSpace(string(out))
		}
	}
	return ""
}

func stepMatugen(ctx context.Context, x *Install, r Reporter) error {
	if v := matugenVersion(); v != "" {
		r.Ok("already installed: " + v)
		r.Progress(1)
		return nil
	}
	// Arch has it in extra; elsewhere it is not packaged: matugen's own
	// release binary (x86_64 only), else cargo
	if x.Sys.Family == "arch" {
		x.Sys.Install(ctx, r, []string{"matugen"})
	}
	if matugenVersion() == "" && x.Sys.Arch == "x86_64" {
		r.Detail("asking GitHub for matugen's latest release")
		if tag := LatestTag(ctx, matugenReleases); tag != "" {
			tgz := filepath.Join(x.Work, "matugen.tar.gz")
			dir := filepath.Join(x.Work, "matugen")
			os.RemoveAll(dir)
			url := fmt.Sprintf("%s/download/%s/matugen-%s-x86_64.tar.gz", matugenReleases, tag, strings.TrimPrefix(tag, "v"))
			if err := x.Sys.Download(ctx, sub{r, 0, 0.95}, url, tgz); err == nil && ExtractTarGz(tgz, dir, 0) == nil {
				os.MkdirAll(x.Bin, 0o755)
				if b, err := os.ReadFile(filepath.Join(dir, "matugen")); err == nil {
					os.WriteFile(filepath.Join(x.Bin, "matugen"), b, 0o755)
				}
			} else if err != nil {
				x.Log.Printf("matugen download: %v", err)
			}
		}
	}
	if matugenVersion() == "" {
		if cargo := ensureCargo(ctx, x, r); cargo != "" {
			r.Detail("building matugen with cargo (a few minutes)")
			r.Progress(-1)
			x.Sys.Run(ctx, r, nil, cargo, "install", "--locked", "--root", filepath.Join(x.Home, ".local"), "matugen")
		}
	}
	if v := matugenVersion(); v != "" {
		r.Ok(v + ": Settings › Appearance › Adaptive")
	} else {
		r.Warn("matugen did not install: the Adaptive style stays unavailable (see the log)")
	}
	r.Progress(1)
	return nil
}

// ensureCargo finds cargo (on PATH, or rustup's in ~/.cargo/bin), else
// installs it: the distribution's package, then rustup. "" when none could be
// had; the caller warns and the install goes on.
func ensureCargo(ctx context.Context, x *Install, r Reporter) string {
	find := func() string {
		if have("cargo") {
			return "cargo"
		}
		if p := filepath.Join(x.Home, ".cargo", "bin", "cargo"); fileExec(p) {
			return p
		}
		return ""
	}
	if c := find(); c != "" {
		return c
	}
	r.Detail("installing Rust's cargo, to build it")
	if p := map[string]string{"arch": "rust", "fedora": "cargo", "suse": "cargo", "debian": "cargo"}[x.Sys.Family]; p != "" {
		x.Sys.Install(ctx, r, []string{p})
	}
	if c := find(); c != "" {
		return c
	}
	rs := filepath.Join(x.Work, "rustup-init.sh")
	defer os.Remove(rs)
	if err := x.Sys.Download(ctx, r, "https://sh.rustup.rs", rs); err != nil {
		x.Log.Printf("rustup download: %v", err)
		return ""
	}
	if err := x.Sys.Run(ctx, r, nil, "sh", rs, "-y", "--profile", "minimal"); err != nil {
		x.Log.Printf("rustup: %v", err)
	}
	return find()
}

// lutgen (github.com/ozwaldorf/lutgen-rs): in no distribution's main
// repositories, so cargo builds it into ~/.cargo/bin (tools/wall-adapt.py
// looks there too)
func stepLutgen(ctx context.Context, x *Install, r Reporter) error {
	home := x.Home
	if have("lutgen") || fileExec(filepath.Join(home, ".cargo", "bin", "lutgen")) {
		r.Ok("already installed")
		r.Progress(1)
		return nil
	}
	cargo := ensureCargo(ctx, x, r)
	if cargo == "" {
		r.Warn("lutgen needs cargo (Rust), which did not install: Adapt to Theme Colors stays unavailable")
		return nil
	}
	r.Detail("building lutgen with cargo")
	r.Progress(-1)
	if x.Sys.Run(ctx, r, nil, cargo, "install", "--locked", "lutgen-cli") != nil {
		r.Warn("lutgen did not build (see the log)")
		return nil
	}
	r.Ok("lutgen, in ~/.cargo/bin")
	r.Progress(1)
	return nil
}

func fileExec(p string) bool {
	st, err := os.Stat(p)
	return err == nil && st.Mode()&0o111 != 0
}

func stepWalls(ctx context.Context, x *Install, r Reporter) error {
	x.Sys.Install(ctx, sub{r, 0, 0.1}, x.Sys.pkgsWalls())
	out := filepath.Join(x.Data, "wallpapers", "gnome")
	os.MkdirAll(out, 0o755)
	tgz := filepath.Join(x.Work, "gnome-backgrounds.tar.gz")
	if err := x.Sys.Download(ctx, sub{r, 0.1, 0.6}, backgroundsURL, tgz); err != nil {
		r.Warn("the wallpapers did not download: " + err.Error())
		return nil
	}
	r.Detail("unpacking")
	dir := filepath.Join(x.Work, "gnome-backgrounds")
	os.RemoveAll(dir)
	if err := ExtractTarGz(tgz, dir, 1); err != nil {
		r.Warn("the wallpapers did not unpack: " + err.Error())
		return nil
	}
	files, _ := filepath.Glob(filepath.Join(dir, "backgrounds", "*"))
	var todo []string
	for _, f := range files {
		b := filepath.Base(f)
		if strings.Contains(b, "-thumbnail.") || strings.Contains(b, ".xml") || b == "meson.build" {
			continue
		}
		switch strings.ToLower(filepath.Ext(b)) {
		case ".jxl", ".svg", ".png", ".jpg", ".jpeg", ".webp":
			todo = append(todo, f)
		}
	}
	n := 0
	djxl, rsvg := have("djxl"), have("rsvg-convert")
	for i, f := range todo {
		b := filepath.Base(f)
		stem := strings.TrimSuffix(b, filepath.Ext(b))
		r.Progress(0.6 + 0.4*float64(i)/float64(len(todo)))
		r.Detail(fmt.Sprintf("%s (%d of %d)", b, i+1, len(todo)))
		png := filepath.Join(out, stem+".png")
		if _, err := os.Stat(png); err == nil {
			n++
			continue
		}
		var err error
		switch strings.ToLower(filepath.Ext(b)) {
		case ".jxl":
			if !djxl {
				continue
			}
			err = exec.CommandContext(ctx, "djxl", f, png).Run()
		case ".svg":
			if !rsvg {
				continue
			}
			err = exec.CommandContext(ctx, "rsvg-convert", "-w", "3840", f, "-o", png).Run()
		default:
			var data []byte
			if data, err = os.ReadFile(f); err == nil {
				err = os.WriteFile(filepath.Join(out, b), data, 0o644)
			}
		}
		if err == nil {
			n++
		} else {
			x.Log.Printf("%s: %v", b, err)
		}
	}
	r.Ok(fmt.Sprintf("%d wallpapers in %s", n, out))
	if !djxl {
		r.Warn("djxl (libjxl) is missing: GNOME's .jxl wallpapers were skipped")
	}
	// GNOME's default, when the current one is not a picture pleamar can draw
	cur, _ := exec.Command("gsettings", "get", "org.gnome.desktop.background", "picture-uri").Output()
	c := strings.ToLower(strings.Trim(strings.TrimSpace(string(cur)), "'"))
	drawable := false
	for _, e := range []string{".png", ".jpg", ".jpeg", ".webp", ".gif"} {
		drawable = drawable || strings.HasSuffix(c, e)
	}
	if light := filepath.Join(out, "adwaita-l.png"); !drawable {
		if _, err := os.Stat(light); err == nil {
			x.gset(r, "org.gnome.desktop.background", "picture-uri", "file://"+light)
			x.gset(r, "org.gnome.desktop.background", "picture-uri-dark", "file://"+filepath.Join(out, "adwaita-d.png"))
			r.Ok("GNOME's Adwaita wallpaper set")
		}
	}
	r.Progress(1)
	return nil
}

// ── sudo ────────────────────────────────────────────────────────────

// sudoKeepAlive refreshes sudo's timestamp while the installer runs, so the
// steps (which use sudo -n, never asking) keep working.
func sudoKeepAlive(ctx context.Context) {
	go func() {
		t := time.NewTicker(45 * time.Second)
		defer t.Stop()
		for {
			select {
			case <-ctx.Done():
				return
			case <-t.C:
				exec.Command("sudo", "-n", "-v").Run()
			}
		}
	}()
}

func (x *Install) NeedsSudo() bool {
	if x.Sys.Family == "" || strings.HasPrefix(x.Mode, "uninstall-") {
		return false
	}
	if x.Mode != "update" {
		return true
	}
	return len(x.Sys.MissingOf(x.Sys.pkgsCore())) > 0 || themeOutdated(x) || vpnSplitOutdated(x)
}

// readLines: a small helper for tests and the done screen
func readLines(path string, n int) []string {
	f, err := os.Open(path)
	if err != nil {
		return nil
	}
	defer f.Close()
	var all []string
	sc := bufio.NewScanner(f)
	for sc.Scan() {
		all = append(all, sc.Text())
	}
	if len(all) > n {
		all = all[len(all)-n:]
	}
	return all
}
