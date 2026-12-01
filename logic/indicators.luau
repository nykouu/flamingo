-- The keyboard and accessibility indicators' logic
-- (parts/topbar/indicators.plm): the input sources pleamar-wm started with
-- and which one is in use (tools/input-sources.py), and GNOME's a11y keys.
return function()
	local home = sys.ask("env", "HOME") or ""
	local TOOLS = home .. "/.config/pleamar/wm/tools/"
	local shorts = {}

	local function show_short()
		text["kb.short"] = shorts[(tonumber(fact["kb.cur"]) or 0) + 1] or ""
	end
	run("python3", { TOOLS .. "input-sources.py", "list" }, function(out, code)
		if code ~= 0 then return end
		local lines = {}
		for l in (out or ""):gmatch("[^\n]+") do lines[#lines + 1] = l end
		local rows = {}
		for i = 3, #lines do
			local s, n = lines[i]:match("^([^\t]*)\t(.*)$")
			if s then
				rows[#rows + 1] = { short = s, name = n }
				shorts[#shorts + 1] = s
			end
		end
		model["kbsrc"] = rows
		fact["kb.cur"] = tonumber(lines[2]) or 0
		show_short()
	end)
	on("fact:kb.cur", show_short)
	on("kb.save", function(n)
		run("python3", { TOOLS .. "input-sources.py", "set", tostring(n) }, function() end)
	end)
	run("python3", { "-c", "import shutil; print(1 if shutil.which('tecla') else 0)" }, function(out)
		fact["kb.has_tecla"] = (out or ""):match("1") ~= nil
	end)
	on("kb.show", function()
		run("python3", { "-c", "import subprocess as s; s.Popen(['tecla'], start_new_session=True, stdout=s.DEVNULL, stderr=s.DEVNULL)" }, function() end)
	end)

	-- accessibility
	local function bool(out) return (out or ""):match("true") ~= nil end
	local function read_a11y()
		run("gsettings", { "get", "org.gnome.desktop.a11y", "always-show-universal-access-status" }, function(o) fact["ax.always"] = bool(o) end)
		run("gsettings", { "get", "org.gnome.desktop.a11y.interface", "high-contrast" }, function(o) fact["ax.hc"] = bool(o) end)
		run("gsettings", { "get", "org.gnome.desktop.interface", "text-scaling-factor" }, function(o)
			fact["ax.large"] = (tonumber((o or ""):match("[%d%.]+")) or 1) > 1.0
		end)
		run("gsettings", { "get", "org.gnome.desktop.a11y.applications", "screen-reader-enabled" }, function(o) fact["ax.sr"] = bool(o) end)
	end
	read_a11y()
	run("python3", { "-c", "import shutil; print(1 if shutil.which('orca') else 0)" }, function(out)
		fact["ax.has_sr"] = (out or ""):match("1") ~= nil
	end)
	-- told of changes made elsewhere (Settings, gsettings): one monitor each
	for _, schema in ipairs({ "org.gnome.desktop.a11y", "org.gnome.desktop.a11y.interface", "org.gnome.desktop.a11y.applications" }) do
		pcall(spawn, "gsettings", { "monitor", schema }, function() read_a11y() end, function() end)
	end
	pcall(spawn, "gsettings", { "monitor", "org.gnome.desktop.interface", "text-scaling-factor" }, function() read_a11y() end, function() end)

	on("ax.toggle", function(k)
		k = tonumber(k) or -1
		if k == 0 then
			run("gsettings", { "set", "org.gnome.desktop.a11y.interface", "high-contrast", tostring(not fact["ax.hc"]) }, function() read_a11y() end)
		elseif k == 1 then
			-- accessibility.js: DPI_FACTOR_LARGE 1.25
			run("gsettings", { "set", "org.gnome.desktop.interface", "text-scaling-factor", fact["ax.large"] and "1.0" or "1.25" }, function() read_a11y() end)
		elseif k == 2 then
			local on = not fact["ax.sr"]
			run("gsettings", { "set", "org.gnome.desktop.a11y.applications", "screen-reader-enabled", tostring(on) }, function() read_a11y() end)
			-- gnome-session starts Orca from that key; here the shell does
			run("python3", { "-c", on and "import subprocess as s; s.Popen(['orca', '--replace'], start_new_session=True, stdout=s.DEVNULL, stderr=s.DEVNULL)" or "import subprocess as s; s.run(['pkill', '-x', 'orca'])" }, function() end)
		end
	end)
end
