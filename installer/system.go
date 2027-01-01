package main

// The machine: which distribution, its package names, and the commands that
// install, download and build, each one reporting how far along it is.

import (
	"archive/tar"
	"bufio"
	"bytes"
	"compress/gzip"
	"context"
	"fmt"
	"io"
	"net/http"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"strconv"
	"strings"
	"sync"
	"time"
)

type System struct {
	Family     string // arch, fedora, suse, debian, or "" when unknown
	Distro     string // PRETTY_NAME
	ID         string
	VersionID  string // VERSION_ID (Fedora's release number, for its .rpm)
	HasSystemd bool
	Arch       string // uname -m

	aptUpdated bool
	log        *Log
}

func detectSystem(log *Log) *System {
	s := &System{Distro: "unknown", log: log}
	if b, err := os.ReadFile("/etc/os-release"); err == nil {
		kv := map[string]string{}
		for _, l := range strings.Split(string(b), "\n") {
			if k, v, ok := strings.Cut(l, "="); ok {
				kv[k] = strings.Trim(v, `"'`)
			}
		}
		s.ID = kv["ID"]
		s.VersionID = kv["VERSION_ID"]
		if v := kv["PRETTY_NAME"]; v != "" {
			s.Distro = v
		} else if v := kv["NAME"]; v != "" {
			s.Distro = v
		}
		for _, id := range strings.Fields(kv["ID"] + " " + kv["ID_LIKE"]) {
			switch {
			case in(id, "arch", "archlinux", "cachyos", "endeavouros", "manjaro", "garuda"):
				s.Family = "arch"
			case in(id, "fedora", "rhel", "centos", "nobara", "ultramarine"):
				s.Family = "fedora"
			case strings.HasPrefix(id, "opensuse") || in(id, "suse", "sles"):
				s.Family = "suse"
			case in(id, "debian", "ubuntu", "linuxmint", "pop", "elementary", "zorin", "neon"):
				s.Family = "debian"
			}
			if s.Family != "" {
				break
			}
		}
	}
	if s.Family == "" {
		for _, c := range []struct{ cmd, fam string }{{"apt-get", "debian"}, {"zypper", "suse"}, {"dnf", "fedora"}, {"pacman", "arch"}} {
			if have(c.cmd) {
				s.Family = c.fam
				break
			}
		}
	}
	if st, err := os.Stat("/run/systemd/system"); err == nil && st.IsDir() {
		s.HasSystemd = true
	}
	out, _ := exec.Command("uname", "-m").Output()
	s.Arch = strings.TrimSpace(string(out))
	return s
}

func in(s string, list ...string) bool {
	for _, x := range list {
		if s == x {
			return true
		}
	}
	return false
}

func have(cmd string) bool { _, err := exec.LookPath(cmd); return err == nil }

// ── package lists (keep in step with docs/deploy.md §1) ─────────────

