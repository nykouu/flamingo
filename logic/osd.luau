-- The keyboard's own keys (volume, brightness, media) and the brightness
-- slider. pleamar-wm hands the keys to the scene (keys.conf: `bind
-- XF86AudioRaiseVolume repeat locked vol_up`); the scene shows the OSD and
-- this does what the key says, as gnome-settings-daemon's media-keys
-- plugin does.
return function()
	local function call(...)
		local ok, err = pcall(sys.call, ...)
		if not ok then log("keys:", (...), "failed:", err) end
		return ok
	end

	-- ---- Volume: org.gnome.settings-daemon.plugins.media-keys volume-step
	-- is 6 (%), held to 100 % (allow-volume-above-100-percent is off). Up
	-- while muted unmutes, as gsd does.
	local snd = {}
	sys.watch("audio", function(a) snd = a or {} end)
	local VOL_STEP = 0.06
	local function vol(d)
		local v = math.min(tonumber(fact["au.vmax"]) or 1, math.max(0, (snd.volume or 0) + d))
		if snd.muted and d > 0 then call("audio.mute", false); snd.muted = false end
		call("audio.volume", v)
		snd.volume = v -- a held key steps on from here before the report comes
	end
	-- the volume's sound (gsd media-keys plays audio-volume-change from the
	-- sound theme), only while nothing plays: what plays says the volume
	-- itself. Played as an event sound, so it is not a stream that plays.
	local SOUND_TOOL = (sys.ask("env", "HOME") or "") .. "/.config/pleamar/wm/tools/sound-path.py"
	local sound_file = ""
	local function find_sound()
		run("python3", { SOUND_TOOL, "audio-volume-change" }, function(out)
			sound_file = (out or ""):gsub("%s+$", "")
		end)
	end
	find_sound()
	every(30000, find_sound) -- the theme may change in Settings or elsewhere
	local sounding = false
	local function feedback()
		if sound_file == "" or sounding or fact["ui.vsound"] == false then return end
		for _, a in ipairs(snd.apps or {}) do
			if a.playing then return end
		end
		sounding = true
		after(100, function() sounding = false end)
		run("paplay", { "--property=media.role=event", "--client-name=Flamingo", sound_file }, function() end)
	end
	on("vol_up", function() vol(VOL_STEP); feedback() end)
	on("vol_down", function() vol(-VOL_STEP); feedback() end)
	on("vol_mute", function() call("audio.mute") end)
	on("mic_mute", function() call("audio.input_mute") end)

	-- ---- Media keys: to the player MPRIS reports.
	on("play_pause", function() call("media.toggle") end)
	on("media_next", function() call("media.next") end)
	on("media_prev", function() call("media.previous") end)

	-- ---- Brightness. pleamar sets it with brightnessctl; without it, logind
	-- does (tools/backlight.py). The helper runs one at a time and only the
	-- newest level waits, so dragging the slider does not queue processes.
	local bri = {}
	sys.watch("brightness", function(b) bri = b or {} end)
	local home = sys.ask("env", "HOME") or ""
	local HELPER = home .. "/.config/pleamar/wm/tools/backlight.py"
	local through_logind = false
	local busy, pending = false, nil
	local function push()
		if busy or not pending then return end
		local v = pending
		pending = nil
		busy = true
		run("python3", { HELPER, string.format("%.4f", v) }, function(out, code)
			busy = false
			if code ~= 0 then log("brightness: logind did not set it:", out) end
			push()
		end)
	end
	local function set_brightness(v)
		v = math.min(1, math.max(0.01, v))
		bri.level = v
		if not through_logind then
			local ok, err = pcall(sys.call, "brightness.level", v)
			if ok then return end
			through_logind = true
			log("brightness: pleamar could not set it (" .. tostring(err) .. "): through logind from now on")
		end
		pending = v
		push()
	end
	-- gsd-power steps a twentieth of the range (BRIGHTNESS_STEP_AMOUNT)
	local BRI_STEP = 0.05
	-- the brightness keys a laptop sends outside its keyboard (the ACPI
	-- Video Bus, WMI hotkeys), which pleamar-wm does not open: read by
	-- tools/hotkeys.py, which emits bri_up / bri_down here (needs the udev
	-- rule in tools/70-flamingo-hotkeys.rules: docs/deploy.md)
	run("python3", { (sys.ask("env", "HOME") or "") .. "/.config/pleamar/wm/tools/hotkeys.py" }, function(out, code)
		if code ~= 0 then log("hotkeys.py:", out) end
	end)
	on("bri_up", function() if bri.present then set_brightness((bri.level or 0) + BRI_STEP) end end)
	on("bri_down", function() if bri.present then set_brightness((bri.level or 0) - BRI_STEP) end end)
	on("qs.brightness", function(v) set_brightness(v) end)
end
