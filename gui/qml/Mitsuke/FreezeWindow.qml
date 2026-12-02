import QtQuick
import QtQuick.Window
import QtQuick.Controls.Basic as C

// The paused screen: while the sentence key is held, a still picture of the monitor covers the game, so a
// tooltip that would vanish when the mouse moves stays put and can be read word by word.
Window {
    id: fw
    flags: Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus
    color: "black"
    property string source: ""
    property string keyName: "Ctrl"
    property bool shown: false
    property bool screenTranslate: false
    property string screenText: ""
    property string screenStatus: ""

    Image { id: still; anchors.fill: parent; source: fw.source; cache: false; smooth: true; fillMode: Image.Stretch }

    // a quiet edge so it's clear the picture is paused
    Rectangle {
        anchors.fill: parent
        color: "transparent"
        border.width: 2
        border.color: Qt.rgba(1, 1, 1, 0.22)
    }

    ShaderEffectSource {
        id: stillTexture; anchors.fill: parent; sourceItem: still; hideSource: false; live: false; smooth: true
        Connections { target: still; function onStatusChanged() { if (still.status === Image.Ready) stillTexture.scheduleUpdate() } }
    }
    Item {
        anchors.fill: parent
        visible: fw.screenTranslate
        Glass {
            id: panel
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.verticalCenter: parent.verticalCenter
            width: Math.min(parent.width - 48, 760)
            height: Math.min(parent.height - 96, 620)
            radius: 24; inset: 10; shadow: 0.5; shadowSize: 24
            backdrop: stillTexture
            tint: Theme.dark ? Qt.rgba(0.09, 0.10, 0.14, 0.84) : Qt.rgba(0.97, 0.98, 1, 0.84)
            Column {
                anchors.fill: parent; anchors.margins: 26; spacing: 12
                Row {
                    width: parent.width; spacing: 10
                    Icon { name: "translate"; size: 18; color: Theme.accent; anchors.verticalCenter: parent.verticalCenter }
                    Label { text: "Screen translation"; textStyle: "title3"; font.weight: Font.DemiBold; color: Theme.label }
                    Item { width: 1; height: 1 }
                    Label { text: fw.screenStatus; textStyle: "footnote"; color: Theme.label3 }
                }
                Rectangle { width: parent.width; height: 1; color: Theme.separator }
                Flickable {
                    width: parent.width; height: parent.height - 78
                    contentHeight: translated.implicitHeight; clip: true
                    C.ScrollBar.vertical: C.ScrollBar { policy: C.ScrollBar.AsNeeded }
                    Label {
                        id: translated; width: parent.width; text: fw.screenText
                        textStyle: "body"; color: Theme.label; wrapMode: Text.WordWrap
                        horizontalAlignment: Text.AlignLeft; verticalAlignment: Text.AlignTop
                    }
                }
                Label {
                    width: parent.width; text: "Hold " + fw.keyName + " · release to continue"
                    textStyle: "caption"; color: Theme.label3; horizontalAlignment: Text.AlignRight
                }
            }
        }
    }

    Rectangle {
        id: pill
        anchors.horizontalCenter: parent.horizontalCenter
        visible: !fw.screenTranslate
        y: fw.shown ? 14 : -height - 4
        Behavior on y { NumberAnimation { duration: Theme.reduceMotion ? 0 : 220; easing.type: Easing.OutCubic } }
        height: 30; radius: 15
        width: row.implicitWidth + 28
        color: Qt.rgba(0.08, 0.09, 0.12, 0.82)
        border.width: 1; border.color: Qt.rgba(1, 1, 1, 0.16)
        Row {
            id: row
            anchors.centerIn: parent
            spacing: 8
            Icon { name: "pause"; size: 13; color: "#ffffff"; anchors.verticalCenter: parent.verticalCenter }
            Label {
                anchors.verticalCenter: parent.verticalCenter
                text: "Paused — point at a sentence · release " + fw.keyName + " to continue"
                textStyle: "footnote"; font.weight: Font.DemiBold; color: "#ffffff"
            }
        }
    }
}
