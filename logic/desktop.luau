-- Desktop icons (parts/background/desktop.plm): the Desktop folder's files,
-- from tools/desktop-icons.py (it says the listing again whenever the folder
-- changes). Opening, the trash and a new folder go back through it.
return function()
	local home = sys.ask("env", "HOME") or ""
	local TOOL = home .. "/.config/pleamar/wm/tools/desktop-icons.py"
	local items = {}
	local function start()
		local ok, err = pcall(function()
			spawn("python3", { TOOL, "watch" }, function(line)
				local okj, v = pcall(json.decode, line or "")
				if not okj or type(v) ~= "table" then return end
				items = v
				local rows = {}
				for i, it in ipairs(v) do rows[i] = { name = it.name or "", icon = it.icon or "text-x-generic" } end
				model["desk"] = rows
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
		end
		fact["dsk.menu"] = -3
	end)
end
