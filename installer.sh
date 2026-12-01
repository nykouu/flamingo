#!/usr/bin/env bash
# Flamingo's installer: pleamar and pleamar-wm, the Flamingo shell, and the
# optional extras, from a menu in the terminal.
#
#   bash installer.sh             the menu (whiptail or dialog; plain questions without them)
#   bash installer.sh --defaults  no questions: the default choices
#   bash installer.sh --update    what `flamingo update` runs: new packages and
#                                 config lines for the version now checked out
#   curl -fsSL https://raw.githubusercontent.com/nykouu/flamingo/main/installer.sh | bash
#                                 the same, from GitHub (it clones Flamingo; add
#                                 `-s -- --defaults` after bash for no questions)
#
# Supported: systemd distributions with pacman (Arch, CachyOS, EndeavourOS,
# Manjaro…), dnf (Fedora), zypper (openSUSE Tumbleweed) or apt (Debian 13+,
# Ubuntu 24.04+ and their derivatives). See docs/deploy.md.
#
# What it changes (nothing else):
#   packages through your package manager (sudo); pleamar through its own
#   installer, in ~/.local; Flamingo in ~/.config/pleamar/shells/flamingo and
#   ~/.config/pleamar/wm (a link); its block of ~/.config/pleamar/keys.conf
#   and three autostart lines (backups: *.before-flamingo); ~/.local/bin/flamingo;
#   and, if chosen: the login screen's session, /etc/shells, a udev rule,
#   icon / cursor / Qt themes, matugen (~/.local/bin unless Arch packages it),
#   wallpapers in ~/.local/share/wallpapers/gnome.

# Everything is in one block, so bash reads the whole file before running any
# of it: piped in (curl … | bash), a command that reads its input (apt, sudo)
# would otherwise eat the rest of the script.
{
set -u

FLAMINGO_REPO="${FLAMINGO_REPO:-https://github.com/nykouu/flamingo.git}"
FLAMINGO_BRANCH="${FLAMINGO_BRANCH:-main}"
PLEAMAR_INSTALLER="https://raw.githubusercontent.com/k4ditano/pleamar/main/install.sh"
DARKLY_REPO="https://github.com/Bali10050/Darkly.git"
ADWAIR_REPO="https://github.com/kusaida/Adwair.git"
MATUGEN_RELEASES="https://github.com/InioX/matugen/releases"
BIBATA_URL="https://github.com/ful1e5/Bibata_Cursor/releases/latest/download"
BACKGROUNDS_URL="https://github.com/GNOME/gnome-backgrounds/archive/refs/heads/main.tar.gz"
MIN_RUST="1.88"

CONF="${XDG_CONFIG_HOME:-$HOME/.config}/pleamar"
DEST="$CONF/shells/flamingo"
BIN="$HOME/.local/bin"
DATA="${XDG_DATA_HOME:-$HOME/.local/share}"
WORK="${XDG_CACHE_HOME:-$HOME/.cache}/flamingo-install"
LOG="$WORK/install.log"

MODE=menu
case "${1:-}" in
    --defaults) MODE=defaults ;;
    --update) MODE=update ;;
    -h|--help) if [ -f "${BASH_SOURCE[0]:-}" ]; then awk 'NR > 1 && !/^#/ { exit } NR > 1' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
               else echo "Flamingo's installer: --defaults (no questions), --update. See https://github.com/nykouu/flamingo"; fi; exit 0 ;;
    "") ;;
    *) echo "installer.sh: I don't know «$1» (--defaults, --update, --help)" >&2; exit 2 ;;
esac

mkdir -p "$WORK"
: >> "$LOG"

# ── output ──────────────────────────────────────────────────────────
c_head=$'\033[1;35m'; c_ok=$'\033[1;32m'; c_warn=$'\033[1;33m'; c_off=$'\033[0m'
[ -t 1 ] || { c_head=""; c_ok=""; c_warn=""; c_off=""; }
step() { printf '\n%s▸ %s%s\n' "$c_head" "$*" "$c_off"; echo "== $*" >> "$LOG"; }
ok()   { printf '  %s✓%s %s\n' "$c_ok" "$c_off" "$*"; }
warn() { printf '  %s!%s %s\n' "$c_warn" "$c_off" "$*"; echo "warning: $*" >> "$LOG"; WARNINGS+=("$*"); }
rewarn() { for w in "${WARNINGS[@]}"; do printf '  %s!%s %s\n' "$c_warn" "$c_off" "$w"; done; }
die()  { printf '%s✗ %s%s\n' "$c_warn" "$*" "$c_off" >&2; exit 1; }
WARNINGS=()

[ "$(id -u)" -eq 0 ] && die "run it as your own user, not root: it asks for sudo when it needs it"

# the terminal, even when this script came through a pipe (curl … | bash)
TTY=/dev/tty
[ -r "$TTY" ] || TTY=/dev/stdin

# ── the distribution ───────────────────────────────────────────────
FAMILY=""; DISTRO="unknown"
if [ -r /etc/os-release ]; then
    . /etc/os-release
    DISTRO="${PRETTY_NAME:-${NAME:-unknown}}"
    for id in ${ID:-} ${ID_LIKE:-}; do
        case "$id" in
            arch|archlinux|cachyos|endeavouros|manjaro|garuda) FAMILY=arch; break ;;
            fedora|rhel|centos|nobara|ultramarine) FAMILY=fedora; break ;;
            opensuse*|suse|sles) FAMILY=suse; break ;;
            debian|ubuntu|linuxmint|pop|elementary|zorin|neon) FAMILY=debian; break ;;
        esac
    done
