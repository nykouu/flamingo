/*
    Flamingo Plasma: what Flamingo's own window manager does that KWin does
    not do by itself.

    Dynamic workspaces (gnome-shell 51 js/ui/windowManager.js
    WorkspaceTracker._checkWorkspaces): there is always one empty workspace
    after the last one with windows; an empty one that is neither the last
    nor the one shown goes, and the ones after it move up; never fewer than
    two (MIN_NUM_WORKSPACES).

    Tiling (Flamingo's Quick Settings › Tiling; parts/wm/tilekeys.plm): the
    windows of the workspace shown on each monitor are laid out, floating
    ones left alone.
      Tiling     the first window on the left half (the master), the others
                 stacked on the right, top to bottom
      Scrolling  columns half the area wide (Meta+Ctrl+Left / Right: 5 %
                 narrower or wider), side by side in a strip that runs past
                 the monitor's edges, scrolled so the window with the
                 keyboard is centred (mainline's parts/wm/geometry.plm
                 wm.scx: niri's and PaperWM's way). Columns scrolled out
                 sit past the edge; where another monitor is
                 beyond it, a column is cut to the part on its own monitor,
                 or waits under the nearest column in view; each window
                 keeps the monitor it was put on, wherever the strip takes it.
    Meta+Alt+F takes the window with the keyboard out of the layout, or
    puts it back. A tiled window has no title bar (as pleamar-wm's tiling);
    taken out, or with tiling turned off, a window goes back to where it was,
    the size it was and maximized if it was, with its title bar.
    Stretched by hand (Meta and the right button, or an edge), a window moves
    the layout's split, the others following as it goes.
    Per Workspace (Settings › Multitasking › Tiling): workspaces 1 to 9 each
    have their own tiling and layout (Layouts, parts/quicksettings tl.w1 …
    tl.w9: 0/1 on plus 2 × the layout, x never set: off; with _ between).

    Without Dynamic Workspaces, Settings' fixed number of them (Count).

    The Immersive Workspace (Settings › Multitasking › More; mainline's
    parts/wm/immersive.plm): a game, or a program with no .desktop file,
    that goes fullscreen in its first 10 s (another program only when it
    opens fullscreen, in 2 s; a terminal never: the shell's bridge says
    which, org.flamingo.Lite Kind) gets a new workspace at the end, named
    "Immersive" (the overview effect knows it by that), and you go with it;
    Meta+0 goes back to it. Nothing else goes in or out of it. When the
    window closes, the workspace closes too (anything left in it goes to the
    one before) and, if it was shown, you are taken to the first one. While
    it is there, the empty workspace is kept before it, none after it. Its
    window is not minimized there: asked to be (a key, or the game itself as
    it loses the keyboard), it comes back.

    Super + scroll wheel goes through the windows of the monitor under the
    pointer (FlamingoScrollPrevious / Next, which kwin/native/flamingo-scroll
    invokes: a script never hears the wheel).

    Picture-in-picture windows (a browser's video) stay above the others, and
    open where the last one was left.

    Its settings are kwinrc's [Script-flamingo-wm] (Dynamic, Count, Tiling,
    TilingMode, Gap, PerWorkspace, Layouts, Immersive), written by the shell and read again whenever KWin is
    told to reconfigure.

    SPDX-License-Identifier: GPL-3.0-or-later
*/

"use strict";

let conf = { dynamic: true, tiling: false, mode: 0, gap: 8, perws: false, layouts: [], count: 4, immersive: false };
// the layout's order: windows as they came (the first is the master)
const order = [];
const floating = new Set();
// each tiled window as it was before: { geometry, noBorder, maximize }
const before = new Map();
let busy = false;

function loadConfig() {
    conf = {
        dynamic: readConfig("Dynamic", true) !== false && String(readConfig("Dynamic", true)) !== "false",
        tiling: String(readConfig("Tiling", false)) === "true",
        mode: Number(readConfig("TilingMode", 0)) || 0,
        gap: Number(readConfig("Gap", 8)) || 0,
        perws: String(readConfig("PerWorkspace", false)) === "true",
        layouts: String(readConfig("Layouts", "")).split("_").map((v) => (v === "" || isNaN(Number(v)) ? -1 : Number(v))),
        count: Math.max(1, Math.min(20, Number(readConfig("Count", 4)) || 4)),
        immersive: String(readConfig("Immersive", false)) === "true"
    };
}

// a program's own window (not the shell's surfaces, docks, dialogs, menus)
function ours(w) {
    return w && w.normalWindow && !w.popupWindow && !w.skipTaskbar && !w.skipSwitcher && !w.deleted;
}

function onDesktop(w, desk) {
    if (w.onAllDesktops || !w.desktops || w.desktops.length === 0) {
        return true;
    }
    return w.desktops.indexOf(desk) !== -1;
}

// ---------------------------------------------------------------- workspaces

// Each monitor may show a workspace of its own (Settings › Multitasking ›
// Separate Workspaces per Monitor: KWin's PerOutputVirtualDesktops). These
// say and set the one a monitor shows; without it, or on a KWin that has no
// such thing, they are all the same one.
function shownOn(screen) {
    return screen && workspace.currentDesktopForScreen ? workspace.currentDesktopForScreen(screen) : workspace.currentDesktop;
}
function showOn(desk, screen) {
    if (screen && workspace.setCurrentDesktopForScreen) {
        workspace.setCurrentDesktopForScreen(desk, screen);
    } else {
        workspace.currentDesktop = desk;
    }
}
// shown on any monitor
function isShown(desk) {
    return workspace.currentDesktop === desk || workspace.screens.some((s) => shownOn(s) === desk);
}
// the monitor the pointer is on (where the keys act, as KWin's own do)
function pointed() {
    return workspace.screenAt ? workspace.screenAt(workspace.cursorPos) : workspace.activeScreen;
}

