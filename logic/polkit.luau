-- The polkit dialog's logic: carries the answer to polkit's helper and says
-- what the scene cannot work out itself (whose password, whether the entry
-- has anything in it). The scene draws (parts/modals/polkit.plm).

return function()
	local function call(...)
		local ok, err = pcall(sys.call, ...)
		if not ok then log("polkit:", (...), "failed:", err) end
	end

	sys.watch("polkit", function(p)
		if p.user ~= nil then fact["pk.root"] = (p.user == "root") end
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