fi
if [ -z "$FAMILY" ]; then
    command -v pacman >/dev/null && FAMILY=arch
    command -v dnf >/dev/null && FAMILY=fedora
    command -v zypper >/dev/null && FAMILY=suse
    command -v apt-get >/dev/null && FAMILY=debian
fi
HAS_SYSTEMD=false
[ -d /run/systemd/system ] && HAS_SYSTEMD=true

# ── the menu (whiptail, dialog, or plain questions) ─────────────────
UI=plain
if [ "$MODE" = menu ]; then
    if command -v whiptail >/dev/null; then UI=whiptail
    elif command -v dialog >/dev/null; then UI=dialog
    fi
fi
TITLE="Flamingo installer"
H=20; W=74

ask_line() {  # a plain question: prints the answer
    local a
    printf '%s' "$1" > "$TTY"
    IFS= read -r a < "$TTY" || a=""
    printf '%s' "$a"
}
ui_msg() {    # title text
    case $UI in
        whiptail) whiptail --title "$1" --msgbox "$2" $H $W < "$TTY" > "$TTY" ;;
        dialog) dialog --title "$1" --msgbox "$2" $H $W < "$TTY" > "$TTY" ;;
        *) printf '\n%s%s%s\n%s\n' "$c_head" "$1" "$c_off" "$2" > "$TTY"; [ "$MODE" = menu ] && ask_line "(Enter) " > /dev/null ;;
    esac
}
ui_yesno() {  # title text default(yes|no): status 0 for yes
    if [ "$MODE" != menu ]; then [ "$3" = yes ]; return; fi
    case $UI in
        whiptail) if [ "$3" = no ]; then whiptail --title "$1" --defaultno --yesno "$2" $H $W < "$TTY" > "$TTY"; else whiptail --title "$1" --yesno "$2" $H $W < "$TTY" > "$TTY"; fi ;;
        dialog) if [ "$3" = no ]; then dialog --title "$1" --defaultno --yesno "$2" $H $W < "$TTY" > "$TTY"; else dialog --title "$1" --yesno "$2" $H $W < "$TTY" > "$TTY"; fi ;;
        *)
            local d="[Y/n]"; [ "$3" = no ] && d="[y/N]"
            local a; a=$(ask_line "$(printf '\n%s%s%s\n%s %s ' "$c_head" "$1" "$c_off" "$2" "$d")")
            case "$a" in y|Y|yes) return 0 ;; n|N|no) return 1 ;; *) [ "$3" = yes ] ;; esac ;;
    esac
}
ui_radio() {  # title text default tag desc tag desc…: prints the tag chosen
    local title="$1" text="$2" def="$3"; shift 3
    if [ "$MODE" != menu ]; then echo "$def"; return; fi
    case $UI in
        whiptail|dialog)
            local items=() n=0
            while [ $# -gt 0 ]; do items+=("$1" "$2" "$([ "$1" = "$def" ] && echo ON || echo OFF)"); shift 2; n=$((n + 1)); done
            local out
            if [ $UI = whiptail ]; then
                out=$(whiptail --title "$title" --radiolist "$text" $H $W $n "${items[@]}" 3>&1 1>"$TTY" 2>&3 < "$TTY") || out="$def"
            else
                out=$(dialog --title "$title" --radiolist "$text" $H $W $n "${items[@]}" 3>&1 1>"$TTY" 2>&3 < "$TTY") || out="$def"
            fi
            echo "${out//\"/}" ;;
        *)
            printf '\n%s%s%s\n%s\n' "$c_head" "$title" "$c_off" "$text" > "$TTY"
            local tags=() i=1
            while [ $# -gt 0 ]; do
                printf '  %d) %s%s\n' $i "$2" "$([ "$1" = "$def" ] && echo '  (default)')" > "$TTY"
                tags+=("$1"); shift 2; i=$((i + 1))
            done
            local a; a=$(ask_line "Choice: ")
            if [[ "$a" =~ ^[0-9]+$ ]] && [ "$a" -ge 1 ] && [ "$a" -le ${#tags[@]} ]; then echo "${tags[$((a - 1))]}"; else echo "$def"; fi ;;
    esac
}
ui_check() {  # title text tag desc on|off …: prints the tags chosen, one a line
    local title="$1" text="$2"; shift 2
    if [ "$MODE" != menu ]; then
        while [ $# -gt 0 ]; do [ "$3" = on ] && echo "$1"; shift 3; done
        return
    fi
    case $UI in
        whiptail|dialog)
            local items=() n=0
            while [ $# -gt 0 ]; do items+=("$1" "$2" "$([ "$3" = on ] && echo ON || echo OFF)"); shift 3; n=$((n + 1)); done
            local out
            if [ $UI = whiptail ]; then
                out=$(whiptail --title "$title" --separate-output --checklist "$text" $H $W $n "${items[@]}" 3>&1 1>"$TTY" 2>&3 < "$TTY") || exit 1
            else
                out=$(dialog --title "$title" --separate-output --checklist "$text" $H $W $n "${items[@]}" 3>&1 1>"$TTY" 2>&3 < "$TTY") || exit 1
            fi
            printf '%s\n' "$out" | tr -d '"' ;;
        *)
            printf '\n%s%s%s\n%s\n' "$c_head" "$title" "$c_off" "$text" > "$TTY"
            while [ $# -gt 0 ]; do
                local d="[Y/n]"; [ "$3" = off ] && d="[y/N]"
                local a; a=$(ask_line "  $2? $d ")
                case "$a" in y|Y|yes) echo "$1" ;; n|N|no) ;; *) [ "$3" = on ] && echo "$1" ;; esac
                shift 3
            done ;;
    esac
}

