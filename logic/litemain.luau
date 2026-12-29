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
	start("apps", bus)
	start("polkit")
	start("prefs", bus)
	start("osd")
	start("power")
	start("tray")
	start("startmenu")
	start("indicators")
	start("qsmore", bus)
	start("endsession")
	start("gamemode", bus)
	start("caffeine")
	start("litewin", bus)
	start("badges", bus)
	-- The monitors (tools/monitors.py): their order, which is the copies', and
	-- the primary one. The bar's monitor is fixed in the file that runs
	-- (tools/lite-entry.py), so when the primary one changes (System Settings
	-- › Display & Monitor), or its number does (a monitor plugged in or gone),
	-- Lite starts again on the new one, once that has held for a moment.
	-- Never twice in a minute for the same one: a file that could not be
	-- written would start it over and over.
	local mon_gen = 0
	pcall(spawn, "python3", { TOOLS .. "monitors.py", "watch" }, function(line)
		local okj, v = pcall(json.decode, line or "")
		if not okj or type(v) ~= "table" or type(v.names) ~= "table" then return end
		bus.mon_names = v.names
		if bus.place_mons then bus.place_mons() end
		mon_gen = mon_gen + 1
		local mine = mon_gen
		local k = math.floor(tonumber(v.main) or 0)
		local name = tostring(v.names[k + 1] or "")
		after(1500, function()
			if mine ~= mon_gen or k > 3 then return end
			local made = text["lite.rname"] or ""
			if k == (tonumber(fact["lite.rmain"]) or 0) and (made == name or k == 0) then return end
			-- (not from a headless look, .status/look.request: its monitor is
			-- not the desktop's, and flamingo-lite.sh restart stopped the
			-- owner's real shell, 2026-12-28)
			if (sys.ask("env", "PLEAMAR_HEADLESS_PNG") or "") ~= "" then return end
			log("lite: the primary monitor is " .. name .. ": the shell starts again there")
			run("sh", { "-c", [[
f="${XDG_RUNTIME_DIR:-/tmp}/flamingo-lite.main"
[ "$(cat "$f" 2>/dev/null)" = "$1" ] && [ -n "$(find "$f" -mmin -1 2>/dev/null)" ] && exit 0
echo "$1" > "$f"
exec sh "$HOME/.config/pleamar/wm/tools/flamingo-lite.sh" restart]], "sh", k .. " " .. name }, function() end)
		end)
	end)
	-- (greeter: the login screen in your colours and wallpaper, again on
	-- every style change, as in the window manager's shell)
	local later = { "today", "adaptapps", "autoupdate", "greeter", "searchprov", "walladapt", "clipboard", "pomodoro", "autostyle", "lenswall" }
	local started = false
	on("shown", function()
		if started then return end
		started = true
		for _, n in ipairs(later) do start(n, bus) end
	end)

	-- the wallpaper is the shell's where Plasma's own shell was replaced by
	-- the installer (Flamingo Plasma: its file of what it changed), or where
	-- the user says so
	-- (an empty ~/.config/flamingo/lite-wallpaper): elsewhere the desktop
	-- has its own
	run("sh", { "-c", 'd="${XDG_CONFIG_HOME:-$HOME/.config}/flamingo"; test -e "$d/plasma.json" || test -e "$d/lite-wallpaper"' },
		function(_, code)
			fact["lite.wall"] = code == 0
			-- and a video one plays there (logic/wallvideo.luau, as mainline's)
			if code == 0 then start("wallvideo", bus) end
			-- and the desktop icons on it (parts/background/desktop.plm)
			if code == 0 then start("desktop") end
		end)

	-- Quick Settings' Screenshot, Screen Record and Color Picker: the desktop's
	-- own tools (tools/lite-capture.py: Spectacle, the portal's PickColor)
	local CAP = TOOLS .. "lite-capture.py"
	local function capture(what, done)
		run("python3", { CAP, what }, function(out, code)
			if code ~= 0 and (out or ""):match("missing") then log("lite: " .. what .. ":", out) end
			if done then done(out, code) end
		end)
	end
	-- (Screen Record: Flamingo's, logic/screenrec.luau; on Flamingo Plasma
	-- the desktop portal's screen cast, recorded by GStreamer:
	-- tools/screenrec.py; Spectacle where neither can record)
	start("screenrec", { fallback = function() capture("record") end })
	-- (Screenshot and Color Picker: Flamingo's screenshot tool, which falls
	-- back to the same tool itself where the screen cannot be taken)
	start("screenshot", bus, { lite = true })

	-- Log Out (the end-session dialog, parts/modals/endsession.plm es.logout):
	-- the desktop's own, never the shell quitting (it is not the window
	-- manager here). KDE Plasma's ksmserver (org.kde.Shutdown logout: the
	-- programs asked to save and close, then the session ends), else
	-- GNOME's session manager, else logind's own end of the session.
	-- If a program will not close, the session asks (Plasma's "these apps did
	-- not close": Cancel Logout / Log Out Anyway, a notification:
	-- logic/notifications.luau bus.session_ask). Left unanswered 30 s, the
	-- session is ended all the same, logind's way, as Log Out Anyway would
	-- (what that program had not saved is lost); Cancel Logout stops it (the
	-- owner's, 2026-12-22). A logout that goes through ends this logic first.
	-- (the session's id: logind's graphical one of this user when the shell,
	-- a systemd unit, has no XDG_SESSION_ID)
	local END = [[sid="${XDG_SESSION_ID:-}"
[ -n "$sid" ] || sid=$(loginctl show-user "$(id -un)" -p Display --value 2>/dev/null)
[ -n "$sid" ] && loginctl terminate-session "$sid"]]
	local watch
	local function unwatch() if watch then cancel(watch); watch = nil end end
	local function force_later()
		unwatch()
		local asked, held, ticks = nil, 0, 0
		watch = every(1000, function()
			ticks = ticks + 1
			local q = bus.session_ask
			if q then
				if q ~= asked then asked = q; held = 0 end
				held = held + 1
				if held >= 30 then
					unwatch()
					log("lite: log out: still asked after 30 s; ending the session")
					run("sh", { "-c", END }, function(out, code)
						if code ~= 0 then log("lite: ending the session:", out) end
					end, { errors = true })
				end
			elseif asked then
				-- (answered: Cancel Logout, or Log Out Anyway already going)
				unwatch()
			elseif ticks > 120 then
				unwatch()
			end
		end)
	end
	on("es.logout", function()
		run("sh", { "-c", [[
gdbus call --session --dest org.kde.Shutdown --object-path /Shutdown --method org.kde.Shutdown.logout >/dev/null 2>&1 && exit 0
gdbus call --session --dest org.gnome.SessionManager --object-path /org/gnome/SessionManager --method org.gnome.SessionManager.Logout 1 >/dev/null 2>&1 && exit 0
]] .. END }, function(out, code)
			if code ~= 0 then log("lite: log out:", out) end
		end, { errors = true })
		force_later()
	end)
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
	-- the taskbar's room is a fixed number in that file too (its edge,
	-- thickness and autohide, written from settings.conf when Lite starts):
	-- when they change, Lite starts again with the new one, once they have
	-- stayed put a moment (a slider being dragged) and settings.conf has them
	local room_gen = 0
	local function room_changed()
		if not (opt and opt.taskbar == true) then return end
		room_gen = room_gen + 1
		local mine = room_gen
		after(1500, function()
			if mine ~= room_gen then return end
			local ah = tonumber(fact["lay.ah"]) or 0
			local same = (tonumber(fact["lay.tpos"]) or 0) == (tonumber(fact["lite.rpos"]) or 0)
				and ah == (tonumber(fact["lite.rah"]) or 0)
				and (ah ~= 0 or math.floor((tonumber(fact["lay.tbh"]) or 48) + 0.5) == (tonumber(fact["lite.rsize"]) or 48))
			if not same then run("sh", { TOOLS .. "flamingo-lite.sh", "restart" }, function() end) end
		end)
	end
	for _, n in ipairs({ "fact:lay.tpos", "fact:lay.tbh", "fact:lay.ah" }) do on(n, room_changed) end
end
