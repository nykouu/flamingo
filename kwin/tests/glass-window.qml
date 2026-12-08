// A test window for glass.sh: `qml6 glass-window.qml -- KIND`
//   stripes  an opaque window of bright stripes, to see through
//   glass    a see-through window (35 % of a dark colour) with words on it,
//            which Flamingo's Window Effect blurs behind
// SPDX-License-Identifier: GPL-3.0-or-later
import QtQuick
import QtQuick.Window

Window {
    id: win
    readonly property var args: Qt.application.arguments
    readonly property bool glass: args[args.length - 1] === "glass"
    width: glass ? 700 : 1500
    height: glass ? 460 : 900
    visible: true
    title: glass ? "Flamingo glass test" : "Flamingo stripes"
    color: glass ? Qt.rgba(0.13, 0.13, 0.15, 0.35) : "#ffffff"
    Repeater {
        model: win.glass ? 0 : 24
        Rectangle {
            x: index * 64; y: 0; width: 32; height: win.height
            color: ["#e01b24", "#f6d32d", "#33d17a", "#3584e4", "#9141ac", "#ff7800"][index % 6]
            rotation: 12
        }
    }
    Text {
        anchors.centerIn: parent
        text: win.title
        font.pixelSize: 34
        color: win.glass ? "white" : "black"
    }
}
