-- The end-session dialog's "Other users are logged in" (parts/modals/
-- endsession.plm): the other sessions, asked of logind when it opens.
return function()
	local TOOL = (sys.ask("env", "HOME") or "") .. "/.config/pleamar/wm/tools/sessions.py"
	on("fact:es.open", function(v)
		if v ~= true then return end
		model["es.users"] = {}
		run("python3", { TOOL }, function(out, code)
			local ok, l = pcall(json.decode, out or "")
			if code ~= 0 or not ok or type(l) ~= "table" then return end
			local rows = {}
			for i, u in ipairs(l) do rows[i] = { label = u.label or "" } end
			model["es.users"] = rows
		end)
	end)
end
