-- The lock screen's logic: the clock's texts, the user's name, and the
-- password check. The scene draws and holds the state (parts/lock/lock.plm).
--
-- Fails closed: if the check cannot be made, the screen stays locked and says
-- so in the log. (pleamar-wm's Ctrl+Alt+Backspace still ends the session.)

local MONTHS = { "January", "February", "March", "April", "May", "June", "July",
	"August", "September", "October", "November", "December" }
local DAYS = { "Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday" }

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
		text["lk.date"] = (DAYS[(now.weekday % 7) + 1] or "") .. " " .. (MONTHS[now.month] or "") .. " " .. tostring(now.day)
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
	local pok, perr = pcall(function()
		power = spawn("python3", { home .. "/.config/pleamar/wm/tools/idle-power.py" }, function(line)
			line = (line or ""):gsub("%s+$", "")
			if line == "on" then log("idle: monitors on") elseif line == "off" then log("idle: monitors off") end
		end, function(_, code) log("idle-power ended", tostring(code)); power = nil end, { stdin = "open" })
	end)
	if not pok then log("lock: no idle power:", perr) end
	local function dark()
		return fact["idle.black"] == true or fact["lk.black"] == true
	end
	local function sync()
		if power then pcall(write, power, dark() and "off\n" or "on\n") end
	end
	on("fact:idle.black", sync)
	on("fact:lk.black", sync)
end
