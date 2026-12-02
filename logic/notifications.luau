-- The message list's and the banners' requests.
return function()
	on("dm.clear_all", function() sys.call("notifications.clear") end)
	on("bn.invoke", function(id) sys.call("notifications.invoke", id, "default"); sys.call("notifications.dismiss", id) end)
	on("bn.dismiss", function(id) sys.call("notifications.dismiss", id) end)
	-- the message list (parts/datemenu): open, close, expand one
	on("dm.open", function(id) sys.call("notifications.invoke", id, "default"); sys.call("notifications.dismiss", id) end)
	on("dm.close", function(id) sys.call("notifications.dismiss", id) end)
	local shown_list = {}
	-- a button pressed (id * 4 + which): its action, and the notification goes,
	-- as gnome-shell destroys it after one (resident ones aside, which the
	-- notifications service does not tell)
	on("nt.act", function(v)
		v = tonumber(v) or -1
		local id, j = math.floor(v / 4), v % 4
		for _, n in ipairs(shown_list or {}) do
			if n.id == id then
				local k = 0
				for _, act in ipairs(n.actions or {}) do
					if act.key ~= "default" and (act.label or "") ~= "" then
						if k == j then
							pcall(sys.call, "notifications.invoke", id, act.key)
							pcall(sys.call, "notifications.dismiss", id)
							return
						end
						k = k + 1
					end
				end
			end
		end
	end)
	on("dm.expand", function(id)
		id = tonumber(id) or -1
		if fact["dm.exp"] == id then fact["dm.exp"] = -1 return end
		for _, n in ipairs(shown_list) do
			if n.id == id then
				text["dm.exp_body"] = n.body or ""
				fact["dm.exp_pic"] = (n.image or "") ~= ""
			end
		end
		fact["dm.exp"] = id
	end)
	-- a notification centre keeps them until someone decides (after the
	-- service is up: the scene's `service notifications` starts it)

	-- Per-app settings (Settings › Notifications), GNOME's own keys:
	-- org.gnome.desktop.notifications.application at
	-- /org/gnome/desktop/notifications/application/<app-id>/ (enable,
	-- show-banners, force-expanded = Show Content). Like gnome-shell, every app
	-- that sends one is added to org.gnome.desktop.notifications
	-- application-children, which is what Settings lists.
	local SCHEMA = "org.gnome.desktop.notifications.application"
	local PREFIX = "/org/gnome/desktop/notifications/application/"
	local by_name = {} -- an app's name, lower case -> its .desktop id
	local icon_of = {} -- an app's name or id, lower case -> its icon (the header's, when the notification brings none)
	sys.watch("apps", function(list)
		by_name = {}
		for _, a in ipairs(list or {}) do
			if a.name and a.id then by_name[a.name:lower()] = a.id end
			if a.icon and a.icon ~= "" then
				if a.name then icon_of[a.name:lower()] = a.icon end
				if a.id then icon_of[a.id:lower():gsub("%.desktop$", "")] = a.icon end
				if a.wmclass and a.wmclass ~= "" then icon_of[a.wmclass:lower()] = icon_of[a.wmclass:lower()] or a.icon end
			end
			if a.wmclass and a.id then by_name[a.wmclass:lower()] = by_name[a.wmclass:lower()] or a.id end
		end
	end)
	-- gnome-shell's canonical id: the .desktop id, lower case, anything but
	-- letters, digits and '-' made '-'
	local function canon(app)
		local id = by_name[(app or ""):lower()] or app or ""
		id = id:gsub("%.desktop$", ""):lower():gsub("[^a-z0-9%-]", "-")
		return id
	end
	local children, children_known = {}, false
	run("gsettings", { "get", "org.gnome.desktop.notifications", "application-children" }, function(out)
		for id in (out or ""):gmatch("'([^']*)'") do children[#children + 1] = id end
		children_known = true
	end)
	local function remember(id)
		if not children_known or id == "" then return end
		for _, c in ipairs(children) do if c == id then return end end
		children[#children + 1] = id
		local q = {}
		for i, c in ipairs(children) do q[i] = "'" .. c .. "'" end
		run("gsettings", { "set", "org.gnome.desktop.notifications", "application-children", "[" .. table.concat(q, ", ") .. "]" }, function() end)
	end
	local apps = {} -- id -> { enable, banners, content }
	local loading = {}
	local function load(id, done)
		if loading[id] then return end
		loading[id] = true
		local path = SCHEMA .. ":" .. PREFIX .. id .. "/"
		local got = {}
		local left = 3
		for _, key in ipairs({ "enable", "show-banners", "force-expanded" }) do
			run("gsettings", { "get", path, key }, function(out, code)
				got[key] = not (code == 0 and (out or ""):match("false") ~= nil)
				left = left - 1
				if left == 0 then
					loading[id] = nil
					apps[id] = { enable = got["enable"], banners = got["show-banners"], content = got["force-expanded"] }
					if done then done() end
				end
			end)
		end
	end
	local list, seen = {}, {}
	local last_newest = nil
	-- (MessageHeader's fallback_icon_name)
	local home = sys.ask("env", "HOME") or ""
	local GENERIC = home .. "/.config/pleamar/wm/icons/w/application-x-executable-symbolic.svg"
	-- When it came, as gnome-shell words it (misc/dateUtils.js formatTimeSpan)
	local function span(t)
		t = tonumber(t)
		if not t or t <= 0 then return "" end
		local mins = (os.time() - t) / 60
		local hours, days = mins / 60, mins / 1440
		local weeks, months = days / 7, days / 30
		local function n(v, one, many) v = math.floor(v); return string.format(v == 1 and one or many, v) end
		if mins < 5 then return "Just now" end
		if hours < 1 then return n(mins, "%d minute ago", "%d minutes ago") end
		if days < 1 then return n(hours, "%d hour ago", "%d hours ago") end
		if days < 2 then return "Yesterday" end
		if days < 15 then return n(days, "%d day ago", "%d days ago") end
		if weeks < 8 then return n(weeks, "%d week ago", "%d weeks ago") end
		if weeks / 52 < 1 then return n(months, "%d month ago", "%d months ago") end
		return n(weeks / 52, "%d year ago", "%d years ago")
	end
	-- what the scene draws (model nt, parts/notifications/message.plm)
	local function draw()
		local rows = {}
		for k, n in ipairs(list) do
			if k > 16 then break end
			local a = apps[canon(n.app)]
			rows[k] = {
				id = n.id, app = n.app or "", title = n.title or "", body = n.body or "",
				icon = (n.icon ~= nil and n.icon ~= "") and n.icon or icon_of[(n.app or ""):lower()] or GENERIC,
				pic = n.image or "", haspic = (n.image or "") ~= "",
				ago = span(n.time), nobody = false, urgency = n.urgency or 1,
				na = 0, a0 = "", a1 = "", a2 = "",
			}
			-- its buttons (messageList.js _addAction): the actions but the
			-- default one (a click on the notification), three at most
			local j = 0
			for _, act in ipairs(n.actions or {}) do
				if act.key ~= "default" and j < 3 and (act.label or "") ~= "" then
					rows[k]["a" .. j] = act.label
					j = j + 1
				end
			end
			rows[k].na = j
		end
		model["nt"] = rows
		shown_list = list
	end
	every(30000, draw)
	local function apply()
		for _, n in ipairs(list) do
			local a = apps[canon(n.app)]
			if a and not a.enable then
				local ok, err = pcall(sys.call, "notifications.dismiss", n.id)
				if not ok then log("notifications: dismiss failed:", err) end
			end
		end
		draw()
		local newest = list[1]
		local a = newest and apps[canon(newest.app)]
		-- force-expanded (Settings: Show Content) and critical ones open the
		-- banner expanded (messageTray.js: policy.forceExpanded, CRITICAL)
		fact["bn.nobody"] = false
		if newest and newest.id ~= last_newest then
			last_newest = newest.id
			fact["bn.force"] = (a ~= nil and a.content) or (newest.urgency or 1) >= 2
		end
		if a and not a.banners then fact["bn.show"] = false end
	end
	sys.watch("notifications", function(l)
		-- (the service's value is { list = { … } }; a bare list is taken too)
		list = (type(l) == "table" and (l.list or l)) or {}
		model["notes"] = list
		for _, n in ipairs(list) do
			if n.id and not seen[n.id] then
				seen[n.id] = true
				local id = canon(n.app)
				remember(id)
				if not apps[id] then load(id, apply) end
			end
		end
		apply()
	end)
	sys.call("notifications.keep", true)
	-- Settings changed an app's switches (say wm text nt.reload ID)
	on("text:nt.reload", function(id)
		if not id or id == "" then return end
		text["nt.reload"] = ""
		apps[id] = nil
		load(id, apply)
	end)
end
