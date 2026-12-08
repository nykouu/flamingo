// Flamingo's lock screen for Plasma: kscreenlocker_greet loads this file
// (lockscreen/LockScreen.qml of the shell package plasmashellrc [Shell]
// ShellPackage names: org.flamingo.lockscreen, which tools/plasma-lock.py
// installs and names; the rest of the package falls back to Plasma's own
// desktop shell). The greeter gives it authenticator, kscreenlocker_userName
// and kscreenlocker_userImage. If it fails to load, kscreenlocker shows its
// built-in lock screen instead: never a way in.
import QtQuick

FocusScope {
    id: root
    // (what kscreenlocker looks for on the root)
    property bool debug: false
    property string notification
    property bool viewVisible: false
    signal clearPassword()
    signal notificationRepeated()

    implicitWidth: 800
    implicitHeight: 600

    LockUi {
        anchors.fill: parent
        auth: authenticator
        userName: kscreenlocker_userName
        userImage: kscreenlocker_userImage
        focus: true
        Component.onCompleted: forceActiveFocus()
    }
}