// the Immersive Workspace: its window and its workspace while it is there
const IMMERSIVE = "Immersive";
let imm = { win: null, desk: null };
function immDesk() {
    return imm.desk && workspace.desktops.indexOf(imm.desk) !== -1 ? imm.desk : null;
}
// the workspaces that are not it (it is always the last)
function plainDesks() {
    const d = immDesk();
    return workspace.desktops.filter((x) => x !== d);
}

// Dynamic Workspaces off: Settings' fixed number (GNOME's num-workspaces),
// made or taken from the end (KWin moves the windows of one taken away)
function fixedWorkspaces() {
    if (busy) {
        return;
    }
    busy = true;
    try {
        while (plainDesks().length < conf.count) {
            workspace.createDesktop(plainDesks().length, "");
        }
        while (plainDesks().length > conf.count) {
            const p = plainDesks();
            workspace.removeDesktop(p[p.length - 1]);
        }
    } finally {
        busy = false;
    }
}

function checkWorkspaces() {
    if (!conf.dynamic) {
        fixedWorkspaces();
        return;
    }
    if (busy) {
        return;
    }
    busy = true;
    try {
        const windows = workspace.windowList().filter(ours);
        const used = (desk) => windows.some((w) => !w.onAllDesktops && w.desktops.indexOf(desk) !== -1);
        // an empty one that is neither shown nor the last: gone (from the
        // end, so the numbers before it stay)
        // (the Immersive Workspace, last, counts for none of this: the
        // empty one is kept before it)
        let desks = plainDesks();
        for (let i = desks.length - 2; i >= 0 && desks.length > 2; i--) {
            if (!used(desks[i]) && !isShown(desks[i])) {
                workspace.removeDesktop(desks[i]);
                desks = plainDesks();
            }
        }
        // one empty after the last with windows, and never fewer than two
        desks = plainDesks();
        if (used(desks[desks.length - 1])) {
            workspace.createDesktop(desks.length, "");
        }
        while (plainDesks().length < 2) {
            workspace.createDesktop(plainDesks().length, "");
        }
        // more than one empty at the end (the windows of the last ones went): one
        desks = plainDesks();
        while (desks.length > 2 && !used(desks[desks.length - 1]) && !used(desks[desks.length - 2])
               && !isShown(desks[desks.length - 1])) {
            workspace.removeDesktop(desks[desks.length - 1]);
            desks = plainDesks();
        }
    } finally {
        busy = false;
    }
}

// ---------------------------------------------------------------- the Immersive Workspace

const born = new Map();             // a window -> when it came (ms)
function goImmersive(w) {
    if (!conf.immersive || immDesk() || !ours(w) || !w.fullScreen || w.deleted) {
        return;
    }
    busy = true;
    try {
        workspace.createDesktop(workspace.desktops.length, IMMERSIVE);
        const d = workspace.desktops[workspace.desktops.length - 1];
        imm = { win: w, desk: d };
        w.desktops = [d];
        showOn(d, w.output);
    } finally {
        busy = false;
    }
    immFocus();
    changed();
}
// entering it (a key, a workspace switch, the overview, the cube): its game
// has the keyboard and the pointer again, so a game that holds the pointer
// (a pointer lock) takes it back without a click. KWin gives the workspace's
// focus before it says the workspace changed, so this comes after and stays.
// (the pointer itself is not moved: KWin's scripts cannot; on another
// monitor it stays there)
let immShown = false;
function immFocus() {
    const d = immDesk();
    const w = imm.win;
    const now = !!d && !!w && !w.deleted && shownOn(w.output) === d;
    if (now && !immShown && workspace.activeWindow !== w) {
        workspace.activeWindow = w;
    }
    immShown = now;
}
function leaveImmersive() {
    const d = immDesk();
    const w = imm.win;
    imm = { win: null, desk: null };
    if (!d) {
        return;
    }
    busy = true;
    try {
        const desks = workspace.desktops;
        const before = desks[Math.max(desks.indexOf(d) - 1, 0)];
        workspace.windowList().forEach((x) => {
            if (x !== w && !x.deleted && !x.onAllDesktops && x.desktops.indexOf(d) !== -1) {
                x.desktops = [before];
            }
        });
        workspace.screens.forEach((s) => {
            if (shownOn(s) === d) {
                showOn(desks[0], s);
            }
        });
        workspace.removeDesktop(d);
    } finally {
        busy = false;
    }
    changed();
}
// fullscreen: may it go there? (the shell's bridge knows what program it is:
// 1 a game, 0 unknown, 2 another program (only when it opens fullscreen),
// 3 a terminal, 4 the region chooser of a screenshot the shell started)
function fullscreenCame(w) {
    if (!conf.immersive || immDesk() || !ours(w) || !w.fullScreen) {
        return;
    }
    const age = Date.now() - (born.get(w) || 0);
    if (age > 10000) {
        return;
    }
    const app = String(w.desktopFileName || w.resourceClass || "");
    callDBus("org.flamingo.Lite", "/Lite", "org.flamingo.Lite", "Kind", app, (k) => {
        const kind = Number(k);
        if (kind === 1 || kind === 0 || (kind === 2 && age <= 2000)) {
            goImmersive(w);
        }
    });
}
// nothing in or out: its window sent back, another sent to the one before
function guardImmersive(w) {
    const d = immDesk();
    if (!d || busy || w.deleted) {
        return;
    }
    if (w === imm.win && (w.onAllDesktops || w.desktops.length !== 1 || w.desktops[0] !== d)) {
        w.desktops = [d];
    } else if (w !== imm.win && ours(w) && !w.onAllDesktops && w.desktops.indexOf(d) !== -1) {
        const desks = workspace.desktops;
        w.desktops = [desks[Math.max(desks.indexOf(d) - 1, 0)]];
    }
}
function guardMinimize(w) {
    if (w === imm.win && w.minimized && !w.deleted && immDesk()) {
        w.minimized = false;
    }
}

