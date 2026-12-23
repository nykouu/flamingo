# Flamingo Plasma

KDE Plasma's session with Flamingo in the place of Plasma's own shell. KWin
stays the window manager; what Flamingo's own window manager does on
pleamar-wm is done here by KWin, in Flamingo's look, through three packages
of KWin's own kind in `kwin/` and the shell's scene (`lite.plm`, the same one
Flamingo Lite runs).

**Nothing here has run on a real KWin yet.** No Plasma is installed on the
machine this was written on. What has been done instead:

- The API was read from KWin's source (master, 6.8.80: `src/scripting/`,
  `src/effect/quickeffect.h`, `src/plugins/overview`, `scale`, `squash`,
  the `examples/quick-effect` package).
- The overview effect's QML **runs outside KWin** with KWin's and
  Kirigami's types stood in for (`kwin/tests/run.sh`: Qt's own `qml`
  program, drawn in memory). It loads without errors; its states are
  checked (open and close, the app grid, each swipe followed, let go and
  cancelled, a window carried to the workspace beside, the layouts), and
  `run.sh look DIR` writes pictures of the window picker, the app grid and a
  folder. That found and fixed two faults a parse does not show. It says
  nothing of KWin itself: thumbnails, input, real gestures, the shell's bar.
- The scripts parse (`node --check`); the layout algorithm was run on
  sample windows; the bridge (`tools/lite-windows.py`) was run against a
  stand-in KWin on a private bus; the installer's steps were tested with
  KDE's tools stood in for (`installer/lite_test.go`).

`sh tools/check.sh` runs all of these but the bridge's, a line each.

The first run on Plasma should be in a spare user or a virtual machine.

## Seeing a change in the session that is running

`sh tools/plasma-reload.sh` (in a terminal inside the Plasma session) loads
what was changed again without logging out: `overview`, `windows`, `wm`,
`shell`, or all four with no word. It runs that part's checks first and does
not load a part that fails them (`--no-check`, `--force`), says `ok` or
`FAIL` for each, and ends with what KWin wrote to the journal meanwhile.

| Part | How it is loaded again |
|---|---|
| `overview` | its `contents/ui` copied to `$XDG_RUNTIME_DIR/flamingo-overview/<stamp>/`, that folder written to kwinrc `[Effect-flamingo-overview] Live`, KWin's `reconfigure`, then `unloadEffect` and `loadEffect` |
| `windows` | `unloadEffect`, `loadEffect` (a script: read anew each time) |
| `wm` | `unloadScript`, then `Scripting.start` (which loads the enabled scripts that are not) |
| `shell` | `tools/flamingo-lite.sh restart`: the scene reloads itself on a save, its logic and `tools/lite-windows.py` only start with it |

Why the copy: KWin loads every declarative effect with one QML engine and
never empties its cache, so a file read once is that file until KWin ends.
`main.qml` is therefore only a few lines that make the effect, `Core.qml`,
from the `Live` folder (or from beside itself when there is none, or it
cannot be read: after a login the folder is gone and the installed files
are used, which by then are the same). `main.qml`, `metadata.json` and the
config's `main.xml` are still read once: the tool says when one is newer
than KWin. Each reload leaves the last one's types in KWin's memory until
the next login; uninstalling removes the `Live` key.

The tool was run against a stand-in KWin on a private bus (the calls it
makes, in order, and a load that fails), and the `Live` path of `main.qml`
is one of `kwin/tests`' checks.

On a real KWin (6.8.3, Qt 6.12, 2026-12-06) it has run once, by accident,
from a headless look inside a Plasma session. What that showed:

- `flamingo-windows` and `flamingo-wm` load again (`isEffectLoaded`,
  `isScriptLoaded` true afterwards).
- The cache is real, and keeps faults too: the `main.qml` KWin had read at
  its start (the one before `Core.qml`, with a `ScreenView.qml` that named a
  property Qt 6.12's Item keeps for itself) failed again, word for word,
  after `unloadEffect`/`loadEffect` with both files long since changed. A
  `main.qml` that failed at login stays failed until the next login; the
  tool says so when KWin names that file.
- Started from a terminal whose `WAYLAND_DISPLAY` is another compositor's,
  the shell lands there: the tool starts it as a service of the user's
  systemd (`systemd-run --user`), whose environment is the session's.
- Never restart the shell's autostart unit
  (`app-flamingo\x2dplasma@autostart.service`): programs launched from the
  dock or the app grid (`gio launch`, pleamar's `apps.launch`) stay in that
  unit's cgroup, and `systemctl --user restart` ended them all (the owner's
  terminals and what ran in them). Plasma's own launcher puts each program
  in an `app-….scope` of its own; Flamingo's does not yet.

After the next login (KWin started 14:55) the whole tool ran there: the
overview loaded **from the `Live` copy** (KWin's warnings name
`$XDG_RUNTIME_DIR/flamingo-overview/<stamp>/ScreenView.qml`), the window
animations and the script loaded again, and the shell came back on KWin in
its own `flamingo-shell-…` service. KWin warns that two bindings in
`ScreenView.qml` (a card's `slots`, `shellWindow`) read window properties
that have no change signal (`pid`, `output`…); both are refreshed through
`view.rev` instead, so the warning is noise.

### A private KWin

`sh kwin/tests/virtual.sh [OUT]` runs the packages in KWin itself, away from
the session: `kwin_wayland --virtual` (no screen) on a private session bus,
with a copy of the user's kwinrc (its `Live` key removed). It reads the
running shell's state and apps from its bridge and serves them there
(`virtual-lite.py`), opens three test windows (`virtual-window.qml`), toggles
the overview and the app grid through their shortcuts and takes a picture of
each step with spectacle. First run, 2026-12-06 (KWin 6.8.3): the overview,
its search entry, the dash with the shell's favourites and running dots, the
next workspace's edge, the app grid with its folders and the workspace
strip above it all draw. Two faults it showed, both one cause, fixed the
same day: each card had a wide white frame, and the windows seemed to
overflow it. The card's shadow was a MultiEffect over the corners' mask
(white), padded for its blur, and the rounded wallpaper a second padded
MultiEffect, drawn about 28 px smaller each side: the windows were laid out
in the card (the white), not the wallpaper. Now the wallpaper is rounded
first (no padding) and the shadow taken from that (`ScreenView.qml`).

**At login** the overview opens on its window picker, as GNOME's start-up
does: `logic/prefs.luau` asks `bus.login_overview` (`logic/litewin.luau`),
which on Plasma has the helper invoke "Flamingo Overview" once it knows
KWin has the effect; on other desktops it is Lite's app grid, as before.
(`ov.open` alone is Show Apps on Plasma, `parts/lite/apps.plm`.) Whether
it has already opened this login is kept per display in
`$XDG_RUNTIME_DIR/flamingo-started-<display>`, naming the compositor's
Wayland socket, so restarting the shell does not open it again. Not yet
seen at a real login.

It cannot make touchpad gestures, and it runs no shell (its polkit agent
would be a second one in the session), so the bar strip is not seen there.

## The pieces

| Where | What |
|---|---|
| `kwin/effects/flamingo-overview` | a KWin effect in QML (`SceneEffect`): GNOME 51's overview, both views (the window picker and the app grid) |
| `kwin/tests` | the effect run outside KWin (`run.sh`), with stand-ins for KWin's types |
| `kwin/effects/flamingo-windows` | a scripted KWin effect: windows open, close and minimize with GNOME's numbers; the layout's moves (Tiling) and quick tiles (Super+Left / Right, tiling off) ease into place, 250 ms, told by KWin's `windowTileChanged` where it has it (after 6.8), by the boxes before that (into or out of a box against the monitor's left or right edge, three fifths of its height or more; not a stream of moves); maximize and restore too, KWin's own maximize effect being off (2026-12-17). All at GNOME's own times, whatever Plasma's animation speed is (CachyOS ships a quarter) |
| `kwin/scripts/flamingo-wm` | a KWin script: dynamic workspaces, Quick Settings' Tiling |
| `tools/lite-windows.py` | the shell's side: owns `org.flamingo.Lite` on the session bus, loads the script that tells the windows and workspaces, answers the effect, writes kwinrc |
| `logic/litewin.luau` | the shell's logic: the dock's items, the colours and the wallpaper told to the effect; what is pressed there done; the settings kept in step |
| `logic/apps.luau` | the app grid's apps and folders, lent to the effect through the logic's bus |
| `installer/lite.go` | `stepPlasma`, `stepUninstallShells` |

The installer links the three packages into `~/.local/share/kwin/` (links,
so `flamingo update` updates them), turns them on in `kwinrc`, turns off
plasmashell and Plasma's polkit agent for the user, hands Super on its own
to the shell, and starts the shell with Plasma. What it changed is in
`~/.config/flamingo/plasma.json`; Uninstall puts back exactly that
(`docs/deploy.md` §45).

## How the overview is shared out

A full-screen KWin effect draws nothing but its own scene and takes every
key and press, so the shell's surfaces cannot be used while it is up. So:

- **KWin's effect draws** the workspaces as cards (the wallpaper, round
  corners, the neighbours at 0.94 peeking in), the windows flown into their
  slots (`layout.js`: gnome-shell's `UnalignedLayoutStrategy`, as
  `parts/overview/layout.plm` has it), each with its icon, its title pill
  and close button on hover; the workspace thumbnails with more than two
  workspaces; the search entry; the dash; and the shell's bar as a live
  picture of the shell's own surface.
- **The shell tells it** (`State`, asked when it opens): the dock's items
  and their icons, the layout, the colours of the palette theme, the
  wallpaper's file.
