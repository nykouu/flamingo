package main

// sudo's password feedback (2026-12-15): an asterisk for each key typed at
// sudo's password prompt, in the installer and every terminal, instead of
// nothing at all. A drop-in of its own (/etc/sudoers.d/flamingo-pwfeedback),
// checked by visudo before it is put in place, so a mistake can never break
// sudo; removing the file undoes it. Idempotent: left alone when sudo's
// settings already say pwfeedback, or say !pwfeedback (the user's choice).

import (
	"context"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
)

const pwfeedbackFile = "/etc/sudoers.d/flamingo-pwfeedback"
const pwfeedbackText = "# Flamingo: an asterisk for each key typed at sudo's password prompt.\n# Delete this file to undo.\nDefaults pwfeedback\n"

// sudoersSays: whether the sudoers text sets pwfeedback ("on"), turns it off
// ("off"), or says nothing of it ("")
func sudoersSays(text string) string {
	says := ""
	for _, l := range strings.Split(text, "\n") {
		t := strings.TrimSpace(l)
		if !strings.HasPrefix(t, "Defaults") {
			continue
		}
		for _, f := range strings.FieldsFunc(t[len("Defaults"):], func(r rune) bool { return r == ',' || r == ' ' || r == '\t' }) {
			switch f {
			case "pwfeedback":
				says = "on"
			case "!pwfeedback":
				says = "off"
			}
		}
	}
	return says
}

func stepPwfeedback(ctx context.Context, x *Install, r Reporter) error {
	if !have("sudo") {
		return nil
	}
	if _, err := os.Stat(pwfeedbackFile); err == nil {
		r.Ok("sudo shows asterisks already")
		return nil
	}
	// (the folder is root's to read on Arch, so the line above cannot tell there)
	if exec.Command("sudo", "-n", "true").Run() != nil {
		r.Detail("sudo's password feedback: left as it is (not authorized now)")
		return nil
	}
	if exec.Command("sudo", "-n", "test", "-e", pwfeedbackFile).Run() == nil {
		r.Ok("sudo shows asterisks already")
		return nil
	}
	// what sudo already says (`sudo -n -l` lists its Defaults without asking;
	// the files themselves are readable by root only)
	out, _ := exec.Command("sudo", "-n", "-l").CombinedOutput()
	if s := sudoersSays(strings.ReplaceAll(string(out), "\n    ", "\nDefaults ")); s != "" {
		r.Ok("sudo's password feedback left as it is (" + s + ")")
		return nil
	}
	if !have("visudo") && exec.Command("sudo", "-n", "test", "-x", "/usr/sbin/visudo").Run() != nil {
		r.Warn("no visudo to check sudo's settings: password feedback left off")
		return nil
	}
	os.MkdirAll(x.Work, 0o755)
	tmp := filepath.Join(x.Work, "flamingo-pwfeedback")
	if err := os.WriteFile(tmp, []byte(pwfeedbackText), 0o644); err != nil {
		return err
	}
	defer os.Remove(tmp)
	if x.Sys.Run(ctx, r, nil, "sudo", "-n", "visudo", "-cqf", tmp) != nil {
		r.Warn("visudo refused the drop-in: password feedback left off")
		return nil
	}
	if x.Sys.Run(ctx, r, nil, "sudo", "-n", "install", "-m", "0440", "-o", "root", "-g", "root", tmp, pwfeedbackFile) != nil {
		r.Warn("could not write " + pwfeedbackFile)
		return nil
	}
	r.Ok("sudo shows an asterisk for each key of a password")
	return nil
}
