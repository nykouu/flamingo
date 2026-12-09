-- Video wallpapers: GNOME's background (org.gnome.desktop.background
-- picture-uri) may name a video (Settings › Appearance › Background takes
-- MP4, WebM, MKV, MOV). pleamar's `video` service plays it inside the scene
-- (parts/background/background.plm draws its picture where the wallpaper's
-- would be): looping, silent, filling the screen, decoded on the graphics
-- card where it can (CUDA, VA-API) at no more than 2560 × 1440. A picture
-- again closes it and goes back to wall.path.
--
-- Its still frame (tools/wall-still.py) is the wallpaper as far as everything
-- else goes: shown until the first picture comes (and if none ever does), and
-- what the lock screen, the blurred backgrounds, the login screen and the
-- workspace thumbnails draw.
--
-- Adapt to Theme Colors: the theme's lookup table (tools/wall-adapt.py strip),
-- which the scene draws under the picture for shaders/wall-lut.wgsl to read;
-- every frame is mapped on the graphics card, the video itself untouched.
-- Meanwhile a copy already in the theme's colours is made once
-- (tools/wall-adapt.py video: ffmpeg's lut3d, kept in the cache), and once
-- it is there that copy plays with no shader: each frame costs the card one
-- pass less (2026-12-04). A new theme, Dark Style or the option itself: the
-- original again with a new table, at once, and a new copy made behind it.
--
-- Paused while a maximized or fullscreen window covers it (the scene says when:
-- wall.pause): the service does nothing while paused.
local VIDEO = { mp4 = true, webm = true, mkv = true, mov = true, m4v = true, avi = true, ogv = true }
-- the largest the frames are decoded at (fitted, never bigger than the video's own)
local DECODE_W, DECODE_H = 2560, 1440

local function unquote(s)
	s = (s or ""):gsub("%s+$", "")
	return (s:gsub("^'(.*)'$", "%1"))
end

return function(bus)
	local function call(...) return pcall(sys.call, ...) end
	local HOME = sys.ask("env", "HOME") or ""
	local ADAPT = HOME .. "/.config/pleamar/wm/tools/wall-adapt.py"
	local STILL = HOME .. "/.config/pleamar/wm/tools/wall-still.py"
	local playing = ""      -- what the video service plays ("" nothing)
	local source = ""       -- the wallpaper's own video (playing, or its adapted copy)
	local strip_n = 0
	local bake_n = 0        -- the latest adapted copy asked for
	local paused = false    -- the scene's wall.pause (kept across a new open)

	-- the shader on or off as the file just opened shows its first picture,
	-- not before: the adapted copy under the table (or the original without
	-- it) mapped the colours twice, or not at all, for a few seconds after a
	-- style change (2026-12-07)
	local have_strip = false  -- the theme's table is there
	local lut_after = nil     -- wv.lut once the file opened last shows (nil: nothing waiting)
	local lut_n = 0
	local function lut_when_shown(v)
		lut_after = v
		lut_n = lut_n + 1
		local mine = lut_n
		-- (if the service never says it loaded)
		after(1500, function()
			if mine == lut_n and lut_after ~= nil then fact["wv.lut"] = lut_after; lut_after = nil end
		end)
	end
	local seek_to = nil
	on("fact:wv.ld", function()
		if seek_to then call("video.seek", seek_to); seek_to = nil end
		if lut_after ~= nil then fact["wv.lut"] = lut_after; lut_after = nil end
	end)
	local function open(path, at)
		local ok, err = call("video.open", path, DECODE_W, DECODE_H)
		if not ok then
			log("video wallpaper: the video service could not open it:", tostring(err))
			return false
		end
		call("video.loop", true)
		call("video.mute", true)
		if paused then call("video.pause") end
		-- (the same video, another file: from the same moment, once its
		-- first picture is there: a seek before it is lost)
		seek_to = (at and at > 0) and at or nil
		-- (if the scene never says: loaded may not drop between two files)
		if seek_to then
			local mine = seek_to
			after(6000, function() if seek_to == mine then call("video.seek", mine); seek_to = nil end end)
		end
		playing = path
		return true
	end
	-- a style, theme or adapted copy swaps the file, not the moment: the
	-- scene says where the picture is (wv.mark -> wv.pos), and the new file
	-- opens there (the copy keeps the original's timing: ffmpeg's lut3d)
	local swap_to = nil
	local function swap(path)
		if playing == "" then open(path); return end
		swap_to = path
		emit("wv.mark")
	end
	on("fact:wv.mk", function()
		local p = swap_to
		swap_to = nil
		if not p or p == playing or source == "" then return end
		-- (a little on: the time the new file takes to give its first picture;
		-- a file swapped again before its first picture: the moment it was
		-- going to, not its 0 — the original, then at once its cached copy)
		local pos = seek_to or ((tonumber(fact["wv.pos"]) or 0) + (paused and 0 or 0.3))
		local ok = open(p, pos)
		-- (the original under the table, the copy without it: once it shows)
		if ok then lut_when_shown(p == source and have_strip) end
	end)
	-- the copy in the theme's colours: once made, it plays instead, with no
	-- shader (asked again, it is the cache's at once)
	local function bake()
		bake_n = bake_n + 1
		local mine, src = bake_n, source
		run("python3", { ADAPT, "video", src }, function(out, code)
			local p = (out or ""):gsub("%s+$", "")
			if mine ~= bake_n or source ~= src or code ~= 0 or p == "" then return end
			if playing ~= p then swap(p) end
		end)
	end
	-- the theme's table for the shader, or none; the original plays again
	-- under it while a new copy is made
	local function restrip()
		bake_n = bake_n + 1
		if source ~= "" and playing ~= source then swap(source) end
		run("python3", { ADAPT, "strip" }, function(out)
			local p = (out or ""):gsub("%s+$", "")
			if p ~= "" then
				strip_n = strip_n + 1
				text["wv.strip"] = p .. "?" .. strip_n
			end
			have_strip = p ~= ""
			if lut_after ~= nil then
				-- (the original is opening: the table goes on with its first picture)
				lut_after = have_strip and playing == source
			elseif playing == source and swap_to == nil then
				fact["wv.lut"] = have_strip
			elseif not have_strip then
				fact["wv.lut"] = false
			end
			if p ~= "" then bake() end
		end)
	end

	local function stop()
		swap_to = nil
		if playing ~= "" then call("video.close") end
		playing, source = "", ""
		bake_n = bake_n + 1
		fact["wv.want"] = false
	end
	local function play(path)
		if source == path then return end
		source = path
		-- (its copy in the theme's colours, if made already: played from the
		-- first picture, so a login never shows the original's colours
		-- first, 2026-12-08; else the original under the table, as before)
		run("python3", { ADAPT, "video-cached", path }, function(out, code)
			if source ~= path then return end
			local copy = (out or ""):gsub("%s+$", "")
			if code == 0 and copy ~= "" then
				if not open(copy) then playing, source = "", ""; return end
				fact["wv.lut"] = false
				fact["wv.want"] = true
				-- (the table still fetched, for a theme change later; it
				-- finds the copy already playing and keeps it)
				run("python3", { ADAPT, "strip" }, function(o)
					local p = (o or ""):gsub("%s+$", "")
					if p ~= "" then strip_n = strip_n + 1; text["wv.strip"] = p .. "?" .. strip_n end
					have_strip = p ~= ""
				end)
				return
			end
			if not open(path) then playing, source = "", ""; return end
			fact["wv.want"] = true
			restrip()
		end)
	end

	local function apply(p)
		local ext = (p:match("%.(%w+)$") or ""):lower()
		if p:sub(1, 1) == "/" and VIDEO[ext] then
			play(p)
			-- its still frame becomes the wallpaper for the rest (tools/wall-still.py,
			-- kept in the cache): shown until the first picture comes, and if none does
			run("python3", { STILL, p }, function(out, code)
				local s = (out or ""):gsub("%s+$", "")
				if code == 0 and s ~= "" and source == p then text["wall.path"] = s; bus.changed("text:wall.path") end
			end)
		else
			stop()
			if p:sub(1, 1) == "/" and p ~= "" then text["wall.path"] = p; bus.changed("text:wall.path") end
		end
	end
	local function read()
		run("gsettings", { "get", "org.gnome.desktop.background", "picture-uri" }, function(out, code)
			if code == 0 then apply((unquote(out):gsub("^file://", ""))) end
		end)
	end
	read()
	-- (Settings' `emit wall.reload`, and logic/prefs.luau's after Select
	-- Random on Login chose another: bus.changed("wall.reload"))
	bus.heard({ "wall.reload" }, read)

	-- the option, the theme or Dark Style changed: another table (or none)
	on("wall.adapt", function() if playing ~= "" then restrip() end end)
	local tkey = ""
	local function theme_check()
		local f = function(n) return tostring(fact[n]) end
		local k = table.concat({ f("th.on"), f("th.dark"), f("th.bg.r"), f("th.bg.g"), f("th.bg.b") }, "|")
		if k ~= tkey then
			local first = tkey == ""
			tkey = k
			if not first and playing ~= "" then restrip() end
		end
	end
	theme_check()
	bus.heard({ "fact:th.on", "fact:th.dark", "fact:th.bg.r", "fact:th.bg.g", "fact:th.bg.b" }, theme_check)

	-- paused under a maximized or fullscreen window (the scene says when)
	on("wall.pause", function(v)
		paused = (tonumber(v) or 0) == 1
		if playing == "" then return end
		if paused then call("video.pause") else call("video.play") end
	end)
end
