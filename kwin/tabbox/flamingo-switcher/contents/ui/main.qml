/*
    Flamingo Plasma's app switcher: KWin's Alt+Tab (and Super+Tab) in
    GNOME 51's look, as mainline's parts/wm/switcher.plm draws it
    (gnome-shell js/ui/altTab.js AppSwitcherPopup, js/ui/switcherPopup.js;
    widgets/_switcher-popup.scss).

    KWin keeps the list and the keys (its TabBox, set by the installer to
    one window per program, ApplicationsMode 1, most recently used first;
    the current workspace only or all, from Settings › Multitasking › App
    Switching: kwinrc [TabBox] DesktopMode, logic/litewin.luau). This draws
    it: shown 150 ms after it opens (POPUP_DELAY_TIMEOUT), so a quick press
    only switches; fading in 100 ms. .switcher-list: the OSD's colours,
    padding 12, radius $modal_radius + 12 = 28, shadow 0 8 8; items (%tile:
    padding 6, radius 16) 12 apart, the chosen one in the accent at 45 %
    (the owner's choice, as mainline; GNOME's is the OSD foreground at 20 %);
    each program's icon (96 px, smaller when they do not fit: 64, 48, 32,
    22) and its name; under one with several windows, an arrow. Left and
    Right move too; a click switches to that one.

    The names, the window counts and the colours are the shell's (the state
    it gives org.flamingo.Lite, tools/lite-windows.py: sw, pal); without the
    shell, the window's own title and Adwaita's dark OSD.
    Not here: the windows' previews under an app (ThumbnailSwitcher): KWin's
    TabBox lists one window per program.

    SPDX-License-Identifier: GPL-3.0-or-later
*/

import QtQuick
import QtQuick.Window
import org.kde.kirigami as Kirigami
import org.kde.kwin as KWin

