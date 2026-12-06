// Flamingo Lite: Flamingo's shell (the bar, the dock, Quick Settings, the
// calendar, notifications, the polkit dialog, the search) on another
// desktop's compositor, as a plain pleamar scene (lite.plm). Installed
// beside the whole desktop or on its own; both share the same folder, the
// same Settings and the same settings file. On KDE Plasma it takes the
// place of Plasma's own shell, and Uninstall on the first screen (or
// --uninstall-lite) puts Plasma back as it was.
package main

import (
	"context"
	"encoding/json"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
)

// what Lite can run on, as found on this machine: the name to show and the
// program that says it is installed
var liteHosts = []struct{ name, bin string }{
	{"KDE Plasma (KWin)", "kwin_wayland"},
	{"Hyprland", "Hyprland"},
	{"Sway", "sway"},
	{"niri", "niri"},
	{"river", "river"},
	{"labwc", "labwc"},
	{"Wayfire", "wayfire"},
}

func liteDesktops() []string {
	var out []string
	for _, h := range liteHosts {
		if have(h.bin) {
			out = append(out, h.name)
		}
	}
	return out
}

func hasPlasma() bool { return have("kwin_wayland") && have("plasmashell") }

// Plasma's own parts that Lite replaces: their systemd user units (how
// Plasma 6 starts them) and their autostart files (how it starts them
// without systemd's boot). The KWin window manager, KDE's services and
// every KDE program stay.
var plasmaUnits = []string{"plasma-plasmashell.service", "plasma-polkit-agent.service"}
var plasmaAutostart = []string{"org.kde.plasmashell.desktop", "polkit-kde-authentication-agent-1.desktop"}

const liteMarker = "# written by Flamingo's installer (Flamingo Lite): removed by its Uninstall"
const metaShortcut = "org.flamingo.Lite,/Lite,org.flamingo.Lite,Super"

// what was changed on Plasma, to put back exactly that
type liteState struct {
	Masked []string `json:"masked"`
	Hidden []string `json:"hidden"`
	Meta   *string  `json:"meta"` // kwinrc's Meta before (nil: there was none)
	MetaOn bool     `json:"meta_set"`
}

func (x *Install) liteStatePath() string {
	return filepath.Join(x.XConf, "flamingo", "lite-plasma.json")
}

func (x *Install) liteAutostart() string {
	return filepath.Join(x.XConf, "autostart", "flamingo-lite.desktop")
}

func (x *Install) readLiteState() (liteState, bool) {
	var s liteState
	b, err := os.ReadFile(x.liteStatePath())
	if err != nil || json.Unmarshal(b, &s) != nil {
		return liteState{}, false
	}
	return s, true
}

// liteInstalled: Lite starts with a desktop, or Plasma was changed for it.
func liteInstalled(x *Install) bool {
	if _, err := os.Stat(x.liteAutostart()); err == nil {
		return true
	}
	_, ok := x.readLiteState()
	return ok
}

func kwriteconfig() string {
	for _, c := range []string{"kwriteconfig6", "kwriteconfig5"} {
		if have(c) {
			return c
		}
	}
	return ""
}

func kreadconfig() string {
	for _, c := range []string{"kreadconfig6", "kreadconfig5"} {
		if have(c) {
			return c
		}
	}
	return ""
}

func kwinReconfigure() {
	for _, c := range []string{"qdbus6", "qdbus-qt6", "qdbus"} {
		if have(c) {
			_ = exec.Command(c, "org.kde.KWin", "/KWin", "reconfigure").Run()
			return
		}
	}
}

// stepLite: Lite starts with the desktop (an XDG autostart entry, which
// Plasma and most session managers run; pleamar-wm's own session is left
// out, where Flamingo is the window manager itself).
func stepLite(ctx context.Context, x *Install, r Reporter) error {
	script := filepath.Join(x.Src, "tools", "flamingo-lite.sh")
	if !fileExec(script) {
		_ = os.Chmod(script, 0o755)
	}
	if _, err := os.Stat(filepath.Join(x.Src, "lite.plm")); err != nil {
		r.Warn("this Flamingo has no lite.plm: update it first (flamingo update)")
		return nil
	}
	dir := filepath.Dir(x.liteAutostart())
	if err := os.MkdirAll(dir, 0o755); err != nil {
		r.Warn("could not make " + tilde(dir))
		return nil
	}
	entry := "[Desktop Entry]\n" + liteMarker + "\nType=Application\nName=Flamingo Lite\n" +
		"Comment=Flamingo's shell on this desktop\nExec=sh " + script + "\n" +
		"NotShowIn=pleamar;\nX-KDE-autostart-phase=1\nNoDisplay=true\n"
	if err := os.WriteFile(x.liteAutostart(), []byte(entry), 0o644); err != nil {
		r.Warn("could not write " + tilde(x.liteAutostart()))
		return nil
	}
	r.Ok("Flamingo Lite starts with: " + strings.Join(liteDesktops(), ", "))
	if have("Hyprland") || have("sway") || have("niri") {
		r.Detail("compositors that run no autostart entries need a line of their own: exec-once = sh " + tilde(script))
	}
	if x.C.Yes("plasma") && hasPlasma() {
		litePlasma(ctx, x, r)
	}
	return nil
}

