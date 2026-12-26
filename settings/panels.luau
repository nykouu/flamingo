-- Flamingo Settings: the logic of the Wi-Fi, Bluetooth, Sound and Power
-- panels. It reads pleamar's services and GNOME's settings, fills the
-- panels' models, and carries their requests. The scene draws.
return function()
	local function call(...)
		local ok, err = pcall(sys.call, ...)
		if not ok then log("settings:", (...), "failed:", err) end
		return ok
	end
	local home = sys.ask("env", "HOME") or ""
	local TOOLS = home .. "/.config/pleamar/wm/tools/"
	local PG_WIFI, PG_BT, PG_SOUND, PG_POWER = 0, 1, 2, 3

	-- Flamingo Plasma: KDE's own settings where KWin reads its own (Displays,
	-- Mouse & Touchpad, Keyboard: settings/frame.plm st.kcm), in System
	-- Settings at that module
	local KCM = { [7] = "kcm_mouse", [8] = "kcm_keyboard", [15] = "kcm_kscreen" }
	run("sh", { "-c", 'case "$XDG_CURRENT_DESKTOP" in *KDE*) test -e "${XDG_CONFIG_HOME:-$HOME/.config}/flamingo/plasma.json";; *) false;; esac' },
		function(_, code) fact["st.plasma"] = code == 0 end)
	require("settings/edition").lite(function(v) fact["st.lite"] = v end)
	on("st.kcm", function(k)
		local m = KCM[tonumber(k) or -1]
		if m then run("systemsettings", { m }, function(out, code)
			if code ~= 0 then log("settings: System Settings:", out) end
		end) end
	end)
	local page = 0
	local function sub(title)
		text["st.sub_title"] = tr(title or "")
		fact["st.sub"] = true
	end

	---------------------------------------------------------------- Wi-Fi
	-- Sorted as the shell's menu sorts them (network.js): the one in use,
	-- then known ones, then by signal, secured first, by name.
	local function pct(s)
		s = tonumber(s) or 0
		if s <= 1 then s = s * 100 end -- pleamar 0.7.31 says 0..1
		return s
	end
	local function bucket(s)
		if s < 20 then return 0 elseif s < 40 then return 1 elseif s < 50 then return 2
		elseif s < 80 then return 3 else return 4 end
	end
	local net, nets, wifi_on = {}, {}, false
	local details = nil
	local function show_nets()
		local list = {}
		if wifi_on then
			for _, w in ipairs(net.networks or {}) do
				if w.ssid and w.ssid ~= "" then list[#list + 1] = w end
			end
		end
		table.sort(list, function(a, b)
			local x, y = a.active and 1 or 0, b.active and 1 or 0
			if x ~= y then return x > y end
			x, y = a.known and 1 or 0, b.known and 1 or 0
			if x ~= y then return x > y end
			x, y = pct(a.strength), pct(b.strength)
			if x ~= y then return x > y end
			x, y = a.secure and 1 or 0, b.secure and 1 or 0
			if x ~= y then return x > y end
			return tostring(a.ssid) < tostring(b.ssid)
		end)
		nets = {}
		local rows = {}
		for i = 1, math.min(#list, 24) do
			local w = list[i]
			nets[i] = w
			rows[i] = { ssid = w.ssid, bucket = bucket(pct(w.strength)), secure = w.secure and true or false,
				active = w.active and true or false, known = w.known and true or false }
		end
		model["wf.nets"] = rows
	end
	sys.watch("network", function(n)
		net = n or {}
		wifi_on = net.wifi == true
		fact["wf.on"] = wifi_on
		show_nets()
	end)
	local function scan()
		if page == PG_WIFI and wifi_on then call("network.scan") end
	end
	every(10000, scan)
	on("wf.toggle", function() call("network.wifi", not wifi_on) end)
	on("wf.pick", function(i)
		local w = nets[(tonumber(i) or -1) + 1]
		if not w or w.active then return end
		if w.known or not w.secure then
			call("network.connect", w.ssid)
		else
			-- a new secured network: the shell's password dialog asks
			-- (parts/modals/netauth.plm), as GNOME's network agent does
			call("say", "wm", "text na.request " .. w.ssid)
		end
	end)
	local SIGNAL = { [0] = "None", "Weak", "Ok", "Good", "Excellent" }
	on("wf.opts", function(i)
		local w = nets[(tonumber(i) or -1) + 1]
		if not w then return end
		details = w.ssid
		text["wf.d_name"] = w.ssid
		text["wf.d_signal"] = SIGNAL[bucket(pct(w.strength))]
		text["wf.d_security"] = w.secure and tr("Secured") or tr("None")
		sub(w.ssid)
	end)
	on("wf.forget", function()
		if details then call("network.forget", details) end
		details = nil
	end)

	-- Airplane Mode: every radio, through rfkill (as gnome-settings-daemon's
	-- rfkill plugin does)
	local air = false
	local function read_rfkill()
		run("rfkill", { "-J" }, function(out, code)
			if code ~= 0 then return end
			local any, all = false, true
			for soft in (out or ""):gmatch('"soft"%s*:%s*"(%a+)"') do
				any = true
				if soft ~= "blocked" then all = false end
			end
			air = any and all
			fact["wf.air"] = air
		end)
	end
	read_rfkill()
	on("wf.airplane", function()
		air = not air
		fact["wf.air"] = air
		run("rfkill", { air and "block" or "unblock", "all" }, function(out, code)
			if code ~= 0 then log("settings: rfkill:", out) end
			read_rfkill()
		end)
	end)

	-- NetworkManager's saved Wi-Fi connections (Known Wi-Fi Networks)
	local known = {}
	local function read_known()
		run("nmcli", { "-t", "-f", "UUID,TYPE,NAME", "connection", "show" }, function(out, code)
			if code ~= 0 then return end
			known = {}
			local rows = {}
			for line in (out or ""):gmatch("[^\n]+") do
				local uuid, kind, name = line:match("^([^:]+):([^:]+):(.*)$")
				if uuid and kind == "802-11-wireless" then
					name = name:gsub("\\:", ":")
					known[#known + 1] = { uuid = uuid, name = name }
				end
			end
			table.sort(known, function(a, b) return a.name:lower() < b.name:lower() end)
			for i, k in ipairs(known) do rows[i] = { name = k.name } end
			model["wf.knownl"] = rows
		end)
	end
	on("wf.known", read_known)
	on("wf.kforget", function(i)
		local k = known[(tonumber(i) or -1) + 1]
		if not k then return end
		run("nmcli", { "connection", "delete", "uuid", k.uuid }, function(out, code)
			if code ~= 0 then log("settings: nmcli:", out) end
			read_known()
		end)
	end)

	-- Connect to Hidden Network
	on("wf.hidden", function()
		local ssid, pw = text["wf.h_ssid"] or "", text["wf.h_pw"] or ""
		text["wf.h_pw"] = ""
		if ssid == "" then return end
		local args = { "device", "wifi", "connect", ssid, "hidden", "yes" }
		if pw ~= "" then args[#args + 1] = "password"; args[#args + 1] = pw end
		run("nmcli", args, function(out, code)
			if code ~= 0 then log("settings: hidden network:", out) end
		end)
	end)

	-- The hotspot: nmcli's own (a connection called "Hotspot")
	local hs = false
	local function read_hotspot()
		run("nmcli", { "-t", "-f", "NAME,TYPE", "connection", "show", "--active" }, function(out)
			local on = (out or ""):find("^Hotspot:802%-11%-wireless") ~= nil or (out or ""):find("\nHotspot:802%-11%-wireless") ~= nil
			hs = on
			fact["wf.hs"] = on
			if on then
				run("nmcli", { "-s", "-g", "802-11-wireless.ssid,802-11-wireless-security.psk", "connection", "show", "Hotspot" }, function(o2)
					local a, b = (o2 or ""):match("^([^\n]*)\n?([^\n]*)")
					text["wf.hs_cur_name"] = a or ""
					text["wf.hs_cur_pw"] = b or ""
				end)
			end
		end)
	end
	read_hotspot()
	on("fact:wf.dlg", function(v)
		if tonumber(v) ~= 2 then return end
		-- GNOME offers the computer's name and a made-up password
		text["wf.hs_name"] = text["bt.host"] ~= "" and text["bt.host"] or tr("Hotspot")
		local chars, pw = "abcdefghijkmnpqrstuvwxyz23456789", ""
		for _ = 1, 8 do
			local n = math.random(1, #chars)
			pw = pw .. chars:sub(n, n)
		end
		text["wf.hs_pw"] = pw
	end)
	on("wf.hotspot", function()
		local name, pw = text["wf.hs_name"] or "", text["wf.hs_pw"] or ""
		if name == "" then return end
		local args = { "device", "wifi", "hotspot", "ssid", name }
		if #pw >= 8 then args[#args + 1] = "password"; args[#args + 1] = pw end
		run("nmcli", args, function(out, code)
			if code ~= 0 then log("settings: hotspot:", out) end
			read_hotspot()
		end)
	end)
	on("wf.hs_off", function()
		run("nmcli", { "connection", "down", "Hotspot" }, function() read_hotspot() end)
	end)
	every(3000, function()
		if page == PG_WIFI then read_rfkill(); read_hotspot() end
	end)

	------------------------------------------------------------ Bluetooth
	local KINDS = {
		["audio-headphones"] = "Headphones", ["audio-headset"] = "Headset", ["audio-speakers"] = "Speakers",
		["audio-card"] = "Audio Device", ["input-mouse"] = "Mouse", ["input-keyboard"] = "Keyboard",
		["input-gaming"] = "Game Controller", ["input-tablet"] = "Tablet", ["phone"] = "Phone",
		["computer"] = "Computer", ["video-display"] = "Display", ["printer"] = "Printer",
		["camera-photo"] = "Camera", ["camera-video"] = "Video Camera", ["network-wireless"] = "Network",
	}
	local btd, devs, bt_on, scanning = {}, {}, false, false
	local pending = nil      -- the address a connection was asked for
	local shown_dev = nil    -- the device whose page is open
	local function show_devs()
		local list = {}
		if bt_on then
			for _, d in ipairs(btd.devices or {}) do
				if d.paired or (d.name and d.name ~= "") then list[#list + 1] = d end
			end
		end
		table.sort(list, function(a, b)
			local x, y = a.paired and 1 or 0, b.paired and 1 or 0
			if x ~= y then return x > y end
			x, y = a.connected and 1 or 0, b.connected and 1 or 0
			if x ~= y then return x > y end
			return tostring(a.name) < tostring(b.name)
		end)
		devs = {}
		local rows = {}
		for i = 1, math.min(#list, 32) do
			local d = list[i]
			devs[i] = d
			local state
			if d.connected then state = "Connected"
			elseif pending == d.address then state = "Connecting…"
			elseif d.paired then state = "Disconnected"
			else state = "Not Set Up" end
			rows[i] = { name = d.name or d.address or "", state = state, paired = d.paired and true or false }
			if d.connected and pending == d.address then pending = nil end
			if shown_dev and d.address == shown_dev then fact["bt.d_conn"] = d.connected and true or false end
		end
		model["bt.devs"] = rows
	end
	-- the adapter looks for devices while the panel is open, as GNOME's does
	local function discover()
		local want = page == PG_BT and bt_on
		if want ~= scanning then
			scanning = want
			call("bluetooth.scan", want)
		end
	end
	-- pairing: BlueZ's question, as the dialog shows it
	local PK = { pin = 1, passkey = 2, confirm = 3, display = 4, authorize = 5 }
	local pairing_id = nil
	local function show_pairing()
		local k = PK[btd.pairing or "none"] or 0
		if k > 0 then
			pairing_id = btd.pairing_id
			text["bt.pk_name"] = btd.pairing_name or btd.pairing_address or ""
			text["bt.pk_code"] = tostring(btd.pairing_code or "")
		else
			pairing_id = nil
		end
		fact["bt.pk"] = k
	end
	on("bt.ok", function()
		local k = PK[btd.pairing or "none"] or 0
		if not pairing_id or k == 0 then return end
		if k == 1 or k == 2 then
			call("bluetooth.answer", pairing_id, text["bt.pk_entry"] or "")
		else
			call("bluetooth.confirm", pairing_id)
		end
		fact["bt.pk"] = 0
	end)
	on("bt.no", function()
		if pairing_id then call("bluetooth.cancel", pairing_id) end
		fact["bt.pk"] = 0
	end)
	sys.watch("bluetooth", function(b)
		btd = b or {}
		show_pairing()
		bt_on = btd.powered == true
		fact["bt.present"] = btd.present == true
		fact["bt.on"] = bt_on
		show_devs()
		discover()
	end)
	run("sh", { "-c", "hostnamectl --pretty 2>/dev/null | grep . || cat /etc/hostname" }, function(out)
		text["bt.host"] = ((out or ""):gsub("%s+$", ""))
	end)
	on("bt.toggle", function() call("bluetooth.power", not bt_on) end)
	on("bt.pick", function(i)
		local d = devs[(tonumber(i) or -1) + 1]
		if not d then return end
		if d.paired then
			shown_dev = d.address
			text["bt.d_type"] = KINDS[d.icon or ""] or tr("Unknown")
			text["bt.d_addr"] = d.address or ""
			fact["bt.d_conn"] = d.connected and true or false
			sub(d.name or d.address)
		else
			pending = d.address
			call("bluetooth.connect", d.address)
			show_devs()
		end
	end)
	-- set up from Quick Settings' menu (tools/open-settings.py pair): its
	-- pairing asked here, where the dialog is
	local function pair_with(addr)
		if not addr or addr == "" then return end
		pending = addr
		call("bluetooth.connect", addr)
		show_devs()
	end
	on("bt.pair_go", function() pair_with(text["bt.pair_addr"]) end)
	do
		local addr = sys.ask("env", "FLAMINGO_BT_PAIR") or ""
		if addr ~= "" then after(500, function() pair_with(addr) end) end
	end
	on("bt.conn", function()
		if not shown_dev then return end
		for _, d in ipairs(btd.devices or {}) do
			if d.address == shown_dev then
				if d.connected then call("bluetooth.disconnect", d.address)
				else pending = d.address; call("bluetooth.connect", d.address) end
				fact["bt.d_conn"] = not d.connected
			end
		end
	end)
	on("bt.forget", function()
		if shown_dev then call("bluetooth.forget", shown_dev) end
		shown_dev = nil
	end)
	on("fact:st.sub", function(v) if not v then shown_dev = nil; details = nil end end)

	---------------------------------------------------------------- Sound
	local snd = {}
	-- the streams' icons: their names found as files (tools/icon-path.py), once each
	local icon_file, icon_asked = {}, {}
	local show_apps, read_balance
	local function find_icons(names)
		local want = {}
		for _, n in ipairs(names) do
			if n ~= "" and icon_file[n] == nil and not icon_asked[n] then icon_asked[n] = true; want[#want + 1] = n end
		end
		if #want == 0 then return end
		local args = { TOOLS .. "icon-path.py", "24" }
		for _, n in ipairs(want) do args[#args + 1] = n end
		run("python3", args, function(out)
			local i = 0
			for line in ((out or "") .. "\n"):gmatch("([^\n]*)\n") do
				i = i + 1
				if want[i] then icon_file[want[i]] = line end
			end
			if show_apps then show_apps() end
		end)
	end
	local outs, ins, apps = {}, {}, {}
	show_apps = function()
		local rows, names = {}, {}
		apps = {}
		for i, a2 in ipairs(snd.apps or {}) do
			if i > 24 then break end
			apps[i] = a2
			names[#names + 1] = a2.icon or ""
			rows[i] = { name = a2.name or "", title = a2.title or "", vol = tonumber(a2.volume) or 0, muted = a2.muted == true,
				icon = icon_file[a2.icon or ""] or "" }
		end
		model["sn.apps"] = rows
		find_icons(names)
	end
	sys.watch("audio", function(a)
		snd = a or {}
		fact["sn.vol_v"] = tonumber(snd.volume) or 0
		fact["sn.muted"] = snd.muted == true
		fact["sn.ivol_v"] = tonumber(snd.input) or 0
		fact["sn.imuted"] = snd.input_muted == true
		local function list(src, into, name_text)
			local rows, chosen = {}, ""
			for i, d in ipairs(src or {}) do
				into[i] = d
				rows[i] = { name = d.name or "", chosen = d.default and true or false }
				if d.default then chosen = d.name or "" end
			end
			for i = #rows + 1, #into do into[i] = nil end
			text[name_text] = chosen
			return rows
		end
		model["sn.outs"] = list(snd.outputs, outs, "sn.out_name")
		model["sn.ins"] = list(snd.inputs, ins, "sn.in_name")
		show_apps()
		read_balance()
	end)
	-- Balance: the default output's two channels, through pactl
	-- (pleamar sets both alike). 0 left … 1 right; the volume is the louder.
	local bal = 0
	read_balance = function()
		run("pactl", { "get-sink-volume", "@DEFAULT_SINK@" }, function(out, code)
			if code ~= 0 then fact["sn.has_bal"] = false; return end
			local two = (out or ""):find("front%-left") ~= nil and (out or ""):find("front%-right") ~= nil
			fact["sn.has_bal"] = two
			bal = tonumber((out or ""):match("balance%s+(%-?[%d%.]+)")) or 0
			fact["sn.bal_v"] = (bal + 1) / 2
		end)
	end
	local function set_channels(v, b)
		local l = v * math.min(1, 1 - b)
		local r = v * math.min(1, 1 + b)
		run("pactl", { "set-sink-volume", "@DEFAULT_SINK@", math.floor(l * 100 + 0.5) .. "%", math.floor(r * 100 + 0.5) .. "%" }, function() end)
	end
	on("sn.bal", function(v)
		local b = (tonumber(v) or 0.5) * 2 - 1
		if math.abs(b) < 0.05 then b = 0 end -- the centre mark holds it
		bal = b
		fact["sn.bal_v"] = (b + 1) / 2
		set_channels(tonumber(snd.volume) or 0, b)
	end)
	on("sn.vol", function(v)
		v = tonumber(v) or 0
		fact["sn.vol_v"] = v
		if snd.muted and v > 0 then call("audio.mute", false) end
		if bal ~= 0 then set_channels(v, bal) else call("audio.volume", v) end
	end)
	-- Test: freedesktop's channel sounds, each on its own speaker
	local SOUNDS = "/usr/share/sounds/freedesktop/stereo/"
	on("sn.test", function(c)
		local side = (tonumber(c) or 0) == 0 and "front-left" or "front-right"
		run("paplay", { "--channel-map=" .. side, SOUNDS .. "audio-channel-" .. side .. ".oga" }, function(out, code)
			if code ~= 0 then log("settings: paplay:", out) end
		end)
	end)
	on("sn.mute", function() call("audio.mute") end)
	-- Sounds › Volume Change Sound: kept, and the shell told at once
	run("python3", { TOOLS .. "flamingo-conf.py", "get-all" }, function(out, code)
		if code == 0 then fact["sn.vsound_on"] = not (("\n" .. (out or "")):find("\nvolume_sound=0", 1, true)) end
	end)
	on("sn.vsound", function()
		after(30, function()   -- (the scene has flipped it)
			local v = fact["sn.vsound_on"] == true
			run("python3", { TOOLS .. "flamingo-conf.py", "set", "volume_sound", v and "1" or "0" }, function(out, code)
				if code ~= 0 then log("settings: settings.conf:", out) end
			end)
			run("pleamar", { "--say", "wm", "fact ui.vsound " .. tostring(v) }, function() end)
		end)
	end)
	-- Input › Test Microphone: tools/mic-test.py lets it be heard live, a
	-- line to it ends that
	local mic
	local function mic_end(id, failed)
		if mic ~= id then return end
		mic = nil
		fact["sn.ml"] = 0
		fact["sn.mt"] = failed and 2 or 0
	end
	on("sn.mictest", function()
		if mic then write(mic, "quit\n") return end
		local id, failed
		id = spawn("python3", { TOOLS .. "mic-test.py" }, function(line)
			line = line or ""
			local l = line:match("^l ([%d.]+)")
			if l then fact["sn.ml"] = tonumber(l) or 0
			elseif line == "on" then fact["sn.mt"] = 1
			elseif line:match("^fail") then failed = true; log("settings: microphone:", line) end
		end, function() mic_end(id, failed) end, { stdin = "open" })
		mic = id
	end)
	on("sn.micstop", function() if mic then write(mic, "quit\n") end end)
	on("sn.ivol", function(v)
		v = tonumber(v) or 0
		fact["sn.ivol_v"] = v
		call("audio.input", v)
	end)
	on("sn.imute", function() call("audio.input_mute") end)
	on("sn.out", function(i)
		local d = outs[(tonumber(i) or -1) + 1]
		if d then call("audio.default", d.id) end
	end)
	on("sn.in", function(i)
		local d = ins[(tonumber(i) or -1) + 1]
		if d then call("audio.default", d.id) end
	end)
	-- the stream's row and its volume, packed in one number (row * 1000 + volume * 999)
	on("sn.avol", function(code)
		code = tonumber(code) or 0
		local a = apps[math.floor(code / 1000) + 1]
		if a then call("audio.app_volume", a.id, (code % 1000) / 999) end
	end)
	on("sn.amute", function(i)
		local a = apps[(tonumber(i) or -1) + 1]
		if a then call("audio.app_mute", a.id) end
	end)

	---------------------------------------------------------------- Power
	sys.watch("battery", function(b)
		b = b or {}
		fact["pw.bat"] = b.present == true
		fact["pw.level"] = tonumber(b.percent) or 0
		fact["pw.charging"] = b.charging == true
	end)
	-- power-profiles-daemon, as the Power Mode group shows it
	local PROFILES = { performance = 0, balanced = 1, ["power-saver"] = 2 }
	local NAMES = { [0] = "performance", "balanced", "power-saver" }
	local function read_profiles()
		run("powerprofilesctl", { "list" }, function(out, code)
			if code ~= 0 then fact["pw.ppd"] = false; return end
			fact["pw.ppd"] = true
			fact["pw.has_perf"] = (out or ""):find("performance:") ~= nil
			for line in (out or ""):gmatch("[^\n]+") do
				local star, name = line:match("^(%*?)%s*([%w%-]+):%s*$")
				if star == "*" and PROFILES[name] then fact["pw.profile"] = PROFILES[name] end
			end
		end)
	end
	read_profiles()
	every(5000, function() if page == PG_POWER then read_profiles() end end)
	on("pw.mode", function(k)
		local name = NAMES[tonumber(k) or 1]
		if name then run("powerprofilesctl", { "set", name }, function() read_profiles() end) end
	end)
	-- Screen Blank: GNOME's idle-delay, and pleamar-wm's `idle off-after`
	local BLANK = { [0] = 60, 120, 180, 240, 300, 480, 600, 720, 900, 0 }
	run("gsettings", { "get", "org.gnome.desktop.session", "idle-delay" }, function(out)
		local n = tonumber((out or ""):match("(%d+)%s*$"))
		if not n then return end
		for k = 0, 9 do
			if BLANK[k] == n then fact["pw.blank_k"] = k end
		end
	end)
	on("pw.blank", function(k)
		local n = BLANK[tonumber(k) or 4] or 300
		run("gsettings", { "set", "org.gnome.desktop.session", "idle-delay", tostring(n) }, function() end)
		-- the shell fades for 10 s from idle-delay and then the monitors go off
		-- (screenShield.js STANDARD_FADE_TIME): pleamar-wm's off-after is 10 s later
		call("say", "wm", "fact idle.k " .. tostring(tonumber(k) or 4))
		run("sh", { TOOLS .. "set-idle.sh", tostring(n > 0 and n + 10 or 0) }, function(out, code)
			if code ~= 0 then log("settings: session.conf not changed:", out) end
		end)
	end)
	-- Show Battery Percentage: GNOME's key; the shell's top bar is told
	local show_pct = false
	run("gsettings", { "get", "org.gnome.desktop.interface", "show-battery-percentage" }, function(out)
		show_pct = (out or ""):match("true") ~= nil
		fact["pw.show_pct"] = show_pct
	end)
	on("pw.pct", function()
		show_pct = not show_pct
		fact["pw.show_pct"] = show_pct
		run("gsettings", { "set", "org.gnome.desktop.interface", "show-battery-percentage", tostring(show_pct) }, function() end)
		call("say", "wm", "fact tb.bat_pct " .. tostring(show_pct))
	end)

	-- Automatic Suspend and the power button: Flamingo's own settings file
	-- (gnome-settings-daemon's schema is not installed); the shell is told
	local CONF = TOOLS .. "flamingo-conf.py"
	local DELAY_S = { [0] = 900, 1200, 1500, 1800, 2700, 3600, 4800, 5400, 6000, 7200 }
	local DELAY_K = {}
	for k, v in pairs(DELAY_S) do DELAY_K[v] = k end
	local BUTTONS = { [0] = "suspend", "poweroff", "nothing" }
	local BUTTON_K = { suspend = 0, poweroff = 1, nothing = 2 }
	local su = { bat_on = true, bat_k = 0, ac_on = false, ac_k = 0 }
	run("python3", { CONF, "get-all" }, function(out, code)
		if code ~= 0 then return end
		local c = {}
		for k, v in (out or ""):gmatch("([%w_.]+)=([^\n]*)") do c[k] = v end
		if c["suspend.battery"] then su.bat_on = c["suspend.battery"] == "1" end
		if c["suspend.battery_delay"] then su.bat_k = DELAY_K[tonumber(c["suspend.battery_delay"]) or 900] or 0 end
		if c["suspend.ac"] then su.ac_on = c["suspend.ac"] == "1" end
		if c["suspend.ac_delay"] then su.ac_k = DELAY_K[tonumber(c["suspend.ac_delay"]) or 900] or 0 end
		fact["pw.sb_on"] = su.bat_on
		fact["pw.sb_k"] = su.bat_k
		fact["pw.sa_on"] = su.ac_on
		fact["pw.sa_k"] = su.ac_k
		fact["pw.btn"] = BUTTON_K[c["power_button"] or "suspend"] or 0
	end)
	local function conf(key, value)
		run("python3", { CONF, "set", key, value }, function(out, code)
			if code ~= 0 then log("settings: settings.conf:", out) end
		end)
	end
	-- the facts are the scene's: read back what it changed
	on("fact:pw.sb_on", function(v) su.bat_on = v == true end)
	on("fact:pw.sa_on", function(v) su.ac_on = v == true end)
	on("fact:pw.sb_k", function(v) su.bat_k = tonumber(v) or 0 end)
	on("fact:pw.sa_k", function(v) su.ac_k = tonumber(v) or 0 end)
	on("pw.susp", function()
		after(50, function()
			conf("suspend.battery", su.bat_on and "1" or "0")
			conf("suspend.battery_delay", tostring(DELAY_S[su.bat_k] or 900))
			conf("suspend.ac", su.ac_on and "1" or "0")
			conf("suspend.ac_delay", tostring(DELAY_S[su.ac_k] or 900))
			call("say", "wm", "fact su.bat_on " .. tostring(su.bat_on))
			call("say", "wm", "fact su.bat_k " .. su.bat_k)
			call("say", "wm", "fact su.ac_on " .. tostring(su.ac_on))
			call("say", "wm", "fact su.ac_k " .. su.ac_k)
		end)
	end)
	on("pw.button", function(k)
		k = tonumber(k) or 0
		conf("power_button", BUTTONS[k] or "suspend")
		call("say", "wm", "fact pb.action " .. k)
	end)

	------------------------------------------------------------ the pages
	on("fact:st.page", function(p)
		page = tonumber(p) or 0
		discover()
		scan()
		if page == PG_POWER then read_profiles() end
		if page == PG_WIFI then read_rfkill(); read_hotspot() end
		if page == PG_SOUND then read_balance() end
	end)
	scan()
end
