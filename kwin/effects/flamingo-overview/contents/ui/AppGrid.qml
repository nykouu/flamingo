/*
    The app grid (gnome-shell 51 js/ui/appDisplay.js, iconGrid.js,
    pageIndicators.js; _app-grid.scss), with the geometry of Flamingo's own
    (parts/overview/appgrid.plm): grid modes 8 × 3, 6 × 4, 4 × 6, 3 × 8 (rows ×
    columns), the one closest to the shape of the space; icons 96, 64 or 48,
    the largest whose items fit; an item is a square tile (padding 12, radius
    24) with the icon and one line of name; spacing 12 to 36; page padding
    24 / 18; pages slide sideways in 300 ms (PAGE_SWITCH_TIME), 10 px page
    dots under them. It comes up from below as the overview reaches APP_GRID.
    A folder is a tile with its first four apps, 2 × 2; it opens as a dialog
    over the dimmed grid (AppFolderDialog) with its name, a rename and a
    delete button, and its apps.

    Editing, as Flamingo's own grid (parts/overview/appgrid.plm): an app
    dragged (8 px, dnd.js) onto a folder goes into it, onto another app makes
    a folder of the two; one dragged out of a folder's card leaves it (the last
    one out deletes the folder); pages turn when it rests at the side. The
    rename button makes the name an entry (Enter, or the button again, keeps
    it; empty, the name stays); delete puts its apps back on the grid. A right
    click: on an app, Add to New Folder, Add to Desktop and Add to each folder
    (five); on a folder, Rename Folder and Delete Folder; on the grid, New
    Folder (opened, to be named).

    The apps and the folders are the shell's (logic/apps.luau, told when the
    overview opens: fx.apps), in its order. One started is the shell's to
    start: it is told which (AppLaunch "K", or "K/J" for folder K's app J);
    an edit is the shell's to make too (fx.editFolders: FolderEdit), and the
    apps are read again after it. Not here: moving between apps with the
    arrows, reordering apps by dragging (the grid is alphabetical, as GNOME's
    starts and Flamingo's keeps).

    SPDX-License-Identifier: GPL-3.0-or-later
*/

import QtQuick
import org.kde.kirigami as Kirigami

