-- Flamingo Settings › Privacy & Security (gnome-control-center 51:
-- panels/privacy: cc-privacy-panel.blp, screen/cc-screen-page.blp,
-- usage/cc-usage-page.blp, camera/cc-camera-page.blp, location/
-- cc-location-page.blp). A list page (settings/listpage.plm).
--
-- What does it here: Screen Lock (idle-delay with pleamar-wm's `idle
-- off-after`, lock-enabled, lock-delay: the shell's idle lock follows them
-- at once), File History & Trash (GTK's history; the Trash and temporary
-- files, emptied now or kept clean by the shell's housekeeping, as
-- gnome-settings-daemon does), Cameras (the switch and the sandboxed apps'
-- permissions), Location (only with GeoClue). Left out: Lock Screen
-- Notifications (the lock screen shows none), Forbid New USB Devices
-- (USBGuard), Screen Privacy (no privacy screen), Diagnostics (no problem
-- reporter) and Thunderbolt (shown only with bolt domains: none here).
-- Device Security (firmware-security/): fwupd's host security level, Secure
-- Boot and the security events (tools/fw-security.py); settings/fwsec.plm
-- draws its two cards, the events' marks and its dialogs.
local LP = require("settings/listpage")

return function()
	LP.start()
	local home = sys.ask("env", "HOME") or ""
	local TOOLS = home .. "/.config/pleamar/wm/tools/"
	local TOOL = TOOLS .. "privacy-tool.py"
	local PG = 14
	local PRIV = "org.gnome.desktop.privacy"
	local SS = "org.gnome.desktop.screensaver"
	local v = {}
	local page = 0      -- 0 the panel, 1 Screen Lock, 2 Location, 3 File History & Trash, 4 Cameras, 5 Device Security, 6 Microphone
	local fw = nil      -- tools/fw-security.py state (nil: not read yet)
	local has_fw = false
	local open_ev = {}  -- the security events expanded
	local cams, locs, mics = {}, {}, {}
	local mic_ind = true  -- (Microphone › In-Use Indicator: settings.conf mic_indicator)
	local has_geo = false

	local function gget(schema, key, f)
		run("gsettings", { "get", schema, key }, function(out, code)
			if code == 0 then f((out or ""):gsub("%s+$", "")) end
		end)
	end
	local function gset(schema, key, val, after_)
		run("gsettings", { "set", schema, key, val }, function(out, code)
			if code ~= 0 then log("privacy:", key, out) end
			if after_ then after_() end
		end)
	end
	local function num(s) return tonumber((s or ""):match("(-?%d+)%s*$")) or 0 end  -- ("uint32 300": the last number)
	local function say(s) pcall(sys.call, "say", "wm", s) end

	-- CcNumberRow's choices
	local BLANK = { 60, 120, 180, 240, 300, 480, 600, 720, 900, 0 }
	local BLANK_N = { "1 minute", "2 minutes", "3 minutes", "4 minutes", "5 minutes", "8 minutes", "10 minutes", "12 minutes", "15 minutes", "Never" }
	local DELAY = { 0, 30, 60, 120, 180, 300, 1800, 3600 }
	local DELAY_N = { "Screen Turns Off", "30 seconds", "1 minute", "2 minutes", "3 minutes", "5 minutes", "30 minutes", "1 hour" }
	local HIST = { 1, 7, 30, -1 }
	local HIST_N = { "1 day", "7 days", "30 days", "Forever" }
	local AGE = { 0, 1, 2, 3, 4, 5, 6, 7, 14, 30 }
	local AGE_N = { "1 hour", "1 day", "2 days", "3 days", "4 days", "5 days", "6 days", "7 days", "14 days", "30 days" }
	local function index(list, x)
		for i, y in ipairs(list) do if y == x then return i - 1 end end
		return 0
	end

	local lite = false
	local build, read
	require("settings/edition").lite(function(x) lite = x; if x and build and fact["st.page"] == PG then build() end end)
	local function refresh() after(150, function() read() end) end
	local function go(to, title)
		page = to
		fact["pv.pg"] = to
		text["st.sub_title"] = tr(title or "")
		fact["st.sub"] = true
		build()
	end

	build = function()
		local rows = {}
		local desc = ""
		local function add(r) rows[#rows + 1] = r end
		if page == 0 then
			-- (Flamingo Lite has the desktop's own lock screen, and its idle)
			if not lite then
				add({ kind = 1, group = true, head = "System", icon = 10, title = "Screen Lock", sub = "Automatic screen lock",
					act = function() go(1, "Screen Lock") end })
			end
			if has_geo then
				add({ kind = 1, group = lite, head = lite and "System" or nil, icon = 11, title = "Location", sub = "Control access to your location", act = function() go(2, "Location") end })
			end
			add({ kind = 1, group = lite and not has_geo, head = (lite and not has_geo) and "System" or nil, icon = 12, title = "File History & Trash", sub = "Remove saved data and files",
				act = function() go(3, "File History & Trash") end })
			add({ kind = 1, group = true, head = "Devices", icon = 13, title = "Cameras", sub = "Control camera access",
				act = function() go(4, "Cameras") end })
			add({ kind = 1, icon = 18, title = "Microphone", sub = "Control microphone access",
				act = function() go(6, "Microphone") end })
			if has_fw then
				add({ kind = 1, icon = 15, title = "Device Security", sub = "Hardware security status and information",
					act = function() go(5, "Device Security") end })
			end
		elseif page == 1 then
			desc = "Automatically locking the screen prevents others from accessing the device while you're away"
			local bk = index(BLANK, num(v.idle))
			add({ kind = 6, group = true, title = "Blank Screen Delay", sub = "Period of inactivity until screen blanks",
				label = BLANK_N[bk + 1], choices = BLANK_N, cur = bk, pick = function(k)
					local n = BLANK[k + 1] or 300
					gset("org.gnome.desktop.session", "idle-delay", tostring(n), refresh)
					-- the shell fades for 10 s from it, then the monitors go off
					run("sh", { TOOLS .. "set-idle.sh", tostring(n > 0 and n + 10 or 0) }, function() end)
					say("fact idle.k " .. tostring(k))
				end })
			local auto = v.lock == "true"
			add({ kind = 0, title = "Automatic Screen Lock", sub = "Locks the screen after it blanks", on = auto, act = function()
				gset(SS, "lock-enabled", tostring(not auto), refresh)
				say("fact lock.auto " .. tostring(not auto))
			end })
			local dk = index(DELAY, num(v.delay))
			add({ kind = 6, title = "Automatic Screen Lock Delay", sub = "Time from screen blank to screen lock", sens = auto,
				label = DELAY_N[dk + 1], choices = DELAY_N, cur = dk, pick = function(k)
					gset(SS, "lock-delay", "uint32 " .. tostring(DELAY[k + 1] or 0), refresh)
					say("fact lock.dk " .. tostring(k))
				end })
		elseif page == 2 then
			local on = v.geo == "true"
			add({ kind = 0, group = true, title = "Automatic Device Location", sub = "Use sources like GPS and cellular to determine device location",
				on = on, act = function() gset("org.gnome.system.location", "enabled", tostring(not on), refresh) end })
			local first = true
			for _, a in ipairs(locs) do
				local id, cur = a.id, a.on
				add({ kind = 0, group = first, head = "Permitted Apps",
					desc = "The following sandboxed apps have been given access to location data. Apps that are not sandboxed can access location data without asking for permission.",
					title = a.name, pic = a.icon, on = a.on, sens = on, act = function()
						run("python3", { TOOL, "location", id, cur and "off" or "on" }, function() refresh() end)
					end })
				first = false
			end
			if #locs == 0 then
				add({ kind = 7, group = true, head = "Permitted Apps",
					desc = "The following sandboxed apps have been given access to location data. Apps that are not sandboxed can access location data without asking for permission.",
					title = "No sandboxed apps have asked for location access" })
			end
		elseif page == 3 then
			local rec = v.recent ~= "false"
			add({ kind = 0, group = true, head = "File History",
				desc = "File history keeps a record of files that you have used. This information is shared between apps, and makes it easier to find files that you might want to use.",
				title = "File History", on = rec, act = function() gset(PRIV, "remember-recent-files", tostring(not rec), refresh) end })
			local hk = index(HIST, num(v.recent_age))
			add({ kind = 6, title = "File History Duration", sens = rec, label = HIST_N[hk + 1], choices = HIST_N, cur = hk, pick = function(k)
				gset(PRIV, "recent-files-max-age", tostring(HIST[k + 1] or -1), function()
					run("python3", { TOOL, "housekeeping" }, function() end); refresh()
				end)
			end })
			add({ kind = 3, group = true, title = "Clear History…", red = true, act = function() fact["pv.alert"] = 1 end })
			local tr, tm = v.trash == "true", v.temp == "true"
			add({ kind = 0, group = true, head = "Trash & Temporary Files",
				desc = "Trash and temporary files can sometimes include personal or sensitive information. Automatically deleting them can help to protect privacy.",
				title = "Automatically Empty Trash", on = tr, act = function() gset(PRIV, "remove-old-trash-files", tostring(not tr), refresh) end })
			add({ kind = 0, title = "Automatically Delete Temporary Files", on = tm, act = function() gset(PRIV, "remove-old-temp-files", tostring(not tm), refresh) end })
			local ak = index(AGE, num(v.age))
			add({ kind = 6, title = "Automatic Deletion Period", sens = tr or tm, label = AGE_N[ak + 1], choices = AGE_N, cur = ak, pick = function(k)
				gset(PRIV, "old-files-age", "uint32 " .. tostring(AGE[k + 1] or 30), refresh)
			end })
			add({ kind = 3, group = true, title = "Empty Trash…", red = true, act = function() fact["pv.alert"] = 2 end })
			add({ kind = 3, title = "Delete Temporary Files…", red = true, act = function() fact["pv.alert"] = 3 end })
		elseif page == 4 then
			local on = v.cam ~= "true"
			add({ kind = 0, group = true, title = "Camera Access", sub = "Allow permitted apps to use cameras", on = on,
				act = function() gset(PRIV, "disable-camera", tostring(on), refresh) end })
			local first = true
			for _, a in ipairs(cams) do
				local id, cur = a.id, a.on
				add({ kind = 0, group = first, head = "Permitted Apps",
					desc = "The following sandboxed apps have been given permission to use cameras. Apps that are not sandboxed can use cameras without asking for permission.",
					title = a.name, pic = a.icon, on = a.on, sens = on, act = function()
						run("python3", { TOOL, "camera", id, cur and "off" or "on" }, function() refresh() end)
					end })
				first = false
			end
			if #cams == 0 then
				add({ kind = 7, group = true, head = "Permitted Apps",
					desc = "The following sandboxed apps have been given permission to use cameras. Apps that are not sandboxed can use cameras without asking for permission.",
					title = "No sandboxed apps have asked for camera access" })
			end
		elseif page == 6 then
			-- Microphone (gnome-control-center's microphone page: its switch,
			-- org.gnome.desktop.privacy disable-microphone, and the sandboxed
			-- apps' permissions, devices / microphone), and Flamingo's own:
			-- the top bar's indicator while something records (settings.conf
			-- mic_indicator; the shell's mic.ind)
			local on = v.mic ~= "true"
			add({ kind = 0, group = true, title = "Microphone Access", sub = "Allow permitted apps to use the microphone", on = on,
				act = function() gset(PRIV, "disable-microphone", tostring(on), refresh) end })
			local ind = mic_ind
			add({ kind = 0, title = "In-Use Indicator", sub = "Show an icon in the top bar while the microphone is in use", on = ind,
				act = function()
					mic_ind = not ind
					run("python3", { TOOLS .. "flamingo-conf.py", "set", "mic_indicator", mic_ind and "1" or "0" }, function() end)
					say("fact mic.ind " .. tostring(mic_ind))
					build()
				end })
			local first = true
			for _, a in ipairs(mics) do
				local id, cur = a.id, a.on
				add({ kind = 0, group = first, head = "Permitted Apps",
					desc = "The following sandboxed apps have been given permission to use the microphone. Apps that are not sandboxed can use the microphone without asking for permission.",
					title = a.name, pic = a.icon, on = a.on, sens = on, act = function()
						run("python3", { TOOL, "microphone", id, cur and "off" or "on" }, function() refresh() end)
					end })
				first = false
			end
			if #mics == 0 then
				add({ kind = 7, group = true, head = "Permitted Apps",
					desc = "The following sandboxed apps have been given permission to use the microphone. Apps that are not sandboxed can use the microphone without asking for permission.",
					title = "No sandboxed apps have asked for microphone access" })
			end
		end
		if page == 5 then
			rows = {}
			if not fw then
				add({ kind = 7, group = true, title = "Loading…" })
			elseif not fw.available then
				fact["fs.unavail"] = true
				add({ kind = 18, group = true, bare = true, height = 300 })
			else
				fact["fs.unavail"] = false
				-- the two cards (the level, Secure Boot): drawn by fwsec.plm
				add({ kind = 15, group = true, bare = true, height = 165 })
				local evs = fw.events or {}
				if #evs == 0 then
					add({ kind = 16, group = true, head = "Security Events", height = 150 })
				else
					for i, e in ipairs(evs) do
						local ii = i
						add({ kind = 11, group = i == 1, head = i == 1 and "Security Events" or nil, icon = e.success and 16 or 17,
							title = e.title, sub = e.date, on = open_ev[ii] == true,
							act = function() open_ev[ii] = not open_ev[ii]; build() end })
						if open_ev[ii] and (e.desc or "") ~= "" then
							-- the description's lines (about 85 characters a line at 600 px)
							local lines = 0
							for para in (e.desc .. "\n"):gmatch("([^\n]*)\n") do lines = lines + math.max(1, math.ceil(#para / 85)) end
							add({ kind = 14, title = e.desc, height = 24 + lines * math.floor(13 * 1.35 + 0.5) })
						end
					end
				end
			end
		end
		LP.publish(rows, desc)
	end

	local function read_fw()
		run("python3", { TOOLS .. "fw-security.py", "state" }, function(out)
			local ok, d = pcall(json.decode, out or "")
			if not ok or type(d) ~= "table" then d = { available = false } end
			fw = d
			fact["fs.hsi"] = tonumber(d.hsi) or -1
			fact["fs.sb"] = ({ active = 0, problems = 1, off = 2 })[d.secure_boot or "off"] or 2
			text["fs.report"] = d.report or ""
			if page == 5 then build() end
		end)
	end

	read = function()
		local keys = {
			{ "org.gnome.desktop.session", "idle-delay", "idle" }, { SS, "lock-enabled", "lock" }, { SS, "lock-delay", "delay" },
			{ PRIV, "remember-recent-files", "recent" }, { PRIV, "recent-files-max-age", "recent_age" },
			{ PRIV, "remove-old-trash-files", "trash" }, { PRIV, "remove-old-temp-files", "temp" }, { PRIV, "old-files-age", "age" },
			{ PRIV, "disable-camera", "cam" }, { PRIV, "disable-microphone", "mic" }, { "org.gnome.system.location", "enabled", "geo" },
		}
		local n = 0
		for _, k in ipairs(keys) do
			gget(k[1], k[2], function(x)
				v[k[3]] = x
				n = n + 1
				if n == #keys then build() end
			end)
		end
		if page == 4 then
			run("python3", { TOOL, "cameras" }, function(out)
				local ok, l = pcall(json.decode, out or "")
				if ok and type(l) == "table" then cams = l; build() end
			end)
		elseif page == 6 then
			run("python3", { TOOL, "microphones" }, function(out)
				local ok, l = pcall(json.decode, out or "")
				if ok and type(l) == "table" then mics = l; build() end
			end)
			run("python3", { TOOLS .. "flamingo-conf.py", "get-all" }, function(out)
				mic_ind = not (out or ""):match("mic_indicator=0")
				build()
			end)
		elseif page == 2 then
			run("python3", { TOOL, "locations" }, function(out)
				local ok, l = pcall(json.decode, out or "")
				if ok and type(l) == "table" then locs = l; build() end
			end)
		end
	end

	run("python3", { TOOL, "has-geoclue" }, function(out) has_geo = (out or ""):match("1") ~= nil end)
	-- Device Security: shown while fwupd answers (cc-privacy-panel: security_page.visible)
	run("sh", { "-c", "gdbus call --system -d org.freedesktop.fwupd -o / -m org.freedesktop.DBus.Properties.Get org.freedesktop.fwupd HostSecurityId >/dev/null 2>&1 && echo 1" },
		function(out) has_fw = (out or ""):match("1") ~= nil; if page == 0 and fact["st.page"] == PG then build() end end)
	local function here() return fact["st.page"] == PG end
	on("fact:st.page", function(p) if p == PG then page = 0; fact["pv.pg"] = 0; read() end end)
	after(100, function() if here() then read() end end)
	on("fact:st.sub", function(s) if not s and here() and page ~= 0 then page = 0; fact["pv.pg"] = 0; build() end end)
	-- page changes need their lists
	on("fact:pv.pg", function() if here() then read() end end)
	-- Device Security's dialogs: their texts (cc-firmware-security-dialog.c,
	-- -boot-dialog.c, -help-dialog.blp), and Copy Technical Report
	local HSI_T = { [0] = "Security Checks Failed", "Basic Security Checks Passed", "Protected", "Protected", "Protected", "Protected" }
	local HSI_B = { [0] = "Hardware does not pass checks. This means that you are not protected against common hardware security issues.\n\nIt may be possible to resolve hardware security issues by updating your firmware or changing device configuration options. However, failures can stem from the physical hardware itself and may not be fixable.",
		"This device meets basic security requirements and has protection against some hardware security threats. However, it lacks other recommended protections.",
		"This device passes current security tests. It is protected against the majority of hardware security threats." }
	local SB_T = { [0] = "Secure Boot is Active", "Secure Boot Has Problems", "Secure Boot is Turned Off" }
	local SB_B = { [0] = "Secure boot prevents malicious software from being loaded when the device starts. It is currently turned on and is functioning correctly.",
		"Secure boot prevents malicious software from being loaded when the device starts. It is currently turned on, but will not work due to having an invalid key.\n\nSecure boot problems can often be resolved from your device's UEFI firmware settings (BIOS) and your hardware manufacturer may provide information on how to do this.\n\nFor help, contact your hardware manufacturer or IT support provider.",
		"Secure boot prevents malicious software from being loaded when the device starts. It is currently turned off.\n\nSecure boot can often be turned on from your device's UEFI firmware settings (BIOS). For help, contact your hardware manufacturer or IT support provider." }
	local HELP = "Device security provides information about how protected your device is against security issues which target the hardware itself.\n\nAspects of hardware that affect security include:\n\n• security features that are built into a hardware itself;\n• how the hardware is configured to protect against security issues;\n• the security of the software runs directly on the hardware.\n\nSecurity threats which affect hardware include malware and viruses that target the software that runs directly on the hardware. It also includes physical tampering, such as physical connection to the hardware to read data and implant malware.\n\nDevice security is just one aspect of security, and does not reflect the overall security status of the system and applications."
	on("fact:fs.dlg", function(d)
		d = tonumber(d) or 0
		if d == 1 then
			local h = tonumber(fact["fs.hsi"]) or -1
			if h < 0 then
				text["fs.d_title"] = tr("Checks Unavailable")
				text["fs.d_body"] = tr("Device security checks are not available for this device. It is not possible to tell whether it meets hardware security requirements.")
			else
				h = math.min(h, 5)
				text["fs.d_title"] = HSI_T[h]
				text["fs.d_body"] = HSI_B[math.min(h, 2)]
			end
		elseif d == 2 then
			local b = tonumber(fact["fs.sb"]) or 2
			text["fs.d_title"] = SB_T[b]
			text["fs.d_body"] = SB_B[b]
		elseif d == 3 then
			text["fs.d_title"] = ""
			text["fs.d_body"] = HELP
		end
	end)
	on("fs.copy", function()
		pcall(sys.call, "clipboard.set", text["fs.report"] or "")
		after(3000, function() fact["fs.toast"] = false end)
	end)

	-- the logic does not hear its own facts: Device Security reads fwupd when it opens
	local old_go = go
	go = function(to, title)
		if to == 5 then fw = nil; open_ev = {}; read_fw() end
		old_go(to, title)
	end

	-- the alerts' destructive answers
	on("pv.confirm", function(k)
		k = tonumber(k) or 0
		local cmd = ({ "clear-history", "empty-trash", "purge-temp" })[k]
		fact["pv.alert"] = 0
		if cmd then run("python3", { TOOL, cmd }, function(out, code) if code ~= 0 then log("privacy:", cmd, out) end end) end
	end)
end
