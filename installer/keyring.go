package main

// The keyring (2026-12-15): oo7, the Secret Service that replaces
// gnome-keyring (GNOME's own plan, Fedora's default from 45), as the
// desktop's keyring in every edition. oo7-daemon owns org.freedesktop.secrets;
// gnome-keyring's and KWallet's stay installed but no longer answer for it;
// its PAM module unlocks the login keyring with the login's password.
// Idempotent: run again by every `flamingo update`.

import (
	"context"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
)

// oo7's daemon, by family: what the distribution calls it (Debian / Ubuntu
// and openSUSE may not have it yet: skipped with a warning, the keyring left
// as it is)
func (s *System) pkgsKeyring() []string {
	switch s.Family {
	case "arch":
		return []string{"oo7"}
	case "fedora":
		return []string{"oo7-daemon"}
	case "suse":
		return []string{"oo7"}
	case "debian":
		return []string{"oo7-daemon"}
	}
	return nil
}

// the daemon's user unit, as upstream and the distributions name it
var oo7Units = []string{"oo7-daemon.service", "oo7-server.service"}

// where distributions put PAM modules
var pamDirs = []string{"/usr/lib64/security", "/usr/lib/security", "/lib/security",
	"/usr/lib/x86_64-linux-gnu/security", "/lib/x86_64-linux-gnu/security",
	"/usr/lib/aarch64-linux-gnu/security", "/lib/aarch64-linux-gnu/security"}

// the login screens' PAM files that unlock a keyring with the password typed
// (autologin ones have no password to give it)
var pamFiles = []string{"sddm", "gdm-password", "lightdm", "greetd", "login"}

const pamMark = "# flamingo (oo7 is the keyring): "

// pamForOo7 returns a PAM file with oo7's lines (after the last auth,
// session and password line) and gnome-keyring's and KWallet's turned into
// comments (their session line starts their daemon, which would take the
// Secret Service's name first). Each line is "-type optional": a module that
// is missing or fails never stops a login. Unchanged when oo7 is there.
func pamForOo7(text string) (string, bool) {
	if strings.Contains(text, "pam_oo7.so") {
		return text, false
	}
	lines := strings.Split(strings.TrimRight(text, "\n"), "\n")
	kind := func(l string) string {
		f := strings.Fields(l)
		if len(f) == 0 || strings.HasPrefix(f[0], "#") {
			return ""
		}
		return strings.TrimPrefix(f[0], "-")
	}
	last := map[string]int{}
	for i, l := range lines {
		t := strings.TrimSpace(l)
		if !strings.HasPrefix(t, "#") && (strings.Contains(t, "pam_gnome_keyring.so") ||
			strings.Contains(t, "pam_kwallet5.so") || strings.Contains(t, "pam_kwallet.so")) {
			lines[i] = pamMark + l
			continue
		}
		if k := kind(l); k == "auth" || k == "session" || k == "password" {
			last[k] = i
		}
	}
	add := map[int]string{}
	if i, ok := last["auth"]; ok {
		add[i] = "-auth       optional     pam_oo7.so"
	}
	if i, ok := last["session"]; ok {
		add[i] = "-session    optional     pam_oo7.so auto_start"
	}
	if i, ok := last["password"]; ok {
		add[i] = "-password   optional     pam_oo7.so"
	}
	if len(add) == 0 {
		return text, false
	}
	var out []string
	for i, l := range lines {
		out = append(out, l)
		if a, ok := add[i]; ok {
			out = append(out, a)
		}
	}
	return strings.Join(out, "\n") + "\n", true
}

func userUnitExists(u string) bool {
	return exec.Command("systemctl", "--user", "cat", u).Run() == nil
}

func stepKeyring(ctx context.Context, x *Install, r Reporter) error {
	if !x.Sys.HasSystemd {
		r.Warn("no systemd: the keyring stays as it is")
		return nil
	}
	r.Detail("oo7")
	x.Sys.Install(ctx, r, x.Sys.pkgsKeyring())
	_ = exec.Command("systemctl", "--user", "daemon-reload").Run()
	unit := ""
	for _, u := range oo7Units {
		if userUnitExists(u) {
			unit = u
			break
		}
	}
	if unit == "" {
		r.Warn(x.Sys.Distro + " has no oo7 daemon yet: the keyring stays as it is")
		return nil
	}

	// its PAM module, in the login screens' PAM files (a copy of each is
	// kept beside it, .flamingo-bak, the first time)
	pam := ""
	for _, d := range pamDirs {
		if _, err := os.Stat(filepath.Join(d, "pam_oo7.so")); err == nil {
			pam = d
			break
		}
	}
	if pam == "" {
		r.Warn("oo7's PAM module is not installed: the keyring will ask for its password once after each login")
	} else {
		for _, name := range pamFiles {
			f := filepath.Join("/etc/pam.d", name)
			b, err := os.ReadFile(f)
			if err != nil {
				continue
			}
			text, changed := pamForOo7(string(b))
			if !changed {
				continue
			}
			tmp := filepath.Join(x.Work, "pam-"+name)
			os.MkdirAll(x.Work, 0o755)
			if os.WriteFile(tmp, []byte(text), 0o644) != nil {
				continue
			}
			x.Sys.Run(ctx, r, nil, "sudo", "-n", "cp", "-n", f, f+".flamingo-bak")
			if x.Sys.Run(ctx, r, nil, "sudo", "-n", "install", "-m", "644", tmp, f) != nil {
				r.Warn("could not add oo7 to " + f)
			}
			os.Remove(tmp)
		}
	}

	// gnome-keyring's own units no longer start (masked: `systemctl --user
	// unmask` brings them back), KWallet no longer answers as the Secret
	// Service, and oo7 starts with the session
	for _, u := range []string{"gnome-keyring-daemon.service", "gnome-keyring-daemon.socket"} {
		if userUnitExists(u) {
			_ = exec.Command("systemctl", "--user", "mask", u).Run()
		}
	}
	if IniSet(filepath.Join(x.XConf, "kwalletrc"), "org.freedesktop.secrets", "apiEnabled", "false") != nil {
		r.Warn("could not turn off KWallet's Secret Service (kwalletrc)")
	}
	if exec.Command("systemctl", "--user", "enable", unit).Run() != nil {
		r.Warn("could not enable " + unit)
		return nil
	}
	// (now, where nothing else holds the name: from the next login otherwise)
	_ = exec.Command("systemctl", "--user", "start", unit).Run()
	r.Ok("oo7 is the keyring (from the next login)")
	return nil
}
