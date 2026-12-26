// Local + synced quotes: verbatim text only, capped at load time.
var MAX_FILE_BYTES = 1024000;
var MAX_ENTRIES = 2500;
var MAX_QUOTE_LEN = 4000;
var MAX_TITLE_LEN = 200;
var MAX_URL_LEN = 2048;

function cleanUrl(url) {
  if (typeof url !== "string") return "";
  var u = url.trim();
  if (u.length > MAX_URL_LEN) return "";
  if (u.indexOf("https://") !== 0) return "";
  return u;
}

function quoteKey(entry) {
  return (entry.url || "") + "\0" + entry.quote;
}

function cleanEntry(raw) {
  if (!raw || typeof raw.quote !== "string") return null;
  var quote = raw.quote.trim();
  if (quote.length === 0 || quote.length > MAX_QUOTE_LEN) return null;
  var url = cleanUrl(raw.url);
  if (!url) return null;
  var postTitle =
    typeof raw.postTitle === "string"
      ? raw.postTitle.trim().slice(0, MAX_TITLE_LEN)
      : typeof raw.source === "string"
        ? raw.source.trim().slice(0, MAX_TITLE_LEN)
        : "";
  var published =
    typeof raw.published === "string" ? raw.published.trim().slice(0, 12) : "";
  var kind = typeof raw.kind === "string" ? raw.kind.trim().slice(0, 40) : "blog";
  var synced = raw.synced === true;
  return {
    quote: quote,
    postTitle: postTitle,
    published: published,
    url: url,
    kind: kind,
    synced: synced
  };
}

function mergeLists(base, extra) {
  var out = base ? base.slice() : [];
  var seen = {};
  for (var i = 0; i < out.length; i++) seen[quoteKey(out[i])] = true;
  if (!extra) return out;
  for (var j = 0; j < extra.length && out.length < MAX_ENTRIES; j++) {
    var entry = cleanEntry(extra[j]);
    if (!entry) continue;
    var key = quoteKey(entry);
    if (seen[key]) continue;
    seen[key] = true;
    out.push(entry);
  }
  return out;
}

function parseCatalog(text) {
  if (typeof text !== "string" || text.length === 0 || text.length > MAX_FILE_BYTES)
    return [];
  var data;
  try {
    data = JSON.parse(text);
  } catch (e) {
    return [];
  }
  if (!data || !data.entries || !data.entries.length) return [];
  return mergeLists([], data.entries);
}

function parseSyncPayload(text) {
  if (typeof text !== "string" || text.length === 0 || text.length > MAX_FILE_BYTES)
    return { quotes: [], newCount: 0 };
  var data;
  try {
    data = JSON.parse(text);
  } catch (e) {
    return { quotes: [], newCount: 0 };
  }
  var rows = data && data.quotes ? data.quotes : [];
  var cleaned = mergeLists([], rows);
  return {
    quotes: cleaned,
    newCount: typeof data.newCount === "number" ? data.newCount : cleaned.length
  };
}

function pickRandom(quotes) {
  if (!quotes || quotes.length === 0) return null;
  return quotes[Math.floor(Math.random() * quotes.length)];
}

function parseHnIndex(text) {
  if (typeof text !== "string" || text.length === 0 || text.length > MAX_FILE_BYTES)
    return {};
  var data;
  try {
    data = JSON.parse(text);
  } catch (e) {
    return {};
  }
  var map = {};
  var rows = data && data.discussions ? data.discussions : [];
  for (var i = 0; i < rows.length; i++) {
    var row = rows[i];
    if (!row || !row.heyUrl || !row.hnUrl) continue;
    if (map[row.heyUrl]) continue;
    map[row.heyUrl] = row.hnUrl;
  }
  return map;
}

function notifyBody(quote, maxLen) {
  if (!quote) return "";
  var body = quote.replace(/\s+/g, " ").trim();
  if (body.length <= maxLen) return body;
  return body.slice(0, maxLen - 1) + "\u2026";
}