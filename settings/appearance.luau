-- Settings › Appearance: color-scheme, accent-color and the background, as
-- GNOME keeps them (gsettings), with the shell told at once.

local ACCENTS = { "blue", "teal", "green", "yellow", "orange", "red", "pink", "purple", "slate" }
-- where wallpapers are installed (GNOME's, and the distribution's)
-- (every XDG data folder's backgrounds/ and wallpapers/, the user's own first:
-- installer.sh puts GNOME's, converted, in ~/.local/share/wallpapers/gnome)
local WALL_DIRS = {}
do
	local home = sys.ask("env", "HOME") or ""
	local dh = sys.ask("env", "XDG_DATA_HOME") or ""
	if dh == "" then dh = home .. "/.local/share" end
	local dd = sys.ask("env", "XDG_DATA_DIRS") or ""
	if dd == "" then dd = "/usr/local/share:/usr/share" end
	local seen = {}
	local function add(d)
		if d ~= "" and not seen[d] then seen[d] = true; WALL_DIRS[#WALL_DIRS + 1] = d end
	end
	add(dh .. "/wallpapers")
	for d in (dd .. ":/usr/share"):gmatch("[^:]+") do
		add(d .. "/backgrounds"); add(d .. "/wallpapers")
	end
end

-- the shell's own wallpaper when GNOME's is not one pleamar can draw (an XML
-- slideshow, a .jxl): tools/default-wallpaper.py finds it, as the shell does

local function drawable(p)
	local ext = (p:match("%.(%w+)$") or ""):lower()
	return p:sub(1, 1) == "/" and (ext == "png" or ext == "jpg" or ext == "jpeg" or ext == "webp" or ext == "gif" or ext == "apng"
		or ext == "mp4" or ext == "webm" or ext == "mkv" or ext == "mov" or ext == "m4v")   -- videos: logic/wallvideo.luau (the shell)
end

local function unquote(s)
	s = (s or ""):gsub("%s+$", "")
	return (s:gsub("^'(.*)'$", "%1"))
end

local function tell_shell(cmd)
	local ok, err = pcall(sys.call, "say", "wm", cmd)
	if not ok then log("appearance: the shell did not hear", cmd, err) end
end

-- ---- Themes (tools/theme.py): Rewaita's palettes and Adaptive (matugen)
local ROLE = { bg = "window-bg-color", fg = "window-fg-color", view = "view-bg-color", hb = "headerbar-bg-color",
	hbfg = "headerbar-fg-color", card = "card-bg-color", pop = "popover-bg-color", side = "sidebar-bg-color",
	acc = "accent", accfg = "accent-fg", red = "red-1", green = "green-1", yellow = "yellow-1" }

local function channels(hex)
	hex = tostring(hex or "#000000"):gsub("#", "")
	if #hex == 3 then hex = hex:gsub(".", "%0%0") end
	return (tonumber(hex:sub(1, 2), 16) or 0) / 255, (tonumber(hex:sub(3, 4), 16) or 0) / 255, (tonumber(hex:sub(5, 6), 16) or 0) / 255
end

-- the palette's th.* facts from theme.json (the same in logic/prefs.luau)
local function theme_facts(st)
	if type(st) ~= "table" or not st.roles or st.id == "default" then
		fact["th.on"] = false
		return
	end
	for k, key in pairs(ROLE) do
		local r, g, b = channels(st.roles[key])
		fact["th." .. k .. ".r"] = r
		fact["th." .. k .. ".g"] = g
		fact["th." .. k .. ".b"] = b
	end
	fact["th.dark"] = st.dark ~= false
	fact["th.on"] = true
end

return function()
	local walls, current = {}, ""
	local added_flags = {}

	-- the pictures are shown as small thumbnails (tools/thumbs.py), made once:
	-- the wallpapers themselves are megapixels each, and loading 48 of them
	-- held the rest of the window up for seconds
	local thumb_of, asked_thumb = {}, {}
	local wthumb_update         -- the Layout tiles' wallpaper (below)
	local THUMBS = (sys.ask("env", "HOME") or "") .. "/.config/pleamar/wm/tools/thumbs.py"
	local show_walls
	local function want_thumbs()
		local list = {}
		for _, p in ipairs(walls) do
			if thumb_of[p] == nil and not asked_thumb[p] then asked_thumb[p] = true; list[#list + 1] = p end
		end
		-- (the one in use, for the Layout tiles, though it is not in the list)
		if current ~= "" and thumb_of[current] == nil and not asked_thumb[current] then
			asked_thumb[current] = true; list[#list + 1] = current
		end
		if #list == 0 then return end
		local args = { THUMBS }
		for _, p in ipairs(list) do args[#args + 1] = p end
		run("python3", args, function(out)
			local j = 0
			for line in ((out or "") .. "\n"):gmatch("([^\n]*)\n") do
				j = j + 1
				if list[j] then thumb_of[list[j]] = (line ~= "" and line) or list[j] end
			end
			show_walls()
		end)
	end
	show_walls = function()
		local rows = {}
		for i, p in ipairs(walls) do
			rows[i] = { thumb = thumb_of[p] or "", chosen = (p == current), added = added_flags[i] == true }
		end
		model["ap.walls"] = rows
		wthumb_update()
		want_thumbs()
	end

	-- the Layout tiles' desktops: the wallpaper in use, as the shell shows it
	-- (in the theme's colours with Adapt to Theme Colors: tools/wall-adapt.py
	-- thumb maps the thumbnail, or gives it back as it is when the option is
	-- off or no theme is on). Again when the wallpaper, the theme or the
	-- option changes.
	local ADAPT_TOOL = (sys.ask("env", "HOME") or "") .. "/.config/pleamar/wm/tools/wall-adapt.py"
	local wt_gen, wt_src = 0, nil
	local function wt_set(t)
		if text["ap.wthumb"] ~= t then text["ap.wthumb"] = t end
		fact["ap.has_wthumb"] = t ~= ""
	end
	wthumb_update = function(force)
		local t = thumb_of[current] or ""
		if t == "" then wt_src = nil; wt_set(""); return end
		if t == wt_src and not force then return end
		wt_src = t
		wt_gen = wt_gen + 1
		local mine = wt_gen
		-- (the plain one at once if nothing is shown yet)
		if text["ap.wthumb"] == "" then wt_set(t) end
		run("python3", { ADAPT_TOOL, "thumb", t }, function(out, code)
			if mine ~= wt_gen then return end
			local p = (out or ""):gsub("%s+$", "")
			wt_set((code == 0 and p ~= "") and p or t)
		end)
	end

	-- what is set now
	run("gsettings", { "get", "org.gnome.desktop.interface", "color-scheme" }, function(out)
		local v = unquote(out)
		fact["style"] = (v == "prefer-dark" and "dark") or (v == "prefer-light" and "light") or "default"
	end)
	run("gsettings", { "get", "org.gnome.desktop.interface", "accent-color" }, function(out, code)
		local name = unquote(out)
		for _, a in ipairs(ACCENTS) do
			if a == name then fact["accent"] = name end
		end
	end)
	run("gsettings", { "get", "org.gnome.desktop.background", "picture-uri" }, function(out)
		current = unquote(out):gsub("^file://", "")
		if not drawable(current) then
			local home_ = sys.ask("env", "HOME") or ""
			run("python3", { home_ .. "/.config/pleamar/wm/tools/default-wallpaper.py", current }, function(o)
				local d = (o or ""):gsub("%s+$", "")
				log("appearance: GNOME's background is", current, "- showing", d)
				current = d
				show_walls()
			end)
			return
		end
		show_walls()
	end)
	-- the pictures: the ones added with "Add Picture…" first (GNOME's
	-- BgRecentSource, ~/.local/share/backgrounds), then the installed ones
	local added_dir = nil
	-- the helper beside this scene (run's working folder is not the scene's)
	local home = sys.ask("env", "HOME") or ""
	local PICK = home .. "/.config/pleamar/wm/tools/pick-image.sh"
	local system_walls = {}
	-- installed pictures taken off the list (their remove button)
	local hidden = {}
	run("sh", { "-c", "cat \"$HOME/.config/flamingo/hidden-wallpapers\" 2>/dev/null" }, function(out)
		for line in (out or ""):gmatch("[^\n]+") do hidden[line] = true end
	end)   -- (read before the folders are walked, which takes longer)
	local function find(dirs, cb)
		local args = {}
		for _, d in ipairs(dirs) do args[#args + 1] = d end
		for _, a in ipairs({ "-maxdepth", "3", "-type", "f", "(", "-iname", "*.png", "-o", "-iname", "*.jpg",
			"-o", "-iname", "*.jpeg", "-o", "-iname", "*.webp", "-o", "-iname", "*.gif", "-o", "-iname", "*.apng",
			"-o", "-iname", "*.mp4", "-o", "-iname", "*.webm", "-o", "-iname", "*.mkv", "-o", "-iname", "*.mov", "-o", "-iname", "*.m4v", ")" }) do
			args[#args + 1] = a
		end
		run("find", args, function(out)
			local list = {}
			for line in (out or ""):gmatch("[^\n]+") do list[#list + 1] = line end
			table.sort(list)
			cb(list)
		end)
	end
	local function rebuild(added)
		walls, added_flags = {}, {}
		for _, p in ipairs(added) do
			if #walls < 48 then walls[#walls + 1] = p; added_flags[#walls] = true end
		end
		for _, p in ipairs(system_walls) do
			if #walls < 48 and not hidden[p] then walls[#walls + 1] = p end
		end
		show_walls()
	end
	local function reload_added()
		if not added_dir then rebuild({}) return end
		find({ added_dir }, rebuild)
	end
	find(WALL_DIRS, function(list)
		system_walls = list
		run("sh", { PICK, "folder" }, function(out, code)
			added_dir = (out or ""):gsub("%s+$", "")
			if added_dir == "" then added_dir = nil end
			log("appearance: added pictures in", tostring(added_dir), "(" .. tostring(code) .. ")")
			reload_added()
		end)
	end)

	-- (an Adaptive theme follows the new picture: set once apply_theme exists, below)
	local on_wall_changed = nil
	local function choose(p)
		current = p
		show_walls()
		local uri = "file://" .. p
		run("gsettings", { "set", "org.gnome.desktop.background", "picture-uri", uri }, function() end)
		run("gsettings", { "set", "org.gnome.desktop.background", "picture-uri-dark", uri }, function() end)
		-- a picture is drawn from wall.path; a video is played by the shell
		-- (logic/wallvideo.luau reads picture-uri again: wall.reload)
		local ext = (p:match("%.(%w+)$") or ""):lower()
		if not (ext == "mp4" or ext == "webm" or ext == "mkv" or ext == "mov" or ext == "m4v") then
			tell_shell("text wall.path " .. p)
		end
		after(300, function() tell_shell("emit wall.reload") end)
		if on_wall_changed then on_wall_changed() end
	end

	-- Add Picture…: the portal's file chooser (tools/pick-image.sh)
	on("ap.add", function()
		run("sh", { PICK, "pick" }, function(out, code)
			local p = (out or ""):gsub("%s+$", "")
			if code ~= 0 then log("appearance: the file chooser failed (" .. tostring(code) .. ")") end
			if p ~= "" and drawable(p) then
				reload_added()
				choose(p)
			elseif p ~= "" then
				log("appearance: not a picture pleamar can draw:", p)
			end
		end)
	end)
	on("ap.remove", function(i)
		local k = (tonumber(i) or -1) + 1
		local p = walls[k]
		if not p then return end
		if added_flags[k] then
			run("sh", { PICK, "remove", p }, function() reload_added() end)
		else
			-- an installed one can't be deleted (it is the system's): hidden
			hidden[p] = true
			run("python3", { "-c", "import os,sys;d=os.path.expanduser('~/.config/flamingo');os.makedirs(d,exist_ok=True);open(os.path.join(d,'hidden-wallpapers'),'a').write(sys.argv[1]+'\\n')", p }, function() end)
			reload_added()
		end
	end)

	local home2 = sys.ask("env", "HOME") or ""
	local THEME = home2 .. "/.config/pleamar/wm/tools/theme.py"
	local themes = {}            -- the tiles, as ap.themes has them: { id, name, preview, sec, pos, palette, single }
	local cur = { id = "default" }
	local has_matugen = true
	local shot = 0               -- Adaptive's pictures are made again: a new version each time
	local STYLE_ID = { default = "default", system = "default", light = "light", dark = "dark" }
	local cur_style = "default"   -- (an enum fact reads back as its place, not its name)
	local function chosen_id()
		if cur.id == "default" or cur.id == nil then return STYLE_ID[cur_style] or "default" end
		if cur.id == "adaptive" then return "adaptive-dark" end
		return cur.id
	end
	local function show_themes()
		local want = chosen_id()
		local rows, single = {}, false
		local csec, cpos = -1, 0
		for i, t in ipairs(themes) do
			local on = t.id == want
			if on then single = t.single; csec, cpos = t.sec, t.pos end
			local pic = t.preview
			if t.sec == 2 and shot > 0 then pic = pic .. "?" .. shot end
			rows[i] = { preview = pic, name = t.name, sec = t.sec, pos = t.pos, chosen = on }
		end
		model["ap.themes"] = rows
		fact["ap.single"] = single
		-- Adapt to Theme Colors: not for GNOME's own styles, nor Adaptive
		-- (made from the wallpaper itself); tools/wall-adapt.py agrees
		fact["ap.adapt_ok"] = not (want == "default" or want == "light" or want == "dark" or tostring(want):sub(1, 8) == "adaptive")
		-- the row Style shows while it is not expanded: the chosen one's
		-- (none chosen: the first section's first row)
		if csec < 0 and themes[1] then csec, cpos = themes[1].sec, 0 end
		fact["ap.csec"] = csec
		fact["ap.cpos"] = cpos
		-- a palette theme's own accents (theme.json: accents, accent_names), up to 16
		local accs = type(cur.accents) == "table" and #cur.accents > 0 and cur.accents or nil
		if accs then
			local names = type(cur.accent_names) == "table" and cur.accent_names or {}
			local n = math.min(#accs, 16)
			local sel = 0
			for k = 1, n do
				local r, g, b = channels(accs[k])
				fact["ap.ac." .. (k - 1) .. ".r"] = r
				fact["ap.ac." .. (k - 1) .. ".g"] = g
				fact["ap.ac." .. (k - 1) .. ".b"] = b
				text["ap.acl." .. (k - 1)] = tostring(names[k] or ("Accent " .. k))
				if names[k] ~= nil and names[k] == cur.accent_name then sel = k - 1 end
			end
			fact["ap.acn"] = n
			fact["ap.acsel"] = sel
		end
		fact["ap.tacc"] = accs ~= nil
	end
	local function took(out, code)
		fact["ap.busy"] = false
		if code ~= 0 then log("appearance: theme.py:", out) return false end
		local ok, st = pcall(json.decode, out or "")
		if not ok or type(st) ~= "table" then log("appearance: theme.py said", out) return false end
		cur = st
		if tostring(st.id):sub(1, 8) == "adaptive" then shot = shot + 1 end
		theme_facts(st)
		wthumb_update(true)
		show_themes()
		tell_shell("emit th.reload")
		return true
	end
	-- the accent asked for: the palette's own by name when the theme has it
	-- (Catppuccin Mocha's Mauve stays Mauve in Latte), else GNOME's nearest
	local function accent_want(name)
		-- (an enum fact reads back as its place)
		local g = fact["accent"]
		if tonumber(g) then g = ACCENTS[tonumber(g) + 1] end
		if type(g) ~= "string" or not g:match("^%a+$") then g = cur.accent_gnome or "blue" end
		return tostring(name or cur.accent_name or "") .. "/" .. g
	end
	local function apply_theme(id, done, name)
		fact["ap.busy"] = true
		run("python3", { THEME, "apply", id, accent_want(name), current }, function(out, code)
			local ok = took(out, code)
			if done then done(ok) end
		end)
	end
	on_wall_changed = function()
		if tostring(cur.id):sub(1, 8) == "adaptive" then apply_theme(cur.id) end
	end
	run("python3", { THEME, "list" }, function(out, code)
		local ok, l = pcall(json.decode, out or "")
		if code ~= 0 or not ok or type(l) ~= "table" then log("appearance: theme list:", out) return end
		themes = {}
		local n = { [0] = 0, 0, 0, 0, 0, 0 }
		for _, t in ipairs(l.themes or {}) do
			local sec = tonumber(t.sec) or 2
			themes[#themes + 1] = { id = t.id, name = t.name, preview = t.preview, sec = sec, pos = n[sec],
				palette = t.palette == true, single = t.single == true }
			n[sec] = n[sec] + 1
		end
		for k = 0, 5 do fact["ap.sn." .. k] = n[k] end
		has_matugen = l.matugen == true
		show_themes()
	end)
	run("python3", { THEME, "current" }, function(out)
		local ok, st = pcall(json.decode, out or "")
		if ok and type(st) == "table" then cur = st; theme_facts(st); show_themes() end
	end)
	on("fact:style", function() show_themes() end)
	-- the style GNOME has (read at the top too; this one marks its tile)
	run("gsettings", { "get", "org.gnome.desktop.interface", "color-scheme" }, function(out)
		local v = unquote(out)
		cur_style = (v == "prefer-dark" and "dark") or (v == "prefer-light" and "light") or "default"
		fact["style"] = cur_style
		show_themes()
	end)

	-- GNOME's styles: 0 Default (light programs, dark shell), 1 Light, 2 Dark
	local function set_style(v)
		local style = ({ [0] = "default", [1] = "light", [2] = "dark" })[tonumber(v) or 0] or "default"
		local scheme = ({ default = "default", light = "prefer-light", dark = "prefer-dark" })[style]
		fact["style"] = style
		cur_style = style
		run("gsettings", { "set", "org.gnome.desktop.interface", "color-scheme", scheme }, function() end)
		tell_shell("fact style " .. style)
		show_themes()
	end
	-- the shell lays a picture of the screen over everything first and fades
	-- it once the change is made (parts/wm/transition.plm: sty.cap, then
	-- sty.release); the change waits 300 ms for the picture
	local function covered(f)
		tell_shell("emit sty.cap")
		after(300, function()
			f(function() after(150, function() tell_shell("emit sty.release") end) end)
		end)
	end
	local function pick_style(v, done)
		done = done or function() end
		if cur.id ~= "default" then
			-- off with the theme first (its GTK and Qt colours), then the style
			apply_theme("default", function() set_style(v); done() end)
		else
			set_style(v)
			done()
		end
	end
	on("ap.theme", function(i)
		local t = themes[(tonumber(i) or -1) + 1]
		if not t then return end
		if t.sec == 0 then
			covered(function(done) pick_style(({ default = 0, light = 1, dark = 2 })[t.id] or 0, done) end)
		elseif t.sec == 2 and not has_matugen then
			-- (looked for again: it may have been installed meanwhile)
			run("sh", { "-c", "command -v matugen" }, function(out, code)
				if code == 0 then has_matugen = true; apply_theme(t.id)
				else fact["ap.need_mat"] = true end
			end)
		else
			covered(function(done) apply_theme(t.id, done) end)
		end
	end)
	-- ---- Style › Adapt Applications (tools/adapt-apps.py): the switch and the
	-- installed programs it can adapt, each in or out
	local AA = home .. "/.config/pleamar/wm/tools/adapt-apps.py"
	local aa_on, aa_apps = false, {}
	local function aa_read()
		run("python3", { AA, "list" }, function(out, code)
			local ok, l = pcall(json.decode, out or "")
			if code ~= 0 or not ok or type(l) ~= "table" then log("adapt-apps list:", out) return end
			aa_on = l.on == true
			fact["ap.aa"] = aa_on
			aa_apps = {}
			local rows = {}
			for _, a in ipairs(l.apps or {}) do
				if a.installed then
					aa_apps[#aa_apps + 1] = a
					rows[#rows + 1] = { name = a.name, on = a.on == true }
				end
			end
			model["apaa"] = rows
		end)
	end
	aa_read()
	on("ap.aa_tog", function()
		aa_on = not aa_on
		run("python3", { AA, "set", aa_on and "on" or "off" }, function(out, code)
			if code ~= 0 then log("adapt-apps set:", out) end
			aa_read()
		end)
	end)
	on("ap.aa_app", function(i)
		local a = aa_apps[(tonumber(i) or -1) + 1]
		if not a then return end
		a.on = not a.on
		local rows = {}
		for k, x in ipairs(aa_apps) do rows[k] = { name = x.name, on = x.on } end
		model["apaa"] = rows
		run("python3", { AA, "app", a.id, a.on and "on" or "off" }, function(out, code)
			if code ~= 0 then log("adapt-apps app:", out) end
		end)
	end)
	on("ap.style", function(v)
		if tonumber(v) == 3 then covered(function(done) apply_theme("adaptive-dark", done) end) return end
		covered(function(done) pick_style(v, done) end)
	end)

	on("ap.accent", function(k)
		k = tonumber(k) or 0
		-- a palette theme's: by its name, and GNOME's accent-color the nearest (theme.py)
		if type(cur.accents) == "table" and #cur.accents > 0 and type(cur.accent_names) == "table" then
			local pname = cur.accent_names[k + 1]
			if pname then apply_theme(cur.id, nil, pname) end
			return
		end
		local name = ACCENTS[k + 1]
		if not name then return end
		fact["accent"] = name
		run("gsettings", { "set", "org.gnome.desktop.interface", "accent-color", name }, function() end)
		tell_shell("fact accent " .. name)
	end)
	on("ap.wall", function(i)
		local p = walls[(tonumber(i) or -1) + 1]
		if p then choose(p) end
	end)

	-- ---- Window Button Layout (Refine's WindowButtonsRow): button-layout as
	-- "start:end", ids by commas. Ids it doesn't know (appmenu, icon, …) stay
	-- where they are; the hidden ones are the three not in it.
	local BUTTONS = { "minimize", "maximize", "close" }
	local CODE = { minimize = 1, maximize = 2, close = 3 }
	local DEFAULT = "appmenu:close"
	local sides = { {}, {} }
	local function split(str)
		local t = {}
		for id in (str or ""):gmatch("[^,]+") do t[#t + 1] = id end
		return t
	end
	local function joined()
		return table.concat(sides[1], ",") .. ":" .. table.concat(sides[2], ",")
	end
	local function known(side)        -- the buttons a side shows, in order, and where each is
		local ids, at = {}, {}
		for n, id in ipairs(sides[side]) do
			if CODE[id] then ids[#ids + 1] = id; at[#at + 1] = n end
		end
		return ids, at
	end
	local function hidden()
		local h = {}
		for _, id in ipairs(BUTTONS) do
			local found = false
			for s = 1, 2 do for _, x in ipairs(sides[s]) do if x == id then found = true end end end
			if not found then h[#h + 1] = id end
		end
		return h
	end
	local function show_layout()
		local pre = { "ap.bl.", "ap.br." }
		for s = 1, 2 do
			local ids = known(s)
			for k = 0, 2 do fact[pre[s] .. k] = CODE[ids[k + 1]] or 0 end
		end
		local h = hidden()
		for k = 0, 2 do fact["ap.bh." .. k] = CODE[h[k + 1]] or 0 end
		fact["ap.bdef"] = joined() == DEFAULT
	end
	local function read_layout(v)
		local l, r = unquote(v or ""):match("^([^:]*):?(.*)$")
		sides = { split(l), split(r) }
		show_layout()
	end
	local function save_layout()
		show_layout()
		local v = joined()
		-- gtk-look.py writes it (gsettings and GTK's settings.ini), keeps it in
		-- Flamingo's settings so the shell's start doesn't put GNOME's back,
		-- and the shell's title bars follow it
		run("python3", { home .. "/.config/pleamar/wm/tools/gtk-look.py", v }, function()
			tell_shell("emit bl.reload")
		end)
	end
	-- ---- App Indicators: Flamingo's settings file, and the shell told at once
	local IND = { [0] = "bgapps", [1] = "topbar", [2] = "tray" }
	local IND_K = { bgapps = 0, topbar = 1, tray = 2 }
	local CONFPY = home .. "/.config/pleamar/wm/tools/flamingo-conf.py"
	run("python3", { CONFPY, "get-all" }, function(out, code)
		if code ~= 0 then return end
		local c = {}
		for k, v in (out or ""):gmatch("([%w_.]+)=([^\n]*)") do c[k] = v end
		if c["app_indicators"] and IND_K[c["app_indicators"]] then fact["ap.ind"] = IND_K[c["app_indicators"]] end
		if c["monochrome_icons"] then fact["ap.mono"] = c["monochrome_icons"] == "1" end
		fact["ap.adapt"] = c["adapt_wall"] == "1"
		fact["ap.legacy"] = c["legacy_flyouts"] == "1"
		fact["ap.static"] = c["static_workspace"] == "1"
		local LK = { gnome = 0, taskbar = 1, dock = 2, ubuntu = 3 }
		if c["desktop_layout"] and LK[c["desktop_layout"]] then fact["ap.lay"] = LK[c["desktop_layout"]] end
	end)
	-- Fill / Fit / Stretch: GNOME's picture-options, and the shell told at once
	local FIT = { [0] = "zoom", "scaled", "stretched" }
	run("gsettings", { "get", "org.gnome.desktop.background", "picture-options" }, function(out, code)
		if code ~= 0 then return end
		local o = (out or ""):gsub("[%s']", "")
		fact["ap.fit"] = (o == "scaled" or o == "centered") and 1 or (o == "stretched" and 2 or 0)
	end)
	on("ap.fit_set", function(k)
		k = tonumber(k) or 0
		if not FIT[k] then return end
		fact["ap.fit"] = k
		run("gsettings", { "set", "org.gnome.desktop.background", "picture-options", FIT[k] }, function() end)
		tell_shell("fact wall.fit " .. k)
	end)
	on("ap.ind_set", function(k)
		k = tonumber(k) or 0
		if not IND[k] then return end
		run("python3", { CONFPY, "set", "app_indicators", IND[k] }, function(out, code)
			if code ~= 0 then log("appearance: settings.conf:", out) end
		end)
		tell_shell("fact tr.mode " .. k)
	end)
	-- ---- Layout: Flamingo's settings file, and the shell told at once
	local LAYOUT = { [0] = "gnome", [1] = "taskbar", [2] = "dock", [3] = "ubuntu" }
	on("ap.lay_set", function(k)
		k = tonumber(k) or 0
		if not LAYOUT[k] then return end
		run("python3", { CONFPY, "set", "desktop_layout", LAYOUT[k] }, function(out, code)
			if code ~= 0 then log("appearance: settings.conf:", out) end
		end)
		tell_shell("fact lay.mode " .. k)
	end)
	-- Background › Adapt to theme colors: kept in settings.conf; the shell
	-- draws the adapted copy (logic/walladapt.luau), the picture is not touched
	local ADAPT = home .. "/.config/pleamar/wm/tools/wall-adapt.py"
	run("sh", { "-c", "command -v lutgen || test -x \"$HOME/.cargo/bin/lutgen\"" }, function(_, code)
		fact["ap.lutgen"] = code == 0
	end)
	on("ap.adapt_tog", function()
		after(30, function()   -- (the scene has flipped it)
			run("python3", { ADAPT, "set", fact["ap.adapt"] == true and "on" or "off" }, function(out, code)
				if code ~= 0 then log("appearance: adapt:", out) end
				tell_shell("emit wall.adapt")
				wthumb_update(true)
			end)
		end)
	end)
	on("ap.legacy_tog", function()
		after(30, function()   -- (the scene has flipped it)
			local v = fact["ap.legacy"] == true
			run("python3", { CONFPY, "set", "legacy_flyouts", v and "1" or "0" }, function(out, code)
				if code ~= 0 then log("appearance: settings.conf:", out) end
			end)
			tell_shell("fact ui.legacy " .. tostring(v))
		end)
	end)
	on("ap.static_tog", function()
		after(30, function()   -- (the scene has flipped it)
			local v = fact["ap.static"] == true
			run("python3", { CONFPY, "set", "static_workspace", v and "1" or "0" }, function(out, code)
				if code ~= 0 then log("appearance: settings.conf:", out) end
			end)
			tell_shell("fact ui.static " .. tostring(v))
		end)
	end)
	on("ap.mono_tog", function()
		after(30, function()   -- (the scene has flipped it)
			local v = fact["ap.mono"] == true
			run("python3", { CONFPY, "set", "monochrome_icons", v and "1" or "0" }, function(out, code)
				if code ~= 0 then log("appearance: settings.conf:", out) end
			end)
			tell_shell("fact tr.mono " .. tostring(v))
		end)
	end)

	-- ---- Theme: the icon, cursor, sound and boot themes (tools/theme-assets.py),
	-- Tint Icons and Blur / Liquid Glass (settings.conf; tools/gtk-extras.py
	-- writes GTK's and Qt's side), and Window Controls. The shell is told at once.
	local ASSETS = home .. "/.config/pleamar/wm/tools/theme-assets.py"
	local EXTRAS = home .. "/.config/pleamar/wm/tools/gtk-extras.py"
	local KINDS = { [0] = "icons", "cursors", "sounds", "plymouth", "sddm", "effect", "qtstyle" }
	local TINT = home .. "/.config/pleamar/wm/tools/icon-tint.py"
	local SHOWN = { icons = "ap.t_icons", cursors = "ap.t_cursors", sounds = "ap.t_sounds", plymouth = "ap.t_ply", sddm = "ap.t_sddm", qtstyle = "ap.t_qt" }
	local lists = {}
	local function load_kind(kind, then_)
		run("python3", { ASSETS, "list", kind }, function(out, code)
			local ok, v = pcall(json.decode, out or "")
			if code ~= 0 or not ok or type(v) ~= "table" then return end
			lists[kind] = v
			local name = v.current or ""
			for _, it in ipairs(v.items or {}) do if it.id == v.current then name = it.name end end
			if kind == "plymouth" then
				fact["ap.ply_ok"] = v.installed == true and #(v.items or {}) > 0
				if not fact["ap.ply_ok"] then name = "Not Installed" end
			end
			if kind == "sddm" then
				fact["ap.sddm_ok"] = v.installed == true
				fact["ap.sddm_dm"] = v.active == true
				fact["ap.sddm_gr"] = v.greeter ~= false
				if not fact["ap.sddm_ok"] then name = "Not Installed" end
			end
			text[SHOWN[kind]] = name ~= "" and name or "None"
			if then_ then then_(v) end
		end)
	end
	for k = 0, 4 do load_kind(KINDS[k]) end
	load_kind("qtstyle")
	-- Window Effect: a drop-down of its own three
	local EFFECTS = { "None", "Blur", "Liquid Glass" }
	lists.effect = { items = { { id = 0, name = "None" }, { id = 1, name = "Blur" }, { id = 2, name = "Liquid Glass" } } }
	on("ap.tfolder", function(r)
		local kind = KINDS[tonumber(r) or -1]
		if kind and kind ~= "effect" then run("python3", { ASSETS, "folder", kind }, function() end) end
	end)
	on("ap.tdrop", function(r)
		local kind = KINDS[tonumber(r) or -1]
		if not kind then return end
		if kind == "effect" then
			local rows = {}
			for i, n in ipairs(EFFECTS) do rows[i] = { name = n } end
			model["ap.tl"] = rows
			fact["ap.tsel"] = tonumber(fact["ap.wfx"]) or 0
			fact["ap.tk"] = 5
			return
		end
		load_kind(kind, function(v)
			local rows, sel = {}, -1
			for i, it in ipairs(v.items or {}) do
				rows[i] = { name = it.name }
				if it.id == v.current then sel = i - 1 end
			end
			model["ap.tl"] = rows
			fact["ap.tsel"] = sel
			fact["ap.tk"] = tonumber(r)
		end)
	end)
	on("ap.tpick", function(j)
		local kind = KINDS[tonumber(fact["ap.tk"]) or -1]
		fact["ap.tk"] = -1
		if kind == "effect" then
			local k = tonumber(j) or 0
			if not EFFECTS[k + 1] then return end
			fact["ap.wfx"] = k
			fact["ui.fx"] = k
			text["ap.t_fx"] = EFFECTS[k + 1]
			run("python3", { CONFPY, "set", "window_effect", ({ [0] = "none", "blur", "glass" })[k] }, function()
				run("python3", { EXTRAS, "apply" }, function() end)
			end)
			tell_shell("fact ui.fx " .. k)
			return
		end
		local v = kind and lists[kind]
		local it = v and (v.items or {})[(tonumber(j) or -1) + 1]
		-- (Flamingo's login screen again, when it cannot read your colours yet: it sets that up)
		if not it or (it.id == v.current and not (kind == "sddm" and v.greeter == false)) then return end
		text[SHOWN[kind]] = it.name
		if kind == "plymouth" then fact["ap.ply_busy"] = true end
		-- (SDDM's: pkexec asks for the password, through the shell's dialog)
		run("python3", { ASSETS, "set", kind, it.id }, function(out, code)
			if kind == "plymouth" then fact["ap.ply_busy"] = false end
			if code ~= 0 then log("appearance: theme-assets:", out) end
			load_kind(kind)
			if kind == "icons" then
				if fact["ap.tint"] == true then text["ap.t_icons"] = it.name end
				tell_shell("emit icons.reload")
			end
		end)
	end)
	local WC = { [0] = "default", "colored", "macos", "breeze", "mint", "hidden" }
	local WCK = { default = 0, colored = 1, macos = 2, breeze = 3, mint = 4, hidden = 5 }
	local FX = { [0] = "none", "blur", "glass" }
	local FXK = { none = 0, blur = 1, glass = 2 }
	run("python3", { CONFPY, "get-all" }, function(out, code)
		if code ~= 0 then return end
		local c = {}
		for k, v in (out or ""):gmatch("([%w_.]+)=([^\n]*)") do c[k] = v end
		fact["ap.wc"] = WCK[c["window_controls"] or "default"] or 0
		fact["ap.wfx"] = FXK[c["window_effect"] or "none"] or 0
		fact["ui.fx"] = fact["ap.wfx"]
		text["ap.t_fx"] = EFFECTS[(tonumber(fact["ap.wfx"]) or 0) + 1]
		fact["ap.tint"] = c["icon_tint"] == "1"
		if tonumber(c["fx_blur"]) then fact["ap.fxb"] = tonumber(c["fx_blur"]) end
		if tonumber(c["fx_alpha"]) then fact["ap.fxa"] = tonumber(c["fx_alpha"]); fact["ui.fx_alpha"] = tonumber(c["fx_alpha"]) end
		if tonumber(c["fx_tint"]) then fact["ap.fxt"] = tonumber(c["fx_tint"]) end
		if tonumber(c["fx_curve"]) then fact["ap.fxc"] = tonumber(c["fx_curve"]) end
		fact["ap.fxbh"] = c["fx_behind"] == "1"
		fact["ap.fxsh"] = c["fx_shell"] == "1"
		-- the top bar's background (before it had its own choice, Blur Shell
		-- made it glass too)
		fact["ap.tbs"] = ({ opaque = 0, blurred = 1, transparent = 2 })[c["topbar_style"] or ""] or ((c["fx_shell"] == "1") and 1 or 0)
		fact["ap.fxov"] = c["fx_overview"] == "1"
		-- Advanced Layout Settings
		if tonumber(c["panel_size"]) then fact["ap.tbh"] = tonumber(c["panel_size"]) end
		if tonumber(c["dock_icon_size"]) then fact["ap.di"] = tonumber(c["dock_icon_size"]) end
		if tonumber(c["panel_opacity"]) then fact["ap.op"] = tonumber(c["panel_opacity"]) end
		if tonumber(c["menu_height"]) then fact["ap.mh"] = tonumber(c["menu_height"]) end
		fact["ap.ext"] = c["dock_extend"] == "1"
		fact["ap.sab"] = c["show_apps_button"] ~= "0"
		fact["ap.prev"] = c["window_previews"] == "1"
		fact["ap.ind"] = ({ default = 0, dots = 1, line = 2 })[c["running_indicator"] or "default"] or 0
		fact["ap.mic"] = (c["menu_button_icon"] == "show-apps") and 1 or 0
		fact["ap.msk"] = (c["menu_hotkey"] == "overview") and 1 or 0
		fact["ap.ovl"] = c["overview_on_login"] ~= "0"
	end)
	local function extras() run("python3", { EXTRAS, "apply" }, function(out, code) if code ~= 0 then log("appearance: gtk-extras:", out) end end) end
	local function keep(key, value, then_)
		run("python3", { CONFPY, "set", key, value }, function(out, code)
			if code ~= 0 then log("appearance: settings.conf:", out) end
			if then_ then then_() end
		end)
	end
	on("ap.wc_set", function(k)
		k = tonumber(k) or 0
		if not WC[k] then return end
		keep("window_controls", WC[k], extras)
		tell_shell("fact ui.wc " .. k)
	end)
	on("ap.fx_set", function()
		after(30, function()
			local k = tonumber(fact["ap.wfx"]) or 0
			fact["ui.fx"] = k
			text["ap.t_fx"] = EFFECTS[k + 1]
			keep("window_effect", FX[k] or "none", extras)
			tell_shell("fact ui.fx " .. k)
		end)
	end)
	-- Window Effect's fine tuning: kept (each a moment after the slider
	-- stops), the shell told at once; the opacity also rewrites GTK's CSS
	local FXK2 = { ["ap.fxb"] = { "fx_blur", "ui.fx_blur" }, ["ap.fxa"] = { "fx_alpha", "ui.fx_alpha" }, ["ap.fxt"] = { "fx_tint", "ui.fx_tint" },
		["ap.fxc"] = { "fx_curve", "ui.fx_curve" } }
	local fx_gen = {}
	local function fx_keep(f)
		after(30, function()
			local v = tonumber(fact[f]) or 0
			local key, shell = FXK2[f][1], FXK2[f][2]
			fact[shell] = v
			tell_shell("fact " .. shell .. " " .. string.format("%.3f", v))
			fx_gen[f] = (fx_gen[f] or 0) + 1
			local mine = fx_gen[f]
			after(400, function()
				if fx_gen[f] ~= mine then return end
				keep(key, string.format("%.3f", v), key == "fx_alpha" and extras or nil)
			end)
		end)
	end
	-- Advanced Layout Settings: the shell told at once, kept a moment after
	-- a slider stops (Settings' fact → settings.conf key and the shell's fact)
	local ADV = {
		["ap.tbh"] = { "panel_size", "lay.tbh" }, ["ap.di"] = { "dock_icon_size", "lay.di" },
		["ap.op"] = { "panel_opacity", "lay.op" }, ["ap.mh"] = { "menu_height", "sm.hh" },
	}
	local adv_gen = {}
	local function adv_num(f)
		after(30, function()
			local v = tonumber(fact[f]) or 0
			local key, shell = ADV[f][1], ADV[f][2]
			local s = (f == "ap.op") and string.format("%.2f", v) or tostring(math.floor(v + 0.5))
			tell_shell("fact " .. shell .. " " .. s)
			adv_gen[f] = (adv_gen[f] or 0) + 1
			local mine = adv_gen[f]
			after(400, function() if adv_gen[f] == mine then keep(key, s) end end)
		end)
	end
	on("ap.tbh_set", function() adv_num("ap.tbh") end)
	on("ap.di_set", function() adv_num("ap.di") end)
	on("ap.op_set", function() adv_num("ap.op") end)
	on("ap.mh_set", function() adv_num("ap.mh") end)
	local function adv_pick(f, key, shell, names)
		after(30, function()
			local v = fact[f]
			if type(v) == "boolean" then
				keep(key, v and "1" or "0")
				tell_shell("fact " .. shell .. " " .. tostring(v))
			else
				v = tonumber(v) or 0
				keep(key, names[v + 1])
				tell_shell("fact " .. shell .. " " .. v)
			end
		end)
	end
	on("ap.ext_tog", function() adv_pick("ap.ext", "dock_extend", "lay.ext") end)
	on("ap.sab_tog", function() adv_pick("ap.sab", "show_apps_button", "lay.sab") end)
	on("ap.prev_tog", function() adv_pick("ap.prev", "window_previews", "lay.prev") end)
	on("ap.ind_set", function() adv_pick("ap.ind", "running_indicator", "lay.ind", { "default", "dots", "line" }) end)
	on("ap.mic_set", function() adv_pick("ap.mic", "menu_button_icon", "sm.icon", { "logo", "show-apps" }) end)
	on("ap.msk_set", function() adv_pick("ap.msk", "menu_hotkey", "sm.super", { "start-menu", "overview" }) end)
	on("ap.ovl_tog", function() adv_pick("ap.ovl", "overview_on_login", "ov.login") end)
	on("ap.fxb_set", function() fx_keep("ap.fxb") end)
	on("ap.fxa_set", function() fx_keep("ap.fxa") end)
	on("ap.fxt_set", function() fx_keep("ap.fxt") end)
	on("ap.fxc_set", function() fx_keep("ap.fxc") end)
	-- Blur Shell and Blurred Overview Background: kept, the shell told at once
	local function fx_switch(f, key, shell)
		after(30, function()
			local v = fact[f] == true
			keep(key, v and "1" or "0")
			tell_shell("fact " .. shell .. " " .. tostring(v))
		end)
	end
	on("ap.fxsh_tog", function() fx_switch("ap.fxsh", "fx_shell", "ui.bshell") end)
	on("ap.fxov_tog", function() fx_switch("ap.fxov", "fx_overview", "ui.ovblur") end)
	on("ap.tbs_set", function()
		after(30, function()
			local v = tonumber(fact["ap.tbs"]) or 0
			keep("topbar_style", ({ "opaque", "blurred", "transparent" })[v + 1] or "opaque")
			tell_shell("fact ui.tbs " .. v)
		end)
	end)
	on("ap.fxbh_tog", function()
		after(30, function()
			local v = fact["ap.fxbh"] == true
			keep("fx_behind", v and "1" or "0")
			tell_shell("fact ui.fx_behind " .. tostring(v))
		end)
	end)

	-- Tint Icons: the apps' icons in the accent (tools/icon-tint.py makes an
	-- icon theme of tinted copies: a few seconds; again when the accent changes)
	local tinting = false
	local function retint()
		if fact["ap.tint"] ~= true or tinting then return end
		tinting = true
		run("python3", { TINT, "apply" }, function(out, code)
			tinting = false
			if code ~= 0 then log("appearance: icon-tint:", out) end
			tell_shell("emit icons.reload")
		end)
	end
	on("ap.tint_tog", function()
		after(30, function()
			local v = fact["ap.tint"] == true
			keep("icon_tint", v and "1" or "0", function()
				if v then retint()
				else run("python3", { TINT, "off" }, function() tell_shell("emit icons.reload") end) end
			end)
		end)
	end)
	-- the accent or the theme changed: the tint follows (once theme.py is done)
	on("ap.accent", function() after(1500, retint) end)
	on("ap.theme", function() after(6000, retint) end)

	run("gsettings", { "get", "org.gnome.desktop.wm.preferences", "button-layout" }, function(out, code)
		if code == 0 then read_layout(out) else show_layout() end
	end)
	on("ap.bl_do", function(n)
		n = tonumber(n) or -1
		if n == 9 then
			sides = { split("appmenu"), split("close") }
			save_layout()
			return
		end
		local side, k, what = math.floor(n / 100) + 1, math.floor(n / 10) % 10 + 1, n % 10
		if side <= 2 then
			local ids, at = known(side)
			local id, pos = ids[k], at[k]
			if not id then return end
			local list = sides[side]
			if what == 2 then
				table.remove(list, pos)
			elseif what == 0 then
				if k > 1 then
					list[pos], list[at[k - 1]] = list[at[k - 1]], list[pos]
				elseif side == 2 then
					-- past the title: the start's last
					table.remove(list, pos)
					table.insert(sides[1], id)
				else
					return
				end
			elseif what == 1 then
				if k < #ids then
					list[pos], list[at[k + 1]] = list[at[k + 1]], list[pos]
				elseif side == 1 then
					table.remove(list, pos)
					table.insert(sides[2], 1, id)
				else
					return
				end
			else
				return
			end
		else
			local id = hidden()[k]
			if not id then return end
			-- (as Refine's add_button: the start's end, the end's start)
			if what == 3 then table.insert(sides[1], id)
			elseif what == 4 then table.insert(sides[2], 1, id)
			else return end
		end
		save_layout()
	end)
end
