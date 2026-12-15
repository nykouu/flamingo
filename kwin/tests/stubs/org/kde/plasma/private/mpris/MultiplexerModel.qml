// A stand-in for Plasma's MPRIS multiplexer (kwin/lockscreen MediaCard.qml):
// one player, playing a song with a long title
import QtQuick

ListModel {
    ListElement {
        track: "A Song With a Title Long Enough to Be Cut Short"
        artist: "The Test Artists"
        identity: "Test Player"
        artUrl: ""
        playbackStatus: 2
    }
}
