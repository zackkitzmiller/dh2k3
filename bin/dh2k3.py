#!/usr/bin/env python3
"""DH²K³ catalog tool (stdlib only).

  sync [--min-age-hours N]  runtime: refresh the catalog in the state dir
  verify                    check every quote in quotes.json against its URL
  candidates                list paragraphs of posts nobody has reviewed yet
  selftest                  offline checks of the parsing and filtering

Nothing here ever writes into the plugin folder: Omarchy reloads a plugin
whenever one of its files changes.
"""

from __future__ import annotations

import html
import json
import os
import re
import sys
import time
import urllib.request
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[1]
BUNDLED = PLUGIN / "quotes.json"
STATE = (
    Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state")
    / "zrk.dhhkkk"
    / "catalog.json"
)
FEED = "https://world.hey.com/dhh/feed.atom"
REMOTE = "https://raw.githubusercontent.com/zackkitzmiller/dh2k3/main/quotes.json"
POST_PREFIX = "https://world.hey.com/dhh/"
X_PREFIX = "https://x.com/dhh/status/"
USER_AGENT = "dh2k3-omarchy-plugin (+https://github.com/zackkitzmiller/dh2k3)"
MAX_BYTES = 2_000_000
MAX_UNREVIEWED = 40  # so unreviewed finds never crowd out the reviewed catalog

# Paragraph-level filter for posts no human has reviewed yet. The first topic
# that matches becomes the entry's tag. Deliberately narrow: a miss only waits
# for the weekly review, a false hit shows a dull sentence in the bar.
TOPICS = [
    (
        "Immigration",
        r"\b(mass immigration|immigra\w+|migrants?|asylum|deport\w*|remigrat\w*|"
        r"assimilat\w+|parallel societ\w+|MENAPT|non-western)\b",
    ),
    (
        "Race & identity",
        r"\b(native (brit|dane|european|swede|german|population)\w*|ethnic\w*|"
        r"racis\w+|racial\w*|white (people|men|man|brit\w*|guilt|privilege)|"
        r"demograph\w+|multicultur\w+|muslims?|islam\w*|gyps\w+|tommy robinson)\b",
    ),
    (
        "DEI",
        r"\b(DEI|woke\w*|privilege\w*|anti-?racis\w+|affirmative action|"
        r"diversity|equity|identity politics|social justice)\b",
    ),
]
TOPIC_RES = [(name, re.compile(rx, re.IGNORECASE)) for name, rx in TOPICS]


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = resp.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError(f"response too large: {url}")
    return data.decode("utf-8", "replace")


def squash(text: str) -> str:
    return " ".join(text.split())


def paragraphs(trix_html: str) -> list[str]:
    """DHH's own paragraphs: blockquotes (other people's words) are dropped."""
    text = re.sub(r"<blockquote\b.*?</blockquote>", "\n", trix_html, flags=re.S | re.I)
    text = re.sub(r"<figure\b.*?</figure>", "\n", text, flags=re.S | re.I)
    text = re.sub(r"<br\s*/?>|</(div|p|li|h\d|pre)>", "\n", text, flags=re.I)
    text = html.unescape(re.sub(r"<[^>]+>", "", text))
    return [p for p in (squash(chunk) for chunk in text.split("\n")) if p]


def article_html(page: str) -> str:
    m = re.search(r"<article>(.*?)</article>", page, re.S)
    return m.group(1) if m else ""


def topic_of(paragraph: str) -> str:
    for name, rx in TOPIC_RES:
        if rx.search(paragraph):
            return name
    return ""


