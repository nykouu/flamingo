-- Flamingo Settings: the logic of Mouse & Touchpad, Keyboard and System.
-- Mouse & Touchpad and Keyboard are pleamar-wm's lines in session.conf
-- (tools/session-conf.py, one change at a time); System reads the machine
-- (tools/system-info.py) and timedatectl.
return function()
	local home = sys.ask("env", "HOME") or ""
	local TOOLS = home .. "/.config/pleamar/wm/tools/"
	local CONF = TOOLS .. "session-conf.py"
	local XKB = TOOLS .. "xkb-layouts.py"
	local conf = {} -- "pointer.speed" -> "0.3", as session.conf says

	-- session.conf changes, one after another (each reads the file and
	-- writes it whole: two at once would lose one)
	local queue, writing = {}, false
	local function flush()
		if writing or #queue == 0 then return end
		writing = true
		local job = table.remove(queue, 1)
		run("python3", { CONF, "set", job[1], job[2], job[3] }, function(out, code)
			writing = false
			if code ~= 0 then log("settings: session.conf:", out) end
			flush()
		end)
	end
	local function set(sec, key, val)
		conf[sec .. "." .. key] = val
		queue[#queue + 1] = { sec, key, val }
		flush()
	end

	------------------------------------------------------ Mouse & Touchpad
	-- Middle Click: paste or autoscroll (tools/middle-click.py: GNOME's
	-- gtk-enable-primary-paste, and the Gecko browsers' user.js); takes effect
	-- in each program when it next starts
	local MIDDLE = TOOLS .. "middle-click.py"
	run("python3", { MIDDLE, "current" }, function(out, code)
		if code == 0 then fact["ms.middle"] = (out or ""):match("autoscroll") and 1 or 0 end
	end)
	on("ms.mid", function(k)
		local mode = (tonumber(k) or 0) == 1 and "autoscroll" or "paste"
		run("python3", { MIDDLE, mode }, function(out, code)
			if code ~= 0 then log("settings: middle-click:", out) end
		end)
	end)
	local function onoff(b) return b and "on" or "off" end
	local function dev() return (fact["ms.tab"] == 1) and "touchpad" or "pointer" end
	run("sh", { "-c", "grep -qi touchpad /proc/bus/input/devices && echo 1 || echo 0" }, function(out)
		fact["ms.has_tp"] = (out or ""):match("1") ~= nil
	end)
	-- the speed: written once the scale rests (a drag sends many)
	local speed_n = 0
	on("ms.speed", function(v)
		speed_n = speed_n + 1
		local mine, sec = speed_n, dev()
		local s = math.floor(((tonumber(v) or 0.5) * 2 - 1) * 100 + 0.5) / 100
		after(400, function()
			if mine == speed_n then set(sec, "speed", tostring(s)) end
		end)
	end)
	-- the switches: the scene has flipped its fact; write what it says now
	local function later(fn) after(30, fn) end
	on("ms.accel", function() later(function() set("pointer", "accel", fact["ms.m_accel"] and "adaptive" or "flat") end) end)
	on("ms.dwt", function() later(function() set("touchpad", "dwt", onoff(fact["ms.t_dwt"])) end) end)
	on("ms.tap", function() later(function() set("touchpad", "tap", onoff(fact["ms.t_tap"])) end) end)
	on("ms.natural", function(k)
		local sec = dev()
		set(sec, "natural", onoff((tonumber(k) or 0) == 1))
	end)

	---------------------------------------------------------------- Keyboard
	-- the sources: { layout, variant, name }
	local srcs = {}
	local LV3 = { [1] = "lv3:lalt_switch", [2] = "lv3:ralt_switch", [3] = "lv3:lwin_switch", [4] = "lv3:rwin_switch",
		[5] = "lv3:menu_switch", [6] = "lv3:switch" }
	local COMPOSE = { [1] = "compose:lalt", [2] = "compose:ralt", [3] = "compose:lwin", [4] = "compose:rwin",
		[5] = "compose:menu", [6] = "compose:rctrl", [7] = "compose:caps", [8] = "compose:sclk", [9] = "compose:prsc" }
	local options = {} -- the xkb options that are not ours
	local lv3, compose = 0, 0
	local function split(s)
		local out = {}
		s = s or ""
		if s == "" then return out end
		for part in (s .. ","):gmatch("([^,]*),") do out[#out + 1] = part end
		return out
	end
	local function show_sources()
		local rows = {}
		for i, s in ipairs(srcs) do rows[i] = { name = s.name or s.layout } end
		model["kb.srcs"] = rows
	end
	local function name_sources()
		if #srcs == 0 then show_sources() return end
		local ls, vs = {}, {}
		for i, s in ipairs(srcs) do ls[i] = s.layout; vs[i] = s.variant end
		run("python3", { XKB, "name", table.concat(ls, ","), table.concat(vs, ",") }, function(out)
			local i = 0
			for line in ((out or "") .. "\n"):gmatch("([^\n]*)\n") do
				i = i + 1
				if srcs[i] and line ~= "" then srcs[i].name = line end
			end
			show_sources()
		end)
	end
	-- what goes into session.conf: layouts, variants, options (ours: the
	-- switching shortcut with two or more layouts, the two special keys)
	local function save_keyboard()
		local ls, vs, any_variant = {}, {}, false
		for i, s in ipairs(srcs) do
			ls[i] = s.layout
			vs[i] = s.variant or ""
			if vs[i] ~= "" then any_variant = true end
		end
		set("keyboard", "layout", table.concat(ls, ","))
		set("keyboard", "variant", any_variant and table.concat(vs, ",") or "")
		local opts = {}
		for _, o in ipairs(options) do opts[#opts + 1] = o end
		if #srcs > 1 then opts[#opts + 1] = "grp:win_space_toggle" end
		if LV3[lv3] then opts[#opts + 1] = LV3[lv3] end
		if COMPOSE[compose] then opts[#opts + 1] = COMPOSE[compose] end
		set("keyboard", "options", table.concat(opts, ","))
	end
	local function read_keyboard()
		local ls = split(conf["keyboard.layout"])
		local vs = split(conf["keyboard.variant"])
		srcs = {}
		for i, l in ipairs(ls) do srcs[i] = { layout = l, variant = vs[i] or "" } end
		if #srcs == 0 then srcs = { { layout = "us", variant = "" } } end -- xkb's own default
		options = {}
		for _, o in ipairs(split(conf["keyboard.options"])) do
			local mine = o == "grp:win_space_toggle"
			for k, v in pairs(LV3) do if v == o then lv3 = k; mine = true end end
			for k, v in pairs(COMPOSE) do if v == o then compose = k; mine = true end end
			if not mine and o ~= "" then options[#options + 1] = o end
		end
		fact["kb.lv3_k"] = lv3
		fact["kb.compose_k"] = compose
		name_sources()
	end
	on("kb.up", function(i)
		i = (tonumber(i) or -1) + 1
		if i > 1 and srcs[i] then srcs[i], srcs[i - 1] = srcs[i - 1], srcs[i]; show_sources(); save_keyboard() end
	end)
	on("kb.down", function(i)
		i = (tonumber(i) or -1) + 1
		if i >= 1 and i < #srcs then srcs[i], srcs[i + 1] = srcs[i + 1], srcs[i]; show_sources(); save_keyboard() end
	end)
	on("kb.remove", function(i)
		i = (tonumber(i) or -1) + 1
		if srcs[i] and #srcs > 1 then table.remove(srcs, i); show_sources(); save_keyboard() end
	end)
	on("kb.lv3", function(k) lv3 = tonumber(k) or 0; save_keyboard() end)
	on("kb.compose", function(k) compose = tonumber(k) or 0; save_keyboard() end)
	-- the chooser: xkeyboard-config's layouts, searched as one types
	local found, search_n = {}, 0
	local function search(q)
		search_n = search_n + 1
		local mine = search_n
		after(150, function()
			if mine ~= search_n then return end
			local args = { XKB, "search" }
			for w in (q or ""):gmatch("%S+") do args[#args + 1] = w end
			run("python3", args, function(out)
				if mine ~= search_n then return end
				found = {}
				local rows = {}
				for line in (out or ""):gmatch("[^\n]+") do
					local l, v, d = line:match("^([^\t]*)\t([^\t]*)\t(.*)$")
					if l then
						found[#found + 1] = { layout = l, variant = v, name = d }
						rows[#rows + 1] = { name = d }
					end
				end
				model["kb.found"] = rows
				fact["kb.sel"] = -1
			end)
		end)
	end
	on("text:kb.q", function(q) search(q) end)
	on("fact:kb.chooser", function(v) if v then search("") end end)
	search("") -- the chooser opens with the list already there
	on("kb.add", function(i)
		local f = found[(tonumber(i) or -1) + 1]
		if not f or #srcs >= 8 then return end
		for _, s in ipairs(srcs) do
			if s.layout == f.layout and s.variant == f.variant then return end
		end
		srcs[#srcs + 1] = { layout = f.layout, variant = f.variant, name = f.name }
		show_sources()
		save_keyboard()
	end)

	run("python3", { CONF, "get" }, function(out, code)
		if code == 0 then
			for k, v in (out or ""):gmatch("([%w_.]+)=([^\n]*)") do conf[k] = v end
		end
		local function num(s, d) return tonumber(s) or d end
		fact["ms.m_speed"] = (num(conf["pointer.speed"], 0) + 1) / 2
		fact["ms.m_accel"] = conf["pointer.accel"] ~= "flat"
		fact["ms.m_nat"] = conf["pointer.natural"] == "on"
		fact["ms.t_speed"] = (num(conf["touchpad.speed"], 0) + 1) / 2
		fact["ms.t_dwt"] = conf["touchpad.dwt"] ~= "off"
		fact["ms.t_tap"] = conf["touchpad.tap"] == "on"
		fact["ms.t_nat"] = conf["touchpad.natural"] == "on"
		read_keyboard()
	end)

	-- GNOME's illustrations (settings/assets/mouse), rendered for the accent
	-- and the style in use by tools/svg-anim.py: a still PNG and an animated
	-- WebP each, cached in ~/.cache/flamingo/mouse. One at a time.
	local ASSETS = home .. "/.config/pleamar/wm/settings/assets/"
	local CACHE = home .. "/.cache/flamingo/mouse"
	local ACCENT = { blue = "#3584e4", teal = "#2190a4", green = "#3a944a", yellow = "#c88800", orange = "#ed5b00",
		red = "#e62d42", pink = "#d56199", purple = "#9141ac", slate = "#6f8396" }
	-- { file, the scene's key, its folder, its scene prefix }
	local PICS = { { "scroll-traditional", "trad", "mouse", "ms" }, { "scroll-natural", "nat", "mouse", "ms" },
		{ "touch-scroll-traditional", "ttrad", "mouse", "ms" }, { "touch-scroll-natural", "tnat", "mouse", "ms" },
		{ "tap-to-click", "tap", "mouse", "ms" },
		{ "hot-corner", "hot", "multitasking", "mt" }, { "active-screen-edges", "edge", "multitasking", "mt" } }
	local render_n = 0
	local shot_n = 0
	local function render_pictures()
		render_n = render_n + 1
		local mine = render_n
		run("gsettings", { "get", "org.gnome.desktop.interface", "color-scheme" }, function(out)
			local dark = (out or ""):find("dark") ~= nil
			local style = fact["style"]
			if style == "dark" then dark = true elseif style == "light" then dark = false end
			local accent = ACCENT[tostring(fact["accent"] or "blue")] or ACCENT.blue
			-- (a custom accent: theme/palette.plm acc.*)
			if fact["acc.on"] == true then
				local function h2(v) return string.format("%02x", math.floor(math.max(0, math.min(1, tonumber(v) or 0)) * 255 + 0.5)) end
				accent = "#" .. h2(fact["acc.r"]) .. h2(fact["acc.g"]) .. h2(fact["acc.b"])
			end
			local fg = dark and "#ffffff" or "#323236" -- gpa:foreground: the window's text colour
			local function one(i)
				if mine ~= render_n or not PICS[i] then return end
				local name, key, folder, prefix = PICS[i][1], PICS[i][2], PICS[i][3], PICS[i][4]
				run("python3", { TOOLS .. "svg-anim.py", ASSETS .. folder .. "/" .. name .. ".svg", CACHE, accent, fg, dark and "1" or "0", "128" }, function(o2, code)
					if mine ~= render_n then return end
					if code == 0 then
						local webp, png = (o2 or ""):match("([^\n]+)\n([^\n]+)")
						if webp and png then
							text[prefix .. ".p_" .. key] = png
							-- the animation: given to the scene now (its page is open)
							shot_n = shot_n + 1
							text[prefix .. ".w_" .. key] = webp .. "?" .. shot_n
						end
					else
						log("settings: svg-anim:", o2)
					end
					one(i + 1)
				end)
			end
			one(1)
		end)
	end
	-- Only once Mouse & Touchpad or Multitasking is opened: seven renders and
	-- their animations (a hundred frames each) at start held the whole window
	-- up. Made again when the accent or the style changes, if they were made.
	local made = false
	local function page_open(v)
		v = tonumber(v)
		if (v == 4 or v == 7) and not made then made = true; render_pictures() end
	end
	on("fact:st.page", page_open)
	page_open(fact["st.page"])
	on("fact:accent", function() if made then render_pictures() end end)
	on("fact:style", function() if made then render_pictures() end end)

	------------------------------------------------------------------ System
	run("python3", { TOOLS .. "system-info.py" }, function(out)
		for k, v in (out or ""):gmatch("([%w_]+)=([^\n]*)") do
			text["sy." .. k] = v
		end
	end)
	local function read_time()
		run("timedatectl", { "show", "-p", "NTP", "-p", "Timezone" }, function(out)
			fact["sy.ntp_on"] = (out or ""):match("NTP=yes") ~= nil
			text["sy.tz"] = ((out or ""):match("Timezone=([^\n]*)") or ""):gsub("_", " ")
		end)
	end
	read_time()
	on("sy.ntp", function()
		-- timedatectl asks polkit, which asks for the password (the shell's dialog)
		local want = not (fact["sy.ntp_on"] == true)
		run("timedatectl", { "set-ntp", tostring(want) }, function(out, code)
			if code ~= 0 then log("settings: timedatectl:", out) end
			read_time()
		end)
	end)
end
