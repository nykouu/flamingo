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
	local function play(path)
		if player and playing == path then return end
		stop()
		playing = path
		local ok, id = pcall(spawn, "mpv", {
			"--gpu-context=x11egl", "--x11-name=" .. APP, "--title=" .. APP,
			"--loop-file=inf", "--no-audio", "--mute=yes",
			"--panscan=1.0", "--keepaspect=yes",           -- fill the screen, cropped
			"--no-border", "--no-osc", "--no-osd-bar", "--osd-level=0", "--no-input-default-bindings",
			"--input-vo-keyboard=no", "--cursor-autohide=always", "--force-window=immediate",
			-- light on the machine: decoded on the graphics card when it can,
			-- frames dropped rather than queued, a small read-ahead
			"--hwdec=auto-safe", "--vo=gpu", "--profile=fast", "--framedrop=vo",
			"--vd-lavc-threads=2", "--demuxer-max-bytes=16MiB", "--demuxer-readahead-secs=2",
			"--input-ipc-server=" .. SOCK,
			"--really-quiet", "--no-terminal",
			"--", path,
		}, function() end, function(_, code)
			-- (ended by itself: a file it can't play; not restarted)
			if playing == path then
				log("video wallpaper: mpv ended (" .. tostring(code) .. ") for", path)
				player = nil
			end
		end, { env = { DISPLAY = sys.ask("env", "FLAMINGO_DISPLAY") or sys.ask("env", "DISPLAY") or ":0" } })
		if ok then player = id else log("video wallpaper: mpv could not start:", id) end
		-- (its X display: the one Flamingo's XWayland is on; logic/wm.luau's too)
	end
	local function apply(p)
		local ext = (p:match("%.(%w+)$") or ""):lower()
		if p:sub(1, 1) == "/" and VIDEO[ext] then
			play(p)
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
