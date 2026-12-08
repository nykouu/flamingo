-- Window Effect's wallpaper picture (session.plm `lens = image`): made again
-- from the wallpaper shown whenever it changes (tools/lens-wall.py).
return function(bus)
	local TOOL = (sys.ask("env", "HOME") or "") .. "/.config/pleamar/wm/tools/lens-wall.py"
	local last = nil
	local n = 0
	local cache = sys.ask("env", "XDG_CACHE_HOME") or ""
	if cache == "" then cache = (sys.ask("env", "HOME") or "") .. "/.cache" end
	local function make(p)
		p = p or ""
		if p == "" or p == last then return end
		last = p
		run("python3", { TOOL, p }, function(out, code)
			if code ~= 0 then log("lens wallpaper:", out) return end
			-- the lock screen's blurred copy, made with it (a new name each
			-- time, so the picture is read again)
			n = n + 1
			text["lk.bpic"] = cache .. "/flamingo/lock-blur.png?" .. n
			fact["lk.bok"] = true
			if bus and bus.changed then bus.changed("text:lk.bpic") end
		end)
	end
	-- (wall.shown is written by logic/walladapt.luau, whose writes on()
	-- does not hear: the bus says them)
	bus.heard({ "text:wall.shown" }, function() make(text["wall.shown"]) end)
	make(text["wall.shown"])
end
