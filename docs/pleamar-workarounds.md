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
  wp_viewport sent before the window has a size). *Workaround:* video
  wallpapers play through XWayland (`--gpu-context=x11egl`,
  logic/wallvideo.luau). *Fix:* accept the viewport once the size arrives.
- **No idle inhibitors reported.** *Workaround:* screen blank, the lock and
  suspend are held back while a fullscreen window is on screen
  (parts/lock/curtain.plm, parts/power/power.plm). *Fix:* the
  idle-inhibit state as a fact.
- **The Immersive Workspace is found by its window, not by a workspace id**
  (`win.$i.workspace` renumbers when one before it closes). *Workaround:*
  imm.cur / imm.pools snapshots tell a renumber from a move
  (parts/wm/immersive.plm). *Fix:* a stable workspace id per window (`pool`
  exists; a way to send a window to a pool would let this go).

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
  go through mpv. *Fix:* animated images from a text path.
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
- **The dock's pinned programs can't be reordered, and only an item already
  in the dock can be pinned.** The actions are `dock k pin|unpin`; there is
  no "pin this app id" nor "move item k to j", and session.conf's `dock` line
  is read only at login (checked headless: rewriting it changes nothing).
  So GNOME's dash drag and drop (reorder favourites, drag from the app grid
  to pin, drag off to unpin) and "Pin to Dash" for an app that isn't running
  are missing. *Fix:* `dock pin "app.id" at N`, `dock k to N`, or reading the
  `dock` line again when it changes.
- **A scene holds at most 65536 properties**, and Flamingo's session
  (copied up to four times, once per monitor) is at about 65400. *Workaround:*
  hover inside `for` rows through `on enter`/`on leave` and one fact.
  *Fix:* a higher ceiling, or copies sharing what doesn't differ per monitor.
- **No PackageKit service.** *Workaround:* System Update runs its own script
  (tools/system-update.sh, tools/auto-update.py) per package manager, and
  the end-session dialog's offline-update parts stay hidden.

## Session and GPUs

- **pleamar-wm draws with the first Vulkan device** even when the screen is
  on another card (an ASUS MUX in discrete mode: eDP-1 on the NVIDIA card,
  drawing on Intel's), so the screen refuses the buffer ("the monitor does
  not take the buffer: Invalid argument"). *Workaround:* install the NVIDIA
  driver; if needed, point Vulkan at the card that drives the screen in
  `~/.config/uwsm/env-pleamar`. *Fix:* pleamar-wm choosing the render device
  of the card it scans out on.
- **The pointer theme is read only from XCURSOR_* or
  ~/.icons/default/index.theme, once, at login.** *Workaround:*
  tools/cursor-theme.py writes index.theme; the change shows after logging
  in again.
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
