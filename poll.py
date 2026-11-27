#!/usr/bin/env python3
"""Poll the official @EVEDEX FxTwitter RSS feed and send new posts to Telegram."""

from __future__ import annotations

import json
import os
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

FEED_URL = os.environ.get("FEED_URL", "https://fxtwitter.com/EVEDEX/feed.xml")
STATE_PATH = Path(os.environ.get("STATE_FILE", "state.json"))
MAX_FIRST_RUN = 3
SNIPPET_LEN = 280
KEEP_SEEN = 500


def http_get(url: str, timeout: int = 30) -> bytes:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "evedex-alerts/1.0 (RSS poller)",
            "Accept": "application/rss+xml, application/xml, text/xml, */*",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return response.read()


def post_id_from_link(link: str) -> str | None:
    match = re.search(r"/status/(\d+)", link or "")
    return match.group(1) if match else None


def clean_text(raw: str) -> str:
    text = re.sub(r"<[^>]+>", " ", raw or "")
    text = re.sub(r"\s+", " ", text).strip()
    return text


def parse_feed(xml_bytes: bytes) -> list[dict[str, str]]:
    root = ET.fromstring(xml_bytes)
    items: list[dict[str, str]] = []
    seen_in_feed: set[str] = set()
    for node in root.findall("./channel/item"):
        link = (node.findtext("link") or node.findtext("guid") or "").strip()
        post_id = post_id_from_link(link)
        if not post_id or post_id in seen_in_feed:
            continue
        seen_in_feed.add(post_id)
        title = clean_text(node.findtext("title") or "")
        description = clean_text(node.findtext("description") or "")
        text = title or description
        if "x.com/" not in link and "twitter.com/" not in link:
            link = f"https://x.com/i/status/{post_id}"
        items.append(
            {
                "id": post_id,
                "link": link,
                "text": text,
                "pub": (node.findtext("pubDate") or "").strip(),
            }
        )
    return items


def load_state() -> dict:
    if STATE_PATH.exists():
        return json.loads(STATE_PATH.read_text())
    return {"seen": []}


def save_state(state: dict) -> None:
    seen = list(dict.fromkeys(state.get("seen") or []))
    state["seen"] = seen[-KEEP_SEEN:]
    STATE_PATH.write_text(json.dumps(state, indent=2) + "\n")


def telegram_send(token: str, chat_id: str, text: str) -> None:
    body = json.dumps(
        {
            "chat_id": chat_id,
            "text": text,
            "disable_web_page_preview": False,
        }
    ).encode()
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{token}/sendMessage",
        data=body,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=20) as response:
        payload = json.load(response)
    if not payload.get("ok"):
        raise RuntimeError(f"Telegram send failed: {payload}")


def format_message(item: dict[str, str]) -> str:
    snippet = item["text"]
    if len(snippet) > SNIPPET_LEN:
        snippet = snippet[: SNIPPET_LEN - 1] + "…"
    return f"New EVEDEX post\n\n{snippet}\n\n{item['link']}"


def main() -> int:
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    chat_id = os.environ.get("TELEGRAM_CHAT_ID")
    if not token or not chat_id:
        print("Missing TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID", file=sys.stderr)
        return 1

    items = parse_feed(http_get(FEED_URL))
    if not items:
        print("No posts in feed", file=sys.stderr)
        return 1

    state = load_state()
    seen = set(state.get("seen") or [])
    first_run = not seen
    new_items = [item for item in items if item["id"] not in seen]

    if first_run:
        to_send = new_items[:MAX_FIRST_RUN]
        for item in items:
            if item["id"] not in state["seen"]:
                state["seen"].append(item["id"])
    else:
        to_send = list(reversed(new_items))
        for item in new_items:
            if item["id"] not in state["seen"]:
                state["seen"].append(item["id"])

    for item in to_send:
        telegram_send(token, chat_id, format_message(item))
        print(f"sent {item['id']} {item['link']}")

    save_state(state)
    print(
        f"done first_run={str(first_run).lower()} feed={len(items)} "
        f"new={len(new_items)} sent={len(to_send)} seen={len(state['seen'])}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
