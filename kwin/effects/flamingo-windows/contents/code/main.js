/*
    Flamingo Plasma: windows open, close and minimize as in GNOME.

    gnome-shell 51 js/ui/windowManager.js (the same numbers Flamingo's own
    window manager scene uses, parts/wm/windows.plm):
      _mapWindow      a window grows from its bottom centre (0.01 × 0.05 to
                      its size) as it fades in, 150 ms, ease-out-expo; a
                      dialog unfolds from its middle, 100 ms, ease-out-quad
      _destroyWindow  a window shrinks to 0.8 about its middle as it fades,
                      150 ms, ease-out-quad; a dialog folds, 100 ms
      _minimizeWindow 400 ms, ease-out-expo, into its icon's place. The
                      taskbar and the dock are the shell's, not a panel KWin
                      can ask, so the shell says where they are (kwinrc
                      [Effect-flamingo-windows], logic/litewin.luau from
                      parts/lite/dock.plm): Icons, the first item's box and
                      the step to the next ("x,y,sx,sy,size,on"), and Apps,
                      each item's program ids ("a,b;c;…"), matched to the
                      window's class; the window goes to its item. Without
                      one (GNOME's layout, a program not there): by Target,
                      the monitor's top left corner (GNOME's with no icon
                      geometry), or a taskbar's or dock's middle.

    Tiling (Flamingo's Quick Settings › Tiling, kwin/scripts/flamingo-wm):
    while it is on (Tiling, said by the shell), a window the layout moves or
    resizes eases from its old box to its new one, 250 ms, as mainline's
    tiled windows (parts/wm/geometry.plm wm.tl ~250ms): its size, and the
    move of its middle (as Peter Fajdiga's Geometry Change effect does it).
    Not a window being dragged or resized by hand.
    Quick tiling (Super+Left/Right, KWin's quick tiles, tiling off): the same
    ease into the tile and out of it, as mutter's tile animation. Told by
    KWin's tile signals where it has them (EffectWindow::windowTileChanged,
    after 6.8); before that, by the boxes: a move or resize no hand made
    into or out of a box against the monitor's left or right edge and at
    least three fifths of its height (a half, a maximized window), not one
    of a stream (a program resizing itself as it goes), nor a maximize or
    restore (KWin's own maximize effect has those).

    Shaped after KWin's own scale and squash effects (the same calls).
    SPDX-License-Identifier: GPL-3.0-or-later
*/

"use strict";

const SHOW_TIME = 150;              // SHOW_WINDOW_ANIMATION_TIME
const DIALOG_SHOW_TIME = 100;       // DIALOG_SHOW_WINDOW_ANIMATION_TIME
const DESTROY_TIME = 150;           // DESTROY_WINDOW_ANIMATION_TIME
const DIALOG_DESTROY_TIME = 100;    // DIALOG_DESTROY_WINDOW_ANIMATION_TIME
const MINIMIZE_TIME = 400;          // MINIMIZE_WINDOW_ANIMATION_TIME
const TILE_TIME = 250;              // parts/wm/geometry.plm wm.tl
const TILE_LATE = 150;              // (a tile change and its move: how far apart they may come)
const TILE_STREAM = 300;            // (moves closer than this to the one before: a program's own)

class FlamingoWindows {
    constructor() {
        effect.configChanged.connect(this.loadConfig.bind(this));
        effect.animationEnded.connect(this.ended.bind(this));
        effects.windowAdded.connect(this.added.bind(this));
        effects.windowClosed.connect(this.closed.bind(this));
        effects.windowDataChanged.connect(this.dataChanged.bind(this));
        for (const window of effects.stackingOrder) {
            this.watch(window);
        }
        this.loadConfig();
    }

    loadConfig() {
        this.target = String(effect.readConfig("Target", "corner"));
        this.tiling = String(effect.readConfig("Tiling", false)) === "true";
        const n = String(effect.readConfig("Icons", "")).split(",").map(Number);
        this.icons = n.length === 6 && n.every((v) => !isNaN(v)) && n[5] > 0
            ? { x: n[0], y: n[1], sx: n[2], sy: n[3], size: n[4] } : null;
        this.apps = String(effect.readConfig("Apps", "")).split(";").map((a) => a.split(",").filter((x) => x !== ""));
    }

