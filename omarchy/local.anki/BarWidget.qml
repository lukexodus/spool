import QtQuick
import Quickshell
import Quickshell.Io
import qs.Commons
import qs.Ui

BarWidget {
  id: root
  moduleName: "local.anki"

  property int dueCount: 0
  property int leechCount: 0
  property var leechPreviews: []
  property var retentionAlerts: []
  property bool ankiRunning: false
  readonly property color fg: bar ? bar.foreground : Color.foreground

  Commons.Translations {
    id: strings
    directory: Qt.resolvedUrl("i18n")
  }

  function refresh() {
    if (!dueProc.running) dueProc.running = true
  }

  implicitWidth: row.implicitWidth + 10
  implicitHeight: Style.bar.statusSlot

  // FUT-010: spool-nudge --json (due + leech hotspots + retention alerts),
  // falling back to plain anki-due --json when the new tool is not installed yet.
  Process {
    id: dueProc
    // REV-005: pick exactly one producer (a && b || c chain can concatenate outputs)
    command: ["sh", "-c", "if command -v spool-nudge >/dev/null 2>&1; then exec spool-nudge --json; else exec anki-due --json; fi"]
    stdout: StdioCollector {
      onStreamFinished: {
        try {
          var raw = text ? text.trim() : ""
          if (raw.length > 0 && raw.length < 65536) {
            var data = JSON.parse(raw)
            var parsedDue = parseInt(data.due, 10)
            if (!isNaN(parsedDue) && parsedDue >= 0 && parsedDue <= 999999) {
              root.dueCount = parsedDue
            }
            root.ankiRunning = Boolean(data.running)
            var leeches = data.leeches || []
            root.leechCount = leeches.length
            root.leechPreviews = leeches.slice(0, 5).map(function (l) {
              return "⚠ " + (l.deck || "?") + " lapses=" + l.lapses + " — " + (l.preview || "").slice(0, 60)
            })
            root.retentionAlerts = (data.retention_alerts || []).slice(0, 5).map(function (a) {
              return "⚠ " + a.deck + ": " + Math.round(a.retention * 100) + "% vs target " + Math.round(a.target * 100) + "%"
            })
          }
        } catch (e) {}
      }
    }
  }

  Timer {
    interval: 300000
    running: true
    repeat: true
    triggeredOnStart: true
    onTriggered: root.refresh()
  }

  Row {
    id: row
    anchors.centerIn: parent
    spacing: 4

    Text {
      anchors.verticalCenter: parent.verticalCenter
      textFormat: Text.PlainText
      text: root.dueCount > 0 ? ("󰘸 " + Commons.I18n.formatNumber(root.dueCount)) : "󰘸 0"
      color: root.dueCount > 0 ? root.fg : Qt.darker(root.fg, 1.45)
      font.family: root.bar ? root.bar.fontFamily : Style.font.family
      font.pixelSize: Style.font.size.sm
    }

    // FUT-010 nudge badge: predicted-lapse / leech hotspots from spool-nudge
    Text {
      anchors.verticalCenter: parent.verticalCenter
      visible: root.leechCount > 0 || root.retentionAlerts.length > 0
      textFormat: Text.PlainText
      text: "⚠" + (root.leechCount + root.retentionAlerts.length)
      color: Color.mError || Qt.darker(root.fg, 1.2)
      font.family: root.bar ? root.bar.fontFamily : Style.font.family
      font.pixelSize: Style.font.size.sm
    }
  }

  MouseArea {
    anchors.fill: parent
    cursorShape: Qt.PointingHandCursor
    onClicked: {
      if (root.bar) root.bar.run("anki")
    }
  }
}
