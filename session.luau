-- Flamingo's logic. It only reports facts and texts; the scene draws.

-- What one logic file writes is not told to the others: on("fact:…") hears
-- the scene's changes and Settings' (`say`), not the logic's own. So instead
-- of looking every second or two, a reader says what it follows with
-- bus.heard({ "fact:accent", "text:wall.path", … }, f) and a logic file that
-- writes one of those says so with bus.changed("text:wall.path"). f is called
-- once, 50 ms after the last of a burst (a theme writes forty facts at once).
local bus = {}
do
	local hear = {}
	function bus.heard(names, f)
		local pending = false
		local function soon()
			if pending then return end
			pending = true
			after(50, function() pending = false; f() end)
		end
		for _, n in ipairs(names) do
			hear[n] = hear[n] or {}
			table.insert(hear[n], soon)
			on(n, soon)
		end
	end
	function bus.changed(n)
		for _, g in ipairs(hear[n] or {}) do g() end
	end
end
require("logic/clock")({ weekday = false, date = true, h24 = true, seconds = false })
require("logic/quicksettings")()
require("logic/notifications")(bus)
require("logic/apps")()
require("logic/lock")({ h24 = true })
require("logic/polkit")()
require("logic/wm")()
require("logic/prefs")(bus)
require("logic/osd")()
require("logic/power")()
require("logic/switcher")()
require("logic/keyhold")()
require("logic/tray")()
require("logic/wallvideo")(bus)
require("logic/transition")()
require("logic/startmenu")()
require("logic/rundialog")()
require("logic/indicators")()
require("logic/qsmore")()
require("logic/displaychange")()
require("logic/desktop")()
require("logic/immersive")()
require("logic/lenswall")(bus)
require("logic/endsession")()
require("logic/rightup")()
-- What nothing on the first frame needs (menus, the weather, the polls of
-- other programs' settings): started once the shell is on screen, so the
-- login's first frame doesn't share the CPU with their python3 runs. Once:
-- `shown` comes again after each reload of the scene alone.
local later = {
	require("logic/today"),
	require("logic/adaptapps"),
	require("logic/autoupdate"),
	require("logic/greeter"),
	require("logic/searchprov"),
	require("logic/walladapt"),
	require("logic/screenrec"),
	require("logic/clipboard"),
	require("logic/pomodoro"),
	require("logic/screenshot"),
}
local started = false
on("shown", function()
	if started then return end
	started = true
	for _, start in ipairs(later) do start(bus) end
end)