- **The shell does** what is pressed there that is its own: an item of the
  dash (`DockActivate`), Show Apps (`ShowApps`: the shell's app grid opens
  as the effect leaves), a letter typed (`SearchText`: the shell's search
  panel opens with it), a press on the bar (`BarClick`: where it was, as a
  share of the bar's width; the shell finds what its bar has there,
  lite.plm `lite.bc`, and opens it as the effect leaves: Quick Settings,
  the clock's menu, the keyboard and accessibility menus, the media
  player; Activities, the tray and the empty bar only leave). KWin keeps
  the pointer while the effect runs, so the bar's menus cannot open over
  the overview as GNOME's do, and the bar shows no hover there.

Opened by Super and Activities (the shell asks KDE's global shortcuts for
the effect's "Flamingo Overview"), the hot corner, and a three-finger swipe
up that follows the fingers; swipe down, Escape, Super, or a click on the
empty overview closes it. The app grid: Show Apps on the dash (and on the
shell's own dock and start menu, which ask for "Flamingo App Grid"), or a
second swipe up, which it follows; Show Apps again, a swipe down or Escape
goes back to the window picker.

## What matches GNOME 51 / mainline, by the source

- The overview's geometry (search, thumbnails, workspace, dash, 2 % spacing)
  and the window layout: the same formulas as `parts/overview/layout.plm`.
- Open and close 250 ms ease-out-quad; workspace change 250 ms; previews
  glide 200 ms when a window goes; hover growth 5 px, overlay fade 200 ms;
  drag: 8 px threshold, 100/255 opacity, 256 px at most.
- Window animations: map 150 ms ease-out-expo from the bottom centre
  (0.01 × 0.05), destroy 150 ms to 0.8, dialogs 100 ms, minimize 400 ms
  ease-out-expo.
- Dynamic workspaces: one empty after the last used, never fewer than two.

## Known differences (before any testing)

- **The search** is the shell's panel over the desktop, not results inside
  the overview: typing closes the overview and opens it.
- **The app grid** edits folders as mainline's does (2026-12-06): an app
  dragged onto a folder or another app, out of a folder's card, a folder's
  Rename and Delete buttons, the right-click menus (Add to New Folder, Add
  to Desktop, Add to a folder; Rename Folder, Delete Folder; New Folder,
  opened to be named). The shell makes each edit (`FolderEdit`,
  `logic/apps.luau` `bus.apps.edit`, the same folders file) and the grid
  reads the apps again 700 ms later; a new folder's place comes back through
  `FolderOpen`. Checked outside KWin (`kwin/tests/states.qml`: the menus'
  rows, what is told, renaming, an empty name, the drop target, New Folder
  opened); not yet done by hand in KWin. Not there: reordering by dragging
  (the grid is alphabetical, as mainline's), moving between apps with the
  arrow keys (Left and Right turn its pages). Its icons are drawn by Kirigami
  from the files the shell found, an SVG as a PNG librsvg made of it
  (tools/lite-windows.py qt_icons: Qt's SVG renderer drew Adwair's Calendar
  black). The Immersive Workspace's own look (no wallpaper, the glow) is
  drawn on the primary monitor only (the one with the bar); on the others it
  is a workspace like any. The wheel over the empty overview turns one
  workspace a notch (both axes added up, the larger deciding), then none for
  250 ms: a touchpad's small steps, up one way and sideways the other, sent
  it back and forth.
- **The bar in the overview** is a picture: a press on it closes the
  overview and opens the clock's menu (middle) or Quick Settings (right end).
  With the Taskbar layout the taskbar stays at the bottom (mainline shows a
  top bar there).
- **The dash** has no separator between pinned and running, no right-click
  menu and no drag to reorder; its icons are the shell's (files), and
  windows' icons are KWin's.
- **Minimize** goes to the window's item on the taskbar or the dock
  (2026-12-06): KWin takes icon places only from a panel speaking Plasma's
  window management, which the shell's surface cannot, so the scene says
  where the first item is and the step to the next (`lm.geo`,
  `parts/lite/dock.plm`), the logic passes it on with each item's program
  ids (`logic/litewin.luau`), the bridge writes them as
  `[Effect-flamingo-windows] Icons` / `Apps` and reconfigures that effect
  alone, and the effect matches the window's class to an item. A program
  not on the bar, and GNOME's layout (no taskbar, no dock), keep the
  monitor's top left corner, as GNOME with no icon. The bar is on KWin's
  primary monitor; the Taskbar's "current workspace only" order is
  not followed (the slot is the item's place among all). Checked: the
  effect's matching and places (node, outside KWin), the values written on
  the owner's session; not yet seen minimizing there (their layout is
  GNOME's).
- **Tiling › Scrolling** is mainline's strip (2026-12-07): columns half the
  area wide (Meta+Ctrl+Left / Right change it), running past the monitor's
  edges, scrolled so the window with the keyboard is centred; the windows
  effect eases each column across (its Tiling animation). Columns scrolled
  out are real windows past the edge: with a second monitor beside, the
  edge columns show on it (KWin has no clip per monitor for a script), but
  each keeps its own monitor's strip. Meta+arrows move the keyboard and
  Meta+Shift+arrows the columns; Meta+Alt+F floats a window. Run in the
  private KWin (2026-12-17).
  A tiled window has no title bar; taken out (Meta+Alt+F) or with tiling
  turned off, it goes back to where it was, its size, maximized if it was,
  with its title bar (seen in the private KWin, 2026-12-06). The script keeps
  what it changed only while it runs: reloaded or ended while tiling is on
  (`tools/plasma-reload.sh wm`, KWin's script list), tiled windows keep no
  title bar and their tiled place until tiling is turned off and on again.
- **Workspaces**: Settings' fixed number of workspaces is not applied to
  KWin (only Dynamic Workspaces on or off).
- **Not there**: the Immersive Workspace,
  the app switcher's redesign (KWin's own Alt+Tab stays), quarter-tiling's
  own keys (KWin has its own).
- **The lock screen** (2026-12-07): KWin has no ext-session-lock, so
  parts/lock/lock.plm cannot lock a Plasma session; Plasma's screen locker
  locks, and draws Flamingo's look: kwin/lockscreen/org.flamingo.lockscreen,
  a Plasma/Shell package with lockscreen/ only (the rest falls back to
  org.kde.plasma.desktop), installed in ~/.local/share/plasma/shells and
  named in plasmashellrc [Shell] ShellPackage by tools/plasma-lock.py (the
  installer, and on every style or wallpaper change, logic/greeter.luau).
  plasmashell is masked under Flamingo Plasma, so the name changes only the
  lock. LockUi.qml: lock.plm's clock, hint, crossfade, prompt and shake, the
  wallpaper blurred and darkened (made by the tool) or plain (Appearance ›
  Lock Screen › Use Wallpaper). Appearance › Lock Screen › Style ›
  Sonoma (2026-12-22, Style.qml's lockStyle): the same file's other layout
  over the wallpaper sharp (wallpaper.jpg, a copy the tool makes); `run.sh
  lock` tests both. Also (2026-12-13) what is playing:
  MediaCard.qml, Quick Settings' media card (Plasma's own MPRIS module,
  loaded apart so that it can only take the card away, never the lock),
  under the clock; none with Advanced Layout › Media Player off (Style.qml
  mediaPlayer, settings.conf media_player). Not there: the indicators and
  Quick Settings, the notifications' summary. kscreenlocker shows its built-in
  lock screen if the QML fails to load. Tested in Qt's qml with a stand-in
  authenticator (`sh kwin/tests/run.sh lock DIR`); not yet seen locking a
  real session.
- **Tested KWin versions** (2026-12-22): kwin.tested names the Plasma
  feature releases Flamingo is checked with; pacman's hook warns before a
  KWin outside them is installed (tools/91-flamingo-kwin-tested.hook),
  Install Updates Weekly holds the system's packages back while they bring
  one (tools/system-update.sh, checkupdates; System Update by hand still
  installs them), the
  shell's update check says so once one is (tools/auto-update.py
  kwintested), and the monthly upstream look-ahead says whether a new
  Plasma is safe to install (docs/upstream-update.md, Step 6).
- **Colours without a palette theme**: the overview is gnome-shell's dark
  one; with the Light style only the search entry differs.
- The shell's surfaces are found by the shell's process id; if KWin does
  not report it for layer-shell surfaces, the bar's picture is left out.

## The keyboard's own keys and the OSDs

Plasma's handlers of the volume, microphone and media keys live in its
shell (plasma-pa, the media controls), which is off here, so they did
nothing; powerdevil changes the brightness but shows its OSD through that
shell. Now the bridge's KWin script registers `FlamingoKey_<event>` actions
(Volume Up / Down / Mute, Microphone Mute, Monitor Brightness Up / Down,
Media Play / Next / Previous), and on Flamingo Plasma takes each key from
the action that held it (kmix, org_kde_powerdevil, mediacontrol: listed in
`~/.config/flamingo/plasma-keys.json`, given their defaults back by
Uninstall). A key calls `Key(event)`; the bridge says `emit vol_up…` to the
shell (`pleamar --say wm`), as keys.conf's bindings reach mainline: the OSD
(`parts/osd/osd.plm`) shows and `logic/osd.luau` does it, with GNOME's
steps. Checked on the owner's session: every key belongs to Flamingo's
action, and `Key vol_up` / `vol_down` showed the speaker OSD and hid it
1.5 s later. The workspace switcher popup was already there. Not there:
Plasma's keyboard layout OSD (KWin sends it to Plasma's shell; mainline has
no input-source switcher yet either), keyboard backlight keys (powerdevil's,
no OSD).

## Video wallpapers

As mainline's: `lite.plm` has the `video` service and `wv.*`, and
`logic/wallvideo.luau` runs where Lite draws the wallpaper (Flamingo
Plasma, or `lite-wallpaper`). It plays on the `lwall` surface, looping and
silent, with Adapt to Theme Colors' lookup table; its still frame is
`wall.path`, which the overview's cards show. Paused while a maximized or
fullscreen window on the workspace shown covers it: the bridge's window
list says which (`cover`), `lite.wcov`. The scenes pass their check; not
yet seen playing (no video wallpaper is set on this machine).

## Title bars

The programs that ask KWin for a frame (Qt and KDE programs, X11 ones; GTK
and libadwaita ones draw their own) get mainline's title bar
(`parts/wm/windows.plm`): 46 px in the sidebar colour (its backdrop colour
in the back), a 1 px shade under it, 15 px top corners, the title centred
in Adwaita Sans Bold 11, round 24 px buttons 34 px apart in the Window
Controls style chosen (Default, Colored, MacOS, Breeze, Mint, Hidden) on the
sides button-layout puts them, title and buttons at half opacity in the
back, and a shadow (mutter's, roughly). It is KWin's Aurorae engine, v2
(SVG): `tools/plasma-deco.py` writes the theme (`decoration.svg`, one SVG a
button with its active, hover, pressed and backdrop faces, the rc) from what
the shell says (`logic/litewin.luau` deco(): theme/palette.plm's roles from
the facts, ui.wc, wl / wr), at its start and whenever the theme, style,
accent, Window Controls or button layout change. Aurorae keeps a theme while
windows use it, so each change goes to the other of two folders
(`~/.local/share/aurorae/themes/Flamingo-A`, `-B`, both named Flamingo),
KWin is switched to it (kwinrc `[org.kde.kdecoration2] theme`,
`ButtonsOnLeft` / `ButtonsOnRight`) and reconfigured, and the old one is
removed. Only while the decoration in use is Flamingo's: one chosen by hand
in System Settings stays.

The installer chooses it once (library `org.kde.kwin.aurorae.v2`, the
theme, BorderSize None: no side borders, KWin's invisible resize edges as
mutter's) and sets KDE's title-bar font (kdeglobals `[WM] activeFont`),
each as it was kept in plasma.json for Uninstall; after that the theme and
the button sides are the shell's (an update leaves them).

Seen in the private KWin (`kwin/tests/virtual.sh`, which takes the copy the
shell wrote, or `DECO_JSON`): the owner's palette theme's colours, Light
with the MacOS dots, the backdrop windows dimmed; on the owner's session
the theme chosen and the switch from one copy to the other. Not like GNOME:
the bottom corners are square (Aurorae cannot round a window's own
corners), the title is centred between the buttons, not on the window, a
hover has no 100 ms fade (Aurorae's Animation is off), and the font is
KDE's title-bar font for every decoration.

## Updating

`flamingo update` re-runs the Plasma step (KWin's packages are links into
Flamingo's folder, so the new files are there with the update; kwinrc's
keys), and in a Plasma session runs `tools/plasma-reload.sh --no-check`:
the new overview, window animations, script and shell at once. A changed
`main.qml`, `metadata.json` or `main.xml` still needs the next login (it says
so). Outside Plasma, the next login loads them.

## Flamingo's keys on KWin

`tools/plasma-shortcuts.py apply` (the installer's Plasma step, again on
each update) gives KWin's own actions Flamingo's bindings
(`tools/keys-flamingo.conf`, GNOME's): Super+A the app grid, Super+Left /
Right quick tile, Super+Up maximize, Super+Down restore (FlamingoUnmaximize,
`kwin/scripts/flamingo-wm`: mutter's unmaximize, which KWin has no action
for), Super+H minimize, Super+Page Up / Down the workspace before / after,
with Shift the window to it, Super+1…9 workspace N, with Shift the window
there. Each key is taken from the action that held it (KWin's Meta+PgUp
maximize, Meta+Up / Down quick tile top / bottom, Plasma's task manager
entries on Meta+1…9); what every action changed had is kept in
`~/.config/flamingo/plasma-shortcuts.json`, and `restore` (Uninstall) puts it
all back. An action is given its key once: one changed in System Settings
since stays the user's. Done at each start of the shell too, when
`flamingo-wm` is loaded: at a first install it is not, and KWin drops the keys
given to actions it does not know. Through KWin's kglobalaccel while KWin runs, else
kglobalshortcutsrc. Not mapped: Print (Spectacle stays), Alt+F2 (KRunner),
Super+Return (Lite has no terminal action); Alt+F4, Super+L are KWin's and
KDE's already; the gestures are KWin's (three fingers: the overview effect;
four: the workspaces). Tested against a stand-in kglobalaccel (apply, again,
restore to the same state) and on the owner's session (the keys read back
from KWin).

## Super on its own

KWin 6.8 no longer reads kwinrc's `[ModifierOnlyShortcuts]` (the installer
still writes it, for older KWins): a modifier alone is an ordinary global
shortcut in KWin's own kglobalacceld, the key `Qt::Key_Meta` (16777250,
"Meta" in kglobalshortcutsrc). Plasma's launcher ("activate application
launcher": Meta, Alt+F1) had it, with its shell off, so Super did nothing
(2026-12-06). Now the bridge's KWin script registers "Flamingo: Activities
and the start menu" (`FlamingoLiteSuper`, default Meta, calling `Super`),
and on Flamingo Plasma (the overview effect loaded) the bridge takes Meta
from the launcher (Alt+F1 stays) and gives it to that action if it has no
key of the user's (`take_meta`, through kglobalaccel's `setForeignShortcut`).
Uninstall releases the action and gives the launcher its default keys back
(`restoreLauncherMeta`, or kglobalshortcutsrc when no KWin runs). Checked on
the owner's KWin: Meta belongs to `kwin/FlamingoLiteSuper` afterwards; a
real press is the owner's to try.


## Quick Settings and Settings on Plasma (2026-12-06)

- **Night Light** is KWin's own, and System Settings' page is where it is set
  up (2026-12-16): the toggle only writes kwinrc's `[NightColor] Active`
  (`kwriteconfig6 --notify`, tools/lite-windows.py `nightlight on|off`), so
  the switching times, the mode and the temperatures stay as chosen there; and
  it shows what KWin says (`org.kde.KWin.NightLight` `enabled`, at start and on
  each change), so turning it on or off in System Settings moves the toggle.
  Flamingo's own schedule and tint (logic/qsmore.luau, parts/nightlight.plm)
  stay off there (`bus.night_set`, `nl.ext`). Before this Flamingo wrote Mode
  Constant and its own temperature over them: an update puts back what the
  installer had recorded, once (`giveNightLightBack`, installer/lite.go).
  Checked in a private KWin: both ways, and the temperature kept.
- **Screenshot, Screen Record and Color Picker** go through
  tools/lite-capture.py: Spectacle (region shot, region recording), else
  Flameshot or GNOME Screenshot; the colour picker uses the desktop portal's
  PickColor and copies `#rrggbb` with wl-copy. Not run in the session yet.
- **Workspaces:** with Dynamic Workspaces off, the flamingo-wm script keeps
  Settings' fixed number (kwinrc `[Script-flamingo-wm] Count`, from GNOME's
  `num-workspaces`), adding or removing desktops at the end.
- **Flamingo Settings:** Displays, Mouse & Touchpad and Keyboard write
  pleamar-wm's session.conf and keys.conf, which KWin never reads. On Plasma
  (XDG_CURRENT_DESKTOP has KDE and ~/.config/flamingo/plasma.json exists)
  their sidebar rows open KDE's modules in System Settings (kcm_kscreen,
  kcm_mouse, kcm_keyboard) instead.

