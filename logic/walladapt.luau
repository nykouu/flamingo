-- The wallpaper drawn: wall.path's picture itself, or its copy in the
-- theme's colours (Settings › Appearance › Background › Adapt to theme
-- colors; tools/wall-adapt.py, with lutgen). wall.path is never changed for
-- it, nor is GNOME's picture-uri: turned off, the original is simply drawn
-- again.
--
-- wall.path is set from several places (logic/prefs.luau at start,
-- logic/wallvideo.luau, Settings by `say`), and the logic does not hear its
-- own changes: session.luau's bus tells it, with the theme's colours (a
-- theme chosen in Settings, or Dark Style switching its variant). Settings
-- says wall.adapt when the option changes.
return function(bus)
	local home = sys.ask("env", "HOME") or ""
	local TOOL = home .. "/.config/pleamar/wm/tools/wall-adapt.py"
	local last, gen = nil, 0
	-- the slots (wall.s0, wall.s1): the first picture straight in, a later
	-- one in the slot not shown and, once it has had time to be read, the
	-- slot flipped to it (the scene fades); one asked for meanwhile wins
	local sgen = 0
	local function slot(p)
		local cur = tonumber(fact["wall.slot"]) or 0
		if text["wall.s" .. cur] == p then return end
		sgen = sgen + 1
		if (text["wall.s0"] or "") == "" and (text["wall.s1"] or "") == "" then
			text["wall.s0"] = p; fact["wall.slot"] = 0
			return
		end
		local mine, n = sgen, 1 - cur
		text["wall.s" .. n] = p
		after(400, function()
			if mine ~= sgen then return end
			fact["wall.slot"] = n
		end)
	end
	local function key()
		local f = function(n) return tostring(fact[n]) end
		return table.concat({ text["wall.path"] or "", f("th.on"), f("th.dark"), f("th.bg.r"), f("th.bg.g"), f("th.bg.b") }, "|")
	end
	local function update(force)
		local src = text["wall.path"] or ""
		local k = key()
		if not force and k == last then return end
		last = k
		gen = gen + 1
		local mine = gen
		-- nothing drawn yet: the original, unless the copy comes first (one
		-- made already comes at once; a login showed the original's colours
		-- before it, 2026-12-08): after a moment, while a new copy is made
		if (text["wall.shown"] or "") == "" and src ~= "" then
			after(1500, function()
				if mine == gen and (text["wall.shown"] or "") == "" then text["wall.shown"] = src; slot(src); bus.changed("text:wall.shown") end
			end)
		end
		run("python3", { TOOL, "show", src }, function(out, code)
			if mine ~= gen then return end          -- a newer one was asked for
			local p = (out or ""):gsub("%s+$", "")
			if code ~= 0 or p == "" then p = src end
			if text["wall.shown"] ~= p then text["wall.shown"] = p; bus.changed("text:wall.shown") end
			slot(p)
		end)
	end
	update(true)
	bus.heard({ "text:wall.path", "fact:th.on", "fact:th.dark", "fact:th.bg.r", "fact:th.bg.g", "fact:th.bg.b" }, function() update(false) end)
	on("wall.adapt", function() update(true) end)
end