// (Evolution Data Server, 2026-12-07: the date menu's events, logic/today.luau
// and tools/today.py, through its GObject introspection. GNOME Online
// Accounts, 2026-12-08: Settings › Online Accounts and the calendars it
// gives Evolution Data Server, goa-daemon and its introspection)
func (s *System) pkgsCore() []string {
	switch s.Family {
	case "arch":
		return strings.Fields(`git curl python python-gobject python-pillow glib2 gsettings-desktop-schemas gdk-pixbuf2
			xorg-xprop networkmanager libpulse util-linux polkit xdg-desktop-portal xdg-desktop-portal-gtk
			xdg-utils fontconfig openssl accountsservice upower iso-codes tzdata xkeyboard-config hwdata
			librsvg ffmpeg pciutils sound-theme-freedesktop adwaita-icon-theme iproute2 nftables
			grim wl-clipboard libnotify wf-recorder gamemode pacman-contrib evolution-data-server kvantum
			gnome-online-accounts`)
	case "fedora":
		return strings.Fields(`git curl python3 python3-gobject python3-pillow glib2 gsettings-desktop-schemas gdk-pixbuf2
			xprop NetworkManager pulseaudio-utils util-linux polkit xdg-desktop-portal xdg-desktop-portal-gtk
			xdg-utils fontconfig openssl accountsservice upower iso-codes tzdata xkeyboard-config hwdata
			librsvg2-tools ffmpeg-free pciutils sound-theme-freedesktop adwaita-icon-theme iproute nftables
			grim wl-clipboard libnotify wf-recorder gamemode evolution-data-server libical-glib kvantum
			gnome-online-accounts`)
	case "suse":
		return strings.Fields(`git curl python3 python3-gobject typelib-1_0-GdkPixbuf-2_0 typelib-1_0-NM-1_0 python3-Pillow glib2-tools
			gsettings-desktop-schemas xprop NetworkManager pulseaudio-utils util-linux polkit xdg-desktop-portal
			xdg-desktop-portal-gtk xdg-utils fontconfig openssl accountsservice upower iso-codes timezone
			xkeyboard-config hwdata rsvg-convert ffmpeg pciutils sound-theme-freedesktop adwaita-icon-theme iproute2 nftables
			grim wl-clipboard libnotify-tools wf-recorder gamemode evolution-data-server typelib-1_0-ECal-2_0
			typelib-1_0-EDataServer-1_2 typelib-1_0-ICalGLib-3_0 kvantum-qt6 gnome-online-accounts typelib-1_0-Goa-1_0`)
	case "debian":
		return strings.Fields(`git curl python3 python3-gi gir1.2-glib-2.0 gir1.2-gdkpixbuf-2.0 python3-pil libglib2.0-bin
			gsettings-desktop-schemas x11-utils network-manager pulseaudio-utils util-linux rfkill polkitd pkexec
			xdg-desktop-portal xdg-desktop-portal-gtk xdg-utils fontconfig openssl accountsservice upower
			iso-codes tzdata xkb-data hwdata librsvg2-bin ffmpeg pciutils sound-theme-freedesktop locales iproute2 nftables
			adwaita-icon-theme grim wl-clipboard libnotify-bin wf-recorder gamemode evolution-data-server gir1.2-ecal-2.0
			gir1.2-edataserver-1.2 gir1.2-ical-3.0 qt6-style-kvantum gnome-online-accounts gir1.2-goa-1.0 gir1.2-nm-1.0`)
	}
	return nil
}

// Flamingo Plasma's KDE Plasma (2026-12-12: a dependency of it, also where
// Plasma is partly installed): its desktop and session, KWin, KScreen (the
// displays; its OSD is masked, Flamingo draws its own), System Settings,
// KWin's Aurorae engine (Flamingo Plasma's title bars, tools/plasma-deco.py,
// its own package since Plasma 6.3) and KRDP (Settings › Remote Desktop
// opens its page on Plasma). Install skips what is installed.
func (s *System) pkgsPlasma() []string {
	switch s.Family {
	case "arch":
		return []string{"plasma-desktop", "plasma-workspace", "kwin", "kscreen", "systemsettings", "aurorae", "krdp"}
	case "fedora":
		return []string{"plasma-desktop", "plasma-workspace", "kwin", "kscreen", "plasma-systemsettings", "aurorae", "krdp"}
	case "suse":
		return []string{"plasma6-desktop", "plasma6-workspace", "kwin6", "kscreen6", "systemsettings6", "aurorae6", "krdp"}
	case "debian":
		return []string{"plasma-desktop", "plasma-workspace", "kwin-wayland", "kscreen", "systemsettings", "kwin-style-aurorae", "krdp"}
	}
	return nil
}

// Flamingo Plasma's screen recording (tools/screenrec.py): the desktop
// portal's screen cast recorded by GStreamer (pipewiresrc; x264enc, else
// VA-API's vah264enc; pulsesrc, matroskamux, opusenc)
func (s *System) pkgsPlasmaRecord() []string {
	switch s.Family {
	case "arch":
		return []string{"xdg-desktop-portal-kde", "gst-plugin-pipewire", "gst-plugins-good", "gst-plugins-bad", "gst-plugins-ugly"}
	case "fedora":
		return []string{"xdg-desktop-portal-kde", "gstreamer1-plugins-good", "gstreamer1-plugins-bad-free", "gstreamer1-plugin-openh264", "pipewire-gstreamer"}
	case "suse":
		return []string{"xdg-desktop-portal-kde6", "gstreamer-plugin-pipewire", "gstreamer-plugins-good", "gstreamer-plugins-bad", "gstreamer-plugins-ugly"}
	case "debian":
		return []string{"xdg-desktop-portal-kde", "gstreamer1.0-pipewire", "gstreamer1.0-plugins-good", "gstreamer1.0-plugins-bad", "gstreamer1.0-plugins-ugly", "gstreamer1.0-tools"}
	}
	return nil
}

