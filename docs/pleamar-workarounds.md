# pleamar workarounds

Things Flamingo does around something pleamar or pleamar-wm (0.7.31) can't do
yet. Each entry says what is missing, what Flamingo does instead, where the
workaround lives, and what to change once pleamar has it. The pleamar gotchas
in CLAUDE.md are the language's rules; this file lists what could go away.

## Input

- **Right-button release.** The scene's `release`, `drag` and `.pressed`
  only hear the left button, and in the window manager the logic's
  `mouse.over` / `mouse.right` always read false (checked headless on
  2026-12-03: the old 16 ms poll of `mouse.right` never saw the button, so a
  Super + right-button resize never ended until Super went up). *Workaround:*
  when a resize starts, logic/rightup.luau runs tools/buttons.py, which reads
  the pointing devices directly (EVIOCGKEY, then their events) and answers
  "up" once no button is held; that emits `wm.rup`. It needs the udev rule
  tools/70-flamingo-pointer.rules (docs/deploy.md §12); without it, Super
  let go or the next click end the resize. *Fix:* `release right ZONE` /
  `drag right ZONE`, or a working `mouse.right`; then delete rightup.luau,
  buttons.py and the rule.
- **Alt held.** pleamar-wm reports `keys.super` but not Alt, so the Alt+Tab
  switcher can't know when Alt comes up. *Workaround:* it picks after 500 ms
  without another Tab (parts/wm/switcher.plm). *Fix:* `keys.alt`.
- **Three-finger swipes are only reported once they end.** So the overview
  and the scrolling layout can't follow the fingers 1:1. *Not worked
  around.* *Fix:* gesture updates while the fingers move.
- **Laptop hotkeys outside the keyboard** (the ACPI video bus, WMI
  brightness keys). pleamar-wm only opens keyboards and pointers.
  *Workaround:* tools/hotkeys.py reads them through logind, which needs a
  udev rule (docs/deploy.md). *Fix:* pleamar-wm opening those devices.
- **No way to tell pleamar-wm "catch no keys"** (GNOME's
  keyboard-shortcuts-inhibit), needed while Settings records a shortcut.
  *Workaround:* keys.conf is set aside and put back (tools/keys-conf.py
  hold/release, logic/keyhold.luau). *Fix:* an inhibit request.
- **Reading keys.conf while Super is held loses Super's release.**
  *Workaround:* any write is made to wait for Super to be let go (Super+T,
  the tiling key sets). *Fix:* pleamar-wm keeping modifier state across a
  reload.
- **Headless input quirks.** `key:Super+x` sends no Super_L; `type:` does
  nothing; the wheel is `wheel:-1@t`. Only matters for tests.

## Windows

- **pleamar-wm doesn't say which windows are X11**, nor which X11 window a
  slot holds. *Workaround:* windows are paired with `_NET_CLIENT_LIST` by
  program and title in mapping order (logic/wm.luau, tools/window-icon.py),
  and server-side decorations are decided without knowing. *Fix:* `win.$i.x11`
  and the X window id.
- **A pleamar window can't negotiate client-side decorations.**
  *Workaround:* Flamingo Settings is known by app id (`wm.own`) and the WM
  draws no title bar on it (logic/wm.luau). *Fix:* xdg-decoration for scenes.
- **mpv as a Wayland client is dropped at its first frame** (a zero-size
  wp_viewport sent before the window has a size). No longer Flamingo's
  problem: video wallpapers play in the scene since 2026-12-04 (the `video`
  service). Still true for any other mpv window.
- **No idle inhibitors reported.** *Workaround:* screen blank, the lock and
  suspend are held back while a fullscreen window is on screen
  (parts/lock/curtain.plm, parts/power/power.plm). *Fix:* the
  idle-inhibit state as a fact.
- **The Immersive Workspace is found by its window, not by a workspace id**
  (`win.$i.workspace` renumbers when one before it closes). *Workaround:*
  imm.cur / imm.pools snapshots tell a renumber from a move
  (parts/wm/immersive.plm). *Fix:* a stable workspace id per window (`pool`
  exists; a way to send a window to a pool would let this go).

