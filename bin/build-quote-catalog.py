#!/usr/bin/env python3
"""Build quotes.json from primary sources (world.hey.com/dhh + HN thread index)."""

from __future__ import annotations

import html as html_mod
import json
import re
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[1]
OUT = PLUGIN / "quotes.json"
HN_OUT = PLUGIN / "hn-discussions.json"
SLUGS_OUT = PLUGIN / "hey-slugs.json"

# Medium blocks automated fetch here (403); keep hand-verified excerpts + URL.
STATIC_OTHER: list[dict] = [
    {
        "quote": "I'd been hearing about the evils of the regressive left and the social justice warriors for years.",
        "postTitle": "The day I almost joined the alt-right (Medium)",
        "published": "2019-08-08",
        "url": "https://medium.com/@dhh/the-day-i-almost-joined-the-alt-right-1aed0e42d475",
        "kind": "medium",
    },
    {
        "quote": "It's incredibly easy to find yourself nodding along to ideas, framed in plausible terms, that you'd reject outright if they were wearing the jersey of someone you already distrust.",
        "postTitle": "The day I almost joined the alt-right (Medium)",
        "published": "2019-08-08",
        "url": "https://medium.com/@dhh/the-day-i-almost-joined-the-alt-right-1aed0e42d475",
        "kind": "medium",
    },
]

USER_AGENT = "zrk.dhhkkk-build/1.0"
INDEX = "https://world.hey.com/dhh"

# Older HEY posts no longer on the front page (from search + prior research).
KNOWN_SLUGS = [
    "as-i-remember-london-e7d38e64",
    "dei-is-done-minus-the-mop-up-b3bbbb64",
    "where-next-for-dei-0dc866b4",
    "the-law-of-the-land-c2231109",
    "the-spells-are-spent-beaa675b",
    "forcing-master-to-main-was-a-good-faith-exploit-b21ee30c",
    "calling-someone-a-nazi-is-a-permission-slip-for-violence-4bfbbb82",
    "failed-integration-and-the-fall-of-multiculturalism-77296314",
    "pay-yourself-first-e86f8147",
    "the-merit-of-hiring-by-merit-0400f4af",
    "let-it-all-out-78485e8e",
    "basecamp-s-new-etiquette-regarding-societal-politics-at-work-b44bef69",
    "mosaics-of-positions-ae6d4d9e",
    "are-we-past-peak-woke-c313b7d1",
    "the-waning-days-of-dei-s-dominance-9a5b656c",
    "google-s-sad-ideological-capture-was-exactly-what-we-were-trying-to-avoid-67fad361",
    "we-re-so-back-50c3390d",
    "europeans-don-t-have-or-understand-free-speech-c7c406e8",
    "the-new-york-times-gives-liberals-the-danish-permission-to-pivot-on-mass-immigration-e7484a14",
    "europe-s-impotent-rage-7edae302",
    "programmers-should-stop-celebrating-incompetence-de1a4725",
    "equality-of-outcome-is-nigh-impossible-in-a-market-economy-23380fcb",
    "wolves-sheep-and-gypsies-ba44af6a",
    "the-rape-of-britain-610412f8",
    "three-sacred-cows-that-must-die-so-europe-can-live-1afb203d",
    "denmark-desperately-needs-more-inequality-8e84a8d0",
    "sitting-down-with-senra-69f5e368",
    "closing-the-borders-alone-won-t-fix-the-problems-aca49088",
    "europe-is-weak-and-delusional-but-not-doomed-8dcb2f0e",
]

POST_KW = re.compile(
    r"\b("
    r"dei|diversity|equity|inclusion|racis|woke|privilege|meritocr|affirmative|"
    r"antiracist|discriminat|white brit|native brit|whiteness|supremac|"
    r"multicultural|immigrat|integration|gyps|vagrant|homeless|colonial|genocide|"
    r"bigot|tommy robinson|replacement|apartheid|model minorit|antiracism|"
    r"best names|funny names|politic|national identit|demographic|migrant|"
    r"rape gang|restore britain|far right|mass immigration|folkparty|menapt|"
    r"overton window|self-determination|woke menance|blank-slat"
    r")\b",
    re.IGNORECASE,
)

SLUG_RE = re.compile(r'href="/dhh/([a-z0-9-]+-[a-f0-9]{8})"')
TITLE_RE = re.compile(r'<meta property="og:title" content="([^"]+)"')
DATE_RE = re.compile(
    r'<p class="txt--x-small txt--subtle align--center push_half--bottom">\s*([^<]+?)\s*</p>'
)
ARTICLE_RE = re.compile(
    r'<article>.*?<div class="trix-content">(.*?)</div>\s*</article>',
    re.DOTALL,
)


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=40) as resp:
        data = resp.read()
    if len(data) > 1_200_000:
        raise ValueError("response too large")
    return data.decode("utf-8", "replace")