    // the item of the taskbar or dock a window belongs to: its class (the
    // program's id on Wayland, "name class" on X11) among the items' ids,
    // whole or by their last part (org.kde.dolphin, dolphin)
    item(window) {
        const tail = (v) => v.substring(v.lastIndexOf(".") + 1);
        const own = String(window.windowClass || "").toLowerCase().split(" ").filter((x) => x !== "");
        for (let k = 0; k < this.apps.length; k++) {
            for (const name of this.apps[k]) {
                for (const c of own) {
                    if (c === name || tail(c) === tail(name)) {
                        return k;
                    }
                }
            }
        }
        return -1;
    }

    // a program's own window or dialog: not the shell's surfaces, menus, tooltips
    ours(window) {
        if (window.canBeAnimatedByToplevelOpenCloseEffect === false) {
            return false;
        }
        return window.managed !== false && (window.normalWindow || window.dialog) && !window.skipSwitcher
            && !window.popupWindow && !window.lockScreen;
    }

    // a window's quick tile changing: its next move or resize (just after,
    // or just before when KWin tells it after) eases as the layout's do
    tileChanging(window) {
        window.flamingoTileAt = Date.now();
    }
    tileChanged(window) {
        const last = window.flamingoLastMove;
        window.flamingoTileAt = Date.now();
        if (last && !last.done && Date.now() - last.at < TILE_LATE) {
            last.done = true;
            this.ease(window, last.old);
        }
    }

    // tiling: the layout moved or resized a window (or quick tiling did)
    moved(window, old) {
        if (effects.hasActiveFullScreenEffect || !this.ours(window) || !window.visible) {
            return;
        }
        // (maximize and restore are KWin's own maximize effect's)
        const maxed = Date.now() - (window.flamingoMaxAt || 0) < TILE_LATE;
        const stream = Date.now() - (window.flamingoLastMove ? window.flamingoLastMove.at : 0) < TILE_STREAM;
        const tiled = window.windowTileChanged
            ? Date.now() - (window.flamingoTileAt || 0) < TILE_LATE
            : !stream && !window.move && !window.resize && !maxed && (this.edged(window, old) || this.edged(window, window.geometry));
        window.flamingoLastMove = { old: old, at: Date.now(), done: tiled || this.tiling };
        if (!this.tiling && !tiled) {
            return;
        }
        this.ease(window, old);
    }

    // a box against the monitor's left or right edge, three fifths of its height or more
    edged(window, box) {
        const scr = window.screen ? window.screen.geometry : null;
        if (!scr || !box) {
            return false;
        }
        const side = Math.abs(box.x - scr.x) < 2 || Math.abs(box.x + box.width - (scr.x + scr.width)) < 2;
        return side && box.height >= scr.height * 0.6;
    }

    ease(window, old) {
        if (window.move || window.resize || window.minimized || window.fullScreen || window.flamingoIn || window.flamingoOut) {
            return;
        }
        const now = window.geometry;
        if (!old || old.width <= 0 || old.height <= 0 || (old.x === now.x && old.y === now.y
                && old.width === now.width && old.height === now.height)) {
            return;
        }
        if (window.flamingoTile) {
            cancel(window.flamingoTile);
            delete window.flamingoTile;
        }
        const dx = (old.x + old.width / 2) - (now.x + now.width / 2);
        const dy = (old.y + old.height / 2) - (now.y + now.height / 2);
        window.flamingoTile = animate({
            window: window,
            curve: QEasingCurve.OutCubic,
            duration: animationTime(TILE_TIME),
            keepAlive: false,
            animations: [
                { type: Effect.Size, from: { value1: old.width, value2: old.height }, to: { value1: now.width, value2: now.height } },
                { type: Effect.Translation, from: { value1: dx, value2: dy }, to: { value1: 0, value2: 0 } }
            ]
        });
    }

