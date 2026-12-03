-- Super + right button stretching (parts/wm/windows.plm, wm.smode 2 and 3):
-- pleamar 0.7.31 tells the scene only the left button's release, and the
-- logic's `mouse.right` reads false in the window manager. So while a
-- stretch lasts, tools/buttons.py reads the pointing devices itself and
-- answers once every button is up; that ends the stretch (wm.rup). It needs
-- tools/70-flamingo-pointer.rules (docs/deploy.md); without it the stretch
-- ends when Super is let go or at the next click, as before.
-- A workaround: docs/pleamar-workarounds.md.
return function()
	local home = sys.ask("env", "HOME") or ""
	local TOOL = home .. "/.config/pleamar/wm/tools/buttons.py"
	local turn = 0
	local told = false
	on("fact:wm.smode", function(v)
		v = tonumber(v) or 0
		turn = turn + 1
		if v < 2 then return end
		local mine = turn
		run("python3", { TOOL }, function(out, code)
			if mine ~= turn then return end
			if (out or ""):match("up") then
				emit("wm.rup")
			elseif code == 2 and not told then
				told = true
				log("rightup: the mice can't be read (tools/70-flamingo-pointer.rules is not installed): a Super + right-button resize ends when Super is let go")
			end
		end)
	end)
end
