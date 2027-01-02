# Fidelity log

What each part copies from GNOME 51, where the value came from, and what still differs.
References are cloned from GitHub at these tags: gnome-shell **51.1**, gnome-control-center
**51.2**, libadwaita **1.10.0**, adwaita-icon-theme **51.0**, adwaita-fonts, gnome-desktop,
gsettings-desktop-schemas (main).

Status: ✅ matches · 🟡 approximate · ❌ missing

## Top bar (`parts/topbar/topbar.plm`)

Checked against a headless screenshot at 1920×1080 (dark style), 2026-11-27.

| Thing | GNOME 51 source | Status |
| --- | --- | --- |
| Height 2.2em of 11 pt = 32 px | `_panel.scss` `$panel_height` | ✅ |
| Colours light/dark (#fafafb / #000000 bg, #222226 / #fff fg), light-only 0.5 px inset line | `_colors.scss`, `_panel.scss` | ✅ |
| Transparent bar and system-colour text in the overview, 250 ms | `_panel.scss` `:overview` | 🟡 spring, not St's ease-in-out-quad |
| Button pill: 3 px inset, round, fg at 17 / 28 / 32 % | `_drawing.scss` `panel_button` | ✅ |
| Pill transition 150 ms | `_drawing.scss` | 🟡 critically damped 150 ms spring vs St ease-in-out-quad |
| Button padding 12 px (`-natural-hpadding`) | `panelMenu.js` ButtonBox | ✅ |
| Workspace dots: 8 px, active ×3.625/3.25/2.75, inactive 0.75 scale 50 %, 5 px spacing, 3 px box padding | `panel.js` WorkspaceDot/Indicators | ✅ measured: active 29 px at x 15, inactive 6 px |
| Dot expansion follows the sliding workspace position | `panel.js` `_updateExpansion` | ✅ |
| Dot scale-in/out 500 ms ease-out-cubic | `panel.js` | 🟡 spring |
| Clock text `%b %-e` EN SPACE `%R`, bold, centred | `gnome-wall-clock.c`, `dateMenu.js` | ✅ (English month names only for now) |
| Clock tabular figures (`%numeric`) | `_panel.scss` `@extend %numeric` | ❌ pleamar has no font-feature control: digits are proportional |
| Clock pill on the label only (highlighted child) | `_drawing.scss` | ✅ |
| Quick settings icons: order, 16 px, 4 px margin, 4 px spacing | `panel.js` QuickSettings, `_panel.scss` | ✅ |
| Network icon logic (wired / wifi buckets / hidden offline) | `status/network.js` | ✅ |
| Volume icon logic (ceil 3v) | `status/volume.js` | ✅ |
| Battery icon (UPower nearest 10 %), power-off icon on desktops | `status/system.js` | ✅ except `battery-level-100-charged`: pleamar's battery service does not report UPower's fully-charged state |
| Icons are Adwaita's own SVGs | adwaita-icon-theme 51.0, gnome-shell `data/icons` | ✅ drawn as tinted pictures (`icons/w/`): pleamar figures lose holes |
| Other indicators (bluetooth, VPN, DND, privacy, keyboard layout, a11y) | `panel.js` | ✅ (parts/topbar/indicators.plm: see "Indicators and modals") |


## Quick settings (`parts/quicksettings/quicksettings.plm`)

Checked against a headless screenshot (dark style), 2026-11-27.

| Thing | GNOME 51 source | Status |
| --- | --- | --- |
| Popover: $bg_color, 1 px outer border, radius 36, padding 18, shadow 0 2 4 | `_quick-settings.scss`, `_popovers.scss` | ✅ |
| Position: 6 px below the bar and from the screen edge | `boxpointer.js` (-arrow-rise) | ✅ |
| Open/close: 150 ms, scale 0.96, 6 px slide, fade | `boxpointer.js` | 🟡 spring |
| System row: battery pill (laptops), screenshot, settings, lock, power; 37 px round buttons, 12 px apart | `status/system.js`, `.icon-button` | ✅ screenshot (parts/screenshot), Settings, lock (Flamingo's own lock screen), power |
| Power Off submenu: card below the row, rows move down, the rest dims (-0.4); Suspend, Restart…, Power Off…, separator, Log Out… | `quickSettings.js` QuickToggleMenu, `status/system.js` | ✅ (Switch User… hidden: single-user) · 🟡 75 ms + 75 ms as springs |
| Volume and brightness sliders: 4 px trough at 10 %, accent fill, 16 px handle | `_slider.scss`, `quickSettings.js` QuickSlider | ✅ (they set the system volume / backlight) |
| Microphone slider (while recording) | `status/volume.js` | ✅ under the volume while something records (quicksettings.plm qs.has_mic, `mic.rec`), its mute button and drag |
| Toggles: 12em x 48 px pills, accent when on, split menu button with separator | `_quick-settings.scss` | ✅ |
| Toggle colours (button, hover, menu button, separators) for both styles and nine accents | `_drawing.scss` button(), `_quick-settings.scss` | ✅ computed by `tools/sasscolor.py` |
| Network (Wired / Wi-Fi + SSID), Bluetooth (+ connected device), Dark Style, Do Not Disturb | `status/network.js` etc. | ✅ |
| Wi–Fi menu: header (accent while on), up to 8 networks sorted known / strength / secure / name, signal + half-size padlock + check, separator, All Networks; scans while open | `status/network.js` NMWirelessToggle, NMWirelessNetworkItem | ✅ · 🟡 no scanning spinner in the header · 🟡 All Networks waits for Flamingo Settings · hotspot / VPN / wired menus ❌ |
| Bluetooth menu: paired devices, connected first, device icon, Connect / Disconnect at 50 %; placeholder (title_4, 2em 4em) when none or off; Bluetooth Settings | `status/bluetooth.js` | ✅ · 🟡 no spinner while (dis)connecting · ➕ the owner's (2026-12-17): while the menu is open the adapter looks for devices, as Settings' page does, and the named ones it finds follow the paired ones with "Set Up…", which opens Settings › Bluetooth on pairing it (tools/open-settings.py pair; Settings' dialog asks what BlueZ asks) |
| Toggle menus open under their own row, the rows below move down | `quickSettings.js` QuickSettingsLayout | ✅ |
| Wi-Fi password dialog: Authentication required, the network's sentence, one password entry (20em), Cancel / Connect | `components/networkAgent.js` | ✅ asked for new secure networks, again after a wrong password (iwd reports it; NetworkManager does not) · 🟡 no peek icon (`secret:` is fixed in pleamar) |
| Power Mode, Night Light, Keyboard backlight, Airplane mode toggles | | ✅ read and set by logic/qsmore.luau (power-profiles-daemon, the night-light state, the keyboard backlight, rfkill), each shown only where the machine has it; Power Mode's menu lists the profiles |
| Background apps section | `status/backgroundApps.js`, `_quick-settings.scss` | ✅ the toggle: "N Background Apps" as a quick toggle's title (bold), flat (background on hover only), 40 px, the arrow at its end · ✅ the menu: background-app-ghost header, "Apps known to be running without a window" (inactive), each app with its 32 px icon in colour and its name as a heading, a separator, App Settings (2026-12-06; not yet compared side by side) · 🟡 lists the tray's programs (StatusNotifierItem), not the background portal's, with no message line; each with its menu (⋮) instead of a close button |

## Date menu (`parts/datemenu/datemenu.plm`)

Checked against headless screenshots, 2026-11-27.

| Thing | GNOME 51 source | Status |
| --- | --- | --- |
| Popover radius 30, centred under the clock, 6 px below the bar | `_calendar.scss`, `dateMenu.js` | ✅ |
| Message list 29em with a 1 px border; "No Notifications" with the 96 px icon at 45 % | `calendar.js` Placeholder, `_message-list.scss` | ✅ |
| Notifications listed newest first; Clear button | `calendar.js`, `messageList.js` | ✅ with when they came and expanding (and their buttons), grouped by app (see "Notifications: banner and message list"); the header's app icon is the theme's `-symbolic` one in the header colour (tools/symbolic-icons.py), else the app's own greyed |
| Today button: weekday (bold) and "%B %-d %Y" (title_2) | `dateMenu.js` TodayButton | ✅ |
| Month: pager, "%OB" ("%OB %Y" another year), S M T W T F S, six weeks always, today in the accent, weekends dimmed, other months at 50 % | `calendar.js` | ✅ (Sunday first; GNOME takes the locale's first weekday) |
| Events, world clocks, weather | `dateMenu.js` | ❌ (GNOME shows them only once set up) |

## Notifications (`parts/notifications/banner.plm`)

| Thing | GNOME 51 source | Status |
| --- | --- | --- |
| Banner 34em, min 64 px, radius 16, shadow, under the bar; app icon + name, title, body | `_notifications.scss`, `messageTray.js` | ✅ checked with a real `notify-send` · fixed 2027-01-02: only a notification that has just come opens it (`bn.news`, logic/notifications.luau); it opened on any change of the list's top one, so an old one was shown again when the newest was closed or taken back; that now closes the banner |
| In: 200 ms ease-out-back from above + scale 0.9; out the same; 4 s timeout; held while hovered | `messageTray.js` | 🟡 critically damped springs (no overshoot) |
| Do Not Disturb hides all but critical | `messageTray.js` | ✅ |
| Notification actions (buttons), expanding, sounds | `messageList.js` NotificationMessage _addAction, `messageTray.js` | ✅ up to 3 buttons (the default action is the click), shown expanded, 200 ms fade (🟡 St scales the row in), pressed: the action, then the notification goes · banners have no expand button and expand while hovered or when critical / forced · ❌ sounds |

## End-session dialog (`parts/modals/endsession.plm`)

| Thing | GNOME 51 source | Status |
| --- | --- | --- |
| Lightbox black 40 %; 24em sheet, radius 18, padding 24; title_2 title; countdown text; Cancel + action, dialog-style buttons | `endSessionDialog.js`, `_dialogs.scss` | ✅ checked on screen |
| 60 s countdown, then acts; Escape cancels | `endSessionDialog.js` | ✅ |
| "Other users are logged in": logind's other user sessions (not closing, not ours), five at most, labelled "Name (remote)" / "Name (console)" / user name; warning-coloured %heading on a 10 % warning box, padding 9; 64 px avatar + bold name, 1em apart (`tools/sessions.py`, `logic/endsession.luau`) | `endSessionDialog.js` `_loadSessions`, `_dialogs.scss` `.dialog-list` | ✅ checked headless with two faked sessions; the avatar is the default one (no AccountsService picture yet) |
| Battery warning and "Install pending software updates" check box | `endSessionDialog.js` | N/A: both need PackageKit offline updates, which Flamingo has not, so they stay hidden as GNOME hides them without it |

## Authentication dialogs (`parts/modals/polkit.plm`, `parts/modals/netauth.plm`)

Checked against headless screenshots with a request faked, 2026-11-28.
Flamingo is the session's polkit agent (`service polkit`): tested end to end
with a real `pkexec` (wrong and right password), 2026-11-28; the other
agent's autostart line is commented out.

| Thing | GNOME 51 source | Status |
| --- | --- | --- |
| prompt-dialog 28em, radius 18, padding 24, content box padding-top 12, spacing 18 | `_dialogs.scss` | ✅ |
| "Authentication Required" + polkit's message, centred | `polkitAgent.js` | ✅ |
| 96 px avatar (fg 5 %, padding 12), name (title_4), "Administrator" in warning colour for root | `polkitAgent.js`, `_misc.scss` .user-icon | ✅ · 🟡 default avatar always |
| Entry 20em, "Password" hint, error / info line (caption, 10 % tint, radius 8) | `.prompt-dialog-password-entry`, `-error-label`, `-info-label` | ✅ · 🟡 the hint is always "Password" (PAM's other prompts not shown) |
| Cancel (Escape) / Authenticate (insensitive while empty or checking) | `polkitAgent.js` | ✅ |
| Entry wiggles after a wrong password | `polkitAgent.js` wiggle() | ✅ parts/modals/polkit.plm `pk.wiggle` (animationUtils.js wiggle(): 6 px, 65 ms steps, out_quad) |

## Overview (`parts/overview/`, `parts/background/background.plm`)

Checked against a headless screenshot with three windows, 2026-11-27.

| Thing | GNOME 51 source | Status |
| --- | --- | --- |
| Layout of the controls: search, thumbnails, workspace, dash, spaced by 2 % of the height | `overviewControls.js` ControlsManagerLayout | ✅ |
| A new wallpaper fades in over the old (2026-12-18; desktop and cards, Lite's wallpaper surface) | `background.js` FADE_ANIMATION_TIME 1000, EASE_OUT_QUAD | ≈ a spring that arrives in 1000 ms, not the quad curve (a `follow` on the slot shown); not measured |
| The workspace card: the wallpaper shrinks from the whole monitor, radius 30 (scaled), shadow, over $system_base_color | `workspace.js` WorkspaceBackground, `_window-picker.scss` | ✅ |
| Window layout: UnalignedLayoutStrategy (sort by centre y, greedy rows, best row count, per-row scale, compensation) | `workspace.js` | ✅ ported as written, up to six rows |
| Windows move and scale from where they are into their slots, 250 ms | `workspace.js`, `overview.js` | 🟡 spring |
| Preview chrome: app icon 64 px 70 % inside, title tooltip and close button on hover (200 ms) | `windowPreview.js`, `_window-picker.scss` | ✅ with the 5 px hover growth (WINDOW_ACTIVE_SIZE_INC), 200 ms |
| Clicking a window goes to it; empty space leaves; Escape leaves | `windowPreview.js`, `overview.js` | ✅ |
| Neighbouring workspaces peek in at 0.94 with their windows; clicking one goes there | `workspacesView.js` | ✅ · 🟡 a neighbour keeps the layout it had when last shown; one never shown draws its windows as on the desktop, scaled into the card, and they move into their slots as it comes in |
| Workspace switching inside the overview slides the strip (250 ms), scale 1 ⇄ 0.94 | `workspacesView.js` | ✅ · 🟡 spring, not ease-out-cubic |
| The wheel over the overview changes the workspace | `workspacesView.js` | ✅ one step per 300 ms |
| Desktop workspace switch: windows and wallpaper slide together | `workspaceAnimation.js` | ✅ 100 px apart (WORKSPACE_SPACING, `shell.ws_spacing`), desktop icons with their workspace |
| Touchpad: 3 fingers up/down step desktop ⇄ overview ⇄ app grid; left/right change the workspace | `overviewControls.js`, `workspaceAnimation.js` swipe trackers | ✅ the steps · ❌ no 1:1 following of the fingers: pleamar-wm reports a swipe only when it ends |
| Search entry: 24em, round, system entry colours, find icon, "Type to search"; typing in the overview goes there | `search.js`, `_search-entry.scss` | ✅ checked on screen |
| Search results: matching apps as a row of tiles, the first selected, Enter opens it; the workspaces fade out | `search.js` GridSearchResults, the applications provider | ✅ apps as a row of tiles, then a section per search provider (logic/searchprov.luau: the installed GNOME search providers over D-Bus, the calculator) · 🟡 GNOME's exact ranking |
| App grid: modes 8x3 / 6x4 / 4x6 / 3x8, icons 96 / 64 / 48, spacing 12 to 36, pages sliding 300 ms, page dots, small workspace above (0.15) | `iconGrid.js`, `appDisplay.js`, `pageIndicators.js` | ✅ checked on screen (8x3, 96 px) · ❌ folders, rearranging by drag, page arrows, the default GNOME folders |
| Super+A opens it; Escape: search, then grid, then overview | GNOME keys | ✅ |
| Workspace thumbnails (more than two workspaces): 5 %, live windows, 3 px accent frame sliding | `workspaceThumbnail.js` | ✅ · a window dragged in the overview can be dropped on a thumbnail (chrome.plm `od.*`) |
| Dash: favourites (pleamar-wm's pinned programs), separator, running, Show Apps; 64 px, running dots, name tooltips, hover tiles | `dash.js`, `_dash.scss` | ✅ · ✅ a favourite dragged to another place (2026-12-16, below) · ❌ dragged out to unpin, or in from the app grid |
| Overview on Super: on release, only if no shortcut was used while it was held | mutter overlay-key | ✅ from pleamar-wm's `keys.super`; a shortcut counts when it is bound to one of the scene's actions (programs launched straight from keys.conf would not cancel it: Flamingo launches the terminal itself for that reason) |
| GNOME's window keys: Super+Left/Right tile, Super+Up/Down, Super+H, Super+Page Up/Down, Alt+F4, Super+A | GNOME keybindings | ✅ in keys.conf |
| Speed | | 🟡 26 ms a frame in the headless test (drawing, not reading the scene): measure on real hardware |

## Lock screen (`parts/lock/lock.plm`, `logic/lock.luau`)

Checked against headless screenshots (clock, prompt, a wrong password), 2026-11-28.

Appearance › Lock Screen › Style › Sonoma (the owner's, 2026-12-22) is not
GNOME's: WACK Sonoma Lockscreen's Cupertino mode, its values from its
stylesheet.css and constants.js (see the top of lock.plm). Checked headless
at 1920 × 1080 against its screenshot2.png: the date at 115, the avatar at
918, the name at 975 and the hint at 1010, as there. Not the same: the
placeholder is "Password" (an input's is fixed when the scene loads; Plasma's
says "Enter Password"), the entry's text is 14.67 px, not 14 (the same), the
crossfade is the GNOME style's 300 ms, not its 500 (Plasma's is 500); no
notifications' summary, no wallpaper-tinted chip ("Prompt Vibrancy": white at
16 % instead), no Shift+N, no lockscreen message.
It is a real `ext-session-lock` surface: the compositor keeps everything else
hidden. Opened by Super+L, the Lock button, and before Suspend.

| Thing | GNOME 51 source | Status |
| --- | --- | --- |
| Wallpaper blurred (90) and darkened (0.65) | `unlockDialog.js` BLUR_RADIUS / BLUR_BRIGHTNESS | ✅ |
| System indicators on the right of a bar with no background | unlock-dialog session mode, `panel.js` | ✅ shown · ✅ Quick Settings while locked (a click on the indicators): GNOME 51's menu sizes and colours, the battery, the power button (Suspend, Restart, Power Off), volume and brightness sliders, Wi-Fi (with its network), Bluetooth, Night Light, Dark Style and Airplane Mode; Settings, Lock, screenshot and the background apps are left out as unlock-dialog mode does; a click outside or Escape closes it without lifting the clock; tested headless through .status/exp · 🟡 no submenus (networks, Bluetooth devices, sound outputs, Power Mode), no mute button state, the toggles' hover is instant · ➕ Restart and Power Off ask for a second click ("Restart Now") instead of GNOME's end-session dialog, which Flamingo draws on the session surface and cannot show over the lock |
| Clock: time 72 pt 800, date "%A %B %-d" title_1 400, 2em apart | `unlockDialog.js` Clock, `_login-lock.scss` | ✅ · ❌ tabular figures (no font features in pleamar) |
| Hint "Click or press a key" after 4 s idle, 300 ms fade | `unlockDialog.js` HINT_TIMEOUT | ✅ |
| Clock ⇄ prompt crossfade 300 ms (scale 0.3, 200 px), prompt 50 px lower | `unlockDialog.js` _setTransitionProgress, UnlockDialogLayout | ✅ · 🟡 spring, not ease-out-quad |
| A key typed on the clock goes into the field | `unlockDialog.js` | ✅ |
| Prompt: 160 px avatar circle (fg 13 %), real name (20 pt), lockscreen entry (fg 10 %, radius 12, focus ring), "Password" hint, next arrow, spinner while checking | `authPrompt.js`, `userWidget.js` | ✅ · 🟡 always the default avatar (AccountsService's picture is outside pleamar's reach) |
| "Sorry, that didn’t work. Please try again." | gdm | ✅ |
| Escape / 2 minutes idle back to the clock | `unlockDialog.js` IDLE_TIMEOUT | ✅ |
| Shield slides down on lock / up on unlock (250 ms) | `screenShield.js` | ✅ parts/lock/curtain.plm: on the session's surface, the blurred wallpaper and clock slide down in 250 ms out_quad before the lock surface takes over, and the prompt slides up in 300 ms out_quad after it goes |
| Notifications on the lock screen | `unlockDialog.js` NotificationsBox, `_login-lock.scss` | ✅ the summary form: a card per app with notifications since the lock (fg 10 %, modal radius, padding 12 × 16), its 32 px icon, its name, a bold round badge with how many when more than one; a 29em column at the bottom, 12 px from it, cards 6 px apart, fading with the clock (logic/notifications.luau, model lknt) · 🟡 "since the lock" stands for GNOME's unseen count · ❌ the detailed form (titles and bodies, for system notifications), music players · not seen headless (notifications go to the running desktop's shell) |
| Clock only on the primary monitor | `screenShield.js` | 🟡 every monitor shows the clock |
| Lock when idle / on lid close | `screenShield.js` + settings-daemon | ✅ idle fade and lock, and logind's Lock / PrepareForSleep (tools/sleep-watch.py) |

## Window manager (`parts/wm/windows.plm`)

| Thing | GNOME 51 source | Status |
| --- | --- | --- |
| Decorations: none for programs that ask (Wayland xdg-decoration, X11 `_MOTIF_WM_HINTS` without border/title), as KWin decides | KWin `x11window.cpp` (Motif::noBorder) | ✅ Wayland through pleamar-wm's `framed`; X11 read by `logic/wm.luau` with xprop, since pleamar-wm reports every X11 window as framed · 🟡 an X11 window is paired with its slot by program and title (pleamar-wm does not give the X11 window id); identical windows pair in mapping order; only open slots take part (a closed slot keeps its program and title: a closed Steam window used to take the open one's hint), and the logic reads the current slots when it (re)starts |
| Floating windows, centred on open | mutter `place.c` (centre first) | 🟡 always centred; mutter cascades when the centre is taken |
| Size on open: the program's own | mutter (the client chooses) | 🟡 a window that opens with both sides under a quarter of the work area (Firefox with no saved size takes its minimum here) gets 60 × 70 % of it; only a program's first window (`win.$i.dockturn` 0), so a small box a program opens beside its main window (Blender Launcher's update notice) keeps its size |
| Click to focus and raise | mutter default | ✅ |
| Super + left drag carries a window from anywhere (out of maximized / tiled under the pointer, edge tiling as usual); Super + right drag resizes from the nearest corner | mutter mouse-button-modifier, resize-with-right-button | ✅ carry checked headless · 🟡 resize untested (the headless input has no right button) |
| Move from client-side header bars | — | ✅ |
| Resize from invisible borders: 8 px outside every window, 16 px corners, with the matching resize cursor | mutter's invisible borders | ✅ corner resize checked headless (cursor not visible in headless pictures) |
| Maximize (button, Super+Up), drag a maximized window out under the pointer | mutter | ✅ |
| Map: scale (0.01, 0.05) → 1 from bottom centre, opacity, 150 ms ease-out-expo | `windowManager.js` | 🟡 spring |
| Destroy: scale 0.8, opacity 0, 150 ms | `windowManager.js` | 🟡 spring |
| Dialogs: unfold vertically 100 ms | `windowManager.js` | 🟡 spring, and 150 ms |
| Size change animation 250 ms | `windowManager.js` | 🟡 spring |
| Workspaces dynamic, slide 250 ms | `workspaceAnimation.js` | 🟡 spring |
| Title bars for programs that ask the WM for one: libadwaita header bar (46 px, bold title, round close button, backdrop at 50 %) | libadwaita `_header-bar.scss` | ✅ · 🟡 mutter gives Wayland programs none; pleamar-wm does not tell X11 from Wayland |
| Window shadow for those | mutter shadows | 🟡 approximate |
| Edge tiling: drag to the top (maximize) or a side (half), tile preview in the accent; Super+Left/Right | mutter, `windowManager.js` TilePreview | ✅ (untested by hand) |
| Quarter tiling: a window dragged near a screen corner (an eighth of the shorter side along either edge, the bottom edge included) takes that quarter, with the same preview; moving from one zone to the next slides the preview across. GNOME 51 has halves only: this is KDE's quick-tiling corners in GNOME's look | KWin quick tiling (`QuickTileFlag` corners) | ✅ top-left and bottom-right checked headless (preview and release) · 🟡 a quarter window is not resized together with its neighbours |
| Minimize animation | `windowManager.js` _minimizeWindow / _unminimizeWindow (MINIMIZE_WINDOW_ANIMATION_TIME 400, EASE_OUT_EXPO) | ✅ no icon geometry (as GNOME's dash): shrinks to the monitor's top-left corner and fades; maximized / fullscreen only fade; restoring runs it back. Measured headless: 1 → 0 in ~415 ms (sampled every ~50 ms) · 🟡 the curve is bezier(0.19, 1, 0.22, 1), easings.net's ease-out-expo |
| Modal dialogs attached to their parent | mutter | ❌ (pleamar-wm does not say a dialog's parent) |
| Icons for windows no .desktop file names (Proton games `steam_app_N`, anything with only `application-x-executable`) | GNOME shows the generic icon; KWin uses `_NET_WM_ICON` | ✅ goes past GNOME on purpose: `tools/window-icon.py`, run by `logic/wm.luau`, tries Steam's installed `steam_icon_N`, then the window's `_NET_WM_ICON` (written as a PNG in `~/.cache/flamingo/icons`), then Steam's library cache. Checked headless: alacritty under an unknown class shows its own icon in the overview and dash |


## Why springs

pleamar animates with springs: they can be interrupted and survive a hot reload. `~150ms`
is the critically damped spring that settles in 150 ms. GNOME's curves (ease-out-expo for
map, ease-out-quad for most) start faster. pleamar's gestures take exact bezier curves
(`bezier(x1, y1, x2, y2)`); whether one can run per window at the same time as others is
not verified yet. Trying that is the way to close these 🟡.

## Flamingo Settings (`settings.plm`, `settings/`)

Checked against headless screenshots, 2026-11-28. Panel by panel coverage is in
`docs/settings-map.md`.

| Thing | GNOME 51 source | Status |
| --- | --- | --- |
| Window 980 × 640, split view, sidebar 25 % (180–280 px) with its border | `cc-window.blp`, libadwaita `AdwNavigationSplitView` | ✅ · ✅ collapsed at 550 px wide and under (cc-window.blp's breakpoint): the sidebar fills the window with no selection (on_split_view_collapsed_changed_cb), its header bar carrying the end window buttons; a row slides its panel over it (AdwNavigationView's spring: damping ratio 1, stiffness 1000), the sidebar dimmed by shade_color as it is covered, with a back button (and Alt+Left); seen headless through preview-settings-narrow.plm (460 px) · 🟡 the moving page's edge shadow is a plain blur, not libadwaita's two gradients; panels whose own rows do not fit 436 px (Appearance's Layout cards) are cut at the sides |
| Client-side header bars (47 px, flat in their pane): sidebar's search and main menu, content's title and close | `cc-window.blp`, `_header-bar.scss`, `_toolbars.scss` | ✅ drawn by Settings; the window manager carries it by them and rounds its corners · ❌ search and main menu do nothing yet |
| Sidebar rows (36 px min, radius 9, 12 px icon gap, hover 7 % / selected 10 %) | `cc-panel-list.c`, `_sidebars.scss` | ✅ |
| Preferences page (600 px clamp, 24 / 12 margins, 24 between groups), group titles, cards | `_preferences.scss`, `_lists.scss` %card | ✅ · 🟡 the card's shadow is one soft shadow, not libadwaita's three |
| Appearance: style previews, accent buttons, wallpaper flowbox with the selected check | `cc-background-panel.blp`, `style.css` | ✅ (see settings-map.md for what is left out) |
| Content scrolls with the wheel | `GtkScrolledWindow`, libadwaita `_scrolling.scss` | ✅ the overlay scroll bar (widgets.plm SScroll): 3 px, 4 px from the edge, fg 20 %, 40 px at least, trough margins 9; hovered 8 px wide, 8 px in, trough 10 %; 200 ms; shown while scrolling (gone a second after) or hovered; dragged, it scrolls. On every scrolling page · ❌ the slider's 1 px outline, undershoot shadows · seen headless while scrolling (the hover state not) |
| Scales (GtkScale) with a default | — (not GNOME's: the owner's request, 2026-12-12) | ➕ a flat round reset button (edit-undo-symbolic, 30 px) ends the row: Appearance's Panel Thickness, Dock Icon Size, Background Opacity, Menu Height, Blur Strength, Window Opacity, Glass Tint, Glass Curvature; Pointer Speed; Balance; Night Light's Color Temperature (2700 K); Accessibility's Text Size (1.0), Blink Speed, Repeat Speed and Delay, Double-Click Delay (GNOME's defaults); insensitive at the default. The volumes (no default) and the custom accent colour's hue, saturation and lightness (a colour being picked) have none · seen headless on Mouse & Touchpad; the others not yet |

## Workspace switcher popup (`parts/osd/wsswitch.plm`)

Reference: gnome-shell main (51) `js/ui/workspaceSwitcherPopup.js`,
`js/ui/windowManager.js` `_showWorkspaceSwitcher`,
`widgets/_workspace-switcher.scss`, `_colors.scss` (read 2026-12-06).

- Matches by the source: one dot per workspace in an OSD pill at the bottom
  middle (margin-bottom 4em), padding 12 × 18, spacing 12, 32 px cells, dots
  32/6 (50 % of the OSD foreground) and 32/3 for the active one, a 1 px border
  of the OSD foreground at 2 %; fades in 100 ms ease-out-quad (at once when
  already shown), out 100 ms after 1 s; not in the overview; shown by the
  keys' switches and moves only.
- Super+N past the last workspace does nothing (no workspace made, no popup),
  as `_showWorkspaceSwitcher` returns there.
- Differs on purpose: it stays 1 s, half of what a real GNOME session was
  seen to keep it (about 2 s; the source on main says 600 ms,
  `DISPLAY_TIMEOUT`): the owner's request, 2026-12-16.
- Flamingo's own: the Immersive Workspace's dot is a game controller
  (Adwaita's input-gaming, 16 px; 50 % or solid as the dots), 2026-12-16.
- Not measured with `--record`; not compared with a GNOME 51 screenshot.
  The shadow is the OSD's (as `osd.plm`), not from the sass.

## On-screen display (`parts/osd/osd.plm`, `logic/osd.luau`)

| Thing | GNOME 51 source | Status |
| --- | --- | --- |
| Volume, microphone and brightness keys show the OSD pill at the bottom centre, icon + level bar, fading 100 ms, hiding 1500 ms after the last key | `osdWindow.js` (FADE_TIME, HIDE_TIMEOUT), `_osd.scss` | ✅ checked headless · 🟡 paddings (12/18), icon 24 px, bar 160 × 6 from memory (the source could not be reached) · ❌ not over the lock screen yet (the keys still work there) |
| Volume step 6 %, held at 100 %, up unmutes | gsd media-keys `volume-step`, `allow-volume-above-100-percent` | ✅ |
| Volume keys play `audio-volume-change` from the sound theme (`org.gnome.desktop.sound theme-name`, its Inherits, then freedesktop; nothing when `event-sounds` is off) | gsd media-keys (`ca_context_play`) | ✅ checked headless with Ocean · on purpose unlike GNOME: only while no stream is playing (the user asked) · tools/sound-path.py, `paplay` as an event sound |
| Brightness step 5 % | gsd-power BRIGHTNESS_STEP_AMOUNT | ✅ |
| Brightness set without root | gsd-backlight through logind `Session.SetBrightness` | ✅ pleamar's own (brightnessctl) first; when it fails, `tools/backlight.py` asks logind (checked: brightnessctl is not installed here) |
| Microphone icons | Adwaita `microphone-sensitivity-*` | 🟡 drawn for Flamingo, close to Adwaita's |

## Settings panels (`settings/`)

| Thing | Source | Status |
| --- | --- | --- |
| Settings widgets (`settings/widgets.plm`): rows 50 / 58 px, switch 46 × 26, scale trough 4 px, popovers radius 12 | libadwaita 1.10 `_lists.scss`, `_switch.scss`, `_scale.scss` | 🟡 from memory (no network here); checked by eye against GNOME |
| Settings › Wi-Fi, Bluetooth, Sound, Power | gnome-control-center 51 panels | ✅ drawn and fed by the real services (checked headless) · 🟡 clicks untested headless (the window opens too late for scripted clicks) · what is left out: docs/settings-map.md |
| Settings dialogs (AdwAlertDialog: 372 px, radius 18, title-2, buttons side by side) | libadwaita 1.10 `_dialogs.scss` | 🟡 from memory · the pairing dialog's wording approximates gnome-bluetooth's |
| Automatic Suspend | gnome-settings-daemon power plugin | 🟡 no idle inhibitors (pleamar does not report them): skipped while a window is fullscreen instead |
| Mouse & Touchpad illustrations | gnome-control-center main `panels/mouse/assets` (GtkSvg: SMIL, `gpa:` paints) | ✅ the same SVGs, rendered by tools/svg-anim.py (SMIL transforms with their splines, 30 fps, the accent and foreground for gpa:, the dark @media block left out as GtkSvg does) into a still PNG and an animated WebP shown on hover · 🟡 the animation picks up a new accent the next time Settings opens (pleamar plays only `file` images, at a fixed path) |
| Hot corner: the overview toggles at the primary monitor's top-left corner, with the three ripples (delays 0/50/350 ms, 830/1000/1000 ms, scales 0.25→1.5, 0→1.25, 0→1, √opacity fading in-quad, scale out-quad; 52 px quarter disc, white 20 %) | gnome-shell `layout.js`, `ripples.js`, `_corner-ripple.scss` | ✅ the trigger checked headless (the overview opens); the ripple timeline logged · 🟡 no pressure barrier (reaching the corner is enough) |
| App switcher (Super+Tab, Alt+Tab, Shift for back) | gnome-shell main altTab.js, switcherPopup.js, _switcher-popup.scss | ✅ one entry per app, most recent first, the previous app chosen; shown after 150 ms; 96 px icons shrinking to fit, names, the selected tile at 20 %, the several-windows arrow; Super release commits; Escape, Return, arrows, clicks · 🟡 Alt release cannot be seen: commits 500 ms after the last Tab; window previews (ThumbnailSwitcher: Down, or 500 ms on an app with several windows; live windows fitted in 256 px with titles, under the chosen icon; Left/Right, Up back, a click); the pointer moving onto an icon chooses it (at once; 200 ms while windows are shown), not one resting where the list opens |
| Settings › Keyboard › Keyboard Shortcuts | gnome-control-center main `cc-keyboard-shortcut-page.blp`, `-row.blp`, `-editor.blp/.c`, `keyboard-shortcuts.c` (is_valid_binding); mutter / gnome-shell key lists | ✅ the page, sections, search, rows (bold when changed, Reset Shortcut), the editor and its pages, GNOME's validity rules, conflicts ("This key combination is already being used for …"), reverse entries (Switch applications sets Shift too), custom shortcuts, Reset All; search as GNOME: every word in the name or the keys, results under their section titles; verified headless: Super+[ captured, Done, keys.conf written; a custom shortcut typed, Super+E captured, Add, written; search · 🟡 the inhibit: pleamar windows cannot ask for keyboard-shortcuts-inhibit, so keys.conf is set aside while the editor waits (and comes back once the modifiers are up; the shell restores it if Settings goes away) · 🟡 Shift+digit on non-US layouts may be read as the symbol |
| Settings › Multitasking, Notifications | gnome-control-center main `.blp` | ✅ layouts from the sources; real data · 🟡 clicks untested headless |

## Added 2026-11-28 (behaviours seen in GNOME)

| What | GNOME source | State |
|---|---|---|
| The overview opens when the session starts | overview.js runStartupAnimation | ✅ the first shell start of a login (a marker in XDG_RUNTIME_DIR); the startup fade itself is the overview's usual opening |
| Super pressed again while the overview opens goes to the app grid | overviewControls.js overlay-key handler (shiftState UP while transitioning up) | ✅ |
| Always two workspaces at least (dynamic) | windowManager.js WorkspaceTracker, MIN_NUM_WORKSPACES 2 | ✅ the second peeks in the overview with no windows; a fixed number shows that many; thumbnails: more than two (dynamic), more than one (fixed) |
| Sideways touchpad swipes in the app grid | appDisplay.js / workspacesView.js swipe trackers | ✅ over the apps they turn the pages; over the small workspaces above them (and everywhere else) they switch workspaces (keys.conf gestures: swipe_left / swipe_right). Two-finger scrolling: pages over the apps, workspaces over the rest |
| The battery in Quick Settings opens Settings › Power; Wi-Fi and Bluetooth Settings open theirs | status/system.js (gnome-power-panel.desktop), network.js, bluetooth.js | ✅ a running Settings is told the panel and raised (one Settings, as gnome-control-center) |
| An X11 program that hides the frame (Steam) never shows ours first | kwin x11window.cpp (Motif::noBorder read before mapping) | ✅ the window is held (pleamar-wm's pending) until the hint is read, 400 ms at most; known programs decided from a cache at once |
| Fullscreen (Super+F, and leaving it) animates | windowManager.js _sizeChangeWindow (WINDOW_ANIMATION_TIME 250 ms) | ✅ the box eases between its own and the whole monitor in 250 ms, as maximize does; what is under it stops being drawn (scanout) only once it is full; a program that opens fullscreen does so at once · 🟡 the content is the live window stretched, not GNOME's fading snapshot of the old size on top |
| Every window has Adwaita's corners | libadwaita $window_radius (15 px); .maximized/.tiled/.fullscreen square | ✅ by choice (the user's): all floating windows are clipped to 15 px, whatever draws them (GNOME rounds only libadwaita/GTK 4 windows, mutter clips nothing); maximized, tiled and fullscreen windows square and unclipped (scanout kept). The shadow of a window with our title bar now covers the whole window |
| GTK programs' own title bars: Adwaita, close only | GNOME's defaults (gtk-theme Adwaita, button-layout 'appmenu:close') | ✅ set at each start over Plasma's Breeze (tools/gtk-look.py) |
| Moving a window to a workspace by key takes you there with it | windowManager.js actionMoveWindow (activate_with_focus) | ✅ Super+Shift+Home / Page Up / Page Down (and any "Move window to workspace N"): the window stays put while the workspaces slide (250 ms) and keeps focus; when it leaves its workspace empty, that one dries up mid-slide without the view turning back |
| Windows dragged between workspaces in the overview | windowPreview.js makeDraggable, dnd.js, workspace.js / workspaceThumbnail.js acceptDrop | ✅ past 8 px the preview turns translucent (100/255), shrinks to 256 px about the grab point in 250 ms (EASE_OUT_QUAD) and follows the pointer; its overlay and the others' hover overlays hide; the cursor says move over a thumbnail or the workspace peeking at either side, no-drop elsewhere; dropped on one it moves there (the overview stays where it was), elsewhere it snaps back in 250 ms; a click still opens the window · ❌ dropping between thumbnails to make a new workspace |
| Notifications: banner and message list | messageList.js Message / NotificationMessage, _message-list.scss, _notifications.scss, dateUtils.js formatTimeSpan | ✅ one NoteCard for both (parts/notifications/message.plm): header with the app's icon (16 px, grey; the app's own or application-x-executable when the notification brings none), bold app name, the time ("Just now", "5 minutes ago"… refreshed every 30 s), round 28 px expand (only when the body does not fit) and close buttons always shown; content with the 48 px picture when there is one, the title in bold, the body on one line (up to 6 expanded); padding 6, radius 16 (18 in the list); the banner grows with its content; force-expanded apps and critical ones open expanded · fixed: the logic never heard the notifications (per-app switches did nothing) · ✅ grouping by app (messageList.js NotificationMessageGroup): an app's notes stack in the date menu, newest on top, two more peeking 10 and 10 / 1.4 px below, 6 px narrower each side, in the second- and lower-in-stack colours; a click on the stack opens it (200 ms out_quad, measured: 0.71 at 100 ms, 1 at 205 ms) with a header (the app's name, 20 px heavy, and the collapse button) and 15 px more under its last note; one group open at a time; it shuts with the menu (parts/datemenu/datemenu.plm, logic/notifications.luau `gid`/`gk`/`gn`; seen headless with a list handed through `text nt.fake`) · 🟡 the stack closes if its top note is dismissed while open (the group is named by its top note) · 🟡 the redesigned layout (ui.legacy off) keeps its flat list in Quick Settings · ✅ action buttons (up to three, under an expanded note) |
| Settings › Appearance › Style | cc-background-panel.blp, cc-background-preview.c | ✅ the previews' wallpaper fills its frame (declared 0, 0 with fit: cover; the background thumbnails too) · ➕ three styles instead of GNOME's two: Default (light programs, the shell's top bar, menus and notifications dark: theme/palette.plm sdk), Light (all light, color-scheme prefer-light) and Dark; each preview has the top bar's colour; Quick Settings' Dark Style turned off goes back to whichever of Default and Light was last chosen |
| Dash: an app's menu (right click) | appMenu.js AppMenu (favoritesSection, showSingleWindows), appDisplay.js AppIcon.popupMenu, _popovers.scss .app-menu | ✅ above the item, centred on it, 6 px from the dash; 15em to 27.25em wide, padding 6, radius 20, 1 px border, shadow; "Open Windows" heading and the item's windows (choosing one shows its workspace and leaves the overview), New Window (running, without a new-window action), the .desktop actions, Pin to Dash / Unpin, App Details (with GNOME Software), Quit (running); separators hidden where nothing is on one side; the item stays highlighted and its tooltip hidden while it is open; a click elsewhere or Escape closes it (Escape no longer also leaves the overview); fades and rises 6 px in 150 ms · ❌ long press, the GPU launch item, keyboard navigation · the windows listed are those pleamar-wm's dock counts for the item (the workspace shown) |
| Programs' names and icons (dash, switcher, app grid) | shell-window-tracker.c get_app_for_window, shell-app-system.c lookup_desktop_wmclass | ✅ a window's program matched to its .desktop file as GNOME does (app id, StartupWMClass, WM_CLASS with spaces as dashes) and further (Steam's rungameid shortcuts, the Name without spaces, the Exec): the dash's label and the switcher's are that file's Name ("Mina the Hollower", not MinaTheHollower) · every icon name found as a file (tools/icon-path.py, one walk per theme), so one only in an odd size still shows; one installed nowhere is application-x-executable, as GNOME draws it (the app grid is filled by logic/apps.luau now) · the overview's close button and title are drawn just above their own window, fullscreen ones too |
| App grid: keyboard | iconGrid.js, appDisplay.js (_keyFocusIn), St focus navigation, _drawing.scss focus_ring | ✅ Down or Tab from the search entry focuses the first app of the page; arrows move, across pages at the side columns (the page follows); Up from the top row returns to the entry; Tab walks forward; Enter opens; typing goes on to the search (logic/apps.luau puts the letter in the entry); the focused tile has the 2 px accent ring at 80 % over a 5 % accent tint · ❌ Shift+Tab, Home/End, the page dots and dash by keyboard |
| Screen share chooser | xdg-desktop-portal-gnome screencastdialog.ui, screencastwidget.ui/.c/.css | ✅ "Share Screen" window 660 wide: Cancel / Share (suggested, insensitive until chosen) in the header bar; the heading; Window / Display inline switcher when both may be shared; the windows as a boxed list (icon 32, title, check and 25 % accent tint on the chosen one); the displays as their shapes in a bordered box, the chosen one with a 3 px accent border, the primary with its black top; a single display chosen at once; Escape cancels; answers pleamar-wm with `pick`, and on Flamingo Plasma KDE's portal (tools/share-portal.py), where the heading names the app and "Remember this selection" is shown when the app asks for it (checked in a private KWin, 2026-12-16) · ❌ on pleamar-wm the requesting app's name and "Remember this selection" (it says neither), several displays at once, the monitors' real names and arrangement |
| New windows on screen | mutter constraints.c (onscreen, title bar visible) | ✅ a window bigger than the work area is given its size; one that will not shrink starts at its top left, title bar in |
| Top bar over fullscreen | (not GNOME: mutter keeps it hidden) | ➕ the pointer at the top edge slides the bar down over a fullscreen window; it leaves 400 ms after the pointer does, or when its menu closes |
| App grid from another workspace | overviewControls.js (thumbnails in the window picker only) | ✅ fixed: the workspace thumbnails no longer show over the small workspaces under the app grid; a neighbour's kept window slots are stored in card widths, so they fit the small and large cards alike |
| Appearance: themes | (not GNOME: Rewaita's palettes, src/themes/dark and light; Zorin OS's desktop themes, gtk-4.0 colours) | ➕ Style is one card of tiles, all drawn alike (tools/theme.py makes a picture of each): GNOME's Default, Light and Dark; Ubuntu's Yaru Dark and Light (its GTK 4 colours; its accents under GNOME's nine names: orange = Yaru's own, teal = prussian green, green = viridian, pink = magenta, slate = bark); Adaptive Dark and Light (matugen, from the wallpaper, following it; without matugen a dialog says so); Rewaita's 40 palettes, dark then light; Zorin OS's 16. A theme colours the shell and Settings (palette.plm th.*), GTK 4 (libadwaita's variables), GTK 3 (Rewaita's template) and KDE's colours (kdeglobals). With a Rewaita palette the accent swatches are its own (blue-1, blue-2, green-1, yellow-1, orange-1, red-1, purple-1, purple-2, dark-1, as Rewaita maps GNOME's nine); Adaptive and Zorin OS have a single accent of their own, so Accent Color goes |
| Appearance: live style | (not GNOME: GNOME leaves GTK 3 and Qt as they are) | ➕ A change of Dark Style, accent or theme reaches running programs at once: libadwaita by itself; GTK 4 and 3 re-read Flamingo's CSS (the high-contrast flip Rewaita uses); Qt through KGlobalSettings.notifyChange after kdeglobals is written. With no theme, GTK 3 and Qt take Adwaita's light or dark colours and the GNOME accent (theme.py live). Programs that cache colours at start (some Electron apps, Steam, GTK 2) still need a restart; Qt programs neither on KDE's platform theme nor a Breeze-based style do not follow |
| Search results: keyboard | search.js, St focus | ✅ the first result is the default (Enter from the entry opens it); Down or Tab moves the focus onto the results, Left / Right walk them, Up returns to the entry, Enter opens the focused one; typing (and Backspace) carries on in the entry; the focused tile has the 2 px accent ring |


## Window Button Layout (Settings › Appearance, 2026-11-30)

From Refine (widgets/window-buttons-row.blp, window_buttons_row.py), between
Accent Color and Background. Matches: the row (a small header bar with the
buttons each side and "Header Bar" in the middle; Hidden and the hidden
buttons; Reset, flat with edit-undo, only when not 'appmenu:close'), the menus
(Move Left / Move Right / Hide; Move to Left Corner / Move to Right Corner),
moves crossing the title into the other side's inner end, ids it doesn't know
(appmenu) kept in place, an empty side showing the dimmed drag handle.
Missing: dragging buttons between sides (the menus do every move). The
edit-undo and list-drag-handle icons are drawn here (no icon theme on the
system has them). Our own title bars (programs that let us draw the frame)
follow the layout: minimize, maximize/restore and close, 34 px apart.

## Overview hover, accents, Dark Style (2026-11-30)

- Overview: a hovered preview grows 5 px each way about its middle
  (windowPreview.js WINDOW_ACTIVE_SIZE_INC, 200 ms); ours rides the 200 ms
  overlay spring (critically damped, not EASE_OUT_QUAD exactly).
- Accent Color: a palette theme shows all its own accents (up to 16, wrapping),
  not GNOME's nine. GNOME's accent-color is set to the nearest of its nine.
- Quick Settings › Dark Style with a theme on switches to the theme's other
  variant (themes/accents.json pairs), else takes the theme off for GNOME's style.
- Flamingo Settings' header bar follows button-layout; minimize and maximize
  are asked as any window asks (xdg-shell, `minimize self` /
  `toggle maximize self`, 2026-12-04). The window manager now tells every
  window when it has it maximized (`maximized:` on its `window`), so the
  maximize button turns into restore, in Settings and in GTK / libadwaita
  programs alike. Settings can be made as small as AdwApplicationWindow
  allows (360 × 200). It carries itself by its header bars and maximizes on
  a double press there (`handle: self`, `on double`), as libadwaita does;
  before, the window manager's own zones over its header bars caught every
  press there, so the header bar's minimize and maximize buttons, menu and
  switches could not be clicked (checked headless: maximize, the restore
  icon, carrying it).
- Program drags (a file out of a window, `win.dnd`): the hot corner, the
  previews (750 ms) and the workspace thumbnails answer them as GNOME 51
  does (overview.js, layout.js, workspaceThumbnail.js). Not yet tried with
  a real drag: headless input cannot start one.

## App Indicators (2026-11-30)

Settings › Appearance › App Indicators (under Window Button Layout): where the
tray's icons go — Background Apps (Quick Settings, GNOME's row and menu),
Topbar Icons (as the AppIndicator and KStatusNotifierItem Support extension:
left click the menu, or activate when there is none; middle click secondary;
right click the menu; wheel scrolls), or Tray Menu (a chevron opening a grid,
as Windows 11's hidden icons: left click activates, right click the menu).
Monochrome Icons tints them in the theme's text colour. Item menus are popup
menus from com.canonical.dbusmenu, one level of submenus shown indented under
their title. Passive items are hidden. Checked with a test item
(.status/sni/sni.py): all three modes, the menu, a pick reaching the program.

## 2026-11-30 (evening batch)

- App grid folders (appDisplay.js AppFolder / AppFolderDialog): folders by
  freedesktop main category at first (one per category with three apps or
  more: Utilities, System, Development, Graphics, Office, Games, Sound & Video,
  Internet, Education, Science; GNOME starts with only Utilities and System),
  mixed with the apps alphabetically; a 2 x 2 icon of the first four apps;
  the dialog with its name, rename (pencil: the entry starts empty, the name
  as its placeholder) and delete (trash; GNOME has no delete button, it
  deletes a folder when its last app is dragged out, which also happens
  here); dragging an app onto a folder, onto an app (a new folder named after
  a category both share, else "Unnamed Folder"), out of the dialog. Missing:
  reordering the grid by dragging (GNOME's app-picker-layout); folders can't
  be dragged.
- Search: while there are results the entry is passive and Left/Right move
  among them at once (GNOME moves the entry's caret); typing still searches.
- Wallpapers: hovered, a remove button; an added one is deleted, an installed
  one hidden (~/.config/flamingo/hidden-wallpapers).
- Video wallpapers: played in the scene by pleamar's `video` service (since
  2026-12-04; mpv before) and drawn where the picture would be on the desktop
  and the overview's cards; the thumbnails, lock screen, screen-blank curtain
  and login screen draw its still frame. Paused under maximized and
  fullscreen windows.
- Workspaces: `workspaces kept`, the empty ones closed by the shell as mutter's
  dynamic workspaces do, so an empty second workspace can be reached with no
  windows open.
- Mouse & Touchpad › Middle Click: Paste / Autoscroll (GNOME's
  gtk-enable-primary-paste and the Gecko browsers' prefs; Qt programs still
  paste: pleamar-wm can't turn the primary selection off as KWin does).
- The overview opens at every login (the start marker names the window
  manager's process, not just the runtime folder).

## Desktop layouts (2026-11-30)

Settings › Appearance › Layout (Zorin Appearance › Layout), parts/layout.plm:
- GNOME: as before.
- Taskbar (Simple Taskbar's Taskbar mode): the top bar moved to the bottom,
  48 px: a start button (the theme's start-here / distribution logo, else the
  app grid icon), the dock's items as 48 px buttons with a running line (the
  accent and longer for the focused one; a click on the focused single window
  minimizes it), the tray, the system menu and the clock at the right end.
  Quick Settings, the calendar and the tray's menus open upwards. Super opens
  the start menu. Missing: window titles beside the icons, Show Desktop,
  hover previews, drag-to-reorder.
- Start menu (Zorin Menu / ArcMenu Zorin layout): categories with the icon
  theme's colour category icons, a category's apps with Back, search (Enter
  opens the first), the user, places, Store (the chosen app store,
  when there is one), Settings, Appearance; Log Out, Lock, Restart, Power
  Off. Keyboard navigation of the list is not there yet.
- A middle click where the taskbar is empty opens the overview (Flamingo's).
- Top Bar & Dock: the dash, always shown and fixed at the bottom (48 px icons);
  windows keep its room.
- Ubuntu: a dock as tall as the screen along the left, Show Apps at its end,
  the running dots at the left in the accent; windows keep its room. The
  overview still lays itself out as GNOME's (the dock sits over its left edge).
Both docks open the app menu on a right click (beside a left dock).

## Indicators and modals (2026-11-30)

Checked against gnome-shell main on GitHub (the GitLab copy was unreachable;
main, not the 51.1 tag).
- Top bar, in panel.js's order: the microphone (only while something records;
  `$privacy_indicator_color` unless muted), network, Do Not Disturb, Bluetooth
  (powered and something connected), volume, system. Then, left of the quick
  settings, keyboard and accessibility (below), then the tray.
- Quick Settings: the microphone slider under the volume one, while there is
  a microphone (mute on its icon).
- Wrong password: the entry wiggles (animationUtils.js: −6 px in 65 ms
  ease-out-quad, ±6 px four passes of 65 ms linear, back in 65 ms
  ease-in-quad), on the polkit dialog and the lock screen.
- Run dialog, Alt+F2 (runDialog.js): "Run a Command", the entry, "Press ESC to
  close" or the error in its place (wrapping); Close. Enter runs (split as a
  shell would, ~ expanded), and on failure tries the text as a file or folder
  (from home) with its default app; Ctrl+Enter runs it in the terminal; Up /
  Down the history (512, no repeats back to back); Tab completes programs in
  PATH, or files once there is a "/". Left out: the internal commands (lg, r,
  rt, debugexit), which are gnome-shell's own.
- Lock (screenShield.js): it slides down from above in 250 ms, ease-out-quad,
  and the session locks when it lands; unlocking it slides up in 300 ms. The
  slides are drawn on the session's surface (ext-session-lock shows nothing
  else while it is up). Locks from the power menu and suspend are at once.
- Idle: after Screen Blank's time a black lightbox fades in over 10 s
  (ease-out-quad) and takes input (any lifts it); then, with
  lock-enabled, the session locks (after max(10 s, lock-delay)) and stays
  black until touched; the monitors go off then (`idle off-after` = Screen
  Blank + 10 s). Not while a window is fullscreen here (no idle inhibitors in
  pleamar). Whether a key typed into a window counts as activity is up to
  pleamar-wm's idle (`on idle for`).
- Suspend and lid: tools/sleep-watch.py holds logind's sleep delay inhibitor,
  locks on PrepareForSleep and lets go once the lock is up; logind's Lock /
  Unlock session signals (loginctl lock-session, HandleLidSwitch=lock) lock and
  unlock.
- Keyboard indicator (keyboard.js), with two or more sources: the short name
  ("en", "es"), its menu with the sources and the check on the one in use,
  "Show Keyboard Layout" when tecla is installed. pleamar-wm keeps the XKB
  group and says nothing of it: the shell counts Super+Space
  (grp:win_space_toggle, which it hears too), so the menu cannot pick a
  source (the other rows are insensitive), and the InputSourcePopup switcher
  is not there.
- Accessibility indicator (accessibility.js): shown with a feature on or
  always-show-universal-access-status; High Contrast, Large Text (1.25), and
  Screen Reader when Orca is installed. The compositor's features (zoom,
  screen keyboard, visual alerts, sticky/slow/bounce/mouse keys) are left out.

## Settings: Network, Apps, Search; the overview's search providers (2026-11-30)

Read from gnome-control-center main's .blp files (fetched raw from the GitHub
mirror) and gnome-shell main's search.js / _search-results.scss.
- Sidebar: Network after Wi-Fi; Apps, Notifications, Search as one section
  (cc-panel-list.c). It scrolls now.
- Network, Apps, Search: as docs/settings-map.md lists, item by item.
- Overview search: the apps' card (.search-section-content: the system overlay
  colour, radius 24, padding 12; 1044 px at most, 12 px in) and under it one
  card per provider: the provider (32 px icon, its name and "N more", 120 px)
  and up to 5 results (24 px icon, the name, the description's first line in
  the insensitive colour). Providers in Settings' order; App Search off shows
  none. Clicking a result activates it in its app (ActivateResult); the
  provider's own tile opens the search there (LaunchSearch). Down from the app
  tiles walks the results, Enter opens one. Left out: the description's term
  highlighting, the column right after each title (descriptions line up in a
  column instead), subsearches (each keystroke asks afresh).

## Accessibility, Privacy & Security, System › Date & Time (2026-12-01)

From gnome-control-center main's .blp/.c files (panels/universal-access,
panels/privacy, panels/system/datetime, secure-shell), fetched raw.
- Those panels' pages are drawn from lists (settings/listpage.plm): switch,
  list, scale, button, entry, expander, drop-down, toggle-group, copy and
  placeholder rows, groups with titles and descriptions. Descriptions'
  lines are estimated (about 95 characters a line).
- The top bar's clock now follows GNOME's clock keys (clock-format,
  weekday, date, seconds) instead of a fixed 24-hour clock; the calendar
  follows week-start-day (or the locale's first weekday) and shows ISO week
  numbers with show-weekdate.
- Time zones: tzdata's zone list by city (GNOME uses libgweather's cities).

## Tiling, and themes' top bar and dock (2026-12-01)

- Quick Settings › Tiling (Flamingo's own toggle, after Do Not Disturb; GNOME
  has none): on, every window in the layout (not dialogs, not put away) gets a
  tile 8 px apart, without our title bar, and programs' own title bars lose
  their buttons (button-layout ':' while it lasts: tools/gtk-look.py
  --tiling; the layout chosen in Appearance comes back after). Its menu:
  Tiling (master and stack) or Scrolling (half-width columns in a strip,
  the focused one centred). Windows ease to and between their tiles in
  250 ms; moving and resizing by hand are off while tiled. Off, each window
  goes back to the box it had floating, or the centre of the work area.
  Kept in settings.conf (`tiling`, `tiling_layout`).
- Themes: a dark theme's top bar and overview background take its darkest
  colour; Yaru's top bar is Ubuntu's black (white text) and its dock (the
  dash and the layouts' docks) Ubuntu's dark aubergine, #2C001E.

## Quick Settings: GNOME's other toggles (2026-12-01)

From gnome-shell main's js/ui/status/ (powerProfiles.js, nightLight.js,
backlight.js, rfkill.js, volume.js) and panel.js's order: network,
bluetooth, Power Mode, Night Light, Dark Style, Do Not Disturb, Keyboard,
Airplane Mode (then Flamingo's Tiling).
- Power Mode (power-profiles-daemon over D-Bus: tools/qs-system.py): the
  profile's name and icon; checked unless Balanced; the toggle goes to
  Balanced and back to the last other one; its menu lists the profiles
  (Performance first) with the check, then Power Settings.
- Night Light: on/off (settings.conf `night_light`), its colour from
  `night_light_temperature` (2700 K, GNOME's default). pleamar-wm takes no
  gamma ramps, so it is a multiplied full-screen tint over everything the
  scene draws, easing in over 2 s. Its schedule (Settings › Displays) is not
  built yet.
- Keyboard: UPower's keyboard backlight; off or back to the last level; its
  menu is the slider (stepped to the device's levels).
- Airplane Mode: shown while every radio is blocked (rfkill); turning it off
  unblocks them.
- The volume and microphone sliders get their menu button with two or more
  devices: Sound Output / Sound Input, the devices with the check, Sound
  Settings.
- Not here: Auto Rotate (no accelerometer / iio-sensor-proxy on this
  machine), the camera / location / remote access / thunderbolt indicators.

## System: Region & Language, Users, Remote Desktop (2026-12-01)

From gnome-control-center main: panels/system/region/ (cc-region-page,
cc-format-chooser, cc-format-preview), panels/common/cc-language-chooser,
panels/system/users/ (cc-users-page, cc-user-page, cc-avatar-chooser,
cc-password-dialog, cc-add-user-dialog), panels/system/remote-desktop/.
- Region & Language: GNOME's groups, rows and banner. Locale names come from
  iso-codes ("Language (Country)", the formats row shows the country), else
  glibc's locale sources. The chooser lists the installed locales (`locale
  -a`); GNOME's "More…" (every locale) has nothing to add when only the
  installed ones can be used. The Formats preview uses GNOME's formats (%x,
  %X, %c, "%'.2f" of 123456789.00, US Customary / Metric, the paper's name).
- Users: the page is GNOME's current-user page with Other Users and Add User
  under it. Avatars without a picture are libadwaita's: the initials over one
  of its 14 gradients, picked by g_str_hash of the name (drawn to a PNG by
  tools/users.py, so the 32 px rows use the same picture). Stock avatars are
  GNOME's /usr/share/pixmaps/faces when installed, else Plasma's
  /usr/share/plasma/avatars (KWin's desktop's own). A file is cropped to its
  centre square (GNOME shows a crop dialog). The password strength bar uses
  a length-and-kinds estimate (libpwquality is not installed); its hints are
  GNOME's wording. GNOME's "Unlock…" infobar is not drawn: each change asks
  polkit itself, through the shell's dialog. Hidden as GNOME hides them: Automatic
  Login for "set at next login" and locked accounts; Administrator when it
  would demote the only administrator.
- Remote Desktop: GNOME's Desktop Sharing page adapted to `pleamar-wm
  remote` (a web page, password plus authenticator code, on 127.0.0.1): no
  view switcher (Remote Login, RDP logins to a new session, has no
  counterpart), no Username (there is none), no Verify Fingerprint (no TLS
  certificate of its own: the tunnel encrypts). The password and code key are
  only kept as a hash, so they show once, when made (Generate New Password).

## Displays and Night Light (2026-12-01)

From gnome-control-center main: panels/display/ (cc-display-panel,
cc-display-settings, cc-display-arrangement, cc-night-light-page), shell/
style.css (display-arrangement, .monitor-label, .night-light-temperature),
and gnome-shell's windowManager.js DisplayChangeDialog.
- The monitors are pleamar-wm's, through wlr-output-management (the protocol
  wlr-randr and kanshi use): tools/displays.py speaks it directly. A
  monitor's mutter "modes" are its heads' modes; VRR is the head's
  adaptive-sync state rather than separate variable modes, so the expander's
  label is "Variable (up to N Hz)" (no minimum is reported).
- Scale follows mutter's supported scales (quarter steps, whole logical
  pixels, at least 800 × 480 logical). GNOME offers only whole scales unless
  fractional scaling is turned on; pleamar-wm scales fractionally, so they
  are all offered, as KDE does.
- Apply: GNOME's header bar, then the shell's 20-second dialog, as mutter
  and gnome-shell do. "Keep Changes" writes session.conf's `monitor` lines
  (pleamar-wm's own way to remember them; mutter keeps monitors.xml).
- Left out, as pleamar-wm cannot do them: Join / Mirror (no mirroring),
  Primary Display (the top bar is on every monitor), turning a monitor off
  from Settings (pleamar-wm refuses it; a monitor's settings page shows its
  switch on and insensitive, as GNOME does for the last one), HDR, Adjust for
  TV, Auto Rotate.
- The arrangement is drawn as cc-display-arrangement draws it (fitted with
  0.66 of the largest monitor free around, the window's colour, 1 px border
  at 15 %, radius 5, the number in a #ddd circle). Dropping a monitor snaps it
  to the nearest place touching another, edges lined up when close.
- Night Light: the page is GNOME's. Its settings live in Flamingo's
  settings.conf (gnome-settings-daemon's schema is not installed). Sunset and
  sunrise use NOAA's equations as gsd does; the place is the time zone's
  city (tzdata), since there is no GeoClue. As in GNOME, Sunset to Sunrise
  needs location services on (Privacy & Security › Location); without them
  the Schedule row is hidden and the manual hours apply. The shell eases in
  over the hour before "from" and out over the hour before "to", as gsd's
  smear does. The tint itself stays a multiplied overlay (pleamar-wm takes no
  gamma ramps).

## Settings: search, main menu, Device Security (2026-12-01)

From gnome-control-center main: shell/cc-window.blp, cc-panel-list.c,
shortcuts-dialog.blp, cc-application.c; panels/privacy/firmware-security/.
- Search: GNOME's GtkSearchBar slides in under the sidebar's header bar;
  matching and sorting are cc-panel-list.c's, with every panel's Name,
  Comment and Keywords copied from GNOME's .desktop files. GNOME also starts
  a search when typing anywhere in the window (key capture); here only the
  button and Ctrl+F do.
- Keyboard Shortcuts: Adw.ShortcutsDialog's sections and rows, accelerators
  drawn as keycaps; its own search field is left out.
- About Settings: Adw.AboutDialog's layout, with Flamingo's own details
  (no version, website or issue tracker of its own yet); Legal names the
  icons' licence.
- Help opens gnome-help's prefs page in yelp when both are installed, else
  the same page on help.gnome.org.
- Device Security: the page, its cards, its three dialogs and the technical
  report are GNOME's, from fwupd (`HostSecurityId` over D-Bus, `fwupdmgr
  security --json`). The events' success mark is object-select (GNOME's
  check-plain is not in Adwaita any more). The toast is drawn inside the
  dialog, as AdwToastOverlay does.

## The monitors off when idle (2026-12-01)

gnome-shell fades the screen at idle-delay and mutter's DPMS turns the
monitors off. Flamingo's fade is the shell's (parts/lock/curtain.plm); once
it is black, tools/idle-power.py turns every output off through
wlr-output-power-management, and the first input (ext-idle-notify's
`resumed`, or the shell's own handlers clearing the black state) turns them
on. Fullscreen windows hold it off, as they hold the fade.

## The redesigned flyouts: GNOME Design Dreams concepts (2026-12-02)

Not GNOME 51 by design (CLAUDE.md §1, the owner's exception). GNOME 51's own
Quick Settings, date menu and search stay behind Legacy Flyouts and are
unchanged. Reference: the four concept images the owner supplied; sizes,
colours, icons and type from GNOME 51's tokens.

| Piece | Matches the concept | Approximate / missing |
|---|---|---|
| Battery icon | the owner's design (not GNOME's): a grey outline and nub (icons/w/flamingo-battery*.svg, drawn for Flamingo), the level filled inside: red up to 10 % with an alert mark, yellow up to 20 %, green with a bolt while charging, else the foreground; in the top bar and Quick Settings | the lock screen keeps GNOME's battery icons (its changes are tested apart, CLAUDE.md) |
| Quick Settings header | battery pill, then edit (pencil), Settings, Lock, Power | — |
| Headphones' and controllers' batteries | the owner's (2026-12-17), not GNOME's, in both flyouts: at most two, headphones first (logic/devicebattery.luau: BlueZ's for headphones, the kernel's for controllers, tools/device-battery.py). Without a battery of its own the computer shows them in its place, on the bar (the power icon's) and in Quick Settings; a laptop shows one, beside its battery, in Quick Settings only. Two, with the whole system row, have a row of their own with the devices' names. A press opens Settings › Bluetooth | the laptop's was not seen (no laptop here); a device that reports no percentage is not shown |
| Edit mode | "Quick Settings" title and a close button; the toggles stop working as toggles and can be dragged: onto another to take its place, to an empty place for the end, or into the Inactive section under the grid (hidden outside edit mode); − and + move one between the grid and Inactive. Saved in settings.conf `qs_order` and `qs_hidden` | the concept splits the inactive toggles into sections (Connectivity, Device); here they are one Inactive section. The others do not slide out of the way during a drag: an accent outline shows where it will land |
| Screenshot toggle | in the grid, closes the menu and takes one | — |
| Sliders | the concept's bars: the whole row is the slider, filled with the accent from the left, the icon inside the fill, the menu arrow at the right end | no mute button: drag to the left end (GNOME 51's icon button stays with Legacy Flyouts) |
| Volume panel | the arrow is always there; output devices with the check, then Applications: each stream's icon (click: mute), name and slider; Sound Settings | input devices stay on the microphone's own arrow (as GNOME) |
| Media player | the concept's: cover, title, artist, previous / play-pause (wider) / next under them, how far into the song along the bottom (carried on a clock that runs only while it plays and is seen) | one player (pleamar's `media`) |
| Compact | with three notifications or more: no sliders, the toggles as a row of circles (a click does the toggle; no menus), the player as a strip with play-pause and next, "Expand Settings" (back to the full menu until it closes; "Collapse Settings" then), up to four notifications | — |
| Edit mode wiggle and drag | every toggle and badge rocks while editing (on a clock that stops when not editing); the dragged toggle is a copy drawn over everything, its place left faint, an accent outline where it lands | — |
| Notifications | in Quick Settings: a heading with Clear, the newest two, "N More Notifications" (up to five, scrolling) | the concept's grouped stack is not drawn; an expanded body is measured at the date menu's width |
| Calendar | the weekday (accent) and the date, the weather card, the events of today and the seven days after (titled "Events", each with its time or All Day and its date; at most 8), the month in a card, world clocks in a card | each section only with its source (tools/today.py); none is set up on this machine, so only the date and the month were seen with real data; the weather card was checked headless with values set by hand; without GNOME Weather the weather card asks for it ("Requires GNOME Weather" and an Install… pill that opens its page in the chosen app store, tools/store.py; with no store, only the words), and with it but no place chosen it says "Select weather location…" and opens Weather, as weather.js's section does; the whole card is a button (opens GNOME Weather once there); seen headless asking for it; events and clocks are untested against EDS / GNOME Clocks |
| Search | floating over the overview (the workspaces stay, dimmed to 55 %), one panel under the entry: the apps' tiles (64 px), the calculator's answer as a card, then each provider: its name, "Search in …" (the provider's own search), its results in a card with lines between | rows show the provider's 24 px icon in a 40 px tile, not a thumbnail; no per-row "open folder" button. Checked headless with sample sections (an experiment copy), as only Firefox's provider is installed here |
| TV Mode | removed (the owner, 2026-12-03): its part, logic and Quick Settings tile are gone; it freed 1,404 of the session's properties |
| App switcher (Alt+Tab, Super+Tab) | the owner's Design Dreams mockup (parts/wm/switcher-dream.plm, from its .src through tools/expand-lets.py): the wallpaper over the windows under the top bar; a grid of cells (three to a row up to six, then four, then six), each the app's most recent window live and bottom-aligned, the app's icon on its bottom edge; an app with several windows shows two more behind it, smaller and darker, to either side, and a chevron; the chosen cell has a light 3 px ring 8 px out and its window's title in a dark pill; Down opens the stack into its windows (Left/Right, a click), Up goes back; same keys, order and commit as the GNOME switcher | the mockup has no sizes: proportions measured from it (a cell 19.5 % of the width, 3.5 % apart); its Files windows shown one per cell were read as the expanded stack; the fade is the old switcher's 100 ms; seen headless (two apps, a stack of three, Down) |

## The screenshot tool (2026-12-02)

Not GNOME 51's screenshot UI (its Selection / Screen / Window buttons): the
owner's design, in GNOME's look (parts/screenshot/screenshot.plm,
logic/screenshot.luau, tools/screenshot.py). GNOME 51 had no replica here
before; it is the same with Legacy Flyouts on.

| Piece | Done | Approximate / missing |
|---|---|---|
| Opening | Print (and Quick Settings' Screenshot): the screen is taken first and shown frozen; Shift+Print takes the screen at once, Alt+Print the focused window | — |
| Choosing | the window under the pointer gets an accent border (its corners): a click takes it; a drag draws a box (its size beside it): letting go takes it; a click on no window, or Enter, takes the screen; the rest is dimmed | the frozen picture and the window boxes are the first monitor's only (screen.index 0): on several monitors grim's picture is of them all, and the tool assumes the first is at the top left |
| The bar | Show Pointer, Save to File (off: the clipboard only), Floating Window (a window cut out with its own corners on nothing, with a soft shadow; also for a window recorded: a video is a transparent WebM, a GIF an animated WebP; on Plasma a window's recording follows it, KDE's portal giving its own stream), Cancel; the switches are remembered | the shadow is drawn by Pillow like Adwaita's (0 2 14 at 32 %), not the window's own; a window partly covered is taken as it shows in the frozen picture |
| After | copied (and saved) at once; the editor opens: Pen, Highlighter, Arrow, Box, Redact (pixelated), six colours, Undo (Ctrl+Z), Close, Done (copies and saves again, with what was drawn); GNOME's notification "Screenshot captured" when it closes | no text tool, no crop in the editor. Checked headless with a saved picture instead of grim (an experiment copy): choosing, the window's border, taking a window, the editor and the pen; the Pillow side (corners, shadow, every annotation) checked on its own. grim and wl-clipboard are not installed here, so a real capture and the clipboard are untested |
| Image / GIF / Video (2026-12-15) | a three-way selector at the bar's start (a trough, the chosen one raised in the accent, sliding 200 ms); GIF and Video record what is chosen (a box, a window, the screen) with Quick Settings' Screen Record (tools/screenrec.py: wf-recorder with `-g`; on Flamingo Plasma the portal's monitor, cut to it by ffmpeg when it stops), stopped from the top bar's indicator or Quick Settings; a GIF (15 frames a second, at most 960 px wide, its own palette, no sound) is saved beside the screencasts and copied as a file; the selector goes back to Image every time the tool closes; the four switches are dimmed and still while GIF or Video is chosen | the recordings have no editor and follow Screen Record's sound setting (a video) or none (a GIF); a window recorded is its box on the screen (what covers it is recorded too); Show Pointer does not apply to them (wf-recorder draws the pointer as it does). The GIF conversion was checked on a test video (crop, size, frames); a real recording from the tool is untested |
| Recording, and windows alone (2026-12-15) | while a GIF or video the tool started records, its box keeps an accent border and a pill holds the time, Cancel (stops, keeps nothing: `screenrec.py cancel`) and Done (stops and saves), under the box, else over it, else inside it; both on a surface recordings leave out (`captures: hidden`), so even inside the box they are not recorded. A window clicked (or Alt+Print) is taken alone: for a moment the shell draws it above every other window, shows the frozen screen meanwhile on a surface pictures leave out, and grim takes its box live, so what covered it is not in the picture | seen headless: the border and the pill placed under a box. Not yet tried live: a window taken alone, and Cancel / Done on a real recording. A window's picture still has what is above all windows over it (the top bar, when they overlap), and on Flamingo Plasma / Lite windows are still cut from the frozen screen |

## Options and fixes (2026-12-02, evening)

Flamingo's own additions (GNOME 51 has none of them), in GNOME's look:
- App grid: a right-click menu (Add to New Folder, Add to a folder, Rename
  Folder, Delete Folder; on the grid itself New Folder, an empty folder kept
  until used). The arrows, Tab and Enter now work inside an open folder (the
  grid's own keys no longer move behind it). Keys untested headless (the
  harness routes no plain keys).
- Settings › Appearance › Background: Wallpaper Fit (Fill, Fit, Stretch; the
  lock screen still fills). Adapt to Theme Colors is off and greyed with
  GNOME's own styles and Adaptive; Yaru recolours with Ubuntu's wallpaper
  purples (the brand palette) instead of its greys.
- Settings › Multitasking: Tiling (Focused Window Border in the accent, Border
  Size 1–8, Gap Size 0–32) and More (Focus on Click, on Hover, on Hover While
  Tiling: the window under the pointer gets the keyboard after 80 ms, not
  raised). Tiled windows (the layout and the screen halves) keep their
  rounded corners; maximized and fullscreen ones are square, as before.
- Super + right-drag on a window in the tiling layout moves the layout's
  split; a Super + mouse drag keeps going if Super is let go first (it used to
  be left half-done). Super on its own toggles the overview once, not once per
  monitor. Super+Left / Super+Right from one half to the other slides across.
- Three-finger swipes in the scrolling layout move one column; four fingers
  are always the workspaces.
- Tray Menu: icons dragged from the flyout onto the bar stay there; dragged
  off the bar they go back.
- Sleep and blanking: the monitors' power tool is started again if it ends;
  the curtain is lifted when the monitors wake on input; the shell and the
  monitors are compared every 3 s and put back in agreement.
Not reproduced here, so fixed from reading the code: the Super key that stops
answering (the per-monitor toggle and a drag left half-done were the two ways
found) and the sleep/wake failures; whether these were the causes on this
machine is not confirmed.

## Round of 2026-12-02 (night)

- **Desktop icons** (parts/background/background.plm, logic/desktop.luau):
  GNOME 51 has none; this follows the Desktop Icons NG extension's look
  (48 px icon, two-line label with a text shadow, columns from the top left),
  in Adwaita colours. Click selects, double click opens, right click gives
  Open / Move to Trash, or New Folder / Open Desktop in Files / Change
  Background…. Dragging an icon (2026-12-03) moves it: with Free Movement
  on it stays where it is let go; off, it takes the grid cell under it, an
  icon already there swaps places with it, and the others stay in their
  cells (`~/.config/flamingo/desktop-cells.json`, by column and row), as
  Desktop Icons NG keeps them. Tested headless: a drag one column right
  moved the icon and left the other in its cell. Approximate: no
  rubber-band selection, no rename, no drop-position preview while dragging. A video wallpaper sits under a zone now, so its player never
  shows or hides the pointer (and mpv runs with `--cursor-autohide=no`).
- **Screenshot › Annotate:** a fourth toggle (owner's design). Off, a capture
  is saved/copied straight away. Ctrl+C in the editor finishes (copies, and
  saves if Save to File is on).
- **Taskbar layout:** notification banners come from the bottom right above
  the taskbar (at the screen's edge while it is hidden, pushed back with it as
  it comes); Super opens the start menu and Super again closes it, while
  a quick double tap (within 400 ms, GTK's double-click time) goes on to the
  overview; the start menu's Appearance item is now Overview. The taskbar
  (bar, start button, apps, clock and status area) fades out with the
  overview, which has its own dock there (owner's design, 2026-12-03).
  Tested headless: tap opens, a slow second tap closes, a double tap opens
  the overview with the taskbar gone.
- **Window management cleanup (2026-12-03):** a click on a maximized or
  tiled window's title bar no longer restores it; it leaves the edge only
  once dragged 4 px (mutter's threshold), under the pointer at the same
  share of its width. Double-click to maximize works (the release used to
  undo it). Releasing an edge resize ends it (wm.rsw stayed set, which
  kept focus-follows-mouse off for good). The title-bar buttons are one
  component (WinBtn); every carry handle (our title bar, Settings' header
  bars, the program's own, Super + left button) shares one set of rules;
  the three hit tests are one pass; the empty-workspace check is one
  sorted pass instead of 15 × 16 terms. Immersive Workspace: a window's
  kind is waited for (300 ms) before a fullscreen one counts as a game.
  Tested headless: click, double-click, drag off a maximized window,
  the maximize and close buttons, an edge resize, Super-drag, workspaces
  drying up, a game going to and leaving the Immersive Workspace.
- **Login screen** (sddm/flamingo, an SDDM theme; installer question
  "sddm"; 2026-12-03): GDM 51's login dialog remade in QML. User list (25em,
  64 px avatars, bold names, "Not listed?"), the auth prompt (160 px avatar,
  the name at 20 pt, back button, 3em entry with radius 12 and the next
  arrow inside, the message 2em under it, a shake and "Sorry, that didn’t
  work. Please try again." on a wrong password, caps-lock warning), Login
  Options (sessions) bottom right, the clock and a power menu on a
  transparent top bar, the logo if theme.conf names one. Colours follow
  Flamingo (dark or light, the accent, a palette theme's colours) and the
  wallpaper is shown blurred and dimmed as on the lock screen
  (tools/greeter-sync.py → /var/lib/flamingo-greeter, kept current by
  logic/greeter.luau); GDM itself is always dark and plain. Checked with
  SDDM 0.20's Qt 5 greeter in test mode (dark, light with a wallpaper and
  red accent, a user picture, the power menu, the prompt): screenshots
  compared with GDM's layout. Not run on SDDM's Qt 6 greeter (Arch) nor on
  a real login. Approximate: the top bar has no network/volume/battery
  icons (SDDM gives a theme none), no fingerprint or smart-card options, no
  banner message.
  2026-12-03, after the first real login: the user's picture now reaches
  SDDM (greeter-sync copies AccountsService's IconFile, or ~/.face, to
  /var/lib/flamingo-greeter/faces/USER: SDDM reads only
  /var/lib/AccountsService/icons, and AccountsService had kept a stock
  picture where it was); Flamingo's Default style counts as dark (only Light
  makes it light); the user list's names are %title_3 (15 pt bold) 18 px
  from the avatar (.user-widget.horizontal); the bottom-right group is GDM
  50+'s: the accessibility button (a two-column quick-toggle menu: High
  Contrast and Large Text, the two the greeter can apply itself; GDM has ten)
  and the cog-wheel Login Options button, fading in (200 ms) while a user is
  chosen and there is more than one session, its menu a "Session Type"
  section with the chosen one checked. Log Out now ends pleamar-wm itself
  (the scene's `quit`): logind's terminate-session killed SDDM's helper,
  which SDDM 0.21 takes as a crash, leaving a black screen.
- **TV Mode** (removed 2026-12-03, at the owner's word; what follows describes
  what it was) (Quick Settings › TV Mode; owner's design, not GNOME's;
  parts/tv/tv.plm, logic/tv.luau, 2026-12-03): a 10-foot home over the
  desktop in Google TV's layout (the focused item's name in large type,
  rows of wide cards: Open with live windows, Favorites from the dash's
  pinned apps, Games, an 8-column Apps grid; one focus ring gliding between
  cards) with a Steam Big Picture-like side menu (Home, Settings, Lock,
  Suspend, Restart, Power Off, Exit TV Mode). Arrow keys, Return, Escape /
  Backspace; a controller's cross or left stick, A, B / Start, Guide; the
  pointer. A program opened from it is shown alone, fullscreen; Super or
  Guide goes home and back. The Immersive Workspace and the overview stand
  aside while it is on. Nothing is built until it is first turned on (the
  rows, their icons, the controller watch), and the rows are emptied when
  it goes off. Tested headless with the keyboard: rows and grid moves, an
  app opened fullscreen, Super home and back, the side menu. Not tested: a
  controller (none here), the pointer, Restart / Power Off from it, and
  the toggle's place in Quick Settings on screen.
- **Round of fixes (2026-12-03, morning):**
  - Lock screen: the battery is drawn as the top bar draws it (Flamingo's
    glyph with the redesigned flyouts) and its percentage follows Show
    Battery Percentage; before, only the legacy icons were there.
  - Settings › Appearance › Theme › Login Screen: SDDM's themes
    (`/usr/share/sddm/themes`), set with pkexec in
    `/etc/sddm.conf.d/flamingo-theme.conf`. When another display manager
    runs (here Plasma Login Manager), the row says it isn't used.
  - Immersive Workspace: a window that counts must be a game (Categories
    Game, a Steam game) or a program with no .desktop file, fullscreen in
    its first 10 s; another program only when it opens fullscreen (2 s);
    a terminal never (fullscreening fish in Alacritty sent it there).
    Nothing is moved in or out: the move keys and the overview's drag
    refuse it, and a window moved some other way is sent back. In the
    overview the top bar shows over its fullscreen game (it stayed slid
    up: tb.dy now counts ov.t). Tested headless: a fullscreen terminal
    stays; an unknown program opening fullscreen goes; the top bar shows.
  - Ambilight: four copies of the picture, each larger, fainter and
    drifting its own way under a wider frosted sheet (blur 5), so the glow
    has no edge; a 24 s idle drift (a posture: the scene rests when it
    isn't shown); new pictures cross-fade in 1.2 s, one every 1.5 s at
    most. Not seen with the real thumbnails (the headless service shows the
    live desktop's).
  - Advanced Layout Settings › Window Previews (Dash to Panel's): resting
    500 ms on a taskbar or dock item with windows shows them live with
    their titles; click brings one, × closes it; gone 300 ms after the
    pointer leaves the bar/dock and the previews. Tested headless (two
    terminals on the taskbar). Each title has its app's icon on its left
    (16 px, the window's own icon as the overview shows it, `wicon.N`), the
    two centred together, regular weight (2026-12-15).
  - Multitasking: Hot Corner and Hot Edge are one row, "Open the Activities
    Overview from a Screen Edge": a switch, and the two as Scroll
    Direction's options (CcSplitRow look). Hot Edge has no GNOME picture:
    a small drawing of a screen with its bottom edge lit.
  - Settings: the mouse's back button (XF86Back) goes back like Back and
    Alt+Left. The on-screen Back worked on every panel when tried.
  - Video wallpapers: a still frame (tools/wall-still.py, ffmpeg, cached in
    ~/.cache/flamingo/wall-still) becomes wall.path, so it shows until mpv
    is up, if mpv fails, and wherever a picture of the wallpaper is used.
- **Advanced Layout Settings** (Settings › Appearance, under Layout;
  owner's design, 2026-12-03): an AdwPreferencesDialog-like window with a
  view switcher (Panel & Dock, Start Menu) holding the options of Dash to
  Panel, Dash to Dock and ArcMenu that Flamingo's layouts can use (list in
  docs/settings-map.md). Rows a layout doesn't use are dimmed and inactive.
  Checked headless: the dialog on both pages; a 40 px taskbar with the Show
  Apps start icon, dots and 60 % background; Top Bar & Dock extended edge to
  edge with 40 px icons, no Show Apps, 70 % background. Not seen: the line
  indicator on a dock with a running app; the menu height and Super Key
  Opens › Overview (wired as the GNOME layout's Super).
- **Super+T** (keys.conf `tiling_toggle`, Settings › Keyboard › Keyboard
  Shortcuts › Tiling › Turn tiling on or off): Quick Settings › Tiling on
  and off. The keys.conf rewrite that follows waits for Super to be let go.
  It replaces the second terminal key (Super+Return still opens one).
  Tested headless: on, then off again, no overview opened on the release.
- **Overview:** minimised windows leave the layout, so the rest fill the gap
  (GNOME 51 does the same).
- **Night Light:** moving Color Temperature in Settings shows the tint for
  2.5 s even outside the schedule, as gnome-control-center 51 does.
- **Quick Settings:** the edit-mode wiggle runs at about a third of its old
  speed. New toggle **Screen Record** (GNOME 51 has a screencast button in the
  screenshot UI instead, not a quick setting): menu None / System Audio /
  System Audio & Microphone, subtitle the choice or the elapsed time; while
  recording, a red pill with the time sits in the top bar and stops it on
  click, like gnome-shell's screencast indicator. Measured: not yet (needs
  wf-recorder installed to run live).
- **Super + right-drag (resize, or the tiling split):** fixed. pleamar
  0.7.31 gives a scene no right-button `drag` or `release`, so the stretch
  had started and never moved or ended. It now follows the mouse and ends
  when Super is let go (or at the next click). Known gap against mutter:
  mutter ends it when the right button comes up; here, letting go of the
  button while still holding Super keeps stretching until Super goes up.
  Tested headless (rdown/rup): floating 800 → 460 px, tiling split 0.50 → 0.66.
  2026-12-03: that test no longer held (the logic's `mouse.right` reads
  false in the window manager, so the resize kept going after the button
  came up). The release now comes from tools/buttons.py reading the mice
  (needs tools/70-flamingo-pointer.rules); seen headless falling back to
  Super's release while the rule is missing; untested with the rule (the
  headless run's buttons are virtual, so only the real session can show it).

## Round of 2026-12-02 (late)

- **Add to Desktop** in the dash's app menu (under Pin to Dash / Unpin) and
  the app grid's (after Add to New Folder): copies the app's .desktop file
  into the Desktop folder, executable and marked trusted (`gio set …
  metadata::trusted true`), as Desktop Icons NG does.
- **Screenshot UI opens faster:** from Print it opens at once (the 260 ms
  wait is kept only after Quick Settings, so the menu is out of the
  picture); both captures run together and uncompressed (`grim -l 0`), and
  the size is read from the PNG header instead of loading Pillow.
- **Three-finger swipes in the scrolling layout:** not changed. pleamar-wm
  0.7.31 reports a touchpad swipe only when it ends, so the strip cannot
  follow the fingers; each swipe still moves one column with the 250 ms
  glide. Needs continuous swipe progress from pleamar-wm.
- **Settings › System › System Update** (Flamingo's own; GNOME leaves this to
  GNOME Software): a page with a large Check for Updates pill, and below it
  Check for Updates Daily and Install Updates Daily (2026-12-03;
  settings.conf `update_check`, `update_auto`). The shell asks
  `tools/auto-update.py tick` every hour whether a day has passed (a week
  until 2026-12-16): the
  check counts the updates (checkupdates, dnf, zypper or apt; Flatpak;
  Flamingo's git) and sends GNOME Software's "Software Updates Available"
  with an Open System Update button; the daily install runs the same
  script without a terminal and says how it went. The system's packages
  still ask for the password in the shell's polkit dialog. Turned on, the
  first one runs within the hour. The page with the two switches was not
  looked at (opening it headless was blocked before). It runs
  `tools/system-update.sh` in a terminal that stays hidden unless Show
  Terminal (beside Back) is on: the system's packages in one `pkexec`
  (the shell's password dialog), `flatpak update`, then `flamingo update`.
  If sudo needs a password for the installer step, the terminal is shown
  so it can be typed. AUR packages are not updated (pacman only).
- **Quick Settings › Clipboard** (owner's design, redesigned flyouts only):
  on, the last 30 texts copied are kept (`~/.cache/flamingo/clipboard`,
  mode 600); the menu lists the latest 8, a press copies one again, Clear
  History empties it. Off stops keeping them and empties the history.
  Copies marked secret by a password manager (x-kde-passwordManagerHint)
  are never kept. Text only.

## Round of 2026-12-02 (night, Appearance)

- **Lock screen:** a key on the clock now lifts it to the prompt, and a
  letter goes into the field (GNOME's behaviour). The field sat in the
  hidden prompt, so it never heard the key; the logic now does
  (logic/lock.luau). Tested headless on an experiment copy: "a" then "b"
  lifted it and typed both.
- **Multitasking › Hot Edge** (Flamingo's own, under Hot Corner): the whole
  bottom edge, held 120 ms, opens the overview (never closes it, as the dash
  is there; with the taskbar layout, the pointer held on the last row: no zone over the taskbar; on Plasma, KWin's bottom screen edge). settings.conf `hot_edge`. Tested
  headless: the pointer at the bottom opened the overview.
- **Appearance › Theme** (Flamingo's own group, under Accent Color): Icons,
  Cursor, Sounds and Boot Animation drop-downs (tools/theme-assets.py:
  GNOME's keys; kdeglobals [Icons] for Qt; the cursor reaches pleamar-wm's
  pointer at the next login; Plymouth through pkexec, rebuilding the
  initramfs), Tint Icons, Blur and Liquid Glass.
  - **Tint Icons:** symbolic icons in the accent: the shell's (every
    `tint:` that used the text colour), Settings', and GTK programs'
    (`image` in CSS; not on accent buttons or window controls). Full-colour
    app icons are not recoloured.
  - **Blur / Liquid Glass** (one at a time): a glass body under each window
    (the frame for windows we decorate, Settings' own background, and under
    programs that draw their own frame). Blur is flat frosted glass; Liquid
    Glass bends what is behind at its edges. The frosting is a dual Kawase
    chain (shaders/dual-kawase.wgsl: four halvings, four doublings, 6 % of
    the sharp backdrop let through). GTK 4/3 programs get see-through
    backgrounds (their theme's colours at 78 %, tools/gtk-extras.py), Qt
    programs Darkly's own opacity settings (78 %), Settings its own.
    **Not seen working yet:** in a headless session the windows behind came
    through sharp (the renderer did register the glass areas), so whether
    the frosting shows live is unconfirmed.
- **Appearance › Window Controls** (Rewaita's, under Window Button Layout;
  order Default, Colored, MacOS, Breeze, Mint, Hidden): written into GTK 4
  and GTK 3 (`flamingo-extras.css`), and our own title bars follow
  (MacOS dots, Breeze arrows, Mint's accent close, Hidden takes the buttons
  away). Our title bars keep GNOME's spacing for every style (Rewaita's
  MacOS packs them closer).

## Round of 2026-12-02 (late night, Appearance again)

Corrections to the round above:
- **Tint Icons now tints the apps' icons, not symbolic ones** (the symbolic
  tint is gone from the shell, Settings and GTK CSS). tools/icon-tint.py
  makes an icon theme, `Flamingo-Tinted` in ~/.local/share/icons: every
  .desktop file's icon as the chosen theme draws it, at 256 px, its
  lightness mapped onto the accent (a dark shade of it to a pale one), and
  inherits the chosen theme for everything else. It becomes the icon theme
  (GNOME's key and kdeglobals), so the shell, GTK and Qt programs all show
  it; the chosen theme is kept (settings.conf icon_tint_base) and put back
  when it is off. Made again when the accent, the style or the icon theme
  changes (about 60 ms an icon). Icons given as a path in a .desktop file
  cannot be replaced by a theme and stay as they are.
- **Blur now works.** It had used pleamar's flat glass (`lens: false`),
  which leaves the blur to the compositor, and pleamar-wm does none; both
  effects are now pleamar's own glass (Blur: no bend, fully frosted).
  Verified headless: a terminal behind a see-through Settings window comes
  out frosted, with a faint trace of it left (the dual Kawase chain's 6 %).
  GTK programs are told to read their CSS again when it changes (the
  high-contrast flip Rewaita uses), so open windows go see-through at once.
- **Window Effect** is one drop-down (None, Blur, Liquid Glass) instead of
  two switches.
- **Folder buttons** before the Icons, Cursor, Sounds and Boot Animation
  drop-downs open where those themes go (~/.local/share/icons, …/sounds;
  /usr/share/plymouth/themes).
- **Desktop menu:** Hide Desktop Icons (Show Desktop Icons when hidden) and
  Free Movement (a check item): icons carried by the left button and kept
  where they are let go (~/.config/flamingo/desktop-positions.json, by file
  name); off, they go back to the grid. settings.conf desktop_icons,
  desktop_free_movement. The menu is checked headless; dragging is not (it
  would write the real positions file).

## Immersive Workspace and Game Mode (2026-12-02)

- **Multitasking:** the old More section (Focus on Click / Hover / Hover
  While Tiling) is now **Focus**; a new **More** holds Immersive Workspace.
- **Immersive Workspace** (Flamingo's own; parts/wm/immersive.plm,
  logic/immersive.luau): a window that goes fullscreen in its first ten
  seconds (a game, a player started fullscreen) is moved to a workspace of
  its own, listed first, and you go with it; Super+0 goes there
  (keys.conf `workspace 0`, added once by keys-conf.py sync); when it is
  empty again you are taken back to the next workspace. It has no
  wallpaper (the overview's background colour), and in the overview its
  card glows with the colours of what it shows (its windows drawn again
  behind the card, enlarged, blurred and saturated).
  pleamar-wm only adds workspaces at the end, so while it is on the first
  workspace is kept for it: turning it on moves every window one workspace
  along (once a login: a note in $XDG_RUNTIME_DIR keeps a scene reload from
  doing it twice), turning it off closes the first and its windows go to
  the next. The workspace keys count from the second meanwhile.
  Tested headless: turning it on moved a terminal to workspace 2; a
  terminal started fullscreen went to the Immersive Workspace and it was
  shown; the overview showed the glow.
- **No window effects there** (2026-12-04): Blur / Liquid Glass is not
  drawn for windows on the Immersive Workspace (no glass frame or glass
  behind a self-drawn window), and while it is shown (the overview apart)
  the shell's glass (Blur Shell) and a Blurred top bar are dropped, the bar
  drawn opaque: each glass is a blur pass of what is behind it, redone for
  every frame the game draws. `pleamar --check` passes; not yet tried with
  a game.
- **Game Mode** (Quick Settings, redesigned flyouts): Feral's GameMode for
  the whole desktop (`gamemoded -r` held while on). The Immersive Workspace
  turns it on going in and off coming out, unless it was turned on by hand.
  Not tested: GameMode is not installed on this machine.
- **Lock Screen › Use Wallpaper** (Appearance, under Background; settings.conf
  lock_wallpaper, the shell's ui.lockwall; not GNOME's, which always uses
  the wallpaper): off, the lock screen is over a plain dark background (a
  dark palette's window colour, else Adwaita's dark #222226), in
  parts/lock/lock.plm and Plasma's lock screen (tools/plasma-lock.py).
  Not checked in a screenshot.
- **Static Workspace** (Appearance › More; settings.conf static_workspace,
  the shell's ui.static): in the overview the windows are not laid out
  again (GNOME's workspace.js layout is skipped): each stays where it is,
  scaled with its workspace into the card, and what passes the card's
  rounded edge is cut away (a clip on the window's frame, its glass and
  the window itself, the size of the card only in the overview; a
  fullscreen window keeps its unclipped path elsewhere). Checked headless:
  a terminal sits in the card where it was on the desktop.
- **Immersive Workspace, revised:** it is not shown until a window is in
  it: no card, no thumbnail, no top-bar dot, and the keys, swipes and
  Move to Workspace on the Left stop at the second workspace (ws.hide0,
  ws.lo). Checked headless. The ambilight is now drawn from the window's
  small picture (the thumbnails service: 400 px, re-copied a few times a
  second at most), stretched and blurred, with a 400 ms fade: broad colours,
  no text, no frame-by-frame flicker. Until the picture comes (or if the
  service has none for it) the live window, more blurred, stands in. In a
  headless session the thumbnails service lists the real desktop's windows,
  so the picture path is only seen working live.
- **Ambilight, smoother:** the group `blur:` left blotches. It is now
  frosted by a sheet of pleamar glass over the stretched picture, so the
  same dual Kawase chain as the window Blur does it; while the overview
  shows it, the chain runs wider (offset 5) and lets none of the sharp
  backdrop through (session.plm `values:`). Checked headless: a smooth halo
  with no trace of the window's text. No desktop icons (nor the desktop's
  menu) on the Immersive Workspace.
- **Immersive Workspace, redone (last, and only while its game runs):** a
  window that goes fullscreen in its first ten seconds now gets a new
  workspace made at the end of the list, and you go with it; Super+0 goes
  back to it. It follows that window (imm.w), not a number, and when the
  window closes the workspace is closed too (anything else left in it goes
  to the one before). Nothing is reserved or shifted any more: workspace
  numbers and keys are GNOME's again, and turning the setting on or off
  moves nothing. While it exists no empty workspace is shown after it, and
  the empty one before it is kept. Its windows always use the Static
  Workspace look in the overview. Checked headless: a terminal started
  fullscreen went to a new workspace 2 and it was shown; closing it closed
  the workspace and brought back workspace 1.
- **Ambilight, tighter and light only:** the picture is stretched to 108 %
  (was 114 %), the frosted sheet to 128 % (was 144 %), and the chain's offset
  is 3.5 (was 5) while it shows; the picture is screened over the
  background (`mode: screen`), so its dark parts add nothing: black glows
  with nothing instead of darkening round the card. Closing the game while
  on its workspace now takes you to the first workspace (checked headless,
  from workspace 3 back to 1).

## Window Effect tuning, gentler tint, Settings' controls (2026-12-02)

- **No ripple** on the windows' glass (or the ambilight's).
- **Faster, steady blur by default:** the glass now blurs a picture of the
  wallpaper (`lens = image`, ~/.cache/flamingo/lens.png, made again with
  each wallpaper by tools/lens-wall.py) instead of capturing the screen
  under every window each 50 ms, which cost a lot with several windows and
  flickered where they overlapped. Windows behind no longer show through
  unless Blur Windows Behind is turned on (then it captures, as before).
  The ambilight still captures while the overview shows it.
- **Window Effect settings** (the cog by its drop-down; an AdwDialog with
  Done): Blur Strength (the dual Kawase offset, 1 to 6), Window Opacity
  (50 to 95 %: GTK, Qt/Darkly and Settings' own background), Glass Tint
  (0 to 40 %), Blur Windows Behind. settings.conf fx_blur, fx_alpha,
  fx_tint, fx_behind; the shell's ui.fx_*. Checked headless (the dialog).
- **Tint Icons, gentler:** the accent version is laid half over the icon
  as it was (icons keep their own colours under a wash of the accent).
- **Dock icons follow a new icon theme or tint at once:** the window
  manager's logic (dash, dock, taskbar) and the start menu forget the files
  they found and look again on `icons.reload`; an icon pleamar-wm gives as a
  file inside an icon theme is looked up again by its name.
- **Settings' own title bar** draws its buttons in the Window Controls
  style too (checked headless: MacOS dots).

## Round of 2026-12-03 (afternoon)

- **Dynamic workspaces keep two** (windowManager.js _checkWorkspaces,
  MIN_NUM_WORKSPACES 2): an empty workspace is closed only while there are
  more than two (parts/wm/state.plm). Before, going to the empty second
  workspace with no windows closed the first and threw the view back.
  Checked headless: on workspace 2 of 2, both empty, it stays.
- **Taskbar layout, overview:** the taskbar fades out at the bottom over the
  overview's first half and comes back at the top as GNOME's top bar
  (workspace dots, clock, indicators) over the second (session.plm tb.tk);
  the overview's content starts under it (ov.top) and its menus open
  downwards. Seen headless.
- **Window Effect title bars:** with Blur or Liquid Glass, the title bars
  Flamingo draws are Flamingo Settings' header bars: the window's colour at
  ui.fx_alpha over the same glass (seen headless: 34,33,49 against
  Settings' 31,31,47 over the same wallpaper).
- **Taskbar layout: workspace indicator.** The Activities button (its
  workspace dots) is drawn by parts/topbar/activities.plm: at the left of
  the top bar as before, and on the taskbar left of the tray's icons and the
  status icons (Dash to Panel's place for it). Seen headless.
- **Window Effect: no press light.** The windows' glass gets a fixed light
  (wm.fx_shx / fx_shy, above the screen) instead of pleamar's default, which
  lights the glass from the pointer while it is pressed (the click effect).
  Pressing a title bar now changes nothing on it (seen headless).
- **Style changes animate** (layout.js ScreenTransition, as GNOME's Dark
  Style toggle runs it): a picture of the screen (grim) is laid over
  everything, held 250 ms after the change is made and faded in 500 ms
  ease-out-quad (parts/wm/transition.plm, logic/transition.luau). Quick
  Settings' Dark Style waits for the picture (about 180 ms headless) before
  it changes anything; a palette theme's variant is applied under it before
  it fades. Flamingo Settings' Style and theme tiles ask for it too
  (`emit sty.cap`, the change 300 ms later, `emit sty.release` once done).
  One monitor only. ➕ GNOME runs it for the Quick Settings toggle alone.
- **Style Applications** (Appearance › Style, Flamingo's own;
  tools/adapt-apps.py, logic/adaptapps.luau): Alacritty, Kitty, Foot,
  Konsole, btop, fish and micro get the style's colours (a palette theme's
  or libadwaita's with the accent) in a file of Flamingo's that their own
  configuration imports or names; the lines added are marked and what was
  there is kept in ~/.config/flamingo/adapt-apps.json and put back when the
  program or the option is turned off. The cog left of the switch opens a
  dialog of the installed ones, each in or out (names only, no descriptions). Re-applied when the style,
  theme or accent changes. Tested on a scratch home (on, a light and a
  dark palette, off: the files as they were).
  Also (2026-12-03): Ghostty (`config-file = ?flamingo-colors`; SIGUSR2
  reloads it live, sent only to Ghostty 1.2 or newer, which older ones
  would end on); Firefox and Zen Browser (every profile in profiles.ini,
  native and Flatpak: `chrome/flamingo-colors.css` imported first in
  userChrome.css, and the userChrome pref in user.js; the browser reads it
  when it starts, not live; Zen's --zen-colors-* too); Blender (a startup
  script in each `~/.config/blender/X.Y/scripts/startup`, Bforartists'
  `~/.config/bforartists/X.Y` and each Blendhub instance with settings of
  its own (`~/Blender/Instances/ID/settings/scripts/startup`; one made
  since is given it by the hourly `mend`, so from its second start), that sets the
  theme's widget, editor and selection colours from a JSON beside it and
  again whenever it changes, every 2 s, without marking the preferences
  changed; Blender 5's own places too: theme.regions (sidebars, channels, scrubbing, asset shelf), user_interface's panel and editor-outline colours, common.anim's channels; grids, alternate rows, outliner and node selection, the text editor's syntax in the style's terminal colours; meaning-carrying colours (axes, gizmos, keyframe types, strip and node kinds, mesh overlays) are left as Blender has them, 330 of the 518 colours of Blender's 5.x preset are set, checked against it with a stand-in theme; turned off, a running Blender keeps them until it starts again;
  versions Blender has not made a folder for yet are skipped). The dialog
  scrolls when the list is taller than the window. Tested on a scratch home
  (Firefox, Zen, Ghostty, Blender files written and put back); not yet in
  the real programs.
  Also: WezTerm (colors/Flamingo.toml, `config.color_scheme` before its
  `return`, the config touched so it reloads), GNOME Terminal and Tilix
  (the default profile's dconf colours, live), Ptyxis (palettes/
  Flamingo.palette, set on the default profile), Xfce Terminal (xfconf and
  terminalrc), Terminator ([[default]], next start), Rio (themes/ and
  `theme =`, live), Black Box (a scheme for both styles), QTerminal
  (qtermwidget 5/6 scheme), Warp (a theme to choose), XTerm and URxvt (one
  entry each: an #include in ~/.Xresources, xrdb -merge), Other Terminals (OSC 4/10/11/12/
  17/19 to every open /dev/pts of the user, and a line in .bashrc, .zshrc
  and fish's conf.d for new ones; off sends the resets, OSC 104/110…),
  zsh (zsh-syntax-highlighting and autosuggestion styles, completion
  highlight), Nushell (color_config merged from a sourced file), Starship
  (a [palettes.flamingo] table and `palette =`, live at the next prompt).
  Every one applied and put back on a scratch home: the files as they were
  (only empty folders left); TOML parsed, zsh's file checked by zsh -n.
  Nushell's file not run (no nu here).
- **Video wallpaper, new colours without black:** the player is always
  mpv's gpu-next, which reads its `lut` option again every frame
  (video/out/gpu_next/video.c update_lut), so a new colour table from Adapt
  to Theme Colors is set on the same player over its IPC socket: the video
  carries on, no new window. Only if that fails (an older mpv)
  a second mpv starts beside the
  first (its window put aside as wm.wp2, not drawn), and only once it is
  playing (its playback-time, on its own IPC socket) is it shown and the
  old one ended (logic/wallvideo.luau relut). Before, the old one was ended
  first and the wallpaper went black until the new one's first frame.

- **2026-12-03, round of fixes:**
  - Adaptive Dark/Light failed with a video wallpaper (matugen reads
    pictures only): theme.py takes its still frame (wall-still.py). Checked
    on this machine: matugen gives colours for both brightnesses.
  - Title bars drawn by Flamingo take Flamingo Settings' sidebar surface
    (`adw.sidebar_bg_color`, its backdrop colour in the back), with and
    without a Window Effect (then at the effect's opacity, as the sidebar).
    Not GNOME (mutter's title bars are the header bar colour): the owner's
    choice.
  - Multitasking › App Switching: Settings told the shell to read
    settings.conf again before the new value was written; it now tells it
    once the file is written. Not tried live (it would change the real
    setting).
  - App menu: Flamingo Settings and Update Flamingo (tools/desktop-entries.py,
    tools/open-settings.py: an open Settings is turned to the page and
    brought forward, else started on it).
  - Blender: the axes (axis_x/y/z/w) in the style's red, green, blue, purple.
  - Liquid Glass: Glass Curvature (the glass's refraction, 0–200 %, 160 %
    by default, was a fixed 100 %) in the Window Effect dialog.
  - Blender's colours follow the layers of Catppuccin's own Blender theme
    (measured from a screenshot of Catppuccin Mocha Lavender in Blender
    5.1): editors and fields base (the style's background), headers, side
    panels and buttons mantle (base 20 % towards black), gaps, top and
    status bars crust (42 %), Properties panels 7 %, alternate rows 13 %,
    the timeline's scrubbing strip 30 % (light styles: 4 %, 8 %, 1.5 %,
    2.5 %, 6 %). For Mocha every one of these comes out within one step of
    the screenshot's pixels (checked against a stand-in theme).
- **2026-12-03, later:**
  - Desktop icons slide with their workspace when it changes by keys or
    gestures (they sit on its background, which slides). One copy only (a
    second does not fit the session's 65536 properties): the leaving
    workspace's icons until half way, then the arriving one's, with a short
    fade across the middle.
  - Appearance › Theme › Application Style: the Qt widget style (Default,
    Fusion, Windows and every installed style plugin, read from the plugins'
    metadata). kdeglobals [KDE] widgetStyle, which Qt programs on KDE's
    platform theme take at once (KGlobalSettings.notifyChange StyleChanged);
    QT_STYLE_OVERRIDE in env-pleamar only where that file already sets one
    or nothing reads kdeglobals (then from the next login). Not GNOME's.
  - Lock screen: the background is the wallpaper blurred once on the CPU
    (a true gaussian, sigma 45 at 1920 px, made at a quarter size by
    tools/lens-wall.py) instead of the group's live blur, whose 32 samples a
    pixel streaked at radius 90. A video wallpaper shows its still frame
    blurred (as GNOME's lock shows a still background). Tested headless in
    .status/exp before going live.
- **Sweep (2026-12-03, evening):**
  - Settings dialogs keep room for their shadow in the window
    (`sx.dlg_room`); Advanced Layout Settings, taller than a 640 px window
    allows, is as tall as fits and its pages scroll (as an
    AdwPreferencesDialog's), its header bar and the outside catching presses
    over what scrolled away. Style Applications' list keeps the same room.
  - Fixed: choosing a wallpaper in Settings while an Adaptive theme is on
    stopped with an error (the theme code was named before it existed), so
    the theme did not follow the picture; Users' deeper pages called a
    function not yet defined. Both found with luau-analyze.
- **2026-12-03, night:**
  - Weather and world clocks read GNOME Weather's and GNOME Clocks' own
    places when gnome-shell's schemas are not installed: their GSettings, or a
    Flatpak's keyfile (~/.var/app/APP/config/glib-2.0/settings/keyfile).
    Checked: St. Louis from the Weather Flatpak.
  - Desktop: a rubber band dragged from the empty desktop selects the icons
    it touches (accent fill and edge, as Desktop Icons NG's); carrying one of
    them carries the rest (each dropped where the carried one took it, in
    the grid or freely). Checked headless.
  - The Immersive Workspace's overview glow is drawn before every workspace
    card, so a neighbouring card covers it.
  - Appearance › Theme: Application Style first, with a folder button (Qt's
    styles folder).
  - Alt+Tab: the chosen app (and window) in the accent (the owner's choice;
    GNOME's is the OSD foreground at 20 %); the video wallpaper's player and
    windows put aside are not listed.
  - Super over a fullscreen window: the start menu brings the taskbar up
    with it, and it goes again with the menu.
  - Window Effect: Blur Shell (the top bar or taskbar, the dock, Quick
    Settings, the date menu, the start menu and, since 2026-12-08, the
    notification banners take the windows' effect, 60 % of their colour kept;
    GNOME's banners are solid) and Blurred Overview Background (the lock screen's
    pre-blurred wallpaper behind the overview, dimmed 35 %).
  - Effect › Blur Windows (2026-12-07): the windows' share of the effect,
    on its own switch under Blur Shell (settings.conf fx_windows, ui.bwin):
    off, windows (pleamar-wm's frames, GTK's and Qt's backgrounds, Settings,
    KWin's Flamingo Glass) stay opaque while the shell keeps its glass. Blur
    Shell and Blur Windows are both on unless turned off.
  - The login screen's blurred background is made from the wallpaper as the
    shell draws it (wall.shown: the theme-coloured copy with Adapt to Theme
    Colors), as the lock screen's is, so it carries the same tint.

## Round of 2026-12-03 (night): Pomodoro, Color Picker, Quick Search, start menu keys

All the owner's design (GNOME 51 has none of these), in GNOME's look:

- Quick Settings › **Pomodoro** (logic/pomodoro.luau): a toggle; on, it counts
  focus turns and breaks (25 / 5 min, every fourth break 15; settings.conf
  `pomo_work`, `pomo_break`, `pomo_long`), the subtitle the turn and the time
  left ("Focus · 24:58"); each turn's end is a notification and the theme's
  `complete` sound. Off, it stops and starts over. Not kept across a reload.
- Quick Settings › **Color Picker**: closes the menu and freezes the screen
  (the screenshot tool's grab, parts/screenshot/screenshot.plm in pick mode):
  a round loupe at the pointer, eight times as big, the pixel framed; a press
  copies its `#rrggbb` (wl-copy), says so in a notification, and the tile's
  subtitle shows it. Escape cancels. On every monitor, as the screenshot tool
  (2026-12-16; not tried on two yet). The
  loupe's pixels are smoothed (pleamar scales images linearly), not square.
- Both take part in edit mode (hide, reorder) like the other toggles; the
  compact circles have them too.
- Taskbar layout: the Quick Settings' system row keeps the battery and the
  edit button (at its right end); Settings, Lock and Power Off are the start
  menu's.
- **Quick Search** (parts/overview/quicksearch.plm; Super+Space, keys.conf
  `search_open`): the overview's search entry and its results panel over the
  desktop under a 40 % lightbox, without the overview. With the overview open
  it only focuses its entry. Settings › Keyboard Shortcuts › System lists it.
  Super+Space was the input-source key (input_next): two layouts with
  `grp:win_space_toggle` would now switch the layout and open the search at once.
- Start menu: Up and Down along the left column, Right or Enter opens a
  category, Left (or Enter on Back) goes back, Enter opens the app; in a
  search, Up and Down choose among the results. The entry takes no keys while
  the arrows work (the logic types the letters into it, as the overview's does),
  except when a search finds nothing. The right column is not reached by keys.
- Blur Shell: the shell's glass has no rim of light (highlight 0) and no 1 px
  border on the Quick Settings, date menu and start menu while it is on.

## Video wallpapers in the scene (2026-12-04)

- The video plays through pleamar 0.8's `video` service instead of mpv:
  looping, silent, decoded on the card (VA-API here, at 1920 × 1080) at no more
  than 2560 × 1440, drawn as an image (cover) in each workspace card on the
  desktop and in the overview. No player window any more: nothing to keep out
  of Alt+Tab, the dock or the keyboard, no XWayland wait at login.
- Adapt to Theme Colors keeps lutgen's mapping: the theme's .cube made 12³
  and read by a group shader (shaders/wall-lut.wgsl) from a strip drawn
  under the picture (docs/pleamar-workarounds.md). Measured on this
  wallpaper's still frame against mpv's 64³ table, in Oklab: mean ΔE 0.003,
  95th percentile 0.005 (0.02 is about the least visible difference); square
  and round cards and a card narrower than the strip alike. A theme change
  swaps the strip at once, with no new player and no black.
- Known differences: the last 8 rows of each card repeat the row above them
  (the strip's place); the overview's workspace thumbnails, the lock screen,
  the screen-blank curtain and the login screen show the still frame (they
  showed mpv's window before; the lock and curtain blur it at radius 90).

## Sweep of 2026-12-04 (night)

Checked: the live session's log since login (no error after the last
reload); `pleamar --check` on every scene; every logic file with
luau-analyze (pleamar's globals declared); every tool with pyflakes and
py_compile; the shell scripts with shellcheck; every fact, text, model and
event the logic names against the scenes' declarations, and what Settings
tells the shell (`say wm`) and keys.conf binds against the shell's; a
headless walk through Settings' sixteen pages and the shell's menus,
overview, app grid, switcher, tiling keys and run dialog (no runtime error,
no cut drawing). `go vet` of the installer only in part (its TUI modules
cannot be fetched here).

Fixed:

- **Processes left behind, and no sound after a while.** tools/mic-watch.py
  starts `pactl subscribe`; the shell ends the script each time its logic
  starts again (a reload, a saved file, a headless look) and pactl stayed,
  holding one of the sound server's 64 places: 58 had gathered in one
  session, new programs were refused a connection ("Connection reset by
  peer") and the microphone indicator had stopped. pactl now ends with the
  script (PR_SET_PDEATHSIG), the watcher is started again when it ends, and
  the 58 were ended. tools/hold-power-key.py likewise took a new inhibitor
  (systemd-inhibit, its polkit agent and a watcher) at each start of the
  logic, 20 of them: now one for each shell (a lock), without the agent.
  tools/hotkeys.py told its session by the socket's name, which the next
  session takes again: by the socket itself now.
- **Settings written together, one lost.** tools/flamingo-conf.py (and
  session-conf.py) read the file, change a key and write it whole; two at
  once (Auto Arrange turning Align to Grid on, a dialog's rows) could write
  back what the other had just changed. One writer at a time now (a lock).
  The desktop icons' kept places the same way: files dropped together with
  Align Icons to Grid off kept one place of all; the places are written by
  the same run that takes the files in, before they arrive.
  desktop-cells.json and desktop-order.json follow XDG_CONFIG_HOME like the
  rest (a test with its own config folder wrote the user's).
- **VPN split tunneling.** Leaving Only These Apps left the VPN off the
  default route (IPv4 by its switch, IPv6 for good): Exclude Apps then
  excluded everything. Both are put back. The root helper replaced its
  rules by taking them all away first, so each change of the list (an app
  starting) let the marked apps out the wrong way for an instant: the
  nftables table is now replaced in one transaction and the routes in
  place. A family the chosen way cannot carry (a VPN without IPv6) is made
  unreachable for the listed apps instead of going around. Not tried with a
  VPN: checked against a recording of the commands it runs. Root's copy is
  renewed by `flamingo update`.
- Game Mode's "off" checks the process is still gamemoded before
  interrupting it (a number reused by another program).

Known, not changed: an app listed for split tunneling is marked up to 2 s
after it starts (the helper looks every 2 s); the bisect leftovers at the
project's root (`bisect-max*.plm`, `zz-bisect-*.plm`) are empty parts
nothing includes, to delete by hand.

## Layout pictures drawn in the style (2026-12-04)

Settings › Appearance › Layout's four tiles are drawn in the scene now, as
Multitasking's Hot Corner / Hot Edge / Window Resize pictures are, instead
of the fixed SVGs (icons/layouts/, no longer loaded): the desktop in the
overview's base touched with the accent, the bars and docks in the shell's
panel and dock colours, a window in the style's view, header bar and text
colours, the active app marked in the accent. They follow the style and
accent chosen at once; hovered, the window rises and the active mark grows.
Checked headless in a dark palette theme (Catppuccin); a light style not
tried (it would change the desktop's real theme).

## The dock and taskbar follow App Switching (2026-12-04)

Settings › Multitasking › App Switching now decides the dock's and the
taskbar's items too, as it does Alt+Tab's. With "Include applications from
all workspaces", the programs whose windows are all on other workspaces come
after the rest, with a running dot; a click goes to the window that last had
the keyboard, on its workspace. With "the current workspace only", items with
no window on the workspace shown are left out (pinned ones stay), a click
never goes to another workspace (no window here: a new one), and the window
previews show only this workspace's windows. Checked headless: a terminal on
workspace 2 was added in "all" mode and left out in "current only".
A pinned program whose windows are all on other workspaces keeps its own
item (a running dot; a click goes to its last window, there) instead of a
second icon after the rest: items and windows are matched by any of their
names (pleamar-wm's, the .desktop file's id or Name), as a Firefox window
(org.mozilla.firefox) under a dock item named Firefox. Checked with a
simulated set of windows; not with a real pinned program on another
workspace.
2026-12-06: with "all workspaces" the icons no longer flash for a frame on a
workspace switch. pleamar-wm's list of the unpinned programs changes the very
frame the workspace does, before the logic can answer; now the pinned items
are pleamar-wm's (they never change with the workspace) and every running
unpinned program is the logic's list, in window-slot order, the same on every
workspace (logic/dockfilter.luau; up to 10). A program with windows here
keeps its item's click, right-click menu and previews; one only elsewhere
goes to its last window there (no menu or previews yet). Checked headless: a
terminal moved to workspace 2 and back kept its place in the list on both
(dk.xn 1 throughout); the frame itself was not recorded.

## Flamingo Plasma and Flamingo Lite's app grid (2026-12-06)

Flamingo Plasma (docs/plasma.md) is GNOME 51's overview, window animations
and dynamic workspaces on KWin, as KWin's own effects and script (`kwin/`).
Reference: gnome-shell 51 (the same files as the overview's parts here) and
KWin's source (master, 6.8.80) for its API. **Never run on KWin**: the
files parse, the window layout was run on sample windows (no overlaps, all
inside the card), and docs/plasma.md lists what is known to differ (the
search and the app grid are the shell's, opened as the overview leaves; the
bar there is a picture; no separator or menus in the dash; minimize goes to
an edge, not a button). No screenshot comparison, no measured durations.

The overview's second view, the app grid, is in KWin's effect too
(`AppGrid.qml`, 2026-12-06): the geometry of parts/overview/appgrid.plm
(modes, icon sizes, spacing, page dots, the folder dialog), the workspace
small above it, 250 ms between the views and 300 ms between pages, by the
source. Run outside KWin with stand-ins (kwin/tests): its picture has the
tiles, dots, card and dash where Flamingo Lite's real grid has them at
1920 × 1080. Missing there: dragging, folder editing, the menu, arrow-key
focus.

Flamingo Lite's app grid (`parts/lite/apps.plm`; on Flamingo Plasma KWin's is used instead):
mainline's grid, folders and results (parts/overview/appgrid.plm) with the
overview's APP_GRID surroundings: the opaque overview background, the
search entry, the workspace small above the grid (the wallpaper only: the
windows are the desktop's) and the dash. Checked headless under pleamar-wm
(a screenshot of it open). It fades in over 250 ms (ov.t); GNOME's slides
the grid up from below as the window picker shrinks, which mainline does
and this does not show (there is no window picker under it).

- 2026-12-07 · Appearance › Accent Color: a Custom swatch and dialog (hue,
  saturation, lightness, hex code) is Flamingo's own, not GNOME 51's
  (GNOME has only its nine named accents). Its derived shell colours
  (hover, active, checked) are mixes of the colour, close to but not
  exactly libadwaita's per-accent values.

## Quick Settings › Caffeine (2026-12-08)

- A redesigned-flyout toggle (hidden in Legacy Flyouts, like Pomodoro and
  the Color Picker), after GNOME's Caffeine extension: its cup icons
  (CREDITS.md), on while the screen is kept awake. Moved and hidden in edit
  mode like the rest (toggle 15, `caf`; a saved `qs_order` without it puts it
  last).
- On, Flamingo Desktop's idle rules wait (Screen Blank, the lock that
  follows it, Automatic Suspend: `idle.ok`, `su.ok`), and
  `tools/caffeine.py` holds the desktop's inhibitors:
  org.freedesktop.ScreenSaver and PowerManagement (Plasma's screen locker
  and power management; seen in PowerDevil's ListInhibitions a few seconds
  after) and logind's `idle:sleep`. Checked on Plasma: on, off and on again.
- Not kept across restarts (the extension's default is the same); no timer
  durations yet, unlike the extension.

## Round of 2026-12-08 (afternoon)

- Quick Settings' media card: its bar can be dragged or clicked to seek
  (Flamingo's own; MPRIS SetPosition through tools/media-watch.py), a knob
  showing while the pointer is on it.
- Background Apps and the trays: an item with no Title is named after its
  program (tools/tray-names.py: the .desktop Name of the process that owns
  it on the bus), else its tooltip's heading, else its Id tidied
  ("Claude_status_icon_1" → "Claude"), as GNOME's Background Apps names
  programs.
- Flamingo Plasma's lock screen: the picture is a round PNG made by
  tools/plasma-lock.py, drawn as a plain image (the MultiEffect circle is
  kept only when there is no copy): a guess at the picture missing after the
  computer slept, not yet seen fixed.
- Steam (Style Applications): its header bar, the title bar with the
  window's buttons, in the windows' title-bar colour (KWin's decoration's).
- RetroArch (Style Applications): RGUI an exact theme, XMB its Custom
  Wallpaper theme over the style's background with the style's text, Ozone
  the same palette's preset or the nearest (it has no custom theme).
- Video wallpapers in the theme's colours: the copy already made plays from
  the first picture, and the original still waits 1.5 s for its copy, so a
  login no longer shows the original's colours first.

## Media on the Bar, Super › Search, Wine (2026-12-08, evening)

- **Excluded Programs** (Advanced Layout Settings › General › Media; settings.conf
  `media_exclude`): programs whose players the media player passes over, in
  Quick Settings, on the bar and on Plasma's lock screen (the media keys too,
  while another program has a player). tools/media-watch.py keeps the list of
  those that have had one (`~/.cache/flamingo/media-players.json`) and has
  pleamar's service stay on the right one (`media.choose`).
- **Media on the Bar** (parts/topbar/barplayer.plm, Flamingo's own; Settings ›
  Appearance › Advanced Layout › Panel & Dock › Media). Quick Settings'
  compact player made small, left of the app indicators: the cover (rounded,
  the placeholder icon under it), then title over artist on a taskbar, or
  title then the dimmed artist on one line on the top bar. It is as wide as
  its texts, up to 180 px on a taskbar and 240 px on the top bar. The cover
  and texts make one panel button that brings the player forward
  (qs.mp_btn 3); Playback Buttons adds previous, play/pause and next as
  round flat buttons. The taskbar's workspace indicator moves left of it
  (activities.plm reads bp.x0). It shows only with a player and Quick
  Settings' media allowed (qs.mok). Checked with pleamar --check; not yet
  looked at in a picture. Its sizes (180/240 px, the 8 px gap, the 0.7 artist
  opacity, the 0.17 hover tint) are literals like PanelButton's own, not tokens.
  2026-12-12: the cover and texts open its flyout instead (menu.open ==
  media): Quick Settings' full media card on a popover of the bar's menus
  (im.*'s look and 150 ms), Quick Settings' width, centred under the button
  (above a taskbar); the cover there brings the player forward, the song's
  bar scrubs. It is one of the bar's menus (tb.menu_any): moving the pointer
  to it from Quick Settings or the date menu switches, and back. On Plasma a
  press on it in KWin's overview opens it (lite.bc). Seen headless with no
  player (placeholder cover, buttons); not yet with a song playing.
- **Super Key Opens › Search**: Quick Search (search_open) on Super's release,
  on every layout (parts/wm/state.plm; on Plasma lite.plm through lite_super,
  with lite-windows.py handing Super to the shell).
- **Adapt Apps › Wine**: the classic Control Panel\Colors from the style in
  each prefix's user.reg (~/.wine, $WINEPREFIX, Bottles' bottles), Wine's
  visual style off (ThemeActive 0) so the colours show, and
  AppsUseLightTheme/SystemUsesLightTheme following the style. Revert puts
  back each value as it was and removes keys it made. A running wineserver
  writes its own user.reg back when it ends, so a change made while Wine is
  running can be lost. Tested on a fake prefix (apply, apply again, revert
  gives the same file); this machine has no ~/.wine yet.

## Several monitors, the calendar's days (2026-12-08, late)

- **Move window one monitor left/right/up/down** (mutter's move-to-monitor-*,
  in Settings › Keyboard Shortcuts › Navigation as GNOME lists them; Flamingo's
  keys Super+Ctrl+arrows, not GNOME's Super+Shift+arrows, which Flamingo's
  tiling set uses). Desktop: parts/wm/monmove.plm, on the monitors' places
  (logic/monitors.luau from wlr-output-management), the other monitor when
  those are not known yet. While tiling is on, Super+Ctrl+Left/Right stay the
  tiling set's narrower/wider. Plasma: the KWin script (tools/lite-windows.py
  MONS), its keys taken from KWin's "Switch One Desktop to the Left…".
- **Wallpaper Fit › Span** (GNOME's picture-options `spanned`, which GNOME's
  Settings does not offer): one picture, filling the box round every monitor,
  each monitor showing its part (parts/layout.plm mon.*). The overview's
  cards, the switcher's backdrop and the glass behind windows use Fill; a
  video wallpaper spans as a picture does. Seen on the owner's two monitors
  (Plasma), the video across both.
- **Menus on several monitors:** Quick Settings, its notifications and the
  date menu draw on the primary monitor only (they were drawn in every copy),
  and on Plasma only that monitor's copy asks for the keyboard. Known gap: the monitors' places are taken to be in the
  order of the shell's copies (swapped for two when their sizes say so);
  pleamar gives a copy its size and name, not its place.
- **Lock Screen › Primary Monitor Only** (Flamingo's): the clock and the
  prompt on the primary monitor (Desktop: the bar's; Plasma: KWin's, which
  tools/plasma-lock.py writes in Style.qml; Qt's first screen, used until
  2026-12-16, is not it), the others black, a press there going nowhere. The keys still go
  to the prompt. The login screen follows it too: SDDM shows its theme once
  on each monitor, so the others are black there (sddm/flamingo/Main.qml;
  tools/greeter-sync.py says which monitor, by its model: under X its name
  can be another). The Desktop lock is checked only with `pleamar --check`
  (never tested live, CLAUDE.md).
- **The calendar's days** (redesigned date menu only): a day pressed shows
  its weekday and date, its own events and, within
  GNOME Weather's ten-day forecast, its weather (the day's conditions, its
  high as the temperature, high and low); outside it the weather card goes.
  A day of the month before or after shows that month (calendar.js
  setDate). The menu closing goes back to today. The chosen day takes the
  accent circle; today, not chosen, keeps its number in the accent. A day's
  answer comes in about 0.2 s (Evolution Data Server asked without waiting
  for remote calendars to connect: their cached events), and does not wait
  for a refresh already running. (GNOME 51 has no chosen day in this design: the highlight is Flamingo's.)
- 2027-01-01: the list is a week's (the day chosen: its own), from
  `generate_instances`, so a repeating event has the date it is on, not its
  first. Each calendar is asked at once and given a second: one that could
  not be reached kept the whole answer waiting for good. Checked against an
  Evolution Data Server of its own (several days, another time zone,
  weekly, the eighth day left out) and this machine's calendars.

## Online Accounts, Calendar events, per-workspace tiling (2026-12-08, night)

- **Settings › Online Accounts** (settings/accounts.plm): gnome-control-center
  51's page (its description, Your Accounts, Connect an Account with its own
  provider titles, the providers GOA's build has). A row opens GNOME Online
  Accounts' own dialogs (libgoa-backend's goa_provider_add_account /
  show_account, tools/goa-panel.py through ctypes; no parent window, so each
  is a window of its own where GNOME's sits over Settings). Seen headless
  with seven providers; adding and an account's page not tried yet. No
  offline banner. Without goa-daemon: a status page (GNOME hides the panel).
- **An event pressed in the date menu** opens GNOME Calendar on it
  (`gnome-calendar --uuid SOURCE:UID[:RID]`, gcal-event.c's id; GNOME Shell
  51 only opens Calendar), on its day with no id. The row lightens under the
  pointer.
- **Multitasking › Tiling › Per Workspace** (Flamingo's): Quick Settings'
  Tiling and its layout kept for workspaces 1 to 9. Each workspace's is saved
  (settings.conf tiling_ws). Since 2026-12-15 every window is laid out by its
  own workspace's tiling and layout (parts/wm/geometry.plm), not by the one
  shown: switching workspaces lays nothing out again, the workspace sliding
  out and the one sliding in keep their windows where they were, and in
  Scrolling each workspace keeps its strip's scroll. Turning Per Workspace
  on starts every workspace as things are; turning tiling on or off changes
  only the workspace shown. The programs' own buttons and the window keys
  follow the workspace shown once the slide is over (and Super is up). Not
  yet watched in a real session.
- **Super Key Opens › Double Tap** (Flamingo's): off, a second Super only
  closes what the first opened (no overview from the start menu, no app grid
  from the overview).
- **Windows no .desktop file names on Flamingo Plasma** (the Unity editor):
  their own icon (_NET_WM_ICON), the X window found by its class in the
  window manager's list, as on Flamingo Desktop. Not yet seen with Unity.
  A Wayland window's (xdg-toplevel-icon) comes from KWin, through its KRunner
  search (tools/window-icon.py `kwin_icon`; KWin's krunner-integration
  plugin), and a program known only by an app id like com.mojang.minecraft is
  called by its last part. Seen with Minecraft 26.4 from Prism Launcher
  (2026-12-16). Flamingo Plasma only: not done or checked on Flamingo Desktop.

## Taskbar position, length, items and autohide (2026-12-14)

- Reference: Dash to Panel's Position tab (its prefs.js, the settings
  `panel-positions`, `panel-lengths`, `panel-anchors`,
  `panel-element-positions`, `intellihide`), recreated in GNOME 51's look;
  the panel's parts are drawn by the parts they always were.
- Matches: bottom or top edge; length as a share of the edge or dynamic;
  anchor start/middle/end; nine items in their order, each shown or hidden,
  stacked to start or end, centred in the panel or on the monitor; a Show
  Desktop button (a thin button with a line, as Dash to Panel's); autohide
  always or dodge windows, slid off the edge in 200 ms ease-out (Dash to
  Panel's intellihide animation is 200 ms) and back when the pointer reaches
  the edge.
- Approximate: an item's place is a button stepping through the four places
  (Dash to Panel: a dropdown); Left Box is empty (Flamingo has nothing there);
  Dash to Panel's left/right edges and per-monitor settings are not offered
  (the owner chose Bottom and Top only); dodge on Flamingo Desktop counts
  windows on the shown workspace of that monitor, on Plasma KWin's.

## The bar's music player: scrolling, Shuffle, Repeat, volume (2026-12-15)

- **Scrolling Text did nothing**: Settings had two facts named `ap.bms` (the
  bar editor's menu side, a number, and this switch's), so the switch saved
  nothing to settings.conf. Its own is `ap.bmsc` now.
- **One line**: the title and the artist scroll together, as one strip (the
  artist after an 8 px gap, dimmer). With Scrolling Text the player is
  always Width wide and its texts always scroll, even those that would fit
  (the owner's choice: before, it scrolled only when the text was too long
  and shrank to fit a short one, so with a short title nothing moved and
  the Width slider seemed to do nothing). 15 px a second, still while the
  music is paused. On two lines the title scrolls on its own, always, and
  the artist only when it is longer than Width.
- **The flyout** (Flamingo's own design): Shuffle left of previous and
  Repeat right of next (none → the playlist → the song; on, in the accent),
  each only where the player has it (MPRIS Shuffle / LoopStatus with
  CanControl, tools/media-watch.py); right of Repeat the player's volume:
  an icon whose vertical slider rises over the player in a pill while the
  pointer is on it. It sets the player's own sound stream in the mixer when
  one goes by its names (DesktopEntry, bus name, Identity), else its MPRIS
  Volume; without either there is no icon. Icons: Adwaita's
  media-playlist-shuffle / -repeat / -repeat-song (icons/w).
- **Settings › Advanced Layout › Media**: the three button switches are one
  row of the bar's own buttons, each pressed to show or hide it.

## Separate Workspaces per Monitor (2026-12-16)

Not GNOME's (its Multi-Monitor choice is the primary display only, or all of
them switching together): the owner's, off by default, settings.conf
`workspaces_per_monitor`. On Flamingo Desktop pleamar-wm already keeps a stack
of workspaces for each monitor; off, Flamingo's keys act on the first one's.
On, each monitor's copy of the scene follows its own (parts/wm/state.plm
`ws.s`, `ws.mine`), the keys act where the pointer is, and the overview is
there alone, with the search, the thumbnails, the dash and the app grid
(`ov.mon`, `ov.pri`). The dash's items are still the first monitor's dock.
The Immersive Workspace and Tiling › Per Workspace stay the first monitor's.
On Flamingo Plasma: docs/plasma.md.

Fixed with it: the second monitor's overview put its windows a slot too far to
the right for each window on the first (pleamar's `sort`:
docs/pleamar-workarounds.md).

Checked off-screen on two monitors: switching, carrying a window, the empty
ones going, the overview on either. Not on real monitors.

## Dash: dragging a favourite (2026-12-16)

js/ui/dash.js moves a favourite dragged to another place in the dash, with a
placeholder where it would land. Here the icon follows the pointer along the
bar and the others make room (150 ms ease-out), in the dash, the docks and
the taskbar. 🟡 Not there: dragging out of the dash to unpin, or from the app
grid into it.

## Picture-in-picture, Delete on the desktop, the Immersive Workspace's game (2026-12-16)

- **Picture-in-picture windows** stay above the others, as KWin's Keep Above
  (a fullscreen window still covers them). Nothing standard says what they
  are: their title does, "Picture-in-Picture" (Firefox and Zen) or "Picture in
  picture" (Chromium's kin). 🟡 A browser in another language titles them in
  it, and is not known.
- **Delete on the desktop** puts the selected icons in the trash: the one
  pressed, or all of a band's. A press on the desktop gives it the keyboard
  (Plasma: `on_demand`; Desktop: while the selection is the last thing
  pressed).
- **The Immersive Workspace's game is never minimized**: a press on its icon
  goes to its workspace, Super+M passes it over, and one that puts itself away
  (as it loses the keyboard) comes back.
- **Proton VPN** (Style Applications): it is GTK 4 without libadwaita, with
  Proton's own palette as named colours; `~/.config/gtk-4.0/
  flamingo-protonvpn.css` says the same names again in the style's. It reads
  them when it starts.
- **Notification Badges** (Flamingo's own, 2026-12-16; GNOME has none): a
  pill on an icon's corner in the dock, the taskbar and the dash, how many
  notifications its program has had since it last had the keyboard, or what
  the program says is unread. Advanced Layout Settings turns them off.
- **Quick Settings over a taskbar** with no battery: the edit button is at
  the right of the volume slider (compact: of Expand Settings) and the row it
  had to itself goes.
- **Ctrl+A in the start menu's search** marks it all; the next letter or
  Backspace replaces it.
