-- The overview search's second half: the apps' search providers
-- (org.gnome.Shell.SearchProvider2), asked by tools/search-providers.py,
-- which runs while the shell does. The first half (the apps) is
-- logic/apps.luau; the scene draws both (parts/overview/appgrid.plm).
-- Settings › Search sets which providers and in what order; it says
-- `emit sp.reload` when they change.
-- Flamingo Plasma's KWin overview searches through bus.sp (logic/litewin.luau):
-- the same query, its sections told back through bus.sp_changed.
return function(bus)
	local home = sys.ask("env", "HOME") or ""
	local TOOL = home .. "/.config/pleamar/wm/tools/search-providers.py"
	local proc = nil
	local n = 0
	local secs, results = {}, {}   -- what is on screen
	local terms = {}

	local function show()
		local srows, rrows = {}, {}
		local start, cb = 0, 0
		for k, s in ipairs(secs) do
			-- (the redesigned search draws the calculator's answer as a card of its own)
			local calc = (s.provider or ""):find("Calculator", 1, true) ~= nil
			srows[k] = { name = s.name, icon = s.icon or "", more = s.more > 0 and (s.more .. " more") or "", more_n = s.more,
				start = start, rows = #s.results, calc = calc, cb = cb }
			for j, r in ipairs(s.results) do
				rrows[#rrows + 1] = { title = r.name or "", desc = r.description or "", icon = r.icon or "", sec = k - 1, row = start + j - 1,
					first = j == 1, calc = calc, cb = cb }
			end
			start = start + #s.results
			if calc then cb = cb + 1 end
		end
		fact["sp.ncalc"] = cb
		results = {}
		for _, s in ipairs(secs) do for _, r in ipairs(s.results) do results[#results + 1] = { p = s.provider, id = r.id } end end
		model["spsec"] = srows
		model["spres"] = rrows
		if bus and bus.sp_changed then bus.sp_changed() end
	end

	local function send(obj)
		if proc then pcall(write, proc, json.encode(obj) .. "\n") end
	end
	local ok, err = pcall(function()
		proc = spawn("python3", { TOOL }, function(line)
			local okj, v = pcall(json.decode, line or "")
			if not okj or type(v) ~= "table" or v.n ~= n then return end
			if v.done then fact["sp.done"] = true; return end
			-- in the order Settings gives: the answer goes where its provider is
			local at = #secs + 1
			for k, s in ipairs(secs) do
				if (s.rank or 0) > (v.rank or 0) then at = k; break end
			end
			table.insert(secs, at, v)
			show()
		end, function(_, code) log("search-providers ended", tostring(code)); proc = nil end, { stdin = "open" })
	end)
	if not ok then log("searchprov: not started:", err) end

	-- the providers answer in their own time; each section is put in its
	-- provider's place in Settings' order (rank)
	local function query(q)
		n = n + 1
		secs = {}
		show()
		terms = {}
		for w in (q or ""):gmatch("%S+") do terms[#terms + 1] = w end
		if #terms == 0 then fact["sp.done"] = true; return end
		fact["sp.done"] = false
		send({ q = q, n = n })
	end
	on("text:ov.query", query)
	on("sp.act", function(i)
		local r = results[(tonumber(i) or -1) + 1]
		if r then send({ act = r.p, rid = r.id, terms = terms }) end
	end)
	on("sp.launch", function(k)
		local s = secs[(tonumber(k) or -1) + 1]
		if s then send({ launch = s.provider, terms = terms }) end
	end)
	on("sp.reload", function() send({ reload = true }) end)
	if bus then
		bus.sp = {
			query = query,
			-- the sections as they stand: { name, icon, more, rows = { { t, d, i } } }, and whether all answered
			sections = function()
				local out = {}
				for _, s in ipairs(secs) do
					local rows = {}
					for _, r in ipairs(s.results) do rows[#rows + 1] = { t = r.name or "", d = r.description or "", i = r.icon or "" } end
					out[#out + 1] = { name = s.name or "", icon = s.icon or "", more = s.more or 0, rows = rows,
						calc = (s.provider or ""):find("Calculator", 1, true) ~= nil }
				end
				return out, fact["sp.done"] == true
			end,
			act = function(i)
				local r = results[(tonumber(i) or -1) + 1]
				if r then send({ act = r.p, rid = r.id, terms = terms }) end
			end,
			launch = function(k)
				local s = secs[(tonumber(k) or -1) + 1]
				if s then send({ launch = s.provider, terms = terms }) end
			end,
		}
	end
end
