import QtQuick
QtObject { enum Direction { Invalid, Down, Left, Up, Right }
 property int direction; property int fingerCount; property real progress: 0; signal activated(); signal cancelled() }