- **Nothing can be dragged out of pleamar-wm's own scene to a program.**
  `carries:` (a zone dragged out to another program as files) works for a
  pleamar program on any compositor, "not yet from pleamar-wm's own scene"
  (reference, `carries:`), and pleamar-wm 0.6.42 has no server-side drag
  source (nest.rs: no `start_dnd` from the scene). Flamingo's desktop icons
  are in that scene, so a desktop file cannot be dragged into Files, a
  browser or a chat window. (Drops the other way work: `on drop`.)
  *Workaround:* an icon's menu has **Copy** (the file, or the rubber
  band's files, on the clipboard as text/uri-list: tools/desktop-icons.py
  copy) and the desktop's has **Paste** (the clipboard's files copied in,
  or moved when a file manager cut them), as Desktop Icons NG has.
  *Fix:* `carries:` from pleamar-wm's own scene (a server-side drag
  source); then one `carries: "{d.path}"` and `carry_icon:` on each icon's
  zone in parts/background/background.plm. *Other way, if it doesn't
  come:* the icons as a separate pleamar program on the desktop layer
  (`windows … desk N`), which can start drags today.

## Drawing

- **Gamma ramps.** pleamar-wm takes none from the scene. *Workaround:* Night
  Light is a full-screen multiplied box over everything (parts/nightlight.plm).
  *Fix:* scene-driven gamma/CTM; then use GNOME's real colour temperature.
- **Flat glass (`lens: false`) relies on the compositor's blur**, which
  pleamar-wm doesn't do. *Workaround:* Window Effect always uses lens glass,
  and a wallpaper-only mode blurs a picture
  (`lens = image ~/.cache/flamingo/lens.png`, logic/lenswall.luau).
  *Fix:* compositor blur behind windows.
- **Group effects can't nest; a group's `z` can't nest.** *Workaround:*
  effects are spread over sibling groups (ambilight, glass), and draw
  order inside the z-sorted date menu can't be changed (the notification
  stacks' peeking cards are clipped instead of drawn behind).
- **A `measure:` on a text with `width:` reports the width; an `opacity: 0`
  text measures 0.** *Workaround:* invisible unwrapped copies at
  `opacity: 0.003` (windows.plm, datemenu.plm, message.plm).
- **`secret:` can't change while it runs.** *Workaround:* the password
  entries have no "show password" button (parts/modals/netauth.plm).
- **A `text` can't be read in an expression.** *Workaround:* the logic sets a
  companion fact (`ks.has_q`, …).
- **An image `from` a text shows only its first frame.** Animated
  wallpapers are drawn still. *Workaround:* none needed for GIF/WebP; videos
  play through the `video` service. *Fix:* animated images from a text path.
