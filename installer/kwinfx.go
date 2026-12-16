package main

// Flamingo Plasma's blur, screen transition and rounded corners: three KWin effects, built here
// against the KWin installed (a KWin C++ effect only loads in the KWin
// version it was built for), and built again by `flamingo update` once KWin
// has changed.
//
//   Flamingo Glass (kwin/native/flamingo-glass, Flamingo's own, forked from
//   KWin's blur): Settings › Appearance › Effect's Blur and Liquid Glass, in
//   KWin's own blur's place. The shell writes its settings (Mode, Strength,
//   Tint, Curvature: logic/litewin.luau). It replaced Better Blur DX
//   (2026-12-07), which is turned off where it was installed.
//
//   Flamingo Transition (kwin/native/flamingo-transition, Flamingo's own,
//   forked from KWin's screentransform): a picture of the screen held over
//   a change and faded into it, as Flamingo Desktop's style change does
//   (the Style tiles, Dark Style, a layout's change: logic/litewin.luau,
//   tools/flamingo-lite.sh restart).
//
//   Rounded Corners (matinlotfali/KDE-Rounded-Corners, GPL): all four
//   corners of a window round, as Flamingo Desktop draws them (15 px,
//   $window_radius; square maximized, tiled or fullscreen; no outline;
//   the title bars' own shadow).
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
	"runtime"
	"strconv"
	"strings"
)

type kwinFx struct {
	id   string // the plugin's id (kwinrc [Plugins] <id>Enabled)
	name string
	repo string // a git repository; "" for Flamingo's own (dir in Flamingo's folder)
	dir  string // its folder in the work folder (Flamingo's own: in Flamingo's)
}

var kwinFxs = []kwinFx{
	{"flamingo_glass", "Flamingo Glass", "", "kwin/native/flamingo-glass"},
	{"flamingo_transition", "Flamingo Transition", "", "kwin/native/flamingo-transition"},
	{"kwin4_effect_shapecorners", "Rounded Corners", "https://github.com/matinlotfali/KDE-Rounded-Corners", "KDE-Rounded-Corners"},
}

// effects Flamingo built before and no longer does: their files are still
// removed by Uninstall
var kwinFxLegacy = []kwinFx{
	{"better_blur_dx", "Better Blur DX", "https://github.com/xarblu/kwin-effects-better-blur-dx", "kwin-effects-better-blur-dx"},
}

// once one of them is in place: it on, and KWin's own blur off in Flamingo
// Glass's place (both would blur a window twice), Better Blur DX too
var kwinFxKeys = map[string][][3]string{
	"flamingo_glass": {
		{"Plugins", "blurEnabled", "false"},
		{"Plugins", "better_blur_dxEnabled", "false"},
		{"Plugins", "flamingo_glassEnabled", "true"},
	},
	"flamingo_transition": {
		{"Plugins", "flamingo_transitionEnabled", "true"},
	},
	"kwin4_effect_shapecorners": {
		{"Plugins", "kwin4_effect_shapecornersEnabled", "true"},
	},
}

// their first settings, as Flamingo Desktop looks (parts/wm/windows.plm)
var kwinFxKeysOnce = map[string][][4]string{
	"flamingo_glass": {
		// the windows' corners (Rounded Corners' 15 px) and a little more
		// colour behind the glass; Mode, Strength, Tint and the rest are
		// Settings' (the shell writes them)
		{"kwinrc", "Effect-flamingo_glass", "Radius", "15"},
		{"kwinrc", "Effect-flamingo_glass", "Saturation", "140"},
	},
	"kwin4_effect_shapecorners": {
		// $window_radius, a circle's quarter (not a squircle), the same in
		// the back; no outline (libadwaita's windows have none drawn
		// outside); the title bars' own shadow (tools/plasma-deco.py,
		// mutter's) and the programs' own (GTK's)
		{"kwinrc", "Round-Corners", "Size", "15"},
		{"kwinrc", "Round-Corners", "InactiveCornerRadius", "15"},
		{"kwinrc", "Round-Corners", "UseSquircleShape", "false"},
		{"kwinrc", "Round-Corners", "UseNativeDecorationShadows", "true"},
		{"kwinrc", "Round-Corners", "OutlineThickness", "0"},
		{"kwinrc", "Round-Corners", "InactiveOutlineThickness", "0"},
		{"kwinrc", "Round-Corners", "SecondOutlineThickness", "0"},
		{"kwinrc", "Round-Corners", "InactiveSecondOutlineThickness", "0"},
		{"kwinrc", "Round-Corners", "OuterOutlineThickness", "0"},
		{"kwinrc", "Round-Corners", "InactiveOuterOutlineThickness", "0"},
		// libadwaita's .maximized / .tiled / .fullscreen: square
		{"kwinrc", "Round-Corners", "DisableRoundMaximize", "true"},
		{"kwinrc", "Round-Corners", "DisableRoundTile", "true"},
		{"kwinrc", "Round-Corners", "DisableRoundFullScreen", "true"},
	},
}

