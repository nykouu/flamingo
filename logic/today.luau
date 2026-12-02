-- The redesigned date menu's left side and world clocks (not with Legacy
-- Flyouts): tools/today.py reads GNOME's own sources (gnome-shell's weather
-- location, its world clocks, Evolution Data Server) and Open-Meteo. Asked
-- at start, every ten minutes, each time the date menu opens and at each
-- minute while it is open (the clocks' times).
return function()
	local home = sys.ask("env", "HOME") or ""
	local TOOL = home .. "/.config/pleamar/wm/tools/today.py"
	local busy = false
	local function read()
		if busy or fact["ui.legacy"] == true then return end
		busy = true
		run("python3", { TOOL }, function(out, code)
			busy = false
			if code ~= 0 then return end
			local wx, evok = false, false
			local clocks, evs = {}, {}
			for line in (out or ""):gmatch("[^\n]+") do
				local k, v = line:match("^([%w_.]+)=(.*)$")
				if k == "wx" then wx = v == "1"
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
			fact["td.wx"] = wx
			fact["td.evok"] = evok
			model["tdclk"] = clocks
			model["tdev"] = evs
		end)
	end
	after(4000, read)
	every(600000, read)
	local open = false
	on("fact:menu.open", function(v)
		open = tostring(v) == "date"
		if open then read() end
	end)
	every(60000, function() if open then read() end end)
end