- **A scene's shader can read no file, and `video` has no colour table.**
  *Workaround:* Adapt to Theme Colors on a video wallpaper draws the theme's
  table (12³, from lutgen's .cube) as a 960 × 8 strip along the card's last
  rows, inside a group whose shader (shaders/wall-lut.wgsl) reads it with
  `inside` and shows the row above in its place. The group's box is padded by
  a pixel or two that the surface's edges cut, so the strip is found from the
  surface with `s.origin` (the box's corner: in the shader prelude, not in the
  reference). A clip around the strip would cut entries: the card's clip is
  on the picture only, and the shader rounds the strip rows' corners itself.
  The last 8 rows repeat the row above. *Fix:* a table (or a second picture)
  given to a group's shader, or a `lut:` on an image; then drop the strip.
- **No zone over a 1 × 1 corner** (a zone's top and left edges aren't inside
  it). *Workaround:* the hot corner zone starts at −2, −2
  (parts/wm/hotcorner.plm).
- **No pressure barriers.** *Workaround:* the hot corner fires on reaching
  the corner (GNOME's fallback). *Fix:* pointer barriers.

## Services

- **`network` strength is 0 to 1** (the docs say 0 to 100). *Workaround:*
  converted in parts/system.plm and settings/panels.luau. *Fix:* match the
  docs, then remove the conversion.
- **The battery service says only "charging" or not.** No "fully charged",
  no "on AC". *Workaround:* tools/ac-online.py reads /sys; the
  battery-level-100-charged icon isn't shown. *Fix:* UPower's state and
  on-battery.
- **Brightness can fail without brightnessctl.** *Workaround:* logind's
  SetBrightness through tools/backlight.py (logic/osd.luau).
- **No XKB group lock from the scene.** *Workaround:* the keyboard menu shows
  the layout in use but can't pick one (parts/topbar/indicators.plm).
  *Fix:* a `keyboard.layout` command.
- **A service watched by the logic and also bound in the scene** is heard
  once, empty. *Workaround:* only the logic listens and fills the model.
- **A second `sys.watch` of a service, made later, is never told what is
  there already** (the first watcher of a service is). *Workaround:*
  logic/tv.luau keeps the `apps` list from the start and only builds its
  rows when TV Mode is turned on.
- **A watch can't be stopped.** Once TV Mode has been on, its `gamepad`
  watch stays (it ignores the buttons while off). *Fix:* an unwatch.
- **Logic handlers hear changes only.** *Workaround:* every module reads the
  current values at start (`text[name]`, `fact[name]`).
- **`pleamar --say` from the shell finds only the shell's socket folder.**
  *Workaround:* tools/say-settings.py looks in every
  `$XDG_RUNTIME_DIR/pleamar*`.
- **The thumbnails service in a headless test lists the live desktop's
  windows.** Only matters for tests.
- **The notifications service can't be fed in a headless test** (the live
  shell owns org.freedesktop.Notifications). *Workaround:* `text nt.fake`
  (parts/notifications/banner.plm): a test hands logic/notifications.luau a
  JSON list, which goes through the same path as the service's. *Fix:* a
  headless pleamar-wm with its own notifications (or its own session bus).
- **pleamar-wm's dock can't reorder its pinned programs, and only an item
  already in the dock can be pinned.** (Dragging a pin: the shell's own
  order since 2026-12-16, at the end of this file.) The actions are `dock k pin|unpin`; there is
  no "pin this app id" nor "move item k to j", and session.conf's `dock` line
  is read only at login (checked headless: rewriting it changes nothing).
  So GNOME's dragging from the app grid to pin or off the dash to unpin, and "Pin to Dash" for an app that isn't running
  are missing. *Fix:* `dock pin "app.id" at N`, `dock k to N`, or reading the
  `dock` line again when it changes.
- **The shell compiles too slowly with more than one monitor copy on
  pleamar 0.8** (found 2026-12-04, pleamar 0.8.3). Since 0.8.0-exp.75
  (#182), each copy of a `screens: each` surface after the first gives every
  `let` its own copy, and the compiler's `twin_bound`
  (src/language/compiler.rs) runs at every `follow` in such a copy: it goes
  over *all* the lets computed once (`bound`), building the names of the
  properties each reads as strings (`twin_in`) to see whether the copy has
  its own, and rebuilds those that do. A `let` named in a later copy is
  walked the same way. The cost is follows × lets × what each reads.
  Flamingo has hundreds of follows and thousands of lets: GNOME's window
  layout in parts/overview/layout.plm (6 × 16 nested `repeat`s of lets, about
  100 follows) costs 15 s on its own. Measured `pleamar --check`, pass 2:
  one copy 0.3 s, two copies 23 to 43 s (a black screen that long at every
  login), three or four not done in a minute. *Workaround:*
  `screens: each max 1` in session.plm: a second monitor gets no shell.
  *Fix (pleamar):* index the lets computed once by the properties they read
  (one map from a property to its lets, filled where `bound` is pushed) and
  look a copy's own up by property id, not by name, so a `follow` touches
  only the lets that read it. Then back to `max 4`, after a `--check` with
  four copies. *Or (Flamingo):* far fewer chained lets (the window layout
  worked out some other way); the Quick Settings tiles' places next.
  **2026-12-08, pleamar 0.8.11:** much better. `pleamar --check` with two
  copies 4.0 s, three 13.1 s (Flamingo Lite: 0.2 s and 0.3 s). session.plm is
  now `max 2`; lite.plm `max 4`.
- **A surface's `reserve:` is one number for all its copies** (pleamar
  0.8.11: a plain number, not an expression), so a per-monitor shell surface
  would keep the bar's room on every monitor. *Workaround (lite.plm):* the
  copies keep none; a strip of its own (`surface lres`, `screens: each max 1`,
  nothing drawn) keeps it on the first monitor, and all the others
  are `reserve: -1` (over others' room: layer-shell's exclusive zone −1,
  since 2026-12-16). Not a `margin:` that reads `screen.index`: it is worked
  out once, with the first copy's values, for all of them. *Fix:* `reserve:`
  read per copy.
- **A live reload that adds a surface or changes `screens:`** left the
  wallpaper black on every monitor (Flamingo Lite, 0.8.11) until the shell
  was started again: restart the shell after such a change.
- **A long list's rows are made as it grows, and each time the whole scene is
  read again** (pleamar 0.8: "more rows made (applist 96): read again in
  43382 ms"), in the background, once the app grid's list passes 48 apps.
  With two monitor copies that was 40 s or more; with one (the entry above)
  it costs what a compile costs, well under a second. `PLEAMAR_ROWS=all` in
  the session's environment makes every row at first instead.
- **No PackageKit service.** *Workaround:* System Update runs its own script
  (tools/system-update.sh, tools/auto-update.py) per package manager, and
  the end-session dialog's offline-update parts stay hidden.

## Session and GPUs

- **pleamar-wm draws with the integrated card** even when the screen is on
  another one (an ASUS MUX in discrete mode: eDP-1 on the NVIDIA card,
  drawing on Intel's; a desktop with its monitors on a GeForce and a Ryzen's
  own graphics beside it, 0.8.11): the monitors are those of the `boot_vga`
  card (src/session.rs, smithay's `primary_gpu`), the drawing is on wgpu's
  LowPower one (pleamar's src/gpu.rs, `asked_card`). The screen refuses the
  buffer ("the card did not make a buffer of 2560×1440: Invalid argument",
  earlier "the monitor does not take the buffer") and stays blank.
  *Workaround:* `PLEAMAR_GPU=high`, set at each login when it is needed by
  tools/render-card.sh (docs/deploy.md, "Two graphics cards"). *Fix:*
  pleamar-wm choosing the render device of the card it scans out on.
- **Monitors on two cards:** only those of the `boot_vga` card are driven;
  with none there the session ends ("no monitor is connected"). *No
  workaround* but the firmware's primary display setting or the cable.
- **The pointer theme is read only from XCURSOR_* or
  ~/.icons/default/index.theme, once, at login.** *Workaround:*
  tools/cursor-theme.py writes index.theme; the change shows after logging
  in again.
- **The desktop's frames wait behind apps on the card, and unfinished ones
  are shown (pleamar-wm 0.6.42).** Seen on an Intel RPL-P iGPU (eDP-1
  2560×1600 at 240 Hz), 2026-12-04: Blender's viewport, moving the camera
  in the default cube scene, keeps the card at 99 % (intel_gpu_top
  Render/3D), the screen is put together only 9–10 times a second
  (session.log: "70–90 ms waiting for the card each", some stretches
  100 ms, ~2 ms of CPU each), and Blender's window strobes black. Two
  causes in pleamar-wm:
  1. *No priority on the card.* Its frames go into the same queue as the
     programs' work. Mutter and KWin ask for a high-priority context
     (EGL_IMG_context_priority); pleamar asks for nothing (no
     VK_EXT_global_priority / VK_KHR_global_priority in src/gpu.rs's
     device setup).
  2. *An unfinished frame is flipped.* `DrmOutput::show` (pleamar-wm
     src/session.rs) waits at most 100 ms (`done.wait(device, 100 ms)`) and
     then page-flips the buffer whether the card finished it or not. A
     buffer imported through Vulkan carries no implicit fence the flip
     would wait on, so the monitor shows it half drawn: windows not drawn
     yet come out black.

  *Not worked around:* Flamingo can only draw less (the video wallpaper
  pauses when windows cover it); lowering Blender's Resolution Scale and
  viewport samples helps. *Fix (to report upstream):* ask for a
  high-priority queue (VK_EXT_global_priority with
  `VK_QUEUE_GLOBAL_PRIORITY_HIGH`, which ANV grants; falling back to
  normal when refused), and when the frame isn't done by the deadline keep
  the buffer on screen and flip once it is (or pass the render's sync file
  as the plane's IN_FENCE_FD with atomic commits) instead of flipping it
  unfinished.
- **A reload that fails keeps watching only the last good scene's files**:
  touch session.plm after fixing a newly included part.

## Displays: missing features (no workaround)

- **No HDR.** pleamar-wm 0.7.31 sends no PQ / BT.2020 signal, sets no HDR
  metadata on the monitor and offers no colour-management protocol
  (`wp_color_management_v1`), so programs can't hand it HDR frames and
  Flamingo Settings has nothing to switch. (Its binary names the DRM
  properties `Colorspace` and `HDR_OUTPUT_METADATA`, but no option reaches
  them.) This laptop's own panel (TL160ADMP03-0) declares no HDR in its EDID
  either: an external HDR monitor would be the case to support. *Fix:* a
  per-monitor HDR option in session.conf (output in PQ / BT.2020 with the
  monitor's metadata, composition in linear light at more than 8 bits, SDR
  content mapped to a chosen brightness) and the colour-management
  protocol; then Settings › Displays gets GNOME 51's "High Dynamic Range"
  row and its SDR brightness slider, shown only for monitors that declare
  HDR.
- **No DRM leasing (VR).** pleamar-wm offers no `wp_drm_lease_device_v1`,
  so SteamVR's direct mode and Monado can't take a wired headset's display
  (and XWayland offers X11 programs no RandR leases without it). Nothing
  suggests it honours the connector's `non-desktop` property either: a
  headset would likely light up as one more monitor. Streamed headsets
  (WiVRn, ALVR) don't need it and should work. Until then a wired headset
  needs a session that leases (Plasma). *Fix:* `wp_drm_lease_device_v1`
  offering non-desktop connectors, and those connectors left out of the
  desktop; Settings › Displays then leaves them out as GNOME does.

## No `wm` socket some logins (2026-12-04)

pleamar-wm 0.6.42 links the scene's socket as `wm.sock` in
`$XDG_RUNTIME_DIR/pleamar-$WAYLAND_DISPLAY` and gives the programs it starts
`PLEAMAR_SOCKETS` pointing there, but only while its list of monitors is
filled (nest.rs). One login it was empty when programs started: no
`wm.sock`, Settings and Alacritty without `PLEAMAR_SOCKETS`, and every
`say wm` from Settings (a wallpaper, an accent, App Switching) was lost; the
shell itself answered only as `session` in `$XDG_RUNTIME_DIR/pleamar`.
Flamingo puts the link back itself on every `shown` (tools/wm-link.py, from
session.luau): in the session's folder and beside the scene's socket, where
a program started without `PLEAMAR_SOCKETS` looks. Drop it once pleamar-wm
always makes the link.

## `dock programs` makes the shell compile for a minute (2026-12-04)

`windows win max 16 … dock programs` (the dock of every program running,
wherever its windows are) took session.plm's `--check` from under a second
to about 57 s (pass 1 30 s, pass 2 19 s, rules 6 s), at every login and
every reload. Without it, pleamar-wm's dock is the pinned programs and those
with windows on the workspace shown. For App Switching's "Include
applications from all workspaces", Flamingo adds the programs whose windows
are all on other workspaces after it itself (logic/dockfilter.luau, the dk.x*
facts, parts/overview/chrome.plm and parts/taskbar/taskbar.plm). Their
window previews and right-click menu are not there yet. Drop the extra
items and use `dock programs` once it compiles quickly.

## A `spin` ran once per monitor copy (until 2026-12-04)

With `screens: each max 4`, a `spin` stepped its clock in each copy, four
times as fast as written. Quick Settings' edit-mode wiggle was tuned by eye
at 400°/s, really 1600; with one copy it slowed to a quarter, so it is
1600 now. The media card's clock (qs.mclk) and the lock screen's spinner
(lk.spin) now run at the speed written.

- **A glass's `tint` is ignored where the compositor blurs** (KWin, through
  ext-background-effect; pleamar 0.8, 2026-12-07): a fixed share of the
  colour (about 35 %) is laid over the blur whatever the tint. Flamingo
  Plasma lays a plain box of the same colour over the glass for the rest of
  Window Opacity (parts/lite/compat.plm `sh.veil`, used by Quick Settings,
  the date menu, the start menu, the dock and the top bar). Drop it once the
  tint counts there.

- **Names declared inside a named surface are not seen outside it**, nor by
  its own `open:`; a closed surface's rules do not run; a surface added to a
  running scene appears only when it starts again; a closed surface stays
  mapped, empty (pleamar 0.8, KWin, 2026-12-07). Flamingo Plasma's OSD
  surface (lite.plm `losd`) therefore draws only: the OSDs' state is in the
  bar's surface (parts/osd/osd.plm, wsswitch.plm), the drawing in
  osd-draw.plm and wsswitch-draw.plm.


- **The tray service gives an item with no Title its Id as the title**
  (pleamar 0.8.11: "Claude_status_icon_1"). *Workaround:* logic/tray.luau
  takes a title equal to the Id, or ending in `_status_icon_N`, as none, and
  names the item by its program (tools/tray-names.py). *Fix:* an empty title
  left empty.

- **A fact's starting value is a plain value** (2026-12-14): `fact pe.v.$e =
  e != 8` inside a `repeat` declared nothing and `--check` only said later
  that `pe.v.1` did not exist. parts/layout.plm writes the taskbar items'
  27 facts out one by one.
- **A layer surface's `reserve:` is a fixed number, and a closed surface
  still keeps it on KWin** (2026-12-14): eighteen strips with `open:` false
  all kept their room there (under pleamar-wm only the open one did).
  Flamingo Lite writes one strip of the room in use (tools/lite-entry.py,
  from settings.conf) and starts again when it changes
  (logic/litemain.luau). A reserve that takes an expression, or a closed
  surface that keeps none, would drop the restart.
- **A passive field's letters reach the window too** (2026-12-15): in
  pleamar-wm a key the scene has no `on key` rule for goes on to the window
  with the keyboard, even while the logic types it into a passive field
  (render.rs: only a field that takes the key, or a rule, keeps it). The
  start menu's search is passive (its arrows and Return are rules), so
  parts/taskbar/startmenu.plm has an `on key` rule for every key that
  types while it is open. A way to keep all keys in the scene while a menu
  is open would drop the 97 rules.
- **A drag can reach a zone that never heard its press** (2026-12-15): a
  drag that began on a window drew the desktop's selection band
  (parts/background/desktop.plm); the band now starts only from a press
  the desktop heard (`dsk.pdesk`) and never over a window.
- **A named overlay surface of the shell was not seen in the real session**
  (2026-12-15): the screenshot tool's recording border and Done / Cancel on
  `surface shotrec` (`captures: hidden`, `level: overlay`) painted, and
  showed in a headless look, but not on the owner's screen (eDP-1, scale
  1.25, wf-recorder running). They are drawn in the shell's own surface now,
  outside the recorded box; the hidden surface is kept only for the pill
  when the box leaves no room outside it, and for the frozen screen while a
  window is taken alone (shotfreeze), both still unseen there. Also: a named
  surface inside pleamar-wm is placed once, as it is made: its `margin:`
  does not follow facts there.

## A program's minimum size is not published

pleamar-wm reads a client's `xdg_toplevel` min/max size only to decide
whether it is a dialog (`is_dialog` in nest.rs); it publishes no
`win.N.min_width` / `min_height`. So the shell's own resizing (the edge
handles, Super + right-drag) could make a window's frame smaller than the
program would go, and the program then hung past its frame (Flamingo Files).
Workaround: logic/wm.luau learns the minimum. The scene reports the size it
asks (`wm.akw.N` / `wm.akh.N`); when the program stays larger than that for
half a second without changing, its size is taken as its minimum
(`wm.mnw.N` / `wm.mnh.N`). The frame then grows to it and resizing stops
there (parts/wm/windows.plm). The first resize below the minimum still shows
the mismatch until the pointer rests; tiled sizes are not clamped.
Drop it once pleamar-wm publishes the client's min size (and X11's
`WM_NORMAL_HINTS`): then read those facts directly.

## `sort` is worked out once for every monitor's copy (2026-12-16, pleamar 0.8.11)

`let ord[16] = sort(i in 0..16 by …)` makes one array for the scene, with the
keys as the first copy reads them, also when they read `screen.index` (through
another `let` too); the check says nothing. The overview's layout on the
second monitor got the first one's order. So Flamingo sorts by what is the same
in every copy and passes over what is another monitor's
(parts/overview/layout.plm `ov.ord`, `ov.ord2`, `ov.xq`; parts/wm/state.plm
`ws.wo`). With a sort for each copy those go back to sorting by `1 - ov.c[i]`.

## A `pose` led by gestures is the first copy's (2026-12-16, pleamar 0.8.11)

The workspace switcher popup (a pose, played by a rule in the copies) was not
drawn on the surface beside the second monitor's copy (Flamingo Lite with the
bar there): seen only while KWin's overview effect slid the workspaces. A
`prop` the copies `follow` is each one's, so it is that now
(parts/osd/wsswitch.plm `wso.t`).

## A total added up in a `repeat` is the first copy's (2026-12-16, pleamar 0.8.11)

The screenshot tool found the window under the pointer by adding up over the
sixteen windows (`shot.top = max(shot.top, …)`), each term reading
`screen.index` and `pointer.x`: it is worked out once, as the first monitor's
copy reads it, so on any other monitor no window was found. The terms read
facts all copies share instead, which the copy of the pointer's monitor sets
(parts/screenshot/screenshot.plm `shot.px`, `shot.kx.N`).

## The dock's order is fixed until pleamar-wm starts again (2026-12-16)

pleamar-wm reads session.conf's `dock` line as it starts; pinning adds at the
end. A pin dragged elsewhere is written there and shown in its place by the
shell (logic/dockfilter.luau `dk.hp`); pleamar-wm's own order catches up at
the next login. *Fix:* a `dock K on S move N` action, or the line read again.

## `apps` lists a program the user's folder hides (2026-12-16, pleamar 0.8.11)

A `.desktop` file in `~/.local/share/applications` stands for the system's of
the same name, and `NoDisplay=true` in it takes the program out of the menus:
what menu editors write. pleamar leaves the hidden file out and then lists the
system's, and lists both of two that are shown. `logic/applist.luau` (with
`tools/app-hidden.py`) sifts the list for the app grid and the start menu. It
can go once `apps` looks an id up in the folders' order and stops at the first.

## A window's minimum size (2026-12-23)

pleamar-wm does not pass on a program's minimum size (xdg_toplevel
set_min_size, ICCCM WM_NORMAL_HINTS), so logic/wm.luau finds it: an X11
window's from its WM_NORMAL_HINTS (xprop), a Wayland window's learned (kept
larger than asked for 0.7 s, it is at its minimum; seen smaller than what
was learned, the minimum comes down). A Wayland window's `win.N.width` /
`height` are its buffer's pixels, not the scene's: on a monitor at 125 % a
window asked for 2048 says 2560, so they are divided by its monitor's scale
(bus.mon_scale, from logic/monitors.luau) first. Drop all of it once
pleamar-wm says `win.N.min_width` / `min_height` in the scene's pixels.

## Night Light on the gamma (2026-12-23)

The scene's Night Light (a multiplied colour over everything it draws) does
not reach the pointer, which pleamar-wm draws over the scene. tools/gamma.py
holds the monitors' gamma (zwlr_gamma_control_v1) and logic/qsmore.luau
tells it the colour; the overlay is kept for when the gamma is another
program's. Drop the tool once pleamar has Night Light (or gamma) of its own.

## Which monitor the pointer is on (2026-12-23)

`cursor.y` is in pleamar's plane, where each monitor copy lies a multiple of
10000 px down, but the multiple is not `screen.index` once the copies have
been made again (the monitors woken after idle: 10 and 11 on the owner's
two). `floor(cursor.y / 10000)` then named no monitor: the overview, the
workspace keys and the taskbar's edge went dead, and pleamar-wm itself
opened every new window on the first monitor. parts/wm/state.plm learns each
copy's place (mon.slot.N, mon.sbase) when the pointer is over the desktop,
the bar or a title bar, and parts/wm/windows.plm sends a new window to the
pointer's monitor. Drop both once pleamar says which copy the pointer is on.

## Known: letters on monitors of different scales (2026-12-29)

pleamar paints text once, at the finest sheet's scale (render.rs, `finest`),
and shrinks it for the other monitors. With a 130 % monitor beside a 100 %
one, the letters on the 100 % one come out soft, with their tops and edges
shaved (the taskbar clock's 8, the desktop icons' names). No workaround in
Flamingo: `PLEAMAR_FONT_HINTING=none` was tried and did not help. Needs
pleamar to paint each scale's letters on their own.

- **A field of several lines does not hear the wheel** (pleamar 0.8): a text
  taller than its `input` goes up and down only with the writing cursor, and
  where that cursor is cannot be read, so the scene cannot scroll it either
  (Settings › Network, a WireGuard VPN's Advanced page: about 18 lines show).
  There is also no fact for "this field is being written in": `ed.wgf` is set
  by the press that focuses it.
