/*
    Flamingo Plasma's overview: what KWin loads by name. The effect itself is
    Core.qml beside this file (and ScreenView, WindowPreview, AppGrid, Dash,
    layout.js); this only makes it and hands KWin its view.

    Why the two: KWin keeps every QML file it has read, by its place, for as
    long as it runs, so an effect taken out and loaded again is the one it
    read the first time. tools/plasma-reload.sh copies the effect's files to
    a new folder, names it in kwinrc ([Effect-flamingo-overview] Live) and
    has KWin load the effect again: this file, the one KWin remembers, is
    the same as before, and the effect it makes comes from the new place,
    which KWin has never read. Without that key, or when its folder is gone
    (a new login), it is the Core.qml beside this file.
    So this file must stay as small as it is: a change to it shows only
    after KWin starts again.

    SPDX-License-Identifier: GPL-3.0-or-later
*/

import QtQuick
import org.kde.kwin as KWin

KWin.SceneEffect {
    id: scene

    // the effect (Core.qml), and where it was read from
    property QtObject core: null
    property string source: ""

    delegate: core ? core.delegate : null

    function make(url) {
        const component = Qt.createComponent(url);
        if (component.status !== Component.Ready) {
            console.warn("flamingo-overview:", url, "could not be read:", component.errorString());
            return false;
        }
        const made = component.createObject(scene, { scene: scene });
        if (!made) {
            console.warn("flamingo-overview:", url, "could not be made:", component.errorString());
            return false;
        }
        scene.core = made;
        scene.source = String(url);
        return true;
    }

    Component.onCompleted: {
        const live = scene.configuration && scene.configuration.Live ? String(scene.configuration.Live) : "";
        if (live.charAt(0) === "/" && make("file://" + live + "/Core.qml")) {
            return;
        }
        make(Qt.resolvedUrl("Core.qml"));
    }
}
