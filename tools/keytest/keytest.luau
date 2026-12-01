local home = sys.ask("env", "HOME") or ""
local OUT = home .. "/.config/pleamar/shells/flamingo/.status/keytest.txt"
local seen = {}
local function write(line)
	run("python3", { "-c", "import sys; open(sys.argv[1],'a').write(sys.argv[2]+'\\n')", OUT, line }, function() end)
end
write("---- key test started")
on("key_down", function(name)
	text["kt.last"] = name
	seen[#seen + 1] = name
	if #seen > 8 then table.remove(seen, 1) end
	text["kt.all"] = table.concat(seen, "  ")
	write("down " .. tostring(name))
end)
