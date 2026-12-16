// Flamingo's login screen: GNOME's (GDM 51: js/gdm/loginDialog.js,
// js/gdm/authPrompt.js, js/ui/userWidget.js; gnome-shell-sass
// widgets/_login-lock.scss) remade for SDDM.
//
//   the top bar     transparent, the clock in the middle (bold), the power
//                   menu at the right (Suspend, Restart, Power Off)
//   the user list   25em wide, centred: each user a 64 px avatar and the name,
//                   bold; "Not listed?" under it (a user name to type)
//   the prompt      the avatar (160 px) and the name over the entry row: the
//                   back button, the password entry (3em, radius 12, the next
//                   arrow inside it); the message 2em under it; a shake when
//                   the password is wrong
//   bottom right    the accessibility button (A11yMenuButton: Large Text and
//                   High Contrast, the two the greeter can do itself) and,
//                   while a user is chosen, Login Options (AuthMenuButton,
//                   cog-wheel: a "Session Type" section, the chosen one checked)
//   bottom centre   the logo, when theme.conf names one
//
// Colours and the wallpaper are the signed-in user's Flamingo ones
// (theme.conf.user, written by tools/greeter-sync.py): the style (dark or
// light), the accent, a palette theme's colours, the wallpaper blurred and
// dimmed as the lock screen shows it. Without it, GDM's own dark look.
//
// Versioned imports: the same file runs on SDDM's Qt 6 greeter and its Qt 5 one.
import QtQuick 2.15
import QtQuick.Window 2.15
import SddmComponents 2.0

