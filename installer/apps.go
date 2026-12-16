package main

// Flamingo's own apps (2026-12-15): Flamingo Files and Flamingo Store, asked
// on the second screen (both chosen to begin with). Each comes from its
// latest GitHub release: the native package when the release has one for
// this system (Arch package, .deb, Fedora or openSUSE Tumbleweed .rpm),
// checked against SHA256SUMS; else, or when it does not install, its
// Flatpak, for the user. Then it is made the default: Flamingo Files for
// folders (and the file picker) and ZIP files, Flamingo Store for app
// links (appstream://) and Flatpak files; and pinned to the dock, the first
// time. `flamingo update` brings each to its newer release (stepAppUpdates).

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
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

type flamingoApp struct {
	Key, Name, Repo, ID string
}

var flamingoApps = []flamingoApp{
	{"files", "Flamingo Files", "nykouu/flamingo-files", "io.github.nykouu.FlamingoFiles"},
	{"store", "Flamingo Store", "nykouu/flamingo-store", "org.flamingo.Store"},
}

func appByKey(k string) flamingoApp {
	for _, a := range flamingoApps {
		if a.Key == k {
			return a
		}
	}
	return flamingoApp{}
}

type relAsset struct {
	Name string `json:"name"`
	URL  string `json:"browser_download_url"`
	API  string `json:"url"`
}

type release struct {
	Tag    string     `json:"tag_name"`
	Assets []relAsset `json:"assets"`
}

// githubToken: a token for a private repository (GH_TOKEN, GITHUB_TOKEN, or
// the GitHub CLI's login), or "" (public repositories need none)
func githubToken() string {
	for _, k := range []string{"GH_TOKEN", "GITHUB_TOKEN"} {
		if v := os.Getenv(k); v != "" {
			return v
		}
	}
	if have("gh") {
		ctx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
		defer cancel()
		if out, err := exec.CommandContext(ctx, "gh", "auth", "token").Output(); err == nil {
			return strings.TrimSpace(string(out))
		}
	}
	return ""
}

func githubGet(ctx context.Context, url, accept, token string) (*http.Response, error) {
	req, err := http.NewRequestWithContext(ctx, "GET", url, nil)
	if err != nil {
		return nil, err
	}
	req.Header.Set("User-Agent", "flamingo-installer")
	req.Header.Set("Accept", accept)
	if token != "" {
		req.Header.Set("Authorization", "Bearer "+token)
	}
	resp, err := http.DefaultClient.Do(req)
	if err != nil {
		return nil, err
	}
	if resp.StatusCode != 200 {
		resp.Body.Close()
		return nil, fmt.Errorf("%s: %s", url, resp.Status)
	}
	return resp, nil
}

func latestRelease(ctx context.Context, repo, token string) (*release, error) {
	resp, err := githubGet(ctx, "https://api.github.com/repos/"+repo+"/releases/latest", "application/vnd.github+json", token)
	if err != nil {
		return nil, err
	}
	defer resp.Body.Close()
	var rel release
	if err := json.NewDecoder(resp.Body).Decode(&rel); err != nil {
		return nil, err
	}
	if rel.Tag == "" {
		return nil, fmt.Errorf("%s has no release", repo)
	}
	return &rel, nil
}

var reFedora = regexp.MustCompile(`\.fc(\d+)\.`)

func regexpFlatpak() *regexp.Regexp { return regexp.MustCompile(`\.flatpak$`) }

// pickAsset: the first asset whose name matches re and is for this CPU (or
// names no CPU); never a source or debug package
func pickAsset(assets []relAsset, re *regexp.Regexp, arch string) (relAsset, bool) {
	mine := []string{"x86_64", "amd64"}
	if arch == "aarch64" || arch == "arm64" {
		mine = []string{"aarch64", "arm64"}
	}
	all := []string{"x86_64", "amd64", "aarch64", "arm64", "i686", "i386", "armhf"}
	for _, a := range assets {
		n := a.Name
		if !re.MatchString(n) || strings.HasSuffix(n, ".src.rpm") || regexp.MustCompile(`-debug(info|source|sym)?[-_]`).MatchString(n) {
			continue
		}
		ok, any := false, false
		for _, w := range mine {
			ok = ok || strings.Contains(n, w)
		}
		for _, w := range all {
			any = any || strings.Contains(n, w)
		}
		if ok || !any {
			return a, true
		}
	}
	return relAsset{}, false
}

