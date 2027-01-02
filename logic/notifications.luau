-- The message list's and the banners' requests.
return function(bus)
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
	local name_of = {} -- an app's id, window class or name, lower case -> its name as its .desktop spells it
	sys.watch("apps", function(list)
		by_name = {}
		name_of = {}
		for _, a in ipairs(list or {}) do
			if a.name and a.id then by_name[a.name:lower()] = a.id end
			if a.name and a.name ~= "" then
				name_of[a.name:lower()] = name_of[a.name:lower()] or a.name
				if a.id then
					local key = (a.id:lower():gsub("%.desktop$", ""))
					name_of[key] = name_of[key] or a.name
				end
				if a.wmclass and a.wmclass ~= "" then name_of[a.wmclass:lower()] = name_of[a.wmclass:lower()] or a.name end
			end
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
	if bus then bus.note_canon = canon end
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
	-- The banner is for a notification that has just come, and only that
	-- (parts/notifications/banner.plm): the list's top one also changes when
	-- the newest is closed, or taken back by its program (a message read on
	-- another device), and the one under it is old; so are all of them when
	-- the shell starts again. New: here for less than NEW seconds, and not
	-- one already had (an older one its program changed, now on top, is).
	local NEW = 30
	local had = {} -- id -> when it came, as last seen
	local last_top, banner = nil, nil -- ids: the list's top one, the banner's
	local function arrived()
		local top = list[1]
		local new = false
		if top and top.id then
			local t = tonumber(top.time) or 0
			local fresh = math.abs(os.time() - t) < NEW
			new = fresh and (had[top.id] == nil or (top.id ~= last_top and had[top.id] ~= t))
		end
		last_top = top and top.id
		local now = {}
		for _, n in ipairs(list) do
			if n.id then now[n.id] = tonumber(n.time) or 0 end
		end
		-- (the ones gone are forgotten: a program may use an id again)
		had = now
		return new and top or nil
	end
	-- (MessageHeader's fallback_icon_name)
	local home = sys.ask("env", "HOME") or ""
	local GENERIC = home .. "/.config/pleamar/wm/icons/w/application-x-executable-symbolic.svg"
	-- The header's icon is the app's symbolic one in the header's colour
	-- (.message-source-icon: -st-icon-style symbolic), made by
	-- tools/symbolic-icons.py; an app with none keeps its own icon, greyed.
	-- Asked once per icon, again for all when the style or theme changes.
	local SYM = home .. "/.config/pleamar/wm/tools/symbolic-icons.py"
	local sym, asked = {}, {}
	local redraw = nil -- (draw, below)
	local function hicon(raw)
		if not asked[raw] then
			asked[raw] = true
			local want = { raw }
			-- (the apps' icons too, so a group of new ones costs one run)
			for _, ic in pairs(icon_of) do
				if not asked[ic] then asked[ic] = true; want[#want + 1] = ic end
			end
			run("python3", { SYM, json.encode(want) }, function(out, code)
				local ok, m = pcall(json.decode, out or "")
				if code ~= 0 or not ok or type(m) ~= "table" then return end
				local any = false
				for k, v in pairs(m) do sym[k] = v; any = true end
				if any and redraw then redraw() end
			end)
		end
		return sym[raw] or raw
	end
	local function style_key()
		local f = function(n) return tostring(fact[n]) end
		return table.concat({ f("style"), f("th.on"), f("th.dark"), f("th.bg.r"), f("th.bg.g"), f("th.bg.b") }, "|")
	end
	local last_style = style_key()
	bus.heard({ "fact:style", "fact:th.on", "fact:th.dark", "fact:th.bg.r", "fact:th.bg.g", "fact:th.bg.b" }, function()
		local k = style_key()
		if k == last_style then return end
		last_style = k
		sym, asked = {}, {}
		if redraw then redraw() end
	end)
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
	-- the lock screen's notifications (parts/lock/lock.plm, model lknt;
	-- unlockDialog.js NotificationsBox): one row per app with notifications
	-- since the lock (GNOME: unseen ones), newest app first, and how many
	local lock_since = nil
	local function lock_draw()
		if not lock_since then model["lknt"] = {} return end
		local rows, at = {}, {}
		for _, n in ipairs(list) do
			if (tonumber(n.time) or 0) >= lock_since then
				local key = canon(n.app)
				if at[key] then
					rows[at[key]].many = rows[at[key]].many + 1
				elseif #rows < 6 then
					rows[#rows + 1] = { icon = hicon((n.icon ~= nil and n.icon ~= "") and n.icon or icon_of[(n.app or ""):lower()] or GENERIC),
						app = (n.app or "") ~= "" and n.app or "Notification", many = 1 }
					at[key] = #rows
				end
			end
		end
		model["lknt"] = rows
	end
	on("fact:lk.open", function(v)
		lock_since = (v == true) and os.time() or nil
		lock_draw()
	end)
	-- what the scene draws (model nt, parts/notifications/message.plm)
	local function draw()
		-- grouped by app (messageList.js NotificationMessageGroup, GNOME 48+):
		-- the groups in the order of their newest note, each one's notes
		-- newest first; gid is the id of a group's top note, gk a note's place
		-- in its group, gn how many the group has
		local groups, gof = {}, {}
		for _, n in ipairs(list) do
			local key = canon(n.app)
			if key == "" then key = "#" .. tostring(n.id) end
			if not gof[key] then gof[key] = #groups + 1; groups[#groups + 1] = {} end
			local g = groups[gof[key]]
			g[#g + 1] = n
		end
		local ordered, ginfo = {}, {}
		for _, g in ipairs(groups) do
			for k, n in ipairs(g) do
				ordered[#ordered + 1] = n
				ginfo[#ordered] = { gid = g[1].id, gk = k - 1, gn = #g }
			end
		end
		local rows = {}
		for k, n in ipairs(ordered) do
			if k > 16 then break end
			local a = apps[canon(n.app)]
			rows[k] = {
				-- (the app's name as its menu entry spells it: Discord sends
				-- "discord"; gnome-shell shows the app's own name too)
				id = n.id, app = name_of[(n.app or ""):lower()] or n.app or "", title = n.title or "", body = n.body or "",
				icon = hicon((n.icon ~= nil and n.icon ~= "") and n.icon or icon_of[(n.app or ""):lower()] or GENERIC),
				pic = n.image or "", haspic = (n.image or "") ~= "",
				ago = span(n.time), nobody = false, urgency = n.urgency or 1,
				na = 0, a0 = "", a1 = "", a2 = "",
				gid = ginfo[k].gid, gk = ginfo[k].gk, gn = ginfo[k].gn,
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
		for _, row in ipairs(rows) do
			if row.id == banner then model["bnr"] = { row } break end
		end
		shown_list = ordered
		-- how many each program has: the badges on its icon (logic/badges.luau)
		if bus then
			local c = {}
			for _, n in ipairs(list) do
				local k = canon(n.app)
				if k ~= "" and n.id then
					c[k] = c[k] or {}
					table.insert(c[k], n.id)
				end
			end
			bus.note_ids = c
			bus.changed("badges")
		end
		lock_draw()
	end
	every(30000, draw)
	redraw = draw
	-- The desktop's own notifications (a USB device or a display plugged
	-- in: Plasma's device notifier, which sends them as its "System
	-- Notifications"; KDE's daemon): Other Notifications, as the shell's
	-- tools' (tools/notify.py), so they go while it is off
	local SYSTEM_DESKTOP = { ["org.kde.kded6"] = true, kded6 = true, ["org.kde.plasma_workspace"] = true, plasma_workspace = true,
		["org.kde.plasmashell"] = true }
	local SYSTEM_APP = { ["system notifications"] = true, plasma_workspace = true, ["plasma workspace"] = true, kded6 = true,
		["device notifier"] = true }
	local function from_desktop(n)
		return SYSTEM_DESKTOP[(n.desktop or ""):lower()] or SYSTEM_APP[(n.app or ""):lower()] or false
	end
	-- The session's own questions are never dismissed unseen: KWin's "these
	-- apps did not close" at logout (Cancel Logout / Log Out Anyway) and
	-- ksmserver's take a dismissal as Cancel, so a logout hidden that way
	-- only stalled (2026-12-18). Kept whatever Other Notifications or the
	-- app's switch say: a critical one, or one from KWin or the session
	-- with buttons.
	local SESSION = { kwin = true, kwin_wayland = true, ["org.kde.kwin"] = true, ksmserver = true, plasma_workspace = true,
		["org.kde.plasma_workspace"] = true, ["org.kde.ksmserver"] = true }
	local function asks(n)
		if (n.urgency or 1) >= 2 then return true end
		local who = SESSION[(n.desktop or ""):lower()] or SESSION[(n.app or ""):lower()]
		return who and #(n.actions or {}) > 0 or false
	end
	local function apply()
		local others = fact["nt.other"] ~= false
		for _, n in ipairs(list) do
			local a = apps[canon(n.app)]
			if asks(n) then
				-- (kept: see asks)
			elseif not others and from_desktop(n) then
				pcall(sys.call, "notifications.dismiss", n.id)
			elseif a and not a.enable then
				local ok, err = pcall(sys.call, "notifications.dismiss", n.id)
				if not ok then log("notifications: dismiss failed:", err) end
			end
		end
		local new = arrived()
		local a = new and apps[canon(new.app)]
		if a and (not a.enable or not a.banners) and not asks(new) then new = nil end
		if new then banner = new.id end
		draw()
		-- force-expanded (Settings: Show Content) and critical ones open the
		-- banner expanded (messageTray.js: policy.forceExpanded, CRITICAL)
		fact["bn.nobody"] = false
		if new then
			fact["bn.force"] = (a and a.content) or (new.urgency or 1) >= 2
			fact["bn.news"] = (tonumber(fact["bn.news"]) or 0) + 1
			return
		end
		-- the banner's: closed meanwhile, or its app's switch known only now
		local still = nil
		for _, n in ipairs(list) do if n.id == banner then still = n break end end
		local b = still and apps[canon(still.app)]
		if banner and (not still or (b and not b.banners and not asks(still))) then
			banner = nil
			fact["bn.show"] = false
		end
	end
	local function feed(l)
		-- (the service's value is { list = { … } }; a bare list is taken too)
		list = (type(l) == "table" and (l.list or l)) or {}
		-- (the desktop's own, while Other Notifications is off: never shown)
		if fact["nt.other"] == false then
			local kept = {}
			for _, n in ipairs(list) do
				if from_desktop(n) and not asks(n) then pcall(sys.call, "notifications.dismiss", n.id) else kept[#kept + 1] = n end
			end
			list = kept
		end
		model["notes"] = list
		-- (the session's question at logout, still unanswered: its id, for
		-- logic/litemain.luau, which ends the session after 30 s of it)
		if bus then
			local q
			for _, n in ipairs(list) do
				local who = SESSION[(n.desktop or ""):lower()] or SESSION[(n.app or ""):lower()]
				if who and #(n.actions or {}) > 0 then q = n.id; break end
			end
			bus.session_ask = q
		end
		for _, n in ipairs(list) do
			if n.id and not seen[n.id] then
				seen[n.id] = true
				local id = canon(n.app)
				remember(id)
				if not apps[id] then load(id, apply) end
			end
		end
		apply()
	end
	sys.watch("notifications", feed)
	-- (Other Notifications turned off: what is showing goes too)
	on("fact:nt.other", function() apply() end)
	if bus then bus.heard({ "fact:nt.other" }, function() apply() end) end
	-- headless tests only: the notifications go to the running desktop's
	-- shell, so a test hands its own list as JSON (say wm text nt.fake …)
	on("text:nt.fake", function(v)
		if not v or v == "" then return end
		local ok, l = pcall(json.decode, v)
		if ok and type(l) == "table" then feed(l) end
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
