-- Screen Record (Quick Settings; tools/screenrec.py with wf-recorder): on,
-- off, what it hears (rec.audio, settings.conf screenrec_audio), and the
-- time it has been going (rec.time, a second at a time while recording).
-- On Flamingo Plasma tools/screenrec.py records through the desktop portal
-- (Plasma asks which monitor the first time: start waits for the answer).
-- opt.fallback (Flamingo Lite): what to do where nothing here can record.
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
			text["rec.sub"] = NAMES[tonumber(fact["rec.audio"]) or 1] or "System Audio"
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
	local function stop()
		if busy then return end
		busy = true
		gen = gen + 1
		fact["rec.on"] = false
		subtitle()
		run("python3", { TOOL, "stop" }, function(out, code)
			busy = false
			if code ~= 0 then log("screenrec: " .. tostring(out)) end
		end)
	end
	local function start()
		if busy then return end
		busy = true
		fact["menu.open"] = "none"
		-- (the menu fades out of the picture first)
		after(300, function()
			run("python3", { TOOL, "start", tostring(tonumber(fact["rec.audio"]) or 1) }, function(out, code)
				busy = false
				if code ~= 0 then
					if fallback and (out or ""):find("missing", 1, true) then fallback() return end
					if not (out or ""):find("cancelled", 1, true) then log("screenrec: " .. tostring(out)) end
					return
				end
				secs = 0
				gen = gen + 1
				fact["rec.on"] = true
				subtitle()
				tick(gen)
			end)
		end)
	end
	on("qs.rec_toggle", function()
		if fact["rec.on"] == true then stop() else start() end
	end)
	on("rec.stop", stop)
end
