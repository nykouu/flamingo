-- The badges on the dock's, the taskbar's and the dash's icons
-- (parts/taskbar/badge.plm dk.bd.K, dk.xbd.J): how many notifications each
-- program has waiting in the message list (logic/notifications.luau,
-- bus.note_ids) since it last had the keyboard, or what the program itself says is unread
-- (com.canonical.Unity.LauncherEntry, which Discord, Telegram, Thunderbird…
-- send: tools/launcher-badges.py). What a program says goes first.
return function(bus)
	local home = sys.ask("env", "HOME") or ""
	local own = {}          -- canonical id -> what the program says
	local pg = {}           -- canonical id -> its progress, 0 to 1
	local shown = {}
	local seen = {}         -- the notifications whose program had the keyboard since: not counted
	local function key(s)
		return bus.note_canon and bus.note_canon(s) or (s or ""):gsub("%.desktop$", ""):lower():gsub("[^a-z0-9%-]", "-")
	end
	local function set(name, v)
		if shown[name] == v then return end
		shown[name] = v
		fact[name] = v
	end
	local function of(id, name)
		if fact["ui.badges"] == false then return 0 end
		local c = bus.note_ids or {}
		for _, s in ipairs({ id or "", name or "" }) do
			if s ~= "" and own[key(s)] then return own[key(s)] end
		end
		for _, s in ipairs({ id or "", name or "" }) do
			if s ~= "" and c[key(s)] then
				local n = 0
				for _, nid in ipairs(c[key(s)]) do if not seen[nid] then n = n + 1 end end
				return n
			end
		end
		return 0
	end
	bus.badge_of = of
	local function progress_of(id, name)
		for _, s in ipairs({ id or "", name or "" }) do
			if s ~= "" and pg[key(s)] then return pg[key(s)] end
		end
		return -1
	end
	local function draw()
		-- (the edition's items: Flamingo Lite's, logic/litewin.luau; else pleamar-wm's 12)
		local last = (bus.dock_max or 12) - 1
		for k = 0, last do
			if fact["win.dock.0." .. k .. ".focused"] == true then
				for _, s in ipairs({ text["dk.id." .. k] or "", text["dk.nm." .. k] or "" }) do
					for _, nid in ipairs(s ~= "" and (bus.note_ids or {})[key(s)] or {}) do seen[nid] = true end
				end
			end
		end
		for k = 0, last do set("dk.bd." .. k, of(text["dk.id." .. k], text["dk.nm." .. k])) end
		for j = 0, 9 do set("dk.xbd." .. j, of("", text["dk.xnm." .. j])) end
		for k = 0, last do set("dk.pg." .. k, progress_of(text["dk.id." .. k], text["dk.nm." .. k])) end
		for j = 0, 9 do set("dk.xpg." .. j, progress_of("", text["dk.xnm." .. j])) end
		if bus.badges_drawn then bus.badges_drawn() end
	end
	bus.heard({ "badges", "dk.items", "fact:ui.badges", "fact:win.focus" }, draw)
	spawn("python3", { home .. "/.config/pleamar/wm/tools/launcher-badges.py" }, function(line)
		local f, pgid = (line or ""):match("^p (%-?[%d.]+) (.+)$")
		if pgid then
			f = tonumber(f) or -1
			pg[key(pgid)] = f >= 0 and f or nil
			draw()
			return
		end
		local n, id = (line or ""):match("^(%d+) (.+)$")
		if not id then return end
		own[key(id)] = tonumber(n)
		draw()
	end, function() end)
end
