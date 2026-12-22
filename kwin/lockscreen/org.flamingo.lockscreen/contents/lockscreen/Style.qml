// Written again by tools/plasma-lock.py (the style, the wallpaper, the
// clock's format, Appearance › Lock Screen › Use Wallpaper and Style): these
// are its values before it first runs.
import QtQuick

QtObject {
    readonly property bool useWall: true
    readonly property bool primaryOnly: false
    readonly property string primary: ""        // the primary monitor's name ("DP-3")
    readonly property bool mediaPlayer: true
    readonly property string picture: ""        // the wallpaper blurred and darkened (GNOME)
    readonly property string wallpaper: ""      // the wallpaper itself (Sonoma)
    readonly property string lockStyle: "gnome" // Appearance › Lock Screen › Style: "gnome" or "sonoma"
    readonly property color bg: "#222226"
    readonly property color fg: "#fafafb"
    readonly property color accent: "#3584e4"
    readonly property bool h24: true
    readonly property string family: "Adwaita Sans"
}
