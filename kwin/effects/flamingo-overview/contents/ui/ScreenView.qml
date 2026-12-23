/*
    One monitor of the overview: the workspaces side by side as cards, each
    with its windows laid out (layout.js), the search entry, the workspace
    thumbnails, the dash and the shell's bar; and, on the first monitor, the
    app grid (AppGrid.qml), for which the workspace shrinks to a small card
    under the search entry (ControlsState.APP_GRID).
    The geometry is parts/overview/layout.plm's (gnome-shell 51
    overviewControls.js ControlsManagerLayout, workspacesView.js).

    SPDX-License-Identifier: GPL-3.0-or-later
*/

import QtQuick
import QtQuick.Effects
import org.kde.kwin as KWin
import "layout.js" as Layout

FocusScope {
    id: view
    focus: true

    property var fx
    readonly property var screen: KWin.SceneView.screen
    readonly property var th: fx.theme
    readonly property var shell: fx.shell
    // the overview is on this monitor (Separate Workspaces per Monitor: on
    // the one it was opened on; else on all of them)
    readonly property bool here: !fx.perMonitor || fx.ovScreen === null || fx.ovScreen === view.screen
    readonly property real t: here ? fx.t : 0
    readonly property real sx0: screen ? screen.geometry.x : 0
    readonly property real sy0: screen ? screen.geometry.y : 0
    // the monitor with the shell's bar
    readonly property bool barHere: {
        const order = KWin.Workspace.screenOrder;
        return !order || order.length === 0 || order[0] === view.screen;
    }
    // the dash, the search and the thumbnails are on the first monitor only,
    // as GNOME's; with workspaces per monitor, where the overview is
    readonly property bool primary: fx.perMonitor ? here : barHere
    // the workspaces slide on this monitor (Core startSlide)
    readonly property bool slides: fx.perMonitor ? fx.slideScreen === view.screen : barHere
    // a live picture of this monitor's desktop: while workspaces slide, and
    // while the overview is on another monitor
    readonly property bool asDesktop: fx.sliding || !here

    // ---- the workspaces
    readonly property var desks: KWin.Workspace.desktops
    readonly property var curDesk: KWin.SceneView.currentDesktop || KWin.Workspace.currentDesktop   // (this monitor's)
    readonly property int curIndex: {
        const d = view.desks;
        for (let i = 0; i < d.length; i++) {
            if (d[i] === view.curDesk) {
                return i;
            }
        }
        return 0;
    }
    // where the view is among them: it slides when the workspace changes
    // (workspacesView.js WORKSPACE_SWITCH_TIME 250 ms, ease-out-cubic)
    property real wsPos: curIndex
    property bool jump: false
    Behavior on wsPos {
        // (a slide's view is made as the effect is being shown: sliding already, not yet visible)
        enabled: (view.fx.visible || view.fx.sliding) && !view.jump
        NumberAnimation {
            duration: view.th.time
            easing.type: Easing.OutCubic
            // (a slide from the desktop: over, the effect goes)
            onRunningChanged: if (!running && view.slides && view.fx.sliding && Math.abs(view.wsPos - view.curIndex) < 0.001) view.fx.slideDone()
        }
    }
    // made for a slide (Core startSlide): from the workspace left to the one shown
    function beginSlide() {
        if (fx.turnDrag) {
            if (fx.turnScreen === screen) {
                fx.hereTurner = turner;
                const p = KWin.Workspace.cursorPos;
                turnPress(Qt.point(p.x - sx0, p.y - sy0));
            }
            return;
        }
        if (!fx.sliding || fx.slideFrom < 0 || (fx.perMonitor && !slides)) {
            return;
        }
        jump = true;
        wsPos = fx.slideFrom;
        jump = false;
        wsPos = Qt.binding(() => view.curIndex);
        if (Math.abs(wsPos - curIndex) < 0.001 && slides) {
            fx.slideDone();
        }
    }

    // ---- Settings › Appearance › More › Desktop Cube: the workspaces are
    // the sides of a cube, which turns while they change and stands in the
    // overview; in the app grid it unfolds (the row as it is without it).
    // The geometry is the Desktop Cube extension's (Simon Schneegans,
    // extension.js: _getFaceAngle, _getCenterDist, _getExplodeFactors and its
    // defaults), in GNOME's perspective (Clutter's: 60° from top to bottom).
    readonly property bool cube: shell.cube === true && desks.length > 1
    readonly property real fold: cube ? 1 - at : 0
    // (Desktop Cube › Closed Cube, the default: four sides, a quarter turn
    // each, or one each past four; off, the extension's last-first-gap: the
    // workspaces spread over half a turn)
    readonly property real faceAngle: (shell.cubeClosed !== false ? 360 / Math.max(desks.length, 4)
                                       : desks.length === 2 ? 90 : 180 / Math.max(desks.length - 1, 1)) * Math.PI / 180
    readonly property real faceW: mix(width, cw + 2 * 80, t)                        // workpace-separation 80
    readonly property real cubeD: faceW / 2 / Math.tan(faceAngle / 2)               // the sides' distance from its middle
    readonly property real camD: height / 2 / Math.tan(Math.PI / 6)
    // dragged on the empty overview it turns, up and down too (pitch −1 to 1:
    // 50°, MAX_VERTICAL_ROTATION), moves back and its windows come off it
    property real pitch: 0
    property bool turning: false
    NumberAnimation on pitch {
        id: pitchBack
        running: false
        to: 0
        duration: view.th.time
        easing.type: Easing.OutCubic
    }
    readonly property real turnH: cube ? 1 - 2 * Math.abs(Math.abs(wsPos % 1) - 0.5) : 0
    readonly property real cornerOut: 0.5 * (Math.sqrt(cubeD * cubeD + width * width / 4) - cubeD)      // window-parallax 0.5
    readonly property real pitchOut: Math.max(width, height) / 2                    // do-explode
    readonly property real cubeBack: Math.max(turnH * cornerOut, Math.abs(pitch) * (1.2 * 2 * (pitchOut + cubeD) * camD / Math.max(width, 1) - cubeD)) * fold   // PADDING_V_ROTATION 0.2
    readonly property real explode: Math.max(turnH * cornerOut, Math.abs(pitch) * pitchOut) * fold
    // where a point of the side d steps from the shown one, e px off it, is
    // seen: the matrix for an item at (ix, iy) laid out as on the front side
    function face(d, e, ix, iy) {
        if (!cube || (Math.abs(d) < 0.00001 && cubeBack < 0.001 && pitch === 0)) {
            return Qt.matrix4x4();
        }
        const a = Math.pow(fold, 1.5) * d * faceAngle, c = Math.cos(a), s = Math.sin(a);
        const f = -pitch * 50 * Math.PI / 180, cf = Math.cos(f), sf = Math.sin(f);
        const px = mix(width / 2, ccx, t), py = mix(height / 2, ccy, t), vx = width / 2, vy = height / 2;
        // (horizontal-stretch 80, with four workspaces or fewer: the sides beside it seen)
        const tx = desks.length <= 4 ? Math.max(-1, Math.min(1, d)) * t * 80 * fold : 0;
        // each as [of x, of y, constant], in the item's own coordinates
        const zc = [-s, 0, -s * (ix - px) + (cubeD + e) * c - cubeBack];
        const xr = [c, 0, c * (ix - px) + (cubeD + e) * s + tx + px - vx];
        const yr = [-sf * zc[0], cf, cf * (iy - py) - sf * zc[2] + py - vy];
        const w = [-cf * zc[0] / camD, -sf / camD, 1 - (sf * (iy - py) + cf * zc[2] - cubeD) / camD];
        const x = k => xr[k] + (vx - ix) * w[k], y = k => yr[k] + (vy - iy) * w[k];
        return Qt.matrix4x4(x(0), x(1), 0, x(2),
                            y(0), y(1), 0, y(2),
                            0, 0, 1, 0,
                            w[0], w[1], 0, w[2]);
    }
    // seen from behind: what is off the side is then under it
    // (turned as face() turns it: by as much as the cube is folded)
    function facesAway(d) {
        const c = Math.cos(Math.pow(fold, 1.5) * d * faceAngle) * Math.cos(pitch * 50 * Math.PI / 180);
        return cube && c * (camD + cubeD + cubeBack) < cubeD;
    }
    property real turnFrom: 0
    property point turnAt: Qt.point(0, 0)
    // the pointer where it is on this monitor, in the view's own coordinates
    function pointerHere() {
        const p = KWin.Workspace.cursorPos;
        return Qt.point(p.x - sx0, p.y - sy0);
    }
    function turnPress(p) {
        turnAt = p;
        turnFrom = wsPos;
    }
    // (said as it moves with the button down: true once it is a turn, not a click)
    function turnMove(p) {
        const dx = p.x - turnAt.x, dy = p.y - turnAt.y;
        if (!turning) {
            if (!cube || (!fx.turnDrag && (t < 0.999 || at > 0.001 || Math.max(Math.abs(dx), Math.abs(dy)) < 8))) {
                return;
            }
            if (fx.turnOwner !== null && fx.turnOwner !== view) {
                console.warn("flamingo-overview: cube already turned from", fx.turnOwner.screen ? fx.turnOwner.screen.name : "?",
                             "- not from", screen ? screen.name : "?");
                return;
            }
            fx.turnOwner = view;
            turning = true;
            pitchBack.stop();
            jump = true;
        }
        // (once a frame at most: a mouse says where it is up to a thousand
        // times a second, and each time every side and window was turned)
        turnTo = p;
        if (!turnPace.running) {
            turnNow();
            turnPace.start();
        } else {
            turnPace.late = true;
        }
    }
    property point turnTo: Qt.point(0, 0)
    function turnNow() {
        // (mouse-rotation-speed 2)
        const pos = Math.max(0, Math.min(desks.length - 1, turnFrom - 2 * (turnTo.x - turnAt.x) / Math.max(width, 1)));
        const tilt = Math.max(-1, Math.min(1, 2 * (turnTo.y - turnAt.y) / Math.max(height, 1)));
        wsPos = pos;
        pitch = tilt;
        fx.turned(view, pos, tilt, false);
    }
    Timer {
        id: turnPace
        property bool late: false
        // (a little less than a frame at 165 Hz, so that none goes without)
        interval: 5
        onTriggered: {
            if (late && view.turning) {
                late = false;
                view.turnNow();
                start();
            }
        }
    }
    // while the cube is turned, what is behind the windows (their glass) stays
    // as it was: the wallpaper was blurred again for every window each frame,
    // at the windows' full size when turned from the desktop
    readonly property bool turningCube: cube && (turning || fx.turnDrag || turnedBy)
    property bool turnedBy: false       // (by another monitor's view)
    readonly property bool glassStill: turningCube && glassSettled
    property bool glassSettled: false
    onTurningCubeChanged: {
        glassSettled = false;
        if (turningCube) {
            glassTimer.restart();
        }
    }
    // (a picture made just now is empty for its first frames)
    Timer {
        id: glassTimer
        interval: 150
        onTriggered: view.glassSettled = true
    }
    Connections {
        target: view.fx
        function onTurned(by, pos, tilt, over) {
            // (not while this one turns it: fx.turnOwner)
            if (by === view || view.turning || view.fx.perMonitor || !view.cube) {
                return;
            }
            pitchBack.stop();
            view.jump = !over;
            view.turnedBy = !over;
            if (over) {
                view.wsPos = Qt.binding(() => view.curIndex);
                pitchBack.restart();
            } else {
                view.wsPos = pos;
                view.pitch = tilt;
            }
        }
    }
    // from the desktop (Core startTurn): the press was the shell's, so no
    // MouseArea has it, nor would a DragHandler take it up. A PinchHandler of
    // one point does, as the pointer next moves with the button down, and
    // says when it is let go. Moves it does not take up are a pointer whose
    // button was up before this came.
    PinchHandler {
        id: turner
        target: null
        minimumPointCount: 1
        maximumPointCount: 1
        enabled: view.fx.turnDrag && view.fx.turnScreen === view.screen
        property int idle: 0
        function letGo() {
            if (view.fx.turnHeld) {
                view.turnEnd();
                view.fx.turnOver();
            }
        }
        onActiveChanged: {
            idle = 0;
            if (active) {
                view.fx.turnGuard.stop();
            } else {
                letGo();
            }
        }
        onCentroidChanged: {
            if (view.fx.turnHeld && (centroid.pressedButtons & Qt.LeftButton)) {
                idle = 0;
                view.turnMove(centroid.position);
            }
        }
    }
    HoverHandler {
        enabled: turner.enabled
        onPointChanged: if (!turner.active && view.fx.turnHeld && ++turner.idle > 6) turner.letGo()
    }
    function turnEnd() {
        if (!turning) {
            return false;
        }
        if (turnPace.late) {
            turnPace.late = false;
            turnNow();
        }
        turning = false;
        jump = false;
        if (fx.turnOwner === view) {
            fx.turnOwner = null;
        }
        // (the next one from a quarter of the way)
        const moved = wsPos - turnFrom;
        go(Math.abs(moved) < 0.25 ? Math.round(turnFrom) : Math.round(wsPos + (moved > 0 ? 0.25 : -0.25)));
        wsPos = Qt.binding(() => view.curIndex);
        pitchBack.restart();
        fx.turned(view, wsPos, 0, true);
        return true;
    }
    function go(i) {
        if (i >= 0 && i < view.desks.length) {
            if (view.fx.perMonitor) {
                KWin.Workspace.setCurrentDesktopForScreen(view.desks[i], view.screen);
            } else {
                KWin.Workspace.currentDesktop = view.desks[i];
            }
        }
    }

    // ---- the shell's bar and dock, as it says they are
    readonly property int layoutMode: shell.layout === undefined ? 0 : shell.layout   // 0 GNOME, 1 Taskbar, 2 Top Bar & Dock, 3 Ubuntu
    // The Taskbar layout's overview is GNOME's, as mainline's (lite.plm,
    // topbar.plm tb.tk): the shell's bar is a top bar there ($panel_height,
    // 2.2 em), its taskbar fading out at the bottom as it comes in at the top
    readonly property real panelH: Math.round(th.fontBase * 2.2)
    readonly property var shellBar: shell.bar || ({ h: 32, bottom: false })
    // (with workspaces per monitor, the others have no bar's room to leave)
    readonly property var bar: fx.perMonitor && !barHere ? ({ h: 0, bottom: false }) : layoutMode === 1 && !keepBar ? ({ h: panelH, bottom: false }) : shellBar
    // Advanced Layout Settings › Taskbar in Overview: the taskbar stays where
    // it is, instead of the top bar and, on its monitor, the dash
    readonly property bool keepBar: layoutMode === 1 && barHere && shellBar.keep === true
    readonly property bool dockLeft: layoutMode === 3
    readonly property bool dockAlways: layoutMode === 2 || layoutMode === 3
    readonly property int dockIcon: dockAlways && shell.dock_icon ? shell.dock_icon : th.icon

    // ---- parts/overview/layout.plm
    readonly property real topY: bar.bottom ? 0 : bar.h
    readonly property real boxH: height - bar.h
    readonly property real spacing: Math.round(boxH * 0.02)                         // VERTICAL_SPACING_RATIO
    readonly property real entryH: 2 * th.padding * 1.5 + Math.round(th.fontBase * 1.25)
    readonly property real searchH: th.padding * 2 + entryH + th.padding
    readonly property real dashH: keepBar ? 0 : 2 * th.padding * 2 + th.icon + 2 * th.padding + th.margin * 3
    readonly property real dashW: dockLeft && primary ? dockIcon + 2 * th.padding + 2 * th.padding : 0
    readonly property bool thumbs: primary && desks.length > 2                      // NUM_WORKSPACES_THRESHOLD
    property real expand: thumbs ? 1 : 0
    Behavior on expand { NumberAnimation { duration: 200; easing.type: Easing.OutQuad } }   // RESCALE_ANIMATION_TIME
    readonly property real thumbS: 0.05                                             // MAX_THUMBNAIL_SCALE
    readonly property real thumbH: Math.round(height * thumbS) + 2 * th.padding
    readonly property real extra: (thumbH + Math.round(spacing * 0.4)) * expand
    // the window picker's box for the workspace
    readonly property real wpY: topY + searchH + Math.round(spacing * 0.6) + extra
    readonly property real wpH: boxH - (dockLeft ? spacing : dashH) - spacing - searchH - Math.round(spacing * 0.6) - extra
    // the app grid's share of the overview (the first monitor's): the box
    // shrinks to a small one under the search (SMALL_WORKSPACE_RATIO 0.15)
    readonly property real at: primary ? fx.at : 0
    readonly property real smallH: Math.round(boxH * 0.15)
    readonly property real wbY: mix(wpY, topY + searchH + spacing, at)
    readonly property real wbH: mix(wpH, smallH, at)
    // the card: the work area's shape, fitted and centred, in the window
    // picker (cw0…: the windows' slots are worked out for that one) and as it is now
    readonly property real areaW: Math.max(width - dashW, 1)
    readonly property real ar: areaW / Math.max(boxH, 1)
    readonly property real ch0: Math.max(Math.min(wpH, areaW / ar), 1)
    readonly property real cw0: ch0 * ar
    readonly property real cx0: Math.round(dashW + (areaW - cw0) / 2)
    readonly property real cy0: Math.round(wpY + (wpH - ch0) / 2)
    readonly property real ccy0: cy0 + ch0 / 2
    readonly property real ch: Math.max(Math.min(wbH, areaW / ar), 1)
    readonly property real cw: ch * ar
    readonly property real cx: Math.round(dashW + (areaW - cw) / 2)
    readonly property real cy: Math.round(wbY + (wbH - ch) / 2)
    readonly property real ccx: cx + cw / 2
    readonly property real ccy: cy + ch / 2
    // (a slot in the picker's card, as the card is now: scaled about its middle)
    readonly property real fit: cw / Math.max(cw0, 1)
    readonly property real gap: Math.max(24, Math.min(80, (areaW - cw) / 2 - 24))   // WORKSPACE_MIN/MAX_SPACING
    readonly property real step: cw + gap
    // .window-picker spacing 6 plus the chrome's oversize (the icon, 30 % out, and 5 px of growth)
    readonly property real winSpacing: th.padding + th.icon * 0.3 + 5

    function mix(a, b, k) {
        return a + (b - a) * k;
    }
    // the Immersive Workspace (kwin/scripts/flamingo-wm names it), and its
    // window. Its look (no wallpaper, its window as it is, the glow) is the
    // primary monitor's only (the shell's bar's: barHere): on the others it
    // is drawn as any workspace (the owner's choice, 2026-12-17)
    function immersive(desk) {
        return !!desk && desk.name === "Immersive" && barHere;
    }
    function immWindow(desk) {
        view.rev;
        const all = view.stack;
        for (let i = all.length - 1; i >= 0; i--) {
            if (Layout.wanted(all[i]) && Layout.on(all[i], desk)) {
                return all[i];
            }
        }
        return null;
    }

    // ---- the windows: counted again when one comes, goes or moves
    property int rev: 0
    // KWin's stacking order, read when the windows change (its property says
    // nothing when it changes: read in a binding, KWin warns at each open)
    property var stack: []
    // (the stack read: until then no shell's wallpaper surface is found)
    property bool ready: false
    function restack() {
        stack = KWin.Workspace.stackingOrder;
    }
    onRevChanged: restack()
    Component.onCompleted: {
        restack();
        ready = true;
        if (here) {
            fx.hereView = view;
        }
        beginSlide();
    }
    onHereChanged: if (here) fx.hereView = view
    Component.onDestruction: if (fx && fx.hereView === view) fx.hereView = null
    // a fullscreen window on it: the shell's bar is under that one
    readonly property bool covered: {
        view.rev;
        const all = view.stack;
        for (let i = 0; i < all.length; i++) {
            const w = all[i];
            if (w.fullScreen && !w.minimized && w.output === view.screen && Layout.wanted(w) && Layout.on(w, view.curDesk)) {
                return true;
            }
        }
        return false;
    }
    KWin.WindowModel {
        id: allWindows
    }
    Connections {
        target: KWin.Workspace
        function onWindowAdded(w) { view.rev++; }
        function onWindowRemoved(w) { view.rev++; }
        function onDesktopsChanged() { view.rev++; }
    }
    function winsOn(desk) {
        const out = [];
        const all = view.stack;
        for (let i = 0; i < all.length; i++) {
            const w = all[i];
            if (Layout.wanted(w) && w.output === view.screen && Layout.on(w, desk)) {
                out.push({ id: String(w.internalId), x: w.x - view.sx0, y: w.y - view.sy0, w: w.width, h: w.height });
            }
        }
        return out;
    }
    function activate(w) {
        KWin.Workspace.activeWindow = w;
        fx.close();
    }
    // a preview let go at p (this view's coordinates): onto a thumbnail, or
    // the workspace beside, it goes there (workspace.js acceptDrop)
    property int dragCard: -1
    function dropTarget(p) {
        if (view.thumbs && view.at < 0.5 && p.y >= thumbRow.y && p.y <= thumbRow.y + thumbRow.height) {
            const i = Math.floor((p.x - thumbRow.x) / (thumbRow.tw + view.th.padding));
            if (i >= 0 && i < view.desks.length && p.x >= thumbRow.x) {
                return i;
            }
        }
        if (p.y >= view.cy && p.y <= view.cy + view.ch) {
            if (p.x < view.cx - view.gap / 2) {
                return view.curIndex - 1;
            }
            if (p.x > view.cx + view.cw + view.gap / 2) {
                return view.curIndex + 1;
            }
        }
        return -1;
    }
    function drop(w, p) {
        const i = dropTarget(p);
        if (i >= 0 && i < view.desks.length && i !== view.curIndex && !w.onAllDesktops) {
            w.desktops = [view.desks[i]];
            view.rev++;
        }
    }

    // ---- keys: Escape and the workspaces; anything typed is the shell's search
    // (with the pointer on another monitor they may come to that one's view)
    Keys.onPressed: (event) => {
        (view.here || !fx.hereView ? view : fx.hereView).pressed(event);
    }
    function pressed(event) {
        const plain = !(event.modifiers & (Qt.ControlModifier | Qt.AltModifier | Qt.MetaModifier));
        // the search: what is typed goes in its entry (search.js
        // startSearch), Backspace takes the last letter, Escape empties it
        // first; while it shows results, the keys move among them
        if (view.primary && plain && event.text.length > 0 && event.text.charCodeAt(0) > 32) {
            fx.query += event.text;
            event.accepted = true;
            return;
        }
        if (view.primary && fx.searching) {
            if (event.key === Qt.Key_Backspace) {
                fx.query = (event.modifiers & Qt.ControlModifier) ? "" : fx.query.slice(0, -1);
            } else if (event.key === Qt.Key_Escape) {
                fx.query = "";
            } else if (!searchView.navKey(event.key)) {
                return;
            }
            event.accepted = true;
            return;
        }
        // the app grid's own keys first (its focus: AppGrid.qml navKey)
        if (fx.grid && view.primary && appGrid.menuFor <= -3 && !(event.modifiers & (Qt.ControlModifier | Qt.AltModifier | Qt.MetaModifier))
                && appGrid.navKey(event.key)) {
            event.accepted = true;
            return;
        }
        if (event.key === Qt.Key_Escape) {
            // a menu (the dash's, the grid's), a folder, then the app grid, then the overview (overviewControls.js)
            if (dashView.menuFor >= 0) {
                dashView.menuFor = -1;
            } else if (appGrid.menuFor > -3) {
                appGrid.menuFor = -3;
            } else if (appGrid.folder >= 0) {
                appGrid.folder = -1;
            } else if (fx.grid && view.primary) {
                fx.showGrid(false);
            } else {
                fx.close();
            }
        } else if (event.key === Qt.Key_Left || event.key === Qt.Key_PageUp) {
            if (fx.grid && view.primary) {
                appGrid.turn(-1);
            } else {
                view.go(view.curIndex - 1);
            }
        } else if (event.key === Qt.Key_Right || event.key === Qt.Key_PageDown) {
            if (fx.grid && view.primary) {
                appGrid.turn(1);
            } else {
                view.go(view.curIndex + 1);
            }
        } else if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter) {
            fx.close();
        } else {
            return;
        }
        event.accepted = true;
    }

    // #overviewGroup
    // (under the cards, whose z goes below 0 on the Desktop Cube)
    Rectangle {
        z: -1000
        anchors.fill: parent
        color: view.th.systemBase
    }
    // Window Effect › Blurred Overview Background (mainline's
    // parts/background/background.plm): the wallpaper blurred once
    // (tools/lens-wall.py's lock-blur.png, the shell's bpic), dimmed 35 %
    Item {
        z: -1000
        anchors.fill: parent
        visible: view.shell.ovblur === true && String(view.shell.bpic || "") !== "" && view.t > 0.001
        opacity: view.t
        Image {
            anchors.fill: parent
            source: parent.visible ? "file://" + String(view.shell.bpic).replace(/\?.*$/, "") + "?" + String(view.shell.bpic).replace(/^[^?]*\??/, "") : ""
            fillMode: Image.PreserveAspectCrop
            smooth: true
            cache: false
            asynchronous: true
        }
        Rectangle {
            anchors.fill: parent
            color: "black"
            opacity: 0.35
        }
    }
    // the empty overview: a click leaves it; the wheel changes workspace
    MouseArea {
        id: emptyArea
        z: -1000
        anchors.fill: parent
        property bool turned: false
        onPressed: (mouse) => { turned = false; view.turnPress(mapToItem(view, mouse.x, mouse.y)); }
        onPositionChanged: (mouse) => view.turnMove(mapToItem(view, mouse.x, mouse.y))
        onReleased: turned = view.turnEnd()
        onCanceled: view.turnEnd()
        onClicked: if (!turned) view.fx.close()
        // (one workspace a notch, then none until the turn is over, as
        // gnome-shell's _canScroll: a touchpad's or a free-spinning wheel's
        // many small steps, whose sideways and upward parts disagree, sent
        // it one way and back each event, a flicker between two sides)
        // (each axis added up on its own, the larger deciding; forgotten
        // after a pause)
        property real wheelX: 0
        property real wheelY: 0
        onWheel: (wheel) => {
            wheelIdle.restart();
            if (wheelRest.running) {
                return;
            }
            wheelX += wheel.angleDelta.x;
            wheelY += wheel.angleDelta.y;
            const d = Math.abs(wheelX) > Math.abs(wheelY) ? wheelX : wheelY;
            if (Math.abs(d) < 120) {
                return;
            }
            view.go(view.curIndex + (d > 0 ? -1 : 1));
            wheelX = 0;
            wheelY = 0;
            wheelRest.restart();
        }
        Timer {
            id: wheelRest
            interval: view.th.time
        }
        Timer {
            id: wheelIdle
            interval: 300
            onTriggered: {
                emptyArea.wheelX = 0;
                emptyArea.wheelY = 0;
            }
        }
    }

    // ---- the workspaces: a card each (the wallpaper, round corners in the
    // overview), the ones beside the shown one at 0.94 (WORKSPACE_INACTIVE_SCALE)
    // ---- the Immersive Workspace's glow, under every card: drawn before
    // them, so a neighbouring workspace's card covers it (mainline draws it
    // first too: parts/background/background.plm)
    Repeater {
        model: view.desks.length
        delegate: Item {
            id: glowCard
            z: -900
            required property int index
            anchors.fill: parent
            readonly property var c: cardRepeater.count > index ? cardRepeater.itemAt(index) : null
            opacity: c ? c.opacity : 0
            visible: c !== null && c.visible
            transform: Matrix4x4 { matrix: glowCard.c ? view.face(glowCard.c.d, 0, 0, 0) : Qt.matrix4x4() }
        // the Immersive Workspace's glow (mainline's ambilight,
        // parts/background/background.plm): its window's picture, made
        // small and blurred (only its broad colours), a still of it taken
        // every 1.5 s and faded over the last in 1.2 s (YouTube's ambient
        // mode), drawn four times round the card, each larger, fainter and
        // drifting its own way on a slow 24 s loop, so the glow has no edge
        // of its own; brighter in colour, as mainline's vivid frost
        Loader {
            // (Settings › Multitasking › Immersive Workspace › Ambient Glow: shell.glow)
            active: glowCard.c !== null && glowCard.c.imm && glowCard.c.seen && view.t > 0.01 && view.shell.glow !== false
            sourceComponent: Item {
                id: glow
                readonly property var w: view.immWindow(glowCard.c.desk)
                x: glowCard.c.cardX
                y: glowCard.c.cardY
                width: glowCard.c.cardW
                height: glowCard.c.cardH
                // the drift (mainline's amb.dx, amb.dy, amb.ds)
                property real dx: 0
                property real dy: 0
                property real ds: 0
                SequentialAnimation on dx { loops: Animation.Infinite
                    NumberAnimation { to: 1; duration: 6000; easing.type: Easing.InOutSine }
                    NumberAnimation { to: 0.3; duration: 6000; easing.type: Easing.InOutSine }
                    NumberAnimation { to: -1; duration: 6000; easing.type: Easing.InOutSine }
                    NumberAnimation { to: 0; duration: 6000; easing.type: Easing.InOutSine } }
                SequentialAnimation on dy { loops: Animation.Infinite
                    NumberAnimation { to: 0.5; duration: 6000; easing.type: Easing.InOutSine }
                    NumberAnimation { to: -1; duration: 6000; easing.type: Easing.InOutSine }
                    NumberAnimation { to: -0.4; duration: 6000; easing.type: Easing.InOutSine }
                    NumberAnimation { to: 0; duration: 6000; easing.type: Easing.InOutSine } }
                SequentialAnimation on ds { loops: Animation.Infinite
                    NumberAnimation { to: 1; duration: 6000; easing.type: Easing.InOutSine }
                    NumberAnimation { to: 0; duration: 6000; easing.type: Easing.InOutSine }
                    NumberAnimation { to: -1; duration: 6000; easing.type: Easing.InOutSine }
                    NumberAnimation { to: 0; duration: 6000; easing.type: Easing.InOutSine } }
                // its picture, small (a cheap, wide blur once scaled up), in
                // a clear margin the blur spreads into: the glow has no edge
                readonly property real gw: 160
                readonly property real gh: 100
                readonly property real pw: 96
                readonly property real ph: 54
                Item {
                    id: glowSource
                    width: glow.gw
                    height: glow.gh
                    visible: false
                    layer.enabled: true
                    layer.smooth: true
                    KWin.WindowThumbnail {
                        x: (glow.gw - glow.pw) / 2
                        y: (glow.gh - glow.ph) / 2
                        width: glow.pw
                        height: glow.ph
                        wId: glow.w ? glow.w.internalId : ""
                        visible: glow.w !== null
                    }
                }
                MultiEffect {
                    id: glowBlur
                    width: glow.gw
                    height: glow.gh
                    visible: false
                    layer.enabled: true
                    source: glowSource
                    autoPaddingEnabled: false
                    blurEnabled: true
                    blur: 1
                    blurMax: 32
                    saturation: 0.35
                }
                // the two stills, the newer faded in over the older
                property real fade: 0
                property int shown: 0
                Behavior on fade { NumberAnimation { duration: 1200; easing.type: Easing.InOutQuad } }
                ShaderEffectSource { id: stillA; sourceItem: glowBlur; live: false; hideSource: false; visible: false; width: glow.gw; height: glow.gh }
                ShaderEffectSource { id: stillB; sourceItem: glowBlur; live: false; hideSource: false; visible: false; width: glow.gw; height: glow.gh }
                Timer {
                    interval: 1500
                    running: true
                    repeat: true
                    triggeredOnStart: true
                    onTriggered: {
                        if (glow.shown === 0) { stillB.scheduleUpdate(); glow.shown = 1; glow.fade = 1; }
                        else { stillA.scheduleUpdate(); glow.shown = 0; glow.fade = 0; }
                    }
                }
                Repeater {
                    model: 4
                    delegate: Item {
                        required property int index
                        readonly property real sgn: 1 - 2 * (index % 2)
                        readonly property real sc: 1.05 + index * 0.1 + 0.015 * glow.ds * (index + 1)
                        readonly property real op: view.t * 0.8 * Math.pow(0.6, index)
                        // (the picture's part of it covers the card scaled by sc)
                        width: glow.width * sc * glow.gw / glow.pw
                        height: glow.height * sc * glow.gh / glow.ph
                        x: glow.width / 2 - width / 2 + glow.width * 0.02 * glow.dx * sgn * (0.6 + 0.3 * index)
                        y: glow.height / 2 - height / 2 - glow.height * 0.02 * glow.dy * sgn * (0.6 + 0.3 * index)
                        z: -index
                        ShaderEffect { anchors.fill: parent; property variant source: stillA; opacity: parent.op * (1 - glow.fade) }
                        ShaderEffect { anchors.fill: parent; property variant source: stillB; opacity: parent.op * glow.fade }
                    }
                }
            }
        }
        }
    }
    Repeater {
        id: cardRepeater
        model: view.desks.length
        delegate: Item {
            id: card
            required property int index
            readonly property var desk: view.desks[index]
            readonly property real d: index - view.wsPos
            // (its place in the row: on the cube, every side is laid out as
            // the front one and turned from there, view.face)
            readonly property real dr: d * (1 - view.fold)
            // (its corners cut by a mask, not drawn over in the overview's colour)
            readonly property bool masked: r > 0.5 && !imm && (view.cube || view.shell.ovblur === true)
            // (at rest too: a closed cube's sides beside the shown one are
            // seen from inside, and their windows showed through them, the
            // owner's, 2026-12-22)
            readonly property bool away: view.facesAway(d)
            readonly property real k: 1 - 0.06 * Math.min(Math.abs(dr), 1)
            readonly property real cardX: view.mix(dr * (view.width + view.th.wsSpacing), view.ccx + dr * view.step - view.cw * k / 2, view.t)
            readonly property real cardY: view.mix(0, view.ccy - view.ch * k / 2, view.t)
            readonly property real cardW: view.mix(view.width, view.cw * k, view.t)
            readonly property real cardH: view.mix(view.height, view.ch * k, view.t)
            // its corners (30 px at the overview's full size, scaled with it)
            readonly property real r: 30 * view.t * cardW / Math.max(view.width, 1)
            // (a neighbour already there at the slide's first frame, one
            // monitor away: made visible only once it moved in, its windows'
            // pictures came a frame late, a flicker)
            readonly property bool seen: desk !== undefined && Math.abs(d) < (view.pitch !== 0 ? 99 : view.t > 0.001 ? (view.cube ? 2.6 : 1.6) : 1.01)
            // (its windows in their order, how far each comes off the cube's side)
            readonly property var order: view.cube && seen && !imm ? (view.rev, view.winsOn(desk).map(w => w.id)) : []
            // the Immersive Workspace: no wallpaper, a glow of what it shows;
            // its windows, and every window with Static Workspace on, stay as
            // they are, scaled into the card (no slots), cut at its edge
            readonly property bool imm: view.immersive(desk)
            readonly property bool isStatic: imm || view.shell.static === true
            // its windows' slots, as if it were the one shown (layout.js)
            readonly property var slots: {
                view.rev;
                if (!card.seen || card.isStatic) {
                    return ({});
                }
                return Layout.compute(view.winsOn(card.desk), { x: view.cx0, y: view.cy0, width: view.cw0, height: view.ch0 },
                                      view.winSpacing, view.height);
            }
            anchors.fill: parent
            // (GNOME 51's search results take its place: search.js; the
            // redesigned ones lie over it, the workspace and its windows
            // see-through behind them, as mainline's: parts/layout.plm ov.srh,
            // 45 % of the way)
            readonly property real fade: !view.here ? 0 : view.shell.legacy === true ? view.fx.sr : view.fx.sr * 0.45
            visible: seen && fade < 0.999
            opacity: 1 - fade
            // (the card a preview is being carried from, over the others)
            // (the card a window carried to it by a key slides in with, over
            // the one it leaves: that window stays still, drawn over both)
            // (the cube's sides: the more turned away, the further under)
            z: view.dragCard === index || (!view.cube && view.fx.sliding && view.fx.carried && view.t < 0.01 && card.desk === view.curDesk) ? 1 : view.cube ? -Math.abs(d) : 0

            Item {
                transform: Matrix4x4 { matrix: view.face(card.d, 0, card.cardX, card.cardY) }
                z: card.away ? 70000 : 0
                x: card.cardX
                y: card.cardY
                width: card.cardW
                height: card.cardH

                // Its shadow (0 4 16, at 20 % with the overview): rings, cheap
                // to draw each frame as the card shrinks
                Repeater {
                    model: view.t > 0.01 ? 5 : 0
                    delegate: Rectangle {
                        required property int index
                        readonly property real g: (index + 1) * 3
                        x: -g
                        y: 4 * view.t - g
                        width: parent.width + 2 * g
                        height: parent.height + 2 * g
                        radius: card.r + g
                        color: "black"
                        opacity: 0.2 * view.t / 5 * (1 - index / 5)
                    }
                }
                // The wallpaper, cut square at the card's edge, and its round
                // corners drawn over it in the overview's background colour
                // (no layers or masks: nothing to redraw at a new size each
                // frame, so the zoom keeps the monitor's pace)
                // (cut round instead where those corners would show: on the
                // cube, whose sides turn and fade over what is behind them,
                // and over the blurred background, which is not that colour;
                // they showed as dark corners, the owner's, 2026-12-23)
                Rectangle {
                    id: cardMask
                    width: card.cardW
                    height: card.cardH
                    radius: card.r
                    antialiasing: true
                    visible: false
                    layer.enabled: card.masked
                }
                Item {
                    id: cardBack
                    anchors.fill: parent
                    clip: true
                    layer.enabled: card.masked
                    layer.effect: MultiEffect {
                        maskEnabled: true
                        maskSource: cardMask
                        maskThresholdMin: 0.5
                        maskSpreadAtMin: 1.0
                    }
                    // (the cube's other sides in the overview: inactive-workpace-opacity 200)
                    opacity: view.cube ? 1 - (1 - 200 / 255) * Math.min(Math.abs(card.d), 1) * view.t * view.fold
                                       - Math.abs(view.pitch) * (1 - view.t) : 1
                    // (none under the Immersive Workspace's game: the overview's
                    // backdrop and the glow show round it, the owner's choice)
                    Rectangle {
                        anchors.fill: parent
                        visible: !card.imm
                        color: view.th.systemBg
                    }
                    // the shell's wallpaper surface as it is (its desktop icons,
                    // fading as the overview opens; a video wallpaper playing),
                    // or, without it, the picture the shell names
                    Image {
                        anchors.fill: parent
                        visible: view.wallWindow === null && !card.imm
                        // (read only where it is drawn: decoding it held the
                        // whole desktop still for 90 ms each time the effect came up)
                        source: visible && view.ready ? Layout.fileUrl(view.shell.wall) : ""
                        fillMode: view.shell.wall_fit === 1 ? Image.PreserveAspectFit : (view.shell.wall_fit === 2 ? Image.Stretch : Image.PreserveAspectCrop)
                        asynchronous: false
                        cache: true
                        sourceSize.width: view.width
                        sourceSize.height: view.height
                    }
                    // (the monitor's picture covering the card, as the wallpaper's
                    // `fit: cover`: the card is the work area's shape, not the
                    // monitor's; the surface where it really is on the monitor,
                    // so at the overview's start it is exactly the desktop)
                    // (a Loader with a size of its own would give the picture
                    // that size, and the thumbnail would fit inside it: bars)
                    Loader {
                        x: 0
                        y: 0
                        active: view.wallWindow !== null && !card.imm
                        sourceComponent: KWin.WindowThumbnail {
                            readonly property real k: Math.max(card.cardW / Math.max(view.width, 1), card.cardH / Math.max(view.height, 1))
                            x: (card.cardW - view.width * k) / 2 + (view.wallWindow.x - view.sx0) * k
                            y: (card.cardH - view.height * k) / 2 + (view.wallWindow.y - view.sy0) * k
                            width: view.wallWindow.width * k
                            height: view.wallWindow.height * k
                            wId: view.wallWindow.internalId
                        }
                    }
                }
                Repeater {
                    model: card.r > 0.5 && !card.imm && !card.masked ? 4 : 0
                    delegate: Item {
                        required property int index
                        readonly property real cr: card.r
                        readonly property bool atRight: index === 1 || index === 2
                        readonly property bool atBottom: index >= 2
                        x: atRight ? parent.width - cr : 0
                        y: atBottom ? parent.height - cr : 0
                        width: cr
                        height: cr
                        clip: true
                        // a ring round the corner's quarter disc, as wide as
                        // the corner: what is left of the corner outside it
                        Rectangle {
                            x: (parent.atRight ? -parent.cr : 0) - parent.cr
                            y: (parent.atBottom ? -parent.cr : 0) - parent.cr
                            width: 4 * parent.cr
                            height: 4 * parent.cr
                            radius: 2 * parent.cr
                            color: "transparent"
                            border.width: parent.cr
                            border.color: view.th.systemBase
                            antialiasing: true
                        }
                    }
                }
                // a workspace beside: a click goes there; the shown one: back to it
                // (a turn from here reads the pointer on the monitor, not in
                // the card: the card is the cube's side, which the turn turns,
                // so where the pointer was in it changed with each step, and
                // the next step with it, two turns a side apart in turn,
                // each frame: the cube's flicker, 2026-12-21)
                MouseArea {
                    anchors.fill: parent
                    property bool turned: false
                    onPressed: { turned = false; view.turnPress(view.pointerHere()); }
                    onPositionChanged: view.turnMove(view.pointerHere())
                    onReleased: turned = view.turnEnd()
                    onCanceled: view.turnEnd()
                    onClicked: {
                        if (turned) {
                            return;
                        }
                        if (card.index === view.curIndex) {
                            view.fx.close();
                        } else {
                            view.go(card.index);
                        }
                    }
                }
            }

            Repeater {
                model: KWin.WindowFilterModel {
                    activity: KWin.Workspace.currentActivity
                    desktop: card.desk
                    screenName: view.screen ? view.screen.name : ""
                    windowModel: allWindows
                    minimizedWindows: false
                    windowType: KWin.WindowFilterModel.Normal
                }
                delegate: WindowPreview {
                    sv: view
                    backItem: cardBack
                    cardIndex: card.index
                    desk: card.desk
                    // (carried by a key: it stays where it is while the workspaces
                    // slide, drawn once, with the card it goes to: it is on both
                    // for that moment, kwin/scripts/flamingo-wm carryTo)
                    deskDelta: view.fx.sliding && view.t < 0.001 && view.fx.carried === window ? 0 : card.dr
                    faceD: card.d
                    // (the Immersive Workspace's stay on its side: one
                    // program filling it, never lifted off as a desktop's are)
                    faceRank: view.cube && !card.imm ? (card.order.indexOf(String(window.internalId)) + 1) / Math.max(card.order.length, 1) : 0
                    under: card.away
                    visible: wanted && !(view.fx.sliding && view.fx.carried === window && (view.cube || card.desk !== view.curDesk))
                    deskScale: card.k
                    slot: card.slots[String(window.internalId)]
                    current: card.index === view.curIndex
                    isStatic: card.isStatic
                    cornerR: card.r
                    // (a static card's windows are cut at its edge: their
                    // pictures, not their icon, title or close button)
                    clipRect: card.isStatic && view.t > 0.001 ? Qt.rect(card.cardX, card.cardY, card.cardW, card.cardH) : null
                }
            }
            // (a static card's corners again, over its windows: a fullscreen
            // one, as the Immersive Workspace's, fills the card to its corners)
            Item {
                x: card.cardX
                y: card.cardY
                width: card.cardW
                height: card.cardH
                transform: Matrix4x4 { matrix: view.face(card.d, 0, card.cardX, card.cardY) }
                z: 60000
                // (not the Immersive Workspace's: its game is masked round,
                // WindowPreview cornerR, and the glow is round it)
                visible: card.isStatic && !card.imm && card.r > 0.5 && !card.masked
                Repeater {
                    model: 4
                    delegate: Item {
                        required property int index
                        readonly property real cr: card.r
                        readonly property bool atRight: index === 1 || index === 2
                        readonly property bool atBottom: index >= 2
                        x: atRight ? parent.width - cr : 0
                        y: atBottom ? parent.height - cr : 0
                        width: cr
                        height: cr
                        clip: true
                        Rectangle {
                            x: (parent.atRight ? -parent.cr : 0) - parent.cr
                            y: (parent.atBottom ? -parent.cr : 0) - parent.cr
                            width: 4 * parent.cr
                            height: 4 * parent.cr
                            radius: 2 * parent.cr
                            color: "transparent"
                            border.width: parent.cr
                            border.color: view.th.systemBase
                            antialiasing: true
                        }
                    }
                }
            }
        }
    }

    // ---- Settings › Appearance › Effect on the windows' pictures (Flamingo
    // Glass draws it behind the windows themselves, which the overview hides):
    // each picture over a blurred, tinted copy of its card's wallpaper
    // (WindowPreview glass)
    readonly property int glassMode: Math.round(Number(view.fx.value("Glass", 0)) || 0)
    readonly property color glassTint: String(view.fx.value("GlassTint", "#222226"))
    readonly property real glassTintAmount: Number(view.fx.value("GlassTintAmount", 0.18)) || 0

    // ---- the shell's wallpaper surface (lite.plm lwall: the lowest of its
    // surfaces as large as the monitor), drawn in the cards
    readonly property var wallWindow: {
        view.rev;
        view.shell;
        const all = view.stack;
        for (let i = 0; i < all.length; i++) {
            const w = all[i];
            if (view.shell.pid && w.pid === view.shell.pid && w.output === view.screen
                    && w.width >= view.width - 1 && w.height >= view.height - 64) {
                return w;
            }
        }
        return null;
    }

    // ---- the shell's own bar, as it is drawn now (its surface is as large
    // as the monitor: only the bar's strip of it). A press there is the
    // shell's: it is told where, and the overview leaves.
    readonly property var shellWindow: {
        view.rev;
        view.shell;
        const all = view.stack;
        let found = null;
        for (let i = 0; i < all.length; i++) {
            const w = all[i];
            if (view.shell.pid && w.pid === view.shell.pid && w.output === view.screen
                    && w.width >= view.width - 1 && w.height >= view.bar.h && !(w.layer >= view.overlayLayer)) {
                found = w;        // (the topmost of them: its wallpaper surface is under every window)
            }
        }
        return found;
    }
    // ---- the shell's OSD surface (lite.plm losd: KWin's overlay layer, over
    // a fullscreen window), apart from the bar's: it was taken for the bar's,
    // the topmost, and the bar was not drawn while the workspaces slid
    // (2026-12-07). Drawn over the sliding workspaces too: the workspace
    // switcher popup shows on it then.
    readonly property int overlayLayer: 9      // (KWin's Layer: OverlayLayer)
    readonly property var osdWindow: {
        view.rev;
        view.shell;
        const all = view.stack;
        let found = null;
        for (let i = 0; i < all.length; i++) {
            const w = all[i];
            if (view.shell.pid && w.pid === view.shell.pid && w.output === view.screen
                    && w.width >= view.width - 1 && w.layer >= view.overlayLayer) {
                found = w;
            }
        }
        return found;
    }
    // ---- the window a key carries to the workspace beside, still over the
    // turning cube (without it, its card draws it: WindowPreview deskDelta)
    Loader {
        active: view.cube && view.fx.sliding && view.fx.carried !== null && view.fx.carried.output === view.screen
        z: 1
        sourceComponent: KWin.WindowThumbnail {
            x: view.fx.carried.x - view.sx0
            y: view.fx.carried.y - view.sy0
            width: view.fx.carried.width
            height: view.fx.carried.height
            wId: view.fx.carried.internalId
        }
    }
    // ---- the shell's own surface whole, over the sliding workspaces (its
    // bar, dock, notifications and popups stay where they are, as mainline's)
    // (made as soon as the shell's surface is known, not when a slide
    // starts: a thumbnail made then drew nothing for its first frames, and
    // the bar blinked out; it is only shown while the workspaces slide)
    Loader {
        active: view.shellWindow !== null
        // (not over a fullscreen window, on a monitor the overview is not on)
        visible: view.asDesktop && (view.here || !view.covered)
        // (over the cards, the one a key carries a window to included, z 1)
        z: 2
        sourceComponent: KWin.WindowThumbnail {
            x: view.shellWindow.x - view.sx0
            y: view.shellWindow.y - view.sy0
            width: view.shellWindow.width
            height: view.shellWindow.height
            wId: view.shellWindow.internalId
        }
    }
    Loader {
        active: view.osdWindow !== null && view.barHere
        visible: view.asDesktop
        z: 3
        sourceComponent: KWin.WindowThumbnail {
            x: view.osdWindow.x - view.sx0
            y: view.osdWindow.y - view.sy0
            width: view.osdWindow.width
            height: view.osdWindow.height
            wId: view.osdWindow.internalId
        }
    }
    // (the Taskbar layout's taskbar, at the bottom, while it fades out)
    Item {
        x: 0
        y: view.shellBar.bottom ? view.height - view.shellBar.h : 0
        width: view.width
        height: view.shellBar.h
        clip: true
        visible: view.shellWindow !== null && view.layoutMode === 1 && view.barHere && !view.keepBar && !view.asDesktop
        Loader {
            active: parent.visible
            sourceComponent: KWin.WindowThumbnail {
                x: view.shellWindow.x - view.sx0
                y: view.shellWindow.y - view.sy0 - (view.shellBar.bottom ? view.height - view.shellBar.h : 0)
                width: view.shellWindow.width
                height: view.shellWindow.height
                wId: view.shellWindow.internalId
            }
        }
    }
    Item {
        id: barStrip
        x: 0
        y: view.bar.bottom ? view.height - view.bar.h : 0
        width: view.width
        height: view.bar.h
        clip: true
        visible: view.shellWindow !== null && view.bar.h > 0 && !view.asDesktop
        Loader {
            active: view.shellWindow !== null
            sourceComponent: KWin.WindowThumbnail {
                x: view.shellWindow.x - view.sx0
                y: view.shellWindow.y - view.sy0 - barStrip.y
                width: view.shellWindow.width
                height: view.shellWindow.height
                wId: view.shellWindow.internalId
            }
        }
        MouseArea {
            anchors.fill: parent
            onClicked: (mouse) => {
                view.fx.tell("BarClick", Math.round(mouse.x) + "/" + Math.round(view.width));
                view.fx.close();
            }
        }
    }

    // ---- the search entry (search.js, _search-entry.scss): 24em, round.
    // What is typed goes here (ScreenView's keys: fx.query), the results under it (Search.qml).
    Item {
        visible: view.primary
        opacity: view.t
        x: Math.round(view.width / 2 - width / 2)
        y: view.topY + view.th.padding * 2
        width: Math.round(24 * view.th.fontBase)
        height: view.entryH
        Rectangle {
            anchors.fill: parent
            radius: height / 2
            color: view.th.entryBg
        }
        Text {
            visible: !view.fx.searching
            x: view.th.padding * 1.5 + view.th.margin * 2 + 16 + view.th.padding
            anchors.verticalCenter: parent.verticalCenter
            text: "Type to search"
            color: view.th.systemFg
            opacity: 0.7
            font.family: view.th.font
            font.pixelSize: Math.round(view.th.fontBase)
        }
        // what is typed, and the caret after it (kept to the end of the entry)
        Item {
            visible: view.fx.searching
            x: view.th.padding * 1.5 + view.th.margin * 2 + 16 + view.th.padding
            width: parent.width - x - view.th.padding * 3
            height: parent.height
            clip: true
            Text {
                id: typed
                x: Math.min(0, parent.width - implicitWidth - 2)
                anchors.verticalCenter: parent.verticalCenter
                text: view.fx.query
                color: view.th.systemFg
                font.family: view.th.font
                font.pixelSize: Math.round(view.th.fontBase)
            }
            Rectangle {
                x: typed.x + typed.implicitWidth + 1
                anchors.verticalCenter: parent.verticalCenter
                width: 1
                height: Math.round(view.th.fontBase * 1.2)
                color: view.th.systemFg
            }
        }
        // the find icon (edit-find-symbolic, drawn: a ring and its handle)
        Item {
            x: view.th.padding * 1.5 + view.th.margin
            anchors.verticalCenter: parent.verticalCenter
            width: 16
            height: 16
            opacity: 0.7
            Rectangle { x: 1; y: 1; width: 11; height: 11; radius: 5.5; color: "transparent"; border.width: 2; border.color: view.th.systemFg }
            Rectangle { x: 9.5; y: 11; width: 6; height: 2; radius: 1; rotation: 45; color: view.th.systemFg }
        }
        MouseArea {
            anchors.fill: parent
            cursorShape: Qt.IBeamCursor
        }
    }

    // ---- workspace thumbnails (workspaceThumbnail.js): 5 % of the monitor,
    // 6 px apart; the shown one framed in the accent (3 px, radius 8)
    Item {
        id: thumbRow
        readonly property real tw: Math.round(view.width * view.thumbS)
        readonly property real thh: Math.round(view.height * view.thumbS)
        // (the window picker's: they fade as the app grid comes)
        visible: (view.thumbs || view.expand > 0.01) && view.at < 0.999 && view.fx.sr < 0.999
        opacity: view.expand * view.t * (1 - view.at) * (1 - view.fx.sr)
        width: view.desks.length * tw + (view.desks.length - 1) * view.th.padding
        height: thh
        x: Math.round(view.width / 2 - width / 2)
        y: view.topY + view.searchH + Math.round(view.spacing * 0.6) + view.th.padding
        Repeater {
            model: view.desks.length
            delegate: Item {
                id: thumb
                required property int index
                readonly property var desk: view.desks[index]
                x: index * (thumbRow.tw + view.th.padding)
                width: thumbRow.tw
                height: thumbRow.thh
                clip: true
                Rectangle {
                    anchors.fill: parent
                    radius: view.th.radius / 2
                    color: view.th.thumbBg
                }
                Image {
                    anchors.fill: parent
                    source: Layout.fileUrl(view.shell.wall)
                    fillMode: Image.PreserveAspectCrop
                    // (off the compositor's thread: the decoding held it still)
                    asynchronous: true
                    sourceSize.width: 256
                }
                Repeater {
                    model: KWin.WindowFilterModel {
                        activity: KWin.Workspace.currentActivity
                        desktop: thumb.desk
                        screenName: view.screen ? view.screen.name : ""
                        windowModel: allWindows
                        minimizedWindows: false
                        windowType: KWin.WindowFilterModel.Normal
                    }
                    delegate: KWin.WindowThumbnail {
                        required property var window
                        visible: Layout.wanted(window)
                        wId: window.internalId
                        x: (window.x - view.sx0) * view.thumbS
                        y: (window.y - view.sy0) * view.thumbS
                        z: window.stackingOrder
                        width: window.width * view.thumbS
                        height: window.height * view.thumbS
                    }
                }
                MouseArea {
                    anchors.fill: parent
                    cursorShape: Qt.PointingHandCursor
                    onClicked: view.go(thumb.index)
                }
            }
        }
        Rectangle {
            x: view.wsPos * (thumbRow.tw + view.th.padding) - 1.5
            y: -1.5
            width: thumbRow.tw + 3
            height: thumbRow.thh + 3
            radius: view.th.radius
            color: "transparent"
            border.width: 3
            border.color: view.th.accent
        }
    }

    // ---- the app grid (appDisplay.js): up from below as the overview reaches APP_GRID
    AppGrid {
        id: appGrid
        sv: view
        visible: view.primary && view.at > 0.01 && view.fx.sr < 0.999 && view.t > 0.01
        // (it leaves with the overview: an app opened from it, the overview closing)
        opacity: (1 - view.fx.sr) * Math.min(1, view.t * 2)
    }

    // ---- the search's results (search.js), in the workspaces' place
    Search {
        id: searchView
        sv: view
        visible: view.primary && view.fx.sr > 0.01
    }

    // ---- the dash (dash.js, _dash.scss), or the layout's dock where it has one
    Dash {
        id: dashView
        visible: view.primary && !view.keepBar && !(view.fx.sliding && view.t < 0.01)
        sv: view
        // (where the layout has a dock of its own it stays put)
        opacity: view.dockAlways && view.barHere ? 1 : view.t
    }
}
