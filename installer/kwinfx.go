package main

// Flamingo Plasma's blur, rounded corners, screen transition, the Scrolling layout's edges and Super + scroll wheel: three KWin effects, built here
// against the KWin installed (a KWin C++ effect only loads in the KWin
// version it was built for), and built again by `flamingo update` once KWin
// has changed.
//
//   Flamingo Glass (kwin/native/flamingo-glass, Flamingo's own, forked from
//   KWin's blur): Settings › Appearance › Effect's Blur and Liquid Glass, in
//   KWin's own blur's place, and all four corners of a window round, as
//   Flamingo Desktop draws them (15 px, $window_radius; square maximized,
//   tiled or fullscreen). The shell writes its settings (Mode, Strength,
//   Tint, Curvature, OutlineWidth: logic/litewin.luau). It replaced Better
//   Blur DX (2026-12-07), which is turned off where it was installed, and
//   Rounded Corners (matinlotfali/KDE-Rounded-Corners, 2026-12-16), which is
//   turned off too, and taken out where Flamingo had built it.
//
//   Flamingo Scroll (kwin/native/flamingo-scroll, Flamingo's own): the
//   Scrolling layout's columns cut at their monitor's edges (KWin's
//   monitors are one plane: they ran onto the next one), and Super + scroll
//   wheel through the windows (kwin/scripts/flamingo-wm FlamingoScrollPrevious
//   / Next); a script can do neither.
//
//   Flamingo Transition (kwin/native/flamingo-transition, Flamingo's own,
//   forked from KWin's screentransform): a picture of the screen held over
//   a change and faded into it, as Flamingo Desktop's style change does
//   (the Style tiles, Dark Style, a layout's change: logic/litewin.luau,
//   tools/flamingo-lite.sh restart).
//
// Their first settings are written once (kwinFxKeysOnce): from then on
// they are their own settings pages', so an update keeps what was changed
// there.

import (
	"bytes"
	"context"
	"crypto/sha256"
	"encoding/hex"
	"fmt"
	"io/fs"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
)

type kwinFx struct {
	id   string // the plugin's id (kwinrc [Plugins] <id>Enabled)
	name string
	dir  string // its folder in Flamingo's
}

var kwinFxs = []kwinFx{
	{"flamingo_glass", "Flamingo Glass", "kwin/native/flamingo-glass"},
	{"flamingo_transition", "Flamingo Transition", "kwin/native/flamingo-transition"},
	{"flamingo_scroll", "Flamingo Scroll", "kwin/native/flamingo-scroll"},
}

// effects Flamingo built before and no longer does: their files are still
// removed by Uninstall
var kwinFxLegacy = []kwinFx{
	{"better_blur_dx", "Better Blur DX", ""},
	{"kwin4_effect_shapecorners", "Rounded Corners", ""},
}

// once one of them is in place: it on, and KWin's own blur off in Flamingo
// Glass's place (both would blur a window twice), Better Blur DX and
// Rounded Corners too
var kwinFxKeys = map[string][][3]string{
	"flamingo_glass": {
		{"Plugins", "blurEnabled", "false"},
		{"Plugins", "better_blur_dxEnabled", "false"},
		{"Plugins", "kwin4_effect_shapecornersEnabled", "false"},
		{"Plugins", "flamingo_glassEnabled", "true"},
	},
	"flamingo_transition": {
		{"Plugins", "flamingo_transitionEnabled", "true"},
	},
	"flamingo_scroll": {
		{"Plugins", "flamingo_scrollEnabled", "true"},
	},
}

// their first settings, as Flamingo Desktop looks (parts/wm/windows.plm)
var kwinFxKeysOnce = map[string][][4]string{
	"flamingo_glass": {
		// the windows' corners (15 px, $window_radius) and a little more
		// colour behind the glass; Mode, Strength, Tint and the rest are
		// Settings' (the shell writes them)
		{"kwinrc", "Effect-flamingo_glass", "Radius", "15"},
		{"kwinrc", "Effect-flamingo_glass", "Saturation", "140"},
	},
}

