-- The app grid's launches and the overview's search (search.js: the
-- applications provider). The scene shows the list the service gives; the
-- logic keeps the same list to know what to launch and what matches.
-- Given a bus (logic/litemain.luau), it also lends the grid to whoever draws
-- it elsewhere (Flamingo Plasma: KWin's overview, through logic/litewin.luau):
-- bus.apps.grid() is the grid as it is, bus.apps.launch(k, j) starts item
-- k (or, in folder k, its app j), and bus.apps_changed, if set, is called
-- whenever the grid changes.
return function(bus)
	local apps = {}
	-- Icons: a .desktop file's Icon= found as GTK would (tools/icon-path.py:
	-- the icon theme, what it inherits, hicolor, Adwaita, pixmaps); one that
	-- is nowhere becomes application-x-executable, as in GNOME
	local home = sys.ask("env", "HOME") or ""
	local store_ok = false   -- an app store is installed (tools/store.py)
	local TOOLS = home .. "/.config/pleamar/wm/tools/"
	local SYMBOLIC = home .. "/.config/pleamar/wm/icons/w/application-x-executable-symbolic.svg"
	local icon_file = {}          -- name -> path, "" when there is none
	local generic = nil
	local function icon_of(name)
		name = name or ""
		local f = icon_file[name]
		if f and f ~= "" then return f end
		if f == nil and name ~= "" then return name end   -- not looked for yet: as it is
		return generic or SYMBOLIC
	end
	-- ---- Folders (appDisplay.js AppFolder / AppFolderDialog; GNOME keeps
	-- them in org.gnome.desktop.app-folders, Flamingo in tools/app-folders.py's
	-- file): each takes the apps of its categories and those put in it by
	-- hand, less those taken out of it. At first, one per main category with
	-- three apps or more (Utilities and System are GNOME's own two).
	local FOLDERS = TOOLS .. "app-folders.py"
	local CATS = {
		{ name = "Utilities", cats = { "Utility" } }, { name = "System", cats = { "System", "Settings" } },
		{ name = "Development", cats = { "Development" } }, { name = "Graphics", cats = { "Graphics" } },
		{ name = "Office", cats = { "Office" } }, { name = "Games", cats = { "Game" } },
		{ name = "Sound & Video", cats = { "AudioVideo", "Audio", "Video" } }, { name = "Internet", cats = { "Network" } },
		{ name = "Education", cats = { "Education" } }, { name = "Science", cats = { "Science" } },
	}
	local folders = nil          -- nil: not read yet; false: there is no file yet
	local items = {}             -- the grid: { kind = "app", app } | { kind = "folder", f, members }
	local shown_folder = nil     -- the folder whose dialog is open
	local function has_cat(a, list)
		local c = ";" .. (a.categories or "") .. ";"
		for _, k in ipairs(list or {}) do
			if c:find(";" .. k .. ";", 1, true) then return true end
		end
		return false
	end
	local function contains(t, v)
		for _, x in ipairs(t or {}) do if x == v then return true end end
		return false
	end
	local function remove(t, v)
		for i = #(t or {}), 1, -1 do if t[i] == v then table.remove(t, i) end end
	end
	local function lname(a) return string.lower(a.local_name or a.name or "") end
	local function save()
		if type(folders) ~= "table" then return end
		run("python3", { FOLDERS, "set" }, function(out, code)
			if code ~= 0 then log("apps: folders not saved:", out) end
		end, { input = json.encode(folders) })
	end
	local function defaults()
		folders = {}
		for n, c in ipairs(CATS) do
			local count = 0
			for _, a in ipairs(apps) do if has_cat(a, c.cats) then count = count + 1 end end
			if count >= 3 then
				folders[#folders + 1] = { id = "cat-" .. n, name = c.name, categories = c.cats, apps = {}, excluded = {} }
			end
		end
		save()
	end
	local function build()
		items = {}
		local claimed = {}
		local byid = {}
		for _, a in ipairs(apps) do if a.id then byid[a.id] = a end end
		local fitems = {}
		for _, f in ipairs(type(folders) == "table" and folders or {}) do
			local members = {}
			for _, id in ipairs(f.apps or {}) do
				local a = byid[id]
				if a and not claimed[id] then claimed[id] = true; members[#members + 1] = a end
			end
			for _, a in ipairs(apps) do
				if a.id and not claimed[a.id] and has_cat(a, f.categories) and not contains(f.excluded, a.id) then
					claimed[a.id] = true
					members[#members + 1] = a
				end
			end
			table.sort(members, function(x, y) return lname(x) < lname(y) end)
			if #members > 0 then f.new = nil end
			if #members > 0 or f.new then fitems[#fitems + 1] = { kind = "folder", f = f, members = members } end
		end
		for _, a in ipairs(apps) do
			if not (a.id and claimed[a.id]) then items[#items + 1] = { kind = "app", app = a } end
		end
		for _, it in ipairs(fitems) do items[#items + 1] = it end
		-- folders among the apps, by name (as GNOME's grid starts)
		table.sort(items, function(x, y)
			local nx = x.kind == "app" and lname(x.app) or string.lower(x.f.name or "")
			local ny = y.kind == "app" and lname(y.app) or string.lower(y.f.name or "")
			return nx < ny
		end)
	end
	local show_folder
	local function show_list()
		build()
		local rows = {}
		for i, it in ipairs(items) do
			if it.kind == "app" then
				local a = it.app
				rows[i] = { kind = 0, name = a.name, local_name = a.local_name, exec = a.exec, icon = icon_of(a.icon) }
			else
				local m = it.members
				rows[i] = { kind = 1, name = it.f.name, local_name = it.f.name, exec = "", icon = "",
					f0 = m[1] and icon_of(m[1].icon) or "", f1 = m[2] and icon_of(m[2].icon) or "",
					f2 = m[3] and icon_of(m[3].icon) or "", f3 = m[4] and icon_of(m[4].icon) or "" }
			end
		end
		model.applist = rows
		if shown_folder then show_folder(shown_folder) end
		if bus and bus.apps_changed then bus.apps_changed() end
	end
	local function find_icons()
		local want, seen = {}, {}
		if generic == nil then want[1] = "application-x-executable"; seen["application-x-executable"] = true end
		for _, a in ipairs(apps) do
			local n = a.icon or ""
			if n ~= "" and icon_file[n] == nil and not seen[n] then seen[n] = true; want[#want + 1] = n end
		end
		if #want == 0 then show_list() return end
		local args = { TOOLS .. "icon-path.py", "96" }
		for _, n in ipairs(want) do args[#args + 1] = n end
		run("python3", args, function(out, code)
			if code ~= 0 then log("apps: icon-path failed", out) show_list() return end
			local i = 0
			for line in ((out or "") .. "\n"):gmatch("([^\n]*)\n") do
				i = i + 1
				local n = want[i]
				if n then
					if n == "application-x-executable" and generic == nil then generic = (line ~= "" and line) or SYMBOLIC
					else icon_file[n] = line end
				end
			end
			show_list()
		end)
	end
	-- is there an app store to show an app's details in
	local function store_check()
		run("python3", { home .. "/.config/pleamar/wm/tools/store.py", "current" }, function(out, code)
			local ok, v = pcall(json.decode, out or "{}")
			store_ok = code == 0 and ok and type(v) == "table" and v.id ~= nil
		end)
	end
	store_check()
	-- Settings › Appearance › Theme › Icons: found again in the new theme
	on("icons.reload", function()
		icon_file = {}
		generic = nil
		find_icons()
	end)
	require("logic/applist")(function(list)
		store_check()
		apps = list or {}
		if folders == false then defaults() end
		show_list()
		find_icons()
	end)
	run("python3", { FOLDERS, "get" }, function(out, code)
		local ok, f = pcall(json.decode, out or "null")
		if code == 0 and ok and type(f) == "table" then folders = f else folders = false end
		if folders == false and #apps > 0 then defaults() end
		show_list()
	end)

	-- a folder's dialog: its apps, its name
	show_folder = function(f)
		local members = nil
		for _, it in ipairs(items) do if it.kind == "folder" and it.f == f then members = it.members end end
		if not members then
			shown_folder = nil
			fact["fd.open"] = false
			return
		end
		shown_folder = f
		local rows = {}
		for i, a in ipairs(members) do rows[i] = { name = a.name, local_name = a.local_name, icon = icon_of(a.icon) } end
		model.folderapps = rows
		text["fd.title"] = f.name or ""
	end
	local function members_of(f)
		for _, it in ipairs(items) do if it.kind == "folder" and it.f == f then return it.members end end
		return {}
	end
	local function take_out(a, except)
		-- out of every folder but EXCEPT: its apps lists, and excluded where
		-- its categories would bring it back
		for _, f in ipairs(folders or {}) do
			if f ~= except then
				remove(f.apps, a.id)
				if has_cat(a, f.categories) and not contains(f.excluded, a.id) then
					f.excluded = f.excluded or {}
					f.excluded[#f.excluded + 1] = a.id
				end
			end
		end
	end
	local function prune()
		-- a folder left empty goes (GNOME: the last app dragged out deletes it)
		local keep = {}
		for _, f in ipairs(folders or {}) do
			local any = false
			for _, it in ipairs(items) do if it.kind == "folder" and it.f == f then any = true end end
			if f.new then any = true end    -- made empty from the grid's menu: kept until it is used
			if any then keep[#keep + 1] = f end
		end
		folders = keep
	end
	local function best_name(a, b)
		for _, c in ipairs(CATS) do
			if has_cat(a, c.cats) and has_cat(b, c.cats) then return c.name end
		end
		return "Unnamed Folder"
	end

	local found = {}

	local function launch(app)
		if app and app.exec then sys.call("apps.launch", app.exec) end
	end
	if bus then
		bus.apps = {
			-- { n = name, i = icon } for an app; { n, k = 1, f = { { n, i }, … } } for a folder
			grid = function()
				local out = {}
				for i, it in ipairs(items) do
					if it.kind == "app" then
						out[i] = { n = it.app.local_name or it.app.name or "", i = icon_of(it.app.icon) }
					else
						local f = {}
						for k, a in ipairs(it.members) do f[k] = { n = a.local_name or a.name or "", i = icon_of(a.icon) } end
						out[i] = { n = it.f.name or "", k = 1, f = f }
					end
				end
				return out
			end,
			launch = function(k, j)
				local it = items[(tonumber(k) or -1) + 1]
				if not it then return end
				if it.kind == "app" then
					launch(it.app)
				elseif j ~= nil then
					launch(it.members[(tonumber(j) or -1) + 1])
				end
			end,
		}
	end
	on("ag.launch", function(i)
		local it = items[(tonumber(i) or -1) + 1]
		if not it then return end
		if it.kind == "app" then
			launch(it.app)
			fact["ov.open"] = false
		else
			show_folder(it.f)
			fact["fd.edit"] = false
			fact["fd.pg"] = 0
			fact["fd.open"] = true
		end
	end)
	on("fd.launch", function(j)
		if not shown_folder then return end
		local a = members_of(shown_folder)[(tonumber(j) or -1) + 1]
		if a then
			launch(a)
			fact["fd.open"] = false
			fact["ov.open"] = false
		end
	end)
	-- dragged in the grid: onto a folder, into it; onto another app, a new
	-- folder of the two (named after a category they share)
	local function drop(code)
		code = tonumber(code) or -1
		local src, tgt = items[math.floor(code / 1024) + 1], items[(code % 1024) + 1]
		if type(folders) ~= "table" or not src or src.kind ~= "app" or not tgt or src == tgt or not src.app.id then return end
		local a = src.app
		if tgt.kind == "folder" then
			take_out(a, tgt.f)
			remove(tgt.f.excluded, a.id)
			if not contains(tgt.f.apps, a.id) then
				tgt.f.apps = tgt.f.apps or {}
				tgt.f.apps[#tgt.f.apps + 1] = a.id
			end
		elseif tgt.app.id then
			local b = tgt.app
			take_out(a, nil)
			take_out(b, nil)
			folders[#folders + 1] = { id = "folder-" .. tostring(math.random(100000, 999999)) .. "-" .. #folders,
				name = best_name(a, b), categories = {}, apps = { a.id, b.id }, excluded = {} }
		else
			return
		end
		show_list()
		prune()
		save()
		show_list()
	end
	on("ag.drop", drop)
	-- dragged out of a folder's dialog: back to the grid
	local function out_of(f, j)
		local a = members_of(f)[(tonumber(j) or -1) + 1]
		if not a or not a.id then return false end
		remove(f.apps, a.id)
		if has_cat(a, f.categories) and not contains(f.excluded, a.id) then
			f.excluded = f.excluded or {}
			f.excluded[#f.excluded + 1] = a.id
		end
		return true
	end
	on("fd.out", function(j)
		local f = shown_folder
		if not f or not out_of(f, j) then return end
		fact["fd.open"] = false
		shown_folder = nil
		show_list()
		prune()
		save()
		show_list()
	end)
	on("fd.rename", function()
		local f = shown_folder
		local name = ((text["fd.name"] or ""):gsub("^%s+", ""):gsub("%s+$", ""))
		fact["fd.edit"] = false
		if not f or name == "" then return end
		f.name = name
		save()
		show_list()
	end)
	-- The grid's context menu (parts/overview/appgrid.plm): on an app, Add to
	-- New Folder and Add to each folder; on a folder, Rename Folder and Delete
	-- Folder; on the grid itself, New Folder (empty, opened to be named)
	local agm = {}
	-- Add to Desktop: the app's launcher in the Desktop folder
	-- (tools/desktop-icons.py add; the desktop shows it, logic/desktop.luau)
	local function to_desktop(id)
		run("python3", { TOOLS .. "desktop-icons.py", "add", id }, function(out, code)
			if code ~= 0 then log("add to desktop: " .. tostring(out)) end
		end)
	end
	local function new_folder(apps_in)
		local f = { id = "folder-" .. tostring(math.random(100000, 999999)) .. "-" .. #(folders or {}),
			name = "Unnamed Folder", categories = {}, apps = apps_in, excluded = {} }
		if #apps_in == 0 then f.new = true end
		folders[#folders + 1] = f
		return f
	end
	local function open_named(f)
		show_list()
		save()
		show_folder(f)
		fact["fd.pg"] = 0
		fact["fd.open"] = true
		fact["fd.edit"] = true
		text["fd.name"] = f.name or ""
	end
	on("agm.build", function(i)
		i = tonumber(i) or -2
		if type(folders) ~= "table" then return end
		agm = {}
		local it = items[i + 1]
		if i < 0 then
			agm[#agm + 1] = { label = tr("New Folder"), act = "new" }
		elseif it and it.kind == "app" and it.app.id then
			agm[#agm + 1] = { label = tr("Add to New Folder"), act = "newwith", app = it.app }
			agm[#agm + 1] = { label = tr("Add to Desktop"), act = "desktop", app = it.app }
			local n = 0
			for _, x in ipairs(items) do
				if x.kind == "folder" and n < 5 then
					n = n + 1
					agm[#agm + 1] = { label = (tr("Add to “{folder}”"):gsub("{folder}", function() return x.f.name or tr("Folder") end)), act = "addto", app = it.app, f = x.f }
				end
			end
		elseif it and it.kind == "folder" then
			agm[#agm + 1] = { label = tr("Rename Folder"), act = "rename", f = it.f }
			agm[#agm + 1] = { label = tr("Delete Folder"), act = "delete", f = it.f }
		else
			return
		end
		for j = 0, 7 do text["agm.l." .. j] = (agm[j + 1] and agm[j + 1].label) or "" end
		fact["agm.n"] = math.min(#agm, 8)
		fact["agm.open"] = i
	end)
	on("agm.pick", function(j)
		local r = agm[(tonumber(j) or -1) + 1]
		fact["agm.open"] = -3
		if not r or type(folders) ~= "table" then return end
		if r.act == "new" then
			open_named(new_folder({}))
		elseif r.act == "newwith" then
			take_out(r.app, nil)
			open_named(new_folder({ r.app.id }))
		elseif r.act == "addto" then
			take_out(r.app, r.f)
			remove(r.f.excluded, r.app.id)
			r.f.apps = r.f.apps or {}
			if not contains(r.f.apps, r.app.id) then r.f.apps[#r.f.apps + 1] = r.app.id end
			show_list(); prune(); save(); show_list()
		elseif r.act == "desktop" then
			to_desktop(r.app.id)
		elseif r.act == "rename" then
			open_named(r.f)
		elseif r.act == "delete" then
			local keep = {}
			for _, x in ipairs(folders) do if x ~= r.f then keep[#keep + 1] = x end end
			folders = keep
			if shown_folder == r.f then shown_folder = nil; fact["fd.open"] = false end
			save(); show_list()
		end
	end)
	on("fd.delete", function()
		local f = shown_folder
		if not f then return end
		local keep = {}
		for _, x in ipairs(folders or {}) do if x ~= f then keep[#keep + 1] = x end end
		folders = keep
		shown_folder = nil
		fact["fd.open"] = false
		save()
		show_list()
	end)
	-- The same edits from Flamingo Plasma's app grid (KWin's overview,
	-- kwin/effects/flamingo-overview/contents/ui/AppGrid.qml), by the grid's
	-- places (bus.apps.grid's order), through logic/litewin.luau. Returns the
	-- place of a folder to open to be named (New Folder, Add to New Folder).
	if bus and bus.apps then
		local function at(k) return items[(tonumber(k) or -1) + 1] end
		local function place_of(f)
			for i, it in ipairs(items) do if it.kind == "folder" and it.f == f then return i - 1 end end
			return nil
		end
		local function changed() show_list(); prune(); save(); show_list() end
		bus.apps.edit = function(c)
			if type(folders) ~= "table" or type(c) ~= "table" then return nil end
			local it = at(c.k)
			if c.op == "drop" then
				drop((tonumber(c.k) or -1) * 1024 + (tonumber(c.onto) or -1))
			elseif c.op == "out" and it and it.kind == "folder" then
				if shown_folder == it.f then shown_folder = nil end
				if out_of(it.f, c.j) then changed() end
			elseif c.op == "rename" and it and it.kind == "folder" then
				local name = tostring(c.name or ""):gsub("^%s+", ""):gsub("%s+$", "")
				if name ~= "" then
					it.f.name = name
					it.f.new = nil
					save(); show_list()
				end
			elseif c.op == "delete" and it and it.kind == "folder" then
				local keep = {}
				for _, x in ipairs(folders) do if x ~= it.f then keep[#keep + 1] = x end end
				folders = keep
				if shown_folder == it.f then shown_folder = nil end
				save(); show_list()
			elseif c.op == "new" then
				local f = new_folder({})
				show_list(); save()
				return place_of(f)
			elseif c.op == "newwith" and it and it.kind == "app" and it.app.id then
				take_out(it.app, nil)
				local f = new_folder({ it.app.id })
				show_list(); save()
				return place_of(f)
			elseif c.op == "addto" and it and it.kind == "app" and it.app.id then
				local into = at(c.into)
				if not (into and into.kind == "folder") then return nil end
				take_out(it.app, into.f)
				remove(into.f.excluded, it.app.id)
				into.f.apps = into.f.apps or {}
				if not contains(into.f.apps, it.app.id) then into.f.apps[#into.f.apps + 1] = it.app.id end
				changed()
			elseif c.op == "desktop" and it and it.kind == "app" and it.app.id then
				to_desktop(it.app.id)
			end
			return nil
		end
	end
	on("fd.new_name", function()
		-- the rename entry starts empty ("Type new folder name"; an empty
		-- entry keeps the name it has)
		text["fd.name"] = ""
	end)

	-- ---- A dash item's menu (js/ui/appMenu.js AppMenu, as the dash makes it:
	-- favoritesSection, showSingleWindows). Rows, top to bottom: "Open
	-- Windows" and the item's windows; New Window (running, when the program
	-- has no new-window action of its own); the .desktop file's actions; Pin
	-- to Dash or Unpin; App Details (when GNOME Software is installed); Quit
	-- (running). A separator with nothing left on one side of it is hidden.
	local function now(kind, name)
		local ok, v = pcall(function() return (kind == "text" and text or fact)[name] end)
		return ok and v or nil
	end
	local function app_for(name, icon)
		local n = string.lower(name or "")
		local base = string.lower(((icon or ""):match("([^/]+)$") or ""):gsub("%.%w+$", ""))
		for _, a in ipairs(apps) do
			if string.lower(a.name or "") == n or string.lower(a.local_name or "") == n
				or string.lower(a.id or "") == n or string.lower(a.wmclass or "") == n then
				return a
			end
		end
		if base ~= "" then
			for _, a in ipairs(apps) do
				local ai = string.lower(((a.icon or ""):match("([^/]+)$") or ""):gsub("%.%w+$", ""))
				if ai == base or string.lower(a.id or "") == base then return a end
			end
		end
		return nil
	end
	local menu = {} -- the rows shown: { kind, label, act, arg }
	-- An item's rows (the scene's menu here, and Flamingo Plasma's KWin
	-- overview through bus.apps.menu). Its windows: pleamar-wm's (win.N.*),
	-- or what the desktop's compositor says (bus.item_windows, Flamingo
	-- Lite: logic/litewin.luau)
	local function rows_for(k)
		local pre = "win.dock.0." .. k .. "."
		-- the .desktop file logic/wm.luau matched to the item's windows, if any
		local id = now("text", "dk.id." .. k) or ""
		local name = now("text", "dk.nm." .. k) or ""
		if name == "" then name = now("text", pre .. "name") or "" end
		local app = nil
		if id ~= "" then
			for _, a in ipairs(apps) do if a.id == id then app = a end end
		end
		app = app or app_for(name, now("text", pre .. "icon"))
		local nwin = tonumber(now("fact", pre .. "windows")) or 0
		local pinned = now("fact", pre .. "pinned") == true
		local rows = {}
		local function add(kind, label, act, arg) rows[#rows + 1] = { kind = kind, label = label or "", act = act, arg = arg } end
		-- its windows (on the workspace shown, as pleamar-wm's dock counts them)
		local wins = {}
		if bus and bus.item_windows then
			for n, w in ipairs(bus.item_windows(k) or {}) do
				wins[#wins + 1] = { slot = w.id, title = (w.title ~= "" and w.title) or (app and (app.local_name or app.name)) or name, turn = n }
			end
		end
		for i = 0, 15 do
			if now("fact", "win." .. i .. ".open") == true and now("fact", "win." .. i .. ".pending") ~= true
				and tonumber(now("fact", "win." .. i .. ".dockat")) == k then
				local t = now("text", "win." .. i .. ".title") or ""
				wins[#wins + 1] = { slot = i, title = (t ~= "" and t) or (app and (app.local_name or app.name)) or name,
					turn = tonumber(now("fact", "win." .. i .. ".dockturn")) or i }
			end
		end
		table.sort(wins, function(a, b) return a.turn < b.turn end)
		if #wins >= 1 then
			add(2, "Open Windows")
			for _, w in ipairs(wins) do add(0, w.title, "window", w.slot) end
		end
		add(1)
		local acts = (app and app.actions) or {}
		local has_new = false
		for _, a in ipairs(acts) do if a.id == "new-window" then has_new = true end end
		if nwin > 0 and not has_new then add(0, "New Window", "new") end
		for _, a in ipairs(acts) do add(0, a.local_name or a.name or a.id, "exec", a.exec) end
		add(1)
		add(0, pinned and "Unpin" or "Pin to Dash", pinned and "unpin" or "pin")
		if app and app.id then add(0, "Add to Desktop", "desktop", app.id) end
		-- App Details: the app's page in the chosen store (tools/store.py;
		-- Settings › Apps › Default Apps › Store), GNOME Software's place
		if store_ok and app and app.id then
			add(1)
			add(0, "App Details", "exec", "python3 " .. home .. "/.config/pleamar/wm/tools/store.py details " .. app.id)
		end
		add(1)
		if nwin > 0 then add(0, "Quit", "quit") end
		-- separators with no item on one side, or doubled, go
		local out = {}
		for _, r in ipairs(rows) do
			if r.kind == 1 then
				local last = out[#out]
				if last and last.kind == 0 then out[#out + 1] = r end
			else
				out[#out + 1] = r
			end
		end
		while out[#out] and out[#out].kind == 1 do out[#out] = nil end
		return out
	end
	on("apm.build", function(k)
		k = tonumber(k) or 0
		-- (in the overview's dash, or a layout's dock or taskbar, always shown)
		if now("fact", "ov.open") ~= true and (tonumber(now("fact", "lay.mode")) or 0) == 0 then return end
		menu = rows_for(k)
		for j = 0, 23 do
			local r = menu[j + 1]
			text["apm.l." .. j] = (r and r.label) or ""
			fact["apm.k." .. j] = (r and r.kind) or 0
		end
		fact["apm.n"] = math.min(#menu, 24)
		fact["apm.open"] = k
	end)
	-- a row chosen: what the logic does itself (an action, Add to Desktop),
	-- or what the desktop's compositor does (bus.item_act, Flamingo Lite),
	-- or what the scene asks pleamar-wm (apm.do)
	local function do_row(k, r)
		if r.act == "desktop" then
			to_desktop(r.arg)
			return true
		end
		if r.act == "exec" then
			pcall(sys.call, "apps.launch", r.arg)
			fact["ov.open"] = false
			return true
		end
		if bus and bus.item_act then
			bus.item_act(k, r.act, r.arg)
			fact["ov.open"] = false
			return true
		end
		return false
	end
	if bus and bus.apps then
		-- (Flamingo Plasma's dash in KWin's overview: Dash.qml)
		bus.apps.menu = function(k)
			local list = {}
			for _, r in ipairs(rows_for(tonumber(k) or 0)) do
				list[#list + 1] = { kind = r.kind, label = r.label or "" }
			end
			return list
		end
		bus.apps.menu_pick = function(k, j)
			local r = rows_for(tonumber(k) or 0)[(tonumber(j) or -1) + 1]
			if r and r.kind == 0 then do_row(tonumber(k) or 0, r) end
		end
	end
	on("apm.pick", function(j)
		local r = menu[(tonumber(j) or -1) + 1]
		if not r then return end
		local k = tonumber(now("fact", "apm.at")) or 0
		if do_row(k, r) then return end
		local code = ({ new = 1, pin = 2, unpin = 3, quit = 4, window = 10 })[r.act]
		if not code then return end
		fact["apm.it"] = k
		if r.act == "window" then fact["apm.w"] = r.arg end
		fact["apm.do"] = 0
		fact["apm.do"] = code
	end)
	on("sr.launch", function(i) launch(found[i + 1]) end)

	-- GNOME matches the name, generic name, keywords and description; names
	-- starting with the words typed come first.
	local function score(app, q)
		local fields = { app.local_name or app.name or "", app.name or "", app.generic_name or "", app.keywords or "", app.comment or "" }
		local best = 0
		for k, f in ipairs(fields) do
			local s = string.lower(f)
			local at = string.find(s, q, 1, true)
			if at then
				local v = (at == 1 or string.sub(s, at - 1, at - 1) == " ") and 3 or 1
				if k == 1 then v = v + 2 end
				if v > best then best = v end
			end
		end
		return best
	end

	local search
	-- type-to-search while an app has the keyboard focus (appDisplay.js): the
	-- letter starts the search, in the entry
	on("key_down", function(name)
		local ok, kf = pcall(function() return fact["ag.kf"] end)
		local ok2, skf = pcall(function() return fact["sr.kf"] end)
		local in_grid = ok and (tonumber(kf) or -1) >= 0
		local in_results = ok2 and (tonumber(skf) or -1) >= 0
		-- with results the entry is passive (it takes no keys): the letters
		-- come here, as they do while a result has the focus
		local passive = fact["ov.searching"] == true and #found > 0
		if not (in_grid or in_results or passive) or type(name) ~= "string" then return end
		local ch = (name == "space") and " " or name
		if name == "BackSpace" then
			-- (back in the entry, one letter off)
			fact["ag.kf"] = -1
			fact["sr.kf"] = -1
			local q = (text["ov.query"] or "")
			q = q:sub(1, math.max(#q - 1, 0))
			text["ov.query"] = q
			focus("ov.query")
			search(q)
			return
		end
		if #ch ~= 1 or not ch:match("[%w%p ]") then return end
		fact["ag.kf"] = -1
		fact["sr.kf"] = -1
		local q = (text["ov.query"] or "") .. ch
		text["ov.query"] = q
		focus("ov.query")
		search(q)
	end)
	search = function(value)
		local q = string.lower(value or "")
		if q == "" then
			fact["ov.searching"] = false
			found = {}
			model.found = {}
			return
		end
		local hits = {}
		for _, app in ipairs(apps) do
			if not app.terminal or true then
				local s = score(app, q)
				if s > 0 then table.insert(hits, { s = s, app = app }) end
			end
		end
		table.sort(hits, function(a, b)
			if a.s ~= b.s then return a.s > b.s end
			return (a.app.local_name or a.app.name) < (b.app.local_name or b.app.name)
		end)
		found = {}
		local rows = {}
		for i = 1, math.min(#hits, 8) do
			found[i] = hits[i].app
			rows[i] = { name = hits[i].app.local_name or hits[i].app.name, icon = icon_of(hits[i].app.icon) }
		end
		model.found = rows
		fact["ov.searching"] = true
	end
	on("text:ov.query", function(value) search(value) end)
	-- (Flamingo Plasma's KWin overview: its search asks here, logic/litewin.luau)
	if bus and bus.apps then
		bus.apps.search = function(q)
			search(q)
			local rows = {}
			for k, app in ipairs(found) do rows[k] = { n = app.local_name or app.name or "", i = icon_of(app.icon) or "" } end
			return rows
		end
		bus.apps.launch_found = function(i) launch(found[(tonumber(i) or -1) + 1]) end
	end
end
