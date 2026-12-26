-- The lock screen's logic: the clock's texts, the user's name, and the
-- password check. The scene draws and holds the state (parts/lock/lock.plm).
--
-- Fails closed: if the check cannot be made, the screen stays locked and says
-- so in the log. (pleamar-wm's Ctrl+Alt+Backspace still ends the session.)

local MONTHS = { "January", "February", "March", "April", "May", "June", "July",
	"August", "September", "October", "November", "December" }
local DAYS = { "Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday" }

-- In the user's language (lang/*.plm): the names, and where the day goes
local function L(x) local ok, v = pcall(tr, x); return ok and v or x end
local function fill(t, v) return (L(t):gsub("{(%a+)}", function(k) return v[k] or "" end)) end

return function(opt)
	opt = opt or {}
	if opt.h24 == nil then opt.h24 = true end

	-- the clock: GnomeDesktop.WallClock({time_only: true}) and "%A %B %-d"
	local now = { hour = 0, minute = 0, day = 1, month = 1, weekday = 0 }
	sys.watch("clock", function(c)
		for k, v in pairs(c) do now[k] = v end
		local t
		if fact["clk.h24"] ~= false then
			t = string.format("%02d:%02d", now.hour, now.minute)
		else
			local h = now.hour % 12
			if h == 0 then h = 12 end
			t = string.format("%d:%02d %s", h, now.minute, now.hour < 12 and "AM" or "PM")
		end
		text["lk.time"] = t
		local wd, mo = L(DAYS[(now.weekday % 7) + 1] or ""), L(MONTHS[now.month] or "")
		text["lk.date"] = fill("{A} {B} {d}", { A = wd, B = mo, d = tostring(now.day) })
		-- (Appearance › Lock Screen › Style › Sonoma: the time without AM or
		-- PM, and the date as "Tuesday, December 22")
		text["lk.stime"] = (t:gsub(" [AP]M$", ""))
		text["lk.sdate"] = fill("{A}, {B} {d}", { A = wd, B = mo, d = tostring(now.day) })
	end)

	-- the user's name: the real name if the account has one (UserWidgetLabel)
	run("id", { "-un" }, function(out)
		local user = (out or ""):gsub("%s+$", "")
		if user == "" then return end
		text["lk.user"] = user
		run("getent", { "passwd", user }, function(line)
			local gecos = ((line or ""):match("^[^:]*:[^:]*:[^:]*:[^:]*:([^:]*):") or "")
			local real = gecos:match("^([^,]*)") or ""
			if real ~= "" then text["lk.user"] = real end
		end)
	end)

	-- a key typed on the clock goes into the field: it shows the prompt.
	-- The scene focuses the field the moment the lock opens, when its surface
	-- may not exist yet (the focus is then lost and only a click brings it):
	-- focus it again once the surface is up.
	on("fact:lk.open", function(v)
		if not v then return end
		for _, ms in ipairs({ 120, 450, 1200 }) do
			after(ms, function()
				if fact["lk.open"] and not fact["lk.busy"] then focus("lk.pw") end
			end)
		end
	end)
	on("text:lk.pw", function(v)
		if v ~= nil and v ~= "" and not fact["lk.prompt"] then fact["lk.prompt"] = true end
	end)

	on("lk.try", function()
		local ok, res = pcall(sys.ask, "auth.check", text["lk.pw"])
		text["lk.pw"] = ""
		if not ok then
			log("lock: the password could not be checked:", res)
			fact["lk.busy"] = false
			fact["lk.fail"] = true
			return
		end
		fact["lk.busy"] = false
		if res == true then
			fact["lk.open"] = false
		else
			fact["lk.fail"] = true
		end
	end)

	-- the idle fade's settings (GNOME's keys; Settings › Power sets idle-delay
	-- and tells the shell), and what lifts the fade from the keyboard
	local BLANK = { [0] = 60, 120, 180, 240, 300, 480, 600, 720, 900 }
	local DELAYS = { [0] = 0, 30, 60, 120, 180, 300, 1800, 3600 }
	local function gget(schema, key, f)
		run("gsettings", { "get", schema, key }, function(out, code)
			if code == 0 and out then f((out:gsub("%s+$", ""))) end
		end)
	end
	gget("org.gnome.desktop.session", "idle-delay", function(v)
		local n = tonumber(v:match("(%d+)$"))
		if not n then return end
		local k = 9
		for i = 0, 8 do if BLANK[i] == n then k = i end end
		if n == 0 then k = 9 end
		fact["idle.k"] = k
	end)
	gget("org.gnome.desktop.screensaver", "lock-enabled", function(v) fact["lock.auto"] = v == "true" end)
	gget("org.gnome.desktop.screensaver", "lock-delay", function(v)
		local n = tonumber(v:match("(%d+)$")) or 0
		local best, bk = math.huge, 0
		for i = 0, 7 do
			local d = math.abs(DELAYS[i] - n)
			if d < best then best, bk = d, i end
		end
		fact["lock.dk"] = bk
	end)
	-- a key on the clock lifts it to the prompt (GNOME: any key does), and a
	-- letter goes into the field. The field is in the prompt, which is hidden
	-- until then, so it cannot be what hears the key.
	on("key_down", function(name)
		if fact["lk.open"] ~= true or fact["lk.prompt"] == true or fact["lk.busy"] == true then return end
		local mods = { Shift_L = 1, Shift_R = 1, Control_L = 1, Control_R = 1, Alt_L = 1, Alt_R = 1, Super_L = 1, Super_R = 1, Escape = 1, Caps_Lock = 1 }
		if type(name) == "string" and mods[name] then return end
		fact["lk.black"] = false
		fact["lk.prompt"] = true
		if type(name) == "string" and #name == 1 then text["lk.pw"] = name end
		after(30, function() if fact["lk.open"] then focus("lk.pw") end end)
	end)
	on("key_down", function()
		if fact["idle.fading"] or fact["idle.black"] then
			fact["idle.fading"] = false
			fact["idle.black"] = false
		end
		if fact["lk.black"] then fact["lk.black"] = false end
	end)

	-- lock before sleeping, and when logind asks (tools/sleep-watch.py holds
	-- the sleep delay inhibitor; the lock is up before it is let go)
	local home = sys.ask("env", "HOME") or ""
	local watch
	local ok, err = pcall(function()
		watch = spawn("python3", { home .. "/.config/pleamar/wm/tools/sleep-watch.py" }, function(line)
			line = (line or ""):gsub("%s+$", "")
			if line == "sleep" then
				if fact["lock.auto"] ~= false then fact["lk.open"] = true end
				after(500, function() pcall(write, watch, "locked\n") end)
			elseif line == "lock" then
				fact["lk.open"] = true
			elseif line == "unlock" then
				fact["lk.open"] = false
			end
		end, function(_, code) log("sleep-watch ended", tostring(code)) end, { stdin = "open" })
	end)
	if not ok then log("lock: no sleep watch:", err) end

	-- the monitors off once the screen is black (faded, or the lock's black
	-- curtain), as mutter's DPMS does after gnome-shell's fade; the first
	-- input turns them on again (tools/idle-power.py hears it from the
	-- compositor, even while nothing is drawn)
	local power
	local pstate = "on"          -- what the tool last said it did
	local dark, sync
	local starting = false
	local function start_power()
		if power or starting then return end
		starting = true
		local pok, perr = pcall(function()
			power = spawn("python3", { home .. "/.config/pleamar/wm/tools/idle-power.py" }, function(line)
				line = (line or ""):gsub("%s+$", "")
				if line == "on" then
					log("idle: monitors on")
					pstate = "on"
					-- woken by the compositor (the first input): the curtain goes too,
					-- so what is shown and what the monitors do never disagree
					if fact["idle.black"] == true or fact["idle.fading"] == true then
						fact["idle.black"] = false
						fact["idle.fading"] = false
					end
					if fact["lk.black"] == true then fact["lk.black"] = false end
				elseif line == "off" then
					log("idle: monitors off")
					pstate = "off"
				end
			end, function(_, code)
				-- it ended (a crash, the compositor gone a moment): start it again,
				-- and the monitors are on meanwhile as far as we know
				log("idle-power ended", tostring(code))
				power = nil
				pstate = "on"
				after(3000, function() start_power(); sync() end)
			end, { stdin = "open" })
		end)
		starting = false
		if not pok then log("lock: no idle power:", perr) end
	end
	dark = function()
		return fact["idle.black"] == true or fact["lk.black"] == true
	end
	sync = function()
		if power then pcall(write, power, dark() and "off\n" or "on\n") end
	end
	start_power()
	on("fact:idle.black", sync)
	on("fact:lk.black", sync)
	-- a key, or the curtain lifted by the pointer: on again, whatever was said
	on("key_down", function() if pstate == "off" and not dark() then sync() end end)
	-- and every few seconds, the two agree (the curtain may be lifted while a
	-- message to the tool was lost, or the monitors woken with nobody told)
	every(3000, function()
		if (pstate == "off") ~= dark() then sync() end
	end)
end