// the build's packages (KWin's, Qt's and Vulkan's headers, moc and rcc)
func (s *System) pkgsKwinFxBuild() []string {
	switch s.Family {
	case "arch":
		return strings.Fields("base-devel git cmake extra-cmake-modules qt6-tools kwin vulkan-headers")
	case "fedora":
		return strings.Fields("git cmake extra-cmake-modules gcc-c++ kwin-devel kf6-kconfigwidgets-devel kf6-kcmutils-devel kf6-ki18n-devel kf6-kwindowsystem-devel kf6-knotifications-devel kf6-kio-devel kf6-kcrash-devel kf6-kguiaddons-devel kf6-kglobalaccel-devel kf6-kdeclarative-devel kdecoration-devel plasma-workspace-devel libplasma-devel qt6-qtbase-devel qt6-qtbase-private-devel libepoxy-devel wayland-devel libdrm-devel vulkan-headers pkgconf")
	case "suse":
		return strings.Fields("git cmake-full gcc-c++ kf6-extra-cmake-modules kwin6-devel kf6-kconfigwidgets-devel kf6-kcmutils-devel kf6-kwindowsystem-devel kf6-ki18n-devel kf6-kguiaddons-devel kf6-kcrash-devel kf6-kglobalaccel-devel kf6-kio-devel kf6-kservice-devel kf6-knotifications-devel qt6-quick-devel qt6-core-private-devel qt6-tools-devel libepoxy-devel vulkan-devel pkg-config")
	case "debian":
		return strings.Fields("git cmake g++ pkg-config extra-cmake-modules qt6-tools-dev qt6-base-private-dev qt6-base-dev-tools kwin-dev libvulkan-dev libepoxy-dev libwayland-dev libkf6configwidgets-dev libkf6kcmutils-dev gettext libkf6crash-dev libkf6globalaccel-dev libkf6kio-dev libkf6service-dev libkf6notifications-dev libkdecorations3-dev libdrm-dev libxcb-composite0-dev libxcb-randr0-dev libxcb-shm0-dev libxcb-res0-dev libxcb-sync-dev")
	}
	return nil
}

// kwinVersion: the KWin installed ("6.8.3"), or "" (`kwin_wayland --version`
// says "kwin_wayland 6.8.3")
func kwinVersion() string {
	out, err := exec.Command("kwin_wayland", "--version").Output()
	if err != nil {
		return ""
	}
	return parseKwinVersion(string(out))
}

func parseKwinVersion(out string) string {
	for _, f := range strings.Fields(out) {
		if len(f) > 0 && f[0] >= '0' && f[0] <= '9' && strings.Contains(f, ".") {
			return f
		}
	}
	return ""
}

// the plugin's file where KDE's plugin folder is (lib, lib64, lib/<triplet>)
func kwinFxPath(id string) string {
	for _, g := range []string{"/usr/lib*/qt6/plugins/kwin/effects/plugins/", "/usr/lib/*/qt6/plugins/kwin/effects/plugins/"} {
		if m, _ := filepath.Glob(g + id + ".so"); len(m) > 0 {
			return m[0]
		}
	}
	return ""
}

func kwinFxPresent(id string) bool {
	return kwinFxPath(id) != ""
}

// kwinFxBuiltFor: the KWin an installed effect was built for, read from the
// file itself ("" if it is missing or says nothing). KWin's plugin interface
// id carries its version (org.kde.kwin.EffectPluginFactory6.8.3), and KWin
// refuses an effect whose id is not its own: this holds for an effect
// installed by hand too, which Flamingo's state knows nothing about.
func kwinFxBuiltFor(id string) string {
	p := kwinFxPath(id)
	if p == "" {
		return ""
	}
	b, err := os.ReadFile(p)
	if err != nil {
		return ""
	}
	return parseEffectIID(b)
}

const effectIID = "org.kde.kwin.EffectPluginFactory"

