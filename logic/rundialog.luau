-- The Alt+F2 dialog's logic (gnome-shell js/ui/runDialog.js): runs the text
-- through tools/run-command.py, keeps the history, completes with Tab.
return function()
	local home = sys.ask("env", "HOME") or ""
	local TOOL = home .. "/.config/pleamar/wm/tools/run-command.py"
	local hist, pos, typed = {}, 0, ""

	local function show_error(msg)
		text["rd.err"] = msg
		fact["rd.has_err"] = true
	end

	on("rd.opened", function()
		pos = 0
		typed = ""
		run("python3", { TOOL, "history" }, function(out)
			hist = {}
			for l in (out or ""):gmatch("[^\n]+") do table.insert(hist, l) end
			pos = #hist + 1
		end)
	end)

	local function go(term)
		local t = text["rd.cmd"] or ""
		fact["rd.has_err"] = false
		if t:match("^%s*$") then fact["rd.open"] = false; return end
		run("python3", { TOOL, "remember", t }, function() end)
		table.insert(hist, t)
		pos = #hist + 1
		local args = { TOOL, "run", t }
		if term then table.insert(args, "terminal") end
		run("python3", args, function(out)
			out = (out or ""):gsub("%s+$", "")
			if out == "ok" then
				fact["rd.open"] = false
			else
				show_error((out:gsub("^error ", "")))
			end
		end)
	end
	on("rd.run", function() go(false) end)
	on("rd.term", function() go(true) end)

	-- HistoryManager: up goes back, down forward; past the newest, what was
	-- being typed comes back
	on("rd.up", function()
		if pos > 1 then
			if pos == #hist + 1 then typed = text["rd.cmd"] or "" end
			pos = pos - 1
			text["rd.cmd"] = hist[pos]
		end
	end)
	on("rd.down", function()
		if pos <= #hist then
			pos = pos + 1
			text["rd.cmd"] = (pos == #hist + 1) and typed or hist[pos]
		end
	end)

	on("rd.tab", function()
		local t = text["rd.cmd"] or ""
		run("python3", { TOOL, "complete", t }, function(out)
			out = (out or ""):gsub("\n$", "")
			if out ~= "" then text["rd.cmd"] = out end
		end)
	end)
	-- typing clears the error, as the next try does
	on("text:rd.cmd", function() fact["rd.has_err"] = false end)
end
