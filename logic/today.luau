-- The redesigned date menu's left side and world clocks (not with Legacy
-- Flyouts): tools/today.py reads GNOME's own sources (gnome-shell's weather
-- location, its world clocks, Evolution Data Server) and Open-Meteo. Asked
-- at start, every ten minutes, each time the date menu opens and at each
-- minute while it is open (the clocks' times).
return function()
	local home = sys.ask("env", "HOME") or ""
	local TOOL = home .. "/.config/pleamar/wm/tools/today.py"
	local STORE = home .. "/.config/pleamar/wm/tools/store.py"
	local busy = false
	local wexec = ""
	local wstate = ""
	local function read()
		if busy or fact["ui.legacy"] == true then return end
		busy = true
		run("python3", { TOOL }, function(out, code)
			busy = false
			if code ~= 0 then return end
			local wx, evok = false, false
			local ws, store = "", false
			local clocks, evs = {}, {}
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
				elseif k == "event" then
					local t, s = v:match("^([^|]*)|(.*)$")
					if t then evs[#evs + 1] = { time = t, title = s } end
				end
			end
			-- the card: the weather (1), choose a place (2), ask for GNOME
			-- Weather (3; 4 with no app store to get it from)
			if ws == "data" and not wx then ws = "" end
			wstate = ws
			fact["td.ws"] = (ws == "data" and 1) or (ws == "setup" and 2) or (ws == "install" and (store and 3 or 4)) or 0
			fact["td.wx"] = ws ~= ""
			fact["td.evok"] = evok
			model["tdclk"] = clocks
			model["tdev"] = evs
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
	after(4000, read)
	every(600000, read)
	local open = false
	on("fact:menu.open", function(v)
		open = tostring(v) == "date"
		if open then read() end
	end)
	every(60000, function() if open then read() end end)
end
