-- Appearance › Style › Switch Automatically (settings.conf auto_style, the
-- scene's ui.autostyle): the style light by day and dark from sunset to
-- sunrise, today's as Night Light works them out (tools/sun.py, from the
-- time zone's place). It acts when the day turns (and once at login): the
-- way Quick Settings' Dark Style does (qs.dark: GNOME's style or a palette
-- theme's other variant, with its picture laid over the change). Switched
-- by hand in between, it stays so until the next sunset or sunrise.
return function(bus)
	local home = sys.ask("env", "HOME") or ""
	local SUN = home .. "/.config/pleamar/wm/tools/sun.py"
	local CONF = home .. "/.config/pleamar/wm/tools/flamingo-conf.py"
	local sunset, sunrise, sun_day = 19, 7, nil
	local phase = nil            -- the part of the day last acted on
	local function between(x, a, b)
		a = a % 24; b = b % 24
		if a == b then return false end
		if a < b then return x >= a and x < b end
		return x >= a or x < b
	end
	local function dark_now()
		if fact["th.on"] == true then return fact["th.dark"] == true end
		-- (an enum fact can read back as its place: system light dark default)
		local s = fact["style"]
		return s == "dark" or tonumber(s) == 2
	end
	local function check()
		local t = os.date("*t")
		if sun_day ~= t.yday then
			sun_day = t.yday
			run("python3", { SUN }, function(out)
				local ok, sv = pcall(json.decode, out or "")
				if ok and type(sv) == "table" and tonumber(sv.sunset) and tonumber(sv.sunrise) then
					sunset, sunrise = tonumber(sv.sunset), tonumber(sv.sunrise)
				end
				check()
			end)
			return
		end
		if fact["ui.autostyle"] ~= true then phase = nil return end
		local now = t.hour + t.min / 60
		local night = between(now, sunset, sunrise)
		local want = night and "night" or "day"
		if want == phase then return end
		phase = want
		if dark_now() ~= night then emit("qs.dark") end
	end
	-- (settings.conf at login; the style and theme are read by then)
	run("python3", { CONF, "get-all" }, function(out)
		for k, v in (out or ""):gmatch("([%w_.]+)=([^\n]*)") do
			if k == "auto_style" then fact["ui.autostyle"] = v == "1" end
		end
		after(8000, check)
	end)
	on("fact:ui.autostyle", function() phase = nil; check() end)
	every(60000, check)
end
