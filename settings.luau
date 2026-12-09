-- Flamingo Settings' logic. Reads and writes GNOME's settings (gsettings) and
-- tells the running shell (`say wm …`) so it changes at once.
require("settings/appearance")()
require("settings/panels")()
require("settings/devices")()
require("settings/shellprefs")()
require("settings/shortcuts")()
require("settings/network")()
require("settings/apps")()
require("settings/search")()
require("settings/accounts")()
require("settings/access")()
require("settings/privacy")()
require("settings/systempanel")()
require("settings/displays")()
require("settings/find")()
require("settings/mainmenu")()
-- (KDE's session: Flamingo Plasma, where Settings rounds its own corners)
do
	local d = string.upper(sys.ask("env", "XDG_CURRENT_DESKTOP") or "")
	if d:find("KDE", 1, true) or (sys.ask("env", "KDE_FULL_SESSION") or "") ~= "" then fact["st.round"] = true end
end
-- Opened on a panel (Quick Settings: the battery, Wi-Fi and Bluetooth Settings)
do
	local p = tonumber(sys.ask("env", "FLAMINGO_SETTINGS_PANEL") or "")
	if p and p >= 0 and p <= 16 then fact["st.page"] = p end
end
