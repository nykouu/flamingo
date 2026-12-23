-- The monitors' places (Flamingo Desktop): pleamar gives each monitor's copy
-- of the shell its size, not where it is, so their places come from
-- wlr-output-management (tools/displays.py list, which pleamar-wm offers):
-- mon.n and mon.$s.x/y/w/h in logical pixels, in the copies' order (the
-- built-in display first, then left to right, as pleamar-wm numbers them;
-- parts/layout.plm checks it against the copies' sizes). Read at start and
-- every 20 s (a monitor plugged in or moved; nothing tells the logic).
-- Flamingo Plasma has them from KWin (logic/litewin.luau). Used by the
-- move-to-monitor keys (parts/wm/state.plm) and the Span wallpaper fit
-- (parts/background/background.plm).
-- And the primary one, mon.main (where the top bar, the taskbar and the dock
-- go): Settings › Displays › Primary Display, settings.conf primary_monitor,
-- a name; the first copy when it names none, or a monitor not plugged in
-- (pleamar-wm has no primary of its own: the first was always it, and with
-- two monitors that could be the one the owner does not use first,
-- 2026-12-23).
return function(bus)
	local TOOL = (sys.ask("env", "HOME") or "") .. "/.config/pleamar/wm/tools/displays.py"
	local CONF = (sys.ask("env", "HOME") or "") .. "/.config/pleamar/wm/tools/flamingo-conf.py"
	local last = ""
	local names, primary = {}, ""
	local function set_main()
		local k = 0
		for i, n in ipairs(names) do
			if n == primary and i <= 4 then k = i - 1 end
		end
		if fact["mon.main"] ~= k then fact["mon.main"] = k end
	end
	run("python3", { CONF, "get-all" }, function(out)
		primary = (out or ""):match("primary_monitor=([^\n]*)") or ""
		set_main()
	end)
	-- (Settings says a new one: say wm "text prefs.primary NAME")
	on("text:prefs.primary", function(v)
		primary = v or ""
		set_main()
	end)
	local function read()
		run("python3", { TOOL, "list" }, function(out, code)
			if code ~= 0 then return end
			local ok, l = pcall(json.decode, out or "")
			if not ok or type(l) ~= "table" then return end
			local mons, nm, sca = {}, {}, {}
			for _, d in ipairs(l) do
				if d.enabled and type(d.modes) == "table" then
					local m = d.modes[(tonumber(d.mode) or -1) + 1]
					if m then
						nm[#nm + 1] = tostring(d.name or "")
						local sc = tonumber(d.scale) or 1
						if sc <= 0 then sc = 1 end
						sca[#sca + 1] = sc
						local w, h = (tonumber(m.w) or 0) / sc, (tonumber(m.h) or 0) / sc
						local t = (tonumber(d.transform) or 0) % 2
						if t == 1 then w, h = h, w end
						mons[#mons + 1] = { x = tonumber(d.x) or 0, y = tonumber(d.y) or 0, w = math.floor(w + 0.5), h = math.floor(h + 0.5) }
					end
				end
			end
			names = nm
			-- (each copy's scale, for logic/wm.luau: a Wayland window's
			-- win.N.width is in its buffer's pixels)
			if bus then bus.mon_scale = sca end
			set_main()
			local key = json.encode(mons)
			if key == last then return end
			last = key
			for s = 0, 3 do
				local m = mons[s + 1] or { x = 0, y = 0, w = 0, h = 0 }
				fact["mon." .. s .. ".x"] = m.x
				fact["mon." .. s .. ".y"] = m.y
				fact["mon." .. s .. ".w"] = m.w
				fact["mon." .. s .. ".h"] = m.h
			end
			fact["mon.n"] = math.min(#mons, 4)
		end)
	end
	after(1500, read)
	every(20000, read)
end
