-- Appearance › Style › Adapt Applications (tools/adapt-apps.py): the
-- programs that keep colours of their own get the style's again whenever the
-- style, the palette theme or the accent changes. Watched every 2 s with a
-- string compare (as logic/greeter.luau does); run once they have been still
-- for 1.5 s. The tool does nothing while the option is off.
return function()
	local TOOL = (sys.ask("env", "HOME") or "") .. "/.config/pleamar/wm/tools/adapt-apps.py"
	local function key()
		local f = function(n) return tostring(fact[n]) end
		return table.concat({ f("style"), f("accent"), f("th.on"), f("th.dark"), f("th.bg.r"), f("th.bg.g"), f("th.bg.b"),
			f("th.acc.r"), f("th.acc.g"), f("th.acc.b") }, "|")
	end
	local last, gen = key(), 0
	every(2000, function()
		local k = key()
		if k == last then return end
		last = k
		gen = gen + 1
		local mine = gen
		after(1500, function()
			if mine ~= gen then return end
			run("python3", { TOOL, "apply" }, function(out, code)
				if code ~= 0 then log("adapt-apps:", out) end
			end, { errors = true })
		end)
	end)
end
