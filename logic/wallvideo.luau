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
	local sock = SOCK       -- its IPC socket (two, taking turns: see relut)
	local incoming = nil    -- a new mpv taking over: { id, sock, slot }
	local function stop()
		if player then pcall(kill, player) end
		if incoming and incoming.id then pcall(kill, incoming.id) end
		player, playing, incoming = nil, "", nil
		fact["wm.wp2"] = -1
	end
	-- Adapt to Theme Colors (tools/wall-adapt.py lut): a colour lookup table of
	-- the theme, which mpv applies to every frame on the graphics card
	-- (gpu-next's --lut); the video itself is not touched, and its decoding
	-- stays on the card. Off, or no theme: none, and mpv plays as before.
	local ADAPT = (sys.ask("env", "HOME") or "") .. "/.config/pleamar/wm/tools/wall-adapt.py"
	local STILL = (sys.ask("env", "HOME") or "") .. "/.config/pleamar/wm/tools/wall-still.py"
	local lut = ""          -- the table the running mpv uses ("" none)
	local retries = 0       -- mpv started again after ending at once
	local function start(path, table_, s, handover)
		s = s or SOCK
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
			"--input-ipc-server=" .. s,
			"--really-quiet", "--no-terminal",
		}
		-- (gpu-next always, table or not: it reads --lut again every frame,
		-- so a new one is handed to the same player: see relut)
		args[#args + 1] = "--vo=gpu-next"
		if table_ ~= "" then args[#args + 1] = "--lut=" .. table_ end
		args[#args + 1] = "--"
		args[#args + 1] = path
		local began = os.time()
		local myid = nil
		local ok, id = pcall(spawn, "mpv", args, function() end, function(_, code)
			-- (ended by itself: a file it can't play; started again twice if
			-- it ended within 10 s, then left. One this ended, taken over by
			-- a new one, says nothing)
			if playing == path and player == myid then
				log("video wallpaper: mpv ended (" .. tostring(code) .. ") for", path)
				player = nil
				if os.time() - began < 10 and retries < 2 then
					retries = retries + 1
					after(2000, function() if playing == path and not player then start(path, table_) end end)
				end
			end
		end, { env = { DISPLAY = sys.ask("env", "FLAMINGO_DISPLAY") or sys.ask("env", "DISPLAY") or ":0" } })
		if ok then myid = id else log("video wallpaper: mpv could not start:", id) end
		if ok and not handover then player = id end
		if ok and not handover then sock = s end
		-- say in the log whether it decodes on the graphics card (VA-API,
		-- NVDEC…) or on the processor: --hwdec falls back without a word
		if ok and not handover then
			after(4000, function()
				if playing ~= path then return end
				run("python3", { "-c", "import json,socket,sys\ns=socket.socket(socket.AF_UNIX)\ns.settimeout(2)\ns.connect(sys.argv[1])\n"
					.. "s.sendall(b'{\"command\":[\"get_property\",\"hwdec-current\"]}\\n')\nf=s.makefile()\n"
					.. "for _ in range(50):\n    m=json.loads(f.readline())\n    if 'error' in m: print(m.get('data') or 'no'); break",
					s }, function(out, code)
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
		return ok and id or nil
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
	--
	-- No black between the two: the new mpv starts beside the old one, its
	-- window put aside like any wallpaper window but not shown yet; once it
	-- is playing (its playback-time, asked on its own socket) the scene
	-- shows it instead (wm.wp) and the old one is ended. (Ended first, the
	-- screen showed black, or the bare desktop, until the new one's first
	-- frame: up to a second.)
	local GET_TIME = "import json,socket,sys\ns=socket.socket(socket.AF_UNIX)\ns.settimeout(1)\ns.connect(sys.argv[1])\n"
		.. "s.sendall(b'{\"command\":[\"get_property\",\"playback-time\"]}\\n')\nf=s.makefile()\n"
		.. "for _ in range(50):\n    m=json.loads(f.readline())\n    if 'error' in m: print(m.get('data') or 0); break"
	local function swap()
		local inc = incoming
		if not inc then return end
		incoming = nil
		local old = player
		player, sock = inc.id, inc.sock
		if inc.slot >= 0 then fact["wm.wp"] = inc.slot end
		fact["wm.wp2"] = -1
		after(300, function() if old then pcall(kill, old) end end)
	end
	-- The same player, given the new table: gpu-next reads its `lut` option
	-- again each frame (video/out/gpu_next/video.c update_options →
	-- update_lut; "" takes it off), so it is set on its IPC socket and the
	-- video carries on with the new colours, no new window, no black. Only
	-- if that fails (an older mpv, a player started with --vo=gpu) does a
	-- second player take over as below.
	local SET_LUT = "import json,socket,sys\ns=socket.socket(socket.AF_UNIX)\ns.settimeout(1)\ns.connect(sys.argv[1])\n"
		.. "s.sendall((json.dumps({'command':['set_property','lut',sys.argv[2]]})+'\\n').encode())\nf=s.makefile()\n"
		.. "for _ in range(50):\n    m=json.loads(f.readline())\n    if 'error' in m: sys.exit(0 if m['error']=='success' else 1)\nsys.exit(1)"
	local handover
	local function relut()
		if not player then return end
		run("python3", { ADAPT, "lut" }, function(out)
			local t = (out or ""):gsub("%s+$", "")
			if not player or t == lut or incoming then return end
			run("python3", { "-c", SET_LUT, sock, t }, function(o2, code)
				if code == 0 then lut = t return end
				log("video wallpaper: the new colours need a new player:", o2)
				handover(t)
			end)
		end)
	end
	handover = function(t)
		do
			if not player or incoming then return end
			local p = playing
			lut = t
			local s2 = (sock == SOCK) and (SOCK .. ".b") or SOCK
			local id = start(p, t, s2, true)
			if not id then return end
			incoming = { id = id, sock = s2, slot = -1 }
			local inc, tries = incoming, 0
			local function poll()
				if incoming ~= inc then return end
				tries = tries + 1
				if tries > 80 then swap() return end        -- (8 s: shown as it is)
				run("python3", { "-c", GET_TIME, s2 }, function(o, code)
					if incoming ~= inc then return end
					local pt = tonumber((o or ""):match("[%d%.]+")) or 0
					if code == 0 and pt > 0 and inc.slot >= 0 then
						after(150, function() if incoming == inc then swap() end end)
					else
						after(100, poll)
					end
				end)
			end
			after(200, poll)
		end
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
		run("python3", { "-c", "import socket,sys\ns=socket.socket(socket.AF_UNIX)\ns.settimeout(1)\ns.connect(sys.argv[1])\ns.sendall(sys.argv[2].encode()+b'\\n')", sock, cmd }, function(out, code)
			if code ~= 0 then log("video wallpaper: pause:", out) end
		end)
	end)

	-- its window, as it opens and goes
	local function check(i, app)
		if app == APP or app == "mpv:" .. APP then
			-- (a new one taking over: kept aside until it plays, see relut)
			if incoming and fact["wm.wp"] ~= i and fact["wm.wp"] ~= -1 then
				incoming.slot = i
				fact["wm.wp2"] = i
				return
			end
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
