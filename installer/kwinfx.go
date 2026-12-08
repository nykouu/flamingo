package main

// Flamingo Plasma's blur and rounded corners: two KWin effects by others,
// built here from their sources against the KWin installed (a KWin C++
// effect only loads in the KWin version it was built for), and built again
// by `flamingo update` once KWin has changed.
//
//   Better Blur DX (xarblu/kwin-effects-better-blur-dx, GPL): KWin's blur
//   with force blur and refraction, in KWin's own blur's place. The shell
//   turns its force blur on for Settings › Appearance › Effect (Blur, Liquid
//   Glass), and Effect's cog opens its settings (logic/litewin.luau,
//   settings/appearance.luau).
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
	"context"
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
	repo string
	dir  string // its folder in the work folder
}

var kwinFxs = []kwinFx{
	{"better_blur_dx", "Better Blur DX", "https://github.com/xarblu/kwin-effects-better-blur-dx", "kwin-effects-better-blur-dx"},
	{"kwin4_effect_shapecorners", "Rounded Corners", "https://github.com/matinlotfali/KDE-Rounded-Corners", "KDE-Rounded-Corners"},
}

// once one of them is in place: it on, and KWin's own blur off in Better
// Blur DX's place (both would blur a window twice)
var kwinFxKeys = map[string][][3]string{
	"better_blur_dx": {
		{"Plugins", "blurEnabled", "false"},
		{"Plugins", "better_blur_dxEnabled", "true"},
	},
	"kwin4_effect_shapecorners": {
		{"Plugins", "kwin4_effect_shapecornersEnabled", "true"},
	},
}

// their first settings, as Flamingo Desktop looks (parts/wm/windows.plm)
var kwinFxKeysOnce = map[string][][4]string{
	"better_blur_dx": {
		// GNOME's blur has no grain; the window's corners (Rounded Corners'
		// 15 px) are the blur's; only the windows that ask are blurred until
		// Settings › Appearance › Effect says otherwise (the shell writes
		// BlurNonMatching, BlurDecorations and, choosing Liquid Glass, the
		// refraction)
		{"kwinrc", "Effect-better-blur-dx", "BlurStrength", "7"},
		{"kwinrc", "Effect-better-blur-dx", "NoiseStrength", "0"},
		{"kwinrc", "Effect-better-blur-dx", "CornerRadius", "15"},
		{"kwinrc", "Effect-better-blur-dx", "BlurMatching", "false"},
		{"kwinrc", "Effect-better-blur-dx", "BlurNonMatching", "false"},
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

// the build's packages: both projects' lists (their READMEs), for Wayland
func (s *System) pkgsKwinFxBuild() []string {
	switch s.Family {
	case "arch":
		return strings.Fields("base-devel git cmake extra-cmake-modules qt6-tools kwin vulkan-headers")
	case "fedora":
		return strings.Fields("git cmake extra-cmake-modules gcc-c++ kwin-devel kf6-kconfigwidgets-devel kf6-kcmutils-devel kf6-ki18n-devel kf6-kwindowsystem-devel kf6-knotifications-devel kf6-kio-devel kf6-kcrash-devel kf6-kguiaddons-devel kf6-kglobalaccel-devel kf6-kdeclarative-devel kdecoration-devel plasma-workspace-devel libplasma-devel qt6-qtbase-devel qt6-qtbase-private-devel libepoxy-devel wayland-devel libdrm-devel")
	case "suse":
		return strings.Fields("git cmake-full gcc-c++ kf6-extra-cmake-modules kwin6-devel kf6-kconfigwidgets-devel kf6-kcmutils-devel kf6-kwindowsystem-devel kf6-ki18n-devel kf6-kguiaddons-devel kf6-kcrash-devel kf6-kglobalaccel-devel kf6-kio-devel kf6-kservice-devel kf6-knotifications-devel qt6-quick-devel qt6-core-private-devel qt6-tools-devel libepoxy-devel")
	case "debian":
		return strings.Fields("git cmake g++ extra-cmake-modules qt6-tools-dev qt6-base-private-dev qt6-base-dev-tools kwin-dev libkf6configwidgets-dev libkf6kcmutils-dev gettext libkf6crash-dev libkf6globalaccel-dev libkf6kio-dev libkf6service-dev libkf6notifications-dev libkdecorations3-dev libdrm-dev libxcb-composite0-dev libxcb-randr0-dev libxcb-shm0-dev libxcb-res0-dev libxcb-sync-dev")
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
func kwinFxPresent(id string) bool {
	for _, g := range []string{"/usr/lib*/qt6/plugins/kwin/effects/plugins/", "/usr/lib/*/qt6/plugins/kwin/effects/plugins/"} {
		if m, _ := filepath.Glob(g + id + ".so"); len(m) > 0 {
			return true
		}
	}
	return false
}

func (x *Install) kwinFxManifest(id string) string {
	return filepath.Join(x.XConf, "flamingo", "kwinfx", id+".manifest")
}

// kwinFxOutdated: one of them is missing, or was built for another KWin
// (`flamingo update` asks for sudo then)
func kwinFxOutdated(x *Install) bool {
	if !plasmaInstalled(x) || !hasPlasma() {
		return false
	}
	st, _ := x.readPlasmaState()
	v := kwinVersion()
	for _, f := range kwinFxs {
		if !kwinFxPresent(f.id) || (st.Fx[f.id] != "" && st.Fx[f.id] != v) {
			return true
		}
	}
	return false
}

func (x *Install) buildKwinFx(ctx context.Context, r Reporter, f kwinFx) bool {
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
		if !kwinFxPresent(f.id) || st.Fx[f.id] != v {
			todo = append(todo, f)
		}
	}
	if len(todo) > 0 {
		if x.Sys.Family == "debian" && !x.Sys.pkgAvailable("kwin-dev") {
			r.Warn("the blur and the rounded corners need KWin's development files (kwin-dev), which " + x.Sys.Distro + " does not have: skipped")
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
			r.Warn(f.name + " did not build for this KWin (see the log): KWin's own " + map[string]string{"better_blur_dx": "blur stays", "kwin4_effect_shapecorners": "square bottom corners stay"}[f.id])
			continue
		}
		if st.Fx == nil {
			st.Fx = map[string]string{}
		}
		st.Fx[f.id] = v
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
		kwinReconfigure()
	}
	if err := x.writePlasmaState(st); err != nil {
		r.Warn("could not keep what was changed (" + tilde(x.plasmaStatePath()) + ")")
	}
	switch {
	case built && x.Mode == "update":
		r.Ok("the blur and the rounded corners are built for KWin " + v + ": they load at the next login")
	case built:
		r.Ok("the blur (Better Blur DX) and the rounded corners (Rounded Corners) are KWin's effects")
	}
	return nil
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
	for _, f := range kwinFxs {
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
