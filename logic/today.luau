-- The redesigned date menu's left side and world clocks (not with Legacy
-- Flyouts): tools/today.py reads GNOME's own sources (gnome-shell's weather
-- location, its world clocks, Evolution Data Server) and Open-Meteo. Asked
-- at start, every ten minutes, each time the date menu opens and at each
-- minute while it is open (the clocks' times).
local MONTHS = { "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec" }

-- an event's day as the clock says one ("Jan 4", "4. Jan."): logic/clock.luau
local function short(iso)
	local m, d = iso:match("^%d+%-(%d+)%-(%d+)$")
	if not m then return iso end
	local v = { b = tr(MONTHS[tonumber(m)] or ""), e = tostring(tonumber(d)) }
	return (tr("{b} {e}"):gsub("{(%a)}", function(k) return v[k] end))
end

return function()
	local home = sys.ask("env", "HOME") or ""
	local TOOL = home .. "/.config/pleamar/wm/tools/today.py"
	local STORE = home .. "/.config/pleamar/wm/tools/store.py"
	-- (each answer applied only if no newer question was asked since: a day
	-- chosen does not wait for the refresh the menu's opening started)
	local gen = 0
	local wexec = ""
	local cexec = ""                    -- GNOME Calendar's command (its .desktop's Exec)
	local evids = {}                    -- each event's id there (gcal-event.c: source:uid[:rid])
	local wstate = ""
	-- the day chosen in the calendar ("" today, else YYYY-MM-DD: its events
	-- and forecast; dm.day from parts/datemenu/datemenu.plm)
	local day = ""
	local read
	read = function()
		if fact["ui.legacy"] == true then return end
		gen = gen + 1
		local mine = gen
		local asked = day
		local args = { TOOL }
		if asked ~= "" then args[2] = asked end
		run("python3", args, function(out, code)
			if code ~= 0 or mine ~= gen or asked ~= day then return end
			local wx, evok = false, false
			local ws, store = "", false
			local clocks, evs, ids = {}, {}, {}
			for line in (out or ""):gmatch("[^\n]+") do
				local k, v = line:match("^([%w_.]+)=(.*)$")
				if k == "wx" then wx = v == "1"
				elseif k == "wx.state" then ws = v
				elseif k == "wx.store" then store = v == "1"
				elseif k == "wx.exec" then wexec = v
				elseif k == "wx.place" then text["td.place"] = v
				elseif k == "wx.temp" then text["td.temp"] = v
				elseif k == "wx.cond" then text["td.cond"] = v
				elseif k == "wx.range" then text["td.range"] = v
				elseif k == "wx.icon" then fact["td.wicon"] = tonumber(v) or 4
				elseif k == "ev.ok" then evok = true
				elseif k == "clock" then
					local n, t, o = v:match("^([^|]*)|([^|]*)|(.*)$")
					if n then clocks[#clocks + 1] = { name = n, time = t, off = o } end
				elseif k == "ev.exec" then cexec = v
				elseif k == "event" then
					local t, d, s, u = v:match("^([^|]*)|([^|]*)|([^|]*)|(.*)$")
					if t then
						evs[#evs + 1] = { time = (t == "All Day" and tr("All Day") or t) .. " · " .. short(d), title = s }
						ids[#evs] = u
					end
				end
			end
			-- the card: the weather (1), choose a place (2), ask for GNOME
			-- Weather (3; 4 with no app store to get it from)
			if ws == "data" and not wx then ws = "" end
			wstate = ws
			fact["td.ws"] = (ws == "data" and 1) or (ws == "setup" and 2) or (ws == "install" and (store and 3 or 4)) or 0
			fact["td.wx"] = ws ~= ""
			fact["td.evok"] = evok
			-- (a chosen day's answer has no clocks: they stay as they are)
			if asked == "" then model["tdclk"] = clocks end
			model["tdev"] = evs
			evids = ids
		end)
	end
	-- the card pressed: GNOME Weather (dateMenu.js WeatherSection opens it),
	-- or its page in the app store
	on("td.wgo", function()
		if wstate == "install" then
			pcall(sys.call, "apps.launch", "python3 " .. STORE .. " details org.gnome.Weather")
		elseif wexec ~= "" then
			pcall(sys.call, "apps.launch", wexec)
		end
		fact["menu.open"] = "none"
	end)
	-- an event pressed: GNOME Calendar, open on it (gnome-calendar --uuid);
	-- with no id, on its day (--date)
	on("td.evgo", function(i)
		i = (tonumber(i) or -1) + 1
		if cexec == "" then return end
		local q = function(s) return "'" .. tostring(s):gsub("'", "'\\''") .. "'" end
		local u = evids[i] or ""
		local cmd = cexec .. (u ~= "" and (" --uuid " .. q(u)) or (day ~= "" and (" --date " .. q(day)) or ""))
		pcall(sys.call, "apps.launch", cmd)
		fact["menu.open"] = "none"
	end)
	after(4000, read)
	every(600000, read)
	local open = false
	on("fact:menu.open", function(v)
		local was = open
		open = tostring(v) == "date"
		if open then read()
		elseif was and day ~= "" then day = ""; read() end
	end)
	on("dm.day", function(n)
		n = math.floor(tonumber(n) or 0)
		local d = ""
		if n > 0 then d = string.format("%04d-%02d-%02d", math.floor(n / 10000), math.floor(n / 100) % 100, n % 100) end
		if d ~= day then day = d; read() end
	end)
	every(60000, function() if open then read() end end)
end
