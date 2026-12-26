-- Flamingo Settings › System (gnome-control-center 51: panels/system/
-- cc-system-panel.blp, datetime/cc-datetime-page.blp, secure-shell/
-- cc-secure-shell-page.blp): the panel's list and its list pages
-- (settings/listpage.plm). About is drawn by settings/system.plm, Date &
-- Time's dialogs by settings/systime.plm.
--
-- Date & Time: Automatic Date & Time (timedatectl set-ntp), Date & Time (the
-- dialog: timedatectl set-time), Time Zone (the dialog: set-timezone; polkit
-- asks for them through the shell's dialog), Time Format, First Day of the
-- Week, and Clock & Calendar (the top bar's clock and the calendar follow at
-- once: `say wm emit clock.reload`). Automatic Time Zone needs GeoClue: shown
-- only with it.
-- Secure Shell: sshd (systemctl enable --now / disable --now), and the SSH
-- login command to copy.
local LP = require("settings/listpage")

return function()
	LP.start()
	local home = sys.ask("env", "HOME") or ""
	local TOOLS = home .. "/.config/pleamar/wm/tools/"
	local PG = 9
	local IF = "org.gnome.desktop.interface"
	local CAL = "org.gnome.desktop.calendar"
	local page = 0          -- 0 the panel, 1 Date & Time, 2 Secure Shell (About: sy.sub 1, drawn by system.plm)
	local v = {}
	local has_geo = false
	local user, host = "", ""
	local ch_which = nil       -- what the open chooser sets (tools/region.py's command, or a function)
	local ch_cur = nil         -- (with a function) the id chosen now

	local function gget(schema, key, f)
		run("gsettings", { "get", schema, key }, function(out, code)
			if code == 0 then f((out or ""):gsub("%s+$", "")) end
		end)
	end
	local function gset(schema, key, val, after_)
		run("gsettings", { "set", schema, key, val }, function(out, code)
			if code ~= 0 then log("system:", key, out) end
			if after_ then after_() end
		end)
	end
	local function shell_clock() pcall(sys.call, "say", "wm", "emit clock.reload") end

	local MONTHS = { "January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December" }
	local WEEKDAYS = { "Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday" }
	local WEEK_KEYS = { "sunday", "monday", "tuesday", "wednesday", "thursday", "friday", "saturday" }

	local build, read, rd_read, rd_generate, load_chooser, preview, go
	-- Users (settings/users.luau, settings/users.plm)
	local U = require("settings/users")({
		TOOLS = TOOLS,
		rebuild = function() if page == 5 or page == 6 then build() end end,
		deeper = function(title) go(6, title) end,
		language = function(uid, cur, pick)
			ch_which = function(id) pick(id) end
			ch_cur = cur
			fact["ch.kind"] = 0
			fact["ch.sel"] = -1
			fact["ch.loaded"] = false
			fact["ch.open"] = true
			load_chooser()
		end,
	})
	local function refresh() after(150, function() read() end) end
	go = function(to, title)
		page = to
		text["st.sub_title"] = tr(title or "")
		if to == 6 then fact["st.sub2"] = true else fact["st.sub"] = true end
		if to == 3 then fact["sy.sub"] = 1 elseif to == 8 then fact["sy.sub"] = 2 else fact["sy.sub"] = 0 end
		if to == 5 or to == 6 then U.read(function() if page == to then build() end end) end
		if to == 7 then rd_read() end
		build()
	end

	-- "1 December 2026, 00:20" (cc-datetime-page.c: the date and the time)
	local function now_label()
		local t = os.date("*t")
		local time
		if v.h24 then time = string.format("%02d:%02d", t.hour, t.min)
		else
			local h = t.hour % 12
			if h == 0 then h = 12 end
			time = string.format("%d:%02d %s", h, t.min, t.hour < 12 and "AM" or "PM")
		end
		return string.format("%d %s %d, %s", t.day, MONTHS[t.month], t.year, time)
	end

	local region_changed = false
	build = function()
		fact["lp.banner"] = page == 4 and region_changed
		U.show(page == 5 or page == 6)
		local rows = {}
		local function add(r) rows[#rows + 1] = r end
		if page == 0 then
			add({ kind = 1, group = true, icon = 20, title = "Region & Language", sub = "System language and localization", act = function() go(4, "Region & Language") end })
			add({ kind = 1, icon = 21, title = "Date & Time", sub = "Time zone and clock settings", act = function() go(1, "Date & Time") end })
			add({ kind = 1, icon = 22, title = "Users", sub = "Add and remove accounts, change password", act = function() go(5, "Users") end })
			-- (Flamingo Plasma: KRDP's page in System Settings, KWin's own
			-- remote desktop; the page here is pleamar-wm remote's)
			add({ kind = 1, icon = 23, title = "Remote Desktop", sub = "Allow this device to be used remotely", act = function()
				if fact["st.plasma"] then
					run("systemsettings", { "kcm_krdpserver" }, function(out, code)
						if code ~= 0 then log("system: System Settings (KRDP):", out) end
					end)
				else
					go(7, "Remote Desktop")
				end
			end })
			add({ kind = 1, icon = 24, title = "Secure Shell", sub = "SSH network access", act = function() go(2, "Secure Shell") end })
			add({ kind = 1, icon = 26, title = "System Update", sub = "Flamingo, system packages and Flatpak apps", act = function() go(8, "System Update") end })
			add({ kind = 1, icon = 25, title = "About", sub = "Hardware details and software versions", act = function() go(3, "About") end })
		elseif page == 1 then
			local ntp = v.ntp == true
			add({ kind = 0, group = true, title = "Automatic Date & Time", sub = "Requires internet access", on = ntp, act = function()
				-- timedatectl asks polkit, which asks for the password (the shell's dialog)
				run("timedatectl", { "set-ntp", tostring(not ntp) }, function(out, code)
					if code ~= 0 then log("system: timedatectl:", out) end
					refresh()
				end)
			end })
			add({ kind = 1, title = "Date & Time", label = now_label(), sens = not ntp, act = function()
				local t = os.date("*t")
				fact["dt.h"] = t.hour; fact["dt.m"] = t.min
				fact["dt.y"] = t.year; fact["dt.mo"] = t.month; fact["dt.d"] = t.day
				fact["dt.h24"] = v.h24 ~= false
				v.dt_start = string.format("%04d-%02d-%02d %02d:%02d", t.year, t.month, t.day, t.hour, t.min)
				fact["dt.open"] = true
			end })
			if has_geo then
				local atz = v.autotz == "true"
				add({ kind = 0, group = true, title = "Automatic Time Zone", sub = "Requires location services enabled and internet access", on = atz,
					act = function() gset("org.gnome.desktop.datetime", "automatic-timezone", tostring(not atz), refresh) end })
			end
			add({ kind = 1, group = not has_geo, title = "Time Zone", label = v.tz_label or "", act = function()
				fact["tz.open"] = true
				fact["tz.loaded"] = false
			end })
			add({ kind = 8, group = true, title = "Time Format", lo = "24-hour", hi = "AM / PM", val = v.h24 and 0 or 1, seg = function(k)
				gset(IF, "clock-format", k == 0 and "24h" or "12h", function() shell_clock(); refresh() end)
			end })
			local ws = v.ws or 0
			add({ kind = 6, title = "First Day of the Week", label = WEEKDAYS[ws + 1], choices = WEEKDAYS, cur = ws, pick = function(k)
				gset(CAL, "week-start-day", WEEK_KEYS[k + 1], function() shell_clock(); refresh() end)
			end })
			local function sw(title, key, schema, sub)
				local on = v[key] == "true"
				add({ kind = 0, title = title, sub = sub, on = on, act = function()
					gset(schema, key, tostring(not on), function() shell_clock(); refresh() end)
				end })
			end
			local n = #rows
			sw("Week Day", "clock-show-weekday", IF)
			rows[n + 1].group = true
			rows[n + 1].head = "Clock & Calendar"
			rows[n + 1].desc = "Control how the time and date is shown in the top bar"
			sw("Date", "clock-show-date", IF)
			-- Flamingo's own (settings.conf clock_short_date), in Advanced
			-- Layout Settings under Two-Line Clock too: one fact for both
			add({ kind = 0, title = "Short Date", sub = "In numbers, as your region writes it", on = fact["ap.sdt"] == true, act = function()
				local on = fact["ap.sdt"] ~= true
				fact["ap.sdt"] = on
				fact["ap.sdx"] = true
				run("python3", { TOOLS .. "flamingo-conf.py", "set", "clock_short_date", on and "1" or "0" }, function(out, code)
					if code ~= 0 then log("system: settings.conf:", out) end
					shell_clock()
				end)
				after(30, function() build() end)
			end })
			sw("Seconds", "clock-show-seconds", IF)
			sw("Week Numbers", "show-weekdate", CAL, "Shown in the dropdown calendar")
		elseif page == 4 then
			local function chooser(kind, which)
				return function()
					ch_which = which
					fact["ch.kind"] = kind
					fact["ch.sel"] = -1
					fact["ch.loaded"] = false
					fact["ch.open"] = true
					load_chooser()
				end
			end
			local rg = v.region or {}
			local function nm(k) return (rg[k] and rg[k].name) or "" end
			add({ kind = 1, group = true, head = "Your Account", title = "Language", label = nm("language"), act = chooser(0, "set-language") })
			add({ kind = 1, title = "Formats", label = nm("formats"), act = chooser(1, "set-formats") })
			if v.admin then
				add({ kind = 1, group = true, head = "Login Screen", title = "Language", label = nm("login_language"), act = chooser(0, "set-system-language") })
				add({ kind = 1, title = "Formats", label = nm("login_formats"), act = chooser(1, "set-system-formats") })
			end
			LP.publish(rows, "The language setting is used for interface text and web pages. Formats are used for numbers, dates, and currencies.")
			return
		elseif page == 5 or page == 6 then
			U.rows(add, page == 6)
		elseif page == 7 then
			-- Desktop Sharing (cc-desktop-sharing-page.blp), on pleamar-wm remote
			local r = v.rd or {}
			local on = r.enabled == true or r.active == true
			add({ kind = 0, group = true, title = "Desktop Sharing", on = on, act = function()
				local function flip()
					run("python3", { TOOLS .. "remote-desktop.py", "enable", on and "0" or "1" }, function(out, code)
						if code ~= 0 then log("system: remote:", out) end
						rd_read()
					end)
				end
				-- the first time: a password and a code key first
				if not on and not r.configured then rd_generate(flip) else flip() end
			end })
			add({ kind = 0, title = "Remote Control", sub = "Allows desktop shares to control the screen", on = r.control ~= false, sens = on, act = function()
				run("python3", { TOOLS .. "remote-desktop.py", "control", r.control ~= false and "0" or "1" }, function() rd_read() end)
			end })
			-- pleamar-wm remote listens on this device only: a tunnel that encrypts takes it further
			local addr = "http://127.0.0.1:" .. tostring(r.port or 8765)
			add({ kind = 9, group = true, head = "How to Connect",
				desc = "Desktop sharing listens on this device only. To use it from another device, put it behind something that encrypts it, such as Tailscale Funnel, and open that address in a web browser.",
				title = "Address", sub = addr, sens = on, act = function() pcall(sys.call, "clipboard.set", addr) end })
			add({ kind = 9, title = "Port", sub = tostring(r.port or 8765), sens = on, act = function() pcall(sys.call, "clipboard.set", tostring(r.port or 8765)) end })
			-- pleamar-wm remote keeps only a hash: the password and the key show once, when made
			local cred = v.rd_cred
			local pwtext = cred and cred.password or (r.configured and "••••••••" or "Not set")
			add({ kind = 9, group = true, head = "Login Details", title = "Password", sub = pwtext, sens = cred ~= nil,
				act = function() if cred then pcall(sys.call, "clipboard.set", cred.password) end end })
			add({ kind = 9, title = "Code Key", sub = cred and cred.key or (r.configured and "For an authenticator app: shown when made" or "Not set"), sens = cred ~= nil,
				act = function() if cred then pcall(sys.call, "clipboard.set", cred.uri ~= "" and cred.uri or cred.key) end end })
			add({ kind = 3, group = true, title = "Generate New Password", act = function() rd_generate() end })
			LP.publish(rows, "Share your existing desktop with other devices. The remote connection uses the existing screen resolution.")
			return
		elseif page == 2 then
			local on = v.ssh == true
			add({ kind = 7, group = true, title = "Access this device using Secure Shell (SSH)" })
			add({ kind = 0, group = true, title = "Secure Shell", on = on, act = function()
				-- systemctl asks polkit for it
				run("sh", { "-c", "systemctl " .. (on and "disable" or "enable") .. " --now sshd.service 2>&1 || systemctl " .. (on and "disable" or "enable") .. " --now ssh.service 2>&1" }, function(out, code)
					if code ~= 0 then log("system: sshd:", out) end
					refresh()
				end)
			end })
			add({ kind = 9, title = "SSH Login Command", sub = "ssh " .. user .. "@" .. host, sens = on, act = function()
				pcall(sys.call, "clipboard.set", "ssh " .. user .. "@" .. host)
			end })
		end
		LP.publish(rows, "")
	end

	read = function(done)
		local n, want = 0, 7
		local function got() n = n + 1; if n == want then build() end end
		run("timedatectl", { "show", "-p", "NTP" }, function(out) v.ntp = (out or ""):match("NTP=yes") ~= nil; got() end)
		gget(IF, "clock-format", function(x) v.h24 = not x:match("12h"); got() end)
		gget(IF, "clock-show-weekday", function(x) v["clock-show-weekday"] = x; got() end)
		gget(IF, "clock-show-date", function(x) v["clock-show-date"] = x; got() end)
		gget(IF, "clock-show-seconds", function(x) v["clock-show-seconds"] = x; got() end)
		gget(CAL, "show-weekdate", function(x) v["show-weekdate"] = x; got() end)
		gget(CAL, "week-start-day", function(x)
			local d = x:match("'(%a+)'") or "default"
			for i, k in ipairs(WEEK_KEYS) do if k == d then v.ws = i - 1 end end
			if d == "default" then
				run("python3", { "-c", "import subprocess;print(subprocess.run(['locale','first_weekday'],capture_output=True,text=True).stdout.strip() or '1')" }, function(o)
					v.ws = ((tonumber((o or ""):match("%d+")) or 1) - 1) % 7
					got()
				end)
			else got() end
		end)
		gget("org.gnome.desktop.datetime", "automatic-timezone", function(x) v.autotz = x end)
		run("python3", { TOOLS .. "tz-list.py", "current" }, function(out)
			local ok, c = pcall(json.decode, out or "")
			if ok and type(c) == "table" then v.tz_label = c.label; if n >= want then build() end end
		end)
		run("python3", { TOOLS .. "region.py", "state" }, function(out)
			local ok, r = pcall(json.decode, out or "")
			if ok and type(r) == "table" then v.region = r; if n >= want and page == 4 then build() end end
		end)
		run("sh", { "-c", "systemctl is-active sshd.service 2>/dev/null || systemctl is-active ssh.service 2>/dev/null" }, function(out)
			v.ssh = (out or ""):match("^active") ~= nil or (out or ""):match("\nactive") ~= nil
			if n >= want then build() end
		end)
	end

	rd_read = function()
		run("python3", { TOOLS .. "remote-desktop.py", "state" }, function(out)
			local ok, r = pcall(json.decode, out or "")
			if ok and type(r) == "table" then v.rd = r end
			if page == 7 then build() end
		end)
	end
	rd_generate = function(then_)
		run("python3", { TOOLS .. "remote-desktop.py", "generate" }, function(out)
			local ok, c = pcall(json.decode, out or "")
			if ok and type(c) == "table" and c.ok then v.rd_cred = c else log("system: remote setup:", out) end
			if then_ then then_() else rd_read() end
		end)
	end

	run("id", { "-un" }, function(out) user = (out or ""):gsub("%s+$", "") end)
	run("id", { "-Gn" }, function(out) v.admin = (" " .. (out or "") .. " "):match("%s(wheel)%s") ~= nil or (" " .. (out or "") .. " "):match("%s(sudo)%s") ~= nil end)

	-- the choosers (settings/chooser.plm): the installed locales, filtered by
	-- what is typed; Select sets it, and the banner says it waits for a login
	local locales, shown_l = nil, {}
	local function fill_chooser()
		if not locales then return end
		local q = ((tonumber(fact["ch.kind"]) == 1) and text["ch.q2"] or text["ch.q"] or ""):lower()
		shown_l = {}
		local rows = {}
		local cur = ""
		local rg = v.region or {}
		if type(ch_which) == "function" then
			cur = ch_cur or ""
		else
			local key = ({ ["set-language"] = "language", ["set-formats"] = "formats", ["set-system-language"] = "login_language", ["set-system-formats"] = "login_formats" })[ch_which or ""]
			if key and rg[key] then cur = rg[key].id end
		end
		fact["ch.sel"] = -1
		for _, l in ipairs(locales) do
			if q == "" or (l.name or ""):lower():find(q, 1, true) or (l.id or ""):lower():find(q, 1, true) then
				shown_l[#shown_l + 1] = l
				rows[#rows + 1] = { name = l.name }
				if l.id:gsub("%.utf8$", ".UTF-8") == cur:gsub("%.utf8$", ".UTF-8") then fact["ch.sel"] = #rows - 1 end
			end
		end
		model["chlist"] = rows
		fact["ch.loaded"] = true
		if tonumber(fact["ch.kind"]) == 1 and cur ~= "" then preview(cur) end
	end
	load_chooser = function()
		if locales then fill_chooser(); return end
		model["chlist"] = {}
		run("python3", { TOOLS .. "region.py", "list" }, function(out)
			local ok, l = pcall(json.decode, out or "")
			locales = (ok and type(l) == "table") and l or {}
			fill_chooser()
		end)
	end
	on("text:ch.q", fill_chooser)
	on("text:ch.q2", fill_chooser)
	on("ch.row", function(i)
		local l = shown_l[(tonumber(i) or -1) + 1]
		if not l or tonumber(fact["ch.kind"]) ~= 1 then return end
		preview(l.id)
	end)
	preview = function(id)
		run("python3", { TOOLS .. "region.py", "preview", id }, function(out)
			local ok, p = pcall(json.decode, out or "")
			if not ok or type(p) ~= "table" then return end
			text["ch.p_dates"] = p.dates or ""; text["ch.p_times"] = p.times or ""; text["ch.p_dt"] = p.datetimes or ""
			text["ch.p_num"] = p.numbers or ""; text["ch.p_meas"] = p.measurement or ""; text["ch.p_paper"] = p.paper or ""
		end)
	end
	on("ch.select", function()
		local l = shown_l[(tonumber(fact["ch.sel"]) or -1) + 1]
		if not l or not ch_which then return end
		if type(ch_which) == "function" then ch_which(l.id); return end
		run("python3", { TOOLS .. "region.py", ch_which, l.id }, function(out, code)
			if code ~= 0 then log("system: region:", out) end
			if ch_which == "set-language" or ch_which == "set-formats" then
				region_changed = true
				fact["lp.banner"] = true
				text["lp.ban_text"] = tr("Language and format will be changed after next login")
				text["lp.ban_btn"] = tr("Log Out…")
			end
			refresh()
		end)
	end)
	LP.on_banner = function()
		pcall(sys.call, "say", "wm", "fact es.kind logout")
		pcall(sys.call, "say", "wm", "fact es.open true")
	end
	run("sh", { "-c", "hostname 2>/dev/null || cat /etc/hostname" }, function(out) host = (out or ""):gsub("%s+$", "") end)
	run("python3", { TOOLS .. "privacy-tool.py", "has-geoclue" }, function(out) has_geo = (out or ""):match("1") ~= nil end)
	local function here() return fact["st.page"] == PG end
	on("fact:st.page", function(p) if p == PG then page = 0; fact["sy.sub"] = 0; read() end end)
	after(100, function() if here() then read() end end)
	on("fact:st.sub", function(s) if not s and here() and page ~= 0 then page = 0; build() end end)
	on("fact:st.sub2", function(s)
		if not s and here() and page == 6 then
			U.leave_other()
			page = 5
			text["st.sub_title"] = tr("Users")
			U.read(function() if page == 5 then build() end end)
			build()
		end
	end)
	-- the label's time moves on
	every(30000, function() if here() and page == 1 then build() end end)

	-- the Date & Time dialog, closed: the time it says, if it changed
	on("dt.close", function()
		local want = string.format("%04d-%02d-%02d %02d:%02d", tonumber(fact["dt.y"]) or 2026, tonumber(fact["dt.mo"]) or 1,
			tonumber(fact["dt.d"]) or 1, tonumber(fact["dt.h"]) or 0, tonumber(fact["dt.m"]) or 0)
		if want == v.dt_start then return end
		run("timedatectl", { "set-time", want .. ":00" }, function(out, code)
			if code ~= 0 then log("system: set-time:", out) end
			refresh()
		end)
	end)

	-- Select Time Zone: the search, and the choice
	local found = {}
	local function search()
		run("python3", { TOOLS .. "tz-list.py", "search", text["tz.q"] or "" }, function(out)
			local ok, l = pcall(json.decode, out or "")
			if not ok or type(l) ~= "table" then return end
			found = l
			local rows = {}
			for i, z in ipairs(l) do rows[i] = { name = z.name, country = z.country, zone = z.zone, offset = z.offset, time = z.time } end
			model["tzlist"] = rows
			fact["tz.loaded"] = true
		end)
	end
	on("text:tz.q", function() if fact["tz.open"] then search() end end)
	on("fact:tz.open", function(o) if o then search() end end)
	on("tz.pick", function(i)
		local z = found[(tonumber(i) or -1) + 1]
		if not z then return end
		run("timedatectl", { "set-timezone", z.tz }, function(out, code)
			if code ~= 0 then log("system: set-timezone:", out) end
			shell_clock()
			refresh()
		end)
	end)

	-- System Update's daily switches (settings.conf update_check,
	-- update_auto; the shell runs them: logic/autoupdate.luau)
	run("python3", { TOOLS .. "flamingo-conf.py", "get-all" }, function(out, code)
		if code ~= 0 then return end
		fact["upd.ac_on"] = (out or ""):match("update_check=1") ~= nil
		fact["upd.aa_on"] = (out or ""):match("update_auto=1") ~= nil
	end)
	local function upd_conf(key, f)
		after(30, function()
			run("python3", { TOOLS .. "flamingo-conf.py", "set", key, fact[f] == true and "1" or "0" }, function(out, code)
				if code ~= 0 then log("system update:", key, out) end
			end)
		end)
	end
	on("upd.ac", function() upd_conf("update_check", "upd.ac_on") end)
	on("upd.aa", function() upd_conf("update_auto", "upd.aa_on") end)
	-- a notification's Open System Update (tools/auto-update.py): told while
	-- running, or started with FLAMINGO_SETTINGS_SUB=update
	on("sy.open_update", function() go(8, "System Update") end)
	if (sys.ask("env", "FLAMINGO_SETTINGS_SUB") or "") == "update" then
		after(600, function() go(8, "System Update") end)
	end

	-- System Update (settings/system.plm): Check for Updates (re)starts the
	-- page's terminal on tools/system-update.sh; its title says how it goes
	local STEPS = { "Updating the system’s packages…", "Updating Flatpak apps…", "Updating Flamingo…" }
	on("upd.check", function()
		if (tonumber(fact["upd.state"]) or 0) == 1 then return end
		fact["upd.run"] = false
		fact["upd.state"] = 1
		text["upd.step"] = tr("Starting…")
		after(150, function() fact["upd.run"] = true end)
	end)
	on("text:upd.title", function(t)
		t = t or ""
		local n = tonumber(t:match("^step:(%d)"))
		if n and STEPS[n] then
			text["upd.step"] = STEPS[n]
		elseif t == "password" then
			-- sudo asks in the terminal: it has to be seen to be answered
			text["upd.step"] = tr("Your password is needed in the terminal")
			fact["upd.show"] = true
		elseif t:match("^done:") then
			local bad = t == "done:1"
			fact["upd.state"] = bad and 3 or 2
			text["upd.step"] = bad and tr("Show Terminal to see what went wrong") or os.date("Last checked at %H:%M")
		end
	end)
end
