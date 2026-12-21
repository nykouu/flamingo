/*
    Flamingo Plasma: GNOME 51's overview on KWin. This is the effect, all of
    it but the few lines KWin loads by name (main.qml, which makes this).

    gnome-shell 51: js/ui/overview.js, overviewControls.js, workspacesView.js,
    workspace.js, windowPreview.js, workspaceThumbnail.js, dash.js; the sizes
    and colours are Flamingo's own (theme/palette.plm, parts/overview/*.plm),
    told by the shell when the overview opens. The shell (Flamingo's scene on
    this desktop, lite.plm) owns org.flamingo.Lite on the session bus
    (tools/lite-windows.py): State gives what is drawn here that is its own
    (the dock's items, the colours, the wallpaper), and what is done here that
    is its to do (an item of the dash, Show Apps, the search) is said back.

    Two views, as GNOME's (overviewControls.js ControlsState): the window
    picker and the app grid (AppGrid.qml: the shell's own list of apps and
    folders, Apps; one started is the shell's to start, AppLaunch).

    Opened by the shortcut "Flamingo Overview" (the shell invokes it for the
    Super key and Activities), the hot corner, and a three-finger swipe up
    that follows the fingers; "Flamingo App Grid" (the shell's Show Apps),
    Show Apps on the dash and a second swipe up bring the app grid.

    SPDX-License-Identifier: GPL-3.0-or-later
*/

import QtQuick
import org.kde.kwin as KWin