// Recommended: the Settings pages that need them hide without them. (Node.js
// and npm: Style Applications › Websites compiles Catppuccin's userstyles.
// Flatpak: Resources, the system monitor on Ctrl+Shift+Esc, from Flathub:
// stepResources.)
func (s *System) pkgsExtra() []string {
	switch s.Family {
	case "arch":
		return []string{"power-profiles-daemon", "bluez", "bluez-utils", "fwupd", "nodejs", "npm", "flatpak"}
	case "fedora":
		p := []string{"bluez", "fwupd", "nodejs", "nodejs-npm", "flatpak"}
		if !have("powerprofilesctl") { // Fedora may have tuned-ppd instead
			p = append(p, "power-profiles-daemon")
		}
		return p
	case "suse":
		return []string{"power-profiles-daemon", "bluez", "fwupd", "nodejs-default", "npm-default", "flatpak"}
	case "debian":
		return []string{"power-profiles-daemon", "bluez", "fwupd", "nodejs", "npm", "flatpak"}
	}
	return nil
}

// The graphics card's VA-API driver, so video wallpapers (pleamar's video
// service, through ffmpeg) decode on the card instead of the processor: by the vendors in
// /sys/class/drm. AMD's comes with Mesa on Arch.
func (s *System) pkgsVideoDecode() []string {
	intel, amd, nvidia := false, false, false
	cards, _ := filepath.Glob("/sys/class/drm/card*/device/vendor")
	for _, c := range cards {
		b, _ := os.ReadFile(c)
		switch strings.TrimSpace(string(b)) {
		case "0x8086":
			intel = true
		case "0x1002":
			amd = true
		case "0x10de":
			nvidia = true
		}
	}
	names := map[string][3]string{ // intel, amd, nvidia
		"arch":   {"intel-media-driver", "", "libva-nvidia-driver"},
		"fedora": {"intel-media-driver", "mesa-va-drivers", "libva-nvidia-driver"},
		"suse":   {"intel-media-driver", "Mesa-libva", "nvidia-vaapi-driver"},
		"debian": {"intel-media-va-driver", "mesa-va-drivers", "nvidia-vaapi-driver"},
	}[s.Family]
	var p []string
	for i, on := range []bool{intel, amd, nvidia} {
		if on && names[i] != "" {
			p = append(p, names[i])
		}
	}
	return p
}

// pleamar's build (its install.sh's own lists, pleamar-wm included)
func (s *System) pkgsPleamarBuild() []string {
	switch s.Family {
	case "arch":
		return strings.Fields("git base-devel pkgconf wayland libxkbcommon pam vulkan-icd-loader clang libinput seatd mesa xorg-xwayland pipewire openssl")
	case "fedora":
		return strings.Fields("git gcc-c++ pkgconf wayland-devel libxkbcommon-devel pam-devel vulkan-loader clang-devel libinput-devel libseat-devel systemd-devel mesa-libgbm-devel xorg-x11-server-Xwayland pipewire-devel openssl-devel")
	case "suse":
		return strings.Fields("git gcc-c++ pkgconf wayland-devel libxkbcommon-devel pam-devel libvulkan1 clang libinput-devel libseat-devel systemd-devel libgbm-devel xwayland libopenssl-devel pipewire-devel")
	case "debian":
		return strings.Fields("git build-essential pkg-config libwayland-dev libxkbcommon-dev libpam0g-dev libvulkan1 clang libclang-dev libinput-dev libseat-dev libudev-dev libgbm-dev xwayland libpipewire-0.3-dev libssl-dev")
	}
	return nil
}