// ---------------------------------------------------------------- picture-in-picture

// A browser's picture-in-picture window is an ordinary one to KWin: its title
// is all that says what it is ("Picture-in-Picture", Firefox and what is made
// from it; "Picture in picture", Chromium and its kin). Kept above once, when
// it gets that title, so Keep Above turned off by hand stays off.
// It also opens where the last one was left (tools/lite-windows.py keeps it,
// ~/.config/flamingo/pip.json): by the corner of its screen's work area it was
// nearest, so a video of another shape keeps to the same corner, and inside
// that area.
const PIP = /^picture[- ]in[- ]picture$/i;
const pipped = new Set();
function pipCame(w) {
    if (!w.deleted && !pipped.has(w) && PIP.test(String(w.caption || "").trim())) {
        pipped.add(w);
        w.keepAbove = true;
        callDBus("org.flamingo.Lite", "/Lite", "org.flamingo.Lite", "PipGet", (json) => pipPut(w, json));
        w.interactiveMoveResizeFinished.connect(() => pipKeep(w));
        w.closed.connect(() => pipKeep(w));
    }
}
function pipArea(w) {
    return workspace.clientArea(KWin.PlacementArea, w.output, workspace.currentDesktop);
}
// (put there again while it settles: something places it after it comes,
// KWin's own placement once it is shown or the browser once it knows the
// video's shape, and it went back to the middle of the screen; not once
// the user has taken it)
const PIP_SETTLE = 2500;
function pipPut(w, json) {
    let was;
    try { was = JSON.parse(String(json || "{}")); } catch (e) { return; }
    if (w.deleted || !was || typeof was.x !== "number") return;
    const until = Date.now() + PIP_SETTLE;
    let taken = false;
    w.interactiveMoveResizeStarted.connect(() => { taken = true; });
    const again = () => {
        if (!taken && !w.deleted && Date.now() < until && !w.move && !w.resize) pipAt(w, was);
    };
    w.frameGeometryChanged.connect(again);
    w.outputChanged.connect(again);
    pipAt(w, was);
}
function pipAt(w, was) {
    const out = workspace.screens.find((o) => o.name === was.screen) || w.output;
    const a = workspace.clientArea(KWin.PlacementArea, out, workspace.currentDesktop);
    const g = Object.assign({}, w.frameGeometry);
    // (its offsets from the corner it was nearest, kept)
    const right = was.x + was.width / 2 > was.ax + was.aw / 2;
    const below = was.y + was.height / 2 > was.ay + was.ah / 2;
    const dx = right ? was.ax + was.aw - (was.x + was.width) : was.x - was.ax;
    const dy = below ? was.ay + was.ah - (was.y + was.height) : was.y - was.ay;
    let x = right ? a.x + a.width - dx - g.width : a.x + dx;
    let y = below ? a.y + a.height - dy - g.height : a.y + dy;
    x = Math.max(a.x, Math.min(x, a.x + a.width - g.width));
    y = Math.max(a.y, Math.min(y, a.y + a.height - g.height));
    g.x = Math.round(x);
    g.y = Math.round(y);
    // (already there: a change of its own geometry asks again)
    if (Math.abs(g.x - w.frameGeometry.x) > 1 || Math.abs(g.y - w.frameGeometry.y) > 1) w.frameGeometry = g;
}
function pipKeep(w) {
    const g = w.frameGeometry;
    const a = pipArea(w);
    callDBus("org.flamingo.Lite", "/Lite", "org.flamingo.Lite", "PipPlace", JSON.stringify({
        x: g.x, y: g.y, width: g.width, height: g.height, screen: String(w.output ? w.output.name : ""),
        ax: a.x, ay: a.y, aw: a.width, ah: a.height
    }));
}