func parseEffectIID(b []byte) string {
	for rest := b; ; {
		i := bytes.Index(rest, []byte(effectIID))
		if i < 0 {
			return ""
		}
		rest = rest[i+len(effectIID):]
		n := 0
		for n < len(rest) && (rest[n] == '.' || (rest[n] >= '0' && rest[n] <= '9')) {
			n++
		}
		if v := strings.Trim(string(rest[:n]), "."); v != "" && strings.Contains(v, ".") {
			return v
		}
	}
}

// kwinFxStale: this effect has to be built (again) for KWin v: missing, or
// built for another KWin, by its own file or else by what Flamingo's state
// recorded (recorded "": unknown, rebuilt only when sure says so)
func kwinFxStale(id, v, recorded string, sure bool) bool {
	if !kwinFxPresent(id) {
		return true
	}
	if built := kwinFxBuiltFor(id); built != "" {
		return v != "" && built != v
	}
	if recorded == "" {
		return sure
	}
	return recorded != v
}

// kwinFxSource: what Flamingo's own effect is built from, as one sum (""
// for the ones cloned from elsewhere). Kept beside the KWin version, so a
// change to the effect reaches an install whose KWin did not change.
func (x *Install) kwinFxSource(f kwinFx) string {
	h := sha256.New()
	err := filepath.WalkDir(filepath.Join(x.Dest, f.dir), func(p string, d fs.DirEntry, err error) error {
		if err != nil || d.IsDir() {
			return err
		}
		b, err := os.ReadFile(p)
		if err != nil {
			return err
		}
		fmt.Fprintf(h, "%s %d\n", filepath.Base(p), len(b))
		h.Write(b)
		return nil
	})
	if err != nil {
		return ""
	}
	return hex.EncodeToString(h.Sum(nil))
}

// kwinFxChanged: it is in place, but Flamingo's source of it is another now
func (x *Install) kwinFxChanged(f kwinFx, st plasmaState) bool {
	s := x.kwinFxSource(f)
	return s != "" && kwinFxPresent(f.id) && st.Fx[f.id+" source"] != s
}

func (x *Install) kwinFxManifest(id string) string {
	return filepath.Join(x.XConf, "flamingo", "kwinfx", id+".manifest")
}

// kwinFxOutdated: one of them is missing, was built for another KWin, or
// Flamingo changed it
// (`flamingo update` asks for sudo then)
func kwinFxOutdated(x *Install) bool {
	if !plasmaInstalled(x) || !hasPlasma() {
		return false
	}
	st, _ := x.readPlasmaState()
	v := kwinVersion()
	for _, f := range kwinFxs {
		if kwinFxStale(f.id, v, st.Fx[f.id], false) || x.kwinFxChanged(f, st) {
			return true
		}
	}
	return false
}

// Qt's plugin folder (qtpaths6), else the usual one
func qtPluginDir() string {
	for _, q := range []string{"qtpaths6", "qtpaths-qt6", "qtpaths"} {
		if out, err := exec.Command(q, "--query", "QT_INSTALL_PLUGINS").Output(); err == nil {
			if d := strings.TrimSpace(string(out)); strings.HasPrefix(d, "/usr/") {
				return d
			}
		}
	}
	for _, d := range []string{"/usr/lib/qt6/plugins", "/usr/lib64/qt6/plugins", "/usr/lib/x86_64-linux-gnu/qt6/plugins"} {
		if _, err := os.Stat(d); err == nil {
			return d
		}
	}
	return "/usr/lib/qt6/plugins"
}

// kwin/native/<its folder>/build.sh (no build system), installed into Qt's
// plugin folder
func (x *Install) buildKwinFx(ctx context.Context, r Reporter, f kwinFx) bool {
	build := filepath.Join(x.Work, filepath.Base(f.dir))
	os.RemoveAll(build)
	if x.Sys.Run(ctx, sub{r, 0, 0.85}, nil, "sh", filepath.Join(x.Dest, f.dir, "build.sh"), build) != nil {
		return false
	}
	dst := filepath.Join(qtPluginDir(), "kwin", "effects", "plugins", f.id+".so")
	if x.Sys.Run(ctx, sub{r, 0.85, 1}, nil, "sudo", "-n", "install", "-Dm755", filepath.Join(build, f.id+".so"), dst) != nil {
		return false
	}
	os.MkdirAll(filepath.Dir(x.kwinFxManifest(f.id)), 0o755)
	os.WriteFile(x.kwinFxManifest(f.id), []byte(dst+"\n"), 0o644)
	return kwinFxPresent(f.id)
}