## Alt+Tab, the dash's menus and desktop icons (2026-12-06)

- **Alt+Tab and Super+Tab** are KWin's TabBox, shown by
  `kwin/tabbox/flamingo-switcher`: GNOME 51's app switcher as mainline's
  `parts/wm/switcher.plm` draws it (one item per program, its icon and
  name, an arrow under one with several windows, the chosen one in the
  accent, shown after 150 ms, fading in 100 ms). KWin keeps the list and
  the keys; the installer sets `[TabBox] LayoutName=flamingo-switcher`,
  `ApplicationsMode=1` (one window per program), `HighlightWindows=false`,
  links the package into `~/.local/share/kwin/tabbox/`, and
  tools/plasma-shortcuts.py gives KWin's Walk Through Windows Alt+Tab and
  Meta+Tab (with Shift, backwards). The names, the window counts and the
  colours come from the shell's state (`sw`, `pal.osd`); App Switching's
  current workspace only is `[TabBox] DesktopMode` (logic/litewin.luau).
  Not there: the windows' previews under a program (ThumbnailSwitcher).
  Checked outside KWin only (`kwin/tests/run.sh switcher`: its states and
  a picture); never run in a real KWin yet (the private KWin cannot hold
  Alt). KWin reads the layout each time it opens it, after
  `reconfigure`.
- **The dash's item menus** in KWin's overview (right button: Dash.qml,
  with PopupMenu.qml, which the app grid's menus use too): the rows are
  the shell's (logic/apps.luau `bus.apps.menu`, each dock item's `menu` in
  the state: its open windows, New Window, its actions, Pin to Dash /
  Unpin, Add to Desktop, Quit); the one chosen is told back (`DockMenu`
  `{"k", "j"}`) and done by the shell (logic/litewin.luau `bus.item_act`:
  KWin activates or closes windows; pins are settings.conf `dock_pins`).
  The shell's own dock and taskbar have the same menu
  (parts/overview/appmenu.plm, shared with mainline).
- **Desktop icons** on the shell's wallpaper surface (Plasma's desktop is
  off): mainline's (parts/background/desktop.plm and its state and menu
  files, shared; logic/desktop.luau). A press on them is never a window's
  there (KWin's windows are above that surface).
- **The wallpaper and the desktop icons slide with the workspaces**
  (2026-12-06), as mainline's: KWin's slide effect moves the windows, and
  the shell's wallpaper surface (on every workspace, so KWin never moves
  it) draws the going and the coming workspace's wallpaper from `ws.pos`,
  KWin's current workspace as a 250 ms spring (KWin's own slide is a spring
  too: constant 300, damping 1.1). The gap between them is GNOME's 100 px,
  KWin's `[Effect-slide] HorizontalGap` (the installer sets it; KWin's
  default is 45). It follows a key or a click, not a touchpad swipe's
  fingers (KWin does not tell the shell how far a swipe has gone), and it
  starts when the shell hears of the change, a few frames after KWin's.

