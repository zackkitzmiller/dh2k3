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

  property var current: null
  property bool popupOpen: false
  property bool unread: false

  readonly property var catalog: Quotes.effectiveEntries(bundledFile.text, syncedFile.text)

  readonly property bool remindersOn: root.setting("remindersEnabled", true)
  readonly property int minMinutes: Math.max(5, root.setting("minIntervalMinutes", 45))
  readonly property int maxMinutes: Math.max(root.minMinutes, root.setting("maxIntervalMinutes", 240))
  readonly property bool syncOn: root.setting("syncEnabled", true)
  readonly property int syncHours: Math.max(1, root.setting("syncIntervalHours", 24))

  function localPath(url) {
    return decodeURIComponent(String(url).replace(/^file:\/\//, ""));
  }

  function close() {
    popupOpen = false;
  }

  // A bar is built per monitor, so this widget is live once per screen. Only
  // the first instance runs reminders and sync; the others just show quotes.
  function primary() {
    var all = bar && typeof bar.moduleWidgets === "function" ? bar.moduleWidgets(moduleName) : [];
    return all.length === 0 || all[0] === root;
  }

  function everyInstance() {
    var all = bar && typeof bar.moduleWidgets === "function" ? bar.moduleWidgets(moduleName) : [];
    return all.length > 0 ? all : [root];
  }

  function nextQuote() {
    current = Quotes.pickRandom(catalog, current);
  }

  function scheduleNext() {
    if (!remindersOn || catalog.length === 0) {
      reminderTimer.stop();
      return;
    }
    var minutes = minMinutes + Math.random() * (maxMinutes - minMinutes);
    reminderTimer.interval = Math.round(minutes * 60000);
    reminderTimer.restart();
  }

  function notify(headline, body, url) {
    var argv = ["omarchy-notification-send", "-u", "normal", Quotes.plain(headline, 80), body];
    // The url rides after --with, the slot the sender reserves for data.
    if (url) argv = argv.concat(["--action", strings.t("popup.open"), "xdg-open", "--with", url]);
    Util.execArgv(argv);
  }

  function fireReminder() {
    var quote = Quotes.pickRandom(catalog, current);
    if (!quote) return;
    var all = everyInstance();
    for (var i = 0; i < all.length; i++) {
      all[i].current = quote;
      all[i].unread = true;
    }
    if (root.setting("popupOnReminder", true)) popupOpen = true;
    if (root.setting("desktopNotifications", true)) {
      var headline = quote.topic ? strings.t("notification.title").arg(quote.topic) : strings.t("name");
      notify(headline, Quotes.plain(quote.quote, 280), quote.url);
    }
  }

  function syncReported(line) {
    var titles = Quotes.parseSyncResult(line);
    if (titles.length === 0 || !root.setting("notifyOnNewSync", true)) return;
    notify(strings.t("notification.newPosts"), titles.join("\n"), "");
  }

  function rereadSynced() {
    syncedFile.reread();
  }

  function formatDate(iso) {
    var date = new Date(iso + "T12:00:00");
    return isNaN(date.getTime()) ? iso : date.toLocaleDateString(Qt.locale(Commons.I18n.formatLocale), Locale.LongFormat);
  }

  readonly property string citationText: {
    if (!current) return "";
    var date = current.published ? formatDate(current.published) : "";
    if (date && current.postTitle) return strings.t("popup.citation").arg(current.postTitle).arg(date);
    return current.postTitle || date;
  }

  implicitWidth: button.implicitWidth
  implicitHeight: button.implicitHeight

  onCatalogChanged: {
    if (!current) nextQuote();
    if (!reminderTimer.running) scheduleNext();
  }
  onRemindersOnChanged: scheduleNext()
  onMinMinutesChanged: scheduleNext()
  onMaxMinutesChanged: scheduleNext()

  Commons.Translations {
    id: strings
    directory: Qt.resolvedUrl("i18n")
  }

  Commons.WatchedFile {
    id: bundledFile
    path: root.localPath(Qt.resolvedUrl("quotes.json"))
  }

  // Written by the sync script, outside the plugin folder: a write inside it
  // would make Omarchy reload the plugin, which would sync again.
  Commons.WatchedFile {
    id: syncedFile
    path: (Quickshell.env("XDG_STATE_HOME") || Quickshell.env("HOME") + "/.local/state") + "/zrk.dhhkkk/catalog.json"
  }

  Timer {
    id: reminderTimer
    repeat: false
    onTriggered: {
      if (root.primary()) root.fireReminder();
      root.scheduleNext();
    }
  }

  // Hourly, so a laptop that slept through the interval catches up; the script
  // itself exits at once unless the synced catalog is older than syncHours. The
  // first check waits until every monitor's bar exists, so primary() is settled.
  Timer {
    id: syncTimer
    property bool started: false
    interval: started ? 3600000 : 20000
    running: root.syncOn
    repeat: true
    onTriggered: {
      started = true;
      if (root.primary() && !syncProc.running) syncProc.running = true;
    }
  }

  Process {
    id: syncProc
    command: ["python3", "-B", root.localPath(Qt.resolvedUrl("bin/dh2k3.py")), "sync", "--min-age-hours", String(root.syncHours)]
    stdout: SplitParser {
      onRead: function (line) {
        root.syncReported(line);
      }
    }
    // The first sync creates the file, which nothing could watch before then.
    onExited: root.broadcast("rereadSynced")
  }

  WidgetButton {
    id: button
    anchors.fill: parent
    bar: root.bar
    text: "DH²K³"
    active: root.unread || root.popupOpen
    tooltipText: strings.t("tooltip")
    onPressed: function (mouseButton) {
      if (mouseButton === Qt.RightButton) {
        root.nextQuote();
        root.popupOpen = true;
      } else {
        root.popupOpen = !root.popupOpen;
      }
      root.unread = false;
    }
  }

  PopupCard {
    id: popup
    anchorItem: button
    bar: root.bar
    owner: root
    open: root.popupOpen
    contentWidth: popup.fittedContentWidth(Style.space(400))
    contentHeight: popup.fittedContentHeight(column.implicitHeight)

    onOpenChanged: if (!open) root.unread = false

    Column {
      id: column
      width: parent.width
      spacing: Style.space(10)

      Text {
        visible: text !== ""
        textFormat: Text.PlainText
        width: parent.width
        wrapMode: Text.WordWrap
        text: {
          if (!root.current) return "";
          var topic = root.current.topic || strings.t("name");
          return root.current.unreviewed ? strings.t("popup.unreviewed").arg(topic) : topic;
        }
        color: Commons.Color.accent
        font.family: Style.font.family
        font.pixelSize: Style.font.caption
        font.capitalization: Font.AllUppercase
        font.letterSpacing: 1.2
        font.bold: true
      }

      Text {
        textFormat: Text.PlainText
        width: parent.width
        wrapMode: Text.WordWrap
        text: root.current ? strings.t("popup.quote").arg(root.current.quote) : strings.t("popup.empty")
        color: Commons.Color.popups.text
        font.family: Style.font.family
        font.pixelSize: Style.font.body
        lineHeight: 1.25
      }

      Text {
        visible: root.citationText !== ""
        textFormat: Text.PlainText
        width: parent.width
        wrapMode: Text.WordWrap
        text: root.citationText
        color: Commons.Color.popups.text
        opacity: 0.65
        font.family: Style.font.family
        font.pixelSize: Style.font.bodySmall
      }

      Row {
        visible: root.current !== null
        spacing: Style.space(8)

        Button {
          text: strings.t("popup.open")
          onClicked: Util.execArgv(["xdg-open", root.current.url])
        }

        Button {
          text: strings.t("popup.another")
          onClicked: root.nextQuote()
        }
      }
    }
  }
}
