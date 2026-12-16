-- The taskbar's start menu (parts/taskbar/startmenu.plm; Zorin Menu, which
-- is ArcMenu's Zorin layout): the categories (the icon theme's own colour
-- icons, applications-games…), a category's apps, a search over the apps;
-- the user, the places (xdg-user-dir), Software, Settings, Appearance.
return function()
	local home = sys.ask("env", "HOME") or ""
	local TOOLS = home .. "/.config/pleamar/wm/tools/"
	local CATS = {
		{ name = "Accessories", cats = { "Utility" }, icon = "applications-accessories" },
		{ name = "Development", cats = { "Development" }, icon = "applications-development" },
		{ name = "Education", cats = { "Education" }, icon = "applications-education" },
		{ name = "Games", cats = { "Game" }, icon = "applications-games" },
		{ name = "Graphics", cats = { "Graphics" }, icon = "applications-graphics" },
		{ name = "Internet", cats = { "Network" }, icon = "applications-internet" },
		{ name = "Office", cats = { "Office" }, icon = "applications-office" },
		{ name = "Science", cats = { "Science" }, icon = "applications-science" },
		{ name = "Sound & Video", cats = { "AudioVideo", "Audio", "Video" }, icon = "applications-multimedia" },
		{ name = "System Tools", cats = { "System", "Settings" }, icon = "applications-system" },
		{ name = "Other", cats = {}, icon = "applications-other" },
	}
	-- the right column's icons and the power buttons' (sm.ic.$k)
	local PLACE_ICONS = { "user-home-symbolic", "user-desktop-symbolic", "folder-documents-symbolic", "folder-download-symbolic",
		"folder-music-symbolic", "folder-pictures-symbolic", "folder-videos-symbolic", "system-software-install-symbolic",
		"preferences-system-symbolic", { "focus-windows-symbolic", "view-app-grid-symbolic", "view-grid-symbolic" },
		"system-log-out-symbolic", { "system-reboot-symbolic", "view-refresh-symbolic" } }
	-- (an entry that is a list: the first of its names the theme has)
	local XDG = { "DESKTOP", "DOCUMENTS", "DOWNLOAD", "MUSIC", "PICTURES", "VIDEOS" }
	local apps = {}
	local shown_cats = {}     -- the categories with apps, as smcats has them: { def, apps }
	local list = {}           -- the apps smapps shows
	local paths = { home }    -- the places
	local software = nil
	local icon_file = {}      -- name -> path

	local function has_cat(a, cs)
		local c = ";" .. (a.categories or "") .. ";"
		for _, k in ipairs(cs) do
			if c:find(";" .. k .. ";", 1, true) then return true end
		end
		return false
	end
	local function lname(a) return string.lower(a.local_name or a.name or "") end
	local function ic(name) return icon_file[name] or "" end
	local function show_apps(t)
		list = t
		local rows = {}
		for i, a in ipairs(t) do
			if i > 200 then break end
			rows[i] = { name = a.local_name or a.name or "", icon = ic(a.icon or "") }
		end
		model.smapps = rows
	end
	local function show_cats()
		shown_cats = {}
		local claimed = {}
		for _, c in ipairs(CATS) do
			local mine = {}
			for _, a in ipairs(apps) do
				local key = a.id or a.name
				if not claimed[key] and (#c.cats == 0 or has_cat(a, c.cats)) then
					claimed[key] = true
					mine[#mine + 1] = a
				end
			end
			table.sort(mine, function(x, y) return lname(x) < lname(y) end)
			if #mine > 0 then shown_cats[#shown_cats + 1] = { def = c, apps = mine } end
		end
		local rows = {}
		for i, c in ipairs(shown_cats) do rows[i] = { name = c.def.name, icon = ic(c.def.icon) } end
		model.smcats = rows
	end
	-- the icons: the theme's, found as GTK would (tools/icon-path.py)
	local function find_icons(size, names, done)
		local want = {}
		for _, n in ipairs(names) do if n ~= "" and icon_file[n] == nil then want[#want + 1] = n end end
		if #want == 0 then done() return end
		local args = { TOOLS .. "icon-path.py", tostring(size) }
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
	-- what is open now, made again (a program came or went): the category or
	-- the search, not the apps it had then
	local open_cat, search = nil, nil
	local function again()
		local view = fact["sm.view"]
		if view == 2 then
			search(text["sm.q"] or "", true)
		elseif view == 1 and open_cat then
			local t = {}
			for _, c in ipairs(shown_cats) do if c.def.name == open_cat then t = c.apps end end
			show_apps(t)
		end
	end
	local function refresh()
		local names = {}
		for _, c in ipairs(CATS) do names[#names + 1] = c.icon end
		find_icons(32, names, function()
			show_cats()
			local an = {}
			for _, a in ipairs(apps) do an[#an + 1] = a.icon or "" end
			find_icons(32, an, function() show_cats(); again() end)
		end)
	end
	-- a new icon theme (or Tint Icons): found again
	on("icons.reload", function() icon_file = {}; refresh() end)
	require("logic/applist")(function(l)
		apps = l or {}
		-- Software: the chosen app store (Settings › Apps › Default Apps › Store)
		run("python3", { home .. "/.config/pleamar/wm/tools/store.py", "current" }, function(out, code)
			local ok, v = pcall(json.decode, out or "{}")
			software = (code == 0 and ok and type(v) == "table" and v.id) and v or nil
			fact["sm.sw"] = software ~= nil
		end)
		refresh()
	end)
	local flat = {}
	for _, n in ipairs(PLACE_ICONS) do
		if type(n) == "table" then for _, m in ipairs(n) do flat[#flat + 1] = m end else flat[#flat + 1] = n end
	end
	local function first(n)
		if type(n) ~= "table" then return ic(n) end
		for _, m in ipairs(n) do if ic(m) ~= "" then return ic(m) end end
		return ""
	end
	find_icons(16, flat, function()
		for k, n in ipairs(PLACE_ICONS) do text["sm.ic." .. (k - 1)] = first(n) end
	end)
	-- the start button: the distribution's logo (os-release's LOGO, its
	-- symbolic form first, then the distribution's own names), before the
	-- icon theme's start-here: Adwaita's is GNOME's foot, whatever the
	-- distribution (2026-12-07); drawn in the accent colour (taskbar.plm)
	local function start_logo(logo, id)
		local START = {}
		local function add(n) if n and n ~= "" then START[#START + 1] = n end end
		if logo ~= "" then add(logo .. "-symbolic"); add(logo) end
		if id ~= "" then add("distributor-logo-" .. id .. "-symbolic"); add("distributor-logo-" .. id); add(id .. "-logo"); add(id) end
		for _, n in ipairs({ "distributor-logo-symbolic", "distributor-logo", "start-here-symbolic", "start-here", "start-here-kde" }) do add(n) end
		find_icons(32, START, function()
			local p = first(START)
			text["sm.start_icon"] = p
			fact["sm.has_start"] = p ~= ""
		end)
	end
	run("python3", { "-c", [[
import shlex
d = {}
try:
    for l in open("/etc/os-release"):
        k, _, v = l.strip().partition("=")
        if k and v:
            d[k] = (shlex.split(v) or [""])[0]
except OSError:
    pass
print(d.get("LOGO", ""))
print(d.get("ID", ""))
]] }, function(out)
		local logo, id = (out or ""):match("^([^\n]*)\n([^\n]*)")
		start_logo(logo or "", id or "")
	end)

	-- who is logged in: the name, the picture (~/.face, AccountsService's)
	local user = sys.ask("env", "USER") or ""
	text["sm.user"] = user
	run("python3", { "-c", [[
import os, pwd, sys
u = sys.argv[1]
try:
    n = pwd.getpwnam(u).pw_gecos.split(",")[0]
except Exception:
    n = ""
print(n or u)
for p in (os.path.expanduser("~/.face"), "/var/lib/AccountsService/icons/" + u):
    if os.access(p, os.R_OK):
        print(p)
        break
else:
    print("")
import subprocess
for d in ("DESKTOP", "DOCUMENTS", "DOWNLOAD", "MUSIC", "PICTURES", "VIDEOS"):
    try:
        print(subprocess.run(["xdg-user-dir", d], capture_output=True, text=True, timeout=3).stdout.strip())
    except Exception:
        print("")
]], user }, function(out, code)
		local lines = {}
		for line in ((out or "") .. "\n"):gmatch("([^\n]*)\n") do lines[#lines + 1] = line end
		if lines[1] and lines[1] ~= "" then text["sm.user"] = lines[1] end
		-- (only one it found: tools/user-face.py, below, may have answered first)
		if (lines[2] or "") ~= "" then
			text["sm.avatar"] = lines[2]
			fact["sm.has_avatar"] = true
		end
		local fallback = { "Desktop", "Documents", "Downloads", "Music", "Pictures", "Videos" }
		for k = 1, #XDG do
			local p = lines[2 + k] or ""
			paths[k + 1] = (p ~= "" and p) or (home .. "/" .. fallback[k])
		end
	end)

	-- (the picture AccountsService has, which KDE's and GNOME's account
	-- settings set and need not copy into its icons folder: tools/user-face.py)
	run("python3", { home .. "/.config/pleamar/wm/tools/user-face.py", user }, function(out, code)
		local pic = code == 0 and ((out or ""):match("^[^\n]*\n([^\n]*)") or "") or ""
		if pic ~= "" then
			text["sm.avatar"] = pic
			fact["sm.has_avatar"] = true
		end
	end)
	-- the search is typed here (its field is passive), so Ctrl+A is too: the
	-- whole of it marked (sm.all), and the next letter or Backspace replaces it
	local ctrl = false
	on("key_up", function(name)
		if name == "Control_L" or name == "Control_R" then ctrl = false end
	end)
	on("sm.opened", function()
		ctrl = false
		fact["sm.all"] = false
		fact["sm.view"] = 0
		fact["sm.scroll"] = 0
		fact["sm.kf"] = -1
		text["sm.q"] = ""
	end)
	on("sm.cat", function(i)
		local c = shown_cats[(tonumber(i) or -1) + 1]
		if not c then return end
		text["sm.title"] = c.def.name
		open_cat = c.def.name
		show_apps(c.apps)
		fact["sm.scroll"] = 0
		fact["sm.view"] = 1
	end)
	-- the search: the name first, then generic name, keywords, description
	search = function(q, keep)
		q = string.lower(q or "")
		if q == "" then
			if fact["sm.view"] == 2 then fact["sm.view"] = 0; fact["sm.kf"] = -1 end
			return
		end
		local scored = {}
		for _, a in ipairs(apps) do
			local best = 0
			for k, f in ipairs({ a.local_name or a.name or "", a.name or "", a.generic_name or "", a.keywords or "", a.comment or "" }) do
				local s = string.lower(f)
				local at = string.find(s, q, 1, true)
				if at then
					local v = ((at == 1 or s:sub(at - 1, at - 1) == " ") and 3 or 1) + (k == 1 and 2 or 0)
					if v > best then best = v end
				end
			end
			if best > 0 then scored[#scored + 1] = { a = a, s = best } end
		end
		table.sort(scored, function(x, y) if x.s ~= y.s then return x.s > y.s end return lname(x.a) < lname(y.a) end)
		local t = {}
		for i, x in ipairs(scored) do if i <= 40 then t[i] = x.a end end
		show_apps(t)
		if keep then return end
		fact["sm.scroll"] = 0
		fact["sm.kf"] = 0
		fact["sm.view"] = 2
	end
	on("text:sm.q", search)
	-- the entry takes no key while the arrows move along the list (it is
	-- passive unless a search found nothing): the letters come here and are
	-- typed into it, as the overview's search does (logic/apps.luau)
	on("key_down", function(name)
		if fact["menu.open"] ~= "start" or type(name) ~= "string" then return end
		local passive = fact["sm.view"] ~= 2 or #list > 0
		if not passive then return end
		local q = text["sm.q"] or ""
		if name == "Control_L" or name == "Control_R" then ctrl = true return end
		if ctrl then
			if name == "a" or name == "A" then fact["sm.all"] = q ~= "" end
			return
		end
		local all = fact["sm.all"] == true
		if all and name ~= "Shift_L" and name ~= "Shift_R" then fact["sm.all"] = false end
		if name == "BackSpace" or (name == "Delete" and all) then
			q = all and "" or q:sub(1, math.max(#q - 1, 0))
		else
			local ch = (name == "space") and " " or name
			if #ch ~= 1 or not ch:match("[%w%p ]") then return end
			q = (all and "" or q) .. ch
		end
		text["sm.q"] = q
		focus("sm.q")
		search(q)
	end)
	on("sm.launch", function(j)
		local a = list[(tonumber(j) or -1) + 1]
		if a and a.exec then pcall(sys.call, "apps.launch", a.exec) end
	end)
	-- 0..6 the places (in the file manager), 7 Software, 8 Settings, 9 Appearance
	on("sm.place", function(k)
		k = tonumber(k) or -1
		if k >= 0 and k <= 6 then
			local p = paths[k + 1] or home
			pcall(sys.call, "apps.launch", "xdg-open '" .. p:gsub("'", "'\\''") .. "'")
		elseif k == 7 and software then
			pcall(sys.call, "apps.launch", "python3 " .. home .. "/.config/pleamar/wm/tools/store.py launch")
		elseif k == 8 then
			emit("st.open", -1)
		elseif k == 9 then
			emit("st.open", 5)
		end
	end)
end