func stepKwinFx(ctx context.Context, x *Install, r Reporter) error {
	if !hasPlasma() {
		return nil
	}
	v := kwinVersion()
	st, _ := x.readPlasmaState()
	var todo []kwinFx
	for _, f := range kwinFxs {
		if kwinFxStale(f.id, v, st.Fx[f.id], true) || x.kwinFxChanged(f, st) {
			todo = append(todo, f)
		}
	}
	if len(todo) > 0 {
		if x.Sys.Family == "debian" && !x.Sys.pkgAvailable("kwin-dev") {
			r.Warn("the blur, the rounded corners and the screen transition need KWin's development files (kwin-dev), which " + x.Sys.Distro + " does not have: skipped")
			return nil
		}
		r.Detail("the packages to build KWin's effects")
		x.Sys.Install(ctx, sub{r, 0, 0.2}, x.Sys.pkgsKwinFxBuild())
	}
	built := false
	for i, f := range todo {
		from := 0.2 + 0.8*float64(i)/float64(len(todo))
		to := 0.2 + 0.8*float64(i+1)/float64(len(todo))
		r.Detail(f.name + ": built for KWin " + orNone(v))
		if !x.buildKwinFx(ctx, sub{r, from, to}, f) {
			r.Warn(f.name + " did not build for this KWin (see the log): KWin's own " + map[string]string{"flamingo_glass": "blur and square corners stay (Settings' Blur and Liquid Glass do nothing on Plasma)", "flamingo_transition": "a style's change and a layout's come without the fade (a layout's: the screen dark a moment)", "flamingo_scroll": "Scrolling layout runs onto the monitor beside it, and Super and the scroll wheel scroll the window under the pointer"}[f.id])
			continue
		}
		if st.Fx == nil {
			st.Fx = map[string]string{}
		}
		st.Fx[f.id] = v
		if s := x.kwinFxSource(f); s != "" {
			st.Fx[f.id+" source"] = s
		}
		built = true
	}
	// on, KWin's blur off, and their first settings (once), for each one in place
	if ktool("kwriteconfig6", "kwriteconfig5") != "" {
		for _, f := range kwinFxs {
			if !kwinFxPresent(f.id) {
				continue
			}
			for _, e := range kwinFxKeysOnce[f.id] {
				if st.knows(e[0], e[1], e[2]) {
					continue
				}
				old, hadKey := kreadIn(e[0], e[1], e[2])
				if kwriteIn(e[0], e[1], e[2], e[3]) {
					st.Keys = append(st.Keys, kwinKey{Group: e[1], Key: e[2], Had: hadKey, Old: old})
				}
			}
			for _, e := range kwinFxKeys[f.id] {
				old, hadKey := kread(e[0], e[1])
				if hadKey && old == e[2] {
					continue
				}
				if kwrite(e[0], e[1], e[2]) && !st.knows("kwinrc", e[0], e[1]) {
					st.Keys = append(st.Keys, kwinKey{Group: e[0], Key: e[1], Had: hadKey, Old: old})
				}
			}
		}
		// (Flamingo Glass rounds the windows now: Rounded Corners, which
		// Flamingo built before, goes)
		if kwinFxPresent("flamingo_glass") && st.Fx["flamingo_glass"] == v {
			for _, f := range kwinFxLegacy {
				if x.removeKwinFx(r, f) {
					delete(st.Fx, f.id)
				}
			}
		}
		kwinReconfigure()
	}
	if err := x.writePlasmaState(st); err != nil {
		r.Warn("could not keep what was changed (" + tilde(x.plasmaStatePath()) + ")")
	}
	// (and built again by pacman itself whenever it changes KWin)
	x.installKwinFxHook(ctx, r)
	switch {
	case built && x.Mode == "update":
		r.Ok("the blur and the rounded corners are built for KWin " + v + ": they load at the next login")
	case built:
		r.Ok("the blur and Liquid Glass and the rounded corners (Flamingo Glass) are KWin's effects")
	}
	return nil
}

