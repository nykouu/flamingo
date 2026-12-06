# Flamingo Lite

Flamingo's shell on a desktop that is not pleamar-wm: KDE Plasma (KWin),
Hyprland, Sway, niri and other layer-shell compositors. A plain pleamar
scene, `lite.plm` (and `lite-taskbar.plm` for the Taskbar layout), started
by `tools/flamingo-lite.sh` as `--answer-as wm`, so Flamingo Settings is the
same program for both and says the same things.

## How it stays in step with mainline

Lite includes the same part files as `session.plm` and runs the same logic
modules. Only these are its own:

| File | What it is |
|---|---|
| `lite.plm` | the entry: which shared parts, on what surface |
| `lite-taskbar.plm` | the same for the Taskbar layout (bottom edge, 48 px), written from `lite.plm` by `tools/lite-entry.py`: never edited |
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

## What is there (checked headless under pleamar-wm, 2026-12-05)

The top bar (clock, status, Activities pill), Quick Settings, the calendar,
notifications and banners, the polkit dialog, OSDs, the start menu and
taskbar, the dock for Top Bar & Dock and Ubuntu, the search (Super+Space's
panel). Super on its own: the start menu with Taskbar, the search with
GNOME, Top Bar & Dock and Ubuntu. Activities and the dock's Show Apps open
the search (there is no overview or app grid).

## Not there, or not checked

- **Never run on KDE Plasma or any other compositor yet**: the KWin bridge
  (windows, Super, Meta+Space), the installer's Plasma step and its
  Uninstall are written from KWin's documented interfaces and untested.
- The wallpaper is Lite's own surface (`surface lwall` in `lite.plm`, the
  background level) where the installer replaced Plasma's shell, or where
  an empty `~/.config/flamingo/lite-wallpaper` exists; elsewhere the
  desktop keeps its own. Written and checked, but not seen: under
  pleamar-wm the shell's own background covers it. Still pictures only (no
  video wallpapers), and no desktop icons.
- Choosing Flamingo Lite alone in the installer still runs the steps of
  the whole desktop (pleamar-wm's session, the login screen question).
- The dock lies over the windows (a surface keeps room at one edge: the bar's).
- Pinned programs are `dock_pins` in settings.conf (.desktop ids, commas);
  no Pin / Unpin menu, no window previews, no right-click menus on items.
- Quick Settings still shows pleamar-wm's own toggles (Tiling, Screenshot,
  Screen Recording, Color Picker); they do nothing here.
- No overview, app grid, workspaces pill beyond one, window effects, lock
  screen (Lock asks the desktop's: `loginctl lock-session`), Alt+Tab.
- Settings panels that write pleamar-wm's files (Displays, Keyboard, Mouse,
  Multitasking, shortcuts) change nothing on another desktop.