Parts {
    id: effect

    // KWin's effect itself (main.qml), which this is the whole of but its name
    property var scene
    readonly property bool visible: scene ? scene.visible : false

    // ---- Settings › Multitasking › Separate Workspaces per Monitor (KWin's
    // own PerOutputVirtualDesktops): each monitor shows a workspace of its
    // own, and the overview opens on the one the pointer is on (ovScreen),
    // with the dash, the search and the app grid there; the others go on
    // showing their desktop (ScreenView at t 0, as while workspaces slide)
    readonly property bool perMonitor: KWin.Options ? KWin.Options.perOutputVirtualDesktops === true : false
    property var ovScreen: null
    property var hereView: null         // its ScreenView: the keys are its, wherever KWin sends them
    property var slideScreen: null      // the monitor whose workspaces slide
    function mainScreen() {
        const order = KWin.Workspace.screenOrder;
        return order && order.length > 0 ? order[0] : null;
    }
    function aim() {
        ovScreen = (perMonitor ? KWin.Workspace.screenAt(KWin.Workspace.cursorPos) : null) || mainScreen();
    }
    function deskOn(screen) {
        return screen && KWin.Workspace.currentDesktopForScreen
            ? KWin.Workspace.currentDesktopForScreen(screen) : KWin.Workspace.currentDesktop;
    }

    // 0: the desktop; 1: the window picker (overview.js ANIMATION_TIME 250 ms,
    // ease-out-quad; a swipe carries it by hand)
    property real t: 0
    property bool wanted: false
    // ---- the search (Search.qml): what is typed, the shell's results for
    // it (SearchQuery, then SearchResults until every provider has answered),
    // and the results' share of the overview (search.js: 200 ms in, the
    // workspaces and the app grid out)
    property string query: ""
    readonly property bool searching: query.length > 0
    property var results: ({})
    property real sr: searching ? 1 : 0
    Behavior on sr { NumberAnimation { duration: 200; easing.type: Easing.OutQuad } }
    onQueryChanged: {
        queryTell.restart();
        if (!searching) {
            results = ({});
        }
    }
    property Timer queryTell: Timer {
        interval: 60
        onTriggered: {
            effect.tell("SearchQuery", effect.query);
            if (effect.searching) {
                resultsPoll.tries = 0;
                resultsPoll.restart();
            }
        }
    }
    property Timer resultsPoll: Timer {
        property int tries: 0
        interval: 150
        repeat: true
        onTriggered: {
            tries++;
            if (!effect.searching || tries > 40) {
                stop();
                return;
            }
            resultsCall.call();
        }
    }
    function activate(kind, i) {
        tell("SearchActivate", JSON.stringify({ k: kind, i: i }));
        close();
    }
    // said to the shell as it opens and closes (Overview "1" / "0"): its
    // desktop icons fade out and in with it (lite.plm, lite.kov), and its
    // wallpaper holds still under it
    property bool toldOpen: false
    function tellOpen(v) {
        if (toldOpen !== v) {
            toldOpen = v;
            // ("2": on a monitor without the shell's bar, which stays as it is)
            tell("Overview", v ? (perMonitor && ovScreen !== mainScreen() ? "2" : "1") : "0");
        }
    }
    onWantedChanged: {
        tellOpen(wanted);
        if (!wanted) {
            query = "";
        }
    }
    onSwipeChanged: if (swipe === 1) tellOpen(true)
    onVisibleChanged: {
        if (!visible) {
            tellOpen(false);
            turnOwner = null;
        }
    }
    // 0: the window picker; 1: the app grid (SIDE_CONTROLS_ANIMATION_TIME 250 ms)
    property real at: 0
    property bool grid: false
    // a swipe under way: 1 opening, -1 closing, 2 to the app grid, -2 back from it
    property int swipe: 0
    // the shell's apps (Apps): [{ n, i } | { n, k: 1, f: [{ n, i }, …] }]
    property var apps: []
    // what the shell said last (State): { pid, bar: { h, bottom }, layout,
    // wall, dock: [{ name, icon, pinned, running, focused }], pal: {…}, … }
    property var shell: ({})

    readonly property QtObject theme: QtObject {
        readonly property var pal: effect.shell.pal || ({})
        // theme/palette.plm's roles, by their names there (the defaults are
        // gnome-shell's own dark overview)
        readonly property color systemBase: pal.base || "#222226"          // shell.system_base_color
        readonly property color systemBg: pal.bg || "#2e2e33"              // shell.system_bg_color
        readonly property color systemFg: pal.fg || "#fafafb"              // shell.system_fg_color
        readonly property color dashBg: pal.dash || "#38383b"              // shell.dock_bg_color
        readonly property color dashHover: pal.dash_hover || "#49494d"     // shell.dash_hover
        readonly property color badgeBg: pal.badge || "#c01c28"            // adw.destructive_bg_color
        readonly property color badgeFg: pal.badge_fg || "#ffffff"         // adw.destructive_fg_color
        readonly property color dashActive: pal.dash_active || "#4e4e53"   // shell.dash_active
        readonly property color entryBg: pal.entry || "#404045"            // shell.system_entry_bg
        readonly property color closeBg: pal.close || "#3f3f46"            // shell.window_close_bg
        readonly property color closeHover: pal.close_hover || "#505059"   // shell.window_close_hover
        readonly property color thumbBg: pal.thumb || "#46464e"            // shell.thumbnail_bg
        readonly property color overlayBg: pal.overlay || "#38383b"        // shell.system_overlay_bg_color
        readonly property color accent: pal.accent || "#3584e4"            // accent_bg_color
        // a popup menu (the app grid's): shell.bg_color, fg_color,
        // outer_borders_color, menuitem_hover, shadow_a (dark style's defaults)
        readonly property color menuBg: pal.menu || "#36363a"
        readonly property color menuFg: pal.menu_fg || "#ffffff"
        readonly property color menuBorder: pal.menu_border || "#424247"
        readonly property color menuHover: pal.menu_hover || "#424247"
        readonly property real menuShadow: pal.menu_shadow !== undefined ? pal.menu_shadow : 0.2
        // shell.borders_a: a menu's separators (dark 0.1, light 0.15)
        readonly property real bordersA: pal.borders_a !== undefined ? pal.borders_a : 0.1
        readonly property string font: effect.shell.font || "Adwaita Sans"
        readonly property real fontBase: 14.667                             // font.base: 11 pt at 96 dpi
        readonly property int padding: 6                                    // shell.padding ($base_padding)
        readonly property int margin: 4                                     // shell.margin ($base_margin)
        readonly property int radius: 8                                     // shell.radius
        readonly property int modalRadius: 16                               // shell.modal_radius
        readonly property int wsSpacing: 100                                // shell.ws_spacing (WORKSPACE_SPACING)
        readonly property int icon: 64                                      // ov.icon
        readonly property int time: 250                                     // ANIMATION_TIME
        readonly property int overlayTime: 200                              // WINDOW_OVERLAY_FADE_TIME
    }

    // ---- asked for while the workspaces slide (KWin's slide effect, a spring
    // of about 400 ms after a workspace changes: it holds the screen, and an
    // overview shown meanwhile was never drawn): queued, and opened when
    // the slide is over. Asked for again meanwhile: not opened after all.
    readonly property int slideTime: 450
    property double deskChangedAt: 0
    property bool queued: false
    property bool queuedGrid: false
    property double queuedAt: 0
    // ---- the workspaces sliding (mainline's workspaceAnimation.js, 250 ms
    // ease-out-cubic): drawn here, as the overview at its start (ScreenView
    // at t 0: the cards a monitor and WORKSPACE_SPACING apart, the shell's
    // wallpaper surface and its windows in each, the shell's own surface
    // over them), so the windows, the wallpaper and the desktop icons move
    // as one. Only with KWin's own slide effect off (the installer turns it
    // off; KWin is asked whether it is loaded): two full-screen effects at
    // once would leave this one undrawn. The shell is told (Slide "1"/"0"),
    // so its wallpaper surface stays still under it.
    property bool sliding: false
    property var lastDesk: null         // (set, not bound: the one before a change)
    property int slideFrom: -1
    property bool kwinSlide: true
    property bool toldSlide: false
    function checkSlide() {
        slideCall.call();
    }
    property QtObject slideCall: KWin.DBusCall {
        service: "org.kde.KWin"
        path: "/Effects"
        dbusInterface: "org.kde.kwin.Effects"
        method: "isEffectLoaded"
        arguments: ["slide"]
        onFinished: (returnValue) => {
            effect.kwinSlide = returnValue[0] === true || String(returnValue[0]) === "true";
            // (said each time, not only when it changes: a shell started
            // again since knows nothing of it)
            const ours = !effect.kwinSlide;
            effect.toldSlide = ours;
            effect.tell("Slide", ours ? "1" : "0");
        }
    }
    Component.onCompleted: {
        lastDesk = KWin.Workspace.currentDesktop;
        Qt.callLater(checkSlide);
        Qt.callLater(() => stateCall.call());
    }
    // the window carried to the workspace beside (Super+Shift+Page Down,
    // Super+Shift+N: kwin/scripts/flamingo-wm carryTo, which moves it and
    // then the screen): it stays where it is while the workspaces slide under
    // it, as mutter's (workspaceAnimation.js movingWindow); ScreenView draws
    // it still, over both
    property var carried: null
    property var movedWin: null
    property double movedAt: 0
    Connections {
        target: KWin.Workspace.activeWindow
        ignoreUnknownSignals: true
        function onDesktopsChanged() {
            effect.movedWin = KWin.Workspace.activeWindow;
            effect.movedAt = Date.now();
        }
    }
    function startSlide(previous, output) {
        const i = KWin.Workspace.desktops.indexOf(previous);
        const now = perMonitor ? deskOn(output) : KWin.Workspace.currentDesktop;
        if (perMonitor && sliding && output) {
            // (another monitor's while one slides: over when that one is)
            slideScreen = output;
            slideGuard.restart();
        }
        if (kwinSlide || visible || wanted || i < 0 || previous === now || !scene) {
            return;
        }
        slideScreen = perMonitor && output ? output : mainScreen();
        const m = movedWin;
        carried = m && Date.now() - movedAt < 500 && m.desktops && m.desktops.indexOf(now) !== -1 ? m : null;
        slideFrom = i;
        sliding = true;
        t = 0;
        scene.visible = true;
        // (never left showing, with the keyboard held, if a view did not say it was over)
        slideGuard.restart();
        // (KWin turns it down while one of the shell's menus is open: asked
        // again for a moment, while the shell closes the menu, which a
        // workspace change does, logic/litewin.luau; given up on after that,
        // the switch then done without a slide)
        if (!visible) {
            slideRetry.tries = 0;
            slideRetry.restart();
        }
    }
    // ---- Desktop Cube turned by hand from the desktop (its settings: an
    // empty spot of the desktop or the panel dragged; the shell says so,
    // logic/litewin.luau cube.turn): shown as while the workspaces slide, the
    // pointer followed from where it is with its button still down
    // (ScreenView turner) until that is let go
    property bool turnDrag: false
    property bool turnHeld: false
    property var turnScreen: null
    // the one monitor's view that turns the cube: a second one turning from
    // the same drag (each measures it against its own width: 1.3 times as
    // far on a monitor scaled 1.3) and telling the first, which told it back,
    // drew two cubes a side apart in turn, each frame (2026-12-21)
    property var turnOwner: null
    // (what one monitor's view turns, the others' turn with, unless each has its own workspaces)
    signal turned(var by, real pos, real tilt, bool over)
    function startTurn() {
        // (the shell not read yet: no overview and no slide since it started)
        if (!shell.pid || shell.cube !== true) {
            stateCall.call();
            if (++turnAsk.tries < 8) {
                turnAsk.restart();
            } else {
                turnAsk.tries = 0;
            }
            return;
        }
        turnAsk.tries = 0;
        if (kwinSlide || visible || wanted || sliding || !scene || KWin.Workspace.desktops.length < 2) {
            return;
        }
        turnScreen = KWin.Workspace.screenAt(KWin.Workspace.cursorPos) || mainScreen();
        console.warn("flamingo-cube startTurn on", turnScreen ? turnScreen.name : "?", "cursor", KWin.Workspace.cursorPos);   // (DEBUG 2026-12-21)
        slideScreen = turnScreen;
        slideFrom = -1;
        t = 0;
        turnHeld = true;
        turnDrag = true;
        sliding = true;
        scene.visible = true;
        if (!visible) {
            turnHeld = false;
            turnDrag = false;
            sliding = false;
            return;
        }
        turnGuard.restart();
    }
    // (let go: level again and on a side, as long as the workspaces slide)
    function turnOver() {
        if (turnHeld) {
            turnHeld = false;
            turnEnd.restart();
        }
    }
    property Timer turnEnd: Timer {
        interval: effect.theme.time + 30
        onTriggered: {
            effect.turnDrag = false;
            effect.slideDone();
        }
    }
    // (the button already up when this came, and the pointer still since:
    // nothing says so. Stopped once it is seen held.)
    property Timer turnGuard: Timer {
        interval: 2000
        onTriggered: if (effect.hereTurner) effect.hereTurner.letGo()
    }
    property var hereTurner: null
    property Timer turnAsk: Timer {
        property int tries: 0
        interval: 30
        onTriggered: effect.startTurn()
    }
    property Timer slideRetry: Timer {
        property int tries: 0
        interval: 30
        repeat: true
        onTriggered: {
            if (!effect.sliding || effect.visible) {
                stop();
                return;
            }
            if (++tries > 12) {
                stop();
                effect.sliding = false;
                effect.slideFrom = -1;
                effect.carried = null;
                return;
            }
            effect.t = 0;
            effect.scene.visible = true;
        }
    }
    property Timer slideGuard: Timer {
        interval: 1200
        onTriggered: effect.slideDone()
    }
    // (ScreenView's primary view says when its slide is over)
    function slideDone() {
        if (!sliding || turnDrag) {
            return;
        }
        sliding = false;
        slideFrom = -1;
        carried = null;
        if (!wanted && swipe === 0) {
            scene.visible = false;
        }
    }
    Connections {
        target: KWin.Workspace
        function onCurrentDesktopChanged(previous, current, output) {
            effect.deskChangedAt = Date.now();
            // (the shell's state read again: a shell started again since,
            // with another layout's entry, has other surfaces, found by its pid)
            stateCall.call();
            effect.startSlide(previous || effect.lastDesk, output);
            effect.lastDesk = KWin.Workspace.currentDesktop;
            effect.checkSlide();
            if (effect.queued) {
                queueTimer.interval = effect.slideTime;
                queueTimer.restart();
            }
        }
    }
    function kwinSliding() {
        return kwinSlide && !visible && Date.now() - deskChangedAt < slideTime;
    }
    function queue(grid) {
        queued = true;
        queuedGrid = grid;
        queuedAt = Date.now();
        queueTimer.interval = Math.max(20, slideTime - (Date.now() - deskChangedAt));
        queueTimer.restart();
    }
    property Timer queueTimer: Timer {
        onTriggered: {
            if (!effect.queued) {
                return;
            }
            effect.queued = false;
            if (effect.queuedGrid) {
                effect.toggleGrid();
            } else {
                effect.open();
            }
        }
    }

    function open() {
        if (kwinSliding()) {
            queue(false);
            return;
        }
        stateCall.call();
        appsCall.call();
        if (!visible) {
            gridEase.stop();
            grid = false;
            at = 0;
        }
        if (!wanted) {
            aim();
        }
        wanted = true;
        swipe = 0;
        scene.visible = true;
        ease.to = 1;
        ease.restart();
        // (KWin turns it down while another full-screen effect runs, such as
        // the workspaces sliding: asked again until it is shown, or given up
        // on, so it is never left wanted and unseen: the shell would keep its
        // desktop icons and bar as for an overview that is not there)
        if (!visible) {
            showRetry.tries = 0;
            showRetry.restart();
        }
    }
    property Timer showRetry: Timer {
        property int tries: 0
        interval: 40
        repeat: true
        onTriggered: {
            if (!effect.wanted || effect.visible) {
                stop();
                return;
            }
            if (++tries > 25) {
                stop();
                effect.wanted = false;
                effect.t = 0;
                return;
            }
            effect.scene.visible = true;
            if (effect.visible) {
                // (from the desktop, now that it can be seen)
                effect.t = 0;
                ease.to = 1;
                ease.restart();
            }
        }
    }
    function close() {
        if (!visible) {
            wanted = false;
            swipe = 0;
            showRetry.stop();
            return;
        }
        wanted = false;
        swipe = 0;
        ease.to = 0;
        ease.restart();
    }
    // the app grid, or back to the window picker
    function showGrid(on) {
        grid = on;
        swipe = 0;
        gridEase.to = on ? 1 : 0;
        gridEase.restart();
    }
    // the shell's Show Apps: straight to the grid; with the grid up, away
    function toggleGrid() {
        if (queued) {
            queued = false;
            queueTimer.stop();
            return;
        }
        if (!wanted && kwinSliding()) {
            queue(true);
            return;
        }
        if (wanted && grid) {
            close();
        } else {
            if (!wanted) {
                open();
            }
            showGrid(true);
        }
    }
    function toggle() {
        if (queued) {
            // (a second press soon after: the app grid, as a double tap; later: not after all)
            if (Date.now() - queuedAt < 400) {
                queuedGrid = true;
            } else {
                queued = false;
                queueTimer.stop();
            }
            return;
        }
        if (wanted) {
            close();
        } else {
            open();
        }
    }
    // said to the shell (every argument a string: D-Bus numbers from here are doubles)
    function tell(method, arg) {
        tellCall.method = method;
        tellCall.arguments = arg === undefined ? [] : [String(arg)];
        tellCall.call();
    }

    // The app grid's folders edited (AppGrid.qml): the shell does it
    // (FolderEdit, logic/apps.luau), then the apps are read again; one made
    // to be named (New Folder, Add to New Folder) is told back (FolderOpen) and
    // opened with its name being edited: askOpen, at each askN.
    property int askOpen: -1
    property int askN: 0
    property bool asking: false
    property int askTries: 0
    function editFolders(cmd) {
        asking = cmd.op === "new" || cmd.op === "newwith";
        askTries = 0;
        tell("FolderEdit", JSON.stringify(cmd));
        editRefresh.restart();
    }
    property Timer editRefresh: Timer {
        // (the shell says its apps 300 ms after a change)
        interval: 700
        onTriggered: {
            appsCall.call();
            if (effect.asking) {
                effect.askTries++;
                openCall.call();
            }
        }
    }

    property Component delegate: ScreenView {
        fx: effect
    }

    NumberAnimation {
        id: ease
        target: effect
        property: "t"
        duration: effect.theme.time
        easing.type: Easing.OutQuad
        onFinished: {
            if (!effect.wanted && effect.swipe === 0) {
                effect.scene.visible = false;
                gridEase.stop();
                effect.grid = false;
                effect.at = 0;
            }
        }
    }
    NumberAnimation {
        id: gridEase
        target: effect
        property: "at"
        duration: effect.theme.time
        easing.type: Easing.OutQuad
    }

    KWin.DBusCall {
        id: stateCall
        service: "org.flamingo.Lite"
        path: "/Lite"
        dbusInterface: "org.flamingo.Lite"
        method: "State"
        onFinished: (returnValue) => {
            try {
                effect.shell = JSON.parse(returnValue[0]);
            } catch (e) {
                console.warn("flamingo-overview: the shell's state could not be read:", e);
            }
        }
    }
    KWin.DBusCall {
        id: resultsCall
        service: "org.flamingo.Lite"
        path: "/Lite"
        dbusInterface: "org.flamingo.Lite"
        method: "SearchResults"
        onFinished: (returnValue) => {
            try {
                const r = JSON.parse(returnValue[0]);
                if (r && r.q === effect.query) {
                    effect.results = r;
                    if (r.done) {
                        resultsPoll.stop();
                    }
                }
            } catch (e) {
            }
        }
    }
    KWin.DBusCall {
        id: appsCall
        service: "org.flamingo.Lite"
        path: "/Lite"
        dbusInterface: "org.flamingo.Lite"
        method: "Apps"
        onFinished: (returnValue) => {
            try {
                const list = JSON.parse(returnValue[0]);
                effect.apps = Array.isArray(list) ? list : [];
            } catch (e) {
                console.warn("flamingo-overview: the shell's apps could not be read:", e);
            }
        }
    }
    KWin.DBusCall {
        id: openCall
        service: "org.flamingo.Lite"
        path: "/Lite"
        dbusInterface: "org.flamingo.Lite"
        method: "FolderOpen"
        onFinished: (returnValue) => {
            const k = parseInt(returnValue[0]);
            if (!isNaN(k) && k >= 0) {
                effect.asking = false;
                effect.askOpen = k;
                effect.askN++;
            } else if (effect.asking && effect.askTries < 4) {
                editRefresh.restart();
            } else {
                effect.asking = false;
            }
        }
    }
    KWin.DBusCall {
        id: tellCall
        service: "org.flamingo.Lite"
        path: "/Lite"
        dbusInterface: "org.flamingo.Lite"
    }

    KWin.ShortcutHandler {
        name: "Flamingo Overview"
        text: "Flamingo: Toggle Overview"
        onActivated: effect.toggle()
    }
    KWin.ShortcutHandler {
        name: "Flamingo Turn Cube"
        text: "Flamingo: Turn the Desktop Cube with the Pointer"
        onActivated: effect.startTurn()
    }
    KWin.ShortcutHandler {
        name: "Flamingo App Grid"
        text: "Flamingo: Toggle App Grid"
        onActivated: effect.toggleGrid()
    }

    // the hot corner (layout.js HotCorner: it toggles)
    // (Settings › Multitasking's switch and choice: kwinrc's keys, written by
    // the shell, read as booleans or as the words KConfig keeps)
    // (counted up when KWin says the settings changed: reconfigureEffect,
    // which the shell's bridge asks for; read here, so the bindings below
    // that call setting() are worked out again)
    property int settingsSeen: 0
    property Connections settingsWatch: Connections {
        target: effect.scene
        function onConfigurationChanged() { effect.settingsSeen++; }
    }
    function setting(name, fallback) {
        effect.settingsSeen;
        const c = effect.scene ? effect.scene.configuration : null;
        if (!c || c[name] === undefined || c[name] === null) {
            return fallback;
        }
        return String(c[name]) === "true";
    }
    // a setting as it is written (a number, a colour)
    function value(name, fallback) {
        effect.settingsSeen;
        const c = effect.scene ? effect.scene.configuration : null;
        if (!c || c[name] === undefined || c[name] === null || String(c[name]) === "") {
            return fallback;
        }
        return c[name];
    }
    KWin.ScreenEdgeHandler {
        enabled: effect.setting("HotCorner", true)
        edge: KWin.ScreenEdgeHandler.TopLeftEdge
        onActivated: effect.toggle()
    }
    // the hot edge (mainline's parts/wm/hotcorner.plm he.*): the bottom edge
    // opens the overview; it never closes it (the dash is at the bottom there)
    KWin.ScreenEdgeHandler {
        enabled: effect.setting("HotEdge", false)
        edge: KWin.ScreenEdgeHandler.BottomEdge
        onActivated: if (!effect.wanted) effect.open()
    }

    // up: the overview, following the fingers; up again: the app grid
    KWin.SwipeGestureHandler {
        direction: KWin.SwipeGestureHandler.Direction.Up
        fingerCount: 3
        onProgressChanged: {
            if (progress <= 0) {
                return;
            }
            if (!effect.wanted) {
                if (effect.swipe === 0) {
                    ease.stop();
                    gridEase.stop();
                    effect.grid = false;
                    effect.at = 0;
                    stateCall.call();
                    appsCall.call();
                    effect.aim();
                    effect.swipe = 1;
                    effect.scene.visible = true;
                }
                effect.t = Math.min(progress, 1);
            } else if (!effect.grid && effect.swipe !== -1) {
                if (effect.swipe === 0) {
                    gridEase.stop();
                    effect.swipe = 2;
                }
                effect.at = Math.min(progress, 1);
            }
        }
        onActivated: {
            if (effect.swipe === 1) {
                effect.swipe = 0;
                effect.wanted = true;
                ease.to = 1;
                ease.restart();
            } else if (effect.wanted) {
                effect.showGrid(true);
            } else {
                effect.open();
            }
        }
        onCancelled: {
            if (effect.swipe === 1) {
                effect.swipe = 0;
                effect.wanted = false;
                ease.to = 0;
                ease.restart();
            } else if (effect.swipe === 2) {
                effect.showGrid(false);
            }
        }
    }
    // down: from the app grid to the window picker; from there to the desktop
    KWin.SwipeGestureHandler {
        direction: KWin.SwipeGestureHandler.Direction.Down
        fingerCount: 3
        onProgressChanged: {
            if (progress <= 0 || !effect.wanted) {
                return;
            }
            if (effect.grid || effect.swipe === -2) {
                if (effect.swipe === 0) {
                    gridEase.stop();
                    effect.swipe = -2;
                }
                effect.at = 1 - Math.min(progress, 1);
            } else if (effect.swipe === 0 || effect.swipe === -1) {
                if (effect.swipe === 0) {
                    ease.stop();
                    effect.swipe = -1;
                }
                effect.t = 1 - Math.min(progress, 1);
            }
        }
        onActivated: {
            if (effect.swipe === -2) {
                effect.showGrid(false);
            } else if (effect.swipe === -1) {
                effect.close();
            }
        }
        onCancelled: {
            if (effect.swipe === -2) {
                effect.showGrid(true);
            } else if (effect.swipe === -1) {
                effect.swipe = 0;
                ease.to = 1;
                ease.restart();
            }
        }
    }
}
