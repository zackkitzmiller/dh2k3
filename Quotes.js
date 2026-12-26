// Catalog parsing for the widget. Everything read here (the bundled file, the
// synced file, the sync script's output) is treated as untrusted text.
var MAX_FILE_BYTES = 1024000;
var MAX_ENTRIES = 1000;
var MAX_QUOTE_LEN = 1500;
var URL_PREFIXES = ["https://world.hey.com/dhh/", "https://x.com/dhh/status/"];

function cleanUrl(url) {
  if (typeof url !== "string" || url.length > 300 || /\s/.test(url)) return "";
  for (var i = 0; i < URL_PREFIXES.length; i++) {
    if (url.indexOf(URL_PREFIXES[i]) === 0) return url;
  }
  return "";
}

function cleanText(value, maxLen) {
  return typeof value === "string" ? value.replace(/\s+/g, " ").trim().slice(0, maxLen) : "";
}

function cleanEntry(raw) {
  if (!raw) return null;
  var quote = cleanText(raw.quote, MAX_QUOTE_LEN + 1);
  var url = cleanUrl(raw.url);
  if (!quote || quote.length > MAX_QUOTE_LEN || !url) return null;
  var published = cleanText(raw.published, 10);
  return {
    quote: quote,
    url: url,
    postTitle: cleanText(raw.postTitle, 200),
    published: /^\d{4}-\d{2}-\d{2}$/.test(published) ? published : "",
    topic: cleanText(raw.topic, 40),
    unreviewed: raw.unreviewed === true
  };
}

function parseCatalog(text) {
  var empty = { reviewedThrough: "", entries: [] };
  if (typeof text !== "string" || text.length === 0 || text.length > MAX_FILE_BYTES) return empty;
  var data;
  try {
    data = JSON.parse(text);
  } catch (e) {
    return empty;
  }
  if (!data || !Array.isArray(data.entries)) return empty;
  var entries = [];
  var seen = {};
  for (var i = 0; i < data.entries.length && entries.length < MAX_ENTRIES; i++) {
    var entry = cleanEntry(data.entries[i]);
    if (!entry || seen[entry.url + "\n" + entry.quote]) continue;
    seen[entry.url + "\n" + entry.quote] = true;
    entries.push(entry);
  }
  return { reviewedThrough: cleanText(data.reviewedThrough, 10), entries: entries };
}

// The synced file holds the reviewed catalog plus unreviewed finds, so it wins
// unless a plugin update shipped a catalog reviewed through a later date.
function effectiveEntries(bundledText, syncedText) {
  var bundled = parseCatalog(bundledText);
  var synced = parseCatalog(syncedText);
  var useSynced = synced.entries.length > 0 && synced.reviewedThrough >= bundled.reviewedThrough;
  return useSynced ? synced.entries : bundled.entries;
}

function pickRandom(entries, current) {
  if (!entries || entries.length === 0) return null;
  if (entries.length === 1) return entries[0];
  var pick;
  do {
    pick = entries[Math.floor(Math.random() * entries.length)];
  } while (current && pick.quote === current.quote);
  return pick;
}

// Text bound for a notification: the notification card renders a little
// markup, so angle brackets are dropped rather than trusted.
function plain(text, maxLen) {
  var body = cleanText(String(text || "").replace(/[<>]/g, ""), 100000);
  return body.length <= maxLen ? body : body.slice(0, maxLen - 1) + "\u2026";
}

function parseSyncResult(line) {
  var data;
  try {
    data = JSON.parse(line);
  } catch (e) {
    return [];
  }
  if (!data || !Array.isArray(data.newPosts)) return [];
  var titles = [];
  for (var i = 0; i < data.newPosts.length && titles.length < 5; i++) {
    var title = plain(data.newPosts[i], 120);
    if (title) titles.push(title);
  }
  return titles;
}

// Lets `node tests/quotes.test.js` load this file; QML has no `module`.
if (typeof module !== "undefined") {
  module.exports = {
    cleanEntry: cleanEntry,
    parseCatalog: parseCatalog,
    effectiveEntries: effectiveEntries,
    pickRandom: pickRandom,
    plain: plain,
    parseSyncResult: parseSyncResult
  };
}
