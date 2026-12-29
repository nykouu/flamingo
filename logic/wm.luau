-- What the window manager's rules cannot work out by themselves.
--
-- 1. Decorations, the way KWin decides them (kwin/src/x11window.cpp,
--    Motif::noBorder; xdg-decoration for Wayland):
--    - a Wayland program says whether it draws its own frame through
--      xdg-decoration; pleamar-wm reports that as win.$i.framed;
--    - an X11 program hides the window manager's frame with _MOTIF_WM_HINTS:
--      the decorations field set (flags & MWM_HINTS_DECORATIONS) and none of
--      MWM_DECOR_ALL / BORDER / TITLE in it. pleamar-wm reports every X11
--      window as framed, so Flamingo reads the hint itself (xprop) and marks
--      the window wm.nodeco.$i: no title bar of ours, as KWin's "no border".
--    The hint is read when a window opens or changes its title or program
--    (Steam, for one, sets it after mapping).
-- 3. Icons GNOME gets wrong: a window whose program no .desktop file names
--    (a Steam game under Proton, a Wine program) gets a generic icon from
--    pleamar-wm. Flamingo asks tools/window-icon.py for a better one (Steam's
--    own icon for the game, the window's _NET_WM_ICON, Steam's library cache)
--    and draws the windows and the dash with wm.ic.$i / dk.ic.$k.
--    Before that, a window's program is matched to its .desktop file the way
--    gnome-shell's window tracker does (shell-window-tracker.c: the app id,
--    StartupWMClass, WM_CLASS as a file name with spaces as dashes), and
--    further: a Steam game's steam_app_<id> to the shortcut Steam made
--    (Exec …rungameid/<id>), and a program named as its .desktop Name
--    without spaces (MinaTheHollower: "Mina the Hollower") or as its Exec.
--    That file's Name is the dash's label (dk.nm.$k) and the switcher's
--    (wm.nm.$i), and its Icon the picture. Every icon name is found as a
--    file (tools/icon-path.py), so one only in a size pleamar-wm does not
--    look in (blenderlauncher: 128x128 alone) is still drawn.
-- 2. Flamingo's own programs (Flamingo Settings): they draw libadwaita header
--    bars; the shell knows them by app id (wm.own.$i: no title bar of ours,
--    and Adwaita's corners). They carry and maximize themselves by their
--    header bars (`handle: self`, xdg-shell), as libadwaita programs do.

local OWN = { ["org.flamingo.Settings"] = true }

local MWM_HINTS_DECORATIONS = 2
local MWM_DECOR_ALL, MWM_DECOR_BORDER, MWM_DECOR_TITLE = 1, 2, 8

local function band(a, b)
	local r, bit = 0, 1
	while a > 0 and b > 0 do
		if a % 2 == 1 and b % 2 == 1 then r = r + bit end
		a, b, bit = math.floor(a / 2), math.floor(b / 2), bit * 2
	end
	return r
end

return function(bus)
	local apps, titles = {}, {}
	-- facts are only set when they change: each change makes the scene work
	-- the window's geometry out again
	local last = {}
	local function set(name, v)
		if last[name] ~= v then
			last[name] = v
			fact[name] = v
		end
	end
	local pending = false
	-- a browser's picture-in-picture window, kept above the others: its title
	-- is all that says what it is ("Picture-in-Picture", Firefox and what is
	-- made from it; "Picture in picture", Chromium and its kin), as in
	-- kwin/scripts/flamingo-wm
	local function pip(i)
		set("wm.pip." .. i, (titles[i] or ""):lower():match("^%s*picture[- ]in[- ]picture%s*$") ~= nil)
	end
	-- Settings › … › Windows › Square Corners: the programs whose windows are
	-- not rounded, by the names they go by (text ui.sqk, commas between);
	-- a window's app id is one of them
	local square = {}
	local function sq(i)
		set("wm.sq." .. i, square[(apps[i] or ""):lower()] == true)
	end
	local function sq_all()
		square = {}
		for k in (text["ui.sqk"] or ""):gmatch("[^,]+") do
			k = k:match("^%s*(.-)%s*$"):lower()
			if k ~= "" and k ~= "-" then square[k] = true end
		end
		for i = 0, 15 do sq(i) end
	end
	on("text:ui.sqk", sq_all)
	if bus then bus.heard({ "text:ui.sqk" }, sq_all) end

	-- ---- icons
	local GENERIC = { [""] = true, ["application-x-executable"] = true, ["application-default-icon"] = true }
	local raw_icon, xid_of, x_min = {}, {}, {}
	local is_open = {}      -- the slots with a window in them (pleamar-wm's win.N.open)
	local better = {}            -- program (lower case) -> a path, or false once looked for and none found
	local looking = {}
	local dock_name, dock_icon = {}, {}
	local home = sys.ask("env", "HOME") or ""
	local HELPER = home .. "/.config/pleamar/wm/tools/window-icon.py"
	local ICONS = home .. "/.config/pleamar/wm/tools/icon-path.py"
	local file_of, asked = {}, {}   -- icon name -> its file ("" none)
	local show_icons
	local function want_files(names)
		local list = {}
		for _, n in ipairs(names) do
			if n ~= "" and n:sub(1, 1) ~= "/" and file_of[n] == nil and not asked[n] then asked[n] = true; list[#list + 1] = n end
		end
		if #list == 0 then return end
		local args = { ICONS, "64" }
		for _, n in ipairs(list) do args[#args + 1] = n end
		run("python3", args, function(out)
			local j = 0
			for line in ((out or "") .. "\n"):gmatch("([^\n]*)\n") do
				j = j + 1
				if list[j] then file_of[list[j]] = line end
			end
			show_icons()
		end)
	end
	-- an icon as a file: a path as it is (one inside an icon theme: by its
	-- name again, so a new theme or Tint Icons is followed); a name once
	-- found ("" if nowhere)
	local function file(icon)
		icon = icon or ""
		if icon:sub(1, 1) == "/" then
			local n = (icon:find("/share/icons/", 1, true) or icon:find("/.icons/", 1, true)) and icon:match("/icons/[^/]+/.-([^/]+)%.%w+$")
			if not n then return icon end
			icon = n
		end
		if icon == "" then return icon end
		local f = file_of[icon]
		if f == nil then want_files({ icon }) return icon end
		return f
	end
	local function needs(app, icon)
		app = (app or ""):lower()
		return GENERIC[icon or ""] or file(icon) == "" or app:match("^steam_app_%d+$") ~= nil
	end

	-- ---- the .desktop file of a window's program
	local desk = {}                 -- the apps service's list
	local cls_of = {}               -- slot -> { cls, inst } of its X11 window
	local function squash(v) return ((v or ""):lower():gsub("[^%w]", "")) end
	local function exec_base(e)
		e = (e or ""):gsub("^env%s+", ""):gsub("^%S+=%S+%s+", "")
		local first = e:match('^"([^"]+)"') or e:match("^(%S+)") or ""
		return (first:match("([^/]+)$") or ""):lower()
	end
	local function match_app(i)
		local a = (apps[i] or ""):lower()
		if a == "" then return nil end
		local c = cls_of[i] or {}
		local names = { a, c.cls, c.inst }
		local function try(f)
			for _, d in ipairs(desk) do if f(d) then return d end end
		end
		for _, n in ipairs(names) do
			if n and n ~= "" then
				local d = try(function(d) return (d.id or ""):lower() == n end)
					or try(function(d) return (d.wmclass or ""):lower() == n end)
					or try(function(d) return (d.id or ""):lower() == (n:gsub(" ", "-")) end)
				if d then return d end
			end
		end
		local game = a:match("^steam_app_(%d+)$")
		if game then
			local d = try(function(d) return (d.exec or ""):find("rungameid/" .. game .. "%f[%D]") ~= nil end)
			if d then return d end
		end
		local sq = squash(a)
		if sq == "" then return nil end
		return try(function(d) return squash(d.name) == sq or squash(d.local_name) == sq end)
			or try(function(d) return exec_base(d.exec) == a end)
	end
	local app_of = {}
	local function now_(kind, name)
		local ok, v = pcall(function() return (kind == "text" and text or fact)[name] end)
		return ok and v or nil
	end
	local lastt = {}
	local function settext(name, v)
		if lastt[name] ~= v then
			lastt[name] = v
			text[name] = v
		end
	end
	-- a window's picture: its program's icon as a file; when that is generic
	-- or nowhere, the matched .desktop file's, or what window-icon.py found
	local function icon_for(i, raw)
		local a = (apps[i] or ""):lower()
		if not needs(a, raw) then return file(raw) end
		local d = app_of[i]
		if d and d.icon and d.icon ~= "" and file(d.icon) ~= "" then return file(d.icon) end
		return better[a] or file(raw) or ""
	end
	-- Settings › Appearance changed the icon theme (or tinted it): found again
	on("icons.reload", function()
		file_of, asked = {}, {}
		show_icons()
	end)
	-- what kind of program a window is, for the Immersive Workspace
	-- (parts/wm/immersive.plm, imm.kind): its .desktop file's Categories
	-- say it. 1 a game (Game, or a Steam game), 2 another program, 3 a
	-- terminal (TerminalEmulator, or Terminal=true), 0 unknown (no .desktop
	-- file matched: games started by launchers often have none)
	local function kind_of(i, d)
		local a = (apps[i] or ""):lower()
		if a:match("^steam_app_%d+$") then return 1 end
		if not d then return 0 end
		local c = d.categories
		if type(c) == "table" then c = table.concat(c, ";") end
		c = ";" .. (c or "") .. ";"
		if c:find(";TerminalEmulator;", 1, true) or d.terminal == true then return 3 end
		if c:find(";Game;", 1, true) then return 1 end
		return 2
	end
	show_icons = function()
		local slot_of = {}             -- dock item -> one of its windows
		for i = 0, 15 do
			app_of[i] = match_app(i)
			local d = app_of[i]
			set("imm.kind." .. i, kind_of(i, d))
			settext("wm.ic." .. i, icon_for(i, raw_icon[i]))
			settext("wm.nm." .. i, d and (d.local_name or d.name) or "")
			if is_open[i] then
				local k = tonumber(now_("fact", "win." .. i .. ".dockat"))
				if k and k >= 0 and slot_of[k] == nil then slot_of[k] = i end
			end
		end
		for k = 0, 11 do
			local i = slot_of[k]
			local d = i and app_of[i]
			local n = (dock_name[k] or ""):lower()
			local pic
			if i and needs(apps[i], dock_icon[k]) then pic = icon_for(i, dock_icon[k])
			elseif needs(n, dock_icon[k]) and better[n] then pic = better[n]
			else pic = file(dock_icon[k]) end
			settext("dk.ic." .. k, pic or "")
			settext("dk.nm." .. k, d and (d.local_name or d.name) or dock_name[k] or "")
			settext("dk.id." .. k, d and d.id or "")
		end
		require("logic/bus").changed("dk.items")      -- (logic/badges.luau)
	end
	sys.watch("apps", function(l)
		desk = l or {}
		local names = {}
		for _, d in ipairs(desk) do names[#names + 1] = d.icon or "" end
		want_files(names)
		show_icons()
	end)
	local function look_for_icon(i)
		local a = (apps[i] or ""):lower()
		if a == "" or not needs(a, raw_icon[i]) or better[a] ~= nil or looking[a] then return end
		looking[a] = true
		local dpy = sys.ask("env", "FLAMINGO_DISPLAY") or sys.ask("env", "DISPLAY") or ":0"
		local xid = xid_of[i]
		run("python3", { HELPER, dpy, xid or "-", apps[i] or "" }, function(out, code)
			looking[a] = nil
			local p = (out or ""):gsub("%s+$", "")
			if p ~= "" then
				better[a] = p
			elseif xid then
				better[a] = false   -- looked with the window itself: nothing to find
			end                     -- (without it, look again once the X11 window is known)
			show_icons()
			if better[a] == nil and xid_of[i] then look_for_icon(i) end  -- it came while we looked
		end)
	end

	-- every X11 top-level window: its class, title and whether it wants no frame
	local queued, again = false, false

	-- A window waits, unseen, until its frame is decided (wm.dec.N; the scene
	-- accepts it then, or after 400 ms). What each program wanted last time is
	-- kept (~/.cache/flamingo/nodeco: "class 1|0|mixed"), so a known one is
	-- decided the moment it appears; the scan confirms it.
	local CACHE = home .. "/.cache/flamingo/nodeco"
	local known = {}        -- class (lower case) -> true / false / "mixed"
	local misses = {}       -- slot -> scans that did not find its X11 window yet
	run("python3", { "-c", "import sys\ntry: print(open(sys.argv[1]).read())\nexcept OSError: pass", CACHE }, function(out)
		for cls, v in (out or ""):gmatch("(%S+) (%S+)") do
			known[cls] = (v == "1") or (v == "0" and false) or "mixed"
		end
	end)
	local function save_known()
		local lines = {}
		for cls, v in pairs(known) do
			lines[#lines + 1] = cls .. " " .. ((v == true and "1") or (v == false and "0") or "mixed")
		end
		table.sort(lines)
		run("python3", { "-c", "import os,sys\nos.makedirs(os.path.dirname(sys.argv[1]),exist_ok=True)\nopen(sys.argv[1],'w').write(sys.argv[2])", CACHE, table.concat(lines, "\n") .. "\n" }, function() end)
	end
	local function decide(i, nodeco)
		set("wm.nodeco." .. i, nodeco)
		set("wm.dec." .. i, true)
	end
	-- a window just open: decided at once if its program is known
	local function early(i)
		local a = (apps[i] or ""):lower()
		if a ~= "" and is_open[i] and (known[a] == true or known[a] == false) then decide(i, known[a]) end
	end
	-- read at once (after a reload the windows are already open and no
	-- change comes); what the change handler heard if it cannot be read
	local function slot_open(i)
		local ok, v = pcall(function() return fact["win." .. i .. ".open"] end)
		if ok and v ~= nil then return v == true end
		return is_open[i] == true
	end
	local scan
	local scan_now
	local function done()
		pending = false
		if again then again = false; after(30, function() scan_now() end) end
	end
	scan_now = function()
		if pending then again = true return end
		pending = true
		-- (XWayland starts after the logic: ask each time. FLAMINGO_DISPLAY: the
		-- dev loop's screenless runs, whose XWayland is not the one in DISPLAY)
		local dpy = sys.ask("env", "FLAMINGO_DISPLAY") or sys.ask("env", "DISPLAY") or ":0"
		run("xprop", { "-display", dpy, "-root", "_NET_CLIENT_LIST" }, function(out, code)
			if code ~= 0 then done() return end
			local ids = {}
			for id in (out or ""):gmatch("0x%x+") do ids[#ids + 1] = id end
			if #ids == 0 then
				done()
				for i = 0, 15 do set("wm.nodeco." .. i, false) end
				return
			end
			local xs, left = {}, #ids
			for _, id in ipairs(ids) do
				run("xprop", { "-display", dpy, "-id", id, "WM_CLASS", "_NET_WM_NAME", "_MOTIF_WM_HINTS", "WM_NORMAL_HINTS", "WM_TRANSIENT_FOR", "_NET_WM_WINDOW_TYPE" }, function(o)
					o = o or ""
					-- its minimum size (ICCCM WM_NORMAL_HINTS: what KWin keeps
					-- an X11 window to), in X11's pixels, which are the scene's
					local mnw, mnh = o:match("program specified minimum size: (%d+) by (%d+)")
					-- a window of its own, not one belonging to another (parts/wm/geometry.plm wm.top)
					local wtype = o:match("_NET_WM_WINDOW_TYPE%([^)]*%) = ([^\n]*)") or ""
					local top = o:match("WM_TRANSIENT_FOR%(WINDOW%): window id") == nil
						and (wtype == "" or wtype:match("_NET_WM_WINDOW_TYPE_NORMAL") ~= nil)
					local inst, cls = o:match('WM_CLASS%([^)]*%) = "([^"]*)", "([^"]*)"')
					local name = o:match('_NET_WM_NAME%([^)]*%) = "(.-)"\n') or o:match('_NET_WM_NAME%([^)]*%) = "(.*)"')
					local hints = o:match("_MOTIF_WM_HINTS%([^)]*%) = ([^\n]*)")
					local nodeco = false
					if hints then
						local f = {}
						for n in hints:gmatch("0x%x+") do f[#f + 1] = tonumber(n) end
						local flags, deco = f[1] or 0, f[3] or 0
						nodeco = band(flags, MWM_HINTS_DECORATIONS) ~= 0
							and band(deco, MWM_DECOR_ALL + MWM_DECOR_BORDER + MWM_DECOR_TITLE) == 0
					end
					-- (DaVinci Resolve asks for no title bar and draws none of
					-- its own, so there was no way to move or close it: the
					-- owner's exception, 2026-12-16; kwin/scripts/flamingo-wm
					-- does the same)
					if (cls or ""):lower() == "resolve" or (inst or ""):lower() == "resolve" then nodeco = false end
					xs[#xs + 1] = { id = id, inst = (inst or ""):lower(), cls = (cls or ""):lower(), name = name or "", nodeco = nodeco,
						mnw = tonumber(mnw), mnh = tonumber(mnh), top = top }
					left = left - 1
					if left == 0 then
						-- each open slot: the X11 window of its program and title. A
						-- closed slot keeps its program and title, so only open ones
						-- take part (a closed Steam window took the open one's hint).
						-- Windows
						-- that look the same (program and title) are paired in order:
						-- slots by number, X11 windows as _NET_CLIENT_LIST has them
						-- (mapping order). pleamar-wm does not say which X11 window a
						-- slot holds, so this is the closest there is.
						local byid = {}
						for _, x in ipairs(xs) do byid[x.id] = x end
						local used = {}
						local seen = {}        -- class -> what this scan saw its windows want
						local retry = false
						for i = 0, 15 do
							local a = (apps[i] or ""):lower()
							local pick_x = nil
							if a ~= "" and slot_open(i) then
								for _, id in ipairs(ids) do
									local x = byid[id]
									if x and not used[id] and (x.cls == a or x.inst == a) and x.name == (titles[i] or "") then
										pick_x = x
										break
									end
								end
								if not pick_x then
									for _, id in ipairs(ids) do
										local x = byid[id]
										if x and not used[id] and (x.cls == a or x.inst == a) then
											pick_x = x
											break
										end
									end
								end
							end
							if pick_x then used[pick_x.id] = true end
							xid_of[i] = pick_x and pick_x.id or nil
							x_min[i] = pick_x and pick_x.mnw and { w = pick_x.mnw, h = pick_x.mnh or 0 } or nil
							do
								local t = pick_x and pick_x.top or false
								if fact["wm.top." .. i] ~= t then fact["wm.top." .. i] = t end
							end
							if x_min[i] then
								fact["wm.mnw." .. i] = x_min[i].w
								fact["wm.mnh." .. i] = x_min[i].h
							end
							cls_of[i] = pick_x and { cls = pick_x.cls, inst = pick_x.inst } or nil
							look_for_icon(i)
							if pick_x then
								misses[i] = nil
								decide(i, pick_x.nodeco)
								local c = a      -- the program as pleamar-wm names it (what early() looks up)
								if seen[c] == nil then seen[c] = pick_x.nodeco elseif seen[c] ~= pick_x.nodeco then seen[c] = "mixed" end
							elseif a ~= "" and slot_open(i) and last["wm.dec." .. i] ~= true and (misses[i] or 0) < 3 then
								-- just mapped: its X11 window may not be listed yet; look again
								misses[i] = (misses[i] or 0) + 1
								retry = true
							elseif a ~= "" and slot_open(i) then
								decide(i, false)   -- a Wayland window (or none found): our frame
								if misses[i] then  -- looked for and never found: a Wayland program
									if seen[a] == nil then seen[a] = false elseif seen[a] ~= false then seen[a] = "mixed" end
								end
							else
								set("wm.nodeco." .. i, false)
							end
						end
						local changed = false
						for c, v in pairs(seen) do
							if known[c] ~= v then known[c] = v; changed = true end
						end
						if changed then save_known() end
						if retry then after(80, function() scan_now() end) end
						show_icons()
						done()
					end
				end)
			end
		end)
	end

	-- titles change often (terminals): look at most every half second
	scan = function()
		if queued then return end
		queued = true
		after(500, function() queued = false; scan_now() end)
	end

	for k = 0, 11 do
		on("text:win.dock.0." .. k .. ".name", function(v) dock_name[k] = v or ""; show_icons() end)
		on("text:win.dock.0." .. k .. ".icon", function(v) dock_icon[k] = v or ""; show_icons() end)
	end

	local min_gen = {}
	local function num(name)
		local ok, v = pcall(function() return fact[name] end)
		return ok and tonumber(v) or 0
	end
	-- A Wayland window's win.N.width / height are its buffer's pixels: on a
	-- monitor at 125 % a maximized window says 2560 where the scene asked
	-- 2048. Learned as they were, every window on a scaled monitor "could not
	-- be made smaller" than the size it had (zen, Discord: 2026-12-23).
	local function kscale(i)
		if xid_of[i] then return 1 end          -- (XWayland draws at 1)
		local s = num("win." .. i .. ".screen")
		local t = bus and bus.mon_scale
		local k = t and tonumber(t[s + 1]) or 1
		return (k and k > 0) and k or 1
	end
	local function min_check(i)
		if x_min[i] then return end             -- (an X11 window says its own)
		min_gen[i] = (min_gen[i] or 0) + 1
		local g = min_gen[i]
		local w0, h0 = num("win." .. i .. ".width"), num("win." .. i .. ".height")
		local aw0, ah0 = num("wm.akw." .. i), num("wm.akh." .. i)
		after(700, function()
			if min_gen[i] ~= g or not is_open[i] or x_min[i] then return end
			local w, h = num("win." .. i .. ".width"), num("win." .. i .. ".height")
			local aw, ah = num("wm.akw." .. i), num("wm.akh." .. i)
			-- (still settling, or asked again meanwhile: nothing to learn)
			if w ~= w0 or h ~= h0 or aw ~= aw0 or ah ~= ah0 then return end
			local k = kscale(i)
			w, h = w / k, h / k
			local mw, mh = num("wm.mnw." .. i), num("wm.mnh." .. i)
			local nw, nh = mw, mh
			-- kept larger than asked: its minimum; and as small as it is
			-- now, its minimum cannot be more (one learned too big comes down)
			if aw > 0 and w > aw + 2 then nw = math.floor(w + 0.5) elseif mw > 0 and w < mw - 2 then nw = math.floor(w + 0.5) end
			if ah > 0 and h > ah + 2 then nh = math.floor(h + 0.5) elseif mh > 0 and h < mh - 2 then nh = math.floor(h + 0.5) end
			if nw ~= mw then fact["wm.mnw." .. i] = nw end
			if nh ~= mh then fact["wm.mnh." .. i] = nh end
		end)
	end

	-- (what was learned before this logic started, in buffer pixels by the
	-- old reckoning: learned again)
	for i = 0, 15 do
		pcall(function() fact["wm.mnw." .. i] = 0; fact["wm.mnh." .. i] = 0 end)
	end

	for i = 0, 15 do
		on("fact:win." .. i .. ".open", function(v)
			is_open[i] = v == true
			x_min[i] = nil
			-- the scene clears wm.dec when a window goes: so does our copy of it
			last["wm.dec." .. i] = nil
			misses[i] = nil
			if v then
				early(i)
				after(30, function() scan_now() end)
			else
				scan()
			end
		end)
		on("text:win." .. i .. ".app", function(v)
			apps[i] = v or ""
			xid_of[i] = nil
			x_min[i] = nil
			set("wm.own." .. i, OWN[v or ""] == true)
			sq(i)
			show_icons()
			if last["wm.dec." .. i] ~= true then early(i); after(30, function() scan_now() end) else scan() end
		end)
		on("text:win." .. i .. ".icon", function(v)
			raw_icon[i] = v or ""
			show_icons()
			look_for_icon(i)
		end)
		on("fact:win." .. i .. ".dockat", function() show_icons() end)
		-- A program's minimum size: pleamar-wm does not pass it on, so it is
		-- learned. Asked to be smaller than its minimum, a program keeps its
		-- minimum: when, half a second after a change, it is still larger than
		-- what the scene asks (wm.akw / wm.akh) and has not moved, that is its
		-- minimum (wm.mnw / wm.mnh, which the scene's resizing stops at).
		on("fact:win." .. i .. ".width", function() min_check(i) end)
		on("fact:win." .. i .. ".height", function() min_check(i) end)
		on("fact:wm.akw." .. i, function() min_check(i) end)
		on("fact:wm.akh." .. i, function() min_check(i) end)
		on("text:win." .. i .. ".title", function(v)
			titles[i] = v or ""
			pip(i)
			scan()
		end)
	end

	-- What is already there when the logic (re)starts: the handlers above only
	-- hear changes, so after a reload the open windows would go unmatched (and
	-- lose their no-frame and icon) until one of them changed.
	local function now(kind, name)
		local ok, v = pcall(function() return (kind == "text" and text or fact)[name] end)
		if ok then return v end
		return nil
	end
	for i = 0, 15 do
		is_open[i] = now("fact", "win." .. i .. ".open") == true
		local a = now("text", "win." .. i .. ".app")
		if a and a ~= "" then
			apps[i] = a
			set("wm.own." .. i, OWN[a] == true)
		end
		titles[i] = now("text", "win." .. i .. ".title") or titles[i] or ""
		pip(i)
		sq(i)
		raw_icon[i] = now("text", "win." .. i .. ".icon") or raw_icon[i] or ""
	end
	for k = 0, 11 do
		dock_name[k] = now("text", "win.dock.0." .. k .. ".name") or dock_name[k] or ""
		dock_icon[k] = now("text", "win.dock.0." .. k .. ".icon") or dock_icon[k] or ""
	end
	show_icons()
	scan()
end
