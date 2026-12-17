// Flamingo's lock screen for Plasma (kscreenlocker_greet), as parts/lock/lock.plm
// draws it under Flamingo Desktop (gnome-shell 51.1: js/ui/unlockDialog.js,
// js/gdm/authPrompt.js; widgets/_login-lock.scss):
//   the wallpaper blurred and darkened (Style.qml's picture, made by
//   tools/plasma-lock.py: BLUR_RADIUS 90, BLUR_BRIGHTNESS 0.65), or a plain
//   dark background (Appearance › Lock Screen › Use Wallpaper off);
//   the clock: the time (72 pt, 800), the date (20 pt, 400), 2em apart, and
//   after 4 s of nothing the hint "Click or press a key" (300 ms);
//   a click or a key crossfades to the prompt (300 ms): the clock shrinks to
//   0.3 and rises 200 px, the prompt grows from 0.3 and comes up 200 px; the
//   prompt: the avatar (160 px), the name (20 pt), the entry (fg at 10 %,
//   radius 12, a 2 px ring at 40 %), "Password", the next arrow or a
//   spinner, and under it the message; a shake when the password is wrong.
//   Escape, or two minutes untouched, goes back to the clock.
// Not here (lock.plm has them): the system indicators and Quick Settings,
// the notifications' summary. Here and not there: what is playing, Quick
// Settings' media card (MediaCard.qml).
//
// `auth` is kscreenlocker's authenticator (PamAuthenticators): it is passed
// in, so kwin/tests/lockscreen.qml can stand in for it.
import QtQuick
import QtQuick.Effects