// ---- the pacman hook: the effects built again as soon as pacman changes
// KWin, KDecoration or Qt (KWin refuses an effect built for another KWin,
// 2026-12-13: 6.8.3 to 6.8.4 left Firefox and Zen see-through). Root runs
// only root's own copies: the hook, its script (tools/kwin-effects-rebuild.sh)
// and what it builds for (kwinHookConf); the builds run as the user.
const (
	kwinHookFile   = "/etc/pacman.d/hooks/90-flamingo-kwin-effects.hook"
	kwinHookScript = "/usr/local/libexec/flamingo/kwin-effects-rebuild"
	kwinHookConf   = "/etc/flamingo/kwin-effects.conf"
)

// ---- and the one before it: a warning when pacman is about to install a
// KWin this Flamingo has not been checked with (kwin.tested; the owner's,
// 2026-12-22). Root's own copies again: the hook, its script
// (tools/kwin-tested.sh) and the list, kept current by every update.
const (
	kwinTestedHook   = "/etc/pacman.d/hooks/91-flamingo-kwin-tested.hook"
	kwinTestedScript = "/usr/local/libexec/flamingo/kwin-tested-check"
	kwinTestedList   = "/etc/flamingo/kwin-tested"
)

// kwinTestedFiles: each of the tested-KWin warning's files here → root's copy, and its mode
func (x *Install) kwinTestedFiles() []struct{ src, dst, mode string } {
	return []struct{ src, dst, mode string }{
		{filepath.Join(x.Dest, "tools", "kwin-tested.sh"), kwinTestedScript, "755"},
		{filepath.Join(x.Dest, "kwin.tested"), kwinTestedList, "644"},
		{filepath.Join(x.Dest, "tools", "91-flamingo-kwin-tested.hook"), kwinTestedHook, "644"},
	}
}

// kwinHookConfText: who builds, and where (the effects' sources and build
// folders, as stepKwinFx uses them)
func (x *Install) kwinHookConfText() string {
	user := os.Getenv("USER")
	if user == "" {
		out, _ := exec.Command("id", "-un").Output()
		user = strings.TrimSpace(string(out))
	}
	home, _ := os.UserHomeDir()
	lines := []string{
		"# Flamingo's KWin effects, built again by pacman's hook (installer.sh writes this)",
		"user=" + user,
		"home=" + home,
		"src=" + x.Dest,
		"work=" + x.Work,
	}
	if inc := os.Getenv("EXTRA_INC"); inc != "" {
		lines = append(lines, "extra_inc="+inc)
	}
	return strings.Join(lines, "\n") + "\n"
}

func kwinHookOutdated(x *Install) bool {
	if x.Sys.Family != "arch" || !plasmaInstalled(x) || !hasPlasma() || x.Dest == "" {
		return false
	}
	for src, dst := range map[string]string{"kwin-effects-rebuild.sh": kwinHookScript, "90-flamingo-kwin-effects.hook": kwinHookFile} {
		a, err := os.ReadFile(filepath.Join(x.Dest, "tools", src))
		if err != nil {
			return false
		}
		if b, err := os.ReadFile(dst); err != nil || !bytes.Equal(a, b) {
			return true
		}
	}
	for _, f := range x.kwinTestedFiles() {
		a, err := os.ReadFile(f.src)
		if err != nil {
			// (a Flamingo from before kwin.tested: nothing of it to install)
			continue
		}
		if b, err := os.ReadFile(f.dst); err != nil || !bytes.Equal(a, b) {
			return true
		}
	}
	b, err := os.ReadFile(kwinHookConf)
	return err != nil || string(b) != x.kwinHookConfText()
}

