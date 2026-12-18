// Flamingo's installer: pleamar and pleamar-wm, the Flamingo shell, and the
// optional extras, one question at a time, then each step with its progress.
//
//	flamingo-installer             the questions, then the installation
//	flamingo-installer --defaults  no questions: the default answers
//	flamingo-installer --update    what `flamingo update` runs: new packages and
//	                               config lines for the version now checked out
//
// installer.sh (the repository's root) builds or downloads this program and
// runs it; that is the way to start it.
package main

import (
	"context"
	"flag"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"strings"

	tea "charm.land/bubbletea/v2"
)

func main() {
	defaults := flag.Bool("defaults", false, "no questions: the default answers")
	update := flag.Bool("update", false, "what `flamingo update` runs")
	uninstallLite := flag.Bool("uninstall-lite", false, "removes Flamingo Lite (its autostart entry)")
	uninstallPlasma := flag.Bool("uninstall-plasma", false, "removes Flamingo Plasma and puts KDE Plasma's own shell and KWin's settings back")
	app := flag.String("app", "", "installs one of Flamingo's apps, `files` or `store`, or its newer release")
	apps := flag.Bool("apps", false, "Flamingo's apps alone to their newer releases (what `flamingo update` does when your copy of Flamingo has changes of its own)")
	plain := flag.Bool("plain", false, "plain lines instead of the screens")
	source := flag.String("source", "", "a checkout of Flamingo to use (installer.sh passes it)")
	flag.Usage = func() {
		fmt.Fprint(os.Stderr, `Flamingo's installer

  bash installer.sh               the questions, then the installation
  bash installer.sh --defaults    no questions: the default answers
  bash installer.sh --update      what 'flamingo update' runs
  bash installer.sh --app store   Flamingo Store alone, or its newer release
                                  (--app files: Flamingo Files)
  bash installer.sh --apps        the apps installed to their newer releases,
                                  Flamingo itself left as it is

Supported: systemd distributions with pacman (Arch, CachyOS, EndeavourOS,
Manjaro…), dnf (Fedora), zypper (openSUSE Tumbleweed) or apt (Debian 13+,
Ubuntu 24.04+ and their derivatives). See docs/deploy.md.
`)
	}
	flag.Parse()
	if *app != "" && appByKey(*app).Key == "" {
		fmt.Fprintln(os.Stderr, "✗ --app is files or store")
		os.Exit(2)
	}

	if os.Geteuid() == 0 {
		fmt.Fprintln(os.Stderr, "✗ run it as your own user, not root: it asks for sudo when it needs it")
		os.Exit(1)
	}
	home, _ := os.UserHomeDir()
	env := func(k, def string) string {
		if v := os.Getenv(k); v != "" {
			return v
		}
		return def
	}
	xconf := env("XDG_CONFIG_HOME", filepath.Join(home, ".config"))
	data := env("XDG_DATA_HOME", filepath.Join(home, ".local", "share"))
	work := filepath.Join(env("XDG_CACHE_HOME", filepath.Join(home, ".cache")), "flamingo-install")
	os.MkdirAll(work, 0o755)
	log := openLog(filepath.Join(work, "install.log"))

	// what pleamar's installer and rustup add, for the steps after them
	bin := filepath.Join(home, ".local", "bin")
	os.Setenv("PATH", filepath.Join(home, ".cargo", "bin")+":"+bin+":"+os.Getenv("PATH"))

	x := &Install{
		Sys:    detectSystem(log),
		Mode:   "menu",
		Source: *source,
		Repo:   env("FLAMINGO_REPO", "https://github.com/nykouu/flamingo.git"),
		Branch: env("FLAMINGO_BRANCH", "main"),
		Conf:   filepath.Join(xconf, "pleamar"),
		Bin:    bin,
		Data:   data,
		XConf:  xconf,
		Work:   work,
		Log:    log,
		Home:   home,
	}
	x.Dest = filepath.Join(x.Conf, "shells", "flamingo")
	x.Src = x.Dest
	switch {
	case *update:
		x.Mode = "update"
	case *defaults:
		x.Mode = "defaults"
	}
	log.Printf("mode %s · %s (%s) · systemd %v · source %q", x.Mode, x.Sys.Distro, orNone(x.Sys.Family), x.Sys.HasSystemd, x.Source)

	terminal := isTerminal(os.Stdin) && isTerminal(os.Stdout) && os.Getenv("TERM") != "dumb"
	if x.Mode == "menu" && !terminal {
		fmt.Println("No terminal to ask in: installing with the default answers (--defaults).")
		x.Mode = "defaults"
	}
	qs := questions(x.Sys)
	x.C = defaultChoices(qs)
	if x.Mode == "update" {
		// (Flamingo Plasma and Flamingo Lite stay as they are installed: lite.go's wants)
		x.C = Choices{"command": "yes", "icons": "keep", "cursor": "keep"}
	}
	switch {
	case *uninstallLite && *uninstallPlasma:
		x.Mode = "uninstall-shells"
		os.Exit(runPlain(x))
	case *uninstallLite:
		x.Mode = "uninstall-lite"
		os.Exit(runPlain(x))
	case *uninstallPlasma:
		x.Mode = "uninstall-plasma"
		os.Exit(runPlain(x))
	case *app != "":
		x.Mode = "app-" + *app
		os.Exit(runPlain(x))
	case *apps:
		x.Mode = "apps"
		os.Exit(runPlain(x))
	}

	// dark until the terminal says otherwise (the screens ask it: tui.go)
	initStyles(true)
	if *plain || !terminal {
		os.Exit(runPlain(x))
	}
	m := newModel(x, qs)
	p := tea.NewProgram(m)
	m.prog = p
	if _, err := p.Run(); err != nil {
		fmt.Fprintln(os.Stderr, "✗", err)
		os.Exit(1)
	}
	if m.stop != nil {
		m.stop()
	}
	// Uninstall Flamingo Plasma and Lite, chosen on the first screen: said in plain lines
	if m.uninstall {
		x.Mode = "uninstall-shells"
		os.Exit(runPlain(x))
	}
	// what stays on the terminal once the screens are gone
	switch {
	case m.quit && m.sc != scDone:
		fmt.Println("Nothing was installed.")
		os.Exit(1)
	case m.err != nil:
		fmt.Printf("✗ The installation stopped: %v\n  Log: %s\n", m.err, log.Path)
		os.Exit(1)
	default:
		printSummary(m)
	}
}

