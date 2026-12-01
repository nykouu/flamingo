#!/usr/bin/env python3
"""Flamingo Settings › Privacy & Security › Device Security
(gnome-control-center 51: panels/privacy/firmware-security/), from fwupd.

  fw-security.py state     JSON {available, hsi (0-5, -1 unavailable), secure_boot (active |
                           problems | off), events: [{title, date, success, desc}], report}

The report is GNOME's "Copy Technical Report" text (cc-firmware-security-dialog.c).
"""
import json
import os
import platform
import re
import subprocess
import sys
import time

FLAG_DESC_OEM_FW = ("This issue could have been caused by a change in UEFI firmware settings, an operating "
                    "system configuration change, or because of malicious software on this system.")
FLAG_DESC_FW = ("This issue could have been caused by a change in the UEFI firmware settings, or because of "
                "malicious software on this system.")
FLAG_DESC_OS = ("This issue could have been caused by an operating system configuration change, or because of "
                "malicious software on this system.")


def prop(name):
    try:
        out = subprocess.run(["gdbus", "call", "--system", "-d", "org.freedesktop.fwupd", "-o", "/", "-m",
                              "org.freedesktop.DBus.Properties.Get", "org.freedesktop.fwupd", name],
                             capture_output=True, text=True, timeout=10).stdout
        m = re.search(r"<'([^']*)'>", out)
        return m.group(1) if m else None
    except Exception:
        return None


def pad(title, n=50):
    return title + " " * max(n - (len(title) + 1), 0)


def read(path):
    try:
        return open(path).read().strip()
    except OSError:
        return ""


def os_name():
    try:
        for l in open("/etc/os-release"):
            if l.startswith("PRETTY_NAME="):
                return l.split("=", 1)[1].strip().strip('"')
    except OSError:
        pass
    return platform.system()


def cpu():
    try:
        for l in open("/proc/cpuinfo"):
            if l.startswith("model name"):
                return l.split(":", 1)[1].strip()
    except OSError:
        pass
    return ""


def event_desc(e):
    s = e.get("Description") or ""
    flags = e.get("Flags") or []
    if "success" in flags:
        return s
    if "action-contact-oem" in flags and "action-config-fw" in flags:
        return s + "\n\n" + FLAG_DESC_OEM_FW
    if "action-config-fw" in flags:
        return s + "\n\n" + FLAG_DESC_FW
    if "action-config-os" in flags:
        return s + "\n\n" + FLAG_DESC_OS
    return s


def main():
    hsi_str = prop("HostSecurityId")
    if hsi_str is None:
        print(json.dumps({"available": False}))
        return 0
    if hsi_str.startswith("HSI:INVALID"):
        hsi = -1
    else:
        m = re.match(r"HSI:(\d+)", hsi_str)
        hsi = int(m.group(1)) if m else -1
    try:
        d = json.loads(subprocess.run(["fwupdmgr", "security", "--json", "--force"], capture_output=True, text=True,
                                      timeout=60).stdout)
    except Exception:
        d = {}
    attrs = [a for a in d.get("SecurityAttributes", []) if "obsoleted" not in (a.get("Flags") or [])]
    by = {a.get("AppstreamId"): a for a in attrs}
    # fwupd <= 1.8.3 marked Uefi.SecureBoot as HSI-0: a failed one lowers the level
    sb = by.get("org.fwupd.hsi.Uefi.SecureBoot")
    pk = by.get("org.fwupd.hsi.Uefi.Pk")
    if sb and sb.get("HsiLevel") == 0 and "success" not in (sb.get("Flags") or []):
        hsi = 0
    sbf = (sb or {}).get("Flags") or []
    pkf = (pk or {}).get("Flags") or []
    if "success" in sbf and "success" in pkf:
        sbs = "active"
    elif (sb or {}).get("HsiResult") == "enabled":
        sbs = "problems"
    else:
        sbs = "off"

    events = []
    log = ""
    for e in d.get("SecurityEvents", []):
        if not e.get("AppstreamId") or not e.get("Name"):
            continue
        if not e.get("HsiResult") or not e.get("HsiResultFallback"):
            continue
        ok = "success" in (e.get("Flags") or [])
        date = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(int(e.get("Created", 0))))
        events.append({"title": e["Name"], "date": date, "success": ok, "desc": event_desc(e)})
        line = "  " + date + "   " + pad(e["Name"], 30)
        line = line + "Pass" if ok else line[:-2] + "! Fail"
        log += line + " (%s → %s)\n" % (e.get("HsiResultFallback"), e.get("HsiResult"))

    # the technical report
    r = "Device Security Report\n======================\n\n"
    r += "Report details\n"
    r += "  " + pad("Date generated:") + time.strftime("%Y-%m-%d %H:%M:%S") + "\n"
    r += "  " + pad("fwupd version:") + (prop("DaemonVersion") or "") + "\n\n"
    r += "System details\n"
    r += "  " + pad("Hardware model:") + read("/sys/class/dmi/id/sys_vendor") + " " + read("/sys/class/dmi/id/product_name") + "\n"
    r += "  " + pad("Processor:") + cpu() + "\n"
    r += "  " + pad("OS:") + os_name() + "\n"
    r += "  " + pad("Security level:") + hsi_str + "\n\n"
    for lvl in (1, 2, 3, 4, None):
        r += ("HSI-%d Tests\n" % lvl) if lvl else "Runtime Tests\n"
        for a in attrs:
            if a.get("HsiLevel") != lvl or a.get("AppstreamId") == "org.fwupd.hsi.SupportedCpu" or not a.get("Name"):
                continue
            line = "  " + pad(a["Name"] + ":")
            line = line + "Pass " if "success" in (a.get("Flags") or []) else line[:-2] + "! Fail "
            if a.get("HsiResult"):
                line += "(%s)" % a["HsiResult"]
            r += line + "\n"
        r += "\n"
    r += "Host security events\n" + log + "\n"
    r += "For information on the contents of this report, see https://fwupd.github.io/hsi.html"

    print(json.dumps({"available": True, "hsi": hsi, "hsi_str": hsi_str, "secure_boot": sbs, "events": events, "report": r}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
