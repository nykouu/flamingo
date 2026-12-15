import QtQuick
import QtQuick.Window
import org.kde.kwin as KWin

// kwin/previews (the taskbar's window previews on Plasma), outside KWin:
// shown for the shell's state, each with its app's icon left of its
// unbolded title, and resting on one asks the helper to reveal that window
// (PreviewsPeek, 150 ms later, with the shell's own surfaces kept; "" at
// once when the pointer leaves or the previews go). A picture in DIR (run.sh previews DIR).
Window {
    id: win
    width: 200; height: 100; visible: true; color: "black"
    property var failures: []
    function check(what, ok) { console.log(ok ? "ok  " : "FAIL", what); if (!ok) failures.push(what); }
    Loader { id: pv; source: Qt.application.arguments[Qt.application.arguments.length - 2] }
    readonly property string out: Qt.application.arguments[Qt.application.arguments.length - 1]
    Component.onCompleted: Qt.callLater(start)
    function popup() {
        for (let i = 0; i < pv.item.data.length; i++) { const d = pv.item.data[i]; if (d.flags !== undefined && d.contentItem !== undefined) return d; }
        return null;
    }
    function find(item, test) {
        if (test(item)) return item;
        for (let i = 0; i < item.children.length; i++) { const r = find(item.children[i], test); if (r) return r; }
        return null;
    }
    function peeks() { return KWin.Workspace.tells.filter(t => t.method === "PreviewsPeek").map(t => t.arguments[0]); }
    function start() {
        if (!pv.item) { console.log("FAIL the previews were not made"); Qt.quit(); return; }
        const a = KWin.Workspace.add("{aaaa-1}", 0, 0, 1280, 720, KWin.Workspace.d0, "Mozilla Firefox — a page with a long title");
        KWin.Workspace.add("{aaaa-2}", 0, 0, 800, 600, KWin.Workspace.d0, "Firefox");
        KWin.Workspace.add("{pppp}", 0, 0, 10, 10, KWin.Workspace.d0, "Flamingo Window Previews");
        // the shell's wallpaper and bar: layer-shell windows KWin counts as normal
        KWin.Workspace.add("{wall}", 0, 0, 1920, 1080, KWin.Workspace.d0, "").resourceClass = "pleamar";
        KWin.Workspace.add("{bar}", 0, 0, 1920, 48, KWin.Workspace.d0, "").resourceClass = "pleamar";
        KWin.Workspace.activeWindow = a;
        pv.item.st = { show: true, ids: ["{aaaa-1}", "{aaaa-2}"], x: 960, y: 1032, side: 0,
                       pal: { menu: "#36363a", menu_fg: "#ffffff", menu_border: "#424247", menu_shadow: 0.2 } };
        seq.start();
    }
    property int step: 0
    Timer {
        id: seq
        interval: 300
        repeat: true
        onTriggered: {
            win.step++;
            const p = popup();
            if (win.step === 1) {
                check("shown, two windows", p && p.visible && pv.item.wins.length === 2);
                const t = find(p.contentItem, it => it.text !== undefined && String(it.text).indexOf("Mozilla") === 0);
                check("the active window's title is not bold", t && t.font.weight === Font.Normal);
                const row = t && t.parent;
                check("the icon left of the title", row && row.children.length === 2 && row.children[0].source === "firefox"
                      && row.children[0].x < t.x);
                check("the long title elided inside its room", t && t.width <= 200 - 56 - 16 - 6 && t.truncated);
                const short = find(p.contentItem, it => it.text === "Firefox");
                check("a short title centred with its icon", short && Math.abs(short.parent.x + short.parent.width / 2 - 100) <= 1);
                // the pointer rests on the second preview
                pv.item.peek("{aaaa-2}", false);
                check("not revealed at once", peeks().length === 0);
            } else if (win.step === 2) {
                check("revealed after 150 ms, the previews and the shell's surfaces kept", peeks().length === 1 && peeks()[0] === "{aaaa-2} {pppp} {wall} {bar}");
                p.contentItem.grabToImage(r => r.saveToFile(win.out + "/previews.png"));
                pv.item.peek("", true);
                check("let go at once", peeks().length === 2 && peeks()[1] === "");
                pv.item.peek("{aaaa-1}", false);
                pv.item.st = { show: false, ids: [] };
                check("previews gone: nothing revealed, nothing pending", peeks().length === 2 && pv.item.peekWanted === "");
            } else {
                check("the pending reveal never sent", peeks().length === 2);
                console.log(win.failures.length === 0 ? "ALL OK" : "FAILED: " + win.failures.join("; "));
                Qt.quit();
            }
        }
    }
}
