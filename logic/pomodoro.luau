-- Quick Settings' Pomodoro (parts/quicksettings/quicksettings.plm): focus
-- turns and breaks, one after the other. On, it counts down; each fourth
-- break is a long one. When a turn ends: a notification and the theme's
-- "complete" sound, and the next turn starts. Off, it stops and starts over.
-- The lengths, in minutes: settings.conf pomo_work (25), pomo_break (5),
-- pomo_long (15).
return function()
	local home = sys.ask("env", "HOME") or ""
	local CONF = home .. "/.config/pleamar/wm/tools/flamingo-conf.py"
	local SOUND = home .. "/.config/pleamar/wm/tools/sound-path.py"
	local len = { work = 25, ["break"] = 5, long = 15 }
	local NAME = { work = "Focus", ["break"] = "Break", long = "Long Break" }
	local phase, left, done, tick = "work", 0, 0, nil

	local function mmss(s)
		return string.format("%d:%02d", math.floor(s / 60), s % 60)
	end
	local function show()
		if fact["pom.on"] == true then
			text["pom.sub"] = NAME[phase] .. " · " .. mmss(left)
		else
			text["pom.sub"] = string.format("%d min", len.work)
		end
	end
	run("python3", { CONF, "get-all" }, function(out, code)
		if code ~= 0 then return end
		for k, v in (out or ""):gmatch("pomo_(%w+)=([^\n]*)") do
			local n = tonumber(v)
			if n and n > 0 then
				if k == "work" then len.work = n elseif k == "break" then len["break"] = n elseif k == "long" then len.long = n end
			end
		end
		show()
	end)

	local function ding(title, body)
		run("python3", { home .. "/.config/pleamar/wm/tools/notify.py", "Pomodoro", "alarm-symbolic", title, body }, function() end)
		run("python3", { SOUND, "complete" }, function(out)
			local f = (out or ""):match("[^\n]+")
			if f then run("paplay", { "--property=media.role=event", "--client-name=Flamingo", f }, function() end) end
		end)
	end
	local function start(p)
		phase = p
		left = math.floor(len[p] * 60)
		show()
	end
	local function step()
		left = left - 1
		if left > 0 then show(); return end
		if phase == "work" then
			done = done + 1
			local p = (done % 4 == 0) and "long" or "break"
			ding("Time for a break", string.format("%d min %s.", len[p], p == "long" and "long break" or "break"))
			start(p)
		else
			ding("Back to work", string.format("%d min of focus.", len.work))
			start("work")
		end
	end

	on("qs.pom_toggle", function()
		local on_ = not (fact["pom.on"] == true)
		fact["pom.on"] = on_
		if tick then cancel(tick); tick = nil end
		if on_ then
			done = 0
			start("work")
			tick = every(1000, step)
		else
			show()
		end
	end)
	show()
end
