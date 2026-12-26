#!/usr/bin/env python3
"""Incremental HEY sync: new index slugs + full matched posts (verbatim paragraphs)."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "build", PLUGIN / "bin" / "build-quote-catalog.py"
)
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)  # type: ignore[arg-type]

STATE_FILE = Path.home() / ".local/share/zrk.dhhkkk/sync-state.json"


def load_state() -> dict:
    if not STATE_FILE.is_file():
        return {"seenParagraphs": []}
    try:
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {"seenParagraphs": []}


def save_state(state: dict) -> None:
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    state["seenParagraphs"] = state.get("seenParagraphs", [])[-12000:]
    STATE_FILE.write_text(json.dumps(state, indent=2), encoding="utf-8")


def pid(url: str, paragraph: str) -> str:
    return hashlib.sha256((url + "\0" + paragraph).encode()).hexdigest()[:24]


def main() -> int:
    bootstrap = "--bootstrap" in sys.argv
    state = load_state()
    seen = set(state.get("seenParagraphs", []))
    if bootstrap:
        seen = set()

    slugs_file = PLUGIN / "hey-slugs.json"
    known = []
    if slugs_file.is_file():
        known = json.loads(slugs_file.read_text()).get("slugs", [])
    slugs = list(dict.fromkeys(build.index_slugs() + known))

    quotes: list[dict] = []
    for slug in slugs:
        try:
            title, pub, url, paras = build.post_entries(slug)
        except Exception:
            continue
        if not paras:
            continue
        for para in paras:
            key = pid(url, para)
            if key in seen:
                continue
            seen.add(key)
            quotes.append(
                {
                    "quote": para,
                    "postTitle": title,
                    "published": pub,
                    "url": url,
                    "kind": "blog",
                    "synced": True,
                }
            )

    state["seenParagraphs"] = list(seen)
    save_state(state)
    print(json.dumps({"quotes": quotes, "newCount": len(quotes), "scanned": len(slugs)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())