-- The top bar's clock text, as GNOME's wall clock writes it
-- (gnome-desktop libgnome-desktop/gnome-wall-clock.c):
--   24h, date, no weekday (GNOME's defaults):  "%b %-e_%R"   -> "Nov 27 21:58"
-- where "_" becomes an EN SPACE (U+2002). The other combinations of
-- clock-format / show-weekday / show-date / show-seconds are the same file's
-- formats, so Flamingo Settings can switch them.
--
-- Usage from a scene's logic:  require("logic/clock")({ weekday = false, date = true, h24 = true, seconds = false })

local MONTHS = { "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec" }
local DAYS = { "Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat" }

-- In the user's language (lang/*.plm): the names, and where the day goes
local function L(x) local ok, v = pcall(tr, x); return ok and v or x end
local function fill(t, v) return (L(t):gsub("{(%a+)}", function(k) return v[k] or "" end)) end
local ENSPACE = "\u{2002}"

local function two(n)
	return string.format("%02d", n)
end

local function clock(c, opt)
	local time
	if opt.h24 then
		time = two(c.hour) .. ":" .. two(c.minute)
		if opt.seconds then time = time .. ":" .. two(c.second or 0) end
	else
		-- %l:%M %p: the hour space-padded to two characters
		local h = c.hour % 12
		if h == 0 then h = 12 end
		time = string.format("%2d", h) .. ":" .. two(c.minute)
		if opt.seconds then time = time .. ":" .. two(c.second or 0) end
		time = time .. " " .. (c.hour < 12 and "AM" or "PM")
	end
	return time
end

-- Date & Time › Short Date (settings.conf clock_short_date; not set: with the
-- taskbar's two-line clock only, as Windows 11's): the locale's own short date (LC_TIME
-- d_fmt: "%m/%d/%Y" in the US, "%d.%m.%Y" in Germany)
local function short_date(c, fmt, weekday)
	local y = c.year or 0
	local v = { d = two(c.day), e = tostring(c.day), m = two(c.month), Y = tostring(y), y = two(y % 100),
		b = L(MONTHS[c.month] or ""), a = L(DAYS[(c.weekday % 7) + 1]) }
	v.h, v.B, v.A = v.b, v.b, v.a
	v.F = v.Y .. "-" .. v.m .. "-" .. v.d
	v.D = v.m .. "/" .. v.d .. "/" .. v.y
	local out = fmt:gsub("%%[%-_0EO]?(%a)", function(k) return v[k] or "" end)
	if weekday and not fmt:find("%%[aA]") then out = v.a .. " " .. out end
	return out
end

local function format(c, opt)
	local time = clock(c, opt)
	if opt.short and opt.date then
		return short_date(c, opt.dfmt, opt.weekday) .. ENSPACE .. time
	end
	local day = L(DAYS[(c.weekday % 7) + 1])
	local month = L(MONTHS[c.month] or "?")
	if opt.date then
		local d = fill("{b} {e}", { b = month, e = tostring(c.day) })   -- %b %-e
		if opt.weekday then d = fill("{a} {date}", { a = day, date = d }) end
		return d .. ENSPACE .. time
	elseif opt.weekday then
		return fill("{a} {time}", { a = day, time = time })
	end
	return time
end

-- The settings are GNOME's (org.gnome.desktop.interface clock-format,
-- clock-show-weekday, clock-show-date, clock-show-seconds), read at start and
-- again on `clock.reload` (Settings › System › Date & Time says it). The
-- fact clk.h24 tells the lock screen's clock too. `opt` gives the defaults
-- until they are read.
return function(opt)
	opt = opt or {}
	if opt.h24 == nil then opt.h24 = true end
	if opt.date == nil then opt.date = true end
	local now = { hour = 0, minute = 0, second = 0, day = 1, month = 1, weekday = 0, year = 0 }
	opt.dfmt = "%F"                     -- (until the locale's is read)
	local function show()
		text["tb.clock"] = format(now, opt)
		pcall(function()
			text["tb.c2t"] = clock(now, opt):gsub("^%s+", "")
			text["tb.c2d"] = short_date(now, opt.short and opt.dfmt or "%b %e", opt.weekday)
		end)
	end
	local function report(c)
		for k, v in pairs(c) do now[k] = v end   -- a report may carry only what changed
		show()
	end
	-- a second's ticks only while the seconds are shown (and from the first
	-- time they are: a watch is not taken back, its reports are let pass)
	local ticking = false
	local function watch_seconds()
		if ticking then return end
		ticking = true
		sys.watch("clock.seconds", function(c) if opt.seconds then report(c) end end)
	end
	sys.watch("clock", function(c) if not opt.seconds then report(c) end end)
	local function read()
		local IF = "org.gnome.desktop.interface"
		local got = 0
		local function done() got = got + 1; if got == 4 then
			fact["clk.h24"] = opt.h24
			if opt.seconds then watch_seconds() end
			show()
		end end
		run("gsettings", { "get", IF, "clock-format" }, function(out, code) if code == 0 then opt.h24 = not (out or ""):match("12h") end; done() end)
		run("gsettings", { "get", IF, "clock-show-weekday" }, function(out, code) if code == 0 then opt.weekday = (out or ""):match("true") ~= nil end; done() end)
		run("gsettings", { "get", IF, "clock-show-date" }, function(out, code) if code == 0 then opt.date = (out or ""):match("true") ~= nil end; done() end)
		run("gsettings", { "get", IF, "clock-show-seconds" }, function(out, code) if code == 0 then opt.seconds = (out or ""):match("true") ~= nil end; done() end)
		run("python3", { (sys.ask("env", "HOME") or "") .. "/.config/pleamar/wm/tools/flamingo-conf.py", "get-all" }, function(out, code)
			if code ~= 0 then return end
			local all = "\n" .. (out or "")
			local sd = all:match("\nclock_short_date=(%d)") or all:match("\nclock_two_lines=(%d)")
			opt.short = sd == "1"
			show()
		end)
		run("python3", { "-c", "import locale as l;l.setlocale(l.LC_TIME,'');print(l.nl_langinfo(l.D_FMT))" }, function(out, code)
			local f = (out or ""):match("%S[^\n]*")
			if code == 0 and f and f:find("%%") then opt.dfmt = f; show() end
		end)
	end
	-- the calendar's week: its first day and the week numbers
	local function read_calendar()
		run("gsettings", { "get", "org.gnome.desktop.calendar", "show-weekdate" }, function(out, code)
			if code == 0 then pcall(function() fact["cal.wn"] = (out or ""):match("true") ~= nil end) end
		end)
		run("gsettings", { "get", "org.gnome.desktop.calendar", "week-start-day" }, function(out, code)
			local DAYS_ = { sunday = 0, monday = 1, tuesday = 2, wednesday = 3, thursday = 4, friday = 5, saturday = 6 }
			local d = DAYS_[((out or ""):match("'(%a+)'") or "")]
			if d then pcall(function() fact["cal.ws"] = d end); return end
			-- 'default': the locale's (LC_TIME first_weekday: 1 is Sunday)
			run("python3", { "-c", "import subprocess;print(subprocess.run(['locale','first_weekday'],capture_output=True,text=True).stdout.strip() or '1')" }, function(o)
				local n = tonumber((o or ""):match("%d+")) or 1
				pcall(function() fact["cal.ws"] = (n - 1) % 7 end)
			end)
		end)
	end
	read()
	read_calendar()
	on("clock.reload", function() read(); read_calendar() end)
end