// nativeAsset: the release's package for this system, or why there is none
func nativeAsset(s *System, assets []relAsset) (relAsset, string) {
	switch s.Family {
	case "arch":
		if a, ok := pickAsset(assets, regexp.MustCompile(`\.pkg\.tar\.(zst|xz)$`), s.Arch); ok {
			return a, ""
		}
	case "debian":
		if a, ok := pickAsset(assets, regexp.MustCompile(`\.deb$`), s.Arch); ok {
			return a, ""
		}
	case "fedora":
		a, ok := pickAsset(assets, regexp.MustCompile(`\.fc\d+\.[^.]+\.rpm$`), s.Arch)
		if !ok {
			break
		}
		// built on Fedora N: it installs on N and newer
		m := reFedora.FindStringSubmatch(a.Name)
		built, _ := strconv.Atoi(m[1])
		have, _ := strconv.Atoi(strings.SplitN(s.VersionID, ".", 2)[0])
		if have < built {
			return relAsset{}, fmt.Sprintf("its .rpm is for Fedora %d and newer", built)
		}
		return a, ""
	case "suse":
		if s.ID != "opensuse-tumbleweed" && s.ID != "opensuse-slowroll" {
			return relAsset{}, "its .rpm is for openSUSE Tumbleweed"
		}
		if a, ok := pickAsset(assets, regexp.MustCompile(`\.suse\.[^.]+\.rpm$`), s.Arch); ok {
			return a, ""
		}
	}
	return relAsset{}, "no package for " + s.Distro
}

// fetchAsset: an asset to dir, checked against the release's SHA256SUMS
func fetchAsset(ctx context.Context, x *Install, r Reporter, rel *release, a relAsset, token, dir string) (string, error) {
	dest := filepath.Join(dir, a.Name)
	os.MkdirAll(dir, 0o755)
	if token == "" {
		if err := x.Sys.Download(ctx, r, a.URL, dest); err != nil {
			return "", err
		}
	} else {
		// a private repository's assets come from the API, with the token
		resp, err := githubGet(ctx, a.API, "application/octet-stream", token)
		if err != nil {
			return "", err
		}
		f, err := os.Create(dest)
		if err != nil {
			resp.Body.Close()
			return "", err
		}
		_, err = io.Copy(f, resp.Body)
		resp.Body.Close()
		f.Close()
		if err != nil {
			return "", err
		}
	}
	var sums relAsset
	for _, s := range rel.Assets {
		if s.Name == "SHA256SUMS" {
			sums = s
		}
	}
	if sums.Name == "" {
		r.Warn(a.Name + ": the release has no SHA256SUMS, so it was not checked")
		return dest, nil
	}
	url, accept := sums.URL, "application/octet-stream"
	if token != "" {
		url = sums.API
	}
	resp, err := githubGet(ctx, url, accept, token)
	if err != nil {
		return "", err
	}
	body, _ := io.ReadAll(resp.Body)
	resp.Body.Close()
	want := sumFor(string(body), a.Name)
	if want == "" {
		return "", fmt.Errorf("SHA256SUMS does not list %s", a.Name)
	}
	got, err := fileSHA256(dest)
	if err != nil {
		return "", err
	}
	if got != want {
		os.Remove(dest)
		return "", fmt.Errorf("%s does not match its checksum", a.Name)
	}
	return dest, nil
}

// sumFor: the checksum SHA256SUMS gives a file ("HASH  name" or "HASH *name")
func sumFor(sums, name string) string {
	for _, l := range strings.Split(sums, "\n") {
		f := strings.Fields(l)
		if len(f) == 2 && strings.TrimPrefix(f[1], "*") == name {
			return strings.ToLower(f[0])
		}
	}
	return ""
}

func fileSHA256(path string) (string, error) {
	f, err := os.Open(path)
	if err != nil {
		return "", err
	}
	defer f.Close()
	h := sha256.New()
	if _, err := io.Copy(h, f); err != nil {
		return "", err
	}
	return hex.EncodeToString(h.Sum(nil)), nil
}

