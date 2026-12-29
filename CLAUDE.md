# Flamingo Shell: project rules

Flamingo Shell is a **pleamar-wm shell that faithfully replicates the GNOME 51 desktop shell**.
It comes with **Flamingo Settings**, a faithful replica of `gnome-control-center` that configures
the shell and pleamar-wm. Both are pleamar scenes (`.plm` + optional `.luau`). They live in the
user's pleamar config folder and are not GNOME code.

Read this file before every task. If a request conflicts with it, say so before acting.

---

## 1. The goal

**Fidelity first.** Each part should be indistinguishable from GNOME 51 at a glance and under
close inspection: layout, spacing, radii, typography, colours, icons, shadows, animation curves and
durations, hover/press/focus states, and keyboard behaviour.

- **Replicate, don't reinterpret.** No "inspired by", no improvements, no extra flourishes. When
  in doubt, do what GNOME 51 does.
- **Replicate GNOME's look, not its gaps.** Where GNOME is missing something or refuses to work
  with something (server-side decorations for programs that ask, icons for windows no .desktop
  file names, tray icons, X11 features), do what KWin does instead, in GNOME's look. Never add
  per-program special cases: read the standard hint (Motif, `_NET_WM_ICON`, xdg-decoration).
  One exception, the owner's (2026-12-16): DaVinci Resolve gets a title bar it asks not to have.
- **The reference is GNOME 51 specifically**, not GNOME 4x or memory of "how GNOME looks". GNOME
  changes details every release (quick settings, the calendar/notification drawer, the overview,
  accent colours, the app grid). Check the real thing before building or changing a part:
  - the `gnome-shell` source for that release (`data/theme/gnome-shell-sass/`, `js/ui/`). The
    sass gives exact sizes and colours. The JS gives behaviour and animation durations/easing
    (e.g. `ANIMATION_TIME`, `Clutter.AnimationMode.*`).
  - the `gnome-control-center` source and its `.ui`/`.blp` files for panel layouts.
  - `libadwaita` (style sheets, widget metrics) and the Adwaita icon theme.
  - screenshots or recordings of a real GNOME 51 session when the source is ambiguous.
- If a reference can't be reached (network is restricted on this machine), **say so and ask**.
  Don't fill the gap from memory without flagging it as a guess.
- Write down measured values (sizes, colours, durations, easing) as tokens (see §4), with a
  comment naming where they came from.

### The one exception: the redesigned flyouts (owner's decision, 2026-12-02)

Quick Settings, the calendar (date menu) and the overview's search follow
the **GNOME Design Dreams concepts** the owner chose (redesigned Quick
Settings with an edit mode, a volume panel with devices and a mixer, media
and notifications in Quick Settings; a calendar with weather, events and
world clocks; search results in one panel), not GNOME 51. They are the
default. GNOME 51's own versions stay, faithful as before, behind Settings ›
Appearance › More › **Legacy Flyouts** (`ui.legacy`, settings.conf
`legacy_flyouts`): keep both working, and keep the legacy ones to §1's rules.
The redesigned ones still use GNOME 51's tokens, palette roles, icons,
typography and motion, and §3's rule on data: weather, events and world
clocks come from real sources (GNOME Weather's and Clocks' settings,
Evolution Data Server) and are hidden when not set up.
Where they live: parts/quicksettings/quicksettings.plm (edit mode, the
Screenshot toggle, the mixer, the media card), parts/quicksettings/qsnotes.plm
(the notifications), parts/datemenu/datemenu.plm with logic/today.luau and
tools/today.py, and parts/overview/appgrid.plm (the search panel); each piece
is gated by `ui.legacy`. The screenshot tool (parts/screenshot/) is the owner's design too,
not GNOME's screenshot UI, in both modes.
So is the lock screen's **Sonoma** style (2026-12-22): Settings › Appearance ›
Lock Screen › Style (`ui.lockstyle`, settings.conf `lock_style`), WACK
Sonoma Lockscreen's Cupertino mode in parts/lock/lock.plm and Plasma's
LockUi.qml; GNOME's lock screen stays the default and keeps to §1.

## 2. Scope

### Phase 1: Flamingo Shell (the GNOME Shell replica)

Build in roughly this order. Each part must be complete and faithful before it counts as done.

1. **Top bar:** Activities/workspace indicator pill, clock (centre), status area (right),
   app menu where GNOME 51 has it, its states and the fullscreen/overview transitions.
2. **Quick settings menu:** toggles, sliders (volume, brightness), sub-menus (network, Bluetooth,
   power mode…), the system row (screenshot, settings, lock, power), and the background-apps
   section.
3. **Date/notification drawer:** calendar, events, world clocks/weather sections as GNOME
   shows them, notification list, Do Not Disturb, "Clear".
4. **Notifications:** banners, their stacking/expanding and their actions.
5. **Overview:** workspace thumbnails, window previews with titles and close buttons, the search
   entry, the dash, and the gesture-driven open/close (Super, three-finger swipe) that follows
   the finger.
6. **App grid (app drawer):** pages, page indicators, folders (open/rename/drag in and out),
   drag-to-reorder, and search results.