# ── packages ────────────────────────────────────────────────────────
# What Flamingo runs (docs/deploy.md §1), by family.
pkgs_core() {
    case $FAMILY in
        arch) echo git curl python python-gobject python-pillow glib2 gsettings-desktop-schemas gdk-pixbuf2 \
                   xorg-xprop networkmanager libpulse util-linux polkit xdg-desktop-portal xdg-desktop-portal-gtk \
                   xdg-utils fontconfig openssl accountsservice upower iso-codes tzdata xkeyboard-config hwdata \
                   librsvg ffmpeg pciutils sound-theme-freedesktop adwaita-icon-theme ;;
        fedora) echo git curl python3 python3-gobject python3-pillow glib2 gsettings-desktop-schemas gdk-pixbuf2 \
                   xprop NetworkManager pulseaudio-utils util-linux polkit xdg-desktop-portal xdg-desktop-portal-gtk \
                   xdg-utils fontconfig openssl accountsservice upower iso-codes tzdata xkeyboard-config hwdata \
                   librsvg2-tools ffmpeg-free pciutils sound-theme-freedesktop adwaita-icon-theme ;;
        suse) echo git curl python3 python3-gobject typelib-1_0-GdkPixbuf-2_0 python3-Pillow glib2-tools \
                   gsettings-desktop-schemas xprop NetworkManager pulseaudio-utils util-linux polkit xdg-desktop-portal \
                   xdg-desktop-portal-gtk xdg-utils fontconfig openssl accountsservice upower iso-codes timezone \
                   xkeyboard-config hwdata rsvg-convert ffmpeg pciutils sound-theme-freedesktop adwaita-icon-theme ;;
        debian) echo git curl python3 python3-gi gir1.2-glib-2.0 gir1.2-gdkpixbuf-2.0 python3-pil libglib2.0-bin \
                   gsettings-desktop-schemas x11-utils network-manager pulseaudio-utils util-linux rfkill polkitd pkexec \
                   xdg-desktop-portal xdg-desktop-portal-gtk xdg-utils fontconfig openssl accountsservice upower \
                   iso-codes tzdata xkb-data hwdata librsvg2-bin ffmpeg pciutils sound-theme-freedesktop locales \
                   adwaita-icon-theme ;;
    esac
}
# Recommended: the Settings pages that need them hide without them.
pkgs_extra() {
    case $FAMILY in
        arch) echo power-profiles-daemon bluez bluez-utils fwupd ;;
        fedora) echo bluez fwupd; command -v powerprofilesctl >/dev/null || echo power-profiles-daemon ;;
        suse|debian) echo power-profiles-daemon bluez fwupd ;;
    esac
}
# pleamar's build (its install.sh's own lists, pleamar-wm included)
pkgs_pleamar_build() {
    case $FAMILY in
        arch) echo git base-devel pkgconf wayland libxkbcommon pam vulkan-icd-loader clang libinput seatd mesa xorg-xwayland pipewire openssl ;;
        fedora) echo git gcc-c++ pkgconf wayland-devel libxkbcommon-devel pam-devel vulkan-loader clang-devel libinput-devel libseat-devel systemd-devel mesa-libgbm-devel xorg-x11-server-Xwayland pipewire-devel openssl-devel ;;
        suse) echo git gcc-c++ pkgconf wayland-devel libxkbcommon-devel pam-devel libvulkan1 clang libinput-devel libseat-devel systemd-devel libgbm-devel xwayland libopenssl-devel pipewire-devel ;;
        debian) echo git build-essential pkg-config libwayland-dev libxkbcommon-dev libpam0g-dev libvulkan1 clang libclang-dev libinput-dev libseat-dev libudev-dev libgbm-dev xwayland libpipewire-0.3-dev libssl-dev ;;
    esac
}
pkgs_whiptail() { case $FAMILY in arch) echo libnewt ;; fedora|suse) echo newt ;; debian) echo whiptail ;; esac; }
pkgs_walls() { case $FAMILY in arch) echo libjxl librsvg ;; fedora) echo libjxl-utils librsvg2-tools ;; suse) echo libjxl-tools rsvg-convert ;; debian) echo libjxl-tools librsvg2-bin ;; esac; }
pkgs_qt() { case $FAMILY in suse) echo plasma6-integration-plugin ;; *) echo plasma-integration ;; esac; }

