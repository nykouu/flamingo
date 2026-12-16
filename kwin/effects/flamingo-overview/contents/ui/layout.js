// Where each window goes in the overview: gnome-shell 51's
// js/ui/workspace.js (WorkspaceLayout, UnalignedLayoutStrategy), as
// parts/overview/layout.plm has it for pleamar-wm, written here as GNOME
// wrote it. Windows sorted by their centre's height, rows filled greedily
// (_keepSameRow), row counts tried from one up while the column count
// changes and scale and space improve (_isBetterScaleAndSpace), then the
// slots placed row by row (computeWindowSlots).
// SPDX-License-Identifier: GPL-2.0-or-later (gnome-shell's algorithm)
.pragma library

var MAX_SCALE = 0.95;          // WINDOW_PREVIEW_MAXIMUM_SCALE
var SPACE_WEIGHT = 0.1;        // LAYOUT_SPACE_WEIGHT
var SCALE_WEIGHT = 1;          // LAYOUT_SCALE_WEIGHT

// which windows the overview shows (the shell's own surfaces and
// everything that is not a program's window stay out)
function wanted(w) {
    return w && w.normalWindow && !w.popupWindow && !w.skipSwitcher && !w.skipTaskbar && !w.minimized && !w.deleted && !w.transient;
}

function on(w, desk) {
    if (w.onAllDesktops || !w.desktops || w.desktops.length === 0) {
        return true;
    }
    for (var i = 0; i < w.desktops.length; i++) {
        if (w.desktops[i] === desk) {
            return true;
        }
    }
    return false;
}

// a file's path as a URL an Image takes (spaces, #, ? and the rest escaped)
function fileUrl(path) {
    // (a file's whole path only: a bare icon name is not one)
    if (!path || String(path).charAt(0) !== "/") {
        return "";
    }
    return "file://" + String(path).split("/").map(encodeURIComponent).join("/");
}

function winScale(win, monitorHeight) {
    // _computeWindowScale: small windows are shown a little larger
    var ratio = win.h / monitorHeight;
    return 1.5 + (1 - 1.5) * ratio;
}

function computeLayout(sorted, numRows, monitorHeight) {
    var total = 0, i;
    for (i = 0; i < sorted.length; i++) {
        total += sorted[i].w * winScale(sorted[i], monitorHeight);
    }
    var ideal = total / numRows;
    var rows = [], idx = 0;
    for (i = 0; i < numRows; i++) {
        var row = { windows: [], fullWidth: 0, fullHeight: 0 };
        rows.push(row);
        for (; idx < sorted.length; idx++) {
            var win = sorted[idx];
            var s = winScale(win, monitorHeight);
            var width = win.w * s, height = win.h * s;
            row.fullHeight = Math.max(row.fullHeight, height);
            var keep = row.fullWidth + width <= ideal
                || Math.abs(1 - (row.fullWidth + width) / ideal) < Math.abs(1 - row.fullWidth / ideal);
            if (keep || i === numRows - 1) {
                row.windows.push(win);
                row.fullWidth += width;
            } else {
                break;
            }
        }
    }
    var gridHeight = 0, maxRow = rows[0];
    for (i = 0; i < rows.length; i++) {
        if (rows[i].fullWidth > maxRow.fullWidth) {
            maxRow = rows[i];
        }
        gridHeight += rows[i].fullHeight;
    }
    return { rows: rows, numRows: numRows, maxColumns: maxRow.windows.length,
             gridWidth: maxRow.fullWidth, gridHeight: gridHeight };
}

function scaleAndSpace(layout, area, sp) {
    var hsp = (layout.maxColumns - 1) * sp, vsp = (layout.numRows - 1) * sp;
    var scale = Math.min((area.width - hsp) / Math.max(layout.gridWidth, 1),
                         (area.height - vsp) / Math.max(layout.gridHeight, 1), MAX_SCALE);
    layout.scale = scale;
    layout.space = ((layout.gridWidth * scale + hsp) * (layout.gridHeight * scale + vsp))
        / Math.max(area.width * area.height, 1);
}

