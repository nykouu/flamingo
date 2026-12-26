-- Flamingo Settings › System › Users: the logic (gnome-control-center 51:
-- panels/system/users/cc-users-page.c, cc-user-page.c, cc-password-dialog.c,
-- cc-add-user-dialog.c). The page is a list page; settings/users.plm draws
-- the avatar and the dialogs. Everything goes through tools/users.py
-- (AccountsService); what needs an administrator asks polkit, whose dialog is
-- the shell's.
--
-- U = require("settings/users")(env): env.TOOLS, env.rebuild() (the page
-- again), env.deeper(title) (another user's page: st.sub2), env.language(uid,
-- current id, on_pick) (Region & Language's chooser).
--   U.rows(add, other) adds the rows of the current user's page (other =
--   false) or of the user chosen (true); U.show(on) shows the avatar;
--   U.read(done) reads the users again.
return function(env)
	local U = {}
	local TOOLS = env.TOOLS
	local users = {}            -- tools/users.py list
	local me = nil
	local other = nil           -- the user whose page is open (another)
	local faces = {}
	local function tool(args, f, stdin)
		local a = { TOOLS .. "users.py" }
		for _, x in ipairs(args) do a[#a + 1] = x end
		if stdin then
			local done = false
			local lines = {}
			local id
			id = spawn("python3", a, function(l) lines[#lines + 1] = l end, function(_, code)
				if not done then done = true; if f then f(table.concat(lines, "\n"), code) end end
			end, { stdin = "open" })
			if id then write(id, stdin) else if f then f("", 1) end end
		else
			run("python3", a, function(out, code) if f then f(out or "", code) end end)
		end
	end

	U.read = function(done)
		tool({ "list" }, function(out)
			local ok, l = pcall(json.decode, out)
			if ok and type(l) == "table" then
				users = l
				me = nil
				for _, u in ipairs(users) do if u.current then me = u end end
				if other then
					local uid = other.uid
					other = nil
					for _, u in ipairs(users) do if u.uid == uid then other = u end end
				end
			end
			if done then done() end
		end)
	end

	local function who() return other or me end

	local function show_avatar(u)
		if not u then return end
		text["us.icon"] = u.icon or ""
		fact["us.has_icon"] = u.has_icon == true
	end

	U.show = function(on)
		fact["us.on"] = on
		fact["lp.toph"] = on and (120 + 24) or 0
		if on then show_avatar(who()) else fact["us.pop"] = false end
	end

	local function pwmode_text(u)
		if u.locked then return "Account disabled" end
		if u.pwmode == 1 then return "To be set at next login" end
		if u.pwmode == 2 then return "None" end
		return "•••••"
	end

	local function after_change(code, out, what)
		if code ~= 0 and not (out or ""):match("cancelled") then log("users:", what, out) end
		U.read(env.rebuild)
		-- the login screen's copy of the picture (tools/greeter-sync.py: SDDM
		-- can't read AccountsService's stock pictures where they are). The
		-- shell makes it, with the palette theme and the wallpaper as shown:
		-- run from here alone it went back to plain Adwaita's colours and the
		-- original wallpaper. Without a shell to hear it, from here after all.
		if what == "avatar" and code == 0 then
			local ok = pcall(sys.call, "say", "wm", "emit greeter.sync")
			if not ok then run("python3", { TOOLS .. "greeter-sync.py" }, function() end) end
		end
	end

	-- ---- the rows (cc-user-page.blp)
	U.rows = function(add, is_other)
		local u = is_other and other or me
		if not is_other then other = nil end
		if not u then
			add({ kind = 7, group = true, title = "Loading…" })
			return
		end
		show_avatar(u)
		local uid = tostring(u.uid)
		add({ kind = 4, group = true, title = "Name", text = u.real ~= "" and u.real or u.user, apply = function(t)
			t = t:gsub("^%s+", ""):gsub("%s+$", "")
			if t == "" then return end
			tool({ "set-name", uid, t }, function(out, code) after_change(code, out, "name") end)
		end })
		add({ kind = 1, title = "Password", label = pwmode_text(u), act = function() U.password(u) end })
		-- Automatic Login: not with "set at next login", nor for a locked account
		if not u.locked and u.pwmode ~= 1 then
			add({ kind = 0, title = "Automatic Login", on = u.autologin, act = function()
				tool({ "set-autologin", uid, u.autologin and "0" or "1" }, function(out, code) after_change(code, out, "autologin") end)
			end })
		end
		-- Administrator: hidden when it would demote the only one
		local grp = true
		if not u.only_admin then
			add({ kind = 0, group = true, title = "Administrator", on = u.admin, act = function()
				tool({ "set-admin", uid, u.admin and "0" or "1" }, function(out, code) after_change(code, out, "admin") end)
			end })
			grp = false
		end
		add({ kind = 1, group = grp, title = "Language", label = u.lang_name or "", act = function()
			env.language(u.uid, u.lang ~= "" and u.lang or nil, function(id)
				tool({ "set-lang", uid, id }, function(out, code) after_change(code, out, "language") end)
			end)
		end })
		if is_other then
			add({ kind = 3, group = true, title = "Remove User…", red = true, act = function()
				text["rm.who"] = u.name
				fact["rm.open"] = true
			end })
		else
			-- Other Users, then Add User (cc-users-page.blp)
			local first = true
			for _, o in ipairs(users) do
				if not o.current then
					local oo = o
					add({ kind = 1, group = first, head = first and "Other Users" or nil, title = o.name, pic = o.icon, round = true,
						act = function() other = oo; env.deeper(oo.name) end })
					first = false
				end
			end
			add({ kind = 3, group = true, title = "Add User", act = function() U.add_user() end })
		end
	end

	-- ---- the avatar
	on("us.remove_icon", function()
		local u = who()
		if u then tool({ "remove-icon", tostring(u.uid) }, function(out, code) after_change(code, out, "avatar") end) end
	end)
	on("fact:us.pop", function(o)
		if not o then return end
		tool({ "faces" }, function(out)
			local ok, l = pcall(json.decode, out)
			if ok and type(l) == "table" then faces = l end
			local m = {}
			for i, p in ipairs(faces) do if i <= 30 then m[i] = { pic = p } end end
			model["usfaces"] = m
		end)
	end)
	on("us.face", function(i)
		local p = faces[(tonumber(i) or -1) + 1]
		local u = who()
		if p and u then tool({ "set-icon", tostring(u.uid), p }, function(out, code) after_change(code, out, "avatar") end) end
	end)
	on("us.file", function()
		local u = who()
		if not u then return end
		run("python3", { TOOLS .. "portal-open.py", "Browse for more pictures" }, function(out)
			local p = (out or ""):gsub("%s+$", "")
			if p ~= "" then tool({ "set-icon-file", tostring(u.uid), p }, function(o2, code) after_change(code, o2, "avatar") end) end
		end)
	end)

	-- ---- Change Password (cc-password-dialog.c)
	local pw_user = nil
	local function pw_validate()
		local new, cfm = text["upw.new"] or "", text["upw.cfm"] or ""
		local mode = tonumber(fact["upw.mode"]) or 0
		if mode == 1 and not fact["upw.now"] then
			fact["upw.ok"] = true
			fact["upw.mismatch"] = false
			return
		end
		fact["upw.mismatch"] = cfm ~= "" and cfm ~= new
		local cur_ok = mode == 1 or (text["upw.cur"] or "") ~= ""
		fact["upw.ok"] = cur_ok and new ~= "" and new == cfm and (fact["upw.lvl"] or 0) >= 1
	end
	U.password = function(u)
		pw_user = u
		text["upw.cur"] = ""; text["upw.new"] = ""; text["upw.cfm"] = ""
		text["upw.err"] = ""
		text["upw.hint"] = tr("Mix uppercase and lowercase and try to use a number or two.")
		fact["upw.bad"] = false
		fact["upw.lvl"] = 0
		fact["upw.mode"] = u.current and 0 or 1
		fact["upw.now"] = true
		fact["upw.ok"] = false
		fact["upw.mismatch"] = false
		fact["upw.open"] = true
	end
	on("text:upw.new", function(t)
		tool({ "strength", t or "", pw_user and pw_user.user or "" }, function(out)
			local ok, s = pcall(json.decode, out)
			if ok and type(s) == "table" then
				fact["upw.lvl"] = s.level or 0
				text["upw.hint"] = s.hint or ""
			end
			pw_validate()
		end)
	end)
	on("text:upw.cfm", pw_validate)
	on("text:upw.cur", function() fact["upw.bad"] = false; pw_validate() end)
	on("upw.radio", pw_validate)
	on("upw.change", function()
		local u = pw_user
		if not u or not fact["upw.ok"] then return end
		local uid = tostring(u.uid)
		if tonumber(fact["upw.mode"]) == 0 then
			tool({ "passwd" }, function(out, code)
				if code == 0 then
					fact["upw.open"] = false
					U.read(env.rebuild)
				else
					text["upw.err"] = (out ~= "" and out) or tr("The current password is incorrect.")
					if text["upw.err"]:match("incorrect") then text["upw.err"] = tr("The current password is incorrect.") end
					fact["upw.bad"] = true
				end
			end, (text["upw.cur"] or "") .. "\n" .. (text["upw.new"] or "") .. "\n")
		elseif fact["upw.now"] then
			fact["upw.open"] = false
			tool({ "set-password", uid }, function(out, code) after_change(code, out, "password") end, (text["upw.new"] or "") .. "\n")
		else
			fact["upw.open"] = false
			tool({ "set-at-login", uid }, function(out, code) after_change(code, out, "password") end)
		end
	end)

	-- ---- Add User (cc-add-user-dialog.c)
	local nu_auto = true        -- the username follows the name until it is typed
	local nu_valid = false
	U.add_user = function()
		text["nu.name"] = ""; text["nu.user"] = ""; text["nu.pw"] = ""; text["nu.pw2"] = ""
		text["nu.msg"] = tr("Usernames can only include lower case letters, numbers, hyphens and underscores.")
		text["nu.hint"] = tr("For a good password, mix upper case, lower case, numbers and punctuation.")
		fact["nu.bad"] = false; fact["nu.ok"] = false; fact["nu.ok2"] = false
		fact["nu.admin"] = false; fact["nu.later"] = true; fact["nu.lvl"] = 0; fact["nu.mismatch"] = false
		nu_auto = true
		nu_valid = false
		fact["nu.open"] = true
	end
	local setting_user = false
	local function nu_check()
		local name, user = text["nu.name"] or "", text["nu.user"] or ""
		tool({ "check-name", user }, function(out)
			local ok, r = pcall(json.decode, out)
			if not ok or type(r) ~= "table" then return end
			nu_valid = r.ok == true
			fact["nu.bad"] = user ~= "" and not nu_valid
			text["nu.msg"] = user == "" and tr("Usernames can only include lower case letters, numbers, hyphens and underscores.") or r.msg or ""
			fact["nu.ok"] = nu_valid and name:match("%S") ~= nil
		end)
	end
	on("text:nu.name", function(t)
		if nu_auto then
			tool({ "suggest", t or "" }, function(out)
				setting_user = true
				text["nu.user"] = (out or ""):gsub("%s+$", "")
				setting_user = false
				nu_check()
			end)
		else
			nu_check()
		end
	end)
	on("text:nu.user", function()
		if not setting_user then nu_auto = false end
		nu_check()
	end)
	local function nu_validate2()
		local p, q = text["nu.pw"] or "", text["nu.pw2"] or ""
		fact["nu.mismatch"] = q ~= "" and p ~= q
		text["nu.vhint"] = tr("The passwords do not match.")
		fact["nu.ok2"] = p ~= "" and p == q and (fact["nu.lvl"] or 0) >= 1
	end
	on("text:nu.pw", function(t)
		tool({ "strength", t or "", text["nu.user"] or "" }, function(out)
			local ok, s = pcall(json.decode, out)
			if ok and type(s) == "table" then
				fact["nu.lvl"] = s.level or 0
				text["nu.hint"] = (t or "") == "" and tr("For a good password, mix upper case, lower case, numbers and punctuation.") or s.hint or ""
			end
			nu_validate2()
		end)
	end)
	on("text:nu.pw2", nu_validate2)
	local function create(pw)
		local name, user = text["nu.name"] or "", text["nu.user"] or ""
		fact["nu.open"] = false
		tool({ "add", name, user, fact["nu.admin"] and "1" or "0" }, function(out, code) after_change(code, out, "add") end, (pw or "") .. "\n")
	end
	on("nu.add", function()
		if not fact["nu.ok"] then return end
		if fact["nu.later"] then create("") else fact["nu.pg"] = 1 end
	end)
	on("nu.create", function()
		if fact["nu.ok2"] then create(text["nu.pw"] or "") end
	end)

	-- ---- Remove User
	on("rm.remove", function(files)
		local u = other
		if not u then return end
		tool({ "delete", tostring(u.uid), tostring(files or 0) }, function(out, code)
			if code ~= 0 and not (out or ""):match("cancelled") then log("users: delete", out) end
			fact["st.sub2"] = false
			other = nil
			U.read(env.rebuild)
		end)
	end)

	U.leave_other = function() other = nil end
	return U
end