## Search, keys, layouts and workspaces in the overview (2026-12-06)

- **The overview's search** (Search.qml): what is typed goes in the
  overview's own entry (Backspace, Escape empties it first) and the
  results take the workspaces' place, in GNOME 51's look (mainline's
  legacy one: the apps found in a card, then a card per search provider).
  They are the shell's (logic/apps.luau `bus.apps.search`,
  logic/searchprov.luau `bus.sp`): SearchQuery, then SearchResults read
  until every provider has answered; Enter or a click opens one
  (SearchActivate). The arrows, Tab and Enter move among them. Not here:
  the redesigned flyouts' one-panel results (mainline's default).
- **The app grid's keys** (AppGrid.qml navKey, as parts/overview/
  appgrid.plm): Down or Tab focuses the page's first app; the arrows move
  among them and across pages; Up from the top row goes back; Enter opens
  an app or a folder; in a folder, the arrows among its apps.
- **Super, double-tapped** (lite.plm, as parts/wm/state.plm): pressed
  again while KWin's overview is still opening, its app grid; with the
  Taskbar's start menu, a second tap within 400 ms the overview. The start
  menu's Overview button opens KWin's overview.
- **The Taskbar layout's overview is GNOME's**: the effect keeps a top
  bar's room ($panel_height) and draws the shell's top strip, the shell
  turning its taskbar into GNOME's top bar while KWin's overview is open
  (lite.kov, told by the effect: Overview "1"/"0"), its taskbar fading out
  at the bottom.
- **Desktop icons fade** as KWin's overview opens and closes: its cards
  draw the shell's wallpaper surface (a thumbnail: the icons, a video
  wallpaper), and the shell fades the icons over 250 ms as it is told the
  overview opens (lite.kovt); the wallpaper holds still under it.
