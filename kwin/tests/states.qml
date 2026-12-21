import QtQuick
import QtQuick.Window
import org.kde.kwin as KWin
import "fx" as Fx

Window {
    id: win
    width: 1920; height: 1080; visible: true; color: "black"
    Fx.MainEffect { id: shim }
    // (main.qml makes the effect, Core.qml: the tests talk to that)
    readonly property var fx: shim.core
    Loader { id: view; anchors.fill: parent; active: shim.visible; sourceComponent: shim.delegate }
    property var up: null
    property var down: null
    property var failures: []
    property int turnedTo: -1
    function check(what, ok) { console.log(ok ? "ok  " : "FAIL", what); if (!ok) failures.push(what); }
    function near(a, b) { return Math.abs(a - b) < 0.02; }
    function dashOf() { for (let i = 0; i < view.item.children.length; i++) { const c = view.item.children[i]; if (c.pickRow !== undefined) return c; } return null; }
    function grid() { for (let i = 0; i < view.item.children.length; i++) { const c = view.item.children[i]; if (c.folder !== undefined && c.turn) return c; } return null; }
    // (once every object here is made: main.qml makes the effect as it completes)
    Component.onCompleted: Qt.callLater(start)
    function start() {
        if (!fx) {
            console.log("FAIL the effect was not made (main.qml could not read Core.qml)");
            Qt.callLater(Qt.quit);
            return;
        }
        for (let i = 0; i < fx.parts.length; i++) {
            const o = fx.parts[i];
            if (o.fingerCount !== undefined) { if (o.direction === KWin.SwipeGestureHandler.Direction.Up) up = o; else down = o; }
        }
        check("found both swipe handlers, three fingers", up && down && up.fingerCount === 3 && down.fingerCount === 3);
        const apps = [];
        for (let i = 0; i < 60; i++) apps.push({ n: "App " + i, i: "x" + i });
        KWin.Workspace.shellApps = apps;
        KWin.Workspace.shellState = { pid: 99, layout: 3, bar: { h: 32, bottom: false }, dock: [{ name: "A", icon: "/a.png", running: 1, menu: [{ kind: 2, label: "Open Windows" }, { kind: 0, label: "One" }, { kind: 1, label: "" }, { kind: 0, label: "Unpin" }] }], dock_icon: 48, dock_line: true, show_apps: true };
        KWin.Workspace.add("w1", 100, 80, 900, 700, KWin.Workspace.d0, "One");
        KWin.Workspace.add("w2", 700, 200, 1100, 760, KWin.Workspace.d0, "Two");
        seq.start();
    }
    property int step: 0
    property var shellBar: null
    property var shellOsd: null
    Timer {
        id: seq
        interval: 450
        repeat: true
        onTriggered: {
            win.step++;
            switch (win.step) {
            case 1: // a swipe up from the desktop follows the fingers
                up.progress = 0.4; up.progressChanged();
                check("swipe up: shown, t follows", fx.visible && near(fx.t, 0.4) && fx.swipe === 1 && !fx.wanted);
                up.progress = 0.7; up.progressChanged();
                check("t 0.7", near(fx.t, 0.7));
                up.activated();
                break;
            case 2:
                check("let go: open", fx.wanted && near(fx.t, 1) && fx.swipe === 0 && !fx.grid);
                check("left dock layout: the card is beside it", view.item.dashW > 0 && view.item.cx >= view.item.dashW);
                up.progress = 0; up.progressChanged();
                up.progress = 0.5; up.progressChanged();
                check("second swipe up: the grid follows", near(fx.at, 0.5) && fx.swipe === 2 && near(fx.t, 1));
                up.cancelled();
                break;
            case 3:
                check("cancelled: back to the picker", near(fx.at, 0) && !fx.grid && fx.swipe === 0);
                up.progress = 0.6; up.progressChanged(); up.activated();
                break;
            case 4:
                check("activated: the grid", near(fx.at, 1) && fx.grid);
                const g = grid();
                check("the grid: 60 apps, pages", g && g.apps.length === 60 && g.pages === Math.ceil(60 / g.per));
                g.turn(1); check("next page", g.pg === 1); g.turn(5); check("last page stops", g.pg === g.pages - 1); g.turn(-9); check("first page stops", g.pg === 0);
                down.progress = 0.3; down.progressChanged();
                check("swipe down in the grid: back towards the picker", near(fx.at, 0.7) && fx.swipe === -2);
                down.activated();
                break;
            case 5:
                check("the picker again, still open", near(fx.at, 0) && !fx.grid && fx.wanted && near(fx.t, 1));
                // a window carried to the workspace on the right
                const w = KWin.Workspace.stackingOrder[0];
                view.item.drop(w, Qt.point(view.item.cx + view.item.cw + view.item.gap, view.item.ccy));
                check("dropped on the workspace beside: moved there", w.desktops.length === 1 && w.desktops[0] === KWin.Workspace.d1);
                view.item.go(1);
                break;
            case 6:
                check("workspace 2 shown", view.item.curIndex === 1 && near(view.item.wsPos, 1));
                fx.toggleGrid();
                break;
            case 7:
                check("Show Apps (the shell's): the grid", fx.grid && near(fx.at, 1));
                fx.toggleGrid();
                break;
            case 8:
                check("Show Apps again: away", !fx.visible && !fx.grid && near(fx.at, 0) && near(fx.t, 0));
                fx.toggleGrid();
                break;
            case 9:
                check("Show Apps from the desktop: straight to the grid", fx.visible && fx.grid && near(fx.at, 1) && near(fx.t, 1));
                down.progress = 0; down.progressChanged(); down.progress = 0.5; down.progressChanged(); down.activated();
                break;
            case 10:
                down.progress = 0; down.progressChanged(); down.progress = 0.5; down.progressChanged();
                check("swipe down in the picker: closing follows", near(fx.t, 0.5) && fx.swipe === -1);
                down.activated();
                break;
            case 11:
                check("closed", !fx.visible && !fx.wanted && near(fx.t, 0));
                // the taskbar layout: the bar at the bottom
                KWin.Workspace.shellState = { pid: 99, layout: 1, bar: { h: 48, bottom: true }, dock: [] };
                fx.toggle();
                break;
            case 12:
                // (its overview is GNOME's: a top bar, as mainline's, the taskbar fading out)
                check("taskbar layout: opens with GNOME's top bar", fx.visible && view.item.topY === view.item.panelH && !view.item.bar.bottom && view.item.dashW === 0);
                KWin.Workspace.shellState = { pid: 99, layout: 1, bar: { h: 48, bottom: true, keep: true }, dock: [] };
                fx.shell = KWin.Workspace.shellState;
                check("taskbar in overview: the bar kept, no top bar, no dash", view.item.keepBar && view.item.topY === 0 && view.item.bar.bottom && view.item.dashH === 0);
                fx.toggle();
                break;
            case 13:
                // the grid's folders edited (FolderEdit to the shell)
                KWin.Workspace.shellState = { pid: 99, layout: 0, bar: { h: 32, bottom: false }, dock: [] };
                const fa = [{ n: "Alpha", i: "a" }, { n: "Games", k: 1, f: [{ n: "G1", i: "g1" }, { n: "G2", i: "g2" }] }];
                for (let i = 0; i < 10; i++) fa.push({ n: "App " + i, i: "x" + i });
                KWin.Workspace.shellApps = fa;
                fx.toggleGrid();
                break;
            case 14: {
                const g = grid();
                check("folders: the grid has the folder", g && g.apps.length === 12 && g.apps[1].k === 1);
                g.openMenu(0, 300, 300);
                const labels = g.menuRows.map((r) => r.label);
                check("an app's menu: new folder, desktop, each folder", g.menuFor === 0 && labels.join("|") === "Add to New Folder|Add to Desktop|Add to \u201cGames\u201d");
                g.pick(g.menuRows[2]);
                const e1 = KWin.Workspace.lastEdit;
                check("Add to a folder: told", g.menuFor === -3 && e1 && e1.op === "addto" && e1.k === 0 && e1.into === 1);
                g.openMenu(1, 300, 300);
                check("a folder's menu: rename, delete", g.menuRows.map((r) => r.label).join("|") === "Rename Folder|Delete Folder");
                g.pick(g.menuRows[0]);
                check("Rename Folder: the folder open, its name an entry", g.folder === 1 && g.editing);
                g.nameText = "  Play ";
                g.commitRename();
                const e2 = KWin.Workspace.lastEdit;
                check("renamed: told, shown at once", !g.editing && e2.op === "rename" && e2.k === 1 && e2.name === "Play" && g.shownName === "Play");
                g.startRename(); g.nameText = "   "; g.commitRename();
                check("an empty name keeps the name", KWin.Workspace.lastEdit === e2 && g.shownName === "Play");
                g.folder = -1;
                const tx = g.x0 + (g.item + g.csp) + g.item / 2, ty = g.y0 + g.item / 2;
                check("the place under the pointer (a drop's target)", g.placeAt(tx, ty) === 1 && g.placeAt(g.x0 - 5, ty) === -1);
                KWin.Workspace.folderOpen = "1";
                g.openMenu(-2, 500, 500);
                check("the grid's menu: New Folder", g.menuRows.length === 1 && g.menuRows[0].label === "New Folder");
                g.pick(g.menuRows[0]);
                check("New Folder: told", KWin.Workspace.lastEdit.op === "new");
                break;
            }
            case 15: {
                break;
            }
            case 16: {
                const g = grid();
                check("New Folder: opened to be named (FolderOpen)", g.folder === 1 && g.editing);
                g.cancelRename();
                g.openMenu(1, 300, 300);
                g.pick(g.menuRows[1]);
                check("Delete Folder: told, closed", KWin.Workspace.lastEdit.op === "delete" && KWin.Workspace.lastEdit.k === 1 && g.folder === -1);
                fx.toggleGrid();
                break;
            }
            case 17:
                KWin.Workspace.shellState = { pid: 99, layout: 0, bar: { h: 32, bottom: false }, dock: [{ name: "A", icon: "/a.png", pinned: true, running: 1, menu: [{ kind: 2, label: "Open Windows" }, { kind: 0, label: "One" }, { kind: 1, label: "" }, { kind: 0, label: "Unpin" }] }, { name: "B", icon: "/b.png", pinned: true, running: 0 }, { name: "C", icon: "/c.png", pinned: true, running: 0 }, { name: "D", icon: "/d.png", pinned: false, running: 1 }] };
                fx.open();
                break;
            case 18: {
                {
                    // the app grid's keys (AppGrid.qml navKey)
                    const g = grid();
                    fx.showGrid(true);
                    g.kf = -1;
                    g.pg = 0;
                    check("keys: Down focuses the page's first", g.navKey(Qt.Key_Down) && g.kf === 0);
                    g.navKey(Qt.Key_Right);
                    check("keys: Right the next", g.kf === 1);
                    g.navKey(Qt.Key_Down);
                    check("keys: Down a row on", g.kf === 1 + g.cols);
                    g.navKey(Qt.Key_Up); g.navKey(Qt.Key_Up);
                    check("keys: Up from the top row: back to the search", g.kf === -1);
                    g.kf = g.cols - 1;
                    g.navKey(Qt.Key_Right);
                    check("keys: Right at the side: the next page, or stays on the last", g.pages > 1 ? (g.kf === g.per && g.pg === 1) : g.kf === g.cols - 1);
                    g.kf = -1;
                    fx.showGrid(false);
                }
                // the search: typed in its entry, the shell's results shown, Enter opens the first
                KWin.Workspace.searchResults = { q: "fi", done: true, apps: [{ n: "Files", i: "" }, { n: "Firefox", i: "" }],
                    secs: [{ name: "Files", icon: "", more: 0, rows: [{ t: "film.mkv", d: "~/Videos", i: "" }] }] };
                KWin.Workspace.tells = [];
                fx.query = "fi";
                break;
            }
            case 19: {
                const sv = view.item;
                let sr = null;
                for (let i = 0; i < sv.children.length; i++) { if (sv.children[i].flat !== undefined) sr = sv.children[i]; }
                check("search: the shell asked", KWin.Workspace.tells.some((x) => x.method === "SearchQuery" && x.arguments[0] === "fi"));
                check("search: its results, three", fx.searching && fx.results.q === "fi" && sr && sr.flat.length === 3);
                sr.navKey(Qt.Key_Down);
                check("search: Down to the providers' first row", sr.sel === 2);
                KWin.Workspace.tells = [];
                sr.navKey(Qt.Key_Return);
                const act = KWin.Workspace.tells.filter((x) => x.method === "SearchActivate")[0];
                check("search: Enter opens it, the overview closes, the entry empties", act && JSON.parse(act.arguments[0]).k === "res" && JSON.parse(act.arguments[0]).i === 0 && !fx.wanted && fx.query === "");
                fx.open();
                break;
            }
            case 20: {
                // a dash item's menu (Dash.qml): its rows are the shell's, a row chosen is told back
                const d = dashOf();
                // a pin dragged along it: its new place, the others' room, the shell told
                KWin.Workspace.tells = [];
                d.hold(0, 100);
                d.drag(104);
                check("dash drag: 4 px is still a click", !d.heldMoved && !d.letGo() && KWin.Workspace.tells.length === 0);
                d.hold(0, 100);
                d.drag(100 + d.item * 1.2);
                check("dash drag: over the second place, the second makes room", d.heldMoved && d.heldTo === 1 && near(d.stepOf(1), -d.item) && near(d.stepOf(2), 0));
                d.drag(100 + d.item * 9);
                check("dash drag: not past the last pinned", d.heldTo === 2 && near(d.heldOff, 2 * d.item));
                d.letGo();
                const mv = KWin.Workspace.tells.filter((x) => x.method === "DockMove")[0];
                check("dash drag: DockMove told, the new order shown", mv && JSON.parse(mv.arguments[0]).k === 0 && JSON.parse(mv.arguments[0]).to === 2 && d.items.map((x) => x.name).join("") === "BCAD");
                d.hold(3, 0);
                d.drag(-300);
                check("dash drag: a running one that is not pinned stays", !d.letGo());
                d.dragged = null;
                d.openMenu(0);
                check("dash menu: open on item 0, four rows", d.menuFor === 0 && d.items[0].menu.length === 4);
                KWin.Workspace.tells = [];
                d.pickRow(3);
                const t = KWin.Workspace.tells.filter((x) => x.method === "DockMenu")[0];
                check("the shell is told the overview closes", KWin.Workspace.tells.some((x) => x.method === "Overview" && x.arguments[0] === "0"));
                check("dash menu: DockMenu told, closed", d.menuFor === -1 && t && t.method === "DockMenu" && JSON.parse(t.arguments[0]).k === 0 && JSON.parse(t.arguments[0]).j === 3);
                break;
            }
            case 21:
                fx.close();
                break;
            case 22:
                // asked for while the workspaces slide: queued, then opened
                KWin.Workspace.currentDesktop = KWin.Workspace.currentDesktop === KWin.Workspace.d1 ? KWin.Workspace.d0 : KWin.Workspace.d1;
                fx.open();
                check("while sliding: queued, not opened", fx.queued && !fx.wanted && !fx.visible);
                break;
            case 23:
                break;
            case 24:
                check("after the slide: opened", !fx.queued && fx.wanted && fx.visible);
                fx.close();
                break;
            case 25:
                // the shell's bar surface and its OSD surface (lite.plm losd,
                // KWin's overlay layer): the bar's is the one drawn over a slide
                win.shellBar = KWin.Workspace.add("shellbar", 0, 0, 1920, 1080, KWin.Workspace.d0, "");
                win.shellBar.pid = 99; win.shellBar.layer = 3; win.shellBar.onAllDesktops = true;
                win.shellOsd = KWin.Workspace.add("shellosd", 0, 0, 1920, 1080, KWin.Workspace.d0, "");
                win.shellOsd.pid = 99; win.shellOsd.layer = 9; win.shellOsd.onAllDesktops = true;
                KWin.Workspace.changed();
                // KWin's slide effect off: the workspaces slide here, as the overview at t 0
                KWin.Workspace.kwinSlide = false;
                fx.checkSlide();
                // (a window carried there by a key, just before: kept still)
                const goingTo = KWin.Workspace.currentDesktop === KWin.Workspace.d1 ? KWin.Workspace.d0 : KWin.Workspace.d1;
                fx.movedWin = { desktops: [goingTo], internalId: "carried-test" };
                fx.movedAt = Date.now();
                KWin.Workspace.currentDesktop = goingTo;
                check("a workspace change slides here", fx.sliding && fx.visible && !fx.wanted && near(fx.t, 0));
                check("the window carried by a key is kept still", fx.carried !== null && fx.carried.internalId === "carried-test");
                check("the shell is told it slides here", KWin.Workspace.tells.some((x) => x.method === "Slide" && x.arguments[0] === "1"));
                check("the bar's surface is not the OSDs' (over it, overlay)", view.item !== null && view.item.shellWindow === win.shellBar);
                check("the OSDs' surface found apart", view.item !== null && view.item.osdWindow === win.shellOsd);
                break;
            case 26:
                break;
            case 27:
                check("the slide over: gone", !fx.sliding && !fx.visible);
                check("the carried window let go", fx.carried === null);
                KWin.Workspace.kwinSlide = true;
                fx.checkSlide();
                break;
            case 28:
                // tools/plasma-reload.sh's way in: main.qml makes the effect from
                // the folder kwinrc names (Live), or from beside itself when
                // that folder is gone (run.sh made a copy whose time is 251)
                const args = Qt.application.arguments;
                const live = args[args.length - 1];
                const maker = Qt.createComponent("fx/MainEffect.qml");
                check("main.qml can be made again", maker.status === Component.Ready);
                const fresh = maker.createObject(win, { configuration: { HotCorner: true, Live: live } });
                check("Live: the effect is the copy's", fresh.core !== null && fresh.core.theme.time === 251 && fresh.source.indexOf(live) !== -1);
                check("Live: its view is the copy's too", fresh.delegate === fresh.core.delegate && fresh.delegate !== shim.delegate);
                const gone = maker.createObject(win, { configuration: { HotCorner: false, Live: "/nonexistent/flamingo" } });
                check("Live gone: the effect beside main.qml", gone.core !== null && gone.core.theme.time === 250);
                const corner = (o) => { for (let i = 0; i < o.core.parts.length; i++) { if (o.core.parts[i].edge !== undefined) return o.core.parts[i].enabled; } return undefined; };
                check("the hot corner follows its setting", corner(fresh) === true && corner(gone) === false);
                // Settings › Multitasking changed while it runs (the bridge's
                // reconfigureEffect: the scene's configuration says it again)
                const hotEdge = (o) => { for (let i = 0; i < o.core.parts.length; i++) { if (o.core.parts[i].edge === KWin.ScreenEdgeHandler.BottomEdge) return o.core.parts[i].enabled; } return undefined; };
                fresh.configuration = { HotCorner: "false", HotEdge: "true", Live: live };
                check("the hot corner turned off while running", corner(fresh) === false);
                check("the hot edge turned on while running", hotEdge(fresh) === true);
                check("the first one is the one beside main.qml", shim.core.theme.time === 250);
                // Settings › Multitasking › Separate Workspaces per Monitor: the
                // pointer on the second monitor, the bar's on the first
                KWin.Options.perOutputVirtualDesktops = true;
                KWin.Workspace.currentDesktop = KWin.Workspace.d0;
                KWin.Workspace.viewScreen = KWin.Workspace.screen1;
                KWin.Workspace.cursorPos = Qt.point(2500, 500);
                break;
            case 29:
                break;
            case 30:
                KWin.Workspace.tells = [];
                fx.open();
                break;
            case 31:
                check("per monitor: the overview is on the pointer's", fx.ovScreen === KWin.Workspace.screen1 && view.item.here && near(view.item.t, 1));
                check("per monitor: the dash and the search there, no bar's room", view.item.primary && !view.item.barHere && view.item.bar.h === 0 && dashOf().visible);
                check("per monitor: the shell is told it is on another", KWin.Workspace.tells.some((x) => x.method === "Overview" && x.arguments[0] === "2"));
                view.item.go(2);
                check("per monitor: its workspace alone changes", view.item.curIndex === 2 && KWin.Workspace.currentDesktop === KWin.Workspace.d0);
                fx.close();
                break;
            case 32:
                // the same view with the overview on the first monitor
                KWin.Workspace.cursorPos = Qt.point(10, 10);
                fx.open();
                break;
            case 33:
                check("per monitor: the other one goes on showing its desktop", fx.wanted && near(fx.t, 1) && !view.item.here && view.item.t === 0 && view.item.asDesktop && !view.item.primary && !dashOf().visible);
                KWin.Workspace.tells = [];
                fx.close();
                break;
            case 34:
                // a switch there slides there
                KWin.Workspace.kwinSlide = false;
                fx.checkSlide();
                fx.startSlide(KWin.Workspace.d1, KWin.Workspace.screen1);
                check("per monitor: a switch slides on its monitor", fx.sliding && fx.slideScreen === KWin.Workspace.screen1 && view.item.slides);
                break;
            case 35:
                break;
            case 36:
                check("per monitor: that slide over, gone", !fx.sliding && !fx.visible);
                // Desktop Cube (ScreenView face), where a drag turns it
                KWin.Workspace.shellState = Object.assign({}, KWin.Workspace.shellState, { cube: true });
                KWin.Workspace.cursorPos = Qt.point(2500, 500);
                fx.open();
                break;
            case 37: {
                const v = view.item, i = v.curIndex;
                const flat = v.face(0, 0, 10, 20), side = v.face(1, 0, 0, 0);
                check("cube: the front side as it is, the next one turned away", v.cube && v.fold === 1 && flat.m11 === 1 && flat.m41 === 0 && flat.m14 === 0 && Math.abs(side.m41) > 0.0001);
                const n = v.desks.length;
                check("cube: closed, four sides (one each past four)", near(v.faceAngle, 2 * Math.PI / Math.max(n, 4)));
                KWin.Workspace.shellState = Object.assign({}, KWin.Workspace.shellState, { cubeClosed: false });
                check("cube: open, the workspaces over half a turn", near(v.faceAngle, (n === 2 ? 0.5 : 1 / (n - 1)) * Math.PI));
                KWin.Workspace.shellState = Object.assign({}, KWin.Workspace.shellState, { cubeClosed: true });
                // (a turn from a card reads the pointer on the monitor, not
                // through the card the turn turns: the flicker of 2026-12-21)
                const cur = KWin.Workspace.cursorPos;
                KWin.Workspace.cursorPos = Qt.point(v.sx0 + 123, v.sy0 + 45);
                const ph = v.pointerHere();
                check("cube: the pointer read on the monitor", ph.x === 123 && ph.y === 45);
                KWin.Workspace.cursorPos = cur;
                v.turnPress(Qt.point(900, 500));
                v.turnMove(Qt.point(903, 500));
                check("cube: a few pixels are a click", !v.turning && !v.turnEnd());
                // (another monitor's view turning it already: this one does not)
                fx.turnOwner = { screen: null };
                v.turnPress(Qt.point(900, 500));
                v.turnMove(Qt.point(900 + (i > 0 ? 1 : -1) * v.width * 0.2, 700));
                check("cube: turned by one monitor's view at a time", !v.turning && near(v.wsPos, i));
                fx.turnOwner = null;
                v.turnPress(Qt.point(900, 500));
                v.turnMove(Qt.point(900 + (i > 0 ? 1 : -1) * v.width * 0.2, 700));
                check("cube: a drag turns and tilts it, its windows off it", v.turning && near(Math.abs(v.wsPos - i), 0.4) && v.pitch > 0.3 && v.explode > 100);
                win.turnedTo = i + (i > 0 ? -1 : 1);
                check("cube: let go past a quarter: the next one", v.turnEnd() && v.curIndex === win.turnedTo && fx.turnOwner === null);
                break;
            }
            case 38:
                check("cube: level again, on that side", near(view.item.pitch, 0) && near(view.item.wsPos, win.turnedTo));
                fx.showGrid(true);
                break;
            case 39:
                check("cube: unfolded in the app grid", near(view.item.fold, 0));
                fx.close();
                break;
            case 40:
                break;
            case 41: {
                // turned from the desktop (the shell's drag of an empty spot)
                KWin.Workspace.kwinSlide = false;
                fx.checkSlide();
                fx.startTurn();
                const v = view.item;
                check("cube: turned from the desktop: shown as the desktop", fx.visible && fx.turnDrag && !fx.wanted && v.t === 0 && v.pitch === 0);
                win.turnedTo = v.curIndex > 0 ? v.curIndex - 1 : 1;
                v.turnMove(Qt.point(v.turnAt.x + (v.curIndex > 0 ? 1 : -1) * v.width * 0.2, v.turnAt.y + 200));
                check("cube: it follows the pointer", v.turning && v.pitch > 0.3);
                fx.hereTurner.letGo();
                check("cube: let go: the next one", v.curIndex === win.turnedTo && fx.visible);
                break;
            }
            case 42:
                break;
            case 43:
                check("cube: level, and gone", !fx.visible && !fx.sliding && !fx.turnDrag);
                console.log(win.failures.length === 0 ? "ALL OK" : "FAILED: " + win.failures.join("; "));
                Qt.quit();
            }
        }
    }
}
