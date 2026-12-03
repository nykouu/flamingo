-- Desktop icons (parts/background/desktop.plm): the Desktop folder's files,
-- from tools/desktop-icons.py (it says the listing again whenever the folder
-- changes). Opening, the trash and a new folder go back through it.
return function()
	local home = sys.ask("env", "HOME") or ""
	local TOOL = home .. "/.config/pleamar/wm/tools/desktop-icons.py"
	local items = {}
	-- the icons, and where each was put (Free Movement; -1: its place in the grid)
	local function show()
		local rows = {}
		for i, it in ipairs(items) do
			rows[i] = { name = it.name or "", icon = it.icon or "text-x-generic", px = tonumber(it.px) or -1, py = tonumber(it.py) or -1 }
		end
		model["desk"] = rows
	end
	-- Hide Desktop Icons and Free Movement (the desktop's menu; settings.conf
	-- desktop_icons, desktop_free_movement)
	local CONF = home .. "/.config/pleamar/wm/tools/flamingo-conf.py"
	run("python3", { CONF, "get-all" }, function(out, code)
		if code ~= 0 then return end
		local c = {}
		for k, v in (out or ""):gmatch("([%w_.]+)=([^\n]*)") do c[k] = v end
		fact["dsk.show"] = c["desktop_icons"] ~= "0"
		fact["dsk.free"] = c["desktop_free_movement"] == "1"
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
	-- a menu's row: 0 Open, 1 Move to Trash (an icon's); 10 New Folder,
	-- 11 Open Desktop in Files, 12 Change Background… (the desktop's)
	on("dsk.act", function(code)
		code = tonumber(code) or -1
		local p = path(fact["dsk.menu"])
		if code == 0 and p then run("python3", { TOOL, "open", p }, function() end)
		elseif code == 1 and p then run("python3", { TOOL, "trash", p }, function() end)
		elseif code == 10 then run("python3", { TOOL, "newfolder" }, function() end)
		elseif code == 11 then run("python3", { TOOL, "files" }, function() end)
		elseif code == 13 then
			local v = not (fact["dsk.show"] == true)
			fact["dsk.show"] = v
			run("python3", { CONF, "set", "desktop_icons", v and "1" or "0" }, function() end)
		elseif code == 14 then
			local v = not (fact["dsk.free"] == true)
			fact["dsk.free"] = v
			run("python3", { CONF, "set", "desktop_free_movement", v and "1" or "0" }, function() end)
		end
		fact["dsk.menu"] = -3
	end)
end