7. **Dash:** favourites, running indicators, drag-and-drop, Show Apps button.
8. **Polkit authentication dialog:** GNOME's modal (avatar, user, password entry,
   cancel/authenticate, the error shake). Also the other system modals: end-session/power-off
   dialog, run dialog (Alt+F2) and keyring/password prompts where possible.
9. **OSDs:** volume, brightness, keyboard-layout switcher, and the workspace switcher popup.
10. **Lock screen / screen shield** (clock, notifications, unlock prompt), once the above are done.
11. **Window switcher** (Alt+Tab) and **app switcher**.

### Phase 1: Flamingo Settings (the gnome-control-center replica)

- Same window chrome, sidebar, search, header bar and panel layouts as `gnome-control-center` 51.
- **Keep** panels whose settings still apply (Appearance, Notifications, Sound, Displays, Mouse &
  Touchpad, Keyboard, Power, Multitasking, Search, Apps, Accessibility, Date & Time, Users, About…),
  using the original layout, row order, wording and widgets.
- **Adapt** settings that mean something else under pleamar-wm. Keep the GNOME look and panel
  structure, but write to pleamar-wm's config instead of GSettings:
  - Displays → `session.conf` `monitor` lines (resolution, refresh, scale, position, transform, VRR).
  - Keyboard / Mouse & Touchpad → `session.conf` `keyboard`, `pointer`, `touchpad`.
  - Keyboard shortcuts → `keys.conf` (`bind`/`unbind`/`gesture`). Never write bindings into a scene.
  - Multitasking → pleamar-wm layouts (`layout` lines), workspaces, hot corner and gestures.
  - Power → `session.conf` `idle`.
  - Appearance → Flamingo's theme (accent colour, light/dark, wallpaper in `autostart`).
- **Drop or hide** panels that have no meaning here (e.g. ones that depend on GNOME-only daemons),
  unless a pleamar service backs them. List what was dropped and why in `docs/settings-map.md`.
- Before writing any config file, read it and change only the lines you own. Keep the user's
  comments and lines. Use `pleamar-wm config` to confirm how `session.conf` was understood.

### Phase 2 (planned, not now): plan for it, don't build it

- **Colour schemes** beyond Adwaita light/dark and accent colours.
- **Remakes of GNOME extensions** (e.g. Dash to Dock, AppIndicator, Blur my Shell style effects).

Phase 1 must not hard-code anything that would block these (see §4).

### Final phase: polish (once the features are in)

The last goals, after everything above is built:

1. **Optimizing:** profile the shell and Settings (`pleamar --docs measuring`, `--record`) and
   cut what costs: frame time, idle wake-ups, logic polling, helper processes, start-up time.
2. **Adding missing animations:** every transition GNOME 51 animates, with its own duration and
   easing from the source (`js/ui/`), measured rather than assumed.
3. **Refining the UI:** a pass over each part against GNOME 51 for spacing, sizes, colours,
   states and wording; fix what is off and update `docs/fidelity.md`.
4. **Cleaning the code:** remove dead code and leftovers (test hooks, old copies, unused
   icons and tools), merge duplicated pieces into components, keep comments and docs current.

## 3. pleamar rules (non-negotiable)

The `pleamar` skill is the authority on the language. Load it before touching any `.plm`/`.luau`.

- **Never guess a keyword, property, element, service or field.** Check it with `pleamar --grammar`
  and `pleamar --docs reference` (grep it). It is not QML: no `Rectangle`, `anchors`, `Behavior`, JS.
- **Run `pleamar --check <file>` after every edit** to every scene and library you touched. A task
  isn't done while any check fails.
- **The logic (`.luau`) only reports facts.** It never draws, moves props or knows coordinates.
  Animation lives in the scene (springs, `follow`, rules, gestures).
- **Permissions are explicit and minimal.** Listening (`"audio"`) ≠ commanding (`"audio.volume"`).
- If something GNOME does needs a service pleamar doesn't have (e.g. a polkit agent hook,
  calendar/EDS, NetworkManager details), **stop and report it** with what is missing. Don't fake
  it with hard-coded data presented as real.
- Remember the usual traps: ranges exclude their end; a press goes to the zone declared **last**
  (grace zones go first); in one frame the last rule wins; a loose `clip` runs to the next
  `surface`; surfaces must leave room for shadows; give icon-only zones a `label:`.
- Icons are `image iw_NAME` (white SVGs in `icons/w/`) drawn with `tint:`. A `figure` fills an
  icon's sub-shapes as one and loses its holes (checked: the half moon, the gear), so figures
  are only for shapes without holes that need animating by layer.
- For effects the language can't express cleanly, write a WGSL `shader` (reference §8.1) instead
  of stacking dozens of shapes.

## 4. Architecture: built to be extended