- **Static Workspace** (Appearance › More): the cards' windows are not laid
  out, each where it is on the monitor, scaled into the card and cut at its
  edge (a square cut, not the card's rounded one).
- **Desktop Cube** (Appearance › More; settings.conf `desktop_cube`, off):
  the overview effect's cards are the sides of a cube, after the Desktop
  Cube extension (ScreenView `face`: its angles, distances, the cube moving
  back as it turns and the windows coming off it, GNOME's 60° perspective).
  It turns as workspaces change and stands in the overview; a drag on the
  empty overview turns and tilts it; the app grid unfolds it. Its cog: Closed
  Cube (`cube_closed`, on): four sides a quarter turn apart, one a
  workspace (with fewer, the rest are open), or one each past four; off,
  the extension's `last-first-gap`, the workspaces over half a turn (a half
  hexagon with four). Then Drag
  on the Desktop (`cube_drag_desktop`, in place of the icons' rubber band) and
  Drag on the Panel (`cube_drag_panel`), both off: an empty spot dragged 8 px
  (lite.plm, cube.turn) has the bridge call KWin's shortcut "Flamingo Turn
  Cube" (no key of its own), and the effect takes the pointer over with its
  button down (Core.qml startTurn; ScreenView `turner`, a PinchHandler of one
  point: a MouseArea or a DragHandler needs the press, which was the shell's).
  Measured in a private KWin at 3840 × 2160 with a 1000 Hz pointer
  (2026-12-17): the desktop stood still for 205 ms as such a drag began,
  KWin decoding the wallpaper twice for pictures that were hidden or tiny;
  it is 25 ms now, for the overview and every workspace switch as well. The
  cube turns once a frame at most, not at each of the mouse's reports
  (`turnPace`), and the glass behind the windows keeps its picture while it
  turns (`glassStill`): under half the processor time.
  Not taken over: the panorama behind it and carrying a window past the
  screen's edge.
- **Taskbar in Overview** (Advanced Layout Settings › Panel, Taskbar layout;
  settings.conf `overview_taskbar`, off; the shell's `lay.otb`): the taskbar
  stays where it is instead of becoming the top bar, and its monitor has no
  dash (ScreenView `keepBar`; mainline: parts/overview/layout.plm `ov.kb`).
  A press on it in KWin's overview is told to the shell with its place
  (BarClick), which does what is there: an app, the start menu, the clock,
  Quick Settings. That place never arrived before 2026-12-17, with any
  layout (an event the logic emits brings the scene no number): it is a fact
  now, `lbc.f`.
- **Jelly Mode** (Appearance › More; settings.conf `jelly_mode`, off): KWin's
  own Wobbly Windows, a port of Compiz's as the Compiz windows effect
  extension is. Its cog: Intensity (`jelly_level` 0 to 4, KWin's
  WobblynessLevel; 2 unless changed) and Wobble When Resizing
  (`jelly_resize`, off, as that extension's default). Its jiggle on maximizing has no counterpart in KWin's. While a
  window wobbles it has no blur behind it (KWin's blur does the same), and
  Flamingo Glass leaves a window that draws its own shadow to it
  (glass.cpp m_wobbling): its picture for the round corners stayed stiff.
  Neither is on Flamingo Desktop or Lite: Settings shows them on Plasma only.
- **Immersive Workspace** (Multitasking › More; kwin/scripts/flamingo-wm):
  a game, or a program with no .desktop file, fullscreen in its first 10 s
  (another program only when it opens fullscreen; never a terminal: the
  bridge's Kind) gets a workspace of its own at the end, named "Immersive",
  and you go with it; Meta+0 goes back; nothing moves in or out; closing it
  closes the workspace and takes you to the first. In the overview its card
  has no wallpaper and glows with its window (stretched to 108 %, blurred).
  Not there yet: Game Mode with it, the bar's own changes over it, the
  shell's wallpaper still drawn under it.
  Entering it (Meta+0, a workspace switch, the overview, the cube) makes
  its game the active window again, so a game holding the pointer takes it
  back without a click; the pointer itself is not moved (KWin's scripts
  cannot), so on another monitor it stays there. In the overview with the
  Desktop Cube, a drag on its game turns the cube (the game fills its card,
  leaving no empty spot); a click still opens it (2026-12-21).
- **Move to Workspace** (Super+Shift+1…9, Super+Shift+Page Up/Down): the
  window and the screen go together, the window held still while the
  workspaces slide (the script steps KWin's own "Window to Next Desktop",
  which its slide effect carries). Given to those keys by
  tools/plasma-shortcuts.py at the next `flamingo update`.
- Checked: `kwin/tests/run.sh` (the keys, the search, the Taskbar layout's
  bar, the shell told the overview opens and closes) and its pictures; the
  effect in the private KWin. Not yet seen in the owner's session: the
  search with real providers, the Immersive Workspace with a game.

## Fixes, 2026-12-06 (evening)

- **The wallpaper surface covers the whole monitor**: KWin had placed it
  under the bar's room (1035 of 1067 px), so the wallpaper sat 32 px low and
  the overview's cards did not match it. A margin as large as the bar's room
  takes it back (lite.plm; tools/lite-entry.py writes the Taskbar file's
  bottom one); the cards draw the surface where it really is.
- **Between sliding workspaces** the overview's background colour
  (shell.system_base_color), as mainline's.
- **Desktop icons slide with their wallpaper**: two copies, one with each
  workspace (parts/background/desktop-ghost.plm draws the second), instead
  of one that faded across the middle.
- **Minimizing** shrinks the window to its icon's size (to nothing at the
  corner) with no fading, as GNOME's _minimizeWindow; the fade at
  ease-out-expo had hidden it within a few frames. Not yet seen in KWin.
- **The tiling keys** (parts/wm/tilekeys.plm's set): Meta+Left/Right/Up/
  Down focus the window beside, Meta+Shift+arrows swap with it, Meta+Ctrl+
  Left/Right make the master narrower or wider, Meta+Shift+F floats; the
  same keys do the floating set's work on a workspace that is not tiled, and
  only the tiling set's on one that is, as keys.conf's two sets
  (kwin/scripts/flamingo-wm, tools/plasma-shortcuts.py). Meta+T turns tiling
  on and off (KWin's Edit Tiles had it). A tiled window let
  go over another (Meta and the left button, or its title) swaps places with it.
- **Super responds sooner**: the bridge opens KWin's overview itself
  (or its app grid, pressed again while it opens) unless Super opens the
  start menu, instead of a round trip through the shell; the app grid's
  tiles are made when the grid comes, not with every overview; the effect
  no longer reads KWin's stacking order in bindings (it warned at each open).
- **Installer**: KDE's fonts are Adwaita Sans 11 (and 9, Adwaita Mono 11 for
  fixed width), Plasma's splash screen off (ksplashrc Engine none); both put
  back on Uninstall.

## Fixes, 2026-12-06 (night)

- The overview's search uses the redesigned one-panel results (mainline's
  default; GNOME 51's cards with Legacy Flyouts on: the shell's `legacy`).
- The wallpaper fills each workspace card (the thumbnail's Loader had a
  size of its own, which the thumbnail then fitted inside: bars at the sides).
- The cards' layers are drawn into textures of a fixed size (the monitor's)
  instead of new ones each frame as they shrink: a smoother zoom.
- The app grid fades out with the overview (an app opened from it).
- The overview asked for while KWin turns it down (the workspaces sliding,
  Super+2 then Super+1 then Super) is asked again until shown, or given up
  on: it was left wanted and unseen, the shell hiding its icons and bar for
  an overview that was not there.
- Installer: no launch feedback cursor (klaunchrc).
- The overview asked for while the workspaces slide (any workspace change:
  KWin's slide effect holds the screen, and an overview shown then was never
  drawn) is queued and opens when the slide is over (Core.qml queue; a
  second press soon after makes it the app grid). Checked in kwin/tests.
- Settings › Multitasking's screen edge: the switch off turns both off; Hot
  Edge is the bottom edge (KWin's edge handler: it opens, never closes; not
  with the Taskbar layout), Hot Corner the top-left one (kwinrc
  [Effect-flamingo-overview] HotEdge / HotCorner, from the shell).
- **The workspaces slide in Flamingo's overview effect** (Core.qml
  startSlide, ScreenView at t 0: 250 ms ease-out-cubic, workspaceAnimation.js),
  not KWin's slide effect (the installer turns it off: two full-screen effects
  at once left the overview undrawn): the windows, the shell's wallpaper
  surface (its desktop icons) and the gap move as one, the shell's own
  surface (bar, dock, popups) drawn still over them. The shell keeps its
  wallpaper still meanwhile (lite.kslide, told by the effect and the bridge).
  A touchpad swipe between workspaces is not followed by it yet (KWin's
  gesture switches at once without its slide effect).
- Static Workspace: each window sits on the wallpaper where it is (the
  monitor covering the card, as the wallpaper does), its picture cut at the
  card's edge but not its icon, title or close button; a fullscreen window
  fills the card; a hovered window comes over its neighbours.
- The redesigned search panel lies over the overview (the workspace and its
  windows stay, their icons and titles fade), as mainline's; GNOME 51's
  results (Legacy Flyouts) take the workspace's place.
- The cards' round corners and shadow are drawn without layers or masks
  (corners in the overview's background colour over a square cut; the
  shadow as rings): nothing redrawn into textures as a card shrinks.
- The effect reads the shell's state again at each workspace change: after
  a change of layout the shell runs again (another entry file, another pid)
  and its surfaces were not found during slides.
- Log Out on Flamingo Lite / Plasma is the desktop's own (ksmserver's
  org.kde.Shutdown logout; GNOME's session manager; logind), not the shell
  quitting (parts/modals/endsession.plm es.logout; mainline still quits the
  window manager). When a program will not close and the session asks (its
  "apps did not close" notification, Cancel Logout / Log Out Anyway), 30 s
  without an answer end the session anyway with `loginctl terminate-session`
  (logic/litemain.luau, the owner's, 2026-12-22); Cancel Logout stops that.
  Not yet seen on a real refusing program.

## The wheel over the bar and the dock (2026-12-06)

Scrolling over the top bar, the taskbar or the dock goes to the next
workspace (down) or the one before (up), a step per 300 ms, none past the
ends; not over the tray's icons (their own scroll) or while a menu is open.
GNOME's panel does not do this (only its workspace indicator); it is the
owner's request, in both editions. The bar and the dock say
`workspace_next` / `workspace_previous`, the keys' events: on pleamar-wm
parts/wm/state.plm does them, on Plasma logic/litewin.luau asks the bridge
(`desk N` → KWin's `setCurrentDesktop`), and the overview effect slides.
Tested on Plasma by emitting the events (next, previous, previous at the
first: KWin's workspace followed and stopped at the first); the wheel itself
was not sent there.

## Minimize into the item, and the desktop's menus (2026-12-06)

- The minimize animation went to the corner whatever the shell wrote: a
  scripted effect's `readConfig` only knows the keys its
  `contents/config/main.xml` names and gives the default for any other, and
  flamingo-windows had none. It has one now (Target, Icons, Apps), so a
  window goes into its taskbar or dock item. Checked: the effect loads with
  it; the animation itself not yet watched.
- The desktop's menus (an icon's, the desktop's) are drawn on the bar's
  surface (lite.plm, level top, overlay while one is open) instead of the
  wallpaper's, which is under everything: over the taskbar, the dock and
  the windows. Mainline draws them with the desktop as before
  (desktop-menu.plm takes dsk.mW, dsk.mH, dsk.mopen from its includer).

## The blur and the rounded corners (2026-12-06, the blur 2026-12-07)

Flamingo Glass, a C++ KWin effect the installer builds for the KWin
installed (docs/deploy.md, installer/kwinfx.go), stands in KWin's blur's
place and rounds all four corners of a window (Aurorae could only round the
title bar's). Until 2026-12-16 KDE-Rounded-Corners did the corners.

**The corners** (glass.cpp updateCorners): programs' windows, dialogs and
utility windows, 15 px (kwinrc Radius), square when maximized, tiled to an
edge or fullscreen; not the shell's own (window class pleamar), popups or the
desktop. Two ways: KWin's own rounding (`Window::setBorderRadius`) for a
window whose picture is its frame, which costs no extra drawing; and for one
that draws its own shadow around itself (GTK's, Firefox's, Zen's) an
offscreen picture through `shaders/corners.frag`, which cuts the frame's
corners and puts the shadow just outside into them. A title bar with a radius
of its own keeps it. The Focused Window Border while Tiling is on is KWin's
OutlinedBorderItem inside the active window's edge. Seen in the private KWin
(Wayland with and without a title bar, GTK 3, X11; maximized and back; the
effect unloaded and loaded again). Known: the title bar theme's faint shadow
is missing from the few pixels of a cut bottom corner, as before.

**DaVinci Resolve's title bar** (giveTitleBar): it asks for none and draws
none, so its main windows get KWin's (DecorationPolicy::Server), the owner's
exception to following the hint. Window menu › No Titlebar and the tiling
layout still take it off. Seen with a stand-in (an X11 window of that name
with the same hint), not with Resolve itself.

**Flamingo Glass** (`kwin/native/flamingo-glass`) is Flamingo's own, forked
from KWin 6.8.3's blur (its dual Kawase passes as they are). With Settings ›
Appearance › Effect set to Blur or Liquid Glass it blurs every see-through
program window and dialog whole, title bar included (fullscreen ones never;
nor what keeps out of the taskbar or the switcher: the shell's own layer
surfaces are "normal" full-screen see-through windows to KWin, and the first
build blurred the whole screen through them, 2026-12-07),
and its last pass is Flamingo's (`shaders/onscreen_glass.frag`): cut to the
window's corners (the program's own radius, else 15 px,
square maximized or tiled), the style's window colour laid over it (Glass
Tint) and, for Liquid Glass, less frosting (45 %), the edge bending what is
behind (Glass Curvature), red and blue split a little there, and a rim of
light brightest on top: mainline's `parts/wm/geometry.plm` wm.fx_*. Blur
Strength maps Flamingo's 1 to 6 onto KWin's 15 steps. The shell writes
kwinrc `[Effect-flamingo_glass]` (Mode, Strength, Tint, TintColor,
Curvature; logic/litewin.luau) and the bridge tells the effect to read it
again; Effect's cog opens Flamingo's own dialog, as on Flamingo Desktop.
Programs that ask for a blur (the blur protocol, a decoration's blur region)
get it plain, as KWin's blur gives it. Window Effect's dialog reaches it
whole (2026-12-07): Blur Strength, Glass Tint and Glass Curvature as above;
Blur Windows Behind off puts the wallpaper alone behind the glass
(tools/lens-wall.py's `lens.png`, which mainline's glass uses: logic/lenswall
runs in Flamingo Lite now too), laid on each monitor as the wallpaper is
(cover, fit, stretch), so the windows under it do not show through; Blurred
Overview Background is the overview's (ScreenView: lock-blur.png behind the
workspaces, dimmed 35 %). Window Opacity is the programs' own background
(tools/gtk-extras.py), as on Flamingo Desktop. Blur Shell (2026-12-07):
the shell's glass as mainline's (parts/lite/compat.plm sh.can, sh.glass);
a layer surface sees nothing under it, so pleamar asks KWin to blur behind
the glass's shape (ext-background-effect), which Flamingo Glass does plainly
(no bent edge for Liquid Glass). Seen on the owner's session: Quick
Settings over a window, blurred. Blur Windows off sets Mode 0 for windows
only; the protocol's blur stays. The shell's glass follows Window Opacity: where KWin
blurs, pleamar lays a fixed share of the glass's colour over the blur
whatever its `tint` (about 35 %, measured with a test scene, 2026-12-07), so
Flamingo Plasma adds a plain veil of the same colour for the rest (compat.plm
sh.veil) over Quick Settings, the date menu, the start menu, the dock and a
Blurred top bar or taskbar. Measured on the owner's session: Quick
Settings' background flat at 95 %, the blur showing through at 50 %. With the glass, the flyouts' buttons
and cards are the text colour laid thinly over it (a button 12 %, a card
8 %, as libadwaita's), not solid greys, so the glass shows through them as
through Flamingo Settings' cards (sh.ov, 2026-12-08): seen over a red test
layer at 78 % and 85 %, the red through the panel and the toggles alike. Qt programs are not see-through: an alpha in kdeglobals' Window and View
backgrounds (tried 2026-12-07) was painted by Darkly over a solid window
(Prism Launcher: its body and toolbar darker than its title bar, nothing seen
through), so tools/gtk-extras.py takes it out; Darkly's own menu and toolbar
opacities stay.
The effect reads kwinrc again from the file at each reconfigure (the shell
writes it from outside).

In the overview (which hides the windows and draws their pictures, which KWin's
effects never reach) the same look is kept on each window's picture
(WindowPreview `glass`, 2026-12-07): its card's wallpaper behind it, blurred
(Liquid Glass less, with a faint rim), the style's tint, cut to the window's
corners at its scale; kwinrc `[Effect-flamingo-overview]` Glass, GlassTint and
GlassTintAmount, written by the shell beside Flamingo Glass's. It is Qt
Quick's blur, not Flamingo Glass's, and Liquid Glass does not bend the edge
there. Seen in the private KWin (`kwin/tests/glass.sh` 3-overview.png).

It builds without a build system (`build.sh`: moc, rcc, a C++23 compiler)
against KWin's, Qt's, KF6 Config's, KDecoration3's and Vulkan's headers.
`kwin/tests/glass.sh` builds it into a private folder and runs it in a
private `kwin_wayland --virtual` (QT_PLUGIN_PATH, nothing installed): a
window of stripes, a see-through one over it, pictures with no effect, Blur
and Liquid Glass. Seen there on 2026-12-07 (KWin 6.8.3): the blur, the
corners, Liquid Glass's lighter frosting and bent edges. Better Blur DX,
which the installer built before, is turned off where it is installed.

## Fixes of 2026-12-06 (night)

- **Hot corner, Hot Edge**: the shell wrote kwinrc and asked KWin to
  reconfigure, which does not tell a loaded effect; the bridge now also calls
  `reconfigureEffect` for the effect whose group changed
  (tools/lite-windows.py EFFECT_OF), and Core.qml works its settings out again
  when the scene's configuration changes (kwin/tests/states.qml checks it).
- **Window Resize** (GNOME's Active Screen Edges, Settings › Multitasking):
  KWin's `[Windows] ElectricBorderMaximize` and `ElectricBorderTiling`
  (logic/litewin.luau).
- **Maximized title bars**: Aurorae draws a maximized frame with no borders
  (KSvg NoBorder: the centre alone); the theme's `decoration-maximized-center`
  is now the title bar (tools/plasma-deco.py), it was empty and see-through.
- **Delete Folder's icon** in the app grid: Adwaita's SVGs beside the effect's
  QML (an icon theme without the symbolic trash gave the coloured one, a
  square as a mask).
- **The polkit dialog's picture** (both editions): tools/user-face.py asks
  AccountsService for the account's IconFile (KDE's stock avatars stay in
  /usr/share/plasma/avatars, never copied to its icons folder), else ~/.face;
  the start menu uses it too. The name is the account polkit asks for.
- **Screenshots**: Spectacle in the background (`--background --region`,
  `--record region` too): saved with a notification, no Spectacle window
  after. Its region chooser is a fullscreen window, which the Immersive
  Workspace took (and switched to): while a capture the shell started is
  running (or for 3 s after), the bridge's Kind answers 4, never immersive.

## Fixes of 2026-12-07

- **Pinned programs**: one list for every edition, pleamar-wm's `dock` line
  in session.conf (Flamingo Desktop pins there; tools/session-conf.py `dock`,
  `set-dock`). Plasma and Lite read it and pin and unpin in it; settings.conf
  `dock_pins` (theirs before) is moved there once when there is no dock line,
  then emptied. The app grid's folders were already one file
  (~/.config/flamingo/app-folders.json, tools/app-folders.py).
- **Keys**: Super+Q closes the window (kwin/scripts/flamingo-wm
  FlamingoClose: programs' windows only; KWin's Window Close, left with no
  key, also closed the shell itself when it had the keyboard), Alt+F4 kills
  the focused program (FlamingoKill → the bridge's Kill: SIGKILL to its
  process, this user's, never pleamar, KWin, Xwayland or Plasma's session)
  and
  Super+Return opens the terminal (kwin/scripts/flamingo-wm FlamingoTerminal
  → the bridge's Terminal → tools/terminal.py's choice), given by
  tools/plasma-shortcuts.py (the installer runs it).
- **Search in the overview** (redesigned flyouts): the workspaces and their
  windows stay behind the results at 55 % (mainline's ov.srh, 45 % of the
  way); the legacy results still replace them.
- **The Immersive Workspace's game in its card**: a fullscreen window's
  thumbnail covers the card (cut at its edges) instead of keeping its shape
  inside it, which left bars.
- **Video wallpapers adapted to the theme** (both editions,
  logic/wallvideo.luau): the shader goes on or off when the file just opened
  shows its first picture (wv.ld), not when it is asked for; the adapted copy
  under the new table (colours mapped twice) or the original without it
  showed for a few seconds after a style change.
- **A window moved to another workspace by a key** (Super+Shift+Page Up /
  Down, Super+Shift+1…9): kwin/scripts/flamingo-wm carryTo moves it, then
  the screen, in one step each (before: KWin's "Window to Next Desktop" once
  per workspace between, a slide each), and the overview effect keeps that
  window still, over both workspaces, while they slide under it (Core.qml
  `carried`, ScreenView), as mutter's workspaceAnimation.js movingWindow.
  kwin/tests/states.qml checks it is taken and let go; kwin/tests/virtual.sh
  carries a window there and back (7-carrying, 8-carried, 9-back: the window
  where it was, the others left behind). The slide itself is quicker than a
  picture can be taken there, so the frames in between have not been seen.
  A flicker at its start (2026-12-07): the window was taken off the shown
  workspace before the screen moved (a frame without it), and the workspace
  coming in was made visible only once it moved (its windows' pictures a
  frame late). Now carryTo puts it on both for that moment, the effect draws
  it once (with the card it goes to), and the neighbour one monitor away is
  there from the first frame.
- **The Immersive Workspace's card** (2026-12-07): its game is rounded with
  the card by a mask (WindowPreview cornerR), not by rings of the overview's
  colour over its corners, which showed square over the glow; the glow was a
  single blurred, card-sized picture whose own square corners peeked out. It
  is now mainline's ambilight: the picture small and blurred in a clear
  margin (no edge), a still every 1.5 s faded over the last in 1.2 s, drawn
  four times round the card, larger, fainter and drifting on a 24 s loop,
  more saturated. kwin/tests/look.qml takes `immersive.png` (the stubs draw
  no glow: only the rounding shows there).
- **The desktop's menus close when another workspace is shown** (both
  editions: desktop-menu.plm dsk.mws).
  The glow is drawn before every card (its own Repeater, ScreenView), so a
  neighbouring workspace's card covers it, as mainline's; the card's own
  background is round on the Immersive Workspace (its square one showed at
  the corners under the rounded game).
- **Activities stayed lit** (2026-12-07): its press opened KWin's overview,
  which took the pointer, so the button never got the release or the leave;
  lite.plm emits `pb.reset` whenever KWin's overview opens or closes, and
  every PanelButton (lib/panel-button.plm) forgets its hover and press.
- **The end-session and display-change dialogs take the keyboard** (both
  editions): Left, Right, Tab and Shift+Tab move between their buttons (the
  first focused, as modalDialog.js's initial key focus; the 2 px accent ring
  shown once a key moved it), Return or Space presses the focused one. The
  end-session dialog now asks for the keyboard (session.plm, lite.plm), so
  its Escape works there too. Not yet seen: opening it starts its countdown.

- Video wallpaper with Adapt to Theme Colors (2026-12-07): until the adapted
  copy of the video is made, Flamingo Plasma shows the adapted still frame,
  not the video with shaders/wall-lut.wgsl over it as mainline does: at
  KWin's 125 % scale the shader read the colour table wrong and the whole
  picture came out one dark colour. Not found why (a private KWin's
  pictures came out black, so it could not be looked at there).

## Flamingo's screenshot tool and color picker on Plasma (2026-12-07)

Quick Settings' Screenshot and Color Picker, and Print, Shift+Print,
Alt+Print and Meta+Shift+S (Spectacle's key, given to Print's action once,
tools/lite-windows.py MORE_KEYS, 2026-12-08), open Flamingo's own screenshot tool (parts/screenshot/
screenshot.plm, included by lite.plm) instead of Spectacle. KWin takes the
screen for it: tools/screenshot.py grab calls `org.kde.KWin.ScreenShot2`
CaptureScreen (raw pixels through a pipe, at the monitor's own resolution;
KWin 6.8 asks no permission of the caller) for each monitor, with and
without the pointer, and a one-off KWin script reports the monitors and the
windows on the workspace shown (their boxes, stacking order, the active
one) to a D-Bus name of its own, org.flamingo.Shot, for the moment it takes.
logic/screenshot.luau fills them into parts/lite/shotwins.plm's names (the
ones pleamar-wm gives mainline), so a click takes a window, Alt+Print the
active one. Grabbed in about 0.7 s (2560×1600). Lite's surface goes to the
overlay level and takes the keyboard while it is open. Elsewhere Lite uses
grim where the compositor has wlr-screencopy (no windows to pick: a click
takes the screen), and Spectacle or the portal where neither works
(tools/lite-capture.py). Print's three keys are the bridge's (tools/
lite-windows.py KEYS), taken from Spectacle as the other keys are, given
back by Uninstall. Seen on the owner's session: the tool open, the window
under the pointer framed, cancelled.

**Screen Record** (2026-12-07) is Flamingo's too (logic/screenrec.luau, as
mainline's, started by logic/litemain.luau): on Plasma tools/screenrec.py
records through the desktop portal's ScreenCast (one monitor, the pointer
drawn in), whose PipeWire stream GStreamer encodes (`pipewiresrc` →
VA-API's `vah264enc`, else `x264enc` → Matroska, with the default output's
sound through `pulsesrc`; the microphone beside it with ffmpeg, mixed in at
the end as mainline does), then the same ending: an MP4 in Videos ›
Screencasts and the notification. Plasma asks which monitor the first time;
the portal's restore token (`~/.cache/flamingo/screenrec/restore-token`,
persist mode 2) answers every time after. Start waits for that answer (two
minutes at most); cancelled, nothing is recorded and nothing is said.
Spectacle is kept where neither the portal nor wf-recorder can record.
Checked here: both encoders' pipelines with a test picture and the sound
(an H.264 and Opus Matroska file); the portal's dialog and a real recording
are the owner's first one.

**On every monitor** (2026-12-16, with mainline): each monitor is frozen with
its own picture, the bar is on the one the pointer is on, a box can be drawn
across them (put together at the finest scale of those it touches), a click
on a screen takes that one, and Shift+Print takes them all in one picture.
A recording is of one monitor: the one that holds most of what was chosen,
with a portal token of its own. Checked in a private KWin with two monitors:
frozen, and all of them in one 2560 × 800 picture in the editor. Dragging across monitors was
checked under pleamar-wm only, and no recording was made.

## The screen-share prompt (2026-12-16)

An app that asks to share the screen gets Flamingo's dialog
(parts/modals/screenshare.plm, GNOME's) instead of KDE's.
xdg-desktop-portal reads portals.conf only if it knew the desktop's name when
it started. Woken between two sessions it does not, and GTK's backend then
answers for everything (its file chooser in place of Flamingo Files').
tools/flamingo-lite.sh starts such a portal again when the shell starts, and
no longer starts the shell once the session is over, which is what woke it.

tools/share-portal.py is a portal backend of the user's own, for ScreenCast
alone, started by D-Bus when an app asks. It only asks: KDE's portal
(xdg-desktop-portal-kde) still makes the stream. KDE's portal shows no dialog
when it is given a choice to restore, so the app's request waits until the
shell has answered (the bridge's ShareAsk, logic/litewin.luau) and then goes
on with that choice written as KDE's own restore data (a QDataStream; compared
byte for byte with Qt's). "Remember this selection" is there when the app
asks for a choice that lasts; a remembered one starts with no question while
its monitor or app is still there.

KDE's own dialog still answers when the shell is not running or does not take
the question within 4 s, for a remote-desktop session, for a virtual display,
and while the screenshot tool is open. One window or one display at a time
(KDE's could take several, or a region). The dialog lists 16 windows.

Checked in a private KWin with two monitors and PipeWire, through the real
xdg-desktop-portal: the second monitor and a window each gave a stream,
Cancel gave the app "cancelled", a remembered choice started by itself. Not
yet with a browser or OBS in a real session.

**All Displays, stitched** (2026-12-18; **off for now**, the owner's
choice: `STITCH = False` in tools/share-portal.py, so All Displays is KDE's
own workspace stream again; the code below stays). KDE's own All Displays is KWin's
workspace stream, which draws the desktop as it is laid out in logical
pixels: monitors with different scales or heights left black steps and
bands in it (the owner's: a 2560 × 1440 monitor at 130 % beside one at
100 %, the smaller one 332 px lower). Now KDE's portal is asked for every
monitor's own stream instead (its restore data with all of them,
`multiple`), and tools/share-stitch.py puts them side by side, left to right
by their place, each scaled to the tallest one's height (KWin streams each
at the size asked for), in GStreamer's compositor at 30 frames a second,
out through a `pipewiresink` that provides a video source; the app is given
that one node. It is remembered as KDE's "Workspace" choice, so a
remembered All Displays is stitched again. With one monitor, or if the
stitching fails, the app gets what KDE gives. The stitcher ends with the
session (its log: `$XDG_RUNTIME_DIR/flamingo-share-stitch.log`).
Checked in a private KWin with PipeWire and WirePlumber, two monitors at
100 % and 130 %, through the real xdg-desktop-portal: one 2562 × 800 stream,
both monitors full height, read back with GStreamer. Not yet with a browser,
Discord or OBS in a real session, nor its cost measured there (CPU
compositing). A changed share-portal.py is used once the backend starts
again (the next login, or once it is ended).

A shared window's sound (2026-12-19; off since 2026-12-20, the owner's call:
`ENABLED` in tools/share-audio.py, which then ends at once and every
program's sound is shared again): Discord on Linux records every program
that plays sound, one `discord_capture` stream aimed at each, whatever was
chosen (it is told only the picture). When a window is shared,
share-portal.py runs tools/share-audio.py with the window's process (the
shell's answer carries KWin's `pid`; a choice kept from before finds it by
the window's app and title) and the portal's video nodes. It moves the
captures of the programs taking that video, when aimed at another program's
playback, to a silent source of its own (the default metadata's
`target.object`); the window's program, with what it started and what its
own program started (a browser's audio process), stays, and so do captures
of a device (a microphone). A whole display shared is left as it is. Ended
(the session closes: SIGTERM), it puts them back. Checked on this machine
with silent `pw-play` and `pw-record` streams through the real PipeWire and
WirePlumber: the other program's recorder moved to the silent source, the
window's kept, both back afterwards. Not yet with Discord itself in a share.

## OSDs over fullscreen windows (2026-12-07)

The volume, microphone and brightness OSD and the workspace switcher popup are
drawn on a surface of their own at KWin's overlay level (lite.plm `losd`,
layer 9), so they show over a fullscreen window as GNOME's do; the bar's
surface stays at the top level, under it. Their state stays in the bar's
surface (parts/osd/osd.plm, wsswitch.plm) and their drawing is apart
(osd-draw.plm, wsswitch-draw.plm), because what is declared inside a named
surface cannot be read outside it, nor by that surface's own `open:`, and a
closed surface's rules do not run. A new surface appears only when the shell
starts again (`tools/plasma-reload.sh shell`), not on a reload. Seen on the
owner's session: the volume OSD on the overlay surface. Not seen over a real
fullscreen game. pleamar keeps a closed surface mapped (empty), so this
surface sits over a fullscreen window all the time, transparent and taking no
input; whether that costs a game KWin's direct scanout has not been measured.
While the workspaces slide (the overview effect draws the slide, KWin's own
slide effect off), the shell's bar surface is drawn over them from a
thumbnail made as soon as the surface is known, not when the slide starts:
one made then drew nothing for its first frames and the bar, dock or top bar
blinked out and back (2026-12-07). The OSD surface is told apart from the
bar's by its layer (KWin's overlay, 9) and drawn over the slide too
(ScreenView `osdWindow`; kwin/tests/states.qml checks both). Not yet seen
in a real slide.

Since 2026-12-16 the workspace switcher popup has its own (`lwso`), on every
monitor while it shows: with Separate Workspaces per Monitor it is drawn on
the one that switched. KWin's script tells what each monitor shows
(tools/lite-windows.py `mons`, by the workspace's id, so one closed before it
is no switch) and logic/litewin.luau sets `wso.mon`, the monitor's number, -1
the bar's. Seen in the private KWin with two monitors.

Flamingo Settings rounds its own corners on Plasma (settings.plm: a clip at
the window's radius, square while maximized; settings.luau sets st.round
from KDE's session), since Flamingo Glass leaves pleamar's windows alone (the
shell's surfaces share its window class). Seen on the owner's session
(2026-12-08).

## Several monitors (2026-12-08, the primary one 2026-12-16)

The shell's surface, the wallpaper's (`lwall`) and the desktop menu's copies
are on every monitor (`screens: each max 4`); the bar, its menus, the desktop
icons and the OSDs are on the **primary** one only, as GNOME's panel: System
Settings › Display & Monitor › Primary. pleamar numbers its copies as the
compositor announces the monitors, which is not the order of preference, so
tools/monitors.py asks KWin (`kde_output_order_v1`, its first is the primary)
and tools/lite-entry.py writes the number and the name into what runs
(`mon.main`, `lite.rmain`, `lite.rname`; lite-run.plm, lite-taskbar.plm). The
bar's room is kept there alone, by `lres`. When the primary changes
logic/litemain.luau starts the shell again on it (1.5 s later; at most once a
minute for the same monitor). The minimize targets and the taskbar's previews
follow it too.

Seen on the owner's laptop with a second monitor: the wallpaper on both,
nothing reserved on the other. Checked in a private KWin with two monitors:
the bar starts on the primary one, and moves when it is changed. Not checked
yet: a video wallpaper on the second monitor, the KWin overview's cards per
monitor.

## Separate workspaces per monitor (2026-12-16)

Settings › Multitasking › Multi-Monitor › Separate Workspaces per Monitor is
KWin's own option (kwinrc `[Windows] PerOutputVirtualDesktops`, KWin 6.8;
System Settings has it too). KWin is the truth, as for Night Light: the bridge
says what it is with the workspaces (`per`), the shell writes it only when
Flamingo Settings changes it, and settings.conf `workspaces_per_monitor`
follows. An older KWin has no such option: the switch does nothing there.

With it on:
- KWin's switching keys and swipes act on the monitor the pointer is on (its
  active output). The list of workspaces is one for all; each monitor shows
  its own of them. Super+Shift+Page Up / Down and Super+Shift+N carry a window
  on its own monitor (kwin/scripts/flamingo-wm `shownOn`, `showOn`); an empty
  workspace goes only when no monitor shows it; tiling lays out what each
  monitor shows.
- The overview (Core.qml `ovScreen`, taken as it opens) is on the pointer's
  monitor with the search, the dash and the app grid. KWin gives a full-screen
  effect every monitor, so the others draw their desktop as it is, live
  (ScreenView `here`, `asDesktop`: the same drawing a workspace slide starts
  from). A press there closes the overview; it does not reach the window.
- Only the monitor that switched slides (`slideScreen`).
- The bar's pill is the primary monitor's workspace; the switcher popup is on
  the monitor that switched.
- The shell is told `Overview "2"` when the overview is on a monitor without
  the bar, and leaves its bar and desktop icons as they are (`lite.kaway`).

Checked in a private KWin with two monitors and a pointer of its own: each
switched alone, a window carried, the overview and the app grid on either, the
option changed from both sides. Not tried there: the swipe gestures, tiling,
the Immersive Workspace, a fullscreen window on the other monitor.

## The taskbar's edge, length and autohide (2026-12-14)

Advanced Layout › Taskbar (Dash to Panel's Position tab) on Flamingo Plasma:
the room the bar keeps is a fixed number in lite-taskbar.plm, so
tools/lite-entry.py writes its one strip (`lres`: edge, thickness, none
while the bar hides) and the shell's margins from settings.conf each time
Lite starts, and logic/litemain.luau starts Lite again when Position,
Thickness or Autohide change (1.5 s after the last change). A surface
closed with `open:` still keeps its room on KWin: a first try with eighteen
strips, one per edge and thickness, each open only when in use, squeezed the
shell into 128 px on the owner's session for five minutes (2026-12-14). Dodge Windows
needs to know which windows touch the bar: logic/litewin.luau sends `band TOP
THICKNESS LENGTH ANCHOR ON` to tools/lite-windows.py, which loads the window
watcher again with it (`BAND`, `barHit`, a window's `bar` flag, told when a
window's frame comes to touch the bar or leaves it), and the shell reads
`lite.tbcov`. Show Desktop is KWin's own ("Show Desktop" shortcut). **Never
run in KWin yet**: the watcher's script was only checked with `node --check`.

## Window previews and the screen transition (2026-12-14)

- **Window previews** (Advanced Layout Settings › Window Previews): KWin
  draws them, kwin/previews/main.qml, a declarative KWin script
  tools/lite-windows.py loads (`loadDeclarativeScript`, from a copy under a
  new name each start) and unloads. The shell says what to show
  (logic/litewin.luau `previews {…}`: the item's windows' internalIds, where,
  the colours); the script waits for it (`PreviewsWait`, answered when there
  is something new) and says where the pointer is (`PreviewsHover`). The
  taskbar's and the dock's items set hp.k as mainline's do
  (parts/taskbar/taskbar.plm, parts/lite/dock.plm); they go 300 ms after the
  pointer leaves the bar, the dock and them. Its window is a KWin internal
  window (OverlayLayer, over the shell's surfaces). Tried in a private KWin
  (kwin/tests/transition.sh 4-previews); the close button is a "×" glyph,
  not window-close-symbolic.
- **The pointer in the screen transition** (2026-12-16): KWin paints the
  pointer into the frame while an effect runs (no plane of its own then), so
  it was in the held picture and stood still until the fade. The effect hides
  KWin's and draws it itself, over the picture, where it is. Seen in the
  effect's own frames in a private KWin with two monitors. Flamingo's own
  effects are built again when their source changes, not only for a new KWin
  (installer/kwinfx.go kwinFxSource); KWin loads the new one at the next login.
- **The screen transition** (Flamingo Transition, kwin/native/
  flamingo-transition): Settings' Style tiles and Quick Settings' Dark Style
  (sty.cap: logic/litewin.luau freezes the screen; sty.release: held 600 ms,
  faded in 900, as parts/wm/transition.plm), and a layout's change
  (tools/flamingo-lite.sh restart freezes before the shell ends; the new one
  lets it fade 3 s after it starts, 500 ms). It lets go by itself after 8 s.
  Tried in a private KWin (kwin/tests/transition.sh: KWin's log shows the
  picture taken and faded; spectacle's pictures are KWin's own rendering, not
  the effect's frame, so they don't show it). Needs installing
  (docs/deploy.md).

- **The window watcher went blind** (fixed 2026-12-14): KWin numbers a
  new script by how many scripts it holds, so one loaded again after another
  was taken out gets the number, and the D-Bus object /Scripting/ScriptN, of
  a script still there; `run` on that path ran the other one and the new one
  never started. The band's reload of the watcher, three seconds after the
  shell starts and after the previews' script, hit it every time: no window
  seen, every pinned app "not running". Scripts are now started with
  Scripting.start (it runs every script not running yet): tools/
  lite-windows.py, open-settings.py, screenshot.py. Also: an old helper ending
  late no longer unloads the new one's scripts (its pid in
  `$XDG_RUNTIME_DIR/flamingo-lite-windows.owner`).
- **A press on a running item's icon toggles it** (2026-12-14): while the item
  has the focus its windows are minimized (tk.mini, every one of them, not
  only the focused window); otherwise they come back, the first on top.
- **The previews were gone after the shell's first restart** (fixed
  2026-12-14): Qt keeps a folder's listing as it first read it, so a new
  copy of kwin/previews/main.qml in $XDG_RUNTIME_DIR was refused ("File name
  case mismatch"). Each copy now goes in a folder of its own
  ($XDG_RUNTIME_DIR/flamingo-previews/<time>-<pid>/main.qml).
- **The previews' icons and window peeking** (2026-12-14): each title has
  its app's icon left of it (16 px, the window's own icon), and no title is
  bold any more (mainline's previews.plm neither). Resting on a preview for
  150 ms reveals its window: KWin's Highlight Window effect (what Plasma's
  taskbar uses) fades the others out and this one in, minimized or on
  another workspace too, until the pointer leaves, a click, or the previews
  go. The script can't send the effect its list itself (a DBusCall sends a
  JavaScript list as `av`, the effect takes `as`), so it asks the helper
  (`PreviewsPeek`, ids separated by spaces), which calls
  org.kde.KWin.HighlightWindow.highlightWindows. The effect fades every
  normal window it isn't given, and to KWin the shell's own layer surfaces
  (resource class "pleamar": the wallpaper, the bar, the dock) and the
  previews are normal windows: they are given too, or the whole desktop
  went black. Checked outside KWin
  (`kwin/tests/run.sh previews`); the effect itself only in the session.
  Flamingo Desktop's previews have neither the icon nor peeking yet.

## Pins dragged, the edge barrier (2026-12-16)

A pinned item of the dock, the taskbar or KWin's overview's dash is dragged
along it to another place (parts/taskbar/pindrag.plm; Dash.qml, `DockMove`
to the bridge); a click is now on release. The order is session.conf's `dock`
line. The installer sets KWin's edge barrier to 0 px once (kwinrc
[EdgeBarrier] EdgeBarrier, System Settings › Screen Edges; put back by
Uninstall); the corner barrier is left as it is. Checked in a private KWin:
the taskbar and the dock dragged, the order saved; the dash in
kwin/tests/states.qml.

The primary monitor the lock and login screens are told (tools/monitors.py
session()) has to be one the kernel has a connector for: until 2026-12-16 a
headless test of the shell wrote its own ("HEADLESS-1") into the owner's real
lock screen, which then showed its prompt on the first monitor plugged in.

**A covered window in the screenshot tool** (2026-12-16): clicking a window
with something over it takes KWin's picture of it alone (ScreenShot2
CaptureWindow; tools/screenshot.py kwin_alone); what is see-through in it
shows the blurred wallpaper. One with nothing over it is cut from the frozen
screen as before. Seen in the private KWin.

**Zen's sidebar** is glass whenever Blur Windows is on (Transparent Browsers
is for the pages): KWin's behind the window in its regular mode, Zen's own
acrylic sidebar over the page in compact mode, at Window Opacity and Blur
Strength (tools/adapt-apps.py Zen). Read when Zen starts. Seen with Zen 1.26b.

