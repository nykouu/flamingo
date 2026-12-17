-- Flamingo Settings: which edition of the shell this session has. Flamingo
-- Lite is any desktop that is neither pleamar-wm (Flamingo Desktop) nor
-- Plasma with what the installer sets up for it (Flamingo Plasma: its file
-- of what it changed, plasma.json). There the settings that only pleamar-wm
-- or KWin carries out are left out: the scene reads st.lite, and the list
-- pages ask here, as one logic file's facts are not heard by another's.
local M = {}
local known = nil
local waiting = nil

function M.lite(f)
	if known ~= nil then f(known) return end
	if waiting then waiting[#waiting + 1] = f return end
	waiting = { f }
	run("sh", { "-c", [[
case "$XDG_CURRENT_DESKTOP" in
    *pleamar*|"") exit 1 ;;
    *KDE*) test ! -e "${XDG_CONFIG_HOME:-$HOME/.config}/flamingo/plasma.json" ;;
esac]] }, function(_, code)
		known = code == 0
		local list = waiting
		waiting = nil
		for _, g in ipairs(list) do g(known) end
	end)
end

return M
