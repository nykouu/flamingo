-- The programs the launchers list (the app grid and its search:
-- logic/apps.luau; the start menu: logic/startmenu.luau): pleamar's `apps`,
-- without the ones the user's own folder hides and one entry for each id
-- (tools/app-hidden.py says which). Told again whenever one is installed,
-- removed, hidden or shown. What matches windows to programs (logic/wm.luau,
-- notifications, switcher) keeps the whole list: a hidden program has windows.
local home = sys.ask("env", "HOME") or ""
local followers, last, raw, gen = {}, nil, nil, 0
local function tell()
	for _, f in ipairs(followers) do f(last) end
end
local function sift()
	gen = gen + 1
	local mine, list = gen, raw or {}
	run("python3", { home .. "/.config/pleamar/wm/tools/app-hidden.py" }, function(out, code)
		if mine ~= gen then return end
		local ok, v = pcall(json.decode, out or "")
		if code ~= 0 or not ok or type(v) ~= "table" then
			log("applist: app-hidden.py:", out)
			last = list
			tell()
			return
		end
		local hidden, first = {}, v.first or {}
		for _, id in ipairs(v.hidden or {}) do hidden[id] = true end
		-- (of two with one id, the one whose name is the first file's)
		local at, t = {}, {}
		for _, a in ipairs(list) do
			local id = (a.id or ""):gsub("%.desktop$", "")
			if id == "" then t[#t + 1] = a
			elseif not hidden[id] then
				if not at[id] then t[#t + 1] = a; at[id] = #t
				elseif first[id] and t[at[id]].name ~= first[id] and a.name == first[id] then t[at[id]] = a end
			end
		end
		last = t
		tell()
	end)
end
return function(f)
	followers[#followers + 1] = f
	if #followers == 1 then
		sys.watch("apps", function(l) raw = l or {}; sift() end)
	elseif last then
		f(last)
	end
end
