/*
    Flamingo Plasma's window previews (Settings › Appearance › Advanced
    Layout Settings › Window Previews; Dash to Panel's "Show window previews
    on hover"), as Flamingo Desktop draws them (parts/taskbar/previews.plm):
    resting on a taskbar or dock item that has windows shows each of them,
    live and small, with its title, over (or beside) the item. A click on
    one brings it (from another workspace too); its × closes it.

    The shell can't draw KWin's windows, so KWin does, here: a KWin script
    (loaded by tools/lite-windows.py with loadDeclarativeScript, from a copy
    under a new name each time, unloaded when it ends). It asks the helper
    what to show (PreviewsWait: answered when the shell says something new,
    logic/litewin.luau `previews {…}`), and tells it where the pointer is
    (PreviewsHover "1" / "0"; "done" after a click), which the shell needs to
    keep them up while the pointer crosses to them and to let them go 300 ms
    after it leaves both (parts/lite/dock.plm).

    Resting on a preview reveals its window (Dash to Panel's window peeking,
    Plasma's taskbar tooltips): KWin's Highlight Window effect fades the
    other programs' windows out and this one in, minimized or not, the
    shell's own surfaces left as they are (PreviewsPeek: the
    helper calls the effect, since a DBusCall from here can only send a
    list as `av` and the effect takes `as`).

    What the shell says: show, ids (KWin's internalId of each window, in
    order), x, y (the item's middle on its edge, in the first monitor's
    logical pixels), side (0 above the item, 1 beside a left dock, 2 below
    a top taskbar), pal (its colours: menu, menu_fg, menu_border,
    menu_shadow, accent), font.

    Sizes: previews.plm's (hp.tw 200, hp.th 112, shell.padding 6, the title
    font.base × 1.4, radius shell.radius × 1.5 + padding, shadow 0 2 8); the
    app's icon left of the title, 16 px (Dash to Panel's).

    SPDX-License-Identifier: GPL-3.0-or-later
*/

import QtQuick
import QtQuick.Window
import org.kde.kwin as KWin
import org.kde.kirigami as Kirigami