APT_UPDATED=false
pkg_installed() {
    case $FAMILY in
        arch) pacman -Qq "$1" >/dev/null 2>&1 ;;
        fedora|suse) rpm -q --whatprovides "$1" >/dev/null 2>&1 ;;
        debian) dpkg-query -W -f='${Status}' "$1" 2>/dev/null | grep -q "ok installed" ;;
    esac
}
pkg_available() {
    case $FAMILY in
        arch) pacman -Si "$1" >/dev/null 2>&1 || pacman -Sg "$1" >/dev/null 2>&1 ;;
        fedora) dnf -q list --available "$1" >/dev/null 2>&1 || dnf -q repoquery --whatprovides "$1" 2>/dev/null | grep -q . ;;
        suse) zypper --non-interactive -q search --match-exact --provides "$1" >/dev/null 2>&1 ;;
        debian) apt-cache show "$1" >/dev/null 2>&1 ;;
    esac
}
# Installs what is missing of the names given; names the distribution does
# not have are skipped and said.
pkg_install() {
    [ -n "$FAMILY" ] || { warn "no known package manager: install these yourself: $*"; return 1; }
    if [ $FAMILY = debian ] && ! $APT_UPDATED; then
        sudo apt-get update -qq >> "$LOG" 2>&1 || warn "apt-get update failed"
        APT_UPDATED=true
    fi
    local want=() p
    for p in "$@"; do
        pkg_installed "$p" && continue
        if pkg_available "$p"; then want+=("$p"); else warn "$DISTRO has no package «$p»: skipped"; fi
    done
    [ ${#want[@]} -eq 0 ] && { ok "already installed"; return 0; }
    echo "  installing: ${want[*]}"
    case $FAMILY in
        arch) sudo pacman -S --needed --noconfirm "${want[@]}" ;;
        fedora) sudo dnf install -y "${want[@]}" ;;
        suse) sudo zypper --non-interactive install --no-recommends "${want[@]}" ;;
        debian) sudo DEBIAN_FRONTEND=noninteractive apt-get install -y "${want[@]}" ;;
    esac
}

version_ge() { [ "$(printf '%s\n%s\n' "$2" "$1" | sort -V | head -n1)" = "$2" ]; }

# a key=value line in an ini file's [section], changing only that line
ini_set() {  # file section key value
    local f="$1" s="$2" k="$3" v="$4"
    mkdir -p "$(dirname "$f")"; touch "$f"
    python3 - "$f" "$s" "$k" "$v" <<'PY'
import sys
f, sec, key, val = sys.argv[1:]
lines = open(f).read().splitlines()
out, cur, done, seen = [], None, False, False
for l in lines:
    t = l.strip()
    if t.startswith("[") and t.endswith("]"):
        if cur == sec and not done:
            out.append(f"{key}={val}"); done = True
        cur = t[1:-1]; seen = seen or cur == sec
    elif cur == sec and t.split("=", 1)[0].strip() == key:
        if not done: out.append(f"{key}={val}"); done = True
        continue
    out.append(l)
if not done:
    if not seen: out += ["", f"[{sec}]"]
    out.append(f"{key}={val}")
open(f, "w").write("\n".join(out).lstrip("\n") + "\n")
PY
}

# ── the choices ─────────────────────────────────────────────────────
if [ "$MODE" = menu ] && [ $UI = plain ] && [ -n "$FAMILY" ] && [ -r "$TTY" ]; then
    if ui_yesno "$TITLE" "The menu needs whiptail. Install it ($(pkgs_whiptail))?" yes; then
        pkg_install $(pkgs_whiptail) >> "$LOG" 2>&1 && command -v whiptail >/dev/null && UI=whiptail
    fi
fi

if [ "$MODE" != update ]; then
    support="supported"
    [ -z "$FAMILY" ] && support="NOT supported: no pacman, dnf, zypper or apt (packages must be installed by hand)"
    $HAS_SYSTEMD || support="$support; WITHOUT systemd (logind, timedatectl… are needed: expect problems)"
    ui_msg "$TITLE" "Flamingo: GNOME's desktop and Settings, remade for pleamar-wm.

Distribution: $DISTRO ($support)