// pleamar alone (install.sh --alone: Flamingo Plasma and Lite, without
// pleamar-wm): its install.sh's first half of each list
func (s *System) pkgsPleamarAlone() []string {
	switch s.Family {
	case "arch":
		return strings.Fields("git base-devel pkgconf wayland libxkbcommon pam vulkan-icd-loader")
	case "fedora":
		return strings.Fields("git gcc-c++ pkgconf wayland-devel libxkbcommon-devel pam-devel vulkan-loader")
	case "suse":
		return strings.Fields("git gcc-c++ pkgconf wayland-devel libxkbcommon-devel pam-devel libvulkan1")
	case "debian":
		return strings.Fields("git build-essential pkg-config libwayland-dev libxkbcommon-dev libpam0g-dev libvulkan1")
	}
	return nil
}

func (s *System) pkgsWalls() []string {
	switch s.Family {
	case "arch":
		return []string{"libjxl", "librsvg"}
	case "fedora":
		return []string{"libjxl-utils", "librsvg2-tools"}
	case "suse":
		return []string{"libjxl-tools", "rsvg-convert"}
	case "debian":
		return []string{"libjxl-tools", "librsvg2-bin"}
	}
	return nil
}

// ── packages ────────────────────────────────────────────────────────

func (s *System) quiet(name string, args ...string) bool {
	cmd := exec.Command(name, args...)
	cmd.Stdin = nil
	return cmd.Run() == nil
}

func (s *System) pkgInstalled(p string) bool {
	switch s.Family {
	case "arch":
		return s.quiet("pacman", "-Qq", p)
	case "fedora", "suse":
		return s.quiet("rpm", "-q", "--whatprovides", p)
	case "debian":
		out, _ := exec.Command("dpkg-query", "-W", "-f=${Status}", p).Output()
		return strings.Contains(string(out), "ok installed")
	}
	return false
}

func (s *System) pkgAvailable(p string) bool {
	switch s.Family {
	case "arch":
		return s.quiet("pacman", "-Si", p) || s.quiet("pacman", "-Sg", p)
	case "fedora":
		if s.quiet("dnf", "-q", "list", "--available", p) {
			return true
		}
		out, _ := exec.Command("dnf", "-q", "repoquery", "--whatprovides", p).Output()
		return len(bytes.TrimSpace(out)) > 0
	case "suse":
		return s.quiet("zypper", "--non-interactive", "-q", "search", "--match-exact", "--provides", p)
	case "debian":
		return s.quiet("apt-cache", "show", p)
	}
	return false
}

// MissingOf: the names not installed yet (no sudo, no network).
func (s *System) MissingOf(pkgs []string) []string {
	var m []string
	for _, p := range pkgs {
		if !s.pkgInstalled(p) {
			m = append(m, p)
		}
	}
	return m
}

// Install installs what is missing of pkgs; names the distribution does not
// have are skipped and said. Progress: checking 0–10 %, downloading 10–50 %,
// installing 50–100 %.
func (s *System) Install(ctx context.Context, r Reporter, pkgs []string) error {
	if s.Family == "" {
		r.Warn("no known package manager: install these yourself: " + strings.Join(pkgs, " "))
		return fmt.Errorf("no package manager")
	}
	if s.Family == "debian" && !s.aptUpdated {
		r.Detail("apt-get update")
		r.Progress(-1)
		if err := s.Run(ctx, r, nil, "sudo", "-n", "apt-get", "update", "-q"); err != nil {
			r.Warn("apt-get update failed")
		}
		s.aptUpdated = true
	}
	var want []string
	for i, p := range pkgs {
		r.Progress(0.1 * float64(i) / float64(len(pkgs)))
		r.Detail("checking " + p)
		if s.pkgInstalled(p) {
			continue
		}
		if s.pkgAvailable(p) {
			want = append(want, p)
		} else {
			r.Warn(fmt.Sprintf("%s has no package «%s»: skipped", s.Distro, p))
		}
	}
	if len(want) == 0 {
		r.Progress(1)
		return nil
	}
	r.Progress(0.1)
	r.Detail("installing " + strings.Join(want, " "))
	s.log.Printf("installing: %s", strings.Join(want, " "))
	var args []string
	parse := parseCount
	switch s.Family {
	case "arch":
		args = append([]string{"-n", "pacman", "-S", "--needed", "--noconfirm"}, want...)
	case "fedora":
		args = append([]string{"-n", "dnf", "install", "-y"}, want...)
	case "suse":
		args = append([]string{"-n", "zypper", "--non-interactive", "install", "--no-recommends"}, want...)
	case "debian":
		args = append([]string{"-n", "env", "DEBIAN_FRONTEND=noninteractive", "apt-get", "install", "-y", "-q",
			"-o", "APT::Status-Fd=1", "-o", "Dpkg::Use-Pty=0"}, want...)
		parse = parseApt
	}
	return s.Run(ctx, r, parse, "sudo", args...)
}

