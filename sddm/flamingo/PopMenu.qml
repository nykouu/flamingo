// A popup menu (.popup-menu-content: $bg_color, radius 16, padding 12; items
// .popup-menu-item: padding 9 12, an icon and its label)
import QtQuick 2.15

Rectangle {
    id: m
    property var items: []
    signal picked(int i)
    visible: false
    width: 220
    height: col.height + 2 * 12
    radius: 16
    color: root.popBg
    border.width: 1; border.color: Qt.rgba(0, 0, 0, root.dark ? 0.35 : 0.12)
    Column {
        id: col
        x: 12; y: 12; width: parent.width - 24
        Repeater {
            model: m.items
            Rectangle {
                width: col.width; height: 36; radius: 8
                // (what this machine cannot do is shown dimmed, as GNOME's are)
                opacity: modelData.ok ? 1 : 0.5
                color: Qt.rgba(root.popFg.r, root.popFg.g, root.popFg.b, ia.containsMouse ? 0.08 : 0)
                Image { x: 12; anchors.verticalCenter: parent.verticalCenter; width: 16; height: 16; sourceSize: Qt.size(16, 16)
                        source: Qt.resolvedUrl((root.dark ? "icons/white/" : "icons/dark/") + modelData.icon) }
                Text { x: 12 + 16 + 12; anchors.verticalCenter: parent.verticalCenter; text: modelData.label
                       font.family: root.family; font.pixelSize: root.em; color: root.popFg }
                MouseArea { id: ia; anchors.fill: parent; hoverEnabled: true; enabled: modelData.ok; onClicked: { m.visible = false; m.picked(index) } }
            }
        }
    }
}
