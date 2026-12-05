-- "Keep these display settings?" (parts/modals/displaychange.plm): the 20
-- seconds, and what each answer does. Revert puts back the configuration
-- before Settings applied its own (tools/displays.py keeps it); Keep writes
-- the monitors to session.conf's `monitor` lines, so the next login starts
-- with them.
return function()
	local home = sys.ask("env", "HOME") or ""
	local TOOL = home .. "/.config/pleamar/wm/tools/displays.py"
	local n = 0
	local function revert()
		run("python3", { TOOL, "revert" }, function(out, code)
			if code ~= 0 then log("displays: revert:", out) end
		end)
	end
	-- the countdown runs only while the dialog is open
	local tick = nil
	local function stop() if tick then cancel(tick); tick = nil end end
	on("fact:dc.open", function(o)
		stop()
		if not o then n = 0; return end
		n = 20; fact["dc.n"] = 20
		tick = every(1000, function()
			if n <= 0 or not fact["dc.open"] then stop(); return end
			n = n - 1
			fact["dc.n"] = n
			if n == 0 then
				stop()
				fact["dc.open"] = false
				revert()
			end
		end)
	end)
	on("dc.revert", function() n = 0; revert() end)
	on("dc.keep", function()
		n = 0
		run("python3", { TOOL, "persist" }, function(out, code)
			if code ~= 0 then log("displays: persist:", out) end
		end)
	end)
end
