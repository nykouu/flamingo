// A stand-in for Plasma's list of every player, its multiplexer first
import QtQuick

ListModel {
    ListElement { track: "Left Out"; artist: "A"; identity: "Zen Browser"; desktopEntry: "zen"; artUrl: ""; playbackStatus: 2; isMultiplexer: true }
    ListElement { track: "Left Out"; artist: "A"; identity: "Zen Browser"; desktopEntry: "zen"; artUrl: ""; playbackStatus: 2; isMultiplexer: false }
    ListElement { track: "Paused"; artist: "B"; identity: "Music"; desktopEntry: "org.test.Music"; artUrl: ""; playbackStatus: 3; isMultiplexer: false }
    ListElement { track: "Playing"; artist: "C"; identity: "Radio"; desktopEntry: ""; artUrl: ""; playbackStatus: 2; isMultiplexer: false }
}