def published(raw: str) -> str:
    raw = html_mod.unescape(raw.strip())
    for fmt in ("%B %d, %Y", "%b %d, %Y"):
        try:
            return datetime.strptime(raw, fmt).date().isoformat()
        except ValueError:
            pass
    return ""


def paragraphs(block: str) -> list[str]:
    text = re.sub(r"<br\s*/?>", "\n", block, flags=re.I)
    text = re.sub(r"<[^>]+>", "", text)
    text = html_mod.unescape(text)
    out: list[str] = []
    for chunk in text.split("\n"):
        p = " ".join(chunk.split())
        if 30 <= len(p) <= 4000:
            out.append(p)
    return out


def index_slugs() -> list[str]:
    html = fetch(INDEX)
    slugs: list[str] = []
    for m in SLUG_RE.finditer(html):
        s = m.group(1)
        if "avatar" not in s and s not in slugs:
            slugs.append(s)
    return slugs


def post_entries(slug: str) -> tuple[str, str, str, list[str]]:
    url = f"https://world.hey.com/dhh/{slug}"
    page = fetch(url)
    title_m = TITLE_RE.search(page)
    title = html_mod.unescape(title_m.group(1)) if title_m else slug
    date_m = DATE_RE.search(page)
    pub = published(date_m.group(1)) if date_m else ""
    art = ARTICLE_RE.search(page)
    if not art:
        return title, pub, url, []
    paras = paragraphs(art.group(1))
    blob = " ".join(paras)
    if not POST_KW.search(blob) and not POST_KW.search(title):
        return title, pub, url, []
    return title, pub, url, paras


def dedupe_entries(rows: list[dict]) -> list[dict]:
    seen: set[str] = set()
    out: list[dict] = []
    for row in rows:
        key = row["url"] + "\0" + row["quote"]
        if key in seen:
            continue
        seen.add(key)
        out.append(row)
    return out


def build_hey(slugs: list[str]) -> list[dict]:
    entries: list[dict] = []
    for slug in slugs:
        try:
            title, pub, url, paras = post_entries(slug)
        except Exception as exc:
            print(f"skip {slug}: {exc}", file=sys.stderr)
            continue
        for para in paras:
            entries.append(
                {
                    "quote": para,
                    "postTitle": title,
                    "published": pub,
                    "url": url,
                    "kind": "blog",
                }
            )
        time.sleep(0.07)
    return entries


def build_hn_index() -> list[dict]:
    """HN story submissions that point at DHH HEY posts (discussion URLs)."""
    queries = [
        "world.hey.com/dhh",
        "as-i-remember-london",
        "dei-is-done-minus-the-mop-up",
        "let-it-all-out-78485e8e",
        "wolves-sheep-and-gypsies",
        "failed-integration-and-the-fall-of-multiculturalism",
        "basecamp-s-new-etiquette",
        "the-rape-of-britain",
        "pay-yourself-first",
        "calling-someone-a-nazi",
        "the-spells-are-spent",
        "three-sacred-cows",
    ]
    discussions: list[dict] = []
    seen: set[str] = set()
    for q in queries:
        api = (
            "https://hn.algolia.com/api/v1/search?"
            f"query={urllib.request.quote(q)}&tags=story&hitsPerPage=40"
        )
        payload = json.loads(fetch(api))
        for hit in payload.get("hits", []):
            hey = hit.get("url") or ""
            if not hey.startswith("https://world.hey.com/dhh/"):
                continue
            oid = hit["objectID"]
            if oid in seen:
                continue
            seen.add(oid)
            discussions.append(
                {
                    "hnUrl": f"https://news.ycombinator.com/item?id={oid}",
                    "hnTitle": hit.get("title", ""),
                    "heyUrl": hey,
                    "published": (hit.get("created_at") or "")[:10],
                    "points": hit.get("points"),
                    "numComments": hit.get("num_comments"),
                }
            )
    return discussions


def main() -> int:
    slugs = list(dict.fromkeys(index_slugs() + KNOWN_SLUGS))
    hey_entries = dedupe_entries(build_hey(slugs))
    hey_entries = dedupe_entries(hey_entries + STATIC_OTHER)
    hn = build_hn_index()

    SLUGS_OUT.write_text(json.dumps({"slugs": slugs}, indent=2) + "\n", encoding="utf-8")
    OUT.write_text(
        json.dumps({"entries": hey_entries}, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    HN_OUT.write_text(json.dumps({"discussions": hn}, indent=2) + "\n", encoding="utf-8")
    print(f"hey paragraphs: {len(hey_entries)} from {len(slugs)} slugs", file=sys.stderr)
    print(f"hn discussions: {len(hn)}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())