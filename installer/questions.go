package main

// The questions, one screen each, in the order they are asked.

import (
	"fmt"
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

	darklyBody := "A Qt style that looks like Adwaita, so Qt and KDE programs fit in. It also makes Qt programs take KDE's colours (plasma-integration)."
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

	matugenBody := "Settings › Appearance › Adaptive makes Flamingo's colours from your wallpaper, with matugen."
	if s.Family == "arch" {
		matugenBody += "\n\nFrom Arch's repositories."
	} else if s.Arch == "x86_64" {
		matugenBody += "\n\nmatugen's own release, into ~/.local/bin (about 4 MB)."
	} else {
		matugenBody += "\n\nBuilt with cargo (a few minutes)."
	}

	shell := "your login shell"
	if u, err := exec.Command("sh", "-c", `getent passwd "$(id -un)" | cut -d: -f7`).Output(); err == nil && len(u) > 1 {
		shell = strings.TrimSpace(string(u))
	}

	return []Question{
		{Key: "pleamar", Title: "Build pleamar and pleamar-wm?", Body: pleamarBody, Opts: yesNo, Def: 0},
		{Key: "session", Title: "Add pleamar-wm to the login screen?",
			Body: "Your login screen (GDM, SDDM, …) gets a «pleamar-wm» session to choose. Needs your password (sudo).",
			Opts: yesNo, Def: 0},
		{Key: "extras", Title: "Install the optional system services?",
			Body: "power-profiles-daemon, BlueZ and fwupd. Without them, Settings hides Power Mode, Bluetooth and Device Security.",
			Opts: yesNo, Def: 0},
		{Key: "shells", Title: "Let pkexec work inside pleamar-wm?",
			Body: fmt.Sprintf("pleamar-wm starts %s through a small wrapper, and pkexec refuses shells that /etc/shells does not list. This adds the wrapper to /etc/shells (sudo).", shell),
			Opts: yesNo, Def: 0},
		{Key: "hotkeys", Title: "Install the laptop brightness-keys rule?",
			Body: "A udev rule that lets Flamingo hear the brightness keys pleamar-wm does not open (the ACPI «Video Bus» and vendor hotkeys). No keyboard is included: nothing typed can be read through it. Harmless on desktops (sudo).",
			Opts: yesNo, Def: 0},
		{Key: "icons", Title: "Which icon theme?", Body: "Used by Flamingo, GTK and Qt programs.",
			Opts: []Option{
				{"adwaita", "Adwaita", "GNOME's own"},
				{"adwair", "Adwair", "WhiteSur's look on Adwaita, from github.com/kusaida/Adwair"},
				{"keep", "Keep the current one", ""},
			}, Def: 0},
		{Key: "cursor", Title: "Which cursor theme?", Body: "pleamar-wm draws the pointer from it (from the next login).",
			Opts: []Option{
				{"adwaita", "Adwaita", "GNOME's own"},
				{"bibata", "Bibata Modern Classic", "black, from github.com/ful1e5/Bibata_Cursor"},
				{"bibata-ice", "Bibata Modern Ice", "white, from github.com/ful1e5/Bibata_Cursor"},
				{"keep", "Keep the current one", ""},
			}, Def: 0},
		{Key: "darkly", Title: "Install the Darkly Qt style?", Body: darklyBody, Opts: yesNo, Def: 1},
		{Key: "matugen", Title: "Install matugen for the Adaptive style?", Body: matugenBody, Opts: yesNo, Def: 1},
		{Key: "walls", Title: "Download GNOME's wallpapers?",
			Body: "GNOME's own wallpapers (about 60 MB from gnome-backgrounds), converted to PNG in ~/.local/share/wallpapers/gnome. Settings › Appearance lists them, and Adwaita becomes the wallpaper if yours is not a picture pleamar can draw.",
			Opts: yesNo, Def: 1},
		{Key: "command", Title: "Add the «flamingo» command?",
			Body: "flamingo update gets the latest Flamingo and pleamar and installs what the new version needs; flamingo settings opens Settings. Goes in ~/.local/bin.",
			Opts: yesNo, Def: 0},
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