def feed_posts(feed_xml: str) -> list[dict]:
    posts = []
    for entry in re.findall(r"<entry>(.*?)</entry>", feed_xml, re.S):
        link = re.search(r'<link rel="alternate"[^>]*href="([^"]+)"', entry)
        title = re.search(r"<title>(.*?)</title>", entry, re.S)
        pub = re.search(r"<published>(\d{4}-\d{2}-\d{2})", entry)
        content = re.search(r"<content[^>]*>(.*?)</content>", entry, re.S)
        if not (link and title and pub and content):
            continue
        url = html.unescape(link.group(1))
        if not url.startswith(POST_PREFIX):
            continue
        posts.append(
            {
                "url": url,
                "postTitle": squash(html.unescape(title.group(1)))[:200],
                "published": pub.group(1),
                "paragraphs": paragraphs(html.unescape(content.group(1))),
            }
        )
    return posts


def unreviewed_entries(posts: list[dict], reviewed_through: str) -> list[dict]:
    out = []
    for post in posts:
        if post["published"] <= reviewed_through:
            continue
        for para in post["paragraphs"]:
            topic = topic_of(para)
            if topic and 80 <= len(para) <= 900:
                out.append(
                    {
                        "quote": para,
                        "postTitle": post["postTitle"],
                        "published": post["published"],
                        "url": post["url"],
                        "topic": topic,
                        "unreviewed": True,
                    }
                )
    return out


def load(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) and isinstance(data.get("entries"), list) else {}


def key(entry: dict) -> str:
    return f'{entry.get("url")}\0{entry.get("quote")}'


def merge(bundled: dict, remote: dict, previous: dict, posts: list[dict]) -> tuple[dict, list[str]]:
    """New catalog plus the titles of posts that gained unreviewed entries."""
    base = max(bundled, remote, key=lambda c: c.get("reviewedThrough", ""))
    through = base.get("reviewedThrough", "")
    kept = [
        e
        for e in previous.get("entries", [])
        if e.get("unreviewed") and e.get("published", "") > through
    ]
    known = {key(e) for e in kept}
    fresh = [e for e in unreviewed_entries(posts, through) if key(e) not in known]
    catalog = {
        "reviewedThrough": through,
        "entries": base["entries"] + (kept + fresh)[-MAX_UNREVIEWED:],
    }
    return catalog, list(dict.fromkeys(e["postTitle"] for e in fresh))


def cmd_sync(args: list[str]) -> int:
    min_age = float(args[args.index("--min-age-hours") + 1]) if "--min-age-hours" in args else 0
    if STATE.is_file() and time.time() - STATE.stat().st_mtime < min_age * 3600:
        return 0
    bundled = load(BUNDLED)
    if not bundled:
        print("bundled quotes.json is unreadable", file=sys.stderr)
        return 1
    try:
        remote = json.loads(fetch(REMOTE))
        if not isinstance(remote.get("entries"), list):
            remote = {}
    except Exception as exc:  # offline or repo moved: bundled still works
        print(f"remote catalog: {exc}", file=sys.stderr)
        remote = {}
    try:
        posts = feed_posts(fetch(FEED))
    except Exception as exc:
        print(f"feed: {exc}", file=sys.stderr)
        posts = []
    catalog, new_posts = merge(bundled, remote, load(STATE), posts)
    STATE.parent.mkdir(parents=True, exist_ok=True)
    tmp = STATE.with_suffix(f".{os.getpid()}.tmp")
    tmp.write_text(json.dumps(catalog, ensure_ascii=False), encoding="utf-8")
    tmp.replace(STATE)
    print(json.dumps({"newPosts": new_posts}, ensure_ascii=False))
    return 0


def source_text(url: str) -> str:
    if url.startswith(POST_PREFIX):
        return " ".join(paragraphs(article_html(fetch(url))))
    if url.startswith(X_PREFIX):
        # X's own embed endpoint: the post's text without logging in.
        embed = json.loads(fetch("https://publish.twitter.com/oembed?omit_script=1&url=" + url))
        if embed.get("author_url") not in ("https://x.com/dhh", "https://twitter.com/dhh"):
            raise ValueError("not a post by @dhh")
        body = re.search(r"<p[^>]*>(.*?)</p>", embed.get("html", ""), re.S)
        return squash(html.unescape(re.sub(r"<[^>]+>", "", body.group(1)))) if body else ""
    raise ValueError(f"no verifier for {url}")


