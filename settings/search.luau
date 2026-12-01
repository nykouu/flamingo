-- Flamingo Settings › Search: the providers' order and switches, App Search,
-- and Tracker's locations (tools/search-panel.py). The scene:
-- settings/search.plm. The running shell is told when something changes, so
-- the overview's search follows at once.
return function()
	local home = sys.ask("env", "HOME") or ""
	local TOOLS = home .. "/.config/pleamar/wm/tools/"
	local TOOL = TOOLS .. "search-panel.py"
	local PG = 12
	local st = { providers = {} }
	local locs = nil

	local function tell_shell()
		pcall(sys.call, "say", "wm", "emit sp.reload")
	end
	local function call(args, f)
		local a = { TOOL }
		for _, x in ipairs(args) do a[#a + 1] = x end
		run("python3", a, function(out, code) if f then f(out, code) end end)
	end
	local function show()
		local rows = {}
		for i, p in ipairs(st.providers or {}) do rows[i] = { name = p.name, icon = p.icon or "", on = p.on } end
		model["srprov"] = rows
		fact["sr2.app"] = st.app_search == true
		locs = type(st.locations) == "table" and st.locations or nil
		fact["sr2.has_loc"] = locs ~= nil
		if locs then
			local function rows_of(list, with_on)
				local r = {}
				for i, l in ipairs(list or {}) do
					r[i] = { title = l.title or "", sub = (l.path or ""):gsub("^" .. home:gsub("%p", "%%%0"), "~"), on = l.on == true }
				end
				return r
			end
			model["slplaces"] = rows_of(locs.places)
			model["slmarks"] = rows_of(locs.bookmarks)
			model["slothers"] = rows_of(locs.others)
		end
	end
	local function load()
		call({ "state" }, function(out)
			local ok, v = pcall(json.decode, out or "")
			if ok and type(v) == "table" then st = v; show() end
		end)
	end
	on("fact:st.page", function(p) if p == PG then load() end end)
	after(100, function() if fact["st.page"] == PG then load() end end)

	local function changed() load(); tell_shell() end
	on("sr2.app_ev", function()
		st.app_search = not st.app_search
		fact["sr2.app"] = st.app_search
		call({ "app-search", st.app_search and "on" or "off" }, changed)
	end)
	on("sr2.sw", function(i)
		local p = (st.providers or {})[(tonumber(i) or -1) + 1]
		if not p then return end
		p.on = not p.on
		show()
		call({ "provider", p.id, p.on and "on" or "off" }, changed)
	end)
	on("sr2.move", function(v)
		v = tonumber(v) or 0
		local p = (st.providers or {})[math.floor(v / 2) + 1]
		if p then call({ "move", p.id, (v % 2 == 1) and "down" or "up" }, changed) end
	end)
	-- a drag: one step at a time, as Move Up / Move Down do
	on("sr2.moveto", function(v)
		v = tonumber(v) or 0
		local from, to = math.floor(v / 100), v % 100
		local p = (st.providers or {})[from + 1]
		if not p or from == to then return end
		local steps, dir = math.abs(to - from), (to > from) and "down" or "up"
		local function step(n)
			if n == 0 then changed(); return end
			call({ "move", p.id, dir }, function() step(n - 1) end)
		end
		step(steps)
	end)

	local function loc_toggle(list, i)
		local l = list and list[(tonumber(i) or -1) + 1]
		if l then call({ "loc", l.path, l.on and "off" or "on" }, load) end
	end
	on("sl.place", function(i) loc_toggle(locs and locs.places, i) end)
	on("sl.mark", function(i) loc_toggle(locs and locs.bookmarks, i) end)
	on("sl.remove", function(i)
		local l = locs and (locs.others or {})[(tonumber(i) or -1) + 1]
		if l then call({ "loc-remove", l.path }, load) end
	end)
	on("sl.add", function()
		run("python3", { TOOLS .. "portal-open.py", "Select Location", "--dir" }, function(out)
			local path = (out or ""):gsub("%s+$", "")
			if path ~= "" then call({ "loc-add", path }, load) end
		end)
	end)
end
