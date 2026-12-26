-- Flamingo Settings: the sidebar's search (gnome-control-center 51:
-- shell/cc-panel-list.c filter_func and search_sort_function). Each panel's
-- name, description and keywords are its .desktop file's (Name, Comment,
-- Keywords). A panel matches when every word of the query is the start of
-- one of its keywords, or is inside its name or its description (case and
-- accents aside); they are listed by where the query starts in the name
-- (those without it last), then in the sidebar's order.
local PANELS = {
	{ k = 0, name = "Wi-Fi", desc = "Control how you connect to Wi-Fi networks",
		kw = "Network;Wireless;Wi-Fi;Wifi;IP;LAN;Broadband;DNS;Hotspot;" },
	{ k = 10, name = "Network", desc = "Control how you connect to the Internet",
		kw = "Network;IP;LAN;Proxy;WAN;Broadband;Modem;Bluetooth;vpn;DNS;" },
	{ k = 1, name = "Bluetooth", desc = "Turn Bluetooth on and off and connect your devices",
		kw = "share;sharing;bluetooth;obex;" },
	{ k = 15, name = "Displays", desc = "Use Night Light and choose how to use connected monitors and projectors",
		kw = "Panel;Projector;xrandr;Screen;Resolution;Refresh;Monitor;Night;Light;Blue;redshift;color;sunset;sunrise;" },
	{ k = 2, name = "Sound", desc = "Change sound levels, inputs, outputs, and alert sounds",
		kw = "Card;Microphone;Volume;Fade;Balance;Bluetooth;Headset;Audio;Output;Input;" },
	{ k = 3, name = "Power", desc = "View your battery status and change power saving settings",
		kw = "Power;Sleep;Suspend;Hibernate;Battery;Brightness;Dim;Blank;Monitor;DPMS;Idle;Energy;" },
	{ k = 4, name = "Multitasking", desc = "Manage preferences for productivity and multitasking",
		kw = "Multitasking;Multitask;Productivity;Customize;Desktop;Hot;Corner;Workspaces;Monitor;" },
	{ k = 5, name = "Appearance", desc = "Change your background image or the UI colors",
		kw = "Background;Wallpaper;Screen;Desktop;Style;Light;Dark;Appearance;" },
	{ k = 11, name = "Apps", desc = "Control various app permissions and settings",
		kw = "application;flatpak;permission;setting;default;preferred;media;autorun;cd;dvd;usb;audio;video;disc;removable;device;system;" },
	{ k = 6, name = "Notifications", desc = "Control which notifications are displayed and what they show",
		kw = "Notifications;Banner;Message;Tray;Popup;" },
	{ k = 12, name = "Search", desc = "Control which apps show search results in the Activities Overview",
		kw = "Search;Find;Index;Hide;Privacy;Results;" },
	{ k = 16, name = "Online Accounts", desc = "Connect to your online accounts and decide what to use them for",
		kw = "Google;Facebook;Twitter;Yahoo;Web;Online;Chat;Calendar;Mail;Contact;ownCloud;Kerberos;IMAP;SMTP;Pocket;ReadItLater;Microsoft;Exchange;Nextcloud;WebDAV;CalDAV;CardDAV;" },
	{ k = 7, name = "Mouse & Touchpad", desc = "Change your mouse or touchpad sensitivity and select right or left-handed",
		kw = "Trackpad;Pointer;Click;Tap;Double;Button;Trackball;Scroll;" },
	{ k = 8, name = "Keyboard", desc = "Change keyboard shortcuts and set your typing preferences, keyboard layouts and input sources",
		kw = "Shortcut;Workspace;Window;Resize;Zoom;Contrast;Input;Source;Lock;Volume;Hotkey;Compose;Character;" },
	{ k = 13, name = "Accessibility", desc = "Make it easier to see, hear, type, point and click",
		kw = "Keyboard;Mouse;a11y;Accessibility;Universal;Access;Contrast;Cursor;Sound;Zoom;Screen;Reader;big;high;large;text;font;size;AccessX;Sticky;Keys;Slow;Bounce;Mouse;Double;click;Delay;Speed;Assist;Repeat;Blink;Pointer;find;locate;visual;hearing;audio;typing;animations;overamplification;magnify;magnifier;magnification;" },
	{ k = 14, name = "Privacy & Security", desc = "Control access to your data and hardware, device security",
		kw = "Privacy;Screen;Lock;Private;Usage;Recent;History;Files;Temporary;Tmp;Trash;Purge;Retain;Diagnostics;Crash;Location;Gps;Camera;Photos;Video;Webcam;Recording;Security;Firmware;Thunderbolt;" },
	{ k = 9, name = "System", desc = "Language and time settings, system information",
		kw = "device;system;information;details;hostname;memory;processor;version;software;operating;os;model;language;region;country;formats;numbers;units;clock;timezone;date;location;remote;desktop;rdp;vnc;ssh;" },
}