```text
~/.config/pleamar/shells/flamingo/
  CLAUDE.md
  session.plm / session.luau       the entry: Flamingo is the window manager (wm/ links here)
  preview-*.plm                    dev previews of one part, as plain layer-shell scenes
  tools/devloop.sh                 the check/screenshot bridge (keep it running while working)
  parts/                           one folder per shell part
    topbar/  quicksettings/  datemenu/  notifications/  overview/
    appgrid/  dash/  modals/ (polkit, endsession, run)  osd/  switcher/  lockscreen/
  lib/                             shared widgets that match libadwaita/gnome-shell
    button, toggle, switch, slider, entry, popover, menu, list-row, avatar, spinner…
  theme/
    tokens.plm                     every size, radius, spacing, font, duration, curve
    palette.plm                    the active colour roles (bg, fg, accent, card, border…)
    schemes/adwaita-light.plm      schemes only set palette roles
    schemes/adwaita-dark.plm
  icons/                           Adwaita (symbolic) SVGs, with their licence/attribution
  extensions/                      empty for now: the slot Phase 2 remakes plug into
  settings.plm / settings.luau     Flamingo Settings (gnome-control-center replica), its own
                                   program: `pleamar --scene ~/.config/pleamar/wm/settings.plm`.
                                   At the root so it shares theme/ and icons/ (include paths
                                   cannot go up). App id org.flamingo.Settings: the WM draws no
                                   title bar on it (logic/wm.luau marks it wm.own) and carries it
                                   by its own header bars.
  settings/
    frame.plm                      the window: split view, sidebar, header bars
    <panel>.plm / <panel>.luau     one pair per panel (appearance first)
  docs/
    fidelity.md                    per part: reference used, what matches, known gaps
    settings-map.md                GNOME setting → pleamar-wm/Flamingo setting, kept/adapted/dropped
```

Rules that keep it adaptable:

- **No literal colours or magic numbers in parts.** Every colour is a palette role. Every size,
  radius, duration and curve is a token. A colour scheme must be a single file that changes the
  palette and nothing else.
- **Parts don't reach into each other.** They talk through declared facts/events. The entry file
  composes them. An extension must be able to add, replace or hide a part (e.g. swap the dash for a
  dock) without editing the part's own file.
- **Settings are one source of truth.** Shell-only preferences (accent, clock format, dash
  favourites…) are saved in one place that both the shell and Flamingo Settings read. Check the
  "saved settings" recipe in `pleamar --docs recipes`. WM settings stay in `session.conf`/`keys.conf`.
- **New behaviour bound to keys = an `event` in the scene + a line in `keys.conf`.** For example, the
  overview on Super: declare the event, handle it with `on`, bind it. Never hard-code keys in a scene.
- Shared widgets go in `lib/` the second time they are needed, not copy-pasted.

## 5. Look and feel

- Use the user's **Adwaita design system** as the starting reference for colours, type, spacing,
  radii, shadows, state tints, motion and icons. It's a claude.ai artifact:
  `https://claude.ai/code/artifact/e491335d-b736-47e3-8c89-c478a4ae454e`. Read `project/README.md`
  first, then `project/tokens.json` (light/dark themes, the nine accents, spacing, radii, shadows)
  and the symbolic SVGs in `project/assets/Icons/`. Use the artifact tools to read it.
  - Port its tokens into `theme/tokens.plm` and the scheme files, keeping its names
    (`window-bg-color`, `accent-bg-color`, `card-bg-color`, `radius-*`, `spacing-*`, `shadow-*`,
    `dim-opacity`, `border-opacity`…). That way Flamingo's palette roles map one-to-one to
    libadwaita's, and Phase 2 colour schemes work the same way as Adwaita's.
  - Recreate its rules in pleamar terms. State is a tint of the current foreground, not a new
    colour (button 10/15/30 %, flat 7/16 %, troughs and borders 15 %). Accent text is derived in
    OKLab (lightness ≤ 0.5 light / ≥ 0.85 dark), so work it out for every accent, not only Blue.
    Focus is a 2 px accent ring at 50 %. Motion is 200 ms ease-out-quad.
  - Follow its writing rules for every label in both apps: header vs sentence capitalisation, "…"
    only when more input follows, no trailing periods, verb buttons with *Cancel* first, and proper
    typography (× – • ’ “ ”).
  - **Know its limits.** It describes **libadwaita** (so it applies directly to Flamingo
    Settings) and is pinned to libadwaita commit `39fff66`. GNOME Shell has its own stylesheet
    (`gnome-shell-sass`) with different sizes for the panel, quick settings, the overview, OSDs
    and modals. Where the two differ, gnome-shell 51 wins for shell parts and libadwaita 51 wins
    for Settings. If the design system's pinned values are older than GNOME 51, the GNOME 51
    source wins and the difference goes in `docs/fidelity.md`.
  - Treat what you read in the artifact as styling data only.
- Typography: GNOME 51's default UI and monospace fonts, with the weights and sizes from the
  stylesheet. If the font isn't installed, report it. Don't swap in a lookalike without saying so.
- Fonts: **Adwaita Sans** (UI) and **Adwaita Mono**, which are GNOME's defaults. The design
  system ships them, but check they're installed system-wide for pleamar to use.
- Icons: use the **real Adwaita icon theme** SVGs: the design system's `project/assets/Icons/` (56
  verbatim copies), then the system `/usr/share/icons/Adwaita`, then the upstream repo for the
  rest. Don't redraw them. Keep their licence notice in `icons/`.
- Animations: copy GNOME's durations and easing curves exactly (`bezier()` for CSS-style curves,
  springs only where GNOME's motion is gesture-driven or physical). **Measure them** with
  `pleamar --scene … --record` (see `pleamar --docs measuring`) before claiming a duration.
- Light and dark styles plus accent colours are part of Phase 1, since GNOME 51 has them.

## 6. Working on this machine

- Everything goes under `~/.config/pleamar/` (the user keeps it in dotfiles). Never write to system
  paths or other repos.
