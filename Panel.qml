import QtQuick
import QtQuick.Controls
import Quickshell.Io
import qs.Commons
import qs.Commons as Commons
import qs.Ui
import "BoardsModel.js" as Model

Panel {
  id: root
  moduleName: "io.github.sergiudanstan.hardware"
  // The base Panel registers open/close/toggle for this target, so a keybind can
  // run `qs ipc call io.github.sergiudanstan.hardware toggle`.
  ipcTarget: "io.github.sergiudanstan.hardware"

  // Absolute path to this plugin folder, so the helper scripts can be spawned
  // regardless of where the user installed it.
  function pluginDirFromUrl(url) {
    var s = String(url || "")
    if (s.indexOf("file://") === 0)
      s = s.slice(7)
    try { s = decodeURIComponent(s) } catch (e) {}
    return s.replace(/\/$/, "")
  }

  readonly property string pluginDir: pluginDirFromUrl(Qt.resolvedUrl("."))

  readonly property int scanIntervalSec: Model.intSetting(setting("scanIntervalSec", 5), 5, 2, 60)
  readonly property bool showWhenNoBoards: Model.boolSetting(setting("showWhenNoBoards", false), false)
  readonly property bool showSupportedBoards: Model.boolSetting(setting("showSupportedBoards", true), true)
  readonly property bool hideUnknownSerial: Model.boolSetting(setting("hideUnknownSerial", true), true)
  readonly property bool notifyOnArrival: Model.boolSetting(setting("notifyOnArrival", true), true)
  readonly property bool notifyUnknownAdapters: Model.boolSetting(setting("notifyUnknownAdapters", false), false)

  // boardKey -> last time seen; see Model.trackArrivals.
  property var seenBoards: ({})
  property bool arrivalsPrimed: false
  property real lastScanOkMs: 0
  property real lastDoctorMs: 0
  property bool catalogExpanded: false

  property var scan: ({ checked: false, ok: false, boards: [], error: "" })
  property var doctor: ({ ready: false, problems: [], advice: [], pendingRelogin: false, checked: false })
  property var status: ({ checked: false, ok: false, configError: "", error: "", targets: null, audit: null })

  readonly property var boards: Model.visibleBoards(scan.boards || [], hideUnknownSerial)
  readonly property var supportedBoards: scan.supportedBoards || []
  readonly property bool setupIncomplete: doctor.checked && !doctor.ready
  readonly property string setupSummary: Model.setupSummary(doctor)
  readonly property var targetRows: Model.targetRows(status.targets)
  readonly property bool auditBroken: status.checked && status.audit !== null && status.audit.ok !== true

  readonly property color foreground: bar ? bar.foreground : Commons.Color.foreground
  readonly property color urgent: bar ? bar.urgent : Commons.Color.urgent
  readonly property string fontFamily: bar ? bar.fontFamily : Style.font.family
  // Foreground-tinted fills track light and dark themes. The green and orange
  // are status colors, the same role they have on Apple's system palette.
  readonly property color secondary: Qt.rgba(foreground.r, foreground.g, foreground.b, 0.62)
  readonly property color tertiary: Qt.rgba(foreground.r, foreground.g, foreground.b, 0.42)
  readonly property color groupFill: Qt.rgba(foreground.r, foreground.g, foreground.b, 0.07)
  readonly property color hairline: Qt.rgba(foreground.r, foreground.g, foreground.b, 0.12)
  readonly property color readyTint: "#30D158"
  readonly property color busyTint: "#FF9F0A"
  readonly property int groupRadius: Style.space(16)
  readonly property int rowPadX: Style.space(14)
  readonly property int rowPadY: Style.space(11)

  readonly property string headerDetail: Model.headerDetail(scan, boards.length, doctor)
  readonly property string flashLine: Model.flashText(status.targets)
  // Only the rows the card holds: status errors are shown under Targets, so they
  // must not open an empty Diagnostics card.
  readonly property bool showDiagnostics: flashLine !== "" || status.checked

  function statusTint(board) {
    switch (Model.statusTone(board)) {
    case "urgent": return urgent
    case "ready": return readyTint
    case "busy": return busyTint
    default: return secondary
    }
  }

  function boardMeta(board) {
    return [Model.portName(board), Model.idPair(board)].concat(Model.boardFacts(board), [Model.statusDetail(board)])
      .filter(function (part) { return part !== "" }).join("  ·  ")
  }

  visible: Model.widgetVisible(boards, showWhenNoBoards, setupIncomplete)
  implicitWidth: button.implicitWidth
  implicitHeight: button.implicitHeight

  // Setup rarely changes, so the scan timer re-checks it at most once a minute;
  // opening the panel or an explicit refresh checks it at once.
  readonly property int doctorIntervalMs: 60000

  // The bar has one copy of this widget per monitor. The oldest live copy
  // scans and checks setup, and hands the results to the others, so a second
  // monitor does not double the polling or the plug-in notifications.
  function peers() {
    return bar && typeof bar.moduleWidgets === "function" ? bar.moduleWidgets(moduleName) : []
  }

  function isLeader() {
    var list = peers()
    return list.length === 0 || list[0] === root
  }

  function share(method, value) {
    var list = peers()
    if (list.length === 0) list = [root]
    for (var i = 0; i < list.length; i++) {
      if (list[i] && typeof list[i][method] === "function") list[i][method](value)
    }
  }

  function applyScan(scan) {
    root.scan = scan
    root.trackArrivals()
  }

  function applyDoctor(doctor) {
    root.doctor = doctor
  }

  function refresh() {
    if (!isLeader()) {
      // Timers on followers do nothing; an explicit refresh goes to the leader.
      return
    }
    if (!scanProc.running) scanProc.running = true
    if (Date.now() - root.lastDoctorMs >= root.doctorIntervalMs) refreshDoctor()
  }

  function refreshDoctor() {
    // A follower asks the leader, which shares the answer with every copy.
    if (!isLeader()) {
      var list = peers()
      if (list.length > 0 && typeof list[0].refreshDoctor === "function") list[0].refreshDoctor()
      return
    }
    if (doctorProc.running) return
    root.lastDoctorMs = Date.now()
    doctorProc.running = true
  }

  function refreshAll() {
    var list = peers()
    var leader = list.length > 0 ? list[0] : root
    if (leader !== root && typeof leader.refresh === "function") leader.refresh()
    else refresh()
    refreshDoctor()
    refreshStatus()
  }

  // Targets and the audit log change rarely and verifying the log reads all of
  // it, so this runs when the panel opens or on an explicit refresh, not on the timer.
  function refreshStatus() {
    if (!statusProc.running) statusProc.running = true
  }

  onOpenedChanged: if (opened) {
    refreshStatus()
    refreshDoctor()
  }

  function quotedPath(path) {
    return "'" + String(path).replace(/'/g, "'\\''") + "'"
  }

  function runSetup() {
    if (bar) bar.run("omarchy-launch-terminal " + quotedPath(pluginDir + "/bin/setup.sh") + " --pause")
    root.close()
  }

  function trackArrivals() {
    if (!root.scan.ok) return
    var now = Date.now()
    // Every board is tracked, hidden or not, so a board that becomes identified
    // (labelled, probed) while plugged in is not taken for a new arrival. Every
    // copy tracks, so whichever leads next already knows what is plugged in.
    var result = Model.trackArrivals(root.seenBoards, root.scan.boards || [], now,
                                     root.notifyUnknownAdapters, root.arrivalsPrimed, root.lastScanOkMs,
                                     Model.arrivalGraceMs(root.scanIntervalSec * 1000))
    root.seenBoards = result.seen
    root.arrivalsPrimed = true
    root.lastScanOkMs = now
    if (!root.notifyOnArrival || !bar || !isLeader()) return
    // A board the panel hides is not announced either. The helper waits on the
    // notification's buttons, so it runs detached.
    result.arrived.filter(function (board) {
      return !root.hideUnknownSerial || Model.identified(board)
    }).forEach(function (board) {
      bar.run(quotedPath(root.pluginDir + "/bin/board-arrived.sh") + " " + quotedPath(board.port))
    })
  }

  function startProject(board) {
    if (bar && Model.canStartProject(board))
      bar.run(quotedPath(root.pluginDir + "/bin/start-project.sh") + " " + quotedPath(board.port))
    root.close()
  }

  function viewSetupScript() {
    if (bar) bar.run("omarchy-launch-editor " + quotedPath(pluginDir + "/bin/setup.sh"))
    root.close()
  }

  Component.onCompleted: refresh()

  Timer {
    interval: root.scanIntervalSec * 1000
    running: true
    repeat: true
    triggeredOnStart: false
    onTriggered: root.refresh()
  }

  // Async only: a synchronous call here would block the whole shell process.
  Process {
    id: scanProc
    command: [root.pluginDir + "/bin/scan-boards.sh"]
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: root.share("applyScan", Model.parseScan(text))
    }
  }

  Process {
    id: statusProc
    command: [root.pluginDir + "/bin/panel-status.sh"]
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: root.status = Model.parseStatus(text)
    }
  }

  Process {
    id: doctorProc
    command: [root.pluginDir + "/bin/doctor.sh"]
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: root.share("applyDoctor", Model.parseDoctor(text))
    }
  }

  BarIconButton {
    id: button
    anchors.fill: parent
    bar: root.bar
    text: root.setupIncomplete && root.boards.length === 0 ? "󰀦" : "󰈚"
    slotSize: Style.bar.statusSlot
    tooltipText: ""

    onPressed: function (buttonCode) {
      if (buttonCode === Qt.MiddleButton) root.refreshAll()
      else root.toggle()
    }
  }

  component SectionLabel: Text {
    property string label: ""
    width: parent ? parent.width : implicitWidth
    leftPadding: root.rowPadX
    text: label
    color: root.secondary
    font.family: root.fontFamily
    font.pixelSize: Style.font.bodySmall
    font.weight: Font.Medium
    textFormat: Text.PlainText
  }

  component StatusCapsule: Rectangle {
    property string label: ""
    property color tint: root.secondary
    radius: height / 2
    color: Qt.rgba(tint.r, tint.g, tint.b, 0.16)
    implicitWidth: capsuleLabel.implicitWidth + Style.space(16)
    implicitHeight: Math.max(Style.space(20), capsuleLabel.implicitHeight + Style.space(6))

    Text {
      id: capsuleLabel
      anchors.centerIn: parent
      text: label
      color: tint
      font.family: root.fontFamily
      font.pixelSize: Style.font.caption
      font.weight: Font.DemiBold
      textFormat: Text.PlainText
    }
  }

  component TextPill: Rectangle {
    property string label: ""
    property string tooltipText: ""
    signal clicked()
    radius: height / 2
    implicitWidth: pillLabel.implicitWidth + Style.space(22)
    implicitHeight: Math.max(Style.space(28), pillLabel.implicitHeight + Style.space(10))
    color: pillMouse.containsMouse
      ? Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.16)
      : Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.08)

    Behavior on color { ColorAnimation { duration: 120 } }

    Text {
      id: pillLabel
      anchors.centerIn: parent
      text: label
      color: root.foreground
      font.family: root.fontFamily
      font.pixelSize: Style.font.bodySmall
      font.weight: Font.Medium
      textFormat: Text.PlainText
    }

    MouseArea {
      id: pillMouse
      anchors.fill: parent
      hoverEnabled: true
      cursorShape: Qt.PointingHandCursor
      onClicked: parent.clicked()
    }

    PanelToolTip {
      visible: tooltipText !== "" && pillMouse.containsMouse
      text: tooltipText
      fontFamily: root.fontFamily
    }
  }

  component KeyHint: Row {
    property string key: ""
    property string hint: ""
    spacing: Style.space(6)

    Rectangle {
      radius: Style.space(6)
      color: root.groupFill
      implicitWidth: keyLabel.implicitWidth + Style.space(12)
      implicitHeight: keyLabel.implicitHeight + Style.space(6)
      anchors.verticalCenter: parent.verticalCenter

      Text {
        id: keyLabel
        anchors.centerIn: parent
        text: key
        color: root.foreground
        font.family: root.fontFamily
        font.pixelSize: Style.font.caption
        font.weight: Font.DemiBold
        textFormat: Text.PlainText
      }
    }

    Text {
      anchors.verticalCenter: parent.verticalCenter
      text: hint
      color: root.tertiary
      font.family: root.fontFamily
      font.pixelSize: Style.font.caption
      textFormat: Text.PlainText
    }
  }

  KeyboardPanel {
    id: panel
    anchorItem: button
    owner: root
    bar: root.bar
    open: root.opened
    focusTarget: keyCatcher
    contentWidth: panel.fittedContentWidth(Style.space(420))
    contentHeight: panel.fittedContentHeight(column.implicitHeight, Style.space(560))

    PanelKeyCatcher {
      id: keyCatcher
      anchors.fill: parent
      onCloseRequested: root.close()
      onTabRequested: function (direction) { root.switchPanel(direction) }
      onTextKey: function (t) {
        if (t === "r" || t === "R") root.refreshAll()
        else if (t === "s" || t === "S") root.runSetup()
      }

      Flickable {
        id: panelFlick
        anchors.fill: parent
        contentWidth: width
        contentHeight: column.implicitHeight
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        flickableDirection: Flickable.VerticalFlick
        interactive: contentHeight > height
        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

        Column {
          id: column
          width: panelFlick.width
          spacing: Style.space(18)

          Row {
            spacing: Style.space(12)

            Rectangle {
              width: Style.space(40)
              height: width
              radius: Style.space(12)
              color: root.groupFill

              Text {
                anchors.centerIn: parent
                text: root.setupIncomplete && root.boards.length === 0 ? "󰀦" : "󰈚"
                color: root.foreground
                font.family: root.fontFamily
                font.pixelSize: Style.font.iconLarge
                textFormat: Text.PlainText
              }
            }

            Column {
              anchors.verticalCenter: parent.verticalCenter
              spacing: Style.space(1)

              Text {
                text: "Hardware"
                color: root.foreground
                font.family: root.fontFamily
                font.pixelSize: Style.font.display
                font.weight: Font.DemiBold
                font.letterSpacing: -0.4
                textFormat: Text.PlainText
              }

              Text {
                text: root.headerDetail
                color: root.secondary
                font.family: root.fontFamily
                font.pixelSize: Style.font.body
                textFormat: Text.PlainText
              }
            }
          }

          Rectangle {
            width: parent.width
            visible: root.setupIncomplete
            radius: root.groupRadius
            color: Qt.rgba(root.urgent.r, root.urgent.g, root.urgent.b, 0.14)
            implicitHeight: setupColumn.implicitHeight + Style.space(24)

            Column {
              id: setupColumn
              x: root.rowPadX
              y: Style.space(12)
              width: parent.width - root.rowPadX * 2
              spacing: Style.space(8)

              Text {
                width: parent.width
                text: root.setupSummary
                color: root.urgent
                font.family: root.fontFamily
                font.pixelSize: Style.font.subtitle
                font.weight: Font.DemiBold
                wrapMode: Text.WordWrap
                textFormat: Text.PlainText
              }

              Repeater {
                model: root.doctor.problems || []
                Text {
                  width: setupColumn.width
                  text: modelData.label || ""
                  color: root.secondary
                  font.family: root.fontFamily
                  font.pixelSize: Style.font.bodySmall
                  wrapMode: Text.WordWrap
                  textFormat: Text.PlainText
                }
              }

              Row {
                spacing: Style.space(8)
                visible: !root.doctor.pendingRelogin

                TextPill {
                  label: "Run setup"
                  tooltipText: "Run setup.sh in a terminal"
                  onClicked: root.runSetup()
                }

                TextPill {
                  label: "View script"
                  tooltipText: "Open setup.sh in your editor"
                  onClicked: root.viewSetupScript()
                }

                TextPill {
                  label: "Refresh"
                  tooltipText: "Rescan boards and re-check setup"
                  onClicked: root.refreshAll()
                }
              }
            }
          }

          // Optional tools the plugin can use but setup.sh does not install.
          Rectangle {
            width: parent.width
            visible: !root.setupIncomplete && (root.doctor.advice || []).length > 0
            radius: root.groupRadius
            color: root.groupFill
            implicitHeight: adviceColumn.implicitHeight + Style.space(24)

            Column {
              id: adviceColumn
              x: root.rowPadX
              y: Style.space(12)
              width: parent.width - root.rowPadX * 2
              spacing: Style.space(6)

              Repeater {
                model: root.doctor.advice || []
                Text {
                  width: adviceColumn.width
                  text: modelData.label || ""
                  color: root.secondary
                  font.family: root.fontFamily
                  font.pixelSize: Style.font.bodySmall
                  wrapMode: Text.WordWrap
                  textFormat: Text.PlainText
                }
              }
            }
          }

          Column {
            width: parent.width
            spacing: Style.space(6)

            SectionLabel { label: "Connected" }

            Rectangle {
              width: parent.width
              radius: root.groupRadius
              color: root.groupFill
              clip: true
              implicitHeight: boardList.implicitHeight

              Column {
                id: boardList
                width: parent.width

                Item {
                  width: parent.width
                  visible: root.boards.length === 0
                  implicitHeight: visible ? emptyText.implicitHeight + root.rowPadY * 2 : 0

                  Text {
                    id: emptyText
                    x: root.rowPadX
                    width: parent.width - root.rowPadX * 2
                    anchors.verticalCenter: parent.verticalCenter
                    readonly property bool failed: root.scan.checked && !root.scan.ok
                    text: !root.scan.checked ? "No boards found yet"
                        : failed ? "Could not scan for boards" + (root.scan.error ? ": " + root.scan.error : "")
                        : "No boards connected"
                    color: failed ? root.urgent : root.secondary
                    font.family: root.fontFamily
                    font.pixelSize: Style.font.body
                    wrapMode: Text.WordWrap
                    textFormat: Text.PlainText
                  }
                }

                Repeater {
                  model: root.boards

                  Item {
                    id: boardRow
                    width: boardList.width
                    readonly property bool canOpen: Model.canStartProject(modelData)
                    implicitHeight: Math.max(Style.space(36), nameCol.implicitHeight) + root.rowPadY * 2

                    Rectangle {
                      id: mark
                      x: root.rowPadX
                      anchors.verticalCenter: parent.verticalCenter
                      width: Style.space(34)
                      height: width
                      radius: Style.space(10)
                      color: Qt.rgba(root.foreground.r, root.foreground.g, root.foreground.b, 0.08)

                      Text {
                        anchors.centerIn: parent
                        text: Model.monogram(modelData)
                        color: root.foreground
                        font.family: root.fontFamily
                        font.pixelSize: Style.font.subtitle
                        font.weight: Font.DemiBold
                        textFormat: Text.PlainText
                      }
                    }

                    Column {
                      id: nameCol
                      x: mark.x + mark.width + Style.space(12)
                      width: parent.width - x - trailing.width - Style.space(10)
                      anchors.verticalCenter: parent.verticalCenter
                      spacing: Style.space(2)

                      Text {
                        width: parent.width
                        text: Model.shortName(modelData)
                        color: root.foreground
                        font.family: root.fontFamily
                        font.pixelSize: Style.font.subtitle
                        font.weight: Font.Medium
                        elide: Text.ElideRight
                        textFormat: Text.PlainText
                      }

                      Text {
                        width: parent.width
                        text: root.boardMeta(modelData)
                        color: root.secondary
                        font.family: root.fontFamily
                        font.pixelSize: Style.font.caption
                        elide: Text.ElideRight
                        textFormat: Text.PlainText
                      }
                    }

                    Row {
                      id: trailing
                      anchors.right: parent.right
                      anchors.rightMargin: root.rowPadX
                      anchors.verticalCenter: parent.verticalCenter
                      spacing: Style.space(6)

                      StatusCapsule {
                        anchors.verticalCenter: parent.verticalCenter
                        label: Model.statusBadge(modelData)
                        tint: root.statusTint(modelData)
                      }

                      // A button of its own, not the whole row: starting a
                      // session creates a project folder, so a stray click on
                      // the row must not do it.
                      PanelActionButton {
                        visible: boardRow.canOpen
                        anchors.verticalCenter: parent.verticalCenter
                        iconText: "󰚩"
                        tooltipText: "Start with Claude"
                        foreground: root.foreground
                        fontFamily: root.fontFamily
                        onClicked: root.startProject(modelData)
                      }
                    }

                    Rectangle {
                      visible: index < root.boards.length - 1
                      anchors.left: nameCol.left
                      anchors.right: parent.right
                      anchors.bottom: parent.bottom
                      height: 1
                      color: root.hairline
                    }
                  }
                }
              }
            }
          }

          Column {
            width: parent.width
            spacing: Style.space(6)
            // A failed scan has no catalog; a "0" row that expands to nothing helps nobody.
            visible: root.showSupportedBoards && root.supportedBoards.length > 0

            SectionLabel { label: "Library" }

            Rectangle {
              width: parent.width
              radius: root.groupRadius
              color: root.groupFill
              clip: true
              implicitHeight: catalogCol.implicitHeight

              Column {
                id: catalogCol
                width: parent.width

                Item {
                  width: parent.width
                  implicitHeight: Style.space(44)

                  Text {
                    x: root.rowPadX
                    anchors.verticalCenter: parent.verticalCenter
                    text: "Supported boards"
                    color: root.foreground
                    font.family: root.fontFamily
                    font.pixelSize: Style.font.subtitle
                    font.weight: Font.Medium
                    textFormat: Text.PlainText
                  }

                  Row {
                    anchors.right: parent.right
                    anchors.rightMargin: root.rowPadX
                    anchors.verticalCenter: parent.verticalCenter
                    spacing: Style.space(8)

                    Text {
                      anchors.verticalCenter: parent.verticalCenter
                      text: root.supportedBoards.length
                      color: root.tertiary
                      font.family: root.fontFamily
                      font.pixelSize: Style.font.body
                      textFormat: Text.PlainText
                    }

                    Item {
                      width: Style.space(12)
                      height: Style.space(16)
                      anchors.verticalCenter: parent.verticalCenter

                      Text {
                        anchors.centerIn: parent
                        text: "›"
                        rotation: root.catalogExpanded ? 90 : 0
                        color: root.tertiary
                        font.family: root.fontFamily
                        font.pixelSize: Style.font.heading
                        textFormat: Text.PlainText

                        Behavior on rotation { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
                      }
                    }
                  }

                  MouseArea {
                    anchors.fill: parent
                    cursorShape: Qt.PointingHandCursor
                    onClicked: root.catalogExpanded = !root.catalogExpanded
                  }
                }

                Repeater {
                  model: root.catalogExpanded ? root.supportedBoards : []

                  Item {
                    width: catalogCol.width
                    implicitHeight: Style.space(36)

                    Rectangle {
                      anchors.left: parent.left
                      anchors.leftMargin: root.rowPadX
                      anchors.right: parent.right
                      anchors.top: parent.top
                      height: 1
                      color: root.hairline
                    }

                    Text {
                      x: root.rowPadX
                      width: parent.width - root.rowPadX * 2
                      anchors.verticalCenter: parent.verticalCenter
                      text: modelData
                      color: root.secondary
                      font.family: root.fontFamily
                      font.pixelSize: Style.font.body
                      elide: Text.ElideRight
                      textFormat: Text.PlainText
                    }
                  }
                }
              }
            }
          }

          Column {
            width: parent.width
            spacing: Style.space(6)

            SectionLabel { label: "Targets" }

            Rectangle {
              width: parent.width
              radius: root.groupRadius
              color: root.groupFill
              clip: true
              implicitHeight: targetCol.implicitHeight

              Column {
                id: targetCol
                width: parent.width

                Item {
                  width: parent.width
                  // Every state without rows has a line here, so the card is never empty.
                  visible: root.status.configError !== "" || root.status.error !== "" || root.targetRows.length === 0
                  implicitHeight: visible ? targetNote.implicitHeight + root.rowPadY * 2 : 0

                  Text {
                    id: targetNote
                    x: root.rowPadX
                    width: parent.width - root.rowPadX * 2
                    anchors.verticalCenter: parent.verticalCenter
                    wrapMode: Text.WordWrap
                    textFormat: Text.PlainText
                    font.family: root.fontFamily
                    font.pixelSize: Style.font.body
                    color: (root.status.configError !== "" || root.status.error !== "") ? root.urgent : root.secondary
                    text: {
                      if (root.status.configError !== "") return "config.toml: " + root.status.configError
                      if (root.status.error !== "") return "Status check failed: " + root.status.error
                      if (!root.status.checked) return "Checking targets…"
                      return "No remote targets configured"
                    }
                  }

                  Rectangle {
                    visible: root.targetRows.length > 0
                    anchors.left: parent.left
                    anchors.leftMargin: root.rowPadX
                    anchors.right: parent.right
                    anchors.bottom: parent.bottom
                    height: 1
                    color: root.hairline
                  }
                }

                Repeater {
                  model: root.targetRows

                  Item {
                    width: targetCol.width
                    implicitHeight: Math.max(Style.space(36), targetText.implicitHeight) + root.rowPadY * 2

                    Column {
                      id: targetText
                      x: root.rowPadX
                      width: parent.width - x - (modelData.off ? offCapsule.width + Style.space(10) : 0) - root.rowPadX
                      anchors.verticalCenter: parent.verticalCenter
                      spacing: Style.space(2)

                      Text {
                        width: parent.width
                        text: modelData.label
                        color: root.foreground
                        font.family: root.fontFamily
                        font.pixelSize: Style.font.subtitle
                        font.weight: Font.Medium
                        elide: Text.ElideRight
                        textFormat: Text.PlainText
                      }

                      Text {
                        width: parent.width
                        text: modelData.detail
                        color: root.secondary
                        font.family: root.fontFamily
                        font.pixelSize: Style.font.caption
                        elide: Text.ElideRight
                        textFormat: Text.PlainText
                      }
                    }

                    StatusCapsule {
                      id: offCapsule
                      visible: modelData.off
                      anchors.right: parent.right
                      anchors.rightMargin: root.rowPadX
                      anchors.verticalCenter: parent.verticalCenter
                      label: "Off"
                      tint: root.tertiary
                    }

                    Rectangle {
                      visible: index < root.targetRows.length - 1
                      anchors.left: targetText.left
                      anchors.right: parent.right
                      anchors.bottom: parent.bottom
                      height: 1
                      color: root.hairline
                    }
                  }
                }
              }
            }
          }

          Column {
            width: parent.width
            spacing: Style.space(6)
            visible: root.showDiagnostics

            SectionLabel { label: "Diagnostics" }

            Rectangle {
              width: parent.width
              radius: root.groupRadius
              color: root.groupFill
              clip: true
              implicitHeight: diagCol.implicitHeight

              Column {
                id: diagCol
                width: parent.width

                Item {
                  width: parent.width
                  visible: root.flashLine !== ""
                  implicitHeight: visible ? flashText.implicitHeight + root.rowPadY * 2 : 0

                  Column {
                    id: flashText
                    x: root.rowPadX
                    width: parent.width - root.rowPadX * 2
                    anchors.verticalCenter: parent.verticalCenter
                    spacing: Style.space(2)

                    Text {
                      width: parent.width
                      text: "Flashing"
                      color: root.foreground
                      font.family: root.fontFamily
                      font.pixelSize: Style.font.body
                      font.weight: Font.Medium
                      textFormat: Text.PlainText
                    }

                    Text {
                      width: parent.width
                      text: root.flashLine.replace(/^Flashing:\s*/, "")
                      color: root.secondary
                      font.family: root.fontFamily
                      font.pixelSize: Style.font.caption
                      wrapMode: Text.WordWrap
                      textFormat: Text.PlainText
                    }
                  }
                }

                Item {
                  width: parent.width
                  visible: root.status.checked
                  implicitHeight: visible ? Math.max(Style.space(40), auditLabel.implicitHeight + root.rowPadY * 2) : 0

                  Rectangle {
                    visible: root.flashLine !== ""
                    anchors.left: parent.left
                    anchors.leftMargin: root.rowPadX
                    anchors.right: parent.right
                    anchors.top: parent.top
                    height: 1
                    color: root.hairline
                  }

                  Text {
                    id: auditLabel
                    x: root.rowPadX
                    width: parent.width - root.rowPadX * 2
                    anchors.verticalCenter: parent.verticalCenter
                    text: Model.auditText(root.status.audit)
                    color: root.auditBroken ? root.urgent : root.secondary
                    font.family: root.fontFamily
                    font.pixelSize: Style.font.bodySmall
                    wrapMode: Text.WordWrap
                    textFormat: Text.PlainText
                  }
                }
              }
            }
          }

          Row {
            spacing: Style.space(16)
            leftPadding: root.rowPadX

            KeyHint { key: "R"; hint: "Refresh" }
            // S still runs setup at any time; the hint shows only when setup has
            // something to do.
            KeyHint {
              key: "S"
              hint: "Run setup"
              visible: root.setupIncomplete && !root.doctor.pendingRelogin
            }
          }
        }
      }
    }
  }
}
