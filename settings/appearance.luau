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

-- ---- The Taskbar's items (Advanced Layout Settings › Taskbar › Panel
-- Items, Dash to Panel's Position tab): their order, each shown or not and
-- where (settings.conf panel_elements "id:1:left,…"; the shell's pe.r/v/p,
-- parts/layout.plm; ids as there)
local PI_ID = { "showapps", "activities", "leftbox", "taskbar", "centerbox", "rightbox", "datemenu", "systemmenu", "desktop" }
local PI_NAME = { showapps = "Show Apps Button", activities = "Activities Button", leftbox = "Left Box", taskbar = "Taskbar",
	centerbox = "Center Box", rightbox = "Right Box", datemenu = "Date Menu", systemmenu = "System Menu", desktop = "Desktop Button" }
local PI_POS = { "left", "right", "center", "monitor" }
-- (the shell's default, parts/layout.plm: rank of each id)
local PI_DEFAULT = { { "showapps", true, 0 }, { "leftbox", true, 0 }, { "taskbar", true, 0 }, { "activities", true, 1 },
	{ "centerbox", true, 1 }, { "rightbox", true, 1 }, { "systemmenu", true, 1 }, { "datemenu", true, 1 }, { "desktop", false, 1 } }
local pitems = {}
local function panel_items_show()
	for k, it in ipairs(pitems) do
		text["ap.pin." .. (k - 1)] = PI_NAME[it[1]]
		fact["ap.piv." .. (k - 1)] = it[2]
		fact["ap.pip." .. (k - 1)] = it[3]
	end
end
local function panel_items_read(v)
	pitems = {}
	local seen = {}
	for item in tostring(v or ""):gmatch("[^,]+") do
		local id, vis, pos = item:match("^%s*([%w]+):(%d):(%w+)%s*$")
		if id and PI_NAME[id] and not seen[id] then
			seen[id] = true
			local p = 0
			for i, n in ipairs(PI_POS) do if n == pos then p = i - 1 end end
			pitems[#pitems + 1] = { id, vis == "1", p }
		end
	end
	for _, d in ipairs(PI_DEFAULT) do
		if not seen[d[1]] then pitems[#pitems + 1] = { d[1], d[2], d[3] } end
	end
	panel_items_show()
end
panel_items_read("")
local function panel_items_keep()
	local parts = {}
	for k, it in ipairs(pitems) do
		parts[#parts + 1] = it[1] .. ":" .. (it[2] and "1" or "0") .. ":" .. PI_POS[it[3] + 1]
		local id
		for i, n in ipairs(PI_ID) do if n == it[1] then id = i - 1 end end
		tell_shell("fact pe.r." .. id .. " " .. (k - 1))
		tell_shell("fact pe.v." .. id .. " " .. tostring(it[2]))
		tell_shell("fact pe.p." .. id .. " " .. it[3])
	end
	run("python3", { (sys.ask("env", "HOME") or "") .. "/.config/pleamar/wm/tools/flamingo-conf.py", "set", "panel_elements", table.concat(parts, ",") }, function(out, code)
		if code ~= 0 then log("appearance: settings.conf:", out) end
	end)
end
on("ap.pi_up", function(k)
	k = (tonumber(k) or 0) + 1
	if k < 2 or not pitems[k] then return end
	pitems[k], pitems[k - 1] = pitems[k - 1], pitems[k]
	-- (past an item placed elsewhere on the panel, it joins that item's
	-- place: the order counts only among the items of one place, so a
	-- Centered taskbar moved up past the Left Box would not move at all)
	pitems[k - 1][3] = pitems[k][3]
	panel_items_show(); panel_items_keep()
end)
on("ap.pi_down", function(k)
	k = (tonumber(k) or 0) + 1
	if not pitems[k + 1] then return end
	pitems[k], pitems[k + 1] = pitems[k + 1], pitems[k]
	pitems[k + 1][3] = pitems[k][3]
	panel_items_show(); panel_items_keep()
end)
on("ap.pi_pos", function(k)
	local it = pitems[(tonumber(k) or 0) + 1]
	if not it then return end
	it[3] = (it[3] + 1) % 4
	panel_items_show(); panel_items_keep()
end)
for k = 0, 8 do
	on("ap.pivt." .. k, function()
		local it = pitems[k + 1]
		if not it then return end
		it[2] = not it[2]
		panel_items_show(); panel_items_keep()
	end)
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

-- a custom accent (Settings › Appearance › Accent Color › Custom, theme.json
-- accent_custom) as the palette's acc.* facts: its colour, whether its text
-- is dark, and its colour as text on light and on dark backgrounds
-- (libadwaita's accent_color: OKLab lightness at most 0.5 on light, at least
-- 0.85 on dark)
local function oklab(r, g, b)
	local function lin(c) return c <= 0.04045 and c / 12.92 or ((c + 0.055) / 1.055) ^ 2.4 end
	r, g, b = lin(r), lin(g), lin(b)
	local l = (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b) ^ (1 / 3)
	local m = (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b) ^ (1 / 3)
	local s = (0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b) ^ (1 / 3)
	return 0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s,
		1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s,
		0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s
end
local function srgb(L, a, b)
	local l = (L + 0.3963377774 * a + 0.2158037573 * b) ^ 3
	local m = (L - 0.1055613458 * a - 0.0638541728 * b) ^ 3
	local s = (L - 0.0894841775 * a - 1.2914855480 * b) ^ 3
	local function gam(c)
		c = math.max(0, math.min(1, c))
		return c <= 0.0031308 and 12.92 * c or 1.055 * c ^ (1 / 2.4) - 0.055
	end
	return gam(4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s),
		gam(-1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s),
		gam(-0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s)
end
local function acc_facts(hex)
	if type(hex) ~= "string" or not hex:match("^#%x%x%x%x%x%x$") then
		fact["acc.on"] = false
		return
	end
	local r, g, b = channels(hex)
	fact["acc.r"], fact["acc.g"], fact["acc.b"] = r, g, b
	local lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
	-- (white text, as GNOME's accents have, unless the accent is too light for it)
	fact["acc.fg"] = lum > 0.45
	local L, A, B = oklab(r, g, b)
	local lr, lg, lb = srgb(math.min(L, 0.5), A, B)
	local dr, dg, db = srgb(math.max(L, 0.85), A, B)
	fact["acc.lt.r"], fact["acc.lt.g"], fact["acc.lt.b"] = lr, lg, lb
	fact["acc.dt.r"], fact["acc.dt.g"], fact["acc.dt.b"] = dr, dg, db
	fact["acc.on"] = true
end

-- the palette's th.* facts from theme.json (the same in logic/prefs.luau)
local function theme_facts(st)
	acc_facts(type(st) == "table" and (st.id or "default") == "default" and st.accent_custom or nil)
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
		-- the Custom swatch: the custom accent in use (theme.json accent_custom)
		local cust = type(cur.accent_custom) == "string" and cur.accent_custom:match("^#%x%x%x%x%x%x$") and cur.accent_custom or nil
		fact["ap.cust_on"] = cust ~= nil
		if cust then
			local r, g, b = channels(cust)
			fact["ap.cu.r"], fact["ap.cu.g"], fact["ap.cu.b"] = r, g, b
		end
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
		-- (no accent asked for: a custom one in use stays, through a change of
		-- style or theme)
		local keep = (name == nil and type(cur.accent_custom) == "string") and ("/" .. cur.accent_custom) or ""
		return tostring(name or cur.accent_name or "") .. "/" .. g .. keep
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
	-- ---- Style › Style Applications (tools/adapt-apps.py): the switch and the
	-- installed programs it can adapt, each in or out
	local AA = home .. "/.config/pleamar/wm/tools/adapt-apps.py"
	local aa_on, aa_apps = false, {}
	-- the rows: each program's name and switch, and what it is given and by
	-- whom under the name where there is one (a taller row: k counts those
	-- before it, so the scene places each without adding them up)
	local function aa_rows()
		local rows, k, after = {}, 0, false
		for i, x in ipairs(aa_apps) do
			local c = x.credit or ""
			local w = x.id == "websites"
			rows[i] = { name = x.name, on = x.on == true, sub = c, s = c ~= "", k = k, w = w, aw = after }
			-- (where Websites' row is: its sites go under it)
			if w then
				fact["ap.wsi"] = i - 1
				fact["ap.wsk"] = k
				fact["ap.wss"] = c ~= ""
				after = true
			end
			if c ~= "" then k = k + 1 end
		end
		fact["ap.aans"] = k
		model["apaa"] = rows
	end
	-- Websites' sites (tools/adapt-apps.py sites), each in or out
	local ws_sites = {}
	local function ws_rows()
		local rows = {}
		for i, x in ipairs(ws_sites) do
			-- (the first row is not a site: whether the browsers' history is
			-- read for the addresses of self-hosted apps)
			local own = x.id == "@history"
			rows[i] = { name = own and tr("Find Self-Hosted Apps in Browser History") or x.name, on = x.on == true, at = x.at or "" }
		end
		model["apws"] = rows
	end
	local function ws_read()
		run("python3", { AA, "sites" }, function(out, code)
			local ok, l = pcall(json.decode, out or "")
			if code ~= 0 or not ok or type(l) ~= "table" then log("adapt-apps sites:", out) return end
			ws_sites = l
			ws_rows()
		end)
	end
	on("ap.ws_open", function()
		if #ws_sites == 0 then ws_read() end
	end)
	on("ap.ws_site", function(i)
		local x = ws_sites[(tonumber(i) or -1) + 1]
		if not x then return end
		x.on = not x.on
		ws_rows()
		run("python3", { AA, "site", x.id, x.on and "on" or "off" }, function(out, code)
			if code ~= 0 then log("adapt-apps site:", out) end
			-- (the addresses found, beside the apps, or gone again)
			if x.id == "@history" then ws_read() end
		end)
	end)
	local function aa_read()
		run("python3", { AA, "list" }, function(out, code)
			local ok, l = pcall(json.decode, out or "")
			if code ~= 0 or not ok or type(l) ~= "table" then log("adapt-apps list:", out) return end
			aa_on = l.on == true
			fact["ap.aa"] = aa_on
			aa_apps = {}
			for _, a in ipairs(l.apps or {}) do
				if a.installed then aa_apps[#aa_apps + 1] = a end
			end
			aa_rows()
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
		aa_rows()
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
		run("gsettings", { "set", "org.gnome.desktop.interface", "accent-color", name }, function()
			-- (a custom accent was in use: off, back to GNOME's)
			if type(cur.accent_custom) == "string" then apply_theme("default", nil, name) end
		end)
		tell_shell("fact accent " .. name)
	end)
	-- ---- Custom accent color: its dialog (hue, saturation and lightness, or
	-- a hex code); Select applies it as theme.json's accent_custom, with
	-- GNOME's styles (libadwaita's --accent-bg-color, the shell's acc.*) or
	-- a palette theme (its accent: tools/theme.py)
	local function hsl_rgb(h, s, l)
		local function f(n)
			local k = (n + h * 12) % 12
			local a = s * math.min(l, 1 - l)
			return l - a * math.max(-1, math.min(k - 3, 9 - k, 1))
		end
		return f(0), f(8), f(4)
	end
	local function rgb_hsl(r, g, b)
		local mx, mn = math.max(r, g, b), math.min(r, g, b)
		local l = (mx + mn) / 2
		if mx == mn then return 0, 0, l end
		local d = mx - mn
		local s = l > 0.5 and d / (2 - mx - mn) or d / (mx + mn)
		local h
		if mx == r then h = (g - b) / d + (g < b and 6 or 0)
		elseif mx == g then h = (b - r) / d + 2
		else h = (r - g) / d + 4 end
		return h / 6, s, l
	end
	local function hex3(r, g, b)
		local f = function(v) return string.format("%02x", math.floor(math.max(0, math.min(1, v)) * 255 + 0.5)) end
		return "#" .. f(r) .. f(g) .. f(b)
	end
	local cust_typing = false
	local retint_fn          -- (Tint Icons' retint, below)
	local function cust_show(write_code)
		local h, s, l = tonumber(fact["ap.ch"]) or 0, tonumber(fact["ap.cs"]) or 0, tonumber(fact["ap.cl"]) or 0
		local r, g, b = hsl_rgb(h, s, l)
		fact["ap.cr"], fact["ap.cg"], fact["ap.cb"] = r, g, b
		local r0, g0, b0 = hsl_rgb(h, 0, l)
		local r1, g1, b1 = hsl_rgb(h, 1, l)
		local rm, gm, bm = hsl_rgb(h, s, 0.5)
		fact["ap.s0.r"], fact["ap.s0.g"], fact["ap.s0.b"] = r0, g0, b0
		fact["ap.s1.r"], fact["ap.s1.g"], fact["ap.s1.b"] = r1, g1, b1
		fact["ap.lm.r"], fact["ap.lm.g"], fact["ap.lm.b"] = rm, gm, bm
		if write_code then
			cust_typing = true
			text["ap.chex"] = hex3(r, g, b)
			fact["ap.hexok"] = true
			after(50, function() cust_typing = false end)
		end
	end
	local function cust_from_hex(hx)
		local r, g, b = channels(hx)
		local h, s, l = rgb_hsl(r, g, b)
		fact["ap.ch"], fact["ap.cs"], fact["ap.cl"] = h, s, l
	end
	on("ap.cust_open", function()
		-- (the custom accent in use, else the accent in use)
		local start = type(cur.accent_custom) == "string" and cur.accent_custom
			or (cur.roles and cur.roles.accent)
		if type(start) ~= "string" or not start:match("^#%x%x%x%x%x%x$") then
			local g = fact["accent"]
			if tonumber(g) then g = ACCENTS[tonumber(g) + 1] end
			start = ({ blue = "#3584e4", teal = "#2190a4", green = "#3a944a", yellow = "#c88800", orange = "#ed5b00",
				red = "#e62d42", pink = "#d56199", purple = "#9141ac", slate = "#6f8396" })[tostring(g)] or "#3584e4"
		end
		cust_from_hex(start)
		cust_show(true)
		fact["ap.cf"] = false
		fact["ap.cd"] = true
	end)
	on("ap.cust_h", function(v) fact["ap.ch"] = tonumber(v) or 0; cust_show(true) end)
	on("ap.cust_s", function(v) fact["ap.cs"] = tonumber(v) or 0; cust_show(true) end)
	on("ap.cust_l", function(v) fact["ap.cl"] = tonumber(v) or 0; cust_show(true) end)
	-- the code typed: a colour (#rgb, #rrggbb, with or without #) moves the bars
	local function typed()
		local t = tostring(text["ap.chex"] or ""):gsub("%s", "")
		if not t:match("^#") then t = "#" .. t end
		if t:match("^#%x%x%x$") then t = "#" .. t:sub(2, 2):rep(2) .. t:sub(3, 3):rep(2) .. t:sub(4, 4):rep(2) end
		if not t:match("^#%x%x%x%x%x%x$") then fact["ap.hexok"] = false return nil end
		fact["ap.hexok"] = true
		cust_from_hex(t:lower())
		cust_show(false)
		return t:lower()
	end
	on("text:ap.chex", function()
		if cust_typing or fact["ap.cd"] ~= true then return end
		typed()
	end)
	local function cust_apply()
		local hx = typed() or hex3(tonumber(fact["ap.cr"]) or 0, tonumber(fact["ap.cg"]) or 0, tonumber(fact["ap.cb"]) or 0)
		fact["ap.cd"] = false
		-- a palette theme's accents (not Adaptive's or Zorin's single one), or GNOME's styles
		local id = (type(cur.accents) == "table" and #cur.accents > 0) and cur.id or "default"
		apply_theme(id, function(ok)
			if ok then
				tell_shell("fact accent " .. tostring(cur.accent_gnome or "blue"))
				after(1500, function() if retint_fn then retint_fn() end end)
			end
		end, hx)
	end
	on("ap.cust_ok", cust_apply)
	on("ap.cust_hex", function(v) if tonumber(v) == 0 and typed() then cust_apply() end end)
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
		fact["ap.cube"] = c["desktop_cube"] == "1"
		fact["ap.jelly"] = c["jelly_mode"] == "1"
		fact["ap.otb"] = c["overview_taskbar"] == "1"
		fact["ap.cubed"] = c["cube_drag_desktop"] == "1"
		fact["ap.cubep"] = c["cube_drag_panel"] == "1"
		fact["ap.cubec"] = c["cube_closed"] ~= "0"
		fact["ap.jl"] = math.max(0, math.min(4, math.floor(tonumber(c["jelly_level"]) or 2)))
		fact["ap.jlr"] = c["jelly_resize"] == "1"
		fact["ap.lockwall"] = c["lock_wallpaper"] ~= "0"
		fact["ap.lockprim"] = c["lock_primary"] == "1"
		fact["ap.lockstyle"] = c["lock_style"] == "sonoma" and 1 or 0
		fact["ap.autostyle"] = c["auto_style"] == "1"
		fact["ap.wrand"] = c["wall_random"] == "1"
		fact["ap.slide"] = tonumber(c["wall_slideshow"]) or 0
		local LK = { gnome = 0, taskbar = 1, dock = 2, ubuntu = 3 }
		if c["desktop_layout"] and LK[c["desktop_layout"]] then fact["ap.lay"] = LK[c["desktop_layout"]] end
	end)
	-- Fill / Fit / Stretch: GNOME's picture-options, and the shell told at once
	local FIT = { [0] = "zoom", "scaled", "stretched", "spanned" }
	run("gsettings", { "get", "org.gnome.desktop.background", "picture-options" }, function(out, code)
		if code ~= 0 then return end
		local o = (out or ""):gsub("[%s']", "")
		fact["ap.fit"] = (o == "scaled" or o == "centered") and 1 or (o == "stretched" and 2 or (o == "spanned" and 3 or 0))
	end)
	on("ap.fit_set", function(k)
		k = tonumber(k) or 0
		if not FIT[k] then return end
		fact["ap.fit"] = k
		run("gsettings", { "set", "org.gnome.desktop.background", "picture-options", FIT[k] }, function() end)
		tell_shell("fact wall.fit " .. k)
	end)
	-- Background › Slideshow: settings.conf wall_slideshow (minutes, 0 off),
	-- and the shell told at once (logic/prefs.luau keeps the time)
	on("ap.slide_set", function(k)
		k = math.floor(tonumber(k) or 0)
		if k < 0 then return end
		fact["ap.slide"] = k
		run("python3", { CONFPY, "set", "wall_slideshow", tostring(k) }, function(out, code)
			if code ~= 0 then log("appearance: settings.conf:", out) end
		end)
		tell_shell("fact ui.slide " .. k)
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
	-- (heard as the scene's fact changes, not 30 ms after the press: a frame
	-- longer than that and the old value was saved)
	for ev, k in pairs({ ["ap.cube"] = { "desktop_cube", "ui.cube" }, ["ap.otb"] = { "overview_taskbar", "lay.otb" }, ["ap.jelly"] = { "jelly_mode", "ui.jelly" },
		["ap.cubed"] = { "cube_drag_desktop", "ui.cube_desk" }, ["ap.cubep"] = { "cube_drag_panel", "ui.cube_panel" },
		["ap.cubec"] = { "cube_closed", "ui.cube_closed" },
		["ap.jlr"] = { "jelly_resize", "ui.jelly_rs" } }) do
		on("fact:" .. ev, function()
			local v = fact[ev] == true and "1" or "0"
			run("python3", { CONFPY, "set", k[1], v }, function(out, code)
				if code ~= 0 then log("appearance: settings.conf:", out) end
			end)
			tell_shell("fact " .. k[2] .. " " .. v)
		end)
	end
	-- (the slider's five steps: said once it has settled on one)
	local jl_n = 0
	on("fact:ap.jl", function()
		jl_n = jl_n + 1
		local n = jl_n
		after(150, function()
			if n ~= jl_n then return end
			local v = tostring(math.floor(tonumber(fact["ap.jl"]) or 2))
			run("python3", { CONFPY, "set", "jelly_level", v }, function(out, code)
				if code ~= 0 then log("appearance: settings.conf:", out) end
			end)
			tell_shell("fact ui.jelly_lv " .. v)
		end)
	end)
	on("ap.lockwall_tog", function()
		after(30, function()   -- (the scene has flipped it)
			local v = fact["ap.lockwall"] == true
			run("python3", { CONFPY, "set", "lock_wallpaper", v and "1" or "0" }, function(out, code)
				if code ~= 0 then log("appearance: settings.conf:", out) end
			end)
			tell_shell("fact ui.lockwall " .. tostring(v))
		end)
	end)
	-- Lock Screen › Style: settings.conf lock_style, and the shell told (its
	-- lock.plm draws it; on Plasma, logic/greeter.luau has tools/plasma-lock.py
	-- write it into the lock screen's Style.qml)
	on("ap.lockstyle_set", function(k)
		local v = tonumber(k) == 1 and "sonoma" or "gnome"
		run("python3", { CONFPY, "set", "lock_style", v }, function(out, code)
			if code ~= 0 then log("appearance: settings.conf:", out) end
		end)
		tell_shell("fact ui.lockstyle " .. (v == "sonoma" and "1" or "0"))
	end)
	on("ap.lockprim_tog", function()
		after(30, function()   -- (the scene has flipped it)
			local v = fact["ap.lockprim"] == true
			run("python3", { CONFPY, "set", "lock_primary", v and "1" or "0" }, function(out, code)
				if code ~= 0 then log("appearance: settings.conf:", out) end
			end)
			tell_shell("fact ui.lockprim " .. tostring(v))
		end)
	end)
	-- Style › Switch Automatically (logic/autostyle.luau does it in the shell)
	on("ap.autostyle_tog", function()
		after(30, function()   -- (the scene has flipped it)
			local v = fact["ap.autostyle"] == true
			run("python3", { CONFPY, "set", "auto_style", v and "1" or "0" }, function(out, code)
				if code ~= 0 then log("appearance: settings.conf:", out) end
			end)
			tell_shell("fact ui.autostyle " .. tostring(v))
		end)
	end)
	-- Background › Select Random on Login (tools/random-wall.py, at login)
	on("ap.wrand_tog", function()
		after(30, function()
			local v = fact["ap.wrand"] == true
			run("python3", { CONFPY, "set", "wall_random", v and "1" or "0" }, function(out, code)
				if code ~= 0 then log("appearance: settings.conf:", out) end
			end)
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
		fact["ap.wcc"] = c["window_controls_compact"] == "1"
		fact["ap.wfx"] = FXK[c["window_effect"] or "none"] or 0
		fact["ui.fx"] = fact["ap.wfx"]
		text["ap.t_fx"] = EFFECTS[(tonumber(fact["ap.wfx"]) or 0) + 1]
		fact["ap.tint"] = c["icon_tint"] == "1"
		if tonumber(c["fx_blur"]) then fact["ap.fxb"] = tonumber(c["fx_blur"]) end
		if tonumber(c["fx_alpha"]) then fact["ap.fxa"] = tonumber(c["fx_alpha"]); fact["ui.fx_alpha"] = tonumber(c["fx_alpha"]) end
		if tonumber(c["fx_tint"]) then fact["ap.fxt"] = tonumber(c["fx_tint"]) end
		if tonumber(c["fx_curve"]) then fact["ap.fxc"] = tonumber(c["fx_curve"]) end
		fact["ap.fxbh"] = c["fx_behind"] == "1"
		fact["ap.fxsh"] = c["fx_shell"] ~= "0"
		fact["ap.fxwin"] = c["fx_windows"] ~= "0"
		fact["ap.fxweb"] = c["fx_websites"] == "1"
		fact["ui.bwin"] = fact["ap.fxwin"]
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
		fact["ap.mic"] = ({ ["show-apps"] = 1, custom = 2 })[c["menu_button_icon"] or ""] or 0
		fact["ap.msk"] = ({ overview = 1, search = 2 })[c["menu_hotkey"]] or 0
		fact["ap.ovl"] = c["overview_on_login"] ~= "0"
		fact["ap.bmp"] = c["bar_media"] == "1"
		fact["ap.sdbl"] = c["super_double"] ~= "0"
		fact["ap.bdg"] = c["dock_badges"] ~= "0"
		fact["ap.clk2"] = c["clock_two_lines"] == "1"
		-- (Short Date, not chosen yet: with the two-line clock; logic/clock.luau)
		fact["ap.sdx"] = c["clock_short_date"] ~= nil
		fact["ap.sdt"] = (c["clock_short_date"] or c["clock_two_lines"]) == "1"
		-- (each of the bar's playback buttons; bar_media_buttons, the one
		-- switch they had before, gives the ones not set yet)
		local all = c["bar_media_buttons"] ~= "0"
		local function btn(k) if c[k] == nil then return all end return c[k] ~= "0" end
		fact["ap.bmb_p"] = btn("bar_media_prev")
		fact["ap.bmb_t"] = btn("bar_media_play")
		fact["ap.bmb_n"] = btn("bar_media_next")
		fact["ap.bmsc"] = c["bar_media_scroll"] == "1"
		fact["ap.bm2"] = c["bar_media_two_lines"] ~= "0"
		if tonumber(c["bar_media_width"]) then fact["ap.bmw"] = tonumber(c["bar_media_width"]) end
		fact["ap.mpl"] = c["media_player"] ~= "0"
		-- the Taskbar page
		fact["ap.tpos"] = (c["panel_position"] == "top") and 1 or 0
		if tonumber(c["panel_length"]) then fact["ap.tlen"] = tonumber(c["panel_length"]) end
		fact["ap.tdyn"] = c["panel_length_dynamic"] == "1"
		fact["ap.tanc"] = ({ start = 0, middle = 1, ["end"] = 2 })[c["panel_anchor"] or ""] or 1
		fact["ap.ah"] = ({ off = 0, always = 1, dodge = 2 })[c["panel_autohide"] or ""] or 0
		panel_items_read(c["panel_elements"])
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
	-- Compact Window Decorations: the programs' header bars (gtk-extras),
	-- the shell's title bars and KWin's (told ui.wcc)
	on("ap.wcc_tog", function()
		after(30, function()   -- (the scene has flipped it)
			local v = fact["ap.wcc"] == true
			keep("window_controls_compact", v and "1" or "0", extras)
			tell_shell("fact ui.wcc " .. tostring(v))
		end)
	end)
	-- (Flamingo Plasma: Effect's cog opens the same dialog as on Flamingo
	-- Desktop; its settings reach KWin's Flamingo Glass through the shell,
	-- logic/litewin.luau. ap.bbdx, Better Blur DX's settings page, stays off)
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
			-- (Settings' own copy, where it has one: ui.fx_alpha, its window's
			-- background. ui.fx_blur, fx_tint and fx_curve it has not: setting
			-- one stopped here, and Blur Strength, Glass Tint and Glass
			-- Curvature never reached the shell nor settings.conf, 2026-12-08)
			pcall(function() fact[shell] = v end)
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
		["ap.bmw"] = { "bar_media_width", "lay.bmw" }, ["ap.tlen"] = { "panel_length", "lay.tlen" },
	}
	local adv_gen = {}
	local function adv_num(f)
		after(30, function()
			local v = tonumber(fact[f]) or 0
			local key, shell = ADV[f][1], ADV[f][2]
			local s = (f == "ap.op") and string.format("%.2f", v) or tostring(math.floor(v + 0.5))
			tell_shell("fact " .. shell .. " " .. s)
			-- (the room the taskbar keeps: its thickness rounded up to 8 px)
			if f == "ap.tbh" then tell_shell("fact lay.tbr " .. tostring(math.ceil(v / 8) * 8)) end
			adv_gen[f] = (adv_gen[f] or 0) + 1
			local mine = adv_gen[f]
			after(400, function() if adv_gen[f] == mine then keep(key, s) end end)
		end)
	end
	on("ap.tbh_set", function() adv_num("ap.tbh") end)
	on("ap.di_set", function() adv_num("ap.di") end)
	on("ap.op_set", function() adv_num("ap.op") end)
	on("ap.mh_set", function() adv_num("ap.mh") end)
	on("ap.bmw_set", function() adv_num("ap.bmw") end)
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
	on("ap.bdg_tog", function() adv_pick("ap.bdg", "dock_badges", "ui.badges") end)
	local function clock_again() tell_shell("emit clock.reload") end
	on("ap.clk2_tog", function()
		after(30, function()
			local v = fact["ap.clk2"] == true
			if fact["ap.sdx"] ~= true then fact["ap.sdt"] = v end
			keep("clock_two_lines", v and "1" or "0", clock_again)
			tell_shell("fact lay.clk2 " .. tostring(v))
		end)
	end)
	-- Short Date: Date & Time's (settings/systempanel.luau), here too
	on("ap.sdt_tog", function()
		after(30, function()
			fact["ap.sdx"] = true
			keep("clock_short_date", fact["ap.sdt"] == true and "1" or "0", clock_again)
		end)
	end)
	on("ap.sdbl_tog", function() adv_pick("ap.sdbl", "super_double", "sup.dbl_on") end)
	on("ap.bmp_tog", function() adv_pick("ap.bmp", "bar_media", "lay.bmp") end)
	on("ap.bmbp_tog", function() adv_pick("ap.bmb_p", "bar_media_prev", "lay.bmb_p") end)
	on("ap.bmbt_tog", function() adv_pick("ap.bmb_t", "bar_media_play", "lay.bmb_t") end)
	on("ap.bmbn_tog", function() adv_pick("ap.bmb_n", "bar_media_next", "lay.bmb_n") end)
	on("ap.bms_tog", function() adv_pick("ap.bmsc", "bar_media_scroll", "lay.bms") end)
	on("ap.bm2_tog", function() adv_pick("ap.bm2", "bar_media_two_lines", "lay.bm2") end)
	on("ap.mpl_tog", function() adv_pick("ap.mpl", "media_player", "lay.mpl") end)
	-- Excluded Programs: asked when its rows open, kept and told at once
	local MWATCH = (sys.ask("env", "HOME") or "") .. "/.config/pleamar/wm/tools/media-watch.py"
	local mx = {}
	local function mx_rows()
		local rows = {}
		for i, p in ipairs(mx) do if i <= 24 then rows[i] = { name = p.name, out = p.excluded == true } end end
		model["apmx"] = rows
	end
	on("ap.mx_open", function()
		run("python3", { MWATCH, "players" }, function(out, code)
			local ok, l = pcall(json.decode, out or "")
			if code ~= 0 or not ok or type(l) ~= "table" then log("appearance: media players:", out) return end
			mx = l
			mx_rows()
		end)
	end)
	on("ap.mx_tog", function(i)
		local p = mx[(tonumber(i) or -1) + 1]
		if not p then return end
		p.excluded = not p.excluded
		mx_rows()
		local l = {}
		for _, x in ipairs(mx) do if x.excluded then l[#l + 1] = x.key end end
		local v = #l > 0 and table.concat(l, ",") or "-"
		keep("media_exclude", v, function() tell_shell("text qs.mexcl " .. v) end)
	end)
	-- Windows › Square Corners: the installed programs, asked when its rows
	-- open; the ids kept (square_corners) and the names their windows go by
	-- (square_corners_keys), the shell told at once (text ui.sqk)
	local CORNERS = (sys.ask("env", "HOME") or "") .. "/.config/pleamar/wm/tools/corner-apps.py"
	local sq = {}
	local function sq_rows()
		local rows = {}
		for i, p in ipairs(sq) do if i <= 256 then rows[i] = { name = p.name, out = p.out == true } end end
		model["apsq"] = rows
	end
	on("ap.sq_open", function()
		run("python3", { CORNERS, "list" }, function(out, code)
			local ok, l = pcall(json.decode, out or "")
			if code ~= 0 or not ok or type(l) ~= "table" then log("appearance: programs:", out) return end
			sq = l
			sq_rows()
		end)
	end)
	on("ap.sq_tog", function(i)
		local p = sq[(tonumber(i) or -1) + 1]
		if not p then return end
		p.out = not p.out
		sq_rows()
		local ids, keys, seen = {}, {}, {}
		for _, x in ipairs(sq) do
			if x.out then
				ids[#ids + 1] = x.id
				for _, k in ipairs(x.keys or {}) do
					if not seen[k] then seen[k] = true; keys[#keys + 1] = k end
				end
			end
		end
		local v = #ids > 0 and table.concat(ids, ",") or "-"
		local kv = #keys > 0 and table.concat(keys, ",") or "-"
		keep("square_corners", v, function()
			keep("square_corners_keys", kv, function() tell_shell("text ui.sqk " .. kv) end)
		end)
	end)
	on("ap.prev_tog", function() adv_pick("ap.prev", "window_previews", "lay.prev") end)
	on("ap.ind_set", function() adv_pick("ap.ind", "running_indicator", "lay.ind", { "default", "dots", "line" }) end)
	-- the Taskbar page
	on("ap.tpos_set", function() adv_pick("ap.tpos", "panel_position", "lay.tpos", { "bottom", "top" }) end)
	on("ap.tanc_set", function() adv_pick("ap.tanc", "panel_anchor", "lay.tanc", { "start", "middle", "end" }) end)
	on("ap.ah_set", function() adv_pick("ap.ah", "panel_autohide", "lay.ah", { "off", "always", "dodge" }) end)
	on("ap.tdyn_tog", function() adv_pick("ap.tdyn", "panel_length_dynamic", "lay.tdyn") end)
	on("ap.tlen_set", function() adv_num("ap.tlen") end)
	-- Icon: the distribution's logo, Show Apps', or a picture of one's own
	-- (Custom…: the portal's file chooser, tools/pick-image.sh icon; chosen
	-- again on every press, and the choice before kept if it is cancelled)
	local mic_was = 0
	on("ap.mic_set", function()
		after(30, function()
			local v = tonumber(fact["ap.mic"]) or 0
			if v ~= 2 then
				mic_was = v
				adv_pick("ap.mic", "menu_button_icon", "sm.icon", { "logo", "show-apps", "custom" })
				return
			end
			run("sh", { PICK, "icon" }, function(out, code)
				local p = (out or ""):gsub("%s+$", "")
				if code ~= 0 or p == "" then
					fact["ap.mic"] = mic_was
					return
				end
				mic_was = 2
				keep("menu_button_icon_path", p)
				keep("menu_button_icon", "custom")
				tell_shell("text sm.custom_icon " .. p)
				tell_shell("fact sm.has_cust true")
				tell_shell("fact sm.icon 2")
			end)
		end)
	end)
	on("ap.msk_set", function() adv_pick("ap.msk", "menu_hotkey", "sm.super", { "start-menu", "overview", "search" }) end)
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
	-- Blur Windows: the shell told, GTK's and Qt's backgrounds rewritten
	on("ap.fxwin_tog", function()
		after(30, function()
			local v = fact["ap.fxwin"] == true
			fact["ui.bwin"] = v
			keep("fx_windows", v and "1" or "0", extras)
			tell_shell("fact ui.bwin " .. tostring(v))
		end)
	end)
	-- Transparent Browsers: Firefox's and Zen's own transparency flags
	-- (tools/adapt-apps.py browsers), which they read when they start
	local AA = home .. "/.config/pleamar/wm/tools/adapt-apps.py"
	on("ap.fxweb_tog", function()
		after(30, function()
			local v = fact["ap.fxweb"] == true
			keep("fx_websites", v and "1" or "0", function()
				run("python3", { AA, "browsers" }, function(out, code) if code ~= 0 then log("appearance: transparent browsers:", out) end end)
			end)
		end)
	end)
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
	-- (the folders are in the accent whether Tint Icons is on or not: the
	-- theme is made again for every accent and style)
	local function retint()
		if tinting then return end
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
	retint_fn = retint
	on("ap.theme", function() after(6000, retint) end)
	-- (and made once, the first time: before, only Tint Icons made it)
	run("python3", { TINT, "ensure" }, function(out, code)
		if code ~= 0 then log("appearance: icon-tint:", out) end
		if (out or ""):match("tinted") then tell_shell("emit icons.reload") end
	end)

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
	-- ---- Lock Screen › Style: the tiles' clock and name, as logic/lock.luau
	-- makes the lock screen's (the time as the clock format says; GNOME's
	-- "%A %B %-d", Sonoma's "Tuesday, December 22" and its time without AM/PM)
	do
		local MONTHS = { "January", "February", "March", "April", "May", "June", "July",
			"August", "September", "October", "November", "December" }
		local DAYS = { "Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday" }
		local h24, last = true, ""
		local function tick()
			local t = os.date("*t")
			local tm
			if h24 then
				tm = string.format("%02d:%02d", t.hour, t.min)
			else
				local h = t.hour % 12
				if h == 0 then h = 12 end
				tm = string.format("%d:%02d %s", h, t.min, t.hour < 12 and "AM" or "PM")
			end
			local key = tm .. t.day
			if key == last then return end
			last = key
			-- (in the user's language, as logic/lock.luau says it)
			local function L(x) local ok, v = pcall(tr, x); return ok and v or x end
			local function fill(f, v) return (L(f):gsub("{(%a+)}", function(k) return v[k] or "" end)) end
			local day, month = L(DAYS[t.wday] or ""), L(MONTHS[t.month] or "")
			text["ap.lk_time"] = tm
			text["ap.lk_date"] = fill("{A} {B} {d}", { A = day, B = month, d = tostring(t.day) })
			text["ap.lk_stime"] = (tm:gsub(" [AP]M$", ""))
			text["ap.lk_sdate"] = fill("{A}, {B} {d}", { A = day, B = month, d = tostring(t.day) })
		end
		local function read_fmt()
			run("gsettings", { "get", "org.gnome.desktop.interface", "clock-format" }, function(out)
				h24 = not (out or ""):match("12h")
				last = ""
				tick()
			end)
		end
		tick()
		read_fmt()
		every(2000, tick)
		every(60000, read_fmt)
		run("id", { "-un" }, function(out)
			local user = (out or ""):gsub("%s+$", "")
			if user == "" then return end
			text["ap.lk_user"] = user
			run("getent", { "passwd", user }, function(line)
				local real = (((line or ""):match("^[^:]*:[^:]*:[^:]*:[^:]*:([^:]*):") or ""):match("^([^,]*)")) or ""
				if real ~= "" then text["ap.lk_user"] = real end
			end)
		end)
	end

end
