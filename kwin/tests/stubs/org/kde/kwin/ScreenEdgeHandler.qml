import QtQuick
QtObject { enum Edge { TopEdge, TopRightEdge, RightEdge, BottomRightEdge, BottomEdge, BottomLeftEdge, LeftEdge, TopLeftEdge }
 property bool enabled; property int edge; signal activated() }
