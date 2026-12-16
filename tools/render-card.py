#!/usr/bin/env python3
"""Which card pleamar-wm should draw with: prints "high" or nothing.

pleamar-wm drives the monitors of one card, the one the firmware started on
(`boot_vga`, smithay's primary_gpu), but pleamar draws on the integrated one
whenever there is one (wgpu's LowPower). With the monitors on the other, the
card refuses every picture ("the card did not make a buffer of …: Invalid
argument") and the screens stay blank. PLEAMAR_GPU=high makes it draw on the
discrete one; this says when that is needed.

Vulkan is asked what each card is, as pleamar itself does: /sys does not say
whether an AMD or Intel card is integrated. tools/render-card.sh runs it at
each login (a laptop's switch can change the card between two).

  render-card.py            "high", or nothing
  render-card.py --explain  the cards, and why
"""
import ctypes
import glob
import os
import re
import struct
import sys

INTEGRATED, DISCRETE = 1, 2  # VkPhysicalDeviceType
KINDS = {0: "other", 1: "integrated", 2: "discrete", 3: "virtual", 4: "software"}


def monitors_card(drm="/sys/class/drm"):
    """(the PCI address of the card pleamar-wm opens, how many cards there are)"""
    cards = [c for c in glob.glob(os.path.join(drm, "card*")) if re.fullmatch(r"card\d+", os.path.basename(c))]
    cards.sort(key=lambda c: int(os.path.basename(c)[4:]))
    if not cards:
        return None, 0
    chosen = cards[0]
    for c in cards:
        try:
            with open(os.path.join(c, "device", "boot_vga")) as f:
                if f.read().strip() == "1":
                    chosen = c
                    break
        except OSError:
            pass
    return os.path.basename(os.path.realpath(os.path.join(chosen, "device"))), len(cards)


def vulkan_cards():
    """[(PCI address, kind, name)] of the cards Vulkan has"""
    vk = ctypes.CDLL("libvulkan.so.1")
    P = ctypes.c_void_p

    class App(ctypes.Structure):
        _fields_ = [("sType", ctypes.c_uint32), ("pNext", P), ("name", ctypes.c_char_p), ("version", ctypes.c_uint32),
                    ("engine", ctypes.c_char_p), ("engineVersion", ctypes.c_uint32), ("api", ctypes.c_uint32)]

    class Create(ctypes.Structure):
        _fields_ = [("sType", ctypes.c_uint32), ("pNext", P), ("flags", ctypes.c_uint32), ("app", ctypes.POINTER(App)),
                    ("nLayers", ctypes.c_uint32), ("layers", P), ("nExt", ctypes.c_uint32), ("ext", P)]

    class Bus(ctypes.Structure):  # VkPhysicalDevicePCIBusInfoPropertiesEXT
        _fields_ = [("sType", ctypes.c_uint32), ("pNext", P), ("domain", ctypes.c_uint32), ("bus", ctypes.c_uint32),
                    ("device", ctypes.c_uint32), ("function", ctypes.c_uint32)]

    class Props(ctypes.Structure):  # VkPhysicalDeviceProperties2 (its limits unread: room to spare)
        _fields_ = [("sType", ctypes.c_uint32), ("pNext", P), ("props", ctypes.c_uint64 * 256)]

    vk.vkCreateInstance.argtypes = [P, P, P]
    vk.vkEnumeratePhysicalDevices.argtypes = [P, P, P]
    vk.vkGetPhysicalDeviceProperties2.argtypes = [P, P]
    vk.vkGetPhysicalDeviceProperties2.restype = None
    app = App(0, None, b"flamingo", 1, None, 0, 1 << 22 | 1 << 12)  # Vulkan 1.1
    create = Create(1, None, 0, ctypes.pointer(app), 0, None, 0, None)
    instance = P()
    if vk.vkCreateInstance(ctypes.byref(create), None, ctypes.byref(instance)) != 0:
        return []
    n = ctypes.c_uint32()
    if vk.vkEnumeratePhysicalDevices(instance, ctypes.byref(n), None) != 0 or not n.value:
        return []
    devices = (P * n.value)()
    if vk.vkEnumeratePhysicalDevices(instance, ctypes.byref(n), devices) < 0:
        return []
    out = []
    for d in devices[:n.value]:
        bus = Bus(1000212000, None, 0, 0, 0, 0)
        props = Props(1000059001, ctypes.cast(ctypes.pointer(bus), P))
        vk.vkGetPhysicalDeviceProperties2(d, ctypes.byref(props))
        raw = bytes(props.props)
        kind = struct.unpack_from("5I", raw)[4]
        name = raw[20:276].split(b"\0")[0].decode(errors="replace")
        out.append(("%04x:%02x:%02x.%x" % (bus.domain, bus.bus, bus.device, bus.function), kind, name))
    return out


def decide(card, cards):
    """"high" when the monitors' card is a discrete one and there is an
    integrated one pleamar would take instead; "" when it chooses well alone,
    or when the monitors' card is not one Vulkan knows"""
    kinds = {address: kind for address, kind, _ in cards}
    if kinds.get(card) == DISCRETE and INTEGRATED in kinds.values():
        return "high"
    return ""


def main():
    explain = "--explain" in sys.argv
    card, n = monitors_card()
    if n < 2 and not explain:
        return  # one card: nothing to choose, and no time spent at login
    try:
        cards = vulkan_cards()
    except (OSError, AttributeError) as e:
        if explain:
            print("no Vulkan: %s" % e)
        return
    if explain:
        print("the monitors' card: %s" % card)
        for address, kind, name in cards:
            print("%s  %s  %s" % (address, KINDS.get(kind, kind), name))
        print("PLEAMAR_GPU=%s" % (decide(card, cards) or "(not needed)"))
    elif decide(card, cards):
        print("high")


if __name__ == "__main__":
    main()
