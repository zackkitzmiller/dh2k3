import QtQuick
import Quickshell
import Quickshell.Io
import qs.Commons
import qs.Commons as Commons
import qs.Ui
import "Quotes.js" as Quotes

BarWidget {
  id: root
  moduleName: "zrk.dhhkkk"

  property var catalog: []
  property var current: null
  property bool popupOpen: false
  property bool unread: false
  property bool syncing: false
  property var hnByHey: ({})

  readonly property string syncCmd: decodeURIComponent(
    Qt.resolvedUrl("bin/dhh-hey-sync.py").toString().replace(/^file:\/\//, "")
  )

  readonly property bool remindersOn: root.setting("remindersEnabled", true)
  readonly property int minMinutes: Math.max(5, root.setting("minIntervalMinutes", 45))
  readonly property int maxMinutes: Math.max(root.minMinutes, root.setting("maxIntervalMinutes", 240))
  readonly property bool syncOn: root.setting("syncEnabled", true)
  readonly property int syncHours: Math.max(1, root.setting("syncIntervalHours", 12))

  function close() {
    popupOpen = false;
  }

  function applyCatalog(entries) {
    catalog = entries;
    if (!current && catalog.length > 0) pickQuote();
    scheduleNext();
  }

  function localPath(url) {
    return decodeURIComponent(String(url).replace(/^file:\/\//, ""));
  }

  function reloadCatalogFiles() {
    quotesFile.reload();
    hnFile.reload();
  }

  function mergeSyncQuotes(rows, newCount) {
    var merged = Quotes.mergeLists(catalog, rows);
    applyCatalog(merged);
    if (newCount > 0 && root.setting("notifyOnNewSync", true)) {
      unread = true;
      var label = Commons.I18n.formatNumber(newCount);
      Util.execDetached([
        "omarchy-notification-send",
        "-u",
        "normal",
        strings.t("notification.newPosts"),
        label
      ]);
    }
  }

  function runSync() {
    if (!syncOn || syncing) return;
    syncing = true;
    syncProc.running = true;
  }

  function applyHnPayload(text) {
    root.hnByHey = Quotes.parseHnIndex(text);
  }

  function pickQuote() {
    current = Quotes.pickRandom(catalog);
    return current !== null;
  }

  function scheduleNext() {
    if (!remindersOn || catalog.length === 0) {
      reminderTimer.stop();
      return;
    }
    var span = Math.max(0, maxMinutes - minMinutes);
    var minutes = minMinutes + Math.random() * span;
    reminderTimer.interval = Math.round(minutes * 60000);
    reminderTimer.restart();
  }

  function fireReminder() {
    if (!pickQuote()) return;
    unread = true;
    if (root.setting("popupOnReminder", true)) popupOpen = true;
    if (root.setting("desktopNotifications", true) && current) {
      var body = Quotes.notifyBody(current.quote, 280);
      Util.execDetached([
        "omarchy-notification-send",
        "-u",
        "normal",
        strings.t("notification.title"),
        body
      ]);
    }
  }

  function openSource() {
    if (!current || !current.url) return;
    Util.execDetached(["xdg-open", current.url]);
  }

  function openHnDiscussion() {
    if (!current || !current.url) return;
    var hn = root.hnByHey[current.url];
    if (!hn) return;
    Util.execDetached(["xdg-open", hn]);
  }

  readonly property string hnUrl: current && current.url ? (root.hnByHey[current.url] || "") : ""

  readonly property string citationText: {
    if (!current) return "";
    var title = current.postTitle || "";
    var date = current.published || "";
    if (date && title) return strings.t("popup.citation").arg(date).arg(title);
    return title || date;
  }

  implicitWidth: button.implicitWidth
  implicitHeight: button.implicitHeight

  Commons.Translations {
    id: strings
    directory: Qt.resolvedUrl("i18n")
  }

  Component.onCompleted: reloadCatalogFiles()

  FileView {
    id: quotesFile
    path: root.localPath(Qt.resolvedUrl("quotes.json"))
    watchChanges: true
    printErrors: false
    onLoaded: root.applyCatalog(Quotes.parseCatalog(text()))
    onFileChanged: reload()
    Component.onCompleted: reload()
  }

  FileView {
    id: hnFile
    path: root.localPath(Qt.resolvedUrl("hn-discussions.json"))
    watchChanges: false
    printErrors: false
    onLoaded: root.hnByHey = Quotes.parseHnIndex(text())
    Component.onCompleted: reload()
  }

  onRemindersOnChanged: scheduleNext()
  onMinMinutesChanged: scheduleNext()
  onMaxMinutesChanged: scheduleNext()

  Timer {
    id: reminderTimer
    repeat: false
    onTriggered: {
      root.fireReminder();
      root.scheduleNext();
    }
  }

  Timer {
    id: syncTimer
    interval: root.syncHours * 3600000
    running: root.syncOn
    repeat: true
    triggeredOnStart: false
    onTriggered: {
      root.runSync();
      root.runHnSync();
    }
  }

  Process {
    id: syncProc
    command: ["python3", root.syncCmd]
    stdout: SplitParser {
      onRead: function (line) {
        var payload = Quotes.parseSyncPayload(line);
        root.mergeSyncQuotes(payload.quotes, payload.newCount);
      }
    }
    onExited: if (!hnSyncProc.running) root.syncing = false
  }

  Process {
    id: hnSyncProc
    command: ["python3", decodeURIComponent(Qt.resolvedUrl("bin/dhh-hn-sync.py").toString().replace(/^file:\/\//, ""))]
    stdout: SplitParser {
      onRead: function (line) {
        root.applyHnPayload(line);
      }
    }
    onExited: if (!syncProc.running) root.syncing = false
  }

  function runHnSync() {
    if (hnSyncProc.running) return;
    root.syncing = true;
    hnSyncProc.running = true;
  }

  WidgetButton {
    id: button
    anchors.fill: parent
    bar: root.bar
    text: "D²K³"
    active: root.unread || root.popupOpen
    tooltipText: strings.t("tooltip")
    onPressed: function (mouseButton) {
      if (mouseButton === Qt.RightButton) {
        root.pickQuote();
        root.popupOpen = true;
        root.unread = true;
      } else {
        root.popupOpen = !root.popupOpen;
        if (root.popupOpen) {
          if (!root.current) root.pickQuote();
          root.unread = false;
        }
      }
    }
  }

  PopupCard {
    id: popup
    anchorItem: button
    bar: root.bar
    owner: root
    open: root.popupOpen
    contentWidth: popup.fittedContentWidth(Style.space(380))
    contentHeight: popup.fittedContentHeight(column.implicitHeight)

    onOpenChanged: if (!open) root.unread = false

    Column {
      id: column
      width: parent.width
      spacing: Style.space(8)

      Text {
        textFormat: Text.PlainText
        width: parent.width
        wrapMode: Text.WordWrap
        text: strings.t("popup.title")
        color: Commons.Color.popups.text
        font.family: Style.font.family
        font.pixelSize: Style.font.subtitle
        font.bold: true
      }

      Text {
        visible: root.citationText !== ""
        textFormat: Text.PlainText
        width: parent.width
        wrapMode: Text.WordWrap
        text: root.citationText
        color: Qt.darker(Commons.Color.popups.text, 1.35)
        font.family: Style.font.family
        font.pixelSize: Style.font.bodySmall
      }

      Text {
        visible: root.catalog.length > 0 && root.current
        textFormat: Text.PlainText
        width: parent.width
        wrapMode: Text.WordWrap
        text: root.current ? root.current.quote : ""
        color: Commons.Color.popups.text
        font.family: Style.font.family
        font.pixelSize: Style.font.body
      }

      Text {
        visible: root.catalog.length === 0 || !root.current
        textFormat: Text.PlainText
        width: parent.width
        wrapMode: Text.WordWrap
        text: strings.t("popup.empty")
        color: Commons.Color.popups.text
        font.family: Style.font.family
        font.pixelSize: Style.font.body
      }

      Row {
        spacing: Style.space(8)
        width: parent.width

        Button {
          visible: root.current && root.current.url !== ""
          text: strings.t("popup.open")
          onClicked: root.openSource()
        }

        Button {
          visible: root.hnUrl !== ""
          text: strings.t("popup.hn")
          onClicked: root.openHnDiscussion()
        }

        Button {
          text: strings.t("popup.another")
          onClicked: {
            root.pickQuote();
            root.unread = false;
          }
        }

        Button {
          visible: root.syncOn
          text: strings.t("popup.sync")
          onClicked: {
            root.runSync();
            root.runHnSync();
          }
        }
      }
    }
  }
}