// ── progress from a command's output ────────────────────────────────

// A parser turns one line of output into a fraction (0–1), or -1 for none,
// and the text worth showing ("" keeps the line itself).
type parser func(line string) (float64, string)

var (
	reAptStatus = regexp.MustCompile(`^(dl|pm)status:[^:]*:([0-9.]+):(.*)$`)
	reCount     = regexp.MustCompile(`(\d+)\s*/\s*(\d+)`)
	reInstallPh = regexp.MustCompile(`(?i)install|upgrad|verif|prepar|setting up|unpack|running|cleanup|transaction`)
	reCmake     = regexp.MustCompile(`^\[\s*(\d+)%\]`)
	reGit       = regexp.MustCompile(`(Receiving objects|Resolving deltas):\s+(\d+)%`)
)

func parseApt(line string) (float64, string) {
	m := reAptStatus.FindStringSubmatch(line)
	if m == nil {
		return -1, ""
	}
	pct, _ := strconv.ParseFloat(m[2], 64)
	if m[1] == "dl" {
		return 0.1 + 0.4*pct/100, m[3]
	}
	return 0.5 + 0.5*pct/100, m[3]
}

// pacman "( 3/12) installing x", dnf "[ 3/12] Installing x" / "Installing : x 3/12",
// zypper "(3/12) Installing: x" / "Retrieving: x (3/12)"
func parseCount(line string) (float64, string) {
	m := reCount.FindStringSubmatch(line)
	if m == nil {
		return -1, ""
	}
	n, _ := strconv.Atoi(m[1])
	t, _ := strconv.Atoi(m[2])
	if t <= 0 || n > t || t > 10000 {
		return -1, ""
	}
	f := float64(n) / float64(t)
	if reInstallPh.MatchString(line) {
		return 0.5 + 0.5*f, ""
	}
	return 0.1 + 0.4*f, ""
}

func parseCmake(line string) (float64, string) {
	if m := reCmake.FindStringSubmatch(line); m != nil {
		p, _ := strconv.Atoi(m[1])
		return float64(p) / 100, ""
	}
	return -1, ""
}

func parseGit(line string) (float64, string) {
	if m := reGit.FindStringSubmatch(line); m != nil {
		p, _ := strconv.Atoi(m[2])
		if m[1] == "Receiving objects" {
			return 0.9 * float64(p) / 100, ""
		}
		return 0.9 + 0.1*float64(p)/100, ""
	}
	return -1, ""
}

var reANSI = regexp.MustCompile(`\x1b\[[0-9;?]*[A-Za-z]`)

// Run runs a command with no input, every line of its output going to the log
// and the last one to the screen; parse (if any) turns lines into progress,
// which never goes backwards.
func (s *System) Run(ctx context.Context, r Reporter, parse parser, name string, args ...string) error {
	return s.RunIn(ctx, r, parse, "", nil, name, args...)
}

