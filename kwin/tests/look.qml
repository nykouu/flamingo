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
    property int step: 0
    function shot(name, next) {
        view.item.grabToImage(function (res) { console.log("SHOT", name, res.saveToFile(Qt.application.arguments[Qt.application.arguments.length - 1] + "/" + name + ".png")); next(); });
    }
    // (once every object here is made: main.qml makes the effect as it completes)
    Component.onCompleted: Qt.callLater(start)
    function start() {
        if (!fx) {
            console.log("FAIL the effect was not made (main.qml could not read Core.qml)");
            Qt.callLater(Qt.quit);
            return;
        }
        const apps = [];
        for (let i = 0; i < 31; i++) {
            if (i % 7 === 3) {
                const f = [];
                for (let j = 0; j < 5 + i; j++) f.push({ n: "Member " + j, i: "m" + j });
                apps.push({ n: "Folder " + i, k: 1, f: f });
            } else {
                apps.push({ n: "Application " + i, i: "/icons/app" + i + ".png" });
            }
        }
        KWin.Workspace.shellApps = apps;
        KWin.Workspace.shellState = { pid: 99, layout: 0, bar: { h: 32, bottom: false }, wall: "", wall_fit: 0,
            dock: [{ name: "Firefox", icon: "", pinned: true, running: 1, focused: true,
                     menu: [{ kind: 2, label: "Open Windows" }, { kind: 0, label: "Window One — a long title" }, { kind: 1, label: "" },
                            { kind: 0, label: "New Window" }, { kind: 0, label: "New Private Window" }, { kind: 1, label: "" },
                            { kind: 0, label: "Unpin" }, { kind: 0, label: "Add to Desktop" }, { kind: 1, label: "" }, { kind: 0, label: "Quit" }] }, { name: "Files", icon: "", pinned: true, running: 0 }, { name: "Terminal", icon: "", running: 2 }],
            dock_icon: 48, show_apps: true, pal: { accent: "#3584e4" } };
        KWin.Workspace.add("w1", 100, 80, 900, 700, KWin.Workspace.d0, "Window One — a long title to elide maybe");
        KWin.Workspace.add("w2", 700, 200, 1100, 760, KWin.Workspace.d0, "Window Two");
        KWin.Workspace.add("w3", 60, 500, 600, 420, KWin.Workspace.d0, "Three");
        KWin.Workspace.add("w4", 300, 100, 1300, 800, KWin.Workspace.d1, "On workspace 2");
        fx.open();
        seq.start();
    }
    Timer {
        id: seq
        interval: 700
        repeat: true
        onTriggered: {
            win.step++;
            if (win.step === 1) {
                console.log("STATE t", fx.t, "at", fx.at, "visible", fx.visible, "apps", fx.apps.length, "dock", (fx.shell.dock || []).length);
                win.shot("picker", function () {});
            } else if (win.step === 2) {
                fx.showGrid(true);
            } else if (win.step === 3) {
                console.log("STATE t", fx.t, "at", fx.at, "grid", fx.grid);
                win.shot("grid", function () {});
            } else if (win.step === 4) {
                // a folder
                for (let i = 0; i < view.item.children.length; i++) {
                    const c = view.item.children[i];
                    if (c.folder !== undefined && c.turn) { c.folder = 3; console.log("FOLDER", c.fapps.length, "cols", c.cols, "rows", c.rows, "icon", c.icon, "pages", c.pages); }
                }
            } else if (win.step === 5) {
                win.shot("folder", function () {});
            } else if (win.step === 6) {
                fx.showGrid(false);
                KWin.Workspace.currentDesktop = KWin.Workspace.d1;
            } else if (win.step === 7) {
                console.log("STATE t", fx.t, "at", fx.at, "grid", fx.grid);
                win.shot("ws2", function () {});
            } else if (win.step === 8) {
                fx.close();
            } else if (win.step === 9) {
                console.log("STATE closed t", fx.t, "visible", fx.visible, "grid", fx.grid, "at", fx.at);
                KWin.Workspace.currentDesktop = KWin.Workspace.d0;
                fx.open();
            } else if (win.step === 10) {
                // a dash item's menu (Dash.qml)
                for (let i = 0; i < view.item.children.length; i++) {
                    const c = view.item.children[i];
                    if (c.pickRow !== undefined) c.openMenu(0);
                }
            } else if (win.step === 11) {
                win.shot("dashmenu", function () {});
            } else if (win.step === 12) {
                for (let i = 0; i < view.item.children.length; i++) {
                    const c = view.item.children[i];
                    if (c.pickRow !== undefined) c.menuFor = -1;
                }
                KWin.Workspace.searchResults = { q: "fi", done: true,
                    apps: [{ n: "Files", i: "" }, { n: "Firefox", i: "" }, { n: "Fish Fillets", i: "" }],
                    secs: [{ name: "Files", icon: "", more: 3, rows: [{ t: "film.mkv", d: "~/Videos", i: "" }, { t: "finances.ods", d: "~/Documents", i: "" }] },
                           { name: "Calculator", icon: "", more: 0, calc: true, rows: [{ t: "= 42", d: "6 × 7", i: "" }] }] };
                fx.query = "fi";
            } else if (win.step === 13) {
                win.shot("search", function () {});
            } else if (win.step === 14) {
                fx.query = "";
                const st = KWin.Workspace.shellState;
                st.static = true;
                KWin.Workspace.shellState = st;
                fx.close();
            } else if (win.step === 15) {
                fx.open();
            } else if (win.step === 16) {
                win.shot("static", function () {});
            } else if (win.step === 17) {
                // the Immersive Workspace: its game fullscreen, rounded with
                // the card, the glow round it (ScreenView, WindowPreview)
                fx.close();
                KWin.Workspace.d2.name = "Immersive";
                const g = KWin.Workspace.add("game", 0, 0, 1920, 1080, KWin.Workspace.d2, "A game");
                g.fullScreen = true;
                KWin.Workspace.currentDesktop = KWin.Workspace.d2;
            } else if (win.step === 18) {
                fx.open();
            } else if (win.step === 19) {
                win.shot("immersive", function () {});
            } else if (win.step === 20) {
                // the Desktop Cube over the blurred background: its sides'
                // corners cut round, not drawn in the overview's colour
                fx.close();
                const pic = Qt.resolvedUrl("../../sddm/flamingo/preview.png").toString().replace(/^file:\/\//, "");
                KWin.Workspace.shellState = Object.assign({}, KWin.Workspace.shellState, { static: false, cube: true, cubeClosed: true, ovblur: true, bpic: pic, wall: pic });
                KWin.Workspace.currentDesktop = KWin.Workspace.d1;
            } else if (win.step === 21) {
                fx.open();
            } else if (win.step === 22) {
                win.shot("cube", function () {});
            } else if (win.step === 23) {
                Qt.quit();
            }
        }
    }
}
