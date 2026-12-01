-- While Flamingo Settings waits for a new shortcut, keys.conf is set aside so
-- pleamar-wm catches no key (GNOME inhibits the system's shortcuts the same
-- way: keyboard-shortcuts-inhibit, which a pleamar window cannot ask for).
-- Settings says it is waiting (fact ks.hold) and that it is still there
-- (text ks.beat, each second). If it stops —closed, crashed—, or the shell
-- starts and finds keys.conf still set aside, it is put back here.
return function()
	local home = sys.ask("env", "HOME") or ""
	local TOOL = home .. "/.config/pleamar/wm/tools/keys-conf.py"
	local last = 0
	local t = 0
	local function release()
		fact["ks.hold"] = false
		run("python3", { TOOL, "release" }, function() end)
	end
	release() -- at start: a keys.conf left aside comes back (nothing, if none was)
	on("text:ks.beat", function() last = t end)
	on("fact:ks.hold", function(v) if v then last = t end end)
	every(1000, function()
		t = t + 1
		if fact["ks.hold"] == true and t - last > 3 then release() end
	end)
end
