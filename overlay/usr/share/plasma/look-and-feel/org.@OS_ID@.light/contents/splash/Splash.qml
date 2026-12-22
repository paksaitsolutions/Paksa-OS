import QtQuick 2.15

Rectangle {
    id: root
    color: "#060d16"
    property int stage
    Column {
        anchors.centerIn: parent
        spacing: 40
        Image {
            anchors.horizontalCenter: parent.horizontalCenter
            source: "images/watermark.png"
        }
        Rectangle {
            anchors.horizontalCenter: parent.horizontalCenter
            width: 200; height: 3; radius: 2; color: "#26ffffff"
            Rectangle {
                height: parent.height; radius: 2; color: "@ACCENT@"
                width: parent.width * Math.min(1, root.stage / 6)
                Behavior on width { NumberAnimation { duration: 250; easing.type: Easing.OutQuad } }
            }
        }
    }
}
