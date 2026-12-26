-- Settings › Keyboard › Keyboard Shortcuts (settings/shortcuts.plm): the
-- shortcuts are keys.conf's lines; tools/keys-conf.py reads and writes them.
-- The editor catches the keys itself (key_down / key_up), as GNOME's does, with
-- keys.conf set aside meanwhile so pleamar-wm does not act on them; the shell
-- puts it back if this window stops saying it is waiting (logic/keyhold.luau).
return function()
	local home = sys.ask("env", "HOME") or ""
	local TOOL = home .. "/.config/pleamar/wm/tools/keys-conf.py"
	local CONF = home .. "/.config/pleamar/wm/tools/flamingo-conf.py"
	local function call(...) -- `say wm …`: the running shell, if there is one
		pcall(sys.call, ...)
	end

	local data = { sections = {}, items = {}, custom = {} }
	local shown = {}        -- the section's rows (ids)
	local found = {}        -- the search's rows (ids)

	local function section_rows(k)
		local s = data.sections[k + 1]
		local rows, ids = {}, {}
		if s then
			for _, it in ipairs(data.items) do
				if it.section == s.name then
					rows[#rows + 1] = { title = it.title, label = it.label, modified = it.modified }
					ids[#ids + 1] = it.id
				end
			end
		end
		return rows, ids
	end
	local function fill_section()
		local k = tonumber(fact["ks.sec"]) or 0
		local rows
		rows, shown = section_rows(k)
		model["ks.items"] = rows
		local c = {}
		for _, e in ipairs(data.custom) do c[#c + 1] = { name = e.name, label = e.label } end
		model["ks.custom"] = c
	end
	local function search()
		local q = (text["ks.q"] or ""):lower()
		fact["ks.has_q"] = q ~= ""
		fact["ks.scroll"] = 0
		local rows = {}
		found = {}
		-- GNOME: the words, each in the name or in the keys
		-- (cc_keyboard_item_matches_string); the results grouped by section,
		-- each under its title
		local terms = {}
		for w in q:gmatch("%S+") do terms[#terms + 1] = w end
		local function matches(it)
			local name, keys = it.title:lower(), (it.label or ""):lower()
			for _, w in ipairs(terms) do
				if not name:find(w, 1, true) and not keys:find(w, 1, true) then return false end
			end
			return true
		end
		if #terms > 0 then
			local g = -1
			for _, s in ipairs(data.sections) do
				local first = nil
				for _, it in ipairs(data.items) do
					if it.section == s.name and matches(it) then
						if not first then g = g + 1; first = #rows + 1 end
						rows[#rows + 1] = { title = it.title, label = it.label, modified = it.modified, head = "", gi = g, gn = 0, first = false, last = false }
						found[#found + 1] = it.id
					end
				end
				if first then
					rows[first].head = s.name
					rows[first].first = true
					rows[first].gn = #rows - first + 1
					rows[#rows].last = true
				end
			end
			fact["ks.groups"] = g + 1
		else
			fact["ks.groups"] = 0
		end
		model["ks.found"] = rows
	end
	local function load(after_fn)
		run("python3", { TOOL, "list" }, function(out, code)
			if code ~= 0 then return end
			local ok, d = pcall(json.decode, out or "")
			if not ok or type(d) ~= "table" then return end
			data = d
			local secs = {}
			for _, s in ipairs(d.sections or {}) do
				secs[#secs + 1] = { name = s.name, mod = (s.modified or 0) > 0 and (tostring(s.modified) .. " modified") or "" }
			end
			secs[#secs + 1] = { name = "Custom Shortcuts", mod = "" }
			model["ks.secs"] = secs
			fill_section()
			search()
			if after_fn then after_fn() end
		end)
	end
	load()
	run("python3", { CONF, "get-all" }, function(out, code)
		if code ~= 0 then return end
		local v = (out or ""):match("overlay_key=(%d)")
		if v then fact["ks.overlay"] = v == "1" end
	end)

	on("ks.open", function() load() end)
	on("ks.section", function(k)
		k = tonumber(k) or 0
		fact["ks.sec"] = k
		local s = (k == #data.sections) and "Custom Shortcuts" or (data.sections[k + 1] and data.sections[k + 1].name or "")
		text["st.sub_title"] = tr(s or "")
		fill_section()
	end)
	on("text:ks.q", function() search() end)
	on("ks.overlay_ev", function()
		after(30, function()
			local v = fact["ks.overlay"] == true
			run("python3", { CONF, "set", "overlay_key", v and "1" or "0" }, function() end)
			call("say", "wm", "fact ov.super_key " .. tostring(v))
		end)
	end)
	on("ks.reset", function(k)
		local id = shown[(tonumber(k) or -1) + 1]
		if id then run("python3", { TOOL, "reset", id }, function() load() end) end
	end)
	on("ks.reset_all", function()
		run("python3", { TOOL, "reset-all" }, function() load() end)
	end)

	-- ---- the editor
	local editing = nil     -- the shortcut's id (a standard one)
	local cindex = nil      -- the custom one's index (editing one)
	local combo = ""        -- the keys chosen, as keys.conf writes them ("" none)
	local waiting = false
	local held = {}
	local beat = 0

	-- keys.conf comes back once every modifier is up: pleamar-wm reading it
	-- again while Super is held would miss Super's release (and think it held)
	local held_aside = false
	local function give_back()
		if not held_aside or waiting then return end
		held_aside = false
		run("python3", { TOOL, "release" }, function() end)
		call("say", "wm", "fact ks.hold false")
	end
	local function any_held()
		for _ in pairs(held) do return true end
		return false
	end
	local function hold(on_)
		if on_ == waiting then return end
		waiting = on_
		if on_ then
			held = {}
			held_aside = true
			run("python3", { TOOL, "hold" }, function() end)
			call("say", "wm", "fact ks.hold true")
		elseif not any_held() then
			give_back()
		else
			after(2000, give_back)
		end
	end
	every(1000, function()
		if held_aside then
			beat = beat + 1
			call("say", "wm", "text ks.beat " .. beat)
		end
	end)
	local function close()
		hold(false)
		fact["ks.ed"] = 0
		fact["ks.pg"] = 0
		editing = nil
		cindex = nil
	end
	local function caps(label)
		-- "Shift+Super+T" -> keycaps; a "+" key stays one
		local parts, cur = {}, ""
		for i = 1, #label do
			local ch = label:sub(i, i)
			if ch == "+" and cur ~= "" then parts[#parts + 1] = cur; cur = ""
			else cur = cur .. ch end
		end
		if cur ~= "" then parts[#parts + 1] = cur end
		local rows, x = {}, 0
		for i, p in ipairs(parts) do
			local w = math.max(20, 12 + #p * 7)
			rows[#rows + 1] = { k = p, x = x, w = w }
			x = x + w + (i < #parts and 14 or 0)
		end
		model["ks.caps"] = rows
		fact["ks.capw"] = x
	end
	local function custom_ok()
		local ok = (text["ks.cname"] or "") ~= "" and (text["ks.ccmd"] or "") ~= ""
		fact["ks.ok"] = ok
	end

	on("ks.edit", function(k)
		local q = text["ks.q"] or ""
		local id
		if q ~= "" and fact["st.sub2"] ~= true then id = found[(tonumber(k) or -1) + 1] else id = shown[(tonumber(k) or -1) + 1] end
		if not id then return end
		local title = id
		for _, it in ipairs(data.items) do if it.id == id then title = it.title end end
		editing = id
		combo = ""
		text["ks.ed_for"] = title
		text["ks.conflict"] = ""
		fact["ks.off"] = false
		fact["ks.ok"] = false
		fact["ks.pg"] = 0
		fact["ks.ed"] = 1
		after(100, function() if fact["ks.ed"] == 1 and fact["ks.pg"] == 0 then hold(true) end end)
	end)
	on("ks.custom_new", function()
		cindex = nil
		combo = ""
		text["ks.cname"] = ""
		text["ks.ccmd"] = ""
		text["ks.ckeys"] = tr("None")
		text["ks.conflict"] = ""
		text["ks.ed_for"] = ""
		fact["ks.ok"] = false
		fact["ks.dirty"] = false
		fact["ks.pg"] = 2
		fact["ks.ed"] = 2
	end)
	on("ks.custom_edit", function(k)
		local e = data.custom[(tonumber(k) or -1) + 1]
		if not e then return end
		cindex = tonumber(k)
		combo = e.label == "Disabled" and "" or "keep"
		text["ks.cname"] = e.name
		text["ks.ccmd"] = e.command
		text["ks.ckeys"] = e.label
		text["ks.conflict"] = ""
		fact["ks.ok"] = true
		fact["ks.pg"] = 2
		fact["ks.ed"] = 3
		after(50, function() fact["ks.dirty"] = false end)
	end)
	on("text:ks.cname", function() if (fact["ks.ed"] or 0) >= 2 then fact["ks.dirty"] = true; custom_ok() end end)
	on("text:ks.ccmd", function() if (fact["ks.ed"] or 0) >= 2 then fact["ks.dirty"] = true; custom_ok() end end)
	on("ks.capture", function()
		text["ks.ed_for"] = (text["ks.cname"] ~= "" and text["ks.cname"]) or tr("Custom Shortcut")
		fact["ks.pg"] = 0
		hold(true)
	end)
	on("ks.cancel", function()
		if (fact["ks.ed"] or 0) >= 2 and fact["ks.pg"] == 0 then
			hold(false); fact["ks.pg"] = 2
		else
			close()
		end
	end)
	on("ks.done", function()
		local ed = fact["ks.ed"] or 0
		if ed == 1 and editing then
			local args = { TOOL, "set", editing }
			if combo ~= "" then args[#args + 1] = combo end
			run("python3", args, function() load() end)
		elseif ed == 2 then
			local args = { TOOL, "custom-add", text["ks.cname"] or "", text["ks.ccmd"] or "" }
			if combo ~= "" then args[#args + 1] = combo end
			run("python3", args, function() load() end)
		elseif ed == 3 and cindex then
			local keys = combo
			if keys == "keep" then
				local e = data.custom[cindex + 1]
				keys = e and e.file or ""
			end
			local args = { TOOL, "custom-edit", tostring(cindex), text["ks.cname"] or "", text["ks.ccmd"] or "" }
			if keys ~= "" then args[#args + 1] = keys end
			run("python3", args, function() load() end)
		end
		close()
	end)
	on("ks.custom_remove", function()
		if cindex then run("python3", { TOOL, "custom-remove", tostring(cindex) }, function() load() end) end
		close()
	end)

	-- the keys, while the editor waits for them
	local MOD = { Super_L = "Super", Super_R = "Super", Meta_L = "Alt", Meta_R = "Alt", Control_L = "Ctrl", Control_R = "Ctrl",
		Alt_L = "Alt", Alt_R = "Alt", Shift_L = "Shift", Shift_R = "Shift", ISO_Level3_Shift = "Alt" }
	-- what Shift makes of a key on a US layout, back to the key (GNOME reads the
	-- key's first level: normalize_keyval_and_mask)
	local UNSHIFT = { exclam = "1", at = "2", numbersign = "3", dollar = "4", percent = "5", asciicircum = "6", ampersand = "7",
		asterisk = "8", parenleft = "9", parenright = "0", underscore = "minus", plus = "equal", braceleft = "bracketleft",
		braceright = "bracketright", colon = "semicolon", quotedbl = "apostrophe", less = "comma", greater = "period",
		question = "slash", bar = "backslash", asciitilde = "grave", ISO_Left_Tab = "Tab" }
	on("key_up", function(name)
		if MOD[name] then held[MOD[name]] = nil end
		if not waiting and not any_held() then give_back() end
	end)
	on("key_down", function(name)
		if not waiting then return end
		if MOD[name] then held[MOD[name]] = true; return end
		local key = UNSHIFT[name] or name
		if #key == 1 then key = key:lower() end
		local nomods = not (held.Super or held.Ctrl or held.Alt or held.Shift)
		local custom = (fact["ks.ed"] or 0) >= 2
		if nomods and key == "Escape" then
			if custom then hold(false); fact["ks.pg"] = 2 else close() end
			return
		end
		if nomods and key == "BackSpace" then
			hold(false)
			combo = ""
			if custom then
				text["ks.ckeys"] = tr("Disabled"); fact["ks.dirty"] = true; fact["ks.pg"] = 2; custom_ok()
			else
				fact["ks.off"] = true; text["ks.conflict"] = ""; fact["ks.ok"] = true; fact["ks.pg"] = 1
			end
			return
		end
		local parts = {}
		for _, m in ipairs({ "Super", "Ctrl", "Alt", "Shift" }) do if held[m] then parts[#parts + 1] = m end end
		parts[#parts + 1] = key
		local c = table.concat(parts, "+")
		local args = { TOOL, "check", c }
		if editing then args[#args + 1] = editing end
		run("python3", args, function(out, code)
			if code ~= 0 or not waiting then return end
			local ok, r = pcall(json.decode, out or "")
			if not ok or type(r) ~= "table" or not r.valid then return end -- GNOME keeps waiting
			hold(false)
			combo = r.file
			text["ks.conflict"] = (r.used_by and r.used_by ~= "")
				and ("This key combination is already being used for “" .. r.used_by .. "”. This shortcut will be disabled.") or ""
			if custom then
				text["ks.ckeys"] = r.label; fact["ks.dirty"] = true; fact["ks.pg"] = 2; custom_ok()
			else
				caps(r.label); fact["ks.off"] = false; fact["ks.ok"] = true; fact["ks.pg"] = 1
			end
		end)
	end)
end
