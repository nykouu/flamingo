-- The preferences the shell shares with GNOME and Flamingo Settings, read at
-- start from where GNOME keeps them (gsettings). Settings changes them there
-- and tells the shell at once (`say wm fact accent …`, `text wall.path …`).
local ACCENTS = { blue = true, teal = true, green = true, yellow = true, orange = true, red = true, pink = true, purple = true, slate = true }

local function unquote(s)
	s = (s or ""):gsub("%s+$", "")
	return (s:gsub("^'(.*)'$", "%1"))
end

-- A theme (Settings › Appearance, tools/theme.py): ~/.config/flamingo/theme.json
-- as the palette's th.* facts (the same in settings/appearance.luau)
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

-- (session.luau's bus: the other logic files are told the theme changed)
local bus = { changed = function() end }
local function theme_facts(st)
	acc_facts(type(st) == "table" and (st.id or "default") == "default" and st.accent_custom or nil)
	bus.changed("fact:acc.on")
	if type(st) ~= "table" or not st.roles or st.id == "default" then
		fact["th.on"] = false
		bus.changed("fact:th.on")
		return
	end
	for k, key in pairs(ROLE) do
		local r, g, b = channels(st.roles[key])
		fact["th." .. k .. ".r"] = r
		fact["th." .. k .. ".g"] = g
		fact["th." .. k .. ".b"] = b
	end
	fact["th.dark"] = st.dark ~= false
	-- its darkest colour (relative luminance), and Yaru
	local best, br, bg_, bb = 9, 0, 0, 0
	for _, key in ipairs({ "window-bg-color", "view-bg-color", "headerbar-bg-color", "card-bg-color", "popover-bg-color", "sidebar-bg-color" }) do
		if st.roles[key] then
			local r, g, b = channels(st.roles[key])
			local l = 0.2126 * r + 0.7152 * g + 0.0722 * b
			if l < best then best, br, bg_, bb = l, r, g, b end
		end
	end
	fact["th.dk.r"] = br
	fact["th.dk.g"] = bg_
	fact["th.dk.b"] = bb
	fact["th.yaru"] = tostring(st.id or ""):match("^yaru") ~= nil
	fact["th.on"] = true
	bus.changed("fact:th.on")
end

return function(b)
	bus = b or bus
	do
		local THEME = (sys.ask("env", "HOME") or "") .. "/.config/pleamar/wm/tools/theme.py"
		local function read_theme()
			run("python3", { THEME, "current" }, function(out)
				local ok, st = pcall(json.decode, out or "")
				if ok then theme_facts(st) end
			end)
		end
		read_theme()
		-- Settings applied one (say wm emit th.reload)
		on("th.reload", read_theme)
		-- Dark Style in Quick Settings with a theme on: the theme's other variant
		-- (Catppuccin Mocha ↔ Latte, Yaru Dark ↔ Light, Adaptive Dark ↔ Light…),
		-- or GNOME's own light or dark style when it has none (theme.py toggle
		-- takes the theme off; the scene's rule has set the style already)
		-- (it waits for the screen's picture: parts/wm/transition.plm; then
		-- lets the picture fade, sty.release)
		on("sty.go", function()
			local wall = text["wall.path"] or ""
			fact["th.dark"] = not fact["th.dark"]
			bus.changed("fact:th.dark")
			run("python3", { THEME, "toggle", wall }, function(out, code)
				if code ~= 0 then log("Dark Style: theme.py toggle:", out) emit("sty.release") return end
				local ok, st = pcall(json.decode, out or "")
				if ok and type(st) == "table" then theme_facts(st) end
				after(150, function() emit("sty.release") end)
			end)
		end)
	end
	run("gsettings", { "get", "org.gnome.desktop.interface", "accent-color" }, function(out, code)
		local name = unquote(out)
		if code == 0 and ACCENTS[name] then fact["accent"] = name; bus.changed("fact:accent") end
	end)
	run("gsettings", { "get", "org.gnome.desktop.interface", "show-battery-percentage" }, function(out, code)
		if code == 0 then fact["tb.bat_pct"] = (out or ""):match("true") ~= nil end
	end)
	-- Settings › Multitasking
	run("gsettings", { "get", "org.gnome.desktop.interface", "enable-hot-corners" }, function(out, code)
		if code == 0 then fact["hc.on"] = (out or ""):match("true") ~= nil end
	end)
	run("gsettings", { "get", "org.gnome.desktop.wm.preferences", "num-workspaces" }, function(out, code)
		local n = tonumber((out or ""):match("(%d+)"))
		if code == 0 and n then fact["ws.count"] = n end
	end)
	-- mutter's edge-tiling and dynamic-workspaces live in Flamingo's own file
	-- (mutter's schema is not installed)
	local home = sys.ask("env", "HOME") or ""
	local gtk_look_fn
	local keys_mode     -- (set below, with gtk_look)
	local slide_restart -- (set below: Background › Slideshow)
	local function gtk_look_later() after(50, function() if gtk_look_fn then gtk_look_fn() end end) end
	run("python3", { home .. "/.config/pleamar/wm/tools/flamingo-conf.py", "get-all" }, function(out, code)
		if code ~= 0 then return end
		local c = {}
		for k, v in (out or ""):gmatch("([%w_.]+)=([^\n]*)") do c[k] = v end
		if c["edge_tiling"] then fact["wm.edge_tile"] = c["edge_tiling"] == "1" end
		-- Settings › Notifications › Other Notifications (logic/notifications.luau)
		fact["nt.other"] = c["other_notifications"] ~= "0"
		bus.changed("fact:nt.other")
		-- (on Flamingo Plasma KWin says it: logic/litewin.luau)
		if c["workspaces_per_monitor"] and not bus.per_kwin then fact["ws.per"] = c["workspaces_per_monitor"] == "1" end
		if c["dynamic_workspaces"] then fact["ws.dynamic"] = c["dynamic_workspaces"] == "1" end
		if c["overlay_key"] then fact["ov.super_key"] = c["overlay_key"] == "1" end
		-- Settings › Appearance › Layout (parts/layout.plm)
		local LAYOUTS = { gnome = 0, taskbar = 1, dock = 2, ubuntu = 3 }
		if c["desktop_layout"] and LAYOUTS[c["desktop_layout"]] then fact["lay.mode"] = LAYOUTS[c["desktop_layout"]] end
		-- its Advanced Layout Settings (parts/layout.plm)
		local function num(k, f, lo, hi) local v = tonumber(c[k]); if v then fact[f] = math.max(lo, math.min(hi, v)) end end
		num("panel_size", "lay.tbh", 32, 96)
		-- (the room it keeps: rounded up to 8 px, parts/layout.plm lay.tbr)
		fact["lay.tbr"] = math.ceil((tonumber(fact["lay.tbh"]) or 48) / 8) * 8
		-- the taskbar's Position tab (Dash to Panel's): its edge, length,
		-- anchor, autohide, and its elements' order, shown and places
		-- (settings.conf panel_elements: "showapps:1:left,taskbar:1:left,…")
		if c["panel_position"] then fact["lay.tpos"] = (c["panel_position"] == "top") and 1 or 0 end
		num("panel_length", "lay.tlen", 10, 100)
		if c["panel_length_dynamic"] then fact["lay.tdyn"] = c["panel_length_dynamic"] == "1" end
		if c["panel_anchor"] then fact["lay.tanc"] = ({ start = 0, middle = 1, ["end"] = 2 })[c["panel_anchor"]] or 1 end
		if c["panel_autohide"] then fact["lay.ah"] = ({ off = 0, always = 1, dodge = 2 })[c["panel_autohide"]] or 0 end
		if c["panel_elements"] and c["panel_elements"] ~= "" then
			local EL = { showapps = 0, activities = 1, leftbox = 2, taskbar = 3, centerbox = 4, rightbox = 5, datemenu = 6, systemmenu = 7, desktop = 8 }
			local POS = { left = 0, right = 1, center = 2, monitor = 3 }
			local seen, rank = {}, 0
			for item in c["panel_elements"]:gmatch("[^,]+") do
				local name, vis, pos = item:match("^%s*([%w]+):(%d):(%w+)%s*$")
				local id = name and EL[name]
				if id and not seen[id] then
					seen[id] = true
					fact["pe.r." .. id] = rank
					fact["pe.v." .. id] = vis == "1"
					fact["pe.p." .. id] = POS[pos] or 0
					rank = rank + 1
				end
			end
			-- (any it does not name: after the rest, as they were)
			for _, id in pairs(EL) do
				if not seen[id] then fact["pe.r." .. id] = rank + id end
			end
		end
		num("dock_icon_size", "lay.di", 32, 64)
		num("panel_opacity", "lay.op", 0, 1)
		num("menu_height", "sm.hh", 400, 800)
		if c["dock_extend"] then fact["lay.ext"] = c["dock_extend"] == "1" end
		if c["show_apps_button"] then fact["lay.sab"] = c["show_apps_button"] ~= "0" end
		fact["lay.prev"] = c["window_previews"] == "1"
		fact["lay.otb"] = tonumber(c["overview_taskbar"]) or 0
		fact["lay.bmp"] = c["bar_media"] == "1"
		text["ui.sqk"] = c["square_corners_keys"] or ""
		bus.changed("text:ui.sqk")
		local all = c["bar_media_buttons"] ~= "0"
		local function btn(k) if c[k] == nil then return all end return c[k] ~= "0" end
		fact["lay.bmb_p"] = btn("bar_media_prev")
		fact["lay.bmb_t"] = btn("bar_media_play")
		fact["lay.bmb_n"] = btn("bar_media_next")
		fact["lay.bms"] = c["bar_media_scroll"] == "1"
		fact["lay.bm2"] = c["bar_media_two_lines"] ~= "0"
		if tonumber(c["bar_media_width"]) then fact["lay.bmw"] = tonumber(c["bar_media_width"]) end
		fact["lay.mpl"] = c["media_player"] ~= "0"
		local IND = { default = 0, dots = 1, line = 2 }
		if IND[c["running_indicator"] or ""] then fact["lay.ind"] = IND[c["running_indicator"]] end
		if c["menu_button_icon"] then fact["sm.icon"] = ({ ["show-apps"] = 1, custom = 2 })[c["menu_button_icon"]] or 0 end
		if c["menu_button_icon_path"] then
			text["sm.custom_icon"] = c["menu_button_icon_path"]
			fact["sm.has_cust"] = c["menu_button_icon_path"] ~= ""
		end
		fact["sup.dbl_on"] = c["super_double"] ~= "0"
		if c["menu_hotkey"] then fact["sm.super"] = ({ overview = 1, search = 2 })[c["menu_hotkey"]] or 0 end
		-- Settings › Multitasking › Tiling and More
		if tonumber(c["tile_gap"]) then fact["tl.gap"] = tonumber(c["tile_gap"]) end
		if c["hot_edge"] then fact["he.on"] = c["hot_edge"] == "1" end
		if c["tile_border"] then fact["tl.bon"] = c["tile_border"] == "1" end
		if tonumber(c["tile_border_width"]) then fact["tl.bw"] = tonumber(c["tile_border_width"]) end
		local FM = { click = 0, hover = 1, tiling = 2 }
		if c["focus_mode"] and FM[c["focus_mode"]] then fact["wm.ffm"] = FM[c["focus_mode"]] end
		-- Settings › Appearance › More › Legacy Flyouts
		fact["ui.legacy"] = c["legacy_flyouts"] == "1"
		local WC = { default = 0, colored = 1, macos = 2, breeze = 3, mint = 4, hidden = 5 }
		fact["ui.wc"] = WC[c["window_controls"] or "default"] or 0
		fact["ui.wcc"] = c["window_controls_compact"] == "1"
		local FX = { none = 0, blur = 1, glass = 2 }
		fact["ui.fx"] = FX[c["window_effect"] or "none"] or 0
		fact["ui.static"] = c["static_workspace"] == "1"
		fact["ui.cube"] = tonumber(c["desktop_cube"]) or -1
		fact["ui.cube_desk"] = tonumber(c["cube_drag_desktop"]) or 0
		fact["ui.cube_panel"] = tonumber(c["cube_drag_panel"]) or 0
		fact["ui.cube_closed"] = c["cube_closed"] == "0" and 0 or 1
		fact["ui.jelly_lv"] = tonumber(c["jelly_level"]) or 2
		fact["ui.jelly_rs"] = tonumber(c["jelly_resize"]) or 0
		fact["ui.jelly"] = tonumber(c["jelly_mode"]) or -1
		fact["ui.lockwall"] = c["lock_wallpaper"] ~= "0"
		fact["ui.lockstyle"] = c["lock_style"] == "sonoma" and 1 or 0
		fact["ui.slide"] = tonumber(c["wall_slideshow"]) or 0
		if slide_restart then slide_restart() end
		fact["ui.lockprim"] = c["lock_primary"] == "1"
		fact["mic.ind"] = c["mic_indicator"] ~= "0"
		-- Settings › Sound › Sounds › Volume Change Sound (logic/osd.luau)
		fact["ui.vsound"] = c["volume_sound"] ~= "0"
		-- Settings › Advanced Layout › Notification Badges
		fact["ui.badges"] = c["dock_badges"] ~= "0"
		fact["lay.clk2"] = c["clock_two_lines"] == "1"
		if tonumber(c["fx_blur"]) then fact["ui.fx_blur"] = tonumber(c["fx_blur"]) end
		if tonumber(c["fx_alpha"]) then fact["ui.fx_alpha"] = tonumber(c["fx_alpha"]) end
		if tonumber(c["fx_tint"]) then fact["ui.fx_tint"] = tonumber(c["fx_tint"]) end
		if tonumber(c["fx_curve"]) then fact["ui.fx_curve"] = tonumber(c["fx_curve"]) end
		fact["ui.fx_behind"] = c["fx_behind"] == "1"
		fact["ui.bshell"] = c["fx_shell"] ~= "0"
		fact["ui.bwin"] = c["fx_windows"] ~= "0"
		fact["imm.mute"] = c["imm_mute"] == "1"
		fact["imm.glow"] = c["imm_glow"] ~= "0"
		fact["ui.tbs"] = ({ opaque = 0, blurred = 1, transparent = 2 })[c["topbar_style"] or ""] or ((c["fx_shell"] == "1") and 1 or 0)
		fact["ov.login"] = c["overview_on_login"] ~= "0"
		fact["ui.ovblur"] = c["fx_overview"] == "1"
		-- Quick Settings › Tiling: on or off, and its layout
		if c["tiling"] then fact["tl.on"] = c["tiling"] == "1" end
		if c["tiling_layout"] then fact["tl.mode"] = (c["tiling_layout"] == "scrolling") and 1 or 0 end
		-- Multitasking › Tiling › Per Workspace, and each workspace's own
		-- (parts/quicksettings/quicksettings.plm tl.w*)
		fact["tl.perws"] = c["tiling_per_workspace"] == "1"
		local k = 1
		for v in (c["tiling_ws"] or ""):gmatch("[^,]+") do
			if k <= 9 then fact["tl.w" .. k] = tonumber(v) or -1 end
			k = k + 1
		end
		if fact["tl.on"] == true then gtk_look_later() end
		keys_mode()
	end)
	-- Do Not Disturb is GNOME's show-banners, the other way round: read it, and
	-- write it back when the Quick Settings toggle (or Settings) changes it
	local dnd_known = false
	run("gsettings", { "get", "org.gnome.desktop.notifications", "show-banners" }, function(out, code)
		if code == 0 then fact["dnd"] = (out or ""):match("false") ~= nil end
		dnd_known = true
	end)
	on("fact:dnd", function(v)
		if not dnd_known then return end
		run("gsettings", { "set", "org.gnome.desktop.notifications", "show-banners", tostring(v ~= true) }, function() end)
	end)
	-- Settings › Appearance › Background's Fill / Fit / Stretch: GNOME's picture-options
	run("gsettings", { "get", "org.gnome.desktop.background", "picture-options" }, function(out, code)
		if code ~= 0 then return end
		local o = unquote(out)
		fact["wall.fit"] = (o == "scaled" or o == "centered") and 1 or (o == "stretched" and 2 or (o == "spanned" and 3 or 0))
	end)
	local function read_wall()
	run("gsettings", { "get", "org.gnome.desktop.background", "picture-uri" }, function(out, code)
		local p = unquote(out):gsub("^file://", "")
		local ext = (p:match("%.(%w+)$") or ""):lower()
		local ok = ext == "png" or ext == "jpg" or ext == "jpeg" or ext == "webp" or ext == "gif" or ext == "apng"
		if code == 0 and ok and p:sub(1, 1) == "/" then
			text["wall.path"] = p
			bus.changed("text:wall.path")
		elseif not ({ mp4 = 1, webm = 1, mkv = 1, mov = 1, m4v = 1 })[ext] then
			-- not one pleamar can draw (none, a .jxl, an XML slideshow): its PNG twin,
			-- GNOME's default or the distribution's (tools/default-wallpaper.py)
			run("python3", { home .. "/.config/pleamar/wm/tools/default-wallpaper.py", p }, function(o)
				local d = (o or ""):gsub("%s+$", "")
				if d ~= "" then text["wall.path"] = d; bus.changed("text:wall.path") end
			end)
		end
	end)
	end
	-- Settings › Appearance › Background › Select Random on Login: another of
	-- the wallpapers, once a login, before the one in use is read
	-- (tools/random-wall.py; logic/wallvideo.luau reads it again: wall.reload)
	run("python3", { home .. "/.config/pleamar/wm/tools/random-wall.py", "login" }, function(out)
		read_wall()
		if (out or ""):match("%S") then bus.changed("wall.reload") end
	end)
	-- Settings › Appearance › Background › Slideshow: the next of those
	-- wallpapers every ui.slide minutes (the shell fades it in:
	-- logic/walladapt.luau's slots). One timer at a time: a newer one (the
	-- setting changed) leaves the older to do nothing
	local slide_gen = 0
	slide_restart = function()
		slide_gen = slide_gen + 1
		local mine = slide_gen
		local m = tonumber(fact["ui.slide"]) or 0
		if m <= 0 then return end
		after(math.floor(m * 60000), function()
			if mine ~= slide_gen then return end
			run("python3", { home .. "/.config/pleamar/wm/tools/random-wall.py", "next" }, function(out)
				if (out or ""):match("%S") then read_wall(); bus.changed("wall.reload") end
				if mine == slide_gen then slide_restart() end
			end)
		end)
	end
	on("fact:ui.slide", function() slide_restart() end)
	slide_restart()
	-- the terminal Super+Return / Super+T open: $TERMINAL, then the one chosen
	-- in Settings › Apps › Default Apps (xdg-terminal-exec's list), then the
	-- desktop's default and GNOME's Console and the usual ones (tools/terminal.py)
	run("python3", { home .. "/.config/pleamar/wm/tools/terminal.py", "cmd" }, function(out)
		local t = (out or ""):gsub("%s+$", "")
		if t ~= "" then text["term.cmd"] = t end
	end)
	-- The pointer: pleamar-wm reads ~/.icons/default/index.theme (not gsettings)
	-- when it starts; keep that file on GNOME's cursor-theme, as mutter follows it
	local function cursor_sync()
		run("python3", { home .. "/.config/pleamar/wm/tools/cursor-theme.py" }, function(out, code)
			if code == 0 and (out or ""):match("^changed") then log("cursor theme for pleamar-wm:", out) end
		end)
	end
	cursor_sync()
	every(60000, cursor_sync)
	-- The app menu's Flamingo Settings and Update Flamingo entries
	-- (~/.local/share/applications, tools/desktop-entries.py)
	run("python3", { home .. "/.config/pleamar/wm/tools/desktop-entries.py" }, function(out, code)
		if code ~= 0 then log("desktop entries:", out) end
	end, { errors = true })
	-- GTK programs that draw their own title bar take GNOME's theme (Adwaita) and
	-- buttons (close only), not Plasma's Breeze (tools/gtk-look.py)
	-- and the window buttons' layout, which our title bars follow too (State:
	-- wl / wr). Settings › Appearance changes it and says bl.reload.
	local CODE = { minimize = 1, maximize = 2, close = 3 }
	local function layout_facts(layout)
		local l, r = (layout or "appmenu:close"):match("^([^:]*):?(.*)$")
		local function side(str, pre)
			local k = 0
			for id in (str or ""):gmatch("[^,]+") do
				if CODE[id] and k < 3 then fact[pre .. k] = CODE[id]; k = k + 1 end
			end
			for j = k, 2 do fact[pre .. j] = 0 end
		end
		side(l, "wl.")
		side(r, "wr.")
	end
	-- The window keys: the tiling set live while tiling is on, the floating
	-- set otherwise (tools/keys-conf.py mode; pleamar-wm reads keys.conf again)
	keys_mode = function()
		run("python3", { home .. "/.config/pleamar/wm/tools/keys-conf.py", "mode", fact["tl.on"] == true and "on" or "off" }, function(out, code)
			if code ~= 0 then log("tiling keys:", out) end
		end)
	end
	local function gtk_look()
		local args = { home .. "/.config/pleamar/wm/tools/gtk-look.py" }
		if fact["tl.on"] == true then args[2] = "--tiling" end
		run("python3", args, function(out, code)
			if code ~= 0 then return end
			if (out or ""):match("^changed") then log("GTK look: GNOME's") end
			layout_facts((out or ""):match("^%S+%s+(%S+)"))
		end)
	end
	gtk_look_fn = gtk_look
	gtk_look()
	on("bl.reload", gtk_look)
	-- Tiling turned on or off, or its layout changed: kept, and the programs'
	-- own buttons go (or come back)
	local tl_gen = 0
	on("tl.changed", function()
		local conf = home .. "/.config/pleamar/wm/tools/flamingo-conf.py"
		run("python3", { conf, "set", "tiling", fact["tl.on"] == true and "1" or "0" }, function()
			run("python3", { conf, "set", "tiling_layout", (tonumber(fact["tl.mode"]) == 1) and "scrolling" or "tiling" }, function()
				-- (each workspace's, once the scene has kept the one shown)
				after(50, function()
					local w = {}
					for k = 1, 9 do w[k] = tostring(math.floor(tonumber(fact["tl.w" .. k]) or -1)) end
					run("python3", { conf, "set", "tiling_ws", table.concat(w, ",") }, function() end)
				end)
			end)
		end)
		-- (after the workspaces have slid: the programs redrawing their own
		-- buttons and pleamar-wm reading keys.conf again, mid-slide, made it
		-- stutter; a burst of changes is one)
		tl_gen = tl_gen + 1
		local mine = tl_gen
		after(450, function()
			if mine ~= tl_gen then return end
			gtk_look()
			keys_mode()
		end)
	end)
	-- GNOME's window buttons for programs that draw them from the icon theme
	-- (Chromium, Electron): tools/window-icons.py shadows Breeze's four
	run("python3", { home .. "/.config/pleamar/wm/tools/window-icons.py" }, function(out, code)
		if code ~= 0 then log("window icons:", out) end
	end)
	-- GNOME opens the overview when the session starts (overview.js
	-- runStartupAnimation). Only the first start in a login: a marker in
	-- XDG_RUNTIME_DIR, which goes at logout (the shell reloading keeps it shut)
	-- The marker names the compositor: XDG_RUNTIME_DIR outlives a logout
	-- while anything of the user's still runs, so a bare marker kept the
	-- overview shut at every later login. Its Wayland socket (made anew each
	-- time it starts) where there is one, else the window manager's process:
	-- the outermost pleamar was the shell itself under another compositor
	-- (Lite, Plasma), and each restart of it opened the overview again. One
	-- marker per display, so a headless look does not count as a new login.
	run("python3", { "-c", [[
import os
run = os.environ.get('XDG_RUNTIME_DIR') or '/tmp'
disp = os.environ.get('WAYLAND_DISPLAY') or ''
p = os.path.join(run, 'flamingo-started' + ('-' + os.path.basename(disp) if disp else ''))
def compositor():
    try:
        st = os.stat(disp if os.path.isabs(disp) else os.path.join(run, disp))
        return 'socket %d %d' % (st.st_ino, int(st.st_mtime))
    except OSError:
        return None
def wm():
    # the outermost pleamar process above this one: the window manager
    pid, found = os.getppid(), None
    for _ in range(8):
        try:
            comm = open('/proc/%d/comm' % pid).read().strip()
            stat = open('/proc/%d/stat' % pid).read().rsplit(')', 1)[1].split()
        except OSError:
            break
        if comm.startswith('pleamar'):
            found = '%d %s' % (pid, stat[19])
        pid = int(stat[1])
        if pid <= 1:
            break
    return found or str(os.getppid())
me = (disp and compositor()) or wm()
try:
    old = open(p).read().strip()
except OSError:
    old = ''
open(p, 'w').write(me)
print('again' if old == me else 'first')
]] }, function(out, code)
		if code ~= 0 or not (out or ""):match("first") then return end
		-- unless Settings › Appearance › Advanced Layout Settings › Show
		-- Overview on Login is off (read here: the settings above may not
		-- have come back yet)
		run("python3", { home .. "/.config/pleamar/wm/tools/flamingo-conf.py", "get-all" }, function(conf)
			if not (conf or ""):match("\noverview_on_login=0") and not (conf or ""):match("^overview_on_login=0") then
				-- (Lite's logic answers for its desktop: on Plasma, KWin's
				-- overview, the workspaces, not the app grid: logic/litewin.luau)
				if bus.login_overview then bus.login_overview() else fact["ov.open"] = true end
			end
		end)
	end)

	-- Accessibility: Text Size (text-scaling-factor) and Overamplification
	-- (allow-volume-above-100-percent: the volume goes to 150 %); Settings
	-- also says them at once (say wm fact ui.text_scale / au.vmax)
	run("gsettings", { "get", "org.gnome.desktop.interface", "text-scaling-factor" }, function(out, code)
		local f = tonumber((out or ""):match("[%d%.]+") or "")
		if code == 0 and f and f > 0 then fact["ui.text_scale"] = math.max(0.5, math.min(3, f)) end
	end)
	run("gsettings", { "get", "org.gnome.desktop.sound", "allow-volume-above-100-percent" }, function(out, code)
		if code == 0 then fact["au.vmax"] = (out or ""):match("true") and 1.5 or 1 end
	end)

	-- housekeeping, as gnome-settings-daemon's (Privacy & Security › File
	-- History & Trash): old Trash and temporary files, the file history's
	-- age; a minute after start, then every hour
	local HK = home .. "/.config/pleamar/wm/tools/privacy-tool.py"
	local function housekeeping() run("python3", { HK, "housekeeping" }, function() end) end
	after(60000, housekeeping)
	every(3600000, housekeeping)
end