func (x *Install) installKwinFxHook(ctx context.Context, r Reporter) {
	if !kwinHookOutdated(x) {
		return
	}
	conf := filepath.Join(x.Work, "kwin-effects.conf")
	os.MkdirAll(x.Work, 0o755)
	if os.WriteFile(conf, []byte(x.kwinHookConfText()), 0o644) != nil ||
		x.Sys.Run(ctx, r, nil, "sudo", "-n", "install", "-D", "-o", "root", "-g", "root", "-m", "755", filepath.Join(x.Dest, "tools", "kwin-effects-rebuild.sh"), kwinHookScript) != nil ||
		x.Sys.Run(ctx, r, nil, "sudo", "-n", "install", "-D", "-o", "root", "-g", "root", "-m", "644", conf, kwinHookConf) != nil ||
		x.Sys.Run(ctx, r, nil, "sudo", "-n", "install", "-D", "-o", "root", "-g", "root", "-m", "644", filepath.Join(x.Dest, "tools", "90-flamingo-kwin-effects.hook"), kwinHookFile) != nil {
		r.Warn("could not install pacman's hook for KWin's effects: after a KWin update, run flamingo update")
		return
	}
	os.Remove(conf)
	r.Ok("pacman builds KWin's effects again whenever it updates KWin")
	for _, f := range x.kwinTestedFiles() {
		if _, err := os.Stat(f.src); err != nil {
			return
		}
	}
	for _, f := range x.kwinTestedFiles() {
		if x.Sys.Run(ctx, r, nil, "sudo", "-n", "install", "-D", "-o", "root", "-g", "root", "-m", f.mode, f.src, f.dst) != nil {
			r.Warn("could not install pacman's warning about untested KWin versions")
			return
		}
	}
	r.Ok("pacman warns before installing a KWin Flamingo has not been checked with")
}

// knows: a key already kept in the state (its old value is the one before Flamingo)
func (st plasmaState) knows(file, group, key string) bool {
	for _, e := range st.Keys {
		if e.file() == file && e.Group == group && e.Key == key {
			return true
		}
	}
	return false
}

// uninstallKwinFx: the effects' files removed (their install manifests,
// with sudo when it does not ask); else said how
func (x *Install) uninstallKwinFx(r Reporter) {
	// (pacman's hook first: it would build them again)
	if _, err := os.Stat(kwinHookFile); err == nil {
		if exec.Command("sudo", "-n", "rm", "-f", "--", kwinHookFile, kwinHookScript, kwinHookConf).Run() != nil {
			r.Warn("pacman's hook for KWin's effects is still there: sudo rm " + kwinHookFile + " " + kwinHookScript + " " + kwinHookConf)
		}
	}
	if _, err := os.Stat(kwinTestedHook); err == nil {
		if exec.Command("sudo", "-n", "rm", "-f", "--", kwinTestedHook, kwinTestedScript, kwinTestedList).Run() != nil {
			r.Warn("pacman's warning about untested KWin versions is still there: sudo rm " + kwinTestedHook + " " + kwinTestedScript + " " + kwinTestedList)
		}
	}
	for _, f := range append(append([]kwinFx{}, kwinFxs...), kwinFxLegacy...) {
		x.removeKwinFx(r, f)
	}
}

// removeKwinFx: the files Flamingo installed for an effect, if it did (its
// manifest). True when they are gone now.
func (x *Install) removeKwinFx(r Reporter, f kwinFx) bool {
	m := x.kwinFxManifest(f.id)
	b, err := os.ReadFile(m)
	if err != nil {
		return false
	}
	var files []string
	for _, l := range strings.Split(string(b), "\n") {
		if l = strings.TrimSpace(l); strings.HasPrefix(l, "/usr/") && !strings.Contains(l, "..") {
			files = append(files, l)
		}
	}
	if len(files) > 0 && exec.Command("sudo", append([]string{"-n", "rm", "-f", "--"}, files...)...).Run() != nil {
		r.Warn(f.name + " is off but still installed: sudo xargs rm -f < " + tilde(m))
		return false
	}
	_ = os.Remove(m)
	return true
}
