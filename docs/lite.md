# Flamingo Lite

Flamingo's shell on a desktop that is not pleamar-wm: Hyprland, Sway, niri
and other layer-shell compositors. A plain pleamar scene, `lite.plm` (and
`lite-taskbar.plm` for the Taskbar layout), started by
`tools/flamingo-lite.sh` as `--answer-as wm`, so Flamingo Settings is the
same program for all three editions and says the same things.

On KDE Plasma the same scene is **Flamingo Plasma** (`docs/plasma.md`): with
Flamingo's KWin effects loaded the scene's logic sets `lite.plasma`, and
Super and Activities open KWin's overview instead of the search. Flamingo
Lite can still be started on Plasma without them (the installer's Flamingo
Lite alone): it is then as on any other desktop, beside Plasma's own shell.

## How it stays in step with mainline

Lite includes the same part files as `session.plm` and runs the same logic
modules. Only these are its own:

| File | What it is |
|---|---|
| `lite.plm` | the entry: which shared parts, on what surface |
| `lite-run.plm`, `lite-taskbar.plm` | what runs (the second for the Taskbar layout), written from `lite.plm` by `tools/lite-entry.py` for this machine's monitors and settings each time Lite starts: never edited, not in git |
| `parts/lite/compat.plm` | the names the shared parts read from the window manager, as they are without one |
| `parts/lite/windows.plm` | the dock's and taskbar's items, under pleamar-wm's own names |
| `parts/lite/dock.plm` | the dock (mainline's is drawn inside the overview's part) |
| `logic/litemain.luau`, `logic/litewin.luau` | which modules start; the desktop's windows |
| `tools/lite-windows.py` | KWin's windows and the Super key (a KWin script over D-Bus) |

A part that needs something of the window manager says it as an event and
`parts/taskbar/wmacts.plm` does it in mainline (the taskbar's presses,
Settings started and raised, workspace swipes). When a shared part starts
reading a new name of the window manager's, `pleamar --check lite.plm`
fails with that name: give it in `parts/lite/compat.plm`.

## What is there (checked headless under pleamar-wm, 2026-12-06)

The top bar (clock, status, Activities pill), Quick Settings, the calendar,
notifications and banners, the polkit dialog, OSDs, the start menu and
taskbar, the dock for Top Bar & Dock and Ubuntu, the search (Super+Space's
panel) and the app grid (Show Apps on the dock, the start menu's All Apps:
`parts/lite/apps.plm`, with mainline's grid, folders and search results; the
dash is shown with it for the layouts that have no dock; on Flamingo Plasma
the app grid is KWin's overview's second view instead, with the same apps
and folders). Super on its own:
the start menu with Taskbar, the search with GNOME, Top Bar & Dock and
Ubuntu (on Flamingo Plasma, KWin's overview). The workspace pill and the
workspace switcher popup follow the desktop's workspaces where the logic is
told them (KWin only, so far).

## Not there, or not checked

- **Never run on another compositor yet**: only inside pleamar-wm's
  headless session, as a layer-shell client.
- The wallpaper is Lite's own surface (`surface lwall` in `lite.plm`, the
  background level) where the installer replaced Plasma's shell, or where
  an empty `~/.config/flamingo/lite-wallpaper` exists; elsewhere the
  desktop keeps its own. Written and checked, but not seen: under
  pleamar-wm the shell's own background covers it. A video wallpaper plays
  there as mainline's (docs/plasma.md, "Video wallpapers"). Desktop icons
  on it, as mainline's (2026-12-06: parts/background/desktop.plm, shared;
  logic/desktop.luau, started with the wallpaper), on every workspace;
  not yet seen in the session.
- The dock lies over the windows (a surface keeps room at one edge: the bar's).
- Pinned programs are `dock_pins` in settings.conf (.desktop ids, commas).
  The right button on a dock or taskbar item opens its menu
  (parts/overview/appmenu.plm, mainline's): its open windows, New Window,
  its actions, Pin to Dash / Unpin (they write dock_pins), Add to Desktop,
  Quit (closes its windows). No window previews.
- Quick Settings' Screenshot, Screen Recording and Color Picker use the
  desktop's own tools (tools/lite-capture.py). Tiling does nothing outside
  Flamingo Plasma.
- No window picker, window effects, lock screen (Lock asks the desktop's:
  `loginctl lock-session`) or Alt+Tab: the desktop's own (on Flamingo
  Plasma, Alt+Tab is KWin's in Flamingo's look: docs/plasma.md).
- Settings leaves out what only pleamar-wm or KWin carries out
  (settings/edition.luau says which edition it is; the scene reads
  `st.lite`): the Displays, Multitasking, Mouse & Touchpad and Keyboard
  panels (in the search too); Power's Screen Blank; Privacy's Screen Lock;
  Accessibility's Typing Assist; in Appearance the Lock Screen group, Static
  Workspace, Desktop Cube and Jelly Mode, Effect's Blur Windows Behind and
  Blurred Overview Background, and in Advanced Layout Settings whatever is
  the overview's (Super Key Opens › Overview, Double Tap, Show Overview on
  Login, Taskbar in Overview), Window Previews and Dodge Windows.
- Choosing Flamingo Plasma or Flamingo Lite without Flamingo Desktop in the
  installer still runs the whole desktop's steps (pleamar-wm's session, the
  login screen question).
