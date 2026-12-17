// Flamingo's lock screen for Plasma (kwin/lockscreen/org.flamingo.lockscreen),
// outside kscreenlocker: its LockUi with a stand-in for the authenticator
// ("right" is the password). Says "ALL OK" or what failed, and leaves
// pictures of the clock, the prompt and a failed try in the folder given.
//   run.sh lock [DIR]
import QtQuick
import QtQuick.Window

Window {
    id: win
    width: 1280; height: 800
    visible: true
    property string out: Qt.application.arguments[Qt.application.arguments.length - 1]
    property int fails: 0
    function check(ok, what) { if (!ok) { console.log("FAIL", what); fails++ } }

    QtObject {
        id: fake
        signal failed(int kind)
        signal succeeded()
        signal promptForSecretChanged()
        property bool unlocked: false
        property bool pamTimeout: false
        property int asked: 0
        property bool stopped: false
        function startAuthenticating() { asked++ }
        function stopAuthenticating() { stopped = true }
        function respond(p) { if (p === "right") { unlocked = true; succeeded() } else failed(0) }
    }

    Loader {
        id: ld
        anchors.fill: parent
        onLoaded: item.forceActiveFocus()
        // (LockUi's `auth` is required: given as it is made)
        Component.onCompleted: setSource(Qt.application.arguments[Qt.application.arguments.length - 2], { auth: fake, userName: "Flamingo Test" })
    }

    function shot(name, next) {
        ld.item.grabToImage(function (r) { r.saveToFile(win.out + "/" + name + ".png"); next() })
    }

    SequentialAnimation {
        running: ld.status === Loader.Ready
        PauseAnimation { duration: 600 }
        ScriptAction { script: {
            check(!ld.item.prompt, "starts on the clock")
            // (the stand-in player, kwin/tests/stubs/org/kde/plasma/private/mpris)
            check(ld.item.mediaCard !== null && ld.item.mediaCard.visible, "the media card is shown")
            win.shot("lock-clock", function () {})
        } }
        // (programs left out of the card: Excluded Programs)
        PauseAnimation { duration: 700 }
        ScriptAction { script: { ld.item.mediaCard.without = ["zen"] } }
        PauseAnimation { duration: 300 }
        ScriptAction { script: {
            check(ld.item.mediaCard.shown.track === "Playing", "left out: the one playing of the rest")
            ld.item.mediaCard.without = ["zen", "radio"]
        } }
        PauseAnimation { duration: 300 }
        ScriptAction { script: {
            check(ld.item.mediaCard.shown.track === "Paused", "left out by its name: the paused one")
            ld.item.mediaCard.without = ["zen", "radio", "org.test.music"]
        } }
        PauseAnimation { duration: 300 }
        ScriptAction { script: {
            check(!ld.item.mediaCard.visible, "all left out: no card")
            ld.item.mediaCard.without = []
        } }
        PauseAnimation { duration: 2600 }
        ScriptAction { script: {
            check(ld.item.mediaCard.visible, "none left out: the card again")
            check(ld.item.hint, "the hint after 4 s")
            ld.item.showPrompt()
        } }
        PauseAnimation { duration: 500 }
        ScriptAction { script: {
            check(ld.item.prompt && ld.item.p > 0.99, "the prompt is up")
            check(fake.asked > 0, "the authenticator was asked")
            win.shot("lock-prompt", function () {})
        } }
        PauseAnimation { duration: 200 }
        ScriptAction { script: {
            ld.item.children.length  // (keep the item alive)
            var e = null
            // the entry: type a wrong password and submit
            ld.item.pending = ""
            ld.item.submit()        // (empty: nothing)
            check(!ld.item.busy, "an empty password is not sent")
        } }
        ScriptAction { script: {
            // write in the entry as typing would
            var findEntry = function (it) {
                if (it.echoMode !== undefined && it.passwordCharacter !== undefined) return it
                for (var i = 0; i < it.children.length; i++) { var f = findEntry(it.children[i]); if (f) return f }
                return null
            }
            var en = findEntry(ld.item)
            check(en !== null, "the entry exists")
            en.text = "wrong"
            ld.item.submit()
            check(ld.item.fail && !ld.item.busy, "a wrong password fails")
        } }
        PauseAnimation { duration: 400 }
        ScriptAction { script: { win.shot("lock-failed", function () {}) } }
        PauseAnimation { duration: 300 }
        ScriptAction { script: {
            ld.item.backToClock()
            check(!ld.item.prompt, "Escape goes back to the clock")
            console.log(win.fails === 0 ? "ALL OK" : "FAILED " + win.fails)
            Qt.quit()
        } }
    }
}
