# pleamar 0.8: what changed since 0.7.31, and what Flamingo can do with it

Written 2026-12-04, with pleamar 0.8.3 (language 0.15) and pleamar-wm 0.6.42
installed. Flamingo was built against 0.7.31 (language 0.9). Sources: the
release notes of 0.8.0, 0.8.2 and 0.8.3 (0.8.1's could not be read), pleamar's
git history, and the 0.8.3 reference in docs/pleamar/. What was checked on
this machine says so; the rest is from the notes and the reference.

## 1. What changed since 0.7.31

### Language (0.9 → 0.15)

Older scenes still load: each version only adds. New:

- **Sleeping pages:** `include "x.plm" while cond [keep 30s | keep forever]`.
  While the condition is false the page is not drawn, its zones catch
  nothing, its rules are not read and its `follow`s wait. Its props, zones,
  lets, measures and components are its own and cannot be named from
  outside; its facts, texts, models and events stay the scene's. Today a
  page is only put to sleep, never freed (pleamar#153), so it saves work per
  frame, not memory.
- **Several scenes in one program:** `import scene "bar.plm" as Bar`,
  `uses scene`; events say what they carry and are checked at both ends.
- **Installed scene libraries:** `import "lib:name/file" version "1.2"`
  (language 0.11).
- **Self-drawn windows:** `minimize self`, `self.maximized`, `on double`
  (0.12); `min_size:` for a `kind: window` surface.
- **`zoom:`** on a surface (0.13): everything drawn bigger and laid out
  again (sharp text, not a stretched picture), live from a fact, with no
  reload.
- **`hints`** (0.14): walking a group's zones by typed letter chords.
- **Live pictures:** `image cam = stream "cam"` fed by another program, a
  camera or a monitor; `hosts:` in permissions (0.15).
- **Program widgets on the desktop:** `windows win max 16 desk N`: a
  program's bottom-level layer surface comes to the scene as a window slot,
  drawn where the scene likes (needs pleamar-wm with the desk slots, which
  0.6.42 turns on by itself).
- **`screens: each in lst`:** a named surface copied only onto the monitors a
  list names.
- **`win.dnd`:** 1 while a program drags something (spring-loading).
- **Idle pace:** `input.idle` (seconds since the scene was last touched) and
  `rate: 165, 30 while input.idle > 2`.
- Markdown as GitHub's (tables, task boxes, links, `code_block:`); popups
  from popups.
- **Refused now** (they loaded silently before): a model called `screens`, a
  `z:` group inside a `for` over a model, a `surface` inside a `repeat`.

### Services

- **`video`** (0.8.2): a video file played inside the scene as an image
  (clip, round, fade, glass), sound through the scene's mixer, exact seeks,
  speed, loop, audio and subtitle tracks; decoded at the size it is drawn
  (CUDA, VA-API or CPU, through ffmpeg). Local files only; one video per
  program (a second `open` replaces the first). No work while paused.
- **`camera`, `screen`, `microphone`**: live capture. While a scene
  captures, pleamar draws its own pill in the corner, which the scene cannot
  cover or hide.
- **AT-SPI:** screen readers (Orca) read the same tree agents do: every
  zone's `label:`, `role:`, `value:`.

### Limits, speed and memory

- **No property ceiling.** Properties, facts, texts, images, events, zones,
  gestures, shaders and z groups have 32-bit ids (commit c4581eb, first in
  0.8.0-exp.1, in every 0.8 release; never in 0.7.x).
- A large scene uses about a third of the memory; an instruction takes 400
  bytes instead of 1440; reading a scene is about a fifth faster; a cold
  start to the first frame about 2.5 times faster. Unused video memory is
  released; closed surfaces keep no frames.
- **The compositor's glass capture no longer leaks** (#165): one report went
  from 8.8 GB to 128 MB on 0.7.31. Flamingo's glass (windows, Blur Shell, the
  lock screen) was the biggest user.
- Effects a graphics card rejects are turned off instead of failing.
- 0.8.3: a scene swapped back to is not compiled again (`PLEAMAR_SCENES_KEPT`,
  2 by default); files changed mid-read are read again; logic saved with its
  scene waits for the scene however long it compiles (before: 2 s at most);
  the logic hears `on("shown")` once the scene is on screen, at start and
  after each reload.

### Behaviour fixes

- Per monitor now: hover, drag, `let`s, `hints` (#180, #182, #178).
- **A `let` read inside a monitor copy is that copy's own** (#182,
  0.8.0-exp.75). This fixed real multi-monitor bugs, and it is also what
  slowed Flamingo's compile (§2).
- Nested lists with `view:`: the innermost list that can still move takes
  the wheel; the outer one only after it reaches its end and the wheel
  pauses 300 ms. Of two lists at the same depth, the one drawn on top. A
  scene's own `on scroll` rules fire as before.
- After a suspend, a press is heard once (#173). Return in a focused field is
  a key again for `key_down` and `held` (#179). The lock screen shows on every
  monitor and survives monitors waking one at a time (#171). Programs
  launched from the shell get their own systemd scope (#168). The tray
  brings back a hidden window.

## 2. What it already meant for Flamingo (done 2026-12-04)

- **Login stayed black on 0.8.3.** With `screens: each max 4`, the shell did
  not finish compiling (`pleamar --check`: still running after 60 s with
  three or four copies; two took 23 to 43 s). Now `max 1` in session.plm
  (0.3 to 0.65 s; the login's first frame at about 4.3 s): a second monitor
  gets no shell until pleamar fixes it. Details and the fix to wait for:
  docs/pleamar-workarounds.md.
- **Settings' search page** has a `z:` group inside a `for` over a model
  (settings/search.plm). 0.8 only refuses one with something drawn beside
  it; this one is the loop's whole body (its `let`s draw nothing), and
  settings.plm checks clean on 0.8.3. Nothing to fix.
- The installer runs `cargo build --quiet`: after its first warning it says
  nothing for about five minutes while pleamar-wm compiles. That looks like a
  hang and was interrupted twice before 0.8.3 went in.

## 3. Improvements, most worth it first

1. **Not done: waiting for pleamar.** **Four monitor copies again.** Cut Flamingo's chains of lets, starting
   with the Quick Settings tiles' places (`qs.k_* / j_*`: each of 15 tiles
   sums over the other 14, twice), worked out by `sort` (reference: "Sorting")
   or set by logic/qsmore.luau as facts. Measure each copy count with
   `--check`; report the per-copy let cost upstream with these numbers.
   *2026-12-04:* the cost is in the compiler, not in how long Flamingo's
   chains are: each `follow` in a copy after the first runs `twin_bound`,
   which goes over every big `let` of the whole scene by name. Cutting a
   few percent of Flamingo's lets would not take 23 s down to one; the fix
   (a map from each property to the lets that read it, looked up by id) is
   upstream's, written in docs/pleamar-workarounds.md.
2. **Measured, not worth it (2026-12-04).** **Sleeping pages for what is closed most of the time:** Quick Settings,
   the date menu, the start menu, the screenshot / colour picker tool, Quick
   Search, the end-session, polkit and run dialogs, the app grid. Less work
   per frame; to measure whether it also shortens the compile and the
   per-copy cost. A page's fade has to stay in its condition
   (`while menu.open == quick or qs.t > 0.001`), and whatever outside reads
   one of its lets or zones has to go through a fact.
   *Measured:* a closed part already costs nothing to draw (a group at
   opacity 0 or `show: false` is jumped past in one step: gpu.rs
   `compose`), and rules and springs take 0.04 ms a round for the whole
   shell. A page does not shorten the compile either (it is compiled all
   the same). Quick Settings alone has eleven lets the lock screen and the
   top bar read, so the gain is not worth the moving around.
3. **Done for Settings only (2026-12-04).** **Idle pace:** `rate: …, 30 while input.idle > 2` on the shell's surface
   (and Settings'): fewer frames while nobody touches it, without slowing
   animations that run while it is used. Final-phase "optimizing" goal.
   *Done:* Settings has `rate: 480, 30 while input.idle > 2`. Not the
   shell: in pleamar-wm the shell's rounds carry the windows' frames too,
   and `input.idle` would count a game played with the keyboard, or a
   video watched, as nobody using it, and cap them at 30.
4. **Done 2026-12-04.** **Video wallpapers inside the scene** (`video` service) instead of mpv
   through XWayland. It removes: the mpv window and its slots (`wm.wp`,
   `wm.wp2`) and their exclusions (Alt+Tab, focus, the dock), the mpv socket
   pausing (the service does no work while paused), the still frame for the
   blur, the lock screen and Adapt to Theme Colors (glass reads the moving
   picture), and the mpv workaround in pleamar-workarounds.md. Limits: one
   video per program (two monitors with different videos would need the same
   video, or one still), local files only, ffmpeg on the PATH (deploy.md).
5. **Done 2026-12-04.** **Settings as a real GNOME window:** `min_size:` (gnome-control-center's
   smallest size), `on double` on the header bars to maximize,
   `self.maximized` for the right maximize/restore icon, `minimize self` for
   the minimize button.
   *Done:* `min_size: 360, 200` (AdwApplicationWindow's), `decorations:
   none`, `minimize self` and `toggle maximize self`, and the restore icon
   (and its label) while `self.maximized`. For that the window manager now
   says `maximized: wm.maxed.$i` on every window, so GTK and libadwaita
   programs also get their restore button and square corners. A double
   click on its header bars was already the window manager's.
6. **Done for the shell (2026-12-04).** **`on("shown")`:** start the costly work (the app scan, thumbnails, the
   weather, Adapt Applications) once the shell is on screen, and in Settings
   once its window is; the start-up time `pleamar --docs measuring` reports
   should drop. It may also end the headless rule of waiting about 7 s
   before starting Settings.
   *Done:* session.luau starts ten modules once the shell is on screen
   (today, adaptapps, autoupdate, greeter, searchprov, walladapt,
   screenrec, clipboard, pomodoro, screenshot): their python3 runs and
   polls no longer share the CPU with the first frame. Not Settings: it
   can open on any panel, so no panel's logic can wait.
7. **Partly there already.** **Accessibility:** test Orca on the shell (every zone already has a name
   and a `label:`). Accessibility › Large Text could scale the shell with
   `zoom:` as GNOME's text-scaling-factor does (GNOME scales the shell's
   text). Keyboard walking by `hints` is not GNOME's: only as the owner's
   choice.
   *2026-12-04:* Large Text already scales the shell's text, as GNOME's
   text-scaling-factor does (logic/prefs.luau → `ui.text_scale` →
   `font.base`), which is closer to GNOME than `zoom:` (that would scale
   the windows too, the shell being the window manager). Orca is still to
   try on a real session.
8. **Nothing to do.** **Nested lists:** Settings' lists inside scrolling pages (Apps, Sound's
   per-app volume, the time zone list) can lose their own wheel guards.
   The overview's background rule still needs its guard (it is an
   `on scroll`, which fires as before).
   *2026-12-04:* Settings' pages scroll with their own `on scroll` rules,
   not `view:` lists, so they have no wheel guards to drop.
9. **Drags done (2026-12-04); desktop widgets not.** **Desktop and dock:** `windows … desk N` for programs' desktop widgets
   (conky-style layer surfaces) on Flamingo's desktop, under the icons;
   `win.dnd` for GNOME's spring-loading (dragging a file over a dock icon or
   a window raises it).
   *Done, as GNOME 51 does it (overview.js, layout.js,
   workspaceThumbnail.js):* while a program drags something, the hot corner
   toggles the overview; in it, resting 750 ms on a window's preview
   activates that window and hides the overview, and passing over a
   workspace thumbnail goes to that workspace; a drag that ends with the
   overview still shown goes back to the workspace it started from and
   hides it. The dash's icons do nothing with a file in GNOME, so they
   don't here. The drag holds the pointer, so all of it is read from
   `cursor.x` / `cursor.y`. Not yet tried with a real drag.
10. **Live screen picture for the colour picker:** `stream` of the monitor
    instead of grim's still. Probably not: pleamar's capture pill would show
    every time, which GNOME's picker does not do.

Also found on 0.8.3: a long list's rows are made as it grows, and each time
the whole scene is read again (Flamingo: 40 s or more, soon after login);
docs/pleamar-workarounds.md.

## 4. Workarounds to check again on 0.8.3

Each may be gone; test before removing (docs/pleamar-workarounds.md, the
gotchas in CLAUDE.md):

- `network.strength`: the 0.8.3 reference says 0 to 100 again; check what it
  really reports before removing the conversion (parts/system.plm,
  settings/panels.luau).
- The `screen.index == 0` guards on rules that step a value (per-monitor
  hover, drag and lets may change which copy hears what).
- Return in a focused field (#179): the start menu and Quick Search entries.
- Press handling after a suspend (#173).
- The 600 ms logic block and the reload races noted in CLAUDE.md (logic now
  waits for its scene).
- The 7 s wait before starting Settings in headless tests.
- The lock screen on several monitors (#171), headless only (CLAUDE.md's
  lock screen safety).

Still missing in 0.8.3 (not found in its reference): `keys.alt`, right-button
`release`/`drag`, an unwatch, a keyboard layout lock, gamma, pointer
barriers, idle-inhibit state, X11 window ids. Those entries stay.
