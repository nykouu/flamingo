-- Flamingo Settings › Apps: the list, an app's page and Default Apps, through
-- tools/apps-panel.py (GIO, the portals' permission store, flatpak).
-- The scene: settings/apps.plm.
return function()
	local home = sys.ask("env", "HOME") or ""
	local TOOL = home .. "/.config/pleamar/wm/tools/apps-panel.py"
	local PG = 11
	local all, shown = {}, {}
	local cur = nil        -- the open app's page (show's JSON)
	local cur_id = nil

	local function call(args, f)
		local a = { TOOL }
		for _, x in ipairs(args) do a[#a + 1] = x end
		run("python3", a, function(out, code)
			if f then f(out, code) end
		end)
	end
	local function decode(out)
		local ok, v = pcall(json.decode, out or "")
		if ok then return v end
	end

	-- the list, filtered by the search (each word in the name)
	local function filter()
		local q = (text["apg.q"] or ""):lower()
		shown = {}
		local rows = {}
		for _, a in ipairs(all) do
			local name = (a.name or ""):lower()
			local ok = true
			for w in q:gmatch("%S+") do
				if not name:find(w, 1, true) then ok = false; break end
			end
			if ok then
				shown[#shown + 1] = a
				rows[#rows + 1] = { name = a.name, icon = a.icon or "" }
			end
		end
		model["apg.list"] = rows
		fact["apg.scroll"] = 0
		fact["apg.loaded"] = true
	end
	local function load()
		call({ "list" }, function(out)
			local v = decode(out)
			if type(v) == "table" then all = v; filter() end
		end)
	end
	on("text:apg.q", filter)
	on("fact:st.page", function(p) if p == PG then load() end end)
	-- (opened on this panel: settings.luau sets the page after the panels start)
	after(100, function() if fact["st.page"] == PG and #all == 0 then load() end end)

	---------------------------------------------------------------- an app
	local function fill(v)
		cur = v
		text["aa.name"] = v.name or ""
		model["aa.icon"] = { { pic = v.icon or "" } }
		fact["aa.sandboxed"] = v.sandboxed == true
		fact["aa.details"] = v.has_details == true
		local p = {}
		for i, r in ipairs(v.perms or {}) do p[i] = { title = r.title, sub = r.sub, on = r.on } end
		model["aaperm"] = p
		local s = {}
		for i, r in ipairs(v.static or {}) do s[i] = { title = r[1], sub = r[2] } end
		model["aastatic"] = s
		fact["aa.nstatic"] = #s
		local f = {}
		for i, r in ipairs(v.files or {}) do if i <= 120 then f[i] = { title = r.title, sub = r.sub } end end
		model["aafiles"] = f
		local l = {}
		for i, r in ipairs(v.links or {}) do if i <= 40 then l[i] = { title = r.title } end end
		model["aalinks"] = l
		fact["aa.can_reset"] = v.can_reset == true
		text["aa.handlers"] = v.handlers or ""
		fact["aa.has_handlers"] = (v.handlers or "") ~= ""
		local n = #(v.files or {}) + #(v.links or {})
		if n > 0 then
			text["aa.desc"] = (tr("{app} is used to open the following types of files and links"):gsub("{app}", function() return v.name or "" end))
		else
			text["aa.desc"] = (tr("{app} is not used to open any types of files and links. Resetting will associate all recommended types with it"):gsub("{app}", function() return v.name or "" end))
		end
		fact["aa.has_storage"] = type(v.storage) == "table"
		if type(v.storage) == "table" then
			text["aa.st_app"] = v.storage.app or ""
			text["aa.st_data"] = v.storage.data or ""
			text["aa.st_cache"] = v.storage.cache or ""
			text["aa.st_total"] = v.storage.total or ""
		end
		text["aa.sdesc"] = (tr("How much disk space {app} is occupying with app data and caches"):gsub("{app}", function() return v.name or "" end))
	end
	local function reload()
		if not cur_id then return end
		call({ "show", cur_id }, function(out)
			local v = decode(out)
			if type(v) == "table" and not v.error then fill(v) end
		end)
	end
	local function open(i)
		local a = shown[(tonumber(i) or -1) + 1]
		if not a then return end
		cur_id = a.id
		-- what is known at once, the rest when the tool answers
		text["aa.name"] = a.name or ""
		model["aa.icon"] = { { pic = a.icon or "" } }
		model["aaperm"] = {}
		reload()
	end
	on("apg.open", open)
	on("apg.search_go", function()
		if shown[1] then emit("apg.open", 0); open(0) end
	end)
	on("aa.launch", function() if cur_id then call({ "launch", cur_id }) end end)
	on("aa.details_ev", function() if cur_id then call({ "details", cur_id }) end end)
	on("aa.perm", function(i)
		if not cur then return end
		local r = (cur.perms or {})[(tonumber(i) or -1) + 1]
		if not r then return end
		local to = r.on and "off" or "on"
		local args
		if r.key == "search" then args = { "search", cur_id, to }
		elseif r.key == "notify" then args = { "notify", cur_id, to }
		else args = { "perm", cur_id, r.key, to } end
		r.on = not r.on
		local p = {}
		for k, x in ipairs(cur.perms) do p[k] = { title = x.title, sub = x.sub, on = x.on } end
		model["aaperm"] = p
		call(args, function() reload() end)
	end)
	on("aa.rm_file", function(i)
		local r = cur and (cur.files or {})[(tonumber(i) or -1) + 1]
		if r then call({ "handler-remove", cur_id, r.type }, function() reload() end) end
	end)
	on("aa.rm_link", function(i)
		local r = cur and (cur.links or {})[(tonumber(i) or -1) + 1]
		if r then call({ "handler-remove", cur_id, r.type }, function() reload() end) end
	end)
	on("aa.reset", function() if cur_id then call({ "handler-reset", cur_id }, function() reload() end) end end)
	on("aa.clear", function() if cur_id then call({ "clear-cache", cur_id }, function() reload() end) end end)

	---------------------------------------------------------------- Default Apps
	local TITLES = { web = "Web", mail = "Mail", calendar = "Calendar", music = "Music", video = "Video",
		photos = "Photos", files = "Files", terminal = "Terminal", store = "Store", calls = "Calls", sms = "SMS" }
	local drows = {}
	local function load_defaults()
		call({ "defaults" }, function(out)
			local v = decode(out)
			if type(v) ~= "table" then return end
			drows = {}
			local rows = {}
			for _, r in ipairs(v.rows or {}) do
				local n = #(r.apps or {})
				-- Calls and SMS only when an app takes them
				if n > 0 or (r.key ~= "calls" and r.key ~= "sms") then
					drows[#drows + 1] = r
					local c = (r.apps or {})[(r.cur or -1) + 1]
					rows[#rows + 1] = { title = TITLES[r.key] or r.key, has = n > 0,
						app = c and c.name or (n > 0 and "" or "No Apps Available"), icon = c and c.icon or "" }
				end
			end
			model["dfrows"] = rows
			fact["df.n"] = #rows
			fact["df.autorun"] = v.autorun == true
		end)
	end
	on("apg.defaults", load_defaults)
	on("df.drop", function(k)
		local r = drows[(tonumber(k) or -1) + 1]
		if not r then return end
		local list = {}
		for i, a in ipairs(r.apps or {}) do list[i] = { name = a.name, icon = a.icon or "", cur = (i - 1) == r.cur } end
		model["dfapps"] = list
	end)
	on("df.pick", function(v)
		v = tonumber(v) or 0
		local r = drows[math.floor(v / 100) + 1]
		local a = r and (r.apps or {})[(v % 100) + 1]
		if not a then return end
		call({ "set-default", r.key, a.id }, function(out)
			-- the terminal: the shell's Super+Return / Super+T take it at once
			if r.key == "terminal" then
				local c = (out or ""):gsub("%s+$", "")
				if c ~= "" then pcall(sys.call, "say", "wm", "text term.cmd " .. c) end
			end
			load_defaults()
		end)
	end)
	on("df.autorun_ev", function()
		local to = not fact["df.autorun"]
		fact["df.autorun"] = to
		call({ "autorun", to and "on" or "off" })
	end)
end
