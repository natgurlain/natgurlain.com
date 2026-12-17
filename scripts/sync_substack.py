#!/usr/bin/env python3
"""Sync recent Substack posts from RSS into _data/writing.yml."""

from __future__ import annotations

import email.utils
import json
import sys
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

FEED_URL = "https://natgurlain.substack.com/feed"
MIN_DATE = "2026-01-01"
MAX_POSTS = 6
OUTPUT_PATH = Path(__file__).resolve().parent.parent / "_data" / "writing.yml"

HEADER = (
    "# Recent Substack posts shown on the home page, newest first.\n"
    f"# Synced automatically from {FEED_URL} (posts from {MIN_DATE} onward)\n"
    "# by .github/workflows/sync-substack.yml.\n\n"
)


def fetch_feed(url: str) -> bytes:
    """Download the Substack RSS XML feed."""
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": (
                "Mozilla/5.0 (compatible; natgurlain-site-sync/1.0; "
                "+https://natgurlain.com)"
            ),
            "Accept": "application/rss+xml, application/xml, text/xml;q=0.9, */*;q=0.8",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read()


def parse_posts(xml_bytes: bytes) -> list[dict[str, str]]:
    """Parse RSS items into sorted, date-filtered post dicts."""
    root = ET.fromstring(xml_bytes)
    posts: list[dict[str, str]] = []

    for item in root.findall("./channel/item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        pub_date = (item.findtext("pubDate") or "").strip()
        if not title or not link or not pub_date:
            continue

        dt = email.utils.parsedate_to_datetime(pub_date)
        date_str = dt.date().isoformat()
        if date_str < MIN_DATE:
            continue

        posts.append({"title": title, "url": link, "date": date_str})

    posts.sort(key=lambda post: post["date"], reverse=True)
    return posts[:MAX_POSTS]


def format_yaml(posts: list[dict[str, str]]) -> str:
    """Render posts as clean, safely quoted YAML."""
    blocks = []
    for post in posts:
        blocks.append(
            f"- title: {json.dumps(post['title'], ensure_ascii=False)}\n"
            f"  url: {json.dumps(post['url'], ensure_ascii=False)}\n"
            f"  date: {json.dumps(post['date'], ensure_ascii=False)}"
        )
    return HEADER + "\n\n".join(blocks) + "\n"


def main() -> int:
    try:
        xml_bytes = fetch_feed(FEED_URL)
        posts = parse_posts(xml_bytes)
    except Exception as exc:
        print(f"Skipping _data/writing.yml update: failed to fetch/parse feed ({exc})", file=sys.stderr)
        return 1

    if not posts:
        print("Skipping _data/writing.yml update: no posts found on or after", MIN_DATE, file=sys.stderr)
        return 0

    OUTPUT_PATH.write_text(format_yaml(posts), encoding="utf-8")
    print(f"Updated {OUTPUT_PATH} with {len(posts)} post(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
