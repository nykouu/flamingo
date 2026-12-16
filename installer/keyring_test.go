package main

import (
	"strings"
	"testing"
)

func TestPamForOo7(t *testing.T) {
	in := `#%PAM-1.0
auth        include     system-login
-auth       optional    pam_gnome_keyring.so
-auth       optional    pam_kwallet5.so
account     include     system-login
password    include     system-login
-password   optional    pam_gnome_keyring.so use_authtok
session     optional    pam_keyinit.so force revoke
session     include     system-login
-session    optional    pam_gnome_keyring.so auto_start
-session    optional    pam_kwallet5.so auto_start
`
	out, changed := pamForOo7(in)
	if !changed {
		t.Fatal("not changed")
	}
	for _, want := range []string{"-auth       optional     pam_oo7.so", "-session    optional     pam_oo7.so auto_start",
		"-password   optional     pam_oo7.so", pamMark + "-session    optional    pam_gnome_keyring.so auto_start"} {
		if !strings.Contains(out, want) {
			t.Errorf("missing %q in\n%s", want, out)
		}
	}
	for _, l := range strings.Split(out, "\n") {
		if strings.Contains(l, "pam_gnome_keyring") && !strings.HasPrefix(l, pamMark) {
			t.Errorf("gnome-keyring still on: %q", l)
		}
	}
	// oo7's auth line after the last auth line, before account
	lines := strings.Split(out, "\n")
	ai, ac := -1, -1
	for i, l := range lines {
		if strings.Contains(l, "pam_oo7.so") && strings.HasPrefix(l, "-auth") {
			ai = i
		}
		if strings.HasPrefix(l, "account") {
			ac = i
		}
	}
	if ai < 0 || ai > ac {
		t.Errorf("auth line at %d, account at %d", ai, ac)
	}
	// a second run changes nothing
	if again, ch := pamForOo7(out); ch || again != out {
		t.Error("not idempotent")
	}
	// a file without those sections is left alone
	if _, ch := pamForOo7("#%PAM-1.0\naccount include system-login\n"); ch {
		t.Error("changed a file with no auth/session/password")
	}
}

func TestKeyringPackagesEveryFamily(t *testing.T) {
	for _, f := range []string{"arch", "fedora", "suse", "debian"} {
		if len((&System{Family: f}).pkgsKeyring()) == 0 {
			t.Errorf("%s: no keyring package", f)
		}
	}
}

func TestSudoersSays(t *testing.T) {
	for in, want := range map[string]string{
		"Defaults env_reset\nDefaults pwfeedback\n":      "on",
		"Defaults env_reset, pwfeedback, insults":        "on",
		"Defaults !pwfeedback":                           "off",
		"# Defaults pwfeedback\nDefaults env_reset":      "",
		"Defaults env_reset\n%wheel ALL=(ALL:ALL) ALL\n": "",
		"Defaults pwfeedback\nDefaults !pwfeedback":      "off",
	} {
		if got := sudoersSays(in); got != want {
			t.Errorf("%q: %q, want %q", in, got, want)
		}
	}
}

// KWallet's lines stay (KDE's programs keep their wallet), and come back in a
// file an earlier installer turned them off in
func TestPamKwalletKept(t *testing.T) {
	in := "auth include system-login\n-auth optional pam_kwallet5.so\nsession include system-login\n-session optional pam_kwallet5.so auto_start\n"
	out, _ := pamForOo7(in)
	if strings.Contains(out, pamMark) || strings.Count(out, "pam_kwallet5.so") != 2 || strings.Count(out, "pam_oo7.so") != 2 {
		t.Errorf("kwallet's lines changed:\n%s", out)
	}
	old := strings.ReplaceAll(out, "-session optional pam_kwallet5", pamMark+"-session optional pam_kwallet5")
	back, ch := pamForOo7(old)
	if !ch || back != out {
		t.Errorf("not put back (%v):\n%s", ch, back)
	}
}
