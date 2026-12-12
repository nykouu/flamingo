# Flamingo Desktop

> [!WARNING]  
> This project is entirely vibecoded, and was primarily made for my own personal use. Expect bugs and install it at your own risk.

Flamingo (named after another type of garden ornament) is a remake of the GNOME desktop for different window managers utilizing the power of [Pleamar](https://github.com/k4ditano/pleamar). Flamingo aims to replicate the visuals and behavior of GNOME for an easy transition, but also to expand upon it with new features and more user freedom.

# Editions

Flamingo currently comes in three editions:

- **Flamingo Plasma (Recommended)** - A stable experience of KDE Plasma stripped down to bare KWin running over the Flamingo pleamar shell, with a custom KWin effect to patch in the overview and window management behavior. Best for gaming and graphically intensive workflows, at the cost of slightly worse settings integration and visual effects.
- **Flamingo Desktop** - A fully integrated experience based on [pleamar-wm](https://github.com/k4ditano/pleamar-wm), including a custom window manager and curated settings. However, it is currently lacking in a few backend features and stability due to pleamar-wm's early state.
- **Flamingo Lite** - The standalone workspace experience (no overview) as a shell for various window managers.

You can install multiple editions on one system and most preferences will sync between sessions.

# Why?

I love GNOME, I believe it is the closest thing to a polished consumer-grade desktop experience on Linux and I have been unable to get comfortable using anything else. It also has an amazing app ecosystem, and utilizing the Adwaita design system within the desktop is the best way to make it feel properly integrated with these apps. However, the GNOME Foundation's slowness or refusal to adopt common protocols like layer-shell and xdg-decoration, lack of support towards advanced customization needs and tweaks, and the general bugginess of Mutter has inspired me to create Flamingo rather than waiting around for things to improve. Recreating GNOME within Pleamar has also given me the freedom to rapidly implement features i've always wanted on a modular base, as well as allowing for other users to easily do the same.

Flamingo is not part of GNOME and is not affiliated with or endorsed by the
GNOME Foundation.

## Install

```sh
curl -fsSL https://raw.githubusercontent.com/nykouu/flamingo/main/installer.sh | bash
```
> [!CAUTION]
> Please backup your dotfiles first, Flamingo's customization options can possibly overwrite them during or after installation.

**Supported:** systemd distributions with pacman (Arch, CachyOS,
EndeavourOS, Manjaro), dnf (Fedora 42+), zypper (openSUSE Tumbleweed) or apt
(Debian 13+, Ubuntu 24.04+ and derivatives). Tested on CachyOS. Details and
every package per distribution: `docs/deploy.md`.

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
