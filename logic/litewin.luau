-- Flamingo Lite: the desktop's windows, as the taskbar and the dock show
-- them (parts/lite/windows.plm: the names pleamar-wm's own dock has in the
-- window manager's scene). From KWin on Plasma (tools/lite-windows.py, which
-- also brings the Super key), else from pleamar's `window` service
-- (compositors with wlr-foreign-toplevel: Hyprland, Sway, niri…).
-- The items: the pinned programs (settings.conf dock_pins, .desktop ids
-- with commas between), then the others with windows, as they opened.
-- A press on one (tk.go): its window (the next, if one of them has the
-- keyboard), or its program started; tk.new a new window; tk.minf puts the
-- window with the keyboard away.
return function()
	local HOME = sys.ask("env", "HOME") or ""
	local TOOL = HOME .. "/.config/pleamar/wm/tools/lite-windows.py"
	local CONF = HOME .. "/.config/pleamar/wm/tools/flamingo-conf.py"
	local wins = {}          -- { id, app, title, active, minimized }
	local pins = {}          -- .desktop ids
	local info = {}          -- app -> { id, name, icon } (asked once)
	local asked = {}
	local items = {}         -- what is shown: { key, pinned, wins = {} }
	local helper = nil       -- tools/lite-windows.py watch (KWin)
	local service = false    -- pleamar's `window` service answers

	local function key_of(app)
		local i = info[app]
		return (i and i.id ~= "" and i.id) or app
	end
	local show
	local function resolve()
		local list = {}
		for _, w in ipairs(wins) do
			if w.app ~= "" and not info[w.app] and not asked[w.app] then asked[w.app] = true; list[#list + 1] = w.app end
		end
		for _, p in ipairs(pins) do
			if not info[p] and not asked[p] then asked[p] = true; list[#list + 1] = p end
		end
		if #list == 0 then return end
		local args = { TOOL, "resolve" }
		for _, a in ipairs(list) do args[#args + 1] = a end
		run("python3", args, function(out, code)
			local ok, v = pcall(json.decode, out or "")
			if code == 0 and ok and type(v) == "table" then
				for _, r in ipairs(v) do info[r.app] = { id = r.id or "", name = r.name or r.app, icon = r.icon or "" } end
			end
			show()
		end)
	end
	show = function()
		items = {}
		local by = {}
		for _, p in ipairs(pins) do
			local k = key_of(p)
			if not by[k] then by[k] = { key = k, app = p, pinned = true, wins = {} }; items[#items + 1] = by[k] end
		end
		local focus = -1
		for _, w in ipairs(wins) do
			local k = key_of(w.app)
			if not by[k] then by[k] = { key = k, app = w.app, pinned = false, wins = {} }; items[#items + 1] = by[k] end
			table.insert(by[k].wins, w)
			if w.active then focus = 1 end
		end
		fact["win.focus"] = focus
		fact["win.docks.0"] = math.min(#items, 12)
		for k = 0, 11 do
			local it = items[k + 1]
			local i = it and info[it.app]
			local foc = false
			if it then for _, w in ipairs(it.wins) do if w.active then foc = true end end end
			fact["win.dock.0." .. k .. ".windows"] = it and #it.wins or 0
			fact["win.dock.0." .. k .. ".focused"] = foc
			fact["win.dock.0." .. k .. ".pinned"] = it and it.pinned or false
			text["dk.ic." .. k] = i and i.icon or ""
			text["dk.nm." .. k] = (i and i.name) or (it and it.app) or ""
			text["dk.id." .. k] = it and it.key or ""
		end
		resolve()
	end
	local function took(list)
		wins = {}
		for _, w in ipairs(list or {}) do
			wins[#wins + 1] = { id = tostring(w.id), app = tostring(w.app or w.class or ""), title = w.title or "",
				active = w.active == true, minimized = w.minimized == true }
		end
		show()
	end

	-- what a press asks for
	local function act(what, id)
		if helper then write(helper, what .. " " .. id .. "\n")
		elseif service then pcall(sys.call, "window." .. what, tonumber(id) or id) end
	end
	local function launch(it)
		run("python3", { TOOL, "launch", it.key }, function(out, code)
			if code ~= 0 then log("lite: could not start", it.key, out) end
		end, { errors = true })
	end
	on("tk.go", function(k)
		local it = items[(tonumber(k) or -1) + 1]
		if not it then return end
		if #it.wins == 0 then launch(it) return end
		local n = 1
		for j, w in ipairs(it.wins) do if w.active then n = j % #it.wins + 1 end end
		act("activate", it.wins[n].id)
	end)
	on("tk.new", function(k)
		local it = items[(tonumber(k) or -1) + 1]
		if it then launch(it) end
	end)
	on("tk.minf", function()
		for _, w in ipairs(wins) do if w.active then act("minimize", w.id) end end
	end)

	-- the pinned programs
	run("python3", { CONF, "get-all" }, function(out, code)
		if code ~= 0 then return end
		local v = (out or ""):match("dock_pins=([^\n]*)") or ""
		pins = {}
		for p in v:gmatch("[^,%s]+") do pins[#pins + 1] = p end
		show()
	end)

	-- KWin's, or pleamar's own service
	local function own_service()
		local ok, has = pcall(sys.watch, "window", function(w) took(w and w.list) end)
		service = ok and has ~= false
		if not service then log("lite: this desktop does not list its windows (no KWin, no wlr-foreign-toplevel): the taskbar and dock show the pinned programs only") end
	end
	local ok, id = pcall(spawn, "python3", { TOOL, "watch" }, function(line)
		local okj, v = pcall(json.decode, line or "")
		if not okj or type(v) ~= "table" then return end
		if v.backend == "none" then helper = nil; own_service()
		elseif v.windows then took(v.windows)
		elseif v.super then emit("lite_super")
		elseif v.search then emit("search_open") end
	end, function(_, code) helper = nil end, { stdin = "open" })
	if ok then helper = id else own_service() end
	show()
end
