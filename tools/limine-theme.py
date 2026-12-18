#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Flamingo: Limine's boot menu in the style's colours (Appearance › Adapt
Applications › Limine). Runs as root: the installer puts a root-owned copy
in /usr/local/libexec/flamingo-limine-theme, and polkit
(org.flamingo.limine-theme) lets the active user run it through pkexec
without a password, as the style changes.

  flamingo-limine-theme set KEY=VALUE…   those options in every limine.conf
  flamingo-limine-theme restore          each one as it was before Flamingo
  flamingo-limine-theme status           the files found, and whether each
                                         can be edited

It only writes Limine's colour options (CONFIG.md: term_palette,
term_palette_bright, term_background, term_foreground,
term_background_bright, term_foreground_bright, interface_branding_colour,
interface_help_colour, backdrop), each value checked as hexadecimal, and
`wallpaper=none`, which takes the wallpaper lines out (kept, as the rest,
for `restore`). They
are global options: the lines before the first menu entry. Flamingo's go
in one block there, after a comment that names it; what those keys said
before is kept in /var/lib/flamingo/limine-theme.json and put back by
`restore`.

A limine.conf whose hash is enrolled in Limine's EFI program (`limine
enroll-config`) would make Limine stop at boot once changed: such a file is
enrolled again with the new hash (`limine enroll-config`), and left alone
when that cannot be done (no `limine` or `b2sum`, or Secure Boot on: the
program's signature would no longer match).
"""
import glob
import json
import os
import re
import subprocess
import sys

KEYS = {
    "term_palette": r"[0-9a-fA-F]{6}(;[0-9a-fA-F]{6}){7}",
    "term_palette_bright": r"[0-9a-fA-F]{6}(;[0-9a-fA-F]{6}){7}",
    "term_background": r"[0-9a-fA-F]{6}",          # RRGGBB: the transparency is added here
    "term_foreground": r"[0-9a-fA-F]{6}",
    "term_background_bright": r"[0-9a-fA-F]{6}",
    "term_foreground_bright": r"[0-9a-fA-F]{6}",
    "interface_branding_colour": r"[0-9a-fA-F]{6}",
    "interface_help_colour": r"[0-9a-fA-F]{6}",
    "backdrop": r"[0-9a-fA-F]{6}",
    # (none: the wallpaper lines taken out, kept for `restore`)
    "wallpaper": r"none",
}
# (each key's alias, which is the same option)
ALIAS = {"interface_branding_color": "interface_branding_colour", "interface_help_color": "interface_help_colour"}
MARK = "# Flamingo (Appearance › Adapt Applications): the style's colours"
STATE = "/var/lib/flamingo/limine-theme.json"
SIG = b"++CONFIG_B2SUM_SIGNATURE++"


def esps():
    out = []
    for m in ("/boot", "/efi", "/boot/efi"):
        if os.path.isdir(m) and m not in out:
            out.append(m)
    return out


def configs():
    """Every limine.conf where Limine looks (CONFIG.md), on the ESP or /boot."""
    found = []
    for root in esps():
        for rel in ("EFI/limine/limine.conf", "EFI/BOOT/limine.conf", "boot/limine/limine.conf", "boot/limine.conf",
                    "limine/limine.conf", "limine.conf"):
            p = os.path.join(root, rel)
            if os.path.isfile(p):
                real = os.path.realpath(p)
                if real not in found:
                    found.append(real)
    return found


def efi_programs():
    progs = []
    for root in esps():
        for g in ("EFI/*/*.EFI", "EFI/*/*.efi"):
            for p in glob.glob(os.path.join(root, g)):
                try:
                    with open(p, "rb") as f:
                        data = f.read()
                except OSError:
                    continue
                at = data.find(SIG)
                if at >= 0:
                    progs.append((p, data[at + len(SIG):at + len(SIG) + 128]))
    return progs


def secure_boot():
    for p in glob.glob("/sys/firmware/efi/efivars/SecureBoot-*"):
        try:
            with open(p, "rb") as f:
                return f.read()[-1:] == b"\x01"
        except OSError:
            pass
    return False


def b2sum(path):
    r = subprocess.run(["b2sum", path], capture_output=True, text=True)
    return r.stdout.split()[0] if r.returncode == 0 and r.stdout else None


def enrolled_for(conf):
    """The Limine programs whose enrolled hash is this file's."""
    h = b2sum(conf)
    if not h:
        return []
    return [p for p, got in efi_programs() if got.decode("ascii", "replace").lower() == h]


def enrolled_any():
    return [p for p, got in efi_programs() if got.strip(b"0") and re.fullmatch(rb"[0-9a-fA-F]{128}", got)]


def can_edit(conf):
    """(ok, why not, the programs to enroll again)"""
    progs = enrolled_for(conf) if subprocess.run(["sh", "-c", "command -v b2sum"], capture_output=True).returncode == 0 else None
    if progs is None:
        if enrolled_any():
            return False, "a Limine program has an enrolled config hash, and b2sum is missing", []
        return True, "", []
    if progs:
        if secure_boot():
            return False, "its hash is enrolled and Secure Boot is on (Limine's signature would no longer match)", []
        if subprocess.run(["sh", "-c", "command -v limine"], capture_output=True).returncode != 0:
            return False, "its hash is enrolled and the limine program is missing to enroll it again", []
    return True, "", progs


def load_state():
    try:
        with open(STATE) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_state(st):
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    tmp = STATE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(st, f, indent=1)
    os.replace(tmp, STATE)


def key_of(line):
    m = re.match(r"\s*([A-Za-z_]+)\s*:", line)
    if not m:
        return None
    k = m.group(1).lower()
    return ALIAS.get(k, k)


def split(text):
    lines = text.split("\n")
    first = next((i for i, l in enumerate(lines) if l.lstrip().startswith("/")), len(lines))
    return lines[:first], lines[first:]


def write_atomic(path, text):
    tmp = path + ".flamingo.tmp"
    with open(tmp, "w") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def enroll(progs, conf):
    h = b2sum(conf)
    for p in progs:
        subprocess.run(["limine", "enroll-config", p, h], check=True, capture_output=True)


def set_keys(values):
    st = load_state()
    for conf in configs():
        ok, why, progs = can_edit(conf)
        if not ok:
            print("left alone: %s (%s)" % (conf, why))
            continue
        with open(conf, errors="replace") as f:
            text = f.read()
        head, rest = split(text)
        kept = st.setdefault(conf, {})
        has_wall = any(key_of(l) == "wallpaper" for l in head)
        old_tt = None
        out = []
        in_block = False
        for l in head:
            if l.strip() == MARK:
                in_block = True
                continue
            k = key_of(l)
            if k == "term_background":
                m = re.search(r":\s*([0-9a-fA-F]{2})[0-9a-fA-F]{6}\s*$", l)
                old_tt = m.group(1) if m else old_tt
            if in_block and k in KEYS:
                continue
            in_block = False
            if k in KEYS and k in values:
                if k not in kept:
                    kept[k] = l
                elif k == "wallpaper" and l not in (kept[k] or "").split("\n"):
                    # (several wallpapers, Limine picking one: all kept)
                    kept[k] = (kept[k] + "\n" + l) if kept[k] else l
                continue
            out.append(l)
        for k in values:
            kept.setdefault(k, None)
        block = [MARK]
        for k, v in values.items():
            if v == "none":
                continue
            if k == "term_background":
                # (no wallpaper: no see-through box over the backdrop)
                v = ("00" if values.get("wallpaper") == "none" else old_tt or ("80" if has_wall else "00")) + v
            block.append("%s: %s" % (k, v))
        # (after the file's leading comments and blank lines)
        at = 0
        while at < len(out) and (out[at].strip() == "" or out[at].lstrip().startswith("#")):
            at += 1
        new = "\n".join(out[:at] + block + out[at:] + rest)
        if new != text:
            write_atomic(conf, new)
            if progs:
                enroll(progs, conf)
            print("written: %s" % conf)
    save_state(st)


def restore():
    st = load_state()
    for conf, kept in st.items():
        if not os.path.isfile(conf):
            continue
        ok, why, progs = can_edit(conf)
        if not ok:
            print("left alone: %s (%s)" % (conf, why))
            continue
        with open(conf, errors="replace") as f:
            text = f.read()
        head, rest = split(text)
        out, in_block, at = [], False, None
        for l in head:
            if l.strip() == MARK:
                in_block, at = True, len(out)
                continue
            if in_block and key_of(l) in KEYS:
                continue
            in_block = False
            out.append(l)
        back = [l for l in kept.values() if l]
        if at is None:
            at = len(out)
        new = "\n".join(out[:at] + back + out[at:] + rest)
        if new != text:
            write_atomic(conf, new)
            if progs:
                enroll(progs, conf)
            print("restored: %s" % conf)
    try:
        os.remove(STATE)
    except OSError:
        pass


def main(a):
    if os.geteuid() != 0:
        sys.exit("flamingo-limine-theme: run it as root (pkexec)")
    if not a or a[0] == "status":
        for c in configs():
            ok, why, progs = can_edit(c)
            print("%s: %s" % (c, "can be edited" + (" (enrolled again)" if progs else "") if ok else why))
        return
    if a[0] == "set":
        values = {}
        for kv in a[1:]:
            k, _, v = kv.partition("=")
            k = ALIAS.get(k, k)
            if k not in KEYS or not re.fullmatch(KEYS[k], v):
                sys.exit("flamingo-limine-theme: not a colour option: " + kv)
            values[k] = v.lower()
        if values:
            set_keys(values)
        return
    if a[0] == "restore":
        restore()
        return
    sys.exit("flamingo-limine-theme: set KEY=VALUE… | restore | status")


if __name__ == "__main__":
    main(sys.argv[1:])
