-- The polkit dialog's logic: carries the answer to polkit's helper and says
-- what the scene cannot work out itself (whose password, whether the entry
-- has anything in it). The scene draws (parts/modals/polkit.plm).

return function()
	local function call(...)
		local ok, err = pcall(sys.call, ...)
		if not ok then log("polkit:", (...), "failed:", err) end
	end

	-- the account asked for: its real name and its picture (tools/user-face.py:
	-- AccountsService's, else ~/.face), as GNOME's user widget
	local TOOL = (sys.ask("env", "HOME") or "") .. "/.config/pleamar/wm/tools/user-face.py"
	local who = nil
	local function account(u)
		if u == nil or u == "" or u == who then return end
		who = u
		text["pk.uname"] = u
		run("python3", { TOOL, u }, function(out, code)
			if code ~= 0 or who ~= u then return end
			local name, pic = (out or ""):match("^([^\n]*)\n([^\n]*)")
			if name and name ~= "" then text["pk.uname"] = name end
			text["pk.avatar"] = pic or ""
			fact["pk.has_av"] = (pic or "") ~= ""
		end)
	end
	-- (until polkit asks: the one logged in)
	account(sys.ask("env", "USER") or "")
	sys.watch("polkit", function(p)
		if p.user ~= nil then fact["pk.root"] = (p.user == "root") end
		if p.user ~= nil and p.user ~= "root" then account(p.user) end
		if p.info ~= nil then fact["pk.has_info"] = (p.info ~= "") end
		if p.ready ~= nil and p.ready then log("polkit: Flamingo is the session's authentication agent") end
	end)
	on("text:pk.pw", function(v) fact["pk.filled"] = (v ~= nil and v ~= "") end)
	on("pk.answer", function()
		local pw = text["pk.pw"] or ""
		text["pk.pw"] = ""
		fact["pk.filled"] = false
		call("polkit.answer", pw)
	end)
	on("pk.cancel", function()
		text["pk.pw"] = ""
		call("polkit.cancel")
	end)
end
