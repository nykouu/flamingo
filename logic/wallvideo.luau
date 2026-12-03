-- Video wallpapers: GNOME's background (org.gnome.desktop.background
-- picture-uri) may name a video (Settings › Appearance › Background takes
-- MP4, WebM, MKV, MOV). pleamar draws pictures, not videos, so the video plays
-- in mpv — looping, silent, filling the screen (cropped, never stretched) —
-- and its window (titled flamingo-wallpaper) is found here as it opens: the
-- scene puts it aside and draws it where the picture would be (wm.wp).
-- mpv runs through XWayland (an X11 OpenGL context): on Wayland, pleamar-wm
-- drops it at its first frame (a zero-size wp_viewport, sent before the
-- window has a size).
-- A picture again stops mpv and goes back to wall.path.
local VIDEO = { mp4 = true, webm = true, mkv = true, mov = true, m4v = true, avi = true, ogv = true }
local APP = "flamingo-wallpaper"

local function unquote(s)
	s = (s or ""):gsub("%s+$", "")
	return (s:gsub("^'(.*)'$", "%1"))
end

return function()
	local RUN = sys.ask("env", "XDG_RUNTIME_DIR") or "/tmp"
	local SOCK = RUN .. "/flamingo-wallpaper.sock"
	local player = nil      -- the running mpv
	local playing = ""      -- what it plays
	local function stop()
		if player then pcall(kill, player) end
		player, playing = nil, ""
	end
	-- Adapt to Theme Colors (tools/wall-adapt.py lut): a colour lookup table of
	-- the theme, which mpv applies to every frame on the graphics card
	-- (gpu-next's --lut); the video itself is not touched, and its decoding
	-- stays on the card. Off, or no theme: none, and mpv plays as before.
	local ADAPT = (sys.ask("env", "HOME") or "") .. "/.config/pleamar/wm/tools/wall-adapt.py"
	local STILL = (sys.ask("env", "HOME") or "") .. "/.config/pleamar/wm/tools/wall-still.py"
	local lut = ""          -- the table the running mpv uses ("" none)
	local retries = 0       -- mpv started again after ending at once
	local function start(path, table_)
		local args = {
			"--gpu-context=x11egl", "--x11-name=" .. APP, "--title=" .. APP,
			"--loop-file=inf", "--no-audio", "--mute=yes",
			"--panscan=1.0", "--keepaspect=yes",           -- fill the screen, cropped
			"--no-border", "--no-osc", "--no-osd-bar", "--osd-level=0", "--no-input-default-bindings",
			"--input-vo-keyboard=no", "--cursor-autohide=no", "--force-window=immediate",
			-- light on the machine: decoded on the graphics card when it can,
			-- frames dropped rather than queued, a small read-ahead
			"--hwdec=auto-safe", "--profile=fast", "--framedrop=vo",
			"--vd-lavc-threads=2", "--demuxer-max-bytes=16MiB", "--demuxer-readahead-secs=2",
			"--input-ipc-server=" .. SOCK,
			"--really-quiet", "--no-terminal",
		}
		if table_ ~= "" then
			args[#args + 1] = "--vo=gpu-next"
			args[#args + 1] = "--lut=" .. table_
		else
			args[#args + 1] = "--vo=gpu"
		end
		args[#args + 1] = "--"
		args[#args + 1] = path
		local began = os.time()
		local ok, id = pcall(spawn, "mpv", args, function() end, function(_, code)
			-- (ended by itself: a file it can't play; started again twice if
			-- it ended within 10 s, then left)
			if playing == path then
				log("video wallpaper: mpv ended (" .. tostring(code) .. ") for", path)
				player = nil
				if os.time() - began < 10 and retries < 2 then
					retries = retries + 1
					after(2000, function() if playing == path and not player then start(path, table_) end end)
				end
			end
		end, { env = { DISPLAY = sys.ask("env", "FLAMINGO_DISPLAY") or sys.ask("env", "DISPLAY") or ":0" } })
		if ok then player = id else log("video wallpaper: mpv could not start:", id) end
		-- say in the log whether it decodes on the graphics card (VA-API,
		-- NVDEC…) or on the processor: --hwdec falls back without a word
		if ok then
			after(4000, function()
				if playing ~= path then return end
				run("python3", { "-c", "import json,socket,sys\ns=socket.socket(socket.AF_UNIX)\ns.settimeout(2)\ns.connect(sys.argv[1])\n"
					.. "s.sendall(b'{\"command\":[\"get_property\",\"hwdec-current\"]}\\n')\nf=s.makefile()\n"
					.. "for _ in range(50):\n    m=json.loads(f.readline())\n    if 'error' in m: print(m.get('data') or 'no'); break",
					SOCK }, function(out, code)
					local hw = (out or ""):gsub("%s+$", "")
					if code ~= 0 then return end
					if hw == "no" or hw == "" then
						log("video wallpaper: decoded on the processor (no hardware decoder for it: a VA-API driver for the graphics card, or another codec)")
					else
						log("video wallpaper: decoded on the graphics card (" .. hw .. ")")
					end
				end)
			end)
		end
		-- (its X display: the one Flamingo's XWayland is on; logic/wm.luau's too)
	end
	-- XWayland starts after the logic (2 to 3 s into a login): mpv, an X11
	-- program here, waits until its display answers, or it ends at once with
	-- nothing to draw on (the video never played after logging in)
	local function when_x(path, f, tries)
		local dpy = sys.ask("env", "FLAMINGO_DISPLAY") or sys.ask("env", "DISPLAY") or ":0"
		run("xprop", { "-display", dpy, "-root", "_NET_SUPPORTED" }, function(_, code)
			if playing ~= path then return end
			if code == 0 or tries >= 60 then f() else after(500, function() when_x(path, f, tries + 1) end) end
		end)
	end
	-- the table first (none: "" at once when the option is off), then mpv
	local function play(path)
		if player and playing == path then return end
		stop()
		playing = path
		retries = 0
		run("python3", { ADAPT, "lut" }, function(out)
			if playing ~= path or player then return end
			lut = (out or ""):gsub("%s+$", "")
			when_x(path, function() if playing == path and not player then start(path, lut) end end, 0)
		end)
	end
	-- the option, the theme or Dark Style changed: another table (or none)
	-- means mpv again, with it
	local function relut()
		if not player then return end
		run("python3", { ADAPT, "lut" }, function(out)
			local t = (out or ""):gsub("%s+$", "")
			if not player or t == lut then return end
			local p = playing
			stop()
			playing, lut = p, t
			start(p, t)
		end)
	end
	on("wall.adapt", relut)
	local tkey = ""
	every(1000, function()
		local f = function(n) return tostring(fact[n]) end
		local k = table.concat({ f("th.on"), f("th.dark"), f("th.bg.r"), f("th.bg.g"), f("th.bg.b") }, "|")
		if k ~= tkey then
			local first = tkey == ""
			tkey = k
			if not first then relut() end
		end
	end)
	local function apply(p)
		local ext = (p:match("%.(%w+)$") or ""):lower()
		if p:sub(1, 1) == "/" and VIDEO[ext] then
			play(p)
			-- its still frame becomes the picture under it (tools/wall-still.py,
			-- kept in the cache): shown until mpv's window is there, and if it
			-- never comes
			run("python3", { STILL, p }, function(out, code)
				local s = (out or ""):gsub("%s+$", "")
				if code == 0 and s ~= "" and playing == p then text["wall.path"] = s end
			end)
		else
			stop()
			fact["wm.wp"] = -1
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

	-- paused under a maximized or fullscreen window (the scene says when):
	-- mpv's JSON IPC socket
	on("wall.pause", function(v)
		if not player then return end
		local cmd = string.format('{"command":["set_property","pause",%s]}', (tonumber(v) or 0) == 1 and "true" or "false")
		run("python3", { "-c", "import socket,sys\ns=socket.socket(socket.AF_UNIX)\ns.settimeout(1)\ns.connect(sys.argv[1])\ns.sendall(sys.argv[2].encode()+b'\\n')", SOCK, cmd }, function(out, code)
			if code ~= 0 then log("video wallpaper: pause:", out) end
		end)
	end)

	-- its window, as it opens and goes
	local function check(i, app)
		if app == APP or app == "mpv:" .. APP then
			fact["wm.wp"] = i
		elseif fact["wm.wp"] == i then
			fact["wm.wp"] = -1
		end
	end
	for i = 0, 15 do
		on("text:win." .. i .. ".app", function(v)
			if (v or "") == APP then check(i, APP) end
		end)
		on("text:win." .. i .. ".title", function(v)
			if (v or "") == APP then check(i, APP)
			elseif fact["wm.wp"] == i and (v or "") ~= "" and (v or "") ~= APP then fact["wm.wp"] = -1 end
		end)
		on("fact:win." .. i .. ".open", function(v)
			if v ~= true and fact["wm.wp"] == i then fact["wm.wp"] = -1 end
		end)
	end
end
