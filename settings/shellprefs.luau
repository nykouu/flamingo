-- Flamingo Settings: the logic of Multitasking and Notifications, which
-- change the shell itself: GNOME's keys where they are installed, Flamingo's
-- own settings file where they are not (mutter's), and the running shell is
-- told at once (say wm).
return function()
	local home = sys.ask("env", "HOME") or ""
	local TOOLS = home .. "/.config/pleamar/wm/tools/"
	local function call(...)
		local ok, err = pcall(sys.call, ...)
		if not ok then log("settings:", (...), "failed:", err) end
	end
	local function gset(schema, key, value)
		run("gsettings", { "set", schema, key, value }, function(out, code)
			if code ~= 0 then log("settings: gsettings:", out) end
		end)
	end
	-- (then: once the file is written, for the shell to read it again)
	local function conf(key, value, then_)
		run("python3", { TOOLS .. "flamingo-conf.py", "set", key, value }, function(out, code)
			if code ~= 0 then log("settings: settings.conf:", out) end
			if then_ then then_() end
		end)
	end

	------------------------------------------------------------ Multitasking
	run("gsettings", { "get", "org.gnome.desktop.interface", "enable-hot-corners" }, function(out, code)
		if code == 0 then fact["mt.hot_on"] = (out or ""):match("true") ~= nil end
	end)
	run("gsettings", { "get", "org.gnome.desktop.wm.preferences", "num-workspaces" }, function(out, code)
		local n = tonumber((out or ""):match("(%d+)"))
		if code == 0 and n then fact["mt.n"] = n end
	end)
	run("python3", { TOOLS .. "flamingo-conf.py", "get-all" }, function(out, code)
		if code ~= 0 then return end
		local c = {}
		for k, v in (out or ""):gmatch("([%w_.]+)=([^\n]*)") do c[k] = v end
		if c["edge_tiling"] then fact["mt.edge_on"] = c["edge_tiling"] == "1" end
		if c["hot_edge"] then fact["mt.he_on"] = c["hot_edge"] == "1" end
		fact["mt.imm_on"] = c["immersive_workspace"] == "1"
		fact["mt.imm_mute"] = c["imm_mute"] == "1"
		fact["mt.imm_glow"] = c["imm_glow"] ~= "0"
		if c["dynamic_workspaces"] then fact["mt.dynamic"] = c["dynamic_workspaces"] == "1" end
		if c["app_switch_current_workspace"] then fact["mt.sw_here"] = c["app_switch_current_workspace"] == "1" end
		fact["mt.per_on"] = c["workspaces_per_monitor"] == "1"
		fact["nt.oth"] = c["other_notifications"] ~= "0"
		if c["tile_border"] then fact["mt.tb_on"] = c["tile_border"] == "1" end
		fact["mt.tpw_on"] = c["tiling_per_workspace"] == "1"
		if tonumber(c["tile_border_width"]) then fact["mt.tbw_n"] = tonumber(c["tile_border_width"]) end
		if tonumber(c["tile_gap"]) then fact["mt.gap_n"] = tonumber(c["tile_gap"]) end
		local FM = { click = 0, hover = 1, tiling = 2 }
		if c["focus_mode"] and FM[c["focus_mode"]] then fact["mt.fm"] = FM[c["focus_mode"]] end
	end)
	-- the scene has flipped its fact: write what it says now
	local function later(fn) after(30, fn) end
	on("mt.hot", function()
		later(function()
			local v = fact["mt.hot_on"] == true
			gset("org.gnome.desktop.interface", "enable-hot-corners", tostring(v))
			call("say", "wm", "fact hc.on " .. tostring(v))
		end)
	end)
	-- Immersive Workspace: kept, Super+0 added to keys.conf once (keys-conf.py
	-- sync), and the shell told at once
	on("mt.imm", function()
		later(function()
			local v = fact["mt.imm_on"] == true
			conf("immersive_workspace", v and "1" or "0")
			if v then
				run("python3", { TOOLS .. "keys-conf.py", "sync" }, function(out, code)
					if code ~= 0 then log("settings: keys-conf sync:", out) end
				end)
			end
			call("say", "wm", "fact imm.on " .. tostring(v))
		end)
	end)
	-- Immersive Workspace's settings: kept, the shell told at once
	on("mt.imm_mute_tog", function()
		later(function()
			local v = fact["mt.imm_mute"] == true
			conf("imm_mute", v and "1" or "0")
			call("say", "wm", "fact imm.mute " .. tostring(v))
		end)
	end)
	on("mt.imm_glow_tog", function()
		later(function()
			local v = fact["mt.imm_glow"] == true
			conf("imm_glow", v and "1" or "0")
			call("say", "wm", "fact imm.glow " .. tostring(v))
		end)
	end)
	on("mt.he", function()
		later(function()
			local v = fact["mt.he_on"] == true
			conf("hot_edge", v and "1" or "0")
			call("say", "wm", "fact he.on " .. tostring(v))
		end)
	end)
	on("mt.edge", function()
		later(function()
			local v = fact["mt.edge_on"] == true
			conf("edge_tiling", v and "1" or "0")
			call("say", "wm", "fact wm.edge_tile " .. tostring(v))
		end)
	end)
	on("mt.dyn", function(k)
		local v = (tonumber(k) or 0) == 0
		conf("dynamic_workspaces", v and "1" or "0")
		call("say", "wm", "fact ws.dynamic " .. tostring(v))
	end)
	on("mt.sw", function(k)
		local v = (tonumber(k) or 0) == 1
		-- (the shell is told the choice itself: see logic/switcher.luau)
		conf("app_switch_current_workspace", v and "1" or "0")
		call("say", "wm", "text sw.here " .. (v and "1" or "0"))
	end)
	-- Separate Workspaces per Monitor: on Plasma KWin's own option (the shell
	-- tells it: logic/litewin.luau)
	on("mt.per", function()
		later(function()
			local v = fact["mt.per_on"] == true
			conf("workspaces_per_monitor", v and "1" or "0")
			-- (KWin's too when this is Flamingo Desktop's session: the same
			-- choice at the next Plasma login)
			run("sh", { "-c", 'command -v kwriteconfig6 > /dev/null && kwriteconfig6 --file kwinrc --group Windows --key PerOutputVirtualDesktops "$1"; true', "sh", tostring(v) }, function() end)
			call("say", "wm", "fact ws.per " .. tostring(v))
		end)
	end)
	-- Tiling and More (Flamingo's own)
	on("mt.tb", function()
		later(function()
			local v = fact["mt.tb_on"] == true
			conf("tile_border", v and "1" or "0")
			call("say", "wm", "fact tl.bon " .. tostring(v))
		end)
	end)
	on("mt.tpw", function()
		later(function()
			local v = fact["mt.tpw_on"] == true
			conf("tiling_per_workspace", v and "1" or "0")
			call("say", "wm", "fact tl.perws " .. tostring(v))
		end)
	end)
	on("mt.tbw", function(n)
		n = math.floor(tonumber(n) or 2)
		conf("tile_border_width", tostring(n))
		call("say", "wm", "fact tl.bw " .. n)
	end)
	on("mt.tgap", function(n)
		n = math.floor(tonumber(n) or 8)
		conf("tile_gap", tostring(n))
		call("say", "wm", "fact tl.gap " .. n)
	end)
	on("mt.focus", function(k)
		k = math.floor(tonumber(k) or 0)
		local names = { [0] = "click", "hover", "tiling" }
		if not names[k] then return end
		conf("focus_mode", names[k])
		call("say", "wm", "fact wm.ffm " .. k)
	end)
	local count_n = 0
	on("mt.count", function(n)
		n = math.floor(tonumber(n) or 4)
		count_n = count_n + 1
		local mine = count_n
		after(300, function() -- a few quick presses: one write
			if mine ~= count_n then return end
			gset("org.gnome.desktop.wm.preferences", "num-workspaces", tostring(n))
			call("say", "wm", "fact ws.count " .. n)
		end)
	end)

	----------------------------------------------------------- Notifications
	local SCHEMA = "org.gnome.desktop.notifications"
	local APP = SCHEMA .. ".application:/org/gnome/desktop/notifications/application/"
	run("gsettings", { "get", SCHEMA, "show-banners" }, function(out, code)
		if code == 0 then fact["nt.dnd"] = (out or ""):match("false") ~= nil end
	end)
	on("nt.dnd_ev", function()
		later(function()
			local dnd = fact["nt.dnd"] == true
			gset(SCHEMA, "show-banners", tostring(not dnd))
			call("say", "wm", "fact dnd " .. tostring(dnd))
		end)
	end)
	-- (tools/notify.py reads it each time; the shell drops the desktop's
	-- own notifications while it is off: logic/notifications.luau)
	on("nt.oth_ev", function()
		later(function()
			local v = fact["nt.oth"] == true
			conf("other_notifications", v and "1" or "0")
			call("say", "wm", "fact nt.other " .. tostring(v))
		end)
	end)
	local apps = {}
	local function read_apps()
		run("python3", { TOOLS .. "notif-apps.py" }, function(out)
			apps = {}
			local rows = {}
			for line in (out or ""):gmatch("[^\n]+") do
				local id, name, icon, on = line:match("^([^\t]*)\t([^\t]*)\t([^\t]*)\t(%d)$")
				if id then
					apps[#apps + 1] = { id = id, name = name }
					rows[#rows + 1] = { name = name, icon = icon, on = on == "1" }
				end
			end
			model["nt.apps"] = rows
		end)
	end
	read_apps()
	local shown = nil -- the app whose page is open
	on("nt.open", function(i)
		local a = apps[(tonumber(i) or -1) + 1]
		if not a then return end
		shown = a
		local got, left = {}, 3
		for _, key in ipairs({ "enable", "show-banners", "force-expanded" }) do
			run("gsettings", { "get", APP .. a.id .. "/", key }, function(out, code)
				got[key] = not (code == 0 and (out or ""):match("false") ~= nil)
				left = left - 1
				if left == 0 then
					fact["nt.a_enable"] = got["enable"]
					fact["nt.a_banners"] = got["show-banners"]
					fact["nt.a_content"] = got["force-expanded"]
					text["st.sub_title"] = tr(a.name or "")
					fact["st.sub"] = true
				end
			end)
		end
	end)
	local function app_key(key, factname)
		later(function()
			if not shown then return end
			local id = shown.id
			run("gsettings", { "set", APP .. id .. "/", key, tostring(fact[factname] == true) }, function(out, code)
				if code ~= 0 then log("settings: gsettings:", out) end
				call("say", "wm", "text nt.reload " .. id) -- the shell reads them again
				if key == "enable" then read_apps() end
			end)
		end)
	end
	on("nt.enable", function() app_key("enable", "nt.a_enable") end)
	on("nt.banners", function() app_key("show-banners", "nt.a_banners") end)
	on("nt.content", function() app_key("force-expanded", "nt.a_content") end)
	on("fact:st.page", function() read_apps() end)
end