    // (each animation's own mark goes when it ends: an opening's stayed,
    // and a window that had opened with one never eased into the layout)
    ended(window, id) {
        for (const k of ["flamingoTile", "flamingoIn"]) {
            if (window[k] !== undefined && (id === undefined || window[k] == id)) {
                delete window[k];
            }
        }
        window.setData(Effect.WindowForceBlurRole, null);
    }

    watch(window) {
        // (KWin 6: the window's own signal, EffectWindow::windowFrameGeometryChanged)
        if (window.windowFrameGeometryChanged) {
            window.windowFrameGeometryChanged.connect((w, old) => this.moved(w || window, old));
        }
        if (window.windowMaximizedStateAboutToChange) {
            window.windowMaximizedStateAboutToChange.connect((w) => { (w || window).flamingoMaxAt = Date.now(); });
        }
        if (window.windowTileAboutToChange) {
            window.windowTileAboutToChange.connect((w) => this.tileChanging(w || window));
        }
        if (window.windowTileChanged) {
            window.windowTileChanged.connect((w) => this.tileChanged(w || window));
        }
        window.minimizedChanged.connect(() => {
            if (window.minimized) {
                this.minimized(window);
            } else {
                this.unminimized(window);
            }
        });
    }

    added(window) {
        this.watch(window);
        if (effects.hasActiveFullScreenEffect || effect.isGrabbed(window, Effect.WindowAddedGrabRole)) {
            return;
        }
        if (!this.ours(window) || !window.visible) {
            return;
        }
        window.setData(Effect.WindowForceBlurRole, true);
        const h = window.geometry.height;
        if (window.dialog || window.modal) {
            window.flamingoIn = animate({
                window: window,
                curve: QEasingCurve.OutQuad,
                duration: animationTime(DIALOG_SHOW_TIME),
                animations: [
                    { type: Effect.Scale, from: { value1: 1, value2: 0 } },
                    { type: Effect.Opacity, from: 0 }
                ]
            });
            return;
        }
        window.flamingoIn = animate({
            window: window,
            curve: QEasingCurve.OutExpo,
            duration: animationTime(SHOW_TIME),
            animations: [
                { type: Effect.Scale, from: { value1: 0.01, value2: 0.05 } },
                // (the scale is about its middle: moved down by what it lost
                // below, so its bottom edge stays where it is)
                { type: Effect.Translation, from: { value1: 0, value2: h * (1 - 0.05) / 2 }, to: { value1: 0, value2: 0 } },
                { type: Effect.Opacity, from: 0 }
            ]
        });
    }

    closed(window) {
        if (effects.hasActiveFullScreenEffect || effect.isGrabbed(window, Effect.WindowClosedGrabRole)) {
            return;
        }
        if (!this.ours(window) || !window.visible || window.skipsCloseAnimation) {
            return;
        }
        if (window.flamingoIn) {
            cancel(window.flamingoIn);
            delete window.flamingoIn;
        }
        window.setData(Effect.WindowForceBlurRole, true);
        if (window.dialog || window.modal) {
            window.flamingoOut = animate({
                window: window,
                curve: QEasingCurve.OutQuad,
                duration: animationTime(DIALOG_DESTROY_TIME),
                animations: [
                    { type: Effect.Scale, to: { value1: 1, value2: 0 } },
                    { type: Effect.Opacity, to: 0 }
                ]
            });
            return;
        }
        window.flamingoOut = animate({
            window: window,
            curve: QEasingCurve.OutQuad,
            duration: animationTime(DESTROY_TIME),
            animations: [
                { type: Effect.Scale, to: 0.8 },
                { type: Effect.Opacity, to: 0 }
            ]
        });
    }

    dataChanged(window, role) {
        if (role == Effect.WindowAddedGrabRole && window.flamingoIn && effect.isGrabbed(window, role)) {
            cancel(window.flamingoIn);
            delete window.flamingoIn;
            this.ended(window);
        } else if (role == Effect.WindowClosedGrabRole && window.flamingoOut && effect.isGrabbed(window, role)) {
            cancel(window.flamingoOut);
            delete window.flamingoOut;
            this.ended(window);
        }
    }

