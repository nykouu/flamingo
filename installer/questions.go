package main

// The questions, one screen each, in the order they are asked.

import (
	"os"
	"os/exec"
	"strings"
)

type Option struct {
	Key, Label, Hint string
}

type Question struct {
	Key   string
	Title string
	Body  string
	Opts  []Option
	Def   int // the option chosen when nothing is changed (and in --defaults)
	Skip  bool
}

var yesNo = []Option{{Key: "yes", Label: "Yes"}, {Key: "no", Label: "No"}}

func yes(def bool) int {
	if def {
		return 0
	}
	return 1
}

// Choices: each question's key → the chosen option's key.
type Choices map[string]string

func (c Choices) Yes(k string) bool { return c[k] == "yes" }

func questions(s *System) []Question {
	pleamarNow := ""
	if out, err := exec.Command("pleamar", "--version").Output(); err == nil {
		pleamarNow = strings.SplitN(strings.TrimSpace(string(out)), "\n", 2)[0]
	}
	pleamarBody := "pleamar runs Flamingo's scenes and pleamar-wm is the window manager. " +
		"pleamar's own installer builds both from source into ~/.local (Rust; a first build takes several minutes)."
	if pleamarNow != "" {
		pleamarBody += "\n\nInstalled now: " + pleamarNow + ". Yes updates it."
	}

	darklyBody := "A Qt style that looks like Adwaita, so Qt and KDE programs fit in. It does not install KDE Plasma."
	switch s.Family {
	case "arch":
		darklyBody += "\n\nFrom the AUR with paru or yay when you have one, else built from source."
	case "fedora":
		darklyBody += "\n\nFrom the deltacopy/darkly COPR."
	case "debian":
		if !s.pkgAvailable("libkf6coreaddons-dev") {
			darklyBody += "\n\n" + s.Distro + " has no KDE Frameworks 6, which Darkly needs: it would be skipped."
		} else {
			darklyBody += "\n\nBuilt from source (several minutes)."
		}
	default:
		darklyBody += "\n\nBuilt from source (several minutes)."
	}

	dm := strings.TrimSuffix(currentDM(), ".service")
	loginBody := "SDDM, with Flamingo's login screen: GNOME's (GDM) look in your style, accent color and wallpaper, which follow your Settings."
	switch dm {
	case "sddm":
		loginBody += "\n\nSDDM is already your login manager: only its theme changes."
	case "":
		loginBody += "\n\nIt becomes the login manager from the next boot."
	default:
		loginBody += "\n\nIt replaces " + dm + " as the login manager from the next boot (" + dm + " stays installed: `sudo systemctl enable --force " + dm + "` brings it back)."
	}
	return []Question{
		{Key: "pleamar", Title: "Build pleamar and pleamar-wm?", Body: pleamarBody, Opts: yesNo, Def: 0},
		{Key: "extras", Title: "Install the optional system services?",
			Body: "power-profiles-daemon, BlueZ and fwupd (without them, Settings hides Power Mode, Bluetooth and Device Security), and your graphics card's video-decoding driver, so video wallpapers play on the card instead of the processor.",
			Opts: yesNo, Def: 0},
		{Key: "icons", Title: "Which icon theme?", Body: "Used by Flamingo, GTK and Qt programs.",
			Opts: []Option{
				{"adwaita", "Adwaita", "GNOME's own"},
				{"adwair", "Adwair (Recommended)", "WhiteSur's look on Adwaita, from github.com/kusaida/Adwair"},
				{"keep", "Keep the current one", ""},
			}, Def: 1},
		{Key: "cursor", Title: "Which cursor theme?", Body: "pleamar-wm draws the pointer from it (from the next login).",
			Opts: []Option{
				{"adwaita", "Adwaita", "GNOME's own"},
				{"bibata", "Bibata Modern Classic (Recommended)", "from github.com/ful1e5/Bibata_Cursor"},
				{"keep", "Keep the current one", ""},
			}, Def: 1},
		{Key: "sddm", Title: "Install SDDM and Flamingo's login screen?", Body: loginBody, Opts: yesNo, Def: yes(dm == "sddm")},
		{Key: "darkly", Title: "Install the Darkly Qt style?", Body: darklyBody, Opts: yesNo, Def: 1},
		{Key: "walls", Title: "Download GNOME's wallpapers?",
			Body: "GNOME's own wallpapers (about 60 MB from gnome-backgrounds), converted to PNG in ~/.local/share/wallpapers/gnome. Settings › Appearance lists them, and Adwaita becomes the wallpaper if yours is not a picture pleamar can draw.",
			Opts: yesNo, Def: 1},
	}
}

func defaultChoices(qs []Question) Choices {
	c := Choices{}
	for _, q := range qs {
		c[q.Key] = q.Opts[q.Def].Key
	}
	return c
}

func isTerminal(f *os.File) bool {
	st, err := f.Stat()
	return err == nil && st.Mode()&os.ModeCharDevice != 0
}
