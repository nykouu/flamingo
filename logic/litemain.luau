-- Flamingo Lite's logic (lite.plm, lite-taskbar.plm): the same modules as
-- the window manager's shell (session.luau), less those that drive
-- pleamar-wm's windows, overview and lock screen, plus Lite's own two:
-- logic/litewin.luau (the desktop's windows, for the taskbar and the dock)
-- and what follows here (the lock, Settings, the layout's entry file).
-- A module that fails to start is said and left out: the rest go on.
return function(opt)
	local bus = require("logic/bus")
	local HOME = sys.ask("env", "HOME") or ""
	local TOOLS = HOME .. "/.config/pleamar/wm/tools/"
	local function start(name, ...)
		local ok, m = pcall(require, "logic/" .. name)
		if not ok then log("lite: logic/" .. name, "did not load:", tostring(m)) return end
		local ok2, err = pcall(m, ...)
		if not ok2 then log("lite: logic/" .. name, "did not start:", tostring(err)) end
	end
	start("clock", { weekday = false, date = true, h24 = true, seconds = false })
	start("quicksettings")
	start("notifications", bus)
	start("apps")
	start("polkit")
	start("prefs", bus)
	start("osd")
	start("power")
	start("tray")
	start("startmenu")
	start("indicators")
	start("qsmore")
	start("endsession")
	start("litewin")
	local later = { "today", "adaptapps", "autoupdate", "searchprov", "walladapt", "clipboard", "pomodoro" }
	local started = false
	on("shown", function()
		if started then return end
		started = true
		for _, n in ipairs(later) do start(n, bus) end
	end)

	-- the wallpaper is Lite's where Plasma's shell was replaced by the
	-- installer (its file of what it changed), or where the user says so
	-- (an empty ~/.config/flamingo/lite-wallpaper): elsewhere the desktop
	-- has its own
	run("sh", { "-c", 'd="${XDG_CONFIG_HOME:-$HOME/.config}/flamingo"; test -e "$d/lite-plasma.json" || test -e "$d/lite-wallpaper"' },
		function(_, code) fact["lite.wall"] = code == 0 end)

	-- Lock (Quick Settings, the start menu): the desktop's own lock screen
	on("lock", function()
		run("loginctl", { "lock-session" }, function(out, code)
			if code ~= 0 then log("lite: lock:", out) end
		end, { errors = true })
	end)
	-- Flamingo Settings on a panel (-1: as it was): started, or told the
	-- panel if it is open (tools/open-settings.py)
	on("st.open", function(page)
		page = tonumber(page) or -1
		local a = { TOOLS .. "open-settings.py" }
		if page >= 0 then a[#a + 1] = tostring(page) end
		run("python3", a, function() end)
	end)
	-- the Taskbar layout has its own entry file (the bottom edge, its room:
	-- tools/lite-entry.py): chosen or left in Settings, Lite starts again as
	-- the other (tools/flamingo-lite.sh)
	on("fact:lay.mode", function(v)
		local tb = (tonumber(v) or 0) == 1
		if tb ~= (opt and opt.taskbar == true) then
			after(400, function() run("sh", { TOOLS .. "flamingo-lite.sh", "restart" }, function() end) end)
		end
	end)
end