Rectangle {
    id: root
    width: 1920
    height: 1080

    // ---- settings (all theme.conf values are text)
    function cfg(k, d) { var v = config[k]; return (v === undefined || v === null || String(v) === "") ? d : String(v) }
    readonly property bool dark: cfg("dark", "true") !== "false"
    readonly property color accent: cfg("accent", "#3584e4")
    // $system_base_color / $system_fg_color (GDM is always dark; Flamingo's light style is honoured)
    readonly property color base: cfg("base", dark ? "#222226" : "#ebebed")
    readonly property color fg: cfg("fg", dark ? "#fafafb" : "#2e2e33")
    readonly property color popBg: cfg("popup", dark ? "#36363a" : "#fafafb")    // $bg_color (menus)
    readonly property color popFg: cfg("popupfg", dark ? "#fafafb" : "#2e2e33")
    readonly property bool h24: cfg("clock24", "false") === "true"
    readonly property string ic: Qt.resolvedUrl(dark ? "icons/white/" : "icons/dark/")
    readonly property string pic: cfg("background", "") === "" ? "" : "file://" + cfg("background", "") + "?" + cfg("stamp", "0")

    // ---- metrics (gnome-shell-sass: 11 pt at 96 dpi; $base_padding 6, $base_margin 4)
    // (Large Text: org.gnome.desktop.interface text-scaling-factor 1.25)
    property bool largeText: false
    property bool highContrast: false
    readonly property real em: 14.667 * (largeText ? 1.25 : 1)
    readonly property real pad: 6
    readonly property real mar: 4
    readonly property real radius: 8                // $base_border_radius
    readonly property real modalRadius: 16          // $modal_radius
    readonly property real dialogW: 25 * em         // $_gdm_dialog_width

    FontLoader { id: sans; source: "fonts/AdwaitaSans-Regular.ttf" }
    readonly property string family: sans.status === FontLoader.Ready ? sans.name : "Adwaita Sans"

    color: base

    // ---- state: -1 the user list, -2 "Not listed?" (a user name), ≥ 0 that user's prompt
    property int sel: -1
    property string typedUser: ""
    property bool busy: false
    property string message: ""
    property bool warn: false
    property int session: sessionModel.lastIndex >= 0 ? sessionModel.lastIndex : 0
    readonly property bool asking: sel !== -1
    readonly property string userName: sel >= 0 ? users.itemName(sel) : typedUser
    readonly property bool askName: sel === -2 && typedUser === ""

    TextConstants { id: tc }

    // ---- Primary Monitor Only (Settings › Appearance › Lock Screen). SDDM
    // shows this file once on each monitor, a window each. The monitor meant
    // is found by its model (its name can be another under X than in the
    // session), then by its name; else SDDM's own primary one.
    readonly property bool only: cfg("primary_only", "false") === "true" && Qt.application.screens.length > 1
    readonly property string chosen: {
        var all = Qt.application.screens, m = cfg("mon_model", ""), s = cfg("mon_serial", ""), n = cfg("mon_name", ""), i
        for (i = 0; i < all.length; i++)
            if (m !== "" && all[i].model === m && (s === "" || all[i].serialNumber === s)) return all[i].name
        for (i = 0; i < all.length; i++)
            if (n !== "" && all[i].name === n) return n
        return ""
    }
    readonly property bool darkHere: only && Screen.name !== "" && (chosen !== "" ? Screen.name !== chosen
                                     : (typeof primaryScreen !== "undefined" && !primaryScreen))
    // SDDM gives the keyboard to its own primary monitor's window: to this
    // one, when the prompt is here
    Timer {
        interval: 300; repeat: true
        running: root.only && !root.darkHere
        triggeredOnStart: true
        onTriggered: if (root.Window.window && !root.Window.active) root.Window.window.requestActivate()
    }
    Rectangle {
        anchors.fill: parent
        z: 1000
        visible: root.darkHere
        color: "black"
        MouseArea { anchors.fill: parent; acceptedButtons: Qt.AllButtons; hoverEnabled: true }
    }

    // ---- the background on every monitor
    Repeater {
        model: screenModel
        Item {
            x: geometry.x; y: geometry.y; width: geometry.width; height: geometry.height
            Rectangle { anchors.fill: parent; color: root.base }
            Image {
                anchors.fill: parent
                source: root.pic
                fillMode: Image.PreserveAspectCrop
                asynchronous: true
                cache: false
                smooth: true
                opacity: status === Image.Ready ? 1 : 0
                Behavior on opacity { NumberAnimation { duration: 250 } }
            }
        }
    }

    // ---- everything else on the primary monitor
    Item {
        id: main
        property rect g: screenModel.geometry(screenModel.primary)
        x: g.x; y: g.y; width: g.width; height: g.height

        // the top bar ($panel_height 2.2em; transparent on the login screen)
        Item {
            id: bar
            width: parent.width
            height: Math.round(root.em * 2.2)
            Text {
                id: clock
                anchors.centerIn: parent
                font.family: root.family; font.pixelSize: root.em; font.weight: Font.Bold
                color: root.fg
                function now() { return Qt.formatDateTime(new Date(), root.h24 ? "MMM d  HH:mm" : "MMM d  h:mm AP") }
                text: now()
                Timer { interval: 1000; running: true; repeat: true; onTriggered: clock.text = clock.now() }
            }
            // the keyboard layout, when there is more than one
            Text {
                anchors.right: powerBtn.left; anchors.rightMargin: root.pad * 2
                anchors.verticalCenter: parent.verticalCenter
                visible: keyboard.layouts.length > 1
                text: visible ? keyboard.layouts[keyboard.currentLayout].shortName : ""
                font.family: root.family; font.pixelSize: root.em; font.weight: Font.Bold
                color: root.fg
            }
            // the system menu: a panel button with the power icon
            Rectangle {
                id: powerBtn
                anchors.right: parent.right; anchors.rightMargin: root.mar
                anchors.verticalCenter: parent.verticalCenter
                width: 16 + 2 * root.pad * 2; height: parent.height - 6; radius: height / 2
                color: Qt.rgba(root.fg.r, root.fg.g, root.fg.b, powerMenu.visible ? 0.22 : (pm.containsMouse ? 0.17 : 0))
                Image { anchors.centerIn: parent; width: 16; height: 16; sourceSize: Qt.size(16, 16); source: root.ic + "system-shutdown-symbolic.svg" }
                MouseArea { id: pm; anchors.fill: parent; hoverEnabled: true; onClicked: powerMenu.visible = !powerMenu.visible }
            }
        }

        // ---- the user list (.login-dialog-user-list-view)
        Item {
            id: listBox
            anchors.fill: parent
            anchors.topMargin: 4 * root.em          // .login-dialog-user-selection-box
            anchors.bottomMargin: 8 * root.em
            opacity: root.asking ? 0 : 1
            visible: opacity > 0
            Behavior on opacity { NumberAnimation { duration: 250 } }

            Column {
                anchors.centerIn: parent
                spacing: root.pad * 2
                ListView {
                    id: users
                    width: root.dialogW
                    height: Math.min(contentHeight, listBox.height - 80)
                    clip: true
                    spacing: root.pad * 2
                    model: userModel
                    focus: !root.asking
                    keyNavigationWraps: true
                    currentIndex: userModel.lastIndex >= 0 ? userModel.lastIndex : 0
                    function itemName(i) { var it = itemAtIndex(i); return it ? it.uname : "" }
                    delegate: Rectangle {
                        id: row
                        property string uname: model.name
                        property string label: model.realName !== "" ? model.realName : model.name
                        property string iconPath: root.faceOf(model.name, model.icon)
                        property bool needsPw: model.needsPassword
                        width: users.width - 2 * root.mar * 2
                        x: root.mar * 2
                        height: 64 + 2 * root.pad * 1.5 + 4
                        radius: root.modalRadius
                        color: Qt.rgba(root.fg.r, root.fg.g, root.fg.b, (ma.pressed ? 0.2 : ((ma.containsMouse || (users.activeFocus && ListView.isCurrentItem)) ? 0.12 : 0.07)) + (root.highContrast ? 0.13 : 0))
                        border.width: root.highContrast ? 1 : 0; border.color: Qt.rgba(root.fg.r, root.fg.g, root.fg.b, 0.5)
                        UserAvatar {
                            id: av
                            x: root.pad * 1.5 + 2; anchors.verticalCenter: parent.verticalCenter
                            size: 64; path: row.iconPath
                        }
                        Text {
                            anchors.left: av.right; anchors.leftMargin: root.pad * 3
                            anchors.right: parent.right; anchors.rightMargin: root.pad * 2
                            anchors.verticalCenter: parent.verticalCenter
                            text: row.label
                            elide: Text.ElideRight
                            font.family: root.family; font.pixelSize: 15 * 96 / 72 * (root.largeText ? 1.25 : 1); font.weight: Font.Bold
                            color: root.fg
                        }
                        MouseArea { id: ma; anchors.fill: parent; hoverEnabled: true; onClicked: { users.currentIndex = index; root.choose(index) } }
                    }
                    onCurrentIndexChanged: positionViewAtIndex(currentIndex, ListView.Contain)
                    Keys.onReturnPressed: root.choose(currentIndex)
                    Keys.onEnterPressed: root.choose(currentIndex)
                }
                // "Not listed?" (a flat button, %heading)
                Rectangle {
                    anchors.horizontalCenter: parent.horizontalCenter
                    width: nl.implicitWidth + 2 * root.pad * 2; height: nl.implicitHeight + 2 * root.pad
                    radius: root.radius
                    color: Qt.rgba(root.fg.r, root.fg.g, root.fg.b, nlm.pressed ? 0.16 : (nlm.containsMouse ? 0.07 : 0))
                    Text { id: nl; anchors.centerIn: parent; text: "Not listed?"; font.family: root.family; font.pixelSize: root.em; font.weight: Font.Bold; color: root.fg }
                    MouseArea { id: nlm; anchors.fill: parent; hoverEnabled: true; onClicked: root.choose(-2) }
                }
            }
        }

        // ---- the prompt (.login-dialog-prompt-layout: 25em × 1.2)
        Item {
            id: prompt
            width: root.dialogW * 1.2
            height: col.height
            anchors.horizontalCenter: parent.horizontalCenter
            // its identity header's bottom on the screen's middle (getYAlignmentOffset)
            y: Math.round(parent.height / 2 - head.height) + (1 - opacity) * 40
            opacity: root.asking ? 1 : 0
            visible: opacity > 0
            Behavior on opacity { NumberAnimation { duration: 250 } }
            Column {
                id: col
                width: parent.width
                Column {
                    id: head
                    width: parent.width
                    spacing: root.pad * 4
                    UserAvatar {
                        anchors.horizontalCenter: parent.horizontalCenter
                        size: 160
                        path: root.sel >= 0 ? root.userIcon(root.sel) : ""
                    }
                    Text {
                        width: parent.width
                        horizontalAlignment: Text.AlignHCenter
                        text: root.sel >= 0 ? root.userLabel(root.sel) : (root.typedUser !== "" ? root.typedUser : "Username")
                        elide: Text.ElideRight
                        font.family: root.family; font.pixelSize: 20 * 96 / 72
                        color: root.fg
                    }
                }
                Item { width: 1; height: root.pad * 1.5 }
                // the row (.login-dialog-button-box: 4em): back, the entry
                Item {
                    id: rowBox
                    width: parent.width
                    height: 4 * root.em
                    Rectangle {
                        id: back
                        anchors.verticalCenter: parent.verticalCenter
                        width: 16 + 2 * root.pad * 2; height: width; radius: width / 2
                        color: Qt.rgba(root.fg.r, root.fg.g, root.fg.b, bm.pressed ? 0.3 : (bm.containsMouse ? 0.15 : 0.1))
                        Image { anchors.centerIn: parent; width: 16; height: 16; sourceSize: Qt.size(16, 16); source: root.ic + "go-previous-symbolic.svg" }
                        MouseArea { id: bm; anchors.fill: parent; hoverEnabled: true; onClicked: root.cancel() }
                    }
                    Item {
                        id: shake
                        x: back.width + 0.5 * root.em + root.mar * 5
                        width: parent.width - 2 * x
                        height: parent.height - root.em
                        anchors.verticalCenter: parent.verticalCenter
                        Rectangle {
                            id: entryBox
                            anchors.fill: parent
                            radius: root.radius * 1.5
                            color: Qt.rgba(root.fg.r, root.fg.g, root.fg.b, root.highContrast ? 0.2 : 0.1)
                            border.width: pw.activeFocus ? 2 : (root.highContrast ? 1 : 0)
                            border.color: pw.activeFocus ? Qt.rgba(root.accent.r, root.accent.g, root.accent.b, 0.5) : Qt.rgba(root.fg.r, root.fg.g, root.fg.b, 0.5)
                            TextInput {
                                id: pw
                                anchors.left: parent.left; anchors.leftMargin: root.pad * 1.5
                                anchors.right: parent.right; anchors.rightMargin: 2.5 * root.em
                                anchors.verticalCenter: parent.verticalCenter
                                echoMode: root.askName ? TextInput.Normal : TextInput.Password
                                passwordCharacter: "●"
                                font.family: root.family; font.pixelSize: root.em
                                color: root.fg
                                selectionColor: root.accent
                                selectedTextColor: "#ffffff"
                                clip: true
                                enabled: !root.busy
                                focus: root.asking
                                Text {
                                    anchors.verticalCenter: parent.verticalCenter
                                    visible: pw.text === ""
                                    text: root.askName ? "Username" : "Password"
                                    font: pw.font
                                    color: Qt.rgba(root.fg.r, root.fg.g, root.fg.b, 0.7)
                                }
                                onTextChanged: if (!root.warn) root.message = ""
                                Keys.onReturnPressed: root.next()
                                Keys.onEnterPressed: root.next()
                                Keys.onEscapePressed: root.cancel()
                            }
                            // the next button (transparent: the arrow alone), or the spinner
                            Image {
                                anchors.right: parent.right; anchors.rightMargin: 0.5 * root.em
                                anchors.verticalCenter: parent.verticalCenter
                                width: 16; height: 16; sourceSize: Qt.size(16, 16)
                                source: root.ic + "go-next-symbolic.svg"
                                visible: !root.busy
                                MouseArea { anchors.fill: parent; anchors.margins: -8; onClicked: root.next() }
                            }
                            Canvas {
                                id: spin
                                anchors.right: parent.right; anchors.rightMargin: 0.5 * root.em
                                anchors.verticalCenter: parent.verticalCenter
                                width: 16; height: 16
                                visible: root.busy
                                onPaint: {
                                    var c = getContext("2d"); c.reset()
                                    c.strokeStyle = root.fg; c.lineWidth = 2
                                    c.beginPath(); c.arc(8, 8, 6.5, 0, Math.PI * 1.5); c.stroke()
                                }
                                RotationAnimation on rotation { from: 0; to: 360; duration: 1000; loops: Animation.Infinite; running: root.busy }
                            }
                        }
                        // a wrong password: the entry shakes (65 ms steps, as Flamingo's lock screen)
                        SequentialAnimation {
                            id: shakeAnim
                            NumberAnimation { target: entryBox; property: "anchors.horizontalCenterOffset"; to: -6; duration: 65; easing.type: Easing.OutQuad }
                            NumberAnimation { target: entryBox; property: "anchors.horizontalCenterOffset"; to: 6; duration: 65; easing.type: Easing.OutQuad }
                            NumberAnimation { target: entryBox; property: "anchors.horizontalCenterOffset"; to: -6; duration: 65; easing.type: Easing.OutQuad }
                            NumberAnimation { target: entryBox; property: "anchors.horizontalCenterOffset"; to: 0; duration: 65; easing.type: Easing.OutQuad }
                        }
                    }
                }
                Item { width: 1; height: root.pad * 1.5 }
                // caps lock (ShellEntry.CapsLockWarning) and the message (.login-dialog-message)
                Text {
                    width: parent.width
                    horizontalAlignment: Text.AlignHCenter
                    text: keyboard.capsLock ? "Caps lock is on." : " "
                    font.family: root.family; font.pixelSize: root.em
                    color: root.fg
                }
                Text {
                    width: parent.width
                    topPadding: 2 * root.em
                    horizontalAlignment: Text.AlignHCenter
                    wrapMode: Text.WordWrap
                    text: root.message
                    font.family: root.family; font.pixelSize: root.em
                    color: Qt.rgba(root.fg.r, root.fg.g, root.fg.b, 0.9)
                }
            }
        }

        // ---- bottom right (.login-dialog-bottom-button-group: padding 32,
        // spacing 16): accessibility, then Login Options (both .login-dialog-button:
        // round system buttons, padding 16 px around a 16 px icon)
        Row {
            id: bottomGroup
            anchors.right: parent.right; anchors.bottom: parent.bottom; anchors.margins: 32
            spacing: 16
            Rectangle {
                id: a11yBtn
                width: 16 + 32; height: width; radius: width / 2
                color: Qt.rgba(root.fg.r, root.fg.g, root.fg.b, a11yMenu.visible || am.pressed ? 0.3 : (am.containsMouse ? 0.15 : 0.1))
                Image { anchors.centerIn: parent; width: 16; height: 16; sourceSize: Qt.size(16, 16); source: root.ic + "org.gnome.Settings-accessibility-symbolic.svg" }
                MouseArea { id: am; anchors.fill: parent; hoverEnabled: true; onClicked: { sessMenu.visible = false; a11yMenu.visible = !a11yMenu.visible } }
            }
            Rectangle {
                id: optBtn
                width: 16 + 32; height: width; radius: width / 2
                // (AuthMenuButton: only a section with more than one item is shown;
                // it fades in and out in 200 ms)
                visible: opacity > 0
                opacity: root.asking && sessionModel.rowCount() > 1 ? 1 : 0
                Behavior on opacity { NumberAnimation { duration: 200; easing.type: Easing.OutQuad } }
                color: Qt.rgba(root.fg.r, root.fg.g, root.fg.b, sessMenu.visible || om.pressed ? 0.3 : (om.containsMouse ? 0.15 : 0.1))
                Image { anchors.centerIn: parent; width: 16; height: 16; sourceSize: Qt.size(16, 16); source: root.ic + "cog-wheel-symbolic.svg" }
                MouseArea { id: om; anchors.fill: parent; hoverEnabled: true; onClicked: { a11yMenu.visible = false; sessMenu.visible = !sessMenu.visible } }
            }
        }
        // the logo (org.gnome.login-screen logo: theme.conf logo=)
        Image {
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.bottom: parent.bottom; anchors.bottomMargin: 3 * root.em
            source: root.cfg("logo", "") === "" ? "" : "file://" + root.cfg("logo", "")
            fillMode: Image.PreserveAspectFit
            height: Math.min(implicitHeight, 64)
            visible: status === Image.Ready
        }

        // ---- menus: a click outside closes them
        MouseArea {
            anchors.fill: parent
            visible: powerMenu.visible || sessMenu.visible || a11yMenu.visible
            onClicked: { powerMenu.visible = false; sessMenu.visible = false; a11yMenu.visible = false }
        }
        PopMenu {
            id: powerMenu
            anchors.top: bar.bottom; anchors.topMargin: root.mar
            anchors.right: parent.right; anchors.rightMargin: root.mar
            items: [
                { label: "Suspend", icon: "night-light-symbolic.svg", ok: sddm.canSuspend },
                { label: "Restart…", icon: "system-reboot-symbolic.svg", ok: sddm.canReboot },
                { label: "Power Off…", icon: "system-shutdown-symbolic.svg", ok: sddm.canPowerOff }
            ]
            onPicked: root.power(i)
        }
        // Login Options' menu (.login-dialog-auth-menu-button-popup: padding 18,
        // 12 from the button; a section's label 10 pt bold, then its items, the
        // active one with the check ornament at its end)
        Rectangle {
            id: sessMenu
            visible: false
            anchors.right: bottomGroup.right; anchors.rightMargin: 0
            anchors.bottom: bottomGroup.top; anchors.bottomMargin: root.pad * 2
            width: Math.max(220, sessCol.implicitWidth) + 2 * root.pad * 3
            height: sessCol.height + 2 * root.pad * 3
            radius: root.modalRadius
            color: root.popBg
            border.width: 1; border.color: Qt.rgba(0, 0, 0, root.dark ? 0.35 : 0.12)
            Column {
                id: sessCol
                x: root.pad * 3; y: root.pad * 3
                width: parent.width - 2 * x
                Text { leftPadding: root.pad * 2; bottomPadding: root.pad; text: "Session Type"; font.family: root.family; font.pixelSize: root.em - 96 / 72; font.weight: Font.Bold; color: root.popFg }
                Repeater {
                    model: sessionModel
                    Rectangle {
                        width: sessCol.width; height: Math.round(root.em * 1.25) + 2 * root.pad * 1.5; radius: root.radius
                        color: Qt.rgba(root.popFg.r, root.popFg.g, root.popFg.b, sm.pressed ? 0.16 : (sm.containsMouse ? 0.07 : 0))
                        Text { x: root.pad * 2; anchors.verticalCenter: parent.verticalCenter; width: parent.width - x - 16 - 3 * root.pad * 2; elide: Text.ElideRight
                               text: model.name; font.family: root.family; font.pixelSize: root.em; color: root.popFg }
                        Image { anchors.right: parent.right; anchors.rightMargin: root.pad * 2; anchors.verticalCenter: parent.verticalCenter
                                width: 16; height: 16; sourceSize: Qt.size(16, 16); visible: index === root.session
                                source: Qt.resolvedUrl((root.dark ? "icons/white/" : "icons/dark/") + "object-select-symbolic.svg") }
                        MouseArea { id: sm; anchors.fill: parent; hoverEnabled: true; onClicked: { root.session = index; sessMenu.visible = false } }
                    }
                }
            }
        }
        // the accessibility menu (A11yMenuButton: a QuickSettingsMenu of two
        // columns of quick toggles; here the two the greeter can do itself)
        Rectangle {
            id: a11yMenu
            visible: false
            anchors.right: bottomGroup.right
            anchors.bottom: bottomGroup.top; anchors.bottomMargin: root.pad * 2
            readonly property real tw: Math.round(12 * root.em)
            width: 2 * tw + root.pad * 2 + 2 * root.pad * 3 + 2
            height: 48 + 2 * root.pad * 3 + 2
            radius: root.modalRadius * 2.25
            color: root.popBg
            border.width: 1; border.color: Qt.rgba(0, 0, 0, root.dark ? 0.35 : 0.12)
            Row {
                x: root.pad * 3 + 1; y: root.pad * 3 + 1
                spacing: root.pad * 2
                Repeater {
                    model: [{ t: "High Contrast", i: "accessibility-high-contrast-symbolic.svg" }, { t: "Large Text", i: "accessibility-large-text-symbolic.svg" }]
                    Rectangle {
                        readonly property bool on: index === 0 ? root.highContrast : root.largeText
                        width: a11yMenu.tw; height: 48; radius: 24
                        color: on ? (tm.containsMouse ? Qt.lighter(root.accent, 1.1) : root.accent)
                                  : Qt.rgba(root.popFg.r, root.popFg.g, root.popFg.b, tm.containsMouse ? 0.14 : 0.1)
                        Image { x: root.pad * 2.5; anchors.verticalCenter: parent.verticalCenter; width: 16; height: 16; sourceSize: Qt.size(16, 16)
                                source: Qt.resolvedUrl((on || root.dark ? "icons/white/" : "icons/dark/") + modelData.i) }
                        Text { x: root.pad * 2.5 + 16 + root.pad * 1.5; anchors.verticalCenter: parent.verticalCenter; width: parent.width - x - root.pad * 1.5; elide: Text.ElideRight
                               text: modelData.t; font.family: root.family; font.pixelSize: root.em; font.weight: Font.Bold; color: on ? "#ffffff" : root.popFg }
                        MouseArea { id: tm; anchors.fill: parent; hoverEnabled: true
                                    onClicked: { if (index === 0) root.highContrast = !root.highContrast; else root.largeText = !root.largeText } }
                    }
                }
            }
        }
    }

    // a user's picture: SDDM's (/var/lib/AccountsService/icons), else the one
    // tools/greeter-sync.py copied where SDDM can read it (face_<user>);
    // SDDM's own stock face counts as none
    function faceOf(name, icon) {
        var stock = icon === "" || /\/sddm\/faces\/\.face\.icon$/.test(icon)
        return stock ? cfg("face_" + name, "") : icon
    }
    // ---- what the user does
    function userLabel(i) { var it = users.itemAtIndex(i); return it ? it.label : "" }
    function userIcon(i) { var it = users.itemAtIndex(i); return it ? it.iconPath : "" }
    function power(i) { if (i === 0) sddm.suspend(); else if (i === 1) sddm.reboot(); else sddm.powerOff() }
    function choose(i) {
        message = ""; warn = false; typedUser = ""
        pw.text = ""
        sel = i
        pw.forceActiveFocus()
    }
    function cancel() {
        if (busy) return
        sel = -1; typedUser = ""; message = ""; warn = false; pw.text = ""
        powerMenu.visible = false; sessMenu.visible = false; a11yMenu.visible = false
        users.forceActiveFocus()
    }
    function next() {
        if (busy) return
        if (askName) {
            if (pw.text.trim() === "") return
            typedUser = pw.text.trim(); pw.text = ""
            return
        }
        busy = true; warn = false; message = ""
        sddm.login(userName, pw.text, session)
    }
    Connections {
        target: sddm
        function onLoginFailed() {
            busy = false
            warn = true
            message = "Sorry, that didn’t work. Please try again."
            pw.text = ""
            shakeAnim.restart()
            pw.forceActiveFocus()
        }
        function onLoginSucceeded() { busy = false }
    }
    Keys.onEscapePressed: cancel()
    Component.onCompleted: users.forceActiveFocus()
}
