-- Flamingo Settings › Accessibility (gnome-control-center 51:
-- panels/universal-access): GNOME's keys (GTK and libadwaita apps read them,
-- and the shell where it has the feature), pleamar-wm's session.conf for key
-- repeat, and XCURSOR_SIZE for pleamar-wm's pointer. The scene draws the
-- rows this lists: settings/access.plm.
--
-- What is left out, because nothing here does it (no compositor support):
-- Zoom, Screen Keyboard, Enable by Keyboard, Sound Keys, Visual Alerts,
-- Sticky / Slow / Bounce Keys, Mouse Keys, Locate Pointer, Activate Windows
-- on Hover, Simulated Secondary Click, Hover Click (docs/settings-map.md).
local LP = require("settings/listpage")

return function()
	LP.start()
	local home = sys.ask("env", "HOME") or ""
	local TOOLS = home .. "/.config/pleamar/wm/tools/"
	local PG = 13

	local A11Y = "org.gnome.desktop.a11y"
	local A11Y_IF = "org.gnome.desktop.a11y.interface"
	local IF = "org.gnome.desktop.interface"
	local APPS = "org.gnome.desktop.a11y.applications"
	local SOUND = "org.gnome.desktop.sound"
	local MOUSE = "org.gnome.desktop.peripherals.mouse"

	local v = {}            -- the values read
	local has_orca = false
	local lite = false
	require("settings/edition").lite(function(x) lite = x end)
	local page = 0          -- 0 the panel, 1 Seeing, 2 Hearing, 3 Typing, 4 Pointing & Clicking, 5 Cursor Size
	local rows = {}         -- what is on the page now, each with its action

	local function gget(schema, key, f)
		run("gsettings", { "get", schema, key }, function(out, code)
			if code == 0 then f((out or ""):gsub("%s+$", "")) end
		end)
	end
	local function gset(schema, key, val, after_)
		run("gsettings", { "set", schema, key, val }, function(out, code)
			if code ~= 0 then log("accessibility:", key, out) end
			if after_ then after_() end
		end)
	end
	local function b(s) return s == "true" end
	local function num(s) return tonumber((s or ""):match("[-%d%.]+")) or 0 end

	-- the scale's ends: GNOME's adjustments (inverted ones as their sign says)
	local function frac(x, lo, hi) return math.max(0, math.min(1, (x - lo) / (hi - lo))) end

	local CURSORS = { { 24, "Default" }, { 32, "Medium" }, { 48, "Large" }, { 64, "Extra Large" }, { 96, "Largest" } }
	local function cursor_name(n)
		for _, c in ipairs(CURSORS) do if c[1] == n then return c[2] end end
		return tostring(n)
	end

	local build, read
	local function go(to)
		page = to
		fact["ua.pg"] = to
		text["st.sub_title"] = ({ tr("Seeing"), tr("Hearing"), tr("Typing"), tr("Pointing & Clicking"), tr("Cursor Size") })[to] or ""
		if to == 5 then fact["st.sub2"] = true else fact["st.sub"] = true end
		build()
	end

	build = function()
		rows = {}
		local function add(r) rows[#rows + 1] = r end
		if page == 0 then
			add({ kind = 0, group = true, title = "Always Show Accessibility Menu", sub = "Display the accessibility menu in the top bar",
				on = b(v.always), act = function() gset(A11Y, "always-show-universal-access-status", tostring(not b(v.always)), function()
					pcall(sys.call, "say", "wm", "fact ax.always " .. tostring(not b(v.always)))
				end) end })
			add({ kind = 1, group = true, title = "Seeing", icon = 0, go = 1 })
			add({ kind = 1, title = "Hearing", icon = 1, go = 2 })
			add({ kind = 1, title = "Typing", icon = 2, go = 3 })
			add({ kind = 1, title = "Pointing and Clicking", icon = 3, go = 4 })
		elseif page == 1 then
			if has_orca then
				add({ kind = 0, group = true, title = "Screen Reader", sub = "The screen reader reads displayed text as you move the focus",
					on = b(v.sr), act = function()
						local on = not b(v.sr)
						gset(APPS, "screen-reader-enabled", tostring(on))
						-- gnome-session starts Orca from that key; here Settings does
						run("python3", { "-c", on and "import subprocess as s; s.Popen(['orca', '--replace'], start_new_session=True, stdout=s.DEVNULL, stderr=s.DEVNULL)"
							or "import subprocess as s; s.run(['pkill', '-x', 'orca'])" }, function() end)
					end })
				add({ kind = 3, title = "Configure Screen Reader", link = true, act = function()
					run("python3", { "-c", "import subprocess as s; s.Popen(['orca', '-s'], start_new_session=True, stdout=s.DEVNULL, stderr=s.DEVNULL)" }, function() end)
				end })
			end
			add({ kind = 0, group = true, title = "High Contrast", sub = "Increase color contrast of foreground and background interface elements",
				on = b(v.hc), act = function() gset(A11Y_IF, "high-contrast", tostring(not b(v.hc))) end })
			add({ kind = 0, title = "On/Off Shapes", sub = "Use shapes to indicate state in addition to or instead of color",
				on = b(v.shapes), act = function() gset(A11Y_IF, "show-status-shapes", tostring(not b(v.shapes))) end })
			add({ kind = 0, title = "Reduced Motion", sub = "Toggle reduced motion animations throughout the user interface",
				on = v.motion ~= nil and v.motion ~= "'no-preference'", act = function()
					if v.motion ~= nil and v.motion ~= "'no-preference'" then
						run("gsettings", { "reset", A11Y_IF, "reduced-motion" }, function() end)
					else
						gset(A11Y_IF, "reduced-motion", "reduce")
					end
				end })
			add({ kind = 1, title = "Text Size", label = (num(v.tsf) > 1.0) and "Large" or "Default", act = function()
				fact["ua.ts"] = frac(num(v.tsf), 1, 2)
				fact["ua.tsd"] = true
			end })
			add({ kind = 1, title = "Cursor Size", sub = "Increase the size of the cursor", label = cursor_name(num(v.cursor)), go = 5 })
			add({ kind = 0, title = "Always Show Scrollbars", sub = "Make scrollbars always visible",
				on = v.overlay == "false", act = function() gset(IF, "overlay-scrolling", tostring(v.overlay == "false")) end })
			add({ kind = 0, title = "Always Show Keyboard Focus", sub = "Keep the focus always visible when navigating with the keyboard",
				on = num(v.focus) == 0, act = function() gset(A11Y_IF, "keyboard-focus-visible-timeout", num(v.focus) == 0 and "-1" or "0") end })
		elseif page == 2 then
			add({ kind = 0, group = true, title = "Overamplification", sub = "Allow volume to exceed 100%, with reduced sound quality",
				on = b(v.over), act = function()
					local on = not b(v.over)
					gset(SOUND, "allow-volume-above-100-percent", tostring(on), function()
						pcall(sys.call, "say", "wm", "fact au.vmax " .. (on and "1.5" or "1"))
					end)
				end })
		elseif page == 3 then
			add({ kind = 0, group = true, head = "Text Cursor", title = "Cursor Blinking", sub = "Change if the cursor blinks in text fields",
				on = b(v.blink), act = function() gset(IF, "cursor-blink", tostring(not b(v.blink))) end })
			-- blink time: 100 (fast) to 2500 (slow) ms
			add({ kind = 2, title = "Blink Speed", lo = "Fast", hi = "Slow", val = frac(num(v.blink_time), 100, 2500), dflt = frac(1200, 100, 2500), sens = b(v.blink),
				set = function(f) gset(IF, "cursor-blink-time", tostring(math.floor(100 + f * 2400 + 0.5))) end })
			add({ kind = 4, title = "Test Entry" })
			-- Repeat Keys: pleamar-wm's `keyboard repeat KEYS_A_SECOND delay MS`
			-- (session.conf, at the next login); GNOME's own keys too, for apps
			local rate = num(v.rate)
			local on = rate > 0
			-- (not in Flamingo Lite: the desktop's own)
			if not lite then add({ kind = 5, group = true, head = "Typing Assist", title = "Repeat Keys", sub = "Key presses repeat when the key is held down",
				on = on, act = function()
					local r = on and 0 or 25
					run("python3", { TOOLS .. "session-conf.py", "set", "keyboard", "repeat", tostring(r) }, function() fact["st.relogin"] = true end)
					gset("org.gnome.desktop.peripherals.keyboard", "repeat", tostring(not on))
				end }) end
			if on and not lite then
				-- the speed is GNOME's repeat-interval, 0.5 (fast) to 110 ms (slow)
				local interval = 1000 / rate
				add({ kind = 2, title = "Speed", lo = "Fast", hi = "Slow", val = frac(interval, 0.5, 110), dflt = frac(30, 0.5, 110), set = function(f)
					local ms = 0.5 + f * 109.5
					local r = math.max(1, math.floor(1000 / ms + 0.5))
					run("python3", { TOOLS .. "session-conf.py", "set", "keyboard", "repeat", tostring(r) }, function() fact["st.relogin"] = true end)
					gset("org.gnome.desktop.peripherals.keyboard", "repeat-interval", tostring(math.floor(ms + 0.5)))
				end })
				add({ kind = 2, title = "Delay", lo = "Short", hi = "Long", val = frac(num(v.delay), 100, 2000), dflt = frac(500, 100, 2000), set = function(f)
					local ms = math.floor(100 + f * 1900 + 0.5)
					run("python3", { TOOLS .. "session-conf.py", "set", "keyboard", "delay", tostring(ms) }, function() fact["st.relogin"] = true end)
					gset("org.gnome.desktop.peripherals.keyboard", "delay", tostring(ms))
				end })
			end
		elseif page == 4 then
			-- the double click: 100 to 1000 ms
			add({ kind = 2, group = true, title = "Double-Click Delay", lo = "Short", hi = "Long", val = frac(num(v.dclick), 100, 1000), dflt = frac(400, 100, 1000), set = function(f)
				gset(MOUSE, "double-click", tostring(math.floor(100 + f * 900 + 0.5)))
			end })
		end
		for _, r in ipairs(rows) do
			if r.go then local to = r.go; r.act = function() go(to) end
			elseif r.act then
				local f = r.act
				r.act = function() f(); after(150, function() read() end) end
			end
			if r.set then
				local f = r.set
				r.set = function(x) f(x); after(150, function() read() end) end
			end
		end
		LP.publish(rows, "")
		fact["ua.cur"] = 0
		for i, c in ipairs(CURSORS) do if c[1] == num(v.cursor) then fact["ua.cur"] = i - 1 end end
	end

	read = function(done)
		local n, want = 0, 13
		local function got() n = n + 1; if n == want then build(); if done then done() end end end
		gget(A11Y, "always-show-universal-access-status", function(x) v.always = x; got() end)
		gget(A11Y_IF, "high-contrast", function(x) v.hc = x; got() end)
		gget(A11Y_IF, "show-status-shapes", function(x) v.shapes = x; got() end)
		gget(A11Y_IF, "reduced-motion", function(x) v.motion = x; got() end)
		gget(A11Y_IF, "keyboard-focus-visible-timeout", function(x) v.focus = x; got() end)
		gget(IF, "text-scaling-factor", function(x) v.tsf = x; got() end)
		gget(IF, "cursor-size", function(x) v.cursor = x; got() end)
		gget(IF, "overlay-scrolling", function(x) v.overlay = x; got() end)
		gget(IF, "cursor-blink", function(x) v.blink = x; got() end)
		gget(IF, "cursor-blink-time", function(x) v.blink_time = x; got() end)
		gget(APPS, "screen-reader-enabled", function(x) v.sr = x; got() end)
		gget(SOUND, "allow-volume-above-100-percent", function(x) v.over = x; got() end)
		gget(MOUSE, "double-click", function(x) v.dclick = x; got() end)
		-- pleamar-wm's repeat (session.conf), not counted: it may be missing
		run("python3", { TOOLS .. "session-conf.py", "get" }, function(out)
			v.rate, v.delay = "25", "600"
			for line in (out or ""):gmatch("[^\n]+") do
				local k, x = line:match("^([^=]+)=(.*)$")
				if k == "keyboard.repeat" and x ~= "" then v.rate = x end
				if k == "keyboard.delay" and x ~= "" then v.delay = x end
			end
			if page == 3 then build() end
		end)
	end

	run("python3", { "-c", "import shutil; print(1 if shutil.which('orca') else 0)" }, function(out)
		has_orca = (out or ""):match("1") ~= nil
	end)
	local function here() return fact["st.page"] == PG end
	on("fact:st.page", function(p) if p == PG then page = 0; read() end end)
	after(100, function() if here() then read() end end)

	-- back: the panel, or Seeing from Cursor Size
	on("fact:st.sub", function(s) if not s and here() and page ~= 0 then page = 0; fact["ua.pg"] = 0; build() end end)
	on("fact:st.sub2", function(s) if not s and here() and page == 5 then page = 1; fact["ua.pg"] = 1; text["st.sub_title"] = tr("Seeing"); build() end end)

	-- Text Size (the dialog): the slider (1 to 2), Cancel / Apply
	on("ua.ts_apply", function()
		local f = 1 + (tonumber(fact["ua.ts"]) or 0)
		f = math.floor(f * 100 + 0.5) / 100
		fact["ua.tsd"] = false
		gset(IF, "text-scaling-factor", tostring(f), function()
			pcall(sys.call, "say", "wm", "fact ui.text_scale " .. tostring(f))
			read()
		end)
	end)
	-- Cursor Size: GNOME's key, and XCURSOR_SIZE for pleamar-wm's pointer
	-- (it reads it when the session starts)
	on("ua.cursor", function(k)
		local c = CURSORS[(tonumber(k) or 0) + 1]
		if not c then return end
		gset(IF, "cursor-size", tostring(c[1]), function() read() end)
		run("python3", { TOOLS .. "cursor-theme.py", "size", tostring(c[1]) }, function(out, code)
			if code ~= 0 then log("accessibility: cursor size:", out) end
		end)
	end)
end
