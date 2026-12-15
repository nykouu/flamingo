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
	// several options can be chosen (a check box each): the answer is their
	// keys with commas between, and DefSet the ones chosen to begin with
	Multi  bool
	DefSet []int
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

// Has: v is one of the options chosen for a question that takes several.
func (c Choices) Has(k, v string) bool {
	for _, e := range strings.Split(c[k], ",") {
		if e == v {
			return true
		}
	}
	return false
}

func questions(s *System) []Question {
	pleamarNow := ""
	if out, err := exec.Command("pleamar", "--version").Output(); err == nil {
		pleamarNow = strings.SplitN(strings.TrimSpace(string(out)), "\n", 2)[0]
	}
	pleamarBody := "pleamar runs Flamingo's scenes; pleamar-wm, Flamingo Desktop's window manager, is built with it only when Flamingo Desktop is chosen. " +
		"pleamar's own installer builds them from source into ~/.local (Rust; a first build takes several minutes)."
	if pleamarNow != "" {
		pleamarBody += "\n\nInstalled now: " + pleamarNow + ". Yes updates it."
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
	// which Flamingo, asked first: any of the three, together or alone (one
	// folder, one Settings)
	here := "KDE Plasma is installed"
	if !hasPlasma() {
		here = "KDE Plasma is not installed (Flamingo Plasma installs it)"
	}
	if hosts := liteDesktops(); len(hosts) > 0 {
		here += "; for Flamingo Lite there is " + strings.Join(hosts, ", ")
	} else {
		here += "; no desktop Flamingo Lite knows was found"
	}
	editionsBody := "Flamingo Plasma (recommended) is KDE Plasma's session with Flamingo in the place of Plasma's own shell: the bar, the dock, Quick Settings, notifications and the password dialog are Flamingo's, " +
		"and KWin gets Flamingo's overview, window animations, dynamic workspaces and tiling as its own effects. KDE Plasma is installed with it where it is missing. Plasma's shell is turned off for your user; " +
		"Uninstall on this installer's first screen puts it back.\n\n" +
		"Flamingo Desktop is the whole desktop: pleamar-wm with Flamingo as its window manager and shell, chosen on the login screen.\n\n" +
		"Flamingo Lite is the shell alone (bar or taskbar, dock, Quick Settings, calendar, notifications, password dialog, search, app grid) on another desktop " +
		"such as Hyprland, Sway or niri, whose windows and workspaces stay its own.\n\n" +
		"All three share the same files and the same Settings; pleamar-wm is built only for Flamingo Desktop. On this computer: " + here + "."
	editions := Question{Key: "editions", Title: "Which Flamingo?", Body: editionsBody, Multi: true, DefSet: []int{0},
		Opts: []Option{
			{"plasma", "Flamingo Plasma (Recommended)", "on KDE Plasma, with KWin"},
			{"desktop", "Flamingo Desktop", "the whole desktop, on pleamar-wm"},
			{"lite", "Flamingo Lite", "the shell alone, on another desktop"},
		}}
	// Flamingo's own apps, both to begin with (apps.go): the package for
	// this system from their GitHub release, else their Flatpak
	apps := Question{Key: "apps", Title: "Install Flamingo's apps?",
		Body: "Flamingo Files, the file manager, and Flamingo Store, the app store, made to match Flamingo. Each is installed from its latest release: the package for this system where there is one, otherwise its Flatpak. " +
			"Each one installed becomes the default: Flamingo Files for folders, ZIP files and other apps' file dialogs, Flamingo Store for app links and Flatpak files.",
		Multi: true, DefSet: []int{0, 1},
		Opts: []Option{
			{"files", "Flamingo Files", "the file manager"},
			{"store", "Flamingo Store", "the app store"},
		}}
	return []Question{
		editions,
		apps,
		{Key: "pleamar", Title: "Build pleamar?", Body: pleamarBody, Opts: yesNo, Def: 0},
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
		{Key: "walls", Title: "Download GNOME's wallpapers?",
			Body: "GNOME's own wallpapers (about 60 MB from gnome-backgrounds), converted to PNG in ~/.local/share/wallpapers/gnome. Settings › Appearance lists them, and Adwaita becomes the wallpaper if yours is not a picture pleamar can draw.",
			Opts: yesNo, Def: 1},
	}
}

func defaultChoices(qs []Question) Choices {
	c := Choices{}
	for _, q := range qs {
		if q.Multi {
			var keys []string
			for _, i := range q.DefSet {
				keys = append(keys, q.Opts[i].Key)
			}
			c[q.Key] = strings.Join(keys, ",")
			continue
		}
		c[q.Key] = q.Opts[q.Def].Key
	}
	return c
}

func isTerminal(f *os.File) bool {
	st, err := f.Stat()
	return err == nil && st.Mode()&os.ModeCharDevice != 0
}
