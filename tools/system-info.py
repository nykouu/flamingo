#!/usr/bin/env python3
"""Flamingo Settings › System › About: what the machine is, as KEY=VALUE
lines (GNOME's cc-system-details-window reads the same places):

  name, os, model, memory, cpu, gpu, disk, kernel, firmware, windowing, desktop
"""
import os
import re
import shutil
import subprocess


def read(path):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return ""


def run(*cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=3).stdout.strip()
    except Exception:
        return ""


def size(n):
    # GNOME shows sizes in SI units (g_format_size)
    for unit in ("B", "kB", "MB", "GB", "TB", "PB"):
        if n < 1000 or unit == "PB":
            return f"{n:.1f} {unit}".replace(".0 ", " ")
        n /= 1000


def os_name():
    rel = {}
    for line in read("/etc/os-release").splitlines():
        k, _, v = line.partition("=")
        rel[k] = v.strip().strip('"')
    return rel.get("PRETTY_NAME") or rel.get("NAME") or "Linux"


def model():
    vendor = read("/sys/class/dmi/id/sys_vendor")
    product = read("/sys/class/dmi/id/product_name")
    version = read("/sys/class/dmi/id/product_version")
    s = " ".join(x for x in (vendor, product) if x and x.lower() not in ("to be filled by o.e.m.", "system product name"))
    if version and version.lower() not in ("1.0", "to be filled by o.e.m.", "") and version not in s:
        s += " " + version
    return s.strip()


def memory():
    m = re.search(r"MemTotal:\s+(\d+) kB", read("/proc/meminfo"))
    if not m:
        return ""
    gib = int(m.group(1)) / 1024 / 1024
    return f"{gib:.1f} GiB"


def cpu():
    names = re.findall(r"^model name\s*:\s*(.*)$", read("/proc/cpuinfo"), re.M)
    if not names:
        return ""
    name = re.sub(r"\s+", " ", names[0])
    name = re.sub(r"\((R|TM)\)", lambda m: "®" if m.group(1) == "R" else "™", name)
    return f"{name} × {len(names)}"


def gpu():
    out = []
    if shutil.which("lspci"):
        for line in run("lspci", "-mm").splitlines():
            m = re.match(r'^\S+ "(VGA compatible controller|3D controller|Display controller)" "([^"]*)" "([^"]*)"', line)
            if m:
                vendor = m.group(2).replace(" Corporation", "").replace("Advanced Micro Devices, Inc. [AMD/ATI]", "AMD")
                out.append(f"{vendor} {m.group(3)}")
    return " / ".join(out)


def disk():
    total = 0
    for dev in os.listdir("/sys/block") if os.path.isdir("/sys/block") else []:
        if dev.startswith(("loop", "ram", "zram", "dm-", "sr")):
            continue
        if read(f"/sys/block/{dev}/removable") == "1":
            continue
        sectors = read(f"/sys/block/{dev}/size")
        if sectors.isdigit():
            total += int(sectors) * 512
    return size(total) if total else ""


def main():
    name = run("hostnamectl", "--pretty") or read("/etc/hostname")
    info = {
        "name": name,
        "os": os_name(),
        "model": model(),
        "memory": memory(),
        "cpu": cpu(),
        "gpu": gpu(),
        "disk": disk(),
        "kernel": "Linux " + os.uname().release,
        "firmware": read("/sys/class/dmi/id/bios_version"),
        "windowing": "Wayland",
        "desktop": "Flamingo (pleamar-wm)",
    }
    for k, v in info.items():
        print(f"{k}={v}")


if __name__ == "__main__":
    main()
