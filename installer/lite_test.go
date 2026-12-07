package main

// Flamingo Plasma and Flamingo Lite: installed, installed again, and taken
// out, with KDE's tools stood in for by scripts that keep kwinrc in a file
// (so what Uninstall puts back can be read).

import (
	"context"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

const fakeK = `#!/bin/sh
# kreadconfig6 / kwriteconfig6: [group] key lines in $FAKE_KWINRC as group/key=value
# (another --file: a file of that name beside it)
group= key= def= del= val= file=kwinrc
while [ $# -gt 0 ]; do
    case "$1" in
        --file) file=$2; shift ;;
        --group) group=$2; shift ;;
        --key) key=$2; shift ;;
        --default) def=$2; shift ;;
        --delete) del=1 ;;
        *) val=$1 ;;
    esac
    shift
done
[ "$file" = kwinrc ] || FAKE_KWINRC=$(dirname "$FAKE_KWINRC")/$file
touch "$FAKE_KWINRC"
case "$0" in
    *kreadconfig6)
        line=$(grep -F "$group/$key=" "$FAKE_KWINRC" | tail -1)
        if [ -n "$line" ]; then echo "${line#*=}"; else echo "$def"; fi ;;
    *)
        grep -v -F "$group/$key=" "$FAKE_KWINRC" > "$FAKE_KWINRC.new"; mv "$FAKE_KWINRC.new" "$FAKE_KWINRC"
        [ -n "$del" ] || echo "$group/$key=$val" >> "$FAKE_KWINRC" ;;
esac
`

func TestPlasmaAndLite(t *testing.T) {
	dir := t.TempDir()
	bin := filepath.Join(dir, "bin")
	os.MkdirAll(bin, 0o755)
	write := func(name, body string) {
		if err := os.WriteFile(filepath.Join(bin, name), []byte(body), 0o755); err != nil {
			t.Fatal(err)
		}
	}
	write("kreadconfig6", fakeK)
	write("kwriteconfig6", fakeK)
	write("systemctl", "#!/bin/sh\necho \"$@\" >> \"$FAKE_SYSTEMCTL\"\n")
	write("qdbus6", "#!/bin/sh\nexit 0\n")
	write("kwin_wayland", "#!/bin/sh\n")
	write("startplasma-wayland", "#!/bin/sh\n")
	write("sway", "#!/bin/sh\n")
	kwinrc := filepath.Join(dir, "kwinrc")
	t.Setenv("PATH", bin+":"+os.Getenv("PATH"))
	t.Setenv("FAKE_KWINRC", kwinrc)
	t.Setenv("FAKE_SYSTEMCTL", filepath.Join(dir, "systemctl.log"))
	t.Setenv("XDG_CURRENT_DESKTOP", "test")
	// what the user had: Super on Plasma's own launcher, KWin's scale effect off
	os.WriteFile(kwinrc, []byte("ModifierOnlyShortcuts/Meta=org.kde.plasmashell,/PlasmaShell,org.kde.PlasmaShell,activateLauncherMenu\nPlugins/scaleEnabled=false\n"), 0o644)
	before, _ := os.ReadFile(kwinrc)

	x := testInstall(t)
	x.Home = dir
	x.Data = filepath.Join(dir, "share")
	x.XConf = filepath.Join(dir, "config")
	// a Flamingo folder with what the steps look for
	for _, p := range append([]string{"tools"}, kwinPackages...) {
		d := filepath.Join(x.Src, "kwin", filepath.FromSlash(p))
		if p == "tools" {
			d = filepath.Join(x.Src, "tools")
		}
		os.MkdirAll(d, 0o755)
		os.WriteFile(filepath.Join(d, "metadata.json"), []byte("{}"), 0o644)
	}
	os.WriteFile(filepath.Join(x.Src, "lite.plm"), []byte("scene X {}"), 0o644)
	os.WriteFile(filepath.Join(x.Src, "tools", "flamingo-lite.sh"), []byte("#!/bin/sh\n"), 0o755)
	// an effect of the user's own under one of our names is never replaced
	x.C = Choices{"editions": "desktop,plasma,lite"}
	ctx := context.Background()
	r := &plainReporter{x: x}

	if !x.wants("plasma") || !x.wants("lite") || !x.wants("desktop") {
		t.Fatalf("wants: the three were chosen")
	}
	for round := 0; round < 2; round++ { // twice: the second changes nothing more
		if err := stepPlasma(ctx, x, r); err != nil {
			t.Fatal(err)
		}
		if err := stepLite(ctx, x, r); err != nil {
			t.Fatal(err)
		}
	}
	if !plasmaInstalled(x) || !liteInstalled(x) {
		t.Fatalf("installed: plasma %v lite %v", plasmaInstalled(x), liteInstalled(x))
	}
	rc, _ := os.ReadFile(kwinrc)
	for _, want := range []string{"ModifierOnlyShortcuts/Meta=" + metaShortcut, "Plugins/flamingo-overviewEnabled=true",
		"Plugins/flamingo-wmEnabled=true", "Plugins/squashEnabled=false", "Effect-overview/BorderActivate=9",
		"org.kde.kdecoration2/theme=__aurorae__svg__Flamingo-A", "org.kde.kdecoration2/BorderSize=None"} {
		if !strings.Contains(string(rc), want) {
			t.Errorf("kwinrc lacks %s:\n%s", want, rc)
		}
	}
	if b, _ := os.ReadFile(filepath.Join(dir, "kdeglobals")); !strings.Contains(string(b), "WM/activeFont=Adwaita Sans,11,") {
		t.Errorf("the title bars' font was not set:\n%s", b)
	}
	st, _ := x.readPlasmaState()
	if len(st.Links) != len(kwinPackages) || len(st.Masked) != len(plasmaUnits) || len(st.Hidden) != len(plasmaAutostart) {
		t.Errorf("state: %+v", st)
	}
	// (scaleEnabled was false already: not ours to put back)
	for _, k := range st.Keys {
		if k.Key == "scaleEnabled" {
			t.Errorf("a key that was already as wanted was kept as changed")
		}
		if k.Key == "Meta" && (!k.Had || !strings.Contains(k.Old, "activateLauncherMenu")) {
			t.Errorf("Meta's old value was not kept: %+v", k)
		}
	}
	for _, p := range kwinPackages {
		dst := filepath.Join(x.Data, "kwin", filepath.FromSlash(p))
		if to, err := os.Readlink(dst); err != nil || to != filepath.Join(x.Src, "kwin", filepath.FromSlash(p)) {
			t.Errorf("%s is not linked: %v %s", p, err, to)
		}
	}
	lite, _ := os.ReadFile(x.liteAutostart())
	plasma, _ := os.ReadFile(x.plasmaAutostartPath())
	if !strings.Contains(string(lite), "NotShowIn=pleamar;KDE;") || !strings.Contains(string(plasma), "OnlyShowIn=KDE;") {
		t.Errorf("autostart entries:\n%s\n%s", lite, plasma)
	}

	// an update keeps both; the editions are what is installed
	x.Mode, x.C = "update", Choices{}
	if !x.wants("plasma") || !x.wants("lite") {
		t.Errorf("an update forgot an installed edition")
	}

	// Uninstall Flamingo Lite alone: Plasma's stays
	x.Mode = "uninstall-lite"
	if err := stepUninstallShells(ctx, x, r); err != nil {
		t.Fatal(err)
	}
	if liteInstalled(x) || !plasmaInstalled(x) {
		t.Fatalf("after uninstall-lite: lite %v plasma %v", liteInstalled(x), plasmaInstalled(x))
	}
	// Uninstall the rest: kwinrc as it was, nothing of ours left
	x.Mode = "uninstall-shells"
	if err := stepUninstallShells(ctx, x, r); err != nil {
		t.Fatal(err)
	}
	if plasmaInstalled(x) {
		t.Fatalf("Flamingo Plasma is still installed")
	}
	after, _ := os.ReadFile(kwinrc)
	sorted := func(b []byte) string {
		l := strings.Split(strings.TrimSpace(string(b)), "\n")
		for i := range l {
			for j := i + 1; j < len(l); j++ {
				if l[j] < l[i] {
					l[i], l[j] = l[j], l[i]
				}
			}
		}
		return strings.Join(l, "\n")
	}
	if sorted(before) != sorted(after) {
		t.Errorf("kwinrc was not put back:\nbefore:\n%s\nafter:\n%s", before, after)
	}
	// the title bars' font put back: kdeglobals had none
	if b, _ := os.ReadFile(filepath.Join(dir, "kdeglobals")); strings.Contains(string(b), "WM/activeFont") {
		t.Errorf("kdeglobals still has the title bars' font:\n%s", b)
	}
	// Super back to Plasma's launcher (no KWin here: through kglobalshortcutsrc)
	if b, _ := os.ReadFile(filepath.Join(dir, "kglobalshortcutsrc")); !strings.Contains(string(b), "plasmashell/activate application launcher=Meta") {
		t.Errorf("Plasma's launcher did not get Super back:\n%s", b)
	}
	for _, p := range kwinPackages {
		if exists(filepath.Join(x.Data, "kwin", filepath.FromSlash(p))) {
			t.Errorf("%s is still linked", p)
		}
	}
	for _, f := range plasmaAutostart {
		if exists(filepath.Join(x.XConf, "autostart", f)) {
			t.Errorf("%s is still hidden", f)
		}
	}
	log, _ := os.ReadFile(filepath.Join(dir, "systemctl.log"))
	for _, u := range plasmaUnits {
		if !strings.Contains(string(log), "--user mask "+u) || !strings.Contains(string(log), "--user unmask "+u) {
			t.Errorf("%s was not masked and unmasked:\n%s", u, log)
		}
	}
	if strings.Count(string(log), "--user mask ") != len(plasmaUnits) {
		t.Errorf("the second install masked again:\n%s", log)
	}
}
