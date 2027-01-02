-- Desktop icons (parts/background/desktop.plm): the Desktop folder's files,
-- from tools/desktop-icons.py (it says the listing again whenever the folder
-- changes). Opening, the trash and a new folder go back through it.
return function()
	local home = sys.ask("env", "HOME") or ""
	local TOOL = home .. "/.config/pleamar/wm/tools/desktop-icons.py"
	local items = {}
	-- the icons, and where each was put (Free Movement; -1: its place in the grid)
	-- the grid (Free Movement off): an icon put somewhere keeps its column
	-- and row (cc, cr); the others fill the free cells in order, down each
	-- column from the top left (gc: the cell, column · rows + row)
	local nrows = 0
	-- Auto Arrange: one run down the columns, no gaps, in the order the
	-- icons were put in (it.ord: their place in desktop-order.json; the rest
	-- after them, folders first, by name)
	local function auto_order()
		local idx = {}
		for i = 1, #items do idx[i] = i end
		table.sort(idx, function(a, b)
			local oa, ob = tonumber(items[a].ord) or -1, tonumber(items[b].ord) or -1
			if (oa >= 0) ~= (ob >= 0) then return oa >= 0 end
			if oa >= 0 and oa ~= ob then return oa < ob end
			return a < b
		end)
		return idx
	end
	local function layout()
		local taken, cell = {}, {}
		if fact["dsk.auto"] == true then
			for k, i in ipairs(auto_order()) do cell[i] = k - 1 end
			return cell
		end
		if nrows < 1 then
			for i = 1, #items do cell[i] = i - 1 end
			return cell
		end
		for i, it in ipairs(items) do
			local c, r = tonumber(it.cc) or -1, tonumber(it.cr) or -1
			if c >= 0 and r >= 0 and r < nrows and not taken[c * nrows + r] then
				cell[i] = c * nrows + r
				taken[cell[i]] = true
			end
		end
		local k = 0
		for i = 1, #items do
			if not cell[i] then
				while taken[k] do k = k + 1 end
				cell[i] = k
				taken[k] = true
			end
		end
		return cell
	end
	-- a band's selection, by file (the listing can come again in another
	-- order): the scene says which icons the band took (dsk.pick), and it
	-- ends when the band does (dsk.bs false: a press elsewhere)
	local picked, shown_pk = {}, {}
	local function pickfacts()
		for i = 1, 64 do
			local it = items[i]
			local v = it ~= nil and it.path ~= nil and picked[it.path] == true
			if shown_pk[i] ~= v then
				shown_pk[i] = v
				fact["dsk.pk." .. (i - 1)] = v
			end
		end
	end
	on("dsk.pick", function(i)
		local it = items[(tonumber(i) or -1) + 1]
		if not it or not it.path then return end
		picked[it.path] = true
		pickfacts()
		fact["dsk.pkd"] = true
	end)
	on("fact:dsk.bs", function(v)
		if v == true then return end
		picked = {}
		pickfacts()
		fact["dsk.pkd"] = false
	end)
	-- each icon's file, found as the app grid finds its own (tools/icon-path.py):
	-- a name left to the scene was looked up once and kept, so Tint Icons
	-- (Settings: icons.reload) showed on the desktop only much later
	local icon_file = {}
	local finding = false
	local show
	local function find_icons()
		if finding then return end
		local want, seen = {}, {}
		for _, it in ipairs(items) do
			local n = it.icon or "text-x-generic"
			if icon_file[n] == nil and not seen[n] then seen[n] = true; want[#want + 1] = n end
		end
		if #want == 0 then return end
		finding = true
		local args = { home .. "/.config/pleamar/wm/tools/icon-path.py", "96" }
		for _, n in ipairs(want) do args[#args + 1] = n end
		run("python3", args, function(out, code)
			finding = false
			if code ~= 0 then log("desktop icons: icon-path", out) return end
			local i = 0
			for line in ((out or "") .. "\n"):gmatch("([^\n]*)\n") do
				i = i + 1
				if want[i] then icon_file[want[i]] = line end
			end
			show()
		end)
	end
	on("icons.reload", function()
		icon_file = {}
		find_icons()
	end)
	-- Icons coming and going (desktop-state.plm dsk.sc): a file new since
	-- the last listing grows in (dsk.bn); one gone stays a moment where it
	-- was, after the others, shrinking away (dsk.lv), then the listing is
	-- shown again without it. The first listing, and a rename, do neither.
	local last = nil                -- path → its row, as last shown
	local ghosts = {}               -- the rows going: { row, path }
	local quiet = {}                -- paths a rename changed: no animation
	local lv_shown = {}
	-- Renaming (desktop.plm dsk.rname): the file, kept by path so a listing
	-- that comes meanwhile keeps the entry on it; and a new folder's, to be
	-- renamed as soon as it is listed
	local renaming, want_ren = nil, nil
	local function index_of(p)
		for i, it in ipairs(items) do if it.path == p then return i - 1 end end
		return -1
	end
	local function start_rename(i)
		local it = items[(tonumber(i) or -1) + 1]
		if not it or not it.path then return end
		renaming = it.path
		text["dsk.rname"] = it.name or ""
		fact["dsk.ren"] = i
	end
	show = function()
		local rows, cell = {}, layout()
		local now = {}
		for i, it in ipairs(items) do
			local n = it.icon or "text-x-generic"
			local file = icon_file[n]
			-- (Flamingo Files' picture of it, where it has one: a thumbnail,
			-- a folder’s picture, with a version after its path so a
			-- changed file shows its new one; tools/desktop-icons.py thumb_of)
			local thumb = type(it.thumb) == "string" and it.thumb ~= "" and it.thumb or nil
			rows[i] = { name = it.name or "", icon = thumb or ((file and file ~= "") and file or n), px = tonumber(it.px) or -1, py = tonumber(it.py) or -1, gc = cell[i], dir = it.dir == true }
			if it.path then now[it.path] = rows[i] end
		end
		local born = {}
		if last then
			for p, r in pairs(last) do
				if not now[p] and not quiet[p] then
					local g = { row = r, path = p }
					ghosts[#ghosts + 1] = g
					after(400, function()
						for k, h in ipairs(ghosts) do
							if h == g then table.remove(ghosts, k); break end
						end
						show()
					end)
				end
			end
			for i, it in ipairs(items) do
				if it.path and not last[it.path] and not quiet[it.path] then born[#born + 1] = i - 1 end
			end
		end
		quiet = {}
		last = now
		-- (a ghost whose file came back is no ghost)
		for k = #ghosts, 1, -1 do
			if now[ghosts[k].path] then table.remove(ghosts, k) end
		end
		for k, g in ipairs(ghosts) do
			if #rows >= 64 then break end
			rows[#rows + 1] = g.row
		end
		model["desk"] = rows
		for k = 0, 63 do
			local v = k >= #items and k < #rows
			if lv_shown[k] ~= v then
				lv_shown[k] = v
				fact["dsk.lv." .. k] = v
			end
		end
		for _, k in ipairs(born) do
			fact["dsk.bn." .. k] = true
			after(120, function() fact["dsk.bn." .. k] = false end)
		end
		pickfacts()
		find_icons()
		-- the entry stays on the file being renamed, wherever it is now
		if renaming then
			local k = index_of(renaming)
			if k < 0 then renaming = nil end
			if fact["dsk.ren"] ~= k then fact["dsk.ren"] = k end
		elseif want_ren and index_of(want_ren) >= 0 then
			local k = index_of(want_ren)
			want_ren = nil
			fact["dsk.sel"] = k
			start_rename(k)
		end
	end
	on("dsk.ren_at", function(i) start_rename(i) end)
	on("dsk.rendone", function(ok)
		local p = renaming
		renaming = nil
		if fact["dsk.ren"] ~= -1 then fact["dsk.ren"] = -1 end
		if tonumber(ok) ~= 1 or not p then return end
		local name = ((text["dsk.rname"] or ""):gsub("^%s+", ""):gsub("%s+$", ""))
		if name == "" then return end
		local it = items[index_of(p) + 1]
		if it and it.name == name then return end
		-- (the old name and the new one: no going and coming; said before
		-- the listing that shows it can come)
		quiet[p] = true
		quiet[(p:match("^(.*)/[^/]*$") or "") .. "/" .. name] = true
		run("python3", { TOOL, "rename", p, name }, function(out, code)
			if code ~= 0 then log("desktop icons: rename", out) end
		end, { errors = true })
	end)
	on("dsk.grid", function(n)
		n = tonumber(n) or 0
		if n ~= nrows then nrows = n; show() end
	end)
	-- an icon let go in the grid (index · 10⁵ + column · 100 + row, the row
	-- 0 to rows: the bar's place, above that row's icon): it goes into that
	-- cell, and the icons from there on move one cell down the column order
	-- (column after column) as far as the first empty cell, as Windows' Auto
	-- Arrange does; the other icons keep their cells
	on("dsk.cell", function(v)
		v = tonumber(v) or -1
		local i = math.floor(v / 100000)
		local rest = v - i * 100000
		local c, r = math.floor(rest / 100), rest % 100
		local it = items[i + 1]
		if not it or nrows < 1 then return end
		local cell = layout()
		local old = cell[i + 1]
		local want = c * nrows + r
		if want == old or want == old + 1 then return end   -- (its own place: above itself, or under itself)
		-- Auto Arrange: the order changes, and that is all (the run has no gaps)
		if fact["dsk.auto"] == true then
			local order = auto_order()
			table.remove(order, old + 1)
			if want > old then want = want - 1 end
			want = math.min(want, #order)
			table.insert(order, want + 1, i + 1)
			local names = {}
			for k, j in ipairs(order) do items[j].ord = k - 1; names[k] = items[j].path end
			show()
			run("python3", { TOOL, "order", json.encode(names) }, function(out, code)
				if code ~= 0 then log("desktop icons: order", out) end
			end, { errors = true })
			return
		end
		local at = {}                                          -- cell → item index
		for j = 1, #items do if j ~= i + 1 then at[cell[j]] = j end end
		-- out of its place: the icons right after it (as far as an empty
		-- cell) close up one cell back, as a list does
		local k = old
		while at[k + 1] do at[k] = at[k + 1]; at[k + 1] = nil; k = k + 1 end
		if want > old and want <= k + 1 then want = want - 1 end
		-- into the new one: the icons from there (as far as an empty cell)
		-- make room one cell on
		if at[want] then
			local e = want
			while at[e] do e = e + 1 end
			for q = e, want + 1, -1 do at[q] = at[q - 1] end
		end
		at[want] = i + 1
		local new = {}
		for cl, j in pairs(at) do new[j] = cl end
		local ch = {}
		for j, other in ipairs(items) do
			local cc, cr = math.floor(new[j] / nrows), new[j] % nrows
			if tonumber(other.cc) ~= cc or tonumber(other.cr) ~= cr then
				other.cc, other.cr = cc, cr
				ch[other.path] = { cc, cr }
			end
		end
		show()
		run("python3", { TOOL, "cells", json.encode(ch) }, function(out, code)
			if code ~= 0 then log("desktop icons: cells", out) end
		end, { errors = true })
	end)
	-- a band carried in the grid: put down as one block where the bar was,
	-- in the order its icons stood (down each column), the icons already
	-- there making room as for one (Auto Arrange: the run, with the block
	-- in it). The carried icon says where (dsk.gcell), the others say
	-- themselves (dsk.gm) a frame after: gathered for a moment.
	local group = nil
	local function put_group()
		local g = group
		group = nil
		if not g or nrows < 1 then return end
		local cell = layout()
		local members, isin = {}, {}
		for j in pairs(g.m) do
			if items[j] then members[#members + 1] = j; isin[j] = true end
		end
		table.sort(members, function(a, b) return cell[a] < cell[b] end)
		local want = g.c * nrows + g.r
		if fact["dsk.auto"] == true then
			local order, rest = auto_order(), {}
			-- (the place among the others: those before the bar's cell)
			local before = 0
			for _, j in ipairs(order) do
				if not isin[j] then
					rest[#rest + 1] = j
					if cell[j] < want then before = before + 1 end
				end
			end
			for n, j in ipairs(members) do table.insert(rest, before + n, j) end
			local names = {}
			for k, j in ipairs(rest) do items[j].ord = k - 1; names[k] = items[j].path end
			show()
			run("python3", { TOOL, "order", json.encode(names) }, function(out, code)
				if code ~= 0 then log("desktop icons: order", out) end
			end, { errors = true })
			return
		end
		local at = {}                                          -- cell → item index (the others)
		for j = 1, #items do if not isin[j] then at[cell[j]] = j end end
		-- each of the block in turn: the icons from its cell on (as far as an
		-- empty one) make room one cell on, as for one icon
		for n, j in ipairs(members) do
			local s = want + n - 1
			if at[s] then
				local e = s
				while at[e] do e = e + 1 end
				for q = e, s + 1, -1 do at[q] = at[q - 1] end
			end
			at[s] = j
		end
		local new = {}
		for cl, j in pairs(at) do new[j] = cl end
		local ch = {}
		for j, other in ipairs(items) do
			if new[j] then
				local cc, cr = math.floor(new[j] / nrows), new[j] % nrows
				if tonumber(other.cc) ~= cc or tonumber(other.cr) ~= cr then
					other.cc, other.cr = cc, cr
					ch[other.path] = { cc, cr }
				end
			end
		end
		show()
		run("python3", { TOOL, "cells", json.encode(ch) }, function(out, code)
			if code ~= 0 then log("desktop icons: cells", out) end
		end, { errors = true })
	end
	on("dsk.gcell", function(v)
		v = tonumber(v) or -1
		local i = math.floor(v / 100000)
		local rest = v - i * 100000
		group = { c = math.floor(rest / 100), r = rest % 100, m = { [i + 1] = true } }
		after(80, put_group)
	end)
	on("dsk.gm", function(i)
		i = tonumber(i) or -1
		if group and i >= 0 then group.m[i + 1] = true end
	end)
	-- files dropped from a program (text/uri-list): into the Desktop folder,
	-- or into the folder whose icon they were dropped on; with Free
	-- Movement, kept where they were let go (one under another)
	local function take(data, into)
		local uris = {}
		for l in (data or ""):gmatch("[^\r\n]+") do
			if l:match("^file://") then uris[#uris + 1] = l end
		end
		if #uris == 0 then return end
		local args = { TOOL, "take", json.encode(uris) }
		if into then args[#args + 1] = into end
		-- (their places go with the same run: written before the files
		-- arrive. One run each afterwards wrote the same file at once, and
		-- all but one place was lost)
		if not into and fact["dsk.free"] == true then
			local x, y = tonumber(fact["dsk.dropx"]) or 0, tonumber(fact["dsk.dropy"]) or 0
			for _, v in ipairs({ "--at", tostring(math.floor(x - 48)), tostring(math.floor(y - 30)), "104" }) do args[#args + 1] = v end
		end
		run("python3", args, function(out, code)
			if code ~= 0 then log("desktop icons: take", out) end
		end, { errors = true })
	end
	on("drop:bg.desk", function(data) after(30, function() take(data, nil) end) end)
	on("drop:dsz", function(data)
		after(30, function()
			local it = items[(tonumber(fact["dsk.dropto"]) or -1) + 1]
			take(data, it and it.dir == true and it.path or nil)
		end)
	end)
	-- an icon let go over a folder (index · 1000 + the folder's): moved into it
	on("dsk.move", function(v)
		v = tonumber(v) or -1
		local i, f = math.floor(v / 1000), v % 1000
		local it, dir = items[i + 1], items[f + 1]
		if not it or not dir or i == f or dir.dir ~= true then return end
		run("python3", { TOOL, "move", it.path, dir.path }, function(out, code)
			if code ~= 0 then log("desktop icons: move", out) end
		end, { errors = true })
	end)
	-- Hide Desktop Icons and Arrange Icons to Grid, the reverse of Free Movement (the desktop's menu; settings.conf
	-- desktop_icons, desktop_free_movement)
	local CONF = home .. "/.config/pleamar/wm/tools/flamingo-conf.py"
	run("python3", { CONF, "get-all" }, function(out, code)
		if code ~= 0 then return end
		local c = {}
		for k, v in (out or ""):gmatch("([%w_.]+)=([^\n]*)") do c[k] = v end
		fact["dsk.show"] = c["desktop_icons"] ~= "0"
		fact["dsk.free"] = c["desktop_free_movement"] == "1"
		fact["dsk.auto"] = c["desktop_auto_arrange"] == "1" and c["desktop_free_movement"] ~= "1"
		show()
	end)
	on("dsk.place", function(v)
		v = tonumber(v) or -1
		local i = math.floor(v / 100000000)
		local rest = v - i * 100000000
		local x, y = math.floor(rest / 10000), rest % 10000
		local it = items[i + 1]
		if not it then return end
		it.px, it.py = x, y
		show()
		run("python3", { TOOL, "place", it.path, tostring(x), tostring(y) }, function() end)
	end)
	local function start()
		local ok, err = pcall(function()
			spawn("python3", { TOOL, "watch" }, function(line)
				local okj, v = pcall(json.decode, line or "")
				if not okj or type(v) ~= "table" then return end
				items = v
				show()
			end, function(_, code)
				log("desktop icons ended", tostring(code))
				after(5000, start)
			end)
		end)
		if not ok then log("desktop icons:", err) end
	end
	start()
	local function path(i) local it = items[(tonumber(i) or -1) + 1]; return it and it.path end
	on("dsk.open", function(i)
		local p = path(i)
		if p then run("python3", { TOOL, "open", p }, function() end) end
	end)
	-- Copy: the files on the clipboard (tools/desktop-icons.py copy: as
	-- files, text/uri-list and GNOME's own list); from a band, every one of
	-- its icons (they say themselves: dsk.cp, gathered for a moment)
	local copying = nil
	local function copy(paths)
		if #paths == 0 then return end
		run("python3", { TOOL, "copy", json.encode(paths) }, function(out, code)
			if code ~= 0 then log("desktop icons: copy", out) end
		end, { errors = true })
	end
	on("dsk.cp", function(i)
		local p = path(i)
		if copying and p then copying[#copying + 1] = p end
	end)
	-- Delete: the band's icons, or the one pressed, to the trash
	on("dsk.del", function()
		local paths = {}
		if fact["dsk.bs"] == true then
			for _, it in ipairs(items) do if it.path and picked[it.path] then paths[#paths + 1] = it.path end end
		else
			paths[1] = path(fact["dsk.sel"])
		end
		fact["dsk.sel"] = -1
		fact["dsk.bs"] = false
		fact["dsk.kb"] = false
		if #paths == 0 then return end
		local args = { TOOL, "trash" }
		for _, p in ipairs(paths) do args[#args + 1] = p end
		run("python3", args, function(out, code)
			if code ~= 0 then log("desktop icons: trash", out) end
		end, { errors = true })
	end)
	-- a menu's row: 0 Open, 2 Copy, 1 Move to Trash (an icon's); 10 New
	-- Folder, 16 Paste, 11 Open Desktop in Files (the desktop's)
	on("dsk.act", function(code)
		code = tonumber(code) or -1
		local p = path(fact["dsk.menu"])
		if code == 2 and p then
			if fact["dsk.inband"] == true then
				copying = {}
				fact["dsk.cpn"] = (tonumber(fact["dsk.cpn"]) or 0) + 1
				after(120, function()
					local got = copying or {}
					copying = nil
					copy(#got > 0 and got or { p })
				end)
			else
				copy({ p })
			end
		elseif code == 16 then
			run("python3", { TOOL, "paste" }, function(out, code2)
				if code2 ~= 0 then log("desktop icons: paste", out) end
			end, { errors = true })
		elseif code == 0 and p then run("python3", { TOOL, "open", p }, function() end)
		elseif code == 1 and p then run("python3", { TOOL, "trash", p }, function() end)
		elseif code == 10 then
			-- (named straight away: the entry opens on it once it is listed)
			run("python3", { TOOL, "newfolder" }, function(out, code2)
				if code2 ~= 0 then return end
				want_ren = (out or ""):match("([^\n]+)")
				if want_ren and index_of(want_ren) >= 0 then show() end
			end)
		elseif code == 11 then run("python3", { TOOL, "files" }, function() end)
		elseif code == 13 then
			local v = not (fact["dsk.show"] == true)
			fact["dsk.show"] = v
			run("python3", { CONF, "set", "desktop_icons", v and "1" or "0" }, function() end)
		elseif code == 14 then
			-- Align Icons to Grid (the reverse of desktop_free_movement); off,
			-- Auto Arrange goes off too, as in Windows
			local v = not (fact["dsk.free"] == true)
			fact["dsk.free"] = v
			run("python3", { CONF, "set", "desktop_free_movement", v and "1" or "0" }, function() end)
			if v and fact["dsk.auto"] == true then
				fact["dsk.auto"] = false
				run("python3", { CONF, "set", "desktop_auto_arrange", "0" }, function() end)
			end
			show()
		elseif code == 15 then
			-- Auto Arrange Icons: on, the grid too; the order starts as the
			-- icons stand now (down each column)
			local v = not (fact["dsk.auto"] == true)
			if v then
				local cell = layout()
				local idx = {}
				for i = 1, #items do idx[i] = i end
				table.sort(idx, function(a, b) return cell[a] < cell[b] end)
				local names = {}
				for k, j in ipairs(idx) do items[j].ord = k - 1; names[k] = items[j].path end
				run("python3", { TOOL, "order", json.encode(names) }, function() end)
				if fact["dsk.free"] == true then
					fact["dsk.free"] = false
					run("python3", { CONF, "set", "desktop_free_movement", "0" }, function() end)
				end
			end
			fact["dsk.auto"] = v
			run("python3", { CONF, "set", "desktop_auto_arrange", v and "1" or "0" }, function() end)
			show()
		end
		fact["dsk.menu"] = -3
	end)
end
