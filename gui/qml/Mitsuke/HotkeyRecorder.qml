import QtQuick

// Interactive hotkey capture control: shows current hotkey + disable button; click to record
// keyboard keys/combinations, bare modifiers (on release), or mouse buttons (Middle / Back / Forward).
Item {
    id: hr
    property string settingKey: ""
    property string value: "none"
    property bool recording: false
    property string pendingModifier: ""
    property bool sawOtherKey: false
    property string previewText: ""

    activeFocusOnTab: true
    opacity: enabled ? 1 : 0.42
    implicitHeight: 28
    implicitWidth: pill.width + (clearBtn.visible ? clearBtn.width + 6 : 0)

    function startRecording() {
        if (!enabled) return
        pendingModifier = ""
        sawOtherKey = false
        previewText = ""
        recording = true
        App.setRecordingHotkey(true)
        forceActiveFocus()
    }

    function stopRecording() {
        if (!recording) return
        recording = false
        pendingModifier = ""
        sawOtherKey = false
        previewText = ""
        App.setRecordingHotkey(false)
    }

    function commitHotkey(hk) {
        stopRecording()
        const res = App.setHotkey(settingKey, hk)
        if (!res.ok)
            App.flash(res.error || "Couldn’t set hotkey.")
    }

    function modifierPreview(mods) {
        const parts = []
        if (mods & Qt.ControlModifier) parts.push("Ctrl")
        if (mods & Qt.AltModifier) parts.push("Alt")
        if (mods & Qt.ShiftModifier) parts.push("Shift")
        return parts.length ? parts.join(" + ") + " + …" : ""
    }

    onActiveFocusChanged: if (!activeFocus && recording) stopRecording()
    onVisibleChanged: if (!visible && recording) stopRecording()
    onEnabledChanged: if (!enabled && recording) stopRecording()
    Component.onDestruction: if (recording) App.setRecordingHotkey(false)

    Item {
        id: pill
        height: 28
        width: Math.max(128, lab.implicitWidth + 24)
        scale: Theme.reduceMotion ? 1 : (ma.pressed ? 0.97 : (ma.containsMouse || hr.recording) ? 1.02 : 1)
        Behavior on scale { SpringAnimation { spring: 6; damping: 0.4; epsilon: 0.0015 } }

        Rectangle {
            anchors.fill: parent
            anchors.margins: -3.5
            radius: 12
            color: "transparent"
            border.width: 2.5
            border.color: hr.recording
                          ? Theme.accent
                          : Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.55)
            visible: hr.recording || hr.activeFocus
        }

        Glass {
            anchors.fill: parent
            anchors.margins: -5
            inset: 5
            radius: 10
            bezel: 7
            refraction: 0
            tint: hr.recording
                  ? Qt.rgba(Theme.accentFill.r, Theme.accentFill.g, Theme.accentFill.b, Theme.dark ? 0.28 : 0.16)
                  : (Theme.dark ? Qt.rgba(1, 1, 1, ma.containsMouse ? 0.15 : 0.10)
                                : Qt.rgba(1, 1, 1, ma.containsMouse ? 0.95 : 0.82))
            shadow: Theme.dark ? 0.25 : 0.10
            shadowSize: 4
            edge: hr.recording ? 0.8 : Theme.glassEdge
            lift: ma.pressed || hr.recording ? 0.8 : 0
        }

        Label {
            id: lab
            anchors.centerIn: parent
            text: hr.recording
                  ? (hr.previewText !== "" ? hr.previewText : "Press key…")
                  : App.formatHotkey(hr.value)
            textStyle: "body"
            font.weight: hr.recording ? Font.Medium : Font.Normal
            color: hr.recording ? Theme.accentText : (hr.value === "none" ? Theme.label3 : Theme.label)
        }

        MouseArea {
            id: ma
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            acceptedButtons: Qt.LeftButton | Qt.MiddleButton | Qt.BackButton | Qt.ForwardButton
            onPressed: (m) => {
                if (!hr.recording) {
                    if (m.button === Qt.LeftButton)
                        hr.startRecording()
                    m.accepted = true
                    return
                }
                const hk = App.hotkeyFromMouse(m.button, m.modifiers)
                if (hk !== "") {
                    hr.sawOtherKey = true
                    hr.pendingModifier = ""
                    hr.commitHotkey(hk)
                    m.accepted = true
                    return
                }
                if (m.button === Qt.LeftButton) {
                    hr.stopRecording()
                    m.accepted = true
                }
            }
        }
    }

    Item {
        id: clearBtn
        visible: hr.value !== "none" && !hr.recording
        width: 24
        height: 24
        anchors.left: pill.right
        anchors.leftMargin: 6
        anchors.verticalCenter: parent.verticalCenter

        Rectangle {
            anchors.fill: parent
            radius: 12
            color: clearMa.pressed ? Theme.controlPressed : clearMa.containsMouse ? Theme.controlHover : Theme.controlFill
        }
        Icon {
            anchors.centerIn: parent
            name: "xmark"
            size: 11
            weight: 1.8
            color: clearMa.containsMouse ? Theme.label : Theme.label3
        }
        MouseArea {
            id: clearMa
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: hr.commitHotkey("none")
        }
        ToolTipLite { text: "Disable"; shown: clearMa.containsMouse && !clearMa.pressed }
    }

    Keys.onPressed: (e) => {
        if (!hr.recording) {
            if (e.key === Qt.Key_Space || e.key === Qt.Key_Return || e.key === Qt.Key_Enter) {
                hr.startRecording()
                e.accepted = true
            }
            return
        }
        e.accepted = true
        if (e.isAutoRepeat)
            return
        if (e.key === Qt.Key_Escape) {
            hr.sawOtherKey = true
            hr.pendingModifier = ""
            hr.stopRecording()
            return
        }
        const isMod = (e.key === Qt.Key_Shift || e.key === Qt.Key_Control || e.key === Qt.Key_Alt)
        const hk = App.hotkeyFromKey(e.key, e.modifiers, e.nativeScanCode || 0)
        if (isMod) {
            if (hk !== "") {
                hr.pendingModifier = hk
                hr.previewText = App.formatHotkey(hk) + " + …"
            } else {
                hr.pendingModifier = ""
                hr.previewText = hr.modifierPreview(e.modifiers)
            }
            return
        }
        hr.sawOtherKey = true
        hr.pendingModifier = ""
        if (hk !== "") {
            hr.commitHotkey(hk)
        } else {
            hr.previewText = ""
            App.flash("Unsupported key. Use letters, digits, F1–F12, Space, Tab, or mouse buttons 3–5.")
        }
    }

    Keys.onReleased: (e) => {
        if (!hr.recording)
            return
        e.accepted = true
        if (e.isAutoRepeat)
            return
        if (hr.pendingModifier !== "" && !hr.sawOtherKey) {
            const releasedMod = App.hotkeyFromKey(e.key, 0)
            if (releasedMod === hr.pendingModifier) {
                const hk = hr.pendingModifier
                hr.pendingModifier = ""
                hr.commitHotkey(hk)
                return
            }
        }
        if (!hr.sawOtherKey)
            hr.previewText = hr.modifierPreview(e.modifiers)
    }
}