// the build's packages: Rounded Corners' list (its README), for Wayland, and
// Flamingo Glass's (KWin's, Qt's and Vulkan's headers, moc and rcc)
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
	if f.repo != "" {
		return ""
	}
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

// Flamingo's own (Glass, Transition): kwin/native/<its folder>/build.sh (no
// build system), installed into Qt's plugin folder
func (x *Install) buildOwnKwinFx(ctx context.Context, r Reporter, f kwinFx) bool {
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

func (x *Install) buildKwinFx(ctx context.Context, r Reporter, f kwinFx) bool {
	if f.repo == "" {
		return x.buildOwnKwinFx(ctx, r, f)
	}
	dir := filepath.Join(x.Work, f.dir)
	build := filepath.Join(dir, "build")
	os.RemoveAll(dir)
	if x.Sys.Run(ctx, sub{r, 0, 0.15}, parseGit, "git", "clone", "--progress", "--single-branch", "--depth", "1", f.repo, dir) != nil {
		return false
	}
	if x.Sys.Run(ctx, sub{r, 0.15, 0.25}, nil, "cmake", "-S", dir, "-B", build,
		"-DCMAKE_INSTALL_PREFIX=/usr", "-DCMAKE_BUILD_TYPE=Release") != nil {
		return false
	}
	if x.Sys.Run(ctx, sub{r, 0.25, 0.9}, parseCmake, "cmake", "--build", build, "-j", strconv.Itoa(runtime.NumCPU())) != nil {
		return false
	}
	if x.Sys.Run(ctx, sub{r, 0.9, 1}, nil, "sudo", "-n", "cmake", "--install", build) != nil {
		return false
	}
	// what it put where, for Uninstall
	if b, err := os.ReadFile(filepath.Join(build, "install_manifest.txt")); err == nil {
		os.MkdirAll(filepath.Dir(x.kwinFxManifest(f.id)), 0o755)
		os.WriteFile(x.kwinFxManifest(f.id), b, 0o644)
	}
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
			r.Warn("the blur, the screen transition and the rounded corners need KWin's development files (kwin-dev), which " + x.Sys.Distro + " does not have: skipped")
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
			r.Warn(f.name + " did not build for this KWin (see the log): KWin's own " + map[string]string{"flamingo_glass": "blur stays (Settings' Blur and Liquid Glass do nothing on Plasma)", "flamingo_transition": "a style's change and a layout's come without the fade (a layout's: the screen dark a moment)", "kwin4_effect_shapecorners": "square bottom corners stay"}[f.id])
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
		// Rounded Corners leaves the shell's own surfaces alone (pleamar's
		// window class: the bar, the flyouts, the OSDs are full-monitor
		// layer surfaces, and rounding them cut the screen's corners):
		// "pleamar" added to its Exclusions, the user's own kept
		if kwinFxPresent("kwin4_effect_shapecorners") {
			old, hadKey := kread("Round-Corners", "Exclusions")
			if want := listWith(old, "pleamar"); want != old && kwrite("Round-Corners", "Exclusions", want) && !st.knows("kwinrc", "Round-Corners", "Exclusions") {
				st.Keys = append(st.Keys, kwinKey{Group: "Round-Corners", Key: "Exclusions", Had: hadKey, Old: old})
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
		r.Ok("the blur and Liquid Glass (Flamingo Glass) and the rounded corners (Rounded Corners) are KWin's effects")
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
		"manifests=" + filepath.Dir(x.kwinFxManifest("x")),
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
	for _, f := range append(append([]kwinFx{}, kwinFxs...), kwinFxLegacy...) {
		m := x.kwinFxManifest(f.id)
		b, err := os.ReadFile(m)
		if err != nil {
			continue
		}
		var files []string
		for _, l := range strings.Split(string(b), "\n") {
			if l = strings.TrimSpace(l); strings.HasPrefix(l, "/usr/") && !strings.Contains(l, "..") {
				files = append(files, l)
			}
		}
		if len(files) > 0 && exec.Command("sudo", append([]string{"-n", "rm", "-f", "--"}, files...)...).Run() != nil {
			r.Warn(f.name + " is off but still installed: sudo xargs rm -f < " + tilde(m))
			continue
		}
		_ = os.Remove(m)
	}
}

// listWith: a KConfig list (comma-separated) with item in it, as it was
// when it already has it
func listWith(list, item string) string {
	var out []string
	for _, e := range strings.Split(list, ",") {
		if e = strings.TrimSpace(e); e != "" {
			if e == item {
				return list
			}
			out = append(out, e)
		}
	}
	return strings.Join(append(out, item), ",")
}
