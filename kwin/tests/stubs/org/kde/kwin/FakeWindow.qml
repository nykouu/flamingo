import QtQuick
QtObject {
    property string internalId
    property real x; property real y; property real width; property real height
    property bool normalWindow: true
    property bool skipSwitcher: false
    property bool skipTaskbar: false
    property bool minimized: false
    property bool deleted: false
    property bool onAllDesktops: false
    property bool closeable: true
    property bool fullScreen: false
    property var desktops: []
    property var output
    property string caption
    property string resourceClass
    property var icon: "firefox"
    property int stackingOrder: 0
    property int pid: 1
    property int layer: 2            // (KWin's Layer: NormalLayer; 3 Above, 9 Overlay)
    function closeWindow() { console.log("CLOSE", internalId); }
}
