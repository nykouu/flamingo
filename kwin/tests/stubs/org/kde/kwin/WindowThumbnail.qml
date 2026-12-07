import QtQuick
Rectangle { property var wId; color: "#5b6a8c"; border.width: 2; border.color: "#c0c8e0"
    Text { anchors.centerIn: parent; text: String(parent.wId); color: "white"; font.pixelSize: 14 } }
