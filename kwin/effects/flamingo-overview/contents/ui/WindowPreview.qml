/*
    A window in the overview (gnome-shell 51 js/ui/windowPreview.js;
    Flamingo's parts/wm/windows.plm): the window itself, flown from where it
    is on the desktop into its slot; its program's icon, 64 px, 70 % inside
    the bottom edge; hovered, it grows 5 px each way (WINDOW_ACTIVE_SIZE_INC,
    200 ms) and shows its title in a pill under it and a round close button at
    its top right corner (fading in 200 ms). A click goes to it; carried
    8 px, it turns translucent, shrinks to 256 px at most about the point it
    was taken by and can be let go on another workspace.

    SPDX-License-Identifier: GPL-3.0-or-later
*/

import QtQuick
import QtQuick.Effects
import org.kde.kwin as KWin
import org.kde.kirigami as Kirigami
import "layout.js" as Layout

Item {
    id: preview

    required property var window
    property var sv                 // the ScreenView
    property var desk
    property int cardIndex: 0
    property real deskDelta: 0      // its workspace's distance from the one shown
    property real deskScale: 1
    // Desktop Cube (ScreenView face): the side it is on, how far it comes off
    // it as the cube turns (0 to 1), and whether that side is seen from behind
    property real faceD: 0
    property real faceRank: 0
    property bool under: false
    transform: Matrix4x4 { matrix: preview.sv.face(preview.faceD, preview.sv.explode * preview.faceRank, preview.x, preview.y) }
    property var slot               // { x, y, width, height } in the shown workspace's card
    property bool current: true
    // Static Workspace (or the Immersive Workspace): not laid out; where it
    // is on the whole monitor, scaled into the card (mainline's ui.static)
    property bool isStatic: false
    property var clipRect: null     // the card, where its picture is cut (this view's coordinates)
    property real cornerR: 0        // the card's corners: a whole one's picture is rounded with them
    property Item backItem: null    // its card's wallpaper (ScreenView cardBack): the glass's backdrop
    // (a fullscreen window fills the card: it is the whole monitor, as the card is)
    readonly property bool whole: isStatic && window.fullScreen

    // on a monitor that goes on showing its desktop while the overview is on
    // another (ScreenView here): its corners round as they are there (15 px;
    // a picture has not got what Flamingo Glass's shader cuts)
    readonly property bool deskRound: !sv.here && !window.fullScreen && Number(window.maximizeMode || 0) !== 3

    readonly property var th: sv.th
    readonly property bool wanted: Layout.wanted(window)
    readonly property real t: sv.t

    // on the desktop (its workspace a monitor and WORKSPACE_SPACING away per step)
    readonly property real rx: window.x - sv.sx0 + deskDelta * (sv.width + th.wsSpacing)
    readonly property real ry: window.y - sv.sy0
    // in the overview: its slot (worked out in the window picker's card,
    // sv.cw0…), scaled about the card's middle to the card as it is now and
    // to its workspace's own scale; with none (not laid out yet), as it is
    // on the desktop, scaled into its card.
    // A window that goes makes the others glide to their new slots
    // (workspace.js animateAllocation: 200 ms, ease-out-quad), once open:
    // the slot glides, not the place on the screen, so the workspaces
    // sliding and the card shrinking for the app grid carry it at once.
    readonly property bool placed: slot !== undefined && slot !== null
    property bool wasPlaced: false
    onSlotChanged: Qt.callLater(() => { if (preview) preview.wasPlaced = preview.placed; })
    property real gx: placed ? slot.x : 0
    property real gy: placed ? slot.y : 0
    property real gw: placed ? slot.width : 0
    property real gh: placed ? slot.height : 0
    readonly property bool glide: t > 0.999 && placed && wasPlaced
    Behavior on gx { enabled: preview.glide; NumberAnimation { duration: 200; easing.type: Easing.OutQuad } }
    Behavior on gy { enabled: preview.glide; NumberAnimation { duration: 200; easing.type: Easing.OutQuad } }
    Behavior on gw { enabled: preview.glide; NumberAnimation { duration: 200; easing.type: Easing.OutQuad } }
    Behavior on gh { enabled: preview.glide; NumberAnimation { duration: 200; easing.type: Easing.OutQuad } }
    readonly property real ks: sv.cw * deskScale / Math.max(isStatic ? sv.width : sv.areaW, 1)
    // static: the monitor covering the card, centred, as the wallpaper does
    // (ScreenView's card), so each window sits on the wallpaper where it is
    readonly property real kc: Math.max(sv.cw / Math.max(sv.width, 1), sv.ch / Math.max(sv.height, 1)) * deskScale
    readonly property real sx: sv.ccx + deskDelta * sv.step - sv.width * kc / 2
    readonly property real sy: sv.ccy - sv.height * kc / 2
    readonly property real ox: whole ? sv.ccx + deskDelta * sv.step - sv.cw * deskScale / 2
                             : placed ? sv.ccx + deskDelta * sv.step + (gx - sv.ccx) * sv.fit * deskScale
                             : isStatic ? sx + (window.x - sv.sx0) * kc
                             : sv.ccx + deskDelta * sv.step - sv.cw * deskScale / 2 + (window.x - sv.sx0 - sv.dashW) * ks
    readonly property real oy: whole ? sv.ccy - sv.ch * deskScale / 2
                             : placed ? sv.ccy + (gy - sv.ccy0) * sv.fit * deskScale
                             : isStatic ? sy + (window.y - sv.sy0) * kc
                             : sv.ccy - sv.ch * deskScale / 2 + (window.y - sv.sy0 - sv.topY) * ks
    readonly property real ow: whole ? sv.cw * deskScale : placed ? gw * sv.fit * deskScale : window.width * (isStatic ? kc : ks)
    readonly property real oh: whole ? sv.ch * deskScale : placed ? gh * sv.fit * deskScale : window.height * (isStatic ? kc : ks)

    // carried
    property bool carried: false
    property real dragX: 0
    property real dragY: 0
    property real grabX: 0
    property real grabY: 0
    property real dnd: carried ? 1 : 0
    Behavior on dnd { NumberAnimation { duration: 250; easing.type: Easing.OutQuad } }    // SCALE_ANIMATION_TIME / SNAP_BACK_ANIMATION_TIME
    readonly property real dndScale: 1 + (Math.min(1, 256 / Math.max(width, height, 1)) - 1) * dnd

    x: sv.mix(rx, ox, t) + dragX
    y: sv.mix(ry, oy, t) + dragY
    // (hovered, over its neighbours: its close button and title with it)
    z: carried ? 100000 : (hov > 0.01 ? 50000 : under ? -window.stackingOrder : window.stackingOrder)
    width: Math.max(sv.mix(window.width, ow, t), 1)
    height: Math.max(sv.mix(window.height, oh, t), 1)
    visible: wanted
    opacity: 1 + (100 / 255 - 1) * dnd                                                    // DRAGGING_WINDOW_OPACITY

    readonly property bool hovered: (area.containsMouse || closeArea.containsMouse) && !carried && t > 0.999 && current && sv.at < 0.01
    property real hov: hovered ? 1 : 0
    Behavior on hov { NumberAnimation { duration: preview.th.overlayTime; easing.type: Easing.OutQuad } }

    Item {
        id: body
        anchors.fill: parent
        transform: [
            Scale {
                origin.x: preview.width / 2
                origin.y: preview.height / 2
                xScale: 1 + preview.hov * 10 / Math.max(preview.width, preview.height, 1)
                yScale: xScale
            },
            Scale {
                origin.x: preview.grabX
                origin.y: preview.grabY
                xScale: preview.dndScale
                yScale: preview.dndScale
            }
        ]
        // its picture, cut at the card's edge where it has one
        Item {
            id: cut
            readonly property bool on: preview.clipRect !== null && preview.clipRect !== undefined && !preview.whole && !preview.carried
            x: on ? Math.max(0, preview.clipRect.x - preview.x) : 0
            y: on ? Math.max(0, preview.clipRect.y - preview.y) : 0
            width: on ? Math.max(0, Math.min(preview.width, preview.clipRect.x + preview.clipRect.width - preview.x) - x) : preview.width
            height: on ? Math.max(0, Math.min(preview.height, preview.clipRect.y + preview.clipRect.height - preview.y) - y) : preview.height
            // (a fullscreen window that fills its card, the Immersive
            // Workspace's game: its picture covers the card, cut at its edges,
            // as the wallpaper does; a thumbnail keeps its own shape, so
            // sized to the card it left bars where the shapes differ)
            readonly property real coverK: Math.max(preview.width / Math.max(preview.window.width, 1), preview.height / Math.max(preview.window.height, 1))
            clip: on || preview.whole
            // (rounded as the card is: masked, not covered by rings of the
            // overview's colour, which showed as square corners over the
            // Immersive Workspace's glow)
            layer.enabled: preview.whole && preview.cornerR > 0.5 || preview.deskRound
            layer.effect: MultiEffect {
                maskEnabled: true
                maskSource: roundMask
                maskThresholdMin: 0.5
                maskSpreadAtMin: 1.0
            }
            // Settings › Appearance › Effect (ScreenView glassMode): what
            // Flamingo Glass draws behind the window on the desktop, kept
            // under its picture here: its card's wallpaper behind it, blurred
            // (Liquid Glass less, 45 %, with a faint rim of light), the
            // style's tint over it, cut to the window's corners (15 px at its
            // own size). A program's own window only, not a fullscreen one.
            Item {
                id: glass
                readonly property real tintAmount: preview.sv.glassMode === 2 ? preview.sv.glassTintAmount * 0.66 : preview.sv.glassTintAmount
                readonly property bool on: preview.sv.glassMode > 0 && preview.backItem !== null && !preview.whole
                                           && !preview.window.fullScreen && preview.window.normalWindow
                                           && !preview.window.skipTaskbar && !preview.window.skipSwitcher
                readonly property real k: preview.width / Math.max(preview.window.width, 1)
                x: -cut.x
                y: -cut.y
                width: preview.width
                height: preview.height
                visible: on
                layer.enabled: on
                layer.effect: MultiEffect {
                    maskEnabled: true
                    maskSource: glassMask
                    maskThresholdMin: 0.5
                    maskSpreadAtMin: 1.0
                }
                ShaderEffectSource {
                    id: backdrop
                    anchors.fill: parent
                    visible: false
                    live: !preview.sv.glassStill
                    sourceItem: glass.on ? preview.backItem : null
                    // (where the preview is over its card's wallpaper)
                    sourceRect: {
                        preview.x; preview.y; preview.width; preview.height; preview.sv.t;
                        const b = preview.backItem;
                        if (!glass.on || !b) {
                            return Qt.rect(0, 0, 0, 0);
                        }
                        b.width; b.height;
                        return b.mapFromItem(preview, 0, 0, preview.width, preview.height);
                    }
                }
                MultiEffect {
                    anchors.fill: parent
                    visible: true
                    source: backdrop
                    blurEnabled: true
                    blur: 1
                    blurMax: Math.max(4, Math.round((preview.sv.glassMode === 2 ? 14 : 32) * Math.min(1, glass.k * 1.6)))
                    saturation: 0.3
                    autoPaddingEnabled: false
                }
                Rectangle {
                    anchors.fill: parent
                    color: preview.sv.glassTint
                    opacity: glass.tintAmount
                }
                Rectangle {
                    anchors.fill: parent
                    visible: preview.sv.glassMode === 2
                    color: "transparent"
                    radius: glassMask.radius
                    border.width: 1
                    border.color: Qt.rgba(1, 1, 1, 0.18)
                }
            }
            Rectangle {
                id: glassMask
                width: glass.width
                height: glass.height
                radius: 15 * glass.k
                antialiasing: true
                visible: false
                layer.enabled: true
            }
            KWin.WindowThumbnail {
                x: preview.whole ? (preview.width - width) / 2 : -cut.x
                y: preview.whole ? (preview.height - height) / 2 : -cut.y
                width: preview.whole ? preview.window.width * cut.coverK : preview.width
                height: preview.whole ? preview.window.height * cut.coverK : preview.height
                wId: preview.window.internalId
            }
        }
    }

    Rectangle {
        id: roundMask
        width: cut.width
        height: cut.height
        radius: preview.deskRound ? 15 : preview.cornerR
        antialiasing: true
        visible: false
        layer.enabled: true
    }

    MouseArea {
        id: area
        anchors.fill: parent
        hoverEnabled: true
        acceptedButtons: Qt.LeftButton | Qt.MiddleButton
        // (under the app grid the workspace is one small card: a press on it is the card's)
        // (on the Desktop Cube's other sides, the side's: it turns to it)
        enabled: preview.t > 0.5 && preview.sv.at < 0.5 && (preview.current || !preview.sv.cube)
        property real px: 0
        property real py: 0
        // the Immersive Workspace's game fills its card, so it leaves no
        // empty spot to turn the Desktop Cube from: a drag on it turns the
        // cube as the card's would (the owner's, 2026-12-21); a click still
        // opens it
        readonly property bool turns: preview.sv.immersive(preview.desk)
        property bool turned: false
        onPressed: (mouse) => {
            if (turns) {
                turned = false;
                preview.sv.turnPress(preview.sv.pointerHere());
            }
            const p = mapToItem(preview.sv, mouse.x, mouse.y);
            px = p.x;
            py = p.y;
            preview.grabX = mouse.x;
            preview.grabY = mouse.y;
        }
        onPositionChanged: (mouse) => {
            if (!(pressedButtons & Qt.LeftButton)) {
                return;
            }
            // (the Immersive Workspace's game is never carried off: a press
            // on it only opens it, the owner's, 2026-12-18; a drag turns the cube)
            if (turns) {
                preview.sv.turnMove(preview.sv.pointerHere());
                return;
            }
            const p = mapToItem(preview.sv, mouse.x, mouse.y);
            if (!preview.carried && Math.abs(p.x - px) + Math.abs(p.y - py) > 8) {         // the drag threshold
                preview.carried = true;
                preview.sv.dragCard = preview.cardIndex;
            }
            if (preview.carried) {
                preview.dragX = p.x - px;
                preview.dragY = p.y - py;
            }
        }
        onReleased: (mouse) => {
            if (turns && (mouse.button & Qt.LeftButton)) {
                turned = preview.sv.turnEnd();
                if (turned) {
                    return;
                }
            }
            if (preview.carried) {
                const p = mapToItem(preview.sv, mouse.x, mouse.y);
                preview.carried = false;
                preview.dragX = 0;
                preview.dragY = 0;
                preview.sv.dragCard = -1;
                preview.sv.drop(preview.window, p);
            } else if (mouse.button === Qt.MiddleButton) {
                preview.window.closeWindow();
            } else if (!preview.current) {
                preview.sv.go(preview.cardIndex);
            } else {
                preview.sv.activate(preview.window);
            }
        }
        onCanceled: {
            if (turns) {
                preview.sv.turnEnd();
            }
            preview.carried = false;
            preview.dragX = 0;
            preview.dragY = 0;
            preview.sv.dragCard = -1;
        }
    }

    // ---- its chrome, at its own size whatever the preview's scale
    Item {
        anchors.fill: parent
        // (the search's results over it: its icon and title go, as mainline's)
        opacity: preview.t * (1 - preview.dnd) * (1 - preview.sv.at) * (1 - preview.sv.fx.sr)
        visible: opacity > 0.01

        Kirigami.Icon {
            x: Math.round(parent.width / 2 - width / 2)
            y: Math.round(parent.height - height * 0.7)
            width: preview.th.icon
            height: preview.th.icon
            source: preview.window.icon
        }

        // the title: a pill that hugs it, up to the preview's width
        Rectangle {
            id: pill
            opacity: preview.hov
            visible: opacity > 0.01 && preview.window.caption.length > 0
            width: Math.min(caption.implicitWidth, Math.max(parent.width - 2 * preview.th.padding * 2, 20)) + 2 * preview.th.padding * 2
            height: 30
            radius: 15
            x: Math.round(parent.width / 2 - width / 2)
            y: Math.round(parent.height + preview.th.icon * 0.3 + 6)
            color: Qt.rgba(0, 0, 0, 0.9)
            border.width: 1
            border.color: Qt.rgba(1, 1, 1, 0.1)
            Text {
                id: caption
                anchors.centerIn: parent
                width: Math.min(implicitWidth, pill.width - 2 * preview.th.padding * 2 + 4)
                text: preview.window.caption
                elide: Text.ElideRight
                color: "#ffffff"
                font.family: preview.th.font
                font.pixelSize: Math.round(preview.th.fontBase)
            }
        }

        // .window-close: 32 px and a 2 px border, a 24 px ×
        Rectangle {
            id: closeButton
            opacity: preview.hov
            visible: opacity > 0.01 && preview.window.closeable
            width: 36
            height: 36
            radius: 18
            x: parent.width - 18
            y: -18
            color: closeArea.containsMouse ? preview.th.closeHover : preview.th.closeBg
            Rectangle { anchors.centerIn: parent; width: 14; height: 2; radius: 1; rotation: 45; color: preview.th.systemFg }
            Rectangle { anchors.centerIn: parent; width: 14; height: 2; radius: 1; rotation: -45; color: preview.th.systemFg }
            MouseArea {
                id: closeArea
                anchors.fill: parent
                hoverEnabled: true
                enabled: preview.hov > 0.5
                onClicked: preview.window.closeWindow()
            }
        }
    }
}