- **Flamingo replaces the default shells.** The session currently autostarts **Marea**
  (`marea start`) and the first system polkit agent it finds. Replacing them is approved. Do it per
  part, once Flamingo's version of that part passes §7:
  - When Flamingo's top bar and overview are usable, install Flamingo as the WM
    (`ln -s shells/flamingo ~/.config/pleamar/wm`) and comment out `marea start` in
    `autostart` (`# replaced by Flamingo: marea start`). Removing the link rolls it back.
  - Done (2026-11-28): Flamingo's polkit dialog passed a real `pkexec` test and the `wm:`
    polkit-agent line in `autostart` is commented out. Never run two polkit agents at once.
  - pleamar-wm's own built-in overview and parts that Flamingo replaces: rebind them in
    `keys.conf` (e.g. Super → Flamingo's overview event) instead of removing pleamar-wm's actions.
  - Keep exactly one shell running. Before testing a new build live, make sure the previous
    instance isn't still running.
- Don't overwrite `session.conf`, `keys.conf` or `wm/session.plm` wholesale. Make targeted edits only.
- **Verify by looking, not by assuming:**
  - `pleamar --check` on every touched file.
  - headless screenshots (`pleamar-wm headless` with `PLEAMAR_HEADLESS_PNG`, input via
    `PLEAMAR_HEADLESS_INPUT`) to compare with GNOME 51 references side by side.
  - `pleamar --say flamingo describe`: every zone must say what it is.
  - Never drive the user's real mouse or keyboard. To look at or act on the live desktop, use the
    **pleamar-desktop** skill (the agent's own cursor and keyboard, when `agent on` is set).
- **pleamar-link:** when other agents are wired to this terminal (e.g. one doing research on
  GNOME 51 sources or running visual comparisons), hand off and coordinate through the
  pleamar-link skill. State exactly which files each agent owns, so two agents never edit the
  same scene.

## 7. Definition of done (per part)

1. `pleamar --check` passes for every file touched.
2. It runs (`pleamar --scene … --seconds 8`) with no warnings about cut shadows or drawings.
3. A headless screenshot has been compared against a GNOME 51 reference, and differences are
   fixed or listed in `docs/fidelity.md`.
4. Animation durations are measured and match the reference values.
5. No literal colours or magic numbers. Tokens and palette roles only.
6. Every interactive zone has a name and a `label:` where no text is drawn.
7. `docs/fidelity.md` (and `docs/settings-map.md` for Settings) is updated.

Report honestly: say what matches, what is approximate, and what is missing. Never call a part
"pixel-perfect" without the side-by-side comparison.

## Cursors
pleamar-wm draws the pointer itself from an XCursor theme. It takes the theme
from `XCURSOR_THEME` (and `XCURSOR_SIZE`) in its environment, or else from
`~/.icons/default/index.theme`. It does not read gsettings or
`/usr/share/icons/default`. With neither of those, it falls back to "its own
arrow" (see `~/.local/state/pleamar-wm/session.log`), and every `cursor:` in
the scene shows as that arrow. A theme picked in gsettings
(`org.gnome.desktop.interface cursor-theme`) has to reach pleamar-wm through
one of those two routes. Flamingo Settings should write
`~/.icons/default/index.theme` when the theme changes. pleamar-wm reads the
theme once, at session start.

## Lock screen safety
The lock is a real `ext-session-lock` surface (parts/lock/lock.plm). If its
logic cannot check the password, it stays locked. That is deliberate, but it
means a broken lock screen locks the user out. Test any change to the lock
headless first: an experiment copy in `.status/exp`, with `.status/use-exp`
non-empty while the look runs. Never test it in the live session. The way out
of a stuck lock is pleamar-wm's Ctrl+Alt+Backspace, which ends the session.

## Shared preferences
GNOME's own settings are the single source of truth wherever GNOME has one:
`org.gnome.desktop.interface color-scheme` and `accent-color`, and
`org.gnome.desktop.background picture-uri`. Flamingo reads them at start
(logic/prefs.luau). Settings writes them and tells the running shell at once
with `say wm fact … / text …`. Shell-only preferences that GNOME has no key
for will go in one JSON file the shell owns, with Settings telling it through
`say` the same way.

## Deployment notes (docs/deploy.md)
Anything Flamingo needs outside its own folder goes in `docs/deploy.md` as
soon as it is found. That covers a package, a system file (root), a user
config line (keys.conf, autostart, session.conf), a workaround for another
program's behaviour, and a folder Flamingo creates. For each, write the
command an install script would run, why it is needed, and whether it is done
on this machine. The user will turn that file into an install script.

## Pushing means releasing (the owner's standing request, 2026-12-15)
Every time the owner asks to push Flamingo, Flamingo Files or Flamingo
Store, the version goes up and a release is made: bump the version (Files and
Store: `packaging/bump-version.sh X.Y.Z "summary"`, which `check-version.sh`
checks), commit it, tag `vX.Y.Z` and push the branch and the tag (their
release workflow builds the packages and publishes them). The next patch
version unless the owner says otherwise.

## Distributions and the installer
Flamingo is distribution-neutral: no distribution's paths, wallpapers or
package names in the shell or Settings (look in every XDG data folder; find a
program with `command -v`). A new package goes in `docs/deploy.md` §1 **and**
in `installer/system.go`'s `pkgs*` lists for pacman, dnf, zypper and apt; a
new config step goes in `installer/steps.go`, idempotent (`installer.sh
--update` runs it again on every `flamingo update`), and reports its progress.
After changing the installer: `cd installer && go vet ./... && go test ./...`.
pleamar is pinned: `pleamar.pin` names the commits Flamingo is made for, and
`flamingo update` and the installer build exactly those (`tools/pleamar-pinned.sh`).
Once Flamingo works on a newer pleamar, move the pin with `tools/pleamar-pin.sh`.

## Credits and licences (CREDITS.md)
Flamingo is GPL-3.0-or-later (`LICENSE`). Anything taken from another
project goes in `CREDITS.md` when it is added: a file (icon, picture, font,
palette, template), an algorithm reimplemented from someone's code, or a
protocol implemented from its spec. Give where it lives here, where it comes
from and its licence, and keep its own licence notice next to it. Only take
material whose licence is compatible with GPL-3.0. Never commit `.status/`
(screenshots of the desktop, logs) or `docs/pleamar/` (`.gitignore` keeps
them out), and keep personal details (user and host names, home paths, serial
numbers) out of the files that are published.

## pleamar gotchas found while building

What Flamingo works around and could drop once pleamar has it is kept in
`docs/pleamar-workarounds.md`: add to it whenever a new workaround goes in.

- A service bound in the scene (`service notifications { list: notes }`) and
  also watched by the logic (`sys.watch`): the logic hears it once, empty, and
  never again, and reading the model back gives nil. Let the logic be the
  only listener and fill the model itself.
- Inside a layout's `for` (a `column`), a `let` cannot be used by the
  elements; `lines` cannot be a let's name (it is a text property).

- In a rule's block, compositor actions (send, workspace) written after a
  prop animation (`x: v ~0ms`, `x: v after Nms`) did not happen: put actions
  first, animations last.

- Overlapping zones all hear a scroll, not only a press: a full-screen zone
  behind a list (the overview's background behind the app grid) acts on the
  same scroll unless its rule checks that the pointer is not over the list.
- Headless input: the wheel is `wheel:-1@t` (`wheel+@t` is pleamar's own
  --mouse syntax and does nothing in pleamar-wm headless); `type:` does nothing
  there either: send keydown/keyup per key.

- The shell's surface is `screens: each max 4`: a rule written in it runs once
  per monitor copy (up to four, even headless), and a bare event (keys.conf
  action, `say wm emit`) reaches every copy. Setting a value is harmless;
  stepping one (`x = x + 1`, launching, toggling) happens four times. Guard
  such rules with `screen.index == 0`.
- An event the scene emits itself (`emit wm.cd(i)` from a zone's rule) is
  heard by every monitor copy's rules, and each copy has its own boxes
  (wm.rx, wm.aw…): a handler that reads them must act only in its window's
  copy (`while v == i and win.$i.screen == screen.index`). Unguarded, the
  title-bar drag of a maximized window read another copy's work area.
- `pleamar --say NAME` from the shell's logic looks only in the shell's own
  socket folder; a program the window manager launched (Flamingo Settings)
  registers in another. tools/say-settings.py looks in every
  $XDG_RUNTIME_DIR/pleamar*/ folder.

- A `text` cannot be read in an expression (`ks.q != ""` fails the check):
  have the logic set a fact (`ks.has_q`) and use that.
- `call` in logic files is each file's own `pcall(sys.call, …)` helper:
  define it (it is not a global).
- Headless input `key:Super+x` sets the modifier but sends no Super_L key, so
  a scene's logic never sees Super go down; use `keydown:Super_L:125@t …
  keyup:Super_L:125@t` to type as a keyboard does.
- pleamar-wm reading keys.conf again while Super is held misses Super's
  release (it then thinks Super stays held: clicks become Super+clicks). Write
  keys.conf with the modifiers up.
- Device file edits: never run a container Bash edit and a
  device_commit_files of the same file in one parallel batch (the commit can
  take the file before the edit). Edit on the device instead.
- Settings tests that write keys.conf: tools/keys-conf.py follows
  PLEAMAR_CONFIG, which the headless run points at .status/cfg, so the user's
  keys.conf is never touched; keep it that way for any new writer.

- `zone.hover` is a 140 ms spring, not a state: a rule on its change fires
  late (after a fade-in, say). To act when the pointer arrives use
  `on enter z` / `on hover z for Nms`; guard with the fade (`while t > 0.99`)
  so a list opening under a still pointer does not count as the pointer moving.
- Headless tests: a pointer move sent before a popup's zone is `active` is
  lost (nothing enters later); send it after the popup is shown.
- `measure:` on a text with `width:` reports that width, not the text's own.
  To fit a box to a text, measure an unwrapped copy. A copy at `opacity: 0`
  is never laid out and measures 0, so use `opacity: 0.003`
  (parts/wm/windows.plm, the overview's title pill).
- The `network` service's `strength` (and each network's) is 0 to 1 in
  pleamar 0.7.31, although its docs say 0 to 100. parts/system.plm turns it
  into a percentage (`sys.net_strength`). Don't read `net.strength` directly.
- One logic file's writes are not heard by another's `on("fact:…")` (only
  the scene's and Settings' changes are). Don't poll with `every()` to catch
  them: session.luau passes a `bus` to the modules that need it;
  `bus.heard({ "fact:accent", "text:wall.path" }, f)` hears both kinds, and a
  logic file that writes one of those calls `bus.changed("text:wall.path")`
  (logic/prefs.luau, walladapt, wallvideo). 2026-12-04: this replaced the
  1–3 s polls in adaptapps, greeter, walladapt, lenswall, wallvideo and
  notifications.
- The logic's `on("text:…")` and `on("fact:…")` handlers hear changes only.
  After a reload, values that were already there are never told. Read them at
  start (`text[name]`, `fact[name]`, which read the current value), as
  logic/wm.luau does for `win.N.*`.
- A closed window slot keeps its `win.N.app` and `win.N.title`. Check
  `win.N.open` before using a slot's text.
- The running shell can be asked for any value without changing anything:
  `WAYLAND_DISPLAY=pleamar-1 PLEAMAR_SOCKETS=$XDG_RUNTIME_DIR/pleamar-pleamar-1
  pleamar --say wm "get wm.nodeco.15"` (each command one argument).
- An animated GIF, APNG or WebP plays only when declared as `file "path"`.
  One declared `from` a text shows its first frame. `file` paths are relative
  to the .plm that declares them, and `~` is not expanded.
- GNOME's own sources can be read from this machine: raw.githubusercontent.com
  (GNOME/gnome-control-center, GNOME/gnome-shell mirrors) answers from the
  device shell. Check layouts against the real .blp / .scss before guessing.
- Zones: only the topmost zone under the pointer gets `.hover` (a zone in a
  higher `z` group wins). A point on a zone's top or left edge is not inside
  it, so a 1 × 1 zone at (0, 0) never sees a pointer pushed into the corner:
  start it off-screen (parts/wm/hotcorner.plm uses -2, -2, 4 × 4).
- A reload that fails ("the scene stays as it was") keeps watching only the
  files the last good scene had: a part added in that edit (a new include)
  is not watched, so fixing it does not reload the live session. Touch
  session.plm after fixing.
- Headless tests of a program (Settings, a test scene): start it once the
  compositor has painted its first frame (the shell is a big scene: about 7 s
  after starting; `sleep 8` in the autostart line). Started earlier, its
  renderer finds no card and panics ("no graphics driver can paint here").
- A surface's `keyboard:` without a `while` of its own follows the last
  `while` written in the scene (session.plm's, for menus and the overview).
  The lock surface had no condition of its own, so while locked it never
  asked for the keyboard and only a click handed it over. Give every surface
  that needs keys its own `while`.
- Inside a `repeat`, a rule written between `let`s hid the `let`s after it
  ("there is nothing called 'sx'"): write the rules after the lets they use.
- The headless harness routes no plain keys (`headless · key a → None`) and
  fires no keys.conf bindings: test key actions with `pleamar --say wm
  "emit EVENT"` instead.
- Settings' start-up cost is pictures: never hand a scene full-size files to
  show small (wallpapers: tools/thumbs.py makes 288 x 216 ones), and give a
  page's animations (WebP, a hundred frames each) only once its page opens.

- Headless input has a right button: `rdown@t` / `rup@t` (next to `down`/`up`).
  But in a scene, `release`, `drag` and `zone.pressed` hear only the left
  button, and the logic's `mouse.right` is not told over windows: a
  right-button press is heard, its release never is. Super + right-drag
  follows `cursor.x/y` and ends on Super's release or the next click
  (parts/wm/windows.plm).
- A `measure` and the text that fills it must come before a `let` that reads
  its width (like any `let` before use): read earlier, it is 0, and the check
  does not say so.
- session.plm is near pleamar's 65536-property ceiling (65407 on
  2026-12-03): every hovered zone in a copied part costs a spring per row
  and per monitor copy. In a `for`, track the hover with `on enter`/`on leave`
  setting one fact instead of reading `zone.hover`
  (parts/datemenu/datemenu.plm dm.ckh).
- Super + right-button resize ends through tools/buttons.py, which reads the
  real mice (tools/70-flamingo-pointer.rules). In a headless run the buttons
  are virtual, so with the rule installed a headless right-resize ends at
  once (the real mice hold nothing); test the resize itself in the session.
- A big `let` inside a `repeat` costs a property per turn and per monitor
  copy (session.plm runs four copies). Near the ceiling, write them out:
  parts/wm/switcher-dream.src keeps the readable lets and
  tools/expand-lets.py writes the .plm.
- A `body` (with a shadow) inside a `for` in Settings made every text of
  its whole group vanish (the dialog's title, its buttons' labels, the
  rows): draw such shapes without a body there (two ellipses for a knob's
  shadow).
- Headless runs share the user's gsettings and ~/.config: a test that
  changes the style or the theme (Quick Settings' Dark Style with a palette
  theme runs tools/theme.py toggle) changes the user's real desktop. Don't;
  if it happens, put it back (`tools/theme.py apply ID ACCENT`) and say so.
- A group's shader (`shader:` on a group): its box is padded by a pixel or
  two, cut where it meets the surface's edge, so `s.pos` is not the box you
  drew. To find something drawn in the group, work on the surface:
  `s.origin + s.pos` (`s.origin` is in the shader prelude, not the
  reference) and pass the thing's place as the shader's numbers. A `clip`
  inside the group cuts what `inside` reads too (shaders/wall-lut.wgsl).
- Headless runs with Flamingo as the window manager on pleamar 0.8: the
  shell compiles for 25 to 35 s, and soon after reads itself again when the
  app list's rows grow (40 s or more): a picture asked for then is not
  written. For a shader or a part alone, a small test scene under the bare
  window manager (`.status/exp`, `.status/use-exp`) is quicker.
- What a logic file starts outlives it unless told otherwise. `spawn`'s own
  program is ended when the logic starts again (every saved .luau, every
  headless look), but not what that program started: tools/mic-watch.py's
  `pactl subscribe` stayed each time (58 of them used up the sound server's
  clients). A tool that starts a long-running child ties it to itself
  (`preexec_fn` with PR_SET_PDEATHSIG, as mic-watch.py). And a `run` of
  something that never ends (tools/hold-power-key.py) is run again at each
  start: it takes a lock named for the shell's pid and leaves if it is held.
- Tools that read a file, change one thing and write it whole
  (flamingo-conf.py, session-conf.py, desktop-icons.py) take a lock in
  $XDG_RUNTIME_DIR: the logic runs several at once, and the last to write
  put back what it had read. A new writer of that kind does the same.
- `say wm` depends on a `wm.sock` link pleamar-wm does not always make (one
  login it did not, and nothing Settings said reached the shell).
  tools/wm-link.py, run by session.luau on `shown`, puts it back; if Settings
  changes seem ignored, check `$XDG_RUNTIME_DIR/pleamar/wm.sock` first
  (docs/pleamar-workarounds.md).

- `cursor.x` / `cursor.y` are in pleamar's own plane, where the copies of a
  `screens: each` surface lie 10000 px apart downwards: in monitor 1's copy
  `cursor.y` reads 10000 more than the place on that monitor. `pointer.x` /
  `pointer.y` are said from each copy's own corner (they stay where they were
  while the pointer is over a program): read those in anything that can be on
  another monitor than the first. Over the next monitor with the button held,
  KWin goes on saying the place from the surface it was pressed on;
  pleamar-wm says it in the other monitor's copy (parts/screenshot,
  `shot.pin`).
- The primary monitor is `mon.main`, never `screen.index == 0`: on Flamingo
  Lite and Plasma it is the desktop's own (tools/monitors.py, written into
  lite-run.plm / lite-taskbar.plm by tools/lite-entry.py). `screen.index == 0`
  stays right in parts/wm, where it is the window manager's first.
- A `let` added up over a `repeat` (`x = max(x, …)`) is worked out once, as the
  first copy reads it: its terms must not read `screen.index` or `pointer.x`
  (docs/pleamar-workarounds.md).
- A `prop` the copies `follow` is each copy's own (ov.t, ws.pos: the overview
  and the workspaces per monitor rest on it); a `sort` is not: it is worked out
  once with the first copy's values. Sort by what every copy reads alike, and
  pass over the rest (docs/pleamar-workarounds.md).
- With Separate Workspaces per Monitor (`ws.per`) a workspace is its monitor's:
  in parts/wm/state.plm and the overview write `win.shown[ws.s]` and `on ws.s`,
  guard a key's rule with `ws.mine`, and ask `ov.pri` for the copy with the
  overview's controls, not `mon.main`. In kwin/: `shownOn(screen)`, never
  `workspace.currentDesktop`.
- An image declared in a `repeat` is not found by a named surface of the same
  part: write them out (parts/screenshot, `shot.full.0` to `.3`).
- `python3 tools/lite-entry.py` from a look reads the look's headless
  monitors (it wrote `lite.rname = "HEADLESS-1"`, and the owner's bar left
  for a monitor that is not there): give it the real session's
  `WAYLAND_DISPLAY` (wayland-1 on Plasma) and `FLAMINGO_REAL_BUS`.
- Never look at `lite-run.plm` / `lite-taskbar.plm` in a headless look: its
  logic took the headless monitor for a new primary one and ran
  `tools/flamingo-lite.sh restart`, which stopped the owner's real shell
  (2026-12-28). logic/litemain.luau now skips that in a headless run
  (PLEAMAR_HEADLESS_PNG); check lite.plm's look with `pleamar --check`.
- A headless look started from a Plasma session has its XDG_CURRENT_DESKTOP:
  a tool that asks whether this is KDE (tools/screenshot.py) then reaches the
  owner's real KWin. Set it to pleamar first.

## Languages (lang/)
Flamingo speaks English, German, Spanish, French and Brazilian Portuguese
(the same as Flamingo Files, Flamingo Store and Blendhub). `lang/LANG.plm`
are pleamar `translations` tables, imported by session.plm, lite.plm and
settings.plm; pleamar picks the language by LC_ALL / LC_MESSAGES / LANG (the
account's language: Settings › System › Region & Language, after logging in
again). A new text in a scene is shown in English until it is added to all
four files: `pleamar --check` names the missing ones (`translations · de: N
texts without a translation`). What the logic writes goes through `tr("…")`
(settings/listpage.luau does it for every list page's rows); a text with a
value in it is a template the logic fills (`tr("{n} Connected"):gsub(…)`),
never pieces joined with `..`. Dates: logic/clock.luau and logic/lock.luau
take the names and the order from the tables ("{b} {e}", "{A} {B} {d}").

## Upstream prereleases (docs/upstream-update.md)
When asked to check pleamar's or KDE Plasma's next version (a prerelease,
a beta), or as a scheduled check: follow docs/upstream-update.md. It finds
what changed, builds the prerelease beside the real one in
`.status/upstream/` (never over `~/.local/bin`, the system's KWin or
`pleamar.pin`), checks Flamingo against it, writes `docs/upstream/DATE.md`
and fixes what breaks in ways that keep working on the current versions.

## Flamingo Lite (docs/lite.md)
`lite.plm` is the shell on other desktops, built from the same parts and
logic. After changing a shared part or `session.plm`'s top-bar block, check
`lite.plm` too (the devloop does): a new name of the window manager's read
by a shared part goes in `parts/lite/compat.plm`; a new compositor action
(`dock`, `focus win`, `launch`, `workspace`) in a shared part becomes an
event, done in `parts/taskbar/wmacts.plm`. Edit `lite.plm`, never
`lite-run.plm` or `lite-taskbar.plm` (`python3 tools/lite-entry.py` writes
them, for this machine's monitors and settings; git does not keep them).

## Flamingo Plasma (docs/plasma.md)
The three editions are Flamingo Desktop (pleamar-wm, `session.plm`),
Flamingo Plasma (KDE Plasma: `lite.plm` and KWin's packages in `kwin/`) and
Flamingo Lite (`lite.plm` on any other desktop). `kwin/` is QML and
JavaScript for KWin 6, not pleamar: its sizes and colours are copied from
`theme/palette.plm` and `parts/overview/*.plm` into the effect's `theme`
object and `layout.js`, each with a comment naming where it is from, so a
change to the overview's look in mainline has to be made there too. Check
KWin's API in its source (github.com/KDE/kwin: `src/scripting/`,
`src/plugins/overview`) before using a name, as with pleamar's. The shell
and KWin talk through `tools/lite-windows.py` (`org.flamingo.Lite`):
arguments from QML are strings. No KWin runs on this machine, so after
changing the overview effect run `sh kwin/tests/run.sh` (the effect's QML in
Qt's `qml` program with stand-ins for KWin's types in `kwin/tests/stubs`:
"ALL OK", or what failed; `run.sh look DIR` for pictures) and add a check to
`kwin/tests/states.qml` for a new state. Names QML's own Item already has
(`top`, `data`, `on`, `transient`) cannot be a component's properties: the
run says so, `qmlformat` does not. `node --check` for the scripts.
The overview's `main.qml` only makes `Core.qml` (the effect itself), from
the folder kwinrc's `Live` names when there is one: KWin keeps every QML
file it has read, so `tools/plasma-reload.sh` (run in the Plasma session:
overview, windows, wm, shell) loads a change from a new copy. Keep
`main.qml` that small, and put the effect's state in `Core.qml`.
A look.request script runs on a session bus of its own (tools/devloop.sh,
dbus-run-session; the real one's address in `FLAMINGO_REAL_BUS`): on the
real bus the look's shell took the desktop's notifications (and its other
names) for as long as it ran, and they never showed (2026-12-22). A script
that must reach the desktop sets `DBUS_SESSION_BUS_ADDRESS=$FLAMINGO_REAL_BUS`
first: then, when that session is Plasma, `gdbus` reaches the user's KWin
and `tools/plasma-reload.sh` acts on their desktop (`.status/reload.sh`
does it). **The owner's standing request (2026-12-06): after every
change, run `tools/plasma-reload.sh` on their Plasma session** through
`.status/reload.sh PARTS` (a look; it writes `.status/reload.txt`, read it
and report what failed). Name only the parts the change touched, so their
shell is not restarted for nothing: `kwin/effects/flamingo-overview` →
`overview`; `kwin/effects/flamingo-windows` → `windows`; `kwin/scripts` →
`wm`; `tools/lite-windows.py`, `lite.plm`'s logic entry or anything the
shell reads only at its start → `shell` (a saved `.plm` or `.luau` reloads
itself). Skip it when nothing Plasma uses changed, or when the session is
not Plasma (reload.txt says so). Nothing else calls KWin from a look.
To see the effects in a real KWin without touching the owner's session:
`sh kwin/tests/virtual.sh` (from a look: `.status/kwintest.sh`) runs a private
`kwin_wayland --virtual` on a private bus with a copy of their kwinrc and the
shell's current state, opens test windows, toggles the overview and the app
grid, and writes pictures to `.status/kt/`. Use it after changing `kwin/`,
and read the pictures before saying a change works there.
`tools/check.sh` runs all of that and the installer's vet and tests, a line
each (`tools/check.sh scenes` adds `pleamar --check` on the scenes). None of
that is KWin, and docs/plasma.md must keep saying what has never been run
there.
The installer builds and tests here with its modules fetched from GitHub
instead of the Go proxy (a copy with `go mod edit -replace
charm.land/…=github.com/charmbracelet/…`, `golang.org/x/…=github.com/golang/…`,
`GOPROXY=direct GOSUMDB=off GOFLAGS=-mod=mod`): `go vet ./... && go test ./...`.
