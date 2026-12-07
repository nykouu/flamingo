/*
    An object that holds others (Core.qml's root: its animations, its calls
    to the shell and KWin's handlers are written inside it, and a QML file's
    own root cannot say where its children go, only its type can).

    SPDX-License-Identifier: GPL-3.0-or-later
*/

import QtQuick

QtObject {
    default property list<QtObject> parts
}
