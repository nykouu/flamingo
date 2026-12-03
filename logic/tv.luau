-- TV Mode (parts/tv/tv.plm; Quick Settings › TV Mode). Nothing here runs
-- until it is first turned on: only then are the programs listed, their
-- icons found (tools/icon-path.py), the windows counted and the controllers
-- listened to. Turned off, the rows are emptied (their pictures go) and the
-- stick's timer stops.
--   tvf  Favorites: the dash's pinned apps (dk.id.$k, win.dock.0.$k.pinned)
--   tvg  Games: Categories has Game            tva  Apps: the rest, by name
--   tv.wp.N, tv.nw  the open windows' places in Open
--   tv.pick(row · 1000 + column) opens one; -1 opens Settings
-- A controller says what the keys say (tv.k: 0 left, 1 right, 2 up, 3 down,
-- 4 choose (A), 5 back (B, Start), 6 home (Guide)): its buttons as they go
-- down (the gamepad service), its cross and left stick read 16 times a
-- second while the home shows, repeating while held.
return function()
	local home = sys.ask("env", "HOME") or ""
	local TOOLS = home .. "/.config/pleamar/wm/tools/"
	local started, active = false, false
	local apps, icon_file = {}, {}
	local rows = { {}, {}, {} }          -- 1 favourites, 2 games, 3 apps
	local function now(kind, name)
		local ok, v = pcall(function() return (kind == "text" and text or fact)[name] end)
		return ok and v or nil
	end
	local function find_icons(names, done)
		local want = {}
		for _, n in ipairs(names) do if n ~= "" and icon_file[n] == nil then want[#want + 1] = n; icon_file[n] = "" end end
		if #want == 0 then done() return end
		local args = { TOOLS .. "icon-path.py", "128" }
		for _, n in ipairs(want) do args[#args + 1] = n end
		run("python3", args, function(out)
			local i = 0
			for line in ((out or "") .. "\n"):gmatch("([^\n]*)\n") do
				i = i + 1
				if want[i] then icon_file[want[i]] = line end
			end
			done()
		end)
	end
	-- (the list is kept from the start: a watch made later is not told what
	-- is there already. Only the table is kept; nothing is made of it until
	-- TV Mode is on)
	sys.watch("apps", function(l) apps = l or {}; if active then build() end end)
	local function is_game(a)
		local c = a.categories
		if type(c) == "table" then c = table.concat(c, ";") end
		return (";" .. (c or "") .. ";"):find(";Game;", 1, true) ~= nil
	end
	local function show()
		if not active then return end
		for r, m in ipairs({ "tvf", "tvg", "tva" }) do
			local out = {}
			for i, a in ipairs(rows[r]) do
				out[i] = { name = a.local_name or a.name or "", icon = icon_file[a.icon or ""] or "" }
			end
			model[m] = out
		end
	end
	local function build()
		if not active then return end
		local by_id = {}
		for _, a in ipairs(apps) do by_id[(a.id or ""):lower()] = a end
		local fav, games, rest = {}, {}, {}
		local n = math.min(tonumber(now("fact", "win.docks.0")) or 0, 12)
		-- (a pinned item says its name, and its .desktop id only while it has
		-- a window: found by either, then by what its Exec starts)
		local function find(k)
			local id = (now("text", "dk.id." .. k) or ""):lower()
			if id ~= "" and by_id[id] then return by_id[id] end
			local nm = (now("text", "win.dock.0." .. k .. ".name") or ""):lower()
			if nm == "" then return nil end
			for _, a in ipairs(apps) do
				if (a.name or ""):lower() == nm or (a.local_name or ""):lower() == nm then return a end
			end
			for _, a in ipairs(apps) do
				local aid = (a.id or ""):lower():gsub("%.desktop$", "")
				local base = ((a.exec or ""):match("^%S+") or ""):match("([^/]+)$") or ""
				if aid == nm or aid:match("%.([^.]+)$") == nm or base:lower() == nm or (a.wmclass or ""):lower() == nm then return a end
			end
		end
		for k = 0, n - 1 do
			local p = now("fact", "win.dock.0." .. k .. ".pinned")
			local a = find(k)
			if (p == true or p == 1) and a and #fav < 16 then fav[#fav + 1] = a end
		end
		local sorted = {}
		for _, a in ipairs(apps) do if (a.name or "") ~= "" and (a.exec or "") ~= "" then sorted[#sorted + 1] = a end end
		table.sort(sorted, function(x, y) return (x.local_name or x.name):lower() < (y.local_name or y.name):lower() end)
		for _, a in ipairs(sorted) do
			if is_game(a) then
				if #games < 48 then games[#games + 1] = a end
			elseif #rest < 200 then
				rest[#rest + 1] = a
			end
		end
		rows = { fav, games, rest }
		show()                              -- the names at once, the pictures as they are found
		local names = {}
		for _, l in ipairs(rows) do for _, a in ipairs(l) do names[#names + 1] = a.icon or "" end end
		find_icons(names, show)
	end
	-- the windows in Open, in their slots' order
	local function windows()
		if not active then return end
		local k = 0
		for i = 0, 15 do
			local there = now("fact", "win." .. i .. ".open") == true and now("fact", "win." .. i .. ".aside") ~= true
				and now("text", "win." .. i .. ".app") ~= "flamingo-wallpaper"
			fact["tv.wp." .. i] = there and k or -1
			if there then k = k + 1 end
		end
		fact["tv.nw"] = k
	end

	-- ---- a controller
	local stick = nil
	local held, since, last = -1, 0, 0
	local function say(k) emit("tv.k", k) end
	local ticks = 0
	local function stick_on(on_)
		if on_ and not stick then
			held = -1
			-- (os.clock counts the logic's own time: a tick counter keeps the pace)
			stick = every(60, function()
				ticks = ticks + 1
				local ok, p = pcall(pad, 1)
				if not ok or type(p) ~= "table" then held = -1 return end
				local d = -1
				if p.left or (p.lx or 0) < -0.6 then d = 0
				elseif p.right or (p.lx or 0) > 0.6 then d = 1
				elseif p.up or (p.ly or 0) < -0.6 then d = 2
				elseif p.down or (p.ly or 0) > 0.6 then d = 3 end
				if d ~= held then
					held, since, last = d, ticks, ticks
					if d >= 0 then say(d) end
				elseif d >= 0 and ticks - since >= 7 and ticks - last >= 2 then
					last = ticks
					say(d)
				end
			end)
		elseif not on_ and stick then
			cancel(stick)
			stick = nil
		end
	end
	local was = {}
	local function buttons(pads)
		local p = type(pads) == "table" and pads[1] or nil
		if not p then was = {} return end
		local function down(n) local d = p[n] == true; local e = d and not was[n]; was[n] = d; return e end
		local a, b, st, g = down("a"), down("b"), down("start"), down("guide")
		if not active then return end
		if g then say(6) end
		local at_home = now("fact", "tv.home") == true
		local asking = now("fact", "es.open") == true
		if not at_home and not asking then return end
		if a then say(4) end
		if b or st then say(5) end
	end

	local function start_once()
		if started then return end
		started = true
		for i = 0, 15 do
			on("fact:win." .. i .. ".open", windows)
			on("text:win." .. i .. ".app", windows)
		end
		on("icons.reload", function() icon_file = {}; build() end)
		on("fact:tv.home", function(v) stick_on(active and v == true) end)
		local ok, err = pcall(sys.watch, "gamepad", buttons)
		if not ok then log("tv: no controllers:", err) end
		on("tv.pick", function(code)
			if not active then return end
			code = tonumber(code) or 0
			if code < 0 then
				pcall(sys.call, "apps.launch", "pleamar --scene \"$HOME/.config/pleamar/wm/settings.plm\" --no-hud --answer-as flamingo-settings")
				return
			end
			local a = (rows[math.floor(code / 1000)] or {})[(code % 1000) + 1]
			if not a or (a.exec or "") == "" then return end
			local name = a.local_name or a.name or ""
			text["tv.note"] = "Opening " .. name .. "…"
			after(8000, function() if text["tv.note"] == "Opening " .. name .. "…" then text["tv.note"] = "" end end)
			local ok2, err2 = pcall(sys.call, "apps.launch", a.exec)
			if not ok2 then text["tv.note"] = name .. " could not be opened"; log("tv:", err2) end
		end)
	end
	on("fact:tv.on", function(v)
		active = v == true
		if active then
			start_once()
			build()
			windows()
			stick_on(now("fact", "tv.home") ~= false)
		else
			stick_on(false)
			rows = { {}, {}, {} }
			model["tvf"], model["tvg"], model["tva"] = {}, {}, {}
			text["tv.note"] = ""
		end
	end)
end
