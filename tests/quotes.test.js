// Run: node tests/quotes.test.js
const assert = require("node:assert");
const fs = require("node:fs");
const path = require("node:path");
const Q = require("../Quotes.js");

const hey = "https://world.hey.com/dhh/some-post-12345678";
const entry = (over) => Object.assign({ quote: "A quote.", url: hey, postTitle: "T", published: "2025-09-15", topic: "DEI" }, over);
const catalog = (through, entries) => JSON.stringify({ reviewedThrough: through, entries });

// Only DHH's own HEY posts and X posts are accepted as sources.
assert.ok(Q.cleanEntry(entry()));
assert.ok(Q.cleanEntry(entry({ url: "https://x.com/dhh/status/123" })));
for (const url of ["http://world.hey.com/dhh/x", "https://evil.example/dhh/x", "https://x.com/other/status/1", "file:///etc/passwd", hey + " --exec rm", 7]) {
  assert.strictEqual(Q.cleanEntry(entry({ url })), null, String(url));
}
assert.strictEqual(Q.cleanEntry(entry({ quote: "x".repeat(1501) })), null);
assert.strictEqual(Q.cleanEntry(entry({ published: "yesterday" })).published, "");
assert.strictEqual(Q.cleanEntry(entry({ unreviewed: "yes" })).unreviewed, false);

// Broken, oversized and duplicate input never throws and never doubles up.
assert.deepStrictEqual(Q.parseCatalog("{nope").entries, []);
assert.deepStrictEqual(Q.parseCatalog(JSON.stringify({ entries: "x" })).entries, []);
assert.deepStrictEqual(Q.parseCatalog("x".repeat(1024001)).entries, []);
assert.strictEqual(Q.parseCatalog(catalog("2026-01-01", [entry(), entry(), null, entry({ url: "ftp://x" })])).entries.length, 1);

// The synced catalog wins unless the bundled one was reviewed through a later date.
const bundled = catalog("2026-10-24", [entry()]);
const synced = catalog("2026-10-24", [entry(), entry({ quote: "New.", unreviewed: true })]);
assert.strictEqual(Q.effectiveEntries(bundled, synced).length, 2);
assert.strictEqual(Q.effectiveEntries(bundled, "").length, 1);
assert.strictEqual(Q.effectiveEntries(catalog("2026-12-01", [entry()]), synced).length, 1);

// Random picks never repeat the quote on screen.
const two = Q.parseCatalog(catalog("", [entry(), entry({ quote: "B." })])).entries;
for (let i = 0; i < 50; i++) assert.strictEqual(Q.pickRandom(two, two[0]).quote, "B.");
assert.strictEqual(Q.pickRandom([], null), null);
assert.strictEqual(Q.pickRandom([two[0]], two[0]), two[0]);

// Markup-shaped text cannot reach the notification card as markup.
assert.strictEqual(Q.plain('<img src="https://x.invalid/t">hi  <b>there</b>', 280), 'img src="https://x.invalid/t"hi bthere/b');
assert.strictEqual(Q.plain("x".repeat(300), 280).length, 280);
assert.deepStrictEqual(Q.parseSyncResult('{"newPosts":["<b>A</b>", 5, "B"]}'), ["bA/b", "5", "B"]);
assert.deepStrictEqual(Q.parseSyncResult("not json"), []);
assert.strictEqual(Q.parseSyncResult(JSON.stringify({ newPosts: Array(9).fill("t") })).length, 5);

// The shipped catalog: every entry survives cleaning, is reviewed, and is tagged.
const shipped = JSON.parse(fs.readFileSync(path.join(__dirname, "../quotes.json"), "utf8"));
const parsed = Q.parseCatalog(JSON.stringify(shipped));
assert.strictEqual(parsed.entries.length, shipped.entries.length, "an entry was rejected or duplicated");
assert.match(parsed.reviewedThrough, /^\d{4}-\d{2}-\d{2}$/);
for (const e of parsed.entries) {
  assert.ok(e.topic && e.postTitle && e.published && !e.unreviewed, e.quote.slice(0, 60));
}
console.log(`quotes.test.js ok (${parsed.entries.length} shipped quotes)`);