def cmd_verify(_args: list[str]) -> int:
    catalog = load(BUNDLED)
    pages: dict[str, str] = {}
    bad = 0
    for entry in catalog.get("entries", []):
        url = entry["url"]
        try:
            if url not in pages:
                pages[url] = source_text(url)
                time.sleep(0.2)
            ok = squash(entry["quote"]) == entry["quote"] and entry["quote"] in pages[url]
        except Exception as exc:
            ok = False
            print(f"ERROR {url}: {exc}")
        if not ok:
            bad += 1
            print(f"NOT VERBATIM {url}\n  {entry['quote'][:100]}")
    total = len(catalog.get("entries", []))
    print(f"{total - bad}/{total} quotes verbatim at their source ({len(pages)} pages)")
    return 1 if bad or not total else 0


def cmd_candidates(_args: list[str]) -> int:
    through = load(BUNDLED).get("reviewedThrough", "")
    for post in feed_posts(fetch(FEED)):
        if post["published"] <= through:
            continue
        print(f'\n## {post["published"]} {post["postTitle"]}\n{post["url"]}')
        for para in post["paragraphs"]:
            print(f'  [{topic_of(para) or "-"}] {para}')
    return 0


def cmd_selftest(_args: list[str]) -> int:
    trix = (
        "<div>Mass immigration has been a failure, and this sentence is padded so it "
        "clears the minimum length.<br><br>Short.</div>"
        "<blockquote>Someone else on immigration, long enough to count as a paragraph "
        "if blockquotes were not dropped.</blockquote>"
        "<div>I bought a new keyboard &amp; it is great, which has nothing to do with "
        "any of the topics at all.</div>"
    )
    paras = paragraphs(trix)
    assert len(paras) == 3 and not any("Someone else" in p for p in paras), paras
    assert paras[2].startswith("I bought a new keyboard & it"), paras
    assert topic_of(paras[0]) == "Immigration" and topic_of(paras[2]) == ""
    assert topic_of("The integration tests and the whiteboard were politically fine") == ""

    feed = (
        "<feed><entry><published>2030-01-02T00:00:00Z</published>"
        '<link rel="alternate" type="text/html" href="https://world.hey.com/dhh/x-12345678"/>'
        f"<title>T &amp; t</title><content type=\"html\">{html.escape(trix)}</content></entry>"
        "<entry><published>2030-01-03T00:00:00Z</published>"
        '<link rel="alternate" href="https://evil.example/x"/><title>E</title>'
        '<content type="html">x</content></entry></feed>'
    )
    posts = feed_posts(feed)
    assert len(posts) == 1 and posts[0]["postTitle"] == "T & t", posts

    curated = {"quote": "q", "url": POST_PREFIX + "a", "published": "2029-01-01"}
    bundled = {"reviewedThrough": "2029-12-31", "entries": [curated]}
    catalog, new = merge(bundled, {}, {}, posts)
    assert new == ["T & t"] and len(catalog["entries"]) == 2, catalog
    assert catalog["entries"][1]["unreviewed"] and catalog["entries"][1]["topic"] == "Immigration"
    # A second run finds nothing new and keeps what the first one found.
    again, new = merge(bundled, {}, catalog, posts)
    assert new == [] and again == catalog
    # Once a review covers the post, its unreviewed paragraphs go away.
    remote = {"reviewedThrough": "2030-01-02", "entries": [curated]}
    reviewed, new = merge(bundled, remote, catalog, posts)
    assert new == [] and reviewed["entries"] == [curated], reviewed
    print("selftest ok")
    return 0


if __name__ == "__main__":
    commands = {
        "sync": cmd_sync,
        "verify": cmd_verify,
        "candidates": cmd_candidates,
        "selftest": cmd_selftest,
    }
    if len(sys.argv) < 2 or sys.argv[1] not in commands:
        print(__doc__, file=sys.stderr)
        raise SystemExit(2)
    raise SystemExit(commands[sys.argv[1]](sys.argv[2:]))
