-- Settings › System › System Update: Check for Updates Weekly and Install
-- Updates Weekly (settings.conf update_check, update_auto). Every hour, and
-- a few minutes after the session starts, tools/auto-update.py looks whether
-- one is due and runs it in the background. It also says when KWin was
-- updated and Flamingo's KWin effects need building again (Plasma).
return function()
	local TOOL = (sys.ask("env", "HOME") or "") .. "/.config/pleamar/wm/tools/auto-update.py"
	local function tick()
		run("python3", { TOOL, "tick" }, function(out, code)
			if code ~= 0 then log("auto-update:", out) end
		end, { errors = true })
	end
	after(5 * 60 * 1000, tick)
	every(60 * 60 * 1000, tick)
end