// Super+Q (tools/plasma-shortcuts.py): the focused program's window closed,
// as mutter's close; never one of the shell's surfaces (not a normal
// window: KWin's own Window Close closed the shell itself when it had the
// keyboard)
// (the shell's own surfaces are layer-shell windows of resource class
// "pleamar", which KWin counts as normal ones: closing one ends the shell;
// Flamingo Settings is pleamar too, but its class is org.flamingo.Settings)
function shellSurface(w) {
    return w.resourceClass === "pleamar";
}
registerShortcut("FlamingoClose", "Flamingo: Close Window", "Meta+Q", () => {
    const w = workspace.activeWindow;
    if (w && !w.deleted && (w.normalWindow || w.dialog) && w.closeable && !w.specialWindow && !shellSurface(w)) {
        w.closeWindow();
    }
});
// Alt+F4: the focused program killed (its process, at once: for one that
// does not answer), through the shell's bridge, which never kills pleamar
// (the shell, Flamingo Settings), KWin or Xwayland (tools/lite-windows.py Kill)
registerShortcut("FlamingoKill", "Flamingo: Kill Window", "", () => {
    const w = workspace.activeWindow;
    if (w && !w.deleted && (w.normalWindow || w.dialog) && !w.specialWindow && !shellSurface(w) && w.pid > 0) {
        callDBus("org.flamingo.Lite", "/Lite", "org.flamingo.Lite", "Kill", String(w.pid));
    }
});
// Super+L: the screen locked (Plasma's screen locker, which draws Flamingo's
// lock screen: tools/plasma-lock.py), as GNOME's
registerShortcut("FlamingoLock", "Flamingo: Lock Screen", "Meta+L", () => {
    callDBus("org.freedesktop.ScreenSaver", "/ScreenSaver", "org.freedesktop.ScreenSaver", "Lock");
});
// Super+Return: a terminal, the one Flamingo opens (tools/terminal.py, through
// the shell's bridge, tools/lite-windows.py Terminal)
registerShortcut("FlamingoTerminal", "Flamingo: Open Terminal", "Meta+Return", () => {
    callDBus("org.flamingo.Lite", "/Lite", "org.flamingo.Lite", "Terminal");
});
// Ctrl+Shift+Esc: the system monitor (Resources: tools/system-monitor.sh,
// through the shell's bridge, tools/lite-windows.py SystemMonitor)
registerShortcut("FlamingoSystemMonitor", "Flamingo: System Monitor", "Ctrl+Shift+Esc", () => {
    callDBus("org.flamingo.Lite", "/Lite", "org.flamingo.Lite", "SystemMonitor");
});
// Super+M: every program's window on this workspace minimized (keys.conf
// minimize_all, GNOME's show-desktop "Hide all normal windows")
registerShortcut("FlamingoMinimizeAll", "Flamingo: Hide All Windows", "Meta+M", () => {
    for (const w of workspace.stackingOrder) {
        if (ours(w) && w !== imm.win && w.minimizable && !shellSurface(w) && onDesktop(w, shownOn(w.output))) {
            w.minimized = true;
        }
    }
});
// the taskbar's Show Desktop button (parts/taskbar/panel.plm, through
// tools/lite-windows.py showdesktop): the windows shown on each monitor's
// workspace minimized, and those it minimized brought back by the next press,
// as the window manager's does (parts/taskbar/wmacts.plm). Not KWin's own Show
// Desktop: that hides every window but those of the desktop type, and the
// shell's wallpaper surface is not one (a layer surface's type comes from its
// namespace, KWin's layershellv1window.cpp scopeToType, and pleamar's is not
// "desktop"), so it left the screen black (2026-12-24)
let deskHidden = [];
function shownHere(w) {
    return ours(w) && w !== imm.win && w.minimizable && !shellSurface(w) && onDesktop(w, shownOn(w.output));
}
registerShortcut("FlamingoShowDesktop", "Flamingo: Show Desktop", "", () => {
    const shown = workspace.stackingOrder.filter(w => shownHere(w) && !w.minimized);
    if (shown.length > 0) {
        deskHidden = shown;
        for (const w of shown) {
            w.minimized = true;
        }
    } else {
        for (const w of deskHidden) {
            if (!w.deleted && w.minimized) {
                w.minimized = false;
            }
        }
        deskHidden = [];
    }
});
registerShortcut("FlamingoImmersive", "Flamingo: Go to the Immersive Workspace", "Meta+0", () => {
    const d = immDesk();
    if (d) {
        // (on the monitor its window is on)
        showOn(d, imm.win && !imm.win.deleted ? imm.win.output : pointed());
    }
});

// ---------------------------------------------------------------- tiling

function tiled(w) {
    return ours(w) && !w.minimized && !w.fullScreen && !w.transient && !floating.has(w)
        && w.moveable !== false && w.resizeable !== false;
}

// a workspace's tiling: is it on, and which layout (0 tiling, 1 scrolling)
function layoutAt(desk) {
    const k = conf.perws ? workspace.desktops.indexOf(desk) : -1;
    if (k < 0 || k > 8) {
        return { on: conf.tiling, mode: conf.mode };
    }
    const code = k < conf.layouts.length ? conf.layouts[k] : -1;
    return { on: code >= 0 && code % 2 === 1, mode: code >= 0 ? Math.floor(code / 2) : conf.mode };
}
// the workspace a window is laid out on
function deskOf(w) {
    return w.onAllDesktops || !w.desktops || w.desktops.length === 0 ? shownOn(homeOf(w)) : w.desktops[0];
}
// is the workspace in front of you (the active window's monitor's) tiled?
// The tiling keys act then, and the floating ones do not
function tilingHere() {
    const w = workspace.activeWindow;
    return layoutAt(shownOn(ours(w) ? homeOf(w) : workspace.activeScreen)).on;
}

// each window's monitor in the layout: where it was when it joined, or
// where it was sent since. A column scrolled past the edge has its middle
// on no monitor, or on the next one, and KWin would call it that one's.
const home = new Map();
let placing = false;
function homeOf(w) {
    return home.get(w) || w.output;
}
// the column each monitor's strip keeps in view (Scrolling): the last of its
// windows that had the keyboard
const shown = new Map();

// where the layout last put each window: a monitor change while it is still
// there is the layout's own, even when it comes late (a window resized on
// Wayland changes when the program has drawn at its new size, after place()
// is done: a column cut at a monitor's edge was then taken to have been sent
// to the next monitor, the owner's, 2026-12-23)
const planned = new Map();
function ownPlace(w) {
    const p = planned.get(w);
    const g = w.frameGeometry;
    return p !== undefined && Math.abs(g.x - p.x) < 2 && Math.abs(g.y - p.y) < 2;
}

function place(w, x, y, width, height) {
    // (in the user's hand: its place once it is let go)
    if (w.move || w.resize) {
        return;
    }
    const g = Object.assign({}, w.frameGeometry);
    if (Math.abs(g.x - x) < 1 && Math.abs(g.y - y) < 1 && Math.abs(g.width - width) < 1 && Math.abs(g.height - height) < 1) {
        return;
    }
    g.x = Math.round(x);
    g.y = Math.round(y);
    g.width = Math.round(width);
    g.height = Math.round(height);
    planned.set(w, { x: g.x, y: g.y });
    placing = true;
    try {
        w.frameGeometry = g;
    } finally {
        placing = false;
    }
}

