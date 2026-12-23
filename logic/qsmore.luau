-- The rest of GNOME's quick settings (parts/quicksettings/quicksettings.plm):
-- Power Mode (power-profiles-daemon), Night Light, Keyboard (UPower's
-- keyboard backlight), Airplane Mode (rfkill), and the sound devices' menus.
-- tools/qs-system.py speaks D-Bus for the first three.
return function(bus)
	local home = sys.ask("env", "HOME") or ""
	local TOOL = home .. "/.config/pleamar/wm/tools/qs-system.py"
	local CONF = home .. "/.config/pleamar/wm/tools/flamingo-conf.py"
	local function call(...) pcall(sys.call, ...) end

	---------------------------------------------------------------- Power Mode
	local PP = { [0] = "performance", "balanced", "power-saver" }
	local last = "power-saver"      -- powerProfiles.js: last-selected-power-profile
	local function pp_read()
		run("python3", { TOOL, "pp-get" }, function(out)
			local active, list = (out or ""):match("^(%S+)%s+(%S+)")
			if not active then fact["pp.has"] = false; return end
			fact["pp.has"] = true
			fact["pp.perf"] = (list or ""):find("performance", 1, true) ~= nil
			for k, n in pairs(PP) do if n == active then fact["pp.cur"] = k end end
			if active ~= "balanced" then last = active end
		end)
	end
	pp_read()
	every(60000, pp_read)
	on("qs.pp_pick", function(k)
		local n = PP[tonumber(k) or 1]
		if n then
			if n ~= "balanced" then last = n end
			run("python3", { TOOL, "pp-set", n }, function() pp_read() end)
		end
	end)
	-- the toggle: Balanced, or back to the last other one
	on("qs.pp_toggle", function()
		local n = (tonumber(fact["pp.cur"]) ~= 1) and "balanced" or last
		run("python3", { TOOL, "pp-set", n }, function() pp_read() end)
	end)

	---------------------------------------------------------------- Night Light
	-- a colour temperature in kelvin as the white it gives (Tanner Helland's
	-- fit of the blackbody colours, as colour temperature tools use)
	local function kelvin(k)
		local t = k / 100
		local r, g, b
		if t <= 66 then r = 255 else r = 329.698727446 * ((t - 60) ^ -0.1332047592) end
		if t <= 66 then g = 99.4708025861 * math.log(t) - 161.1195681661 else g = 288.1221695283 * ((t - 60) ^ -0.0755148492) end
		if t >= 66 then b = 255 elseif t <= 19 then b = 0 else b = 138.5177312231 * math.log(t - 10) - 305.0447927307 end
		local function c(x) return math.max(0, math.min(255, x)) / 255 end
		return c(r), c(g), c(b)
	end
	local temp = 2700
	-- Flamingo Desktop: the monitors' own gamma (tools/gamma.py, which fades
	-- it over 2 s), so the pointer warms too: pleamar-wm draws it over the
	-- scene's colour (parts/nightlight.plm), which then stays off (nl.ext).
	-- If the gamma is another program's, or the tool is gone, that colour
	-- again. (Flamingo Plasma: KWin's own, bus.night_set.)
	local gamma, gamma_sent, gamma_tries = nil, "", 0
	local function gamma_push()
		if not gamma then return end
		local k = (fact["nl.act"] == true) and (tonumber(fact["nl.k"]) or 0) or 0
		local function m(c) return 1 + ((tonumber(c) or 1) - 1) * k end
		local line = string.format("%.4f %.4f %.4f\n", m(fact["nl.r"]), m(fact["nl.g"]), m(fact["nl.b"]))
		if line ~= gamma_sent then
			gamma_sent = line
			pcall(write, gamma, line)
		end
	end
	local function gamma_start()
		if bus and bus.night_set then return end
		gamma_tries = gamma_tries + 1
		local ok, id = pcall(spawn, "python3", { home .. "/.config/pleamar/wm/tools/gamma.py", "run" }, function(line)
			if (line or ""):match("^ok") then
				fact["nl.ext"] = true
				gamma_sent = ""
				gamma_push()
			elseif (line or ""):match("^failed") then
				log("night light: " .. line .. ": drawn over the shell instead")
				fact["nl.ext"] = false
			end
		end, function()
			gamma = nil
			fact["nl.ext"] = false
			-- (again, a few times: a compositor that came back)
			if gamma_tries < 4 then after(5000, gamma_start) end
		end, { stdin = "open" })
		if ok then gamma = id end
	end
	local function set_colour()
		local r, g, b = kelvin(temp)
		fact["nl.r"] = r; fact["nl.g"] = g; fact["nl.b"] = b
	end
	-- the schedule (gsd-night-light.c): Sunset to Sunrise (sun.py, from the
	-- time zone's place; only while location services are on, as gsd needs
	-- them) or the manual hours; active from an hour before "from" until
	-- "to", easing in over that hour and out over the hour before "to"
	local nlc = { auto = true, from = 20, to = 6, loc = false }
	local sunset, sunrise, sun_day = nil, nil, nil
	local function between(x, a, b)
		a = a % 24; b = b % 24
		if a == b then return false end
		if a < b then return x >= a and x < b end
		return x >= a or x < b
	end
	local previewing = false     -- Settings' temperature being dragged: shown at full for a moment
	local function nl_check()
		-- (Flamingo Plasma: KWin's own, logic/litewin.luau)
		if bus and bus.night_set then return end
		local t = os.date("*t")
		local now = t.hour + t.min / 60 + t.sec / 3600
		local a, b = nlc.from, nlc.to
		if nlc.auto and nlc.loc and sunset and sunrise then a, b = sunset, sunrise end
		local span = (b - a) % 24
		local smear = math.min(1, span, 24 - span)
		local k = 0
		if fact["nl.on"] == true and between(now, a - smear, b) then
			k = 1
			if smear >= 0.01 then
				if between(now, a - smear, a) then k = 1 - (((a - now) % 24) / smear)
				elseif between(now, b - smear, b) then k = ((b - now) % 24) / smear end
			end
		end
		if previewing then k = 1 end
		fact["nl.k"] = math.max(0, math.min(1, k))
		fact["nl.act"] = k > 0
		gamma_push()
		-- a new day: today's sunset and sunrise
		if sun_day ~= t.yday then
			sun_day = t.yday
			run("python3", { home .. "/.config/pleamar/wm/tools/sun.py" }, function(out)
				local ok, sv = pcall(json.decode, out or "")
				if ok and type(sv) == "table" then sunset, sunrise = sv.sunset, sv.sunrise end
			end)
		end
	end
	local function nl_read()
		run("python3", { CONF, "get-all" }, function(out)
			local c = {}
			for k, v in (out or ""):gmatch("([%w_.]+)=([^\n]*)") do c[k] = v end
			temp = tonumber(c["night_light_temperature"] or "") or 2700
			set_colour()
			if not (bus and bus.night_set) then fact["nl.on"] = c["night_light"] == "1" end
			nlc.auto = c["night_light_schedule_automatic"] ~= "0"
			nlc.from = tonumber(c["night_light_from"] or "") or 20
			nlc.to = tonumber(c["night_light_to"] or "") or 6
			nl_check()
		end)
		run("gsettings", { "get", "org.gnome.system.location", "enabled" }, function(out, code)
			nlc.loc = code == 0 and (out or ""):match("true") ~= nil
			nl_check()
		end)
	end
	gamma_start()
	nl_read()
	on("nl.reload", nl_read)
	local preview_n = 0
	on("nl.preview", function()
		preview_n = preview_n + 1
		local mine = preview_n
		previewing = true
		nl_read()
		after(2500, function()
			if mine ~= preview_n then return end
			previewing = false
			nl_check()
		end)
	end)
	every(30000, nl_check)
	on("qs.nl_toggle", function()
		local on = not (fact["nl.on"] == true)
		fact["nl.on"] = on
		if bus and bus.night_set then bus.night_set(on) return end
		nl_check()
		run("python3", { CONF, "set", "night_light", on and "1" or "0" }, function() end)
	end)

	---------------------------------------------------------------- Keyboard
	local kb_max, kb_saved = 3, 3
	local function kb_read()
		run("python3", { TOOL, "kbd-get" }, function(out)
			local lv, mx = (out or ""):match("^(%d+)%s+(%d+)")
			if not lv then fact["kbl.has"] = false; return end
			lv, mx = tonumber(lv), tonumber(mx)
			kb_max = mx
			fact["kbl.has"] = true
			fact["kbl.max"] = mx
			fact["kbl.v"] = lv / mx
			if lv > 0 then kb_saved = lv end
		end)
	end
	kb_read()
	every(60000, kb_read)
	on("qs.kb_set", function(lv)
		lv = tonumber(lv) or 0
		if lv > 0 then kb_saved = lv end
		run("python3", { TOOL, "kbd-set", tostring(lv) }, function() end)
	end)
	-- the toggle: off, or back to the last level it had
	on("qs.kb_toggle", function()
		local lv = ((tonumber(fact["kbl.v"]) or 0) > 0) and 0 or kb_saved
		fact["kbl.v"] = lv / kb_max
		run("python3", { TOOL, "kbd-set", tostring(lv) }, function() kb_read() end)
	end)

	---------------------------------------------------------------- Airplane Mode
	local function air_read()
		run("python3", { TOOL, "air-get" }, function(out)
			out = out or ""
			fact["air.on"] = out:match("^1") ~= nil
			fact["air.has"] = out:match("^none") == nil and out:match("^[01]") ~= nil
		end)
	end
	air_read()
	every(60000, air_read)
	-- (looked at slowly, as the top bar shows them: each look starts python3;
	-- and again whenever Quick Settings opens, where they are shown)
	on("fact:menu.open", function()
		if fact["menu.open"] == "quick" then pp_read(); kb_read(); air_read() end
	end)
	on("qs.air_toggle", function()
		local on = not (fact["air.on"] == true)
		run("python3", { TOOL, "air-set", on and "on" or "off" }, function() air_read() end)
	end)

	---------------------------------------------------------------- The media card (redesigned flyouts)
	local mw = nil                       -- tools/media-watch.py, while it runs
	local function mw_say(cmd) if mw then pcall(write, mw, cmd .. "\n") end end
	on("qs.mp_btn", function(k)
		k = tonumber(k)
		if k == 0 then call("media.previous") elseif k == 1 then call("media.toggle") elseif k == 2 then call("media.next")
		elseif k == 3 then mw_say("raise")
		elseif k == 4 then mw_say("shuffle") elseif k == 5 then mw_say("loop") end
	end)
	-- the bar's music player's volume (parts/topbar/barplayer.plm): the
	-- player's own sound stream when the mixer has one of its names (every
	-- player has one while it plays), else its MPRIS Volume when it has one;
	-- mp_vol_update is filled in with the mixer, further down
	local mp_names, mp_vol, mp_stream = {}, nil, nil
	local mp_vol_update = function() end
	on("qs.mp_vol", function(v)
		v = math.clamp((tonumber(v) or 0) / 1000, 0, 1)
		if mp_stream then call("audio.app_volume", mp_stream.id, v)
		else mw_say("volume " .. string.format("%.3f", v)) end
	end)
	-- the bar dragged and let go: the song to there (thousandths of it)
	on("qs.mp_seek", function(v)
		v = tonumber(v)
		if v then mw_say("seek " .. string.format("%.4f", v / 1000)) end
	end)
	-- the cover pressed: the player's window brought forward, found by the
	-- names media-watch gives (its DesktopEntry, its bus name)
	local function app_is(app, names)
		app = string.lower(app or "")
		if app == "" then return false end
		for _, n in ipairs(names) do
			if app == n or app:sub(-(#n + 1)) == "." .. n then return true end
		end
		return false
	end
	local raises = 0
	local function bring(names)
		if bus and bus.changed then
			-- (Flamingo Lite: its windows are logic/litewin.luau's)
			raises += 1
			text["qs.mraise"] = tostring(raises) .. "|" .. table.concat(names, ",")
			bus.changed("text:qs.mraise")
			return
		end
		for i = 0, 15 do
			local ok, open = pcall(function() return fact["win." .. i .. ".open"] end)
			local ok2, app = pcall(function() return text["win." .. i .. ".app"] end)
			if ok and open == true and ok2 and app_is(app, names) then fact["st.raise"] = i return end
		end
	end
	-- what the media service misses (tools/media-watch.py): whether a player
	-- has anything to show (Spotify open and stopped has no title: the card
	-- hides), and a cover from the web (Spotify's), fetched into the cache
	local MW = home .. "/.config/pleamar/wm/tools/media-watch.py"
	-- Settings › Advanced Layout Settings › Excluded Programs
	on("text:qs.mexcl", function() mw_say("exclude " .. (text["qs.mexcl"] or "-")) end)
	local chosen = ""
	local function mw_line(line)
		local ok, v = pcall(json.decode, line or "")
		if not ok or type(v) ~= "table" then return end
		if type(v.focus) == "table" then bring(v.focus) return end
		if type(v.pos) == "number" then
			-- where the song is (the card's progress: MPRIS's, asked again
			-- when Quick Settings opens; the scene carries it on from there)
			fact["qs.mpos"] = v.pos
			fact["qs.mlen"] = tonumber(v.len) or 0
			fact["qs.mrate"] = tonumber(v.rate) or 1
			fact["qs.mplay"] = v.playing == true
			fact["qs.mposk"] = (tonumber(fact["qs.mposk"]) or 0) + 1
			fact["qs.mpos_ok"] = true
			return
		end
		fact["qs.mok"] = v.ok == true
		-- (while a program left out has a player too, pleamar's service is
		-- kept on the one shown, which it would not pick by itself)
		if type(v.choose) == "string" and v.choose ~= chosen then
			chosen = v.choose
			call("media.choose", chosen)
		end
		local art = type(v.art) == "string" and v.art or ""
		if art ~= "" then text["qs.mart"] = art end
		fact["qs.mart_ok"] = art ~= ""
		-- Shuffle and Repeat, where the player has them (null: not)
		fact["qs.msh_ok"] = type(v.shuffle) == "boolean"
		fact["qs.msh"] = v.shuffle == true
		local LOOP = { None = 0, Playlist = 1, Track = 2 }
		fact["qs.mloop_ok"] = LOOP[v.loop] ~= nil
		fact["qs.mloop"] = LOOP[v.loop] or 0
		mp_vol = tonumber(v.vol)
		mp_names = type(v.names) == "table" and v.names or {}
		mp_vol_update()
	end
	local function mw_start()
		local ok, id = pcall(spawn, "python3", { MW }, mw_line, function(_, code)
			-- (gone: the card as the media service has it; tried again later)
			mw = nil
			fact["qs.mpos_ok"] = false
			fact["qs.mok"] = true
			fact["qs.mart_ok"] = false
			if code ~= 0 then after(30000, mw_start) end
		end, { stdin = "open" })
		if ok then mw = id end
	end
	on("fact:menu.open", function()
		if fact["menu.open"] == "quick" or fact["menu.open"] == "media" then mw_say("pos") end
	end)
	mw_start()

	---------------------------------------------------------------- Edit mode (redesigned flyouts)
	-- which toggles are hidden: settings.conf qs_hidden, a comma list of names
	local HID = { [0] = "net", "bt", "pp", "nl", "dark", "dnd", "kb", "air", "tile", "shot", "rec", "clip", "gm", "pomo", "pick", "caf" }
	local hidden = {}
	-- and their order (edit mode's drag): settings.conf qs_order
	local order = {}
	for k = 0, #HID do order[k + 1] = HID[k] end
	local function rank(n) for i, m in ipairs(order) do if m == n then return i end end end
	local function hid_show()
		for _, n in pairs(HID) do fact["qh." .. n] = hidden[n] == true end
		for i, n in ipairs(order) do fact["qo." .. n] = i - 1 end
	end
	local function save()
		local l = {}
		for k = 0, #HID do if hidden[HID[k]] then l[#l + 1] = HID[k] end end
		run("python3", { CONF, "set", "qs_hidden", table.concat(l, ",") }, function() end)
		run("python3", { CONF, "set", "qs_order", table.concat(order, ",") }, function() end)
	end
	run("python3", { CONF, "get-all" }, function(out, code)
		if code ~= 0 then return end
		local v = (out or ""):match("qs_hidden=([^\n]*)") or ""
		for n in v:gmatch("[%w_]+") do hidden[n] = true end
		-- the saved order, then any toggle it does not name, in GNOME's order
		local o = (out or ""):match("qs_order=([^\n]*)") or ""
		local seen, l = {}, {}
		for n in o:gmatch("[%w_]+") do
			for k = 0, #HID do if HID[k] == n and not seen[n] then seen[n] = true; l[#l + 1] = n end end
		end
		for k = 0, #HID do if not seen[HID[k]] then l[#l + 1] = HID[k] end end
		order = l
		hid_show()
	end)
	on("qs.hide_t", function(i)
		local n = HID[tonumber(i) or -1]
		if not n then return end
		hidden[n] = not hidden[n] or nil
		hid_show()
		save()
	end)
	-- a toggle let go in edit mode: on another (it takes that one's place),
	-- or on an empty place (the end); in the grid it is shown, in Inactive hidden
	on("qs.move", function(c)
		c = tonumber(c) or -1
		local n = HID[math.floor(c / 1000)]
		if not n then return end
		local area = math.floor((c % 1000) / 100)
		local t = HID[(c % 100) - 1]
		local was = hidden[n] == true
		hidden[n] = (area == 1) or nil
		if t ~= n then
			local from = rank(n)
			table.remove(order, from)
			if t then
				local to = rank(t)
				-- moving later, it goes after the one it was dropped on; earlier, before
				if from <= to and (area == 1) == was then to = to + 1 end
				table.insert(order, to, n)
			else
				table.insert(order, n)
			end
		end
		hid_show()
		save()
	end)

	---------------------------------------------------------------- Sound devices
	local outs, ins, mixer = {}, {}, {}
	sys.watch("audio", function(a)
		local function list(src, into)
			local rows = {}
			for i, d in ipairs(src or {}) do into[i] = d; rows[i] = { name = d.name or "", cur = d.default == true } end
			for i = #rows + 1, #into do into[i] = nil end
			return rows
		end
		if a.outputs then model["qsouts"] = list(a.outputs, outs) end
		if a.inputs then model["qsins"] = list(a.inputs, ins) end
		-- the mixer (the redesigned volume menu): what is playing, one per stream
		if a.apps then
			local rows = {}
			for i, s in ipairs(a.apps) do
				if i > 8 then break end
				mixer[i] = s
				rows[i] = { name = (s.name ~= nil and s.name ~= "") and s.name or (s.binary or "Unknown"),
					icon = s.icon or "", noicon = (s.icon == nil or s.icon == ""), vol = tonumber(s.volume) or 0, muted = s.muted == true }
			end
			for i = #rows + 1, #mixer do mixer[i] = nil end
			model["qsapps"] = rows
			mp_vol_update()
		end
	end)
	-- (the bar's music player: its stream among them, by a name it goes by)
	mp_vol_update = function()
		mp_stream = nil
		for _, s in ipairs(mixer) do
			local b, n = string.lower(s.binary or ""), string.lower(s.name or "")
			for _, w in ipairs(mp_names) do
				if w ~= "" and (b == w or n == w or string.find(n, w, 1, true) ~= nil) then mp_stream = s break end
			end
			if mp_stream then break end
		end
		if mp_stream then
			fact["qs.mvol_ok"] = true
			fact["qs.mvol"] = mp_stream.muted == true and 0 or (tonumber(mp_stream.volume) or 0)
		elseif mp_vol then
			fact["qs.mvol_ok"] = true
			fact["qs.mvol"] = mp_vol
		else
			fact["qs.mvol_ok"] = false
		end
	end
	-- an app's volume: index + value (0 … 0.999); mute: the index
	on("qs.app_vol", function(v)
		v = tonumber(v) or -1
		local i = math.floor(v)
		local s = mixer[i + 1]
		if s then call("audio.app_volume", s.id, math.min(v - i, 0.999) / 0.999) end
	end)
	on("qs.app_mute", function(i)
		local s = mixer[(tonumber(i) or -1) + 1]
		if s then call("audio.app_mute", s.id) end
	end)
	on("qs.out_pick", function(i) local d = outs[(tonumber(i) or -1) + 1]; if d then call("audio.default", d.id) end end)
	on("qs.in_pick", function(i) local d = ins[(tonumber(i) or -1) + 1]; if d then call("audio.default", d.id) end end)
end
