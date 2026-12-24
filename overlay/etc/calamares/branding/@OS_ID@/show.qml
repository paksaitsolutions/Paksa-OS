import QtQuick 2.15

Rectangle {
    id: show
    color: "#060d16"
    property var lines: [
        "Connected to the internet? Mail, media and other apps are downloading now. Otherwise they come after the first start",
        "Press the Windows key to open the start menu and search",
        "Get more apps from Discover, the app store in the taskbar",
        "Drag a window to a screen edge to snap it into place",
        "Switch between light and dark in System Settings, Global Theme"
    ]
    property int current: 0
    Image { anchors.fill: parent; source: "welcome.png"; fillMode: Image.PreserveAspectCrop; opacity: 0.85 }
    Timer { interval: 7000; running: true; repeat: true; onTriggered: show.current = (show.current + 1) % show.lines.length }
    Text {
        anchors { left: parent.left; right: parent.right; top: parent.top; margins: 48 }
        text: show.lines[show.current]
        color: "white"; font.pixelSize: 26; wrapMode: Text.WordWrap
    }
}
