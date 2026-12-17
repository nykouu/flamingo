// Flamingo Plasma and Flamingo Lite: Flamingo's shell on another desktop's
// compositor, as a plain pleamar scene (lite.plm), installed beside the
// whole desktop or on their own. All three share one folder, one Settings
// and one settings file.
//
// Flamingo Plasma is KDE Plasma's session with Flamingo in the place of
// Plasma's own shell: KWin stays the window manager and gets Flamingo's
// overview, window animations and window management as KWin's own effects
// and script (kwin/, linked into ~/.local/share/kwin), plasmashell and its
// polkit agent are turned off for the user, and Super is the shell's.
// What was changed is kept in a file, and Uninstall (the first screen, or
// --uninstall-plasma) puts back exactly that.
//
// Flamingo Lite is the shell alone on any other desktop (Hyprland, Sway,
// niri…): an autostart entry, nothing of the desktop's changed.
package main

import (
	"context"
	"encoding/json"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
)

// what Lite runs on, as found on this machine: the name to show and the
// program that says it is installed (KDE Plasma is Flamingo Plasma's)
var liteHosts = []struct{ name, bin string }{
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

// hasPlasma: KWin and Plasma's own session are installed.
func hasPlasma() bool { return have("kwin_wayland") && have("startplasma-wayland") }

// Plasma's own parts that Flamingo Plasma replaces: their systemd user units
// (how Plasma 6 starts them) and their autostart files (how it starts them
// without systemd's boot). The KWin window manager, KDE's services and
// every KDE program stay.
// (and KScreen's OSD, the display switcher on Super+P and the hot-plug
// popup: Flamingo has its own)
var plasmaUnits = []string{"plasma-plasmashell.service", "plasma-polkit-agent.service", "plasma-kscreen-osd.service"}
var plasmaAutostart = []string{"org.kde.plasmashell.desktop", "polkit-kde-authentication-agent-1.desktop"}

// Flamingo's KWin packages (kwin/ in Flamingo's folder), linked where KWin
// looks for the user's own, so an update of Flamingo is an update of them
var kwinPackages = []string{"effects/flamingo-overview", "effects/flamingo-windows", "scripts/flamingo-wm", "tabbox/flamingo-switcher"}

const editionMarker = "# written by Flamingo's installer: removed by its Uninstall"
const metaShortcut = "org.flamingo.Lite,/Lite,org.flamingo.Lite,Super"
const kNone = "__flamingo_none__"

// kwinrc's keys Flamingo Plasma sets: Super on its own to the shell;
// Flamingo's overview, window animations and script on, KWin's own
// open/close and minimize animations off (one at a time); the hot corner
// Flamingo's overview's, not KWin's (9: no edge)
var kwinKeys = [][3]string{
	{"ModifierOnlyShortcuts", "Meta", metaShortcut},
	{"Plugins", "flamingo-overviewEnabled", "true"},
	{"Plugins", "flamingo-windowsEnabled", "true"},
	{"Plugins", "flamingo-wmEnabled", "true"},
	{"Plugins", "scaleEnabled", "false"},
	{"Plugins", "squashEnabled", "false"},
	{"Plugins", "magiclampEnabled", "false"},
	// (maximize and restore are flamingo-windows' too)
	{"Plugins", "maximizeEnabled", "false"},
	// (no glow where the pointer meets a screen edge: the hot corner and
	// hot edge are KWin's screen edges, and GNOME shows nothing there)
	{"Plugins", "screenedgeEnabled", "false"},
	// (nor the pointer growing when it is shaken: KWin's Shake Cursor)
	{"Plugins", "shakecursorEnabled", "false"},
	{"Effect-overview", "BorderActivate", "9"},
	// Alt+Tab: GNOME's app switcher (kwin/tabbox/flamingo-switcher), one
	// window per program, no window brought forward while choosing
	{"TabBox", "LayoutName", "flamingo-switcher"},
	{"TabBox", "ApplicationsMode", "1"},
	{"TabBox", "HighlightWindows", "false"},
	// (workspaceAnimation.js WORKSPACE_SPACING, 100 px)
	// KWin's slide effect off: Flamingo's overview effect slides the
	// workspaces itself, with the shell's wallpaper and desktop icons in them
	// (kwin/effects/flamingo-overview Core.qml); its gap kept for when it is
	// turned back on by hand
	{"Plugins", "slideEnabled", "false"},
	{"Effect-slide", "HorizontalGap", "100"},
}

// The title bars (tools/plasma-deco.py: GNOME's, as KWin's Aurorae theme):
// set once, and from then on the shell's (it writes the theme's other copy
// and switches to it, and the button sides, as Flamingo's settings change),
// so an update does not set them back. BorderSize None: no side borders,
// KWin's invisible resize edges (mutter's). The title's font, Adwaita Sans
// Bold 11 (libadwaita's .title), is KDE's title-bar font (kdeglobals [WM]).
var kwinKeysOnce = [][4]string{
	{"kwinrc", "org.kde.kdecoration2", "library", "org.kde.kwin.aurorae.v2"},
	{"kwinrc", "org.kde.kdecoration2", "theme", "__aurorae__svg__Flamingo-A"},
	{"kwinrc", "org.kde.kdecoration2", "BorderSize", "None"},
	{"kwinrc", "org.kde.kdecoration2", "BorderSizeAuto", "false"},
	{"kwinrc", "org.kde.kdecoration2", "ButtonsOnLeft", ""},
	{"kwinrc", "org.kde.kdecoration2", "ButtonsOnRight", "IAX"},
	// no edge barrier (System Settings › Screen Edges: 0 px): the pointer goes
	// from one monitor to the next without being held at the edge
	{"kwinrc", "EdgeBarrier", "EdgeBarrier", "0"},
	{"kdeglobals", "WM", "activeFont", "Adwaita Sans,11,-1,5,700,0,0,0,0,0,0,0,0,0,0,1"},
	// KDE's own fonts GNOME's (Adwaita Sans 11, Adwaita Mono 11 for fixed
	// width; small text 9: GNOME's text-scaling of .caption), so Plasma's
	// programs and dialogs read as the shell does
	{"kdeglobals", "General", "font", "Adwaita Sans,11,-1,5,400,0,0,0,0,0,0,0,0,0,0,1"},
	{"kdeglobals", "General", "menuFont", "Adwaita Sans,11,-1,5,400,0,0,0,0,0,0,0,0,0,0,1"},
	{"kdeglobals", "General", "toolBarFont", "Adwaita Sans,11,-1,5,400,0,0,0,0,0,0,0,0,0,0,1"},
	{"kdeglobals", "General", "smallestReadableFont", "Adwaita Sans,9,-1,5,400,0,0,0,0,0,0,0,0,0,0,1"},
	{"kdeglobals", "General", "fixed", "Adwaita Mono,11,-1,5,400,0,0,0,0,0,0,0,0,0,0,1"},
	// KDE's GNOME/GTK Settings Synchronization Service (kded's gtkconfig) off:
	// it writes Plasma's fonts, pointer, colours and buttons over GNOME's
	// keys and ~/.config/gtk-*, which are Flamingo's settings
	{"kded6rc", "Module-gtkconfig", "autoload", "false"},
	// no Plasma splash screen at login: GNOME has none (the shell comes
	// straight up; ksplashrc Engine none)
	{"ksplashrc", "KSplash", "Engine", "none"},
	{"ksplashrc", "KSplash", "Theme", "None"},
	// no busy cursor while a program starts (System Settings › Launch
	// Feedback › Cursor: None): GNOME shows none
	{"klaunchrc", "FeedbackStyle", "BusyCursor", "false"},
	{"klaunchrc", "BusyCursorSettings", "Bouncing", "false"},
}

// Night Light on Plasma is KWin's, with the times and temperatures System
// Settings has for it (logic/litewin.luau). Until 0.1.2 Flamingo ran it
// itself: it set [NightColor] to a constant temperature and wrote that as its
// own schedule went. What it replaced is put back, once; whether it is on
// stays as it is now.
func giveNightLightBack(st *plasmaState) {
	mode, _ := kread("NightColor", "Mode")
	temp, _ := kread("NightColor", "NightTemperature")
	var keep []kwinKey
	for _, e := range st.Keys {
		if e.file() != "kwinrc" || e.Group != "NightColor" {
			keep = append(keep, e)
			continue
		}
		// (one changed since in System Settings is the user's: left)
		ours := e.Key == "Mode" && mode == "Constant" || e.Key == "NightTemperature" && (mode == "Constant" || temp == "2700")
		if !ours {
			continue
		}
		if e.Had {
			kwrite(e.Group, e.Key, e.Old)
		} else {
			kdelete(e.Group, e.Key)
		}
	}
	st.Keys = keep
}

// a key of kwinrc as it was before Flamingo Plasma wrote it
type kwinKey struct {
	File  string `json:"file,omitempty"` // (kwinrc when empty)
	Group string `json:"group"`
	Key   string `json:"key"`
	Had   bool   `json:"had"`
	Old   string `json:"old"`
}

// what was changed on Plasma, to put back exactly that
type plasmaState struct {
	Masked []string  `json:"masked"`
	Hidden []string  `json:"hidden"`
	Keys   []kwinKey `json:"keys"`
	Links  []string  `json:"links"`
	// the KWin effects built for it (kwinfx.go): id → the KWin version
	Fx map[string]string `json:"fx,omitempty"`
}

func (x *Install) writePlasmaState(st plasmaState) error {
	b, _ := json.MarshalIndent(st, "", " ")
	_ = os.MkdirAll(filepath.Dir(x.plasmaStatePath()), 0o755)
	return os.WriteFile(x.plasmaStatePath(), append(b, '\n'), 0o644)
}

func (x *Install) plasmaStatePath() string {
	return filepath.Join(x.XConf, "flamingo", "plasma.json")
}

func (x *Install) liteAutostart() string {
	return filepath.Join(x.XConf, "autostart", "flamingo-lite.desktop")
}

func (x *Install) plasmaAutostartPath() string {
	return filepath.Join(x.XConf, "autostart", "flamingo-plasma.desktop")
}

func (x *Install) readPlasmaState() (plasmaState, bool) {
	var s plasmaState
	b, err := os.ReadFile(x.plasmaStatePath())
	if err != nil || json.Unmarshal(b, &s) != nil {
		return plasmaState{}, false
	}
	return s, true
}

func exists(p string) bool { _, err := os.Lstat(p); return err == nil }

// liteInstalled: Flamingo Lite starts with a desktop.
func liteInstalled(x *Install) bool { return exists(x.liteAutostart()) }

// plasmaInstalled: Flamingo Plasma starts with Plasma, or Plasma was changed for it.
func plasmaInstalled(x *Install) bool {
	_, ok := x.readPlasmaState()
	return ok || exists(x.plasmaAutostartPath())
}

// wants: an edition is to be installed (the answers), or is, on an update.
func (x *Install) wants(edition string) bool {
	if x.Mode == "update" {
		switch edition {
		case "desktop":
			// (Flamingo Desktop is where pleamar-wm is: Plasma and Lite
			// alone go without it)
			return have("pleamar-wm") || fileExec(filepath.Join(x.Bin, "pleamar-wm"))
		case "plasma":
			return plasmaInstalled(x)
		case "lite":
			return liteInstalled(x)
		}
		return true
	}
	return x.C.Has("editions", edition)
}

func ktool(names ...string) string {
	for _, c := range names {
		if have(c) {
			return c
		}
	}
	return ""
}

func kread(group, key string) (string, bool) { return kreadIn("kwinrc", group, key) }

func kreadIn(file, group, key string) (string, bool) {
	t := ktool("kreadconfig6", "kreadconfig5")
	if t == "" {
		return "", false
	}
	out, err := exec.Command(t, "--file", file, "--group", group, "--key", key, "--default", kNone).Output()
	v := strings.TrimRight(string(out), "\n")
	if err != nil || v == kNone {
		return "", false
	}
	return v, true
}

func kwrite(group, key, value string) bool { return kwriteIn("kwinrc", group, key, value) }

func kwriteIn(file, group, key, value string) bool {
	t := ktool("kwriteconfig6", "kwriteconfig5")
	return t != "" && exec.Command(t, "--file", file, "--group", group, "--key", key, value).Run() == nil
}

func kdelete(group, key string) bool { return kdeleteIn("kwinrc", group, key) }

func kdeleteIn(file, group, key string) bool {
	t := ktool("kwriteconfig6", "kwriteconfig5")
	return t != "" && exec.Command(t, "--file", file, "--group", group, "--key", key, "--delete").Run() == nil
}

// (a recorded key's file: kwinrc unless it says)
func (e kwinKey) file() string {
	if e.File == "" {
		return "kwinrc"
	}
	return e.File
}

// kdedModule: one of KDE's background services loaded or unloaded now (its
// autoload key in kded6rc is for the next login)
func kdedModule(name string, on bool) {
	m := "unloadModule"
	if on {
		m = "loadModule"
	}
	_ = exec.Command("gdbus", "call", "--session", "--timeout", "5", "--dest", "org.kde.kded6",
		"--object-path", "/kded", "--method", "org.kde.kded6."+m, name).Run()
}

func kwinReconfigure() {
	if c := ktool("qdbus6", "qdbus-qt6", "qdbus"); c != "" {
		_ = exec.Command(c, "org.kde.KWin", "/KWin", "reconfigure").Run()
	}
}

// Super on its own and the keyboard's own keys (volume, brightness, media):
// Flamingo Plasma's bridge (tools/lite-windows.py take_keys) gives them to
// its own actions in KWin's global shortcuts (FlamingoLiteSuper,
// FlamingoKey_*), taken from Plasma's (its launcher, plasma-pa, the media
// controls, powerdevil), which it lists in ~/.config/flamingo/plasma-keys.json.
// Undone here: Flamingo's actions let go of (an action of no running script
// still holds its keys), then each listed action's defaults back. KWin's
// global shortcuts live in KWin while it runs; without it, kglobalshortcutsrc
// is written instead (the launcher's Super, as before the list was kept).
var launcherAction = []string{"plasmashell", "activate application launcher", "plasmashell", "Activate Application Launcher"}

var flamingoKeyActions = []string{"FlamingoLiteSuper", "FlamingoKey_vol_up", "FlamingoKey_vol_down", "FlamingoKey_vol_mute",
	"FlamingoKey_mic_mute", "FlamingoKey_bri_up", "FlamingoKey_bri_down", "FlamingoKey_play_pause",
	"FlamingoKey_media_next", "FlamingoKey_media_prev", "FlamingoKey_screenshot_ui", "FlamingoKey_screenshot_full",
	"FlamingoKey_screenshot_window", "FlamingoKey_power_key"}

// a GVariant string array, for gdbus
func gvStrings(l []string) string {
	q := make([]string, len(l))
	for i, v := range l {
		q[i] = "'" + strings.ReplaceAll(v, "'", "\\'") + "'"
	}
	return "[" + strings.Join(q, ",") + "]"
}

func (x *Install) restorePlasmaKeys() bool {
	listPath := filepath.Join(x.XConf, "flamingo", "plasma-keys.json")
	var taken [][]string
	if b, err := os.ReadFile(listPath); err == nil {
		_ = json.Unmarshal(b, &taken)
	}
	if !in4(taken, launcherAction) {
		taken = append(taken, launcherAction)
	}
	accel := func(method string, args ...string) (string, error) {
		a := append([]string{"call", "--session", "--timeout", "5", "--dest", "org.kde.kglobalaccel",
			"--object-path", "/kglobalaccel", "--method", "org.kde.KGlobalAccel." + method}, args...)
		out, err := exec.Command("gdbus", a...).Output()
		return string(out), err
	}
	if have("gdbus") {
		if _, err := accel("unregister", "kwin", "FlamingoLiteSuper"); err == nil {
			for _, n := range flamingoKeyActions[1:] {
				_, _ = accel("unregister", "kwin", n)
			}
			ok := true
			for _, id := range taken {
				// "([268435456, 150994992],)": its default keys
				def, err := accel("defaultShortcut", gvStrings(id))
				keys := strings.TrimSuffix(strings.TrimPrefix(strings.TrimSpace(def), "("), ",)")
				if err != nil || !strings.HasPrefix(keys, "[") {
					ok = false
					continue
				}
				if _, err := accel("setForeignShortcut", gvStrings(id), keys); err != nil {
					ok = false
				}
			}
			if ok {
				_ = os.Remove(listPath)
				// (the keys added to Flamingo's actions once: tools/lite-windows.py MORE_KEYS)
				_ = os.Remove(filepath.Join(x.XConf, "flamingo", "plasma-keys-added.json"))
			}
			return ok
		}
	}
	t := ktool("kwriteconfig6", "kwriteconfig5")
	if t == "" {
		return false
	}
	ok := true
	for _, n := range flamingoKeyActions {
		if exec.Command(t, "--file", "kglobalshortcutsrc", "--group", "kwin", "--key", n, "--delete").Run() != nil {
			ok = false
		}
	}
	return exec.Command(t, "--file", "kglobalshortcutsrc", "--group", "plasmashell", "--key", "activate application launcher",
		"Meta\tAlt+F1,Meta\tAlt+F1,Activate Application Launcher").Run() == nil && ok
}

func in4(l [][]string, id []string) bool {
	for _, e := range l {
		if len(e) >= 2 && e[0] == id[0] && e[1] == id[1] {
			return true
		}
	}
	return false
}

// reloadPlasma: tools/plasma-reload.sh, where a KWin answers on this session's
// bus (an update run from a terminal in Plasma); nothing elsewhere, and what
// failed said as a warning
func reloadPlasma(x *Install, r Reporter) {
	if !have("gdbus") || exec.Command("gdbus", "call", "--session", "--timeout", "3", "--dest", "org.kde.KWin",
		"--object-path", "/KWin", "--method", "org.freedesktop.DBus.Peer.Ping").Run() != nil {
		return
	}
	tool := filepath.Join(x.Src, "tools", "plasma-reload.sh")
	if !exists(tool) {
		return
	}
	// (the checks are for working on Flamingo: an update's files are released ones)
	out, err := exec.Command("sh", tool, "--no-check").CombinedOutput()
	for _, l := range strings.Split(string(out), "\n") {
		// (a note: a file KWin reads once, new since it started: the next login)
		for _, k := range []string{"FAIL", "note"} {
			if strings.HasPrefix(l, k) {
				r.Warn("Flamingo Plasma: " + strings.TrimSpace(strings.TrimPrefix(l, k)))
			}
		}
	}
	if err == nil {
		r.Ok("Flamingo Plasma: the new version is running (KWin's overview, window animations and script, the shell)")
	}
}

// shellEntry: an autostart entry that starts the shell (tools/flamingo-lite.sh)
// in the desktops `show` says ("OnlyShowIn=KDE;", "NotShowIn=pleamar;KDE;").
func shellEntry(x *Install, r Reporter, path, name, show string) bool {
	script := filepath.Join(x.Src, "tools", "flamingo-lite.sh")
	if !fileExec(script) {
		_ = os.Chmod(script, 0o755)
	}
	// (by the place it is installed at, ~/.config/pleamar/shells/flamingo, when
	// that is this Flamingo: the entry then follows a checkout that is moved)
	if here, err := filepath.EvalSymlinks(filepath.Join(x.Dest, "tools", "flamingo-lite.sh")); err == nil {
		if there, err := filepath.EvalSymlinks(script); err == nil && here == there {
			script = filepath.Join(x.Dest, "tools", "flamingo-lite.sh")
		}
	}
	if !exists(filepath.Join(x.Src, "lite.plm")) {
		r.Warn("this Flamingo has no lite.plm: update it first (flamingo update)")
		return false
	}
	if err := os.MkdirAll(filepath.Dir(path), 0o755); err != nil {
		r.Warn("could not make " + tilde(filepath.Dir(path)))
		return false
	}
	entry := "[Desktop Entry]\n" + editionMarker + "\nType=Application\nName=" + name + "\n" +
		"Comment=Flamingo's shell on this desktop\nExec=sh " + script + "\n" +
		show + "\nX-KDE-autostart-phase=1\nNoDisplay=true\n"
	if err := os.WriteFile(path, []byte(entry), 0o644); err != nil {
		r.Warn("could not write " + tilde(path))
		return false
	}
	return true
}

// stepLite: the shell starts with the desktops that are not Flamingo's own:
// an XDG autostart entry, which most session managers run (never in
// pleamar-wm's session, where Flamingo is the window manager itself, nor in
// Plasma's when Flamingo Plasma is there for it).
func stepLite(ctx context.Context, x *Install, r Reporter) error {
	show := "NotShowIn=pleamar;"
	if x.wants("plasma") {
		show = "NotShowIn=pleamar;KDE;"
	}
	if !shellEntry(x, r, x.liteAutostart(), "Flamingo Lite", show) {
		return nil
	}
	hosts := liteDesktops()
	if len(hosts) == 0 {
		r.Ok("Flamingo Lite starts with a desktop that runs autostart entries (none it knows was found here)")
	} else {
		r.Ok("Flamingo Lite starts with: " + strings.Join(hosts, ", "))
	}
	if have("Hyprland") || have("sway") || have("niri") || have("river") {
		r.Detail("compositors that run no autostart entries need a line of their own: exec-once = sh " +
			tilde(filepath.Join(x.Src, "tools", "flamingo-lite.sh")))
	}
	// Ctrl+Shift+Esc, the system monitor, as in Flamingo Desktop and
	// Plasma: a key is the compositor's own (Lite changes nothing of the
	// desktop's), so the line to add is said
	if mon := tilde(filepath.Join(x.Src, "tools", "system-monitor.sh")); len(hosts) > 0 {
		r.Detail("Ctrl+Shift+Esc for the system monitor (Resources) is a line of your compositor's: " +
			"Hyprland: bind = CTRL SHIFT, Escape, exec, sh " + mon + " · Sway: bindsym Ctrl+Shift+Escape exec sh " + mon +
			" · niri: Ctrl+Shift+Escape { spawn \"sh\" \"" + mon + "\"; }")
	}
	return nil
}

// stepPlasma: Flamingo Plasma. KWin's packages linked and turned on,
// Plasma's shell and polkit agent off (Flamingo draws the bar, the dock and
// the notifications, and asks for the password), Super on its own handed to
// the shell, and the shell started with Plasma. Idempotent: what was
// changed is kept the first time, and that file is what Uninstall reads.
func stepPlasma(ctx context.Context, x *Install, r Reporter) error {
	if !hasPlasma() {
		r.Warn("Flamingo Plasma needs KDE Plasma 6 (kwin_wayland, startplasma-wayland), which is not installed: skipped")
		return nil
	}
	if !exists(filepath.Join(x.Src, "kwin", "effects", "flamingo-overview", "metadata.json")) {
		r.Warn("this Flamingo has no kwin/ folder: update it first (flamingo update)")
		return nil
	}
	if !shellEntry(x, r, x.plasmaAutostartPath(), "Flamingo Plasma", "OnlyShowIn=KDE;") {
		return nil
	}
	st, had := x.readPlasmaState()

	// KWin's packages
	for _, p := range kwinPackages {
		src := filepath.Join(x.Src, "kwin", filepath.FromSlash(p))
		dst := filepath.Join(x.Data, "kwin", filepath.FromSlash(p))
		if to, err := os.Readlink(dst); err == nil && to == src {
			continue
		}
		if exists(dst) {
			if !in(p, st.Links...) {
				r.Warn(tilde(dst) + " is already there and is not Flamingo's: left as it is")
				continue
			}
			_ = os.Remove(dst)
		}
		if err := os.MkdirAll(filepath.Dir(dst), 0o755); err != nil || os.Symlink(src, dst) != nil {
			r.Warn("could not link " + tilde(dst))
			continue
		}
		if !in(p, st.Links...) {
			st.Links = append(st.Links, p)
		}
	}

	// Plasma's shell and polkit agent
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
	for _, f := range plasmaAutostart {
		p := filepath.Join(auto, f)
		if exists(p) {
			continue // the user's own (or ours already): left as it is
		}
		if os.WriteFile(p, []byte("[Desktop Entry]\n"+editionMarker+"\nType=Application\nName="+f+"\nHidden=true\n"), 0o644) == nil {
			st.Hidden = append(st.Hidden, f)
		}
	}

	// kwinrc
	if ktool("kwriteconfig6", "kwriteconfig5") == "" {
		r.Warn("kwriteconfig6 is not installed: KWin was not told about Flamingo's overview (kwinrc)")
	} else {
		known := func(g, k string) bool {
			for _, e := range st.Keys {
				if e.Group == g && e.Key == k {
					return true
				}
			}
			return false
		}
		// the title bars' theme first (Flamingo-A, or the copy in use): KWin
		// must find it before it is chosen
		if have("python3") {
			if out, err := exec.Command("python3", filepath.Join(x.Src, "tools", "plasma-deco.py"), "apply", "--no-kwin").CombinedOutput(); err != nil {
				r.Warn("the title bars' theme was not written: " + strings.TrimSpace(string(out)))
			}
		}
		knownIn := func(f, g, k string) bool {
			for _, e := range st.Keys {
				if e.file() == f && e.Group == g && e.Key == k {
					return true
				}
			}
			return false
		}
		giveNightLightBack(&st)
		for _, e := range kwinKeysOnce {
			if knownIn(e[0], e[1], e[2]) {
				continue
			}
			old, hadKey := kreadIn(e[0], e[1], e[2])
			if !kwriteIn(e[0], e[1], e[2], e[3]) {
				r.Warn("could not set " + e[0] + " [" + e[1] + "] " + e[2])
				continue
			}
			k := kwinKey{Group: e[1], Key: e[2], Had: hadKey, Old: old}
			if e[0] != "kwinrc" {
				k.File = e[0]
			}
			st.Keys = append(st.Keys, k)
			if e[0] == "kded6rc" {
				kdedModule(strings.TrimPrefix(e[1], "Module-"), e[3] != "false")
			}
		}
		for _, e := range kwinKeys {
			old, hadKey := kread(e[0], e[1])
			if hadKey && old == e[2] {
				continue
			}
			if !kwrite(e[0], e[1], e[2]) {
				r.Warn("could not set kwinrc [" + e[0] + "] " + e[1])
				continue
			}
			if !known(e[0], e[1]) {
				st.Keys = append(st.Keys, kwinKey{Group: e[0], Key: e[1], Had: hadKey, Old: old})
			}
		}
		kwinReconfigure()
	}

	if err := x.writePlasmaState(st); err != nil {
		r.Warn("could not keep what was changed (" + tilde(x.plasmaStatePath()) + "): Uninstall would not know what to put back")
		return nil
	}
	// Flamingo's key bindings on KWin's actions (tools/plasma-shortcuts.py:
	// the workspaces, maximize, minimize, the app grid…; each action once, so
	// one changed since in System Settings stays the user's)
	if have("python3") {
		if out, err := exec.Command("python3", filepath.Join(x.Src, "tools", "plasma-shortcuts.py"), "apply").CombinedOutput(); err != nil {
			r.Warn("Flamingo's keys were not given to KWin: " + strings.TrimSpace(string(out)))
		}
	}
	// Flamingo's screen-share prompt (tools/share-portal.py: a portal backend
	// of the user's own, in kde-portals.conf before KDE's)
	if have("python3") {
		if out, err := exec.Command("python3", filepath.Join(x.Src, "tools", "share-portal.py"), "install").CombinedOutput(); err != nil {
			r.Warn("Flamingo's screen-share prompt was not set up (Plasma's own stays): " + strings.TrimSpace(string(out)))
		}
	}
	// Flamingo's lock screen in Plasma's screen locker (tools/plasma-lock.py:
	// its shell package, named in plasmashellrc, in the style's colours)
	if have("python3") {
		if out, err := exec.Command("python3", filepath.Join(x.Src, "tools", "plasma-lock.py"), "sync").CombinedOutput(); err != nil {
			r.Warn("Flamingo's lock screen was not given to Plasma's screen locker: " + strings.TrimSpace(string(out)))
		}
	}
	// `flamingo update` in a Plasma session: the new effects, script and shell
	// now (KWin keeps the QML it has read until it ends: tools/plasma-reload.sh
	// loads them from a new copy), not at the next login
	if x.Mode == "update" {
		reloadPlasma(x, r)
	}
	if had {
		r.Ok("Flamingo Plasma: KWin's effects and Plasma's shell stay Flamingo's")
	} else {
		r.Ok("Flamingo Plasma: choose Plasma (Wayland) on the login screen. Its panels, desktop, notifications, password dialog and overview are Flamingo's; KWin and KDE's programs stay")
	}
	return nil
}

// stepUninstallShells: Flamingo Plasma and Flamingo Lite no longer start
// (uninstall-plasma, uninstall-lite: that one alone), and Plasma is as it
// was: its units unmasked, the autostart overrides removed (only ours: the
// marker), kwinrc's keys as they were, KWin's packages unlinked.
// Flamingo's files and settings stay.
func stepUninstallShells(ctx context.Context, x *Install, r Reporter) error {
	ours := func(p string) bool {
		b, err := os.ReadFile(p)
		return err == nil && strings.Contains(string(b), editionMarker)
	}
	script := filepath.Join(x.Dest, "tools", "flamingo-lite.sh")
	kde := strings.Contains(os.Getenv("XDG_CURRENT_DESKTOP"), "KDE")
	stop := func() {
		if exists(script) {
			_ = exec.Command("sh", script, "stop").Run()
		}
	}
	did := false

	if x.Mode != "uninstall-plasma" && liteInstalled(x) {
		if !kde && !strings.Contains(os.Getenv("XDG_CURRENT_DESKTOP"), "pleamar") {
			stop()
		}
		if ours(x.liteAutostart()) {
			_ = os.Remove(x.liteAutostart())
		}
		r.Ok("Flamingo Lite no longer starts")
		did = true
	}

	if x.Mode != "uninstall-lite" && plasmaInstalled(x) {
		if kde {
			stop()
		}
		if ours(x.plasmaAutostartPath()) {
			_ = os.Remove(x.plasmaAutostartPath())
		}
		st, _ := x.readPlasmaState()
		for _, u := range st.Masked {
			if exec.Command("systemctl", "--user", "unmask", u).Run() != nil {
				r.Warn("could not turn " + u + " back on: systemctl --user unmask " + u)
			}
		}
		for _, f := range st.Hidden {
			if p := filepath.Join(x.XConf, "autostart", f); ours(p) {
				_ = os.Remove(p)
			}
		}
		for i := len(st.Keys) - 1; i >= 0; i-- {
			e := st.Keys[i]
			ok := false
			if e.Had {
				ok = kwriteIn(e.file(), e.Group, e.Key, e.Old)
			} else {
				ok = kdeleteIn(e.file(), e.Group, e.Key)
			}
			if !ok {
				r.Warn("could not put back " + e.file() + " [" + e.Group + "] " + e.Key)
			}
		}
		if kde {
			kdedModule("gtkconfig", true)
		}
		// (tools/plasma-reload.sh's: where the overview's files were last read from)
		_ = kdelete("Effect-flamingo-overview", "Live")
		// focus on hover (Settings › Multitasking › Focus; logic/litewin.luau
		// writes it with its own 80 ms): KWin's default back
		if v, _ := kread("Windows", "DelayFocusInterval"); v == "80" {
			_ = kdelete("Windows", "FocusPolicy")
			_ = kdelete("Windows", "DelayFocusInterval")
		}
		// Jelly Mode (Settings › Appearance › More; logic/litewin.luau writes
		// KWin's Wobbly Windows with these two): KWin's defaults back
		if l, _ := kread("Effect-wobblywindows", "WobblynessLevel"); l == "2" {
			if z, _ := kread("Effect-wobblywindows", "ResizeWobble"); z == "false" {
				_ = kdelete("Effect-wobblywindows", "WobblynessLevel")
				_ = kdelete("Effect-wobblywindows", "ResizeWobble")
				_ = kdelete("Plugins", "wobblywindowsEnabled")
			}
		}
		// the title bars' theme (tools/plasma-deco.py's two copies)
		for _, n := range []string{"Flamingo-A", "Flamingo-B"} {
			_ = os.RemoveAll(filepath.Join(x.Data, "aurorae", "themes", n))
		}
		// programs' file dialogs through the portal (tools/file-picker.py)
		if have("python3") && exists(filepath.Join(x.Src, "tools", "file-picker.py")) {
			if out, err := exec.Command("python3", filepath.Join(x.Src, "tools", "file-picker.py"), "remove").CombinedOutput(); err != nil {
				r.Warn("programs' file dialogs were not all put back: " + strings.TrimSpace(string(out)))
			}
		}
		if have("python3") {
			if out, err := exec.Command("python3", filepath.Join(x.Src, "tools", "plasma-shortcuts.py"), "restore").CombinedOutput(); err != nil {
				r.Warn("KWin's shortcuts were not all put back (System Settings › Keyboard › Shortcuts): " + strings.TrimSpace(string(out)))
			}
		}
		if !x.restorePlasmaKeys() {
			r.Warn("could not give Super and the volume, brightness and media keys back to Plasma: System Settings › Keyboard › Shortcuts (Reset to defaults)")
		}
		// the blur and the rounded corners (kwinfx.go): off with the keys
		// above, their files removed
		x.uninstallKwinFx(r)
		// Plasma's own lock screen back (tools/plasma-lock.py)
		if have("python3") && exists(filepath.Join(x.Src, "tools", "share-portal.py")) {
			if out, err := exec.Command("python3", filepath.Join(x.Src, "tools", "share-portal.py"), "remove").CombinedOutput(); err != nil {
				r.Warn("Flamingo's screen-share prompt was not taken out: " + strings.TrimSpace(string(out)))
			}
		}
		if have("python3") {
			if out, err := exec.Command("python3", filepath.Join(x.Src, "tools", "plasma-lock.py"), "remove").CombinedOutput(); err != nil {
				r.Warn("Plasma's lock screen was not put back (plasmashellrc [Shell] ShellPackage): " + strings.TrimSpace(string(out)))
			}
		}
		for _, p := range st.Links {
			dst := filepath.Join(x.Data, "kwin", filepath.FromSlash(p))
			// (only a link: never a folder of the user's own)
			if _, err := os.Readlink(dst); err == nil {
				_ = os.Remove(dst)
			}
		}
		kwinReconfigure()
		_ = os.Remove(x.plasmaStatePath())
		// in a Plasma session now: its shell back at once
		if kde && x.Sys.HasSystemd {
			_ = exec.Command("systemctl", "--user", "daemon-reload").Run()
			for _, u := range st.Masked {
				_ = exec.Command("systemctl", "--user", "start", u).Run()
			}
		}
		r.Ok("Flamingo Plasma is removed: Plasma's shell, polkit agent, Super key and KWin's own effects are back")
		did = true
	}

	if !did {
		r.Ok("Neither Flamingo Plasma nor Flamingo Lite is installed")
	} else {
		r.Ok("Flamingo itself stays in " + tilde(x.Dest))
	}
	return nil
}
