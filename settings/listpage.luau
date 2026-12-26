-- Flamingo Settings: the list pages' logic (settings/listpage.plm). A panel
-- describes its page as rows; this lays them out (in counts), publishes
-- them, and sends the presses to the row's own functions:
--   kind 0 switch / 1 list row / 2 scale / 3 button / 4 entry / 5 expander /
--   6 drop-down; fields: title, sub, label, on, val, lo, hi, icon (number),
--   pic (a picture's path; round = true for a user's), sens, red, link, group (a new group starts),
--   head, desc (its title and description), act() for a press, set(f) for a
--   scale, choices (names) with cur and pick(k) for a drop-down.
local LP = {}
-- What a panel says, in the user's language (the scene's `translations`,
-- lang/*.plm): names that are not in them (a device's, a user's) stay as they are.
local function T(x)
	if type(x) ~= "string" or x == "" then return x end
	local ok, v = pcall(tr, x)
	return ok and v or x
end
local rows = {}
local entry = nil

local function layout(list)
	local out, groups = {}, {}
	local c = { nb = 0, n58 = 0, nsc = 0, ng = 0, nh = 0, nd = 0, nx = 0 }
	local function snap() return { nb = c.nb, n58 = c.n58, nsc = c.nsc, ng = c.ng, nh = c.nh, nd = c.nd, nx = c.nx } end
	local g = nil
	for i, r in ipairs(list) do
		if r.group or i == 1 then
			if g then g.e = snap(); groups[#groups + 1] = g; c.ng = c.ng + 1 end
			g = { head = T(r.head or ""), desc = T(r.desc or ""), bare = r.bare == true }
			g.h = snap()
			if (r.head or "") ~= "" then c.nh = c.nh + 1 end
			-- a description's lines (about 95 characters a line at 600 px)
			local dl = g.desc ~= "" and math.ceil((utf8.len(g.desc) or #g.desc) / 95) or 0
			g.dl = dl
			c.nd = c.nd + dl
			g.s = snap()
		end
		local s = snap()
		local tall = (r.sub or "") ~= "" or r.kind == 4 or r.kind == 9
		local o = { kind = r.kind, tall = tall, title = T(r.title or ""), sub = T(r.sub or ""), label = T(r.label or ""), on = r.on == true,
			val = r.val or 0, dflt = r.dflt or -1, lo = T(r.lo or ""), hi = T(r.hi or ""), icon = r.icon or -1, sens = r.sens ~= false,
			red = r.red == true, link = r.link == true, has_pic = (r.pic or "") ~= "", round = r.round == true, pic = r.pic or "",
			ns = r.segs and #r.segs or 2, s2 = T(r.segs and r.segs[3] or ""), s3 = T(r.segs and r.segs[4] or ""), s4 = T(r.segs and r.segs[5] or ""),
			hh = r.height or 0, ta = r.ta or "", tb = r.tb or "", tc = r.tc or "", td = r.td or "",
			nb = s.nb, n58 = s.n58, nsc = s.nsc, ng = s.ng, nh = s.nh, nd = s.nd, nx = s.nx, last = false }
		if r.segs then o.lo = T(r.segs[1] or ""); o.hi = T(r.segs[2] or "") end
		if r.height then c.nx = c.nx + r.height
		elseif r.kind == 2 then c.nsc = c.nsc + 1 elseif tall then c.n58 = c.n58 + 1 else c.nb = c.nb + 1 end
		out[#out + 1] = o
		local nxt = list[i + 1]
		if not nxt or nxt.group then o.last = true end
	end
	if g then g.e = snap(); groups[#groups + 1] = g; c.ng = c.ng + 1 end
	local gm = {}
	for i, x in ipairs(groups) do
		gm[i] = { head = x.head, desc = x.desc, has_desc = x.desc ~= "", dl = x.dl or 0,
			hb = x.h.nb, h58 = x.h.n58, hsc = x.h.nsc, hg = x.h.ng, hh = x.h.nh, hd = x.h.nd,
			sb = x.s.nb, s58 = x.s.n58, ssc = x.s.nsc, sg = x.s.ng, sh = x.s.nh, sd = x.s.nd,
			eb = x.e.nb, e58 = x.e.n58, esc = x.e.nsc, hx = x.h.nx, sx = x.s.nx, ex = x.e.nx, bare = x.bare }
	end
	return out, gm, c
end

-- the page: its rows and its description ("" for none)
function LP.publish(list, desc)
	rows = list
	local out, groups, c = layout(list)
	model["lprows"] = out
	model["lpgrps"] = groups
	text["lp.desc"] = T(desc or "")
	fact["lp.has_desc"] = (desc or "") ~= ""
	fact["lp.e_nb"] = c.nb
	fact["lp.e_n58"] = c.n58
	fact["lp.e_nsc"] = c.nsc
	fact["lp.e_ng"] = math.max(c.ng - 1, 0)
	fact["lp.e_nh"] = c.nh
	fact["lp.e_nd"] = c.nd
	fact["lp.e_nx"] = c.nx
	-- the entry row (the first of kind 4): where it is, and its text
	entry = nil
	for i, r in ipairs(list) do
		if r.kind == 4 then
			entry = r
			local o = out[i]
			fact["lp.en_nb"] = o.nb; fact["lp.en_n58"] = o.n58; fact["lp.en_nsc"] = o.nsc
			fact["lp.en_ng"] = o.ng; fact["lp.en_nh"] = o.nh; fact["lp.en_nd"] = o.nd; fact["lp.en_nx"] = o.nx
			if r.text ~= nil then text["lp.test"] = r.text end
			break
		end
	end
	fact["lp.has_entry"] = entry ~= nil
	fact["lp.dirty"] = false
end

local started = false
function LP.start()
	if started then return end
	started = true
	on("lp.row", function(i)
		local r = rows[(tonumber(i) or -1) + 1]
		if r and r.act then r.act() end
	end)
	on("lp.scale", function(x)
		x = tonumber(x) or 0
		local r = rows[math.floor(x / 1000) + 1]
		if r and r.set then r.set((x % 1000) / 999) end
	end)
	on("lp.open", function(i)
		local r = rows[(tonumber(i) or -1) + 1]
		if not r or not r.choices then return end
		local list = {}
		for k, name in ipairs(r.choices) do list[k] = { name = T(name), cur = (k - 1) == r.cur } end
		model["lpchoices"] = list
	end)
	on("text:lp.test", function(t)
		fact["lp.dirty"] = entry ~= nil and entry.apply ~= nil and (t or "") ~= (entry.text or "")
	end)
	on("lp.apply", function()
		if entry and entry.apply and fact["lp.dirty"] then
			local t = text["lp.test"] or ""
			entry.text = t
			fact["lp.dirty"] = false
			entry.apply(t)
		end
	end)
	on("lp.ban_press", function() if LP.on_banner then LP.on_banner() end end)
	on("lp.seg", function(x)
		x = tonumber(x) or 0
		local r = rows[math.floor(x / 8) + 1]
		if r and r.seg then r.seg(x % 8) end
	end)
	on("lp.pick", function(x)
		x = tonumber(x) or 0
		local r = rows[math.floor(x / 100) + 1]
		if r and r.pick then r.pick(x % 100) end
	end)
end

return LP