Item {
    id: ui
    required property var auth
    property string userName: ""
    property string userImage: ""
    property QtObject style: Style {}

    readonly property real em: 14.667            // 11 pt at 96 dpi
    readonly property real pad: 6                // $base_padding
    readonly property real mar: 4                // $base_margin
    readonly property color fg: style.fg
    readonly property string family: style.family

    // state
    property bool prompt: false
    property bool hint: false
    property bool busy: false
    property bool fail: false
    property string pending: ""
    property real p: prompt ? 1 : 0
    Behavior on p { NumberAnimation { duration: 300; easing.type: Easing.OutQuad } }

    function showPrompt() {
        if (!prompt) {
            prompt = true
            hint = false
            auth.startAuthenticating()
        }
        entry.forceActiveFocus()
    }
    function backToClock() {
        prompt = false
        fail = false
        entry.text = ""
        hintTimer.restart()
        ui.forceActiveFocus()
    }
    function submit() {
        if (busy || entry.text.length === 0)
            return
        busy = true
        fail = false
        if (auth.pamTimeout === true)
            pending = entry.text
        else
            auth.respond(entry.text)
        entry.text = ""
    }

    Connections {
        target: ui.auth
        function onFailed(kind) {
            if (kind !== 0)                 // (a fingerprint or a smart card)
                return
            ui.busy = false
            ui.fail = true
            entry.text = ""
            shake.restart()
            ui.auth.startAuthenticating()
        }
        function onSucceeded() {
            ui.auth.stopAuthenticating()
            Qt.quit()
        }
        function onPromptForSecretChanged() {
            if (ui.pending.length > 0) {
                ui.auth.respond(ui.pending)
                ui.pending = ""
            }
        }
    }

    // ---- the background
    Rectangle { anchors.fill: parent; color: "#000000" }
    Image {
        anchors.fill: parent
        visible: ui.style.useWall && ui.style.picture !== ""
        source: ui.style.picture === "" ? "" : "file://" + ui.style.picture
        fillMode: Image.PreserveAspectCrop
        asynchronous: false
        cache: false
    }
    Rectangle { anchors.fill: parent; visible: !ui.style.useWall || ui.style.picture === ""; color: ui.style.bg }

    // ---- the clock
    property date now: new Date()
    Timer { interval: 1000; running: true; repeat: true; triggeredOnStart: true; onTriggered: ui.now = new Date() }
    readonly property real clkTime: 96            // 72 pt
    readonly property real clkDate: 26.67         // title_1: 20 pt
    readonly property real clkH: clkTime * 1.2 + 2 * em + clkDate * 1.25 + 2 * em + em * 1.25 + 2 * pad
    readonly property real prW: Math.round(25 * 1.2 * em)
    readonly property real prH: 550
    readonly property real stH: clkH + (prH - clkH) * p
    readonly property real stY: Math.round(height / 2 - stH / 2 + 50 * p)

    Item {
        id: clock
        width: ui.width; height: ui.clkH
        y: ui.stY - 200 * ui.p
        visible: ui.p < 0.999
        opacity: 1 - ui.p
        scale: 0.3 + 0.7 * (1 - ui.p)
        transformOrigin: Item.Center
        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            y: 0
            // (12 hours: "12:20 AM", as mainline's lock screen, logic/lock.luau;
            // Qt's "h" without "AP" is still 0 to 23)
            text: ui.style.h24 ? Qt.formatDateTime(ui.now, "HH:mm")
                : ((ui.now.getHours() % 12) || 12) + ":" + ("0" + ui.now.getMinutes()).slice(-2) + (ui.now.getHours() < 12 ? " AM" : " PM")
            font.family: ui.family; font.pixelSize: Math.round(ui.clkTime); font.weight: 800
            color: ui.fg
        }
        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            y: ui.clkTime * 1.2 + 2 * ui.em
            text: Qt.formatDate(ui.now, "dddd MMMM d")
            font.family: ui.family; font.pixelSize: Math.round(ui.clkDate); font.weight: 400
            color: ui.fg
        }
        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            y: ui.clkTime * 1.2 + 2 * ui.em + ui.clkDate * 1.25 + 2 * ui.em + ui.pad
            text: "Click or press a key"
            font.family: ui.family; font.pixelSize: Math.round(ui.em); font.weight: 700
            color: ui.fg
            opacity: ui.hint && !ui.prompt ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: 300 } }
        }
    }
    Timer { id: hintTimer; interval: 4000; running: true; onTriggered: ui.hint = true }

    // ---- what is playing: Quick Settings' media card (MediaCard.qml), under
    // the clock, going with it when the prompt comes up; none with
    // Appearance › Advanced Layout › Media Player off (Style.qml's
    // mediaPlayer). Loaded apart, so that a Plasma without its MPRIS module
    // still has this lock screen, only without the card
    readonly property var mediaCard: media.item    // (kwin/tests/lockscreen.qml)
    Loader {
        id: media
        active: ui.style.mediaPlayer !== false
        source: "MediaCard.qml"
        x: Math.round(ui.width / 2 - width / 2)
        y: Math.round(clock.y + ui.clkH + 2 * ui.em)
        visible: ui.p < 0.999 && status === Loader.Ready
        opacity: 1 - ui.p
        onLoaded: {
            item.fg = Qt.binding(() => ui.fg)
            item.accent = Qt.binding(() => ui.style.accent)
            item.without = ui.style.mediaExclude || []
            item.family = Qt.binding(() => ui.family)
            item.em = ui.em
        }
    }

    // ---- the prompt
    readonly property real av: 160
    readonly property real nameH: Math.round(26.67 * 1.25)
    readonly property real rowY: av + pad * 4 + nameH + Math.round(0.75 * 26.67) + pad * 1.5
    readonly property real rowH: 4 * em
    readonly property real entW: prW - 2 * 40 - 10 * mar
    readonly property real entH: rowH - em

    Item {
        id: promptBox
        width: ui.prW; height: ui.prH
        x: ui.width / 2 - width / 2
        y: ui.stY + 200 * (1 - ui.p)
        visible: ui.p > 0.001
        opacity: ui.p
        scale: 0.3 + 0.7 * ui.p
        transformOrigin: Item.Center

        // the avatar: the user's picture in a circle, else the symbolic one
        Rectangle {
            id: avatarBg
            width: ui.av; height: ui.av; radius: ui.av / 2
            anchors.horizontalCenter: parent.horizontalCenter
            color: Qt.rgba(ui.fg.r, ui.fg.g, ui.fg.b, 0.13)
            clip: true
            Image {
                anchors.centerIn: parent
                width: 100; height: 100
                visible: face.status !== Image.Ready
                source: "icons/avatar-default-symbolic.svg"
                sourceSize: Qt.size(100, 100)
            }
        }
        Image {
            id: face
            width: ui.av; height: ui.av
            visible: false
            // (kscreenlocker's own picture, else the account's from Style.qml:
            // kscreenlocker's misses AccountsService's stock avatars; each
            // part of the path encoded, as Plasma's own lock screen does)
            readonly property string path: ui.userImage !== "" ? ui.userImage : (ui.style.face || "")
            source: path === "" ? "" : "file://" + path.split("/").map(encodeURIComponent).join("/")
            sourceSize: Qt.size(ui.av, ui.av)
            fillMode: Image.PreserveAspectCrop
        }
        Item {
            id: mask
            width: ui.av; height: ui.av
            visible: false
            layer.enabled: true
            Rectangle { anchors.fill: parent; radius: ui.av / 2; color: "black" }
        }
        Image {
            // (the picture already cut to a circle, tools/plasma-lock.py: a
            // plain image, which comes back after the computer slept)
            id: faceRound
            width: ui.av; height: ui.av
            anchors.horizontalCenter: parent.horizontalCenter
            readonly property string path: ui.style.faceRound || ""
            source: path === "" ? "" : "file://" + path.split("/").map(encodeURIComponent).join("/")
            sourceSize: Qt.size(ui.av, ui.av)
            fillMode: Image.PreserveAspectFit
            smooth: true
            visible: status === Image.Ready
        }
        MultiEffect {
            // (the picture cut to the circle, where there is no round copy)
            width: ui.av; height: ui.av
            anchors.horizontalCenter: parent.horizontalCenter
            visible: face.status === Image.Ready && faceRound.status !== Image.Ready
            source: face
            maskEnabled: true
            maskSource: mask
        }
        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            y: ui.av + ui.pad * 4
            width: ui.prW
            horizontalAlignment: Text.AlignHCenter
            elide: Text.ElideRight
            text: ui.userName
            font.family: ui.family; font.pixelSize: 27; font.weight: 400
            color: ui.fg
        }

        // the entry and its next button (or the spinner)
        Item {
            id: row
            y: ui.rowY + 0.5 * ui.em
            x: (ui.prW - ui.entW) / 2
            width: ui.entW; height: ui.entH
            transform: Translate { id: shakeX; x: 0 }
            Rectangle {
                anchors.fill: parent
                radius: 12
                color: Qt.rgba(ui.fg.r, ui.fg.g, ui.fg.b, 0.1)
                border.width: entry.activeFocus ? 2 : 0
                border.color: Qt.rgba(ui.fg.r, ui.fg.g, ui.fg.b, 0.4)
            }
            TextInput {
                id: entry
                x: ui.pad * 1.5
                width: parent.width - ui.pad * 1.5 - 2.5 * ui.em
                anchors.verticalCenter: parent.verticalCenter
                echoMode: TextInput.Password
                passwordCharacter: "●"
                font.family: ui.family; font.pixelSize: Math.round(ui.em)
                color: ui.fg
                selectionColor: ui.style.accent
                clip: true
                enabled: ui.prompt && !ui.busy
                onAccepted: ui.submit()
                Keys.onEscapePressed: ui.backToClock()
                onTextChanged: idle.restart()
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    visible: entry.text.length === 0
                    text: "Password"
                    font: entry.font
                    color: ui.fg
                    opacity: 0.6
                }
            }
            Image {
                id: nextIcon
                width: 16; height: 16
                x: parent.width - 0.5 * ui.em - 16
                anchors.verticalCenter: parent.verticalCenter
                source: "icons/go-next-symbolic.svg"
                sourceSize: Qt.size(16, 16)
                visible: !ui.busy
                MouseArea { anchors.fill: parent; anchors.margins: -ui.pad; cursorShape: Qt.PointingHandCursor; onClicked: ui.submit() }
            }
            Item {
                width: 16; height: 16
                x: nextIcon.x
                anchors.verticalCenter: parent.verticalCenter
                visible: ui.busy
                Rectangle {
                    anchors.fill: parent; radius: 8; color: "transparent"
                    border.width: 2; border.color: ui.fg; opacity: 0.25
                }
                Rectangle { width: 4; height: 4; radius: 2; color: ui.fg; x: 6; y: 0 }
                RotationAnimation on rotation { from: 0; to: 360; duration: 1000; loops: Animation.Infinite; running: ui.busy }
            }
            SequentialAnimation {
                id: shake
                NumberAnimation { target: shakeX; property: "x"; to: -6; duration: 65; easing.type: Easing.OutQuad }
                NumberAnimation { target: shakeX; property: "x"; to: 6; duration: 65; easing.type: Easing.InOutQuad }
                NumberAnimation { target: shakeX; property: "x"; to: -6; duration: 65; easing.type: Easing.InOutQuad }
                NumberAnimation { target: shakeX; property: "x"; to: 0; duration: 65; easing.type: Easing.InQuad }
            }
        }
        Text {
            y: ui.rowY + ui.rowH + ui.pad * 1.5 + 2 * ui.em
            width: ui.prW
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.WordWrap
            text: "Sorry, that didn’t work. Please try again."
            font.family: ui.family; font.pixelSize: Math.round(ui.em)
            color: ui.fg
            opacity: ui.fail ? 0.9 : 0
            Behavior on opacity { NumberAnimation { duration: 200 } }
        }
    }

    // while the prompt is up, kscreenlocker's authenticator is kept asked
    // (its own lock screen does the same, once a second)
    Timer {
        interval: 1000; repeat: true
        running: ui.prompt && !(ui.auth.unlocked === true)
        onTriggered: ui.auth.startAuthenticating()
    }
    // two minutes untouched: back to the clock (IDLE_TIMEOUT)
    Timer { id: idle; interval: 120000; running: ui.prompt && !ui.busy; onTriggered: ui.backToClock() }

    MouseArea {
        anchors.fill: parent
        z: -1
        hoverEnabled: false
        onClicked: ui.showPrompt()
    }
    focus: true
    Keys.onPressed: event => {
        if (event.key === Qt.Key_Escape) {
            if (ui.prompt) ui.backToClock()
            event.accepted = true
            return
        }
        if (!ui.prompt) {
            ui.showPrompt()
            // (the key that lifted the clock is typed in the entry, as GNOME's)
            if (event.text.length > 0 && event.text.charCodeAt(0) >= 32)
                entry.text += event.text
            event.accepted = true
        }
    }

    // Appearance › Lock Screen › Primary Monitor Only (settings.conf
    // lock_primary, Style.qml's primaryOnly): kscreenlocker shows this file
    // on every monitor; on all but the primary one it is dark and a press there goes
    // nowhere, as mainline's (parts/lock/lock.plm). The keys still reach the
    // prompt. Style.qml names the primary one (tools/plasma-lock.py asks
    // KWin): Qt's first screen, taken for it until 2026-12-16, is the first
    // plugged in; it stands in when that monitor is not there.
    readonly property string primaryName: {
        var all = Qt.application.screens
        for (var i = 0; i < all.length; i++)
            if (style.primary && all[i].name === style.primary)
                return style.primary
        return all.length > 0 ? all[0].name : ""
    }
    readonly property bool darkHere: (style.primaryOnly || false) && Qt.application.screens.length > 1
                                     && Screen.name !== "" && Screen.name !== ui.primaryName
    Rectangle {
        anchors.fill: parent
        z: 1000
        visible: ui.darkHere
        color: "black"
        MouseArea { anchors.fill: parent; acceptedButtons: Qt.AllButtons }
    }
}
