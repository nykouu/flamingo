-- The app switcher's list (parts/wm/switcher.plm): one row per program, most
-- recently used first, as gnome-shell's AppSwitcherPopup orders them (by its
-- most recent window). Recency is the window manager's stacking stamp
-- (wm.stamp.N: raised later, higher). Settings › Multitasking › App
-- Switching: all workspaces, or the current one only (Flamingo's own
-- app_switch_current_workspace; org.gnome.shell is not installed).
return function()
	local home = sys.ask("env", "HOME") or ""
	local CONF = home .. "/.config/pleamar/wm/tools/flamingo-conf.py"
	local names = {} -- an app id or class, lower case -> its name
	sys.watch("apps", function(list)
		names = {}
		for _, a in ipairs(list or {}) do
			local n = a.local_name or a.name
			if n and a.id then names[a.id:lower()] = n end
			if n and a.wmclass and a.wmclass ~= "" then names[a.wmclass:lower()] = names[a.wmclass:lower()] or n end
		end
	end)
	local function nice(app)
		local n = names[(app or ""):lower()]
		if n then return n end
		-- org.gnome.Nautilus -> Nautilus; steam_app_620 -> steam_app_620
		local last = (app or ""):match("([^%.]+)$") or app or ""
		return (last:gsub("^%l", string.upper))
	end
	local current_only = false
	local function read_conf()
		run("python3", { CONF, "get-all" }, function(out, code)
			if code ~= 0 then return end
			current_only = (out or ""):match("app_switch_current_workspace=1") ~= nil
			fact["ui.sw_here"] = current_only
		end)
	end
	read_conf()
	-- Settings › Multitasking › App Switching: the choice itself ("1" the
	-- current workspace only, "0" all of them). (The value is the message: a
	-- fixed "reload" word was heard once only, as the logic clearing it does
	-- not reach the scene, so the same word again was no change.)
	on("text:sw.here", function(v)
		if v == "1" then current_only = true elseif v == "0" then current_only = false end
		fact["ui.sw_here"] = current_only
	end)

	local function now(kind, name)
		local ok, v = pcall(function() return (kind == "text" and text or fact)[name] end)
		return ok and v or nil
	end
	local shown = {} -- the rows, each { w = the window, wins = its windows }
	local placed = {} -- the chosen app's windows, by place: slots
	-- the chosen app's windows, most recent first, for the previews
	-- the redesigned switcher's title pill: the chosen window's title
	local function title_of(slot)
		local t = slot and now("text", "win." .. slot .. ".title") or ""
		text["sw.ttl"] = t or ""
	end
	local function place(k)
		placed = {}
		local g = shown[k + 1]
		title_of(g and g.w)
		local pos = {}
		if g and g.wins then
			table.sort(g.wins, function(a, b) return a.stamp > b.stamp end)
			for p, w in ipairs(g.wins) do placed[p] = w.slot; pos[w.slot] = p - 1 end
		end
		for j = 0, 15 do fact["sw.tpos." .. j] = pos[j] or -1 end
		fact["sw.tn"] = #placed
		fact["sw.multi"] = #placed > 1
	end
	on("sw.build", function()
		local here = tonumber(now("fact", "win.shown.0")) or 1
		local groups, order = {}, {}
		for i = 0, 15 do
			-- (not a window put aside)
			if now("fact", "win." .. i .. ".open") == true and now("fact", "win." .. i .. ".aside") ~= true then
				local app = now("text", "win." .. i .. ".app") or ""
				local ws = tonumber(now("fact", "win." .. i .. ".workspace")) or 1
				if not current_only or ws == here then
					local key = app:lower()
					local stamp = tonumber(now("fact", "wm.stamp." .. i)) or 0
					local g = groups[key]
					if not g then
						g = { app = app, w = i, stamp = stamp, count = 0 }
						groups[key] = g
						order[#order + 1] = g
					end
					g.count = g.count + 1
					g.wins = g.wins or {}
					table.insert(g.wins, { slot = i, stamp = stamp })
					if stamp > g.stamp then g.stamp = stamp; g.w = i end
				end
			end
		end
		table.sort(order, function(a, b) return a.stamp > b.stamp end)
		shown = {}
		local rows = {}
		for k, g in ipairs(order) do
			if k > 16 then break end
			shown[k] = g
			local nm = now("text", "wm.nm." .. g.w) or ""
			rows[k] = { name = (nm ~= "" and nm) or nice(g.app), icon = now("text", "wm.ic." .. g.w) or "", multi = g.count > 1 }
		end
		model["sw.apps"] = rows
		-- the redesigned switcher (parts/wm/switcher-dream.plm): each window's
		-- cell (its app's row) and place in the app's stack, most recent in
		-- front: sw.dd 0 alone, 1 in front of others, 2 and 3 behind, -1 not shown
		local dc, dd = {}, {}
		for k, g in ipairs(shown) do
			table.sort(g.wins, function(a, b) return a.stamp > b.stamp end)
			for p, w in ipairs(g.wins) do
				dc[w.slot] = k - 1
				dd[w.slot] = (p == 1 and (#g.wins > 1 and 1 or 0)) or (p <= 3 and p) or -1
			end
		end
		for j = 0, 15 do
			fact["sw.dc." .. j] = dc[j] or -1
			fact["sw.dd." .. j] = dd[j] or -1
		end
		local sel = tonumber(now("fact", "sw.sel")) or 1
		local n = #shown
		place(n < 1 and 0 or (sel < 0 and n - 1 or math.min(sel, n - 1)))
	end)
	on("sw.app", function(k) place(tonumber(k) or 0) end)
	on("sw.win", function(p)
		p = tonumber(p) or -1
		if p >= 0 and placed[p + 1] then title_of(placed[p + 1]) end
	end)
	on("sw.pick", function(k)
		local g = shown[(tonumber(k) or -1) + 1]
		if not g then return end
		-- a window chosen among the previews, else the app's most recent
		local p = tonumber(now("fact", "sw.wsel")) or -1
		if p >= 0 and placed[p + 1] then fact["sw.target"] = placed[p + 1] else fact["sw.target"] = g.w end
	end)
end
