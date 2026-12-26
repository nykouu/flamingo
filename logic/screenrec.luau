-- Screen Record (Quick Settings; tools/screenrec.py with wf-recorder): on,
-- off, what it hears (rec.audio, settings.conf screenrec_audio), and the
-- time it has been going (rec.time, a second at a time while recording).
-- On Flamingo Plasma tools/screenrec.py records through the desktop portal
-- (Plasma asks which monitor the first time: start waits for the answer).
-- opt.fallback (Flamingo Lite): what to do where nothing here can record.
-- The screenshot tool's GIF and Video (logic/screenshot.luau) start one of
-- a part of a monitor through bus.rec_region(gif, x, y, w, h, m, k): the box
-- in its own pixels, the monitor { name, x, y, w, h } and its number. The
-- same recording, the same indicator and Stop; a GIF has no sound.
return function(opt)
	local fallback = type(opt) == "table" and opt.fallback or nil
	local home = sys.ask("env", "HOME") or ""
	local TOOL = home .. "/.config/pleamar/wm/tools/screenrec.py"
	local CONF = home .. "/.config/pleamar/wm/tools/flamingo-conf.py"
	local NAMES = { [0] = "No Audio", "System Audio", "Audio & Microphone" }
	local busy, secs, gen = false, 0, 0
	local function subtitle()
		if fact["rec.on"] == true then
			text["rec.sub"] = string.format("%d:%02d", math.floor(secs / 60), secs % 60)
			text["rec.time"] = text["rec.sub"]
		else
			text["rec.sub"] = NAMES[tonumber(fact["rec.audio"]) or 1] or tr("System Audio")
		end
	end
	run("python3", { CONF, "get-all" }, function(out, code)
		if code ~= 0 then return end
		local v = tonumber((out or ""):match("screenrec_audio=(%d)"))
		if v then fact["rec.audio"] = v end
		subtitle()
	end)
	subtitle()
	on("qs.rec_pick", function(k)
		k = tonumber(k) or 1
		fact["rec.audio"] = k
		subtitle()
		run("python3", { CONF, "set", "screenrec_audio", tostring(k) }, function() end)
	end)
	local function tick(mine)
		after(1000, function()
			if mine ~= gen or fact["rec.on"] ~= true then return end
			secs = secs + 1
			subtitle()
			tick(mine)
		end)
	end
	-- (the screenshot tool's recording: its border and Done / Cancel,
	-- parts/screenshot/screenshot.plm shot.rec)
	local function untool()
		if fact["shot.rec"] == true then fact["shot.rec"] = false end
	end
	local function mine_gen() return gen end
	-- the window's place while it is recorded: "X Y W H MONITOR" lines from
	-- tools/screenrec.py follow (it ends with the recording)
	local function follow(id, names, g)
		pcall(spawn, "python3", { TOOL, "follow", id }, function(line)
			if g ~= gen or fact["rec.on"] ~= true then return end
			local x, y, w, h, name = (line or ""):match("^(%-?%d+) (%-?%d+) (%d+) (%d+) (%S*)$")
			local k = nil
			for i, n in ipairs(names) do if n == name then k = i - 1 end end
			if not x or not k then
				fact["shot.rec_follow"] = true          -- (gone, minimized, or where no copy is)
				return
			end
			fact["shot.rec_mon"] = k
			fact["shot.rec_x"], fact["shot.rec_y"] = tonumber(x), tonumber(y)
			fact["shot.rec_w"], fact["shot.rec_h"] = tonumber(w), tonumber(h)
			fact["shot.rec_follow"] = false
		end, function() end)
	end
	local function stop(discard)
		if busy then return end
		busy = true
		gen = gen + 1
		fact["rec.on"] = false
		untool()
		subtitle()
		run("python3", { TOOL, discard == true and "cancel" or "stop" }, function(out, code)
			busy = false
			if code ~= 0 then log("screenrec: " .. tostring(out)) end
		end)
	end
	local function start(region)
		if busy then return end
		busy = true
		fact["menu.open"] = "none"
		local args = { TOOL, "start", tostring(tonumber(fact["rec.audio"]) or 1) }
		if region then
			args = { TOOL, "start", region.gif and "0" or tostring(tonumber(fact["rec.audio"]) or 1),
				region.geom, region.gif and "gif" or "video", tostring(region.float or 0) }
			-- (a window: recorded alone, following it, tools/screenrec.py)
			if region.win then args[#args + 1] = region.win[1]; args[#args + 1] = tostring(region.win[2] or "") end
		end
		-- (the menu, or the screenshot tool, fades out of the picture first)
		after(300, function()
			run("python3", args, function(out, code)
				busy = false
				if code ~= 0 then
					if fallback and (out or ""):find("missing", 1, true) then fallback() return end
					if not (out or ""):find("cancelled", 1, true) then log("screenrec: " .. tostring(out)) end
					return
				end
				secs = 0
				gen = gen + 1
				fact["rec.on"] = true
				if region then
					fact["shot.rec_mon"] = region.k
					fact["shot.rec_x"], fact["shot.rec_y"] = region.x, region.y
					fact["shot.rec_w"], fact["shot.rec_h"] = region.w, region.h
					-- (a window recorded alone: its outline follows it, KWin telling
					-- where it goes; hidden while it is minimized or gone)
					fact["shot.rec_follow"] = false
					fact["shot.rec"] = true
					if region.win and (region.win[3] or "") ~= "" then follow(region.win[3], region.win[4] or {}, mine_gen()) end
				end
				subtitle()
				tick(gen)
			end)
		end)
	end
	on("qs.rec_toggle", function()
		if fact["rec.on"] == true then stop() else start() end
	end)
	-- (float: a window's corner radius, for Floating Window: it is recorded
	-- on nothing, with its corners and a shadow; 0 as it is)
	-- (win: { app id, title } of a window to record alone, following it)
	require("logic/bus").rec_region = function(gif, x, y, w, h, m, k, float, win)
		if fact["rec.on"] == true then return false end
		local r = function(v) return tostring(math.floor((tonumber(v) or 0) + 0.5)) end
		start({ gif = gif, geom = table.concat({ r(x), r(y), r(w), r(h), r(m.w), r(m.x), r(m.y), tostring(m.name) }, ","), k = k,
			float = math.max(0, math.floor((tonumber(float) or 0) + 0.5)), win = type(win) == "table" and win or nil,
			x = tonumber(x) or 0, y = tonumber(y) or 0, w = tonumber(w) or 0, h = tonumber(h) or 0 })
		return true
	end
	on("rec.stop", function() stop() end)
	on("shot.rec_done", function() stop() end)
	on("shot.rec_cancel", function() stop(true) end)
end
