import QtQuick
import QtQuick.Window
import org.kde.kwin as KWin

// kwin/tabbox/flamingo-switcher (KWin's Alt+Tab in GNOME's look), outside
// KWin: its states (shown after 150 ms, the names from the shell's state,
// the arrows, the icon size as the programs grow) and a picture
// (run.sh switcher DIR).
Window {
    id: win
    width: 400; height: 300; visible: true; color: "black"
    property var failures: []
    function check(what, ok) { console.log(ok ? "ok  " : "FAIL", what); if (!ok) failures.push(what); }
    ListModel {
        id: apps
        ListElement { caption: "Mozilla Firefox — a page"; icon: "firefox"; windowId: "{aaaa-1}" }
        ListElement { caption: "~/src"; icon: "org.gnome.Nautilus"; windowId: "{aaaa-2}" }
        ListElement { caption: "vim main.c"; icon: "org.gnome.Console"; windowId: "{aaaa-3}" }
    }
    Loader { id: sw; source: Qt.application.arguments[Qt.application.arguments.length - 2] }
    Component.onCompleted: Qt.callLater(start)
    function popup() {
        for (let i = 0; i < sw.item.data.length; i++) { const d = sw.item.data[i]; if (d.flags !== undefined && d.contentItem !== undefined) return d; }
        return null;
    }
    function start() {
        if (!sw.item) { console.log("FAIL the switcher was not made"); Qt.quit(); return; }
        KWin.Workspace.shellState = { pid: 99, pal: { accent: "#e66100", osd: "#2e2e33", osd_fg: "#ffffff" },
            sw: { "aaaa-1": { name: "Firefox", n: 2 }, "aaaa-2": { name: "Files", n: 1 }, "aaaa-3": { name: "Console", n: 1 } } };
        sw.item.model = apps;
        sw.item.currentIndex = 1;
        sw.item.visible = true;
        check("not shown at once (150 ms)", !sw.item.shown);
        seq.start();
    }
    property int step: 0
    Timer {
        id: seq
        interval: 400
        repeat: true
        onTriggered: {
            win.step++;
            const s = sw.item;
            if (win.step === 1) {
                const p = popup();
                check("shown after the delay", s.shown && p && p.visible);
                check("three programs, 96 px icons", s.n === 3 && s.isz === 96);
                check("names from the shell", s.nameOf("{aaaa-1}", "x") === "Firefox" && s.nameOf("{zzzz}", "Title") === "Title");
                check("several windows: an arrow", s.multi("{AAAA-1}") && !s.multi("{aaaa-2}"));
                check("the accent from the shell", String(s.accent) === "#e66100");
                p.contentItem.grabToImage(function (res) {
                    res.saveToFile(Qt.application.arguments[Qt.application.arguments.length - 1] + "/switcher.png");
                });
            } else if (win.step === 2) {
                for (let i = 0; i < 20; i++) apps.append({ caption: "App " + i, icon: "a" + i, windowId: "{b" + i + "}" });
            } else if (win.step === 3) {
                check("23 programs: smaller icons", s.n === 23 && s.isz < 96 && s.pw <= 1920 * 0.9 + 1);
                s.visible = false;
            } else if (win.step === 4) {
                check("closed: hidden", !s.shown && !popup().visible);
                console.log(win.failures.length === 0 ? "ALL OK" : "FAILED: " + win.failures.join("; "));
                Qt.quit();
            }
        }
    }
}
