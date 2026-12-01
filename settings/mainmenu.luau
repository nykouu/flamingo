-- Flamingo Settings' main menu: Help (F1). cc-application.c opens
-- help:gnome-help/prefs; yelp shows it where it is installed, and without it
-- the same page of GNOME's help on the web.
return function()
	on("mm.help", function()
		run("sh", { "-c", "if command -v yelp >/dev/null 2>&1 && [ -d /usr/share/help/C/gnome-help ]; then exec yelp help:gnome-help/prefs; "
			.. "else exec xdg-open https://help.gnome.org/gnome-help/prefs.html; fi" }, function(out, code)
			if code ~= 0 then log("help:", out) end
		end)
	end)
end
