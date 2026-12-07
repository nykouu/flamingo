import QtQuick
QtObject {
    default property list<QtObject> data
    property Component delegate
    property bool visible: false
    property var configuration: ({ HotCorner: true })
}