// litePlasma: Plasma's shell and polkit agent off (Lite draws the bar, the
// dock and the notifications, and asks for the password), and Super on its
// own handed to Lite. Idempotent: what was changed is kept in a file the
// first time, and that file is what Uninstall reads.
func litePlasma(ctx context.Context, x *Install, r Reporter) {
	st, had := x.readLiteState()
	if x.Sys.HasSystemd {
		for _, u := range plasmaUnits {
			if in(u, st.Masked...) {
				continue
			}
			// (only one that exists: a mask of a name nobody has is a stray link)
			if exec.Command("systemctl", "--user", "cat", u).Run() != nil {
				continue
			}
			if exec.Command("systemctl", "--user", "mask", u).Run() == nil {
				st.Masked = append(st.Masked, u)
			} else {
				r.Warn("could not turn off " + u)
			}
		}
	}
	auto := filepath.Join(x.XConf, "autostart")
	_ = os.MkdirAll(auto, 0o755)
	for _, f := range plasmaAutostart {
		p := filepath.Join(auto, f)
		if _, err := os.Stat(p); err == nil {
			continue // the user's own (or ours already): left as it is
		}
		if os.WriteFile(p, []byte("[Desktop Entry]\n"+liteMarker+"\nType=Application\nName="+f+"\nHidden=true\n"), 0o644) == nil {
			st.Hidden = append(st.Hidden, f)
		}
	}
	if kw, kr := kwriteconfig(), kreadconfig(); kw != "" && !st.MetaOn {
		if kr != "" {
			out, _ := exec.Command(kr, "--file", "kwinrc", "--group", "ModifierOnlyShortcuts", "--key", "Meta", "--default", "__flamingo_none__").Output()
			v := strings.TrimRight(string(out), "\n")
			if v != "__flamingo_none__" && v != metaShortcut {
				st.Meta = &v
			}
		}
		if exec.Command(kw, "--file", "kwinrc", "--group", "ModifierOnlyShortcuts", "--key", "Meta", metaShortcut).Run() == nil {
			st.MetaOn = true
			kwinReconfigure()
		} else {
			r.Warn("could not give Super to Flamingo Lite (kwinrc)")
		}
	}
	b, _ := json.MarshalIndent(st, "", " ")
	_ = os.MkdirAll(filepath.Dir(x.liteStatePath()), 0o755)
	if err := os.WriteFile(x.liteStatePath(), append(b, '\n'), 0o644); err != nil {
		r.Warn("could not keep what was changed (" + tilde(x.liteStatePath()) + "): Uninstall would not know what to put back")
		return
	}
	if had {
		r.Ok("Plasma's shell stays replaced by Flamingo Lite")
	} else {
		r.Ok("Plasma's panels, desktop, notifications and polkit dialog are Flamingo Lite's from the next login (KWin and KDE's programs stay)")
	}
}

// stepLiteUninstall: Lite no longer starts, and Plasma is as it was: its
// units unmasked, our autostart overrides removed (only ours: the marker),
// Super back to what it did. Flamingo's files and settings stay.
func stepLiteUninstall(ctx context.Context, x *Install, r Reporter) error {
	if !liteInstalled(x) {
		r.Ok("Flamingo Lite is not installed")
		return nil
	}
	script := filepath.Join(x.Dest, "tools", "flamingo-lite.sh")
	if fileExec(script) || have("sh") {
		_ = exec.Command("sh", script, "stop").Run()
	}
	ours := func(p string) bool {
		b, err := os.ReadFile(p)
		return err == nil && strings.Contains(string(b), liteMarker)
	}
	if ours(x.liteAutostart()) {
		_ = os.Remove(x.liteAutostart())
	}
	st, ok := x.readLiteState()
	if ok {
		for _, u := range st.Masked {
			if exec.Command("systemctl", "--user", "unmask", u).Run() != nil {
				r.Warn("could not turn " + u + " back on: systemctl --user unmask " + u)
			}
		}
		for _, f := range st.Hidden {
			p := filepath.Join(x.XConf, "autostart", f)
			if ours(p) {
				_ = os.Remove(p)
			}
		}
		if kw := kwriteconfig(); kw != "" && st.MetaOn {
			args := []string{"--file", "kwinrc", "--group", "ModifierOnlyShortcuts", "--key", "Meta"}
			if st.Meta != nil {
				args = append(args, *st.Meta)
			} else {
				args = append(args, "--delete")
			}
			if exec.Command(kw, args...).Run() != nil {
				r.Warn("could not give Super back to Plasma (kwinrc [ModifierOnlyShortcuts] Meta)")
			}
			kwinReconfigure()
		}
		_ = os.Remove(x.liteStatePath())
		// in a Plasma session now: its shell back at once
		if os.Getenv("XDG_CURRENT_DESKTOP") == "KDE" && x.Sys.HasSystemd {
			_ = exec.Command("systemctl", "--user", "daemon-reload").Run()
			for _, u := range st.Masked {
				_ = exec.Command("systemctl", "--user", "start", u).Run()
			}
		}
		r.Ok("Plasma's shell, polkit agent and Super key are back")
	}
	r.Ok(fmt.Sprintf("Flamingo Lite no longer starts (Flamingo itself stays in %s)", tilde(x.Dest)))
	return nil
}