This installs pleamar and pleamar-wm (built from source in ~/.local, by pleamar's own installer), the Flamingo shell in ~/.config/pleamar, and the extras you choose next. It asks for your password (sudo) for packages and system files.

Log: $LOG"
    if [ -z "$FAMILY" ] && ! ui_yesno "$TITLE" "Your distribution is not supported by this installer. Continue anyway (the package steps will only list what to install)?" no; then exit 1; fi

    CHOICES=$(ui_check "$TITLE" "What to install (Space toggles, Enter goes on):" \
        pleamar  "pleamar + pleamar-wm (build or update)"            on \
        session  "pleamar-wm on the login screen (sudo)"             on \
        extras   "Power Mode, Bluetooth, Device Security packages"   on \
        shells   "pkexec fix: pleamar's shell in /etc/shells (sudo)" on \
        hotkeys  "laptop brightness keys: a udev rule (sudo)"        on \
        darkly   "Darkly Qt style + KDE colours for Qt apps"         off \
        matugen  "matugen: the Adaptive style (colours from the wallpaper)" off \
        walls    "GNOME's wallpapers (download, ~60 MB)"             off \
        command  "the 'flamingo' command (flamingo update)"          on)
    has() { printf '%s\n' "$CHOICES" | grep -qx "$1"; }
    ICONS=$(ui_radio "$TITLE" "Icon theme:" adwaita \
        adwaita "Adwaita (GNOME's)" \
        adwair  "Adwair (WhiteSur's look on Adwaita)" \
        keep    "Keep the current one")
    CURSOR=$(ui_radio "$TITLE" "Cursor theme:" adwaita \
        adwaita       "Adwaita (GNOME's)" \
        bibata        "Bibata Modern Classic (black)" \
        bibata-ice    "Bibata Modern Ice (white)" \
        keep          "Keep the current one")
    summary="Distribution: $DISTRO
Choices: $(printf '%s ' $CHOICES)
Icons: $ICONS · Cursor: $CURSOR
Flamingo: $DEST"
    ui_yesno "$TITLE" "Ready to install:

$summary

Go on?" yes || exit 1
else
    CHOICES="command"
    has() { printf '%s\n' "$CHOICES" | grep -qx "$1"; }
    ICONS=keep; CURSOR=keep
fi
clear 2>/dev/null || true

# sudo once, kept alive while this runs
if [ -n "$FAMILY" ] && [ "$MODE" != update ]; then
    step "sudo (for packages and system files)"
    sudo -v < "$TTY" || die "sudo is needed"
    ( while kill -0 $$ 2>/dev/null; do sudo -n true 2>/dev/null; sleep 50; done ) &
fi

# ── 1. Flamingo's packages ──────────────────────────────────────────
step "Flamingo's packages"
pkg_install $(pkgs_core) || warn "some packages did not install (see above)"
if has extras; then
    pkg_install $(pkgs_extra) || warn "some optional packages did not install"
    if $HAS_SYSTEMD; then
        for s in bluetooth power-profiles-daemon; do
            systemctl list-unit-files "$s.service" >/dev/null 2>&1 && ! systemctl is-enabled -q "$s" 2>/dev/null \
                && sudo systemctl enable --now "$s" >> "$LOG" 2>&1 && ok "enabled $s"
        done
    fi
fi
if $HAS_SYSTEMD && ! systemctl is-active -q NetworkManager 2>/dev/null; then
    warn "NetworkManager is not running: Settings' Wi-Fi and Network pages need it (sudo systemctl enable --now NetworkManager, if nothing else manages your network)"
fi

# ── 2. pleamar and pleamar-wm ──────────────────────────────────────
if has pleamar; then
    step "pleamar and pleamar-wm"
    pkg_install $(pkgs_pleamar_build) || warn "some of pleamar's build packages did not install"
    export PATH="$HOME/.cargo/bin:$BIN:$PATH"
    rust=$(cargo --version 2>/dev/null | awk '{print $2}')
    if [ -z "$rust" ] || ! version_ge "$rust" "$MIN_RUST"; then
        if [ -z "$rust" ] && [ $FAMILY != debian ]; then
            case $FAMILY in arch) pkg_install rust ;; fedora|suse) pkg_install cargo ;; esac
            rust=$(cargo --version 2>/dev/null | awk '{print $2}')
        fi
        if [ -z "$rust" ] || ! version_ge "$rust" "$MIN_RUST"; then
            echo "  Rust ${rust:-(none)} is older than pleamar needs ($MIN_RUST): installing rustup's in ~/.rustup and ~/.cargo"
            rs=$(mktemp)
            curl -fsSL https://sh.rustup.rs -o "$rs" && sh "$rs" -y --profile minimal >> "$LOG" 2>&1 \
                && [ -f "$HOME/.cargo/env" ] && . "$HOME/.cargo/env" && ok "rust $(cargo --version | awk '{print $2}')" \
                || warn "rustup did not install: pleamar may not build"
            rm -f "$rs"
        fi
    fi
    if command -v pleamar-update >/dev/null; then
        echo "  pleamar is installed: updating it (pleamar-update)"
        pleamar-update < "$TTY" || warn "pleamar-update did not finish"
    else
        curl -fsSL "$PLEAMAR_INSTALLER" -o "$WORK/pleamar-install.sh" || die "could not download pleamar's installer"
        sh "$WORK/pleamar-install.sh" < "$TTY" || die "pleamar's installer did not finish (see above)"
    fi
    command -v pleamar-wm >/dev/null && ok "$(pleamar --version 2>/dev/null | head -1)"
fi
command -v pleamar >/dev/null || [ -x "$BIN/pleamar" ] || warn "pleamar is not installed: Flamingo needs it"

# ── 3. Flamingo ─────────────────────────────────────────────────────
step "Flamingo"
# run from a clone (bash installer.sh), not through a pipe (curl … | bash)
here=""
[ -f "${BASH_SOURCE[0]:-}" ] && here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
if [ -e "$DEST" ]; then
    real=$(cd "$DEST" && pwd -P)
    if [ "$MODE" != update ] && [ -d "$real/.git" ]; then
        git -C "$real" pull --ff-only >> "$LOG" 2>&1 && ok "updated $real" || warn "could not pull $real (local changes?)"
    else
        ok "in $real"
    fi
elif [ -n "$here" ] && [ -f "$here/session.plm" ] && [ -d "$here/settings" ]; then
    mkdir -p "$(dirname "$DEST")"
    ln -s "$here" "$DEST" && ok "linked $DEST → $here"
else
    case "$FLAMINGO_REPO" in *CHANGE-ME*) die "set FLAMINGO_REPO to Flamingo's git URL, or run installer.sh from a clone" ;; esac
    mkdir -p "$(dirname "$DEST")"
    git clone --branch "$FLAMINGO_BRANCH" "$FLAMINGO_REPO" "$DEST" || die "could not clone $FLAMINGO_REPO"
    ok "cloned into $DEST"