    // where a minimized window goes: its icon, when a taskbar told KWin;
    // else by the shell's layout
    place(window) {
        const icon = window.iconGeometry;
        if (icon && icon.width != 0 && icon.height != 0) {
            return { x: icon.x + icon.width / 2, y: icon.y + icon.height / 2, w: icon.width, h: icon.height };
        }
        // its item on the shell's taskbar or dock (which is on the first monitor)
        const k = this.icons ? this.item(window) : -1;
        if (k >= 0) {
            // (effects.screens: a list, not a function, in KWin 6)
            const screens = typeof effects.screens === "function" ? effects.screens() : effects.screens;
            const origin = screens && screens.length ? screens[0].geometry : { x: 0, y: 0 };
            const i = this.icons;
            return { x: origin.x + i.x + k * i.sx + i.size / 2, y: origin.y + i.y + k * i.sy + i.size / 2, w: i.size, h: i.size };
        }
        const screen = window.screen ? window.screen.geometry : window.geometry;
        if (this.target === "bottom") {
            return { x: screen.x + screen.width / 2, y: screen.y + screen.height };
        }
        if (this.target === "left") {
            return { x: screen.x, y: screen.y + screen.height / 2 };
        }
        return { x: screen.x, y: screen.y };
    }

    // GNOME's _minimizeWindow: scaled to its icon's size (to nothing in the
    // corner), its middle onto the icon's, ease-out-expo; no fading
    moves(window, to) {
        const rect = window.geometry;
        return {
            size: { value1: rect.width, value2: rect.height },
            small: { value1: to.w || 0, value2: to.h || 0 },
            // (a size animation is about the window's middle: moved so
            // that its middle ends on the place)
            shift: { value1: to.x - rect.x - rect.width / 2, value2: to.y - rect.y - rect.height / 2 }
        };
    }

    minimized(window) {
        if (effects.hasActiveFullScreenEffect || !this.ours(window)) {
            return;
        }
        if (window.flamingoUnmin) {
            if (redirect(window.flamingoUnmin, Effect.Backward)) {
                return;
            }
            cancel(window.flamingoUnmin);
            delete window.flamingoUnmin;
        }
        if (window.flamingoMin) {
            if (redirect(window.flamingoMin, Effect.Forward)) {
                return;
            }
            cancel(window.flamingoMin);
        }
        window.setData(Effect.WindowForceBlurRole, true);
        const m = this.moves(window, this.place(window));
        window.flamingoMin = animate({
            window: window,
            curve: QEasingCurve.OutExpo,
            duration: animationTime(MINIMIZE_TIME),
            keepAlive: false,
            animations: [
                { type: Effect.Size, from: m.size, to: m.small },
                { type: Effect.Translation, from: { value1: 0, value2: 0 }, to: m.shift }
            ]
        });
    }

    unminimized(window) {
        if (effects.hasActiveFullScreenEffect || !this.ours(window)) {
            return;
        }
        if (window.flamingoMin) {
            if (redirect(window.flamingoMin, Effect.Backward)) {
                return;
            }
            cancel(window.flamingoMin);
            delete window.flamingoMin;
        }
        if (window.flamingoUnmin) {
            if (redirect(window.flamingoUnmin, Effect.Forward)) {
                return;
            }
            cancel(window.flamingoUnmin);
        }
        window.setData(Effect.WindowForceBlurRole, true);
        const m = this.moves(window, this.place(window));
        window.flamingoUnmin = animate({
            window: window,
            curve: QEasingCurve.OutExpo,
            duration: animationTime(MINIMIZE_TIME),
            keepAlive: false,
            animations: [
                { type: Effect.Size, from: m.small, to: m.size },
                { type: Effect.Translation, from: m.shift, to: { value1: 0, value2: 0 } }
            ]
        });
    }
}

new FlamingoWindows();