// into the layout: what it was is kept, its title bar goes, and it is
// unmaximized (the layout sets its size)
function take(w) {
    if (before.has(w)) {
        return;
    }
    before.set(w, {
        geometry: Object.assign({}, w.frameGeometry),
        noBorder: w.noBorder,
        maximize: Number(w.maximizeMode) || 0,
        tile: w.tile || null
    });
    // (a quick tile holds the window to its half)
    if (w.tile) {
        w.tile = null;
    }
    if (w.maximizeMode) {
        w.setMaximize(false, false);
    }
    w.noBorder = true;
}

// out of it: as it was
function release(w) {
    const was = before.get(w);
    // (fullscreen: once it leaves it)
    if (!was || (w.fullScreen && !w.deleted)) {
        return;
    }
    before.delete(w);
    planned.delete(w);
    if (w.deleted) {
        return;
    }
    w.noBorder = was.noBorder;
    w.frameGeometry = was.geometry;
    if (was.maximize) {
        // (MaximizeMode: 1 vertical, 2 horizontal, 3 both)
        w.setMaximize((was.maximize & 1) !== 0, (was.maximize & 2) !== 0);
    } else if (was.tile) {
        w.tile = was.tile;
    }
}

// the master's share of the width (Tiling: Meta+Ctrl+Left / Right, 5 % a
// step, a quarter to three quarters: parts/wm/tilekeys.plm tl_narrower)
let ratio = 0.5;
// Scrolling: each column's own share of the width, once it is stretched by
// hand or with the keys (niri's and PaperWM's columns: one window resized
// resized them all, the owner's, 2026-12-23); the others keep `ratio`
const colShare = new Map();
function shareOf(w) {
    return colShare.has(w) ? colShare.get(w) : ratio;
}

// the layout's windows beside the active one: on its monitor and workspace,
// in the layout's order (Tiling: the master first, then the stack, top to
// bottom; Scrolling: the columns, left to right)
function layoutOf(w) {
    return order.filter((x) => tiled(x) && homeOf(x) === homeOf(w) && onDesktop(x, shownOn(homeOf(w))));
}
// the place each key aims at from place p (-1: none)
function aim(p, dir, mode) {
    if (mode === 1) {
        return dir === "left" ? p - 1 : (dir === "right" ? p + 1 : -1);
    }
    if (dir === "left") return p > 0 ? 0 : -1;
    if (dir === "right") return p === 0 ? 1 : -1;
    if (dir === "up") return p > 1 ? p - 1 : -1;
    return p >= 1 ? p + 1 : -1;
}
function tilingActive() {
    const w = workspace.activeWindow;
    return tiled(w) && layoutAt(shownOn(homeOf(w))).on ? w : null;
}
function focusTo(dir) {
    const w = tilingActive();
    const list = w ? layoutOf(w) : [];
    const q = w ? aim(list.indexOf(w), dir, layoutAt(shownOn(homeOf(w))).mode) : -1;
    if (q >= 0 && q < list.length) {
        workspace.activeWindow = list[q];
    }
}
function swap(a, b) {
    const i = order.indexOf(a), j = order.indexOf(b);
    if (i !== -1 && j !== -1 && i !== j) {
        order[i] = b;
        order[j] = a;
        arrange();
    }
}
function moveTo(dir) {
    const w = tilingActive();
    const list = w ? layoutOf(w) : [];
    const q = w ? aim(list.indexOf(w), dir, layoutAt(shownOn(homeOf(w))).mode) : -1;
    if (q >= 0 && q < list.length) {
        swap(w, list[q]);
    }
}
// carried by hand (Meta and the left button, or its title) and let go over
// another of the layout's windows: the two change places, as pleamar-wm's
// tiling does; anywhere else it goes back to its own
function dropped(w) {
    if (!tiled(w) || !layoutAt(deskOf(w)).on) {
        return;
    }
    const p = workspace.cursorPos;
    const onto = order.filter((x) => x !== w && tiled(x) && onDesktop(x, shownOn(homeOf(x)))
            && layoutAt(shownOn(homeOf(x))).on).filter((x) => {
        const g = x.frameGeometry;
        return p.x >= g.x && p.x < g.x + g.width && p.y >= g.y && p.y < g.y + g.height;
    })[0];
    if (onto) {
        swap(w, onto);
    }
}

// stretched by hand: the split goes where its edge is (parts/wm/windows.plm,
// a fifth to four fifths), the others following
let held = null;
function stretched(w, g) {
    if (!held || held.w !== w || !w.resize || !tiled(w)) {
        return;
    }
    const desk = deskOf(w);
    const lay = layoutAt(desk);
    const list = layoutOf(w);
    if (!lay.on || list.length < 2 || Math.abs(g.width - held.width) < 2) {
        return;
    }
    const area = workspace.clientArea(KWin.MaximizeArea, homeOf(w), desk);
    const share = g.width / Math.max(1, area.width - 3 * conf.gap);
    if (lay.mode === 1) {
        colShare.set(w, Math.max(0.2, Math.min(1, share)));
    } else {
        ratio = Math.max(0.2, Math.min(0.8, list[0] === w ? share : 1 - share));
    }
    arrange();
}

// does this rectangle go past an edge of `screen` with another monitor
// beyond it (beside it or further: a column scrolled past both monitors
// was left out there, and flew across the second one getting there and
// back, the owner's, 2026-12-23)?
function spills(screen, x, y, width, height) {
    const m = screen.geometry;
    return workspace.screens.some((o) => {
        if (o === screen) {
            return false;
        }
        const g = o.geometry;
        // (level with it)
        if (!(y < g.y + g.height && y + height > g.y)) {
            return false;
        }
        return (x + width > m.x + m.width && g.x >= m.x + m.width - 1)
            || (x < m.x && g.x + g.width <= m.x + 1);
    });
}

