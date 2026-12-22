-- The login screen in your colours (tools/greeter-sync.py; SDDM's Flamingo
-- theme, sddm/flamingo): made again whenever the style, the accent, a
-- palette theme's colours, the wallpaper shown or your picture changes,
-- once they have been still for 3 s (told: session.luau's bus; the picture:
-- Settings › Users says greeter.sync); and once at each login, which
-- catches a picture changed elsewhere. The tool does nothing when the login
-- screen isn't installed. Plasma's lock screen (Flamingo Plasma) follows
-- the same changes and Appearance › Lock Screen › Use Wallpaper.
return function(bus)
	local TOOL = (sys.ask("env", "HOME") or "") .. "/.config/pleamar/wm/tools/greeter-sync.py"
	local function hex(n)
		local f = function(c) return string.format("%02x", math.floor(math.max(0, math.min(1, tonumber(fact["th." .. n .. "." .. c]) or 0)) * 255 + 0.5)) end
		return "#" .. f("r") .. f("g") .. f("b")
	end
	local function args()
		local a = { TOOL }
		-- the wallpaper as it is drawn (wall.shown: in the theme's colours when
		-- Adapt to Theme Colors is on, logic/walladapt.luau), as the lock screen
		-- blurs it; the original until that copy exists
		local w = text["wall.shown"] or ""
		if w == "" then w = text["wall.path"] or "" end
		if w ~= "" then a[#a + 1] = "--wall"; a[#a + 1] = w end
		if fact["th.on"] == true then
			-- base: the dark variant's own darkest (th.dk) or the background
			local dark = fact["th.dark"] == true
			for _, v in ipairs({ "--palette", dark and "1" or "0", dark and hex("dk") or hex("bg"), hex("bg"), hex("fg"), hex("pop"), hex("fg"), hex("acc") }) do a[#a + 1] = v end
		end
		return a
	end
	local last, pending, gen = "", nil, 0
	local function key()
		local f = function(n) return tostring(fact[n]) end
		return table.concat({ text["wall.path"] or "", text["wall.shown"] or "", f("style"), f("accent"), f("th.on"), f("th.dark"), f("ui.lockwall"), f("ui.lockprim"), f("ui.lockstyle"), f("lay.mpl"), text["qs.mexcl"] or "",
			f("th.bg.r"), f("th.bg.g"), f("th.fg.r"), f("th.acc.r"), f("th.acc.g"), f("th.acc.b"), f("acc.on"), f("acc.r"), f("acc.g"), f("acc.b") }, "|")
	end
	-- (and Plasma's lock screen, Flamingo's look: tools/plasma-lock.py,
	-- which does nothing outside Flamingo Plasma; the same arguments)
	local LOCK = (sys.ask("env", "HOME") or "") .. "/.config/pleamar/wm/tools/plasma-lock.py"
	local function sync()
		local a = args()
		run("python3", a, function(out, code)
			if code ~= 0 then log("greeter-sync:", out) end
		end, { errors = true })
		local b = { LOCK, "sync" }
		for i = 2, #a do b[#b + 1] = a[i] end
		run("python3", b, function(out, code)
			if code ~= 0 then log("plasma-lock:", out) end
		end, { errors = true })
	end
	local function soon()
		gen = gen + 1
		local mine = gen
		after(3000, function() if mine == gen then sync() end end)
	end
	local function check()
		local k = key()
		if k == last then return end
		last = k
		soon()
	end
	-- your picture (nothing in the key: AccountsService has it): every time
	on("greeter.sync", soon)
	bus.heard({ "text:wall.path", "text:wall.shown", "fact:ui.lockwall", "fact:ui.lockprim", "fact:ui.lockstyle", "fact:lay.mpl", "text:qs.mexcl", "fact:style", "fact:accent", "fact:th.fg.r", "fact:th.acc.r", "fact:th.acc.g", "fact:th.acc.b", "fact:th.on", "fact:th.dark", "fact:th.bg.r", "fact:th.bg.g", "fact:th.bg.b", "fact:acc.on" }, check)
	check()
end
