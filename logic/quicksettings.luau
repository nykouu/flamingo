-- What the quick settings menu asks of the system. The scene draws and keeps
-- its own state; this only carries the requests.
return function()
	local wifi, bt = false, false
	local function call(...)
		local ok, err = pcall(sys.call, ...)
		if not ok then log("quick settings:", (...), "failed:", err) end
	end

	-- ---- Flamingo Settings on a panel (-1: as it was). One Settings, as
	-- gnome-control-center is one: a running one is told the panel and raised.
	local function now(kind, name)
		local ok, v = pcall(function() return (kind == "text" and text or fact)[name] end)
		return ok and v or nil
	end
	on("st.open", function(page)
		page = tonumber(page) or -1
		for i = 0, 15 do
			if now("fact", "win." .. i .. ".open") == true and now("text", "win." .. i .. ".app") == "org.flamingo.Settings" then
				if page >= 0 then
					local home = sys.ask("env", "HOME") or ""
					run("python3", { home .. "/.config/pleamar/wm/tools/say-settings.py", "fact st.page " .. page, "fact st.sub false" }, function(out, code)
						if code ~= 0 then log("quick settings: Settings did not hear the panel:", code, out) end
					end, { errors = true })
				end
				fact["st.raise"] = i
				return
			end
		end
		local cmd = "pleamar --scene $HOME/.config/pleamar/wm/settings.plm --no-hud --answer-as flamingo-settings"
		if page >= 0 then cmd = "env FLAMINGO_SETTINGS_PANEL=" .. page .. " " .. cmd end
		text["st.launch"] = cmd
		fact["st.go"] = (tonumber(fact["st.go"]) or 0) + 1
	end)

	-- ---- The Wi-Fi menu (network.js): known networks first, then the
	-- stronger, then the secure ones, then by name; at most 8
	-- (MAX_VISIBLE_NETWORKS). Signal icons as signalToIcon() buckets them.
	local networks, shown_nets = {}, {}
	local asking = nil                  -- the network whose password was asked
	local function bucket(s)
		if s < 20 then return 0 elseif s < 40 then return 1 elseif s < 50 then return 2
		elseif s < 80 then return 3 else return 4 end
	end
	local function pct(s)
		s = tonumber(s) or 0
		if s <= 1 then s = s * 100 end
		return s
	end
	local function show_nets()
		local list = {}
		if wifi then
			for _, w in ipairs(networks) do
				if w.ssid and w.ssid ~= "" then list[#list + 1] = w end
			end
		end
		table.sort(list, function(a, b)
			local ka, kb = a.known and 1 or 0, b.known and 1 or 0
			if ka ~= kb then return ka > kb end
			local sa, sb = pct(a.strength), pct(b.strength)
			if sa ~= sb then return sa > sb end
			local ea, eb = a.secure and 1 or 0, b.secure and 1 or 0
			if ea ~= eb then return ea > eb end
			return tostring(a.ssid) < tostring(b.ssid)
		end)
		shown_nets = {}
		local rows = {}
		for i = 1, math.min(#list, 8) do
			local w = list[i]
			shown_nets[i] = w
			rows[i] = { ssid = w.ssid, bucket = bucket(pct(w.strength)), secure = w.secure and true or false, active = w.active and true or false }
		end
		model.qsnets = rows
	end
	sys.watch("network", function(n)
		if n.wifi ~= nil then wifi = n.wifi end
		if n.networks ~= nil then networks = n.networks end
		show_nets()
		-- a wrong password: ask again (NetworkAgent asks for new secrets)
		if asking and n.error == "password" then
			text["na.ssid"] = asking
			text["na.pw"] = ""
			fact["na.wrong"] = true
			fact["na.open"] = true
		end
		if asking and n.networks ~= nil then
			for _, w in ipairs(n.networks) do
				if w.ssid == asking and w.active then asking = nil end
			end
		end
	end)
	on("qs.scan", function() call("network.scan") end)
	on("qs.net_pick", function(i)
		local w = shown_nets[(tonumber(i) or -1) + 1]
		if not w or w.active then return end
		if w.known or not w.secure then
			call("network.connect", w.ssid)
		else
			-- a new secure network: the password dialog (networkAgent.js)
			asking = w.ssid
			text["na.ssid"] = w.ssid
			text["na.pw"] = ""
			fact["na.wrong"] = false
			fact["na.open"] = true
		end
	end)
	on("na.connect", function()
		if not asking then return end
		call("network.connect", asking, text["na.pw"])
		text["na.pw"] = ""
	end)
	on("na.cancel", function() asking = nil; text["na.pw"] = "" end)
	-- Settings › Wi-Fi picked a secured network never joined: ask here, as
	-- GNOME's network agent (the shell's) does
	on("text:na.request", function(ssid)
		if not ssid or ssid == "" then return end
		text["na.request"] = ""
		asking = ssid
		text["na.ssid"] = ssid
		text["na.pw"] = ""
		fact["na.wrong"] = false
		fact["na.open"] = true
	end)

	-- ---- The Bluetooth menu (bluetooth.js): paired devices, connected
	-- first; the toggle's subtitle is the connected one's name, or
	-- "N Connected". While it is open the adapter looks for devices, as
	-- Settings' Bluetooth page does, and those it finds (named, not paired)
	-- follow the paired ones: one is set up in Settings, whose pairing
	-- dialog asks what BlueZ asks (tools/open-settings.py pair).
	local shown_bt = {}
	local bt_scanning = false
	local bt_discover            -- (below)
	local icons = {
		["audio-headphones"] = 1, ["audio-headset"] = 2, ["audio-speakers"] = 3, ["audio-card"] = 4,
		["input-mouse"] = 5, ["input-keyboard"] = 6, ["input-gaming"] = 7, ["input-tablet"] = 8,
		["phone"] = 9, ["computer"] = 10, ["video-display"] = 11, ["printer"] = 12,
		["camera-photo"] = 13, ["camera-video"] = 13, ["network-wireless"] = 14,
	}
	local devices = {}
	local function show_bt()
		local list = {}
		if bt then
			for _, d in ipairs(devices) do
				if d.paired or (bt_scanning and d.name and d.name ~= "") then list[#list + 1] = d end
			end
		end
		table.sort(list, function(a, b)
			local pa, pb = a.paired and 1 or 0, b.paired and 1 or 0
			if pa ~= pb then return pa > pb end
			local ca, cb = a.connected and 1 or 0, b.connected and 1 or 0
			if ca ~= cb then return ca > cb end
			return tostring(a.name) < tostring(b.name)
		end)
		shown_bt = {}
		local rows, on_names = {}, {}
		for i = 1, math.min(#list, 8) do
			local d = list[i]
			shown_bt[i] = d
			rows[i] = { name = d.name or d.address or "", icon = icons[d.icon or ""] or 0, connected = d.connected and true or false,
				state = (not d.paired) and 2 or (d.connected and 1 or 0) }
		end
		for _, d in ipairs(list) do
			if d.connected then on_names[#on_names + 1] = d.name or "" end
		end
		model.qsbt = rows
		fact["qs.bt_n_on"] = #on_names
		if #on_names == 1 then text["qs.bt_sub"] = on_names[1]
		elseif #on_names > 1 then text["qs.bt_sub"] = (tr("{n} Connected"):gsub("{n}", tostring(#on_names)))
		else text["qs.bt_sub"] = "" end
	end
	local devbat = require("logic/devicebattery")
	sys.watch("bluetooth", function(b)
		if b.powered ~= nil then bt = b.powered end
		if b.devices ~= nil then devices = b.devices end
		if bt_discover then bt_discover() end
		show_bt()
		devbat.bluetooth(bt and devices or {})
	end)
	devbat.start()
	on("qs.bt_pick", function(i)
		local d = shown_bt[(tonumber(i) or -1) + 1]
		if not d then return end
		if not d.paired then
			-- (set up in Settings: its pairing dialog shows the code to compare)
			fact["menu.open"] = "none"
			local home = sys.ask("env", "HOME") or ""
			run("python3", { home .. "/.config/pleamar/wm/tools/open-settings.py", "pair", d.address or "" }, function() end)
			return
		end
		call(d.connected and "bluetooth.disconnect" or "bluetooth.connect", d.address)
	end)
	-- (looking for devices while the menu is open, and only then)
	bt_discover = function()
		local want = bt and fact["qs.sub"] == "bt" and fact["menu.open"] == "quick"
		if want ~= bt_scanning then
			bt_scanning = want
			pcall(sys.call, "bluetooth.scan", want)
			show_bt()
		end
	end
	on("fact:qs.sub", bt_discover)
	on("fact:menu.open", bt_discover)

	on("qs.volume", function(v) sys.call("audio.volume", (tonumber(v) or 0) * (tonumber(fact["au.vmax"]) or 1)) end)
	on("qs.mute", function() sys.call("audio.mute") end)
	-- the microphone: its slider and mute (shown while something records)
	on("qs.mic", function(v) pcall(sys.call, "audio.input", v) end)
	on("qs.mic_mute", function() pcall(sys.call, "audio.input_mute") end)
	-- is something recording? (tools/mic-watch.py: volume.js _maybeShowInput)
	local mic_home = sys.ask("env", "HOME") or ""
	-- (it ends when the sound server goes away, a restart of PipeWire say:
	-- started again, a little later each time, a few times)
	local mic_tries = 0
	local function mic_watch()
		local started = os.time()
		local mic_ok, mic_err = pcall(spawn, "python3", { mic_home .. "/.config/pleamar/wm/tools/mic-watch.py" }, function(line)
			fact["mic.rec"] = (line or ""):match("^1") ~= nil
		end, function(_, code)
			log("mic-watch ended", tostring(code))
			fact["mic.rec"] = false
			-- (one that ran for a while starts the count again)
			if os.time() - started > 60 then mic_tries = 0 end
			mic_tries = mic_tries + 1
			if mic_tries <= 6 then after(5000 * mic_tries, mic_watch) end
		end)
		if not mic_ok then log("mic-watch:", mic_err) end
	end
	mic_watch()
	-- qs.brightness: logic/osd.luau (it sets it through logind when pleamar cannot)
	on("qs.wifi", function() sys.call("network.wifi", not wifi) end)
	on("qs.bluetooth", function() sys.call("bluetooth.power", not bt) end)
	on("qs.suspend", function() sys.call("session.suspend") end)
	-- the end-session dialog, confirmed (or its 60 seconds ran out)
	on("es.confirm", function(kind)
		-- the payload of an enum fact is its place (restart 0, poweroff 1,
		-- logout 2); its name is accepted too
		local by_place = { [0] = "reboot", [1] = "poweroff", [2] = "logout" }
		local by_name = { restart = "reboot", poweroff = "poweroff", logout = "logout" }
		local what = by_place[tonumber(kind) or -1] or by_name[kind]
		-- (Log Out is the scene's own `quit` now: parts/modals/endsession.plm)
		if not what then
			log("end session: unknown choice", kind)
			return
		end
		local ok, err = pcall(sys.call, "session." .. what)
		if not ok then log("end session: session." .. what .. " failed:", err) end
	end)

	-- Running programs follow the style and the accent without being started
	-- again: with no theme on, theme.py live gives GTK 3 and Qt Adwaita's
	-- colours for them and has GTK and Qt read their colours again (a theme's
	-- own apply or toggle does the same). Changes 50 ms apart run once.
	local TOOLS = (sys.ask("env", "HOME") or "") .. "/.config/pleamar/wm/tools/"
	local live_gen = 0
	local function live()
		live_gen = live_gen + 1
		local mine = live_gen
		after(50, function()
			if mine ~= live_gen then return end
			run("python3", { TOOLS .. "theme.py", "live" }, function(out, code)
				if code ~= 0 then log("live style: theme.py live:", out) return end
				-- with a theme on: the see-through backgrounds of Window Effect
				-- take the new colours (reload_gtk does it with no theme)
				if (out or ""):match("theme") and fact["ui.fx"] ~= nil and (tonumber(fact["ui.fx"]) or 0) > 0 then
					run("python3", { TOOLS .. "gtk-extras.py", "apply" }, function() end)
				end
			end, { errors = true })
		end)
	end
	-- Dark Style: tell the programs too, as GNOME does with color-scheme.
	on("fact:style", function(v)
		local scheme = ({ default = "default", light = "prefer-light", dark = "prefer-dark" })[v]
		if not scheme then return end
		if v ~= "dark" then fact["qs.off_light"] = (v == "light") end
		run("gsettings", { "set", "org.gnome.desktop.interface", "color-scheme", scheme }, live)
	end)
	-- the accent (Settings sets accent-color and tells the shell)
	on("fact:accent", live)
end
