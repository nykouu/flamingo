# Credits and third-party material

Flamingo is a remake of GNOME's shell and Settings for
pleamar and pleamar-wm. It is not part of GNOME and is
not affiliated with or endorsed by the GNOME Foundation. "GNOME" is a
trademark of the GNOME Foundation; Ubuntu and Yaru are trademarks of
Canonical Ltd.; Zorin OS is a trademark of Zorin Group. These names are used
only to say what Flamingo imitates or which palette a theme comes from.

Flamingo as a whole is distributed under the **GNU General Public License,
version 3 or (at your option) any later version** (see `LICENSE`). Several
parts below come from projects under other, compatible licences; their own
terms still apply to those files, and each is listed with where it lives in
this repository.

## Bundled files

| What | Where here | From | Licence |
| --- | --- | --- | --- |
| Adwaita symbolic icons (most of `icons/w/` and the layered copies in `icons/*.svg`, recoloured) | `icons/` | [adwaita-icon-theme](https://gitlab.gnome.org/GNOME/adwaita-icon-theme) 51 | LGPL-3.0 **or** CC BY-SA 3.0 US (`icons/COPYING`, `icons/COPYING_LGPL`, `icons/COPYING_CCBYSA3`) |
| gnome-shell's own icons: `cog-wheel`, `group-collapse`, `dark-mode`, `no-notifications`, `screenshooter`, `background-app-ghost` | `icons/w/` | [gnome-shell](https://gitlab.gnome.org/GNOME/gnome-shell) 51 (`data/icons`) | GPL-2.0-or-later |
| GNOME Settings' icons: `org.gnome.Settings*.svg`, `background-selected-symbolic.svg` | `icons/w/` | [gnome-control-center](https://gitlab.gnome.org/GNOME/gnome-control-center) 51 / main | GPL-2.0-or-later |
| Caffeine's cup icons (`caffeine-on-symbolic.svg`, `caffeine-off-symbolic.svg`, recoloured white; Quick Settings › Caffeine) | `icons/w/` | [gnome-shell-extension-caffeine](https://github.com/eonpatapon/gnome-shell-extension-caffeine) (`caffeine@patapon.info/icons/hicolor/scalable/actions/my-caffeine-{on,off}-symbolic.svg`) | GPL-2.0-or-later (the extension's; its notice in `icons/COPYING_CAFFEINE`) |
| `cross-small-symbolic.svg`, `external-link-symbolic.svg` | `icons/w/` | GNOME (the Adwaita / libadwaita icon set) | LGPL-3.0 or CC BY-SA 3.0 US, as Adwaita's |
| App icons of the app menu's Flamingo Settings and Update Flamingo entries: `org.gnome.Settings.svg`, `org.gnome.Software.svg` | `icons/apps/` | [gnome-control-center](https://gitlab.gnome.org/GNOME/gnome-control-center) main (`data/icons/hicolor/scalable/apps/`); [gnome-software](https://gitlab.gnome.org/GNOME/gnome-software) main (`data/icons/hicolor/scalable/`) | GPL-2.0-or-later |
| Mouse & Touchpad, Multitasking and Keyboard illustrations (SVG, and the WebP renderings made from them) | `settings/assets/mouse/`, `settings/assets/multitasking/`, `settings/assets/keyboard/` | gnome-control-center (`panels/mouse/assets`, `panels/multitasking/assets`, `panels/keyboard`) | GPL-2.0-or-later |
| Cursor pictures (`left_ptr`, 24–96 px) | `settings/assets/cursor/` | the Adwaita cursor theme (adwaita-icon-theme) | LGPL-3.0 or CC BY-SA 3.0 US |
| Flamingo's login screen (SDDM theme): its icons (`avatar-default`, `go-next`, `go-previous`, `system-shutdown`, `system-reboot`, `emblem-system`, `night-light`, `input-keyboard`, `object-select`, `cog-wheel`, `org.gnome.Settings-accessibility`, recoloured) and Adwaita Sans copied in at install | `sddm/flamingo/icons/`, its `fonts/` | adwaita-icon-theme 51; adwaita-fonts | LGPL-3.0 or CC BY-SA 3.0 US; SIL OFL 1.1 (its LICENSE goes with it) |
| GDM's login screen (layout, sizes, behaviour), reimplemented in QML | `sddm/flamingo/*.qml` | [gnome-shell](https://gitlab.gnome.org/GNOME/gnome-shell) 51 (`js/gdm/loginDialog.js`, `authPrompt.js`, `js/ui/userWidget.js`, `_login-lock.scss`) | GPL-2.0-or-later |
| The login screen's accessibility toggles' icons (`accessibility-high-contrast-symbolic`, `accessibility-large-text-symbolic`, recoloured) | `sddm/flamingo/icons/` | [gnome-shell](https://gitlab.gnome.org/GNOME/gnome-shell) `data/icons/scalable/actions/` | GPL-2.0-or-later |
| Adwaita Sans and Adwaita Mono fonts | `theme/fonts/` | [adwaita-fonts](https://gitlab.gnome.org/GNOME/adwaita-fonts) (based on Inter and Iosevka) | SIL Open Font License 1.1 (`theme/fonts/LICENSE`) |
| KvLibadwaita, the Kvantum theme recoloured for Qt programs (Style Applications › Qt Programs) | `themes/kvlibadwaita/` | [KvLibadwaita](https://github.com/GabePoel/KvLibadwaita) by GabePoel (`src/KvLibadwaita/`), itself based on Colloid-kde by Vince Liuice | GPL-3.0 (`themes/kvlibadwaita/LICENSE`) |
| GTK 3 colour template | `themes/gtk3-template.css` | [Rewaita](https://github.com/SwordPuffin/Rewaita) (`src/themes/gtk3-template.css`) | GPL-3.0 |
| Theme palettes (colour values) | `themes/rewaita.json` | Rewaita (`src/themes/dark`, `light`) | GPL-3.0 |
| Everblush's palette (colour values, set out in libadwaita's roles) | `themes/everblush.json`, its accents in `themes/accents.json` | [Everblush](https://github.com/Everblush/everblush) (`README.md`) | MIT |
| Window Controls styles (GTK 4 and GTK 3 CSS, Breeze's two arrows; the arrows recoloured for the shell in `icons/w/breeze-*-symbolic.svg`) | `themes/window-controls/` | Rewaita (`src/themes/window-controls/`, `data/icons/hicolor/scalable/actions/`) | GPL-3.0 |
| Dual Kawase blur (the algorithm, reimplemented in WGSL) | `shaders/dual-kawase.wgsl` | Marius Bjørge, “Bandwidth-Efficient Rendering”, SIGGRAPH 2015 | (an algorithm: no licence) |
| Yaru palette and accents | `themes/yaru.json` | [Yaru](https://github.com/ubuntu/yaru) (`gtk/src/default/gtk-4.0/_colors.scss`, `common/accent-colors.scss.in`) | GPL-3.0 (Yaru's code; its icons are CC BY-SA 4.0 and none are bundled) |
| Zorin palettes | `themes/zorin.json` | [Zorin OS desktop themes](https://github.com/ZorinOS/zorin-desktop-themes) (`gtk-4.0/gtk.css` colours) | GPL-2.0 (colour values only) |
| Accent sets per theme | `themes/accents.json` | each theme's own published palette: Catppuccin, Dracula/Alucard, Nord, Gruvbox, Rosé Pine, Solarized, Tokyo Night, Everforest, Kanagawa, One Dark, Material, Nightfox, SynthWave '84 (sources listed in the file) | MIT or Apache-2.0, per project (colour values only) |
| Translations of the texts worded as GNOME words them (German, Spanish, French, Brazilian Portuguese) | `lang/*.plm` | the translations of [gnome-shell](https://gitlab.gnome.org/GNOME/gnome-shell) and [gnome-control-center](https://gitlab.gnome.org/GNOME/gnome-control-center) (main, `po/`), and of [libadwaita](https://gitlab.gnome.org/GNOME/libadwaita) and [GTK](https://gitlab.gnome.org/GNOME/gtk), by the GNOME translation teams; the rest written for Flamingo | GPL-2.0-or-later (gnome-shell, gnome-control-center); LGPL-2.1-or-later (libadwaita, GTK) |

## Code and designs it follows

Flamingo is written from scratch in pleamar's language, Luau and Python. To
look and behave like GNOME it follows GNOME's sources closely: its layouts,
sizes, colours, animation timings and user-interface text are taken from
them, and some algorithms are reimplemented from them. All of these come
from GPL-2.0-or-later or LGPL-2.1-or-later projects:

- **gnome-shell** (GPL-2.0-or-later): the top bar, Quick Settings, calendar,
  notifications, overview and app grid, dash, lock screen, modal dialogs
  (polkit, network, end session, run dialog, display change), window
  animations; the stylesheet (`data/theme/gnome-shell-sass`).
- **gnome-control-center** (GPL-2.0-or-later): every Settings panel's
  `.blp` layout and strings, the panel list's search (`cc-panel-list.c`), the
  display arrangement, Night Light, Users, Region & Language, Device
  Security (and its technical report format), the panels' `.desktop` names,
  descriptions and keywords (`settings/find.luau`).
- **libadwaita** (LGPL-2.1-or-later): widget metrics and colours
  (`src/stylesheet`), the avatar colours and initials (`tools/users.py`), the
  dialog, banner, toast and toggle-group designs.
- **mutter** (GPL-2.0-or-later): window behaviour; the supported display
  scales (`settings/displays.luau`).
- **gnome-settings-daemon** (GPL-2.0-or-later): Night Light's schedule and
  sunrise / sunset equations (`gsd-night-light*.c`, NOAA's solar calculator;
  `tools/sun.py`, `logic/qsmore.luau`), housekeeping (`tools/privacy-tool.py`).
- **GLib** (LGPL-2.1-or-later): `g_str_hash`, reimplemented for the avatar
  colour (`tools/users.py`).
- **Tanner Helland's** colour-temperature-to-RGB approximation
  (tannerhelland.com, 2012), for Night Light's tint (`logic/qsmore.luau`).
- **Wayland protocols** implemented directly from their specifications:
  wlr-output-management, wlr-output-power-management (wlr-protocols, MIT)
  and ext-idle-notify (wayland-protocols, MIT) in `tools/displays.py` and
  `tools/idle-power.py`.

## Compiled into the installer

`installer/` (the program installer.sh runs) is built with these Go
libraries, which its binary includes:

| What | From | Licence |
| --- | --- | --- |
| Bubble Tea v2 (the terminal interface) | [charmbracelet/bubbletea](https://github.com/charmbracelet/bubbletea) | MIT |
| Bubbles v2 (its progress bars and spinner) | [charmbracelet/bubbles](https://github.com/charmbracelet/bubbles) | MIT |
| Lip Gloss v2 (its styles) | [charmbracelet/lipgloss](https://github.com/charmbracelet/lipgloss) | MIT |
| their dependencies (charmbracelet/x, ultraviolet, colorprofile, harmonica, go-colorful, go-runewidth, uniseg, cancelreader, terminfo, golang.org/x/sys and x/sync) | listed in `installer/go.mod` | MIT, BSD-3-Clause |

## Flamingo Plasma (kwin/)

| What | From | Licence |
| --- | --- | --- |
| `kwin/effects/flamingo-overview/contents/ui/layout.js`: the overview's window layout, reimplemented from gnome-shell's `js/ui/workspace.js` (UnalignedLayoutStrategy) | [GNOME/gnome-shell](https://gitlab.gnome.org/GNOME/gnome-shell) | GPL-2.0-or-later |
| `kwin/effects/flamingo-overview/contents/ui/ScreenView.qml`, Desktop Cube: the cube's geometry (its angles, distances and defaults), reimplemented from `extension.js` | [Desktop Cube](https://github.com/Schneegans/Desktop-Cube) by Simon Schneegans | GPL-3.0-or-later |
| `kwin/effects/flamingo-windows`: shaped after KWin's own scale and squash effects (the same calls, GNOME's numbers) | [KDE/kwin](https://invent.kde.org/plasma/kwin) `src/plugins/scale`, `src/plugins/squash` | GPL-2.0-or-later |
| `kwin/effects/flamingo-overview`, `kwin/scripts/flamingo-wm`: written against KWin's scripting and effect API, read from its source and its `examples/quick-effect` | [KDE/kwin](https://invent.kde.org/plasma/kwin) | API of a GPL-2.0-or-later program; the example is MIT |

## Downloaded by installer.sh, on request

Not part of this repository: the installer fetches them from their own
projects onto the user's machine, under their own terms.

| What | From | Licence |
| --- | --- | --- |
| pleamar, pleamar-wm, Marea | [k4ditano/pleamar](https://github.com/k4ditano/pleamar) (its install.sh) | see the project |
| Better Blur DX (Flamingo Plasma's blur, built for the KWin installed) | [xarblu/kwin-effects-better-blur-dx](https://github.com/xarblu/kwin-effects-better-blur-dx) | GPL-2.0-or-later (KWin's blur's) / GPL-3.0 |
| firefox-gnome-theme (Firefox's look with Appearance › Style Applications; copied into its profiles) | [rafaelmardojai/firefox-gnome-theme](https://github.com/rafaelmardojai/firefox-gnome-theme) | Unlicense |
| zen-gnome-theme (Zen Browser's look with Appearance › Style Applications; copied into its profiles) | [ClixTW/zen-gnome-theme](https://github.com/ClixTW/zen-gnome-theme) | MIT |
| Midnight 2 (Discord's look with Appearance › Style Applications; its CSS written into client mods' themes folders with Flamingo's colours, and its Sunbird port `phoenix/midnight.theme.css`, with its Figtree fonts (SIL OFL 1.1, their licence beside them in that folder), for Discord Phoenix) | [refact0r/midnight-discord](https://github.com/refact0r/midnight-discord) (credited in Settings as MoriitoDev's [midnight-discord-releases](https://github.com/MoriitoDev/midnight-discord-releases), at the owner's request) | MIT |
| Adwaita for Steam (Steam's look with Appearance › Style Applications; its installer is run) | [tkashkin/adwaita-for-steam](https://github.com/tkashkin/adwaita-for-steam) | MIT |
| Obsidian Adwaita theme (Obsidian's look with Appearance › Style Applications; copied into vaults) | [birneee/obsidian-adwaita-theme](https://github.com/birneee/obsidian-adwaita-theme) | MIT |
| adw-gimp3 (GIMP's look with Appearance › Style Applications; fetched on the user's machine and recoloured there, not bundled) | [dp0sk/adw-gimp3](https://github.com/dp0sk/adw-gimp3) | none stated (the repository has no licence file, 2026-12-27) |
| Nightseed (qBittorrent's look with Appearance › Style Applications; its `source` folder copied beside qBittorrent's settings with Flamingo's colours, its licence with it) | [Xtenso/qbittorrent-theme](https://github.com/Xtenso/qbittorrent-theme) | MIT |
| Ziro (Spotify's look with Appearance › Style Applications, through Spicetify) | [spicetify/spicetify-themes Ziro](https://github.com/spicetify/spicetify-themes/tree/master/Ziro), by schnensch | MIT |
| Catppuccin userstyles (websites' look with Appearance › Style Applications › Websites; compiled with Flamingo's colours into Firefox's and Zen's userContent.css) | [catppuccin/userstyles](https://github.com/catppuccin/userstyles) | MIT |
| Flamingo Transition (`kwin/native/flamingo-transition`): forked from KWin's screentransform effect (its offscreen render and crossfade shaders) | [KDE/kwin](https://invent.kde.org/plasma/kwin) 6.8.4, `src/plugins/screentransform` | GPL-2.0-or-later |
| Flamingo Glass (`kwin/native/flamingo-glass`): forked from KWin's blur effect (its dual Kawase blur, render targets and shaders), with Flamingo's own glass pass | [KDE/kwin](https://invent.kde.org/plasma/kwin) 6.8.3, `src/plugins/blur` | GPL-2.0-or-later |
| Catppuccin for OBS's layout (OBS Studio's look with Appearance › Style Applications: which of Yami's roles take which layer of the palette, its selection, meter and mixer rules, written again in `tools/adapt-apps.py` with Flamingo's colours) | [catppuccin/obs](https://github.com/catppuccin/obs) | MIT |
| Catppuccin for Blender's layout (Blender's look with Appearance › Style Applications: its layers of base, mantle and crust, its flat Properties tabs and muted icon colours, set again by `tools/adapt-apps.py` with Flamingo's colours) | [WalkQuackBack/ctp-blender](https://github.com/WalkQuackBack/ctp-blender) | MIT |
| LESS (compiles the userstyles; installed with npm into ~/.local/share/flamingo/node) | [less/less.js](https://github.com/less/less.js) | Apache-2.0 |
| YouTube DeepDark Material (YouTube's look with Websites, its Custom preset in Flamingo's colours, in place of Catppuccin's) | [RaitaroH/YouTube-DeepDark](https://github.com/RaitaroH/YouTube-DeepDark) | GPL-3.0 |
| theme.park's themes for Plex and for self-hosted apps (their look with Websites: `css/base/`, `css/defaults/` as tools/selfhosted.py names them, fetched into ~/.local/share/flamingo/app-themes/theme-park, its colours set from Flamingo's style) | [themepark-dev/theme.park](https://github.com/themepark-dev/theme.park) | MIT |
| Flamingo's style for JetKVM's page (`jetkvm` in `tools/adapt-apps.py`): written against the names of its colour variables and classes, read from its source | [jetkvm/kvm](https://github.com/jetkvm/kvm) | none of its code taken (GPL-2.0) |
| Flamingo's style for eBay (`tools/ebay.py`): its variables' names and what each is for, from Skin's own dark set (`dist/tokens/evo-dark.css`) | [eBay/skin](https://github.com/eBay/skin) | MIT |
| KDE's colour-scheme icon convention (tools/icon-tint.py recolor_svg: the `current-color-scheme` stylesheet and its `ColorScheme-*` classes, reimplemented from `KIconLoaderPrivate::processSvg` and `KIconColors::stylesheet`; docs/icon-packs.md) | [KDE/kiconthemes](https://invent.kde.org/frameworks/kiconthemes) | LGPL-2.0-or-later (no code copied) |
| Stylus, the CSS preprocessor (compiles YouTube DeepDark; installed with npm into ~/.local/share/flamingo/node) | [stylus/stylus](https://github.com/stylus/stylus) | MIT |
| tools/data/tenacity/ImageCache-{dark,light}.png: Tenacity 1.3.5's Audacium Dark Blue and Light Blue themes (from AudaciumDarkBlueThemeAsCeeCode.h and AudaciumLightBlueThemeAsCeeCode.h), recoloured for Tenacity's Custom theme | [tenacityteam/tenacity](https://codeberg.org/tenacityteam/tenacity) | GPL-2.0-or-later |
| The lock screen's Sonoma style (Appearance › Lock Screen › Style: parts/lock/lock.plm and kwin/lockscreen/…/LockUi.qml, reimplemented from its Cupertino mode's layout, sizes, colours and shake; no code or files copied) | [rinzler69-wastaken/wack-sonoma-lockscreen](https://github.com/rinzler69-wastaken/wack-sonoma-lockscreen) (`stylesheet.css`, `src/main/constants.js`, `src/main/passwordField.js`) | GPL-3.0 |
| The CSS filter solver (tools/adapt-apps.py css_filter, reimplemented) | Barrett Sonntag's [codepen.io/sosuke/pen/Pjoqqp](https://codepen.io/sosuke/pen/Pjoqqp) | MIT (CodePen's public pens) |
| Darkly Qt style | [Bali10050/Darkly](https://github.com/Bali10050/Darkly), the AUR's darkly-bin, or the deltacopy/darkly COPR | GPL-2.0-or-later |
| Adwair icons | [kusaida/Adwair](https://github.com/kusaida/Adwair) | no licence published by the project |
| Bibata cursors | [ful1e5/Bibata_Cursor](https://github.com/ful1e5/Bibata_Cursor) releases | GPL-3.0 |
| GNOME's wallpapers (converted to PNG on the machine) | [GNOME/gnome-backgrounds](https://gitlab.gnome.org/GNOME/gnome-backgrounds) | CC BY-SA (per picture, as GNOME publishes them) |
| matugen (the Adaptive style), when Arch does not package it | [InioX/matugen](https://github.com/InioX/matugen) releases | GPL-2.0 |
| Go, to build the installer when no ready-made one fits and the machine has no Go | [go.dev](https://go.dev/dl/) | BSD-3-Clause |
| lutgen (Adapt to Theme Colors), built with cargo | [ozwaldorf/lutgen-rs](https://github.com/ozwaldorf/lutgen-rs), `lutgen-cli` on crates.io | see the project |
| Rust (when the distribution's is too old) | [rustup](https://rustup.rs) | MIT / Apache-2.0 |
| Weather data and time zones (the redesigned calendar, asked at run time, nothing shipped) | [Open-Meteo](https://open-meteo.com) | data CC BY 4.0 |

## Used at runtime, not bundled

These are read from the system when present and are not part of this
repository: the user's icon, cursor and sound themes; GNOME's stock avatars
(`/usr/share/pixmaps/faces`) or Plasma's (`/usr/share/plasma/avatars`);
wallpapers in `/usr/share/backgrounds` and `/usr/share/wallpapers`;
[matugen](https://github.com/InioX/matugen) for the Adaptive theme; iso-codes,
tzdata, xkeyboard-config, fwupd, AccountsService, NetworkManager and the
other system services named in `docs/deploy.md`.
