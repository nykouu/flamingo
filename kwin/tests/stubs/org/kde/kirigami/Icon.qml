import QtQuick
Item { property var source; property bool isMask; property color color
    Rectangle { anchors.fill: parent; radius: width * 0.22; color: Qt.hsla((String(parent.source).length * 37 % 360) / 360, 0.5, 0.55, 1) } }
