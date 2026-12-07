/*
    The dash (gnome-shell 51 js/ui/dash.js, _dash.scss), with the items of
    the shell's own dock: its pinned programs, the others running, Show Apps.
    With a layout that has a dock always shown (Top Bar & Dock, Ubuntu) it is
    drawn where the shell draws it (parts/lite/dock.plm's sizes), so it stays
    put as the overview opens; with GNOME's layout it is the overview's own,
    64 px icons along the bottom.
    A press on an item is the shell's to do (its window, or its program
    started): it is told which. The right button opens its menu
    (gnome-shell's AppMenu: its open windows, New Window, its actions, Pin
    to Dash or Unpin, Add to Desktop, Quit), whose rows the shell builds
    (logic/apps.luau, each item's `menu` in the state) and does (DockMenu
    {"k", "j"}).

    SPDX-License-Identifier: GPL-3.0-or-later
*/

import QtQuick
import "layout.js" as Layout

Item {
    id: dash

    property var sv                 // the ScreenView
    readonly property var th: sv.th
    readonly property var items: sv.shell.dock || []
    readonly property bool vertical: sv.dockLeft
    readonly property bool line: sv.dockAlways && sv.shell.dock_line === true
    readonly property bool showApps: !sv.dockAlways || sv.shell.show_apps !== false
    readonly property int isz: sv.dockIcon
    readonly property real item: isz + 2 * th.padding + th.margin               // the tile and its margins
    readonly property real tile: isz + 2 * th.padding
    readonly property int n: Math.min(items.length, 12)
    readonly property real content: n * item + (showApps ? item : 0)
    readonly property int dpad: 8                                               // lay.dpad
    readonly property real thick: isz + 2 * dpad + 2 * th.padding               // lay.dthick
    readonly property real bw: vertical ? thick : content + 2 * (th.padding * 2 - th.margin * 0.5)
    readonly property real bh: vertical ? sv.height - sv.topY : 2 * th.padding * 2 + isz + 2 * th.padding
    readonly property real bx: vertical ? 0 : Math.round(sv.width / 2 - bw / 2)
    readonly property real by: vertical ? sv.topY : sv.height - (sv.bar.bottom ? sv.bar.h : 0) - th.margin * 3 - bh
    readonly property real x0: Math.round(sv.width / 2 - content / 2)
    readonly property real vx: bx + Math.round((bw - tile) / 2)

    anchors.fill: parent

    // the item whose menu is open (-1 none), and where it hangs
    property int menuFor: -1
    property real menuX: 0
    property real menuY: 0
    function openMenu(k) {
        const e = items[k] || {};
        if (!e.menu || e.menu.length === 0) {
            return;
        }
        const along = k * item + th.margin * 0.5;
        if (vertical) {
            menuX = vx + tile + th.padding * 2;
            menuY = by + dpad + along + tile / 2;
        } else {
            menuX = x0 + along + tile / 2;
            menuY = by - th.padding;
        }
        menuFor = k;
    }
    function pickRow(j) {
        const k = menuFor;
        menuFor = -1;
        sv.fx.tell("DockMenu", JSON.stringify({ k: k, j: j }));
        sv.fx.close();
    }
    // (closed with the overview, and when the items change under it)
    onItemsChanged: if (menuFor >= items.length) menuFor = -1
    Connections {
        target: dash.sv.fx
        function onWantedChanged() {
            if (!dash.sv.fx.wanted) {
                dash.menuFor = -1;
            }
        }
    }

    Rectangle {
        x: dash.bx
        y: dash.by
        width: dash.bw
        height: dash.bh
        radius: dash.vertical ? 0 : dash.th.modalRadius + dash.th.padding * 2
        color: dash.th.dashBg
        opacity: dash.sv.dockAlways && dash.sv.shell.dock_op !== undefined ? dash.sv.shell.dock_op : 1
        // (a press on the dash itself is not one on the empty overview)
        MouseArea { anchors.fill: parent }
    }

    Repeater {
        model: dash.n
        delegate: Item {
            id: it
            required property int index
            readonly property var entry: dash.items[index] || ({})
            readonly property real along: index * dash.item + dash.th.margin * 0.5
            x: dash.vertical ? dash.vx : dash.x0 + along
            y: dash.vertical ? dash.by + dash.dpad + along : dash.by + dash.th.padding * 2
            width: dash.tile
            height: dash.tile

            Rectangle {
                anchors.fill: parent
                radius: dash.th.radius * 2
                color: itemArea.pressed ? dash.th.dashActive : dash.th.dashHover
                opacity: dash.menuFor === it.index ? 1 : (itemArea.containsMouse && dash.menuFor < 0 ? 1 : 0)
            }
            Image {
                x: dash.th.padding
                y: dash.th.padding
                width: dash.isz
                height: dash.isz
                sourceSize.width: 128
                sourceSize.height: 128
                source: Layout.fileUrl(it.entry.icon)
                smooth: true
            }
            // .app-grid-running-dot: 5 px under the icon (at its left on a left dock), or a line
            Rectangle {
                visible: (it.entry.running || 0) > 0 && !dash.line
                width: 5
                height: 5
                radius: 2.5
                x: dash.vertical ? dash.bx + 4 - it.x - 2.5 : dash.tile / 2 - 2.5
                y: dash.vertical ? dash.tile / 2 - 2.5 : dash.tile + 2 - 2.5
                color: dash.vertical ? dash.th.accent : dash.th.systemFg
            }
            Rectangle {
                visible: (it.entry.running || 0) > 0 && dash.line
                width: dash.vertical ? 3 : 16
                height: dash.vertical ? 16 : 3
                radius: 1.5
                x: dash.vertical ? dash.bx + 2 - it.x : dash.tile / 2 - 8
                y: dash.vertical ? dash.tile / 2 - 8 : dash.tile + 1
                color: it.entry.focused ? dash.th.accent : dash.th.systemFg
            }
            MouseArea {
                id: itemArea
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                acceptedButtons: Qt.LeftButton | Qt.RightButton
                onClicked: (mouse) => {
                    if (mouse.button === Qt.RightButton) {
                        dash.openMenu(it.index);
                        return;
                    }
                    dash.sv.fx.tell("DockActivate", it.index);
                    dash.sv.fx.close();
                }
            }
            // .dash-label: its name above it (beside a left dock) while hovered
            Rectangle {
                visible: itemArea.containsMouse && dash.menuFor < 0 && label.text.length > 0
                width: label.implicitWidth + 2 * dash.th.padding * 2
                height: 30
                radius: 15
                x: dash.vertical ? dash.bx + dash.bw + dash.th.margin * 2 - it.x : Math.round(dash.tile / 2 - width / 2)
                y: dash.vertical ? Math.round(dash.tile / 2 - 15) : dash.by - dash.th.margin * 2 - 30 - it.y
                color: Qt.rgba(0, 0, 0, 0.9)
                Text {
                    id: label
                    anchors.centerIn: parent
                    text: it.entry.name || ""
                    color: "#ffffff"
                    font.family: dash.th.font
                    font.pixelSize: Math.round(dash.th.fontBase)
                }
            }
        }
    }

    // Show Apps (at the far end of a left dock): the app grid, and back
    Item {
        visible: dash.showApps
        x: dash.vertical ? dash.vx : dash.x0 + dash.n * dash.item + dash.th.margin * 0.5
        y: dash.vertical ? dash.by + dash.bh - dash.dpad - dash.tile : dash.by + dash.th.padding * 2
        width: dash.tile
        height: dash.tile
        Rectangle {
            anchors.fill: parent
            radius: dash.th.radius * 2
            color: appsArea.pressed || dash.sv.fx.grid ? dash.th.dashActive : dash.th.dashHover
            opacity: appsArea.containsMouse || dash.sv.fx.grid ? 1 : 0
        }
        // view-app-grid-symbolic, drawn: nine dots
        Grid {
            anchors.centerIn: parent
            columns: 3
            spacing: dash.isz * 0.12
            Repeater {
                model: 9
                delegate: Rectangle {
                    width: dash.isz * 0.14
                    height: width
                    radius: width / 2
                    color: dash.th.systemFg
                }
            }
        }
        MouseArea {
            id: appsArea
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: dash.sv.fx.showGrid(!dash.sv.fx.grid)
        }
    }

    // an item's menu
    PopupMenu {
        th: dash.th
        rows: dash.menuFor >= 0 ? ((dash.items[dash.menuFor] || {}).menu || []) : []
        shown: dash.menuFor >= 0
        ax: dash.menuX
        ay: dash.menuY
        side: dash.vertical ? 1 : 0
        minY: dash.sv.topY
        onPicked: (j) => dash.pickRow(j)
        onDismissed: dash.menuFor = -1
    }
}