## Tiling brought level with Flamingo Desktop (2026-12-17)

- **Turning it on and off** eases every window from where it is seen to its
  place and back, 250 ms, its old picture fading into the new one. Before, no
  window that had opened with an animation ever eased: KWin tells a scripted
  effect's `animationEnded` the window and an id that is always 0, so the
  opening's mark stayed on it. And turning it off moved them with the effect
  already told tiling was off.
- **Settings › Multitasking › Tiling**: Per Workspace (the script's
  PerWorkspace and Layouts: workspaces 1 to 9), besides the border and the
  gaps; **Focus**: KWin's FocusPolicy (FocusFollowsMouse, 80 ms), always or
  while tiling is on. Scrolling centres columns that do not fill the area,
  one column too, as mainline.
- **Meta and the right button** on a tiled window moves the split, the other
  windows following.
- Checked in the private KWin with the shell, its keys pressed there: the
  keys above, the two layouts, per workspace, focus on hover, the gaps and
  the border, the split, and pictures of the animations (slowed down).
  Not there: the three-finger swipe between columns; columns past the edge
  still show on a monitor beside.

- A window that draws its own title bar does not fade while it is stretched:
  flamingo_glass keeps a picture of it for its corners, and the old frame
  stayed in it until the program drew again (2026-12-17, checked with Files
  and Zen in the private KWin: tiling on and off, maximize and restore).

