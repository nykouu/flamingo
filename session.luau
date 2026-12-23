-- Flamingo's logic. It only reports facts and texts; the scene draws.

-- (the bus the modules tell each other through: logic/bus.luau)
local bus = require("logic/bus")
require("logic/clock")({ weekday = false, date = true, h24 = true, seconds = false })
require("logic/quicksettings")()
require("logic/notifications")(bus)
require("logic/apps")()
require("logic/lock")({ h24 = true })
require("logic/polkit")()
require("logic/wm")(bus)
require("logic/prefs")(bus)
require("logic/osd")()
require("logic/power")()
require("logic/switcher")()
require("logic/dockfilter")()
require("logic/badges")(bus)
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
require("logic/gamemode")()
require("logic/caffeine")()
require("logic/monitors")(bus)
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
	require("logic/autostyle"),
}
-- `say wm` back where pleamar-wm left it out (tools/wm-link.py): without it
-- nothing Settings says reaches the shell (some logins, 2026-12-04)
local function wm_link(tries)
	run("python3", { (sys.ask("env", "HOME") or "") .. "/.config/pleamar/wm/tools/wm-link.py" }, function(out, code)
		if out and out:match("made") then log(out) end
		if code ~= 0 and tries > 0 then after(3000, function() wm_link(tries - 1) end) end
	end, { errors = true })
end
local started = false
on("shown", function()
	wm_link(3)
	if started then return end
	started = true
	-- programs' file dialogs: the chosen file manager's (tools/file-picker.py)
	after(10000, function()
		run("python3", { (sys.ask("env", "HOME") or "") .. "/.config/pleamar/wm/tools/file-picker.py", "apply" }, function(out)
			if (out or "") ~= "" then log(out) end
		end, { errors = true })
	end)
	for _, start in ipairs(later) do start(bus) end
end)
