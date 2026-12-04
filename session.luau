-- Flamingo's logic. It only reports facts and texts; the scene draws.
require("logic/clock")({ weekday = false, date = true, h24 = true, seconds = false })
require("logic/quicksettings")()
require("logic/notifications")()
require("logic/apps")()
require("logic/lock")({ h24 = true })
require("logic/polkit")()
require("logic/wm")()
require("logic/prefs")()
require("logic/osd")()
require("logic/power")()
require("logic/switcher")()
require("logic/keyhold")()
require("logic/tray")()
require("logic/wallvideo")()
require("logic/transition")()
require("logic/startmenu")()
require("logic/rundialog")()
require("logic/indicators")()
require("logic/qsmore")()
require("logic/displaychange")()
require("logic/desktop")()
require("logic/immersive")()
require("logic/lenswall")()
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
	for _, start in ipairs(later) do start() end
end)
