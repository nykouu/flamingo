-- Clipboard history (Quick Settings › Clipboard): tools/clipboard.py keeps
-- the texts copied (wl-paste --watch) and says the latest after each one;
-- this fills the menu (model clips) and the toggle (clip.on, clip.sub).
return function()
	local home = sys.ask("env", "HOME") or ""
	local TOOL = home .. "/.config/pleamar/wm/tools/clipboard.py"
	local function show(line)
		local ok, v = pcall(json.decode, line or "")
		if not ok or type(v) ~= "table" then return end
		local rows = {}
		for i, t in ipairs(v.items or {}) do rows[i] = { text = t } end
		model["clips"] = rows
		local n = tonumber(v.n) or #rows
		fact["clip.n"] = n
		fact["clip.on"] = v.on == true
		if v.on ~= true then text["clip.sub"] = "Off"
		elseif n == 0 then text["clip.sub"] = "Empty"
		elseif n == 1 then text["clip.sub"] = "1 Item"
		else text["clip.sub"] = tostring(n) .. (n >= 8 and "+ Items" or " Items") end
	end
	local function start()
		local ok, err = pcall(function()
			spawn("python3", { TOOL, "watch" }, show, function(_, code)
				log("clipboard history ended", tostring(code))
				after(10000, start)
			end)
		end)
		if not ok then log("clipboard:", err) end
	end
	start()
	local function tool(args) run("python3", args, function(out) show((out or ""):match("[^\n]*")) end) end
	on("qs.clip_toggle", function()
		tool({ TOOL, fact["clip.on"] == true and "off" or "on" })
	end)
	on("qs.clip_pick", function(k)
		run("python3", { TOOL, "copy", tostring(tonumber(k) or 0) }, function() end)
		fact["menu.open"] = "none"
	end)
	on("qs.clip_clear", function() tool({ TOOL, "clear" }) end)
end
