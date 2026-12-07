import QtQuick
QtObject {
    id: dc
    property string service
    property string path
    property string dbusInterface
    property string method
    property var arguments: []
    signal finished(var returnValue)
    signal failed()
    function call() {
        console.log("DBUS", method, JSON.stringify(arguments));
        Workspace.lastTell = { method: method, arguments: dc.arguments };
        Workspace.tells = Workspace.tells.concat([{ method: method, arguments: dc.arguments }]);
        if (method === "State") { finished([JSON.stringify(Workspace.shellState)]); }
        else if (method === "isEffectLoaded") { finished([Workspace.kwinSlide]); }
        else if (method === "SearchResults") { finished([JSON.stringify(Workspace.searchResults)]); }
        else if (method === "Apps") { finished([JSON.stringify(Workspace.shellApps)]); }
        else if (method === "FolderEdit") { Workspace.lastEdit = JSON.parse(dc.arguments[0]); }
        else if (method === "FolderOpen") { const v = Workspace.folderOpen; Workspace.folderOpen = ""; finished([v]); }
    }
}
