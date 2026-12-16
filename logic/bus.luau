-- What one logic file writes is not told to the others: on("fact:…") hears
-- the scene's changes and Settings' (`say`), not the logic's own. So instead
-- of looking every second or two, a reader says what it follows with
-- bus.heard({ "fact:accent", "text:wall.path", … }, f) and a logic file that
-- writes one of those says so with bus.changed("text:wall.path"). f is called
-- once, 50 ms after the last of a burst (a theme writes forty facts at once).
-- One for the whole logic: session.luau's and Flamingo Lite's (logic/litemain.luau).
local bus = {}
local hear = {}
function bus.heard(names, f)
	local pending = false
	local function soon()
		if pending then return end
		pending = true
		after(50, function() pending = false; f() end)
	end
	for _, n in ipairs(names) do
		hear[n] = hear[n] or {}
		table.insert(hear[n], soon)
		if n:find(":", 1, true) then on(n, soon) end     -- (a name without one is the logic's own: "badges")
	end
end
function bus.changed(n)
	for _, g in ipairs(hear[n] or {}) do g() end
end
return bus