function better(old, cur) {
    if (!old) {
        return true;
    }
    var spacePower = (cur.space - old.space) * SPACE_WEIGHT;
    var scalePower = (cur.scale - old.scale) * SCALE_WEIGHT;
    if (cur.scale > old.scale && cur.space > old.space) {
        return true;
    } else if (cur.scale > old.scale && cur.space <= old.space) {
        return scalePower > spacePower;
    } else if (cur.scale <= old.scale && cur.space > old.space) {
        return scalePower < spacePower;
    }
    return false;
}

// wins: [{ id, x, y, w, h }] as they are on the desktop; area: { x, y,
// width, height }, the workspace's card; sp: the spacing between previews;
// monitorHeight: for the small-window scale.
// Returns { id: { x, y, width, height } }.
function compute(wins, area, sp, monitorHeight) {
    var out = {};
    if (!wins || wins.length === 0 || area.width <= 0 || area.height <= 0) {
        return out;
    }
    var sorted = wins.slice().sort(function (a, b) {
        return (a.y + a.h / 2) - (b.y + b.h / 2);
    });
    var best = null, lastColumns = -1;
    for (var numRows = 1; ; numRows++) {
        var numColumns = Math.ceil(sorted.length / numRows);
        if (numColumns === lastColumns) {
            break;
        }
        var layout = computeLayout(sorted, numRows, monitorHeight);
        scaleAndSpace(layout, area, sp);
        if (!better(best, layout)) {
            break;
        }
        best = layout;
        lastColumns = numColumns;
    }
    var rows = best.rows, scale = best.scale, i, j, row;
    var heightWithoutSpacing = 0;
    for (i = 0; i < rows.length; i++) {
        row = rows[i];
        row.width = row.fullWidth * scale;
        row.height = row.fullHeight * scale;
        // (_sortRow: left to right as they are on the desktop)
        row.windows.sort(function (a, b) { return (a.x + a.w / 2) - (b.x + b.w / 2); });
        heightWithoutSpacing += row.height;
    }
    var vSpacing = (rows.length - 1) * sp;
    var addV = Math.min(1, (area.height - vSpacing) / Math.max(heightWithoutSpacing, 1));
    var compensation = 0, y = 0;
    for (i = 0; i < rows.length; i++) {
        row = rows[i];
        var hSpacing = Math.max(row.windows.length - 1, 0) * sp;
        var addH = Math.min(1, (area.width - hSpacing) / Math.max(row.width, 1));
        if (addH < addV) {
            row.add = addH;
            compensation += (addV - addH) * row.height;
        } else {
            row.add = addV;
        }
        row.x = area.x + Math.max(area.width - (row.width * row.add + hSpacing), 0) / 2;
        row.y = area.y + Math.max(area.height - (heightWithoutSpacing + vSpacing), 0) / 2 + y;
        y += row.height * row.add + sp;
    }
    compensation /= 2;
    for (i = 0; i < rows.length; i++) {
        row = rows[i];
        var rowY = row.y + compensation, rowHeight = row.height * row.add, x = row.x;
        for (j = 0; j < row.windows.length; j++) {
            var win = row.windows[j];
            var s = scale * winScale(win, monitorHeight) * row.add;
            var cellW = win.w * s, cellH = win.h * s;
            s = Math.min(s, MAX_SCALE);
            var cloneW = win.w * s, cloneH = win.h * s;
            var cloneX = x + (cellW - cloneW) / 2;
            var cloneY = rows.length === 1 ? rowY + (rowHeight - cloneH) / 2 : rowY + rowHeight - cellH;
            out[win.id] = { x: Math.floor(cloneX), y: Math.floor(cloneY), width: cloneW, height: cloneH };
            x += cellW + sp;
        }
    }
    return out;
}
