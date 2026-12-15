// A stand-in for Plasma's MPRIS playback states (its values)
import QtQuick

QtObject {
    enum Status { Unknown = 0, Stopped = 1, Playing = 2, Paused = 3 }
}