Item {
    id: root

    property var st: ({ show: false, ids: [] })
    property int seq: 0
    readonly property bool debug: false             // (kwin/tests/transition.sh turns it on)
    readonly property var pal: st.pal || ({})
    readonly property real pad: 6                   // shell.padding
    readonly property real tw: 200                  // hp.tw
    readonly property real th: 112                  // hp.th
    readonly property real lh: Math.round(14.667 * 1.4)
    readonly property real fontBase: 14.667         // font.base: 11 pt at 96 dpi
    readonly property real margin: 4                // shell.margin

    function windowOf(id) {
        // (a declarative script's Workspace has no windowList(): stackingOrder)
        const l = KWin.Workspace.stackingOrder;
        for (let i = 0; i < l.length; i++) {
            if (String(l[i].internalId) === id) {
                return l[i];
            }
        }
        return null;
    }
    // the windows themselves, looked up when the shell says something and
    // when one of them closes; worked out by hand, not bound: Workspace's
    // lists are not bindable
    property var wins: []
    function refresh() {
        const out = [];
        const ids = st.ids || [];
        for (let i = 0; i < ids.length; i++) {
            const w = windowOf(String(ids[i]));
            if (w) {
                out.push(w);
            }
        }
        wins = out;
    }
    onStChanged: {
        refresh();
        if (st.show !== true) {
            peek("", true);
        }
    }
    Connections {
        target: KWin.Workspace
        // (one of those shown closed: it leaves)
        function onWindowRemoved(w) {
            if (w && (root.st.ids || []).indexOf(String(w.internalId)) !== -1) {
                root.refresh();
            }
        }
    }

    function hover(v) {
        hoverCall.arguments = [v];
        hoverCall.call();
    }

    // Revealing the window under the pointer: its id, "" for none. Asked
    // 150 ms after the pointer settles on a preview, so crossing the row
    // does not flash every window; let go at once.
    property string peekWanted: ""
    property string peekSent: ""
    function peek(id, now) {
        peekWanted = id;
        if (now || id === "") {
            peekTimer.stop();
            sendPeek();
        } else {
            peekTimer.restart();
        }
    }
    function sendPeek() {
        if (peekWanted === peekSent) {
            return;
        }
        peekSent = peekWanted;
        let ids = "";
        if (peekWanted !== "") {
            // The effect fades every normal window but those it is given,
            // and to KWin the shell's own surfaces (the wallpaper, the bar,
            // the dock: layer-shell windows of resource class "pleamar") and
            // these previews are normal windows: given too, they stay as
            // they are, and only the programs' windows fade. (Without them
            // the whole desktop went black: 2026-12-14)
            const l = KWin.Workspace.stackingOrder;
            ids = peekWanted;
            for (let i = 0; i < l.length; i++) {
                if (String(l[i].resourceClass) === "pleamar" || String(l[i].caption) === pop.title) {
                    ids += " " + String(l[i].internalId);
                }
            }
        }
        peekCall.arguments = [ids];
        peekCall.call();
    }
    Timer {
        id: peekTimer
        interval: 150
        onTriggered: root.sendPeek()
    }
    KWin.DBusCall {
        id: peekCall
        service: "org.flamingo.Lite"
        path: "/Lite"
        dbusInterface: "org.flamingo.Lite"
        method: "PreviewsPeek"
    }

    KWin.DBusCall {
        id: waitCall
        service: "org.flamingo.Lite"
        path: "/Lite"
        dbusInterface: "org.flamingo.Lite"
        method: "PreviewsWait"
        arguments: [String(root.seq)]
        onFinished: (returnValue) => {
            const s = String(returnValue[0] || "");
            const i = s.indexOf(" ");
            try {
                root.seq = parseInt(s.slice(0, i));
                root.st = JSON.parse(s.slice(i + 1));
            } catch (e) {
                root.st = { show: false, ids: [] };
            }
            if (root.debug) {
                console.log("flamingo-previews:", root.seq, JSON.stringify(root.st), root.wins.length, pop.want, pop.visible, pop.x, pop.y, pop.width, pop.height);
                debugLater.restart();
            }
            waitCall.arguments = [String(root.seq)];
            waitCall.call();
        }
        onFailed: retry.restart()
    }
    // (no helper yet, or it ended: asked again in a moment)
    Timer {
        id: retry
        interval: 2000
        onTriggered: {
            waitCall.arguments = [String(root.seq)];
            waitCall.call();
        }
    }
    Component.onCompleted: waitCall.call()
    Timer {
        id: debugLater
        interval: 600
        onTriggered: console.log("flamingo-previews: later", pop.want, pop.visible, pop.x, pop.y)
    }

    KWin.DBusCall {
        id: hoverCall
        service: "org.flamingo.Lite"
        path: "/Lite"
        dbusInterface: "org.flamingo.Lite"
        method: "PreviewsHover"
    }

    Window {
        id: pop
        // (the primary monitor: the shell's bar is on it)
        readonly property var screen0: {
            const order = KWin.Workspace.screenOrder || [];
            const first = order.length > 0 ? order[0] : KWin.Workspace.screens[0];
            return first ? first.geometry : Qt.rect(0, 0, 1920, 1080);
        }
        readonly property int n: Math.max(root.wins.length, 1)
        // (room for the shadow all round: 0 2 8)
        readonly property real sh: 12
        readonly property real bw: n * root.tw + (n - 1) * root.pad + 2 * root.pad
        readonly property real bh: root.pad + root.lh + root.pad / 2 + root.th + root.pad
        readonly property real ax: screen0.x + (root.st.x || 0)
        readonly property real ay: screen0.y + (root.st.y || 0)
        readonly property real boxX: root.st.side === 1 ? ax + root.margin * 2
                                   : Math.max(screen0.x + 4, Math.min(Math.round(ax - bw / 2), screen0.x + screen0.width - 4 - bw))
        readonly property real boxY: root.st.side === 1 ? Math.max(screen0.y + 4, Math.min(Math.round(ay - bh / 2), screen0.y + screen0.height - 4 - bh))
                                   : root.st.side === 2 ? ay + root.margin * 2 : ay - root.margin * 2 - bh
        x: boxX - sh
        y: boxY - sh
        width: bw + 2 * sh
        height: bh + 2 * sh
        flags: Qt.FramelessWindowHint | Qt.BypassWindowManagerHint | Qt.WindowDoesNotAcceptFocus
        // (how tools/lite-windows.py's watcher knows it is not a program's)
        title: "Flamingo Window Previews"
        color: "transparent"
        // (shown and hidden by hand: a binding on an internal window's
        // visible was not followed)
        readonly property bool want: root.st.show === true && root.wins.length > 0
        onWantChanged: want ? show() : hide()
        onVisibleChanged: if (!visible) { root.hover("0"); root.peek("", true); }

        // fading in and out, 150 ms (hp.t ~150ms)
        Item {
            id: body
            anchors.fill: parent
            opacity: pop.visible ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: 150 } }

            // the shadow (0 2 8, black at menu_shadow)
            Repeater {
                model: 4
                Rectangle {
                    x: pop.sh - index * 2; y: pop.sh + 2 - index * 2
                    width: pop.bw + index * 4; height: pop.bh + index * 4
                    radius: 8 * 1.5 + root.pad + index * 2
                    color: "black"
                    opacity: (root.pal.menu_shadow !== undefined ? root.pal.menu_shadow : 0.2) / (index + 1.5)
                }
            }
            Rectangle {
                x: pop.sh; y: pop.sh
                width: pop.bw; height: pop.bh
                radius: 8 * 1.5 + root.pad
                color: root.pal.menu || "#36363a"
                border.width: 1
                border.color: root.pal.menu_border || "#424247"
            }
            HoverHandler {
                onHoveredChanged: root.hover(hovered ? "1" : "0")
            }
            Row {
                x: pop.sh + root.pad; y: pop.sh + root.pad
                spacing: root.pad
                Repeater {
                    model: root.wins
                    delegate: Item {
                        id: cell
                        required property var modelData
                        readonly property var w: modelData
                        width: root.tw; height: pop.bh - 2 * root.pad
                        // the pointer on it (or on its close button)
                        readonly property bool hot: cellMouse.containsMouse || closeMouse.containsMouse
                        onHotChanged: {
                            if (hot) {
                                root.peek(String(cell.w.internalId), false);
                            } else if (root.peekWanted === String(cell.w.internalId)) {
                                root.peek("", true);
                            }
                        }
                        Rectangle {
                            x: -root.pad / 2; y: -root.pad / 2
                            width: root.tw + root.pad; height: pop.bh - root.pad
                            radius: 8 * 1.5
                            color: root.pal.menu_fg || "#ffffff"
                            opacity: (cellMouse.containsMouse ? 0.08 : 0) + (cellMouse.pressed ? 0.06 : 0)
                                     + (KWin.Workspace.activeWindow === cell.w ? 0.06 : 0)
                        }
                        MouseArea {
                            id: cellMouse
                            x: -root.pad / 2; y: -root.pad / 2
                            width: root.tw + root.pad; height: pop.bh - root.pad
                            hoverEnabled: true
                            onClicked: {
                                root.peek("", true);
                                const w = cell.w;
                                // (the workspace its own monitor shows: they
                                // may differ, KWin's PerOutputVirtualDesktops)
                                if (!w.onAllDesktops && w.desktops && w.desktops.length > 0
                                    && w.desktops.indexOf(KWin.Workspace.currentDesktopForScreen(w.output)) === -1) {
                                    KWin.Workspace.setCurrentDesktopForScreen(w.desktops[0], w.output);
                                }
                                w.minimized = false;
                                KWin.Workspace.activeWindow = w;
                                root.st = { show: false, ids: [] };
                                root.hover("done");
                            }
                        }
                        // the app's icon and the title, centred together, clear
                        // of the close button on both sides
                        Row {
                            id: head
                            readonly property real room: root.tw - 56
                            x: 28 + Math.round((room - width) / 2)
                            height: root.lh
                            spacing: 6
                            Kirigami.Icon {
                                anchors.verticalCenter: parent.verticalCenter
                                width: 16; height: 16
                                source: cell.w.icon
                            }
                            Text {
                                width: Math.min(implicitWidth, head.room - 16 - head.spacing)
                                height: root.lh
                                verticalAlignment: Text.AlignVCenter
                                elide: Text.ElideRight
                                text: cell.w.caption
                                color: root.pal.menu_fg || "#ffffff"
                                font.family: root.st.font || "Adwaita Sans"
                                font.pixelSize: root.fontBase
                            }
                        }
                        // the window, live, fitted into its room
                        Item {
                            y: root.lh + root.pad / 2
                            width: root.tw; height: root.th
                            readonly property real k: Math.min(root.tw / Math.max(cell.w.width, 1), root.th / Math.max(cell.w.height, 1))
                            KWin.WindowThumbnail {
                                wId: cell.w.internalId
                                width: cell.w.width * parent.k
                                height: cell.w.height * parent.k
                                anchors.centerIn: parent
                            }
                        }
                        // its close button (.window-close: a 22 px circle), shown while hovered
                        Rectangle {
                            x: root.tw - 10 - 11; y: root.lh / 2 - 11
                            width: 22; height: 22; radius: 11
                            color: root.pal.menu_fg || "#ffffff"
                            opacity: cellMouse.containsMouse || closeMouse.containsMouse ? (closeMouse.containsMouse ? 0.2 : 0.1) : 0
                        }
                        Text {
                            x: root.tw - 10 - 11; y: root.lh / 2 - 11
                            width: 22; height: 22
                            horizontalAlignment: Text.AlignHCenter
                            verticalAlignment: Text.AlignVCenter
                            text: "×"
                            color: root.pal.menu_fg || "#ffffff"
                            font.pixelSize: 16
                            opacity: cellMouse.containsMouse || closeMouse.containsMouse ? 1 : 0
                        }
                        MouseArea {
                            id: closeMouse
                            x: root.tw - 10 - 11; y: root.lh / 2 - 11
                            width: 22; height: 22
                            hoverEnabled: true
                            onClicked: cell.w.closeWindow()
                        }
                    }
                }
            }
        }
    }
}
