-- The Immersive Workspace (parts/wm/immersive.plm) and Feral's GameMode
-- (tools/gamemode.py; Quick Settings › Game Mode).
--   On or off from settings.conf (immersive_workspace).
--   GameMode follows the Immersive Workspace (on going in, off coming out,
--   unless it was turned on by hand), and the toggle turns it on and off.
return function()
	local home = sys.ask("env", "HOME") or ""
	local GM = home .. "/.config/pleamar/wm/tools/gamemode.py"
	local CONF = home .. "/.config/pleamar/wm/tools/flamingo-conf.py"
	run("python3", { CONF, "get-all" }, function(out, code)
		if code == 0 then fact["imm.on"] = (out or ""):match("immersive_workspace=1") ~= nil end
	end)

	local auto = false
	local function status()
		run("python3", { GM, "status" }, function(out)
			local s = (out or ""):match("%a+") or "off"
			fact["gm.ok"] = s ~= "missing"
			fact["gm.on"] = s == "on"
		end)
	end
	status()
	local function set(on)
		fact["gm.on"] = on
		run("python3", { GM, on and "on" or "off" }, function(out, code)
			if code ~= 0 then log("gamemode:", out) end
			status()
		end)
	end
	on("gm.auto", function(v)
		v = tonumber(v) or 0
		if v == 1 and fact["gm.on"] ~= true and fact["gm.ok"] == true then
			auto = true
			set(true)
		elseif v == 0 and auto then
			auto = false
			set(false)
		end
	end)
	on("qs.gm_toggle", function()
		auto = false
		set(fact["gm.on"] ~= true)
	end)

	-- the ambilight (parts/background/background.plm): the picture of the
	-- Immersive Workspace's window, asked of the thumbnails service only
	-- while the overview shows it
	local want, last, asked = false, nil, nil
	-- a new picture into the hidden slot, then that slot shown (the scene
	-- fades between them): at most one every 1.5 s, the newest one kept
	local shown, waiting, resting = "", nil, false
	local slot = 0
	local function show_pic(p)
		if p == shown then return end
		if resting then waiting = p return end
		shown, resting = p, true
		local other = 1 - slot
		text["amb.p" .. other] = p
		after(120, function()
			slot = other
			fact["amb.slot"] = slot
			fact["amb.has"] = true
		end)
		after(1500, function()
			resting = false
			if waiting then local w = waiting; waiting = nil; show_pic(w) end
		end)
	end
	local function pick()
		if not want or type(last) ~= "table" then return end
		local title, app = nil, nil
		local w = tonumber(fact["imm.w"]) or -1
		if w >= 0 and fact["win." .. w .. ".open"] == true then
			title = text["win." .. w .. ".title"] or ""
			app = text["win." .. w .. ".app"] or ""
		end
		if not title then fact["amb.has"] = false return end
		-- (by its title, and its program where both say the same)
		local best = nil
		for _, t in ipairs(last.list or {}) do
			if (t.title or "") == title and (best == nil or (t.app or "") == app) then best = t end
		end
		if not best then return end
		if asked ~= best.id then
			asked = best.id
			pcall(sys.call, "thumbnails.want", { best.id })
		end
		if (best.picture or "") ~= "" then show_pic(best.picture) end
	end
	local ok, err = pcall(sys.watch, "thumbnails", function(t) last = t; pick() end)
	if not ok then log("immersive: thumbnails:", err) end
	on("amb.want", function(v)
		want = (tonumber(v) or 0) == 1
		if want then pick()
		else
			asked = nil
			shown, waiting = "", nil
			fact["amb.has"] = false
			pcall(sys.call, "thumbnails.want")
		end
	end)
end
