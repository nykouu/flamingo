-- Automatic Suspend and the power button (parts/power/power.plm): Flamingo's
-- own settings file, whether the machine is on AC, logind's power-key
-- inhibitor, and the suspend itself.
return function()
	local home = sys.ask("env", "HOME") or ""
	local TOOLS = home .. "/.config/pleamar/wm/tools/"
	local DELAYS = { [900] = 0, [1200] = 1, [1500] = 2, [1800] = 3, [2700] = 4, [3600] = 5, [4800] = 6, [5400] = 7, [6000] = 8, [7200] = 9 }
	local BUTTON = { suspend = 0, poweroff = 1, nothing = 2 }

	-- the settings (Settings › Power writes them and tells us at once)
	run("python3", { TOOLS .. "flamingo-conf.py", "get-all" }, function(out, code)
		if code ~= 0 then return end
		local c = {}
		for k, v in (out or ""):gmatch("([%w_.]+)=([^\n]*)") do c[k] = v end
		if c["suspend.battery"] then fact["su.bat_on"] = c["suspend.battery"] == "1" end
		if c["suspend.battery_delay"] then fact["su.bat_k"] = DELAYS[tonumber(c["suspend.battery_delay"]) or 900] or 0 end
		if c["suspend.ac"] then fact["su.ac_on"] = c["suspend.ac"] == "1" end
		if c["suspend.ac_delay"] then fact["su.ac_k"] = DELAYS[tonumber(c["suspend.ac_delay"]) or 900] or 0 end
		if c["power_button"] and BUTTON[c["power_button"]] then fact["pb.action"] = BUTTON[c["power_button"]] end
	end)

	-- on battery or not: asked when the battery service says anything (it
	-- is told when the charger comes or goes, and looks every 20 s)
	local asking = false
	local function ac()
		if asking then return end
		asking = true
		run("python3", { TOOLS .. "ac-online.py" }, function(out)
			asking = false
			fact["su.on_bat"] = (out or ""):match("0") ~= nil
		end)
	end
	sys.watch("battery", function() ac() end)
	ac()

	on("su.now", function()
		local ok, err = pcall(sys.call, "session.suspend")
		if not ok then log("power: suspend failed:", err) end
	end)

	-- the power button is ours while the shell runs
	run("python3", { TOOLS .. "hold-power-key.py" }, function(out, code)
		if code ~= 0 then log("power: logind's power-key inhibitor:", out) end
	end)
end
