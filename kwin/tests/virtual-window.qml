// A test window for virtual.sh: `qml6 virtual-window.qml -- N` (N 1 to 3)
// SPDX-License-Identifier: GPL-3.0-or-later
import QtQuick
import QtQuick.Window

Window {
    id: win
    readonly property var args: Qt.application.arguments
    readonly property int i: Math.max(0, Math.min(2, Number(args[args.length - 1]) - 1 || 0))
    readonly property var colors: ["#3584e4", "#2ec27e", "#e66100"]
    width: 640 + 120 * i
    height: 420 + 60 * i
    visible: true
    title: "Flamingo test window " + (i + 1)
    color: colors[i]
    Text {
        anchors.centerIn: parent
        text: win.title
        font.pixelSize: 28
        color: "white"
    }
}
