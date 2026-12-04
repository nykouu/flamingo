-- The style change's screen transition (parts/wm/transition.plm): a picture
-- of the screen, taken with grim (wlr-screencopy) when something is about to
-- change the style (sty.cap), then sty.ready for the scene to lay it over
-- everything. Without grim, or when it fails, sty.ready still comes, with
-- sty.ok false: the change then happens as before, without the fade.
return function()
	local RUN = sys.ask("env", "XDG_RUNTIME_DIR") or "/tmp"
	local OUT = RUN .. "/flamingo-transition.jpg"
	local CAP = "import subprocess,sys\ntry:\n    sys.exit(subprocess.call(['grim','-t','jpeg','-q','85',sys.argv[1]]))\nexcept OSError:\n    sys.exit(1)"
	local busy, n = false, 0
	-- faded: let the picture go, so the next one never shows this one first
	on("sty.done", function() text["sty.pic"] = "" end)
	on("sty.cap", function()
		if busy then return end
		busy = true
		run("python3", { "-c", CAP, OUT }, function(_, code)
			busy = false
			n = n + 1
			fact["sty.ok"] = code == 0
			if code == 0 then
				text["sty.pic"] = OUT .. "?" .. n
				fact["sty.pre"] = true              -- loaded, drawn all but invisible
			end
			-- (time for the picture to load before it is shown: shown at
			-- once, the last one flashed for a frame)
			after(code == 0 and 120 or 0, function()
				emit("sty.ready")
				fact["sty.pre"] = false
			end)
		end)
	end)
end