function arrange() {
    // taken out by hand (Meta+Alt+F), or its workspace not tiled (any more):
    // back as it was
    Array.from(before.keys()).filter((w) => floating.has(w) || !layoutAt(deskOf(w)).on).forEach(release);
    const screens = workspace.screens;
    for (let s = 0; s < screens.length; s++) {
        const screen = screens[s];
        const desk = shownOn(screen);
        const lay = layoutAt(desk);
        if (!lay.on) {
            continue;
        }
        order.forEach((w) => { if (tiled(w) && !home.has(w)) home.set(w, w.output); });
        const list = order.filter((w) => tiled(w) && homeOf(w) === screen && onDesktop(w, desk));
        if (list.length === 0) {
            continue;
        }
        list.forEach(take);
        const area = workspace.clientArea(KWin.MaximizeArea, screen, desk);
        const gap = conf.gap;
        const x0 = area.x + gap, y0 = area.y + gap;
        const fullW = area.width - 2 * gap, fullH = area.height - 2 * gap;
        if (lay.mode === 1) {
            // the strip (geometry.plm tl.cw, tl.tot, wm.scx): columns the
            // share of the area wide, scrolled so the one in view is
            // centred, no further than either end
            // (each column its own width, shareOf; at least what its program allows)
            const widths = list.map((w) => Math.min(fullW, Math.max(Math.round((fullW - gap) * shareOf(w)), w.minSize ? w.minSize.width : 0)));
            const starts = [];
            let run = 0;
            widths.forEach((cw) => { starts.push(run); run += cw + gap; });
            const tot = run - gap;
            const act = workspace.activeWindow;
            if (act && list.indexOf(act) !== -1) {
                shown.set(screen, act);
            }
            const fp = Math.max(0, list.indexOf(shown.get(screen)));
            const scx = tot <= fullW ? 0 : Math.max(0, Math.min(starts[fp] - (fullW - widths[fp]) / 2, tot - fullW));
            // (fewer than fill the area: in its middle)
            const in0 = x0 + Math.max(0, Math.round((fullW - tot) / 2));
            // A column that would reach onto another monitor (KWin's monitors
            // are one plane: it showed there, and took that monitor's clicks)
            // is cut to the part on its own, a real window's edge where the
            // monitor's is (the owner's, 2026-12-23). Too little of it there
            // (less than PEEK, or than the program lets it be), or none: it
            // waits exactly under the nearest column in view, raised over it.
            // Not off every monitor: KWin pulls a window there back until a
            // quarter of it shows (Window::checkOffscreenPosition). Not
            // hidden by the compositor only (Flamingo Scroll did, a while):
            // clicks still went to it, and what was under it was not drawn
            // again (the pointer trailed).
            const PEEK = 160;
            const mon = screen.geometry;
            const cols = list.map((w, i) => {
                const colW = widths[i];
                const x = in0 + starts[i] - scx;
                if (!spills(screen, x, y0, colW, fullH)) {
                    return { x: x, width: colW, seen: true, whole: true };
                }
                const left = Math.max(x, mon.x), right = Math.min(x + colW, mon.x + mon.width);
                const minW = w.minSize ? w.minSize.width : 0;
                return right - left >= Math.max(PEEK, minW) ? { x: left, width: right - left, seen: true, whole: false } : { x: x, width: colW, seen: false, whole: false };
            });
            const near = (i) => {
                for (let d = 1; d < cols.length; d++) {
                    if (i - d >= 0 && cols[i - d].whole) return i - d;
                    if (i + d < cols.length && cols[i + d].whole) return i + d;
                }
                return -1;
            };
            list.forEach((w, i) => {
                const c = cols[i];
                const j = c.seen ? i : near(i);
                const at = j < 0 ? c : cols[j];
                place(w, at.x, y0, at.width, fullH);
            });
            if (cols.some((c) => !c.seen)) {
                list.filter((w, i) => cols[i].seen).forEach((w) => workspace.raiseWindow(w));
            }
        } else if (list.length === 1) {
            place(list[0], x0, y0, fullW, fullH);
        } else {
            const masterW = (fullW - gap) * ratio;
            const stack = list.length - 1;
            const rowH = (fullH - (stack - 1) * gap) / stack;
            place(list[0], x0, y0, masterW, fullH);
            for (let i = 1; i < list.length; i++) {
                place(list[i], x0 + masterW + gap, y0 + (i - 1) * (rowH + gap), fullW - masterW - gap, rowH);
            }
        }
    }
}

// ---------------------------------------------------------------- windows

function changed() {
    checkWorkspaces();
    arrange();
}

function watch(w) {
    // (before what counts as a program's window: one can skip the taskbar)
    if (w && !w.deleted && (w.normalWindow || w.dialog || w.utility)) {
        pipCame(w);
        w.captionChanged.connect(() => pipCame(w));
    }
    if (!ours(w)) {
        return;
    }
    if (order.indexOf(w) === -1) {
        order.push(w);
    }
    if (!born.has(w)) {
        born.set(w, Date.now());
    }
    w.desktopsChanged.connect(() => { guardImmersive(w); changed(); });
    w.fullScreenChanged.connect(() => fullscreenCame(w));
    // (one that opens fullscreen)
    if (w.fullScreen) {
        fullscreenCame(w);
    }
    w.minimizedChanged.connect(() => { guardMinimize(w); arrange(); });
    w.fullScreenChanged.connect(arrange);
    // (sent to another monitor: its home from now; moved by the layout, a
    // column scrolled past the edge: still the one it was on)
    w.outputChanged.connect(() => {
        if (!placing && !ownPlace(w)) {
            home.set(w, w.output);
        }
        arrange();
    });
    // let go after being carried or stretched by hand: back into its place
    if (w.interactiveMoveResizeFinished) {
        w.interactiveMoveResizeStarted.connect(() => {
            held = { w: w, width: w.frameGeometry.width, resize: w.resize };
        });
        w.interactiveMoveResizeStepped.connect((g) => stretched(w, g));
        w.interactiveMoveResizeFinished.connect(() => {
            const resized = held && held.w === w && held.resize;
            held = null;
            if (!resized) {
                dropped(w);
            }
            arrange();
        });
    }
}