func installNative(ctx context.Context, x *Install, r Reporter, file string) error {
	switch x.Sys.Family {
	case "arch":
		return x.Sys.Run(ctx, r, parseCount, "sudo", "-n", "pacman", "-U", "--noconfirm", "--needed", file)
	case "debian":
		// built on one Debian or Ubuntu: an older one may lack its libraries
		// (apt says so without installing anything)
		if exec.CommandContext(ctx, "apt-get", "install", "-s", file).Run() != nil {
			return fmt.Errorf("this system's libraries are too old for the .deb")
		}
		return x.Sys.Run(ctx, r, parseApt, "sudo", "-n", "apt-get", "install", "-y", "-o", "APT::Status-Fd=1", file)
	case "fedora":
		return x.Sys.Run(ctx, r, parseCount, "sudo", "-n", "dnf", "install", "-y", file)
	case "suse":
		return x.Sys.Run(ctx, r, parseCount, "sudo", "-n", "zypper", "--non-interactive", "install", "--allow-unsigned-rpm", file)
	}
	return fmt.Errorf("no package manager for %s", x.Sys.Distro)
}

func installFlatpak(ctx context.Context, x *Install, r Reporter, file string) error {
	if !have("flatpak") {
		return fmt.Errorf("Flatpak is not installed")
	}
	// its runtime comes from Flathub
	if err := x.Sys.Run(ctx, r, nil, "flatpak", "remote-add", "--user", "--if-not-exists", "flathub",
		"https://dl.flathub.org/repo/flathub.flatpakrepo"); err != nil {
		return err
	}
	return x.Sys.Run(ctx, r, nil, "flatpak", "install", "--user", "-y", "--noninteractive", "--or-update", file)
}

// the types each app is made the default for, beyond what Settings' row does
var appTypes = map[string][]string{
	"files": {"inode/directory", "application/x-gnome-saved-search", "application/zip", "application/x-zip-compressed"},
	"store": {"x-scheme-handler/appstream", "application/vnd.flatpak", "application/vnd.flatpak.ref"},
}

// makeDefault: as Settings › Apps › Default Apps does (tools/apps-panel.py,
// which also points the file picker at Flamingo Files), and ZIP files with
// xdg-mime; xdg-mime alone where the first cannot run
func makeDefault(ctx context.Context, x *Install, r Reporter, a flamingoApp) {
	desktop := a.ID + ".desktop"
	_ = exec.Command("update-desktop-database", "-q", filepath.Join(x.Data, "applications")).Run()
	panel := filepath.Join(x.Dest, "tools", "apps-panel.py")
	ok := exec.CommandContext(ctx, "python3", panel, "set-default", a.Key, desktop).Run() == nil
	if !have("xdg-mime") {
		if !ok {
			r.Warn(a.Name + " was not made the default (no xdg-mime)")
		}
		return
	}
	types := appTypes[a.Key]
	if ok && a.Key == "files" {
		types = []string{"application/zip", "application/x-zip-compressed"}
	} else if ok {
		return
	}
	if exec.CommandContext(ctx, "xdg-mime", append([]string{"default", desktop}, types...)...).Run() != nil {
		r.Warn(a.Name + " was not made the default (xdg-mime)")
	}
}

// An app that was asked for and could not be installed (GitHub not reached, a
// release not there yet) is remembered, and tried again on every update.
func (x *Install) appPendingPath(key string) string {
	return filepath.Join(x.XConf, "flamingo", "app-pending-"+key)
}

func (x *Install) appPending(key string) bool { return exists(x.appPendingPath(key)) }

func (x *Install) setAppPending(key string, on bool) {
	if !on {
		os.Remove(x.appPendingPath(key))
		return
	}
	os.MkdirAll(filepath.Dir(x.appPendingPath(key)), 0o755)
	os.WriteFile(x.appPendingPath(key), nil, 0o644)
}

// noRelease: why a release could not be read, in words (GitHub says 404 both
// for a private repository and for one with no release)
func noRelease(a flamingoApp, err error, token string) string {
	if strings.HasSuffix(err.Error(), "404 Not Found") {
		if token == "" {
			return a.Name + " was not installed: github.com/" + a.Repo + " is private or has no release yet"
		}
		return a.Name + " was not installed: github.com/" + a.Repo + " has no release yet, or your GitHub login cannot see it"
	}
	return a.Name + " was not installed: GitHub could not be read (" + err.Error() + ")"
}

