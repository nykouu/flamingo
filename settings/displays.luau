-- Flamingo Settings › Displays (gnome-control-center 51: panels/display/
-- cc-display-panel.blp, cc-display-settings.blp, cc-display-arrangement.c,
-- cc-night-light-page.blp). The pages are list pages (settings/listpage.plm);
-- settings/displays.plm draws the arrangement, the Times and Color
-- Temperature rows, the monitors' numbers and the Apply header bar.
--
-- The monitors come from pleamar-wm through wlr-output-management
-- (tools/displays.py). As in GNOME, changes wait for Apply; then the shell
-- asks "Keep these display settings?" and reverts after 20 s unless kept
-- (parts/modals/displaychange.plm), and kept ones are written to
-- session.conf's `monitor` lines for the next login.
--
-- Night Light: Flamingo's settings.conf (night_light, night_light_schedule_automatic,
-- night_light_from, night_light_to, night_light_temperature: gsd's keys,
-- whose schema is not installed); the shell follows (`say wm emit nl.reload`).
local LP = require("settings/listpage")

return function()
	LP.start()
	local home = sys.ask("env", "HOME") or ""
	local TOOLS = home .. "/.config/pleamar/wm/tools/"
	local CONF = TOOLS .. "flamingo-conf.py"
	local PG = 15
	local page = 0          -- 0 the panel, 1 a monitor's settings (several monitors), 2 Night Light
	local applied = {}      -- the monitors as they are (tools/displays.py list)
	local pending = {}      -- as the panel has them, until Apply or Cancel
	local primary = ""      -- the primary monitor's name (settings.conf primary_monitor; "": the first)
	local sel = 1           -- the monitor whose settings are open
	local expanded = false  -- Refresh Rate's expander
	local nl = { on = false, auto = true, from = 20, to = 6, temp = 2700 }
	local h24 = true
	local sunset, sunrise = nil, nil
	local location = true
	local build

	local function here() return fact["st.page"] == PG end
	local function copy(t)
		if type(t) ~= "table" then return t end
		local o = {}
		for k, v in pairs(t) do o[k] = copy(v) end
		return o
	end

	-- ---- what a monitor is
	local function mode_of(m) return m.modes and m.modes[(m.mode or 0) + 1] end
	local function logical(m)
		local md = mode_of(m)
		if not md then return 0, 0 end
		local w, h = md.w / (m.scale or 1), md.h / (m.scale or 1)
		if (m.transform or 0) % 2 == 1 then w, h = h, w end
		return math.floor(w + 0.5), math.floor(h + 0.5)
	end
	local function same(a, b)
		if #a ~= #b then return false end
		for i = 1, #a do
			local x, y = a[i], b[i]
			if x.name ~= y.name or x.mode ~= y.mode or x.x ~= y.x or x.y ~= y.y or x.transform ~= y.transform
				or math.abs((x.scale or 1) - (y.scale or 1)) > 1e-3 or (x.vrr == true) ~= (y.vrr == true) then
				return false
			end
		end
		return true
	end

	-- make_aspect_string (cc-display-settings.c)
	local function aspect(w, h)
		if w == 0 or h == 0 then return nil end
		local r = (w > h) and math.floor(w * 10 / h) or math.floor(h * 10 / w)
		return ({ [13] = "4∶3", [16] = "16∶10", [17] = "16∶9", [23] = "21∶9", [35] = "32∶9", [12] = "5∶4", [15] = "3∶2", [18] = "9∶5", [10] = "1∶1" })[r]
	end
	local function res_label(w, h)
		local a = aspect(w, h)
		return a and string.format("%d × %d (%s)", w, h, a) or string.format("%d × %d", w, h)
	end
	local function hz_label(hz) return string.format("%.2f Hz", hz) end

	-- string_for_rotation: the names depend on the mode's shape
	local function rotations(m)
		local md = mode_of(m)
		local w, h = md and md.w or 1, md and md.h or 1
		local names
		if w > h then names = { "Landscape", "Portrait Right", "Portrait Left", "Landscape (flipped)" }
		elseif w < h then names = { "Portrait", "Landscape Right", "Landscape Left", "Portrait (flipped)" }
		else names = { "Upright", "Right", "Left", "Flipped" } end
		-- GNOME's order: none, 90, 270, 180 (wl_output: 0, 1, 3, 2)
		return names, { 0, 1, 3, 2 }
	end

	-- mutter's supported scales (meta-monitor.c): steps of a quarter from 1
	-- to 4, each the nearest one at which the logical size is whole pixels,
	-- while the logical area is at least 800 × 480.
	-- Below 100 % too, which GNOME never offers (the owner's request,
	-- 2026-12-15; pleamar-wm takes 0.5 to 4): 75 % and 50 %, each only on a
	-- monitor with the pixels for it, its long side × the scale at least
	-- 1920 (75 % from 2560 px, 50 % from 3840 px).
	local SUB_MIN = 1920
	local function gcd(a, b) while b ~= 0 do a, b = b, a % b end return a end
	local function scales(m)
		local md = mode_of(m)
		if not md then return { 1 } end
		local w, h = md.w, md.h
		local step = w / gcd(w, h)          -- the logical width must be a multiple of this
		local out = {}
		for q = 2, 16 do
			local s = q / 4
			if q < 4 and math.max(w, h) * s < SUB_MIN - 1e-6 then continue end
			local best
			if q == 4 then best = 1 else
				local lw = w / s
				local lo = math.floor(lw / step) * step
				local cands = { lo, lo + step }
				for _, c in ipairs(cands) do
					if c > 0 then
						local cs = w / c
						if math.abs(cs - s) < 0.125 and (not best or math.abs(cs - s) < math.abs(best - s)) then best = cs end
					end
				end
			end
			if best and best >= 0.5 and (w / best) * (h / best) >= 800 * 480 then out[#out + 1] = best end
		end
		return out
	end
	local function scale_label(s) return string.format("%d %%", math.floor(s * 100 + 1e-6)) end

	-- ---- the header bar: Apply Changes? / Changes Cannot be Applied
	local test_n = 0
	local function changed()
		local dirty = not same(pending, applied)
		fact["dp.dirty"] = dirty
		if not dirty then return end
		test_n = test_n + 1
		local n = test_n
		local want = {}
		for _, m in ipairs(pending) do
			want[#want + 1] = { name = m.name, enabled = true, mode = m.mode, x = m.x, y = m.y, transform = m.transform, scale = m.scale, vrr = m.vrr == true }
		end
		run("python3", { TOOLS .. "displays.py", "test", json.encode(want) }, function(out, code)
			if n == test_n then fact["dp.ok"] = code == 0 end
		end)
	end

	-- the monitors in the drawing (the arrangement) and their numbers
	local function publish_monitors()
		local list = {}
		local x1, y1, x2, y2, mw, mh = 1e9, 1e9, -1e9, -1e9, 0, 0
		for i, m in ipairs(pending) do
			local w, h = logical(m)
			list[i] = { x = m.x, y = m.y, w = w, h = h, num = i }
			x1 = math.min(x1, m.x); y1 = math.min(y1, m.y)
			x2 = math.max(x2, m.x + w); y2 = math.max(y2, m.y + h)
			mw = math.max(mw, w); mh = math.max(mh, h)
		end
		model["dpmon"] = list
		if #list > 0 then
			fact["dp.bx1"] = x1; fact["dp.by1"] = y1; fact["dp.bx2"] = x2; fact["dp.by2"] = y2
			fact["dp.mw"] = mw; fact["dp.mh"] = mh
		end
	end

	local function conf_set(k, v, then_)
		run("python3", { CONF, "set", k, v }, function()
			pcall(sys.call, "say", "wm", "emit nl.reload")
			if then_ then then_() end
		end)
	end

	local function hm(hours)
		local h = math.floor(hours)
		local m = math.floor((hours - h) * 60 + 0.5)
		if m == 60 then h, m = h + 1, 0 end
		return h % 24, m
	end

	-- A monitor's size changed (its scale, resolution or orientation): those
	-- to its right and below move with its edge, so they still touch it, as
	-- GNOME's do (a scale changed here left a gap between two monitors, and
	-- the pointer could not cross it: the owner's, 2026-12-23); then the top
	-- left at 0, 0 again.
	local function resized(m, f)
		local ow, oh = logical(m)
		f()
		local nw, nh = logical(m)
		for _, o in ipairs(pending) do
			if o ~= m then
				if o.x >= m.x + ow - 1 then o.x = o.x + (nw - ow) end
				if o.y >= m.y + oh - 1 then o.y = o.y + (nh - oh) end
			end
		end
		local mx, my = 1e9, 1e9
		for _, o in ipairs(pending) do mx = math.min(mx, o.x); my = math.min(my, o.y) end
		for _, o in ipairs(pending) do o.x = o.x - mx; o.y = o.y - my end
	end

	-- ---- the rows
	local function monitor_rows(add, m, first_group)
		local names, values = rotations(m)
		local cur_r = 0
		for k, v in ipairs(values) do if v == (m.transform or 0) % 4 then cur_r = k - 1 end end
		add({ kind = 6, group = first_group, title = "Orientation", label = names[cur_r + 1], choices = names, cur = cur_r, pick = function(k)
			resized(m, function() m.transform = values[k + 1] end)
			build(); changed()
		end })
		-- Resolution: the current one first, then the others by area, largest first
		local cur = mode_of(m) or { w = 0, h = 0, hz = 0 }
		local res, seen = { { w = cur.w, h = cur.h } }, { [cur.w .. "x" .. cur.h] = true }
		local others = {}
		for _, md in ipairs(m.modes or {}) do
			local key = md.w .. "x" .. md.h
			if not seen[key] then seen[key] = true; others[#others + 1] = { w = md.w, h = md.h } end
		end
		table.sort(others, function(a, b) return a.w * a.h > b.w * b.h end)
		for _, r in ipairs(others) do res[#res + 1] = r end
		local rnames = {}
		for i, r in ipairs(res) do rnames[i] = res_label(r.w, r.h) end
		add({ kind = 6, title = "Resolution", label = rnames[1], choices = rnames, cur = 0, pick = function(k)
			local r = res[k + 1]
			if not r then return end
			-- the same refresh rate if it has it, else its preferred, else the fastest
			local best, besti
			for i, md in ipairs(m.modes) do
				if md.w == r.w and md.h == r.h then
					local score = (math.abs(md.hz - cur.hz) < 0.5 and 3 or 0) + (md.preferred and 1 or 0) + md.hz / 1000
					if not best or score > best then best, besti = score, i end
				end
			end
			resized(m, function()
				if besti then m.mode = besti - 1 end
				-- a scale it does not support falls back to 100 %
				local ok = false
				for _, s in ipairs(scales(m)) do if math.abs(s - m.scale) < 0.01 then ok = true end end
				if not ok then m.scale = 1 end
			end)
			build(); changed()
		end })
		-- Refresh Rate: this resolution's rates, fastest first
		local rates = {}
		for i, md in ipairs(m.modes or {}) do
			if md.w == cur.w and md.h == cur.h then rates[#rates + 1] = { i = i - 1, hz = md.hz } end
		end
		table.sort(rates, function(a, b) return a.hz > b.hz end)
		local rnm, rcur = {}, 0
		for k, r in ipairs(rates) do
			rnm[k] = hz_label(r.hz)
			if r.i == m.mode then rcur = k - 1 end
		end
		local function pick_rate(k)
			local r = rates[k + 1]
			if r then m.mode = r.i; build(); changed() end
		end
		if m.vrr_capable then
			local label = m.vrr and string.format("Variable (up to %.2f Hz)", cur.hz) or hz_label(cur.hz)
			add({ kind = 11, title = "Refresh Rate", label = label, on = expanded, act = function() expanded = not expanded; build() end })
			if expanded then
				add({ kind = 0, title = "Variable Refresh Rate", on = m.vrr == true, act = function() m.vrr = not m.vrr; build(); changed() end })
				add({ kind = 6, title = "Refresh Rate", label = rnm[rcur + 1], choices = rnm, cur = rcur, pick = pick_rate })
			end
		elseif #rates > 0 then
			add({ kind = 6, title = "Refresh Rate", label = rnm[rcur + 1], choices = rnm, cur = rcur, pick = pick_rate })
		end
		-- Scale: a toggle group up to five, a drop-down past that (MAX_SCALE_BUTTONS)
		local sc = scales(m)
		local snames, scur = {}, 0
		for k, s in ipairs(sc) do
			snames[k] = scale_label(s)
			if math.abs(s - (m.scale or 1)) < 0.01 then scur = k - 1 end
		end
		if #sc > 5 then
			add({ kind = 6, title = "Scale", label = snames[scur + 1], choices = snames, cur = scur, pick = function(k)
				resized(m, function() m.scale = sc[k + 1] end); build(); changed()
			end })
		elseif #sc > 1 then
			add({ kind = 8, title = "Scale", segs = snames, val = scur, seg = function(k)
				if sc[k + 1] then resized(m, function() m.scale = sc[k + 1] end); build(); changed() end
			end })
		end
	end

	local function fmt_time(hours)
		local h, m = hm(hours)
		local hh = h
		if not h24 then hh = h % 12; if hh == 0 then hh = 12 end end
		return string.format("%02d", hh), string.format("%02d", m), (h < 12) and "AM" or "PM"
	end

	build = function()
		local rows = {}
		local function add(r) rows[#rows + 1] = r end
		fact["dp.multi"] = #pending > 1
		fact["dp.arr"] = false
		if page == 0 then
			if #pending == 0 then
				add({ kind = 7, group = true, title = "Display Settings Disabled" })
			elseif #pending == 1 then
				monitor_rows(add, pending[1], true)
			else
				-- the arrangement, then a row per monitor (its number, its name)
				fact["dp.arr"] = true
				add({ kind = 12, group = true, height = 175 + 24 })
				-- Primary Display (cc-display-panel.blp primary_display_row):
				-- where the top bar, the taskbar and the dock go. Flamingo's own,
				-- not pleamar-wm's (it has no primary): kept at once in
				-- settings.conf and told to the shell (logic/prefs.luau mon.main)
				local pnames, pcur = {}, 0
				for i, m in ipairs(pending) do
					pnames[i] = string.format("%d  %s", i, m.ui or m.name)
					if m.name == primary then pcur = i - 1 end
				end
				add({ kind = 6, title = "Primary Display", sub = "Contains top bar and Activities", label = pnames[pcur + 1], choices = pnames, cur = pcur, pick = function(k)
					local m = pending[k + 1]
					if not m then return end
					primary = m.name
					run("python3", { CONF, "set", "primary_monitor", m.name }, function()
						pcall(sys.call, "say", "wm", "text prefs.primary " .. m.name)
					end)
					build()
				end })
				for i, m in ipairs(pending) do
					local ii = i
					add({ kind = 1, icon = 100 + i, title = m.ui or m.name, act = function()
						sel = ii
						page = 1
						text["st.sub_title"] = tr("Displays")
						fact["st.sub"] = true
						build()
					end })
				end
			end
			add({ kind = 1, group = true, icon = 30, title = "Night Light", label = nl.on and "On" or "Off", act = function()
				page = 2
				text["st.sub_title"] = tr("Night Light")
				fact["st.sub"] = true
				build()
			end })
			publish_monitors()
			LP.publish(rows, "")
			return
		elseif page == 1 then
			local m = pending[sel]
			if not m then page = 0; build(); return end
			-- the monitor's switch: pleamar-wm does not turn a monitor off from here
			add({ kind = 0, group = true, title = m.ui or m.name, on = true, sens = false })
			monitor_rows(add, m, true)
			LP.publish(rows, "")
			return
		elseif page == 2 then
			add({ kind = 0, group = true, title = "Night Light", on = nl.on, act = function()
				nl.on = not nl.on
				conf_set("night_light", nl.on and "1" or "0")
				build()
			end })
			if location then
				add({ kind = 6, title = "Schedule", sens = nl.on, label = nl.auto and "Sunset to Sunrise" or "Manual Schedule",
					choices = { "Sunset to Sunrise", "Manual Schedule" }, cur = nl.auto and 0 or 1, pick = function(k)
						nl.auto = k == 0
						conf_set("night_light_schedule_automatic", nl.auto and "1" or "0")
						build()
					end })
			end
			-- Times: sunset and sunrise while automatic (gsd's), else the manual ones
			local auto = nl.auto and location
			local from = (auto and sunset) or nl.from
			local to = (auto and sunrise) or nl.to
			local fh, fm, fap = fmt_time(from)
			local th, tm, tap = fmt_time(to)
			add({ kind = 10, title = "Times", height = 126, sens = nl.on, on = nl.on and not auto, val = h24 and 0 or 1,
				ta = fh, tb = fm, tc = th, td = tm, lo = h24 and "" or fap, hi = h24 and "" or tap })
			add({ kind = 13, title = "Color Temperature", height = 80, sens = nl.on, val = (4700 - nl.temp) / 3000 })
			LP.publish(rows, "Night light makes the screen color warmer. This can help to prevent eye strain and sleeplessness.")
			return
		end
	end

	-- ---- reading
	local function read_nl(then_)
		run("python3", { CONF, "get-all" }, function(out)
			local c = {}
			for k, v in (out or ""):gmatch("([%w_.]+)=([^\n]*)") do c[k] = v end
			nl.on = c["night_light"] == "1"
			nl.auto = c["night_light_schedule_automatic"] ~= "0"
			nl.from = tonumber(c["night_light_from"] or "") or 20
			nl.to = tonumber(c["night_light_to"] or "") or 6
			nl.temp = tonumber(c["night_light_temperature"] or "") or 2700
			primary = c["primary_monitor"] or ""
			if then_ then then_() end
		end)
		run("gsettings", { "get", "org.gnome.desktop.interface", "clock-format" }, function(out) h24 = not (out or ""):match("12h") end)
		run("gsettings", { "get", "org.gnome.system.location", "enabled" }, function(out, code)
			location = code ~= 0 or not (out or ""):match("false")
		end)
		run("python3", { TOOLS .. "sun.py" }, function(out)
			local ok, s = pcall(json.decode, out or "")
			if ok and type(s) == "table" then sunset, sunrise = s.sunset, s.sunrise end
			if page == 2 and here() then build() end
		end)
	end
	local function read(keep)
		run("python3", { TOOLS .. "displays.py", "list" }, function(out)
			local ok, l = pcall(json.decode, out or "")
			if not ok or type(l) ~= "table" then return end
			local was_dirty = fact["dp.dirty"] == true
			applied = l
			if not (keep and was_dirty) then
				pending = copy(applied)
				fact["dp.dirty"] = false
			end
			if here() then build() end
		end)
	end

	-- ---- what the scene says
	on("fact:st.page", function(p)
		if p == PG then page = 0; expanded = false; read_nl(function() read() end) end
	end)
	after(100, function() if here() then read_nl(function() read() end) end end)
	on("fact:st.sub", function(s) if not s and here() and page ~= 0 then page = 0; build() end end)
	-- a monitor plugged in or out, or the shell reverting: read again while
	-- nothing waits for Apply
	every(3000, function()
		if here() and not fact["dp.dirty"] and not fact["st.modal"] then
			run("python3", { TOOLS .. "displays.py", "list" }, function(out)
				local ok, l = pcall(json.decode, out or "")
				if ok and type(l) == "table" and not same(l, applied) then
					applied = l; pending = copy(l)
					if here() then build() end
				end
			end)
		end
	end)

	on("dp.cancel", function()
		pending = copy(applied)
		fact["dp.dirty"] = false
		build()
	end)
	on("dp.apply", function()
		local want = {}
		for _, m in ipairs(pending) do
			want[#want + 1] = { name = m.name, enabled = true, mode = m.mode, x = m.x, y = m.y, transform = m.transform, scale = m.scale, vrr = m.vrr == true }
		end
		run("python3", { TOOLS .. "displays.py", "apply", json.encode(want) }, function(out, code)
			if code == 0 then
				fact["dp.dirty"] = false
				-- the shell asks whether to keep them (and reverts after 20 s)
				pcall(sys.call, "say", "wm", "emit dc.ask")
				after(300, function() read() end)
			else
				log("displays: apply:", out)
				fact["dp.ok"] = false
			end
		end)
	end)

	-- the arrangement: a monitor dropped (the scene says by how much, in the
	-- monitors' own units); it snaps to touch another, as cc-display-arrangement does
	on("dp.drop", function(i)
		i = (tonumber(i) or -1) + 1
		local m = pending[i]
		if not m then return end
		local nx = m.x + (tonumber(fact["dp.ddx"]) or 0)
		local ny = m.y + (tonumber(fact["dp.ddy"]) or 0)
		local w, h = logical(m)
		local best, bx, by
		local function overlaps(x, y)
			for j, o in ipairs(pending) do
				if j ~= i then
					local ow, oh = logical(o)
					if x < o.x + ow and x + w > o.x and y < o.y + oh and y + h > o.y then return true end
				end
			end
			return false
		end
		local function try(x, y)
			if overlaps(x, y) then return end
			local d = (x - nx) ^ 2 + (y - ny) ^ 2
			if not best or d < best then best, bx, by = d, x, y end
		end
		for j, o in ipairs(pending) do
			if j ~= i then
				local ow, oh = logical(o)
				-- beside it (left, right), the edges lined up if close
				local function ys()
					local y = math.max(o.y - h + 1, math.min(ny, o.y + oh - 1))
					local list = { y }
					for _, a in ipairs({ o.y, o.y + oh - h, o.y + (oh - h) / 2 }) do
						if math.abs(a - ny) < 0.1 * h then list[#list + 1] = a end
					end
					return list
				end
				local function xs()
					local x = math.max(o.x - w + 1, math.min(nx, o.x + ow - 1))
					local list = { x }
					for _, a in ipairs({ o.x, o.x + ow - w, o.x + (ow - w) / 2 }) do
						if math.abs(a - nx) < 0.1 * w then list[#list + 1] = a end
					end
					return list
				end
				for _, y in ipairs(ys()) do try(o.x - w, y); try(o.x + ow, y) end
				for _, x in ipairs(xs()) do try(x, o.y - h); try(x, o.y + oh) end
			end
		end
		if bx then m.x, m.y = math.floor(bx + 0.5), math.floor(by + 0.5) end
		-- the top left at 0, 0
		local mx, my = 1e9, 1e9
		for _, o in ipairs(pending) do mx = math.min(mx, o.x); my = math.min(my, o.y) end
		for _, o in ipairs(pending) do o.x = o.x - mx; o.y = o.y - my end
		build(); changed()
	end)

	-- Night Light's Times: the spin buttons and AM / PM (k: 0-4 From, 5-9 To:
	-- hour up, hour down, minute up, minute down, AM/PM)
	on("dp.time", function(k)
		k = tonumber(k) or 0
		local key = k < 5 and "night_light_from" or "night_light_to"
		local v = k < 5 and nl.from or nl.to
		local q = k % 5
		local h, m = hm(v)
		if q == 0 then h = (h + 1) % 24 elseif q == 1 then h = (h + 23) % 24
		elseif q == 2 then m = (m + 1) % 60 elseif q == 3 then m = (m + 59) % 60
		else h = (h + 12) % 24 end
		v = h + m / 60
		if k < 5 then nl.from = v else nl.to = v end
		conf_set(key, string.format("%.4f", v))
		build()
	end)
	on("dp.temp", function(x)
		-- the scale is inverted: 4700 K at its start, 1700 K at its end; steps of 100
		local t = 4700 - (tonumber(x) or 0) / 999 * 3000
		nl.temp = math.floor(t / 100 + 0.5) * 100
		-- the shell shows it for a moment, even outside the schedule
		conf_set("night_light_temperature", tostring(nl.temp), function() pcall(sys.call, "say", "wm", "emit nl.preview") end)
		build()
	end)
end
