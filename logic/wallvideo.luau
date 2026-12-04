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
-- A new theme, Dark Style or the option itself: a new table, at once, with
-- no new player and no black between.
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

return function()
	local function call(...) return pcall(sys.call, ...) end
	local HOME = sys.ask("env", "HOME") or ""
	local ADAPT = HOME .. "/.config/pleamar/wm/tools/wall-adapt.py"
	local STILL = HOME .. "/.config/pleamar/wm/tools/wall-still.py"
	local playing = ""      -- what the video service plays ("" nothing)
	local strip_n = 0

	-- the theme's table for the shader, or none
	local function restrip()
		run("python3", { ADAPT, "strip" }, function(out)
			local p = (out or ""):gsub("%s+$", "")
			if p ~= "" then
				strip_n = strip_n + 1
				text["wv.strip"] = p .. "?" .. strip_n
			end
			fact["wv.lut"] = p ~= ""
		end)
	end

	local function stop()
		if playing ~= "" then call("video.close") end
		playing = ""
		fact["wv.want"] = false
	end
	local function play(path)
		if playing == path then return end
		playing = path
		local ok, err = call("video.open", path, DECODE_W, DECODE_H)
		if not ok then
			log("video wallpaper: the video service could not open it:", tostring(err))
			playing = ""
			return
		end
		call("video.loop", true)
		call("video.mute", true)
		fact["wv.want"] = true
		restrip()
	end

	local function apply(p)
		local ext = (p:match("%.(%w+)$") or ""):lower()
		if p:sub(1, 1) == "/" and VIDEO[ext] then
			play(p)
			-- its still frame becomes the wallpaper for the rest (tools/wall-still.py,
			-- kept in the cache): shown until the first picture comes, and if none does
			run("python3", { STILL, p }, function(out, code)
				local s = (out or ""):gsub("%s+$", "")
				if code == 0 and s ~= "" and playing == p then text["wall.path"] = s end
			end)
		else
			stop()
			if p:sub(1, 1) == "/" and p ~= "" then text["wall.path"] = p end
		end
	end
	local function read()
		run("gsettings", { "get", "org.gnome.desktop.background", "picture-uri" }, function(out, code)
			if code == 0 then apply((unquote(out):gsub("^file://", ""))) end
		end)
	end
	read()
	on("wall.reload", read)

	-- the option, the theme or Dark Style changed: another table (or none)
	on("wall.adapt", function() if playing ~= "" then restrip() end end)
	local tkey = ""
	every(1000, function()
		local f = function(n) return tostring(fact[n]) end
		local k = table.concat({ f("th.on"), f("th.dark"), f("th.bg.r"), f("th.bg.g"), f("th.bg.b") }, "|")
		if k ~= tkey then
			local first = tkey == ""
			tkey = k
			if not first and playing ~= "" then restrip() end
		end
	end)

	-- paused under a maximized or fullscreen window (the scene says when)
	on("wall.pause", function(v)
		if playing == "" then return end
		if (tonumber(v) or 0) == 1 then call("video.pause") else call("video.play") end
	end)
end
