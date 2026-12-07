import QtQuick
Item { property var source; property bool maskEnabled; property var maskSource
    property bool shadowEnabled; property color shadowColor; property real shadowOpacity; property real shadowVerticalOffset; property real shadowBlur
    property bool blurEnabled; property real blur; property int blurMax; property real saturation
    property bool autoPaddingEnabled: true; property rect paddingRect; property real maskThresholdMin; property real maskSpreadAtMin
    Rectangle { anchors.fill: parent; visible: parent.maskEnabled; radius: parent.maskSource ? parent.maskSource.radius : 0; color: "#3a3550"; border.width: 1; border.color: "#6a6590" } }
