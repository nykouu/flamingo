// The media player on Plasma's lock screen: Quick Settings' own media card
// (parts/quicksettings/quicksettings.plm qm.*, the redesigned one, full) in
// the lock's colours: the cover (80, radius 12; its placeholder: the note at
// 32 px), the title (11 pt, 700) and the artist (12 px, at 70 %) beside it,
// previous / play-pause (wider) / next under them (37 px circles, fg at 10 %,
// 16 % hovered, 24 % pressed), and how far into the song along the bottom
// (4 px, fg at 15 %, the accent done; a knob while the pointer is on it,
// pressed or dragged to go there). The player is Plasma's own (its MPRIS
// models, as its own lock screen's MediaControls.qml), the one playing
// first. LockUi.qml loads this file through a Loader, so a Plasma without
// that module leaves the lock screen without the card, never without the lock.
import QtQuick
import QtQuick.Effects
import org.kde.plasma.private.mpris as Mpris

Item {
    id: card
    property color fg: "#fafafb"
    property color accent: "#3584e4"
    property string family: "Adwaita Sans"
    property real em: 14.667                  // 11 pt

    // (quicksettings.plm: qs.tw = 12 em, qs.gap 12, qm.p 12, qs.art 80,
    // qs.ib 37, the play button 1.6 of it, 6 between the buttons)
    readonly property real cw: 2 * Math.round(12 * em) + 12
    readonly property real p: 12
    readonly property real art: 80
    readonly property real ib: 37
    readonly property real bw: Math.round(ib * 1.6)
    readonly property real h: 2 * p + art + p + 4

    width: cw
    height: h
    visible: players.count > 0 && shown !== null && shown.track !== ""
    property var shown: null

    // programs left out (Appearance › Advanced Layout › Excluded Programs):
    // their desktop entries and names, lower case. With any, Plasma's list of
    // every player is gone through here; its multiplexer knows nothing of them
    property var without: []
    readonly property bool choosing: without.length > 0
    function pick() {
        let first = null
        for (let i = 0; i < players.count; i++) {
            const p = players.itemAt(i)
            if (!p)
                continue
            if (!choosing)
                return p
            if (p.mux || p.track === "" || without.indexOf(p.entry) !== -1 || without.indexOf(p.who) !== -1)
                continue
            if (p.playbackStatus === Mpris.PlaybackStatus.Playing)
                return p
            if (first === null || p === card.shown)
                first = p
        }
        return first
    }
    function repick() { card.shown = card.pick() }
    onWithoutChanged: Qt.callLater(repick)
    onChoosingChanged: source()

    // the player (Plasma's multiplexer: the one playing, else the last used)
    Component { id: multiplexer; Mpris.MultiplexerModel { } }
    Component { id: everyPlayer; Mpris.Mpris2Model { } }
    property var mux: null
    property var every: null
    function source() {
        if (choosing)
            players.model = every || (every = everyPlayer.createObject(card))
        else
            players.model = mux || (mux = multiplexer.createObject(card))
        repick()
    }
    Component.onCompleted: source()
    Repeater {
        id: players
        delegate: Item {
            property string track: model.track || ""
            property string artist: model.artist || model.identity || ""
            property url artUrl: model.artUrl || ""
            property int playbackStatus: model.playbackStatus
            property var container: model.container
            property bool mux: model.isMultiplexer === true
            property string entry: String(model.desktopEntry || "").toLowerCase()
            property string who: String(model.identity || "").toLowerCase()
            onPlaybackStatusChanged: if (card.choosing) Qt.callLater(card.repick)
            onTrackChanged: if (card.choosing) Qt.callLater(card.repick)
        }
        onItemAdded: Qt.callLater(card.repick)
        onItemRemoved: (i, item) => { if (card.shown === item) card.shown = null; Qt.callLater(card.repick) }
    }
    readonly property var player: shown && shown.container ? shown.container : null
    readonly property bool playing: shown !== null && shown.playbackStatus === Mpris.PlaybackStatus.Playing

    // how far into the song: asked again every second while it plays, and
    // carried on smoothly between (microseconds)
    property real done: 0
    property bool scrub: false
    property real sfrac: 0
    function readPos() {
        if (!player)
            return
        player.updatePosition()
        const len = player.length || 0
        if (!scrub)
            card.done = len > 0 ? Math.max(0, Math.min(1, player.position / len)) : 0
    }
    Timer { interval: 1000; repeat: true; triggeredOnStart: true; running: card.visible && card.playing; onTriggered: card.readPos() }
    onShownChanged: readPos()
    Behavior on done { enabled: !card.scrub; NumberAnimation { duration: 1000; easing.type: Easing.Linear } }
    readonly property bool hasLength: !!player && (player.length || 0) > 0

    // the card
    Rectangle {
        anchors.fill: parent
        radius: 24                                // shell.radius * 3
        color: Qt.rgba(card.fg.r, card.fg.g, card.fg.b, 0.1)
    }
    // the cover: its placeholder, then the picture, rounded
    Rectangle {
        x: card.p; y: card.p
        width: card.art; height: card.art; radius: 12
        color: Qt.rgba(card.fg.r, card.fg.g, card.fg.b, 0.1)
        Image {
            anchors.centerIn: parent
            width: 32; height: 32
            sourceSize: Qt.size(32, 32)
            source: "icons/audio-x-generic-symbolic.svg"
            opacity: 0.5
            visible: cover.status !== Image.Ready
        }
    }
    Item {
        x: card.p; y: card.p
        width: card.art; height: card.art
        Image {
            id: cover
            anchors.fill: parent
            source: card.shown ? card.shown.artUrl : ""
            sourceSize: Qt.size(card.art * 2, card.art * 2)
            fillMode: Image.PreserveAspectCrop
            asynchronous: true
            visible: false
        }
        Item {
            id: coverMask
            anchors.fill: parent
            visible: false
            layer.enabled: true
            Rectangle { anchors.fill: parent; radius: 12; color: "black" }
        }
        MultiEffect {
            // (the picture cut to the cover's rounded square)
            anchors.fill: parent
            visible: cover.status === Image.Ready
            source: cover
            maskEnabled: true
            maskSource: coverMask
        }
    }
    // the title and the artist
    readonly property real tx: card.p * 2 + card.art
    readonly property real tw: card.cw - card.p - tx
    Text {
        x: card.tx; y: card.p + 10 - height / 2
        width: card.tw
        elide: Text.ElideRight
        maximumLineCount: 1
        text: card.shown ? card.shown.track : ""
        textFormat: Text.PlainText
        font.family: card.family; font.pixelSize: Math.round(card.em); font.weight: 700
        color: card.fg
    }
    Text {
        x: card.tx; y: card.p + 30 - height / 2
        width: card.tw
        elide: Text.ElideRight
        maximumLineCount: 1
        text: card.shown ? card.shown.artist : ""
        textFormat: Text.PlainText
        font.family: card.family; font.pixelSize: 12; font.weight: 400
        color: card.fg
        opacity: 0.7
    }
    // previous, play/pause (wider), next
    readonly property real by: card.p + card.art - card.ib / 2
    readonly property real bx: card.tx + card.ib + 6
    readonly property real nx: card.bx + card.bw + 6
    component MediaButton: Rectangle {
        id: btn
        property string icon
        signal pressed()
        height: card.ib
        radius: card.ib / 2
        color: Qt.rgba(card.fg.r, card.fg.g, card.fg.b, 0.1 + 0.06 * (area.containsMouse ? 1 : 0) + 0.08 * (area.pressed ? 1 : 0))
        Image {
            anchors.centerIn: parent
            width: 16; height: 16
            sourceSize: Qt.size(16, 16)
            source: btn.icon
        }
        MouseArea {
            id: area
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: btn.pressed()
        }
    }
    MediaButton {
        x: card.tx; y: card.by - card.ib / 2; width: card.ib
        icon: "icons/media-skip-backward-symbolic.svg"
        onPressed: if (card.player) card.player.Previous()
    }
    MediaButton {
        x: card.bx; y: card.by - card.ib / 2; width: card.bw
        icon: card.playing ? "icons/media-playback-pause-symbolic.svg" : "icons/media-playback-start-symbolic.svg"
        onPressed: if (card.player) card.player.PlayPause()
    }
    MediaButton {
        x: card.nx; y: card.by - card.ib / 2; width: card.ib
        icon: "icons/media-skip-forward-symbolic.svg"
        onPressed: if (card.player) card.player.Next()
    }
    // how far into the song (none for a stream with no length)
    Item {
        id: seek
        visible: card.hasLength
        x: card.p; y: card.h - card.p - 4
        width: card.cw - 2 * card.p; height: 4
        readonly property real f: card.scrub ? card.sfrac : card.done
        Rectangle { anchors.fill: parent; radius: 2; color: Qt.rgba(card.fg.r, card.fg.g, card.fg.b, 0.15) }
        Rectangle { width: parent.width * seek.f; height: 4; radius: 2; color: card.accent }
        Rectangle {
            x: parent.width * seek.f - 6; y: -4
            width: 12; height: 12; radius: 6
            color: card.fg
            opacity: seekArea.containsMouse || card.scrub ? 1 : 0
        }
        MouseArea {
            id: seekArea
            x: -6; y: -8
            width: parent.width + 12; height: 20
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            function frac(mx) { return Math.max(0, Math.min(1, (mx - 6) / seek.width)) }
            onPressed: mouse => { card.scrub = true; card.sfrac = frac(mouse.x) }
            onPositionChanged: mouse => { if (card.scrub) card.sfrac = frac(mouse.x) }
            onReleased: {
                if (card.player && card.hasLength) {
                    // (MPRIS seeks by an offset from where it is)
                    card.player.updatePosition()
                    card.player.Seek(Math.round(card.sfrac * card.player.length - card.player.position))
                }
                card.done = card.sfrac
                card.scrub = false
            }
        }
    }
}
