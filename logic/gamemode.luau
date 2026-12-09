-- Feral's GameMode (tools/gamemode.py; Quick Settings › Game Mode): the
-- toggle turns it on and off, and it follows the Immersive Workspace (on
-- going in, off coming out, unless it was turned on by hand).
--   Flamingo Desktop: the scene says when (gm.auto, parts/wm/immersive.plm).
--   Flamingo Plasma: logic/litewin.luau, from KWin's current workspace
--   (kwin/scripts/flamingo-wm names it "Immersive"), through bus.gm_auto.
return function(bus)
	local home = sys.ask("env", "HOME") or ""
	local GM = home .. "/.config/pleamar/wm/tools/gamemode.py"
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
	local function follow(v)
		v = tonumber(v) or 0
		if v == 1 and fact["gm.on"] ~= true and fact["gm.ok"] == true then
			auto = true
			set(true)
		elseif v == 0 and auto then
			auto = false
			set(false)
		end
	end
	if bus then
		bus.gm_auto = follow
	else
		on("gm.auto", follow)
	end
	on("qs.gm_toggle", function()
		auto = false
		set(fact["gm.on"] ~= true)
	end)

	-- Immersive Workspace › Mute When Unfocused (settings.conf imm_mute,
	-- imm.mute): the game's sound off while another window has the focus
	-- (tools/app-mute.py). Told the game and whether it has the focus:
	-- Flamingo Desktop's scene (imm.focus 1 or 0, parts/wm/immersive.plm; the
	-- game by its window's app id, pleamar-wm says no process), Flamingo
	-- Plasma's windows (logic/litewin.luau, bus.game_focus, by its process).
	local MUTE = home .. "/.config/pleamar/wm/tools/app-mute.py"
	local muted = nil        -- the game muted now: { "1234" } or { "app", "steam_app_1" }
	local game, focused = nil, true
	local function same(a, b)
		if a == nil or b == nil then return a == b end
		return table.concat(a, " ") == table.concat(b, " ")
	end
	local function args(g, v)
		local t = { MUTE }
		for _, x in ipairs(g) do t[#t + 1] = x end
		t[#t + 1] = v
		return t
	end
	local function apply()
		local want = (fact["imm.mute"] == true and game ~= nil and not focused) and game or nil
		if same(want, muted) then return end
		if muted then run("python3", args(muted, "off"), function() end) end
		if want then run("python3", args(want, "on"), function() end) end
		muted = want
	end
	local function game_focus(g, has)
		game = g
		focused = has == true
		apply()
	end
	if bus then
		bus.game_focus = function(pid, has)
			pid = math.floor(tonumber(pid) or 0)
			game_focus(pid > 0 and { tostring(pid) } or nil, has)
		end
	else
		on("imm.focus", function(v)
			local w = math.floor(tonumber(fact["imm.w"]) or -1)
			local app = w >= 0 and (text["win." .. w .. ".app"] or "") or ""
			game_focus(app ~= "" and { "app", app } or nil, (tonumber(v) or 1) == 1)
		end)
		-- (the game left the Immersive Workspace, or closed)
		on("fact:imm.w", function() if (tonumber(fact["imm.w"]) or -1) < 0 then game_focus(nil, true) end end)
	end
	on("fact:imm.mute", apply)
end
