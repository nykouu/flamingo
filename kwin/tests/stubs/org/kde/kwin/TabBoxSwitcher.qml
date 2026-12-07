import QtQuick
// KWin's TabBoxSwitcher (src/tabbox/switcheritem.h), stood in for: the
// tests give it a ListModel with the ClientModel's roles (caption, icon,
// windowId) and say which is current
Item {
    property var model
    property rect screenGeometry: Qt.rect(0, 0, 1920, 1080)
    property bool allDesktops: true
    property int currentIndex: 0
    property bool noModifierGrab: false
    property bool compositing: true
    property bool automaticallyHide: false
    visible: false
}