func (s *System) RunIn(ctx context.Context, r Reporter, parse parser, dir string, env []string, name string, args ...string) error {
	s.log.Printf("$ %s %s", name, strings.Join(args, " "))
	cmd := exec.CommandContext(ctx, name, args...)
	cmd.Dir = dir
	cmd.Env = append(os.Environ(), env...)
	cmd.Stdin = nil // /dev/null: nothing can stop to ask
	pr, pw := io.Pipe()
	cmd.Stdout, cmd.Stderr = pw, pw
	if err := cmd.Start(); err != nil {
		pw.Close()
		return err
	}
	done := make(chan struct{})
	go func() {
		defer close(done)
		best := -1.0
		sc := bufio.NewScanner(pr)
		sc.Buffer(make([]byte, 64*1024), 1024*1024)
		sc.Split(splitCRLF)
		for sc.Scan() {
			line := strings.TrimSpace(reANSI.ReplaceAllString(sc.Text(), ""))
			if line == "" {
				continue
			}
			s.log.Println("  " + line)
			show := line
			if parse != nil {
				if f, txt := parse(line); f >= 0 {
					if txt != "" {
						show = txt
					}
					if f > best {
						best = f
						r.Progress(f)
					}
				} else if strings.HasPrefix(line, "dlstatus:") || strings.HasPrefix(line, "pmstatus:") {
					continue
				}
			}
			r.Detail(show)
		}
	}()
	err := cmd.Wait()
	pw.Close()
	<-done
	if err != nil {
		s.log.Printf("  (%v)", err)
	}
	return err
}

// lines end at \n or \r (git and curl redraw a line with \r)
func splitCRLF(data []byte, atEOF bool) (int, []byte, error) {
	for i, b := range data {
		if b == '\n' || b == '\r' {
			return i + 1, data[:i], nil
		}
	}
	if atEOF && len(data) > 0 {
		return len(data), data, nil
	}
	return 0, nil, nil
}

// ── downloads ───────────────────────────────────────────────────────

// Download fetches url into dest, with progress when the server says the
// size (and the megabytes so far when it does not).
func (s *System) Download(ctx context.Context, r Reporter, url, dest string) (err error) {
	s.log.Printf("download %s → %s", url, dest)
	defer func() {
		if err != nil {
			s.log.Printf("  (%v)", err)
		}
	}()
	req, err := http.NewRequestWithContext(ctx, "GET", url, nil)
	if err != nil {
		return err
	}
	req.Header.Set("User-Agent", "flamingo-installer")
	resp, err := http.DefaultClient.Do(req)
	if err != nil {
		return err
	}
	defer resp.Body.Close()
	if resp.StatusCode != 200 {
		return fmt.Errorf("%s: %s", url, resp.Status)
	}
	if err := os.MkdirAll(filepath.Dir(dest), 0o755); err != nil {
		return err
	}
	f, err := os.Create(dest + ".part")
	if err != nil {
		return err
	}
	total := resp.ContentLength
	var got int64
	buf := make([]byte, 128*1024)
	last := time.Time{}
	for {
		n, rerr := resp.Body.Read(buf)
		if n > 0 {
			if _, werr := f.Write(buf[:n]); werr != nil {
				f.Close()
				return werr
			}
			got += int64(n)
			if time.Since(last) > 80*time.Millisecond {
				last = time.Now()
				if total > 0 {
					r.Progress(float64(got) / float64(total))
					r.Detail(fmt.Sprintf("%s of %s", mb(got), mb(total)))
				} else {
					r.Progress(-1)
					r.Detail(mb(got))
				}
			}
		}
		if rerr == io.EOF {
			break
		}
		if rerr != nil {
			f.Close()
			return rerr
		}
	}
	if err := f.Close(); err != nil {
		return err
	}
	r.Progress(1)
	return os.Rename(dest+".part", dest)
}

func mb(n int64) string { return fmt.Sprintf("%.1f MB", float64(n)/1e6) }

// LatestTag: the tag GitHub's releases/latest redirects to.
func LatestTag(ctx context.Context, releases string) string {
	req, _ := http.NewRequestWithContext(ctx, "HEAD", releases+"/latest", nil)
	c := &http.Client{CheckRedirect: func(*http.Request, []*http.Request) error { return http.ErrUseLastResponse }}
	resp, err := c.Do(req)
	if err != nil {
		return ""
	}
	resp.Body.Close()
	loc := resp.Header.Get("Location")
	if i := strings.LastIndex(loc, "/tag/"); i >= 0 {
		return loc[i+5:]
	}
	return ""
}

