/*
    The overview's search results (gnome-shell 51 js/ui/search.js;
    _search-results.scss), as Flamingo's own draw them (parts/overview/
    appgrid.plm, GNOME 51's look): under the search entry, a card with the
    apps found (96 px icons, their names, the first selected), then a card
    per search provider: the provider (its 32 px icon, its name and "N more")
    at the start, its results (a 24 px icon, the name, the description in
    the insensitive colour) beside it. "No results." when there are none.

    What is typed and found is the shell's (logic/apps.luau, logic/
    searchprov.luau, through Core.qml's query and results); one chosen is the
    shell's to open (SearchActivate). The keys: Enter opens the selected one;
    Down, Up, Tab and the arrows move the selection (ScreenView asks navKey).
    Both looks, as mainline: the redesigned flyouts' one panel (the
    default; parts/overview/appgrid.plm sn.*) and, with Legacy Flyouts on,
    GNOME 51's cards.

    SPDX-License-Identifier: GPL-3.0-or-later
*/

import QtQuick
import org.kde.kirigami as Kirigami
import "layout.js" as Layout

Item {
    id: search

    property var sv                 // the ScreenView
    readonly property var th: sv.th
    readonly property var res: sv.fx.results || ({})
    readonly property var apps: res.apps || []
    readonly property var secs: res.secs || []
    readonly property int na: Math.min(apps.length, 8)
    // every result in order: the apps, then each provider's rows
    readonly property var flat: {
        const out = [];
        for (let i = 0; i < na; i++) {
            out.push({ k: "app", i: i });
        }
        let n = 0;
        for (let s = 0; s < secs.length; s++) {
            const rows = secs[s].rows || [];
            for (let j = 0; j < rows.length; j++) {
                out.push({ k: "res", i: n++, s: s, j: j });
            }
        }
        return out;
    }
    // Settings › Appearance › More › Legacy Flyouts (the shell's state)
    readonly property bool legacy: sv.shell.legacy === true
    // the selected one (the first, until the keys move it; a ring once they have)
    property int sel: 0
    property bool keyed: false
    onFlatChanged: sel = Math.min(sel, Math.max(flat.length - 1, 0))
    Connections {
        target: search.sv.fx
        function onQueryChanged() { search.sel = 0; search.keyed = false; }
    }
    function open(n) {
        const f = flat[n];
        if (f) {
            sv.fx.activate(f.k, f.i);
        }
    }
    function navKey(key) {
        const n = flat.length;
        if (key === Qt.Key_Return || key === Qt.Key_Enter) {
            if (n > 0) {
                open(sel);
            }
            return true;
        }
        if (n === 0) {
            return false;
        }
        keyed = true;
        if (key === Qt.Key_Tab) {
            sel = (sel + 1) % n;
        } else if (key === Qt.Key_Down) {
            // from the apps' row down to the providers' first row, then row by row
            sel = sel < na ? (na < n ? na : sel) : Math.min(sel + 1, n - 1);
        } else if (key === Qt.Key_Up) {
            sel = sel > na ? sel - 1 : 0;
        } else if (key === Qt.Key_Right && sel < na) {
            sel = Math.min(sel + 1, na - 1);
        } else if (key === Qt.Key_Left && sel < na) {
            sel = Math.max(sel - 1, 0);
        } else {
            return false;
        }
        return true;
    }
    function iconUrl(i) {
        return i && i.charAt(0) === "/" ? Layout.fileUrl(i) : (i || "application-x-executable");
    }

    // ---- parts/overview/appgrid.plm sr.*, sp.*
    readonly property real line: Math.round(th.fontBase * 1.25)
    readonly property real item: 96 + 2 * th.padding * 2
    readonly property real cw: Math.min(1044, width - 2 * th.margin) - 2 * th.margin * 3
    readonly property real cx: Math.round(width / 2 - cw / 2)
    readonly property real pad: th.padding * 2
    readonly property real cr: th.modalRadius * 1.5
    readonly property real tileH: 96 + th.padding * 5 + line + th.padding * 2
    readonly property real y0: sv.topY + sv.searchH + sv.spacing * 2
    readonly property real ah: na > 0 ? tileH + 2 * pad + th.padding * 3 : 0
    readonly property real rh: 24 + 2 * th.padding * 2               // a provider's result
    readonly property real rs: th.padding
    readonly property real pw: 32 + th.padding * 2 + 120 + 2 * th.padding * 2
    readonly property real lx: cx + pad + pw + th.margin
    readonly property real lw: cw - 2 * pad - pw - th.margin

    anchors.fill: parent
    opacity: sv.fx.sr

    // (GNOME 51's: a press beside the results is not one on the empty
    // overview; the redesigned panel lies over the windows, which take theirs)
    MouseArea { anchors.fill: parent; enabled: search.legacy; onClicked: search.sv.fx.close() }

    Text {
        visible: search.flat.length === 0 && search.res.done === true && search.res.q === search.sv.fx.query
        x: 0
        width: search.width
        y: search.y0 + 60 - height / 2
        horizontalAlignment: Text.AlignHCenter
        text: "No results."
        color: search.th.systemFg
        opacity: 0.8
        font.family: search.th.font
        font.pixelSize: 20
        font.bold: true
    }

    // ---- GNOME 51's (Legacy Flyouts): a card for the apps, a card per provider
    Item {
        anchors.fill: parent
        visible: search.legacy
        // the apps found
        Rectangle {
            visible: search.na > 0
            x: search.cx
            y: search.y0
            width: search.cw
            height: search.tileH + 2 * search.pad
            radius: search.cr
            color: search.th.overlayBg
        }
        Repeater {
            model: search.na
            delegate: Item {
                id: app
                required property int index
                readonly property var entry: search.apps[index] || ({})
                x: search.cx + search.pad + index * (search.item + 12)
                y: search.y0 + search.pad
                width: search.item
                height: search.tileH
                Rectangle {
                    anchors.fill: parent
                    radius: search.th.radius * 3
                    color: search.th.systemFg
                    opacity: 0.1 * ((appArea.containsMouse || search.sel === app.index) ? 1 : 0)
                }
                Rectangle {
                    visible: search.keyed && search.sel === app.index
                    anchors.fill: parent
                    anchors.margins: 1
                    radius: search.th.radius * 3 - 1
                    color: "transparent"
                    border.width: 2
                    border.color: Qt.rgba(search.th.accent.r, search.th.accent.g, search.th.accent.b, 0.8)
                }
                Kirigami.Icon {
                    x: search.th.padding * 2
                    y: search.th.padding * 2
                    width: 96
                    height: 96
                    source: search.iconUrl(app.entry.i)
                }
                Text {
                    x: search.th.padding
                    width: parent.width - 2 * search.th.padding
                    y: search.th.padding * 2 + 96 + search.th.padding
                    height: search.line
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                    elide: Text.ElideRight
                    text: app.entry.n || ""
                    color: search.th.systemFg
                    font.family: search.th.font
                    font.pixelSize: Math.round(search.th.fontBase)
                }
                MouseArea {
                    id: appArea
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: search.sv.fx.activate("app", app.index)
                }
            }
        }

        // the providers: a card each
        Repeater {
            model: search.secs.length
            delegate: Item {
                id: sec
                required property int index
                readonly property var entry: search.secs[index] || ({})
                readonly property var rows: entry.rows || []
                // (the rows before this section's, for its place)
                readonly property int before: {
                    let n = 0;
                    for (let s = 0; s < index; s++) {
                        n += (search.secs[s].rows || []).length;
                    }
                    return n;
                }
                readonly property real cy: search.y0 + search.ah + index * (2 * search.pad + search.th.padding * 3 - search.rs)
                                           + before * (search.rh + search.rs)
                readonly property real ch: 2 * search.pad + rows.length * (search.rh + search.rs) - search.rs
                anchors.fill: parent
                Rectangle {
                    x: search.cx
                    y: sec.cy
                    width: search.cw
                    height: sec.ch
                    radius: search.cr
                    color: search.th.overlayBg
                }
                // the provider: its own search for the terms
                Item {
                    x: search.cx + search.pad
                    y: sec.cy + search.pad
                    width: search.pw
                    height: 32 + 2 * search.th.padding * 2
                    Rectangle {
                        anchors.fill: parent
                        radius: search.th.radius * 1.65
                        color: search.th.systemFg
                        opacity: provArea.pressed ? 0.15 : (provArea.containsMouse ? 0.1 : 0)
                    }
                    Kirigami.Icon {
                        x: search.th.padding * 2
                        y: search.th.padding * 2
                        width: 32
                        height: 32
                        source: search.iconUrl(sec.entry.icon)
                    }
                    Text {
                        x: search.th.padding * 2 + 32 + search.th.padding * 2
                        width: 120
                        y: search.th.padding * 2 + ((sec.entry.more || 0) > 0 ? 8 : 16) - height / 2
                        elide: Text.ElideRight
                        text: sec.entry.name || ""
                        color: search.th.systemFg
                        font.family: search.th.font
                        font.pixelSize: Math.round(search.th.fontBase)
                    }
                    Text {
                        visible: (sec.entry.more || 0) > 0
                        x: search.th.padding * 2 + 32 + search.th.padding * 2
                        width: 120
                        y: search.th.padding * 2 + 26 - height / 2
                        elide: Text.ElideRight
                        text: (sec.entry.more || 0) + " more"
                        color: search.th.systemFg
                        font.family: search.th.font
                        font.pixelSize: Math.round(search.th.fontBase)
                    }
                    MouseArea {
                        id: provArea
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: search.sv.fx.activate("more", sec.index)
                    }
                }
                Repeater {
                    model: sec.rows.length
                    delegate: Item {
                        id: row
                        required property int index
                        readonly property var entry: sec.rows[index] || ({})
                        readonly property int at: search.na + sec.before + index
                        x: search.lx
                        y: sec.cy + search.pad + index * (search.rh + search.rs)
                        width: search.lw
                        height: search.rh
                        Rectangle {
                            anchors.fill: parent
                            radius: search.th.radius * 1.65
                            color: search.th.systemFg
                            opacity: rowArea.pressed ? 0.15 : ((rowArea.containsMouse || search.sel === row.at) ? 0.1 : 0)
                        }
                        Rectangle {
                            visible: search.keyed && search.sel === row.at
                            anchors.fill: parent
                            anchors.margins: 1
                            radius: search.th.radius * 1.65 - 1
                            color: "transparent"
                            border.width: 2
                            border.color: Qt.rgba(search.th.accent.r, search.th.accent.g, search.th.accent.b, 0.8)
                        }
                        Kirigami.Icon {
                            x: search.th.padding * 2
                            y: search.rh / 2 - 12
                            width: 24
                            height: 24
                            source: search.iconUrl(row.entry.i)
                        }
                        Text {
                            x: search.th.padding * 2 + 24 + search.th.padding * 2
                            width: search.lw * 0.45
                            anchors.verticalCenter: parent.verticalCenter
                            elide: Text.ElideRight
                            text: row.entry.t || ""
                            color: search.th.systemFg
                            font.family: search.th.font
                            font.pixelSize: Math.round(search.th.fontBase)
                        }
                        Text {
                            x: search.th.padding * 2 + 24 + search.th.padding * 2 + search.lw * 0.45 + search.th.padding
                            width: search.lw * 0.55 - 24 - search.th.padding * 7
                            anchors.verticalCenter: parent.verticalCenter
                            elide: Text.ElideRight
                            text: row.entry.d || ""
                            color: search.th.systemFg
                            opacity: 0.5                                    // shell.insensitive_fg_color
                            font.family: search.th.font
                            font.pixelSize: Math.round(search.th.fontBase)
                        }
                        MouseArea {
                            id: rowArea
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: search.sv.fx.activate("res", row.at - search.na)
                        }
                    }
                }
            }
        }
    }

    // ---- the redesigned flyouts' (Flamingo's default; parts/overview/appgrid.plm
    // sn.*): one panel under the entry, the apps in a row of tiles, the
    // calculator's answer in a card of its own, then each provider: its name,
    // a "Search in …" button (its own search), its results in a card
    readonly property real snW: Math.min(880, cw)
    readonly property real snX: Math.round(width / 2 - snW / 2)
    readonly property real snPad: th.padding * 4
    readonly property real snItem: 112
    readonly property real snTh: th.padding * 2 + 64 + th.padding + line + th.padding * 2
    readonly property int snCols: Math.max(0, Math.min(na, Math.floor((snW - 2 * snPad) / snItem)))
    readonly property real snAx: Math.round(width / 2 - snCols * snItem / 2)
    readonly property real snAh: na > 0 ? snTh + snPad : 0
    readonly property real snRh: 24 + th.padding * 4 + 12
    readonly property real snHh: 44
    readonly property real snGap: th.padding * 3
    readonly property real snCex: 32
    readonly property real snY0: y0 + snPad + snAh
    readonly property real snIw: snW - 2 * snPad
    readonly property real snIx: snX + snPad
    // where each section and each result goes
    readonly property var snLay: {
        const secsOut = [], rowsOut = [];
        let cb = 0, start = 0, at = na;
        for (let k = 0; k < secs.length; k++) {
            const sec = secs[k], rows = sec.rows || [], calc = sec.calc === true;
            const cy = snY0 + (k - cb) * (snHh + snGap) + cb * snGap + start * snRh + cb * snCex;
            const hd = calc ? 0 : snHh;
            secsOut.push({ k: k, cy: cy, hd: hd, calc: calc, name: sec.name || "", bh: rows.length * snRh + (calc ? snCex : 0) });
            for (let j = 0; j < rows.length; j++) {
                rowsOut.push({ at: at++, ry: cy + hd + j * snRh, rh: snRh + (calc ? snCex : 0), first: j === 0, calc: calc,
                               t: rows[j].t || "", d: rows[j].d || "", i: rows[j].i || "" });
            }
            start += rows.length;
            if (calc) {
                cb++;
            }
        }
        const blocks = (secs.length - cb) * (snHh + snGap) + cb * snGap + start * snRh + cb * snCex;
        return { secs: secsOut, rows: rowsOut, h: snPad + snAh + blocks + (secs.length > 0 ? snPad - snGap : 0) };
    }
    Item {
        anchors.fill: parent
        visible: !search.legacy
        // the panel (system_overlay_bg_color, its shadow 0 4 16)
        Repeater {
            model: search.flat.length > 0 ? 4 : 0
            delegate: Rectangle {
                required property int index
                x: search.snX - index * 2
                y: search.y0 + 4 - index * 2
                width: search.snW + 4 * index
                height: search.snLay.h + 4 * index
                radius: search.cr * 1.5 + 2 * index
                color: "black"
                opacity: search.th.menuShadow / 4
            }
        }
        Rectangle {
            visible: search.flat.length > 0
            x: search.snX
            y: search.y0
            width: search.snW
            height: search.snLay.h
            radius: search.cr * 1.5
            color: search.th.overlayBg
            MouseArea { anchors.fill: parent }
        }
        // the apps
        Repeater {
            model: search.snCols
            delegate: Item {
                id: snApp
                required property int index
                readonly property var entry: search.apps[index] || ({})
                x: search.snAx + index * search.snItem
                y: search.y0 + search.snPad
                width: search.snItem
                height: search.snTh
                Rectangle {
                    anchors.fill: parent
                    radius: search.th.radius * 3
                    color: search.th.systemFg
                    opacity: 0.1 * ((snAppArea.containsMouse || search.sel === snApp.index) ? 1 : 0)
                }
                Rectangle {
                    visible: search.keyed && search.sel === snApp.index
                    anchors.fill: parent
                    anchors.margins: 1
                    radius: search.th.radius * 3 - 1
                    color: "transparent"
                    border.width: 2
                    border.color: Qt.rgba(search.th.accent.r, search.th.accent.g, search.th.accent.b, 0.8)
                }
                Kirigami.Icon {
                    x: search.snItem / 2 - 32
                    y: search.th.padding * 2
                    width: 64
                    height: 64
                    source: search.iconUrl(snApp.entry.i)
                }
                Text {
                    x: search.th.padding
                    width: parent.width - 2 * search.th.padding
                    y: search.th.padding * 2 + 64 + search.th.padding
                    height: search.line
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                    elide: Text.ElideRight
                    text: snApp.entry.n || ""
                    color: search.th.systemFg
                    font.family: search.th.font
                    font.pixelSize: Math.round(search.th.fontBase)
                }
                MouseArea {
                    id: snAppArea
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: search.sv.fx.activate("app", snApp.index)
                }
            }
        }
        // each provider: its card, its heading and "Search in …"
        Repeater {
            model: search.snLay.secs.length
            delegate: Item {
                id: snSec
                required property int index
                readonly property var e: search.snLay.secs[index]
                anchors.fill: parent
                Rectangle {
                    x: search.snIx
                    y: snSec.e.cy + snSec.e.hd
                    width: search.snIw
                    height: snSec.e.bh
                    radius: search.th.radius * 3
                    color: search.th.systemFg
                    opacity: 0.06
                }
                Text {
                    visible: !snSec.e.calc
                    x: search.snIx + search.th.padding
                    width: search.snIw / 2
                    y: snSec.e.cy + search.snHh / 2 - 2 - height / 2
                    elide: Text.ElideRight
                    text: snSec.e.name
                    color: search.th.systemFg
                    font.family: search.th.font
                    font.pixelSize: Math.round(search.th.fontBase)
                    font.bold: true
                }
                Item {
                    visible: !snSec.e.calc
                    x: search.snIx + search.snIw - 170
                    y: snSec.e.cy + 4
                    width: 170
                    height: search.snHh - 14
                    Rectangle {
                        anchors.fill: parent
                        radius: height / 2
                        color: search.th.systemFg
                        opacity: 0.1 + (snMore.containsMouse ? 0.05 : 0) + (snMore.pressed ? 0.05 : 0)
                    }
                    Text {
                        anchors.centerIn: parent
                        width: parent.width - search.th.padding * 3
                        horizontalAlignment: Text.AlignHCenter
                        elide: Text.ElideRight
                        text: "Search in " + snSec.e.name
                        color: search.th.systemFg
                        font.family: search.th.font
                        font.pixelSize: Math.round(search.th.fontBase)
                        font.bold: true
                    }
                    MouseArea {
                        id: snMore
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: search.sv.fx.activate("more", snSec.e.k)
                    }
                }
            }
        }
        // the results: a line above all but each card's first; the
        // calculator's answer large, its question above it
        Repeater {
            model: search.snLay.rows.length
            delegate: Item {
                id: snRow
                required property int index
                readonly property var e: search.snLay.rows[index]
                x: search.snIx
                y: e.ry
                width: search.snIw
                height: e.rh
                Rectangle {
                    visible: !snRow.e.first
                    x: search.th.padding * 2
                    width: parent.width - search.th.padding * 4
                    height: 1
                    color: search.th.systemFg
                    opacity: 0.1
                }
                Rectangle {
                    anchors.fill: parent
                    radius: search.th.radius * 3
                    color: search.th.systemFg
                    opacity: 0.08 * ((snRowArea.containsMouse || search.sel === snRow.e.at) ? 1 : 0) + (snRowArea.pressed ? 0.05 : 0)
                }
                Rectangle {
                    visible: search.keyed && search.sel === snRow.e.at
                    anchors.fill: parent
                    anchors.margins: 1
                    radius: search.th.radius * 3 - 1
                    color: "transparent"
                    border.width: 2
                    border.color: Qt.rgba(search.th.accent.r, search.th.accent.g, search.th.accent.b, 0.8)
                }
                Item {
                    anchors.fill: parent
                    visible: !snRow.e.calc
                    Rectangle {
                        x: search.th.padding * 2
                        y: parent.height / 2 - 20
                        width: 40
                        height: 40
                        radius: search.th.radius * 1.5
                        color: search.th.systemFg
                        opacity: 0.08
                    }
                    Kirigami.Icon {
                        x: search.th.padding * 2 + 8
                        y: parent.height / 2 - 12
                        width: 24
                        height: 24
                        source: search.iconUrl(snRow.e.i)
                    }
                    Text {
                        x: search.th.padding * 4 + 40
                        width: parent.width - 40 - search.th.padding * 7
                        y: parent.height / 2 - 1 - height
                        elide: Text.ElideRight
                        text: snRow.e.t
                        color: search.th.systemFg
                        font.family: search.th.font
                        font.pixelSize: Math.round(search.th.fontBase)
                        font.bold: true
                    }
                    Text {
                        x: search.th.padding * 4 + 40
                        width: parent.width - 40 - search.th.padding * 7
                        y: parent.height / 2 + 2
                        elide: Text.ElideRight
                        text: snRow.e.d
                        color: search.th.systemFg
                        opacity: 0.5
                        font.family: search.th.font
                        font.pixelSize: Math.round(search.th.fontBase)
                    }
                }
                Item {
                    anchors.fill: parent
                    visible: snRow.e.calc
                    Text {
                        width: parent.width - search.th.padding * 6
                        x: search.th.padding * 3
                        y: 24 - height / 2
                        horizontalAlignment: Text.AlignHCenter
                        elide: Text.ElideRight
                        text: snRow.e.d
                        color: search.th.systemFg
                        opacity: 0.5
                        font.family: search.th.font
                        font.pixelSize: Math.round(search.th.fontBase)
                    }
                    Text {
                        width: parent.width - search.th.padding * 6
                        x: search.th.padding * 3
                        y: parent.height / 2 + 12 - height / 2
                        horizontalAlignment: Text.AlignHCenter
                        elide: Text.ElideRight
                        text: snRow.e.t
                        color: search.th.systemFg
                        font.family: search.th.font
                        font.pixelSize: 26
                        font.weight: Font.ExtraBold
                    }
                }
                MouseArea {
                    id: snRowArea
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: search.sv.fx.activate("res", snRow.e.at - search.na)
                }
            }
        }
    }
}
