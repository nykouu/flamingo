-- Flamingo Settings › Network: NetworkManager through nmcli (wired devices,
-- VPN connections, the connection editor) and GNOME's proxy settings
-- (org.gnome.system.proxy). The scene: settings/network.plm.
return function()
	local home = sys.ask("env", "HOME") or ""
	local TOOLS = home .. "/.config/pleamar/wm/tools/"
	local PG = 10
	local read_proxy -- (Proxy, below)

	-- nmcli -t: fields split on unescaped ':'
	local function fields(line)
		local out, cur, i = {}, "", 1
		while i <= #line do
			local c = line:sub(i, i)
			if c == "\\" and i < #line then
				cur = cur .. line:sub(i + 1, i + 1); i = i + 2
			elseif c == ":" then
				out[#out + 1] = cur; cur = ""; i = i + 1
			else
				cur = cur .. c; i = i + 1
			end
		end
		out[#out + 1] = cur
		return out
	end
	local function lines(s)
		local t = {}
		for l in (s or ""):gmatch("[^\n]+") do t[#t + 1] = l end
		return t
	end

	---------------------------------------------------------------- the page
	local eth = {}    -- { iface, state, conn, uuid, speed }
	local vpns = {}   -- { name, uuid, on, type }
	local conns = {}  -- every connection: { name, uuid, type, device, active }
	local testing = false
	local held = nil  -- the VPN whose kill switch holds everything back now (its uuid)
	local partial = nil -- the one that is up with a kill switch and carries only its own network

	-- panel_device_status_to_localized_string (panels/network/panel-common.c)
	local STATUS = {
		["connected"] = "Connected", ["connecting"] = "Connecting", ["disconnected"] = "Disconnected",
		["deactivating"] = "Disconnecting", ["unavailable"] = "Cable unplugged", ["unmanaged"] = "Unmanaged",
		["failed"] = "Connection failed",
	}
	local function show()
		if testing then return end
		local rows = {}
		for i, d in ipairs(eth) do
			local st = d.state:match("^connecting") and "connecting" or d.state:match("^connected") and "connected" or d.state
			local s = STATUS[st] or "Unavailable"
			if st ~= "unavailable" and d.speed and d.speed > 0 then s = s .. " - " .. d.speed .. " Mb/s" end
			local has = false
			for _, c in ipairs(conns) do
				if c.type == "802-3-ethernet" and (c.device == "" or c.device == d.iface) then has = true end
			end
			rows[i] = { status = s, on = (st == "connected" or st == "connecting"), avail = st ~= "unavailable" and st ~= "unmanaged", has = has }
		end
		model["nweth"] = rows
		local vr = {}
		for i, v in ipairs(vpns) do vr[i] = { name = v.name, on = v.on, blk = v.uuid == held } end
		model["nwvpn"] = vr
	end

	local function refresh()
		run("nmcli", { "-t", "-f", "DEVICE,TYPE,STATE,CONNECTION", "device" }, function(out, code)
			if code ~= 0 then fact["nw.ok"] = false; return end
			fact["nw.ok"] = true
			local found = {}
			for _, l in ipairs(lines(out)) do
				local f = fields(l)
				if f[2] == "ethernet" then
					local d = { iface = f[1], state = (f[3] or ""):gsub(" %(.*%)", ""), conn = f[4] or "" }
					for _, old in ipairs(eth) do if old.iface == d.iface then d.speed = old.speed end end
					found[#found + 1] = d
				end
			end
			eth = found
			for _, d in ipairs(eth) do
				run("nmcli", { "-t", "-f", "CAPABILITIES.SPEED", "device", "show", d.iface }, function(o)
					d.speed = tonumber((o or ""):match("(%d+)")) or 0
					show()
				end)
			end
			run("nmcli", { "-t", "-f", "NAME,UUID,TYPE,DEVICE,ACTIVE", "connection", "show" }, function(o, c2)
				if c2 ~= 0 then return end
				conns, vpns = {}, {}
				for _, l in ipairs(lines(o)) do
					local f = fields(l)
					local c = { name = f[1], uuid = f[2], type = f[3], device = f[4] or "", active = f[5] == "yes" }
					conns[#conns + 1] = c
					if c.type == "vpn" or c.type == "wireguard" then
						vpns[#vpns + 1] = { name = c.name, uuid = c.uuid, on = c.active, type = c.type }
					end
				end
				show()
			end)
			-- (the kill switch's state: tools/vpn-split.py writes it)
			run("sh", { "-c", 'cat "/run/flamingo-vpn/$(id -un).json" 2>/dev/null' }, function(o, c3)
				local ok, v = pcall(json.decode, o or "")
				v = c3 == 0 and ok and type(v) == "table" and v or {}
				held = v.blocked == true and v.uuid or nil
				partial = v.partial
				show()
			end)
			show()
		end)
	end

	local function here() return fact["st.page"] == PG end
	on("fact:st.page", function(p) if p == PG then refresh(); read_proxy() end end)
	after(100, function() if here() then refresh() end end)
	every(3000, function() if here() and not fact["ed.open"] then refresh() end end)

	on("nw.dev_sw", function(i)
		local d = eth[(tonumber(i) or -1) + 1]
		if not d then return end
		local on = d.state:match("^connect") ~= nil
		run("nmcli", { "device", on and "disconnect" or "connect", d.iface }, function(out, code)
			if code ~= 0 then log("network:", out) end
			refresh()
		end)
	end)
	on("nw.vpn_sw", function(j)
		local v = vpns[(tonumber(j) or -1) + 1]
		if not v then return end
		run("nmcli", { "connection", v.on and "down" or "up", "uuid", v.uuid }, function(out, code)
			if code ~= 0 then log("network:", out) end
			refresh()
		end)
	end)

	---------------------------------------------------------------- the editor
	local ed = nil -- { uuid, iface, kind = "wired" | "vpn" }
	local function last_used(ts)
		ts = tonumber(ts) or 0
		if ts == 0 then return "never" end
		local now = os.time()
		local days = math.floor((now - ts) / 86400)
		if days <= 0 then return "today" elseif days == 1 then return "yesterday" end
		return days .. " days ago"
	end
	local function prefix_to_mask(p)
		p = tonumber(p) or 24
		local m = {}
		for i = 1, 4 do
			local b = math.min(math.max(p - (i - 1) * 8, 0), 8)
			m[i] = 256 - 2 ^ (8 - b)
		end
		return string.format("%d.%d.%d.%d", m[1], m[2], m[3], m[4])
	end
	local function mask_to_prefix(s)
		s = s or ""
		if s:match("^%d+$") then return tonumber(s) end
		local n = 0
		for o in s:gmatch("%d+") do
			o = tonumber(o)
			while o > 0 do n = n + (o % 2); o = math.floor(o / 2) end
		end
		return n
	end
	local METHODS = { [0] = "auto", "link-local", "manual", "disabled", "shared" }

	---------------------------------------------------------------- split tunneling
	-- (a VPN's: tools/vpn-split-conf.py keeps the choices, the root helper
	-- tools/vpn-split.py does it; the app list is Apps' own, tools/apps-panel.py)
	local SPLIT = TOOLS .. "vpn-split-conf.py"
	local MODES = { [0] = "off", [1] = "exclude", [2] = "include" }
	local sp_apps = nil        -- every app: { id, name, icon }, once read
	local sp_on = {}           -- the chosen ones, by desktop id
	local sp_mode0 = 0         -- the mode as it was saved
	local sp_never0 = nil      -- ed.never before Only These Apps turned it on (this editor)
	local sp_gen = 0           -- the editor these answers are for
	local kill0 = false        -- the kill switch as it was saved
	local function sp_show()
		if not sp_apps then return end
		local rows = {}
		for _, a in ipairs(sp_apps) do rows[#rows + 1] = { name = a.name, icon = a.icon or "", on = sp_on[a.id] == true } end
		model["edsp"] = rows
		fact["ed.splo"] = true
	end
	local function sp_load(uuid)
		sp_on = {}
		sp_mode0, sp_never0 = 0, nil
		sp_gen = sp_gen + 1
		local mine = sp_gen
		fact["ed.spm"] = 0
		kill0 = false
		fact["ed.kill"] = false
		fact["ed.ksok"] = false
		text["ed.ksub"] = ""
		run("python3", { SPLIT, "get", uuid }, function(out, code)
			-- (another connection's editor opened meanwhile: not its apps)
			if mine ~= sp_gen then return end
			local ok, v = pcall(json.decode, out or "")
			if code ~= 0 or not ok or type(v) ~= "table" then return end
			for k, m in pairs(MODES) do if m == v.mode then fact["ed.spm"] = k; sp_mode0 = k end end
			for _, id in ipairs(v.apps or {}) do sp_on[id] = true end
			local h = ({ missing = 0, stopped = 1, running = 2, old = 2 })[v.helper or ""] or 0
			kill0 = v.kill == true
			fact["ed.kill"] = kill0
			fact["ed.ksok"] = v.helper == "running"
			text["ed.ksub"] = v.helper == "stopped" and tr("Flamingo’s VPN helper is not running")
				or v.helper ~= "running" and tr("Needs a newer VPN helper: flamingo update installs it")
				or partial == uuid and tr("This VPN carries only its own network: there is nothing to block")
				or tr("Blocks internet access if this VPN disconnects by itself")
			fact["ed.sph"] = h
			local user = sys.ask("env", "USER") or "USER"
			text["ed.spnote"] = h == 0 and tr("Not installed: flamingo update installs it")
				or ("Not running: sudo systemctl enable --now flamingo-vpn-split@" .. user)
			sp_show()
		end)
		if not sp_apps then
			run("python3", { TOOLS .. "apps-panel.py", "list" }, function(out, code)
				local ok, v = pcall(json.decode, out or "")
				if code == 0 and ok and type(v) == "table" then sp_apps = v end
				sp_show()
			end)
		end
	end
	on("ed.sp_app", function(i)
		local a = sp_apps and sp_apps[(tonumber(i) or -1) + 1]
		if not a then return end
		sp_on[a.id] = not sp_on[a.id] or nil
		sp_show()
	end)
	-- only these apps through the VPN: it cannot stay the default route.
	-- Back to Off or Exclude Apps, it is the default route again as it was
	-- (left on, nothing went through the VPN: Exclude Apps excluded all)
	on("ed.sp_mode", function(k)
		k = tonumber(k) or 0
		if k == 2 then
			if sp_never0 == nil then sp_never0 = fact["ed.never"] == true end
			fact["ed.never"] = true
		elseif sp_never0 ~= nil then
			fact["ed.never"] = sp_never0
			sp_never0 = nil
		elseif sp_mode0 == 2 then
			fact["ed.never"] = false
		end
	end)
	local function sp_save(uuid)
		local args = { SPLIT, "set", uuid, MODES[tonumber(fact["ed.spm"]) or 0] or "off" }
		for id in pairs(sp_on) do args[#args + 1] = id end
		local kill = fact["ed.kill"] == true
		run("python3", args, function(out, code)
			if code ~= 0 then log("network: split tunneling:", out) end
			-- (after it: the two write the same file)
			if kill == kill0 then return end
			kill0 = kill
			run("python3", { SPLIT, "kill", uuid, kill and "on" or "off" }, function(o, c)
				if c ~= 0 then log("network: kill switch:", o) end
			end)
		end)
	end

	-- what the other pages say, as nmcli's words: { property, value }
	local function choices()
		local c = {}
		local function add(k, v) c[#c + 1] = { k, v } end
		local name = (text["ed.title"] or ""):match("^%s*(.-)%s*$")
		if name ~= "" then add("connection.id", name) end
		add("connection.autoconnect", fact["ed.auto"] and "yes" or "no")
		add("connection.metered", fact["ed.metered"] and "yes" or "unknown")
		add("ipv4.method", METHODS[tonumber(fact["ed.m4"]) or 0] or "auto")
		add("ipv4.ignore-auto-dns", fact["ed.adns"] and "no" or "yes")
		add("ipv4.ignore-auto-routes", fact["ed.aroutes"] and "no" or "yes")
		add("ipv4.never-default", fact["ed.never"] and "yes" or "no")
		add("ipv4.dns", (text["ed.dns"] or ""):gsub("%s", "") .. "")
		add("ipv4.dns-search", (text["ed.search"] or ""):gsub("%s", "") .. "")
		add("connection.permissions", fact["ed.all"] and "" or ("user:" .. (sys.ask("env", "USER") or "")))
		if tonumber(fact["ed.m4"]) == 2 then
			local a = (text["ed.addr"] or ""):gsub("%s", "")
			if a ~= "" then
				add("ipv4.addresses", a .. "/" .. tostring(mask_to_prefix(text["ed.mask"])))
				add("ipv4.gateway", (text["ed.gw"] or ""):gsub("%s", "") .. "")
			end
		else
			add("ipv4.addresses", "")
			add("ipv4.gateway", "")
		end
		return c
	end

	-- Advanced: a WireGuard connection as its configuration file, read when
	-- the page is first shown (it holds the keys) and let go of with the window
	local WG = TOOLS .. "wg-conf.py"
	local wg0 = nil                     -- as it was read
	local function wg_error(why)
		text["ed.wgerr"] = why or ""
		fact["ed.wgbad"] = why ~= nil
	end
	local function wg_clear()
		wg0 = nil
		text["ed.wg"] = ""
		fact["ed.wgst"] = 0
		wg_error(nil)
	end
	on("fact:ed.tab", function(t)
		if tonumber(t) ~= 3 or not ed or wg0 or fact["ed.iswg"] ~= true then return end
		local uuid = ed.uuid
		run("python3", { WG, "get", uuid }, function(out, code)
			if not ed or ed.uuid ~= uuid or fact["ed.open"] ~= true or wg0 then return end
			if code ~= 0 then
				fact["ed.wgst"] = 2
				wg_error((out or ""):match("[^\n]+") or tr("The configuration could not be read"))
				return
			end
			wg0 = (out or ""):gsub("%s+$", "")
			text["ed.wg"] = wg0
			fact["ed.wgst"] = 1
		end)
	end)
	on("text:ed.wg", function() if fact["ed.wgbad"] == true and fact["ed.wgst"] == 1 then wg_error(nil) end end)
	on("fact:ed.open", function(v) if v ~= true and tostring(v) ~= "true" and tonumber(v) ~= 1 then wg_clear() end end)
	-- the edited one into the connection, then `done`; or what is wrong with
	-- it, on its page (its lines go to the tool's input: they hold the keys)
	local wg_busy = false
	local function wg_save(uuid, done)
		local now = (text["ed.wg"] or ""):gsub("%s+$", "")
		if not wg0 or now == wg0 then done(); return end
		if wg_busy then return end
		wg_busy = true
		local got = {}
		local id = spawn("python3", { WG, "set", uuid }, function(l) got[#got + 1] = l end, function()
			wg_busy = false
			local ok, v = pcall(json.decode, table.concat(got, "\n"))
			if ok and type(v) == "table" and v.ok then
				wg0 = now
				done()
			else
				fact["ed.tab"] = 3
				wg_error(ok and type(v) == "table" and v.error or tr("NetworkManager refused it"))
			end
		end, { stdin = "open" })
		if id then write(id, now .. "\n"); write(id) else wg_busy = false end
	end

	local function open_editor(uuid, kind, iface)
		ed = { uuid = uuid, kind = kind, iface = iface }
		wg_clear()
		local wg = false
		for _, v in ipairs(vpns) do if v.uuid == uuid and v.type == "wireguard" then wg = true end end
		fact["ed.iswg"] = kind == "vpn" and wg
		text["ed.forget"] = kind == "vpn" and tr("Remove VPN") or tr("Remove Connection Profile")
		fact["ed.isvpn"] = kind == "vpn"
		fact["ed.splo"] = false
		if kind == "vpn" then sp_load(uuid) end
		run("nmcli", { "-t", "connection", "show", "uuid", uuid }, function(out, code)
			if code ~= 0 then log("network: no connection", uuid); return end
			local v = {}
			for _, l in ipairs(lines(out)) do
				local k, val = l:match("^([^:]+):(.*)$")
				if k then v[k] = val:gsub("\\:", ":") end
			end
			text["ed.title"] = v["connection.id"] or ""
			fact["ed.auto"] = v["connection.autoconnect"] == "yes"
			fact["ed.all"] = (v["connection.permissions"] or "") == ""
			fact["ed.metered"] = v["connection.metered"] == "yes"
			local m = 0
			for k2, name in pairs(METHODS) do if v["ipv4.method"] == name then m = k2 end end
			fact["ed.m4"] = m
			local a = (v["ipv4.addresses"] or ""):match("^([^,]+)") or ""
			local ip, pre = a:match("^([^/]+)/(%d+)$")
			text["ed.addr"] = ip or ""
			text["ed.mask"] = pre and prefix_to_mask(pre) or ""
			text["ed.gw"] = (v["ipv4.gateway"] == "--" and "" or v["ipv4.gateway"]) or ""
			text["ed.dns"] = (v["ipv4.dns"] == "--" and "" or (v["ipv4.dns"] or "")):gsub(",", ", ")
			text["ed.search"] = (v["ipv4.dns-search"] == "--" and "" or (v["ipv4.dns-search"] or "")):gsub(",", ", ")
			fact["ed.adns"] = v["ipv4.ignore-auto-dns"] ~= "yes"
			fact["ed.aroutes"] = v["ipv4.ignore-auto-routes"] ~= "yes"
			fact["ed.never"] = v["ipv4.never-default"] == "yes"
			ed.was = {}
			for _, c in ipairs(choices()) do ed.was[c[1]] = c[2] end
			-- the properties: only what the active connection has (ce-page-details.c)
			local active = (v["GENERAL.STATE"] or "") == "activated"
			fact["ed.active"] = active
			local props = {}
			local function add(t, val) if val and val ~= "" and val ~= "--" then props[#props + 1] = { title = t, value = val } end end
			local dev = v["GENERAL.DEVICES"] or iface
			local function finish(dv)
				dv = dv or {}
				if active then
					if dv.speed and dv.speed ~= "" then add("Link speed", dv.speed) end
					add("IPv4 Address", (v["IP4.ADDRESS[1]"] or ""):gsub("/%d+$", ""))
					add("IPv6 Address", (v["IP6.ADDRESS[1]"] or ""):gsub("/%d+$", ""))
					add("Hardware Address", dv.hw)
					add("Default Route", v["IP4.GATEWAY"])
					add("DNS", v["IP4.DNS[1]"])
				else
					add("Last Used", last_used(v["connection.timestamp"]))
				end
				model["edprops"] = props
				fact["ed.active"] = #props > 0
				fact["ed.open"] = true
			end
			if dev and dev ~= "" and dev ~= "--" and kind ~= "vpn" then
				run("nmcli", { "-t", "-f", "GENERAL.HWADDR,CAPABILITIES.SPEED", "device", "show", dev }, function(o)
					local dv = {}
					for _, l in ipairs(lines(o)) do
						local k, val = l:match("^([^:]+):(.*)$")
						if k == "GENERAL.HWADDR" then dv.hw = val:gsub("\\:", ":") end
						if k == "CAPABILITIES.SPEED" then
							local n = tonumber(val:match("(%d+)") or "")
							if n and n > 0 then dv.speed = n .. " Mb/s" end
						end
					end
					finish(dv)
				end)
			else
				finish({})
			end
		end)
	end

	local function first_profile(iface)
		for _, c in ipairs(conns) do
			if c.type == "802-3-ethernet" and c.device == iface then return c.uuid end
		end
		for _, c in ipairs(conns) do
			if c.type == "802-3-ethernet" then return c.uuid end
		end
	end
	on("nw.dev_opts", function(i)
		local d = eth[(tonumber(i) or -1) + 1]
		if not d then return end
		local uuid = first_profile(d.iface)
		if uuid then open_editor(uuid, "wired", d.iface) end
	end)
	on("nw.vpn_opts", function(j)
		local v = vpns[(tonumber(j) or -1) + 1]
		if v then open_editor(v.uuid, "vpn", nil) end
	end)
	-- add_profile_button_clicked_cb: a new profile for that device, then its editor
	on("nw.dev_add", function(i)
		local d = eth[(tonumber(i) or -1) + 1]
		if not d then return end
		local n, names = 1, {}
		for _, c in ipairs(conns) do names[c.name] = true end
		while names["Profile " .. n] do n = n + 1 end
		run("nmcli", { "-t", "connection", "add", "type", "ethernet", "ifname", d.iface, "con-name", "Profile " .. n, "connection.autoconnect", "no" }, function(out, code)
			if code ~= 0 then log("network:", out); return end
			local uuid = (out or ""):match("%(([%x%-]+)%)")
			refresh()
			if uuid then open_editor(uuid, "wired", d.iface) end
		end)
	end)
	-- Add VPN: configuration files, WireGuard's .conf and OpenVPN's .ovpn, one
	-- or several (tools/vpn-import.py adds them turned off, and says why one
	-- could not be: GNOME's "Cannot import VPN connection")
	local function vpn_import(paths)
		if #paths == 0 then return end
		local args = { TOOLS .. "vpn-import.py" }
		for _, f in ipairs(paths) do args[#args + 1] = f end
		run("python3", args, function(o)
			refresh()
			local ok, r = pcall(json.decode, o or "")
			if not ok or type(r) ~= "table" then return end
			local e = (r.errors or {})[1]
			if not e then return end
			local more = #r.errors - 1
			local body = tr("The file “{name}” could not be imported: {why}"):gsub("{name}", function() return e[1] end):gsub("{why}", function() return tr(e[2]) end)
			if more > 0 then body = body .. "\n" .. tr("{n} more could not be imported"):gsub("{n}", tostring(more)) end
			text["nw.err"] = body
			fact["nw.err_on"] = true
		end)
	end
	on("nw.vpn_add", function()
		run("python3", { TOOLS .. "portal-open.py", "Select file to import", "--any", "--multiple" }, function(out)
			vpn_import(lines(out))
		end)
	end)
	-- WireGuard configurations opened from a file manager (tools/
	-- open-settings.py FILE…): told to a Settings already open, or given to
	-- one started for them
	local function vpn_open(list)
		local ok, paths = pcall(json.decode, list or "")
		if ok and type(paths) == "table" then vpn_import(paths) end
	end
	on("nw.vpn_open", function() vpn_open(text["nw.vpn_files"]) end)
	do
		local list = sys.ask("env", "FLAMINGO_VPN_FILES") or ""
		if list ~= "" then after(500, function() vpn_open(list) end) end
	end

	-- the name in the header bar: put back, or an empty one not kept
	on("ed.named", function(kept)
		if not ed or not ed.was then return end
		local name = (text["ed.title"] or ""):match("^%s*(.-)%s*$")
		if tonumber(kept) ~= 1 or name == "" then name = ed.was["connection.id"] or name end
		if name ~= text["ed.title"] then text["ed.title"] = name end
	end)
	on("ed.apply", function()
		if not ed then return end
		local uuid = ed.uuid
		local kind, was = ed.kind, ed.was or {}
		wg_save(uuid, function()
			-- (only what was changed here: what the configuration says of the
			-- addresses and the DNS, and the addresses past the first, which
			-- IPv4 does not show, stay)
			local args = { "connection", "modify", "uuid", uuid }
			for _, c in ipairs(choices()) do
				if was[c[1]] ~= c[2] then args[#args + 1] = c[1]; args[#args + 1] = c[2] end
			end
			if kind == "vpn" then
				-- (IPv6 the same way; and put back when it stops being Only
				-- These Apps: left at yes, IPv6 went around the VPN for good)
				local v6 = tonumber(fact["ed.spm"]) == 2 and "yes" or sp_mode0 == 2 and "no" or nil
				if v6 then args[#args + 1] = "ipv6.never-default"; args[#args + 1] = v6 end
				sp_save(uuid)
			end
			local function applied()
				fact["ed.open"] = false
				wg_clear()              -- (its own writes are not told back)
				-- an active connection takes the change when it comes up again
				for _, c in ipairs(conns) do
					if c.uuid == uuid and c.active then run("nmcli", { "connection", "up", "uuid", uuid }, function() refresh() end) end
				end
				refresh()
			end
			if #args == 4 then applied(); return end
			run("nmcli", args, function(out, code)
				if code ~= 0 then log("network: modify:", out); return end
				applied()
			end)
		end)
	end)
	on("ed.remove", function()
		if not ed then return end
		run("nmcli", { "connection", "delete", "uuid", ed.uuid }, function(out, code)
			if code ~= 0 then log("network: delete:", out) end
			fact["ed.open"] = false
			wg_clear()
			refresh()
		end)
	end)

	---------------------------------------------------------------- Proxy
	local PX = "org.gnome.system.proxy"
	local loading = false
	local function gget(schema, key, f)
		run("gsettings", { "get", schema, key }, function(out, code)
			if code == 0 then f((out or ""):gsub("%s+$", "")) end
		end)
	end
	local function unquote(s) return (s or ""):match("^'(.*)'$") or s or "" end
	local mode = "none"
	local function state_text()
		text["nw.proxy_state"] = (mode == "auto" and tr("Automatic")) or (mode == "manual" and tr("Manual")) or tr("Off")
	end
	read_proxy = function()
		loading = true
		gget(PX, "mode", function(v)
			mode = unquote(v)
			fact["px.en"] = mode ~= "none"
			if mode == "manual" then fact["px.kind"] = 1 elseif mode == "auto" then fact["px.kind"] = 0 end
			state_text()
		end)
		gget(PX, "autoconfig-url", function(v) text["px.url"] = unquote(v) end)
		gget(PX, "ignore-hosts", function(v)
			local t = {}
			for h in v:gmatch("'([^']*)'") do t[#t + 1] = h end
			text["px.ign"] = table.concat(t, ", ")
		end)
		for _, p in ipairs({ { "http", "px.hh", "px.hp" }, { "https", "px.sh", "px.sp" }, { "ftp", "px.fh", "px.fp" }, { "socks", "px.kh", "px.kp" } }) do
			gget(PX .. "." .. p[1], "host", function(v) text[p[2]] = unquote(v) end)
			gget(PX .. "." .. p[1], "port", function(v) text[p[3]] = v:match("%d+") or "0" end)
		end
		-- the reads are queued: when the last one has answered, nothing is modified
		run("gsettings", { "get", PX, "mode" }, function()
			loading = false
			fact["px.mod"] = false
		end)
	end
	read_proxy()
	local function modified() if not loading then fact["px.mod"] = true end end
	for _, t in ipairs({ "px.url", "px.hh", "px.hp", "px.sh", "px.sp", "px.fh", "px.fp", "px.kh", "px.kp", "px.ign" }) do
		on("text:" .. t, modified)
	end
	on("px.toggle", function() fact["px.en"] = not fact["px.en"]; modified() end)
	on("px.kind_set", function(k) fact["px.kind"] = tonumber(k) or 0; modified() end)
	local PORTS = { [0] = "px.hp", "px.sp", "px.fp", "px.kp" }
	on("px.step", function(v)
		v = tonumber(v) or 0
		local name = PORTS[math.floor(v / 2)]
		if not name then return end
		local n = tonumber(text[name] or "") or 0
		n = math.max(0, math.min(65535, n + ((v % 2 == 1) and 1 or -1)))
		text[name] = tostring(n)
		modified()
	end)
	on("px.cancel", function() read_proxy() end)
	on("px.save", function()
		local function set(schema, key, val)
			run("gsettings", { "set", schema, key, val }, function(out, code)
				if code ~= 0 then log("network: proxy:", key, out) end
			end)
		end
		mode = fact["px.en"] and ((tonumber(fact["px.kind"]) == 1) and "manual" or "auto") or "none"
		set(PX, "mode", mode)
		set(PX, "autoconfig-url", text["px.url"] or "")
		local hosts = {}
		for h in (text["px.ign"] or ""):gmatch("[^,%s]+") do hosts[#hosts + 1] = "'" .. h:gsub("'", "") .. "'" end
		set(PX, "ignore-hosts", "[" .. table.concat(hosts, ", ") .. "]")
		for _, p in ipairs({ { "http", "px.hh", "px.hp" }, { "https", "px.sh", "px.sp" }, { "ftp", "px.fh", "px.fp" }, { "socks", "px.kh", "px.kp" } }) do
			set(PX .. "." .. p[1], "host", text[p[2]] or "")
			set(PX .. "." .. p[1], "port", tostring(tonumber(text[p[3]] or "") or 0))
		end
		state_text()
		fact["px.mod"] = false
	end)

	-- headless checks only: made-up rows, so the page can be looked at on a
	-- machine with no Ethernet and no VPN (nothing is written anywhere)
	on("nw.test", function()
		testing = true
		text["nw.err"] = tr("The file “{name}” could not be imported: {why}"):gsub("{name}", "Proton US-TX 123 (home server).conf"):gsub("{why}", tr("It does not contain recognized VPN connection information"))
		model["nweth"] = { { status = "Connected - 1000 Mb/s", on = true, avail = true, has = true } }
		model["nwvpn"] = { { name = "Office", on = false }, { name = "wg-home", on = true }, { name = "Proton US", on = false, blk = true } }
		model["edprops"] = { { title = "Link speed", value = "1000 Mb/s" }, { title = "IPv4 Address", value = "192.168.1.20" },
			{ title = "IPv6 Address", value = "fe80::1c2:3ff:fe4a:5b6c" }, { title = "Hardware Address", value = "3C:52:82:4A:5B:6C" },
			{ title = "Default Route", value = "192.168.1.1" }, { title = "DNS", value = "192.168.1.1" } }
		text["ed.title"] = tr("Wired connection 1")
		fact["ed.active"] = true
	end)
end