Item {
    id: grid

    property var sv                 // the ScreenView
    readonly property var th: sv.th
    readonly property var apps: sv.fx.apps || []
    readonly property real at: sv.at

    // ---- parts/overview/appgrid.plm's geometry
    readonly property real gy: sv.topY + sv.searchH + sv.spacing + sv.smallH + sv.spacing
    readonly property real gh: sv.boxH - sv.searchH - sv.spacing - sv.smallH - sv.spacing - sv.dashH - sv.spacing
    readonly property real ind: 10 + th.padding + th.padding * 4          // page dots: size, padding-top, margin-bottom
    readonly property real ph: gh - ind                                   // a page
    readonly property real pw: sv.areaW
    readonly property real ratio: (pw - 36) / Math.max(ph - 48, 1)        // page padding 24 top / bottom, 18 left / right
    // the closest mode by columns / rows: 3/8, 4/6, 6/4, 8/3
    readonly property int mode: Math.abs(ratio - 2.667) < Math.abs(ratio - 1.5) ? 3
                              : (Math.abs(ratio - 1.5) < Math.abs(ratio - 0.667) ? 2
                              : (Math.abs(ratio - 0.667) < Math.abs(ratio - 0.375) ? 1 : 0))
    readonly property int cols: [3, 4, 6, 8][mode]
    readonly property int rows: [8, 6, 4, 3][mode]
    readonly property int per: cols * rows
    readonly property real line: Math.round(th.fontBase * 1.25)
    function fits(icon) {
        return cols * (icon + 48) + (cols - 1) * 12 + 36 <= pw && rows * (icon + 30 + line) + (rows - 1) * 12 + 48 < ph;
    }
    readonly property int icon: fits(96) ? 96 : (fits(64) ? 64 : 48)
    // an item: 12 + icon + 6 + a line + 12 tall, square
    readonly property real item: Math.max(icon + 2 * th.padding * 2, th.padding * 2 + icon + th.padding + line + th.padding * 2)
    readonly property real csp: Math.max(12, Math.min(36, (pw - 36 - cols * item) / Math.max(cols - 1, 1)))
    readonly property real rsp: Math.max(12, Math.min(36, (ph - 48 - rows * item) / Math.max(rows - 1, 1)))
    readonly property real gridW: cols * item + (cols - 1) * csp
    readonly property real gridH: rows * item + (rows - 1) * rsp
    readonly property real x0: Math.round(sv.dashW + (pw - gridW) / 2)
    readonly property real y0: Math.round(gy + (ph - gridH) / 2)
    readonly property int pages: Math.max(Math.ceil(apps.length / per), 1)

    // the page shown, and where the pages are on their way to it
    property int pg: 0
    property real page: pg
    Behavior on page { NumberAnimation { duration: 300; easing.type: Easing.OutCubic } }
    function turn(by) {
        if (folder >= 0) {
            fpg = Math.max(0, Math.min(fpages - 1, fpg + by));
        } else {
            pg = Math.max(0, Math.min(pages - 1, pg + by));
        }
    }
    onPagesChanged: pg = Math.min(pg, pages - 1)
    // (back to the first page each time it is brought up)
    Connections {
        target: grid.sv.fx
        function onGridChanged() {
            grid.kf = -1;
            if (grid.sv.fx.grid) {
                grid.pg = 0;
            } else {
                grid.folder = -1;
            }
        }
    }

    // ---- the keyboard (parts/overview/appgrid.plm's, appDisplay.js
    // _keyFocusIn): Down or Tab from the search focuses the first app of the
    // page shown; the arrows move between apps, across to the next or
    // previous page at the side columns; Up from the top row goes back to the
    // search; Enter opens the focused app or folder. In an open folder, the
    // arrows among its apps (from the first, the first time). kf, fkf: the
    // focused place (-1: none). ScreenView's keys ask navKey first.
    property int kf: -1
    property int fkf: -1
    readonly property int kpg: Math.floor(Math.max(kf, 0) / per)
    readonly property int kk: Math.max(kf, 0) - kpg * per
    readonly property int kcol: kk % cols
    readonly property int krow: Math.floor(kk / cols)
    onKfChanged: if (kf >= 0) pg = Math.floor(kf / per)
    function navKey(key) {
        const n = apps.length;
        if (folder >= 0) {
            const fn = shownApps.length;
            if (fn === 0) {
                return false;
            }
            const arrows = [Qt.Key_Left, Qt.Key_Right, Qt.Key_Up, Qt.Key_Down, Qt.Key_Tab];
            if (fkf < 0 && arrows.indexOf(key) !== -1) {
                fkf = Math.min(fpg * fper, fn - 1);
                return true;
            }
            const p = Math.floor(fkf / fper), c = (fkf - p * fper) % fcols, r = Math.floor((fkf - p * fper) / fcols);
            if (key === Qt.Key_Right) {
                fkf = c < fcols - 1 ? Math.min(fkf + 1, fn - 1) : ((p + 1) * fper < fn ? Math.min((p + 1) * fper + r * fcols, fn - 1) : fkf);
            } else if (key === Qt.Key_Left) {
                fkf = c > 0 ? fkf - 1 : (p > 0 ? (p - 1) * fper + r * fcols + fcols - 1 : fkf);
            } else if (key === Qt.Key_Down) {
                fkf = r < frows - 1 && p * fper + (r + 1) * fcols < fn ? Math.min(fkf + fcols, fn - 1) : fkf;
            } else if (key === Qt.Key_Up) {
                fkf = r > 0 ? fkf - fcols : fkf;
            } else if (key === Qt.Key_Tab) {
                fkf = fkf + 1 < fn ? fkf + 1 : 0;
            } else if ((key === Qt.Key_Return || key === Qt.Key_Enter) && fkf >= 0) {
                launch(folder + "/" + fkf);
            } else {
                return false;
            }
            fpg = Math.floor(fkf / fper);
            return true;
        }
        if (n === 0) {
            return false;
        }
        // (any arrow, or Tab, from nothing focused: the page's first app)
        if (kf < 0) {
            if ([Qt.Key_Left, Qt.Key_Right, Qt.Key_Up, Qt.Key_Down, Qt.Key_Tab].indexOf(key) !== -1) {
                kf = Math.min(pg * per, n - 1);
                return true;
            }
            return false;
        }
        if (key === Qt.Key_Right) {
            kf = kcol < cols - 1 ? (kf + 1 < n ? kf + 1 : kf)
                : ((kpg + 1) * per + krow * cols < n ? (kpg + 1) * per + krow * cols : ((kpg + 1) * per < n ? n - 1 : kf));
        } else if (key === Qt.Key_Left) {
            kf = kcol > 0 ? kf - 1 : (kpg > 0 ? (kpg - 1) * per + krow * cols + cols - 1 : kf);
        } else if (key === Qt.Key_Down) {
            kf = krow < rows - 1 && kpg * per + (krow + 1) * cols < n ? Math.min(kf + cols, n - 1) : kf;
        } else if (key === Qt.Key_Up) {
            kf = krow > 0 ? kf - cols : -1;
        } else if (key === Qt.Key_Tab) {
            kf = kf + 1 < n ? kf + 1 : -1;
        } else if (key === Qt.Key_Return || key === Qt.Key_Enter) {
            const e = apps[kf];
            if (e && e.k === 1) {
                fpg = 0;
                folder = kf;
            } else {
                launch(kf);
            }
        } else {
            return false;
        }
        return true;
    }
    // (a focus ring: 2 px, the accent at 80 %, over a 5 % accent tint)
    component FocusRing: Item {
        anchors.fill: parent
        Rectangle {
            anchors.fill: parent
            radius: grid.th.radius * 3
            color: grid.th.accent
            opacity: 0.05
        }
        Rectangle {
            anchors.fill: parent
            anchors.margins: 1
            radius: grid.th.radius * 3 - 1
            color: "transparent"
            border.width: 2
            border.color: Qt.rgba(grid.th.accent.r, grid.th.accent.g, grid.th.accent.b, 0.8)
        }
    }

    function mixColor(a, b, k) {
        return Qt.rgba(a.r + (b.r - a.r) * k, a.g + (b.g - a.g) * k, a.b + (b.b - a.b) * k, 1);
    }
    function launch(what) {
        sv.fx.tell("AppLaunch", what);
        sv.fx.close();
    }
    function members(entry) {
        return entry && entry.f && entry.f.length ? entry.f : [];
    }

    // ---- dragging an app (in this item's coordinates)
    property int dragFrom: -1          // a place in the grid
    property int dragMember: -1        // or an app of the open folder
    property bool dragging: false
    property real dragX: 0
    property real dragY: 0
    property string dragIcon: ""
    // the place under a point of the page shown, or -1
    function placeAt(x, y) {
        const col = Math.floor((x - x0) / (item + csp));
        const row = Math.floor((y - y0) / (item + rsp));
        if (col < 0 || col >= cols || row < 0 || row >= rows) {
            return -1;
        }
        if (x - x0 - col * (item + csp) >= item || y - y0 - row * (item + rsp) >= item) {
            return -1;
        }
        const k = pg * per + row * cols + col;
        return k < apps.length ? k : -1;
    }
    function endDrag() {
        dragging = false;
        dragFrom = -1;
        dragMember = -1;
    }
    // (resting at the side while carrying one: the page turns, dnd's 500 ms)
    Timer {
        interval: 500
        repeat: true
        running: grid.dragging && grid.dragFrom >= 0
                 && (grid.dragX < grid.sv.dashW + 48 || grid.dragX > grid.sv.dashW + grid.pw - 48)
        onTriggered: grid.turn(grid.dragX < grid.sv.dashW + 48 ? -1 : 1)
    }

    // ---- the right-click menu: -3 shut, -2 the grid, else the place pressed
    property int menuFor: -3
    property real menuX: 0
    property real menuY: 0
    property var menuRows: []
    function openMenu(i, x, y) {
        const rows = [];
        const e = apps[i];
        if (i === -2) {
            rows.push({ label: "New Folder", cmd: { op: "new" } });
        } else if (e && e.k === 1) {
            rows.push({ label: "Rename Folder", rename: i });
            rows.push({ label: "Delete Folder", cmd: { op: "delete", k: i } });
        } else if (e) {
            rows.push({ label: "Add to New Folder", cmd: { op: "newwith", k: i } });
            rows.push({ label: "Add to Desktop", cmd: { op: "desktop", k: i } });
            for (let f = 0, n = 0; f < apps.length && n < 5; f++) {
                if (apps[f] && apps[f].k === 1) {
                    n++;
                    rows.push({ label: "Add to \u201c" + (apps[f].n || "Folder") + "\u201d", cmd: { op: "addto", k: i, into: f } });
                }
            }
        } else {
            return;
        }
        menuRows = rows;
        menuX = x;
        menuY = y;
        menuFor = i;
    }
    function pick(row) {
        menuFor = -3;
        if (row.rename !== undefined) {
            fpg = 0;
            folder = row.rename;
            startRename();
        } else if (row.cmd) {
            if (row.cmd.op === "delete" && folder === row.cmd.k) {
                folder = -1;
            }
            sv.fx.editFolders(row.cmd);
        }
    }
    // a folder made to be named (New Folder, Add to New Folder): opened, its name an entry
    Connections {
        target: grid.sv.fx
        function onAskNChanged() {
            if (grid.sv.fx.grid && grid.sv.fx.askOpen >= 0) {
                grid.fpg = 0;
                grid.folder = grid.sv.fx.askOpen;
                grid.startRename();
            }
        }
    }

    // ---- renaming the open folder
    property bool editing: false
    property alias nameText: nameInput.text
    function startRename() {
        editing = true;
        nameInput.text = "";           // ("Type new folder name": empty keeps the name)
        nameInput.forceActiveFocus();
    }
    function commitRename() {
        if (!editing) {
            return;
        }
        const name = nameInput.text.trim();
        editing = false;
        if (name !== "" && folder >= 0) {
            shownName = name;
            sv.fx.editFolders({ op: "rename", k: folder, name: name });
        }
        sv.forceActiveFocus();
    }
    function cancelRename() {
        editing = false;
        sv.forceActiveFocus();
    }

    anchors.fill: parent
    opacity: at

    Item {
        id: lift
        width: parent.width
        height: parent.height
        // the grid comes up from below
        y: (1 - grid.at) * (grid.sv.height - grid.gy)

        // the wheel turns the pages; a press between the apps is not one on the empty overview
        MouseArea {
            x: grid.sv.dashW
            y: grid.gy
            width: grid.pw
            height: grid.gh
            enabled: grid.sv.fx.grid
            acceptedButtons: Qt.RightButton
            onPressed: (mouse) => grid.openMenu(-2, x + mouse.x, y + mouse.y)
            onWheel: (wheel) => {
                if (wheel.angleDelta.y > 0 || wheel.angleDelta.x > 0) {
                    grid.turn(-1);
                } else if (wheel.angleDelta.y < 0 || wheel.angleDelta.x < 0) {
                    grid.turn(1);
                }
            }
        }

        Item {
            x: grid.sv.dashW
            y: grid.gy
            width: grid.pw
            height: grid.ph
            clip: true
            Repeater {
                // (made as the grid comes, not with every overview: the
                // window picker opens without a page of tiles to build)
                model: grid.sv.fx.grid || grid.at > 0.001 ? grid.apps.length : 0
                delegate: Item {
                    id: tile
                    required property int index
                    readonly property var entry: grid.apps[index] || ({})
                    readonly property bool isFolder: entry.k === 1
                    readonly property int onPage: Math.floor(index / grid.per)
                    readonly property int k: index - onPage * grid.per
                    x: grid.x0 - grid.sv.dashW + (k % grid.cols) * (grid.item + grid.csp) + (onPage - grid.page) * grid.pw
                    y: grid.y0 - grid.gy + Math.floor(k / grid.cols) * (grid.item + grid.rsp)
                    width: grid.item
                    height: grid.item
                    visible: Math.abs(onPage - grid.page) < 1.2
                    opacity: grid.dragging && grid.dragFrom === index ? 0.3 : 1

                    // .overview-tile: the system foreground mixed into the base, 7.5 % (9 % pressed)
                    Rectangle {
                        anchors.fill: parent
                        radius: grid.th.radius * 3
                        color: grid.mixColor(grid.th.systemBase, grid.th.systemFg, tileArea.pressed ? 0.09 : 0.075)
                        // (the one carried over: where it would go)
                        opacity: (tileArea.containsMouse && !grid.dragging) || (grid.dragging && grid.dragFrom !== tile.index && grid.placeAt(grid.dragX, grid.dragY) === tile.index) ? 1 : 0
                    }
                    FocusRing {
                        visible: grid.kf === tile.index && grid.folder < 0
                    }
                    Kirigami.Icon {
                        visible: !tile.isFolder
                        x: (grid.item - grid.icon) / 2
                        y: grid.th.padding * 2
                        width: grid.icon
                        height: grid.icon
                        source: tile.entry.i || "application-x-executable"
                    }
                    // .app-folder: its first four apps, 2 × 2, on a rounded square (the foreground at 9 %)
                    Rectangle {
                        id: folderIcon
                        visible: tile.isFolder
                        x: (grid.item - grid.icon) / 2
                        y: grid.th.padding * 2
                        width: grid.icon
                        height: grid.icon
                        radius: grid.icon * 0.22
                        color: grid.mixColor(grid.th.systemBase, grid.th.systemFg, 0.09)
                        readonly property real fp: grid.icon * 0.08
                        readonly property real fs: (grid.icon - 3 * fp) / 2
                        Repeater {
                            model: Math.min(grid.members(tile.entry).length, 4)
                            delegate: Kirigami.Icon {
                                required property int index
                                x: folderIcon.fp + (index % 2) * (folderIcon.fp + folderIcon.fs)
                                y: folderIcon.fp + Math.floor(index / 2) * (folderIcon.fp + folderIcon.fs)
                                width: folderIcon.fs
                                height: folderIcon.fs
                                source: grid.members(tile.entry)[index].i || "application-x-executable"
                            }
                        }
                    }
                    Text {
                        x: grid.th.padding
                        y: grid.th.padding * 2 + grid.icon + grid.th.padding
                        width: grid.item - 2 * grid.th.padding
                        height: grid.line
                        text: tile.entry.n || ""
                        elide: Text.ElideRight
                        horizontalAlignment: Text.AlignHCenter
                        verticalAlignment: Text.AlignVCenter
                        color: grid.th.systemFg
                        font.family: grid.th.font
                        font.pixelSize: Math.round(grid.th.fontBase)
                    }
                    MouseArea {
                        id: tileArea
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        acceptedButtons: Qt.LeftButton | Qt.RightButton
                        preventStealing: true
                        enabled: grid.sv.fx.grid && grid.at > 0.9 && grid.folder < 0 && grid.menuFor === -3
                        property point from
                        property bool moved: false
                        onPressed: (mouse) => {
                            const p = mapToItem(grid, mouse.x, mouse.y);
                            if (mouse.button === Qt.RightButton) {
                                grid.openMenu(tile.index, p.x, p.y);
                                return;
                            }
                            from = p;
                            moved = false;
                        }
                        onPositionChanged: (mouse) => {
                            if (!pressed || !(mouse.buttons & Qt.LeftButton)) {
                                return;
                            }
                            const p = mapToItem(grid, mouse.x, mouse.y);
                            // (apps only: folders stay where they are)
                            if (!moved && !tile.isFolder && Math.abs(p.x - from.x) + Math.abs(p.y - from.y) > 8) {
                                moved = true;
                                grid.dragFrom = tile.index;
                                grid.dragIcon = tile.entry.i || "application-x-executable";
                                grid.dragging = true;
                            }
                            if (moved) {
                                grid.dragX = p.x;
                                grid.dragY = p.y;
                            }
                        }
                        onReleased: (mouse) => {
                            if (mouse.button !== Qt.LeftButton) {
                                return;
                            }
                            if (moved) {
                                const onto = grid.placeAt(grid.dragX, grid.dragY);
                                if (onto >= 0 && onto !== grid.dragFrom) {
                                    grid.sv.fx.editFolders({ op: "drop", k: grid.dragFrom, onto: onto });
                                }
                                grid.endDrag();
                            } else if (tile.isFolder) {
                                grid.fpg = 0;
                                grid.folder = tile.index;
                            } else {
                                grid.launch(tile.index);
                            }
                        }
                    }
                }
            }
        }

        // page dots: 10 px, the others at two thirds and 50 %
        Row {
            visible: grid.pages > 1
            x: Math.round(grid.sv.dashW + grid.pw / 2 - width / 2)
            y: grid.gy + grid.ph + grid.th.padding + 5 - 11
            Repeater {
                model: grid.pages
                delegate: Item {
                    id: dot
                    required property int index
                    readonly property real lit: Math.max(0, Math.min(1, 1 - Math.abs(index - grid.page)))
                    width: 10 + 2 * grid.th.padding * 2
                    height: 22
                    Rectangle {
                        anchors.centerIn: parent
                        width: 10 * (2 / 3 + dot.lit / 3)
                        height: width
                        radius: width / 2
                        color: grid.th.systemFg
                        opacity: 0.5 + 0.5 * Math.max(dot.lit, dotArea.containsMouse ? 1 : 0)
                    }
                    MouseArea {
                        id: dotArea
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        enabled: grid.sv.fx.grid
                        onClicked: grid.pg = dot.index
                    }
                }
            }
        }
    }

    // ---- a folder's dialog (AppFolderDialog, .app-folder-dialog): a card over
    // the dimmed grid, its name at the top, its apps in pages of up to four
    // by three; it grows in from its middle (200 ms)
    property int folder: -1
    readonly property var fapps: folder >= 0 ? members(apps[folder]) : []
    property int fpg: 0
    property real fpage: fpg
    Behavior on fpage { NumberAnimation { duration: 300; easing.type: Easing.OutCubic } }
    readonly property int fcols: Math.min(cols, 4)
    readonly property int frows: 3
    readonly property int fper: fcols * frows
    readonly property int fpages: Math.max(Math.ceil(fapps.length / fper), 1)
    readonly property int fpad: 24
    readonly property int fhead: 64
    readonly property int fdots: fpages > 1 ? 28 : 0
    readonly property real fw: 2 * fpad + fcols * item + (fcols - 1) * csp
    readonly property real fh: fpad + fhead + frows * item + (frows - 1) * rsp + fdots + fpad
    property real ft: folder >= 0 ? 1 : 0
    Behavior on ft { NumberAnimation { duration: 200; easing.type: Easing.OutQuad } }
    // (kept while it leaves: the folder shown last)
    property var shownApps: []
    property string shownName: ""
    onFolderChanged: {
        editing = false;
        fkf = -1;
        if (folder >= 0) {
            // (worked out here: a binding on `folder` may not have run yet)
            shownApps = members(apps[folder]);
            shownName = (apps[folder] || {}).n || "";
        }
    }
    // (read again after an edit: the open folder as it is now)
    onAppsChanged: {
        if (folder >= 0 && folder < apps.length && apps[folder].k === 1) {
            shownApps = members(apps[folder]);
            if (!editing) {
                shownName = apps[folder].n || "";
            }
        } else if (folder >= 0) {
            folder = -1;
        }
    }

    Item {
        anchors.fill: parent
        visible: grid.ft > 0.01
        Rectangle {
            anchors.fill: parent
            color: "black"
            opacity: 0.45 * grid.ft
        }
        MouseArea {
            anchors.fill: parent
            enabled: grid.folder >= 0
            onClicked: grid.folder = -1
            onWheel: (wheel) => grid.turn(wheel.angleDelta.y > 0 || wheel.angleDelta.x > 0 ? -1 : 1)
        }
        Rectangle {
            id: card
            width: grid.fw
            height: grid.fh
            x: Math.round(grid.sv.dashW + grid.pw / 2 - width / 2)
            y: Math.round(grid.gy + grid.ph / 2 - height / 2)
            radius: grid.th.radius * 5.5
            color: grid.th.overlayBg
            opacity: grid.ft
            scale: 0.9 + 0.1 * grid.ft
            // (a press on the card is not one outside it)
            MouseArea { anchors.fill: parent }
            readonly property real by: grid.fpad + grid.fhead / 2 - 8
            Text {
                visible: !grid.editing
                x: grid.fpad + 104
                y: card.by - height / 2
                width: card.width - 2 * grid.fpad - 208
                text: grid.shownName
                elide: Text.ElideRight
                horizontalAlignment: Text.AlignHCenter
                color: grid.th.systemFg
                font.family: grid.th.font
                font.pixelSize: 22
                font.bold: true
            }
            // the entry renaming it
            Item {
                visible: grid.editing
                x: grid.fpad + 104
                y: card.by - 20
                width: card.width - 2 * grid.fpad - 208
                height: 40
                Rectangle {
                    anchors.fill: parent
                    radius: 12
                    color: grid.th.systemFg
                    opacity: 0.1
                }
                Rectangle {
                    anchors.fill: parent
                    radius: 12
                    color: "transparent"
                    border.width: 2
                    border.color: Qt.rgba(grid.th.accent.r, grid.th.accent.g, grid.th.accent.b, 0.8)
                }
                TextInput {
                    id: nameInput
                    x: 14
                    width: parent.width - 28
                    anchors.verticalCenter: parent.verticalCenter
                    clip: true
                    color: grid.th.systemFg
                    selectionColor: grid.th.accent
                    font.family: grid.th.font
                    font.pixelSize: 18
                    onAccepted: grid.commitRename()
                    Keys.onEscapePressed: (event) => {
                        grid.cancelRename();
                        event.accepted = true;
                    }
                    Text {
                        visible: nameInput.text.length === 0
                        text: "Type new folder name"
                        color: grid.th.systemFg
                        opacity: 0.5
                        font: nameInput.font
                    }
                }
            }
            // rename (pressed again it keeps the name) and delete
            Repeater {
                model: 2
                delegate: Item {
                    id: fbutton
                    required property int index
                    x: card.width - grid.fpad - 40 - index * 48
                    y: card.by - 20
                    width: 40
                    height: 40
                    Rectangle {
                        anchors.fill: parent
                        radius: 20
                        color: grid.th.systemFg
                        opacity: 0.1 + (fbArea.containsMouse ? 0.1 : 0) + (fbutton.index === 0 && grid.editing ? 0.25 : 0)
                    }
                    Kirigami.Icon {
                        anchors.centerIn: parent
                        width: 16
                        height: 16
                        // (Adwaita's own, beside this file: an icon theme without
                        // the symbolic ones gave the coloured trash, a square as a mask)
                        source: Qt.resolvedUrl(fbutton.index === 0 ? "document-edit-symbolic.svg" : "user-trash-symbolic.svg")
                        isMask: true
                        color: grid.th.systemFg
                    }
                    MouseArea {
                        id: fbArea
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        enabled: grid.folder >= 0
                        onClicked: {
                            if (fbutton.index === 1) {
                                const k = grid.folder;
                                grid.folder = -1;
                                grid.sv.fx.editFolders({ op: "delete", k: k });
                            } else if (grid.editing) {
                                grid.commitRename();
                            } else {
                                grid.startRename();
                            }
                        }
                    }
                }
            }
            Item {
                x: grid.fpad
                y: grid.fpad + grid.fhead
                width: card.width - 2 * grid.fpad
                height: grid.frows * grid.item + (grid.frows - 1) * grid.rsp
                clip: true
                Repeater {
                    model: grid.shownApps.length
                    delegate: Item {
                        id: member
                        required property int index
                        readonly property var entry: grid.shownApps[index] || ({})
                        readonly property int onPage: Math.floor(index / grid.fper)
                        readonly property int k: index - onPage * grid.fper
                        x: (k % grid.fcols) * (grid.item + grid.csp) + (onPage - grid.fpage) * (card.width - 2 * grid.fpad + grid.csp)
                        y: Math.floor(k / grid.fcols) * (grid.item + grid.rsp)
                        width: grid.item
                        height: grid.item
                        opacity: grid.dragging && grid.dragMember === index ? 0.3 : 1
                        Rectangle {
                            anchors.fill: parent
                            radius: grid.th.radius * 3
                            color: grid.mixColor(grid.th.overlayBg, grid.th.systemFg, memberArea.pressed ? 0.09 : 0.075)
                            opacity: memberArea.containsMouse && !grid.dragging ? 1 : 0
                        }
                        FocusRing {
                            visible: grid.fkf === member.index
                        }
                        Kirigami.Icon {
                            x: (grid.item - grid.icon) / 2
                            y: grid.th.padding * 2
                            width: grid.icon
                            height: grid.icon
                            source: member.entry.i || "application-x-executable"
                        }
                        Text {
                            x: grid.th.padding
                            y: grid.th.padding * 2 + grid.icon + grid.th.padding
                            width: grid.item - 2 * grid.th.padding
                            height: grid.line
                            text: member.entry.n || ""
                            elide: Text.ElideRight
                            horizontalAlignment: Text.AlignHCenter
                            verticalAlignment: Text.AlignVCenter
                            color: grid.th.systemFg
                            font.family: grid.th.font
                            font.pixelSize: Math.round(grid.th.fontBase)
                        }
                        MouseArea {
                            id: memberArea
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            preventStealing: true
                            enabled: grid.folder >= 0 && !grid.editing
                            property point from
                            property bool moved: false
                            onPressed: (mouse) => {
                                from = mapToItem(grid, mouse.x, mouse.y);
                                moved = false;
                            }
                            onPositionChanged: (mouse) => {
                                if (!pressed) {
                                    return;
                                }
                                const p = mapToItem(grid, mouse.x, mouse.y);
                                if (!moved && Math.abs(p.x - from.x) + Math.abs(p.y - from.y) > 8) {
                                    moved = true;
                                    grid.dragMember = member.index;
                                    grid.dragIcon = member.entry.i || "application-x-executable";
                                    grid.dragging = true;
                                }
                                if (moved) {
                                    grid.dragX = p.x;
                                    grid.dragY = p.y;
                                }
                            }
                            onReleased: {
                                if (!moved) {
                                    grid.launch(grid.folder + "/" + member.index);
                                    return;
                                }
                                // out of the card: out of the folder (and the dialog closes)
                                const c = card.mapFromItem(grid, grid.dragX, grid.dragY);
                                if (c.x < 0 || c.y < 0 || c.x >= card.width || c.y >= card.height) {
                                    const k = grid.folder, j = grid.dragMember;
                                    grid.folder = -1;
                                    grid.sv.fx.editFolders({ op: "out", k: k, j: j });
                                }
                                grid.endDrag();
                            }
                        }
                    }
                }
            }
            Row {
                visible: grid.fpages > 1
                anchors.horizontalCenter: parent.horizontalCenter
                y: card.height - grid.fpad - 22
                Repeater {
                    model: grid.fpages
                    delegate: Item {
                        id: fdot
                        required property int index
                        readonly property real lit: Math.max(0, Math.min(1, 1 - Math.abs(index - grid.fpage)))
                        width: 10 + 2 * grid.th.padding * 2
                        height: 22
                        Rectangle {
                            anchors.centerIn: parent
                            width: 10 * (2 / 3 + fdot.lit / 3)
                            height: width
                            radius: width / 2
                            color: grid.th.systemFg
                            opacity: 0.5 + 0.5 * fdot.lit
                        }
                        MouseArea {
                            anchors.fill: parent
                            cursorShape: Qt.PointingHandCursor
                            onClicked: grid.fpg = fdot.index
                        }
                    }
                }
            }
        }
    }

    // ---- the app being carried
    Kirigami.Icon {
        visible: grid.dragging
        x: grid.dragX - width / 2
        y: grid.dragY - height / 2
        width: grid.icon
        height: grid.icon
        opacity: 0.9
        source: grid.dragIcon
    }

    // ---- the menu (Flamingo's; GNOME makes folders only by dragging): a
    // popover's look, 17 em wide, rows 36 px; it fades in, 4 px down, in 150 ms
    PopupMenu {
        th: grid.th
        rows: grid.menuRows
        shown: grid.menuFor > -3
        ax: grid.menuX
        ay: grid.menuY
        side: 2
        minY: grid.sv.topY
        rowH: 36
        fixedWidth: Math.round(17 * grid.th.fontBase)
        rise: 4
        onPicked: (i) => grid.pick(grid.menuRows[i])
        onDismissed: grid.menuFor = -3
    }
}
