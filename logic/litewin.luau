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
--
-- Flamingo Plasma (KWin with Flamingo's overview effect loaded,
-- kwin/effects/flamingo-overview: the helper says so, lite.plasma): the
-- overview is KWin's to draw and the dock's items, the colours and the
-- wallpaper are the shell's to tell (a `state` line to the helper, which
-- answers the effect), and so are the app grid's apps and folders
-- (logic/apps.luau's, an `apps` line); what is pressed there comes back
-- (dock, launch, type, barclick). Quick Settings' Tiling, dynamic workspaces, the hot corner and
-- where a minimized window goes are kwinrc keys of Flamingo's KWin script
-- and effects (kwin/), written through the helper. The workspaces KWin
-- tells are the bar's pill and the switcher popup's.
return function(bus)
	local HOME = sys.ask("env", "HOME") or ""
	local TOOL = HOME .. "/.config/pleamar/wm/tools/lite-windows.py"
	local CONF = HOME .. "/.config/pleamar/wm/tools/flamingo-conf.py"
	local mon_desk = {}      -- monitor name -> the id of the workspace it shows (Separate Workspaces per Monitor)
	local imm_here = false   -- KWin's current workspace is the Immersive one
	local wins = {}          -- { id, app, title, active, minimized }
	local pins = {}          -- .desktop ids
	local info = {}          -- app -> { id, name, icon } (asked once)
	local asked = {}
	local items = {}         -- what is shown: { key, pinned, wins = {} }
	-- how many items the taskbar and the dock have room for (lite.plm's
	-- dk.max); badges (logic/badges.luau) reads it from the bus too
	local MAX = 24
	if bus then bus.dock_max = MAX end
	-- An item's name: its .desktop file's; for a window no .desktop file
	-- names (a Windows program under Proton is steam_app_default, under Wine
	-- PROGRAM.exe) its window's title, as a taskbar shows it
	local function item_name(it, i)
		if not it then return "" end
		local named = i and i.id ~= "" and i.name
		local title = (it.wins[1] and it.wins[1].title) or it.title or ""
		if not named and title ~= "" then return title end
		return (i and i.name) or it.app or ""
	end
	local helper = nil       -- tools/lite-windows.py watch (KWin)
	local service = false    -- pleamar's `window` service answers
	local plasma = false     -- KWin has Flamingo's overview: Flamingo Plasma
	local per_is             -- (Separate Workspaces per Monitor, as KWin has it: below)
	local ws_known = false   -- the workspace shown has been told once (no popup for the first)

	-- ---- what the overview effect is told (State)
	local ACCENT = { blue = "#3584e4", teal = "#2190a4", green = "#3a944a", yellow = "#c88800", orange = "#ed5b00",
		red = "#e62d42", pink = "#d56199", purple = "#9141ac", slate = "#6f8396" }   -- theme/palette.plm accent_bg_color
	local function col(n)
		return { tonumber(fact["th." .. n .. ".r"]) or 0, tonumber(fact["th." .. n .. ".g"]) or 0, tonumber(fact["th." .. n .. ".b"]) or 0 }
	end
	local function mixc(a, b, t) return { a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t, a[3] + (b[3] - a[3]) * t } end
	local function hex(c)
		local f = function(v) return string.format("%02x", math.floor(math.max(0, math.min(1, v)) * 255 + 0.5)) end
		return "#" .. f(c[1]) .. f(c[2]) .. f(c[3])
	end
	-- GNOME's accent by its name, or the custom one (theme/palette.plm acc.*)
	local function gnome_accent()
		if fact["acc.on"] == true then
			return hex({ tonumber(fact["acc.r"]) or 0, tonumber(fact["acc.g"]) or 0, tonumber(fact["acc.b"]) or 0 })
		end
		return ACCENT[tostring(fact["accent"])] or ACCENT.blue
	end
	-- the overview's colours, as theme/palette.plm works them out (a palette
	-- theme's; without one the effect has gnome-shell's own, and only the
	-- accent and the entry, lighter with the light style, are said)
	local function palette()
		if fact["th.on"] == true then
			local bg, fg, card = col("bg"), col("fg"), col("card")
			local dark = fact["th.dark"] == true
			return { base = hex(dark and col("dk") or bg), bg = hex(mixc(bg, fg, 0.05)), fg = hex(fg),
				dash = fact["th.yaru"] == true and "#2c001e" or hex(card),
				badge = hex(col("red")), badge_fg = hex(col("accfg")), dash_hover = hex(mixc(card, fg, 0.07)), dash_active = hex(mixc(card, fg, 0.1)), entry = hex(mixc(bg, fg, 0.1)),
				close = hex(mixc(card, fg, 0.12)), close_hover = hex(mixc(card, fg, 0.2)), thumb = hex(card), overlay = hex(card),
				accent = hex(col("acc")),
				-- a popup menu's (the app grid's): shell.bg_color, fg_color,
				-- outer_borders_color, menuitem_hover, shadow_a
				menu = hex(col("pop")), menu_fg = hex(fg), menu_border = hex(mixc(col("pop"), fg, 0.08)),
				menu_hover = hex(mixc(col("pop"), fg, 0.07)), menu_shadow = dark and 0.2 or 0.05, borders_a = dark and 0.1 or 0.15,
				-- the switcher popup's (shell.osd_bg_color, osd_fg_color)
				osd = hex(col("pop")), osd_fg = hex(fg) }
		end
		-- (sdk: light only with the light style, or the system's light scheme)
		local style = tostring(fact["style"])
		local light = style == "light" or (style ~= "dark" and style ~= "default" and tonumber(fact["color.scheme"]) == 2)
		return { accent = gnome_accent(), entry = style == "light" and "#46464b" or "#404045",
			menu = light and "#fafafb" or "#36363a", menu_fg = light and "#222226" or "#ffffff",
			menu_border = light and "#e6e6eb" or "#424247", menu_hover = light and "#ececf0" or "#424247",
			menu_shadow = light and 0.05 or 0.2, borders_a = light and 0.15 or 0.1, osd = "#2e2e33", osd_fg = "#ffffff" }
	end
	-- KWin's title bars (Flamingo Plasma): GNOME's, in theme/palette.plm's
	-- colours (adw.sidebar_bg_color, its backdrop colour, headerbar_fg,
	-- headerbar_shade_a), the Window Controls style (ui.wc), Compact Window
	-- Decorations (ui.wcc) and button-layout
	-- (wl / wr): tools/plasma-deco.py writes them as KWin's Aurorae theme.
	-- Said again only when something in it changed.
	local DECO = HOME .. "/.config/pleamar/wm/tools/plasma-deco.py"
	local last_deco = ""
	local NAMES = { "minimize", "maximize", "close" }
	local function deco()
		if not (helper and plasma) then return end
		local style = tostring(fact["style"])
		local th = fact["th.on"] == true
		-- dk: the programs are dark (theme/palette.plm)
		local dk = th and fact["th.dark"] == true
			or (not th and (style == "dark" or (style ~= "light" and style ~= "default" and tonumber(fact["color.scheme"]) == 1)))
		local function side(pre)
			local out = {}
			for k = 0, 2 do
				local v = tonumber(fact[pre .. k]) or 0
				if NAMES[v] then out[#out + 1] = NAMES[v] end
			end
			return table.concat(out, ",")
		end
		local d = { dark = dk, wc = tonumber(fact["ui.wc"]) or 0, compact = fact["ui.wcc"] == true, left = side("wl."), right = side("wr.") }
		if th then
			d.bg, d.bg_b = hex(col("side")), hex(col("side"))
			d.fg, d.fg_a = hex(col("hbfg")), 1
			d.accent, d.accent_fg = hex(col("acc")), hex(col("accfg"))
			d.red, d.yellow, d.green = hex(col("red")), hex(col("yellow")), hex(col("green"))
		else
			d.bg = dk and "#2e2e32" or "#ebebed"
			d.bg_b = dk and "#28282c" or "#f2f2f4"
			d.fg, d.fg_a = dk and "#ffffff" or "#000006", dk and 1 or 0.8
			d.accent = gnome_accent()
		end
		d.shade_a = dk and 0.36 or 0.12
		local ok, js = pcall(json.encode, d)
		if not ok or js == last_deco then return end
		last_deco = js
		run("python3", { DECO, "apply" }, function(out, code)
			if code ~= 0 then log("lite: title bars:", out); last_deco = "" end
		end, { input = js })
	end

	-- KWin's minimize animation (Flamingo Plasma: kwin/effects/flamingo-windows)
	-- goes to the window's item on the taskbar or the dock: the scene says
	-- where the first item is and the step to the next (lm.geo, from
	-- parts/lite/dock.plm), passed on as it is, with each item's program
	-- (its id and .desktop id, which the effect matches to a window's class)
	local geo = nil
	local last_min = ""
	local function minimize_targets()
		if not (helper and plasma and geo) then return end
		local apps = {}
		for k = 1, math.min(#items, MAX) do
			local it = items[k]
			local i = info[it.app]
			local names = {}
			for _, n in ipairs({ tostring(it.app or ""), tostring(i and i.id or "") }) do
				n = n:gsub("%.desktop$", ""):lower()
				if n:match("^[%w%._%-]+$") then names[#names + 1] = n end
			end
			apps[#apps + 1] = table.concat(names, ",")
		end
		-- (the scene's places are on its monitor, the primary one: KWin's are
		-- on the whole desktop)
		local m = "mon." .. tostring(math.floor(tonumber(fact["lite.rmain"]) or 0)) .. "."
		local off = { x = tonumber(fact[m .. "x"]) or 0, y = tonumber(fact[m .. "y"]) or 0 }
		local nums = {}
		for _, n in ipairs({ "x", "y", "sx", "sy", "s", "on" }) do nums[#nums + 1] = tostring(math.floor((tonumber(geo[n]) or 0) + (off[n] or 0) + 0.5)) end
		local line = "minimize " .. table.concat(nums, ",") .. " " .. (#apps > 0 and table.concat(apps, ";") or "-")
		if line == last_min then return end
		last_min = line
		write(helper, line .. "\n")
	end
	on("lm.geo", function(g)
		if type(g) == "table" then geo = g; minimize_targets() end
	end)

	-- Night Light: on Flamingo Plasma it is KWin's, with the switching times
	-- and the temperature System Settings has for it. Quick Settings' toggle
	-- only turns it on and off (bus.night_set), and shows what KWin says
	-- (v.night below: changed here or in System Settings); Flamingo's own
	-- schedule (logic/qsmore.luau) and overlay (parts/nightlight.plm, which
	-- would warm only the shell) stay out of it
	local function night_is(on)
		fact["nl.ext"] = true
		fact["nl.act"] = false
		fact["nl.on"] = on
		if bus then
			bus.night_set = function(v) if helper then write(helper, "nightlight " .. (v and "on" or "off") .. "\n") end end
		end
	end

	local last_state = ""
	local function push()
		if not (helper and plasma) then return end
		local mode = tonumber(fact["lay.mode"]) or 0
		local dock = {}
		for k = 1, math.min(#items, MAX) do
			local it = items[k]
			local i = info[it.app]
			local foc = false
			for _, w in ipairs(it.wins) do if w.active then foc = true end end
			dock[k] = { name = item_name(it, i), icon = (i and i.icon) or "", pinned = it.pinned == true, running = #it.wins, focused = foc,
				badge = (bus and bus.badge_of) and bus.badge_of(it.key, i and i.name) or 0,
				-- its right-click menu (logic/apps.luau's rows: Dash.qml draws them, DockMenu says the one chosen)
				menu = (bus and bus.apps and bus.apps.menu) and bus.apps.menu(k - 1) or nil }
		end
		-- for the app switcher (kwin/tabbox/flamingo-switcher, KWin's Alt+Tab
		-- showing one window per program): each window's program name, and
		-- how many windows that program has (its arrow)
		local sw = {}
		for _, it in ipairs(items) do
			local i = info[it.app]
			for _, w in ipairs(it.wins) do
				sw[string.lower((w.id or ""):gsub("[{}]", ""))] = { name = item_name(it, i), n = #it.wins }
			end
		end
		local wall = text["wall.shown"] or ""
		if wall == "" then wall = text["wall.path"] or "" end
		local st = { layout = mode, bar = { h = mode == 1 and (tonumber(fact["lay.tbh"]) or 48) or 32, bottom = mode == 1 and (tonumber(fact["lay.tpos"]) or 0) ~= 1,
				-- (Advanced Layout Settings › Taskbar in Overview)
				keep = mode == 1 and fact["lay.otb"] == 1 },
			dock = dock, sw = sw,
			-- Settings › Appearance › More › Static Workspace: the overview's
			-- windows stay where they are, scaled into their card
			static = fact["ui.static"] == true,
			-- (and Desktop Cube: ScreenView face)
			cube = fact["ui.cube"] == 1,
			-- (Desktop Cube › Closed Cube: four sides, one a workspace, or
			-- one each past four; off, the extension's half ring with a gap)
			cubeClosed = fact["ui.cube_closed"] ~= 0,
			-- Settings › Appearance › More › Legacy Flyouts: GNOME 51's search
			-- results, else the redesigned one-panel ones (Search.qml)
			legacy = fact["ui.legacy"] == true,
			-- (Immersive Workspace › Ambient Glow: the overview's glow, ScreenView)
			glow = fact["imm.glow"] ~= false,
			-- what Super on its own does (the bridge opens KWin's overview
			-- itself unless the start menu is Super's: tools/lite-windows.py)
			super_menu = (tonumber(fact["sm.super"]) or 0) == 0,
			super_search = (tonumber(fact["sm.super"]) or 0) == 2,
			super_key = fact["ov.super_key"] ~= false,
			super_double = fact["sup.dbl_on"] ~= false,
			dock_icon = tonumber(fact["lay.di"]) or 48, show_apps = fact["lay.sab"] ~= false,
			dock_line = tonumber(fact["lay.ind"]) == 2, dock_op = tonumber(fact["lay.op"]) or 1,
			wall = wall, wall_fit = tonumber(fact["wall.fit"]) or 0, pal = palette(), font = "Adwaita Sans",
			-- Window Effect › Blurred Overview Background: the wallpaper
			-- blurred (tools/lens-wall.py's lock-blur.png) behind the workspaces
			ovblur = fact["ui.ovblur"] == true and fact["lk.bok"] == true,
			bpic = (text["lk.bpic"] or "") }
		local ok, js = pcall(json.encode, st)
		if not ok or js == last_state then return end
		last_state = js
		write(helper, "state " .. js .. "\n")
	end
	-- the app grid's apps and folders, as logic/apps.luau has them
	local last_apps = ""
	local function push_apps()
		if not (helper and plasma and bus and bus.apps) then return end
		local ok, js = pcall(json.encode, bus.apps.grid())
		if not ok or js == last_apps then return end
		last_apps = js
		write(helper, "apps " .. js .. "\n")
	end
	if bus then
		-- (once a burst of changes is over: the icons are found a moment after the list)
		local waiting = false
		bus.apps_changed = function()
			if waiting then return end
			waiting = true
			after(300, function() waiting = false; push_apps() end)
		end
	end
	-- ---- kwinrc's keys of Flamingo's script and effects
	local sent = {}
	local function conf(group, key, value)
		local k = group .. "/" .. key
		if sent[k] == value then return end
		sent[k] = value
		write(helper, "conf " .. group .. " " .. key .. " " .. value .. "\n")
	end
	local function sync()
		if not (helper and plasma) then return end
		local mode = tonumber(fact["lay.mode"]) or 0
		-- (the windows effect first: the script lays the windows out as soon
		-- as it is told)
		conf("Plugins", "maximizeEnabled", "false")     -- (flamingo-windows does it)
		-- Multitasking › Tiling › Per Workspace: each workspace's own
		local perws, codes, any = fact["tl.perws"] == true, {}, fact["tl.on"] == true
		for k = 1, 9 do
			local c = math.floor(tonumber(fact["tl.w" .. k]) or -1)
			codes[k] = c < 0 and "x" or tostring(c)       -- (x: never set; kwriteconfig takes "-1…" for an option)
			if perws and c >= 0 and c % 2 == 1 then any = true end
		end
		-- (and kwin/effects/flamingo-windows animates its moves while it is on)
		conf("Effect-flamingo-windows", "Tiling", tostring(any))
		conf("Script-flamingo-wm", "Tiling", tostring(fact["tl.on"] == true))
		conf("Script-flamingo-wm", "PerWorkspace", tostring(perws))
		conf("Script-flamingo-wm", "Layouts", table.concat(codes, "_"))
		-- Settings › Multitasking › Focus: KWin's own focus follows mouse
		-- (80 ms, as parts/wm/focusmouse.plm), always or only while tiling.
		-- On Click leaves KWin's as it is unless it was this that changed it
		local ffm = math.floor(tonumber(fact["wm.ffm"]) or 0)
		local hover = ffm == 1 or (ffm == 2 and fact["tl.on"] == true)
		if hover or ffm == 2 or sent["Windows/FocusPolicy"] then
			conf("Windows", "FocusPolicy", hover and "FocusFollowsMouse" or "ClickToFocus")
			conf("Windows", "DelayFocusInterval", "80")
		end
		conf("Script-flamingo-wm", "TilingMode", tostring(math.floor(tonumber(fact["tl.mode"]) or 0)))
		conf("Script-flamingo-wm", "Gap", tostring(math.floor(tonumber(fact["tl.gap"]) or 8)))
		conf("Script-flamingo-wm", "Dynamic", tostring(fact["ws.dynamic"] ~= false))
		-- (Settings › Multitasking › Fixed Number of Workspaces: GNOME's num-workspaces)
		conf("Script-flamingo-wm", "Count", tostring(math.max(1, math.min(20, math.floor(tonumber(fact["ws.count"]) or 4)))))
		conf("Effect-flamingo-overview", "HotCorner", tostring(fact["hc.on"] ~= false))
		-- Hot Edge (Flamingo's own): the bottom edge (KWin's screen edge: a
		-- push, so the taskbar there keeps its presses)
		conf("Effect-flamingo-overview", "HotEdge", tostring(fact["he.on"] == true))
		-- (with no glow where the pointer meets an edge: KWin's Screen Edge
		-- effect, which GNOME has nothing like; the owner's, 2026-12-13)
		conf("Plugins", "screenedgeEnabled", "false")
		-- (nor the pointer growing when it is shaken: KWin's Shake Cursor,
		-- which GNOME 51 has not got either; the owner's, 2026-12-13)
		conf("Plugins", "shakecursorEnabled", "false")
		-- Settings › Appearance › More › Jelly Mode: KWin's own Wobbly Windows
		-- (a port of Compiz's, as the Compiz windows effect extension is):
		-- moving only, as that one does by default. Left alone until the
		-- switch is used once: it is in System Settings too.
		local jelly = tonumber(fact["ui.jelly"]) or -1
		if jelly >= 0 then
			if jelly == 1 then
				conf("Effect-wobblywindows", "WobblynessLevel", tostring(math.max(0, math.min(4, math.floor(tonumber(fact["ui.jelly_lv"]) or 2)))))
				conf("Effect-wobblywindows", "ResizeWobble", tostring(fact["ui.jelly_rs"] == 1))
				conf("Effect-wobblywindows", "Flamingo", "true")     -- (the uninstaller's mark: installer/lite.go)
			end
			conf("Plugins", "wobblywindowsEnabled", tostring(jelly == 1))
		end
		-- where a minimized window goes: the taskbar or dock's edge, or GNOME's corner
		conf("Effect-flamingo-windows", "Target", mode == 3 and "left" or (mode == 0 and "corner" or "bottom"))
		-- Settings › Multitasking › App Switching: KWin's Alt+Tab (Flamingo's
		-- switcher, kwin/tabbox) shows the current workspace's programs only
		-- (TabBox DesktopMode 1) or all of them (0)
		conf("TabBox", "DesktopMode", fact["ui.sw_here"] == true and "1" or "0")
		-- Settings › Multitasking › More › Immersive Workspace (kwin/scripts/flamingo-wm)
		conf("Script-flamingo-wm", "Immersive", tostring(fact["imm.on"] == true))
		-- Settings › Multitasking › Tiling › Focused Window Border (mainline's
		-- parts/wm/windows.plm: the focused tiled window outlined in the
		-- accent): Flamingo Glass draws it inside the active window's edge
		-- (kwin/native/flamingo-glass updateOutline), its size
		-- tile_border_width, only while tiling is on; none otherwise
		local bw = (fact["tl.on"] == true and fact["tl.bon"] == true) and math.max(1, math.min(8, math.floor(tonumber(fact["tl.bw"]) or 2))) or 0
		-- Settings › … › Windows › Square Corners: the programs whose
		-- windows the effect leaves square, by the names they go by
		-- (kwin/native/flamingo-glass wantsCorners)
		local sqk = text["ui.sqk"] or ""
		conf("Effect-flamingo_glass", "SquareWindows", (sqk == "" and "-" or sqk))
		conf("Effect-flamingo_glass", "OutlineColor", palette().accent)
		conf("Effect-flamingo_glass", "OutlineWidth", tostring(bw))
		-- Settings › Multitasking › Window Resize (GNOME's Active Screen
		-- Edges): a window dragged to the top maximizes, to a side takes its half
		local edges = tostring(fact["wm.edge_tile"] ~= false)
		conf("Windows", "ElectricBorderMaximize", edges)
		conf("Windows", "ElectricBorderTiling", edges)
		-- Settings › Appearance › Effect: Flamingo Glass (kwin/native/
		-- flamingo-glass, the installer's, in KWin's blur's place:
		-- installer/kwinfx.go) blurs every see-through window behind it,
		-- title bars too, with Blur and Liquid Glass, with the dialog's
		-- settings: Blur Strength (1 to 6) on KWin's 15 steps, Glass Tint in
		-- the style's window colour, Glass Curvature
		-- (Blur Windows off: no window takes it, the shell keeps its own)
		local fx = fact["ui.bwin"] == false and 0 or math.floor(tonumber(fact["ui.fx"]) or 0)
		conf("Effect-flamingo_glass", "Mode", tostring(fx))
		local b = tonumber(fact["ui.fx_blur"]) or 2.5
		conf("Effect-flamingo_glass", "Strength", tostring(math.max(1, math.min(15, math.floor(1 + (b - 1) / 5 * 14 + 0.5)))))
		local function r2(v) return string.format("%.2f", v) end
		conf("Effect-flamingo_glass", "Tint", r2(math.max(0, math.min(1, tonumber(fact["ui.fx_tint"]) or 0.18))))
		conf("Effect-flamingo_glass", "Curvature", r2(math.max(0, math.min(2, tonumber(fact["ui.fx_curve"]) or 1.6))))
		local p = palette()
		local tintc = p.bg or (p.menu_fg == "#222226" and "#fafafb" or "#222226")
		conf("Effect-flamingo_glass", "TintColor", tintc)
		-- (and the overview keeps it on the windows' pictures, whose windows
		-- it hides: kwin/effects/flamingo-overview WindowPreview glass)
		-- Blur Windows Behind off: the wallpaper alone behind the glass
		-- (tools/lens-wall.py's lens.png, which the effect reads itself;
		-- Wallpaper only tells it a new one was made), laid as the wallpaper is
		conf("Effect-flamingo_glass", "Behind", tostring(fact["ui.fx_behind"] == true))
		-- (Span, 3: Fill there; the glass and the overview's cards draw one monitor's wallpaper)
		local wf = math.floor(tonumber(fact["wall.fit"]) or 0)
		conf("Effect-flamingo_glass", "WallFit", tostring(wf == 3 and 0 or wf))
		conf("Effect-flamingo_glass", "Wallpaper", ((text["lk.bpic"] or ""):match("%?(%d+)$")) or "0")
		conf("Effect-flamingo-overview", "Glass", tostring(fx))
		conf("Effect-flamingo-overview", "GlassTint", tintc)
		conf("Effect-flamingo-overview", "GlassTintAmount", r2(math.max(0, math.min(1, tonumber(fact["ui.fx_tint"]) or 0.18))))
	end
	-- Settings › Multitasking › Separate Workspaces per Monitor: KWin's own
	-- option (its System Settings has it too), so KWin is asked what it is
	-- (per_is: told with the workspaces) and told only when Flamingo
	-- Settings changes it, as Night Light; settings.conf follows KWin, for
	-- Settings and Flamingo Desktop
	local per_known
	per_is = function(on)
		if type(on) ~= "boolean" or on == per_known then return end
		per_known = on
		if bus then bus.per_kwin = true end
		fact["ws.per"] = on
		run("python3", { CONF, "set", "workspaces_per_monitor", on and "1" or "0" }, function(out, code)
			if code ~= 0 then log("lite: settings.conf:", out) end
		end)
	end
	on("fact:ws.per", function()
		local on = fact["ws.per"] == true
		if not (helper and plasma) or on == per_known then return end
		sent["Windows/PerOutputVirtualDesktops"] = nil
		conf("Windows", "PerOutputVirtualDesktops", tostring(on))
	end)
	-- (Settings says it as mainline's switcher hears it: parts/lite/compat.plm sw.here)
	on("text:sw.here", function(v)
		fact["ui.sw_here"] = v == "1"
		sync()
	end)

	local function key_of(app)
		local i = info[app]
		return (i and i.id ~= "" and i.id) or app
	end
	local show, resolve
	local late, again = {}, {}
	-- An item whose program closed stays where it was for a moment, empty
	-- (dk.lv: the scene shrinks it away, parts/lite/windows.plm); then it
	-- goes, and the scene is told where (dk.gat, dk.shift) so those after
	-- it glide over instead of jumping. shown: the items as last shown;
	-- gone[key]: true while one is leaving, false once its moment is over
	local LEAVE_MS = 320
	local shown, gone = nil, {}
	resolve = function()
		local list = {}
		for _, w in ipairs(wins) do
			if w.app ~= "" and (again[w.app] or not info[w.app]) and not asked[w.app] then asked[w.app] = true; again[w.app] = nil; list[#list + 1] = w.app end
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
				for _, r in ipairs(v) do
					info[r.app] = { id = r.id or "", name = r.name or r.app, icon = r.icon or "" }
					-- (no .desktop file and no icon: one that gives its window
					-- an icon a moment after opening it is asked again, twice)
					if r.icon == "" and r.id == "" and (late[r.app] or 0) < 2 then
						late[r.app] = (late[r.app] or 0) + 1
						after(2500, function() again[r.app] = true; asked[r.app] = nil; resolve() end)
					end
				end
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
		if shown then
			local here = {}
			for _, it in ipairs(items) do here[it.key] = true end
			local gat = nil
			for i, p in ipairs(shown) do
				if here[p.key] then
					gone[p.key] = nil
				else
					if gone[p.key] == nil then
						gone[p.key] = true
						local key = p.key
						after(LEAVE_MS, function() if gone[key] then gone[key] = false; show() end end)
					end
					if gone[p.key] then
						table.insert(items, math.min(i, #items + 1), { key = p.key, app = p.app, title = p.title, pinned = false, wins = {}, leaving = true })
						here[p.key] = true
					else
						gone[p.key] = nil
						gat = math.min(gat or (i - 1), i - 1)
					end
				end
			end
			if gat then fact["dk.gat"] = gat; emit("dk.shift") end
		end
		shown = {}
		for i, it in ipairs(items) do shown[i] = { key = it.key, app = it.app, title = (it.wins[1] and it.wins[1].title) or it.title } end
		fact["win.focus"] = focus
		fact["win.docks.0"] = math.min(#items, MAX)
		local np = 0
		for _, it in ipairs(items) do if it.pinned then np = np + 1 end end
		fact["dk.np"] = math.min(np, MAX)
		if minimize_targets then minimize_targets() end
		for k = 0, MAX - 1 do
			local it = items[k + 1]
			local i = it and info[it.app]
			local foc = false
			if it then for _, w in ipairs(it.wins) do if w.active then foc = true end end end
			fact["win.dock.0." .. k .. ".windows"] = it and #it.wins or 0
			fact["win.dock.0." .. k .. ".focused"] = foc
			fact["win.dock.0." .. k .. ".pinned"] = it and it.pinned or false
			fact["dk.lv." .. k] = it ~= nil and it.leaving == true
			text["dk.ic." .. k] = i and i.icon or ""
			text["dk.nm." .. k] = item_name(it, i)
			text["dk.id." .. k] = it and it.key or ""
		end
		if bus then bus.changed("dk.items") end
		resolve()
		push()
	end
	if bus then bus.badges_drawn = push end     -- (the overview's dash has them too)
	-- Settings › Appearance › Tint Icons made its icons again (an accent or
	-- a theme changed) or the icon theme changed: every program's icon found
	-- again (the paths may be the same files, made anew: emptied, then set)
	on("icons.reload", function()
		local list = {}
		for a in pairs(info) do list[#list + 1] = a end
		if #list == 0 then return end
		local args = { TOOL, "resolve" }
		for _, a in ipairs(list) do args[#args + 1] = a end
		run("python3", args, function(out, code)
			local ok, v = pcall(json.decode, out or "")
			if code == 0 and ok and type(v) == "table" then
				for _, r in ipairs(v) do info[r.app] = { id = r.id or "", name = r.name or r.app, icon = r.icon or "" } end
			end
			for k = 0, MAX - 1 do text["dk.ic." .. k] = "" end
			after(150, show)
		end)
	end)
	local share_list
	local function took(list)
		wins = {}
		local cover, bar = false, false
		for _, w in ipairs(list or {}) do
			if w.cover == true then cover = true end
			-- (it touches the taskbar: KWin works it out against the band
			-- it was told, below; the taskbar's Intellihide)
			if w.bar == true then bar = true end
			wins[#wins + 1] = { id = tostring(w.id), app = tostring(w.app or w.class or ""), title = w.title or "",
				active = w.active == true, minimized = w.minimized == true, pid = tonumber(w.pid) or 0, imm = w.imm == true }
		end
		-- the Immersive Workspace's game (the window kwin/scripts/flamingo-wm
		-- put there) and whether it has the focus: Mute When Unfocused,
		-- logic/gamemode.luau
		if bus and bus.game_focus then
			local game, has = 0, false
			for _, w in ipairs(wins) do
				if w.imm and w.pid > 0 then game = w.pid; has = w.active end
			end
			bus.game_focus(game, has)
		end
		-- (a video wallpaper pauses behind it: lite.plm)
		if fact["lite.wcov"] ~= cover then fact["lite.wcov"] = cover end
		if fact["lite.tbcov"] ~= bar then fact["lite.tbcov"] = bar end
		show()
		if share_list then share_list() end
	end

	-- The search in KWin's overview (Flamingo Plasma: Search.qml): the same
	-- as the shell's own (logic/apps.luau's apps, logic/searchprov.luau's
	-- providers), its results told back (`results` to the helper, which the
	-- effect reads: SearchResults) as they come
	local search_q, search_apps, search = "", {}, nil
	local last_results = ""
	local function results()
		if not helper then return end
		local secs, done = {}, true
		if bus and bus.sp then secs, done = bus.sp.sections() end
		local r = { q = search_q, apps = search_apps, secs = secs, done = done }
		local ok, js = pcall(json.encode, r)
		if ok and js ~= last_results then
			last_results = js
			write(helper, "results " .. js .. "\n")
		end
	end
	search = function(q)
		search_q = q or ""
		search_apps = (bus and bus.apps and bus.apps.search) and bus.apps.search(search_q) or {}
		if bus and bus.sp then bus.sp.query(search_q) end
		results()
	end
	if bus then bus.sp_changed = results end

	-- The screen-share prompt (parts/modals/screenshare.plm, GNOME's): on
	-- Flamingo Plasma the portal's backend asks for it (tools/share-portal.py
	-- through the bridge, v.share below). The windows go into the names
	-- pleamar-wm gives its own (parts/lite/shotwins.plm); the answer is what
	-- KDE's portal knows them by: a window's app id and title, a monitor's
	-- place on the desktop.
	local share_wins = {}
	local share_gen = 0
	local function mon_id(k)
		return string.format("%dx%d", tonumber(fact["mon." .. k .. ".x"]) or 0, tonumber(fact["mon." .. k .. ".y"]) or 0)
	end
	local function share_close()
		fact["win.picking"] = 0
		for i = 0, 15 do fact["win." .. i .. ".open"] = false end
	end
	local function share_ask(q)
		if type(q) ~= "table" then share_close() return end
		if fact["shot.on"] == true then return end      -- (the screenshot tool has the windows' names: KDE's prompt)
		share_wins = {}
		for _, w in ipairs(wins) do
			if #share_wins < 16 and w.app ~= "" then share_wins[#share_wins + 1] = w end
		end
		for i = 0, 15 do
			local w = share_wins[i + 1]
			local p = "win." .. i .. "."
			fact[p .. "open"] = w ~= nil
			text[p .. "title"] = w and (w.title ~= "" and w.title or (info[w.app] and info[w.app].name) or w.app) or ""
			text["wm.ic." .. i] = w and info[w.app] and info[w.app].icon or ""
		end
		text["ss.heading"] = (type(q.name) == "string" and q.name ~= "") and (tr("{app} wants to share your screen. Choose what you'd like to share."):gsub("{app}", function() return q.name end)) or tr("An app wants to share your screen. Choose what you'd like to share.")
		fact["ss.canrem"] = q.persist == true
		-- (All Displays: KDE's portal's whole workspace; Plasma only)
		fact["ss.canall"] = plasma == true
		fact["ss.rem"] = true
		-- (the displays' pictures: taken first, so the dialog is not in
		-- them; shown without them if that takes longer than 700 ms)
		share_gen = share_gen + 1
		local mine, shown = share_gen, false
		local function show()
			if shown or mine ~= share_gen then return end
			shown = true
			fact["menu.open"] = "none"
			fact["win.picking"] = math.max(1, math.min(3, math.floor(tonumber(q.types) or 1)))
			write(helper, "share up\n")
		end
		fact["ss.thumbs"] = false
		run("python3", { HOME .. "/.config/pleamar/wm/tools/screenshot.py", "thumbs" }, function(out, code)
			local ok, v = pcall(json.decode, (out or ""):match("thumbs ([^\n]*)") or "")
			if mine == share_gen and code == 0 and ok and type(v) == "table" and #v > 0 then
				for s = 0, 3 do text["ss.thumb." .. s] = v[s + 1] and (v[s + 1] .. "?" .. mine) or "" end
				fact["ss.thumbs"] = true
			elseif code ~= 0 then
				log("screen share: the displays' pictures:", tostring(out))
			end
			show()
		end)
		after(700, show)
	end
	on("ss.answer", function(k)
		k = tonumber(k) or -1
		if (tonumber(fact["win.picking"]) or 0) == 0 then return end
		local a = { none = true }
		local remember = fact["ss.canrem"] ~= true or fact["ss.rem"] == true
		if k >= 100 then a = { output = mon_id(k - 100), remember = remember }
		elseif k == 99 then a = { output = "Workspace", remember = remember }
		elseif k >= 0 and share_wins[k + 1] then a = { window = { share_wins[k + 1].app, share_wins[k + 1].title }, pid = tonumber(share_wins[k + 1].pid) or 0, remember = remember } end
		share_close()
		if helper then write(helper, "share " .. json.encode(a) .. "\n") end
	end)
	-- (what there is to share, for a choice kept from before)
	local last_share = ""
	share_list = function()
		if not (helper and plasma) then return end
		local outs, l = {}, {}
		for k = 0, math.min(tonumber(fact["mon.n"]) or 0, 4) - 1 do outs[#outs + 1] = mon_id(k) end
		for _, w in ipairs(wins) do l[#l + 1] = { w.app, w.title, tonumber(w.pid) or 0 } end
		if #outs == 0 then return end
		-- (an empty table is JSON's {} here: the first one always is a list)
		local js = '{"outputs":' .. json.encode(outs) .. ',"windows":' .. (#l > 0 and json.encode(l) or "[]") .. "}"
		if js == last_share then return end
		last_share = js
		write(helper, "sharelist " .. js .. "\n")
	end

	-- what a press asks for
	local function act(what, id)
		if helper then write(helper, what .. " " .. id .. "\n")
		elseif service then pcall(sys.call, "window." .. what, tonumber(id) or id) end
	end
	-- a window put away by a press on its icon; the Immersive Workspace's
	-- game is never minimized: the press goes to its workspace instead
	local function away(w)
		act(w.imm and "activate" or "minimize", w.id)
	end
	local function launch(it)
		run("python3", { TOOL, "launch", it.key }, function(out, code)
			if code ~= 0 then log("lite: could not start", it.key, out) end
		end, { errors = true })
	end
	local function go(k)
		local it = items[(tonumber(k) or -1) + 1]
		if not it then return end
		if #it.wins == 0 then launch(it) return end
		-- (a press on a running item's icon toggles it, tk.mini: here it has
		-- no focus, so its windows come back, the first one on top)
		for j = #it.wins, 1, -1 do
			local w = it.wins[j]
			if w.minimized or j == 1 then act("activate", w.id) end
		end
	end
	on("tk.go", go)
	on("tk.mini", function(k)
		local it = items[(tonumber(k) or -1) + 1]
		if not it then return end
		for _, w in ipairs(it.wins) do if not w.minimized then away(w) end end
	end)
	on("tk.new", function(k)
		local it = items[(tonumber(k) or -1) + 1]
		if it then launch(it) end
	end)
	on("tk.minf", function()
		for _, w in ipairs(wins) do if w.active then away(w) end end
	end)

	-- An item's menu (logic/apps.luau builds it, for the dock and the taskbar
	-- here, parts/overview/appmenu.plm, and for KWin's dash): its windows,
	-- and what its rows ask that is the desktop's compositor's to do. Pin to
	-- Dash and Unpin change pleamar-wm's dock line (session.conf: the list
	-- Flamingo Desktop pins in, so every edition has the same one; the
	-- programs' app ids, tools/session-conf.py).
	local SCONF = HOME .. "/.config/pleamar/wm/tools/session-conf.py"
	local function save_pins()
		local args = { SCONF, "set-dock" }
		for _, p in ipairs(pins) do args[#args + 1] = p end
		run("python3", args, function(out, code)
			if code ~= 0 then log("lite: the dock line not saved:", out) end
		end)
		-- (settings.conf dock_pins, before 2026-12-07: emptied once moved)
		run("python3", { CONF, "set", "dock_pins", "" }, function() end)
	end
	if bus then
		bus.item_windows = function(k)
			local it = items[(tonumber(k) or -1) + 1]
			local list = {}
			if it then for _, w in ipairs(it.wins) do list[#list + 1] = { id = w.id, title = w.title or "" } end end
			return list
		end
		bus.item_act = function(k, what, arg)
			local it = items[(tonumber(k) or -1) + 1]
			if not it then return end
			if what == "window" and arg then act("activate", tostring(arg))
			elseif what == "new" then launch(it)
			elseif what == "quit" then for _, w in ipairs(it.wins) do act("close", w.id) end
			elseif what == "pin" then
				-- (its app id, as pleamar-wm names it; a pinned one's own name)
				local id = it.app or it.key
				for _, p in ipairs(pins) do if key_of(p) == id then return end end
				pins[#pins + 1] = id
				save_pins()
				show()
			elseif what == "unpin" then
				local keep = {}
				for _, p in ipairs(pins) do if key_of(p) ~= it.key then keep[#keep + 1] = p end end
				pins = keep
				save_pins()
				show()
			end
		end
	end

	-- a pin dragged to another place (parts/taskbar/pindrag.plm; on KWin's
	-- dash, Dash.qml): item k, its new place among the pinned
	local function move_pin(k, to)
		local list = {}
		for _, it in ipairs(items) do if it.pinned then list[#list + 1] = it.app end end
		local app = items[k + 1] and items[k + 1].pinned and items[k + 1].app
		if not app or k == to or to < 0 or to >= #list then return end
		table.remove(list, k + 1)
		table.insert(list, to + 1, app)
		pins = list
		save_pins()
		show()
	end
	on("dk.move", function(code)
		code = math.floor(tonumber(code) or -1)
		-- (once it has slid into its place)
		after(160, function()
			if code >= 0 then move_pin(code // 100, code % 100) end
			fact["dk.drm"] = false
			fact["dk.dr"] = -1
		end)
	end)

	-- the pinned programs
	run("python3", { CONF, "get-all" }, function(out, code)
		if code ~= 0 then return end
		-- Settings › Multitasking › App Switching: KWin's Alt+Tab shows the
		-- current workspace's programs only (TabBox DesktopMode 1) or all (0)
		fact["ui.sw_here"] = (out or ""):match("app_switch_current_workspace=([^\n]*)") == "1"
		fact["imm.on"] = (out or ""):match("immersive_workspace=1") ~= nil
		sync()
		local old = (out or ""):match("dock_pins=([^\n]*)") or ""
		-- (an app the installer has just pinned: the line read again)
		on("dk.reload", function()
			run("python3", { SCONF, "dock" }, function(dock, dcode)
				if dcode ~= 0 then return end
				pins = {}
				for p in (dock or ""):gmatch("%S+") do pins[#pins + 1] = p end
				show()
			end)
		end)
		run("python3", { SCONF, "dock" }, function(dock, dcode)
			pins = {}
			if dcode == 0 then
				for p in (dock or ""):gmatch("%S+") do pins[#pins + 1] = p end
			else
				-- no dock line yet: settings.conf's list, moved there
				for p in old:gmatch("[^,%s]+") do pins[#pins + 1] = p end
				if #pins > 0 then save_pins() end
			end
			show()
		end)
	end)

	-- KWin's, or pleamar's own service
	local function own_service()
		local ok, has = pcall(sys.watch, "window", function(w) took(w and w.list) end)
		service = ok and has ~= false
		if not service then log("lite: this desktop does not list its windows (no KWin, no wlr-foreign-toplevel): the taskbar and dock show the pinned programs only") end
	end
	-- The overview at login (logic/prefs.luau asks): on Plasma KWin's, its
	-- window picker (GNOME's startup shows the workspaces; ov.open is Show
	-- Apps here, parts/lite/apps.plm); elsewhere Lite's own, the app grid.
	-- Until the helper has said which it is, the ask waits.
	local backend_known, login_wanted = false, false
	local function login_overview()
		if not backend_known then login_wanted = true
		elseif plasma and helper then write(helper, "overview\n")
		else fact["ov.open"] = true end
	end
	local function backend()
		backend_known = true
		if login_wanted then
			login_wanted = false
			-- (after the state is pushed: the overview asks for it as it opens)
			after(600, login_overview)
		end
	end
	if bus then bus.login_overview = login_overview end
	-- the monitors' places, in the copies' order (tools/monitors.py's names,
	-- logic/litemain.luau: KWin's own list can be in another)
	local mons_said = ""
	local function place_mons()
		local mons, by = {}, {}
		for item in mons_said:gmatch("[^,]+:[^:]+:%d+x%d+@%-?%d+;%-?%d+") do
			local name, w, h, x, y = item:match("^([^:]+):.*:(%d+)x(%d+)@(%-?%d+);(%-?%d+)$")
			if w then
				mons[#mons + 1] = { x = tonumber(x), y = tonumber(y), w = tonumber(w), h = tonumber(h) }
				by[name] = mons[#mons]
			end
		end
		local names = bus and bus.mon_names
		if names and #names == #mons then
			local sorted = {}
			for i, n in ipairs(names) do sorted[i] = by[n] end
			if #sorted == #mons then mons = sorted end
		end
		for s = 0, 3 do
			local m = mons[s + 1] or { x = 0, y = 0, w = 0, h = 0 }
			fact["mon." .. s .. ".x"] = m.x
			fact["mon." .. s .. ".y"] = m.y
			fact["mon." .. s .. ".w"] = m.w
			fact["mon." .. s .. ".h"] = m.h
		end
		fact["mon.n"] = math.min(#mons, 4)
		minimize_targets()
		share_list()
	end
	if bus then bus.place_mons = place_mons end
	local ok, id = pcall(spawn, "python3", { TOOL, "watch" }, function(line)
		local okj, v = pcall(json.decode, line or "")
		if not okj or type(v) ~= "table" then return end
		if v.backend == "none" then helper = nil; own_service(); backend()
		elseif v.backend == "kwin" then
			plasma = v.overview == true
			fact["lite.plasma"] = plasma
			after(300, function() push(); push_apps(); sync() end)
			-- (where the taskbar's items are: the scene says, lm.geo)
			if plasma then after(1200, function() emit("lm.ask") end) end
			-- (the screen-share portal, started for another session's desktop
			-- (pleamar-wm's), restarted for this one: tools/share-portal.py mend)
			run("python3", { HOME .. "/.config/pleamar/wm/tools/share-portal.py", "mend" }, function(out)
				if out and out ~= "" then log("lite:", out) end
			end)
			backend()
		elseif v.windows then took(v.windows)
		elseif v.desks then
			-- the workspaces: the bar's pill, and the switcher popup when the
			-- one shown changes (parts/osd/wsswitch.plm)
			local n, cur = tonumber(v.desks.n) or 1, tonumber(v.desks.cur) or 0
			per_is(v.desks.per)
			local was = tonumber(fact["lite.ws_cur"]) or 0
			fact["lite.ws_n"] = math.max(n, 1)
			fact["lite.ws_cur"] = cur
			fact["win.shown.0"] = cur + 1
			fact["wso.imm"] = tonumber(v.desks.immn) or 0
			-- (another monitor than the bar's switched its own: the popup is
			-- there, its number the place in tools/monitors.py's order; the
			-- bar's is -1)
			local at, where = nil, -1
			local mons = type(v.desks.mons) == "table" and v.desks.mons or {}
			for i, name in ipairs(bus and bus.mon_names or {}) do
				local d = mons[name]
				if type(d) == "table" and mon_desk[name] and d[2] ~= mon_desk[name]
					and i - 1 ~= (tonumber(fact["lite.rmain"]) or 0) and i <= 4 then
					at, where = (tonumber(d[1]) or 0) + 1, i - 1
				end
			end
			mon_desk = {}
			for name, d in pairs(mons) do
				if type(d) == "table" then mon_desk[name] = d[2] end
			end
			if cur ~= was then at, where = cur + 1, -1 end
			if at and ws_known then
				-- (an open menu —the start menu, the calendar, Quick Settings,
				-- the tray's, the keyboard's— closes: with one open KWin would
				-- not let the overview effect slide the workspaces,
				-- kwin/effects/flamingo-overview Core slideRetry)
				local mo = fact["menu.open"]
				if mo ~= nil and mo ~= "none" then fact["menu.open"] = "none" end
				fact["wso.at"] = at
				fact["wso.mon"] = where
				fact["wso.k"] = (tonumber(fact["wso.k"]) or 0) + 1
			end
			ws_known = true
			-- (the Immersive Workspace shown: GameMode follows it, logic/gamemode.luau)
			local imm = v.desks.imm == true
			if imm ~= imm_here then
				imm_here = imm
				if bus and bus.gm_auto then bus.gm_auto(imm and 1 or 0) end
			end
			-- (from now on a change slides the wallpaper: parts/lite/compat.plm)
			if fact["lite.ws_seen"] ~= true then fact["lite.ws_seen"] = true end
		elseif v.share ~= nil then share_ask(v.share)
		elseif v.super and v.double then emit("lite_super2")
		elseif v.super then emit("lite_super")
		elseif v.search then emit("search_open")
		-- pressed in KWin's overview (Flamingo Plasma)
		elseif v.dock ~= nil then go(tonumber(v.dock))
		elseif v.kov ~= nil then
			-- KWin's overview opening or closing (Core.qml): lite.plm
			-- (away: on another monitor than the bar's, which stays as it is)
			fact["lite.kaway"] = v.away == true
			fact["lite.kov"] = v.kov == true
			-- (its search ends with it)
			if v.kov ~= true and search_q ~= "" then search("") end
		elseif v.rescale ~= nil then
			-- a monitor's scale or size changed (System Settings › Display):
			-- the shell starts again, as tools/plasma-reload.sh does it (a
			-- service of its own; flamingo-lite.sh start stops this one), its
			-- surfaces then made at the new scale
			log("lite: the monitors changed (" .. tostring(v.rescale) .. "): the shell starts again")
			after(800, function()
				run("sh", { "-c", 'systemd-run --user --collect --quiet -p ExitType=cgroup --unit "flamingo-shell-rescale-$(date +%s)" sh "$HOME/.config/pleamar/wm/tools/flamingo-lite.sh" start' },
					function(out, code) if code ~= 0 then log("lite: could not start the shell again:", out) end end, { errors = true })
			end)
		elseif type(v.mons) == "string" then
			-- the monitors' places (KWin's, "name:scale:WxH@X,Y,…": parts/layout.plm mon.*)
			mons_said = v.mons
			place_mons()
		elseif v.night ~= nil then
			night_is(v.night == true)
		elseif v.kslide ~= nil then
			-- the workspaces slide in KWin's effect (Core.qml): lite.plm
			fact["lite.kslide"] = v.kslide == true
		elseif v.query ~= nil then
			-- typed in KWin's overview's search entry (Search.qml)
			search(tostring(v.query))
		elseif type(v.sact) == "table" then
			-- a result chosen there: an app (its place), a provider's result, or a provider's own search
			local k, i = tostring(v.sact.k), tonumber(v.sact.i)
			if k == "app" and bus.apps.launch_found then bus.apps.launch_found(i)
			elseif k == "res" and bus.sp then bus.sp.act(i)
			elseif k == "more" and bus.sp then bus.sp.launch(i) end
		elseif type(v.dockmove) == "table" then
			-- a pin dragged there (Dash.qml)
			move_pin(math.floor(tonumber(v.dockmove.k) or -1), math.floor(tonumber(v.dockmove.to) or -1))
		elseif type(v.dockmenu) == "table" then
			-- a row of an item's menu there (Dash.qml)
			if bus and bus.apps and bus.apps.menu_pick then bus.apps.menu_pick(tonumber(v.dockmenu.k), tonumber(v.dockmenu.j)) end
		elseif v.launch ~= nil then
			-- an app of the grid there ("K"), or one of folder K's ("K/J")
			local k, j = tostring(v.launch):match("^(%d+)/?(%d*)$")
			if k and bus and bus.apps then bus.apps.launch(tonumber(k), j ~= "" and tonumber(j) or nil) end
		elseif type(v.edit) == "table" then
			-- a folder edited there (AppGrid.qml): the grid's own edits
			-- (logic/apps.luau); a folder made to be named is opened there
			if bus and bus.apps and bus.apps.edit then
				local k = bus.apps.edit(v.edit)
				if k and helper then write(helper, "open " .. tostring(k) .. "\n") end
			end
		elseif v.type ~= nil then
			-- typed there: the search panel, with what was typed (said from
			-- outside, so the search hears it as it hears a key)
			emit("search_open")
			local t = tostring(v.type)
			if t:match("^[%w]+$") then
				after(80, function() run("sh", { "-c", 'pleamar --say wm "text ov.query $1"', "sh", t }, function() end) end)
			end
		elseif v.phover ~= nil then
			-- the pointer on KWin's window previews (kwin/previews/main.qml),
			-- or a click on one there: they go
			if v.phover == "done" then fact["hp.over"] = false; fact["hp.k"] = -1
			else fact["hp.over"] = v.phover == "1" end
		elseif v.barclick ~= nil then
			-- a press on the bar's picture there (x/width): the scene finds
			-- what is under it (lite.plm lite.bc), as its overview drew it
			local x, w = tostring(v.barclick):match("^(%d+)/(%d+)$")
			-- (what the logic emits brings no number to the scene's rules: the
			-- place is a fact, in ten thousandths of the width, then the event)
			fact["lbc.f"] = math.floor((tonumber(x) or 0) / math.max(tonumber(w) or 1, 1) * 10000 + 0.5)
			emit("lite.bc")
		end
	end, function(_, code) helper = nil; if not backend_known then backend() end end, { stdin = "open" })
	if ok then helper = id else own_service(); backend() end
	-- Window previews (KWin draws them: kwin/previews/main.qml, through
	-- tools/lite-windows.py): the windows of the item the pointer rests on
	-- (hp.k, set by the taskbar and the dock), where it is, the colours
	local last_pv = ""
	local function previews()
		if not helper then return end
		local k = tonumber(fact["hp.k"]) or -1
		local it = k >= 0 and items[k + 1] or nil
		local st
		if it and #it.wins > 0 then
			local ids = {}
			for _, w in ipairs(it.wins) do ids[#ids + 1] = w.id end
			st = { show = true, ids = ids, x = tonumber(fact["hp.ax"]) or 0, y = tonumber(fact["hp.ay"]) or 0,
				side = tonumber(fact["hp.side"]) or 0, pal = palette(), font = "Adwaita Sans" }
		else
			st = { show = false, ids = {} }
		end
		local line = "previews " .. json.encode(st)
		if line == last_pv then return end
		last_pv = line
		write(helper, line .. "\n")
	end
	for _, n in ipairs({ "fact:hp.k", "fact:hp.ax", "fact:hp.ay", "fact:hp.side" }) do on(n, previews) end
	-- The screen transition (Flamingo Transition, KWin's effect from
	-- kwin/native/flamingo-transition; parts/wm/transition.plm): a style's
	-- change under a picture of the screen, held 600 ms and faded in 900, as
	-- on Flamingo Desktop. Without the effect the change happens as before.
	on("sty.cap", function()
		if helper then write(helper, "freeze\n") end
		-- (the picture is taken at KWin's next frame)
		after(80, function() fact["sty.ok"] = false; emit("sty.ready") end)
	end)
	on("sty.release", function() if helper then write(helper, "thaw 600 900\n") end end)
	-- Started again under a picture (a layout's change, tools/flamingo-lite.sh
	-- restart): it fades once this shell is up, its wallpaper too
	after(3000, function() if helper then write(helper, "thaw 0 500\n") end end)
	-- Flamingo Plasma: the overview (Super, Activities), and its settings kept in step
	on("lite.overview", function() if helper then write(helper, "overview\n") end end)
	-- Show Apps (the dock, the start menu): the overview's app grid
	on("lite.apps", function() if helper then write(helper, "appgrid\n") end end)
	on("tl.changed", sync)
	-- the taskbar's Show Desktop button (parts/taskbar/panel.plm): the KWin
	-- script's (tools/lite-windows.py; the next press brings the windows back)
	-- an empty spot of the desktop or the panel dragged, with Desktop Cube's
	-- settings for it on (lite.plm): the overview effect takes the pointer
	-- from there and turns the cube with it (Core.qml startTurn)
	on("cube.turn", function() if plasma and helper then write(helper, "cube\n") end end)
	on("pn.desk", function() if helper then write(helper, "showdesktop\n") end end)
	-- where the taskbar is, for KWin to say which windows touch it (its
	-- Intellihide, Advanced Layout Settings › Autohide › Dodge Windows): the
	-- edge, thickness, length (%, or 0: as long as it holds, the whole edge
	-- for this), anchor, and whether it dodges at all
	local band_last = ""
	local function band()
		if not helper then return end
		local dodge = (tonumber(fact["lay.mode"]) or 0) == 1 and (tonumber(fact["lay.ah"]) or 0) == 2
		local line = string.format("band %d %d %d %d %d\n", tonumber(fact["lay.tpos"]) or 0, math.floor((tonumber(fact["lay.tbh"]) or 48) + 0.5),
			fact["lay.tdyn"] and 0 or math.floor((tonumber(fact["lay.tlen"]) or 100) + 0.5), tonumber(fact["lay.tanc"]) or 1, dodge and 1 or 0)
		if line == band_last then return end
		band_last = line
		write(helper, line)
	end
	for _, n in ipairs({ "fact:lay.mode", "fact:lay.tpos", "fact:lay.tbh", "fact:lay.tlen", "fact:lay.tdyn", "fact:lay.tanc", "fact:lay.ah" }) do on(n, band) end
	-- (Flamingo's settings, read at start by logic/prefs.luau: not heard as a change)
	after(3000, band)
	-- the wheel over the bar or the dock (parts/topbar/topbar.plm): KWin's
	-- next or previous workspace, none past the ends (as pleamar-wm's)
	local function step(d)
		local n, cur = tonumber(fact["lite.ws_n"]) or 1, tonumber(fact["lite.ws_cur"]) or 0
		local to = math.max(0, math.min(n - 1, cur + d))
		if helper and to ~= cur then write(helper, "desk " .. tostring(to + 1) .. "\n") end
	end
	on("workspace_next", function() step(1) end)
	on("workspace_previous", function() step(-1) end)
	for _, n in ipairs({ "fact:lay.mode", "fact:hc.on", "fact:he.on", "fact:ws.dynamic", "fact:ws.count", "fact:imm.on", "fact:ui.static", "fact:ui.cube", "fact:ui.cube_closed", "fact:lay.otb", "fact:lay.tpos", "fact:ui.jelly", "fact:ui.jelly_lv", "fact:ui.jelly_rs", "fact:ui.legacy", "fact:sm.super", "fact:ov.super_key", "fact:sup.dbl_on", "fact:tl.gap", "fact:tl.on", "fact:tl.mode", "fact:tl.bon", "fact:tl.bw", "fact:wm.ffm", "fact:tl.perws", "fact:tl.w1", "fact:tl.w2", "fact:tl.w3", "fact:tl.w4", "fact:tl.w5", "fact:tl.w6", "fact:tl.w7", "fact:tl.w8", "fact:tl.w9", "fact:ui.fx", "fact:ui.fx_blur", "fact:ui.fx_tint", "fact:ui.fx_curve", "fact:ui.fx_behind", "fact:ui.bwin", "fact:ui.fx_alpha", "fact:ui.ovblur", "fact:wall.fit", "fact:wm.edge_tile" }) do
		on(n, function() sync(); push() end)
	end
	on("text:ui.sqk", function() sync() end)
	for _, n in ipairs({ "fact:imm.glow", "fact:lay.di", "fact:lay.sab", "fact:lay.ind", "fact:lay.op", "fact:lay.tbh", "fact:wall.fit" }) do on(n, push) end
	if bus then
		bus.heard({ "text:wall.path", "text:wall.shown", "fact:style", "fact:accent", "fact:th.on", "fact:th.dark",
			"fact:th.bg.r", "fact:th.fg.r", "fact:th.acc.r", "fact:th.acc.g", "fact:th.acc.b", "fact:acc.on", "text:lk.bpic" }, function() push(); sync() end)
		bus.heard({ "fact:style", "fact:accent", "fact:th.on", "fact:th.dark", "fact:th.side.r", "fact:th.side.g",
			"fact:th.side.b", "fact:th.hbfg.r", "fact:th.acc.r", "fact:th.acc.g", "fact:th.acc.b", "fact:color.scheme", "fact:acc.on" }, deco)
		-- the media card's cover pressed (logic/qsmore.luau): the player's
		-- window, by the names it may go by ("N|spotify,org.x.Y")
		bus.heard({ "text:ui.sqk" }, function() sync() end)
		bus.heard({ "text:qs.mraise" }, function()
			local v = text["qs.mraise"] or ""
			local names = {}
			for n in (v:match("|(.*)$") or ""):gmatch("[^,]+") do names[#names + 1] = n end
			for _, w in ipairs(wins) do
				local app = string.lower(w.app or "")
				for _, n in ipairs(names) do
					if app ~= "" and (app == n or app:sub(-(#n + 1)) == "." .. n) then act("activate", w.id) return end
				end
			end
		end)
	end
	-- (Settings: the Window Controls style; button-layout, read again by
	-- logic/prefs.luau after bl.reload)
	on("fact:ui.wc", deco)
	on("fact:ui.wcc", deco)       -- (Compact Window Decorations)
	on("bl.reload", function() after(1500, deco) end)
	-- (what the logic's own files set at start, the layout and the tiling
	-- from settings.conf, is not told: once they have)
	after(2500, function() sync(); push(); push_apps(); deco() end)
	after(8000, function() sync(); push(); push_apps(); deco() end)
	-- programs' file dialogs: the chosen file manager's (a browser profile
	-- made since, too)
	after(10000, function()
		run("python3", { HOME .. "/.config/pleamar/wm/tools/file-picker.py", "apply" }, function(out)
			if (out or "") ~= "" then log(out) end
		end, { errors = true })
	end)
	-- Flamingo's keys on KWin's actions, those that have none yet (a first
	-- install gives them before kwin/scripts/flamingo-wm is loaded: KWin
	-- keeps nothing for actions it does not know)
	after(12000, function()
		if not plasma then return end
		run("python3", { HOME .. "/.config/pleamar/wm/tools/plasma-shortcuts.py", "apply" }, function(out, code)
			if code ~= 0 or not (out or ""):match(" 0 given") then log(out) end
		end, { errors = true })
	end)
	show()
end