func printSummary(m *model) {
	for _, s := range m.st {
		icon := sOk.Render("✓")
		if s.state == "warn" {
			icon = sWarn.Render("!")
		}
		fmt.Printf("%s %s\n", icon, s.title)
		for _, n := range s.notes {
			if n.warn {
				fmt.Println("  " + sWarn.Render("! "+n.s))
			}
		}
	}
	if m.x.Mode == "update" {
		fmt.Println(sOk.Render("Updated."))
		return
	}
	fmt.Println()
	fmt.Println(sOk.Bold(true).Render("Flamingo is installed.") + " " + loginHint(m.x))
	fmt.Println("  Update later: flamingo update   ·   Settings: flamingo settings")
	if len(m.warns) > 0 {
		fmt.Printf("  %d warning(s): see above and %s\n", len(m.warns), m.x.Log.Path)
	}
}

// ── without a terminal: plain lines ─────────────────────────────────

type plainReporter struct {
	x    *Install
	last int // the last tenth of progress printed
}

func (p *plainReporter) Progress(f float64) {
	if f < 0 {
		return
	}
	if t := int(f * 10); t > p.last && t < 10 {
		p.last = t
		fmt.Printf("  … %d%%\n", t*10)
	}
}
func (p *plainReporter) Detail(string) {}
func (p *plainReporter) Ok(s string)   { fmt.Println("  ✓ " + s) }
func (p *plainReporter) Warn(s string) {
	fmt.Println("  ! " + s)
	p.x.Log.Println("warning: " + s)
	warnings = append(warnings, s)
}

var warnings []string

func runPlain(x *Install) int {
	if x.NeedsSudo() && exec.Command("sudo", "-n", "true").Run() != nil {
		fmt.Println("▸ sudo (for packages and system files)")
		c := exec.Command("sudo", "-v")
		c.Stdin, c.Stdout, c.Stderr = os.Stdin, os.Stdout, os.Stderr
		if c.Run() != nil {
			// (an unattended update, Settings' Install Updates Daily, has no
			// one to ask: what needs no password is still done)
			if (x.Mode != "update" && x.Mode != "apps") || isTerminal(os.Stdin) {
				fmt.Println("✗ sudo is needed")
				return 1
			}
			x.NoSudo = true
			fmt.Println("  ! no password could be asked for: what needs it is left for `flamingo update` in a terminal")
		}
	}
	ctx, cancel := context.WithCancel(context.Background())
	defer cancel()
	uninstall := strings.HasPrefix(x.Mode, "uninstall-")
	if x.Sys.Family != "" && !uninstall {
		sudoKeepAlive(ctx)
	}
	for _, s := range x.Steps() {
		fmt.Println("\n▸ " + s.Title)
		x.Log.Printf("== %s", s.Title)
		r := &plainReporter{x: x}
		if err := s.Run(ctx, x, r); err != nil {
			if _, ok := err.(errFatal); ok {
				fmt.Printf("✗ %v\n  Log: %s\n", err, x.Log.Path)
				return 1
			}
			r.Warn(err.Error())
		}
	}
	fmt.Println()
	for _, w := range warnings {
		fmt.Println("  ! " + w)
	}
	if x.Mode == "update" {
		fmt.Println("Updated.")
	} else if uninstall || strings.HasPrefix(x.Mode, "app-") || x.Mode == "apps" {
		fmt.Println("Done.")
	} else {
		fmt.Println("Flamingo is installed. " + loginHint(x))
		fmt.Println("Update later: flamingo update · Settings: flamingo settings")
	}
	if len(warnings) > 0 {
		fmt.Printf("%d warning(s): see above and %s\n", len(warnings), x.Log.Path)
	}
	return 0
}

// loginHint: where each edition chosen is found after logging out.
func loginHint(x *Install) string {
	var how []string
	if x.wants("desktop") {
		how = append(how, "«pleamar-wm» for Flamingo Desktop")
	}
	if x.wants("plasma") {
		how = append(how, "«Plasma (Wayland)» for Flamingo Plasma")
	}
	s := ""
	if len(how) > 0 {
		s = "Log out and choose " + strings.Join(how, " or ") + " on the login screen."
	}
	if x.wants("lite") {
		if s != "" {
			s += " "
		}
		s += "Flamingo Lite starts with your other desktops at their next login."
	}
	return s
}

func tilde(p string) string {
	if h, _ := os.UserHomeDir(); h != "" && strings.HasPrefix(p, h) {
		return "~" + strings.TrimPrefix(p, h)
	}
	return p
}