-- cc_util_normalize_casefold_and_unaccent: lower case, the common accents off
local ACCENTS = {
	["á"] = "a", ["à"] = "a", ["â"] = "a", ["ä"] = "a", ["ã"] = "a", ["å"] = "a",
	["é"] = "e", ["è"] = "e", ["ê"] = "e", ["ë"] = "e",
	["í"] = "i", ["ì"] = "i", ["î"] = "i", ["ï"] = "i",
	["ó"] = "o", ["ò"] = "o", ["ô"] = "o", ["ö"] = "o", ["õ"] = "o",
	["ú"] = "u", ["ù"] = "u", ["û"] = "u", ["ü"] = "u", ["ñ"] = "n", ["ç"] = "c",
}
local function norm(s)
	s = (s or ""):lower()
	for a, b in pairs(ACCENTS) do s = s:gsub(a, b) end
	return (s:gsub("^%s+", ""):gsub("%s+$", ""))
end

for _, p in ipairs(PANELS) do
	p.nname, p.ndesc, p.keys = norm(p.name), norm(p.desc), {}
	for w in p.kw:gmatch("[^;]+") do p.keys[#p.keys + 1] = norm(w) end
end

return function()
	local found = {}
	local lite = false
	require("settings/edition").lite(function(v) lite = v end)
	local function search(q)
		local query = norm(q)
		fact["st.qon"] = query ~= ""
		local words = {}
		for w in query:gmatch("%S+") do words[#words + 1] = w end
		found = {}
		for order, p in ipairs(PANELS) do
			-- (not in Flamingo Lite's sidebar: settings/frame.plm)
			local ok = not (lite and (p.k == 15 or p.k == 4 or p.k == 7 or p.k == 8))
			for _, w in ipairs(ok and words or {}) do
				local m = false
				for _, k in ipairs(p.keys) do
					if k:sub(1, #w) == w then m = true; break end
				end
				if not m then m = p.nname:find(w, 1, true) ~= nil or p.ndesc:find(w, 1, true) ~= nil end
				-- (and as it is said in the user's language)
				if not m then m = norm(tr(p.name)):find(w, 1, true) ~= nil or norm(tr(p.desc)):find(w, 1, true) ~= nil end
				if not m then ok = false; break end
			end
			if ok and #words > 0 then
				local at = p.nname:find(query, 1, true)
				found[#found + 1] = { p = p, dist = at or 1e9, order = order }
			end
		end
		table.sort(found, function(a, b)
			if a.dist ~= b.dist then return a.dist < b.dist end
			return a.order < b.order
		end)
		local rows = {}
		for i, f in ipairs(found) do rows[i] = { k = f.p.k, name = tr(f.p.name), desc = tr(f.p.desc) } end
		model["stfound"] = rows
	end
	on("text:st.q", search)
	on("st.find_first", function()
		if found[1] then fact["st.page"] = found[1].p.k end
	end)
end