## Scrolling across monitors and Super + scroll wheel (2026-12-23)

- **Scrolling on more than one monitor**: KWin's monitors are one plane,
  so a column scrolled past one monitor's edge showed on the next one and
  took its clicks. The strip still runs past an edge with nothing beyond
  it. Where another monitor is beyond it, a column crossing the edge is
  cut to the part on its own monitor (a narrower window: it ends where the
  monitor does), and one with too little there (under 160 px, or less than
  the program's least width) or none waits exactly under the nearest
  column in view, which is raised over it (kwin/scripts/flamingo-wm
  arrange, `spills`). Tried first, and why not: moved off every monitor
  (KWin pulls a window there back until a quarter shows,
  Window::checkOffscreenPosition); faded out (the overview draws a window
  at its opacity: they were missing there); left out of the other
  monitor's picture by Flamingo Scroll (the owner's report: clicks still
  went to the hidden column there, focusing took several clicks, and what
  was under it was not drawn again, so the pointer trailed). Tried in a
  private KWin with two monitors side by side (kwin_wayland --virtual
  --output-count 2): the edge column cut at the edge, nothing on the
  second monitor, the overview shows every column on the first.
  Each window's monitor is the one it was put on: a monitor change while
  the window is still where the layout put it is the layout's own (a
  Wayland resize lands when the program has drawn, later than the move:
  a cut column was taken to have been sent to the next monitor, and went
  there, the owner's report); moved anywhere else, by hand or a key, it
  is the window's new monitor.
- **Super + scroll wheel** (Flamingo Scroll too):
  a script or QML effect never hears the wheel, so the effect binds
  Meta with the wheel in KWin (the window under the pointer does not
  scroll) and invokes the script's FlamingoScrollPrevious / Next: tiled,
  the window beside the one with the keyboard in the layout (Scrolling: the
  strip follows), stopping at either end; floating, the next of the
  workspace's windows on the monitor under the pointer, round again. In a
  private KWin: it loads, and the shortcuts go through the windows. **Never
  run**: a real wheel with Super held (no mouse to turn in a private KWin).

