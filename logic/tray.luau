-- App Indicators (StatusNotifierItem, pleamar's tray service): the icons
-- programs put in the tray, shown as Settings › Appearance › App Indicators
-- says (tr.mode): 0 Background Apps in Quick Settings (status/backgroundApps.js),
-- 1 icons on the top bar (the "AppIndicator and KStatusNotifierItem Support"
-- extension), 2 a tray menu behind a chevron (as Windows 11's). tr.mono draws
-- them in the theme's text colour. Each item's menu (com.canonical.dbusmenu)
-- is flattened into trm, one level of submenus shown indented under its title.
return function()
	local home = sys.ask("env", "HOME") or ""
	local CONF = home .. "/.config/pleamar/wm/tools/flamingo-conf.py"
	local MODE = { bgapps = 0, topbar = 1, tray = 2 }

	local keys = {}       -- the shown items' keys, as trl has them
	local menu_key = nil  -- whose menu trm holds
	local menu_ids = {}   -- trm's rows → dbusmenu ids (nil: separator, title)

	local function call(...)
		local ok, err = pcall(sys.call, ...)
		if not ok then log("tray:", (...), err) end
		return ok
	end

	-- Tray Menu: icons dragged onto the bar stay there (pinned, by the
	-- item's id: settings.conf tray_pinned, split by |); dragged off, back
	local pinned = {}
	local ids = {}        -- the shown items' ids, as trl has them
	local last = {}
	-- names for the items with no Title (Id "Claude_status_icon_1"): the
	-- program behind each, by tools/tray-names.py (its .desktop Name, else
	-- the tooltip's heading, else the Id tidied); asked when an untitled
	-- item appears that it has not named yet
	local NAMES = home .. "/.config/pleamar/wm/tools/tray-names.py"
	local named, asking, show = {}, false, nil
	local function tidy(id)
		local s = (id or ""):gsub("_status_icon_%d+$", ""):gsub("_", " ")
		if s == "chrome" or s == "chromium" or s == "electron" then return "" end
		return s
	end
	local function ask_names()
		if asking then return end
		asking = true
		run("python3", { NAMES }, function(out, code)
			asking = false
			local ok, v = pcall(json.decode, out or "")
			if code ~= 0 or not ok or type(v) ~= "table" then return end
			for k, n in pairs(v) do named[k] = n end
			-- (what it could not name keeps its tidied Id, not asked again)
			for _, it in ipairs(last) do
				if it.id and named[it.id] == nil then named[it.id] = false end
			end
			show(last)
		end)
	end
	show = function(list)
		last = list or {}
		local rows = {}
		keys, ids = {}, {}
		local np, nu = 0, 0
		-- Passive items are hidden (the SNI spec; the extension does the same),
		-- and so are the desktop portal's own (xdg-desktop-portal-kde's
		-- "Screen casting" while an app shares or records the screen): not an
		-- app's, and GNOME's bar shows none for it
		for _, it in ipairs(last) do
			local portal = it.id ~= nil and it.id:match("^xdg%-desktop%-portal") ~= nil
			if it.status ~= "Passive" and not portal and #rows < 16 then
				local title = it.title
				-- (the tray service gives the Id as the title of an item with
				-- none: "Claude_status_icon_1" is no title)
				if title ~= nil and it.id ~= nil and (title == it.id or title:match("_status_icon_%d+$")) then title = "" end
				if (title == nil or title == "") and it.id and named[it.id] then title = named[it.id] end
				if (title == nil or title == "") and it.id and named[it.id] == nil then ask_names() end
				if title == nil or title == "" then title = it.tooltip end
				if title == nil or title == "" then title = tidy(it.id) end
				if title == "" then title = it.id or "" end
				local pin = it.id ~= nil and pinned[it.id] == true
				rows[#rows + 1] = { title = title, icon = it.icon or "", menu = it.menu ~= nil and it.menu ~= "" and it.menu ~= false,
					pin = pin, pi = pin and np or -1, gi = pin and -1 or nu }
				if pin then np = np + 1 else nu = nu + 1 end
				keys[#rows] = it.key
				ids[#rows] = it.id
			end
		end
		model["trl"] = rows
		fact["tr.n"] = #rows
		fact["tr.np"] = np
	end
	sys.watch("tray", show)
	local function save_pins()
		local l = {}
		for id, v in pairs(pinned) do if v then l[#l + 1] = id end end
		table.sort(l)
		run("python3", { CONF, "set", "tray_pinned", table.concat(l, "|") }, function() end)
	end
	on("tr.pin", function(i)
		local id = ids[(tonumber(i) or -1) + 1]
		if not id then return end
		pinned[id] = true
		save_pins(); show(last)
	end)
	on("tr.unpin", function(i)
		local id = ids[(tonumber(i) or -1) + 1]
		if not id then return end
		pinned[id] = nil
		save_pins(); show(last)
	end)

	local function clean(label)
		-- dbusmenu mnemonics: "_File" → "File", "__" → "_"
		label = tostring(label or "")
		label = label:gsub("__", "\1"):gsub("_", ""):gsub("\1", "_")
		return label
	end

	on("tr.act", function(i)
		local k = keys[(tonumber(i) or -1) + 1]
		if k then call("tray.activate", k) end
	end)
	on("tr.sec", function(i)
		local k = keys[(tonumber(i) or -1) + 1]
		if k then call("tray.secondary", k) end
	end)
	on("tr.scroll", function(n)
		-- n = index * 10 + (1 up, 2 down)
		n = tonumber(n) or 0
		local k = keys[math.floor(n / 10) + 1]
		if k then call("tray.scroll", k, (n % 10 == 1) and -1 or 1) end
	end)
	on("tr.menu", function(i)
		local k = keys[(tonumber(i) or -1) + 1]
		if not k then return end
		local ok, tree = pcall(sys.ask, "tray.menu", k)
		if not ok or type(tree) ~= "table" or #tree == 0 then
			-- no dbusmenu: ask the program to show its own
			call("tray.context", k)
			return
		end
		local rows, ids, ni, ns = {}, {}, 0, 0
		local function add(it, depth)
			if #rows >= 40 then return end
			if it.separator then
				if #rows > 0 and not rows[#rows].sep then
					rows[#rows + 1] = { label = "", sep = true, enabled = false, checked = false, depth = depth, yi = ni, ys = ns }
					ids[#rows] = nil
					ns = ns + 1
				end
				return
			end
			local kids = (type(it.children) == "table" and #it.children > 0) and it.children or nil
			rows[#rows + 1] = { label = clean(it.label), sep = false, enabled = it.enabled ~= false and kids == nil,
				checked = it.checked == true, depth = depth, title = kids ~= nil, yi = ni, ys = ns }
			ids[#rows] = (kids == nil) and it.id or nil
			ni = ni + 1
			if kids and depth == 0 then
				for _, c in ipairs(kids) do add(c, 1) end
			end
		end
		for _, it in ipairs(tree) do
			if it.visible ~= false then add(it, 0) end
		end
		if #rows > 0 and rows[#rows].sep then rows[#rows] = nil; ns = ns - 1 end
		menu_key, menu_ids = k, ids
		model["trmenu"] = rows
		fact["trm.ni"] = ni
		fact["trm.ns"] = ns
		fact["trm.open"] = true
	end)
	on("tr.pick", function(j)
		local id = menu_ids[(tonumber(j) or -1) + 1]
		fact["trm.open"] = false
		if menu_key and id ~= nil then call("tray.menu_click", menu_key, id) end
	end)

	-- Settings › Appearance › App Indicators (Flamingo's own settings file)
	run("python3", { CONF, "get-all" }, function(out, code)
		if code ~= 0 then return end
		local c = {}
		for k, v in (out or ""):gmatch("([%w_.]+)=([^\n]*)") do c[k] = v end
		if c["app_indicators"] and MODE[c["app_indicators"]] then fact["tr.mode"] = MODE[c["app_indicators"]] end
		if c["monochrome_icons"] then fact["tr.mono"] = c["monochrome_icons"] == "1" end
		pinned = {}
		for id in (c["tray_pinned"] or ""):gmatch("[^|]+") do pinned[id] = true end
		show(last)
	end)
end
