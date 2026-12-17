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
    Not a window being dragged or resized by hand, nor the others while one
    is stretched (the layout follows the hand). Turned off, the windows ease
    back the same way. A window told several things at once (its title bar
    taken, unmaximized, put in its tile) makes one move: each change goes on
    from where the window is seen, not from where KWin had it. The old
    picture fades into the new one as it is stretched. One that opens, opens
    in its tile.
    Maximize and restore are here too (KWin's own maximize effect is off:
    with two effects on one window, unmaximizing into a tile jumped):
    _sizeChangeWindow, WINDOW_ANIMATION_TIME 250 ms, ease-out-quad.
    All of these last what they last in GNOME, whatever Plasma's animation
    speed is (as the overview's do); none when its animations are off.
    Quick tiling (Super+Left/Right, KWin's quick tiles, tiling off): the same
    ease into the tile and out of it, as mutter's tile animation. Told by
    KWin's tile signals where it has them (EffectWindow::windowTileChanged,
    after 6.8); before that, by the boxes: a move or resize no hand made
    into or out of a box against the monitor's left or right edge and at
    least three fifths of its height (a half, a maximized window), not one
    of a stream (a program resizing itself as it goes).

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
const TILE_AFTER = 1500;            // (turned off: programs take a moment to draw at their old size)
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
        this.offAt = 0;
        this.loadConfig();
    }

    loadConfig() {
        const was = this.tiling;
        this.target = String(effect.readConfig("Target", "corner"));
        this.tiling = String(effect.readConfig("Tiling", false)) === "true";
        if (was && !this.tiling) {
            this.offAt = Date.now();
        }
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
        if (this.stretching) {
            this.drop(window);
            return;
        }
        const maxed = Date.now() - (window.flamingoMaxAt || 0) < TILE_LATE;
        const stream = Date.now() - (window.flamingoLastMove ? window.flamingoLastMove.at : 0) < TILE_STREAM;
        const tiled = window.windowTileChanged
            ? Date.now() - (window.flamingoTileAt || 0) < TILE_LATE
            : !stream && !window.move && !window.resize && !maxed && (this.edged(window, old) || this.edged(window, window.geometry));
        window.flamingoLastMove = { old: old, at: Date.now(), done: tiled || maxed || this.layout() };
        if (!this.layout() && !tiled && !maxed) {
            return;
        }
        this.ease(window, old, maxed && !this.layout());
    }

    // the layout moves windows: while tiling is on, and just after
    layout() {
        return this.tiling || Date.now() - this.offAt < TILE_AFTER;
    }

    // the window's picture as it is, before a change of size: faded into the new one
    before(window) {
        // (only with a title bar of KWin's. A program that draws its own, GTK's,
        // Firefox's, Electron's, is rounded by flamingo_glass from a picture
        // of it (glass.cpp updateCorners): the fade's old picture got into
        // that one and stayed, stretched, until the program drew again,
        // 2026-12-17)
        if (!window.hasDecoration) {
            return;
        }
        if (this.live(window, "flamingoFade") || window.move || window.resize || window.minimized || this.live(window, "flamingoIn") || window.flamingoOut
                || this.live(window, "flamingoUnmin") || this.stretching || this.still() || effects.hasActiveFullScreenEffect
                || !this.ours(window) || !window.visible) {
            return;
        }
        this.mark(window, "flamingoFade", TILE_TIME, animate({
            window: window,
            duration: TILE_TIME,
            keepAlive: false,
            animations: [{ type: Effect.CrossFadePrevious, from: 0, to: 1, curve: QEasingCurve.OutCubic }]
        }));
    }

    // Plasma's animations are off
    still() {
        return animationTime(1000) <= 1;
    }

    // GNOME's own times, whatever Plasma's animation speed is (CachyOS comes
    // with a quarter of them: a window opened in 37 ms)
    time(ms) {
        return this.still() ? 1 : ms;
    }

    // its move and its fade ended here
    drop(window) {
        for (const k of ["flamingoTile", "flamingoFade"]) {
            if (window[k]) {
                cancel(window[k]);
                delete window[k];
            }
        }
        delete window.flamingoTween;
    }

    // where a window on its way is seen now
    seen(window) {
        const t = window.flamingoTween;
        const p = t ? (Date.now() - t.at) / TILE_TIME : 1;
        if (p >= 1) {
            return null;
        }
        const e = 1 - Math.pow(1 - Math.max(0, p), t.quad ? 2 : 3);
        const mix = (k) => t.from[k] + (t.to[k] - t.from[k]) * e;
        return { x: mix("x"), y: mix("y"), width: mix("width"), height: mix("height") };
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

    ease(window, old, quad) {
        if (window.move || window.resize || window.minimized || window.fullScreen || window.flamingoOut || this.still()) {
            this.drop(window);
            return;
        }
        // just opened, or just back from its icon: that, in its new place
        if (this.live(window, "flamingoIn") || this.live(window, "flamingoUnmin")) {
            if (Date.now() - (window.flamingoInAt || 0) < TILE_LATE) {
                if (this.live(window, "flamingoIn")) {
                    cancel(window.flamingoIn);
                    delete window.flamingoIn;
                    this.open(window);
                } else {
                    cancel(window.flamingoUnmin);
                    delete window.flamingoUnmin;
                    this.unminimized(window, true);
                }
            }
            return;
        }
        const now = window.geometry;
        // (only moved: its picture is the same)
        if (this.live(window, "flamingoFade") && !window.flamingoTween && old && Math.abs(old.width - now.width) < 1 && Math.abs(old.height - now.height) < 1) {
            cancel(window.flamingoFade);
            delete window.flamingoFade;
        }
        if (!old || old.width <= 0 || old.height <= 0 || (old.x === now.x && old.y === now.y
                && old.width === now.width && old.height === now.height)) {
            return;
        }
        if (window.flamingoTile) {
            cancel(window.flamingoTile);
            delete window.flamingoTile;
        }
        old = this.seen(window) || old;
        window.flamingoTween = { from: { x: old.x, y: old.y, width: old.width, height: old.height },
                                 to: { x: now.x, y: now.y, width: now.width, height: now.height }, at: Date.now(), quad: quad };
        if (this.live(window, "flamingoFade")) {
            window.flamingoFadeTill = Date.now() + TILE_TIME;
            retarget(window.flamingoFade, 1, TILE_TIME);
        }
        window.setData(Effect.WindowForceBlurRole, true);
        const dx = (old.x + old.width / 2) - (now.x + now.width / 2);
        const dy = (old.y + old.height / 2) - (now.y + now.height / 2);
        this.mark(window, "flamingoTile", TILE_TIME, animate({
            window: window,
            curve: quad ? QEasingCurve.OutQuad : QEasingCurve.OutCubic,
            duration: TILE_TIME,
            keepAlive: false,
            animations: [
                { type: Effect.Size, from: { value1: old.width, value2: old.height }, to: { value1: now.width, value2: now.height } },
                { type: Effect.Translation, from: { value1: dx, value2: dy }, to: { value1: 0, value2: 0 } }
            ]
        }));
    }

    // an animation's mark on its window: its id, and when it is over (KWin
    // tells animationEnded the window alone, the id always 0: a mark waiting
    // for its own id stayed, and a window that had opened with an animation
    // never eased into the layout, 2026-12-17)
    mark(window, k, ms, id) {
        window[k] = id;
        window[k + "Till"] = Date.now() + ms;
    }
    live(window, k) {
        return window[k] !== undefined && Date.now() < window[k + "Till"];
    }
    ended(window) {
        for (const k of ["flamingoTile", "flamingoFade", "flamingoIn", "flamingoUnmin"]) {
            // (it may come a frame or two before its time by this clock)
            if (window[k] !== undefined && Date.now() > window[k + "Till"] - 40) {
                delete window[k];
                if (k === "flamingoTile") {
                    delete window.flamingoTween;
                }
            }
        }
        if (!this.live(window, "flamingoTile") && !this.live(window, "flamingoMin")) {
            window.setData(Effect.WindowForceBlurRole, null);
        }
    }

    watch(window) {
        // (KWin 6: the window's own signal, EffectWindow::windowFrameGeometryChanged)
        if (window.windowFrameGeometryChanged) {
            window.windowFrameGeometryChanged.connect((w, old) => this.moved(w || window, old));
        }
        if (window.windowFrameGeometryAboutToChange) {
            window.windowFrameGeometryAboutToChange.connect(() => {
                if (this.layout()) {
                    this.before(window);
                }
            });
        }
        if (window.windowMaximizedStateAboutToChange) {
            window.windowMaximizedStateAboutToChange.connect(() => {
                window.flamingoMaxAt = Date.now();
                this.before(window);
            });
        }
        // one of the layout's stretched by hand: the others keep up with it
        if (window.windowStartUserMovedResized) {
            window.windowStartUserMovedResized.connect(() => {
                this.drop(window);
                this.stretching = window.resize;
            });
            window.windowFinishUserMovedResized.connect(() => { this.stretching = false; });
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
        window.flamingoInAt = Date.now();
        this.open(window);
    }

    open(window) {
        window.setData(Effect.WindowForceBlurRole, true);
        const h = window.geometry.height;
        if (window.dialog || window.modal) {
            this.mark(window, "flamingoIn", this.time(DIALOG_SHOW_TIME), animate({
                window: window,
                curve: QEasingCurve.OutQuad,
                duration: this.time(DIALOG_SHOW_TIME),
                animations: [
                    { type: Effect.Scale, from: { value1: 1, value2: 0 } },
                    { type: Effect.Opacity, from: 0 }
                ]
            }));
            return;
        }
        this.mark(window, "flamingoIn", this.time(SHOW_TIME), animate({
            window: window,
            curve: QEasingCurve.OutExpo,
            duration: this.time(SHOW_TIME),
            animations: [
                { type: Effect.Scale, from: { value1: 0.01, value2: 0.05 } },
                // (the scale is about its middle: moved down by what it lost
                // below, so its bottom edge stays where it is)
                { type: Effect.Translation, from: { value1: 0, value2: h * (1 - 0.05) / 2 }, to: { value1: 0, value2: 0 } },
                { type: Effect.Opacity, from: 0 }
            ]
        }));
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
                duration: this.time(DIALOG_DESTROY_TIME),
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
            duration: this.time(DESTROY_TIME),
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
        // its item on the shell's taskbar or dock (places on the whole desktop:
        // logic/litewin.luau adds where the bar's monitor is)
        const k = this.icons ? this.item(window) : -1;
        if (k >= 0) {
            const i = this.icons;
            return { x: i.x + k * i.sx + i.size / 2, y: i.y + k * i.sy + i.size / 2, w: i.size, h: i.size };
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
        this.mark(window, "flamingoMin", this.time(MINIMIZE_TIME), animate({
            window: window,
            curve: QEasingCurve.OutExpo,
            duration: this.time(MINIMIZE_TIME),
            keepAlive: false,
            animations: [
                { type: Effect.Size, from: m.size, to: m.small },
                { type: Effect.Translation, from: { value1: 0, value2: 0 }, to: m.shift }
            ]
        }));
    }

    unminimized(window, again) {
        if (!again) {
            window.flamingoInAt = Date.now();
        }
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
        this.mark(window, "flamingoUnmin", this.time(MINIMIZE_TIME), animate({
            window: window,
            curve: QEasingCurve.OutExpo,
            duration: this.time(MINIMIZE_TIME),
            keepAlive: false,
            animations: [
                { type: Effect.Size, from: m.small, to: m.size },
                { type: Effect.Translation, from: m.shift, to: { value1: 0, value2: 0 } }
            ]
        }));
    }
}

new FlamingoWindows();
