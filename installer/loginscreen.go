package main

// The Login Screen stage: SDDM with Flamingo's login screen (sddm/flamingo,
// GNOME's GDM remade for SDDM), asked for in the questions ("sddm").
//
//   1. SDDM and the Qt modules the theme uses (pkgsSDDM)
//   2. the theme in /usr/share/sddm/themes/flamingo, with Adwaita Sans
//   3. /var/lib/flamingo-greeter, owned by you: tools/greeter-sync.py writes
//      your style, accent and wallpaper there, and the theme's
//      theme.conf.user is a link to its theme.conf (SDDM can't read ~)
//   4. /etc/sddm.conf.d/flamingo-theme.conf: [Theme] Current=flamingo (the
//      same file Settings › Appearance › Theme › Login Screen writes)
//   5. SDDM made the display manager (the current one disabled; from the
//      next boot, nothing is stopped now)
//
// `flamingo update` copies the theme again when it has changed
// (stepLoginTheme), if it is installed.

import (
	"bytes"
	"context"
	"os"
	"os/exec"
	"os/user"
	"path/filepath"
	"strings"
)

const (
	sddmTheme   = "/usr/share/sddm/themes/flamingo"
	greeterDir  = "/var/lib/flamingo-greeter"
	sddmConfDir = "/etc/sddm.conf.d"
)

// pkgsSDDM: SDDM, and the QML modules and SVG support its Qt greeter needs.
func (s *System) pkgsSDDM() []string {
	switch s.Family {
	case "arch":
		return []string{"sddm", "qt6-declarative", "qt6-svg"}
	case "fedora":
		return []string{"sddm", "qt6-qtdeclarative", "qt6-qtsvg"}
	case "suse":
		return []string{"sddm-qt6"}
	case "debian":
		if s.pkgAvailable("qml6-module-qtquick") {
			return []string{"sddm", "qml6-module-qtquick", "qt6-svg-plugins"}
		}
		return []string{"sddm", "qml-module-qtquick2", "libqt5svg5"}
	}
	return nil
}

// currentDM: the display manager's unit (gdm.service, sddm.service, …), or "".
func currentDM() string {
	p, err := filepath.EvalSymlinks("/etc/systemd/system/display-manager.service")
	if err != nil {
		return ""
	}
	return filepath.Base(p)
}

// themeOutdated: the installed theme differs from Flamingo's copy (or is
// missing a file). False when it isn't installed at all.
func themeOutdated(x *Install) bool {
	if _, err := os.Stat(sddmTheme); err != nil {
		return false
	}
	src := filepath.Join(x.Src, "sddm", "flamingo")
	differs := false
	filepath.Walk(src, func(p string, info os.FileInfo, err error) error {
		if err != nil || info.IsDir() || differs {
			return nil
		}
		rel, _ := filepath.Rel(src, p)
		a, _ := os.ReadFile(p)
		b, err2 := os.ReadFile(filepath.Join(sddmTheme, rel))
		if err2 != nil || !bytes.Equal(a, b) {
			differs = true
		}
		return nil
	})
	return differs
}

// installTheme copies sddm/flamingo (and Adwaita Sans) to SDDM's themes, and
// links theme.conf.user to the folder Flamingo writes your settings to.
func installTheme(ctx context.Context, x *Install, r Reporter) error {
	src := filepath.Join(x.Src, "sddm", "flamingo")
	fonts := filepath.Join(x.Src, "theme", "fonts")
	tmp := sddmTheme + ".new"
	steps := [][]string{
		{"rm", "-rf", tmp},
		{"cp", "-r", src, tmp},
		{"install", "-d", "-m", "755", filepath.Join(tmp, "fonts")},
		{"install", "-m", "644", filepath.Join(fonts, "AdwaitaSans-Regular.ttf"), filepath.Join(fonts, "LICENSE"), filepath.Join(tmp, "fonts")},
		{"ln", "-sfn", filepath.Join(greeterDir, "theme.conf"), filepath.Join(tmp, "theme.conf.user")},
		{"chmod", "-R", "a+rX", tmp},
		{"rm", "-rf", sddmTheme},
		{"mv", tmp, sddmTheme},
	}
	for _, c := range steps {
		if err := x.Sys.Run(ctx, r, nil, "sudo", append([]string{"-n"}, c...)...); err != nil {
			return fatal("could not install the theme (%s)", strings.Join(c, " "))
		}
	}
	return nil
}

func stepLoginScreen(ctx context.Context, x *Install, r Reporter) error {
	r.Detail("SDDM")
	x.Sys.Install(ctx, sub{r, 0, 0.6}, x.Sys.pkgsSDDM())
	if !have("sddm") {
		r.Warn("SDDM is not installed: the login screen was not set up")
		return nil
	}
	// (its PAM file is there now: the keyring unlocked by its password)
	if x.Sys.HasSystemd {
		keyringPam(ctx, x, r)
	}
	r.Detail("Flamingo's login screen")
	if err := installTheme(ctx, x, r); err != nil {
		r.Warn(err.Error())
		return nil
	}
	r.Progress(0.75)

	// the folder Flamingo writes your colours and wallpaper to
	if u, err := user.Current(); err == nil {
		if x.Sys.Run(ctx, r, nil, "sudo", "-n", "install", "-d", "-m", "755", "-o", u.Uid, "-g", u.Gid, greeterDir) != nil {
			r.Warn("could not make " + greeterDir + ": the login screen keeps GDM's own look")
		}
	}
	// SDDM's theme (the file Settings › Appearance › Theme › Login Screen writes)
	x.Sys.Run(ctx, r, nil, "sudo", "-n", "install", "-d", "-m", "755", sddmConfDir)
	tee := exec.CommandContext(ctx, "sudo", "-n", "tee", filepath.Join(sddmConfDir, "flamingo-theme.conf"))
	tee.Stdin = strings.NewReader("[Theme]\nCurrent=flamingo\n")
	if err := tee.Run(); err != nil {
		r.Warn("could not choose the theme in " + sddmConfDir)
	}
	// your settings, now (the shell keeps them current: logic/greeter.luau)
	if out, err := exec.CommandContext(ctx, "python3", filepath.Join(x.Src, "tools", "greeter-sync.py")).CombinedOutput(); err != nil {
		x.Log.Printf("greeter-sync: %s", out)
	}
	r.Progress(0.9)

	// SDDM as the display manager, from the next boot
	dm := currentDM()
	if dm != "sddm.service" {
		if dm != "" {
			x.Sys.Run(ctx, r, nil, "sudo", "-n", "systemctl", "disable", dm)
		}
		if x.Sys.Run(ctx, r, nil, "sudo", "-n", "systemctl", "enable", "sddm.service") != nil {
			r.Warn("could not make SDDM the login manager (systemctl enable sddm)")
			return nil
		}
		msg := "SDDM with Flamingo's login screen, from the next boot"
		if dm != "" {
			msg += " (" + strings.TrimSuffix(dm, ".service") + " turned off)"
		}
		r.Ok(msg)
	} else {
		r.Ok("Flamingo's login screen, from the next login")
	}
	r.Progress(1)
	return nil
}

// stepLoginTheme (`flamingo update`, and every install): the installed theme
// copied again when Flamingo's has changed. Nothing when it isn't installed.
func stepLoginTheme(ctx context.Context, x *Install, r Reporter) error {
	if !themeOutdated(x) {
		return nil
	}
	if err := installTheme(ctx, x, r); err != nil {
		return err
	}
	r.Ok("the login screen's theme is up to date")
	return nil
}