// ExtractTarGz unpacks a .tar.gz, dropping the first `strip` path parts.
func ExtractTarGz(path, dest string, strip int) error {
	f, err := os.Open(path)
	if err != nil {
		return err
	}
	defer f.Close()
	gz, err := gzip.NewReader(f)
	if err != nil {
		return err
	}
	tr := tar.NewReader(gz)
	for {
		h, err := tr.Next()
		if err == io.EOF {
			return nil
		}
		if err != nil {
			return err
		}
		parts := strings.Split(strings.TrimPrefix(h.Name, "./"), "/")
		if len(parts) <= strip {
			continue
		}
		rel := filepath.Join(parts[strip:]...)
		if rel == "" || strings.HasPrefix(rel, "..") {
			continue
		}
		target := filepath.Join(dest, rel)
		switch h.Typeflag {
		case tar.TypeDir:
			os.MkdirAll(target, 0o755)
		case tar.TypeReg:
			os.MkdirAll(filepath.Dir(target), 0o755)
			out, err := os.OpenFile(target, os.O_CREATE|os.O_WRONLY|os.O_TRUNC, os.FileMode(h.Mode)&0o777|0o600)
			if err != nil {
				return err
			}
			if _, err := io.Copy(out, tr); err != nil {
				out.Close()
				return err
			}
			out.Close()
		}
	}
}

// ── config files ────────────────────────────────────────────────────

// IniSet sets key=value in an ini file's [section], changing only that line.
// IniGet: one key of an ini file ("" when it has none)
func IniGet(file, section, key string) string {
	b, _ := os.ReadFile(file)
	cur := ""
	for _, l := range strings.Split(string(b), "\n") {
		t := strings.TrimSpace(l)
		if strings.HasPrefix(t, "[") && strings.HasSuffix(t, "]") {
			cur = t[1 : len(t)-1]
		} else if cur == section {
			if kv := strings.SplitN(t, "=", 2); len(kv) == 2 && strings.TrimSpace(kv[0]) == key {
				return strings.TrimSpace(kv[1])
			}
		}
	}
	return ""
}

func IniSet(file, section, key, value string) error {
	os.MkdirAll(filepath.Dir(file), 0o755)
	b, _ := os.ReadFile(file)
	var out []string
	cur, done, seen := "", false, false
	lines := strings.Split(strings.TrimRight(string(b), "\n"), "\n")
	if len(b) == 0 {
		lines = nil
	}
	for _, l := range lines {
		t := strings.TrimSpace(l)
		if strings.HasPrefix(t, "[") && strings.HasSuffix(t, "]") {
			if cur == section && !done {
				out = append(out, key+"="+value)
				done = true
			}
			cur = t[1 : len(t)-1]
			seen = seen || cur == section
		} else if cur == section && strings.TrimSpace(strings.SplitN(t, "=", 2)[0]) == key {
			if !done {
				out = append(out, key+"="+value)
				done = true
			}
			continue
		}
		out = append(out, l)
	}
	if !done {
		if !seen {
			out = append(out, "", "["+section+"]")
		}
		out = append(out, key+"="+value)
	}
	text := strings.TrimLeft(strings.Join(out, "\n"), "\n") + "\n"
	return os.WriteFile(file, []byte(text), 0o644)
}

// ── the log ─────────────────────────────────────────────────────────

type Log struct {
	mu   sync.Mutex
	f    *os.File
	Path string
}

func openLog(path string) *Log {
	os.MkdirAll(filepath.Dir(path), 0o755)
	f, err := os.OpenFile(path, os.O_CREATE|os.O_WRONLY|os.O_APPEND, 0o644)
	if err != nil {
		f = nil
	}
	l := &Log{f: f, Path: path}
	l.Printf("──── flamingo installer %s", time.Now().Format(time.RFC3339))
	return l
}

func (l *Log) Println(s string) {
	if l == nil || l.f == nil {
		return
	}
	l.mu.Lock()
	defer l.mu.Unlock()
	fmt.Fprintln(l.f, s)
}

func (l *Log) Printf(f string, a ...any) { l.Println(fmt.Sprintf(f, a...)) }
