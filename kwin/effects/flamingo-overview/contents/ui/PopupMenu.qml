/*
    A popover menu in the shell's look (_popovers.scss: .popup-menu-content
    padding 6, 1 px border, radius modal × 1.25, shadow 0 2 4; items padding
    9 12, radius radius × 1.5, the hover tint; a separator 1 px in that
    padding; a heading in caption-heading), fading in 150 ms (ease-out-quad)
    as it rises a few pixels. For the app grid's right-click menus
    (AppGrid.qml) and the dash's item menus (Dash.qml: gnome-shell 51
    js/ui/appMenu.js, parts/overview/appmenu.plm's look).

    rows: [{ label, kind }] (kind 0 an item, 1 a separator, 2 a heading; no
    kind is an item). Where it hangs: side 0, above the point (ax, ay),
    centred on it; side 1, to its right, centred on it; side 2, its top left
    at the point. A row chosen says picked(index); a press anywhere else
    says dismissed().

    SPDX-License-Identifier: GPL-3.0-or-later
*/

import QtQuick

Item {
    id: pm

    property var th
    property var rows: []
    property bool shown: false
    property real ax: 0
    property real ay: 0
    property int side: 0
    property real minY: 0               // nothing above this (the top bar)
    property real rowH: Math.round(th.fontBase * 1.2) + 18
    property real fixedWidth: 0         // 0: as wide as its words ask, 15 to 27.25 em
    property real rise: 6
    signal picked(int index)
    signal dismissed()

    readonly property real capSize: Math.round(th.fontBase * 9 / 11)
    function kindOf(r) { return (r && r.kind) || 0; }
    function heightOf(r) {
        const k = kindOf(r);
        return k === 1 ? 19 : (k === 2 ? Math.round(capSize * 1.25) + 18 : rowH);
    }
    readonly property real contentH: {
        let h = 0;
        for (let i = 0; i < rows.length; i++) {
            h += heightOf(rows[i]);
        }
        return h;
    }
    FontMetrics { id: fmItem; font.family: pm.th.font; font.pixelSize: Math.round(pm.th.fontBase) }
    FontMetrics { id: fmHead; font.family: pm.th.font; font.pixelSize: pm.capSize; font.bold: true }
    readonly property real wordsW: {
        let w = 0;
        for (let i = 0; i < rows.length; i++) {
            const r = rows[i];
            const k = kindOf(r);
            if (k === 0) {
                w = Math.max(w, fmItem.advanceWidth(r.label || ""));
            } else if (k === 2) {
                w = Math.max(w, fmHead.advanceWidth(r.label || "") + 8 + 24);
            }
        }
        return w;
    }
    readonly property real w: fixedWidth > 0 ? fixedWidth
        : Math.max(Math.round(15 * th.fontBase), Math.min(wordsW + 24 + 12 + 2, Math.round(27.25 * th.fontBase)))
    readonly property real h: contentH + 12 + 2

    anchors.fill: parent
    visible: card.opacity > 0.01

    // its grab: a press anywhere else closes it
    MouseArea {
        anchors.fill: parent
        enabled: pm.shown
        acceptedButtons: Qt.LeftButton | Qt.RightButton
        onPressed: pm.dismissed()
    }
    Item {
        id: card
        x: pm.side === 0 ? Math.max(12, Math.min(Math.round(pm.ax - pm.w / 2), pm.width - 12 - pm.w))
           : Math.max(12, Math.min(pm.ax, pm.width - 12 - pm.w))
        y: (pm.side === 0 ? pm.ay - pm.h
            : Math.max(pm.minY + 6, Math.min(pm.side === 1 ? Math.round(pm.ay - pm.h / 2) : pm.ay, pm.height - 6 - pm.h)))
           + (pm.side === 0 ? 1 : -1) * pm.rise * (1 - opacity)
        width: pm.w
        height: pm.h
        opacity: pm.shown ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: 150; easing.type: Easing.OutQuad } }
        // (its shadow: 0 2 4, a few rings for the blur)
        Repeater {
            model: 4
            delegate: Rectangle {
                required property int index
                x: -index
                y: 2 - index
                width: card.width + 2 * index
                height: card.height + 2 * index
                radius: pm.th.modalRadius * 1.25 + index
                color: "black"
                opacity: pm.th.menuShadow / 4
            }
        }
        Rectangle {
            anchors.fill: parent
            radius: pm.th.modalRadius * 1.25
            color: pm.th.menuBg
            border.width: 1
            border.color: pm.th.menuBorder
        }
        // (the menu itself takes presses that hit no row)
        MouseArea { anchors.fill: parent; acceptedButtons: Qt.LeftButton | Qt.RightButton }
        Column {
            x: 7
            y: 7
            width: card.width - 14
            Repeater {
                model: pm.rows.length
                delegate: Item {
                    id: row
                    required property int index
                    readonly property var entry: pm.rows[index] || ({})
                    readonly property int kind: pm.kindOf(entry)
                    width: parent.width
                    height: pm.heightOf(entry)
                    Rectangle {
                        anchors.fill: parent
                        visible: row.kind === 0
                        radius: pm.th.radius * 1.5
                        color: pm.th.menuHover
                        opacity: rowArea.containsMouse ? 1 : 0
                    }
                    Text {
                        visible: row.kind !== 1
                        x: 12
                        width: row.kind === 2 ? implicitWidth : parent.width - 24
                        anchors.verticalCenter: parent.verticalCenter
                        text: row.entry.label || ""
                        elide: Text.ElideRight
                        color: pm.th.menuFg
                        font.family: pm.th.font
                        font.pixelSize: row.kind === 2 ? pm.capSize : Math.round(pm.th.fontBase)
                        font.bold: row.kind === 2
                    }
                    // a separator; a heading's line after its words
                    Rectangle {
                        visible: row.kind === 1
                        x: 12
                        y: 9
                        width: parent.width - 24
                        height: 1
                        color: pm.th.menuFg
                        opacity: pm.th.bordersA
                    }
                    Rectangle {
                        visible: row.kind === 2
                        x: 12 + fmHead.advanceWidth(row.entry.label || "") + 8
                        y: Math.round(parent.height / 2)
                        width: Math.max(parent.width - 24 - (x - 12), 0)
                        height: 1
                        color: pm.th.menuFg
                        opacity: pm.th.bordersA
                    }
                    MouseArea {
                        id: rowArea
                        anchors.fill: parent
                        visible: row.kind === 0
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        enabled: pm.shown
                        onClicked: pm.picked(row.index)
                    }
                }
            }
        }
    }
}
