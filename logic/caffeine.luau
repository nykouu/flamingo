-- Quick Settings › Caffeine (caf.on): the screen kept awake while it is on.
-- The scene's own idle rules wait on caf.on (parts/lock/curtain.plm,
-- parts/power/power.plm); tools/caffeine.py holds the rest of the desktop's
-- inhibitors (Plasma's screen locker and power management, logind's idle)
-- for as long as it runs. Not kept across starts: a reloaded logic finds
-- caf.on as the scene has it and takes the inhibitors again.
return function()
	local home = sys.ask("env", "HOME") or ""
	local TOOL = home .. "/.config/pleamar/wm/tools/caffeine.py"
	local id = nil
	local function hold(on)
		if on and not id then
			local ok, v = pcall(spawn, "python3", { TOOL }, function(line)
				if (line or ""):sub(1, 1) == "#" then log("caffeine:", line) end
			end, function()
				id = nil
			end, { stdin = "open" })
			if ok then id = v else log("caffeine:", tostring(v)) end
		elseif not on and id then
			pcall(write, id, "off\n")
			id = nil
		end
	end
	on("qs.caf_toggle", function()
		local v = fact["caf.on"] ~= true
		fact["caf.on"] = v
		hold(v)
	end)
	hold(fact["caf.on"] == true)
end