fi
SRC=$(cd "$DEST" && pwd -P)

# the window manager's scene
if [ -L "$CONF/wm" ] || [ ! -e "$CONF/wm" ]; then
    ln -sfn shells/flamingo "$CONF/wm" && ok "~/.config/pleamar/wm → shells/flamingo"
else
    mv -f "$CONF/wm" "$CONF/wm.before-flamingo" && ln -sfn shells/flamingo "$CONF/wm" \
        && ok "~/.config/pleamar/wm → shells/flamingo (the old one: wm.before-flamingo)"
fi

# keys.conf: Flamingo's block, once (Settings edits it afterwards)
keys="$CONF/keys.conf"
[ -f "$keys" ] || printf '# Your key bindings (pleamar-wm keys).\ndefaults\n' > "$keys"
if grep -q '^# ---- Flamingo' "$keys"; then
    ok "keys.conf has Flamingo's block"
else
    [ -f "$keys.before-flamingo" ] || cp "$keys" "$keys.before-flamingo"
    { echo; cat "$SRC/tools/keys-flamingo.conf"; } >> "$keys" && ok "keys.conf: Flamingo's block added (backup: keys.conf.before-flamingo)"
fi
# a key binding hold left by Settings (docs/deploy.md §9)
[ -f "$keys.flamingo-hold" ] && [ ! -s "$keys" ] && mv -f "$keys.flamingo-hold" "$keys"

# autostart: no Marea, no swaybg, no second polkit agent (Flamingo is all three)
auto="$CONF/autostart"
if [ -f "$auto" ]; then
    if grep -Ev '^[[:space:]]*#' "$auto" | grep -Eq 'marea start|swaybg|polkit'; then
        [ -f "$auto.before-flamingo" ] || cp "$auto" "$auto.before-flamingo"
        awk '!/^[[:space:]]*#/ && (/marea start/ || /swaybg/ || /polkit/) { print "# replaced by Flamingo: " $0; next } { print }' \
            "$auto" > "$auto.flamingo.tmp" \
            && { cmp -s "$auto.flamingo.tmp" "$auto" || mv -f "$auto.flamingo.tmp" "$auto"; }
        rm -f "$auto.flamingo.tmp"
        ok "autostart: Marea, swaybg and the polkit agent turned off (backup: autostart.before-flamingo)"
    else
        ok "autostart is ready"
    fi
fi

# ── 4. the flamingo command ─────────────────────────────────────────
if has command; then
    step "the flamingo command"
    mkdir -p "$BIN"
    printf '#!/bin/sh\n# Flamingo'"'"'s command: the real one is in the repository (tools/flamingo-cli.sh)\nexec sh "${XDG_CONFIG_HOME:-$HOME/.config}/pleamar/shells/flamingo/tools/flamingo-cli.sh" "$@"\n' > "$BIN/flamingo"
    chmod 755 "$BIN/flamingo" && ok "$BIN/flamingo (flamingo update, flamingo settings, flamingo version)"
    case ":$PATH:" in *":$BIN:"*) ;; *) warn "$BIN is not in your PATH: add it to your shell's profile" ;; esac
fi

[ "$MODE" = update ] && { step "updated"; rewarn; exit 0; }

# ── 5. system files (sudo) ─────────────────────────────────────────
if has session; then
    step "pleamar-wm on the login screen"
    if command -v pleamar-update >/dev/null; then pleamar-update --session < "$TTY" || warn "pleamar-update --session did not finish"
    else warn "pleamar-update is not installed: no login-screen session"; fi
fi
if has shells; then
    step "pkexec: pleamar's shell wrapper in /etc/shells"
    sh_name=$(basename "$(getent passwd "$(id -un)" | cut -d: -f7)")
    wrapper="$DATA/pleamar-wm/shell/$sh_name"
    if grep -qxF "$wrapper" /etc/shells; then ok "already there"
    else echo "$wrapper" | sudo tee -a /etc/shells > /dev/null && ok "added $wrapper"; fi
fi
if has hotkeys; then
    step "laptop brightness keys (udev)"
    sudo install -m 644 "$SRC/tools/70-flamingo-hotkeys.rules" /etc/udev/rules.d/ \
        && { sudo udevadm control --reload 2>/dev/null && sudo udevadm trigger -s input 2>/dev/null; \
             ok "rule installed (in effect now, or from the next boot)"; } \
        || warn "could not install the udev rule"
fi

# ── 6. themes ───────────────────────────────────────────────────────
gs() { gsettings set "$@" 2>> "$LOG" || warn "gsettings set $* failed"; }
case $ICONS in
    adwaita)
        step "icons: Adwaita"
        pkg_install adwaita-icon-theme >/dev/null
        gs org.gnome.desktop.interface icon-theme Adwaita
        ini_set "${XDG_CONFIG_HOME:-$HOME/.config}/kdeglobals" Icons Theme Adwaita
        ok "Adwaita" ;;
    adwair)
        step "icons: Adwair"
        rm -rf "$WORK/Adwair"
        if git clone --depth 1 "$ADWAIR_REPO" "$WORK/Adwair" >> "$LOG" 2>&1 \
            && (cd "$WORK/Adwair" && bash ./install.sh) >> "$LOG" 2>&1; then
            gs org.gnome.desktop.interface icon-theme Adwair
            ini_set "${XDG_CONFIG_HOME:-$HOME/.config}/kdeglobals" Icons Theme Adwair
            ok "Adwair, in $DATA/icons/Adwair"
        else warn "Adwair did not install (see $LOG)"; fi ;;
