// A user's picture in a circle (.user-icon): AccountsService's (or ~/.face.icon),
// else avatar-default on the foreground at 13 % (SDDM's own stock face counts
// as none: GDM shows the symbolic one). A Canvas cuts it round, as Qt 5 and
// Qt 6 greeters both can without a graphical-effects module.
import QtQuick 2.15

Item {
    id: a
    property real size: 64
    property string path: ""
    readonly property string url: (path === "" || /\/sddm\/faces\/\.face\.icon$/.test(path)) ? "" : (path.indexOf("://") >= 0 ? path : "file://" + path)
    property bool has: false
    width: size; height: size
    // (a picture another avatar loaded already says nothing new: ask whether it is there)
    function load() {
        has = url !== "" && face.available && face.isImageLoaded(url)
        if (url !== "" && face.available && !has) { face.loadImage(url); tries = 0; poll.start() }
        face.requestPaint()
    }
    // (a picture already in another canvas's cache loads without saying so:
    // look again a few times)
    property int tries: 0
    Timer {
        id: poll
        interval: 60; repeat: true
        onTriggered: {
            a.tries++
            if (a.url !== "" && face.isImageLoaded(a.url)) { a.has = true; face.requestPaint(); stop() }
            else if (a.tries > 40) stop()
        }
    }
    onUrlChanged: load()
    Rectangle {
        anchors.fill: parent; radius: width / 2
        color: Qt.rgba(root.fg.r, root.fg.g, root.fg.b, 0.13)
        visible: !a.has
        Image { anchors.centerIn: parent; width: a.size * 0.625; height: width; sourceSize: Qt.size(width, height); source: root.ic + "avatar-default-symbolic.svg" }
    }
    Canvas {
        id: face
        anchors.fill: parent
        visible: a.has
        onImageLoaded: { a.has = a.url !== "" && isImageLoaded(a.url); requestPaint() }
        onAvailableChanged: a.load()
        Component.onCompleted: a.load()
        onPaint: {
            var c = getContext("2d"); c.reset()
            if (!a.has) return
            c.save(); c.beginPath(); c.arc(width / 2, height / 2, width / 2, 0, 2 * Math.PI); c.closePath(); c.clip()
            c.drawImage(a.url, 0, 0, width, height)
            c.restore()
            // .user-avatar: an inset 1 px line of the foreground at 10 %
            c.strokeStyle = Qt.rgba(root.fg.r, root.fg.g, root.fg.b, 0.1); c.lineWidth = 1
            c.beginPath(); c.arc(width / 2, height / 2, width / 2 - 0.5, 0, 2 * Math.PI); c.stroke()
        }
    }
}
