package main

import (
	"os"
	"path/filepath"
	"testing"
)

// Night Light given back to KWin: what Flamingo replaced is put back, what
// was changed since in System Settings is left, and it is done once.
func TestNightLightGivenBack(t *testing.T) {
	for _, c := range []struct{ name, now, want string }{
		{"as Flamingo left it", "NightColor/Active=true\nNightColor/Mode=Constant\nNightColor/NightTemperature=5150\n",
			"NightColor/Active=true\nNightColor/NightTemperature=3800\n"},
		{"the times set since", "NightColor/Active=false\nNightColor/NightTemperature=4100\n",
			"NightColor/Active=false\nNightColor/NightTemperature=4100\n"},
	} {
		dir := t.TempDir()
		for _, n := range []string{"kreadconfig6", "kwriteconfig6"} {
			os.WriteFile(filepath.Join(dir, n), []byte(fakeK), 0o755)
		}
		rc := filepath.Join(dir, "kwinrc")
		os.WriteFile(rc, []byte(c.now), 0o644)
		t.Setenv("PATH", dir+":"+os.Getenv("PATH"))
		t.Setenv("FAKE_KWINRC", rc)
		st := plasmaState{Keys: []kwinKey{{Group: "Plugins", Key: "slideEnabled"}, {Group: "NightColor", Key: "Active", Had: true, Old: "false"},
			{Group: "NightColor", Key: "Mode"}, {Group: "NightColor", Key: "NightTemperature", Had: true, Old: "3800"}}}
		giveNightLightBack(&st)
		giveNightLightBack(&st)
		if b, _ := os.ReadFile(rc); string(b) != c.want {
			t.Errorf("%s: kwinrc:\n%s\nwanted:\n%s", c.name, b, c.want)
		}
		if len(st.Keys) != 1 || st.Keys[0].Key != "slideEnabled" {
			t.Errorf("%s: keys kept: %+v", c.name, st.Keys)
		}
	}
}
