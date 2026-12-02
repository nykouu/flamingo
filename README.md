# Flamingo Shell

> [!WARNING]  
> This project is entirely vibecoded, and was primarily made for my own personal use. Expect bugs and install it at your own risk.

A faithful remake of the GNOME 51 desktop for
pleamar-wm: the shell (top bar, Quick Settings,
calendar, notifications, overview, dash, lock screen and dialogs) and
**Flamingo Settings**, a remake of GNOME Settings, all written in pleamar's
scene language with Luau and Python helpers.

Where GNOME relies on something pleamar-wm does not have, Flamingo follows
what KDE's KWin does instead, and features pleamar-wm cannot support are left
out rather than imitated (`docs/settings-map.md`, `docs/fidelity.md`).

Flamingo is not part of GNOME and is not affiliated with or endorsed by the
GNOME Foundation.

## Install

```sh
curl -fsSL https://raw.githubusercontent.com/nykouu/flamingo/main/installer.sh | bash
```

The installer is a menu in the terminal. It installs the packages Flamingo
needs, builds pleamar and pleamar-wm with pleamar's own installer, sets up
Flamingo, and optionally: pleamar-wm on the login screen, the Darkly Qt
style, the Adwaita or Adwair icons, the Adwaita or Bibata cursors, matugen
(the Adaptive style, colours from the wallpaper) and GNOME's wallpapers. It puts Flamingo in `~/.config/pleamar/shells/flamingo` (a git
clone). Then log out and pick **pleamar-wm** on the login screen. From a clone
you already have, `bash installer.sh` does the same.

**Supported:** systemd distributions with pacman (Arch, CachyOS,
EndeavourOS, Manjaro), dnf (Fedora 42+), zypper (openSUSE Tumbleweed) or apt
(Debian 13+, Ubuntu 24.04+ and derivatives). Tested on CachyOS. Details and
every package per distribution: `docs/deploy.md`.

**Update:** `flamingo update` pulls the latest Flamingo, updates pleamar
(`pleamar-update`) and installs whatever the new version needs.
`flamingo settings` opens Settings.

## Layout

| Path | What |
| --- | --- |
| `session.plm`, `session.luau` | the shell: pleamar-wm's scene |
| `parts/`, `logic/` | the shell's parts and their logic |
| `settings.plm`, `settings/` | Flamingo Settings |
| `theme/`, `themes/`, `icons/` | palette, fonts, theme palettes, icons |
| `tools/` | helpers the shell and Settings run (D-Bus, Wayland, files) |
| `docs/` | what is built, how faithful it is, and how to deploy it |
| `CLAUDE.md` | the working rules for agents developing Flamingo |

## Licence

GPL-3.0-or-later (`LICENSE`). Flamingo bundles and follows material from
GNOME and other projects under their own compatible licences; `CREDITS.md`
lists each piece, where it lives here, where it comes from and its licence.
