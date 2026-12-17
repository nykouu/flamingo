-- The batteries of what is worn and held: headphones and earbuds (BlueZ's,
-- through pleamar's bluetooth service) and game controllers (the kernel's:
-- tools/device-battery.py; BlueZ's where only that has one). At most two, the
-- headphones first. parts/system.plm says where they show: in the battery's
-- place on a computer without one, in Quick Settings beside it on a laptop.
-- quicksettings.luau hands over the bluetooth service's devices: it listens
-- to it already.
local M = {}
local KIND = { ["audio-headphones"] = 1, ["audio-headset"] = 2, ["input-gaming"] = 3 }
local blue, pads = {}, {}

local function show()
	local list, seen = {}, {}
	for _, d in ipairs(blue) do
		local k = KIND[d.icon or ""]
		local b = tonumber(d.battery) or -1
		if d.connected and k and k < 3 and b >= 0 then
			list[#list + 1] = { k = k, p = b * 100, c = false, name = d.name or "" }
		end
	end
	for _, p in ipairs(pads) do
		seen[p.id] = true
		list[#list + 1] = { k = 3, p = p.percent, c = p.charging == true, name = p.name or "" }
	end
	for _, d in ipairs(blue) do
		local b = tonumber(d.battery) or -1
		if d.connected and KIND[d.icon or ""] == 3 and b >= 0 and not seen[string.upper(d.address or "")] then
			list[#list + 1] = { k = 3, p = b * 100, c = false, name = d.name or "" }
		end
	end
	for i = 0, 1 do
		local d = list[i + 1]
		if d then
			fact["bd.k." .. i] = d.k
			fact["bd.p." .. i] = math.floor(math.clamp(d.p, 0, 100) + 0.5)
			fact["bd.c." .. i] = d.c
			text["bd.name." .. i] = d.name
		end
	end
	fact["bd.n"] = math.min(#list, 2)
end

function M.bluetooth(devices)
	blue = devices or {}
	show()
end

function M.start()
	local home = sys.ask("env", "HOME") or ""
	local tries = 0
	local function watch()
		local ok = pcall(spawn, "python3", { home .. "/.config/pleamar/wm/tools/device-battery.py" }, function(line)
			local okj, v = pcall(json.decode, line or "")
			if okj and type(v) == "table" then pads = v; show() end
		end, function()
			pads = {}
			show()
			tries = tries + 1
			if tries <= 5 then after(10000 * tries, watch) end
		end)
		if not ok then log("device-battery did not start") end
	end
	watch()
end

return M
