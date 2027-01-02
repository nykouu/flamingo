# Deploying Flamingo: what a machine needs

Everything outside this folder that Flamingo needs to work: system settings,
packages and user configuration, with the reason for each. An install script
should do these steps in order. Each step says whether it needs root and
whether it was done on the development machine (CachyOS, 2026-11-28).

When a new workaround or setting is found, add it here (CLAUDE.md says so).

## 0. Supported distributions

`installer.sh` does everything in this file (see README.md). It supports
**systemd** distributions with one of these package managers:

| Family | Distributions | Notes |
| --- | --- | --- |
| pacman | Arch, CachyOS, EndeavourOS, Manjaro, Garuda | tested (CachyOS) |
| dnf | Fedora 42+ (Nobara, Ultramarine) | |
| zypper | openSUSE Tumbleweed | |
| apt | Debian 13+, Ubuntu 24.04+, Linux Mint 22+, Pop!_OS 24.04, KDE neon, Zorin 18 | Rust from rustup (the distribution's is too old for pleamar) |

Only CachyOS has been tested end to end. Not supported: distributions without
systemd (Void, Alpine, Artix, Gentoo with OpenRC: Flamingo uses logind,
timedatectl, localectl, hostnamectl), NixOS (pleamar's installer does not
cover it), and immutable systems (Silverblue, Kinoite, MicroOS) unless the
packages are layered.

## 1. Packages

`installer.sh` installs these (names per family in `installer/system.go`'s `pkgs*` functions);
those a distribution lacks are skipped with a warning. pleamar and
pleamar-wm are built into `~/.local`, with Rust ≥ 1.88 (rustup's when the
distribution's is older), **at the commits `pleamar.pin` names** (since
2026-12-15): the pleamar this Flamingo is made for and tried on, never
pleamar's newest. `tools/pleamar-pinned.sh` fetches them into Flamingo's own
copy of the source (`~/.local/share/flamingo/pleamar`) and builds it with
pleamar's own installer (`PLEAMAR_SRC`: built as it is, never pulled); the
installer and `flamingo update` (after pulling Flamingo, so with the new
release's pin) both run it. It builds nothing when the installed pleamar is
the pinned one or newer (a newer one is the user's: never put back), and
builds when it is older, missing, or the same version with other pleamar-wm
or Marea commits pinned. pleamar's installer then remembers that copy, so
`pleamar-update` by hand rebuilds the pinned pleamar too; to follow
pleamar's newest instead: `PLEAMAR_SRC=~/.local/share/pleamar/src
PLEAMAR_PULL=1 pleamar-update`. To move the pin once Flamingo has been
tried on a newer pleamar: `tools/pleamar-pin.sh` (it writes the commits of
the pleamar in use). Flamingo still needs **pleamar 0.8.3 or newer**
(`language 0.15`; the video service and the logic's `on("shown")`): an older
one refuses session.plm and the login stays black, and the installer stops
with that message (`installer/steps.go` `minPleamar`). Pinned: 0.8.11
(pleamar-wm 0.6.42 and a commit, Marea of 2026-11-22), what this machine
runs.

| Needed for | Arch | Fedora | openSUSE | Debian / Ubuntu |
| --- | --- | --- | --- | --- |
| the tools (Python, GObject, Pillow) | `python python-gobject python-pillow gdk-pixbuf2` | `python3 python3-gobject python3-pillow gdk-pixbuf2` | `python3 python3-gobject python3-Pillow typelib-1_0-GdkPixbuf-2_0` | `python3 python3-gi gir1.2-glib-2.0 gir1.2-gdkpixbuf-2.0 python3-pil` |
| GNOME's settings | `glib2 gsettings-desktop-schemas` | `glib2 gsettings-desktop-schemas` | `glib2-tools gsettings-desktop-schemas` | `libglib2.0-bin gsettings-desktop-schemas` |
| X11 window hints | `xorg-xprop` | `xprop` | `xprop` | `x11-utils` |
| Wi-Fi, Network | `networkmanager` | `NetworkManager` | `NetworkManager` | `network-manager` |
| Sound | `libpulse` | `pulseaudio-utils` | `pulseaudio-utils` | `pulseaudio-utils` |
| Airplane Mode | `util-linux` | `util-linux` | `util-linux` | `util-linux rfkill` |
| the password dialog | `polkit` | `polkit` | `polkit` | `polkitd pkexec` |
| file chooser, settings portal | `xdg-desktop-portal xdg-desktop-portal-gtk` | same | same | same |
| Users | `accountsservice openssl` | same | same | same |
| Power | `upower` | same | same | same |
| Region, Date & Time, Keyboard | `iso-codes tzdata xkeyboard-config` | `iso-codes tzdata xkeyboard-config` | `iso-codes timezone xkeyboard-config` | `iso-codes tzdata xkb-data locales` |
| Displays (monitor names), About | `hwdata pciutils` | same | same | same |
| Mouse & Touchpad illustrations | `librsvg ffmpeg` | `librsvg2-tools ffmpeg-free` | `rsvg-convert ffmpeg-7` | `librsvg2-bin ffmpeg` |
| sounds, icons, fonts, links | `sound-theme-freedesktop adwaita-icon-theme fontconfig xdg-utils git curl` | same | same | same |
| optional: Power Mode, Bluetooth, Device Security | `power-profiles-daemon bluez bluez-utils fwupd` | `power-profiles-daemon` (or tuned-ppd) `bluez fwupd` | `power-profiles-daemon bluez fwupd` | `power-profiles-daemon bluez fwupd` |
| video wallpapers (Appearance › Background): pleamar's `video` service runs `ffmpeg` and `ffprobe` | `ffmpeg` (above) | `ffmpeg-free` | `ffmpeg` | `ffmpeg` |
| the date menu's events (logic/today.luau, tools/today.py; 2026-12-07) | `evolution-data-server` | `evolution-data-server libical-glib` | `evolution-data-server typelib-1_0-ECal-2_0 typelib-1_0-EDataServer-1_2 typelib-1_0-ICalGLib-3_0` | `evolution-data-server gir1.2-ecal-2.0 gir1.2-edataserver-1.2 gir1.2-ical-3.0` |
| Settings › Online Accounts, and the calendars it gives Evolution Data Server (settings/accounts.plm, tools/goa-panel.py; 2026-12-08) | `gnome-online-accounts` | `gnome-online-accounts` | `gnome-online-accounts typelib-1_0-Goa-1_0` | `gnome-online-accounts gir1.2-goa-1.0` |
| Settings › Network › Add VPN (tools/vpn-import.py: libnm for Python, so a WireGuard connection is added turned off; without it nmcli adds it and it is turned off after; and a WireGuard VPN's options › Advanced, tools/wg-conf.py, which needs it; 2027-01-01) | `libnm` (with NetworkManager) | `NetworkManager-libnm` (with NetworkManager) | `typelib-1_0-NM-1_0` | `gir1.2-nm-1.0` |
| optional: video wallpapers decoded on the graphics card (VA-API), by the card's vendor | Intel `intel-media-driver`, AMD in `mesa`, NVIDIA `libva-nvidia-driver` | `intel-media-driver`, `mesa-va-drivers`, `libva-nvidia-driver` | `intel-media-driver`, `Mesa-libva`, `nvidia-vaapi-driver` | `intel-media-va-driver`, `mesa-va-drivers`, `nvidia-vaapi-driver` |
| Qt's style, every edition (2026-12-08; replaces the Darkly question): Kvantum with Flamingo's theme | `kvantum` | `kvantum` | `kvantum-qt6` | `qt6-style-kvantum` |
| optional: Qt colours | `plasma-integration` | `plasma-integration` | `plasma6-integration-plugin` | `plasma-integration` |
| optional: the login screen (installer question "sddm") | `sddm qt6-declarative qt6-svg` | `sddm qt6-qtdeclarative qt6-qtsvg` | `sddm-qt6` | `sddm` + `qml6-module-qtquick qt6-svg-plugins` (or Qt 5's `qml-module-qtquick2 libqt5svg5`) |
| optional: GNOME's wallpapers (converted) | `libjxl librsvg` | `libjxl-utils librsvg2-tools` | `libjxl-tools rsvg-convert` | `libjxl-tools librsvg2-bin` |
| Adaptive theme (always installed; a failure is a warning) | `matugen` | not packaged: matugen's release binary (x86_64) in `~/.local/bin`, else `cargo install matugen` | same | same |
| Flamingo Plasma (2026-12-12: a dependency of it, on install and update): KDE Plasma's desktop and session, KWin, KScreen, System Settings, the Aurorae engine (its title bars) and KRDP (Settings › Remote Desktop opens its page there) | `plasma-desktop plasma-workspace kwin kscreen systemsettings aurorae krdp` | `plasma-desktop plasma-workspace kwin kscreen plasma-systemsettings aurorae krdp` | `plasma6-desktop plasma6-workspace kwin6 kscreen6 systemsettings6 aurorae6 krdp` | `plasma-desktop plasma-workspace kwin-wayland kscreen systemsettings kwin-style-aurorae krdp` |
| pleamar's build: pleamar-wm's half only with Flamingo Desktop (2026-12-12: Plasma and Lite alone build pleamar with its install.sh `--alone`, which pleamar-update remembers; `--all` adds pleamar-wm when Desktop is chosen later) | `installer/system.go` pkgsPleamarBuild / pkgsPleamarAlone | same | same | same |
| the system monitor on Ctrl+Shift+Esc: Resources (`net.nokyan.Resources`) from Flathub, for the user (`flatpak remote-add --user --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo; flatpak install --user -y flathub net.nokyan.Resources`, `installer/steps.go` stepResources; skipped when `resources` or the Flatpak is already there) | `flatpak` | `flatpak` | `flatpak` | `flatpak` |
| Adapt to Theme Colors (always installed; a failure is a warning) | `lutgen` built with cargo (`cargo install --locked lutgen-cli`; cargo from the distribution, else rustup) | same | same | same |
| the keyring (2026-12-15, every edition, on install and update: `installer/keyring.go` stepKeyring): oo7, the Secret Service that replaces gnome-keyring. A distribution without it keeps its keyring (a warning) | `oo7` | `oo7-daemon` | `oo7` (Tumbleweed) | `oo7-daemon` (where packaged) |

When something new needs a package, add it here **and** to `installer/system.go`'s
lists for all four families (CLAUDE.md).

## 2. System settings (root)

### 2.1 pleamar-wm's shell wrapper in `/etc/shells` (pkexec)

```sh
grep -qxF "$HOME/.local/share/pleamar-wm/shell/fish" /etc/shells \
  || echo "$HOME/.local/share/pleamar-wm/shell/fish" | sudo tee -a /etc/shells
```

- **Why:** pleamar-wm gives every program it launches
  `SHELL=~/.local/share/pleamar-wm/shell/<your shell>`, its own wrapper (it
  lets agents read terminals). pkexec refuses to run when `SHELL` is not in
  `/etc/shells` ("The value for the SHELL variable was not found in the
  /etc/shells file"). It quits before asking the polkit agent, so no password
  dialog ever appears. Found with the CachyOS package installer
  (`cachyos-pi`); every pkexec program is affected.
- **Per user, per shell:** the wrapper's name is the user's login shell
  (`getent passwd $USER`, the last field, its base name). A script should
  build the path from that, not hard-code `fish`.
- **Alternative:** `PLEAMAR_NO_TERM=1` in pleamar-wm's environment appears to
  turn the wrapper off (not confirmed), and then agents can't read terminals.
- **Upstream:** pleamar-wm should give the wrapper only to terminals. Remove
  this step once it does.
- **Status here:** given to the user to run (2026-11-28).

## 3. User configuration (no root)

`installer.sh` does 3.1, 3.3 and 3.4 (Flamingo's key bindings are
`tools/keys-flamingo.conf`, appended once); 3.2 is done by the shell itself.

### 3.1 Flamingo as the window manager's scene

```sh
ln -sfn shells/flamingo ~/.config/pleamar/wm
```

- **Why:** pleamar-wm loads `~/.config/pleamar/wm/session.plm`.
- **Status here:** done.

### 3.2 Cursor theme for pleamar-wm

```sh
theme=$(gsettings get org.gnome.desktop.interface cursor-theme | tr -d "'")
mkdir -p ~/.icons/default
printf '[Icon Theme]\nInherits=%s\n' "$theme" > ~/.icons/default/index.theme
```

- **Why:** pleamar-wm draws the pointer itself. It reads only `XCURSOR_THEME`
  or `~/.icons/default/index.theme`, not gsettings. Without either, it draws its
  own arrow for every cursor shape. It reads the theme at session start.
- **Status here:** done by Flamingo itself (2026-11-28): `tools/cursor-theme.py`,
  run by the shell at start and every minute (logic/prefs.luau), writes this
  file from gsettings' cursor-theme whenever they differ (a file Flamingo did
  not write is kept as `index.theme.before-flamingo`). pleamar-wm reads it when
  it starts, so a new theme shows from the next login. The size is
  XCURSOR_SIZE's, or 24 (gsettings' cursor-size is not read by pleamar-wm).
- An install script does not need the snippet above: the first session writes
  it (the pointer is pleamar-wm's own arrow until the second).

### 3.3 Autostart: no second polkit agent, no Marea, no swaybg

In `~/.config/pleamar/autostart`, comment out:

- the polkit agent line (`wm: for a in …hyprpolkitagent…`). **Why:**
  Flamingo is the session's polkit agent, and only one agent can be
  registered. With two, one of them silently never asks.
- `marea start`. **Why:** Flamingo replaces it.
- the `swaybg` wallpaper line. **Why:** Flamingo draws the wallpaper, so
  the overview can shrink it.

- **Keep a backup:** `autostart.before-flamingo` (an uninstall puts it back).
- **Status here:** done.

### 3.4 Key bindings (`~/.config/pleamar/keys.conf`)

Append the Flamingo block. Keep `defaults` and the user's own lines.

```
bind Super+a          app_grid
bind Super+Left       tile_left
bind Super+Right      tile_right
bind Super+Up         maximize
bind Super+Down       unmaximize
bind Super+h          minimize
bind Super+Page_Up    workspace_previous
bind Super+Page_Down  workspace_next
bind Super+Home       workspace 1
bind Super+Shift+Home move_to_workspace 1
bind Super+Shift+Page_Up    move_to_workspace_previous
bind Super+Shift+Page_Down  move_to_workspace_next
bind Alt+F4           close
bind Super+Return     terminal
bind Super+t          terminal
unbind Super+space
unbind Super+Shift+a
bind Super+l          lock
unbind Super+c
unbind Super+Shift+c

gesture swipe3_up      ov_up
gesture swipe3_down    ov_down
gesture swipe3_left    swipe_left
gesture swipe3_right   swipe_right
gesture swipe4_left    swipe_left
gesture swipe4_right   swipe_right

bind XF86AudioRaiseVolume   repeat locked vol_up
bind XF86AudioLowerVolume   repeat locked vol_down
bind XF86AudioMute          locked vol_mute
bind XF86AudioMicMute       locked mic_mute
bind XF86MonBrightnessUp    repeat locked bri_up
bind XF86MonBrightnessDown  repeat locked bri_down
bind XF86AudioPlay          locked play_pause
bind XF86AudioPause         locked play_pause
bind XF86AudioNext          locked media_next
bind XF86AudioPrev          locked media_prev

bind Super+Tab          switch_apps
bind Super+Shift+Tab    switch_apps_back
bind Alt+Tab            switch_apps
bind Alt+Shift+Tab      switch_apps_back
```

- The switch_apps lines replace pleamar-wm's own Super+Tab (the overview) with
  GNOME's app switcher. pleamar-wm reports only whether Super is held, so with
  Alt the switcher commits after 500 ms without another Tab; with Super it
  commits when Super is let go, as in GNOME.

- **Why:**
  - pleamar-wm's `defaults` send Super+Space, Super+L, the screenshot keys and
    the media keys to Marea (`launch marea …`). Marea isn't running under
    Flamingo, so those keys did nothing.
  - The scene's events are the actions (parts/wm/state.plm,
    parts/osd/osd.plm).
- **Still to do:** Print, Shift+Print, Ctrl+Print still go to Marea, until
  Flamingo has its screenshot UI.
- **Keep a backup:** `keys.conf.before-flamingo`.
- **Status here:** done.

### 3.5 Window rules (`~/.config/pleamar/session.conf`)

- **No per-program rules.** Decorations follow the standard hints:
  xdg-decoration and `_MOTIF_WM_HINTS`, as KWin does. An earlier Steam rule
  was removed.
- **Status here:** done.

### 3.6 Folders Flamingo creates itself

These need no setup, but an uninstall should remove them:

- `~/.local/share/backgrounds/`: pictures added in Settings (GNOME's folder).
- `~/.cache/flamingo/icons/`: window icons read from `_NET_WM_ICON`.

## 4. Preferences (gsettings)

Flamingo shares these with GNOME apps through gsettings. Nothing needs setting
up, but a fresh install could set defaults:

- `org.gnome.desktop.interface color-scheme`, `accent-color`
- `org.gnome.desktop.background picture-uri`, `picture-uri-dark`. When it is
  not a picture pleamar can draw (none, GNOME's .jxl, an XML slideshow),
  `tools/default-wallpaper.py` finds its PNG twin (installer.sh converts GNOME's
  wallpapers into `~/.local/share/wallpapers/gnome`), GNOME's Adwaita, the
  distribution's default (`backgrounds/default.*`, Debian's desktop-base, KDE's
  Next) or any installed picture, in every XDG data folder.

## 5. Uninstall

1. Put `autostart.before-flamingo` and `keys.conf.before-flamingo` back.
2. Point `~/.config/pleamar/wm` back, or remove it.
3. Remove the `/etc/shells` line from step 2.1, but only if nothing else uses
   it (the wrapper exists without Flamingo too).

## 6. Added with Settings › Power (2026-11-28)

- `power-profiles-daemon` (`powerprofilesctl`): Power Mode. Optional; the group hides without it.
- Screen Blank writes the `idle` line of `~/.config/pleamar/session.conf` (tools/set-idle.sh: only that line) and `org.gnome.desktop.session idle-delay`.

## 7. Added with the missing Settings options (2026-11-28)

- Packages: `util-linux` (`rfkill`), `networkmanager` (`nmcli`), `libpulse` (`pactl`, `paplay`), `sound-theme-freedesktop` (the speaker test's sounds), `systemd` (`systemd-inhibit`).
- `keys.conf`: `bind XF86PowerOff locked power_key` (done here).
- The shell holds logind's `handle-power-key` inhibitor while it runs (tools/hold-power-key.py); it lets go when the shell exits. If Flamingo isn't running, logind's own power-key action applies again.
- Flamingo's own settings: `~/.config/flamingo/settings.conf` (Automatic Suspend, power button), created by Settings on first change. An uninstall should remove `~/.config/flamingo/`.
- The user must be allowed to use rfkill (`/dev/rfkill` is `rfkill` group + logind's ACL on CachyOS: it works here).
- The volume keys' sound: a sound theme (`sound-theme-freedesktop`, or the one `org.gnome.desktop.sound theme-name` names, e.g. KDE's `ocean-sound-theme`) and `paplay` (libpulse).

## 8. Added with Mouse & Touchpad, Keyboard, System (2026-11-28)

- `xkeyboard-config` (base.lst: the layouts the chooser lists), `pciutils` (`lspci`: About's Graphics), `systemd` (`timedatectl`, `hostnamectl`).
- Settings writes the `keyboard`, `pointer` and `touchpad` lines of `~/.config/pleamar/session.conf` (tools/session-conf.py touches only those lines). pleamar-wm reads them at session start.
- Settings › Mouse & Touchpad renders GNOME's illustrations: `librsvg` (`rsvg-convert`) and `ffmpeg` with libwebp. Output: `~/.cache/flamingo/mouse/` and `settings/assets/mouse/rendered/` (generated; an install script can leave it out).

## 9. Added with Keyboard Shortcuts and the app switcher (2026-11-28)

- `keys.conf` gains the app switcher's four lines and GNOME's workspace keys
  (`Super+Home workspace 1`, `Super+Shift+Home move_to_workspace 1`): §3.4.
- Settings writes keys.conf only through `tools/keys-conf.py`, changing only
  the lines of the shortcut being edited. Custom shortcuts are
  `bind KEYS launch CMD  # flamingo custom: NAME` lines (a disabled one stays as
  a comment). An install script needs nothing more.
- While Settings waits for a new shortcut, keys.conf is renamed
  `keys.conf.flamingo-hold` (and an empty keys.conf put in its place) so
  pleamar-wm catches no key: pleamar windows cannot ask for
  keyboard-shortcuts-inhibit, which is how GNOME does it. The shell
  (`logic/keyhold.luau`) puts it back at start and whenever Settings stops
  saying it is waiting. An uninstall should also put back a leftover
  `keys.conf.flamingo-hold`.
- `~/.config/flamingo/settings.conf` may hold `overlay_key=0|1` (Activities
  Overview Shortcut: the Super key opens the overview).

## 10. Window frames decided before a window shows (2026-11-28)

- A window that lets the window manager draw its frame (X11 programs) waits,
  unseen, until Flamingo has read whether it wants one (`_MOTIF_WM_HINTS`), at
  most 400 ms: Steam and other programs that draw their own no longer flash
  Flamingo's title bar while they open (KWin reads the hint before mapping).
- What each program wanted last time is kept in `~/.cache/flamingo/nodeco`
  (`program 1|0|mixed`), so a known program is decided the moment it opens.
  Deleting the file is harmless: it is learned again.

## 11. GTK programs look as in GNOME (2026-11-28)

- `tools/gtk-look.py`, run by the shell at start: gsettings
  `org.gnome.desktop.interface gtk-theme 'Adwaita'` and
  `org.gnome.desktop.wm.preferences button-layout 'appmenu:close'` (read by GTK
  programs through the GTK settings portal), and the same in
  `~/.config/gtk-3.0/settings.ini` / `gtk-4.0/settings.ini` (X11 programs),
  without KDE's `window-decorations-gtk-module` in `gtk-modules`. Adwaita is
  built into GTK 3 and 4: nothing to install.
- These are shared with Plasma (kde-gtk-config sets Breeze there): Flamingo
  overrides them, with the user's agreement, and sets them again at each start.
  What it replaced is noted in `~/.config/flamingo/replaced-gtk.conf`.
- KDE's `colors.css` (imported by gtk.css) only defines `*_breeze` colours:
  harmless with Adwaita.

## 12. Brightness keys and the screen-share chooser (2026-11-30)
- **Root, once:** the laptop's brightness keys do not come from a keyboard
  (on this ROG laptop: "Video Bus" and "Asus WMI hotkeys"), and pleamar-wm
  only opens keyboards and pointers, so keys.conf never hears them.
  `tools/hotkeys.py` (started by `logic/osd.luau`, one per session) reads
  those devices itself and emits `bri_up` / `bri_down`. They belong to
  root:input, so the seat's user needs the udev rule
  `tools/70-flamingo-hotkeys.rules` (only key devices that are neither
  keyboards nor pointers; nothing typed can be read through it):
  `sudo install -m 644 ~/.config/pleamar/shells/flamingo/tools/70-flamingo-hotkeys.rules /etc/udev/rules.d/`
  then `sudo udevadm control --reload && sudo udevadm trigger -s input`.
  The helper looks for the devices again every 10 s, so no restart is needed.
  `python3 tools/hotkeys.py --fg` shows what it reads.
- **Root, once (2026-12-03):** a Super + right-button resize ends when the
  right button comes up, which pleamar 0.7.31 doesn't tell the window
  manager's scene. `tools/buttons.py` (run by `logic/rightup.luau` while a
  resize lasts) reads the pointing devices for that, so the seat's user needs
  `tools/70-flamingo-pointer.rules` (mice, touchpads and pointing sticks that
  are not also keyboards: their buttons and movement can be read, nothing
  typed): `sudo install -m 644 ~/.config/pleamar/shells/flamingo/tools/70-flamingo-pointer.rules /etc/udev/rules.d/`
  then `sudo udevadm control --reload && sudo udevadm trigger -s input`.
  No restart needed. Without it the resize ends when Super is let go.
  Installer: `stepHotkeys` installs both rules. **Not done on this machine yet.**
- The ScreenCast portal is pleamar-wm's (`pleamar-portals.conf`); it asks the
  shell to choose (`win.picking`), and `parts/modals/screenshare.plm` draws
  GNOME's chooser. Nothing to install.

## 13. Themes (2026-11-30)
- `tools/theme.py` applies Settings › Appearance's themes (Rewaita's palettes,
  `themes/rewaita.json`, GPL-3.0, and its GTK 3 template) and Adaptive. It
  writes, and owns:
  - one line of `~/.config/gtk-4.0/gtk.css` and of `~/.config/gtk-3.0/gtk.css`
    (`@import url("flamingo-theme.css")`, after the file's own imports) and the
    `flamingo-theme.css` beside each (empty while no theme is on);
  - the colour keys of `~/.config/kdeglobals` ([Colors:*], [WM]) while a theme
    is on — Plasma's own, shared with a Plasma session (agreed: Flamingo may
    override Plasma's settings); what was there is in
    `~/.config/flamingo/replaced-kdeglobals.json` and goes back when the theme
    is taken off. KDE programs read them when they start;
  - `~/.config/flamingo/theme.json` (the shell and Settings read it);
  - `color-scheme` (prefer-dark / prefer-light, as the theme is).
  GTK programs reload when high contrast flips (Rewaita's trick); Qt programs
  that are not KDE's keep their own colours.
- **Adaptive needs `matugen`** (Arch's extra; elsewhere installer.sh puts
  matugen's own release binary in `~/.local/bin`). matugen 4 needs `--prefer`
  to choose among an image's colours without a terminal (tools/theme.py passes
  `--prefer saturation`, then tries the older flags). Without it,
  choosing Adaptive opens a dialog saying so. Zorin OS's colours are in
  `themes/zorin.json` (GPL-2.0), taken from zorin-desktop-themes' gtk-4.0 CSS;
  Ubuntu's in `themes/yaru.json` (Yaru, GPL-3.0 / LGPL / CC BY-SA), worked out
  from its gtk-4.0 SCSS.

## 14. Window button layout (2026-11-30)

Settings › Appearance › Window Button Layout writes
`org.gnome.desktop.wm.preferences button-layout` and `gtk-decoration-layout`
in `~/.config/gtk-3.0/settings.ini` and `gtk-4.0/settings.ini` (only that
line), through `tools/gtk-look.py LAYOUT`. The choice is kept as
`button_layout=` in `~/.config/flamingo/settings.conf`, so the shell's start
(which runs gtk-look.py to undo Plasma's values) keeps it instead of putting
GNOME's 'appmenu:close' back. Nothing to install.

## 15. Qt and Flatpak theming, accents, Dark Style variants (2026-11-30)

- Qt: `QT_QPA_PLATFORMTHEME=kde` (KDE's platform theme, plasma-integration, reads
  kdeglobals' colours). One line in `~/.config/uwsm/env-pleamar`, which
  pleamar-session sources at login; also put in systemd's and D-Bus's activation
  environment at once. Programs started from the shell get it after logging in again.
- Flatpak: `flatpak override --user` gives every app read access to
  `xdg-config/gtk-4.0`, `xdg-config/gtk-3.0`, `xdg-config/kdeglobals` and
  `QT_QPA_PLATFORMTHEME=kde`. Undo: `flatpak override --user --reset`.
- Both are written by `tools/theme.py` when a theme is applied (only if missing).
- `themes/accents.json`: each palette's published accents and the light/dark pairs.
- Add Picture… needs python3 with PyGObject (Gio): `tools/portal-open.py`.

- **File dialogs** (tools/file-picker.py, 2026-12-17): while a file manager with
  dialogs of its own is chosen (Settings › Apps › Default Apps › Files),
  `GTK_USE_PORTAL=1` and `PLASMA_INTEGRATION_USE_PORTAL=1` in
  `~/.config/environment.d/91-flamingo-file-picker.conf` (and
  `uwsm/env-pleamar`), so that GTK 3's and KDE's programs ask the portal for
  them. Firefox, Zen and their kin would look for extensions' helper programs
  through a portal that is not there: four `widget.use-xdg-desktop-portal.*`
  preferences in their `user.js` keep them as they were. Done when the shell
  starts and when the file manager is chosen; undone with another, and by
  Uninstall. Own dialogs stay in GTK 3 programs that build a
  GtkFileChooserDialog, Qt programs with a Qt of their own, Java, Wine, Steam.

## 16. GNOME's window buttons in Chromium / Electron title bars (2026-11-30)

Programs that draw their own GTK-style title bar take window-close / -minimize /
-maximize / -restore-symbolic from the icon theme (Breeze: chevrons). The shell
runs `tools/window-icons.py` at start: Adwaita's four icons
(/usr/share/icons/Adwaita/symbolic/ui) are copied into
`~/.local/share/icons/<theme>/<same folders>` for the icon theme in use, its
light/dark twin and what it inherits, shadowing Breeze's; nothing else of the
theme changes. List in `~/.config/flamingo/window-icons.json`;
`python3 tools/window-icons.py remove` takes them away. Running programs pick it
up when restarted.

## 17. App Indicators (2026-11-30)

The shell is the session's StatusNotifierWatcher when nobody else is (pleamar's
tray service), else a host to the existing one. Settings keeps the choice in
`~/.config/flamingo/settings.conf`: `app_indicators=bgapps|topbar|tray`,
`monochrome_icons=0|1`. Programs already running when the shell starts may need
restarting to register their icon. Nothing to install.

## 18. Evening batch (2026-11-30)

- Video wallpapers need ffmpeg (pleamar's `video` service and their
  thumbnails in Settings; mpv until 2026-12-04, §43). Add Picture… accepts
  MP4, WebM, MKV, MOV.
- `~/.config/flamingo/app-folders.json`: the app grid's folders.
- `~/.config/flamingo/hidden-wallpapers`: installed pictures taken off the list
  (delete a line to bring one back).
- Middle Click writes `gtk-enable-primary-paste` and two marked lines in the
  user.js of each Firefox / LibreWolf / Zen / Floorp / Waterfox profile found
  (including Flatpak ones); browsers read it when they start.

## 19. Desktop layouts (2026-11-30)

`desktop_layout=gnome|taskbar|dock|ubuntu` in `~/.config/flamingo/settings.conf`
(Settings › Appearance › Layout); the shell reads it at start and is told at
once. Video wallpapers are paused under maximized and fullscreen windows
(§43; mpv's IPC socket until 2026-12-04).

## 20. Indicators and modals (2026-11-30)

- keys.conf: `bind Alt+F2 run_dialog` and `bind Super+space input_next`
  (Flamingo's lines; the second replaces its old `unbind Super+space`).
- Run dialog history: `~/.local/share/flamingo/command-history`.
- The microphone indicator follows `pactl subscribe` (tools/mic-watch.py:
  pipewire-pulse or PulseAudio).
- Lock on suspend needs logind (system D-Bus) and python3-gobject
  (tools/sleep-watch.py). `org.gnome.desktop.screensaver lock-enabled` and
  `lock-delay` are read at start.
- Settings › Power › Screen Blank now tells the shell (`idle.k`) and writes
  `idle off-after` 10 s later than the blank time (the fade).
- Keyboard indicator: the sources are session.conf's `keyboard` line; which
  one is in use is kept in `$XDG_RUNTIME_DIR/flamingo-input-source`. tecla for
  Show Keyboard Layout, Orca for Screen Reader (optional).

## 21. Settings: Network, Apps, Search (2026-11-30)

- Network uses `nmcli` (NetworkManager) and the `org.gnome.system.proxy`
  schemas (gsettings-desktop-schemas). VPN import needs the NetworkManager
  plugin for the file's type (networkmanager-openvpn; WireGuard is built in).
  tools/vpn-import.py gives NetworkManager a WireGuard file under a name it
  takes (a copy in $XDG_RUNTIME_DIR, gone at once) and adds it turned off.
- Apps uses python3-gobject (GIO), xdg-desktop-portal's permission store and
  `flatpak`. App Details opens GNOME Software or Discover when installed.
- Search: `org.gnome.desktop.search-providers`; Search Locations only appears
  with Tracker (localsearch). The overview runs tools/search-providers.py
  while the shell runs; providers are the `gnome-shell/search-providers/*.ini`
  files apps install (Firefox, Claude, Nautilus…), asked over D-Bus; one that
  is not running and cannot be started simply gives nothing.

## 22. Accessibility, Privacy & Security (2026-12-01)

- Cursor Size writes `export XCURSOR_SIZE=N` (one marked line) to
  `~/.config/uwsm/env-pleamar`, read at login, besides GNOME's `cursor-size`.
- Repeat Keys writes session.conf's `keyboard repeat` / `delay` (0 a second:
  off), read at login.
- Text Size: the shell and Settings scale their text by
  `text-scaling-factor` (fields keep 11 pt: pleamar reads a field's size once).
- Overamplification: `allow-volume-above-100-percent`; the shell's sliders and
  volume keys reach 150 %.
- Housekeeping (tools/privacy-tool.py housekeeping): the shell runs it a minute
  after start and hourly, as gnome-settings-daemon would: old Trash and
  temporary files when asked, and the file history's age.

## 23. System: Region & Language, Users, Remote Desktop (2026-12-01)

- Region & Language (tools/region.py): your Language goes to AccountsService
  and to `LANG` / `LANGUAGE` lines in `~/.config/uwsm/env-pleamar`; Formats to
  `org.gnome.system.locale region` and `LC_NUMERIC`, `LC_TIME`,
  `LC_MONETARY`, `LC_MEASUREMENT`, `LC_PAPER` lines there (each marked as
  Flamingo's), read at the next login. The login screen's use `localectl
  set-locale` (polkit). Names need iso-codes (or glibc's locale sources).
  Only installed locales are listed: add more with `locale-gen`.
- Users (tools/users.py): needs accounts-daemon (AccountsService), python3
  with PyGObject, PIL (Pillow) for the initials avatars and cropping, openssl
  (password hashes for other users), passwd(1). Initials avatars are cached
  in `~/.cache/flamingo-settings/avatars`.
- Remote Desktop (tools/remote-desktop.py): writes Flamingo's own
  `~/.config/systemd/user/pleamar-remote.service` (`pleamar-wm remote`,
  `--view-only` when Remote Control is off, wanted by
  graphical-session.target) and turns it on or off with `systemctl --user`.
  The first time, and with Generate New Password, it runs `pleamar-wm remote
  setup` (`~/.config/pleamar/remote.conf`). It listens on 127.0.0.1:8765 only:
  reach it from elsewhere through something that encrypts, e.g.
  `tailscale funnel --bg --https=8443 http://127.0.0.1:8765`.

## 24. Displays and Night Light (2026-12-01)

- Settings › Displays talks to pleamar-wm over wlr-output-management
  (tools/displays.py, plain Python: no Wayland bindings needed). It needs the
  session's WAYLAND_DISPLAY, which Settings and the shell inherit.
- Apply changes the monitors at once; the shell's "Keep these display
  settings?" reverts after 20 s (the configuration before is kept in
  `~/.cache/flamingo-settings/displays-before.json`). Keep Changes writes the
  `monitor` lines of `~/.config/pleamar/session.conf` (or
  $PLEAMAR_WM_CONFIG) for those monitors only, replacing their earlier lines;
  every other line stays.
- Night Light: `night_light`, `night_light_schedule_automatic`,
  `night_light_from`, `night_light_to` (hours, 20.0 and 6.0 by default) and
  `night_light_temperature` (2700) in `~/.config/flamingo/settings.conf`.
  Sunset to Sunrise uses tools/sun.py (tzdata's zone1970.tab coordinates)
  and needs `org.gnome.system.location enabled` true.
- Testing a layout of several monitors on one: FLAMINGO_DISPLAYS_FAKE=FILE
  (a `displays.py list` JSON) makes the tool answer from that file.

## 25. Settings: search, main menu, Device Security (2026-12-01)

- Help (F1) runs `yelp help:gnome-help/prefs` when yelp and gnome-help's
  pages are installed, else `xdg-open https://help.gnome.org/gnome-help/prefs.html`.
- Device Security needs fwupd running (the row is hidden otherwise);
  tools/fw-security.py calls `fwupdmgr security --json --force` (a few
  seconds) and reads `HostSecurityId` over the system bus.

## 26. The monitors off when idle (2026-12-01)

- The shell turns the monitors off once its idle fade (or the lock's black
  curtain) has made the screen black, and on at the first input:
  tools/idle-power.py, a Wayland client of wlr-output-power-management and
  ext-idle-notify (both offered by pleamar-wm), started by logic/lock.luau.
  It works at once, without a new login. Before this only pleamar-wm's
  `idle off-after` line did it, and only when Settings had written it
  (changing Screen Blank) and after logging in again.

## 27. The installer and the `flamingo` command (2026-12-01)

- The installer is a Go program, `installer/` (Bubble Tea v2, Bubbles, Lip
  Gloss): a welcome, one question a screen (yes/no or a list; Esc goes back),
  a summary, then each step with its own progress bar and an overall one, and
  the end. `--defaults` asks nothing; `--update` is what `flamingo update`
  runs; without a terminal it prints plain lines. It installs the packages
  above, pleamar and pleamar-wm (pleamar's installer, or `pleamar-update` when
  it is there), Flamingo (cloned from `FLAMINGO_REPO`, or linked when run from
  a clone), the config of §3, and optionally: the login-screen session
  (`pleamar-update --session`), the `/etc/shells` line (§2.1), the hotkeys
  udev rule (§12), the icon theme (Adwaita, or Adwair from
  github.com/kusaida/Adwair into `~/.local/share/icons`), the cursor theme
  (Adwaita, or Bibata Modern Classic / Ice from its GitHub releases into
  `~/.local/share/icons`), Darkly (§15: `widgetStyle=Darkly` in kdeglobals'
  [KDE]), matugen for Appearance › Adaptive, and GNOME's wallpapers (converted
  to PNG in `~/.local/share/wallpapers/gnome`). Its log:
  `~/.cache/flamingo-install/install.log`.
  - Progress: apt's status lines, the n/m counts of pacman, dnf and zypper,
    the bytes of each download, git's and cmake's percentages, the wallpapers
    converted; pleamar's first build is estimated from cargo's fingerprint
    folders against Cargo.lock; what cannot be measured shows a moving bar.
  - sudo is asked once, on the plain terminal, before the progress screen;
    the steps then use `sudo -n` (never a hidden prompt), kept alive while it
    runs. pleamar's installer runs with no input, so it never stops to ask.
- `installer.sh` is the way in: it gets Flamingo (cloned when it came through
  `curl … | bash`), then the installer program: the one in the «installer»
  release when its `flamingo-installer.commit` is the last commit of the
  `installer/` it has (built by `.github/workflows/installer.yml` on every
  change to `installer/`, checked against `SHA256SUMS`), else built with Go in
  a copy of `installer/` (any Go from 1.21 fetches the toolchain go.mod asks
  for; with none, it fetches Go from go.dev into `~/.cache/flamingo-install/go`).
  The binary is kept in `~/.cache/flamingo-install` with the commit it was
  built from.
- Developing the installer: `cd installer && go test ./...` draws every
  screen (`FLAMINGO_SHOW=1 go test -v -run Screens` prints them) and checks
  the progress parsers; `FLAMINGO_DEBUG=1` logs every key and message.
- `~/.local/bin/flamingo` runs `tools/flamingo-cli.sh`: `flamingo update`
  (git pull, then the pinned pleamar (`tools/pleamar-pinned.sh`), then `installer.sh --update` for new
  packages and config lines), `flamingo settings`, `flamingo version`.
- The terminal for Super+Return / Super+T is `$TERMINAL`, else
  `xdg-terminal-exec`, else the first of kgx, ptyxis, gnome-terminal, kitty,
  alacritty, foot, wezterm, konsole, xfce4-terminal, xterm.

## 28. Tiling keys, video decoding, the default terminal (2026-12-01)

- keys.conf holds two sets of window keys: the floating set (every shortcut)
  and the tiling set (`tl_*` events, parts/wm/tilekeys.plm), which may share
  keys. Only one is live: while Quick Settings › Tiling is off the tiling
  lines start with `#~tiling `; while it is on, a floating line on a key the
  tiling set uses starts with `#~floating `, and `# flamingo-tiling-keys on|off`
  says which. The shell switches it (logic/prefs.luau → `tools/keys-conf.py
  mode on|off`) when tiling is turned on or off and at start; pleamar-wm reads
  keys.conf again by itself. keys-conf.py adds the tiling set's default lines
  the first time it reads a keys.conf without them. Done on this machine.
- Video wallpapers: decoded on the card through VA-API (the card's driver,
  which the installer installs by vendor, §1). Since 2026-12-04 by pleamar's
  `video` service (§43), which logs which decoder it got.
- The default terminal: `${XDG_CONFIG_HOME:-~/.config}/xdg-terminals.list`
  (xdg-terminal-exec's list), written by Settings › Apps › Default Apps ›
  Terminal and read by tools/terminal.py (Super+Return, Super+T, Run in a
  terminal), after `$TERMINAL`.
- The app store: Settings › Apps › Default Apps › Store sets the default
  handler of `x-scheme-handler/appstream` (and the Flatpak file types the store
  opens), as every default app is kept. tools/store.py lists the stores (apps
  that open appstream:// links, or PackageManager apps that are not games),
  and App Details (Settings › Apps, the dash's menu) and the start menu's
  Software open the chosen one instead of GNOME Software.
- Background › Adapt to Theme Colors: `adapt_wall` in ~/.config/flamingo/settings.conf.
  tools/wall-adapt.py makes the wallpaper's copy in the theme's colours with
  lutgen (`cargo install --locked lutgen-cli`, into ~/.cargo/bin; installer.sh's
  theme tools question) in ~/.cache/flamingo/wall-adapted (the newest 12 kept),
  and the shell draws it (`wall.shown`, logic/walladapt.luau). GNOME's
  picture-uri and the picture are never changed. Done on this machine (lutgen 1.1.1).
  A video wallpaper is not re-encoded: `wall-adapt.py lut` turns lutgen's
  Hald CLUT (level 8) of the palette into a .cube, and each frame is mapped
  on the graphics card (§43: the table made small, read by a shader).

## 29. The redesigned flyouts (2026-12-02)

The default flyouts (Settings › Appearance › More › Legacy Flyouts off) need
nothing new to install. What they read, each optional, each section hidden
without it:

| What | Needs | Done here |
|---|---|---|
| The calendar's weather | gnome-shell's weather location (`org.gnome.shell.weather locations`, set by GNOME Weather); tools/today.py asks Open-Meteo (`api.open-meteo.com`, no key) and caches the answer for 15 minutes in ~/.cache/flamingo | no: the schema is not installed (no gnome-shell / GNOME Weather) |
| The calendar's world clocks | `org.gnome.shell.world-clocks locations` (set by GNOME Clocks); each place's time zone is asked of Open-Meteo once and cached for 30 days | no: the schema is not installed |
| The calendar's events | Evolution Data Server and its GObject introspection (`gir1.2-ecal-2.0` / `evolution-data-server` with `ECal-2.0.typelib`, `EDataServer-1.2`, `ICalGLib-3.0`): installed with the core packages (§1) since 2026-12-07 | not checked |
| Quick Settings' edit mode | `qs_hidden` and `qs_order` in ~/.config/flamingo/settings.conf (the hidden toggles; the toggles' order; comma lists) | made when a toggle is first moved or hidden |
| The volume panel's mixer | the sound server (PipeWire or PulseAudio): pleamar's `audio` service `apps` | yes |
| The media card | a player with MPRIS | yes |

An install script need not add GNOME Weather, GNOME Clocks or Evolution Data
Server: they are offered, not required. On a distribution that packages the
schemas without gnome-shell (`org.gnome.shell.weather` is gnome-shell's), the
sections stay hidden.

## 30. The screenshot tool (2026-12-02)

| What | Command an install script runs | Why | Done here |
|---|---|---|---|
| grim, wl-clipboard, notify-send | `pacman -S grim wl-clipboard libnotify` (dnf: `grim wl-clipboard libnotify`; zypper: `grim wl-clipboard libnotify-tools`; apt: `grim wl-clipboard libnotify-bin`); in installer/system.go's core lists | grim takes the screen (wlr-screencopy, which pleamar-wm has), wl-copy puts the picture on the clipboard, notify-send says "Screenshot captured" | **no**: grim and wl-clipboard are not installed on this machine |
| The screenshot keys | `PLEAMAR_CONFIG=~/.config/pleamar python3 tools/keys-conf.py sync` (installer: after Flamingo's keys.conf block, every run) | adds `bind Print screenshot_ui`, `Shift+Print screenshot_full`, `Alt+Print screenshot_window` once, after a `# flamingo-screenshot-keys` line; the user's own lines stay | yes |
| Where pictures go | `~/Pictures/Screenshots` (xdg-user-dir PICTURES), made when the first one is saved; named as GNOME does, "Screenshot From YYYY-MM-DD HH-MM-SS.png" | Save to File | made on first use |
| The switches | `shot_pointer`, `shot_save`, `shot_alpha` in ~/.config/flamingo/settings.conf | Show Pointer, Save to File, Floating Window | made on first change |
| Its working files | ~/.cache/flamingo/screenshot (the frozen screen, the picture) | | made on first use |

## 31. A round of options and fixes (2026-12-02)

| What | Where | Done here |
|---|---|---|
| Wallpaper Fit (Fill / Fit / Stretch) | GNOME's own `org.gnome.desktop.background picture-options` (zoom, scaled, stretched) | yes |
| Multitasking › Tiling and More | settings.conf `tile_border`, `tile_border_width`, `tile_gap`, `focus_mode` (click, hover, tiling) | made on first change |
| Tray Menu pins | settings.conf `tray_pinned` (the items' ids, split by `\|`) | made on first pin |
| Four-finger swipes | keys.conf `gesture swipe4_left ws_swipe_left` / `swipe4_right ws_swipe_right` (three fingers scroll the scrolling layout's columns); `tools/keys-conf.py sync` rewrites the old lines once (the installer runs it) | yes |
| App grid folders made from the menu | `~/.config/flamingo` folders file, as before (an empty folder is kept until an app goes in) | — |

## 32. Installer, desktop icons, screen recording (2026-12-02)

- **Installer:** matugen, lutgen, the brightness-key fix (hotkeys), the
  polkit agent (shells), the login screen session and the `flamingo`
  command all run in one "Dependencies" stage; each failure is a warning and
  the install goes on. Adwair icons and Bibata Modern Classic are marked
  recommended; Bibata Ice is gone. Darkly no longer installs
  `plasma-integration` (it pulled in KDE Plasma pieces); it sets
  `QT_STYLE_OVERRIDE=Darkly` and removes the old `QT_QPA_PLATFORMTHEME=kde`
  line. Before linking `~/.config/pleamar/wm`, the installer runs
  `pleamar --check session.plm`; if the scene does not load with the
  pleamar it built, it warns and leaves the link out (a scene that fails is
  the likely reason a session goes straight back to the login screen).
  Done here: n/a (installer only).
- **Packages:** `grim wl-clipboard libnotify wf-recorder` (suse:
  `libnotify-tools`, debian: `libnotify-bin`) in every family's core list.
  `wf-recorder` is for Screen Record. Not installed on this machine yet:
  `sudo pacman -S wf-recorder`.
- **Screen Record** (`tools/screenrec.py`): records with wf-recorder into
  `~/.cache/flamingo/screenrec/`, then writes
  `~/Videos/Screencasts/Screencast From %Y-%m-%d %H-%M-%S.mp4` (the folder is
  created). System audio is the default output's monitor (pactl or wpctl
  names it, else `@DEFAULT_MONITOR@`); the microphone is recorded beside it
  by ffmpeg and mixed in with `amix` when it stops. Setting
  `screenrec_audio` (0 none, 1 system, 2 system and microphone) in
  `~/.config/flamingo/settings.conf`.
- **Floating Window recordings** (the screenshot tool's switch, for a window
  recorded as a GIF or a video, 2026-12-20): ffmpeg's `alphamerge` and
  `overlay`, its `libvpx-vp9` and `libopus` encoders (a video is a WebM with
  transparency) and `libwebp_anim` (a GIF is an animated WebP, which keeps
  the shadow), and Pillow for the corners and the shadow. All part of the
  usual ffmpeg packages and python-pillow; there on this machine.
- **A window recorded alone** (Plasma, GIF and Video of a window chosen,
  2026-12-20): KDE's portal gives that window's own stream, which follows it.
  tools/screenrec.py names the window for one request in
  `$XDG_RUNTIME_DIR/flamingo-share-preselect.json` (10 seconds, taken once),
  and tools/share-portal.py answers with it instead of asking; nothing to
  install. A changed share-portal.py is used from the next login.
- **Desktop icons** (`tools/desktop-icons.py`): reads the XDG Desktop folder
  (`xdg-user-dir DESKTOP`); "New Folder" creates folders there, "Move to
  Trash" uses `gio trash`. Needs python3-gobject (already a dependency).
- **Screenshot:** new setting `shot_annotate` (true by default).

## 33. System Update, clipboard history, Add to Desktop (2026-12-02)

- **System Update** (`tools/system-update.sh`): needs `pkexec` (already a
  dependency) and uses `flatpak` when it is installed. Nothing to install.
- **Clipboard history** (`tools/clipboard.py`): `wl-paste --watch` from
  wl-clipboard (already in every family's core list). Creates
  `~/.cache/flamingo/clipboard/` (history.json, mode 600; `off` when the
  toggle is off).
- **Add to Desktop**: `gio` (glib2, already present) for the trusted mark.
- **Screen Record**: wf-recorder is installed on this machine now (done).

## 34. Appearance extras, Hot Edge (2026-12-02)

- **`~/.config/gtk-4.0/flamingo-extras.css`, `gtk-3.0/flamingo-extras.css`**
  and one `@import` line in each `gtk.css` (tools/gtk-extras.py owns them;
  removed when nothing is on). Breeze controls also write
  `minimize-symbolic.svg` and `maximize-symbolic.svg` beside them.
- **`~/.config/darklyrc` [Style]** Menu/MenuBar/ToolBar/TabBar/Dolphin opacity
  at 78 while Blur or Liquid Glass is on; the old values are kept in
  `~/.config/flamingo/replaced-darklyrc.json` and put back.
- **kdeglobals [Icons] Theme** when an icon theme is picked.
- **Plymouth:** `pkexec plymouth-set-default-theme -R` (polkit asks); only
  where plymouth is installed. Nothing to add to the installer.
- settings.conf keys: `window_controls`, `window_effect`, `icon_tint`,
  `hot_edge`.
- **Tint Icons** (2026-12-02): creates `~/.local/share/icons/Flamingo-Tinted`
  (removed when turned off); needs Pillow and GdkPixbuf's SVG loader
  (librsvg; `rsvg-convert` is a fallback), both already there with the
  installer's packages. settings.conf `icon_tint_base`.
- **Free Movement**: `~/.config/flamingo/desktop-positions.json`.

## 35. Immersive Workspace, Game Mode (2026-12-02)

- **Package `gamemode`** (Feral's GameMode: gamemoded) added to every
  family's core list in installer/system.go. Not installed here:
  `sudo pacman -S gamemode`.
- keys.conf: `bind Super+0 workspace 0` under `# flamingo-immersive-keys`
  (keys-conf.py sync, run by Settings when it is turned on and by
  `installer.sh --update`).
- `$XDG_RUNTIME_DIR/flamingo-gamemode.pid`.
- settings.conf `immersive_workspace`.
- **Window Effect** (2026-12-02): `~/.cache/flamingo/lens.png` (the
  wallpaper the glass blurs; tools/lens-wall.py, Pillow, ffmpeg for a video
  wallpaper's first frame). settings.conf fx_blur, fx_alpha, fx_tint,
  fx_behind.

## 36. End-session dialog: other users (2026-12-02)

- tools/sessions.py runs `loginctl` (systemd-logind) to list the other
  sessions. Nothing to install where logind runs; without it the list is
  empty and the section stays hidden. Done here.

## 37. Taskbar Super, Super+T, weekly updates, desktop grid (2026-12-03)

- keys.conf: `bind Super+t tiling_toggle` under `# flamingo-tiling-toggle`;
  the old `bind Super+t terminal` line goes (a Super+t of the user's own
  is kept). `tools/keys-conf.py sync`, which `installer.sh --update` runs.
  Done here.
- **Package `pacman-contrib`** (Arch: `checkupdates`, for the daily check;
  without it the check counts what the last `pacman -Sy` knew). Added to
  the arch core list in installer/system.go. `notify-send` (libnotify) was
  already there. Both are installed here.
- settings.conf `update_check`, `update_auto` (off by default);
  `$XDG_STATE_HOME/flamingo/auto-update.json` (the last runs),
  `auto-update.pid`, `auto-update.log`.
- `~/.config/flamingo/desktop-cells.json`: the desktop icons' grid cells.
- Advanced Layout Settings (2026-12-03): settings.conf `panel_size`,
  `dock_icon_size`, `panel_opacity`, `dock_extend`, `show_apps_button`,
  `running_indicator`, `menu_button_icon`, `menu_hotkey`, `menu_height`
  (absent: the old fixed values). Nothing to install.

## 38. Login screen theme, previews, video wallpaper still (2026-12-03)

- Settings › Appearance › Theme › Login Screen writes
  `/etc/sddm.conf.d/flamingo-theme.conf` (`[Theme] Current=…`) through
  pkexec. Only SDDM reads it; nothing is installed for it. Not done here
  (this machine runs Plasma Login Manager).
- `~/.cache/flamingo/wall-still/` (a video wallpaper's still frames, the
  newest eight; needs ffmpeg, already a dependency).
- settings.conf `window_previews`.

## 39. The login screen: SDDM and Flamingo's theme (2026-12-03)
- **Permissions:** SDDM's own user reads the theme, so every file in it must
  be world-readable: install with `chmod -R a+rX` (the installer does; a
  plain `cp` of files made with mode 600 gave "UserAvatar.qml: Permission
  denied"). The folder `/var/lib/flamingo-greeter` (owned by the user) is
  what carries the colours, the wallpaper and the user's picture; without
  it the theme shows GDM's defaults.

Installer question "Install SDDM and Flamingo's login screen?" (default no,
yes when SDDM already runs); the stage is installer/loginscreen.go:

- packages: the table above (`pkgsSDDM` in installer/loginscreen.go).
- `sudo cp -r sddm/flamingo /usr/share/sddm/themes/flamingo` with
  `theme/fonts/AdwaitaSans-Regular.ttf` and its LICENSE in `fonts/`, and
  `theme.conf.user` → `/var/lib/flamingo-greeter/theme.conf` (a link).
  `flamingo update` copies it again when it changed (stepLoginTheme).
- `sudo install -d -m 755 -o $USER /var/lib/flamingo-greeter`: where
  tools/greeter-sync.py writes `theme.conf` (style, accent, a palette
  theme's colours, the clock format) and `background.jpg` (the wallpaper,
  blurred and dimmed). The shell runs it when those change
  (logic/greeter.luau). SDDM's user only reads it.
- `/etc/sddm.conf.d/flamingo-theme.conf`: `[Theme] Current=flamingo`.
- `sudo systemctl disable <current display manager>`,
  `sudo systemctl enable sddm.service`: from the next boot.
  Undo: `sudo systemctl enable --force <the old one>.service`.

Here (2026-12-03): SDDM runs and the theme was copied by hand, without the
folder or the link, so the greeter showed its defaults. Settings › Appearance
› Theme › Login Screen now does both when Flamingo is chosen (pkexec, the
same prompt that writes /etc/sddm.conf.d), and says so when they are
missing ("Choose Flamingo again to show your colors").

## 40. Programs follow style changes live (2026-12-03)

- Every style change reaches running programs without starting them again:
  - GTK 4 / libadwaita follow `color-scheme` and `accent-color` by themselves;
    GTK 4 and 3 re-read `~/.config/gtk-*/flamingo-theme.css` when
    `org.gnome.desktop.a11y.interface high-contrast` flips (`reload_gtk`).
  - Qt: `tools/theme.py` sends `org.kde.KGlobalSettings.notifyChange 0 0`
    on the session bus (`gdbus emit`, from GLib: nothing to install) after
    writing kdeglobals. KDE's platform theme (plasma-integration) and
    Breeze-based styles read the palette again on it.
- With no theme on, `theme.py live` (run by the shell on every change of
  Dark Style or accent, logic/quicksettings.luau) gives GTK 3 (Rewaita's
  template) and kdeglobals Adwaita's light or dark colours and the GNOME
  accent. kdeglobals' own colours are no longer put back when a theme is
  taken off; `python3 tools/theme.py kde-restore` puts them back (an
  uninstall step).
- `~/.config/flamingo/theme.lock`: theme.py's writers take it in turn.
- Done here: yes (no install step).

## 41. App menu entries, video wallpapers for Adaptive, Glass Curvature (2026-12-03)

- `~/.local/share/applications/org.flamingo.Settings.desktop` and
  `org.flamingo.Update.desktop`: written by `tools/desktop-entries.py` at each
  start of the shell (logic/prefs.luau), only when they differ; they name
  Flamingo's folder (Exec: `tools/open-settings.py`, Icon: `icons/apps/`).
  Remove: `python3 tools/desktop-entries.py remove`. Done here: yes.
- `~/.local/share/mime/packages/flamingo-wireguard.xml` (2027-01-01, the same
  tool): the type `application/x-wireguard-config`, by what is in a file (any
  ".conf" keeps its own type), which Flamingo Settings' entry opens: a WireGuard
  configuration opened in a file manager is added to Network's VPNs. The tool
  runs `update-mime-database` and `update-desktop-database` for that folder
  (shared-mime-info, desktop-file-utils: with every desktop) only when it wrote
  something. `remove` takes it away too. Done here: yes.
- Adaptive themes with a video wallpaper use its still frame
  (`tools/wall-still.py`, ffmpeg: already a dependency).
- settings.conf `fx_curve` (Window Effect › Glass Curvature, 0 to 2).
- `~/.cache/flamingo/lock-blur.png`: the lock screen's blurred wallpaper
  (tools/lens-wall.py, made with lens.png whenever the wallpaper changes).
- Appearance › Theme › Application Style writes kdeglobals `[KDE]
  widgetStyle` and, where `~/.config/uwsm/env-pleamar` already has one (or no
  KDE platform theme), its `export QT_STYLE_OVERRIDE=` line.
- `~/.cache/flamingo/symbolic/v2/COLOUR/`: apps' symbolic icons recoloured for
  the notification header (tools/symbolic-icons.py; a `symbolic/` folder
  without `v2` is from a first try and can go).
- `~/.cache/flamingo/qt-icons/`: Flamingo Plasma only. The apps' SVG icons as
  256 px PNGs made by librsvg (`rsvg-convert`, already a dependency) for
  KWin's overview: Qt's own SVG renderer draws some themes' icons wrongly
  (Adwair's org.gnome.Calendar: a black square). tools/lite-windows.py makes
  them as the shell's state reaches KWin; one per icon file and its time, so
  an old one can be left or the folder emptied at any time.

## 42. Quick Search, Color Picker, Pomodoro (2026-12-03)

- keys.conf: `bind Super+space search_open` (Quick Search), in place of
  `bind Super+space input_next`; tools/keys-conf.py `sync` does it once
  (marker `# flamingo-quick-search`), keeping a Super+Space of the user's own.
  Done on this machine.
- The Color Picker uses grim and wl-clipboard (already needed by the
  screenshot tool, §1) and Pillow. Nothing new to install.
- Pomodoro: settings.conf `pomo_work`, `pomo_break`, `pomo_long` (minutes,
  optional); notifications through notify-send (tools/notify.py).

## 43. Video wallpapers in the scene (2026-12-04)

- pleamar's `video` service plays the wallpaper inside the shell (pleamar
  0.8.2 or newer): `ffmpeg` and `ffprobe` on the PATH, already in §1's
  packages. mpv is no longer needed by Flamingo (taken out of the installer's
  package lists; an installed one is left alone).
- Decoding: CUDA, then VA-API, then the processor, at no more than
  2560 × 1440 (checked here: `decoded at 1920×1080 by Vaapi`).
  `PLEAMAR_VIDEO_DECODER=cuda|vaapi|cpu` in the session's environment chooses.
- Adapt to Theme Colors: `tools/wall-adapt.py strip` makes
  `~/.cache/flamingo/wall-adapted/KEY.strip12.png` (960 × 8) from the theme's
  .cube, next to it. Nothing else to install (lutgen as before).
- Gone with mpv: the socket `$XDG_RUNTIME_DIR/flamingo-wallpaper.sock` and
  the window app id `flamingo-wallpaper`.

## 44. VPN split tunneling, Effect › Top Bar, Show Overview on Login (2026-12-04)

- **VPN split tunneling** (Settings › Network › a VPN's options › Split
  Tunneling; Flamingo's own, GNOME has none). Packages: `nftables` and
  `iproute2` (Fedora `iproute`), in every family's core list. Root, once
  (`installer/steps.go` `stepVpnSplit`, also on `flamingo update` whenever
  the helper changed):

      sudo install -D -o root -g root -m 755 tools/vpn-split.py /usr/local/libexec/flamingo/vpn-split.py
      sudo install -D -o root -g root -m 644 tools/flamingo-vpn-split@.service /etc/systemd/system/flamingo-vpn-split@.service
      sudo systemctl daemon-reload
      sudo systemctl enable --now flamingo-vpn-split@$USER

  The service runs root's copy, never the user's file, and reads the
  user's choices as data from `~/.config/flamingo/vpn-split.json` (written
  by `tools/vpn-split-conf.py`). With no choices it only reads that file
  every 2 s. While a VPN with choices is up it owns: the nftables table
  `inet flamingo_split`, ip rules `fwmark 0x464c` (priority 99), routing
  table 18252, and `rp_filter` set from 1 to 2 (loose) on `all`, the VPN's
  and the way-out device; stopping puts everything back
  (`vpn-split.py stop`, also the unit's ExecStopPost). Only Exclude/Include
  apps that run in a scope of their own (started by Flamingo, GNOME or
  flatpak: `app-*.scope` in the user's app.slice); an app started from a
  terminal runs in the terminal's scope. "Only These Apps" makes the VPN
  not the default route (`ipv4/ipv6.never-default yes`, set by Settings'
  Apply). DNS still goes where NetworkManager sends it. Uninstall: `sudo
  systemctl disable --now flamingo-vpn-split@$USER`, remove the two files.
  Done on this machine (2026-12-16); split tunneling not tried with a real
  VPN yet.
- **Kill Switch** (the same helper and the same file, `"kill": true` on a VPN;
  Settings › Network › a VPN's options › Details, 2027-01-01). Nothing more to
  install but the newer helper (`flamingo update`, or the lines above and `sudo
  systemctl restart flamingo-vpn-split@$USER`): with an older one Settings
  greys the switch and says so. While that VPN is up it owns the nftables table
  `inet flamingo_kill` (out: the VPN's device, its servers, the local network,
  DHCP; names through the VPN when it has DNS servers of its own); the table
  stays when the VPN goes down by itself, and goes when the user turns the VPN
  or the switch off, deletes the connection or starts another VPN. State for
  Settings: `/run/flamingo-vpn/USER.json`. It reads WireGuard's server
  addresses from NetworkManager's files, and from `wg` when it is installed;
  listens to NetworkManager with PyGObject (without it, turning the VPN off
  holds too); says it blocked with `notify-send`. It starts up to 2 s after the
  VPN is up, and is not for the time before the first connection. Tested in a
  network namespace with the real NetworkManager and WireGuard: nothing got out
  but the local network in any state; not with OpenVPN.
- settings.conf gains `topbar_style` (opaque, blurred, transparent; without
  it, blurred when `fx_shell=1`) and `overview_on_login` (0 keeps the
  overview shut at login).
- Video wallpapers with Adapt to Theme Colors: a copy in the theme's
  colours is made once with ffmpeg (`tools/wall-adapt.py video`: lut3d,
  libx264 veryfast, niced; libopenh264 or mpeg4 where there is no x264) and
  kept in `~/.cache/flamingo/wall-adapted/KEY.mp4` (about 25 MB for a
  1080p loop; the newest two are kept). The shell plays it instead of
  mapping each frame with the shader. Nothing to install (ffmpeg is there).

## 45. Flamingo Plasma and Flamingo Lite (2026-12-06)

Installer: the first question, "Which Flamingo?" (Flamingo Desktop,
Flamingo Plasma, Flamingo Lite: check boxes, any of them), and two parts of
its Dependencies stage (installer/lite.go: `stepPlasma`, `stepLite`), run
again by `flamingo update` where they are installed. Neither is done on
this machine.

**Both**
- `~/.config/pleamar/wm` must link to the Flamingo folder (the shared logic
  reaches its tools through it); stepFlamingo makes it.
- Needs: python3-gobject (Gio, for the bridge to KWin), `gio`, `loginctl`.

**Flamingo Plasma** (`docs/plasma.md`; all for the user, no root)
- Packages: KDE Plasma (`installer/system.go` `pkgsPlasma`, the table in
  §1), on every install and update; what is installed is skipped. Needs
  Plasma 6. No pleamar-wm (2026-12-12): pleamar is built alone when
  Flamingo Desktop is not chosen.
- `~/.config/autostart/flamingo-plasma.desktop` running
  `sh …/tools/flamingo-lite.sh`, `OnlyShowIn=KDE;`.
- Links: `~/.local/share/kwin/effects/flamingo-overview`,
  `…/effects/flamingo-windows`, `…/scripts/flamingo-wm`,
  `…/tabbox/flamingo-switcher` (Alt+Tab, 2026-12-06) to the folders of
  the same names in Flamingo's `kwin/` (`ln -s`; one of the user's own
  under those names is left alone).
- `systemctl --user mask plasma-plasmashell.service
  plasma-polkit-agent.service plasma-kscreen-osd.service` (those that
  exist; KScreen's OSD since 2026-12-12: Flamingo has its own display OSD), and `Hidden=true`
  overrides of `org.kde.plasmashell.desktop` and
  `polkit-kde-authentication-agent-1.desktop` in `~/.config/autostart`
  (for a Plasma started without systemd's units): Flamingo draws the bar,
  dock and notifications and is the polkit agent. Never two agents at once.
- kwinrc (`kwriteconfig6 --file kwinrc --group G --key K V`, then KWin
  `reconfigure`), each only if it is not that already:
  `[ModifierOnlyShortcuts] Meta=org.flamingo.Lite,/Lite,org.flamingo.Lite,Super`;
  `[Plugins] flamingo-overviewEnabled=true`, `flamingo-windowsEnabled=true`,
  `flamingo-wmEnabled=true`, `scaleEnabled=false`, `squashEnabled=false`,
  `magiclampEnabled=false`, `shakecursorEnabled=false` (no pointer growing when shaken), `screenedgeEnabled=false` (no glow where the pointer meets the hot corner or hot edge: the shell also sets it at each start, logic/litewin.luau); `[Effect-overview] BorderActivate=9` (the hot
  corner is Flamingo's overview's); `[TabBox] LayoutName=flamingo-switcher`,
  `ApplicationsMode=1`, `HighlightWindows=false` (GNOME's app switcher;
  2026-12-06, **not yet done on this machine**: `flamingo update` does it).
  The shell keeps `[TabBox] DesktopMode` (App Switching) in step.
  Keys (tools/plasma-shortcuts.py, 2026-12-06): Super+Shift+1…9 and
  Super+Shift+Page Up/Down to the flamingo-wm script's Move Window to
  Workspace actions (the screen goes with the window), taken from KWin's
  Window to Desktop ones. **Not yet done on this machine**: `flamingo update`.
  kdeglobals `[General]` font, menuFont, toolBarFont (Adwaita Sans 11),
  smallestReadableFont (9), fixed (Adwaita Mono 11); ksplashrc `[KSplash]`
  Engine=none, Theme=None; klaunchrc `[FeedbackStyle]` BusyCursor=false,
  `[BusyCursorSettings]` Bouncing=false (no launch cursor) (2026-12-06; **not yet
  done on this machine**).
  `[Plugins] slideEnabled=true`, `[Effect-slide] HorizontalGap=100` (the
  workspaces 100 px apart, as the shell's sliding wallpaper; 2026-12-06,
  **not yet done on this machine**: `flamingo update`).
- At run time the shell writes `[Script-flamingo-wm]` (Tiling, TilingMode,
  Gap, Dynamic), `[Effect-flamingo-overview] HotCorner` and
  `[Effect-flamingo-windows] Target` as Settings and Quick Settings change
  (tools/lite-windows.py); Uninstall leaves those groups (nothing reads them).
- What was changed, with each key's value before, is kept in
  `~/.config/flamingo/plasma.json`.

**Flamingo Lite** (`docs/lite.md`)
- `~/.config/autostart/flamingo-lite.desktop` running the same script,
  `NotShowIn=pleamar;` (`NotShowIn=pleamar;KDE;` when Flamingo Plasma is
  installed too). Compositors that run no XDG autostart need their own line
  (Hyprland: `exec-once = sh …/tools/flamingo-lite.sh`).
- `~/.config/flamingo/lite-wallpaper` (empty, the user's): Lite draws the
  wallpaper on a desktop whose shell was not replaced.
- On wlr compositors, wlr-foreign-toplevel for the window list.

**Uninstall** (`u` on the installer's first screen when either is
installed; `installer.sh --uninstall-plasma`, `--uninstall-lite`): the shell
stopped, its autostart entries removed (only those with the installer's
marker), and for Plasma the units unmasked, the overrides removed, each
kwinrc key put back to what `plasma.json` says it was (or deleted), the
links removed, KWin told to reconfigure. Flamingo's folder and settings stay.

**Super and the keyboard's own keys on Plasma (KWin 6.8):**
kglobalshortcutsrc, not kwinrc. The shell's bridge gives Meta, the volume,
microphone, brightness and media keys to its own `kwin/FlamingoLiteSuper`
and `kwin/FlamingoKey_*` actions, taking them from Plasma's (its launcher
keeps Alt+F1; kmix, powerdevil's screen brightness, mediacontrol), at every
start on Flamingo Plasma (`tools/lite-windows.py` take_keys); the actions
taken from are listed in `~/.config/flamingo/plasma-keys.json`, and
Uninstall gives them their defaults back. Done on this machine
(2026-12-06).

**Flamingo's keys on Plasma:** KWin's global shortcuts (kglobalshortcutsrc,
through kglobalaccel while KWin runs): `tools/plasma-shortcuts.py apply`
(installer, each update), previous keys in
`~/.config/flamingo/plasma-shortcuts.json`, `restore` on Uninstall. Done on
this machine (2026-12-06). The minimize animation's item places: kwinrc
`[Effect-flamingo-windows] Icons` and `Apps`, written by the shell's bridge.

**Title bars on Plasma:** `~/.local/share/aurorae/themes/Flamingo-A` (or
`-B`), written by `tools/plasma-deco.py` (the installer, then the shell);
kwinrc `[org.kde.kdecoration2]` library `org.kde.kwin.aurorae.v2`, theme,
BorderSize None, BorderSizeAuto false, ButtonsOnLeft / ButtonsOnRight;
kdeglobals `[WM] activeFont` Adwaita Sans Bold 11. Kept in plasma.json and
put back by Uninstall, which removes the theme's folders. Needs KWin's
Aurorae engine, its own package since Plasma 6.3 (`installer/system.go`
pkgsPlasma: aurorae on Arch and Fedora, aurorae6 on openSUSE,
kwin-style-aurorae on Debian), installed with Flamingo Plasma. Done on this machine (2026-12-06: it was
Breeze).

**While developing on Plasma:** `tools/plasma-reload.sh` loads a changed
effect, script or the shell again in the running session (docs/plasma.md).
It needs `gdbus` (glib, already there with Plasma) and `kwriteconfig6`
(listed above); it writes kwinrc `[Effect-flamingo-overview] Live` (a folder
under `$XDG_RUNTIME_DIR`), which the uninstall deletes. Nothing to install.

### Flamingo Plasma: Quick Settings capture (2026-12-06)

- tools/lite-capture.py uses Spectacle (KDE's, usually installed with
  Plasma; else Flameshot or GNOME Screenshot) for the Screenshot and Screen
  Record buttons, and the desktop portal plus wl-copy (wl-clipboard, already
  in every core list) for the Color Picker. Nothing to install on this
  machine; an install script need not add Spectacle (Plasma's own).

## Flamingo Plasma's blur and rounded corners (2026-12-06, the blur 2026-12-07)

Two KWin C++ effects, built by the installer (`installer/kwinfx.go`, a stage
of Dependencies when Flamingo Plasma is chosen or installed): **Flamingo
Glass** (Flamingo's own, `kwin/native/flamingo-glass`, forked from KWin's
blur: Settings' Blur and Liquid Glass, and since 2026-12-16 the rounded
corners too, which were KDE-Rounded-Corners' before). A KWin C++ effect loads only in the KWin
version it was built for, so the installer records that version
(`~/.config/flamingo/plasma.json` "fx") and `flamingo update` builds them
again (asking for sudo) when KWin has changed or one is missing.

- Packages to build them: `installer/kwinfx.go` `pkgsKwinFxBuild` (Rounded
  Corners' README, Wayland; and for Flamingo Glass Qt's moc and rcc, KWin's,
  KDecoration3's, epoxy's and **Vulkan's headers**, which KWin's own headers
  include: Arch `vulkan-headers`, Fedora `vulkan-headers`, openSUSE
  `vulkan-devel`, Debian `libvulkan-dev`): pacman, dnf, zypper and apt
  lists. Debian and Ubuntu without `kwin-dev` are skipped with a warning.
- Flamingo Glass: `sh kwin/native/flamingo-glass/build.sh DIR` (no build
  system; EXTRA_INC names a folder with vulkan/vulkan_core.h if the package
  is missing), then `sudo install -Dm755 DIR/flamingo_glass.so
  $(qtpaths6 --query QT_INSTALL_PLUGINS)/kwin/effects/plugins/flamingo_glass.so`;
  the path goes in `~/.config/flamingo/kwinfx/flamingo_glass.manifest`.
- Flamingo Transition (2026-12-14; Flamingo's own,
  `kwin/native/flamingo-transition`, forked from KWin's screentransform: a
  picture of the screen held over a style's or a layout's change and faded
  into it, the D-Bus object `/org/flamingo/Transition` on `org.kde.KWin`):
  built and installed as Flamingo Glass (`build.sh DIR`, then
  `flamingo_transition.so` into the same plugin folder; `[Plugins]
  flamingo_transitionEnabled=true`). tools/kwin-effects-rebuild.sh (pacman's
  hook) rebuilds it with Glass. **On this machine: built (into /tmp, with
  Vulkan's headers fetched there: `vulkan-headers` is no longer installed)
  and tried in a private KWin, not installed**: `flamingo update` installs it
  (sudo). Until then a style's change and a layout's come without the fade.
  Also seen: Rounded Corners here was built for KWin 6.8.3 and KWin is
  6.8.4, so KWin does not load it (`flamingo update` rebuilds it).
- Flamingo Scroll (2026-12-23; Flamingo's own, `kwin/native/flamingo-scroll`):
  Super and the scroll wheel go through the windows (up and left the
  previous one, down and right the next), bound in KWin itself
  (`registerAxisShortcut`, Meta alone: KWin's zoom has Meta+Ctrl and its
  desktops Meta+Alt), which invokes kwin/scripts/flamingo-wm's
  FlamingoScrollPrevious / FlamingoScrollNext. Built and installed as
  Flamingo Glass (`build.sh DIR`, then `flamingo_scroll.so` into the same
  plugin folder; `[Plugins] flamingo_scrollEnabled=true`); the pacman hook
  rebuilds it with the others. **On this machine: built and tried in a
  private KWin (it loads; the shortcuts it invokes go through the
  windows); installed by hand here once, in a build that also hid the
  Scrolling layout's columns on other monitors (taken out: clicks still
  went to them)**: `flamingo update` installs it (sudo). A wheel turned for
  real has not been tried: a private KWin has no mouse to turn.
- KDE-Rounded-Corners, which Flamingo built before 2026-12-16: turned off
  (`kwin4_effect_shapecornersEnabled=false`) and, once Flamingo Glass is in
  place, its files removed (what its manifest lists, `sudo -n rm`). One
  installed by hand or from the AUR is only turned off. Each effect's
  files are kept in `~/.config/flamingo/kwinfx/ID.manifest`.
  Uninstall removes what the manifests list (`sudo -n rm`, else it says the
  command), Better Blur DX's from before included.
- kwinrc, kept in plasma.json for Uninstall: `[Plugins] blurEnabled=false`,
  `better_blur_dxEnabled=false`, `flamingo_glassEnabled=true`,
  `kwin4_effect_shapecornersEnabled=false`; once: `[Effect-flamingo_glass]`
  Radius 15, Saturation 140
  (Radius: every window's corners, square when maximized, tiled to an edge or
  fullscreen, as Flamingo Desktop's windows, parts/wm/windows.plm).
- The shell writes `[Effect-flamingo_glass]` Mode (0 none, 1 Blur, 2 Liquid
  Glass), Strength (1 to 15), Tint, TintColor and Curvature from Settings ›
  Appearance › Effect and its dialog (logic/litewin.luau), and the bridge
  calls `reconfigureEffect flamingo_glass` (tools/lite-windows.py).
- Also `Behind`, `WallFit` and `Wallpaper` (a number: a new
  `~/.cache/flamingo/lens.png` was made, which the effect reads itself), and
  `[Effect-flamingo-overview]` Glass, GlassTint and GlassTintAmount.
- On this machine (2026-12-07): Flamingo Glass built with Vulkan's headers
  from a copy in `.status/vk` (vulkan-headers is not installed) and installed
  by hand with pkexec into /usr/lib/qt6/plugins/kwin/effects/plugins; Better
  Blur DX was never built here.
- pacman's hook (2026-12-13): `installer.sh` (Plasma, pacman only) installs
  `/etc/pacman.d/hooks/90-flamingo-kwin-effects.hook` (tools/), root's own
  copy of tools/kwin-effects-rebuild.sh as
  `/usr/local/libexec/flamingo/kwin-effects-rebuild`, and
  `/etc/flamingo/kwin-effects.conf` (the user, their home, Flamingo's folder,
  the installer's work folder, the effects' manifests). After pacman
  installs or upgrades kwin, kdecoration or qt6-base, it builds Flamingo
  Glass and Flamingo Transition as the
  user, and root only copies the plugins made into Qt's plugin folder, when
  they say they are for the new KWin; never fails the transaction; log in
  `/var/log/flamingo-kwin-effects.log`. Kept current by `flamingo update`
  (kwinHookOutdated), removed by Uninstall. Commands an install script runs:
  `sudo install -D -o root -g root -m 755 tools/kwin-effects-rebuild.sh
  /usr/local/libexec/flamingo/kwin-effects-rebuild`, the same with 644 for
  the hook and the conf. dnf, zypper and apt have no hook yet. Not yet done
  on this machine (installer.sh --update does it).
- pacman's warning about untested KWin versions (2026-12-22): beside it,
  `installer.sh` installs `/etc/pacman.d/hooks/91-flamingo-kwin-tested.hook`
  (tools/), root's own copy of tools/kwin-tested.sh as
  `/usr/local/libexec/flamingo/kwin-tested-check` and of kwin.tested as
  `/etc/flamingo/kwin-tested`. Before pacman installs or upgrades kwin to a
  version whose feature release kwin.tested does not name, it prints a
  warning (and how to hold kwin back); it never fails the transaction. Kept
  current by `flamingo update`, so a Flamingo release that adds a Plasma
  release to kwin.tested quiets it; removed by Uninstall. Commands: `sudo
  install -D -o root -g root -m 755 tools/kwin-tested.sh
  /usr/local/libexec/flamingo/kwin-tested-check`, then 644 for kwin.tested
  → `/etc/flamingo/kwin-tested` and the hook. Other package managers: only
  the shell's notification after the fact (tools/auto-update.py
  kwintested). Not yet done on this machine (installer.sh --update does it).
- Every KWin update needs Flamingo Glass rebuilt: KWin refuses an effect
  built for another version ("was built for a different version of KWin",
  in the user journal) and Firefox and Zen are left fully see-through. Seen
  2026-12-13 (KWin 6.8.3 → 6.8.4); rebuilt into
  `~/.cache/flamingo/glass-build` and installed by hand. `flamingo update`
  should rebuild it whenever `pacman -Q kwin` differs from the version it was
  built for.

## Icon themes inherit Breeze (2026-12-07)

The icon themes the installer puts in place end their `Inherits` with
`breeze` (KDE's icon theme, installed with Plasma), so KDE's programs find
the icons Adwaita lacks (installer/steps.go stepIconInherits, on install and
every update): Adwair's index.theme files in ~/.local/share/icons are changed
in place; Adwaita's is the system's, so a copy with Breeze added goes in
~/.local/share/icons/Adwaita/index.theme (marked, written again from
/usr/share/icons/Adwaita on each update); Flamingo-Tinted (tools/icon-tint.py)
writes it itself. On this machine: Flamingo-Tinted and Adwair-dark changed by
hand the same way (Adwair already had it).

## GNOME's look for Firefox and Zen (2026-12-07)

Appearance › Style Applications gives Firefox rafaelmardojai/firefox-gnome-theme
and Zen Browser ClixTW/zen-gnome-theme, with the style's colours over them
(tools/adapt-apps.py Firefox, Zen):
- The themes are kept in `~/.local/share/flamingo/app-themes/` (until
  2026-12-07 `browser-themes/`, renamed by both on first use; the
  installer's stepAppThemes clones them for the browsers installed and
  pulls them on every `flamingo update`; adapt-apps.py clones one itself the
  first time it is wanted without it).
- Each profile gets a copy in `chrome/<theme>/` (copied again when the
  theme's commit changes; Flatpak browsers cannot read outside their
  folders), imported first by `chrome/userChrome.css` (and for Firefox
  `chrome/userContent.css`), then `chrome/flamingo-colors.css`: the themes'
  `--gnome-*` colour variables from the style (GNOME's own: the accent only).
- user.js lines, marked: Firefox's configuration/user.js
  (legacy stylesheets, SVG context properties, UI density 0, no dark private
  windows, rounded bottom corners); Zen's README (legacy stylesheets, SVG
  context properties, `zen.theme.content-element-separation` 0).
- Window transparency (2026-12-08): with Settings › Appearance › Effect on
  (Blur or Liquid Glass, Blur Windows on), `flamingo-colors.css` gives the
  window, header bar, tab bar, toolbar and sidebar colours Window Opacity's
  alpha and clears what is under them (the root; Firefox's toolbox, whose
  bars would otherwise be laid twice); web pages stay as they are. Zen's
  user.js gets `zen.widget.linux.transparency`. tools/gtk-extras.py runs
  `adapt-apps.py browsers` whenever the Effect changes; the browsers read it
  when they start.
- Firefox's and Zen's transparency flags (2026-12-13): Settings ›
  Appearance › Effect › Transparent Browsers (settings.conf `fx_websites`,
  off by default; only with the Effect on and Blur Windows). On: every
  profile's user.js gets `browser.tabs.allow_transparent_browser` true (and
  Zen's `zen.widget.linux.transparency` true and
  `zen.view.grey-out-inactive-windows` false); their frame and the website
  userstyles' backgrounds (Websites: base, mantle, crust) take Window
  Opacity, and the Window Effect is behind them as behind any see-through
  window. Off: both flags false, their colours opaque. Marked
  "(transparent browsers)"; written by `adapt-apps.py browsers`, which the
  toggle and every Effect change run; the browsers read it when they start.
  Replaces (2026-12-08 to 2026-12-13) flags always on with Flamingo Glass
  telling the browsers apart by window class (kwinrc `WebApps`, `Websites`,
  `WebAlpha`; the overview's `WebGlass`, `WebAlpha`) and laying the window
  colour or a solid backdrop behind them: taken out of the effect, the
  overview and the shell. Those kwinrc keys may stay in a user's kwinrc and
  are read by nothing. Needs Flamingo Glass built again and installed (§
  Flamingo Glass, `installer.sh --update` does it).
  Zen lays its own layer behind a see-through window (rgba(0, 0, 0, 0.4) in
  dark mode, its ZenGradientGenerator): its userChrome.css sets Zen's
  background variables to the theme's sidebar colour instead (2026-12-08).
- Turning the program (or the option) off removes the imports, the copy,
  the colours and the lines. The browsers read all of it when they start.

## More programs in Style Applications (2026-12-07)

tools/adapt-apps.py also adapts these (each only when installed; turning it
off puts back what it changed, from the state file):
- **Godot**: `editor_settings-*.tres` (~/.config/godot, and the Flatpak's):
  theme preset Custom, base colour the style's window, accent the style's.
- **Unity Editor**: the editor's prefs UserSkin (dark or light;
  `~/.local/share/unity3d/prefs`, and with the Flatpak Hub
  `~/.var/app/com.unity.UnityHub/data/unity3d/prefs`; written after Unity's
  first run), and in each project Unity Hub lists (Hub 3's `hub.db`
  projects table, read only, or the older `projects-v1.json`; in
  `~/.config/UnityHub` or the Flatpak's `config/unityhub`) or the editor's
  last and recent projects, `Assets/Editor/Flamingo/StyleSheets/Extensions/common.uss`
  setting the editor's `--unity-colors-*` variables (Unity adds any
  `Editor/…/StyleSheets/Extensions/common.uss` to its own style). It is
  written into the project's folder, so a project in git sees it: ignore
  `Assets/Editor/Flamingo*` there if it should not be committed. A sheet
  there without Flamingo's mark is left alone. Not tested: no Unity here.
- **VS Code / VSCodium** (Code, VSCodium, Code - OSS, Cursor, and the
  Flatpaks): settings.json `workbench.colorTheme` (Default Dark/Light Modern)
  and `workbench.colorCustomizations` (the style's colours and terminal
  palette), edited as JSONC: the user's comments and other keys stay.
- **Audacity 4**: `~/.config/Audacity/Audacity4.conf` (or `.ini`, as the
  Flatpak's `~/.var/app/org.audacityteam.Audacity/config/Audacity/Audacity4.ini`) [ui]
  `application\themes` (its theme's colours), `currentThemeCode`,
  `followSystemTheme=false`.
- **Tenacity** (1.3): its Custom theme, `Theme/ImageCache.png` in
  `~/.config/tenacity` (or the Flatpak's), recoloured from Tenacity 1.3.5's
  Audacium Dark Blue or Light Blue (`tools/data/tenacity/`), and tenacity.cfg
  [GUI] Theme=custom. A picture that was there is kept as
  `ImageCache.png.before-flamingo` and put back. Tenacity 1.4's theme
  packages are another format: not done. Not tested: no Tenacity here.
- **Discord**: Midnight 2 (refact0r/midnight-discord, which
  MoriitoDev/midnight-discord-releases mirrors at its older 1.4) with the
  style's colours and the owner's options (their catppuccin mocha flavour:
  Midnight's own window controls, DMs icon and DMs background off; the
  accent in Midnight's purple), its `build/midnight.css` inlined from
  Flamingo's copy (else imported from its site), as
  `flamingo-midnight.theme.css` in each client mod's
  themes folder (Vesktop, Vencord, Equicord, Equibop: enabled in their
  settings.json; BetterDiscord: themes.json). **Plain Discord loads no
  themes**: with no mod it does nothing.
  **Discord Phoenix with Sunbird** (`$XDG_DATA_HOME/discord-phoenix/sunbird`,
  or `$LIBDISCORD_DATA_DIR/sunbird`): Midnight's own Sunbird port
  (`phoenix/midnight.theme.css` in the same repository) as
  `themes/flamingo-midnight.theme.css`, its colour parameters' defaults and
  its written-out red, green, yellow and accent set to the style's, made
  `active` in `themes.json` (the theme picked before comes back on Off), and
  its Figtree fonts copied into `themes/fonts/` where missing. Sunbird shows
  it while its **desktop-themes** plugin is on, which Flamingo leaves to the
  owner, and reloads it live when the style changes. A copy of Midnight from
  before its port is fetched again. Not run in a real Phoenix here.
- **Steam**: tkashkin/adwaita-for-steam's own installer (`install.py -c
  flamingo -s dark|light -a ACCENT -t default flatpak`), with a colour theme
  written into Flamingo's copy (`adwaita/colorthemes/flamingo`); run again
  only when the colours or the theme's commit change, or when Steam's files
  no longer have it (an update of Steam: `adapt-apps.py mend`, every hour;
  seen when Steam next starts). Off runs `install.py --uninstall`. Steam as
  it is built since December 2026 (no `css/library.css`) needs its 5.0, now
  on the main branch (its `beta` branch, `app-themes/adwaita-for-steam-5`,
  was deleted upstream; that copy is removed once the main one has 5.0).
  `app-themes/adwaita-for-steam` is brought up to date by adapt-apps.py
  (fetched and reset once a week, and at once when a Steam needs 5.0 that
  it lacks), not by `flamingo update`'s pull. Flamingo's own CSS on top of
  it (`--custom-css`, `app-themes/steam-custom.css`): a game's page keeps
  the game's icon.
- **Heroic**: `flamingo-themes/flamingo.css` in its config folder,
  `config.json` defaultSettings.customThemesPath and `store/config.json`
  theme.
- **OBS Studio**: `themes/Flamingo.ovt` (a Yami / Yami Light variant with
  the style's greys and accent), chosen in user.ini (or global.ini)
  [Appearance] Theme.
- **Obsidian**: birneee/obsidian-adwaita-theme copied into each vault
  obsidian.json lists (`.obsidian/themes/Adwaita`), the snippet
  `flamingo-colors.css`, appearance.json (cssTheme, light/dark, snippet).
- **Spotify**: Ziro from spicetify/spicetify-themes (sparse clone of that
  folder) copied to `~/.config/spicetify/Themes/Ziro` with a `[flamingo]`
  colour scheme, then `spicetify config current_theme Ziro color_scheme
  flamingo` and `spicetify apply`. **Needs Spicetify** (`spicetify` on PATH
  or ~/.spicetify); without it nothing happens. Spicetify restarts Spotify.
  Flatpak Spotify needs Spicetify's `spotify_path`/`prefs_path` pointed at
  the Flatpak (Spicetify's docs) and write access to its files.
- **DaVinci Resolve** (and Fusion Studio): its skin, `Fusion.fuskin`
  (/opt/resolve/libs/Fusion/Skins, the older /opt/resolve/Fusion/Skins and
  /opt/resolve/Skins, /home/resolve/…, /opt/BlackmagicDesign/Fusion*/Skins,
  and the Flatpak's ~/.var/app/com.blackmagic.Resolve/data/libs/Fusion/Skins,
  where its launcher unpacks Resolve), a zip of Fusion.skin, Neutral.skin and
  Tablet.skin (Lua; colours as `{ r, g, b[, a] }`, named and reused) and
  about 7200 PNGs. adapt-apps.py keeps Resolve's own in
  `~/.local/share/flamingo/resolve/` (again whenever the installed one is not
  Flamingo's, marked by the zip's comment: after a Resolve update) and
  writes a recoloured copy in its place (about 20 s):
  - greys: Fusion.skin's window grey (PenguinGray) → the style's window
    colour, its text grey (SmokeGray) → the style's text at 80 %, white →
    the style's text; darker greys (wells, borders) towards black, on a light
    style a little darker than the window;
  - Fusion's coral red (CoralRed, HalfCoralRed; in the pictures, every
    pixel of its hue) → the accent, as much lighter, darker and less vivid;
  - the pictures named Blue… (selected check boxes, radio buttons) → the
    accent, their main blue the accent itself;
  - other colours (tool categories, warnings, errors) and the colour
    wheels, checkers and histograms stay.
  The /opt file is root's: the installer's stepResolveSkin `sudo chown $UID`
  it (on install and every update that finds it root's again, which asks
  for sudo); the Flatpak's is the user's already. Off puts Resolve's back.
  Resolve reads it when it starts. Checked against the real skin (Resolve
  21's, from the Flatpak) with pictures of its buttons; not yet looked at in
  Resolve itself.

The installer's stepAppThemes clones midnight-discord,
adwaita-for-steam, obsidian-adwaita-theme and spicetify-themes (Ziro only)
next to the browser themes for the programs installed, and pulls them on
each update. On this machine: Discord (no mod), Steam, Heroic (never run:
no config yet), OBS, Obsidian, Spotify (Flatpak, no Spicetify) installed.

## Websites in Style Applications (2026-12-07)

Appearance › Style Applications › Websites gives sites Catppuccin's
userstyles (github.com/catppuccin/userstyles, 136 sites) in the style's
colours, in Firefox and Zen without an extension:
- The repository is kept in `~/.local/share/flamingo/app-themes/catppuccin-userstyles`
  (stepAppThemes clones it where Firefox or Zen is installed, pulls it on
  every update; `adapt-apps.py update`, which the shell runs a minute after
  it starts and then daily, pulls it when a week old and applies it again if
  it changed).
- They are LESS: compiled by tools/userstyles.cjs with the `less` package
  in `~/.local/share/flamingo/node` (`npm install --prefix … less@4`, by
  stepAppThemes or by adapt-apps.py the first time). Needs **Node.js and
  npm** (pkgsExtra: nodejs npm; Fedora nodejs-npm; openSUSE
  nodejs-default npm-default).
- Catppuccin's library is copied with the style's palette in the flavour
  used (mocha, latte on a light style): the layers as Catppuccin spaces them
  from base to text, the colours from the style's hues, the accent as
  `@flamingo-accent` (in every flavour, for styles that read the inverse
  one); the `-filter` values (CSS filters that tint icons) worked out for
  each colour (a search, as Barrett Sonntag's solver). Every style's options
  keep their defaults; its imports of Catppuccin's palettes from the web are
  left out.
- The result (about 7 MB, each site's rules under its `@-moz-document`) is
  written to `~/.local/share/flamingo/websites/flamingo-websites.css` and
  copied to each profile's `chrome/`, imported by `chrome/userContent.css`;
  user.js gets `toolkit.legacyUserProfileCustomizations.stylesheets` (its own
  marked line). Compiled again only when the colours or the styles change
  (about 7 s). The browsers read it when they start. Off takes it all out.
- YouTube gets RaitaroH's YouTube DeepDark (Material) in place of
  Catppuccin's: cloned to `app-themes/youtube-deepdark` (stepAppThemes,
  pulled with Catppuccin's), compiled with the `stylus` package (installed
  beside `less`), its Custom preset in the style's colours (main colour the
  accent, backgrounds base / a step up / surface0, text and subtext0), the
  owner's rules for the header bar, side bar and video description after it.
- Every declaration is made `!important` (not in @keyframes, @font-face,
  @page, @property): userContent.css is a user stylesheet, which loses to a
  site's own CSS otherwise (Stylus puts styles in as the site's).
- A palette theme's own colours named as Catppuccin's (Rosewater …
  Lavender) are used as they are.
- Amazon (tools/amazon.py, 2027-01-01), Flamingo's own: its style sheets
  take their colours from variables (`--aok-sfs-color-…`, and short hashed
  ones, `--__dCh…`), set here by what each is for; what is painted without
  them (the bars, menus, footer, check boxes) has rules of its own. The
  hashed names may change when Amazon changes its sheets: then parts go back
  to its own colours, and the names are read again from its CSS (a use of
  one carries the light colour it stands for). Seen on the home page, the
  search results and the "continue shopping" page, signed out; the product
  pages, the cart, the account and the open menus have not been looked at.
- eBay (tools/ebay.py, 2027-01-01), Flamingo's own, the same way: its design
  system's variables (Skin: `--color-background-primary`…), and rules for
  the header, the footer and Daily Deals, which do not use them. A seller's
  description is a frame from ebaydesc.com: kept a white sheet. Seen on the
  home page, a search, Daily Deals and an item's page, signed out.
- Keepa (tools/keepa.py, 2027-01-01), Flamingo's own: keepa.com by its
  variables; its add-on's box in Amazon's pages (a frame of
  keepa.com/keepaBox.html, `html[data-page="box"]`) turned as a whole, since
  what is in it is only sent inside Amazon: inverted, its hues turned back,
  and blended on the style's background. Tried on a copy of the box made
  from a picture of it, not on the add-on's own.
- Self-hosted apps (tools/selfhosted.py, 2027-01-01) have no address of
  their own to match: theme.park's styles for the apps it has one for
  (Radarr, Sonarr, Jellyfin, qBittorrent…), Catppuccin's for those it only
  ties to an example's address (Syncthing, SearXNG, Vikunja…) and Flamingo's
  own (JetKVM). Each is written for every home-network address (private
  addresses, names without a dot, .local, .lan, .home, .internal, .home.arpa,
  .ts.net) inside `@scope (html:has(MARK))`, MARK being a `<meta>` or
  `<link>` only that app's page has, so it styles nothing else. Needs Firefox
  146 (@scope). In it a selector does not match the root itself (`:root`,
  `html`, `.dark`): each rule gets a second one with `:where(:scope)`.
- **Find Self-Hosted Apps in Browser History** (the first row under Websites,
  settings.conf `websites_history`, off unless turned on) adds the addresses
  outside a home network, and shows where each app was found. places.sqlite
  is read in place, read only; only the addresses of pages titled as an app
  (or named for it: jellyfin.example.com) are kept, in the style sheet alone,
  worked out again each time it is written: history cleared is forgotten.
- Stylus and Tampermonkey are not used: their styles live in the
  extension's own database, which nothing outside the browser can write.
  Chromium browsers would need them (by hand): not done.

## Plasma's lock screen in Flamingo's look (2026-12-07)

tools/plasma-lock.py copies kwin/lockscreen/org.flamingo.lockscreen to
`~/.local/share/plasma/shells/org.flamingo.lockscreen` and sets
`plasmashellrc [Shell] ShellPackage=org.flamingo.lockscreen` (the old value
kept in ~/.config/flamingo/plasma-lock.json; `plasma-lock.py remove` puts it
back, which Uninstall runs). Its Style.qml and background.jpg are written
again on each style or wallpaper change (logic/greeter.luau). Only under
Flamingo Plasma (plasma.json, and kscreenlocker_greet installed). On this
machine: installed 2026-12-07.


## The shell started again when it ends (2026-12-07)

tools/flamingo-lite.sh `start` (the autostart entry, `restart`,
tools/plasma-reload.sh) is now a watcher: it runs the shell and starts it
again a second after it ends without being asked to (killed, crashed); five
ends within a minute and it stops trying. `stop`, `restart` and the session's
end stop the watcher first. Its pid is in $XDG_RUNTIME_DIR/flamingo-lite.pid,
the shell's in flamingo-lite.child.

## The taskbar's start button (2026-12-07)

The distribution's logo is found from /etc/os-release (LOGO, its -symbolic
form first, then distributor-logo-ID) before the icon theme's start-here
(Adwaita's is GNOME's), in the icon themes and then the unthemed icons
(/usr/share/icons/NAME.svg, as CachyOS installs cachyos.svg; tools/icon-path.py),
and drawn in the accent colour. Settings › Appearance › Advanced Layout
Settings › Icon › Custom… takes a picture (the portal's file chooser),
copied to ~/.config/flamingo/start-icon-*.EXT (settings.conf
menu_button_icon=custom, menu_button_icon_path).

## Ctrl+Shift+Esc, Settings brought forward, Steam games on Plasma, folder tint (2026-12-07)

- **The system monitor on Ctrl+Shift+Esc**, every edition, opens
  `tools/system-monitor.sh`: Resources (its own package's `resources`, else
  the Flatpak `net.nokyan.Resources`), else Mission Center, GNOME's or
  Plasma's monitor. The installer installs Flatpak (§1) and Resources from
  Flathub for the user (no password; done again by `flamingo update` only
  when it is missing). Not done on this machine (the installer is not run
  from here).
  - Flamingo Desktop: keys.conf `bind Ctrl+Shift+Escape system_monitor`
    (`# flamingo-system-monitor`, added once by `tools/keys-conf.py sync`,
    which the installer runs; a key of the user's own there stays theirs),
    the event in `parts/wm/state.plm`. Settings › Keyboard › Keyboard
    Shortcuts › System › Show the system monitor.
  - Flamingo Plasma: kwin/scripts/flamingo-wm's `FlamingoSystemMonitor`
    (Ctrl+Shift+Esc, given by `tools/plasma-shortcuts.py apply`), which asks
    the shell's bridge (`tools/lite-windows.py` SystemMonitor).
  - Flamingo Lite on another compositor: a key is the compositor's own; the
    installer says the line to add (Hyprland `bind = CTRL SHIFT, Escape,
    exec, sh ~/…/tools/system-monitor.sh`, Sway `bindsym`, niri `spawn`).
- **Flamingo Settings brought forward** when started again (its .desktop
  file, `flamingo settings`, Quick Settings' button on Plasma):
  `tools/open-settings.py` raises the open one, through pleamar-wm or, on
  Plasma, a KWin script (its window to the current workspace, unminimized,
  activated). `flamingo settings` goes through it too.
- **Steam games in Flamingo Plasma's dock and taskbar**: `tools/lite-windows.py`
  finds a window's .desktop file as mainline's logic/wm.luau does (Steam's
  shortcut by `rungameid/<id>`, names without spaces, the Exec's program),
  names a Steam game with no shortcut from its library's
  `appmanifest_<id>.acf`, and asks `tools/window-icon.py` for an icon when the
  one found is generic or missing (Steam's `steam_icon_<id>`, its library
  cache). The .desktop files are read again (at most every 30 s) when a
  program has none.
- **Tint Icons recolours folders entirely** (`tools/icon-tint.py`): the icon
  theme's folder icons (`folder*`, `inode-directory`, `user-home`,
  `user-desktop`; not the symbolic ones) go in Flamingo-Tinted's
  `256x256/places`, every colour turned to the accent's hue and kept as far
  from it as from the folder's own back colour. **Always** (2026-12-07, the
  owner's choice): Flamingo-Tinted is the icon theme whether Tint Icons is on
  or not; off, it holds the folders alone. Settings makes it once when it
  opens (`icon-tint.py ensure`) and again for each accent and style; choosing
  an icon theme makes it from that one (tools/theme-assets.py);
  `icon-tint.py remove` puts the chosen theme back with nothing recoloured.

## cool-retro-term, Limine, Unity's UI Toolkit windows (2026-12-07)

- **cool-retro-term** (Style Applications): its current profile's
  background, phosphor (the accent) and frame colours, in its Qt
  LocalStorage database (`~/.local/share/cool-retro-term/…/QML/OfflineStorage/Databases/*.sqlite`,
  settings `_CURRENT_PROFILE`). It writes its settings back as it quits, so
  a style change reaches it when it is closed. Not tested: not installed here.
- **Limine** (Style Applications): the boot menu's colours (`term_palette`,
  `term_palette_bright`, `term_background`/`_bright`, `term_foreground`/`_bright`,
  `interface_branding_colour`, `interface_help_colour`, `backdrop`) as one
  block of global options in every limine.conf (ESP or /boot), and its
  `wallpaper` lines taken out (2026-12-18: the style's darkest colour
  behind it, the accent for the help's keys). Root's file:
  - `sudo install -D -o root -g root -m 755 tools/limine-theme.py /usr/local/libexec/flamingo-limine-theme`
  - `sudo install -D -o root -g root -m 644 tools/org.flamingo.limine-theme.policy /usr/share/polkit-1/actions/org.flamingo.limine-theme.policy`
    (polkit: the active user runs it through pkexec without a password)
  - installer/steps.go stepLimineTheme, only where Limine is installed
    (`limine`, `limine-entry-tool`, `limine-update` or /usr/share/limine);
    again when either file changed. adapt-apps.py runs it only when the
    colours changed. What the file said is kept in
    /var/lib/flamingo/limine-theme.json and put back when the option is off.
  - A config whose hash is enrolled in Limine's EFI program is enrolled
    again (`limine enroll-config`); with Secure Boot on, or without
    `limine`/`b2sum`, it is left alone (Limine would stop at boot).
  - A tool that writes limine.conf again (CachyOS's limine-entry-tool) may
    drop the block; the next style change writes it again.
  - Not done on this machine: Limine is not installed here.
- **Unity Editor**: also `Assets/Editor/Flamingo/FlamingoTheme.cs` in each
  project, an editor script that adds Flamingo's sheet to every editor
  window's UI Toolkit panel (Unity 6's Hierarchy is UI Toolkit: the
  editor's own style sheet extensions do not reach it). Removed with the
  sheet.

## Custom accent, tiling border on Plasma, Settings' window buttons (2026-12-07)

- **Custom accent color** (Settings › Appearance › Accent Color, the last
  swatch; Flamingo's own, GNOME has none): a dialog of hue, saturation,
  lightness and a hex code. `tools/theme.py apply ID ACCENT` takes a colour
  (`#rrggbb`) in ACCENT: theme.json gets `accent_custom`. With GNOME's
  styles: `~/.config/gtk-4.0/flamingo-theme.css` sets libadwaita's
  `--accent-bg-color` (libadwaita works out the rest), GTK 3 and Qt take
  it, gsettings accent-color the nearest of GNOME's nine; the shell's
  palette `acc.*` facts (logic/prefs.luau acc_facts: the colour as text by
  OKLab, as libadwaita). With a palette theme: its accent. It stays through
  a change of style or theme until a named accent is chosen. The login
  screen, Plasma's lock screen, Tint Icons and Style Applications read it
  from theme.json. Nothing outside Flamingo's folder.
- **Jelly Mode on Plasma** (Settings › Appearance › More): kwinrc
  [Plugins] wobblywindowsEnabled and [Effect-wobblywindows] WobblynessLevel,
  ResizeWobble, and Flamingo=true (the uninstaller's mark, KWin does not read
  it), written by the shell once the switch is used, the effect
  loaded or unloaded at once (tools/lite-windows.py); the uninstaller deletes
  them. Desktop Cube writes nothing outside settings.conf.
- **Focused Window Border on Plasma** (Settings › Multitasking › Tiling):
  Flamingo Glass draws it (kwinrc [Effect-flamingo_glass] OutlineWidth,
  OutlineColor), written by the shell (logic/litewin.luau) while Tiling is
  on, 0 otherwise.
- **The pointer's theme and size on Plasma** (Settings › Appearance › Theme ›
  Cursor; Accessibility › Cursor Size; the installer's cursor question):
  `tools/cursor-theme.py plasma THEME` / `size N` write kcminputrc [Mouse]
  cursorTheme / cursorSize with `kwriteconfig6` and tell KWin
  (KGlobalSettings notifyChange 5). Not `plasma-apply-cursortheme`: it does
  not look in ~/.local/share/icons and refuses themes marked Hidden (Adwaita).
- **Notification Badges** (settings.conf `dock_badges`, on): programs' own
  counts come from com.canonical.Unity.LauncherEntry on the session bus
  (tools/launcher-badges.py, python-gobject; it takes the name
  com.canonical.Unity when nobody has it).
- **Test Microphone** (Settings › Sound): `parec` and `paplay`
  (libpulse / pulseaudio-utils, already listed).
- **Tint Icons on Plasma**: the dock and taskbar find their icons again on
  `icons.reload`; tools/icon-tint.py tells KDE (KIconLoader iconChanged,
  KGlobalSettings IconChanged) and removes `~/.cache/icon-cache.kcache`.

## Switch Automatically, Random wallpaper, Big Picture, tiling motion on Plasma (2026-12-07)

- **Appearance › Style › Switch Automatically** (settings.conf `auto_style`,
  the shell's `ui.autostyle`; logic/autostyle.luau): light by day, dark from
  sunset to sunrise (tools/sun.py, as Night Light), switched as Quick
  Settings' Dark Style does, when the day turns and once at login.
- **Appearance › Background › Select Random on Login** (settings.conf
  `wall_random`): tools/random-wall.py, run by logic/prefs.luau before the
  wallpaper is read, once a login (a mark in `$XDG_RUNTIME_DIR`): another of
  the wallpapers Settings lists becomes picture-uri and picture-uri-dark.
- **Steam's Big Picture mode** (Style Applications › Steam), where Decky
  Loader is installed (`~/homebrew`): `~/homebrew/themes/Flamingo/`
  (theme.json, shared.css: the gamepad UI's `--gpSystem*`/`--gpColor-*`
  variables in the style's colours) for CSS Loader, which lists it; it is
  turned on there. Removed when the option is off. Not tested: no Decky here.
- **Tiling on Plasma**: kwin/effects/flamingo-windows animates a window the
  tiling layout moves or resizes, 250 ms, while kwinrc
  [Effect-flamingo-windows] Tiling is true (the shell writes it with
  Quick Settings › Tiling).
- Appearance's wording: "Adapt to Style Colors", the Styles section (icons,
  cursors, sounds…), the login screen's styles.

## Media card, glass surfaces, Zen Internet (2026-12-07)

- **Quick Settings' media card** (redesigned): `tools/media-watch.py`
  (python3 with gi; started by logic/qsmore.luau, ended with the shell)
  watches the MPRIS players over D-Bus: the card shows only when a player
  has a title (Spotify open and stopped hid nothing before), and a cover on
  the web (Spotify's https ones, which pleamar's media service does not
  draw) is fetched once into `~/.cache/flamingo/media-art/` (the newest 64
  kept). The cover is 80 px now (at 64 the buttons ran into the artist).
  Nothing to install.
- **GTK's surfaces over the window** (tools/gtk-extras.py, Window Effect on):
  cards and boxed lists half as see-through as the window's background
  (fx_alpha 0.70 → 0.85); popovers, menus and the dialogs inside a window
  opaque (2026-12-16: nothing blurs the window behind them).
- **Zen Internet** (sameerasw/zeninternet): in Zen's profiles the Websites
  styles' page backgrounds (Catppuccin's base, mantle and crust, in
  `background`, `background-color` and the sites' own background variables)
  go through `--flamingo-zi-*` variables that turn transparent while the
  extension's `<style id="zeninternet-styles">` holds something, so the
  page it makes see-through is not covered again by these user styles.
  Firefox's profiles keep the plain file.
- **Qt windows' backgrounds** (tools/gtk-extras.py, Window Effect on): Darkly
  makes a window see-through only when the colour scheme's window colour has
  an alpha, so kdeglobals `[Colors:Window]` and `[Colors:View]`
  BackgroundNormal get one (`r,g,b,a`, the window's opacity) while the
  effect is on, and lose it when it is off. Windows already open keep how
  they were made: restart them.
- **Screenshots on Flamingo Plasma** (tools/screenshot.py): KWin's
  ScreenShot2 over D-Bus (python3-gobject and Pillow, already required), a
  temporary KWin script in `$XDG_RUNTIME_DIR/flamingo-shot-PID.js` (removed
  after), and Print, Shift+Print, Alt+Print and Meta+Shift+S taken from
  Spectacle by the bridge (kept in `~/.config/flamingo/plasma-keys.json` like
  the others, given back by Uninstall; Meta+Shift+S is added to Print's
  action once, noted in `~/.config/flamingo/plasma-keys-added.json`, so a
  user who takes it off keeps it off; done here 2026-12-08). Nothing to install.
- **Screen recording on Flamingo Plasma** (tools/screenrec.py): the desktop
  portal (xdg-desktop-portal-kde, Plasma's), GStreamer with
  `gst-plugin-pipewire` (pipewiresrc), `gst-plugins-ugly` (x264enc) or
  `gst-plugins-bad` (vah264enc), and `gst-plugins-good` (pulsesrc,
  matroskamux), ffmpeg for the end: installer/system.go `pkgsPlasmaRecord`
  (pacman, dnf, zypper, apt; Fedora's encoder is OpenH264), installed with
  Flamingo Plasma. All there on this machine already. Its restore token in
  `~/.cache/flamingo/screenrec/restore-token`.
- **All Displays in the screen-share dialog** (tools/share-stitch.py, run by
  tools/share-portal.py, 2026-12-18): GStreamer's `pipewiresrc`,
  `compositor` (gst-plugins-base), `videoscale` and `pipewiresink` through
  PyGObject, and `pw-dump` (pipewire) to find its node: the same packages
  as Screen recording above (`pkgsPlasmaRecord`). Nothing more to install;
  all there on this machine.
- **A shared window's sound alone** (tools/share-audio.py, run by
  tools/share-portal.py while a window is shared, 2026-12-19): `pw-dump`,
  `pw-cli` and `pw-metadata`, PipeWire's own tools (Arch `pipewire`, Debian
  and Ubuntu `pipewire-bin`, Fedora `pipewire-utils`, openSUSE `pipewire-tools`),
  and WirePlumber to follow `target.object`. Nothing to install or set up;
  there on this machine. While it runs, a silent virtual source, "Screen
  Share (Exclusive Audio)", is listed among the inputs; it goes when the
  share ends. Its log: `$XDG_RUNTIME_DIR/flamingo-share-audio.log`.

## Default file manager and file dialogs (2026-12-08)

Settings › Apps › Default Apps › Files (tools/apps-panel.py `files`): the
default for `inode/directory`, and the desktop's file dialogs with it:
`~/.config/xdg-desktop-portal/kde-portals.conf` and `pleamar-portals.conf`
(copied from the system's the first time, only the
`org.freedesktop.impl.portal.FileChooser` line changed, marked) name the
file manager's own portal backend where there is one (Dolphin: kde;
Nautilus: gnome; Tuck: tuck; Sonda: sonda; one named in the app's id),
GTK's as the fallback; with a Flamingo Files whose
flamingofiles.portal names AppChooser (after 0.2.9) an
`org.freedesktop.impl.portal.AppChooser=flamingofiles;` line too, so the
Open With dialog is its GNOME-style one instead of Plasma's (2026-12-18); `systemctl --user try-restart xdg-desktop-portal`
so it reads it. Nothing written on this machine until a file manager is
picked there.


## Kvantum, Flamingo's Qt style (2026-12-08)

- Package `kvantum` (Arch, Fedora), `kvantum-qt6` (openSUSE),
  `qt6-style-kvantum` (Debian, Ubuntu), in `pkgsCore` for every edition.
  The installer's Darkly question and step are gone.
- The theme: `tools/adapt-apps.py kvantum` writes `~/.config/Kvantum/Flamingo/`
  (KvLibadwaita from `themes/kvlibadwaita/`, recoloured from the style;
  translucent windows at Window Opacity when Blur Windows is on, the
  panes and lists half as opaque) and `~/.config/Kvantum/kvantum.kvconfig`
  [General] theme=Flamingo. Not an Style Applications entry: written on
  every style and Effect change by `tools/gtk-extras.py`.
- The installer's Dependencies › "Qt's style" (`stepQtStyle`, also on
  updates): writes the theme, sets kdeglobals [KDE] widgetStyle=kvantum
  unless the user chose another style (it replaces none, Breeze, Fusion or
  Darkly), `QT_STYLE_OVERRIDE=kvantum` in
  `~/.config/environment.d/90-flamingo-qt.conf` and pleamar-wm's
  `~/.config/uwsm/env-pleamar` (replacing Flamingo's old Darkly line).
- Flatpak's Qt programs: the same step installs Flathub's
  `org.kde.KStyle.Kvantum//<branch>` (--user) for each `org.kde.Platform`
  6.x runtime installed and runs `flatpak override --user
  --filesystem=xdg-config/Kvantum:ro --env=QT_STYLE_OVERRIDE=kvantum`.
  Done here by hand (6.10); Prism Launcher shows the theme and the glass.
- X11 programs stay opaque: Qt's xcb platform creates the window (24-bit,
  no alpha) before Kvantum can ask for translucency, which it gets on
  Wayland. Dolphin Emulator forces xcb (Main.cpp: games do not launch on
  Wayland), so its window is opaque (checked: depth 24).
- Darkly's settings Flamingo changed (`replaced-darklyrc.json`) are put
  back by `tools/gtk-extras.py`.
- Checked over a red window: Dolphin's view and a plain Qt program's
  panes and lists show it; a QTextEdit (qdbusviewer's log) stayed opaque.
- This machine: Kvantum installed, widgetStyle=kvantum, the theme written.

## Spotify: Spicetify set up by Style Applications (2026-12-08)

- Missing Spicetify: its latest GitHub release (linux-amd64/arm64) is
  unpacked into `~/.spicetify`, as its install.sh does.
- `spicetify config spotify_path … prefs_path …`: the Flatpak's active
  deployment (`…/com.spotify.Client/…/active/files/extra/share/spotify`,
  prefs in `~/.var/app/com.spotify.Client/config/spotify/prefs`) or a
  package's (`/opt/spotify`, `/usr/share/spotify`…).
- Write access (Spicetify's docs: `chmod -R a+wr` on Spotify's folder):
  asked with pkexec only when Spotify is turned on in Settings › Appearance
  › Style Applications; a style change never asks. A Flatpak update makes a
  new deployment without it: turning the option on again asks again, and
  Spicetify is applied again when Spotify's files changed.
- While the option is on, Spotify's updates are held back: a system
  Flatpak masked (`flatpak mask --system com.spotify.Client`, in the same
  pkexec as the chmod), a user one masked without a password, a package's
  by `spicetify spotify-updates block`. Turned off in Settings: unmasked
  (pkexec for a system one) or unblocked.
- Spicetify Marketplace: its latest `marketplace.zip` unpacked into
  `~/.config/spicetify/CustomApps/marketplace` and added to `custom_apps`
  (removed from it when the option is turned off); Ziro stays the theme.
- This machine: Spicetify 2.46.7 was there; its paths were corrected (the
  prefs pointed at the non-Flatpak file); Spotify's folder is not writable
  since its update of 2026-11-28 until the option is turned on again.

## Terminals' backgrounds follow Window Opacity (2026-12-08)

- Style Applications writes each terminal's own background opacity in what
  it already writes: opaque, or Window Opacity when Settings' Effect makes
  windows see-through (Blur or Liquid Glass with Blur Windows on); the
  compositor's glass shows behind. Alacritty `[window] opacity` (the main
  file's own `opacity` line is commented out meanwhile, given back by
  Revert), Kitty `background_opacity`, Foot `alpha`, Ghostty
  `background-opacity`, WezTerm `window_background_opacity`, Konsole's and
  QTerminal's scheme `Opacity` (QTerminal's `TerminalTransparency` too),
  GNOME Terminal and Tilix's profile transparency, Ptyxis' profile
  `opacity`, Xfce Terminal's background mode and darkness, Terminator's
  `background_type`/`background_darkness`, Black Box's `opacity`. Applied
  again with the browsers when the Effect changes (`adapt-apps.py
  browsers`). Not Rio, Warp, XTerm, URxvt or cool-retro-term.
- Spotify: Spicetify applies with `--no-restart` unless Spotify is open, so
  a style change no longer opens it.

## GNOME Calendar and GNOME Weather (2026-12-08)

The date menu opens GNOME Calendar on an event (`gnome-calendar --uuid`,
logic/today.luau) and takes its weather place from GNOME Weather. The
installer's step `stepGnomeApps` leaves each as it is when installed (its
own package or the Flatpak) and otherwise installs it from Flathub for the
user: `flatpak install --user --noninteractive -y flathub org.gnome.Calendar
org.gnome.Weather`. On this machine both are Flatpaks already (done).
GNOME Online Accounts (§1) is not installed here yet: `sudo pacman -S
gnome-online-accounts` (the user's to run).


## The first start, off-screen (2026-12-11)

At the end of a fresh install (not on `flamingo update`), `stepWarmup` starts
each installed shell once with nothing on screen, for 45 seconds, so the first
login does not wait for what a first start makes and keeps: the graphics
driver's compiled shaders (Mesa's shader cache), pleamar's font cache, the
recoloured wallpaper and its video copy, icon look-ups and Settings'
thumbnails. In a folder of its own (`~/.cache/flamingo-install/warmup`: the
user's session.conf and keys.conf copied, an empty autostart):

    PLEAMAR_CONFIG=$W PLEAMAR_WM_CONFIG=$W/session.conf PLEAMAR_WM_AUTOSTART=$W/autostart \
      pleamar-wm headless --seconds 45          # $W/wm -> the Flamingo folder (Desktop)
    # Plasma and Lite: the autostart line `pleamar --scene …/lite.plm --no-hud`

pleamar keeps no compiled scene, so the scene's own compile (about 4 s for
Flamingo Desktop with two monitor copies, pleamar 0.8.11) is still at every
login. A failed run is a warning. Not yet run by an install on this machine.


## Super+M hides every window (2026-12-12)

keys.conf (Flamingo Desktop): `bind Super+m minimize_all`, in
tools/keys-flamingo.conf for a new install and added once by
`tools/keys-conf.py sync` (the installer's keys step, again on each update)
under a `# flamingo-minimize-all` marker; a Super+m of the user's own stays.

    python3 tools/keys-conf.py sync

Flamingo Plasma: kwin/scripts/flamingo-wm's `FlamingoMinimizeAll` (Meta+M),
given its key by `tools/plasma-shortcuts.py apply` (the installer's Plasma
step). Done on this machine (Plasma; keys.conf synced too).

## Keyring: oo7 (2026-12-15)

The installer (and every `flamingo update`) makes oo7 the desktop's Secret
Service (`installer/keyring.go`, stepKeyring), when the distribution has
it (§1):

- `systemctl --user enable oo7-daemon.service` (and starts it, when
  nothing else holds `org.freedesktop.secrets`; otherwise from the next login).
- `systemctl --user mask gnome-keyring-daemon.service gnome-keyring-daemon.socket`
  (gnome-keyring stays installed; `systemctl --user unmask …` brings it back).
- `~/.config/kwalletrc` `[org.freedesktop.secrets] apiEnabled=false`:
  KWallet no longer answers as the Secret Service (Flamingo Plasma).
- **root**: in `/etc/pam.d/{sddm,gdm-password,lightdm,greetd,login}` (those
  that exist), when `pam_oo7.so` is installed: `-auth optional pam_oo7.so`,
  `-session optional pam_oo7.so auto_start` and `-password optional
  pam_oo7.so` after the last line of each kind, and gnome-keyring's lines
  turned into comments (`# flamingo (oo7 is the keyring): …`). KWallet's stay
  (since 2026-12-16): they unlock the wallet KDE's own programs keep. Done
  again after the Login Screen stage, which may be what installs SDDM: on a
  first install its file was not there yet, and the keyring stayed locked
  after every login (oo7 running, its Login keyring locked: apps find no
  keyring). An update that finds a file without these lines asks for sudo.
  The first time, each file is copied to `….flamingo-bak`. The leading `-`
  and `optional` mean a missing or failing module never stops a login. Without
  the PAM module, the keyring asks for its password once after each login.
- Not done on this machine yet (the installer has not run since; Arch:
  `sudo pacman -S oo7`, then `installer.sh --update`).


## sudo's password feedback (2026-12-15)

**root**: the installer's Dependencies stage (and every `flamingo update`;
`installer/pwfeedback.go`) writes `/etc/sudoers.d/flamingo-pwfeedback`
(`Defaults pwfeedback`, mode 0440, checked with `visudo -cf` first), so sudo's
password prompt shows an asterisk for each key. Skipped when sudo's settings
already say `pwfeedback` or `!pwfeedback`. Deleting the file undoes it. Not
done on this machine yet.

## Flamingo's apps: Files and Store (2026-12-15)

The installer's second screen asks for Flamingo Files and Flamingo Store
(both chosen to begin with; `installer/apps.go`). Each comes from its latest
GitHub release (github.com/nykouu/flamingo-files, …/flamingo-store; a
private repository is read with `GH_TOKEN`, `GITHUB_TOKEN` or `gh auth
token`), checked against the release's SHA256SUMS:

- **root**: the native package where the release has one for the system:
  `sudo pacman -U` (Arch), `sudo apt-get install ./….deb` (after `apt-get
  install -s` says this system can take it), `sudo dnf install ./….fc*.rpm`
  (Fedora at least the one it was built on), `sudo zypper install
  --allow-unsigned-rpm ./….suse.rpm` (openSUSE Tumbleweed / Slowroll).
- otherwise, or when that fails: its Flatpak, for the user (`flatpak
  remote-add --user --if-not-exists flathub …`, `flatpak install --user
  ./….flatpak`).
- then made the default, as Settings › Apps › Default Apps does
  (`tools/apps-panel.py set-default files|store`: folders and the file
  picker; app links), and ZIP files with `xdg-mime default
  io.github.nykouu.FlamingoFiles.desktop application/zip
  application/x-zip-compressed`.

An app that could not be installed (2026-12-16: the Store's repository was
still private, which GitHub answers with 404) is remembered in
`~/.config/flamingo/app-pending-KEY` and tried again by `flamingo update`.
`bash installer.sh --app store` (or `files`) installs one alone, or its newer
release.

`flamingo update` (`stepAppUpdates`) brings each one that is installed to its
latest release, the way it was installed (the system's package, or the
user's Flatpak); a copy built from source is left alone, and so are the
defaults. It needs the password only when there is a package to install; an
unattended update (Install Updates Daily) cannot ask and says so. Settings'
daily check counts them too (`tools/auto-update.py` `app_updates`).

Installed for the first time, an app is pinned to the dock and the taskbar,
after the pins there: `python3 tools/session-conf.py add-dock APP_ID`
(session.conf's `dock` line), then `pleamar --say wm "emit dk.reload"` for a
shell that is running. Plasma and Lite show it at once; Flamingo Desktop from
the next login (pleamar-wm reads the line as it starts). One unpinned later
stays so.

Needs no step of its own, but Flamingo Files 0.2.2's file dialogs never open
on GTK 4.20 and newer: its picker asked xdg-desktop-portal a question while
the portal waited for it, both for 25 s. Fixed in 0.2.3.

## Two graphics cards (2026-12-16)

- A line in `~/.config/uwsm/env-pleamar` (read by pleamar-session at login)
  that reads `tools/render-card.sh`: where the monitors are on the discrete
  card and there is an integrated one too, it sets `PLEAMAR_GPU=high`, so
  pleamar-wm draws with the monitors' card. Without it the screens stay blank
  (docs/pleamar-workarounds.md, "Session and GPUs"). Worked out at each login,
  as a laptop's MUX can change the card; a `PLEAMAR_GPU` set before it is kept;
  with one card it does nothing. The installer's Dependencies write it for
  Flamingo Desktop (`installer/rendercard.go`, also on updates).
- What it sees on a machine: `python3 tools/render-card.py --explain`.
- Undo: delete that line.

## Flamingo Plasma: the screen-share prompt (2026-12-16)

- `python3 tools/share-portal.py install` (the installer's Plasma step, every
  run; no root). Writes `~/.local/share/xdg-desktop-portal/portals/flamingo.portal`,
  `~/.local/share/dbus-1/services/org.freedesktop.impl.portal.desktop.flamingo.service`
  and, in `~/.config/xdg-desktop-portal/kde-portals.conf` (a copy of the
  system's where there was none; other lines kept), `ScreenCast=flamingo;kde;`,
  then restarts xdg-desktop-portal. Why: without it KDE's own prompt answers.
- A ScreenCast line of the user's own there is left alone. If D-Bus does not
  find the service, everything is taken back and KDE's prompt stays.
- Needs python3 with gi and xdg-desktop-portal-kde: there already.
- Undo: `python3 tools/share-portal.py remove` (Uninstall does it).

- **KDE's GNOME/GTK Settings Synchronization Service off on Plasma** (kded's
  `gtkconfig`; 2026-12-16): it writes Plasma's fonts, pointer, colours and
  title-bar buttons over GNOME's keys and `~/.config/gtk-*`, which are
  Flamingo's. `kwriteconfig6 --file kded6rc --group Module-gtkconfig --key
  autoload false`, and now: `gdbus call --session --dest org.kde.kded6
  --object-path /kded --method org.kde.kded6.unloadModule gtkconfig`
  (installer/lite.go kwinKeysOnce, put back by Uninstall). It also kept
  xsettingsd up to date for X11 GTK programs: those read settings.ini now.
  Done on this machine.
- **qBittorrent and Kaint** (Style Applications): `git clone --depth 1
  --filter=blob:none --sparse https://github.com/Xtenso/qbittorrent-theme`
  with `git sparse-checkout set source` in
  `~/.local/share/flamingo/app-themes` (installer/steps.go appThemes; else
  fetched the first time). Kaint and Blockbench need nothing (Blockbench's theme is written into its localStorage while it is closed). Krita needs nothing either: its scheme is `~/.local/share/krita/color-schemes/Flamingo.colors` (the Flatpak's under `~/.var/app/org.kde.krita/data`), chosen in kritarc `[theme] Theme` while it is closed.
- **GIMP** (Style Applications): `git clone --depth 1 https://github.com/dp0sk/adw-gimp3` in `~/.local/share/flamingo/app-themes` (installer/steps.go appThemes; else fetched the first time). Its CSS, in the style's colours, is written to `~/.config/GIMP/3.x/themes/Flamingo/` (the Flatpak's under `~/.var/app/org.gimp.GIMP/config/GIMP`), chosen in gimprc `(theme "Flamingo")` and `(theme-color-scheme dark|light)` while GIMP is closed. It reads the GTK 3 named colours Flamingo writes in `~/.config/gtk-3.0`; adw-gtk3 itself is not needed. Done on this machine.
- **Nicotine+** (Style Applications): libadwaita through `NICOTINE_GTK_VERSION=4 NICOTINE_LIBADWAITA=1`, in the Exec of `~/.local/share/applications/org.nicotine_plus.Nicotine.desktop` (the user's copy, made from the system's when there is none) and `flatpak override --user --env=…` for the Flatpak; taken out again by Revert. Done on this machine.
- **Signal** (Style Applications; the Flatpak, `org.signal.Signal`): Signal has no themes, so a copy of it is edited, never the installed one. `tools/adapt-apps.py` copies the Flatpak's files to `~/.local/share/flamingo/signal/COMMIT-1` (`cp --reflink=auto`: about 40 MB of its own on btrfs or XFS, 360 MB elsewhere), edits that copy's `app.asar` (the style sheets' colours made variables, a loader at the end of the main script), writes the colours to `~/.var/app/org.signal.Signal/config/flamingo-signal.css` (read live) and puts a launcher in `~/.local/share/applications/org.signal.Signal.desktop` that runs `flatpak run --app-path=COPY` (Flatpak 1.12 or newer). After an update of Signal the launcher makes a new copy before it starts; if it cannot, Signal starts as installed. No root. Started another way (`flatpak run org.signal.Signal` by hand) it has its own colours. Packages other than the Flatpak are not styled yet. Taken out again by Revert. Done on this machine.
- **WayVR** (Style Applications; its command, or the AppImage its menu entry starts): `~/.config/wayvr/palettes/flamingo.json` (the style's colours, for all of it), `~/.config/wayvr/theme/gui/*.xml` (its watch, keyboard, messages, volume display, title bars and edit mode in Adwaita's look, made from the installed WayVR's own layouts: read from its program, an AppImage unpacked for a moment in the temporary folder, kept in `~/.cache/flamingo/wayvr/layouts.json` until the program changes), `theme/gui/flamingo/` (Adwaita's icons) and `~/.config/wayvr/conf.d/50-flamingo.json` (the palette, `ui_round_multiplier` 1.5, no gradients). Those three keys are set in the dashboard's own `conf.d/zz-saved-config.json5` too when there is one, which WayVR reads last, and put back when turned off; while WayVR runs, once it is closed. A layout of the user's own in `theme/gui` stays. No package needed. Done here: yes (WayVR 26.12.0). The dashboard is flat by its colours alone (`opaque_background`, and `background_contrast` the same as the background): its layouts are in the program, which is not changed, so a faint glow in the middle of its page and its application headings' fade stay.
- **MusicBrainz Picard** (Style Applications): Picard puts Qt's Fusion style and its own palette on every Linux desktop. `PICARD_FORCE_FUSION=0` keeps the Qt style (Kvantum's Flamingo theme) and `tools/picard-run.py` keeps the style's palette, both in the Exec of `~/.local/share/applications/org.musicbrainz.Picard.desktop` (made from the system's when there is none); the Flatpak gets the variable alone (`flatpak override --user`). Taken out again by Revert. Done on this machine.

## Tiling on Plasma: what it writes (2026-12-17)

- kwinrc `[Plugins] maximizeEnabled=false` (kwin/effects/flamingo-windows
  animates maximize; the installer's, put back by Uninstall; the shell writes
  it too), `[Script-flamingo-wm] PerWorkspace, Layouts`, and, with Settings ›
  Multitasking › Focus on hover, `[Windows] FocusPolicy, DelayFocusInterval`
  (80; taken out by Uninstall).
- Keys (tools/plasma-shortcuts.py, at the shell's start): Meta+T to
  `FlamingoTilingToggle` (from KWin's Edit Tiles), Meta+Ctrl+Left / Right to
  `FlamingoNarrower` / `FlamingoWider`, which also move a window between
  monitors where the workspace is not tiled (until now the bridge's
  `FlamingoMon_left` / `_right`, which had taken the keys from them).
