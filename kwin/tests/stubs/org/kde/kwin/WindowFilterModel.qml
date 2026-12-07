import QtQuick
ListModel {
    id: m
    enum WindowType { Normal = 1, Dialog = 2, Dock = 4, Desktop = 8 }
    property var desktop
    property var windowModel
    property string screenName
    property string activity
    property bool minimizedWindows: true
    property int windowType: 1
    function refill() {
        clear();
        const all = Workspace.stackingOrder;
        for (let i = 0; i < all.length; i++) {
            if (all[i].desktops.indexOf(desktop) !== -1) {
                append({ window: all[i] });
            }
        }
    }
    onDesktopChanged: refill()
    Component.onCompleted: refill()
    property Connections c: Connections { target: Workspace; function onChanged() { m.refill(); } }
}