esac
case $CURSOR in
    adwaita)
        step "cursor: Adwaita"
        [ $FAMILY = arch ] && pkg_install adwaita-cursors >/dev/null
        gs org.gnome.desktop.interface cursor-theme Adwaita
        ok "Adwaita" ;;
    bibata|bibata-ice)
        name="Bibata-Modern-Classic"; [ $CURSOR = bibata-ice ] && name="Bibata-Modern-Ice"
        step "cursor: $name"
        mkdir -p "$DATA/icons"
        if curl -fsSL "$BIBATA_URL/$name.tar.xz" -o "$WORK/$name.tar.xz" && tar -xJf "$WORK/$name.tar.xz" -C "$DATA/icons"; then
            gs org.gnome.desktop.interface cursor-theme "$name"
            ok "$name, in $DATA/icons/$name"
        else warn "Bibata did not download"; fi ;;
esac
if [ "$CURSOR" != keep ]; then
    # pleamar-wm reads ~/.icons/default (the shell keeps it on gsettings' too)
    python3 "$SRC/tools/cursor-theme.py" >> "$LOG" 2>&1 && ok "pleamar-wm's pointer follows it from the next login"
fi

if has darkly; then
    step "Darkly (Qt style)"
    pkg_install $(pkgs_qt) || warn "KDE's platform integration did not install: Qt apps keep their own colours"
    installed=false
    case $FAMILY in
        arch)
            helper=""; for h in paru yay; do command -v $h >/dev/null && { helper=$h; break; }; done
            if [ -n "$helper" ]; then $helper -S --needed --noconfirm darkly-bin < "$TTY" && installed=true; fi ;;
        fedora)
            sudo dnf copr enable -y deltacopy/darkly >> "$LOG" 2>&1 && sudo dnf install -y darkly && installed=true ;;
    esac
    if ! $installed && [ $FAMILY = debian ] && ! pkg_available libkf6coreaddons-dev; then
        warn "Darkly needs KDE Frameworks 6, which $DISTRO does not have (Debian 13 and Ubuntu 25.04 do): skipped"
        installed=skip
    fi
    if [ "$installed" = false ]; then
        echo "  building Darkly from source (Qt 6)…"
        case $FAMILY in
            arch) pkg_install git cmake extra-cmake-modules kdecoration qt6-declarative kcoreaddons kcmutils kcolorscheme kconfig kguiaddons kiconthemes kwindowsystem frameworkintegration kirigami gcc make ;;
            fedora) pkg_install git cmake extra-cmake-modules gcc-c++ kf6-kcolorscheme-devel kf6-kguiaddons-devel kf6-ki18n-devel kf6-kiconthemes-devel kf6-kirigami-devel kf6-kcmutils-devel kf6-frameworkintegration-devel kf6-kwindowsystem-devel kf6-kconfig-devel kf6-kcoreaddons-devel kdecoration-devel qt6-qtbase-devel qt6-qtdeclarative-devel libepoxy-devel ;;
            suse) pkg_install git ninja cmake gcc-c++ kf6-extra-cmake-modules kf6-kconfig-devel kf6-frameworkintegration-devel kf6-kconfigwidgets-devel kf6-kguiaddons-devel kf6-ki18n-devel kf6-kiconthemes-devel kf6-kwindowsystem-devel kf6-kcolorscheme-devel kf6-kcoreaddons-devel kf6-kcmutils-devel kf6-kirigami-devel qt6-base-devel qt6-quick-devel qt6-widgets-devel kdecoration6-devel libepoxy-devel ;;
            debian) pkg_install git build-essential cmake extra-cmake-modules kf6-extra-cmake-modules gettext qt6-base-dev qt6-declarative-dev qt6-svg-dev libkf6coreaddons-dev libkf6colorscheme-dev libkf6config-dev libkf6configwidgets-dev libkf6guiaddons-dev libkf6i18n-dev libkf6iconthemes-dev libkf6windowsystem-dev libkf6kcmutils-dev libkirigami-dev libkf6style-dev libkdecorations3-dev ;;
        esac
        rm -rf "$WORK/Darkly"
        if git clone --single-branch --depth 1 "$DARKLY_REPO" "$WORK/Darkly" >> "$LOG" 2>&1 \
            && (cd "$WORK/Darkly" && bash ./install.sh QT6) 2>&1 | tee -a "$LOG" | tail -n 3; then
            ls /usr/lib*/qt6/plugins/styles/darkly6.so* /usr/lib/*/qt6/plugins/styles/darkly6.so* >/dev/null 2>&1 && installed=true
        fi
    fi
    if [ "$installed" = true ]; then
        ini_set "${XDG_CONFIG_HOME:-$HOME/.config}/kdeglobals" KDE widgetStyle Darkly
        # Qt reads kdeglobals through KDE's platform theme (pleamar-session loads env-pleamar)
        envf="${XDG_CONFIG_HOME:-$HOME/.config}/uwsm/env-pleamar"
        mkdir -p "$(dirname "$envf")"; touch "$envf"
        grep -q '^export QT_QPA_PLATFORMTHEME=' "$envf" \
            || echo 'export QT_QPA_PLATFORMTHEME=kde  # Flamingo: Qt programs take kdeglobals'"'"' style and colours' >> "$envf"
        ok "Darkly is the Qt style (Qt programs started after the next login)"
    elif [ "$installed" = false ]; then
        warn "Darkly did not install (see $LOG)"
    fi
fi

if has matugen; then
    step "matugen (Appearance › Adaptive)"
    if command -v matugen >/dev/null; then
        ok "already installed: $(matugen --version 2>/dev/null)"
    else
        # Arch has it in extra; elsewhere it is not packaged: matugen's own
        # release binary (x86_64 only), else cargo
        [ "$FAMILY" = arch ] && pkg_install matugen >/dev/null
        if ! command -v matugen >/dev/null && [ "$(uname -m)" = x86_64 ]; then
            tag=$(curl -fsSLI -o /dev/null -w '%{url_effective}' "$MATUGEN_RELEASES/latest" 2>>"$LOG" | sed 's#.*/tag/##')
            rm -rf "$WORK/matugen"; mkdir -p "$WORK/matugen" "$HOME/.local/bin"
            if [ -n "$tag" ] && curl -fsSL "$MATUGEN_RELEASES/download/$tag/matugen-${tag#v}-x86_64.tar.gz" 2>>"$LOG" \
                    | tar xz -C "$WORK/matugen" 2>>"$LOG" && [ -f "$WORK/matugen/matugen" ]; then
                install -m 755 "$WORK/matugen/matugen" "$HOME/.local/bin/matugen"
            fi
        fi
        if ! command -v matugen >/dev/null && [ ! -x "$HOME/.local/bin/matugen" ] && command -v cargo >/dev/null; then
            echo "  building matugen with cargo (a few minutes)…"
            cargo install --locked --root "$HOME/.local" matugen >> "$LOG" 2>&1
        fi
        if [ -x "$HOME/.local/bin/matugen" ] || command -v matugen >/dev/null; then
            ok "matugen $("$(command -v matugen || echo "$HOME/.local/bin/matugen")" --version 2>/dev/null | awk '{print $2}'): Settings › Appearance › Adaptive"
        else
            warn "matugen did not install: the Adaptive style stays unavailable (see $LOG)"
        fi
    fi
