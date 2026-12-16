pragma Singleton
import QtQuick
QtObject {
    id: ws
    signal windowAdded(var w)
    signal windowRemoved(var w)
    signal changed()
    property QtObject screen0: QtObject { property rect geometry: Qt.rect(0, 0, 1920, 1080); property string name: "S0" }
    property QtObject screen1: QtObject { property rect geometry: Qt.rect(1920, 0, 1920, 1080); property string name: "S1" }
    property var viewScreen: screen0         // (the monitor the test's view is on: run.sh)
    property var cursorPos: Qt.point(10, 10)
    function screenAt(p) { return p.x >= 1920 ? screen1 : screen0; }
    property var desk1: d0                   // what screen1 shows with PerOutputVirtualDesktops
    function currentDesktopForScreen(s) { return s === screen1 && Options.perOutputVirtualDesktops ? desk1 : currentDesktop; }
    function setCurrentDesktopForScreen(d, s) { if (s === screen1 && Options.perOutputVirtualDesktops) { const was = desk1; desk1 = d; otherDesktopChanged(was, d, s); } else { currentDesktop = d; } }
    signal otherDesktopChanged(var previous, var current, var output)
    readonly property var viewDesktop: viewScreen === screen1 && Options.perOutputVirtualDesktops ? desk1 : currentDesktop
    property QtObject d0: QtObject { property string name: "1" }
    property QtObject d1: QtObject { property string name: "2" }
    property QtObject d2: QtObject { property string name: "3" }
    property var desktops: [d0, d1, d2]
    property var currentDesktop: d0
    property var screenOrder: [screen0]
    property var screens: [screen0]
    property string currentActivity: ""
    property var activeWindow: null
    property var stackingOrder: []
    property var shellState: ({})
    property var shellApps: []
    property var lastEdit: null
    property var lastTell: null
    property var tells: []
    property var searchResults: ({})
    property bool kwinSlide: true            // (KWin's own slide effect loaded)
    property string folderOpen: ""
    property Component win: Component { FakeWindow { } }
    function add(id, x, y, w, h, desk, title) {
        const o = win.createObject(ws, { internalId: id, x: x, y: y, width: w, height: h, desktops: [desk], output: screen0, caption: title, stackingOrder: stackingOrder.length });
        stackingOrder = stackingOrder.concat([o]);
        windowAdded(o);
        changed();
        return o;
    }
}
