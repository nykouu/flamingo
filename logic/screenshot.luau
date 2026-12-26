-- Flamingo's screenshot tool (parts/screenshot/screenshot.plm; the pictures
-- themselves: tools/screenshot.py, with grim, wl-copy and Pillow).
--
-- Opened (shot.open: Print, Quick Settings' Screenshot): the screen is taken
-- first and shown frozen, so what is chosen is what was there. The scene
-- reports the choice (shot.rx … shot.rh, the kind in shot.take); the picture is cut,
-- put on the clipboard (and saved, with Save to File) at once, and the editor
-- opens on it. Annotations come as points (shot.p0 / shot.pt / shot.p1, each x and y
-- 0 … 1 of the picture, packed as x·10⁵ + y in ten-thousandths); Done draws
-- them on the picture and copies (and saves) it again.
--
-- Flamingo Lite (opt.lite): on Flamingo Plasma KWin takes the screen, and
-- says where its windows are (filled into parts/lite/shotwins.plm's names);
-- where neither KWin nor grim can take it, the desktop's own tools are
-- asked instead (tools/lite-capture.py: Spectacle, the portal's colour).
return function(bus, opt)
	local LITE = type(opt) == "table" and opt.lite == true
	local home = sys.ask("env", "HOME") or ""
	local TOOL = home .. "/.config/pleamar/wm/tools/screenshot.py"
	local CONF = home .. "/.config/pleamar/wm/tools/flamingo-conf.py"
	local busy, gen = false, 0
	local ann, strokes = {}, {}          -- the annotations; where each stroke starts in them
	local last = nil                     -- the pen's last point
	local saved = ""
	local mons = {}                      -- the monitors as they were taken, in the copies' order: { name, x, y, w, h }

	local function show_ann() model["shotann"] = ann end
	local function unpack_pt(v)
		v = tonumber(v) or 0
		local x = math.floor(v / 100000)
		return x / 10000, (v - x * 100000) / 10000
	end

	-- the switches, kept in settings.conf
	run("python3", { CONF, "get-all" }, function(out, code)
		if code ~= 0 then return end
		local c = {}
		for k, v in (out or ""):gmatch("([%w_.]+)=([^\n]*)") do c[k] = v end
		if c["shot_pointer"] then fact["shot.ptr"] = c["shot_pointer"] == "1" end
		if c["shot_save"] then fact["shot.save"] = c["shot_save"] == "1" end
		if c["shot_alpha"] then fact["shot.alpha"] = c["shot_alpha"] == "1" end
		if c["shot_annotate"] then fact["shot.ann"] = c["shot_annotate"] == "1" end
	end)
	on("shot.opt", function(k)
		local name = ({ [0] = "ptr", "save", "alpha", "ann" })[tonumber(k) or -1]
		if not name then return end
		local v = not (fact["shot." .. name] == true)
		fact["shot." .. name] = v
		local key = ({ ptr = "shot_pointer", save = "shot_save", alpha = "shot_alpha", ann = "shot_annotate" })[name]
		run("python3", { CONF, "set", key, v and "1" or "0" }, function() end)
	end)

	local function close()
		fact["shot.capt"] = false
		fact["shot.on"] = false
		fact["shot.ed"] = false
		fact["shot.pk"] = false
		fact["shot.busy"] = false
		ann, strokes, last = {}, {}, nil
		show_ann()
		-- (the frozen pictures let go: one still held when the tool opens
		-- again within a moment showed until the new one was read, the
		-- screen as it was the time before)
		for s = 0, 3 do
			text["shot.img." .. s] = ""
			text["shot.imgc." .. s] = ""
		end
	end
	local covered = {}      -- slot -> the KWin id of a window something is over
	local named = {}        -- slot -> { app id, title } (KWin's)
	-- KWin's windows (tools/screenshot.py grab's "wins" line), into the
	-- slots the scene reads (Lite: parts/lite/shotwins.plm)
	local function kwin_windows(out)
		if not LITE then return end
		local js = (out or ""):match("\nwins ([^\n]*)")
		local ok, wins = pcall(json.decode, js or "[]")
		if not ok or type(wins) ~= "table" then wins = {} end
		-- (the topmost first: sixteen slots at most)
		table.sort(wins, function(a, b) return (tonumber(a.z) or 0) > (tonumber(b.z) or 0) end)
		local focus = -1
		covered, named = {}, {}
		for i = 0, 15 do
			local w = wins[i + 1]
			local p = "win." .. i .. "."
			fact[p .. "open"] = w ~= nil
			if w then
				fact[p .. "fullscreen"] = w.fs == true
				fact[p .. "screen"] = tonumber(w.s) or 0
				fact["wm.stamp." .. i] = tonumber(w.z) or 0
				fact["lsw.x." .. i] = tonumber(w.x) or 0
				fact["lsw.y." .. i] = tonumber(w.y) or 0
				fact["lsw.w." .. i] = math.max(tonumber(w.w) or 1, 1)
				fact["lsw.h." .. i] = math.max(tonumber(w.h) or 1, 1)
				if w.active == true then focus = i end
				-- (with something over it: KWin gives its picture alone)
				if w.over == true and type(w.id) == "string" then covered[i] = w.id end
				-- (its app and title: a GIF or a video of it is of it alone,
				-- KDE's portal following it, logic/screenrec.luau)
				if type(w.app) == "string" and w.app ~= "" then named[i] = { w.app, tostring(w.title or ""), tostring(w.id or "") } end
			end
		end
		fact["lsw.focus"] = focus
	end
	-- the monitors' pictures and places (grab's "mons" line)
	local function monitors(out, mine)
		local ok, v = pcall(json.decode, (out or ""):match("\nmons ([^\n]*)") or "")
		if not ok or type(v) ~= "table" or type(v.mons) ~= "table" then return false end
		mons = v.mons
		-- (the version read again: never one used before, also after the
		-- logic started again, when gen starts over and "?1" came back,
		-- the picture of an earlier session's first screenshot)
		local ver = string.format("%d%03d", os.time(), mine % 1000)
		for s = 0, 3 do
			local m = mons[s + 1]
			fact["shot.m." .. s .. ".x"] = m and tonumber(m.x) or 0
			fact["shot.m." .. s .. ".y"] = m and tonumber(m.y) or 0
			text["shot.img." .. s] = m and (home .. "/.cache/flamingo/screenshot/" .. m.file .. "?" .. ver) or ""
			text["shot.imgc." .. s] = m and (home .. "/.cache/flamingo/screenshot/" .. m.filec .. "?" .. ver) or ""
		end
		-- (the pointer's monitor, where that is known)
		fact["shot.mon"] = tonumber(v.cur) or math.floor(tonumber(fact["lite.rmain"]) or 0)
		return true
	end
	-- (Lite, the screen not to be taken here: the desktop's own tools)
	local CAP = home .. "/.config/pleamar/wm/tools/lite-capture.py"
	local function fallback(pick)
		run("python3", { CAP, pick and "pick" or "shot" }, function(out, code)
			local c = (out or ""):match("#%x%x%x%x%x%x")
			if pick and code == 0 and c then
				text["pick.sub"] = c
				fact["pick.has"] = true
			end
			if code ~= 0 then log("screenshot: the desktop's own tool:", tostring(out)) end
		end)
	end
	local function notify()
		run("python3", { TOOL, "notify", saved }, function() end)
	end

	-- open: the screen first, then the overlay over it
	local function open(from_menu, pick)
		if busy or fact["shot.on"] == true then return end
		busy = true
		gen = gen + 1
		local mine = gen
		-- (from a menu: let it fade out of the picture first; from a key, at once)
		local wait = (tonumber(from_menu) or 0) == 1 and 220 or 0
		after(wait, function()
			run("python3", { TOOL, "grab" }, function(out, code)
				busy = false
				if mine ~= gen then return end
				if code ~= 0 and LITE and (out or ""):find("missing", 1, true) then
					fallback(pick)
					return
				end
				if code ~= 0 then
					log("screenshot: " .. tostring(out))
					text["shot.err"] = (out or ""):find("missing", 1, true) and tr("Screenshots need grim and wl-clipboard") or tr("The screen could not be taken")
					fact["shot.has_err"] = true
					after(4000, function() fact["shot.has_err"] = false end)
					return
				end
				if not monitors(out, mine) then log("screenshot: no monitors in:", tostring(out)) return end
				kwin_windows(out)
				fact["shot.ed"] = false
				fact["shot.pk"] = pick
				fact["shot.on"] = true
			end)
		end)
	end
	on("shot.open", function(from_menu) open(from_menu, false) end)
	-- Quick Settings' Color Picker: the frozen screen in pick mode; a press
	-- there reads that pixel (copied, told; the tile shows it)
	on("shot.pick", function(from_menu) open(from_menu, true) end)
	on("shot.pickat", function()
		if fact["shot.pk"] ~= true or fact["shot.busy"] == true then return end
		fact["shot.busy"] = true
		local f = function(n) return tostring((tonumber(fact[n]) or 0)) end
		run("python3", { TOOL, "pick", f("shot.rx"), f("shot.ry") }, function(out, code)
			local c = (out or ""):match("#%x%x%x%x%x%x")
			if code == 0 and c then
				text["pick.sub"] = c
				fact["pick.has"] = true
			else
				log("color picker: " .. tostring(out))
			end
			close()
		end)
	end)
	on("shot.cancel", function() gen = gen + 1; close() end)

	-- a choice: cut it, copy (and save) it, and open the editor on it
	on("shot.take", function(kind)
		local K = ({ [0] = "region", "window", "screen", "all" })[tonumber(kind) or -1]
		if not K or fact["shot.busy"] == true then return end
		-- GIF and Video: that part of the screen recorded (logic/screenrec.luau),
		-- stopped from the top bar's indicator or Quick Settings
		local mode = tonumber(fact["shot.mode"]) or 0
		if mode > 0 then
			local rr = require("logic/bus").rec_region
			local n = function(v) return tonumber(fact[v]) or 0 end
			-- (a recording is of one monitor: the one with the most of the box,
			-- in its own pixels)
			local k, most = n("shot.mon"), 0
			if K == "region" then
				for i, o in ipairs(mons) do
					local ow = math.min(n("shot.rx") + n("shot.rw"), o.x + o.w) - math.max(n("shot.rx"), o.x)
					local oh = math.min(n("shot.ry") + n("shot.rh"), o.y + o.h) - math.max(n("shot.ry"), o.y)
					if ow > 0 and oh > 0 and ow * oh > most then k, most = i - 1, ow * oh end
				end
			end
			local m = mons[k + 1]
			if not m then close() return end
			local x0, y0 = math.max(n("shot.rx") - m.x, 0), math.max(n("shot.ry") - m.y, 0)
			local x1, y1 = math.min(n("shot.rx") + n("shot.rw") - m.x, m.w), math.min(n("shot.ry") + n("shot.rh") - m.y, m.h)
			if K == "screen" or K == "all" then x0, y0, x1, y1 = 0, 0, m.w, m.h end
			close()
			if not rr then log("screenshot: no screen recording here") return end
			if x1 - x0 < 2 or y1 - y0 < 2 then return end
			-- (Floating Window: a window recorded on nothing, its corners and a shadow)
			local float = (K == "window" and fact["shot.alpha"] == true) and math.max(n("shot.wr"), 1) or 0
			-- (a window: recorded alone, following it where it goes, where the
			-- portal can: KDE's, told which by Flamingo's, tools/share-portal.py)
			local alone = K == "window" and named[tonumber(fact["shot.wi"]) or -1] or nil
			if alone then
				-- (the monitors' names, in the copies' order: the outline goes where the window does)
				local names = {}
				for i, mm in ipairs(mons) do names[i] = mm.name end
				alone = { alone[1], alone[2], alone[3], names }
			end
			if not rr(mode == 1, x0, y0, x1 - x0, y1 - y0, m, k, float, alone) then log("screenshot: already recording") end
			return
		end
		fact["shot.busy"] = true
		local f = function(n) return tostring(math.floor((tonumber(fact[n]) or 0) + 0.5)) end
		local function take(live)
		run("python3", { TOOL, "take", K, f("shot.rx"), f("shot.ry"), f("shot.rw"), f("shot.rh"), f("shot.mon"),
			fact["shot.ptr"] == true and "1" or "0", fact["shot.alpha"] == true and "1" or "0", f("shot.wr"), live and "live" or "",
			K == "window" and covered[tonumber(fact["shot.wi"]) or -1] or "" }, function(out, code)
			fact["shot.busy"] = false
			if code ~= 0 then log("screenshot: " .. tostring(out)); close(); return end
			local w, h = (out or ""):match("(%d+)%s+(%d+)")
			fact["shot.pw"] = tonumber(w) or 1
			fact["shot.ph"] = tonumber(h) or 1
			gen = gen + 1
			text["shot.shot"] = home .. "/.cache/flamingo/screenshot/shot.png?" .. gen
			ann, strokes, last = {}, {}, nil
			show_ann()
			-- Annotate off: copied (and saved), told, and done
			if fact["shot.ann"] == false then
				run("python3", { TOOL, "finish", fact["shot.save"] == true and "1" or "0" }, function(p)
					saved = (p or ""):match("[^\n]*") or ""
					notify()
				end)
				close()
				return
			end
			fact["shot.ed"] = true
			run("python3", { TOOL, "finish", fact["shot.save"] == true and "1" or "0" }, function(p) saved = (p or ""):match("[^\n]*") or "" end)
		end)
		end
		-- A window alone, whatever covers it (GNOME takes the window's own
		-- picture): the shell draws it above the others for a moment
		-- (shot.capt: the frozen screen is shown meanwhile on a surface
		-- pictures leave out, parts/screenshot/screenshot.plm) and its box is
		-- taken live. On Plasma KWin gives the picture of a covered window
		-- alone (tools/screenshot.py kwin_alone); one with nothing over it is
		-- cut from the frozen screen, as it was.
		local wi = tonumber(fact["shot.wi"]) or -1
		if K == "window" and not LITE and wi >= 0 then
			fact["shot.capt"] = true
			after(150, function()
				run("python3", { TOOL, "grabwin", f("shot.rx"), f("shot.ry"), f("shot.rw"), f("shot.rh"),
					fact["shot.ptr"] == true and "1" or "0" }, function(out, code)
					fact["shot.capt"] = false
					if code ~= 0 then log("screenshot: the window alone: " .. tostring(out)) end
					take(code == 0)
				end)
			end)
			return
		end
		take(false)
	end)

	-- annotations
	local function tool() return tonumber(fact["shot.tool"]) or 0 end
	local function col() return tonumber(fact["shot.col"]) or 0 end
	local start = nil
	on("shot.p0", function(v)
		local x, y = unpack_pt(v)
		start = { x, y }
		last = { x, y }
		strokes[#strokes + 1] = #ann + 1
		-- a click with the pen leaves a dot
		if tool() <= 1 then
			ann[#ann + 1] = { k = tool(), x0 = x, y0 = y, x1 = x, y1 = y, c = col() }
			show_ann()
		end
	end)
	on("shot.pt", function(v)
		if not last or tool() > 1 or #ann >= 500 then return end
		local x, y = unpack_pt(v)
		if math.abs(x - last[1]) + math.abs(y - last[2]) < 0.003 then return end
		ann[#ann + 1] = { k = tool(), x0 = last[1], y0 = last[2], x1 = x, y1 = y, c = col() }
		last = { x, y }
		show_ann()
	end)
	on("shot.p1", function(v)
		local x, y = unpack_pt(v)
		if start and tool() >= 2 then
			if math.abs(x - start[1]) + math.abs(y - start[2]) > 0.004 then
				ann[#ann + 1] = { k = tool(), x0 = start[1], y0 = start[2], x1 = x, y1 = y, c = col() }
			else
				strokes[#strokes] = nil
			end
		elseif last and tool() <= 1 then
			ann[#ann + 1] = { k = tool(), x0 = last[1], y0 = last[2], x1 = x, y1 = y, c = col() }
		end
		start, last = nil, nil
		show_ann()
	end)
	-- (said by every copy that hears the key: once)
	local undone = false
	on("shot.undo", function()
		if undone then return end
		undone = true
		after(40, function() undone = false end)
		local s = strokes[#strokes]
		if not s then return end
		strokes[#strokes] = nil
		for i = #ann, s, -1 do ann[i] = nil end
		show_ann()
	end)
	-- done: the annotations drawn on it, copied (and saved) again
	on("shot.done", function()
		if fact["shot.busy"] == true or fact["shot.ed"] ~= true then return end
		if #ann == 0 then notify(); close(); return end
		fact["shot.busy"] = true
		run("python3", { TOOL, "finish", fact["shot.save"] == true and "1" or "0", "-", saved }, function(p)
			-- the first copy, without them, is replaced by this one
			saved = (p or ""):match("[^\n]*") or ""
			notify()
			close()
		end, { input = json.encode(ann) })
	end)
	on("shot.close", function()
		if fact["shot.ed"] ~= true then return end
		notify()
		close()
	end)
end
