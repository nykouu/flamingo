-- The dock and taskbar follow Settings › Multitasking › App Switching
-- (ui.sw_here). pleamar-wm's dock lists the pinned programs and those with
-- windows on the workspace shown (`dock programs`, every program wherever
-- its windows are, made the shell take a minute to compile). So:
--   all workspaces: the pinned items are pleamar-wm's; every running
--     program that is not pinned is this list, wherever its windows are, in
--     the order of their window slots, so it does not change when the
--     workspace does (pleamar-wm's own list changes that very frame, before
--     the logic can answer, and the icons flashed). dk.xn of them; dk.xw.J
--     the window to go to, the one that had the keyboard last; dk.xc.J its
--     windows; dk.xk.J its item in pleamar-wm's dock here (−1: none);
--     dk.xf.J it has the keyboard; dk.xic.J / dk.xnm.J its icon and name,
--     logic/wm.luau's wm.ic / wm.nm. dk.tot.K: pinned item K's windows anywhere;
--   current workspace only: the items with no window here are left out
--     (pinned ones stay). Counted here, not in the scene: 16 windows by 12
--     items of lets made the shell's compile far longer.
--   dk.hn.K    item K's windows here        dk.hv.K   it is shown (pinned, or windows here)
--   dk.hp.K    its place among those shown, the pinned first (in the order dragged to)
--   dk.best.K the window here that had the keyboard last
--   dk.hnn     how many are shown           hp.turn.I window I's turn among its item's windows here
return function()
	local function get(n)
		local ok, v = pcall(function() return fact[n] end)
		return ok and v or nil
	end
	local function num(n) return tonumber(get(n)) or 0 end
	-- a yes/no the compositor reports: some come as true/false, some as 1/0
	-- (win.dock.0.K.pinned is 1), so both count
	local function yes(n)
		local v = get(n)
		return v == true or (type(v) == "number" and v ~= 0)
	end
	local last, lastt = {}, {}
	-- A running program's item (the list below, dk.x*) whose program closed
	-- stays where it was for a moment, empty (dk.xlv: the taskbar shrinks it
	-- away, parts/overview/chrome.plm); then it goes, and the scene is told
	-- where (dk.xgat, dk.xshift) so those after it glide over. xshown: the
	-- list as last shown, with each one's icon and name; xgone[key]: true
	-- while one is leaving, false once its moment is over
	local LEAVE_MS = 320
	local xshown, xgone = nil, {}
	local count
	local function set(n, v)
		if last[n] ~= v then last[n] = v; pcall(function() fact[n] = v end) end
	end
	-- The pins' own order: the dock line of session.conf (tools/session-conf.py),
	-- which a pin dragged to another place changes (parts/taskbar/pindrag.plm).
	-- pleamar-wm reads that line as it starts and keeps its own order until
	-- then, writing it back when something is pinned or unpinned: the order
	-- shown is this one (dk.hp), and it is written again after that.
	local SCONF = (sys.ask("env", "HOME") or "") .. "/.config/pleamar/wm/tools/session-conf.py"
	local words = {}                     -- the line's words
	local waiting = {}                   -- pinned outside the shell: in the dock once pleamar-wm starts again
	local dragged = false                -- this order is not pleamar-wm's
	local function names_of(k)
		local out = {}
		for _, n in ipairs({ "dk.id.", "win.dock.0.", "dk.nm." }) do
			local ok, v = pcall(function() return text[n .. k .. (n == "win.dock.0." and ".name" or "")] end)
			v = (ok and v or ""):gsub("%.desktop$", "")
			if v ~= "" then out[#out + 1] = v end
		end
		return out
	end
	-- a word's program, as pleamar-wm finds it: its .desktop id, its window
	-- class, the program it runs or its name. An item says only its name
	-- until it has a window
	local desk = {}
	local prog = {}                      -- a word -> its .desktop file (false: none)
	local function entry_of(w)
		w = w:lower():gsub("%.desktop$", "")
		if prog[w] == nil then
			prog[w] = false
			for _, f in ipairs({
				function(d) return (d.id or ""):lower():gsub("%.desktop$", "") end,
				function(d) return (d.wmclass or ""):lower() end,
				function(d) return ((d.exec or ""):match("^%S+") or ""):lower():match("([^/]+)$") or "" end,
				function(d) return (d.name or ""):lower() end,
			}) do
				for _, d in ipairs(desk) do
					if (f(d)) == w then prog[w] = d break end
				end
				if prog[w] then break end
			end
		end
		return prog[w]
	end
	-- item k's word in the line, and its turn there (nil: not in it)
	local function word_of(k)
		local names = names_of(k)
		for _, n in ipairs(names) do
			for i, w in ipairs(words) do
				if (w:lower():gsub("%.desktop$", "")) == n:lower() then return i end
			end
		end
		for i, w in ipairs(words) do
			local d = entry_of(w)
			if d then
				for _, n in ipairs(names) do
					n = n:lower()
					if n == (d.name or ""):lower() or n == (d.local_name or ""):lower() or n == (d.id or ""):lower():gsub("%.desktop$", "") then return i end
				end
			end
		end
	end
	-- the pinned items, in the order shown
	local function pinned_order(items)
		local list, at, found = {}, {}, 0
		for k = 0, items - 1 do
			if yes("win.dock.0." .. k .. ".pinned") then
				list[#list + 1] = k
				at[k] = word_of(k)
				if at[k] then found = found + 1 end
			end
		end
		-- (one just pinned comes last; but with none known, or before the
		-- programs are, the order is pleamar-wm's)
		if found < math.min(#words, #list) then return list end
		for _, k in ipairs(list) do at[k] = at[k] or 1000 + k end
		table.sort(list, function(a, b) if at[a] ~= at[b] then return at[a] < at[b] end return a < b end)
		return list
	end
	local function save(list)
		local new, args = {}, { SCONF, "set-dock" }
		for _, k in ipairs(list) do
			local i = word_of(k)
			local w = i and words[i] or names_of(k)[1]
			if not w or not w:match("^[%w_.,:+()-]+$") then return log("dock: no name to keep for item", k) end
			new[#new + 1] = w
			args[#args + 1] = w
		end
		-- (the ones pleamar-wm does not know yet stay in the line)
		for _, w in ipairs(waiting) do
			local there = false
			for _, n in ipairs(new) do there = there or n:lower() == w:lower() end
			if not there then new[#new + 1] = w; args[#args + 1] = w end
		end
		words = new
		run("python3", args, function(out, code) if code ~= 0 then log("dock: the order not saved:", out) end end)
	end
	local pins_seen
	function count()
		local here = num("win.shown.0")
		local items = math.min(num("win.docks.0"), 12)
		local hn, best, bst, turn = {}, {}, {}, {}
		for k = 0, 11 do hn[k] = 0; best[k] = -1; bst[k] = -1 end
		for i = 0, 15 do
			local k = num("win." .. i .. ".dockat")
			local ok = yes("win." .. i .. ".open") and not yes("win." .. i .. ".aside")
				and num("win." .. i .. ".screen") == 0 and num("win." .. i .. ".workspace") == here and k >= 0 and k < 12
			turn[i] = 0
			if ok then
				turn[i] = hn[k]
				hn[k] = hn[k] + 1
				local s = num("wm.stamp." .. i)
				if s > bst[k] then bst[k] = s; best[k] = i end
			end
		end
		local place, pos = {}, 0
		local pl = pinned_order(items)
		for i, k in ipairs(pl) do
			place[k] = i - 1
			if k ~= i - 1 then dragged = true end
		end
		pos = #pl
		for k = 0, 11 do
			local vis = k < items and (yes("win.dock.0." .. k .. ".pinned") or hn[k] > 0)
			set("dk.hn." .. k, hn[k])
			set("dk.best." .. k, best[k])
			set("dk.hp." .. k, place[k] or pos)
			set("dk.hv." .. k, vis)
			if vis and not place[k] then pos = pos + 1 end
		end
		set("dk.hnn", pos)
		-- pinned or unpinned: pleamar-wm wrote the line in its own order
		if pins_seen and pins_seen ~= #pl and (dragged or #waiting > 0) then
			after(700, function() save(pinned_order(math.min(num("win.docks.0"), 12))) end)
		end
		pins_seen = #pl
		for i = 0, 15 do set("hp.turn." .. i, turn[i]) end
		-- all workspaces: a window elsewhere of a program in pleamar-wm's dock
		-- (a pinned one) goes with that item (dk.oc.K its windows elsewhere,
		-- dk.ow.K the one to go to); the other programs are added after it.
		-- An item and a window are the same program by any of their names:
		-- pleamar-wm's, the .desktop file's id or its Name (logic/wm.luau)
		local function txt(n)
			local ok, v = pcall(function() return text[n] end)
			return (ok and v or ""):lower()
		end
		local function keys(list)
			local out = {}
			for _, v in ipairs(list) do
				if v ~= "" then
					out[v] = true
					out[(v:gsub("%.desktop$", ""))] = true
				end
			end
			return out
		end
		local item_of = {}               -- a name -> the item
		for k = 0, items - 1 do
			for key in pairs(keys({ txt("win.dock.0." .. k .. ".name"), txt("dk.id." .. k), txt("dk.nm." .. k) })) do
				if item_of[key] == nil then item_of[key] = k end
			end
		end
		local oc, ow, os_, tot = {}, {}, {}, {}
		for k = 0, 11 do oc[k] = 0; ow[k] = -1; os_[k] = -1; tot[k] = 0 end
		local groups, order = {}, {}
		local all = get("ui.sw_here") ~= true
		local MAXX = 10
		if all then
			local function pinned(k) return k ~= nil and k < items and yes("win.dock.0." .. k .. ".pinned") end
			for i = 0, 15 do
				local app = txt("win." .. i .. ".app")
				if yes("win." .. i .. ".open") and not yes("win." .. i .. ".aside")
					and num("win." .. i .. ".screen") == 0 and num("win." .. i .. ".workspace") > 0 then
					local at = num("win." .. i .. ".dockat")
					local k = (at >= 0 and at < 12) and at or nil
					if not k and app ~= "" then
						for key in pairs(keys({ app, txt("wm.nm." .. i) })) do
							if item_of[key] then k = item_of[key]; break end
						end
					end
					local s = num("wm.stamp." .. i)
					if pinned(k) then
						tot[k] = tot[k] + 1
						if at < 0 then
							oc[k] = oc[k] + 1
							if s > os_[k] then os_[k] = s; ow[k] = i end
						end
					else
						local key = app ~= "" and app or ("#" .. i)
						if k then key = "item:" .. k end
						local g = groups[key]
						if not g then g = { key = key, w = i, s = -1, n = 0, k = -1, f = false }; groups[key] = g; order[#order + 1] = g end
						g.n = g.n + 1
						if s > g.s then g.s = s; g.w = i end
						if at >= 0 then g.k = at end
						if yes("win." .. i .. ".focused") then g.f = true end
					end
				end
			end
		end
		for k = 0, 11 do
			set("dk.oc." .. k, oc[k])
			set("dk.ow." .. k, ow[k])
			set("dk.tot." .. k, tot[k])
		end
		if xshown then
			local here = {}
			for _, g in ipairs(order) do here[g.key] = true end
			local gat = nil
			for i, p in ipairs(xshown) do
				if here[p.key] then
					xgone[p.key] = nil
				else
					if xgone[p.key] == nil then
						xgone[p.key] = true
						local key = p.key
						after(LEAVE_MS, function() if xgone[key] then xgone[key] = false; count() end end)
					end
					if xgone[p.key] then
						table.insert(order, math.min(i, #order + 1), { key = p.key, w = -1, n = 0, k = -1, f = false, leaving = true, ic = p.ic, nm = p.nm })
						here[p.key] = true
					else
						xgone[p.key] = nil
						gat = math.min(gat or (i - 1), i - 1)
					end
				end
			end
			if gat then set("dk.xgat", gat); emit("dk.xshift") end
		end
		set("dk.xn", math.min(#order, MAXX))
		local now = {}
		for j = 0, MAXX - 1 do
			local g = order[j + 1]
			set("dk.xlv." .. j, g ~= nil and g.leaving == true)
			set("dk.xw." .. j, g and g.w or -1)
			set("dk.xc." .. j, g and g.n or 0)
			set("dk.xk." .. j, g and g.k or -1)
			set("dk.xf." .. j, g ~= nil and g.f)
			local ic, nm = "", ""
			if g and g.leaving then
				ic, nm = g.ic or "", g.nm or ""
			elseif g then
				local ok1, a = pcall(function() return text["wm.ic." .. g.w] end)
				local ok2, b = pcall(function() return text["wm.nm." .. g.w] end)
				local ok3, c = pcall(function() return text["win." .. g.w .. ".app"] end)
				ic = ok1 and a or ""
				nm = (ok2 and b and b ~= "") and b or (ok3 and c or "")
			end
			if lastt["dk.xic." .. j] ~= ic then lastt["dk.xic." .. j] = ic; pcall(function() text["dk.xic." .. j] = ic end) end
			if lastt["dk.xnm." .. j] ~= nm then lastt["dk.xnm." .. j] = nm; pcall(function() text["dk.xnm." .. j] = nm end); require("logic/bus").changed("dk.items") end
			if g then now[#now + 1] = { key = g.key, ic = ic, nm = nm } end
		end
		xshown = now
	end
	-- once a burst of changes is over (a window moving changes several at once)
	local queued = false
	local function soon()
		if queued then return end
		queued = true
		after(16, function() queued = false; count() end)
		-- (and once more a little later: a new window's icon and name come
		-- from logic/wm.luau a moment after it opens, unheard here)
		after(1500, count)
	end
	local names = { "fact:win.shown.0", "fact:win.docks.0", "fact:ui.sw_here" }
	for i = 0, 15 do
		for _, f in ipairs({ "open", "aside", "screen", "workspace", "dockat", "focused" }) do
			names[#names + 1] = "fact:win." .. i .. "." .. f
		end
		names[#names + 1] = "fact:wm.stamp." .. i
	end
	for k = 0, 11 do
		names[#names + 1] = "fact:win.dock.0." .. k .. ".pinned"
		names[#names + 1] = "text:win.dock.0." .. k .. ".name"
	end
	for i = 0, 15 do names[#names + 1] = "text:win." .. i .. ".app" end
	for _, n in ipairs(names) do pcall(on, n, soon) end
	count()
	pcall(sys.watch, "apps", function(l)
		desk, prog = l or {}, {}
		soon()
	end)
	run("python3", { SCONF, "dock" }, function(out, code)
		if code ~= 0 then return end
		for w in (out or ""):gmatch("%S+") do words[#words + 1] = w end
		count()
	end)
	-- the installer pinned an app it has just installed (session-conf.py
	-- add-dock): pleamar-wm shows it from the next login, and the line must
	-- still have it then
	on("dk.reload", function()
		run("python3", { SCONF, "dock" }, function(out, code)
			if code ~= 0 then return end
			local had = {}
			for _, w in ipairs(words) do had[w:lower()] = true end
			words = {}
			for w in (out or ""):gmatch("%S+") do
				words[#words + 1] = w
				if not had[w:lower()] then waiting[#waiting + 1] = w end
			end
			count()
		end)
	end)
	-- a pin dragged: item k, its new place among them
	on("dk.move", function(code)
		code = math.floor(tonumber(code) or -1)
		-- (once it has slid into its place)
		after(160, function()
			if code >= 0 then
				local k, to = code // 100, code % 100
				local pl = pinned_order(math.min(num("win.docks.0"), 12))
				for i, x in ipairs(pl) do
					if x == k and to < #pl and to ~= i - 1 then
						table.remove(pl, i)
						table.insert(pl, to + 1, k)
						dragged = true
						save(pl)
						count()
						break
					end
				end
			end
			fact["dk.drm"] = false
			fact["dk.dr"] = -1
		end)
	end)
end