function forget(w) {
    pipped.delete(w);
    born.delete(w);
    if (w === imm.win) {
        leaveImmersive();
    }
    const i = order.indexOf(w);
    if (i !== -1) {
        order.splice(i, 1);
    }
    floating.delete(w);
    before.delete(w);
    planned.delete(w);
    colShare.delete(w);
    home.delete(w);
    shown.forEach((v, k) => { if (v === w) shown.delete(k); });
    changed();
}

workspace.windowAdded.connect((w) => { watch(w); changed(); });
workspace.windowRemoved.connect(forget);
workspace.currentDesktopChanged.connect(() => { immFocus(); changed(); });
// (Scrolling: the strip follows the keyboard)
workspace.windowActivated.connect((w) => {
    if (w && tiled(w) && layoutAt(deskOf(w)).on && layoutAt(deskOf(w)).mode === 1) {
        arrange();
    }
});
workspace.desktopsChanged.connect(arrange);
workspace.screensChanged.connect(arrange);
options.configChanged.connect(() => { loadConfig(); changed(); });

// Super + scroll wheel (kwin/native/flamingo-scroll: KWin's scripts never
// hear the wheel, an effect binds it and invokes these): through the windows
// of the monitor under the pointer. Tiled: to the one beside it in the
// layout (Scrolling: the strip follows), stopping at either end; floating:
// to the next or previous of that workspace's windows, round again. No keys
// of their own.
function scrollThrough(step) {
    const screen = pointed();
    const desk = shownOn(screen);
    const lay = layoutAt(desk);
    const list = order.filter((w) => (lay.on ? tiled(w) : ours(w) && !w.minimized) && homeOf(w) === screen && onDesktop(w, desk));
    if (list.length === 0) {
        return;
    }
    const act = workspace.activeWindow;
    let i = list.indexOf(act);
    if (i < 0 && lay.on) {
        i = list.indexOf(shown.get(screen));
    }
    let j = i < 0 ? (step > 0 ? 0 : list.length - 1) : i + step;
    j = lay.on ? Math.max(0, Math.min(list.length - 1, j)) : (j + list.length) % list.length;
    if (list[j] !== act) {
        workspace.activeWindow = list[j];
    }
}
registerShortcut("FlamingoScrollPrevious", "Flamingo: Previous Window (Super + Scroll Up)", "", () => scrollThrough(-1));
registerShortcut("FlamingoScrollNext", "Flamingo: Next Window (Super + Scroll Down)", "", () => scrollThrough(1));

// Super+Down: mutter's unmaximize (a maximized window back to its size;
// KWin has no action of its own for it). Its key is given by the installer
// (tools/plasma-shortcuts.py), taken from KWin's quick tile to the bottom.
registerShortcut("FlamingoUnmaximize", "Flamingo: Restore Window", "Meta+Down", () => {
    if (tilingHere()) {
        focusTo("down");
        return;
    }
    const w = workspace.activeWindow;
    if (ours(w) && w.maximizeMode) {
        w.setMaximize(false, false);
    }
});

