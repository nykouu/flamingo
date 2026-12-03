-- Window Effect's wallpaper picture (session.plm `lens = image`): made again
-- from the wallpaper shown whenever it changes (tools/lens-wall.py).
return function()
	local TOOL = (sys.ask("env", "HOME") or "") .. "/.config/pleamar/wm/tools/lens-wall.py"
	local last = nil
	local function make(p)
		p = p or ""
		if p == "" or p == last then return end
		last = p
		run("python3", { TOOL, p }, function(out, code)
			if code ~= 0 then log("lens wallpaper:", out) end
		end)
	end
	on("text:wall.shown", make)
	make(text["wall.shown"])
end