KWin.TabBoxSwitcher {
    id: tabBox

    // the shell's state (State, as the overview effect reads it)
    property var shell: ({})
    readonly property var pal: shell.pal || ({})
    readonly property var names: shell.sw || ({})
    readonly property color osdBg: pal.osd || "#2e2e33"         // shell.osd_bg_color
    readonly property color osdFg: pal.osd_fg || "#ffffff"      // shell.osd_fg_color
    readonly property color accent: pal.accent || "#3584e4"
    readonly property string fontFamily: shell.font || "Adwaita Sans"
    readonly property real fontBase: 14.667                     // font.base: 11 pt at 96 dpi
    readonly property real shadowA: pal.menu_shadow !== undefined ? pal.menu_shadow : 0.2
    function key(id) { return String(id || "").replace(/[{}]/g, "").toLowerCase(); }
    function nameOf(id, caption) { const e = names[key(id)]; return (e && e.name) || caption || ""; }
    function multi(id) { const e = names[key(id)]; return !!e && (e.n || 0) > 1; }

    KWin.DBusCall {
        id: stateCall
        service: "org.flamingo.Lite"
        path: "/Lite"
        dbusInterface: "org.flamingo.Lite"
        method: "State"
        onFinished: (returnValue) => {
            try {
                tabBox.shell = JSON.parse(returnValue[0]);
            } catch (e) {
            }
        }
    }

    // shown 150 ms after it opens (a quick Alt+Tab only switches)
    property bool shown: false
    onVisibleChanged: {
        if (visible) {
            stateCall.call();
            delay.restart();
        } else {
            delay.stop();
            shown = false;
        }
    }
    Timer {
        id: delay
        interval: 150
        onTriggered: tabBox.shown = tabBox.visible
    }

    // the icons as big as fit (96, 64, 48, 32, 22) in 90 % of the monitor
    readonly property int n: list.count
    readonly property real room: screenGeometry.width * 0.9 - 24
    function fits(s) { return n * (12 + s) + (n - 1) * 12 <= room; }
    readonly property int isz: fits(96) ? 96 : (fits(64) ? 64 : (fits(48) ? 48 : (fits(32) ? 32 : 22)))
    readonly property real iw: 12 + isz                         // an item: padding 6 each side
    readonly property real ih: 6 + isz + 6 + 20 + 6            // the icon, 6, the name, 6
    readonly property real pw: 24 + n * iw + Math.max(n - 1, 0) * 12
    readonly property real ph: 24 + ih + 10                     // the arrows' room under the items
    readonly property int margin: 24                            // the shadow's room

    Window {
        id: popup
        x: tabBox.screenGeometry.x + Math.round(tabBox.screenGeometry.width / 2 - width / 2)
        y: tabBox.screenGeometry.y + Math.round(tabBox.screenGeometry.height / 2 - height / 2)
        width: Math.max(tabBox.pw, 1) + 2 * tabBox.margin
        height: tabBox.ph + 2 * tabBox.margin
        flags: Qt.ToolTip | Qt.BypassWindowManagerHint | Qt.FramelessWindowHint
        color: "transparent"
        visible: tabBox.shown && tabBox.n > 0

        Item {
            id: card
            x: tabBox.margin
            y: tabBox.margin
            width: tabBox.pw
            height: tabBox.ph
            focus: true
            opacity: tabBox.shown ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: 100; easing.type: Easing.OutQuad } }

            // (its shadow, 0 8 8: a few rings for the blur)
            Repeater {
                model: 4
                delegate: Rectangle {
                    required property int index
                    x: -index * 2
                    y: 8 - index * 2
                    width: card.width + 4 * index
                    height: card.height + 4 * index
                    radius: 28 + 2 * index
                    color: "black"
                    opacity: tabBox.shadowA / 4
                }
            }
            Rectangle {
                anchors.fill: parent
                radius: 28                                      // $modal_radius + 12
                color: tabBox.osdBg
            }
            Rectangle {
                anchors.fill: parent
                radius: 28
                color: "transparent"
                border.width: 1
                border.color: Qt.rgba(1, 1, 1, 0.1)
            }

            Repeater {
                id: list
                model: tabBox.model
                delegate: Item {
                    id: it
                    required property int index
                    required property var model
                    readonly property bool chosen: tabBox.currentIndex === index
                    x: 12 + index * (tabBox.iw + 12)
                    y: 12
                    width: tabBox.iw
                    height: tabBox.ih
                    Rectangle {
                        anchors.fill: parent
                        radius: 16
                        color: tabBox.accent
                        opacity: it.chosen ? 0.45 : 0
                    }
                    Kirigami.Icon {
                        x: 6
                        y: 6
                        width: tabBox.isz
                        height: tabBox.isz
                        source: it.model.icon
                    }
                    Text {
                        x: 2
                        width: parent.width - 4
                        y: 6 + tabBox.isz + 6 + 10 - height / 2
                        horizontalAlignment: Text.AlignHCenter
                        elide: Text.ElideRight
                        maximumLineCount: 1
                        text: tabBox.nameOf(it.model.windowId, it.model.caption)
                        color: tabBox.osdFg
                        font.family: tabBox.fontFamily
                        font.pixelSize: Math.round(tabBox.fontBase)
                    }
                    // .switcher-arrow: a program with several windows
                    Canvas {
                        visible: tabBox.multi(it.model.windowId)
                        x: it.width / 2 - 4
                        y: it.height + 5 - 2
                        width: 8
                        height: 4
                        opacity: it.chosen ? 1 : 0.8
                        onPaint: {
                            const c = getContext("2d");
                            c.reset();
                            c.fillStyle = tabBox.osdFg;
                            c.beginPath();
                            c.moveTo(0, 0);
                            c.lineTo(8, 0);
                            c.lineTo(4, 4);
                            c.closePath();
                            c.fill();
                        }
                    }
                    MouseArea {
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        // the pointer over an icon chooses it (AppSwitcher._onItemMotion)
                        onPositionChanged: if (!it.chosen) tabBox.currentIndex = it.index
                        onClicked: tabBox.model.activate(it.index)
                    }
                }
            }

            Keys.onPressed: (event) => {
                if (tabBox.n < 1) {
                    return;
                }
                if (event.key === Qt.Key_Left) {
                    tabBox.currentIndex = (tabBox.currentIndex - 1 + tabBox.n) % tabBox.n;
                    event.accepted = true;
                } else if (event.key === Qt.Key_Right) {
                    tabBox.currentIndex = (tabBox.currentIndex + 1) % tabBox.n;
                    event.accepted = true;
                }
            }
        }
    }
}