// The tiling set (mainline's parts/wm/tilekeys.plm, keys.conf's tl_*): the
// same keys as the floating set's, whose actions these are too: on a tiled
// workspace they are the tiling set's alone (a floating window there is left
// where it is), as keys.conf's two sets are; on any other, the floating
// set's. Done here, as they are pressed, and not by giving the keys to other
// actions: each workspace can have its own tiling.
//   Meta+Left/Right/Up/Down          the keyboard to the window beside it
//                                    (floating: quick tile left / right, maximize)
//   Meta+Shift+Left/Right/Up/Down    swapped with the window beside it
//                                    (floating: to the monitor on that side)
//   Meta+Ctrl+Left / Right           the master narrower / wider
//                                    (floating: to the monitor on that side)
//   Meta+T                           tiling on and off (Quick Settings › Tiling)
// The installer gives them their keys (tools/plasma-shortcuts.py).
registerShortcut("FlamingoSuperLeft", "Flamingo: Tile Left or Focus Left", "Meta+Left", () => {
    if (tilingHere()) focusTo("left"); else workspace.slotWindowQuickTileLeft();
});
registerShortcut("FlamingoSuperRight", "Flamingo: Tile Right or Focus Right", "Meta+Right", () => {
    if (tilingHere()) focusTo("right"); else workspace.slotWindowQuickTileRight();
});
registerShortcut("FlamingoSuperUp", "Flamingo: Maximize or Focus Up", "Meta+Up", () => {
    if (tilingHere()) {
        focusTo("up");
        return;
    }
    const w = workspace.activeWindow;
    if (ours(w)) {
        w.setMaximize(true, true);
    }
});
registerShortcut("FlamingoMoveLeft", "Flamingo: Move Window Left", "Meta+Shift+Left", () => {
    if (tilingHere()) moveTo("left"); else workspace.slotWindowToLeftScreen();
});
registerShortcut("FlamingoMoveRight", "Flamingo: Move Window Right", "Meta+Shift+Right", () => {
    if (tilingHere()) moveTo("right"); else workspace.slotWindowToRightScreen();
});
registerShortcut("FlamingoMoveUp", "Flamingo: Move Window Up", "Meta+Shift+Up", () => {
    if (tilingHere()) moveTo("up"); else workspace.slotWindowToAboveScreen();
});
registerShortcut("FlamingoMoveDown", "Flamingo: Move Window Down", "Meta+Shift+Down", () => {
    if (tilingHere()) moveTo("down"); else workspace.slotWindowToBelowScreen();
});
// the window one monitor to a side (mutter's move-to-monitor-*): the one
// whose middle is nearest along it
function monMove(dx, dy) {
    const w = workspace.activeWindow;
    if (!w || w.specialWindow || w.desktopWindow || w.dock || !w.output) {
        return;
    }
    const g = w.output.geometry, cx = g.x + g.width / 2, cy = g.y + g.height / 2;
    let best = null, bd = 1e9;
    workspace.screens.forEach((s) => {
        const h = s.geometry, ox = h.x + h.width / 2 - cx, oy = h.y + h.height / 2 - cy;
        const along = dx ? ox * dx : oy * dy;
        const d = along + 2 * Math.abs(dx ? oy : ox);
        if (s !== w.output && along > 0 && d < bd) {
            bd = d;
            best = s;
        }
    });
    if (best) {
        workspace.sendClientToScreen(w, best);
    }
}
function widen(by) {
    // (Scrolling: the column with the keyboard alone)
    const a = workspace.activeWindow;
    if (a && tiled(a) && layoutAt(deskOf(a)).on && layoutAt(deskOf(a)).mode === 1) {
        colShare.set(a, Math.max(0.2, Math.min(1, Math.round((shareOf(a) + by) * 100) / 100)));
        arrange();
        return;
    }
    if (tilingActive()) {
        ratio = Math.max(0.25, Math.min(0.75, Math.round((ratio + by) * 100) / 100));
        arrange();
    }
}
registerShortcut("FlamingoNarrower", "Flamingo: Window to the Left Monitor or Main Area Narrower", "Meta+Ctrl+Left", () => {
    if (tilingHere()) widen(-0.05); else monMove(-1, 0);
});
registerShortcut("FlamingoWider", "Flamingo: Window to the Right Monitor or Main Area Wider", "Meta+Ctrl+Right", () => {
    if (tilingHere()) widen(0.05); else monMove(1, 0);
});
// (the shell's Quick Settings › Tiling, through its bridge: keys.conf's
// tiling_toggle, Super+T)
registerShortcut("FlamingoTilingToggle", "Flamingo: Turn Tiling On or Off", "Meta+T", () => {
    callDBus("org.flamingo.Lite", "/Lite", "org.flamingo.Lite", "Key", "tiling_toggle");
});

// move_to_workspace N (keys.conf, mutter's Super+Shift+N): the window to
// that workspace, and the screen with it, the window held still while the
// workspaces slide (KWin's slide effect carries the window KWin's own
// "Window to Next Desktop" carries, one step at a time). KWin's "Window to
// Desktop N" sends it alone, the screen staying.
function carryTo(index) {
    const w = workspace.activeWindow;
    if (!ours(w) || w.onAllDesktops) {
        return;
    }
    const desks = workspace.desktops;
    // (the one its monitor shows)
    const from = shownOn(w.output);
    const cur = desks.indexOf(from);
    // (with dynamic workspaces, no further than the empty one at the end;
    // never into or out of the Immersive Workspace)
    if (w === imm.win || from === immDesk()) {
        return;
    }
    const target = Math.max(0, Math.min(index, plainDesks().length - 1));
    if (target === cur) {
        return;
    }
    // the window first, then the screen, in one step each (stepping through
    // the workspaces between with KWin's own slot slid once per step): the
    // overview effect slides once and keeps this window still over it
    // (Core.qml carried), as mutter does
    // (on both for a moment, so it is never off the screen between the two:
    // taken off the one shown first, it was missing for a frame, a flicker)
    const d = desks[target];
    w.desktops = [from, d];
    showOn(d, w.output);
    w.desktops = [d];
    workspace.activeWindow = w;
}
for (let n = 1; n <= 9; n++) {
    registerShortcut("FlamingoWindowToWorkspace" + n, "Flamingo: Move Window to Workspace " + n, "", () => carryTo(n - 1));
}
// the next or previous one, as KWin's own, but never round from the last to
// the first (mutter does not wrap)
registerShortcut("FlamingoWindowToNext", "Flamingo: Move Window to Next Workspace", "", () => {
    const w = workspace.activeWindow;
    carryTo(workspace.desktops.indexOf(shownOn(w ? w.output : null)) + 1);
});
registerShortcut("FlamingoWindowToPrevious", "Flamingo: Move Window to Previous Workspace", "", () => {
    const w = workspace.activeWindow;
    carryTo(workspace.desktops.indexOf(shownOn(w ? w.output : null)) - 1);
});

registerShortcut("FlamingoTilingFloat", "Flamingo: Float or Tile Window", "Meta+Alt+F", () => {
    const w = workspace.activeWindow;
    if (!ours(w) || !tilingHere()) {
        return;
    }
    if (floating.has(w)) {
        floating.delete(w);
    } else {
        floating.add(w);
    }
    arrange();
});

loadConfig();
// (the windows already there are not new: none goes to the Immersive Workspace)
workspace.windowList().forEach((w) => { born.set(w, 0); watch(w); });
// an Immersive Workspace from before this script was loaded again: its
// window taken back, or the workspace closed if it has none
workspace.desktops.forEach((d) => {
    if (d.name !== IMMERSIVE || immDesk()) {
        return;
    }
    const w = workspace.windowList().filter((x) => ours(x) && !x.onAllDesktops && x.desktops.indexOf(d) !== -1)[0];
    imm = { win: w || null, desk: d };
    if (!w) {
        leaveImmersive();
    }
});
changed();