// installedApp: how an app is here, "native" (the system's package) or
// "flatpak" (the user's), and its version; "" when it is neither (built from
// source by hand: that copy is left to whoever built it)
func installedApp(s *System, a flamingoApp) (kind, version string) {
	pkg := "flamingo-" + a.Key
	out := func(cmd string, args ...string) string {
		if !have(cmd) {
			return ""
		}
		c := exec.Command(cmd, args...)
		c.Env = append(os.Environ(), "LC_ALL=C")
		b, err := c.Output()
		if err != nil {
			return ""
		}
		return string(b)
	}
	switch s.Family {
	case "arch":
		version = pkgVersion(strings.TrimPrefix(strings.TrimSpace(out("pacman", "-Q", pkg)), pkg+" "))
	case "debian":
		if v, ok := strings.CutPrefix(out("dpkg-query", "-W", "-f", "${db:Status-Status} ${Version}", pkg), "installed "); ok {
			version = pkgVersion(v)
		}
	case "fedora", "suse":
		version = pkgVersion(out("rpm", "-q", "--qf", "%{VERSION}", pkg))
	}
	if version != "" {
		return "native", version
	}
	info := out("flatpak", "info", "--user", a.ID)
	if info == "" {
		return "", ""
	}
	for _, l := range strings.Split(info, "\n") {
		if v, ok := strings.CutPrefix(strings.TrimSpace(l), "Version:"); ok {
			version = pkgVersion(v)
		}
	}
	return "flatpak", version
}

// pkgVersion: a package's version without its epoch and its release
// ("1:0.2.2-1" is 0.2.2)
func pkgVersion(v string) string {
	v = strings.TrimSpace(v)
	if _, after, ok := strings.Cut(v, ":"); ok {
		v = after
	}
	v, _, _ = strings.Cut(v, "-")
	return strings.TrimPrefix(v, "v")
}

// appUpdate: one of Flamingo's apps an update has something to do for: one
// that could not be installed before (kind ""), or one with a newer release
type appUpdate struct {
	app        flamingoApp
	kind, have string
	rel        *release
	err        error
}

// appUpdates: looked up once, both at the same time, and GitHub given a few
// seconds (it is asked before the password is)
func (x *Install) appUpdates() []appUpdate {
	x.appsOnce.Do(func() {
		var all []appUpdate
		for _, a := range flamingoApps {
			kind, v := installedApp(x.Sys, a)
			if kind != "" {
				x.setAppPending(a.Key, false)
			} else if !x.appPending(a.Key) {
				continue
			}
			all = append(all, appUpdate{app: a, kind: kind, have: v})
		}
		if len(all) == 0 {
			return
		}
		token := githubToken()
		ctx, cancel := context.WithTimeout(context.Background(), 12*time.Second)
		defer cancel()
		var wg sync.WaitGroup
		for i := range all {
			wg.Add(1)
			go func(u *appUpdate) {
				defer wg.Done()
				u.rel, u.err = latestRelease(ctx, u.app.Repo, token)
			}(&all[i])
		}
		wg.Wait()
		x.apps = all
	})
	return x.apps
}

// due: there is something to install
func (u appUpdate) due() bool {
	if u.err != nil || u.rel == nil {
		return false
	}
	// (a version that cannot be told is brought to the newest)
	return u.kind == "" || u.have == "" || !versionGE(u.have, strings.TrimPrefix(u.rel.Tag, "v"))
}

func (x *Install) appsDue() bool {
	for _, u := range x.appUpdates() {
		if u.due() {
			return true
		}
	}
	return false
}

// stepAppUpdates: `flamingo update`: each app installed brought to its latest
// release the way it was installed. What is the default and what is in the
// dock stay as they are.
func stepAppUpdates(ctx context.Context, x *Install, r Reporter) error {
	us := x.appUpdates()
	for i, u := range us {
		part := sub{r, float64(i) / float64(len(us)), float64(i+1) / float64(len(us))}
		switch {
		case u.kind == "" && x.NoSudo:
			// (left for an update that can ask: its package, not its Flatpak)
			r.Warn(u.app.Name + " is not installed yet: run flamingo update in a terminal (installing it needs your password)")
		case u.kind == "":
			if err := stepFlamingoApp(u.app.Key)(ctx, x, part); err != nil {
				return err
			}
		case u.err != nil:
			r.Warn(u.app.Name + " was not updated: GitHub could not be read (" + u.err.Error() + ")")
		case !u.due():
			r.Ok(u.app.Name + " " + u.have + " is the latest")
		case u.kind == "native" && x.NoSudo:
			r.Warn(u.app.Name + " " + u.rel.Tag + " is out: run flamingo update in a terminal (installing it needs your password)")
		default:
			if err := installRelease(ctx, x, part, u.app, u.rel, githubToken(), u.kind); err != nil {
				r.Warn(u.app.Name + " was not updated: " + err.Error())
				continue
			}
			r.Ok(u.app.Name + " " + orNone(u.have) + " → " + strings.TrimPrefix(u.rel.Tag, "v"))
		}
	}
	return nil
}

