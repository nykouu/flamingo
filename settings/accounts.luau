-- Flamingo Settings › Online Accounts: GNOME Online Accounts' accounts and
-- providers (tools/goa-panel.py state), read when the page opens and again
-- when one of GOA's own dialogs closes (an account added, changed or
-- removed). The scene: settings/accounts.plm.
return function()
	local home = sys.ask("env", "HOME") or ""
	local TOOL = home .. "/.config/pleamar/wm/tools/goa-panel.py"
	local PG = 16
	local accs, provs = {}, {}

	local function load()
		run("python3", { TOOL, "state" }, function(out, code)
			if code ~= 0 then return end
			local ok, v = pcall(json.decode, out or "")
			if not ok or type(v) ~= "table" then return end
			fact["oa.ok"] = v.ok == true
			fact["oa.add"] = v.can_add == true
			accs = type(v.accounts) == "table" and v.accounts or {}
			provs = type(v.providers) == "table" and v.providers or {}
			local ra, rp = {}, {}
			for i, a in ipairs(accs) do
				ra[i] = { title = a.title or "", sub = a.sub or "", icon = a.icon or "", att = a.attention == true }
			end
			for i, p in ipairs(provs) do
				rp[i] = { title = p.title or "", sub = p.sub or "", icon = p.icon or "" }
			end
			model["oaacc"] = ra
			model["oaprov"] = rp
		end)
	end
	on("fact:st.page", function(p) if p == PG then load() end end)
	after(100, function() if fact["st.page"] == PG then load() end end)

	-- a row: GOA's dialog, its own window; the list read again when it closes
	local function dialog(args)
		if fact["oa.busy"] == true then return end
		fact["oa.busy"] = true
		local a = { TOOL }
		for _, x in ipairs(args) do a[#a + 1] = x end
		-- (spawn: it lasts as long as the dialog is open)
		spawn("python3", a, function() end, function(_, code)
			fact["oa.busy"] = false
			if code == 2 then log("online accounts: GOA is not there") end
			load()
		end)
	end
	on("oa.acc", function(i)
		local a = accs[(tonumber(i) or -1) + 1]
		if a and a.id then dialog({ "show", a.id }) end
	end)
	on("oa.prov", function(i)
		local p = provs[(tonumber(i) or -1) + 1]
		if p and p.type then dialog({ "add", p.type }) end
	end)
end