fi

if has walls; then
    step "GNOME's wallpapers"
    pkg_install $(pkgs_walls) || true
    out="$DATA/wallpapers/gnome"
    mkdir -p "$out"
    if curl -fL --progress-bar "$BACKGROUNDS_URL" -o "$WORK/gnome-backgrounds.tar.gz"; then
        rm -rf "$WORK/gnome-backgrounds"; mkdir -p "$WORK/gnome-backgrounds"
        tar -xzf "$WORK/gnome-backgrounds.tar.gz" -C "$WORK/gnome-backgrounds" --strip-components=1
        n=0
        for f in "$WORK"/gnome-backgrounds/backgrounds/*; do
            b=$(basename "$f"); stem="${b%.*}"
            case "$b" in *-thumbnail.*|*.xml*|meson.build) continue ;; esac
            [ -f "$out/$stem.png" ] && { n=$((n + 1)); continue; }
            case "$b" in
                *.jxl) command -v djxl >/dev/null && djxl "$f" "$out/$stem.png" >> "$LOG" 2>&1 && n=$((n + 1)) ;;
                *.svg) command -v rsvg-convert >/dev/null && rsvg-convert -w 3840 "$f" -o "$out/$stem.png" >> "$LOG" 2>&1 && n=$((n + 1)) ;;
                *.png|*.jpg|*.jpeg|*.webp) cp "$f" "$out/" && n=$((n + 1)) ;;
            esac
        done
        ok "$n wallpapers in $out"
        command -v djxl >/dev/null || warn "djxl (libjxl) is missing: GNOME's .jxl wallpapers were skipped"
        # GNOME's default, when the current one is not a picture pleamar can draw
        cur=$(gsettings get org.gnome.desktop.background picture-uri 2>/dev/null | tr -d "'")
        case "$cur" in
            *.png|*.jpg|*.jpeg|*.webp|*.gif) ;;
            *) if [ -f "$out/adwaita-l.png" ]; then
                   gs org.gnome.desktop.background picture-uri "file://$out/adwaita-l.png"
                   gs org.gnome.desktop.background picture-uri-dark "file://$out/adwaita-d.png"
                   ok "GNOME's Adwaita wallpaper set"
               fi ;;
        esac
    else
        warn "the wallpapers did not download"
    fi
fi

# ── done ────────────────────────────────────────────────────────────
step "done"
rewarn
msg="Flamingo is installed.

Log out and choose «pleamar-wm» on the login screen (or run pleamar-session from a text console).

Update later with:  flamingo update
Settings:           flamingo settings
Requirements and details: $SRC/docs/deploy.md"
[ ${#WARNINGS[@]} -gt 0 ] && msg="$msg

${#WARNINGS[@]} warning(s): see above and $LOG"
UI_SAVE=$UI; [ "$MODE" = menu ] || UI=plain
ui_msg "$TITLE" "$msg"
UI=$UI_SAVE
exit 0
}