// installRelease: a release's native package, or its Flatpak. kind says which
// ("native", "flatpak"); "" the first, and the second where there is none
// for this system or it does not install
func installRelease(ctx context.Context, x *Install, r Reporter, a flamingoApp, rel *release, token, kind string) error {
	dir := filepath.Join(x.Work, "apps", a.Key)
	defer os.RemoveAll(dir)
	if kind != "flatpak" {
		asset, why := nativeAsset(x.Sys, rel.Assets)
		var err error
		if why != "" {
			err = fmt.Errorf("%s", why)
		} else {
			r.Detail(a.Name + " " + rel.Tag + ": " + asset.Name)
			var file string
			file, err = fetchAsset(ctx, x, sub{r, 0, 0.4}, rel, asset, token, dir)
			if err == nil {
				err = installNative(ctx, x, sub{r, 0.4, 0.9}, file)
			}
			if err == nil {
				return nil
			}
		}
		if kind == "native" {
			return err
		}
		if why != "" {
			r.Detail(a.Name + ": " + why + ", its Flatpak instead")
		} else {
			r.Warn(a.Name + "'s package did not install (" + err.Error() + "): its Flatpak instead")
		}
	}
	flat, ok := pickAsset(rel.Assets, regexpFlatpak(), x.Sys.Arch)
	if !ok {
		return fmt.Errorf("%s has no Flatpak for %s", rel.Tag, x.Sys.Arch)
	}
	r.Detail(a.Name + " " + rel.Tag + ": " + flat.Name)
	file, err := fetchAsset(ctx, x, sub{r, 0, 0.4}, rel, flat, token, dir)
	if err != nil {
		return err
	}
	return installFlatpak(ctx, x, sub{r, 0.4, 0.9}, file)
}

// pinApp: in the dock and the taskbar, after the pins already there (the list
// every edition shares: session.conf's dock line). Only when the app is
// installed for the first time: one unpinned since stays so. A shell that is
// running shows it at once.
func pinApp(ctx context.Context, x *Install, r Reporter, a flamingoApp) {
	conf := filepath.Join(x.Dest, "tools", "session-conf.py")
	if out, err := exec.CommandContext(ctx, "python3", conf, "add-dock", a.ID).CombinedOutput(); err != nil {
		x.Log.Printf("add-dock %s: %v %s", a.ID, err, out)
		r.Warn(a.Name + " was not pinned to the dock (right-click it there once it runs: Pin to Dash)")
		return
	}
	if have("pleamar") {
		c, cancel := context.WithTimeout(ctx, 5*time.Second)
		defer cancel()
		_ = exec.CommandContext(c, "pleamar", "--say", "wm", "emit dk.reload").Run()
	}
}

// stepFlamingoApp: one app, asked for: its latest release, made the default,
// and pinned when it was not here before
func stepFlamingoApp(key string) func(context.Context, *Install, Reporter) error {
	return func(ctx context.Context, x *Install, r Reporter) error {
		a := appByKey(key)
		kind, had := installedApp(x.Sys, a)
		token := githubToken()
		r.Detail("the latest release")
		rel, err := latestRelease(ctx, a.Repo, token)
		if err != nil {
			x.setAppPending(a.Key, kind == "")
			r.Warn(noRelease(a, err, token) + "; the next flamingo update tries again")
			return nil
		}
		if (appUpdate{app: a, kind: kind, have: had, rel: rel}).due() {
			if err := installRelease(ctx, x, r, a, rel, token, kind); err != nil {
				x.setAppPending(a.Key, kind == "")
				r.Warn(a.Name + " was not installed: " + err.Error() + "; the next flamingo update tries again")
				return nil
			}
		}
		x.setAppPending(a.Key, false)
		r.Detail("made the default")
		makeDefault(ctx, x, r, a)
		if kind == "" {
			pinApp(ctx, x, r, a)
		}
		r.Ok(a.Name + " " + rel.Tag)
		return nil
	}
}
